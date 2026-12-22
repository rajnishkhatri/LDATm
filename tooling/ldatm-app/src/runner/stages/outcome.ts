import type { HelperRunner } from "../../ports/helper-runner.js";
import type { RunnerStage } from "../../ports/run-commands.js";
import type { StageOutcome } from "../../ports/stage.js";
import { REASONS, type FailedCode } from "../../wire/reasons.js";

/**
 * Spec ldatm-stage-runner, AC-SR5.1 and DR-SR4. What the three stage functions that run helpers share: how a failed
 * outcome is written, and what a helper that gave no trustworthy exit means for the stage.
 */

export type FailedOutcome = Extract<StageOutcome, { outcome: "failed" }>;

/** A failed outcome with the class the closed list gives its reason. The stage's own checks name no rule. */
export function failedWith(stage: RunnerStage, reason: FailedCode): FailedOutcome {
  return { stage, outcome: "failed", reason, class: REASONS[reason].class, checks: [] };
}

/**
 * The outcome a helper's fault gives its stage, or null when the helper ended by itself. A helper that couldn't be
 * started or passed its cap is `helper_unavailable` (AC-SR5.1). One ended because the stage's signal was aborted is a
 * stopped run, `run_stopped` (DR-SR4). The helper's exit code is not read here: with no fault, the files say what
 * happened (AC-SR5.3).
 */
export function faultOutcome(stage: RunnerStage, ran: Awaited<ReturnType<HelperRunner>>): FailedOutcome | null {
  if (ran.fault === undefined) return null;
  return failedWith(stage, ran.fault === "aborted" ? "run_stopped" : "helper_unavailable");
}
