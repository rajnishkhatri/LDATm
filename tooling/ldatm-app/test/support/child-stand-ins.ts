import fs from "node:fs";
import path from "node:path";

import type { AuthorArgs } from "../../src/args.js";
import type { HelperRunner } from "../../src/ports/helper-runner.js";
import type { StageOutcome } from "../../src/ports/stage.js";
import type { ContractCheck } from "../../src/stages/contract.js";
import { realCheck } from "./contract.js";
import { askOpens, flag, type FakeCall, type FakeReply } from "./fake-helpers.js";
import { fixtureScript, ledgerOf, scriptedSegment, storyHelpers } from "./scripted-run.js";
import { serves, standInHelpers } from "./stand-in-helpers.js";
import type { World } from "./world.js";

/**
 * What the two child processes of the stage runner's tests share: `whole-run-child.ts`, which runs one command
 * through the app's own composition root, and `runner-child.ts`, which composes the runner itself so that it can end
 * its process at a named point (task SR60). Both work on the same run folder in one test, so the stand-ins are written
 * once, here.
 *
 * Nothing here imports a module that imports the LangGraph adapter: a child loads that adapter only when the app, or
 * the child's own engine branch, does (AC-SR12.7).
 *
 * What is a stand-in, so that no device, no model and no network address is reached:
 * - the runner's helper commands (`preflight`, `start`, `provision`, the replay script, the report's two) write what
 *   the real helpers leave and start no process;
 * - the Author's helpers are fakes that keep what they know in the run folder, as the real ones do, so a new process
 *   finds it: an ask is answered when its answer file is there;
 * - the Author stage is the scripted loop over the hand-written story, built as `scriptedSegment` builds it.
 *
 * Every call of either kind of helper is appended to `calls.jsonl` in the bench folder, outside the run folder: that
 * file is the counting stand-in, and it counts across processes.
 */

/** Appends one line to a file of the bench folder. */
export type Note = (file: string, value: Record<string, unknown>) => void;

export function benchNotes(benchDir: string): Note {
  return (file, value) => fs.appendFileSync(path.join(benchDir, file), `${JSON.stringify(value)}\n`);
}

/**
 * The four tracing variables, written out here and not imported: the module that names them is the LangGraph
 * adapter's switch, and importing it would set them, which is the very thing a child reports (AC-SR12.7). The
 * whole-run test holds this list to the adapter's own.
 */
export const TRACING_NAMES: readonly string[] = ["LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING", "LANGCHAIN_TRACING"];

/** The four tracing variables as this process holds them now. */
export function tracingNow(): Record<string, string | null> {
  return Object.fromEntries(TRACING_NAMES.map((name) => [name, process.env[name] ?? null]));
}

/** The address the ask's stand-in form is said to be served at. */
export const ASK_URL = "http://127.0.0.1:49201/";

function writeJson(file: string, value: unknown): void {
  fs.writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`);
}

/** The Author's fake helpers over one run folder. What they know, they read from the folder. */
export function authorHelpers(box: World, note: Note): ReturnType<typeof storyHelpers> {
  const opens = askOpens();
  const helpers = storyHelpers(box, {
    // `ask-open`, as the form helper leaves it: the pause state, and the form's request, token and server files.
    "ask-open": (call: FakeCall): FakeReply => {
      const reply = opens(call);
      const asks = path.join(flag(call.args, "--run-dir") ?? "", "asks");
      fs.mkdirSync(asks, { recursive: true });
      writeJson(path.join(asks, "ask-0001.json"), { id: "ask-0001", turn: 1 });
      fs.writeFileSync(path.join(asks, "ask-0001.token"), "made-up-token\n");
      writeJson(path.join(asks, "ask-0001.server.json"), { url: ASK_URL, port: 49201, pid: 4243 });
      return reply;
    },
    // `ask-status`: by id, the ask is answered once the form's answer file is there, and pending until then.
    "ask-status": (call: FakeCall): FakeReply => {
      const id = flag(call.args, "--ask-id");
      if (id === undefined) return { code: 0, stdout: JSON.stringify({ status: "unasked" }) };
      const answered = fs.existsSync(path.join(flag(call.args, "--run-dir") ?? "", "asks", `${id}.answer.json`));
      return { code: 0, stdout: JSON.stringify({ status: answered ? "answered" : "pending", url: ASK_URL }) };
    },
  });
  const inner = helpers.execFile;
  helpers.execFile = async (file, args, options) => {
    const ran = await inner(file, args, options);
    note("calls.jsonl", { pid: process.pid, side: "author", name: helpers.calls.at(-1)?.sub ?? "" });
    return ran;
  };
  return helpers;
}

/**
 * `preflight`, as the helper leaves a new run folder: the folder and its preflight file. Written here and not taken
 * from the commands' bench, which imports both engines.
 */
export function preflights(runDir: string): void {
  fs.mkdirSync(runDir, { recursive: true });
  writeJson(path.join(runDir, "preflight.json"), { run_id: path.basename(runDir), run_dir: runDir });
}

/** The runner's helper commands, as stand-ins that start no process, each call counted. */
export function runnerHelpers(note: Note): HelperRunner {
  // The form's server stays up after `start` ends (AC-SR5.5): its process here is the test's own, which started this
  // one and outlives it, so a later command in another process finds the form live by signal 0 (task SR73).
  const standIns = standInHelpers({ start: (call) => serves(call.runDir, process.ppid) });
  return async (call, signal) => {
    if (call.args[0] === "preflight") {
      const root = flag(call.args, "--subjects-root") ?? "";
      preflights(path.join(root, "runs", flag(call.args, "--run-id") ?? "run-unnamed"));
      note("calls.jsonl", { pid: process.pid, side: "runner", name: "preflight", helper: call.helper, args: [...call.args] });
      return { exit: 0, stdout: "", stderr: "" };
    }
    const ran = await standIns.run(call, signal);
    const made = standIns.calls.at(-1);
    note("calls.jsonl", { pid: process.pid, side: "runner", name: made?.name ?? "", helper: made?.helper ?? "", args: made?.args ?? [] });
    return ran;
  };
}

/**
 * The Author stage as the scripted loop over the hand-written story, for the Author arguments of one stage call. It
 * may resume, which the command line refuses for the scripted loop (ADR 0028, rule 12). `check` is the contract check
 * the stage is handed: the helpers' real checker unless a child hands its own.
 */
export function scriptedAuthor(note: Note, check: () => ContractCheck = realCheck): (args: AuthorArgs) => (run: { runId: string; runDir: string }, signal: AbortSignal) => Promise<{ outcome: StageOutcome; exit: number }> {
  const script = fixtureScript("scripted-story.json");
  return (args) => {
    const box: World = { root: path.dirname(args.subjectsRoot), subjects: args.subjectsRoot, run: args.runDir, allowlist: path.join(path.dirname(args.subjectsRoot), "allowlist.txt") };
    const helpers = authorHelpers(box, note);
    return (_run, signal) => scriptedSegment(box, script, { mode: args.resume === true ? "resume" : "start", helpers, check: check(), ledger: ledgerOf(box), signal });
  };
}
