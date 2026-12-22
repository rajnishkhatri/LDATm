import fs from "node:fs";
import path from "node:path";

import { checkpointFiles } from "../../src/adapters/checkpoint-file/files.js";
import { EventsWriter } from "../../src/adapters/events-file/writer.js";
import { plainLoop } from "../../src/adapters/plain-loop/engine.js";
import { parseRunArgs, type AuthorArgs } from "../../src/args.js";
import type { CheckpointFiles } from "../../src/ports/checkpoint.js";
import type { StageEngine } from "../../src/ports/engine.js";
import type { EngineName, RunOptions, RunnerStage } from "../../src/ports/run-commands.js";
import type { StageFn, StageOutcome } from "../../src/ports/stage.js";
import { engineNamed, exitCodeOf, runCommands, type RunnerParts } from "../../src/runner/commands.js";
import { thisProcess } from "../../src/runner/lock.js";
import { authorFilesOf, openPause, routing } from "../../src/runner/route.js";
import { intakeStage } from "../../src/runner/stages/intake.js";
import { replayStage } from "../../src/runner/stages/replay.js";
import { reportStage } from "../../src/runner/stages/report.js";
import { thisStopWatch } from "../../src/runner/stop.js";
import { contracting, selfContracted } from "../../src/runner/with-contract.js";
import type { ContractCheck } from "../../src/stages/contract.js";
import { CHECKPOINT_FOLDER } from "../../src/wire/limits.js";
import type { ChaosPlan, ChaosPoint } from "./chaos.js";
import { benchNotes, runnerHelpers, scriptedAuthor, tracingNow } from "./child-stand-ins.js";
import { HELPERS_DIR, realCheck } from "./contract.js";

/**
 * One advance of the stage runner in a process of its own, which can end that process at a named point (spec
 * ldatm-stage-runner, AC-SR7.7 and DR-SR7; task SR60). The chaos tests start this file for the advance that is to
 * die, and the app's own command (`whole-run-child.js`) for the resume that follows.
 *
 *   node runner-child.js <bench folder> <the clock, as an ISO time> <the plan, as JSON> run start|resume …
 *
 * **Where the hook is.** In this file's own composition, and nowhere under `src/`. The app's composition root takes
 * no checkpoint store and no stage function from a caller, so this file composes the runner itself, at the command
 * seam (`runCommands(parts)`), from the same parts the root uses: the routing function over the contract table's
 * list, `openPause`, the two engines, the wrapper, the events writer, the three stage functions, the checkpoint
 * files, the lock and the stop watch. A test holds this composition to the app's: with no point named, a whole run
 * through this file gives the golden file's rows. The stand-ins are the ones `whole-run-child.js` uses.
 *
 * **What ends the process.** `SIGKILL`, sent by the process to itself, so nothing it holds is released: no end row is
 * written, the lock stays, and no `finally` runs. Before it, one line goes to `chaos.jsonl` in the bench folder.
 *
 * **The points** (`ChaosPoint.at`), each for the stage and the outcome the plan names:
 * - `returned`: DR-SR7's point 1. The stage function has returned, and neither the exit check nor `stage_ended` has
 *   happened. For intake, replay and report the stage function itself is wrapped. The Author stage wraps itself, so
 *   its point is the first thing after its loop returns: the exit check it asks for.
 * - `ended`: the plain loop's one point for 2 and 3. The wrapped stage function has returned, so `stage_ended` is
 *   written, and nothing else has happened.
 * - `before-write`: point 2 for an engine that keeps a checkpoint. `stage_ended` is written, and the engine's next
 *   write to the checkpoint store has been asked for and not done.
 * - `after-checkpoint`: point 3. The checkpoint that follows the stage's node is on disk, and no later stage has been
 *   asked for an entry check.
 * - `before-interrupt`: point 4. The stage's `paused` row and end row are written, and the wait node's interrupt has
 *   been handed to the store and not written.
 * - `mid-write`: point 5. The first store write after the stage ended is cut, or the first of the kind `file` names:
 *   `temporary` leaves half of it in the store's own temporary file and no target, and `cut` leaves half of it as
 *   the target.
 *
 * The plan may also name a test double in place of the engine (`engine`), for the red case: see `trusting-engine.ts`.
 */

const [benchDir, clock, planText, first, ...rest] = process.argv.slice(2);
if (benchDir === undefined || clock === undefined || Number.isNaN(Date.parse(clock)) || planText === undefined || first !== "run") {
  console.error("usage: runner-child.js <bench folder> <ISO time> <plan JSON> run start|resume …");
  process.exit(64);
}
const plan = JSON.parse(planText) as ChaosPlan;
const chaos: ChaosPoint | null = plan.chaos ?? null;
const note = benchNotes(benchDir);

/** Whether the stage the plan names has ended with the outcome it names, in this process. */
let armed = false;
/** The store writes done since then, by name. */
const written: string[] = [];

/** Ends this process, now, with nothing released. */
function die(where: string): never {
  note("chaos.jsonl", { pid: process.pid, ...chaos, where, written });
  process.kill(process.pid, "SIGKILL");
  // Nothing more of this process's code may run while the signal is on its way.
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0);
  throw new Error("the process outlived its own SIGKILL");
}

const named = (stage: string, outcome: string): boolean => chaos !== null && chaos.after === stage && (chaos.outcome === undefined || chaos.outcome === outcome);

/** Around a stage function, inside the wrapper: point 1 for the three stages the runner's wrapper records. */
function returning(stage: RunnerStage, fn: StageFn): StageFn {
  return async (run, signal) => {
    const out = await fn(run, signal);
    if (chaos?.at === "returned" && named(stage, out.outcome)) die(`the ${stage} stage function returned ${out.outcome}`);
    return out;
  };
}

/** Around a wrapped stage function: its end row is written when it returns. */
function ending(stage: RunnerStage, contracted: StageFn): StageFn {
  return selfContracted(async (run, signal) => {
    const out: StageOutcome = await contracted(run, signal);
    if (named(stage, out.outcome)) {
      if (chaos?.at === "ended") die(`the ${stage} stage ended ${out.outcome}`);
      armed = true;
    }
    return out;
  });
}

/** Whether a value handed to the store holds the wait node's interrupt. */
function carriesInterrupt(value: unknown): boolean {
  const writes = (value as { writes?: Array<{ channel?: unknown }> } | null)?.writes;
  return Array.isArray(writes) && writes.some((write) => write.channel === "__interrupt__");
}

/** The checkpoint store, with the four points that are a write of it. */
function dyingStore(inner: CheckpointFiles, runDir: string): CheckpointFiles {
  return {
    read: (name) => inner.read(name),
    names: () => inner.names(),
    discard: () => inner.discard(),
    write(name, value) {
      if (armed && chaos !== null) {
        if (chaos.at === "before-write") die(`before the write of ${name}`);
        if (chaos.at === "before-interrupt" && carriesInterrupt(value)) die(`before the interrupt's write, ${name}`);
        if (chaos.at === "mid-write" && (chaos.file === undefined || name.startsWith(`${chaos.file}-`))) {
          // What a write that was cut in the middle leaves: half of the text, in the store's temporary file or, for
          // a file system that lost the rest, in the target itself.
          const folder = path.join(runDir, CHECKPOINT_FOLDER);
          fs.mkdirSync(folder, { recursive: true });
          const text = JSON.stringify(value);
          const target = path.join(folder, name);
          fs.writeFileSync(chaos.variant === "cut" ? target : `${target}.${process.pid}.tmp`, text.slice(0, Math.floor(text.length / 2)));
          die(`in the middle of the write of ${name} (${chaos.variant ?? "temporary"})`);
        }
      }
      inner.write(name, value);
      if (armed) written.push(name);
      if (armed && chaos?.at === "after-checkpoint" && name.startsWith("cp-")) die(`after the write of ${name}`);
    },
  };
}

/** The contract check: the helpers' real checker, with the Author stage's point 1 before its exit check. */
function check(): ContractCheck {
  const real = realCheck();
  return async (request) => {
    if (chaos?.at === "returned" && (request.stage ?? "author") === "author" && request.side === "exit" && named("author", request.claimed ?? "")) die(`the Author's loop returned ${String(request.claimed)}`);
    return real(request);
  };
}

const ROUTING = routing(authorFilesOf(path.join(HELPERS_DIR, "schemas", "stage-contract.json")));
const helpers = runnerHelpers(note);
const buildAuthor = scriptedAuthor(note, check);

/** The parts of the command seam, as the composition root makes them, with this file's points in three of them. */
const parts: RunnerParts = {
  route: ROUTING.routeOf,
  openPause,
  engine: async (name: EngineName): Promise<StageEngine> => {
    if (plan.engine !== undefined) {
      const { trustingEngine } = await import("./trusting-engine.js");
      return trustingEngine({ nodeAsksRoute: plan.engine === "trusting-asking" });
    }
    if (name === "langgraph") {
      // As in the root: the adapter is loaded only when its engine is asked for.
      const { langGraphEngine } = await import("../../src/adapters/langgraph/engine.js");
      return langGraphEngine();
    }
    return plainLoop();
  },
  stages: (_run, options: RunOptions) => {
    const modeOf = (runDir: string): "start" | "resume" => ROUTING.routeOf(runDir).mode ?? "start";
    const { withContract } = contracting({
      check: check(),
      mode: modeOf,
      openEvents: (one, stage) => new EventsWriter({ runDir: one.runDir, runId: one.runId, stage }),
      openPause,
      ledger: path.join(options.subjectsRoot, "ledger", "authored.jsonl"),
    });
    const author = selfContracted(async (one, signal) => {
      const args: AuthorArgs = { runDir: one.runDir, subjectsRoot: options.subjectsRoot, ...options.author, ...(modeOf(one.runDir) === "resume" ? { resume: true } : {}) };
      return (await buildAuthor(args)(one, signal)).outcome;
    });
    const wrapped = (stage: Exclude<RunnerStage, "author">, fn: StageFn): StageFn => ending(stage, withContract(stage, returning(stage, fn)));
    return {
      intake: wrapped("intake", intakeStage({ helpers, subjectsRoot: options.subjectsRoot, alive: thisProcess().alive })),
      author: ending("author", author),
      replay: wrapped("replay", replayStage({ helpers, subjectsRoot: options.subjectsRoot })),
      report: wrapped("report", reportStage({ helpers, subjectsRoot: options.subjectsRoot })),
    } satisfies Record<RunnerStage, StageFn>;
  },
  checkpoints: (run) => dyingStore(checkpointFiles(run), run.runDir),
  helpers,
  process: { ...thisProcess(), now: () => Date.parse(clock) },
  stopWatch: thisStopWatch(),
  sleep: (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
};

const args = parseRunArgs(rest);
if (args.command !== "start" && args.command !== "resume") {
  console.error("runner-child.js advances a run: run start or run resume");
  process.exit(64);
}
const engine = engineNamed(args.options.engine);
if (engine === null) {
  console.error(`runner-child.js: no engine named ${String(args.options.engine)}`);
  process.exit(64);
}
const options: RunOptions = { subjectsRoot: args.options.subjectsRoot, engine, author: args.options.author };
const commands = runCommands(parts);
const result =
  args.command === "resume"
    ? await commands.resume({ runDir: args.runDir }, options)
    : await commands.start({ test: args.test, platform: args.platform, options, ...(args.app !== undefined ? { app: args.app } : {}), ...(args.env !== undefined ? { env: args.env } : {}), ...(args.profile !== undefined ? { profile: args.profile } : {}) });
console.log(JSON.stringify(result));
const code = exitCodeOf(result);
note("children.jsonl", { pid: process.pid, argv: [first, ...rest], exit: code, tracing: tracingNow() });
process.exitCode = code;
