#!/usr/bin/env node
// cas_eval_run.mjs: run seed-task cases against a TypeScript Agent SDK app,
// N times each, graded by code only. Zero dependencies (Node 18.14+).
//
// Usage:
//   node cas_eval_run.mjs --app DIR --cases FILE|DIR --model FULL_ID
//        [--repeats N] [--case ID]... [--options MODULE#EXPORT]
//        [--out FILE] [--compare FILE] [--work-root DIR] [--timeout SECONDS]
//        [--yes PLAN_ID]
//   node cas_eval_run.mjs --check --cases FILE|DIR [--case ID]...
//
// Without --yes it prints the plan (cases, repeats, each case's tools and
// permission mode, the approximate cost ceiling, routed and refused cases)
// and a plan id, and exits without calling the model. --yes takes that plan
// id: the runner recomputes the plan and refuses to run if anything changed
// (cases, N, model, options, ceiling). A live run needs --out; the results
// file is rewritten after every repeat. The runner stops starting repeats
// once the next one's budget would pass the approved ceiling. A repeat that
// runs longer than its timeout (--timeout, or the case's timeout_s; default
// 900 s) is aborted through the abortController option and fails.
// --check grades each case's `examples` (made-up results that should pass or
// fail) offline: no model, no key, no cost. It proves the graders decide what
// the case says they decide.
// An --options module written in TypeScript needs the app's tsx:
//   <app>/node_modules/.bin/tsx cas_eval_run.mjs ... --options src/options.ts#buildOptions
//
// Each repeat runs with settingSources: [], CLAUDE_CODE_DISABLE_AUTO_MEMORY=1,
// strictMcpConfig: true, no fallbackModel, the full model id, the case's
// maxTurns and maxBudgetUsd, and its own disposable working directory.
// Managed settings and ~/.claude.json still apply (mirror:
// claude-code-features.md, "What settingSources does not control").
//
// Exit codes: 0 plan printed, every repeat of every run case passed, or every
//             example matched; 1 a repeat failed, an example mismatched, a
//             case was refused, or spend reached the ceiling; 2 could not run.
//
// The case format and the results format are documented in
// ../references/case-format.md. Keep the two in step.

import { readFileSync, readdirSync, statSync, lstatSync, readlinkSync, existsSync, mkdtempSync, cpSync, writeFileSync, mkdirSync, realpathSync, rmSync, renameSync } from "node:fs";
import { join, resolve, dirname, isAbsolute, relative, sep } from "node:path";
import { tmpdir } from "node:os";
import { pathToFileURL, fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";

export const RESULTS_FORMAT = "cas-eval-results/1";
// The five result subtypes (mirror: typescript.md, SDKResultMessage).
export const RESULT_SUBTYPES = ["success", "error_max_turns", "error_during_execution", "error_max_budget_usd", "error_max_structured_output_retries"];
// Options that would break isolation or repeatability, and why.
export const REFUSED_OPTIONS = {
  resume: "carries an earlier session's state into the repeat",
  resumeSessionAt: "carries an earlier session's state into the repeat",
  continue: "carries an earlier session's state into the repeat",
  forkSession: "only meaningful with resume",
  sessionId: "a fixed session id would be shared by every repeat",
  settings: "loads a flag-settings layer that settingSources: [] doesn't cover",
  extraArgs: "passes CLI arguments the runner can't check",
  allowDangerouslySkipPermissions: "lets the session switch to bypassPermissions",
};
export const DEFAULT_REPEATS = 3;
export const DEFAULT_TIMEOUT_S = 900;
export const GRADER_TYPES = ["code", "structured-output", "llm-judge"];
export const GRADER_KINDS = [
  "subtype", "result_matches", "structured_output",
  "file_exists", "file_absent", "file_matches",
  "cost_within", "turns_at_most",
  "tool_called", "tool_not_called", "tool_denied",
];
export const ISOLATION_NOTE =
  "Each repeat ran with settingSources: [], CLAUDE_CODE_DISABLE_AUTO_MEMORY=1, strictMcpConfig: true and no fallbackModel, in a fresh working directory. " +
  "Managed policy settings and ~/.claude.json still apply (mirror: claude-code-features.md, What settingSources does not control). " +
  "The host's environment variables are inherited; models_used on each repeat shows every model that was called.";
export const COST_NOTE =
  "Costs are the SDK's client-side estimates, not billing (mirror: cost-tracking.md). A repeat can pass its maxBudgetUsd by up to one response " +
  "(mirror: agent-loop.md#budget-headroom), so the ceiling is approximate. A repeat with no usable cost (no result, or a crash result with zeroed cost) is counted at its full budget.";

// ---------------------------------------------------------------- arguments
export function parseArgs(argv) {
  const a = { app: null, cases: null, model: null, repeats: null, only: [], options: null, out: null, compare: null, workRoot: null, timeoutS: null, yes: null, check: false };
  for (let i = 0; i < argv.length; i++) {
    const v = argv[i];
    const next = () => {
      if (i + 1 >= argv.length || argv[i + 1].startsWith("--")) throw new Error(`${v} needs a value`);
      return argv[++i];
    };
    if (v === "--app") a.app = resolve(next());
    else if (v === "--cases") a.cases = resolve(next());
    else if (v === "--model") a.model = next();
    else if (v === "--repeats") a.repeats = Number(next());
    else if (v === "--case") a.only.push(next());
    else if (v === "--options") a.options = next();
    else if (v === "--out") a.out = resolve(next());
    else if (v === "--compare") a.compare = resolve(next());
    else if (v === "--work-root") a.workRoot = resolve(next());
    else if (v === "--timeout") a.timeoutS = Number(next());
    else if (v === "--yes") a.yes = next();
    else if (v === "--check") a.check = true;
    else throw new Error(`unknown argument: ${v}`);
  }
  if (!a.cases) throw new Error("--cases is required");
  if (a.check) return a;
  if (!a.app) throw new Error("--app is required");
  if (!a.model) throw new Error("--model is required (a full model id, not an alias)");
  if (a.repeats !== null && !(Number.isInteger(a.repeats) && a.repeats >= 1)) throw new Error("--repeats must be a whole number >= 1");
  if (a.timeoutS !== null && !(Number.isFinite(a.timeoutS) && a.timeoutS > 0)) throw new Error("--timeout must be a number of seconds > 0");
  if (a.yes !== null && !a.out) throw new Error("--out is required for a live run: the results file is written after every repeat");
  return a;
}

// An alias ("sonnet", "opus", "default") or a "-latest" id moves to a new
// model when one ships, so two runs under it may not be comparable.
export function isFullModelId(model) {
  return typeof model === "string" && /claude/i.test(model) && /\d/.test(model) && !/latest/i.test(model);
}

// ---------------------------------------------------------------- cases
export function loadCases(path) {
  const files = statSync(path).isDirectory()
    ? readdirSync(path).filter((f) => f.endsWith(".json")).sort().map((f) => join(path, f))
    : [path];
  const cases = [];
  for (const f of files) {
    const data = JSON.parse(readFileSync(f, "utf8"));
    const list = Array.isArray(data) ? data : Array.isArray(data.cases) ? data.cases : [data];
    for (const c of list) cases.push({ ...c, _file: f });
  }
  return cases;
}

function regexProblem(pattern, flags) {
  if (flags !== undefined && typeof flags !== "string") return "flags must be a string";
  try { new RegExp(pattern, flags || ""); return null; } catch (e) { return e.message; }
}

// Returns a list of reasons the case can't run; empty means runnable.
export function validateCase(c) {
  const r = [];
  if (!c || typeof c !== "object") return ["not an object"];
  if (typeof c.id !== "string" || !c.id) r.push("no id");
  if (typeof c.prompt !== "string" || !c.prompt) r.push("no prompt");
  if (!GRADER_TYPES.includes(c.grader_type)) r.push(`grader_type must be one of ${GRADER_TYPES.join(", ")}`);
  if (typeof c.runs_with !== "string" || !c.runs_with.trim()) r.push("no runs_with (one line: the tool set and permissionMode the case runs with, where they come from, how they differ from the shipped app)");
  if (c.grader_type === "llm-judge") return r; // routed, never run; budgets not needed to route it
  if (!(Number.isInteger(c.maxTurns) && c.maxTurns >= 1)) r.push("no maxTurns (a whole number >= 1; 0 would mean no limit)");
  if (!(typeof c.maxBudgetUsd === "number" && c.maxBudgetUsd > 0)) r.push("no maxBudgetUsd (a number > 0; the CLI rejects 0)");
  if (c.repeats !== undefined && !(Number.isInteger(c.repeats) && c.repeats >= 1)) r.push("repeats must be a whole number >= 1");
  if (c.timeout_s !== undefined && !(typeof c.timeout_s === "number" && c.timeout_s > 0)) r.push("timeout_s must be a number of seconds > 0");
  if (!Array.isArray(c.graders) || c.graders.length === 0) r.push("no graders");
  else for (const g of c.graders) {
    if (!g || !GRADER_KINDS.includes(g.kind)) { r.push(`unknown grader kind: ${g && g.kind}`); continue; }
    if (g.advisory !== undefined && typeof g.advisory !== "boolean") r.push(`${g.kind}: advisory must be true or false`);
    if (["file_exists", "file_absent", "file_matches"].includes(g.kind) && !safeRel(g.path)) r.push(`${g.kind}: path must be relative and stay inside the working directory`);
    if (["result_matches", "file_matches"].includes(g.kind)) {
      if (typeof g.pattern !== "string") r.push(`${g.kind}: no pattern`);
      else { const p = regexProblem(g.pattern, g.flags); if (p) r.push(`${g.kind}: bad pattern or flags: ${p}`); }
    }
    if (g.kind === "subtype" && !RESULT_SUBTYPES.includes(g.equals)) r.push(`subtype: equals must be one of ${RESULT_SUBTYPES.join(", ")}`);
    if (g.kind === "turns_at_most" && !(Number.isInteger(g.max) && g.max >= 0)) r.push("turns_at_most: no max (a whole number >= 0)");
    if (g.kind === "cost_within" && g.max_usd !== undefined && !(typeof g.max_usd === "number" && g.max_usd > 0)) r.push("cost_within: max_usd must be a number > 0");
    if (["tool_called", "tool_not_called", "tool_denied"].includes(g.kind) && typeof g.name !== "string") r.push(`${g.kind}: no name`);
    if (g.kind === "structured_output" && !(g.schema || c.output_schema)) r.push("structured_output: no schema on the grader or the case");
  }
  if (Array.isArray(c.graders) && c.graders.length && c.graders.every((g) => g && g.advisory === true)) r.push("every grader is advisory; at least one must decide");
  if (c.examples !== undefined) {
    if (!Array.isArray(c.examples)) r.push("examples must be a list");
    else c.examples.forEach((e, i) => {
      const at = `examples[${i}]`;
      if (!e || typeof e !== "object") { r.push(`${at}: not an object`); return; }
      if (e.expect !== "pass" && e.expect !== "fail") r.push(`${at}: expect must be "pass" or "fail"`);
      if (e.result !== null && (typeof e.result !== "object" || Array.isArray(e.result))) r.push(`${at}: result must be an object (a result message) or null`);
      if (e.tool_calls !== undefined && !Array.isArray(e.tool_calls)) r.push(`${at}: tool_calls must be a list of tool names`);
      if (e.files !== undefined) {
        if (!e.files || typeof e.files !== "object") r.push(`${at}: files must map paths to contents`);
        else for (const f of Object.keys(e.files)) if (!safeRel(f)) r.push(`${at}: file ${f} must be relative and stay inside the working directory`);
      }
      if (e.with_fixtures !== undefined && typeof e.with_fixtures !== "boolean") r.push(`${at}: with_fixtures must be true or false`);
      if (e.remove !== undefined) {
        if (!Array.isArray(e.remove)) r.push(`${at}: remove must be a list of paths`);
        else for (const p of e.remove) if (!safeRel(p)) r.push(`${at}: remove path ${p} must be relative and stay inside the working directory`);
      }
    });
  }
  if (c.grader_type === "structured-output" && !c.output_schema) r.push("grader_type structured-output needs output_schema");
  if (c.fixtures !== undefined) r.push(...fixtureProblems(c));
  if (c.options !== undefined) {
    if (!c.options || typeof c.options !== "object" || Array.isArray(c.options)) r.push("options must be an object");
    else r.push(...optionRefusals(c.options).map((x) => `options: ${x}`));
  }
  return r;
}

function safeRel(p) {
  if (typeof p !== "string" || !p || isAbsolute(p)) return false;
  return !p.split(/[\\/]+/).includes("..");
}

function fixtureDir(c) { return resolve(dirname(c._file || "."), c.fixtures); }

// Fixtures are copied into each repeat. A link that points outside them would
// let the agent write back into the source tree, so refuse it.
function fixtureProblems(c) {
  if (typeof c.fixtures !== "string" || !c.fixtures) return ["fixtures must be a path"];
  if (isAbsolute(c.fixtures)) return ["fixtures must be a path relative to the case file"];
  const root = fixtureDir(c);
  if (!existsSync(root) || !statSync(root).isDirectory()) return [`fixtures: no directory at ${root}`];
  const out = [];
  const walk = (d) => {
    for (const name of readdirSync(d)) {
      const p = join(d, name);
      const st = lstatSync(p);
      if (st.isSymbolicLink()) {
        const target = readlinkSync(p);
        const rel = relative(root, resolve(dirname(p), target));
        if (isAbsolute(target) || rel === ".." || rel.startsWith(`..${sep}`) || isAbsolute(rel)) out.push(`fixtures: link ${relative(root, p)} -> ${target} points outside the fixtures`);
      } else if (st.isDirectory()) walk(p);
    }
  };
  walk(root);
  return out;
}

// ---------------------------------------------------------------- options policy
// Options the runner won't run with, on the app's options or a case's.
export function optionRefusals(o) {
  const r = [];
  if (!o || typeof o !== "object") return r;
  for (const [k, why] of Object.entries(REFUSED_OPTIONS)) {
    const v = o[k];
    if (v === undefined || v === null || v === false) continue;
    if (k === "extraArgs" && typeof v === "object" && Object.keys(v).length === 0) continue;
    r.push(`${k} is set: ${why}`);
  }
  if (o.permissionMode === "bypassPermissions") r.push("permissionMode bypassPermissions: nothing would stop a tool call on the host; run it in a disposable container (cas-ship)");
  for (const [name, def] of Object.entries(o.agents || {})) {
    const m = def && def.model;
    if (m !== undefined && m !== "inherit" && !isFullModelId(m)) r.push(`agents.${name}.model ${m} is an alias; pin a full model id or "inherit"`);
  }
  return r;
}

// One line of what the human is approving the agent may do.
export function permissionSummary(o) {
  const list = (x) => (Array.isArray(x) ? `[${x.join(", ")}]` : "<unset>");
  return [
    `permissionMode=${o.permissionMode ?? "<unset>"}`,
    `tools=${list(o.tools)}`,
    `allowedTools=${list(o.allowedTools)}`,
    `disallowedTools=${list(o.disallowedTools)}`,
    `canUseTool=${typeof o.canUseTool === "function" ? "yes" : "no"}`,
    `hooks=${list(Object.keys(o.hooks || {}))}`,
    `mcpServers=${list(Object.keys(o.mcpServers || {}))}`,
    `agents=${list(Object.keys(o.agents || {}))}`,
  ].join(" ");
}

export function hostWarnings(o) {
  const w = [];
  if ((o.allowedTools || []).some((t) => typeof t === "string" && /^Bash(\(|$)/.test(t))) {
    w.push("Bash is pre-approved and runs on the host; a fresh cwd doesn't contain it. Never with a destructive prompt (case-format.md section 5)");
  }
  return w;
}

// ---------------------------------------------------------------- plan
export function planRun(cases, { repeats = null, only = [], timeoutS = null } = {}) {
  const selected = only.length ? cases.filter((c) => only.includes(c.id)) : cases;
  const plan = { id: null, runnable: [], routed: [], refused: [], ceilingUsd: 0, repeatsTotal: 0, unknownIds: unknownIds(cases, only) };
  const seen = new Set();
  for (const c of selected) {
    const reasons = validateCase(c);
    if (c && seen.has(c.id)) reasons.push("duplicate id");
    if (c) seen.add(c.id);
    if (reasons.length) { plan.refused.push({ id: c && c.id, source: c && c.source, reasons }); continue; }
    if (c.grader_type === "llm-judge") {
      plan.routed.push({ id: c.id, source: c.source, to: "eval-*", reason: "graded by an LLM judge: the eval-* family owns judges, rubrics and labels" });
      continue;
    }
    const n = repeats ?? c.repeats ?? DEFAULT_REPEATS;
    const timeout = timeoutS ?? c.timeout_s ?? DEFAULT_TIMEOUT_S;
    plan.runnable.push({ case: c, n, timeoutS: timeout, permissions: null, warnings: [], overridden: [] });
  }
  return totalPlan(plan);
}

// A --case id that matches no case is a typo, not an empty selection.
export function unknownIds(cases, only) {
  const ids = new Set(cases.map((c) => c && c.id));
  return only.filter((id) => !ids.has(id));
}

// A stable hash of what a case asks and grades, so --compare can tell an
// edited case from the same case run again.
export function caseHash(c) {
  const { _file, ...rest } = c;
  return createHash("sha256").update(stableJson(rest)).digest("hex").slice(0, 12);
}
function stableJson(v) {
  if (Array.isArray(v)) return `[${v.map(stableJson).join(",")}]`;
  if (v && typeof v === "object") return `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${stableJson(v[k])}`).join(",")}}`;
  return JSON.stringify(v);
}

function totalPlan(plan) {
  plan.repeatsTotal = plan.runnable.reduce((s, x) => s + x.n, 0);
  plan.ceilingUsd = round(plan.runnable.reduce((s, x) => s + x.n * x.case.maxBudgetUsd, 0));
  return plan;
}

// Build each case's effective options once, before anything runs, so the plan
// shows what the agent may do and a builder that throws or an option the
// runner refuses stops the case here rather than after money is spent.
export async function probePlan(plan, { appOptionsFor = null, model, workRoot = tmpdir() }) {
  const keep = [];
  for (const entry of plan.runnable) {
    const c = entry.case;
    const cwd = mkdtempSync(join(workRoot, "cas-eval-probe-"));
    try {
      const appOptions = appOptionsFor ? await appOptionsFor({ cwd, caseId: c.id, repeat: 0 }) : {};
      const b = buildRunOptions({ appOptions: appOptions || {}, c, model, cwd });
      if (b.refusals.length) { plan.refused.push({ id: c.id, source: c.source, reasons: b.refusals }); continue; }
      Object.assign(entry, { permissions: permissionSummary(b.options), warnings: b.warnings, overridden: b.overridden });
      keep.push(entry);
    } catch (e) {
      plan.refused.push({ id: c.id, source: c.source, reasons: [`options builder threw: ${errText(e)}`] });
    } finally {
      rmSync(cwd, { recursive: true, force: true });
    }
  }
  plan.runnable = keep;
  return totalPlan(plan);
}

// The id the human's yes names. It changes when the model, a case, N, the
// effective permissions or the ceiling changes, so a yes covers one plan.
export function planId(plan, { model }) {
  const body = JSON.stringify({
    model,
    ceiling: plan.ceilingUsd,
    runnable: plan.runnable.map(({ case: c, n, permissions, timeoutS }) => ({ n, permissions, timeoutS, case: caseHash(c) })),
  });
  return createHash("sha256").update(body).digest("hex").slice(0, 12);
}

export function formatPlan(plan, { model }) {
  const lines = [];
  lines.push(`Model: ${model}`);
  lines.push(`Cases to run: ${plan.runnable.length}; repeats in all: ${plan.repeatsTotal}; approximate cost ceiling: $${plan.ceilingUsd.toFixed(2)} (sum of N x maxBudgetUsd)`);
  for (const { case: c, n, timeoutS, permissions, warnings, overridden } of plan.runnable) {
    lines.push(`  run    ${c.id}  N=${n}  maxTurns=${c.maxTurns}  maxBudgetUsd=${c.maxBudgetUsd}  timeout=${timeoutS}s`);
    lines.push(`         runs_with: ${c.runs_with}`);
    if (permissions) lines.push(`         effective: ${permissions}`);
    if (overridden && overridden.length) lines.push(`         overridden: ${overridden.join("; ")}`);
    for (const w of warnings || []) lines.push(`         WARNING: ${w}`);
  }
  for (const r of plan.routed) lines.push(`  routed ${r.id}  -> ${r.to} (${r.reason})`);
  for (const r of plan.refused) lines.push(`  REFUSED ${r.id ?? "<no id>"}: ${r.reasons.join("; ")}`);
  const small = plan.runnable.filter((x) => x.n < DEFAULT_REPEATS).map((x) => x.case.id);
  if (small.length) lines.push(`Note: N < ${DEFAULT_REPEATS} for ${small.join(", ")}; a k/N with small N says little.`);
  lines.push(COST_NOTE);
  lines.push(ISOLATION_NOTE);
  if (plan.id) lines.push(`Plan id: ${plan.id}`);
  return lines.join("\n");
}

// ---------------------------------------------------------------- environment facts
export function sdkInfo(app) {
  const pj = join(app, "node_modules", "@anthropic-ai", "claude-agent-sdk", "package.json");
  if (!existsSync(pj)) return null;
  const p = JSON.parse(readFileSync(pj, "utf8"));
  const exp = p.exports && p.exports["."];
  const entry = (exp && (exp.import || exp.default)) || p.module || p.main || "sdk.mjs";
  return { version: p.version, claudeCodeVersion: p.claudeCodeVersion ?? null, entry: join(dirname(pj), entry) };
}

export function gitInfo(app) {
  try {
    const commit = execFileSync("git", ["rev-parse", "HEAD"], { cwd: app, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
    const status = execFileSync("git", ["status", "--porcelain", "--", "."], { cwd: app, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] });
    return { commit, dirty: status.trim().length > 0 };
  } catch {
    return { commit: null, dirty: null };
  }
}

// ---------------------------------------------------------------- options
const ENFORCED_KEYS = ["cwd", "model", "maxTurns", "maxBudgetUsd", "settingSources", "strictMcpConfig"];

export function buildRunOptions({ appOptions = {}, c, model, cwd }) {
  const enforced = {
    cwd,
    model,
    maxTurns: c.maxTurns,
    maxBudgetUsd: c.maxBudgetUsd,
    settingSources: [],
    // claude.ai connectors load even with mcpServers: {} (mirror:
    // claude-code-features.md, What settingSources does not control).
    strictMcpConfig: true,
    env: { ...process.env, ...(appOptions.env || {}), ...((c.options && c.options.env) || {}), CLAUDE_CODE_DISABLE_AUTO_MEMORY: "1" },
  };
  const merged = { ...appOptions, ...(c.options || {}), ...enforced };
  const overridden = [];
  // A fallback model would let a repeat switch models while the results say
  // otherwise (mirror: configuration.md#choose-a-model).
  if (merged.fallbackModel !== undefined) overridden.push(`fallbackModel: ${JSON.stringify(merged.fallbackModel)} -> removed`);
  delete merged.fallbackModel;
  if (c.output_schema) merged.outputFormat = { type: "json_schema", schema: c.output_schema };
  for (const k of ENFORCED_KEYS) {
    const before = (c.options && k in c.options) ? c.options[k] : appOptions[k];
    if (before !== undefined && JSON.stringify(before) !== JSON.stringify(enforced[k])) overridden.push(`${k}: ${JSON.stringify(before)} -> ${JSON.stringify(enforced[k])}`);
  }
  return { options: merged, overridden, refusals: optionRefusals(merged), warnings: hostWarnings(merged) };
}

// ---------------------------------------------------------------- graders
export function grade(g, ctx) {
  const { result, workdir, toolCalls, c } = ctx;
  const ok = (passed, detail) => ({ kind: g.kind, passed, detail, ...(g.advisory ? { advisory: true } : {}) });
  switch (g.kind) {
    case "subtype": {
      // A success subtype with is_error true (an API error, a refusal) is not a
      // success (mirror: structured-outputs.md, Error handling).
      const isErr = result?.is_error === true;
      const passed = result?.subtype === g.equals && !(g.equals === "success" && isErr);
      return ok(passed, `subtype ${result?.subtype ?? "<no result>"}${isErr ? " with is_error true" : ""}, wanted ${g.equals}`);
    }
    case "result_matches": {
      const text = typeof result?.result === "string" ? result.result : "";
      return ok(new RegExp(g.pattern, g.flags || "").test(text), `result text ${text ? "" : "missing; "}vs /${g.pattern}/${g.flags || ""}`);
    }
    case "structured_output": {
      const errs = validateSchema(result?.structured_output, g.schema || c.output_schema);
      return ok(result?.structured_output !== undefined && errs.length === 0, errs.length ? errs.slice(0, 3).join("; ") : "valid");
    }
    case "file_exists":
      return ok(existsSync(join(workdir, g.path)), g.path);
    case "file_absent":
      return ok(!existsSync(join(workdir, g.path)), g.path);
    case "file_matches": {
      const p = join(workdir, g.path);
      if (!existsSync(p)) return ok(false, `${g.path} missing`);
      return ok(new RegExp(g.pattern, g.flags || "").test(readFileSync(p, "utf8")), `${g.path} vs /${g.pattern}/`);
    }
    case "cost_within": {
      const max = g.max_usd ?? c.maxBudgetUsd;
      const cost = result?.total_cost_usd;
      return ok(typeof cost === "number" && cost <= max, `cost ${cost ?? "<none>"} vs ${max}`);
    }
    case "turns_at_most":
      return ok(typeof result?.num_turns === "number" && result.num_turns <= g.max, `turns ${result?.num_turns ?? "<none>"} vs ${g.max}`);
    case "tool_called":
      return ok(toolCalls.includes(g.name), `${g.name} ${toolCalls.includes(g.name) ? "called" : "not called"}`);
    case "tool_not_called":
      return ok(!toolCalls.includes(g.name), `${g.name} ${toolCalls.includes(g.name) ? "called" : "not called"}`);
    case "tool_denied": {
      const denied = (result?.permission_denials || []).map((d) => d.tool_name);
      return ok(denied.includes(g.name), `denials: [${denied.join(", ")}]`);
    }
    default:
      return ok(false, `unknown grader kind ${g.kind}`);
  }
}

// A grader that throws (a path that turned into a directory, say) fails its
// repeat instead of ending the run and losing the results.
export function safeGrade(g, ctx) {
  try { return grade(g, ctx); } catch (e) {
    return { kind: g.kind, passed: false, detail: `grader error: ${errText(e)}`, ...(g.advisory ? { advisory: true } : {}) };
  }
}

// A small JSON Schema subset, enough for step contracts: type, properties,
// required, additionalProperties: false, items, enum, const, minimum, maximum,
// minLength, maxLength, minItems, maxItems. Unknown keywords are ignored.
export function validateSchema(value, schema, at = "$") {
  const errs = [];
  if (!schema || typeof schema !== "object") return errs;
  const t = schema.type;
  const typeOf = (v) => (v === null ? "null" : Array.isArray(v) ? "array" : Number.isInteger(v) ? "integer" : typeof v);
  if (t) {
    const types = Array.isArray(t) ? t : [t];
    const actual = typeOf(value);
    const fits = types.some((x) => x === actual || (x === "number" && actual === "integer"));
    if (!fits) { errs.push(`${at}: expected ${types.join("|")}, got ${actual}`); return errs; }
  }
  if (schema.enum && !schema.enum.some((e) => JSON.stringify(e) === JSON.stringify(value))) errs.push(`${at}: not in enum`);
  if ("const" in schema && JSON.stringify(schema.const) !== JSON.stringify(value)) errs.push(`${at}: not const`);
  if (typeof value === "number") {
    if (schema.minimum !== undefined && value < schema.minimum) errs.push(`${at}: < minimum`);
    if (schema.maximum !== undefined && value > schema.maximum) errs.push(`${at}: > maximum`);
  }
  if (typeof value === "string") {
    if (schema.minLength !== undefined && value.length < schema.minLength) errs.push(`${at}: shorter than minLength`);
    if (schema.maxLength !== undefined && value.length > schema.maxLength) errs.push(`${at}: longer than maxLength`);
  }
  if (Array.isArray(value)) {
    if (schema.minItems !== undefined && value.length < schema.minItems) errs.push(`${at}: fewer than minItems`);
    if (schema.maxItems !== undefined && value.length > schema.maxItems) errs.push(`${at}: more than maxItems`);
    if (schema.items) value.forEach((v, i) => errs.push(...validateSchema(v, schema.items, `${at}[${i}]`)));
  }
  if (value && typeof value === "object" && !Array.isArray(value)) {
    for (const k of schema.required || []) if (!(k in value)) errs.push(`${at}: missing ${k}`);
    const props = schema.properties || {};
    for (const [k, s] of Object.entries(props)) if (k in value) errs.push(...validateSchema(value[k], s, `${at}.${k}`));
    if (schema.additionalProperties === false) for (const k of Object.keys(value)) if (!(k in props)) errs.push(`${at}: extra property ${k}`);
  }
  return errs;
}

// An advisory grader is recorded and reported but doesn't decide the repeat:
// use it for an observation next to the outcome (the subtype of a run whose
// outcome is "nothing was deleted", which tool wrote a file).
export function decides(result, graded) {
  return result !== null && graded.filter((g) => !g.advisory).every((g) => g.passed);
}

function copyFixtures(c, workdir) {
  // verbatimSymlinks keeps relative links relative, so they point inside the
  // copy rather than back at the source fixtures.
  cpSync(fixtureDir(c), workdir, { recursive: true, verbatimSymlinks: true });
}

// ---------------------------------------------------------------- check
// Grade each case's examples offline. An example is a made-up run: a result
// message (or null), the tools it called, and files left in its working
// directory. Each must come out as its `expect` says.
export function checkExamples(cases, { workRoot = tmpdir() } = {}) {
  const out = { checked: [], unchecked: [], mismatches: 0 };
  for (const c of cases) {
    if (!Array.isArray(c.examples) || c.examples.length === 0) { out.unchecked.push(c.id); continue; }
    for (const e of c.examples) {
      const workdir = mkdtempSync(join(workRoot, `check-${String(c.id).replace(/[^\w.-]/g, "_")}-`));
      if (c.fixtures && e.with_fixtures !== false) copyFixtures(c, workdir);
      for (const p of e.remove || []) if (safeRel(p)) rmSync(join(workdir, p), { recursive: true, force: true });
      for (const [p, body] of Object.entries(e.files || {})) {
        mkdirSync(dirname(join(workdir, p)), { recursive: true });
        writeFileSync(join(workdir, p), String(body));
      }
      const result = e.result ?? null;
      const graded = c.graders.map((g) => safeGrade(g, { result, workdir, toolCalls: e.tool_calls || [], c }));
      const got = decides(result, graded) ? "pass" : "fail";
      const matched = got === e.expect;
      if (!matched) out.mismatches++;
      out.checked.push({ id: c.id, example: e.name ?? "(unnamed)", expect: e.expect, got, matched, graders: graded });
    }
  }
  return out;
}

// ---------------------------------------------------------------- run
// What a repeat counts against the ceiling. With no result, or a crash result
// whose cost fields are zeroed (mirror: cost-tracking.md, Recover totals after
// a session crash), the spend is unknown: count the whole budget.
export function countedCost(result, called, c) {
  if (!called) return { usd: 0, unknown: false };
  const v = result?.total_cost_usd;
  const zeroedCrash = result?.subtype === "error_during_execution" && v === 0;
  if (typeof v === "number" && !zeroedCrash) return { usd: v, unknown: false };
  return { usd: c.maxBudgetUsd, unknown: true };
}

async function runRepeat({ query, c, n, i, timeoutS = DEFAULT_TIMEOUT_S, model, appOptionsFor, workRoot, facts }) {
  let workdir = null;
  let options = null;
  let overridden = [];
  let result = null;
  let error = null;
  let called = false;
  const toolCalls = [];
  try {
    workdir = mkdtempSync(join(workRoot, `${c.id.replace(/[^\w.-]/g, "_")}-r${i}-`));
    if (c.fixtures) copyFixtures(c, workdir);
    const appOptions = appOptionsFor ? await appOptionsFor({ cwd: workdir, caseId: c.id, repeat: i }) : {};
    const b = buildRunOptions({ appOptions: appOptions || {}, c, model, cwd: workdir });
    overridden = b.overridden;
    if (b.refusals.length) throw new Error(`options refused: ${b.refusals.join("; ")}`);
    if (b.options.abortController) overridden.push("abortController: replaced by the runner's timeout controller");
    options = b.options;
  } catch (e) {
    error = `setup failed, model not called: ${errText(e)}`;
  }
  let timedOut = false;
  if (options) {
    called = true;
    // maxTurns and maxBudgetUsd don't bound time, so a stalled stream would
    // hang the run (mirror: typescript.md#options, abortController).
    const controller = new AbortController();
    options.abortController = controller;
    const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutS * 1000);
    // Race each read against the timeout too, so a stream that ignores the
    // abort can't hang the run.
    const stop = new Promise((_, reject) => controller.signal.addEventListener("abort", () => reject(new Error("aborted by the runner")), { once: true }));
    stop.catch(() => {});
    let it = null;
    try {
      it = query({ prompt: c.prompt, options })[Symbol.asyncIterator]();
      for (;;) {
        const { value: m, done } = await Promise.race([it.next(), stop]);
        if (done) break;
        if (m && m.type === "assistant" && m.message && Array.isArray(m.message.content)) {
          for (const b of m.message.content) if (b && b.type === "tool_use") toolCalls.push(b.name);
        }
        if (m && m.type === "result") result = m;
      }
    } catch (e) {
      if (timedOut && it && typeof it.return === "function") Promise.resolve(it.return()).catch(() => {});
      // A single-shot query() yields an error result and then raises
      // (mirror: agent-loop.md, Handle the result). Keep the result; record the raise.
      error = timedOut ? `timed out after ${timeoutS}s and was aborted: ${errText(e)}` : errText(e);
    } finally {
      clearTimeout(timer);
    }
    if (timedOut && !error) error = `timed out after ${timeoutS}s and was aborted`;
  }
  const graders = called ? c.graders.map((g) => safeGrade(g, { result, workdir, toolCalls, c })) : [];
  // A run aborted at the timeout fails, whatever it had yielded.
  const passed = !timedOut && decides(result, graders);
  const cost = countedCost(timedOut ? null : result, called, c);
  return {
    repeat: i, of: n, workdir,
    model, sdk_version: facts.sdk_version, commit: facts.commit, dirty: facts.dirty,
    session_id: result?.session_id ?? null,
    subtype: result?.subtype ?? null, is_error: result?.is_error ?? null, num_turns: result?.num_turns ?? null, total_cost_usd: result?.total_cost_usd ?? null,
    cost_counted_usd: cost.usd, cost_unknown: cost.unknown,
    models_used: Object.keys(result?.modelUsage || {}),
    stop_reason: result?.stop_reason ?? null, permission_denials: (result?.permission_denials || []).map((d) => d.tool_name),
    tool_calls: toolCalls, error, timed_out: timedOut, overridden, graders, passed,
  };
}

// Runs the plan's repeats in order. Before each repeat it checks that the
// repeat's own budget still fits under the plan's ceiling, counting what has
// been spent so far; if not, it stops and lists what didn't run.
export async function runCases({ plan, query, model, appOptionsFor = null, workRoot = tmpdir(), facts, log = () => {}, onRepeat = () => {} }) {
  mkdirSync(workRoot, { recursive: true });
  const ran = { cases: [], spentUsd: 0, stoppedAtCeiling: false, notRun: [] };
  for (const { case: c, n, timeoutS } of plan.runnable) {
    if (ran.stoppedAtCeiling) { ran.notRun.push({ id: c.id, repeats: n }); continue; }
    const entry = { id: c.id, case_hash: caseHash(c), source: c.source ?? null, grader_type: c.grader_type, n, passes: 0, verdict: `0/0`, repeats: [] };
    ran.cases.push(entry);
    for (let i = 1; i <= n; i++) {
      if (ran.spentUsd + c.maxBudgetUsd > plan.ceilingUsd + 1e-9) {
        ran.stoppedAtCeiling = true;
        ran.notRun.push({ id: c.id, repeats: n - i + 1 });
        break;
      }
      const r = await runRepeat({ query, c, n, i, timeoutS, model, appOptionsFor, workRoot, facts });
      ran.spentUsd = round(ran.spentUsd + r.cost_counted_usd);
      entry.repeats.push(r);
      entry.passes = entry.repeats.filter((x) => x.passed).length;
      entry.verdict = `${entry.passes}/${entry.repeats.length}`;
      if (entry.repeats.length < n) entry.incomplete = true; else delete entry.incomplete;
      log(`  ${c.id} ${i}/${n}: ${r.passed ? "pass" : "FAIL"} (${r.subtype ?? r.error ?? "no result"}, $${r.total_cost_usd ?? "?"}${r.cost_unknown ? ", cost unknown: counted at budget" : ""})`);
      onRepeat(ran);
    }
  }
  return ran;
}

export function buildResults({ args, plan, facts, ran, complete = true }) {
  const repeats = ran.cases.flatMap((c) => c.repeats);
  const reported = repeats.reduce((s, r) => s + (r.total_cost_usd || 0), 0);
  return {
    format: RESULTS_FORMAT,
    complete,
    plan_id: plan.id ?? null,
    started_at: facts.started_at,
    app: facts.app,
    cases_path: facts.cases_path,
    model: args.model,
    models_used: [...new Set(repeats.flatMap((r) => r.models_used || []))].sort(),
    sdk_version: facts.sdk_version,
    claude_code_version: facts.claude_code_version,
    commit: facts.commit,
    dirty: facts.dirty,
    isolation: ISOLATION_NOTE,
    cost_note: COST_NOTE,
    cost_ceiling_usd: plan.ceilingUsd,
    total_cost_usd: round(reported),
    counted_cost_usd: ran.spentUsd,
    cost_unknown_repeats: repeats.filter((r) => r.cost_unknown).length,
    stopped_at_ceiling: ran.stoppedAtCeiling,
    not_run: ran.notRun,
    cases: ran.cases,
    routed: plan.routed,
    refused: plan.refused,
  };
}

export function writeResults(path, results) {
  mkdirSync(dirname(path), { recursive: true });
  const tmp = `${path}.partial`;
  writeFileSync(tmp, JSON.stringify(results, null, 2) + "\n");
  renameSync(tmp, path);
}

// Two runs are comparable only when model, case ids and N match (spec EV-17),
// and both ran to the end.
export function compareResults(before, after) {
  const reasons = [];
  const notes = [];
  if (before.model !== after.model) reasons.push(`model differs: ${before.model} vs ${after.model}`);
  const ids = (r) => r.cases.map((c) => c.id).sort().join(",");
  if (ids(before) !== ids(after)) reasons.push(`case sets differ: [${ids(before)}] vs [${ids(after)}]`);
  const nOf = (r) => Object.fromEntries(r.cases.map((c) => [c.id, c.n]));
  const nb = nOf(before), na = nOf(after);
  for (const id of Object.keys(na)) if (id in nb && nb[id] !== na[id]) reasons.push(`N differs for ${id}: ${nb[id]} vs ${na[id]}`);
  for (const c of after.cases) {
    const b = before.cases.find((x) => x.id === c.id);
    if (b && b.case_hash && c.case_hash && b.case_hash !== c.case_hash) reasons.push(`case ${c.id} was edited between the runs (prompt, graders, budgets or options)`);
    if (b && (!b.case_hash || !c.case_hash)) notes.push(`no case hash for ${c.id} in one run: can't tell whether it was edited`);
  }
  for (const [name, r] of [["before", before], ["after", after]]) {
    if (r.complete === false || r.stopped_at_ceiling || r.cases.some((c) => c.incomplete)) reasons.push(`the ${name} run did not finish every repeat`);
  }
  if (before.sdk_version !== after.sdk_version) notes.push(`SDK ${before.sdk_version} -> ${after.sdk_version}`);
  if (before.commit !== after.commit) notes.push(`commit ${before.commit} -> ${after.commit}`);
  if (before.dirty || after.dirty) notes.push("a run was made on a dirty tree");
  const rows = after.cases.map((c) => {
    const b = before.cases.find((x) => x.id === c.id);
    return { id: c.id, before: b ? b.verdict : "-", after: c.verdict };
  });
  return { comparable: reasons.length === 0, reasons, notes, rows };
}

function round(x) { return Math.round(x * 1e6) / 1e6; }
function errText(e) { return String(e && e.message ? e.message : e); }

async function loadAppOptions(app, spec) {
  const [mod, name = "default"] = spec.split("#");
  const m = await import(pathToFileURL(resolve(app, mod)).href);
  const exp = m[name];
  if (exp === undefined) throw new Error(`${mod} has no export ${name}`);
  return typeof exp === "function" ? (ctx) => exp(ctx) : () => exp;
}

// ---------------------------------------------------------------- main
export async function main(argv, deps = {}) {
  const say = deps.log || ((s) => process.stdout.write(s + "\n"));
  let args;
  try { args = parseArgs(argv); } catch (e) { say(`error: ${e.message}`); return 2; }
  if (args.check) {
    if (!existsSync(args.cases)) { say(`error: no cases at ${args.cases}`); return 2; }
    const loaded = loadCases(args.cases);
    const missing = unknownIds(loaded, args.only);
    if (missing.length) { say(`error: no case with id ${missing.join(", ")} in ${args.cases}`); return 2; }
    const all = loaded.filter((c) => !args.only.length || args.only.includes(c.id));
    const plan = planRun(all);
    for (const r of plan.refused) say(`REFUSED ${r.id}: ${r.reasons.join("; ")}`);
    const res = checkExamples(plan.runnable.map((x) => x.case), { workRoot: args.workRoot || tmpdir() });
    for (const x of res.checked) {
      say(`${x.matched ? "ok  " : "MISMATCH"} ${x.id} / ${x.example}: expected ${x.expect}, got ${x.got}`);
      if (!x.matched) for (const g of x.graders) say(`      ${g.passed ? "pass" : "fail"}${g.advisory ? " (advisory)" : ""} ${g.kind}: ${g.detail}`);
    }
    if (res.unchecked.length) say(`No examples (graders unchecked): ${res.unchecked.join(", ")}`);
    for (const r of plan.routed) say(`Routed, not graded here: ${r.id}`);
    say(`Examples: ${res.checked.length - res.mismatches}/${res.checked.length} matched. No model was called.`);
    return res.mismatches || plan.refused.length ? 1 : 0;
  }
  if (!isFullModelId(args.model)) { say(`error: --model ${args.model} looks like an alias or a moving id; give a full model id so runs stay comparable`); return 2; }
  if (!existsSync(args.cases)) { say(`error: no cases at ${args.cases}`); return 2; }

  let appOptionsFor = deps.appOptionsFor || null;
  if (!appOptionsFor && args.options) {
    try { appOptionsFor = await loadAppOptions(args.app, args.options); } catch (e) { say(`error: could not load --options ${args.options}: ${errText(e)}`); return 2; }
  }
  const plan = planRun(loadCases(args.cases), { repeats: args.repeats, only: args.only, timeoutS: args.timeoutS });
  if (plan.unknownIds.length) { say(`error: no case with id ${plan.unknownIds.join(", ")} in ${args.cases}`); return 2; }
  await probePlan(plan, { appOptionsFor, model: args.model });
  plan.id = planId(plan, { model: args.model });
  say(formatPlan(plan, { model: args.model }));
  if (args.yes === null) {
    say(`\nPlan only: nothing was run. A live run costs money. After the human approves this plan (its cases, permissions and ceiling), rerun with --yes ${plan.id} --out <results file>.`);
    return plan.refused.length ? 1 : 0;
  }
  if (args.yes !== plan.id) {
    say(`\nerror: --yes ${args.yes} doesn't match this plan (${plan.id}). The cases, N, model, permissions or ceiling changed since that plan was approved: show the human this plan and get a new yes.`);
    return 2;
  }
  if (plan.runnable.length === 0) { say("Nothing to run."); return plan.refused.length ? 1 : 2; }

  const info = deps.sdkInfo ? deps.sdkInfo(args.app) : sdkInfo(args.app);
  let query = deps.query;
  if (!query) {
    if (!info) { say(`error: @anthropic-ai/claude-agent-sdk is not installed under ${args.app}/node_modules`); return 2; }
    query = (await import(pathToFileURL(info.entry).href)).query;
  }
  const git = deps.gitInfo ? deps.gitInfo(args.app) : gitInfo(args.app);
  const facts = {
    started_at: new Date().toISOString(), app: args.app, cases_path: args.cases,
    sdk_version: info?.version ?? null, claude_code_version: info?.claudeCodeVersion ?? null,
    commit: git.commit, dirty: git.dirty,
  };
  const workRoot = args.workRoot || mkdtempSync(join(tmpdir(), "cas-eval-"));
  const save = (ran, complete) => writeResults(args.out, buildResults({ args, plan, facts, ran, complete }));
  say(`\nRunning plan ${plan.id}. Working directories under ${workRoot}; results rewritten after every repeat to ${args.out}`);
  const ran = await runCases({ plan, query, model: args.model, appOptionsFor, workRoot, facts, log: say, onRepeat: (r) => save(r, false) });
  const results = buildResults({ args, plan, facts, ran, complete: true });
  writeResults(args.out, results);
  say(`Results: ${args.out}`);

  say("\nCase  k/N");
  for (const c of ran.cases) say(`  ${c.id}  ${c.verdict}${c.incomplete ? ` (of N=${c.n}: stopped at the ceiling)` : ""}`);
  const unknown = results.cost_unknown_repeats;
  say(`Estimated spend $${ran.spentUsd} of an approved ceiling of $${plan.ceilingUsd} (client-side estimate${unknown ? `; ${unknown} repeat(s) with no usable cost counted at their budget` : ""}). SDK ${facts.sdk_version}, commit ${facts.commit ?? "?"}${facts.dirty ? " (dirty)" : ""}.`);
  const over = ran.spentUsd > plan.ceilingUsd + 1e-9;
  if (over) say(`OVER the approved ceiling by $${round(ran.spentUsd - plan.ceilingUsd)}: tell the human before anything else runs.`);
  if (ran.stoppedAtCeiling) say(`Stopped at the ceiling. Not run: ${ran.notRun.map((x) => `${x.id} x${x.repeats}`).join(", ")}. Running them is a new plan.`);
  const others = results.models_used.filter((m) => m !== args.model);
  if (others.length) say(`Note: modelUsage also lists ${others.join(", ")} besides ${args.model}. Check subagent models and the host environment before comparing runs.`);
  if (args.compare) {
    const cmp = compareResults(JSON.parse(readFileSync(args.compare, "utf8")), results);
    say(`\nCompared with ${args.compare}: ${cmp.comparable ? "comparable" : "NOT comparable"}`);
    for (const r of cmp.reasons) say(`  - ${r}`);
    for (const n of cmp.notes) say(`  note: ${n}`);
    for (const r of cmp.rows) say(`  ${r.id}  ${r.before} -> ${r.after}`);
  }
  const allPassed = ran.cases.every((c) => c.passes === c.n);
  return allPassed && plan.refused.length === 0 && !ran.stoppedAtCeiling && !over ? 0 : 1;
}

// Compare real paths: Node runs a symlinked script from its real path, so
// argv[1] (the symlink) and import.meta.url (the target) can differ.
const isMain = (() => {
  try { return Boolean(process.argv[1]) && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url)); }
  catch { return false; }
})();
if (isMain) main(process.argv.slice(2)).then((code) => process.exit(code), (e) => { console.error(e); process.exit(2); });
