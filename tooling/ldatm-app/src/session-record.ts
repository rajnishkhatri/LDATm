import fs from "node:fs";
import path from "node:path";

export interface SessionToolCall {
  name: string;
  exit_code: number;
  input?: unknown;
}

export interface SessionRecordInput {
  session_id: string;
  model_id: string;
  turn_count: number;
  spend_usd: number;
  ended_by: string;
  tool_calls: SessionToolCall[];
}

/** Write agent-session.json. Tool inputs and stdout are dropped, so a secret in an input is not stored. */
export function writeSessionRecord(runDir: string, input: SessionRecordInput): void {
  if (typeof input.spend_usd !== "number" || Number.isNaN(input.spend_usd)) {
    throw new Error("spend_usd is not a number; agent-session.json was not written");
  }
  const body = {
    session_id: input.session_id,
    model_id: input.model_id,
    turn_count: input.turn_count,
    spend_usd: input.spend_usd,
    spend_label: "estimate" as const,
    ended_by: input.ended_by,
    tool_calls: input.tool_calls.map((call) => ({ name: call.name, exit_code: call.exit_code })),
  };
  fs.writeFileSync(path.join(runDir, "agent-session.json"), `${JSON.stringify(body)}\n`);
}
