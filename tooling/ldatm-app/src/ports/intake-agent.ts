/**
 * ADR 0028, rule 2; spec ldatm-author-claude-adapter §7, change 4; plan §3.3. The intake agent as the driver calls
 * it: before the first segment, only on a first start, and only when the composition root hands one in (AC-CA7.3).
 * Types only. Out of draft since track A, step 1 (AC-CA4.3): a change to it is an amendment to ADR 0028 (rule 2).
 */

import type { TraceSink } from "./trace-sink.js";

export type IntakeAgent = (input: IntakeAgentInput) => Promise<IntakeAgentResult>;

export interface IntakeAgentInput {
  runDir: string;
  prose: string;
  testPath: string;
  platform: string | null;
  appId: string | null;
  modelId: string;
  /** What the run's stop-loss allows the intake agent, as today's runner gives it. */
  caps: { usd: number; ms: number };
  trace: TraceSink;
  signal: AbortSignal;
}

export interface IntakeAgentResult {
  /** The driver writes it to the intake report file; the seam writes no file (AC-CA7.3). */
  report: unknown;
  /** Taken off the run's caps, as today (AC-26.7). */
  usage: { usd: number; ms: number };
  /** A usage-limit or auth fault: the driver starts no author segment and ends the run `api_stop`, exit 4 (AC-CA7.1). */
  fault?: { class: "usage_limit" | "auth"; line: string };
  /** For the log line today's runner writes. */
  outcome: string;
  reason?: string;
}
