import { main, type StagePorts } from "../../src/cli.js";
import { thisProcess } from "../../src/runner/lock.js";
import { benchNotes, runnerHelpers, scriptedAuthor, tracingNow } from "./child-stand-ins.js";
import { realCheck } from "./contract.js";
import { APP_DIR } from "./scripted-run.js";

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
 *
 * The stand-ins themselves are in `child-stand-ins.ts`, which the chaos child `runner-child.ts` shares (task SR60).
 */

const [benchDir, clock, ...argv] = process.argv.slice(2);
if (benchDir === undefined || clock === undefined || Number.isNaN(Date.parse(clock))) {
  console.error("usage: whole-run-child.js <bench folder> <ISO time> run <command> …");
  process.exit(64);
}

const note = benchNotes(benchDir);
const stagePorts: StagePorts = {
  check: realCheck(),
  helpers: runnerHelpers(note),
  process: { ...thisProcess(), now: () => Date.parse(clock) },
  authorStage: scriptedAuthor(note),
};

const code = await main(argv, { appDir: APP_DIR }, stagePorts);
note("children.jsonl", { pid: process.pid, argv, exit: code, tracing: tracingNow() });
process.exitCode = code;
