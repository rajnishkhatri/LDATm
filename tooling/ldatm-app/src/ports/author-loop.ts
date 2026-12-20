/**
 * DRAFT (ADR 0028, rules 1, 2, 7 and 8; spec ldatm-author-port §7). The Author loop behind the port: it runs one
 * segment and returns an outcome. Types only. These shapes may change without a new ADR until the Claude SDK adapter
 * passes the conformance suite in track A.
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

export type SegmentOutcome = { usage: { turns: number; usd: number; ms: number } } & (
  | { kind: "finalized" }
  | { kind: "paused"; pause: "ask" | "review" | "unavailable"; token: ResumeToken }
  | { kind: "stopped"; reason: StopReason }
  | { kind: "fault"; class: FaultClass; reason: string }
);

export type ResumeToken = {
  /** The label of the loop that paused. */
  adapter: string;
  /** The driver reads these. */
  open: { kind: "ask" | "review"; id: string; stepIndex?: number };
  /** Only the adapter reads this. */
  opaque: string;
};

export type { ToolDispatcher, ToolResult } from "./tool-dispatcher.js";
export type { TraceSink } from "./trace-sink.js";
