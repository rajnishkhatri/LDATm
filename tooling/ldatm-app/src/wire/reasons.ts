/**
 * Reason codes, their classes, and the exit codes (spec ldatm-author-port, DR-AP2 and DR-AP3; ADR 0029, rules 11
 * and 13). The contract table in the helpers' folder holds the same list; a test keeps the two equal (FF-29.5).
 * This module imports nothing.
 */

export type Outcome = "done" | "paused" | "failed";
export type ReasonClass = "infra" | "cap" | "agent" | "person" | "data" | "contract" | "runner" | "unknown";

/**
 * DR-AP3: the closed list. A paused or done code has no class. The stage runner added five (spec ldatm-stage-runner,
 * DR-SR4; the owner's answer A5 of 2026-12-20): `stage_done`, `awaiting_approval`, `provision_failed`,
 * `helper_unavailable` and `run_stopped`. None has a stored-reason prefix: a stage with no model writes no meta file.
 */
export const REASONS = {
  authored: { outcome: "done", class: null },
  stage_done: { outcome: "done", class: null },
  ask_open: { outcome: "paused", class: null },
  awaiting_review: { outcome: "paused", class: null },
  ask_unavailable: { outcome: "paused", class: null },
  awaiting_approval: { outcome: "paused", class: null },
  api_usage_limit: { outcome: "failed", class: "infra" },
  api_auth: { outcome: "failed", class: "infra" },
  device_lost: { outcome: "failed", class: "infra" },
  start_record_unavailable: { outcome: "failed", class: "infra" },
  check_unavailable: { outcome: "failed", class: "infra" },
  provision_failed: { outcome: "failed", class: "infra" },
  helper_unavailable: { outcome: "failed", class: "infra" },
  max_turns: { outcome: "failed", class: "cap" },
  stop_loss_usd: { outcome: "failed", class: "cap" },
  stop_loss_minutes: { outcome: "failed", class: "cap" },
  ended_without_finalize: { outcome: "failed", class: "agent" },
  no_progress: { outcome: "failed", class: "agent" },
  model_refusal: { outcome: "failed", class: "agent" },
  resolve_studio: { outcome: "failed", class: "agent" },
  ask_stopped: { outcome: "failed", class: "person" },
  review_rejected: { outcome: "failed", class: "person" },
  review_returned: { outcome: "failed", class: "person" },
  run_stopped: { outcome: "failed", class: "person" },
  prose_changed: { outcome: "failed", class: "data" },
  login_profile_miss: { outcome: "failed", class: "data" },
  gate_refused: { outcome: "failed", class: "contract" },
  entry_check_failed: { outcome: "failed", class: "contract" },
  exit_check_failed: { outcome: "failed", class: "contract" },
  runner_error: { outcome: "failed", class: "runner" },
  unmapped: { outcome: "failed", class: "unknown" },
} as const satisfies Record<string, { outcome: Outcome; class: ReasonClass | null }>;

export type ReasonCode = keyof typeof REASONS;
export type FailedCode = { [K in ReasonCode]: (typeof REASONS)[K]["outcome"] extends "failed" ? K : never }[ReasonCode];

/**
 * ADR 0029, rule 13: a stored `failure_reason`'s prefix, and the code it derives. The longest prefix that matches
 * wins, so `no_progress: device_lost` derives before `no_progress:`.
 */
export const REASON_PREFIXES: ReadonlyArray<{ prefix: string; code: ReasonCode }> = [
  { prefix: "api_usage_limit:", code: "api_usage_limit" },
  { prefix: "api_auth:", code: "api_auth" },
  { prefix: "no_progress: device_lost", code: "device_lost" },
  { prefix: "start_record_unavailable", code: "start_record_unavailable" },
  { prefix: "check_unavailable", code: "check_unavailable" },
  { prefix: "max_turns:", code: "max_turns" },
  { prefix: "stop_loss_usd:", code: "stop_loss_usd" },
  { prefix: "stop_loss_minutes:", code: "stop_loss_minutes" },
  { prefix: "no_progress: loop ended without finalize", code: "ended_without_finalize" },
  { prefix: "no_progress: runner_error refusal", code: "model_refusal" },
  { prefix: "no_progress: runner_error", code: "runner_error" },
  { prefix: "no_progress:", code: "no_progress" },
  { prefix: "resolve_studio:", code: "resolve_studio" },
  { prefix: "ask_stopped:", code: "ask_stopped" },
  { prefix: "review_rejected:", code: "review_rejected" },
  { prefix: "review_returned:", code: "review_returned" },
  { prefix: "prose_changed", code: "prose_changed" },
  { prefix: "login_profile_miss:", code: "login_profile_miss" },
];

/** The code a stored `failure_reason` derives; `unmapped` when no prefix matches. */
export function deriveCode(reason: string): ReasonCode {
  let best: { prefix: string; code: ReasonCode } | undefined;
  for (const item of REASON_PREFIXES) {
    if (reason.startsWith(item.prefix) && (best === undefined || item.prefix.length > best.prefix.length)) best = item;
  }
  return best?.code ?? "unmapped";
}

/**
 * Every way the runner can end, as the stage function sees it. The runner's own `Ending` must be assignable to this
 * type, so a kind added there and not here doesn't compile; `codeForEnding` has no default, so the same holds here.
 */
export type RunEnding =
  | { kind: "authored" }
  /** A stop the helpers or the runner named; the stored reason's prefix gives the code. */
  | { kind: "terminal"; reason: string }
  | { kind: "max_turns" }
  | { kind: "stop_loss_usd" }
  | { kind: "stop_loss_minutes" }
  | { kind: "ended_without_finalize" }
  | { kind: "runner_error"; className: string }
  | { kind: "api_stop"; fault: "usage_limit" | "auth" }
  | { kind: "deferred" }
  | { kind: "paused_review" }
  | { kind: "paused_unavailable" }
  /** Refused before any model call: the gate, or a resume that can't go on. */
  | { kind: "gate_refused" }
  /** A resume that found no bound answer, or a reading that needs the person: the ask stays open. */
  | { kind: "still_paused" };

export const RUN_ENDING_KINDS: ReadonlyArray<RunEnding["kind"]> = [
  "authored", "terminal", "max_turns", "stop_loss_usd", "stop_loss_minutes", "ended_without_finalize", "runner_error",
  "api_stop", "deferred", "paused_review", "paused_unavailable", "gate_refused", "still_paused",
];

/** AC-AP6.10: each ending maps to exactly one code. */
export function codeForEnding(ending: RunEnding): ReasonCode {
  switch (ending.kind) {
    case "authored":
      return "authored";
    case "terminal":
      return deriveCode(ending.reason);
    case "max_turns":
    case "stop_loss_usd":
    case "stop_loss_minutes":
    case "ended_without_finalize":
      return ending.kind;
    case "runner_error":
      // AC-AP2.5: a refusal ends as today, with its own code.
      return ending.className === "refusal" ? "model_refusal" : "runner_error";
    case "api_stop":
      return ending.fault === "usage_limit" ? "api_usage_limit" : "api_auth";
    case "deferred":
    case "still_paused":
      return "ask_open";
    case "paused_review":
      return "awaiting_review";
    case "paused_unavailable":
      return "ask_unavailable";
    case "gate_refused":
      return "gate_refused";
    default: {
      const unhandled: never = ending;
      throw new Error(`unhandled ending ${String(unhandled)}`);
    }
  }
}

/** Where a code arose: the loop (or the runner around it), the entry check, or the exit check. */
export type Side = "loop" | "entry" | "exit";

/** DR-AP2: the exit code for a code. `check_unavailable` exits 2 on entry and 4 on exit. */
export function exitCodeFor(code: ReasonCode, side: Side): number {
  const outcome = REASONS[code].outcome;
  if (outcome === "done") return 0;
  if (outcome === "paused") return 5;
  if (code === "runner_error" || code === "model_refusal") return 1;
  if (code === "gate_refused" || code === "entry_check_failed") return 2;
  if (code === "check_unavailable") return side === "entry" ? 2 : 4;
  if (code === "api_usage_limit" || code === "api_auth") return 4;
  // DR-SR4: a helper that left the device unprovisioned, or couldn't start or passed its cap, is an infra stop.
  if (code === "provision_failed" || code === "helper_unavailable") return 4;
  return 3;
}
