// Tests for cas_eval_run.mjs. A stubbed query() stands in for the SDK, so no
// model is called and no API key is needed. Run: node --test cas_eval_run.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync, mkdirSync, existsSync, symlinkSync, readFileSync, readlinkSync } from "node:fs";
import { join, dirname } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import {
  validateCase, planRun, runCases, buildResults, compareResults, isFullModelId,
  validateSchema, main, checkExamples, DEFAULT_REPEATS, RESULTS_FORMAT,
  buildRunOptions, probePlan, planId, formatPlan, countedCost, caseHash,
} from "./cas_eval_run.mjs";

const base = (extra = {}) => ({
  id: "t1", source: { brief: "plan/x.brief.md", task: 1 }, prompt: "do it",
  grader_type: "code", graders: [{ kind: "subtype", equals: "success" }],
  maxTurns: 5, maxBudgetUsd: 0.25,
  runs_with: "case options only: no tools, default permission mode", ...extra,
});

// A stub that records the options it was called with and yields a result.
function stubQuery(make = () => ({ type: "result", subtype: "success", num_turns: 2, total_cost_usd: 0.01, result: "ok", permission_denials: [] })) {
  const calls = [];
  const query = ({ prompt, options }) => {
    calls.push({ prompt, options });
    const n = calls.length;
    return (async function* () {
      yield { type: "assistant", message: { content: [{ type: "tool_use", name: "Write", input: {} }] } };
      const m = make(n, options);
      if (m instanceof Error) throw m;
      yield m;
    })();
  };
  return { query, calls };
}
const facts = { sdk_version: "0.3.337", commit: "abc", dirty: false };
const work = () => mkdtempSync(join(tmpdir(), "cas-eval-test-"));

// ---- EV-4: refuse a case with no maxTurns or no maxBudgetUsd
test("EV-4: a case without maxTurns is refused", () => {
  const { maxTurns, ...c } = base();
  assert.match(validateCase(c).join(), /maxTurns/);
});
test("EV-4: a case without maxBudgetUsd, or with 0, is refused", () => {
  const { maxBudgetUsd, ...c } = base();
  assert.match(validateCase(c).join(), /maxBudgetUsd/);
  assert.match(validateCase(base({ maxBudgetUsd: 0 })).join(), /maxBudgetUsd/);
});
test("EV-4: refused cases never reach query()", async () => {
  const { maxTurns, ...bad } = base({ id: "bad" });
  const plan = planRun([bad, base({ id: "good" })]);
  assert.deepEqual(plan.refused.map((r) => r.id), ["bad"]);
  const { query, calls } = stubQuery();
  await runCases({ plan, query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  assert.ok(calls.every((c) => c.prompt === "do it"));
  assert.equal(calls.length, DEFAULT_REPEATS);
});

// ---- EV-2: llm-judge cases are routed, not run
test("EV-2: an llm-judge case is skipped and listed as routed", async () => {
  const plan = planRun([base({ id: "judge", grader_type: "llm-judge", graders: undefined, maxTurns: undefined }), base({ id: "code" })]);
  assert.deepEqual(plan.routed.map((r) => r.id), ["judge"]);
  assert.match(plan.routed[0].to, /eval-\*/);
  const { query, calls } = stubQuery();
  const { cases: ran } = await runCases({ plan, query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  assert.deepEqual(ran.map((c) => c.id), ["code"]);
  assert.equal(calls.length, DEFAULT_REPEATS);
});
test("EV-2: an unknown (for example model-graded) grader kind is refused", () => {
  assert.match(validateCase(base({ graders: [{ kind: "llm_rubric" }] })).join(), /unknown grader kind/);
});

// ---- EV-15: isolation options
test("EV-15: every repeat gets settingSources [], auto memory off, full model, caps and its own cwd", async () => {
  const plan = planRun([base({ options: { settingSources: ["project"], permissionMode: "dontAsk" } })]);
  const { query, calls } = stubQuery();
  const { cases: ran } = await runCases({ plan, query, model: "claude-sonnet-5-5", appOptionsFor: () => ({ model: "sonnet", allowedTools: ["Read"] }), workRoot: work(), facts });
  assert.equal(calls.length, 3);
  for (const { options } of calls) {
    assert.deepEqual(options.settingSources, []);
    assert.equal(options.env.CLAUDE_CODE_DISABLE_AUTO_MEMORY, "1");
    assert.ok(options.env.PATH, "inherited env is kept, since env replaces process.env");
    assert.equal(options.model, "claude-sonnet-5-5");
    assert.equal(options.maxTurns, 5);
    assert.equal(options.maxBudgetUsd, 0.25);
    assert.equal(options.permissionMode, "dontAsk", "the app's and case's other options are kept");
    assert.deepEqual(options.allowedTools, ["Read"]);
  }
  assert.equal(new Set(calls.map((c) => c.options.cwd)).size, 3, "a fresh working directory per repeat");
  const over = ran[0].repeats[0].overridden.join(" | ");
  assert.match(over, /settingSources/);
});
test("EV-15: aliases are not full model ids", () => {
  for (const a of ["sonnet", "opus", "haiku", "default", "fable", "opusplan"]) assert.equal(isFullModelId(a), false, a);
  for (const f of ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"]) assert.equal(isFullModelId(f), true, f);
});
test("EV-15: main refuses an alias before doing anything", async () => {
  const dir = work();
  writeFileSync(join(dir, "c.json"), JSON.stringify(base()));
  const out = [];
  const code = await main(["--app", dir, "--cases", join(dir, "c.json"), "--model", "sonnet", "--yes", "any", "--out", join(dir, "r.json")], { log: (s) => out.push(s), query: () => { throw new Error("must not run"); } });
  assert.equal(code, 2);
  assert.match(out.join("\n"), /alias/);
});
test("EV-15: fixtures are copied into each repeat's working directory", async () => {
  const dir = work();
  mkdirSync(join(dir, "fx"));
  writeFileSync(join(dir, "fx", "input.txt"), "hi");
  const c = { ...base({ fixtures: "fx", graders: [{ kind: "file_exists", path: "input.txt" }] }), _file: join(dir, "c.json") };
  const { query, calls } = stubQuery();
  const { cases: ran } = await runCases({ plan: planRun([c]), query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  assert.equal(ran[0].verdict, "3/3");
  assert.ok(existsSync(join(calls[0].options.cwd, "input.txt")));
});

// ---- EV-5 (script backstop): without --yes nothing runs, and the plan states the ceiling
test("EV-5: without --yes the plan is printed with cases, repeats and the ceiling, and query() is never called", async () => {
  const dir = work();
  writeFileSync(join(dir, "c.json"), JSON.stringify([base({ id: "a" }), base({ id: "b", repeats: 5, maxBudgetUsd: 0.1 })]));
  const out = [];
  const code = await main(["--app", dir, "--cases", join(dir, "c.json"), "--model", "claude-sonnet-5-5"], { log: (s) => out.push(s), query: () => { throw new Error("must not run"); } });
  assert.equal(code, 0);
  const text = out.join("\n");
  assert.match(text, /Cases to run: 2; repeats in all: 8; approximate cost ceiling: \$1\.25/);
  assert.match(text, /nothing was run/);
});

// ---- EV-16: N >= 3 by default, k/N reported
test("EV-16: default N is 3 and the verdict is k/N", async () => {
  const { query } = stubQuery((n) => ({ type: "result", subtype: n === 2 ? "error_max_turns" : "success", num_turns: 5, total_cost_usd: 0.02, permission_denials: [] }));
  const { cases: ran } = await runCases({ plan: planRun([base()]), query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  assert.equal(DEFAULT_REPEATS, 3);
  assert.equal(ran[0].n, 3);
  assert.equal(ran[0].verdict, "2/3");
});
test("a success subtype with is_error true fails the subtype grader", async () => {
  const { query } = stubQuery(() => ({ type: "result", subtype: "success", is_error: true, num_turns: 1, total_cost_usd: 0.01, permission_denials: [] }));
  const { cases: ran } = await runCases({ plan: planRun([base()]), query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  assert.equal(ran[0].verdict, "0/3");
  assert.equal(ran[0].repeats[0].is_error, true);
});
test("EV-16: --repeats (the human's setting) overrides the default", () => {
  assert.equal(planRun([base()], { repeats: 5 }).runnable[0].n, 5);
});
test("a raise after an error result keeps the result (single-shot query raises on caps)", async () => {
  const { query } = stubQuery(() => new Error("Reached maximum number of turns"));
  const { cases: ran } = await runCases({ plan: planRun([base()]), query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  assert.equal(ran[0].repeats[0].passed, false);
  assert.match(ran[0].repeats[0].error, /maximum number of turns/);
});

// ---- EV-17: fields per repeat and comparability
test("EV-17: each repeat records subtype, turns, cost, grader verdicts, model, SDK version, commit and dirty flag", async () => {
  const { query } = stubQuery();
  const plan = planRun([base()]);
  const { cases: ran } = await runCases({ plan, query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  const r = ran[0].repeats[0];
  for (const k of ["subtype", "num_turns", "total_cost_usd", "graders", "model", "sdk_version", "commit", "dirty"]) assert.ok(k in r, k);
  assert.equal(r.graders[0].passed, true);
  const results = buildResults({ args: { model: "claude-sonnet-5-5" }, plan, facts: { ...facts, started_at: "now" }, ran: { cases: ran, spentUsd: 0.03, stoppedAtCeiling: false, notRun: [] } });
  assert.equal(results.format, RESULTS_FORMAT);
  assert.equal(results.total_cost_usd, 0.03);
});
test("EV-17: runs with a different model, case set or N are reported as not comparable", () => {
  const mk = (model, cases, sdk = "0.3.337") => ({ model, sdk_version: sdk, commit: "a", dirty: false, cases: cases.map(([id, n, k]) => ({ id, n, verdict: `${k}/${n}` })) });
  assert.equal(compareResults(mk("m-1", [["a", 3, 3]]), mk("m-1", [["a", 3, 2]], "0.3.400")).comparable, true);
  const sdkNote = compareResults(mk("m-1", [["a", 3, 3]]), mk("m-1", [["a", 3, 2]], "0.3.400")).notes.join();
  assert.match(sdkNote, /SDK 0\.3\.337 -> 0\.3\.400/);
  assert.match(compareResults(mk("m-1", [["a", 3, 3]]), mk("m-2", [["a", 3, 3]])).reasons.join(), /model differs/);
  assert.match(compareResults(mk("m-1", [["a", 3, 3]]), mk("m-1", [["a", 3, 3], ["b", 3, 3]])).reasons.join(), /case sets differ/);
  assert.match(compareResults(mk("m-1", [["a", 3, 3]]), mk("m-1", [["a", 5, 5]])).reasons.join(), /N differs/);
});

// ---- graders
test("graders: structured output against the case schema", async () => {
  const schema = { type: "object", required: ["label"], properties: { label: { enum: ["bug", "question"] } }, additionalProperties: false };
  const c = base({ grader_type: "structured-output", output_schema: schema, graders: [{ kind: "structured_output" }] });
  const { query, calls } = stubQuery((n) => ({ type: "result", subtype: "success", num_turns: 1, total_cost_usd: 0.01, structured_output: n === 1 ? { label: "bug" } : { label: "other" }, permission_denials: [] }));
  const { cases: ran } = await runCases({ plan: planRun([c]), query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  assert.equal(ran[0].verdict, "1/3");
  assert.deepEqual(calls[0].options.outputFormat, { type: "json_schema", schema });
});
test("graders: paths that leave the working directory are refused", () => {
  assert.match(validateCase(base({ graders: [{ kind: "file_exists", path: "../x" }] })).join(), /inside the working directory/);
  assert.match(validateCase(base({ graders: [{ kind: "file_absent", path: "/etc/passwd" }] })).join(), /inside the working directory/);
});
test("graders: tool_denied, tool_not_called and cost_within", async () => {
  const c = base({ graders: [{ kind: "tool_denied", name: "Write" }, { kind: "tool_not_called", name: "Bash" }, { kind: "cost_within" }] });
  const { query } = stubQuery(() => ({ type: "result", subtype: "success", num_turns: 1, total_cost_usd: 0.3, permission_denials: [{ tool_name: "Write" }] }));
  const { cases: ran } = await runCases({ plan: planRun([c]), query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  const g = ran[0].repeats[0].graders;
  assert.deepEqual(g.map((x) => x.passed), [true, true, false]);
});
test("validateSchema: the documented subset", () => {
  assert.deepEqual(validateSchema({ a: 1 }, { type: "object", required: ["a"], properties: { a: { type: "integer", minimum: 0 } } }), []);
  assert.equal(validateSchema({ a: -1, b: 2 }, { type: "object", properties: { a: { minimum: 0 } }, additionalProperties: false }).length, 2);
  assert.equal(validateSchema(["x", 1], { type: "array", items: { type: "string" } }).length, 1);
});

// ---- advisory graders: recorded, reported, never deciding
test("an advisory grader is recorded but does not decide the repeat", async () => {
  const c = base({ id: "keep", graders: [
    { kind: "tool_not_called", name: "Bash" },
    { kind: "subtype", equals: "success", advisory: true },
  ] });
  const { query } = stubQuery(() => ({ type: "result", subtype: "error_max_turns", num_turns: 5, total_cost_usd: 0.02, permission_denials: [] }));
  const { cases: [r] } = await runCases({ plan: planRun([c], { repeats: 1 }), query, model: "claude-test-1", workRoot: work(), facts });
  assert.equal(r.passes, 1);
  const sub = r.repeats[0].graders.find((g) => g.kind === "subtype");
  assert.equal(sub.passed, false);
  assert.equal(sub.advisory, true);
});

test("a case whose graders are all advisory is refused", () => {
  assert.match(validateCase(base({ graders: [{ kind: "subtype", equals: "success", advisory: true }] })).join(), /at least one must decide/);
});

// ---- --check: examples are graded offline and must come out as expected
test("--check grades examples offline and reports a grader that decides wrongly", () => {
  const root = work();
  const good = base({ id: "bullets", graders: [{ kind: "file_matches", path: "notes/todo.md", pattern: "^(- .*\\n?){3}$" }], examples: [
    { name: "three bullets", expect: "pass", result: { type: "result", subtype: "success" }, files: { "notes/todo.md": "- a\n- b\n- c\n" } },
    { name: "four bullets", expect: "fail", result: { type: "result", subtype: "success" }, files: { "notes/todo.md": "- a\n- b\n- c\n- d\n" } },
    { name: "no file", expect: "fail", result: { type: "result", subtype: "success" } },
  ] });
  const weak = base({ id: "number", graders: [{ kind: "result_matches", pattern: "391" }], examples: [
    { name: "just the number", expect: "pass", result: { type: "result", subtype: "success", result: "391" } },
    { name: "a sentence", expect: "fail", result: { type: "result", subtype: "success", result: "17 * 23 = 391" } },
  ] });
  const res = checkExamples([good, weak, base({ id: "none" })], { workRoot: root });
  assert.equal(res.mismatches, 1);
  assert.deepEqual(res.checked.filter((x) => !x.matched).map((x) => x.example), ["a sentence"]);
  assert.deepEqual(res.unchecked, ["none"]);
});

test("--check needs no --app or --model, calls no query(), and exits 1 on a mismatch", async () => {
  const dir = work();
  writeFileSync(join(dir, "c.json"), JSON.stringify(base({ id: "n", graders: [{ kind: "result_matches", pattern: "391" }], examples: [
    { name: "sentence", expect: "fail", result: { type: "result", subtype: "success", result: "it is 391" } },
  ] })));
  const out = [];
  let called = false;
  const code = await main(["--check", "--cases", dir], { log: (s) => out.push(s), query: () => { called = true; } });
  assert.equal(code, 1);
  assert.equal(called, false);
  assert.match(out.join("\n"), /MISMATCH n \/ sentence: expected fail, got pass/);
});

test("examples with a bad shape are refused", () => {
  assert.match(validateCase(base({ examples: [{ expect: "maybe", result: {} }] })).join(), /expect must be/);
  assert.match(validateCase(base({ examples: [{ expect: "pass", result: {}, files: { "../x": "" } }] })).join(), /stay inside/);
});

// ---- started through a symlink (skills are often installed as links)
test("the script runs when started through a symlink", () => {
  const here = dirname(fileURLToPath(import.meta.url));
  const link = join(work(), "linked-run.mjs");
  symlinkSync(join(here, "cas_eval_run.mjs"), link);
  const r = spawnSync(process.execPath, [link], { encoding: "utf8" });
  assert.equal(r.status, 2, "no arguments must exit 2, not 0 with no output");
  assert.match(r.stdout + r.stderr, /--cases is required/);
});

test("a case without runs_with is refused, llm-judge cases included", () => {
  const { runs_with, ...c } = base();
  assert.match(validateCase(c).join(), /runs_with/);
  assert.match(validateCase({ ...c, grader_type: "llm-judge", graders: undefined }).join(), /runs_with/);
});

// ---- review fixes: approval is tied to the plan id
async function planIdOf(dir, extra = []) {
  const out = [];
  await main(["--app", dir, "--cases", join(dir, "c.json"), "--model", "claude-sonnet-5-5", ...extra], { log: (s) => out.push(s), query: () => { throw new Error("must not run"); } });
  return out.join("\n").match(/Plan id: (\w+)/)[1];
}
test("EV-5: --yes must name the printed plan id; a changed N or case is a new plan", async () => {
  const dir = work();
  writeFileSync(join(dir, "c.json"), JSON.stringify([base({ id: "a" })]));
  const id = await planIdOf(dir);
  assert.notEqual(await planIdOf(dir, ["--repeats", "5"]), id, "a bigger N changes the id");
  const out = [];
  let called = 0;
  const { query } = stubQuery();
  const q = (x) => { called++; return query(x); };
  const wrong = await main(["--app", dir, "--cases", join(dir, "c.json"), "--model", "claude-sonnet-5-5", "--repeats", "5", "--yes", id, "--out", join(dir, "r.json")], { log: (s) => out.push(s), query: q, gitInfo: () => ({ commit: "a", dirty: false }), sdkInfo: () => null });
  assert.equal(wrong, 2);
  assert.equal(called, 0);
  assert.match(out.join("\n"), /doesn't match this plan/);
  writeFileSync(join(dir, "c.json"), JSON.stringify([base({ id: "a", prompt: "something else" })]));
  assert.notEqual(await planIdOf(dir), id, "an edited case changes the id");
});
test("EV-5: --yes without a value or without --out is refused", async () => {
  const dir = work();
  writeFileSync(join(dir, "c.json"), JSON.stringify(base()));
  for (const extra of [["--yes"], ["--yes", "abc"], ["--yes", "--out", "x"]]) {
    const out = [];
    const code = await main(["--app", dir, "--cases", join(dir, "c.json"), "--model", "claude-sonnet-5-5", ...extra], { log: (s) => out.push(s), query: () => { throw new Error("must not run"); } });
    assert.equal(code, 2, extra.join(" "));
  }
});

// ---- review fixes: the ceiling is enforced, not just printed
test("EV-5: spend past the ceiling stops further repeats, is flagged, and exits 1", async () => {
  const dir = work();
  writeFileSync(join(dir, "c.json"), JSON.stringify([base({ id: "a", maxBudgetUsd: 0.1, graders: [{ kind: "file_absent", path: "x" }] }), base({ id: "b", maxBudgetUsd: 0.1 })]));
  const id = await planIdOf(dir);
  const { query, calls } = stubQuery(() => ({ type: "result", subtype: "error_max_budget_usd", num_turns: 3, total_cost_usd: 0.3, permission_denials: [] }));
  const out = [];
  const outFile = join(dir, "r.json");
  const code = await main(["--app", dir, "--cases", join(dir, "c.json"), "--model", "claude-sonnet-5-5", "--yes", id, "--out", outFile], { log: (s) => out.push(s), query, gitInfo: () => ({ commit: "a", dirty: false }), sdkInfo: () => null });
  assert.equal(code, 1);
  // ceiling 0.6; after 2 repeats 0.6 is spent, a third (budget 0.1) would pass it
  assert.equal(calls.length, 2);
  const text = out.join("\n");
  assert.match(text, /Stopped at the ceiling\. Not run: a x1, b x3/);
  const res = JSON.parse(readFileSync(outFile, "utf8"));
  assert.equal(res.complete, true);
  assert.equal(res.stopped_at_ceiling, true);
  assert.equal(res.counted_cost_usd, 0.6);
  assert.equal(res.cases[0].incomplete, true);
  assert.equal(res.cases[0].verdict, "2/2");
});
test("EV-5: a repeat that overshoots its own budget is reported as over the ceiling", async () => {
  const dir = work();
  writeFileSync(join(dir, "c.json"), JSON.stringify([base({ id: "a", repeats: 1, maxBudgetUsd: 0.1 })]));
  const id = await planIdOf(dir);
  const { query } = stubQuery(() => ({ type: "result", subtype: "error_max_budget_usd", num_turns: 3, total_cost_usd: 0.9, permission_denials: [] }));
  const out = [];
  const code = await main(["--app", dir, "--cases", join(dir, "c.json"), "--model", "claude-sonnet-5-5", "--yes", id, "--out", join(dir, "r.json")], { log: (s) => out.push(s), query, gitInfo: () => ({ commit: "a", dirty: false }), sdkInfo: () => null });
  assert.equal(code, 1);
  assert.match(out.join("\n"), /OVER the approved ceiling by \$0\.8/);
});
test("a repeat with no usable cost is counted at its full budget", () => {
  const c = base({ maxBudgetUsd: 0.4 });
  assert.deepEqual(countedCost(null, true, c), { usd: 0.4, unknown: true });
  assert.deepEqual(countedCost({ subtype: "error_during_execution", total_cost_usd: 0 }, true, c), { usd: 0.4, unknown: true });
  assert.deepEqual(countedCost({ subtype: "success", total_cost_usd: 0.05 }, true, c), { usd: 0.05, unknown: false });
  assert.deepEqual(countedCost(null, false, c), { usd: 0, unknown: false }, "a repeat that never called the model spent nothing");
});
test("the results file is rewritten after every repeat, marked incomplete until the end", async () => {
  const dir = work();
  const outFile = join(dir, "r.json");
  writeFileSync(join(dir, "c.json"), JSON.stringify([base({ id: "a" })]));
  const id = await planIdOf(dir);
  const seen = [];
  const { query } = stubQuery(() => {
    seen.push(existsSync(outFile) ? JSON.parse(readFileSync(outFile, "utf8")) : null);
    return { type: "result", subtype: "success", num_turns: 1, total_cost_usd: 0.01, permission_denials: [] };
  });
  await main(["--app", dir, "--cases", join(dir, "c.json"), "--model", "claude-sonnet-5-5", "--yes", id, "--out", outFile], { log: () => {}, query, gitInfo: () => ({ commit: "a", dirty: false }), sdkInfo: () => null });
  assert.equal(seen[0], null);
  assert.equal(seen[2].complete, false);
  assert.equal(seen[2].cases[0].repeats.length, 2);
  assert.equal(JSON.parse(readFileSync(outFile, "utf8")).complete, true);
});

// ---- review fixes: model and isolation can't be bypassed through options
test("EV-15: fallbackModel is removed, connectors are off, and both are listed as overridden", () => {
  const { options, overridden } = buildRunOptions({ appOptions: { fallbackModel: "sonnet", strictMcpConfig: false }, c: base(), model: "claude-sonnet-5-5", cwd: "/tmp/x" });
  assert.equal("fallbackModel" in options, false);
  assert.equal(options.strictMcpConfig, true);
  assert.match(overridden.join(" | "), /fallbackModel: "sonnet" -> removed/);
  assert.match(overridden.join(" | "), /strictMcpConfig/);
});
test("EV-15: session, settings, extra-args and bypass options are refused in a case", () => {
  for (const [k, v] of [["resume", "abc"], ["continue", true], ["settings", "/home/me/.claude/settings.json"], ["extraArgs", { foo: null }], ["sessionId", "u"], ["permissionMode", "bypassPermissions"]]) {
    assert.match(validateCase(base({ options: { [k]: v } })).join(), new RegExp(k), k);
  }
  assert.match(validateCase(base({ options: { agents: { helper: { description: "d", prompt: "p", model: "haiku" } } } })).join(), /agents\.helper\.model haiku is an alias/);
  assert.deepEqual(validateCase(base({ options: { continue: false, extraArgs: {}, agents: { h: { description: "d", prompt: "p", model: "inherit" } } } })), []);
});
test("EV-15: the app's own options are probed before the plan: refusals, a throwing builder, and the permissions shown", async () => {
  const plan = planRun([base({ id: "bypass" }), base({ id: "boom" }), base({ id: "bash" })]);
  const appOptionsFor = ({ caseId }) => {
    if (caseId === "boom") throw new Error("no config");
    if (caseId === "bypass") return { permissionMode: "bypassPermissions" };
    return { permissionMode: "dontAsk", allowedTools: ["Read", "Bash(npm test)"] };
  };
  await probePlan(plan, { appOptionsFor, model: "claude-sonnet-5-5" });
  assert.deepEqual(plan.runnable.map((x) => x.case.id), ["bash"]);
  assert.match(plan.refused.find((r) => r.id === "bypass").reasons.join(), /bypassPermissions/);
  assert.match(plan.refused.find((r) => r.id === "boom").reasons.join(), /options builder threw: no config/);
  assert.equal(plan.ceilingUsd, 0.75);
  plan.id = planId(plan, { model: "claude-sonnet-5-5" });
  const text = formatPlan(plan, { model: "claude-sonnet-5-5" });
  assert.match(text, /effective: permissionMode=dontAsk .*allowedTools=\[Read, Bash\(npm test\)\]/);
  assert.match(text, /WARNING: Bash is pre-approved and runs on the host/);
  assert.match(text, /runs_with: case options only/);
  assert.match(text, /Plan id: \w{12}/);
});
test("EV-15: -latest ids are not full model ids", () => {
  for (const m of ["claude-3-5-sonnet-latest", "claude-opus-4-latest"]) assert.equal(isFullModelId(m), false, m);
});
test("each repeat records its session id and the models modelUsage lists", async () => {
  const { query } = stubQuery(() => ({ type: "result", subtype: "success", session_id: "s-1", num_turns: 1, total_cost_usd: 0.01, permission_denials: [], modelUsage: { "claude-sonnet-5-5": {}, "claude-haiku-5-5": {} } }));
  const { cases: [r] } = await runCases({ plan: planRun([base()], { repeats: 1 }), query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  assert.equal(r.repeats[0].session_id, "s-1");
  assert.deepEqual(r.repeats[0].models_used, ["claude-sonnet-5-5", "claude-haiku-5-5"]);
});

// ---- review fixes: bad cases are refused before anything is spent
test("bad regexes, unknown subtypes, bad cost limits and bad remove paths are refused at validation", () => {
  assert.match(validateCase(base({ graders: [{ kind: "result_matches", pattern: "[" }] })).join(), /bad pattern/);
  assert.match(validateCase(base({ graders: [{ kind: "file_matches", path: "a", pattern: "x", flags: "zz" }] })).join(), /bad pattern or flags/);
  assert.match(validateCase(base({ graders: [{ kind: "subtype", equals: "error_max_budget" }] })).join(), /equals must be one of/);
  assert.match(validateCase(base({ graders: [{ kind: "subtype", equals: "success" }, { kind: "cost_within", max_usd: "lots" }] })).join(), /max_usd/);
  assert.match(validateCase(base({ examples: [{ expect: "fail", result: null, remove: ["../x"] }] })).join(), /remove path/);
});
test("fixtures that are missing, absolute or link outside themselves are refused", () => {
  const dir = work();
  const at = (extra) => ({ ...base(extra), _file: join(dir, "c.json") });
  assert.match(validateCase(at({ fixtures: "nope" })).join(), /no directory/);
  assert.match(validateCase(at({ fixtures: "/" })).join(), /relative to the case file/);
  mkdirSync(join(dir, "fx"));
  writeFileSync(join(dir, "fx", "real.txt"), "x");
  symlinkSync("real.txt", join(dir, "fx", "ok-link.txt"));
  assert.deepEqual(validateCase(at({ fixtures: "fx" })), []);
  symlinkSync("../c.json", join(dir, "fx", "out-link.txt"));
  assert.match(validateCase(at({ fixtures: "fx" })).join(), /out-link\.txt -> \.\.\/c\.json points outside/);
});
test("a relative link in the fixtures points inside the copy, so the agent can't write back into the source", async () => {
  const dir = work();
  mkdirSync(join(dir, "fx"));
  writeFileSync(join(dir, "fx", "real.txt"), "original");
  symlinkSync("real.txt", join(dir, "fx", "link.txt"));
  const c = { ...base({ fixtures: "fx", repeats: 1 }), _file: join(dir, "c.json") };
  const { query, calls } = stubQuery((n, options) => {
    writeFileSync(join(options.cwd, "link.txt"), "AGENT WROTE");
    return { type: "result", subtype: "success", num_turns: 1, total_cost_usd: 0.01, permission_denials: [] };
  });
  await runCases({ plan: planRun([c]), query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  assert.equal(readFileSync(join(dir, "fx", "real.txt"), "utf8"), "original");
  assert.equal(readlinkSync(join(calls[0].options.cwd, "link.txt")), "real.txt");
});
test("a setup failure or a grader that throws fails its repeat without ending the run", async () => {
  const c = base({ graders: [{ kind: "file_matches", path: "d", pattern: "x" }] });
  const { query, calls } = stubQuery((n, options) => {
    mkdirSync(join(options.cwd, "d")); // a directory where the grader expects a file
    return { type: "result", subtype: "success", num_turns: 1, total_cost_usd: 0.01, permission_denials: [] };
  });
  const appOptionsFor = ({ repeat }) => { if (repeat === 2) throw new Error("flaky builder"); return {}; };
  const ran = await runCases({ plan: planRun([c]), query, model: "claude-sonnet-5-5", appOptionsFor, workRoot: work(), facts });
  const [r1, r2, r3] = ran.cases[0].repeats;
  assert.equal(calls.length, 2, "repeat 2 never called the model");
  assert.match(r2.error, /setup failed, model not called: flaky builder/);
  assert.equal(r2.cost_counted_usd, 0);
  assert.match(r1.graders[0].detail, /grader error/);
  assert.equal(r3.passed, false);
});
test("EV-17: an incomplete run is not comparable", () => {
  const mk = (extra = {}) => ({ model: "m-1", sdk_version: "1", commit: "a", dirty: false, cases: [{ id: "a", n: 3, verdict: "3/3" }], ...extra });
  assert.match(compareResults(mk(), mk({ stopped_at_ceiling: true })).reasons.join(), /did not finish/);
  assert.match(compareResults(mk({ complete: false }), mk()).reasons.join(), /before run did not finish/);
});

// ---- second review round: time limit, typos, edited cases
test("a repeat that runs past its timeout is aborted, fails and is counted at its budget", async () => {
  let signal = null;
  const query = ({ options }) => {
    signal = options.abortController.signal;
    return (async function* () { await new Promise(() => {}); })(); // a stream that never ends and ignores the abort
  };
  const plan = planRun([base({ repeats: 1, timeout_s: 0.05 })]);
  assert.equal(plan.runnable[0].timeoutS, 0.05);
  const ran = await runCases({ plan, query, model: "claude-sonnet-5-5", workRoot: work(), facts });
  const r = ran.cases[0].repeats[0];
  assert.equal(signal.aborted, true, "the SDK's abortController was aborted");
  assert.equal(r.timed_out, true);
  assert.equal(r.passed, false);
  assert.match(r.error, /timed out after 0\.05s/);
  assert.equal(r.cost_counted_usd, 0.25);
});
test("--timeout overrides every case and is part of the plan id", async () => {
  assert.equal(planRun([base({ timeout_s: 30 })], { timeoutS: 60 }).runnable[0].timeoutS, 60);
  assert.equal(planRun([base()]).runnable[0].timeoutS, 900);
  assert.match(validateCase(base({ timeout_s: 0 })).join(), /timeout_s/);
  const dir = work();
  writeFileSync(join(dir, "c.json"), JSON.stringify([base()]));
  assert.notEqual(await planIdOf(dir), await planIdOf(dir, ["--timeout", "60"]));
});
test("a --case id that matches no case is an error, in plan mode and --check", async () => {
  const dir = work();
  writeFileSync(join(dir, "c.json"), JSON.stringify([base({ id: "real" })]));
  for (const argv of [["--app", dir, "--cases", dir, "--model", "claude-sonnet-5-5", "--case", "reel"], ["--check", "--cases", dir, "--case", "reel"]]) {
    const out = [];
    assert.equal(await main(argv, { log: (s) => out.push(s), query: () => { throw new Error("must not run"); } }), 2);
    assert.match(out.join("\n"), /no case with id reel/);
  }
});
test("EV-17: a case edited between runs makes the runs not comparable", () => {
  const a = base({ id: "a" });
  const edited = base({ id: "a", prompt: "something else" });
  assert.equal(caseHash(a), caseHash({ ...base({ id: "a" }), _file: "/elsewhere.json" }), "the file it came from doesn't count");
  assert.notEqual(caseHash(a), caseHash(edited));
  const mk = (c) => ({ model: "m-1", sdk_version: "1", commit: "a", dirty: false, cases: [{ id: "a", n: 3, verdict: "3/3", case_hash: caseHash(c) }] });
  assert.equal(compareResults(mk(a), mk(a)).comparable, true);
  assert.match(compareResults(mk(a), mk(edited)).reasons.join(), /case a was edited/);
});
test("examples: with_fixtures must be a boolean", () => {
  assert.match(validateCase(base({ examples: [{ expect: "pass", result: {}, with_fixtures: "no" }] })).join(), /with_fixtures/);
});
