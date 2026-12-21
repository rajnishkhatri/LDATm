import fs from "node:fs";
import path from "node:path";

import { main, type StagePorts } from "../../src/cli.js";
import type { HelperRunner } from "../../src/ports/helper-runner.js";
import { thisProcess } from "../../src/runner/lock.js";
import { realCheck } from "./contract.js";
import { askOpens, flag, type FakeCall, type FakeReply } from "./fake-helpers.js";
import { APP_DIR, fixtureScript, ledgerOf, scriptedSegment, storyHelpers } from "./scripted-run.js";
import { standInHelpers } from "./stand-in-helpers.js";
import type { World } from "./world.js";

/**
 * One command of the stage runner in a process of its own, for the whole-run test (spec ldatm-stage-runner, AC-SR9.5,
 * FF-31.5; task SR56). The test starts this file once for each command, as a person's shell would start the app, so a
 * pause really ends a process and a resume really begins in a new one.
 *
 *   node whole-run-child.js <bench folder> <the clock, as an ISO time> run <command> …
 *
 * What is the app's own: `main` and all it composes, which is the command line, the command seam, the advance, the
 * lock, the stop watch, both engines, the checkpoint files, the routing, the wrapper, the events writer, the three
 * stage functions and the Author stage function with its driver, dispatcher and scripted loop. The contract check is
 * the helpers' real checker, which reads files only.
 *
 * What is a stand-in, so that no device, no model and no network address is reached:
 * - the runner's helper commands (`preflight`, `start`, `provision`, the replay script, the report's two) write what
 *   the real helpers leave and start no process;
 * - the Author's helpers are fakes that keep what they know in the run folder, as the real ones do, so a new process
 *   finds it: an ask is answered when its answer file is there;
 * - the Author stage is the scripted loop over the hand-written story, built as `scriptedSegment` builds it. It is
 *   handed to the composition root in place of the stage the flags build, because the command line refuses to resume
 *   the scripted loop (ADR 0028, rule 12). The hook is this file's, not `src/`'s: the root only takes a stage builder.
 * - the clock that names the run is the one the test hands over, so the run's id is the same every time.
 *
 * Every call of either kind of helper is appended to `calls.jsonl` in the bench folder, outside the run folder: that
 * file is the counting stand-in, and it counts across processes. When the command has ended, one more line goes to
 * `children.jsonl`: this process's id, its exit code and the four tracing variables as it leaves them.
 */

const [benchDir, clock, ...argv] = process.argv.slice(2);
if (benchDir === undefined || clock === undefined || Number.isNaN(Date.parse(clock))) {
  console.error("usage: whole-run-child.js <bench folder> <ISO time> run <command> …");
  process.exit(64);
}

function note(file: string, value: Record<string, unknown>): void {
  fs.appendFileSync(path.join(benchDir as string, file), `${JSON.stringify(value)}\n`);
}

/**
 * The four tracing variables, written out here and not imported: the module that names them is the LangGraph
 * adapter's switch, and importing it would set them, which is the very thing this process reports (AC-SR12.7). The
 * test holds this list to the adapter's own.
 */
const TRACING_NAMES: readonly string[] = ["LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING", "LANGCHAIN_TRACING"];

/** The address the ask's stand-in form is said to be served at. */
const ASK_URL = "http://127.0.0.1:49201/";

function writeJson(file: string, value: unknown): void {
  fs.writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`);
}

/** The Author's fake helpers over one run folder. What they know, they read from the folder. */
function authorHelpers(box: World): ReturnType<typeof storyHelpers> {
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
 * from the commands' bench, which imports both engines: this process must load the LangGraph adapter only when the
 * app itself does (AC-SR12.7).
 */
function preflights(runDir: string): void {
  fs.mkdirSync(runDir, { recursive: true });
  writeJson(path.join(runDir, "preflight.json"), { run_id: path.basename(runDir), run_dir: runDir });
}

/** The runner's helper commands, as stand-ins that start no process, each call counted. */
function runnerHelpers(): HelperRunner {
  const standIns = standInHelpers();
  return async (call, signal) => {
    if (call.args[0] === "preflight") {
      const root = flag(call.args, "--subjects-root") ?? "";
      preflights(path.join(root, "runs", flag(call.args, "--run-id") ?? "run-unnamed"));
      note("calls.jsonl", { pid: process.pid, side: "runner", name: "preflight" });
      return { exit: 0, stdout: "", stderr: "" };
    }
    const ran = await standIns.run(call, signal);
    note("calls.jsonl", { pid: process.pid, side: "runner", name: standIns.calls.at(-1)?.name ?? "" });
    return ran;
  };
}

const script = fixtureScript("scripted-story.json");
const stagePorts: StagePorts = {
  check: realCheck(),
  helpers: runnerHelpers(),
  process: { ...thisProcess(), now: () => Date.parse(clock) },
  authorStage: (args) => {
    const box: World = { root: path.dirname(args.subjectsRoot), subjects: args.subjectsRoot, run: args.runDir, allowlist: path.join(path.dirname(args.subjectsRoot), "allowlist.txt") };
    const helpers = authorHelpers(box);
    return (_run, signal) => scriptedSegment(box, script, { mode: args.resume === true ? "resume" : "start", helpers, check: realCheck(), ledger: ledgerOf(box), signal });
  },
};

const code = await main(argv, { appDir: APP_DIR }, stagePorts);
note("children.jsonl", { pid: process.pid, argv, exit: code, tracing: Object.fromEntries(TRACING_NAMES.map((name) => [name, process.env[name] ?? null])) });
process.exitCode = code;
