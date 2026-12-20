/**
 * ADR 0028, rules 1, 2, 7 and 8; spec ldatm-author-port §7. The Author loop behind the port: it runs one segment and
 * returns an outcome. Types only. Out of draft since track A, step 1 (AC-CA4.3): a change to these shapes is an
 * amendment to ADR 0028 (rule 2).
 */

import type { ToolDispatcher } from "./tool-dispatcher.js";
import type { TraceSink } from "./trace-sink.js";

export interface AuthorLoop {
  /** The agent the run records (ADR 0028, rule 10). */
  readonly label: string;
  capabilities(): { pause: boolean; read: boolean; thinking: boolean; spend: "reported" | "estimated" | "none" };
  run(segment: SegmentInput): Promise<SegmentOutcome>;
  /** Safe to call twice. */
  cancel(runId: string): Promise<void>;
}

export type SegmentStart =
  | { kind: "first"; message: string }
  | { kind: "resume"; token: ResumeToken; answer: string }
  /** No device tool is in the allowed set. */
  | { kind: "read"; token: ResumeToken; prompt: string };

export interface SegmentInput {
  runId: string;
  runDir: string;
  modelId: string;
  systemPrompt: string;
  start: SegmentStart;
  /** What is left of each cap, not the full cap (ADR 0028, rule 9). */
  caps: { turns: number; usd: number; ms: number };
  tools: ToolDispatcher;
  trace: TraceSink;
  signal: AbortSignal;
}

/** ADR 0028, rule 8. A `usage_limit`, `auth` or `refusal` fault is never retried. */
export type FaultClass = "usage_limit" | "auth" | "refusal" | "retries_exhausted" | "other";

export type StopReason = "max_turns" | "stop_loss_usd" | "stop_loss_minutes" | "ended_without_finalize" | "cancelled";

export type SegmentOutcome = {
  /** `usdMissing`: the spend couldn't be read, and `usd` is what is known (AC-CA3.3; recorded as `spend_missing`). */
  usage: { turns: number; usd: number; ms: number; usdMissing?: true };
  /** The loop's own name for its log, which the driver records as `agent-session.json`'s `session_id` and never reads (AC-CA1.4). */
  logRef?: string;
} & (
  | { kind: "finalized" }
  | { kind: "paused"; pause: "ask" | "review" | "unavailable"; token: ResumeToken }
  | {
      kind: "stopped";
      reason: StopReason;
      /**
       * The segment ended with no successful result: none at all, or one whose output failed its format. A read
       * segment that ends so sends no reading, as today (AC-FA5.6). Accepted by the owner, 2026-12-20 ("Accept the three port fields"; CA44).
       */
      unsuccessful?: true;
    }
  | { kind: "fault"; class: FaultClass; reason: string }
);

export type ResumeToken = {
  /** The label of the loop that paused. */
  adapter: string;
  /**
   * The driver reads these. `callId` is the dispatcher's id for the call that paused, and `callName` the name the
   * loop called the tool by; the driver hands both to `ask-open` (AC-CA3.8). `input` is the paused call's input, which
   * the driver writes as the proposal (`deferred-tool-use.json`) and in the `deferred` ending, for a call the dispatcher
   * never saw. The seventh draft change, the owner's answer of 2026-12-20 ("Add open.input"); the plan has six.
   */
  open: { kind: "ask" | "review"; id: string; stepIndex?: number; callId?: string; callName?: string; input?: Record<string, unknown> };
  /** Only the adapter reads this. */
  opaque: string;
};

export type { ToolDispatcher, ToolResult } from "./tool-dispatcher.js";
export type { TraceSink } from "./trace-sink.js";
