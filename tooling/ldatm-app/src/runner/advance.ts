import fs from "node:fs";

import type { CheckpointFiles } from "../ports/checkpoint.js";
import type { EngineEnding, Route, StageEngine } from "../ports/engine.js";
import type { EngineName, PauseKind, RunnerStage, RunResult } from "../ports/run-commands.js";
import type { StageFn, StageOutcome } from "../ports/stage.js";
import { ENGINE_MAX_STEPS, RUN_ID_PATTERN } from "../wire/limits.js";
import { REASONS } from "../wire/reasons.js";
import { takeLock, type HelperMarks, type RunnerProcess } from "./lock.js";
import { watchStop, type SignalName, type StopWatch } from "./stop.js";
import { observed } from "./with-contract.js";

/**
 * ADR 0031, rules 2 and 10; spec ldatm-stage-runner, AC-SR2.8, AC-SR6.1, AC-SR6.3, AC-SR7.1 to AC-SR7.6, AC-SR7.8 and
 * AC-SR12.8 (tasks SR50 to SR52). One advance of one run: the lock, the route, the wrapped stages, the engine, and the
 * seam's result. It decides no order (the engine asks the route) and it reads no file of the run but its own stop
 * request. Everything it needs of the process is handed in.
 *
 * In order:
 * 1. A run id the checkpoint's rule does not allow ends `refused` with `bad_input`. Nothing is written.
 * 2. A stage function that did not come through `withContract` is the composition root's mistake: a throw (AC-SR2.8).
 * 3. The lock. A live runner in the same runs folder ends `refused` with `lock_held`, before any check or stage, and
 *    so does a dead runner's lock while a helper it started still runs, whose group is named (AC-SR7.10). While the
 *    lock is held, the helper runner marks each helper it starts beside the lock.
 * 4. `before`, when the caller has one: the `start` command makes the run folder here, under the lock.
 * 5. The stop watch starts: the run's own stop request, once a second, and the three signals.
 * 6. The engine advances. Its ending becomes the result, which names the engine that ran.
 * 7. Always: the watch ends and the lock is released.
 *
 * A stop (AC-SR7.3 to AC-SR7.5) aborts the signal every stage was handed, so the stage that is running ends and its
 * wrapper writes its end row. From then on the route the engine asks answers `blocked`, so no further stage runs, and
 * the advance ends `failed` with `stopped: true` and the stopped stage's own recorded outcome: `run_stopped` from a
 * stage of the runner's wrapper, and the Author stage's own code for the Author stage (DR-SR4's stated gap). A stage
 * that had already ended `done` is reported `run_stopped`. A stop that comes as a stage pauses, or finds the run done,
 * changes nothing: there was no further stage to keep from running.
 */

export interface AdvanceInput {
  run: { runId: string; runDir: string };
  /** The engine `--engine` chose, with its name for the result (AC-SR12.8). */
  engine: { name: EngineName; engine: StageEngine };
  /** Each through `withContract`, or marked as one that wraps itself. */
  stages: Record<RunnerStage, StageFn>;
  route: (runDir: string) => Route;
  openPause: (runDir: string) => { stage: RunnerStage; kind: PauseKind; id: string } | null;
  checkpoints: CheckpointFiles;
  process: RunnerProcess;
  stopWatch: StopWatch;
  /** Runs under the lock, before the engine. A result ends the advance with it; null goes on. */
  before?: (signal: AbortSignal) => Promise<RunResult | null>;
  /** Absent: `ENGINE_MAX_STEPS` (AC-SR7.8). */
  maxSteps?: number;
  /** The marks of the helpers started under the lock (DR-SR6): told which lock is held, and when it is let go. */
  helperMarks?: HelperMarks;
}

const STAGES: readonly RunnerStage[] = ["intake", "author", "replay", "report"];
const RUN_ID = new RegExp(RUN_ID_PATTERN);

/** Why the route answers `blocked` to the engine once the advance was stopped. It never reaches a result. */
const STOPPED = "stopped";

export function refused(why: "lock_held" | "bad_input" | "pause_mismatch", detail: string): RunResult {
  return { ending: "refused", why, detail };
}

export async function advance(input: AdvanceInput): Promise<RunResult> {
  const { run } = input;
  const say = input.process.say;
  const base = { run_id: run.runId, run_dir: run.runDir, engine: input.engine.name };
  const failed = (stage: RunnerStage, reason: "run_stopped" | "runner_error", stopped: boolean): RunResult => ({ ending: "failed", ...base, stage, reason, class: REASONS[reason].class, checks: [], stopped });

  if (!RUN_ID.test(run.runId)) return refused("bad_input", `the run folder's name is not a run id the runner takes: it must match ${RUN_ID_PATTERN}`);

  // AC-SR2.8. What the stages report is kept for the result; the engine keeps none of it past its own ending.
  const outcomes: StageOutcome[] = [];
  const stages = {} as Record<RunnerStage, StageFn>;
  for (const stage of STAGES) stages[stage] = observed(stage, input.stages[stage], (outcome) => outcomes.push(outcome));

  const lock = (() => {
    try {
      return takeLock(run, input.process);
    } catch (error) {
      // The folder that holds the run folders is not there, or can't be written: there is no run to advance.
      return { refusal: refused("bad_input", `the runner lock could not be made beside the run folder (${(error as NodeJS.ErrnoException).code ?? "error"})`) };
    }
  })();
  if ("refusal" in lock) return lock.refusal;
  if (!lock.taken) {
    if (lock.helper !== undefined && lock.holder !== null) {
      // AC-SR7.10: the lock's runner is gone and a helper it started still runs. The group is named, never signalled.
      const why = `process ${lock.holder.pid}, which held the lock for run ${lock.holder.run_id}, is no longer there, and the helper it started still runs in process group ${lock.helper.pgid} since ${lock.helper.since}`;
      say(`ldatm-app: the runner lock is held: ${why}`);
      return refused("lock_held", `a helper of a runner that is gone still runs in this runs folder: ${why}`);
    }
    // AC-SR7.1: before any check or stage.
    const by = lock.holder === null ? "another runner took it at the same moment" : `process ${lock.holder.pid} holds it for run ${lock.holder.run_id} since ${lock.holder.since}`;
    return refused("lock_held", `a runner is live in this runs folder: ${by}`);
  }
  input.helperMarks?.hold({ runDir: run.runDir, lockId: lock.lock.lock_id });

  const stop = new AbortController();
  let stoppedBy: "request" | SignalName | undefined;
  /** The stage the route named last: the one a runner's error or a stop before any stage is reported against. */
  let at: RunnerStage | undefined;
  let endWatch = (): void => undefined;
  try {
    endWatch = watchStop({
      runDir: run.runDir,
      lockId: lock.lock.lock_id,
      watch: input.stopWatch,
      onStop: (by) => {
        stoppedBy = by;
        say(`ldatm-app: stopping run ${run.runId} (${by === "request" ? "a stop request" : by})`);
        stop.abort();
      },
    });

    if (input.before !== undefined) {
      const early = await input.before(stop.signal);
      if (early !== null) return early;
    }
    if (!fs.statSync(run.runDir, { throwIfNoEntry: false })?.isDirectory()) return refused("bad_input", "the run folder is not there");

    const route = (runDir: string): Route => {
      const next = input.route(runDir);
      if (next.next === "done" || next.next === "blocked") return next;
      at = next.next;
      // AC-SR7.3: no further stage runs.
      return stop.signal.aborted ? { next: "blocked", why: STOPPED } : next;
    };

    let ending: EngineEnding;
    try {
      ending = await input.engine.engine.advance({ run, stages, route, openPause: input.openPause, checkpoints: input.checkpoints, signal: stop.signal, maxSteps: input.maxSteps ?? ENGINE_MAX_STEPS });
    } catch (error) {
      // A throw of the route or of the engine itself. With no stage named yet there is nothing to report it against.
      if (at === undefined) throw error;
      say(`ldatm-app: the advance of run ${run.runId} threw at the ${at} stage: ${error instanceof Error ? error.message : String(error)}`);
      return failed(at, "runner_error", stoppedBy !== undefined);
    }

    if (ending.kind === "done") return { ending: "done", ...base };
    if (ending.kind === "refused") return refused("pause_mismatch", "the engine's checkpoint waited on another pause than the one the run folder shows; the checkpoint was thrown away, and the next resume routes by the files");
    const wasStopped = stoppedBy !== undefined;
    if (ending.kind === "blocked" && !(wasStopped && ending.why === STOPPED)) return { ending: "blocked", ...base, why: ending.why };
    // Every ending left is about a stage, and an engine names a stage only after the route did.
    if (at === undefined) throw new Error(`the engine ended ${ending.kind} without asking the route for a stage`);
    const last = outcomes.at(-1);
    switch (ending.kind) {
      case "paused":
        // The kind and the id are the stage's own, as it reported them; the engine's pointer holds the same two.
        if (last?.outcome !== "paused") return failed(at, "runner_error", false);
        return { ending: "paused", ...base, pause: { stage: at, kind: last.pause.kind, id: last.pause.id, url: null } };
      case "failed":
        return { ending: "failed", ...base, stage: runnerStage(ending.outcome.stage, at), reason: ending.outcome.reason, class: ending.outcome.class, checks: ending.outcome.checks, stopped: wasStopped };
      case "blocked":
        // Stopped. The stage that was running has ended and has its end row; with none run, the next one is named.
        if (last?.outcome === "failed") return { ending: "failed", ...base, stage: runnerStage(last.stage, at), reason: last.reason, class: last.class, checks: last.checks, stopped: true };
        return failed(last === undefined ? at : runnerStage(last.stage, at), "run_stopped", true);
      default: {
        const unhandled: never = ending;
        throw new Error(`unhandled ending ${String(unhandled)}`);
      }
    }
  } finally {
    endWatch();
    input.helperMarks?.hold(null);
    // AC-SR7.6: released however the advance ends.
    lock.release();
  }
}

/**
 * The stage an outcome names, as one of the runner's four. An outcome's type allows `resolve`, which the runner never
 * runs: for one, the stage the route named last stands in.
 */
function runnerStage(stage: string, at: RunnerStage): RunnerStage {
  return STAGES.find((one) => one === stage) ?? at;
}
