/**
 * ADR 0031, rules 1 and 4; spec ldatm-stage-runner §8. What steps the stages of one advance. Types only. Two engines
 * are built behind it, and both pass one shared suite (AC-SR12.4).
 *
 * What an engine may not do: decide an order (it calls `route`), read a run's files itself, or hold a stage's result
 * beyond the pause pointer.
 *
 * What every engine does, in these steps:
 * 1. Ask the route. `done` ends the advance done; `blocked` ends it blocked.
 * 2. If the stage named has already run in this advance, end with its outcome (AC-SR12.2).
 * 3. Run the stage. `paused` ends the advance paused. Anything else goes back to step 1.
 */

import type { CheckpointFiles, CheckpointPointers } from "./checkpoint.js";
import type { PauseKind, RunnerStage } from "./run-commands.js";
import type { StageFn, StageOutcome } from "./stage.js";

/** The routing function's answer for a run folder (DR-SR1): what is next, the mode of a stage, the reason of a block. */
export interface Route {
  next: RunnerStage | "done" | "blocked";
  mode?: "start" | "resume";
  why?: string;
}

export interface EngineInput {
  run: { runId: string; runDir: string };
  stages: Record<RunnerStage, StageFn>;
  route: (runDir: string) => Route;
  openPause: (runDir: string) => { stage: RunnerStage; kind: PauseKind; id: string } | null;
  /** The plain loop ignores it. */
  checkpoints: CheckpointFiles;
  signal: AbortSignal;
  maxSteps: number;
}

export type EngineEnding =
  | { kind: "done" }
  | { kind: "paused"; pointer: CheckpointPointers }
  | { kind: "failed"; outcome: Extract<StageOutcome, { outcome: "failed" }> }
  | { kind: "blocked"; why: string }
  | { kind: "refused"; why: "pause_mismatch" };

export interface StageEngine {
  advance(input: EngineInput): Promise<EngineEnding>;
}
