import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { argvPrefix } from "./binding.js";
import { writePlan, type PlanIntake, RUNGS } from "./plan-schema.js";

/** `signal` is the run's abort signal: aborting it kills a helper that is still running. */
export type ExecFileFn = (
  file: string,
  args: readonly string[],
  options: { shell: false; signal?: AbortSignal },
) => Promise<{ code: number; stdout: string; stderr: string }>;

export interface ToolIntake extends PlanIntake {
  target?: { login_profile?: string | null };
  credentials?: { keys_present?: string[] };
  test_source?: { path?: unknown };
}

export interface ToolContext {
  runDir: string;
  helpersDir: string;
  pythonCmd: string;
  appiumPython: string;
  modelId: string;
  /** AC-IB7.3: the provenance ledger, `<subjects_root>/ledger/authored.jsonl`, from the runner's arguments. */
  ledgerPath: string;
  intake: ToolIntake;
  execFile: ExecFileFn;
  signal?: AbortSignal;
  /** Resolved fixture page source. Absent on a live run. */
  fixtureSource?: string;
  /** sha256 of the fixture bytes the gate read. Set whenever fixtureSource is. */
  fixtureSha256?: string;
}

/** The four fields a fixture act may record. Never text, and never a key name. */
export interface FixtureAct {
  step_index: number;
  candidate_id: string;
  rung: string;
  gesture: string;
}

/** One accepted write_plan of a fixture run (CQ-AA15): its steps' candidate_ids, in order, and nothing else. */
export interface FixturePlan {
  candidate_ids: string[];
}

export interface ToolResult {
  exit_code: number;
  stdout: string;
  record?: unknown;
  error?: string;
  fixtureAct?: FixtureAct;
  fixturePlan?: FixturePlan;
}

export const TOOL_NAMES = ["observe", "act", "write_plan", "stamp", "lint", "finalize"] as const;
export type ToolName = (typeof TOOL_NAMES)[number];

export const TOOL_DESCRIPTIONS: Record<ToolName, string> = {
  observe:
    "Read the current screen for one step_index (integer >= 0). The result is the candidate table from that observe. Commit a candidate_id whose state at strongest_unique is unique.",
  act:
    "Perform exactly one gesture, tap, type, or scroll, on candidate_id at rung. Non-secret text goes in text. A secret is a key name in text_env, and that name must be one the intake already lists. A completion claim names both queries from that observe. A write claim with no check that ran is not_checked.",
  write_plan:
    "Write the plan. Each step has step_index, prose, candidate_id, and authored_rung. A step whose act departed its screen also has arrival_query. Do not include a selector. While a login profile is set, do not put a credential-screen step in the plan.",
  stamp: "Stamp the plan into the replay script. Pass no fields.",
  lint: "Lint the stamped plan. Pass no fields.",
  finalize: "Finish the run and write the measurement clocks. Pass no fields.",
};

const GESTURES = ["tap", "type", "scroll"] as const;
const STDOUT_LIMIT = 64 * 1024;

const ACT_VALUES: Array<[string, string]> = [
  ["step_index", "--step-index"],
  ["candidate_id", "--candidate-id"],
  ["rung", "--rung"],
  ["gesture", "--gesture"],
  ["text", "--text"],
  ["text_env", "--text-env"],
  ["finished_query", "--finished-query"],
  ["in_progress_query", "--in-progress-query"],
  ["expected_count", "--expected-count"],
  ["end_state_block_query", "--end-state-block-query"],
  ["server_check", "--server-check"],
];

const ACT_BOOLS = ["completion_claim", "write_claim"] as const;
const ACT_KEYS = new Set<string>([...ACT_VALUES.map(([key]) => key), ...ACT_BOOLS]);

export async function callTool(name: string, input: unknown, ctx: ToolContext): Promise<ToolResult> {
  if (!isRecord(input)) return refused(`${name} refused: input is not an object`);
  if (name === "observe") return observe(input, ctx);
  if (name === "act") return act(input, ctx);
  if (name === "write_plan") return plan(input, ctx);
  if (name === "stamp") {
    if (Object.keys(input).length > 0) return refused("stamp refused: it takes no fields");
    const noName = draftMeta(ctx);
    if (noName) return noName;
    return empty("stamp", "author_stamp.py", "python", input, ctx, profileFlag(ctx));
  }
  if (name === "lint") return empty("lint", "author_stamp.py", "python", input, ctx, []);
  if (name === "finalize") {
    return empty("finalize", "author_observe_act.py", "appium", input, ctx, [
      "--agent",
      "ldatm-app",
      "--model",
      ctx.modelId,
      "--ledger",
      ctx.ledgerPath,
    ]);
  }
  return refused(`${name} refused: not one of the six tools`);
}

async function observe(input: Record<string, unknown>, ctx: ToolContext): Promise<ToolResult> {
  const extra = Object.keys(input).filter((key) => key !== "step_index");
  if (extra.length > 0) return refused(`observe refused: field ${extra[0]} is not allowed`);
  if (!Number.isInteger(input.step_index) || (input.step_index as number) < 0) {
    return refused("observe refused: step_index must be an integer >= 0");
  }
  const args = ["observe", "--run-dir", ctx.runDir, "--step-index", String(input.step_index)];
  // The handler adds --xml. A model-sent xml is already refused above (AC-AA11.2).
  if (ctx.fixtureSource !== undefined) {
    assertFixtureUnchanged(ctx.fixtureSource, ctx.fixtureSha256);
    args.push("--xml", ctx.fixtureSource);
  }
  return runLogged("author_observe_act.py", "appium", args, ctx);
}

/**
 * AC-AA11.2: every observe shows the screen the gate checked. The helper reopens the path by name, so the
 * bytes are hashed again before each spawn. A change is a runner fault, so the run ends instead of observing
 * another screen.
 */
function assertFixtureUnchanged(fixtureSource: string, gated: string | undefined): void {
  if (gated === undefined) throw new Error("fixture source has no gate sha256; no helper was spawned");
  let now: string;
  try {
    now = createHash("sha256").update(fs.readFileSync(fixtureSource)).digest("hex");
  } catch (err) {
    const code = (err as NodeJS.ErrnoException).code ?? "read failed";
    throw new Error(`fixture source can't be read again (${code}); no helper was spawned`);
  }
  if (now !== gated) throw new Error("fixture source changed after the gate checked it; no helper was spawned");
}

async function act(input: Record<string, unknown>, ctx: ToolContext): Promise<ToolResult> {
  const extra = Object.keys(input).filter((key) => !ACT_KEYS.has(key));
  if (extra.length > 0) return refused(`act refused: field ${extra[0]} is not allowed`);
  if ("text" in input && "text_env" in input) {
    return refused("act refused: both text and text_env were set; pass only one");
  }
  if (!Number.isInteger(input.step_index) || (input.step_index as number) < 0) {
    return refused("act refused: step_index must be an integer >= 0");
  }
  if (typeof input.candidate_id !== "string" || input.candidate_id === "") {
    return refused("act refused: candidate_id is required");
  }
  if (typeof input.rung !== "string" || !RUNGS.includes(input.rung as (typeof RUNGS)[number])) {
    return refused("act refused: rung is not one of the five rungs");
  }
  if (typeof input.gesture !== "string" || !GESTURES.includes(input.gesture as (typeof GESTURES)[number])) {
    return refused("act refused: exactly one gesture (tap, type, or scroll) is required");
  }
  if ("text_env" in input) {
    if (typeof input.text_env !== "string" || input.text_env === "") {
      return refused("act refused: text_env must be a key name");
    }
    const keys = ctx.intake.credentials?.keys_present ?? [];
    if (!keys.includes(input.text_env)) {
      return refused(`act refused: text_env ${input.text_env} is not in credentials.keys_present; no helper was spawned`);
    }
    const notSecure = secureFieldRefusal(ctx.runDir, input.step_index as number, input.candidate_id);
    if (notSecure !== undefined) return refused(notSecure);
  }
  const flags: string[] = [];
  for (const [key, flag] of ACT_VALUES) {
    if (!(key in input)) continue;
    const value = input[key];
    // One argv item, `--flag=value`: argparse reads a separate item that starts with "-" as an option.
    if (typeof value === "string" || typeof value === "number") flags.push(`${flag}=${String(value)}`);
  }
  for (const key of ACT_BOOLS) {
    if (!(key in input)) continue;
    if (input[key] === true) flags.push(key === "completion_claim" ? "--completion-claim" : "--write-claim");
    else if (input[key] !== false) return refused(`act refused: ${key} must be boolean`);
  }
  // AC-AA11.3. The AC-AA8.1, AC-AA8.4 and AC-AA10.3 refusals above already ran. act would open a live session,
  // so a fixture run spawns nothing.
  if (ctx.fixtureSource !== undefined) {
    if (unrecordable(input.candidate_id as string, ctx)) {
      return refused("act refused: candidate_id reads as a secret or a key name, so a fixture run can't record it; no helper was spawned");
    }
    return {
      exit_code: 2,
      stdout: "",
      error: "act refused: this run has a recorded screen and no device; no helper was spawned",
      fixtureAct: fixtureAct(input),
    };
  }
  return runLogged("author_observe_act.py", "appium", ["act", "--run-dir", ctx.runDir, ...flags], ctx);
}

const SECURE_TEXT_FIELD = "XCUIElementTypeSecureTextField";

/**
 * AC-AA8.4: a key name is typed only into a candidate that the latest observe row of the step lists as a
 * secure text field. That is the row the helper resolves the candidate from (`_latest_observe`, then the
 * first `_candidate_by_id` match). A line that is not JSON refuses rather than being skipped, so an earlier
 * secure row can't stand in for an unreadable later one. Returns the refusal, or undefined to go on.
 */
function secureFieldRefusal(runDir: string, stepIndex: number, candidateId: string): string | undefined {
  let latest: Record<string, unknown> | undefined;
  for (const line of jsonlLines(path.join(runDir, "author-steps.jsonl"))) {
    let row: unknown;
    try {
      row = JSON.parse(line);
    } catch {
      return "act refused: author-steps.jsonl has a line that is not JSON, so the field type can't be checked; no helper was spawned";
    }
    if (isRecord(row) && row.phase === "observe" && row.step_index === stepIndex) latest = row;
  }
  if (latest === undefined) {
    return `act refused: text_env needs an observe of step ${stepIndex} first; no helper was spawned`;
  }
  const candidates = Array.isArray(latest.candidates) ? latest.candidates : [];
  const candidate = candidates.find((row) => isRecord(row) && row.candidate_id === candidateId);
  if (!isRecord(candidate)) {
    return `act refused: ${candidateId} is not in the latest observe of step ${stepIndex}; no helper was spawned`;
  }
  if (candidate.type !== SECURE_TEXT_FIELD) {
    return `act refused: text_env types only into a ${SECURE_TEXT_FIELD}, and ${candidateId} is ${String(candidate.type)}; no helper was spawned`;
  }
  return undefined;
}

async function plan(input: Record<string, unknown>, ctx: ToolContext): Promise<ToolResult> {
  const fixture = ctx.fixtureSource !== undefined;
  const steps = Array.isArray(input.steps) ? input.steps : [];
  if (fixture && steps.some((step) => isRecord(step) && typeof step.candidate_id === "string" && unrecordable(step.candidate_id, ctx))) {
    return refused("write_plan refused: a candidate_id reads as a secret or a key name, so a fixture run can't record it; no plan was written");
  }
  try {
    writePlan(ctx.runDir, input, ctx.intake);
  } catch (err) {
    return refused(err instanceof Error ? err.message : "write_plan refused");
  }
  if (!fixture) return { exit_code: 0, stdout: "" };
  // CQ-AA15: writePlan accepted the plan, so every step is a record with a candidate_id string.
  const candidateIds = steps.map((step) => (step as { candidate_id: string }).candidate_id);
  return { exit_code: 0, stdout: "", fixturePlan: { candidate_ids: candidateIds } };
}

// schema_check.py `_SECRET_ASSIGN` and `_ENV_ASSIGN`, the check the helper runs on every argv item.
const SECRET_ASSIGN = /\b(pass(word|wd)?|secret|token|api[_-]?key)\b\s*[:=]\s*\S+/i;
const ENV_ASSIGN = /\b[A-Z][A-Z0-9_]{2,}=\S/;

/**
 * AC-AA9.2 and AC-AA11.3: a fixture run copies candidate_id into agent-session.json, and no helper runs to
 * refuse it, so a value the secret-like check would refuse, or a key name, is not recorded.
 */
function unrecordable(candidateId: string, ctx: ToolContext): boolean {
  const keys = ctx.intake.credentials?.keys_present ?? [];
  return SECRET_ASSIGN.test(candidateId) || ENV_ASSIGN.test(candidateId) || keys.includes(candidateId);
}

async function empty(
  name: string,
  script: string,
  python: "python" | "appium",
  input: Record<string, unknown>,
  ctx: ToolContext,
  flags: string[],
): Promise<ToolResult> {
  if (Object.keys(input).length > 0) return refused(`${name} refused: it takes no fields`);
  const ran = await spawn(script, python, [name, "--run-dir", ctx.runDir, ...flags], ctx);
  return { exit_code: ran.code, stdout: capStdout(ran.stdout) };
}

/**
 * AC-AA4.5, AC-AA4.6 (CQ-AA17): stamp reads the script's file name from author-meta.json, and arm C's
 * model has no write tool, so the handler names the script after the intake's test file. An existing
 * author-meta.json is never changed. A write failure other than EEXIST throws: that is a runner fault.
 */
function draftMeta(ctx: ToolContext): ToolResult | undefined {
  const file = path.join(ctx.runDir, "author-meta.json");
  const source = ctx.intake.test_source?.path;
  const script = typeof source === "string" && source !== "" ? `${path.parse(source).name}.py` : "";
  // The helper's _script_name rule: a bare file name that ends .py and is not replay_runtime.py.
  const usable = script !== ".py" && script === path.basename(script) && script.toLowerCase() !== "replay_runtime.py";
  if (script === "" || !usable) {
    if (fs.existsSync(file)) return undefined;
    return refused("stamp refused: intake field test_source.path gives no usable script name; no helper was spawned");
  }
  try {
    fs.writeFileSync(file, `${JSON.stringify({ script_path: script, status: "draft" })}\n`, { flag: "wx" });
  } catch (err) {
    if ((err as NodeJS.ErrnoException).code !== "EEXIST") throw err;
  }
  return undefined;
}

function profileFlag(ctx: ToolContext): string[] {
  const profile = ctx.intake.target?.login_profile;
  if (typeof profile === "string" && profile !== "") return ["--profile", profile];
  return [];
}

async function runLogged(script: string, python: "python" | "appium", args: string[], ctx: ToolContext): Promise<ToolResult> {
  const file = path.join(ctx.runDir, "author-steps.jsonl");
  const before = jsonlLines(file).length;
  const ran = await spawn(script, python, args, ctx);
  const stdout = capStdout(ran.stdout);
  const lines = jsonlLines(file);
  if (lines.length === before) return { exit_code: ran.code, stdout };
  if (lines.length !== before + 1) {
    return {
      exit_code: ran.code === 0 ? 2 : ran.code,
      stdout,
      error: `expected one appended author-steps.jsonl line and found ${lines.length - before}; no line was guessed`,
    };
  }
  const line = lines[lines.length - 1] ?? "";
  if (Buffer.byteLength(line) > STDOUT_LIMIT) {
    return {
      exit_code: 2,
      stdout,
      error: `author-steps.jsonl line is ${Buffer.byteLength(line)} bytes, over the 64 KiB limit; the line was not returned and was not cut`,
    };
  }
  try {
    return { exit_code: ran.code, stdout, record: JSON.parse(line) as unknown };
  } catch (err) {
    return {
      exit_code: 2,
      stdout,
      error: `appended author-steps.jsonl line is not JSON (${err instanceof Error ? err.message : "parse failed"})`,
    };
  }
}

async function spawn(
  scriptName: string,
  which: "python" | "appium",
  args: string[],
  ctx: ToolContext,
): Promise<{ code: number; stdout: string; stderr: string }> {
  const prefix = argvPrefix(which === "appium" ? ctx.appiumPython : ctx.pythonCmd);
  const options = ctx.signal ? { shell: false as const, signal: ctx.signal } : { shell: false as const };
  return ctx.execFile(prefix[0], [...prefix.slice(1), path.join(ctx.helpersDir, scriptName), ...args], options);
}

function jsonlLines(file: string): string[] {
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, "utf8")
    .split("\n")
    .filter((line) => line.length > 0);
}

function capStdout(stdout: string): string {
  const bytes = Buffer.from(stdout);
  if (bytes.length <= STDOUT_LIMIT) return stdout;
  return bytes.subarray(0, STDOUT_LIMIT).toString("utf8");
}

function fixtureAct(input: Record<string, unknown>): FixtureAct {
  const stepIndex = input.step_index;
  const candidateId = input.candidate_id;
  const rung = input.rung;
  const gesture = input.gesture;
  if (!Number.isInteger(stepIndex) || (stepIndex as number) < 0) {
    throw new Error("fixture act step_index is not an integer >= 0");
  }
  if (typeof candidateId !== "string" || candidateId === "") throw new Error("fixture act candidate_id is empty");
  if (typeof rung !== "string" || rung === "") throw new Error("fixture act rung is empty");
  if (typeof gesture !== "string" || gesture === "") throw new Error("fixture act gesture is empty");
  return { step_index: stepIndex as number, candidate_id: candidateId, rung, gesture };
}

function refused(error: string): ToolResult {
  return { exit_code: 2, stdout: "", error };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
