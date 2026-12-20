import path from "node:path";

import { INTAKE_CWD, runIntake } from "./intake-agent.js";
import type { IntakeAgent } from "../../ports/intake-agent.js";
import { transcriptSpend as readTranscriptSpend } from "./transcript-spend.js";
import { liveQuery, type QueryFn, type TimerFn } from "./stream.js";

/**
 * The intake seam on the Claude path (spec ldatm-author-claude-adapter, AC-CA7, §7 change 4; plan §3.3; task CA41): the
 * intake agent of ADR 0026 as the driver calls it. It runs today's `runIntake` with the run's model and returns the
 * report, its usage and its fault class. It writes no file: the driver writes the report (AC-CA7.3).
 *
 * The caps and the signal of the seam's input are not read yet. Today's intake agent has its own caps
 * (`INTAKE_BUDGET_USD`, `INTAKE_TIME_MS`, `INTAKE_TURN_CAP`) and its own abort; the driver takes its usage off the
 * run's stop-loss afterwards (AC-26.7), as the runner did. Its words go to the seam's sink, with the part
 * `intake_agent` (AC-CA5.2; review finding 4).
 */

export interface ClaudeIntakeDeps {
  query?: QueryFn;
  now?: () => number;
  timer?: TimerFn;
  /** The session's total cost from its transcript, when the loop gave no result event. */
  transcriptSpend?: (sessionId: string, floor: number) => Promise<number | null>;
  log?: (line: string) => void;
}

export function claudeIntake(deps: ClaudeIntakeDeps = {}): IntakeAgent {
  return async (input) => {
    const report = await runIntake({
      runDir: input.runDir,
      cwd: path.join(input.runDir, INTAKE_CWD),
      testPath: input.testPath,
      prose: input.prose,
      platform: input.platform,
      appId: input.appId,
      model: input.modelId,
      query: deps.query ?? liveQuery,
      ...(deps.now !== undefined ? { now: deps.now } : {}),
      ...(deps.timer !== undefined ? { timer: deps.timer } : {}),
      transcriptSpend: deps.transcriptSpend ?? readTranscriptSpend,
      trace: input.trace,
      ...(deps.log !== undefined ? { log: deps.log } : {}),
    });
    const usd = typeof report.cost_usd === "number" && report.cost_usd >= 0 ? report.cost_usd : 0;
    const ms = typeof report.duration_ms === "number" && report.duration_ms >= 0 ? report.duration_ms : 0;
    return {
      report,
      usage: { usd, ms },
      ...(report.api_fault !== undefined ? { fault: report.api_fault } : {}),
      outcome: report.outcome,
      ...(report.reason !== null ? { reason: report.reason } : {}),
    };
  };
}
