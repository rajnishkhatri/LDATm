/**
 * ADR 0031, rule 2; ADR 0029; spec ldatm-stage-runner, AC-SR2, AC-SR3.4, AC-SR3.5 and AC-SR9. The wrapper every stage
 * of the runner goes through: the entry check, `stage_started`, the stage function, the exit check for the outcome it
 * claims, then `stage_ended`, with a `paused` row for a pause and a `resumed` row for one that closed. It checks and
 * records; it runs no helper and reads no file of the run folder itself. The Author stage
 * keeps its own wrapper as built (AC-SR2.7), so it is marked where it is built and handed back untouched.
 *
 * `withContract(stage, fn)` has the foundation's shape (spec ldatm-author-port §8.2). What it needs comes through
 * `contracting(input)`, which the composition root calls once for an advance.
 */

import type { StageFn, StageOutcome, StageRecorder } from "../ports/stage.js";
import type { CheckRequest, ContractCheck } from "../stages/contract.js";
import type { CheckIds, PauseKind, StageName } from "../wire/events.js";
import { REASONS, type FailedCode, type ReasonCode } from "../wire/reasons.js";

export interface ContractInput {
  /** The contract check (ADR 0029). One serves every stage: the wrapper names its own in each request (AC-SR2.9). */
  check: ContractCheck;
  /** The mode the route gave this run folder's next stage. */
  mode: (runDir: string) => "start" | "resume";
  /** Opens the run's events file for one segment of a stage. Called once the entry check has read the folder. */
  openEvents: (run: { runId: string; runDir: string }, stage: StageName) => StageRows;
  /** The pause the run folder's own files show (DR-SR2), or none. */
  openPause: (runDir: string) => { stage: StageName; kind: PauseKind; id: string } | null;
  /** The seal ledger the checks verify against. */
  ledger?: string;
  now?: () => number;
}

/** What the wrapper writes a segment's rows through: the stage port's recorder, and what the file says of this stage's last pause. */
export interface StageRows extends StageRecorder {
  /** This stage's last `paused` row that no `resumed` row of the stage has followed, or none. */
  pending(): { kind: PauseKind; id: string } | null;
}

/** The marker (plan §3): set on a stage function that checks and records itself. Module-private, so only this file sets it. */
const CONTRACTED = Symbol("ldatm.contracted");

function mark<F extends StageFn>(fn: F): F {
  Object.defineProperty(fn, CONTRACTED, { value: true });
  return fn;
}

/** AC-SR2.8: whether a stage function came through `withContract`, or is one that wraps itself. */
export function isContracted(fn: StageFn): boolean {
  return (fn as unknown as Record<symbol, unknown>)[CONTRACTED] === true;
}

/**
 * Marks a stage function that already does its own entry check, exit check and stage rows: the Author stage
 * (AC-SR2.7). The composition root calls it where it builds that stage. It checks nothing itself.
 */
export function selfContracted<F extends StageFn>(fn: F): F {
  return mark(fn);
}

/**
 * A contracted stage function with one listener for what it reports, for the advance (AC-SR2.8, task SR50). It throws
 * for a function that is not contracted, and what it answers with is contracted too, so the engine is handed nothing
 * else. It checks and records nothing itself, and the listener can't change the outcome.
 */
export function observed(stage: StageName, fn: StageFn, seen: (outcome: StageOutcome) => void): StageFn {
  if (!isContracted(fn)) throw new Error(`the ${stage} stage function did not come through withContract`);
  return mark(async (run, signal) => {
    const outcome = await fn(run, signal);
    seen(outcome);
    return outcome;
  });
}

/** A stage with no model has no usage (AC-SR9.3). */
const NO_USAGE = { turns: 0, usd: 0, tool_calls: 0 };

/** The three names a `resumed` row holds for a stage with no model (AC-SR9.4). */
export const NO_MODEL_NAMES = { agent: "ldatm-app/runner", loop: "none", model_requested: "none" } as const;

/** The reason code of a pause, by its kind (DR-SR2, DR-SR4). */
const PAUSED_CODE: Record<PauseKind, ReasonCode> = { approval: "awaiting_approval", ask: "ask_open", review: "awaiting_review", unavailable: "ask_unavailable" };

export function contracting(input: ContractInput): { withContract: (stage: StageName, fn: StageFn) => StageFn } {
  const now = input.now ?? Date.now;
  const ledger = input.ledger !== undefined ? { ledger: input.ledger } : {};
  // AC-SR9.1: rows this advance's writers dropped that no end row has counted yet. A writer is opened for each
  // segment, so a segment whose every row was dropped would take its count with it; the next end row written holds it.
  // The count lives as long as this advance's stages: rows dropped after its last written row are not counted.
  let uncounted = 0;

  const withContract = (stage: StageName, fn: StageFn): StageFn => {
    // AC-SR2.7: already wrapped, by this function or by itself. Wrapping it again would check and record it twice.
    if (isContracted(fn)) return fn;
    return mark(async (run, signal) => {
      const mode = input.mode(run.runDir);
      const failed = (reason: FailedCode, checks: string[]): StageOutcome => ({ stage, outcome: "failed", reason, class: REASONS[reason].class, checks });
      // AC-SR2.5: the entry check reads the folder before this segment writes anything.
      const started = now();
      const entry = await ask(input.check, { stage, side: "entry", runDir: run.runDir, mode, ...ledger });
      const events = input.openEvents(run, stage);
      // AC-SR3.5: a pause of this stage that the rows show and the files no longer do has closed. It is read before
      // the start row is written, so nothing the wrapper calls between a start row and its end row can throw (AC-SR2.6).
      const pending = entry.result === "passed" && mode === "resume" ? events.pending() : null;
      const closed = pending !== null && !isOpen(input.openPause(run.runDir), stage, pending) ? pending : null;
      events.write({ type: "stage_started", mode, entry: entry.ids });

      let outcome: StageOutcome;
      let exitIds: CheckIds = { blocked: [], warned: [] };
      if (entry.result === "blocked") {
        // AC-SR2.1: the stage function is not called, and the end row names the entry rules that blocked.
        outcome = failed("entry_check_failed", entry.ids.blocked);
        exitIds = { blocked: entry.ids.blocked, warned: [] };
      } else if (entry.result === "unavailable") {
        // AC-SR2.2: a checker that can't be used is its own reason, never a broken contract.
        outcome = failed("check_unavailable", []);
      } else {
        // The `resumed` row goes before the stage function runs.
        if (closed !== null) events.write({ type: "resumed", kind: closed.kind, open_id: closed.id, ...NO_MODEL_NAMES });
        let claimed: StageOutcome | undefined;
        try {
          claimed = await fn(run, signal);
        } catch {
          // AC-SR2.4: a throw reported no state for the files to show, so no exit check runs.
          claimed = undefined;
        }
        if (claimed === undefined) {
          outcome = failed("runner_error", []);
        } else {
          // AC-SR2.3: the files must show what the stage function claims. A block changes the outcome and no file.
          const exit = await ask(input.check, { stage, side: "exit", runDir: run.runDir, mode, claimed: claimed.outcome, ...ledger });
          exitIds = exit.ids;
          if (exit.result === "blocked") outcome = failed("exit_check_failed", exit.ids.blocked);
          else if (exit.result === "unavailable") outcome = failed("check_unavailable", []);
          else outcome = claimed;
        }
      }

      // AC-SR3.4: a pause that stands is a row of its own, before the end row.
      if (outcome.outcome === "paused") events.write({ type: "paused", kind: outcome.pause.kind, open_id: outcome.pause.id });
      const reason: ReasonCode = outcome.outcome === "failed" ? outcome.reason : outcome.outcome === "paused" ? PAUSED_CODE[outcome.pause.kind] : "stage_done";
      const { dropped, damaged } = events.counts();
      const droppedSoFar = uncounted + dropped;
      events.write({
        type: "stage_ended",
        outcome: outcome.outcome,
        reason,
        ...(outcome.outcome === "failed" ? { class: outcome.class } : {}),
        ms: Math.max(0, now() - started),
        usage: NO_USAGE,
        exit: exitIds,
        dropped_rows: droppedSoFar,
        damaged_rows: damaged,
      });
      // If the end row was dropped too, it and what it counted wait for the next one.
      uncounted = events.counts().dropped > dropped ? droppedSoFar + 1 : 0;
      return outcome;
    });
  };
  return { withContract };
}

/** Whether the pause the files show is the one a stage's rows left open. */
function isOpen(open: { stage: StageName; kind: PauseKind; id: string } | null, stage: StageName, pending: { kind: PauseKind; id: string }): boolean {
  return open !== null && open.stage === stage && open.kind === pending.kind && open.id === pending.id;
}

/** One contract check, as the wrapper reads it: passed, blocked, or a checker that couldn't be used. */
async function ask(check: ContractCheck, request: CheckRequest): Promise<{ result: "passed" | "blocked" | "unavailable"; ids: CheckIds }> {
  let got;
  try {
    got = await check(request);
  } catch {
    // A check function that throws is a checker that couldn't be used (AC-SR2.2).
    return { result: "unavailable", ids: { blocked: [], warned: [] } };
  }
  if (got.kind === "unavailable") return { result: "unavailable", ids: { blocked: [], warned: [] } };
  const ids = { blocked: got.answer.blocked, warned: got.answer.warned };
  return { result: ids.blocked.length > 0 ? "blocked" : "passed", ids };
}
