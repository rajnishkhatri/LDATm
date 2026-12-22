import fs from "node:fs";
import path from "node:path";

import type { HelperRunner } from "../../src/ports/helper-runner.js";
import { example } from "./contract.js";
import { fixtureDir } from "./run-fixtures.js";

/**
 * Stand-ins for the Python helpers the stage runner's three stage functions run (spec ldatm-stage-runner, AC-SR5; task
 * SR30). Two kinds, and neither starts a real helper, a device or a model:
 *
 * - `standInHelpers` is a helper runner in memory. It records each call with its whole argument list and its cap, and
 *   writes into the run folder what the real helper leaves there, so the routing function and the contract checker
 *   read a folder of real shape. It starts no process.
 * - `standInProcess` writes a small script that the real helper runner starts as a process, for the tests of the
 *   runner itself: the cap, the process group, the argument list.
 *
 * Every value written is made up, as in the fixture folders. Nothing here came from a run.
 */

/** The name a call is recorded under: the helper's subcommand, `schema_check`, or `replay` for the authored script. */
export type StandInName = "start" | "provision" | "review-status" | "replay" | "build" | "schema_check";

export interface HelperCall {
  name: string;
  helper: string;
  args: string[];
  capMs: number;
  /** The run folder the call names: `--run-dir`, or the folder that holds the script or the verdict. */
  runDir: string;
}

export interface HelperReply {
  exit?: number | null;
  stdout?: string;
  stderr?: string;
  fault?: "spawn" | "timeout" | "aborted";
}

/** What a stand-in does for one call. It may write files, and it may answer; no answer is exit 0. */
export type StandIn = (call: HelperCall) => HelperReply | void;

export interface StandIns {
  run: HelperRunner;
  calls: HelperCall[];
  /** The calls' names, in order. */
  names: () => string[];
  /** The calls that are device effects, in order: provisioning and the replay (AC-SR7.7). */
  effects: () => string[];
}

/** The two helper commands that do something to a device. */
export const DEVICE_EFFECTS: readonly string[] = ["provision", "replay"];

/** The value after a flag in an argument list. */
export function flagOf(args: readonly string[], name: string): string | undefined {
  const at = args.indexOf(name);
  return at === -1 ? undefined : args[at + 1];
}

function nameOf(helper: string, args: readonly string[]): string {
  if (path.isAbsolute(helper)) return "replay";
  if (helper === "schema_check.py") return "schema_check";
  return args[0] ?? "";
}

function runDirOf(helper: string, args: readonly string[]): string {
  if (path.isAbsolute(helper)) return path.dirname(helper);
  const named = flagOf(args, "--run-dir");
  if (named !== undefined) return named;
  const last = args.at(-1) ?? "";
  return path.isAbsolute(last) ? path.dirname(last) : "";
}

function readJson(file: string): Record<string, unknown> {
  return JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, unknown>;
}

function writeJson(file: string, value: unknown): void {
  fs.writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`);
}

/**
 * `start`, as the helper leaves it: a form's server on record, and the token the approval is bound to. `pid` is the
 * form's process: made up by default, where the test hands the intake stage whether it is alive (task SR73); a stand-in
 * in a process of its own names a process that stays up for the test, as the form's server would.
 */
export function serves(runDir: string, pid = 4242): void {
  writeJson(path.join(runDir, "server-state.json"), { url: "http://127.0.0.1:49200/", port: 49200, pid, run_dir: runDir });
  fs.copyFileSync(path.join(fixtureDir("ios-02-form-served"), "glance-csrf.token"), path.join(runDir, "glance-csrf.token"));
}

/**
 * What the person's approval through the form leaves: the intake, not provisioned yet, and its approval hash. The
 * files are the fixture folder's own, so the hash is the helper's and the approval is bound to the served token.
 */
export function approves(runDir: string, platform: "ios" | "android" = "ios"): void {
  const from = fixtureDir(`${platform}-03a-provision-pending`);
  for (const name of ["intake.json", "intake-approved.sha256", "glance-csrf.token"]) fs.copyFileSync(path.join(from, name), path.join(runDir, name));
}

const READY = { status: "ready", pins_verified: true, pin_deviations: [], session_boot_s: 6.8, session_id: "sess-1", notes: "", skill_tree: { head: "abc1234", dirty: false } };
const DEFERRED = { status: "deferred_android", pins_verified: false, pin_deviations: ["appium-uiautomator2-driver deferred in Phase 1"], session_boot_s: null, session_id: null, notes: "Android schema validated." };
const FAILED = { status: "failed", pins_verified: false, pin_deviations: [], session_boot_s: null, session_id: null, notes: "The device could not be reached." };

/** `provision`, as the helper leaves the intake: ready, or deferred for the platform the helper defers, or failed. */
export function provisions(runDir: string, how: "ok" | "failed" = "ok"): void {
  const file = path.join(runDir, "intake.json");
  const intake = readJson(file);
  const platform = (intake.target as { platform?: string } | undefined)?.platform;
  intake.provision = how === "failed" ? FAILED : platform === "android" ? DEFERRED : READY;
  writeJson(file, intake);
}

/** One replay row, as `report_build.py`'s selftest writes it. */
function replayRow(run: number, result: "pass" | "fail"): Record<string, unknown> {
  return {
    run,
    replay: true,
    duration_s: 10.0,
    result,
    cause_class: result === "fail" ? "app" : null,
    terminal_signal_defined: true,
    success_signal_observed: result === "pass",
    steps: [{ name: "s1", authored_rung: "id", resolving_rung: "id", amber: false }],
  };
}

/** The authored script, as it leaves the log: one row for each run asked for with `--runs`. */
export function replays(runDir: string, runs: number, result: "pass" | "fail" = "pass"): void {
  const rows = Array.from({ length: runs }, (_, at) => JSON.stringify(replayRow(at + 1, result)));
  fs.appendFileSync(path.join(runDir, "replay-log.jsonl"), rows.map((row) => `${row}\n`).join(""));
}

function replayRows(runDir: string): number {
  const file = path.join(runDir, "replay-log.jsonl");
  return fs.existsSync(file) ? fs.readFileSync(file, "utf8").split("\n").filter((line) => line.trim() !== "").length : 0;
}

/** `report_build.py build`, as it leaves the folder: the verdict pair, with the count of the log's rows. */
export function builds(runDir: string): void {
  const rows = replayRows(runDir);
  const base = readJson(path.join(fixtureDir(rows > 0 ? "ios-10-reported" : "ios-10-failed-reported"), "verdict.json"));
  const intake = readJson(path.join(runDir, "intake.json"));
  const verdict = { ...base, run_id: intake.run_id, run_profile: intake.run_profile, runs_executed: rows, ...(rows > 0 ? { pass_count: rows } : {}) };
  writeJson(path.join(runDir, "verdict.json"), verdict);
  fs.writeFileSync(path.join(runDir, "verdict.html"), "<!doctype html><title>Verdict</title>\n");
}

/** The person's decision in the Author's review form, as the form leaves it (the helpers' own name). */
export const REVIEW_DECISION_FILE = "review-decision.json";

/**
 * `review-status` of the Author's helper, as it leaves the folder (`author_observe_act.py`, `review_status`; task SR71).
 * A folder that is not awaiting review is refused, exit 2. With no decision it says `pending`, exit 0, and changes
 * nothing. An approval with no ledger is refused and changes nothing. An approval seals the run onto the ledger the
 * call names: the checker's own `authored` example is laid down beside the subjects' ledger folder and copied in, as
 * the scripted story's `finalize` does. A rejection ends the Author's state `attempted_and_failed`.
 */
export function reviewStatus(call: HelperCall): HelperReply {
  const metaFile = path.join(call.runDir, "author-meta.json");
  const meta = fs.existsSync(metaFile) ? readJson(metaFile) : {};
  if (meta.status !== "awaiting_review") return { exit: 2, stdout: JSON.stringify({ result: "refused", reason: "not_awaiting_review" }) };
  const decisionFile = path.join(call.runDir, REVIEW_DECISION_FILE);
  if (!fs.existsSync(decisionFile)) return { stdout: JSON.stringify({ status: "pending", url: null }) };
  const decision = readJson(decisionFile).decision;
  if (decision === "approve") {
    const ledger = flagOf(call.args, "--ledger");
    if (ledger === undefined || ledger === "") return { exit: 2, stdout: JSON.stringify({ result: "refused", reason: "ledger_missing", status: "awaiting_review" }) };
    const made = path.join(path.dirname(path.dirname(ledger)), "reviewed", path.basename(call.runDir));
    fs.mkdirSync(path.dirname(ledger), { recursive: true });
    example("authored", made, ledger);
    for (const name of fs.readdirSync(made)) if (name !== "test.md") fs.copyFileSync(path.join(made, name), path.join(call.runDir, name));
    return { stdout: JSON.stringify({ status: "authored", review: "approved" }) };
  }
  const reason = `review_rejected: ${String(readJson(decisionFile).reason ?? "made-up")}`;
  writeJson(metaFile, { ...meta, status: "attempted_and_failed", failure_reason: reason });
  return { stdout: JSON.stringify({ status: "attempted_and_failed", failure_reason: reason }) };
}

/** What each helper command leaves when it works. */
const WORKS: Record<StandInName, StandIn> = {
  start: (call) => serves(call.runDir),
  provision: (call) => provisions(call.runDir),
  "review-status": reviewStatus,
  replay: (call) => replays(call.runDir, Number(flagOf(call.args, "--runs") ?? "1")),
  build: (call) => builds(call.runDir),
  schema_check: () => ({ exit: 0, stdout: "OK verdict\n" }),
};

/**
 * A helper runner that starts no process. A call is recorded, then its stand-in runs: the one handed in under the
 * call's name, or the one that does what the real helper does when it works. A name with neither answers as a helper
 * that could not be started.
 */
export function standInHelpers(over: Partial<Record<string, StandIn>> = {}): StandIns {
  const calls: HelperCall[] = [];
  const run: HelperRunner = async (call) => {
    const recorded: HelperCall = { name: nameOf(call.helper, call.args), helper: call.helper, args: [...call.args], capMs: call.capMs, runDir: runDirOf(call.helper, call.args) };
    calls.push(recorded);
    const standIn = over[recorded.name] ?? (WORKS as Record<string, StandIn | undefined>)[recorded.name];
    if (standIn === undefined) return { exit: null, stdout: "", stderr: `no stand-in for ${recorded.name}`, fault: "spawn" };
    const reply = standIn(recorded) ?? {};
    const exit = reply.exit !== undefined ? reply.exit : reply.fault === undefined ? 0 : null;
    return { exit, stdout: reply.stdout ?? "", stderr: reply.stderr ?? "", ...(reply.fault !== undefined ? { fault: reply.fault } : {}) };
  };
  return { run, calls, names: () => calls.map((call) => call.name), effects: () => calls.map((call) => call.name).filter((name) => DEVICE_EFFECTS.includes(name)) };
}

/**
 * A script the real helper runner can start: written into `dir` under `name`, with `body` as its code. It is run by
 * the interpreter the test hands the runner, which is this process's own. `body` reads its arguments from
 * `process.argv.slice(2)`.
 */
export function standInProcess(dir: string, name: string, body: string): string {
  const file = path.join(dir, name);
  fs.writeFileSync(file, body);
  return file;
}

/** Whether a process id is still there. */
export function alive(pid: number): boolean {
  try {
    process.kill(pid, 0);
    return true;
  } catch (err) {
    // ESRCH: no such process. EPERM would mean it is there and another user's.
    return (err as { code?: string }).code === "EPERM";
  }
}

/** Waits until none of the process ids is there, at most `ms`. Returns the ones still there. */
export async function gone(pids: readonly number[], ms = 3_000): Promise<number[]> {
  const until = Date.now() + ms;
  let left = pids.filter(alive);
  while (left.length > 0 && Date.now() < until) {
    await new Promise((resolve) => setTimeout(resolve, 25));
    left = pids.filter(alive);
  }
  return left;
}

/** The time limit of a test that starts a stand-in process: a runner that never comes back fails the test in this time. */
export const PROCESS_TEST_MS = 30_000;

/** Ends what is left of the stand-in processes a test started, each with its group if it leads one. For a test's own clean-up. */
export function endAll(pids: readonly number[]): void {
  for (const pid of pids) {
    for (const target of [-pid, pid]) {
      try {
        process.kill(target, "SIGKILL");
      } catch {
        // ESRCH: gone already, or no group of that id. That is what the clean-up wants.
      }
    }
  }
}
