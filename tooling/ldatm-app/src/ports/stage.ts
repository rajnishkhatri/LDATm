/**
 * ADR 0028, rule 2; spec ldatm-author-port §8.2. The stage function's shape, which the stage runner will call as it
 * is (AC-AP8.3), and what a stage writes its own rows through. Types only. The loop's ports sit beside it:
 * `author-loop.ts`, `tool-dispatcher.ts` and `trace-sink.ts`. Out of draft since track A, step 1 (AC-CA4.3): a change
 * to these shapes is an amendment to ADR 0028 (rule 2).
 *
 * Amended on 2026-12-20 for the stage runner (spec ldatm-stage-runner §5; the owner's answer A4, "Accept the two
 * kinds", confirmed as one kind after the answer E3): a paused outcome's kind gains `approval`, the intake's Glance
 * form. Nothing else here changed.
 */

import type { PauseKind, RowBody, StageName } from "../wire/events.js";
import type { ReasonClass, ReasonCode } from "../wire/reasons.js";

export type { PauseKind, StageName } from "../wire/events.js";

export type StageOutcome =
  | { stage: StageName; outcome: "done" }
  | { stage: StageName; outcome: "paused"; pause: { kind: PauseKind; id: string } }
  | { stage: StageName; outcome: "failed"; reason: ReasonCode; class: ReasonClass; checks: string[] };

export type StageFn = (run: { runId: string; runDir: string }, signal: AbortSignal) => Promise<StageOutcome>;

/**
 * Where a stage writes its card and its stage rows. The events-file adapter implements it; the sink an adapter sees
 * for model rows is another port, and the stage rows are not on it (plan §9).
 */
export interface StageRecorder {
  /** This start of the stage, counted from 1. */
  readonly segment: number;
  hasCard(): boolean;
  write(body: RowBody): void;
  counts(): { dropped: number; damaged: number };
}

/** How a loop's run ended, as the stage function is handed it: the runner's own exit code, its ending and its usage. */
export interface LoopRun {
  exit: number;
  ending: import("../wire/reasons.js").RunEnding;
  usage: import("../wire/events.js").Usage;
}

/**
 * The run the composition root hands a stage. It calls `admit` once the gate has taken the run folder as the run's
 * own, before any model call, and goes on only when `admit` says so.
 */
export type AdmittedRun = (admit: () => Promise<boolean>, signal: AbortSignal) => Promise<LoopRun>;
