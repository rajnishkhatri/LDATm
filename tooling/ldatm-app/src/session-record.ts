import fs from "node:fs";
import path from "node:path";

export interface SessionToolCall {
  name: string;
  exit_code: number;
  input?: unknown;
}

export interface FixtureActRecord {
  step_index: number;
  candidate_id: string;
  rung: string;
  gesture: string;
}

export interface SessionRecordInput {
  session_id: string;
  model_id: string;
  turn_count: number;
  spend_usd: number;
  /** The last segment's cost could not be read, so `spend_usd` leaves it out. */
  spend_missing?: boolean;
  ended_by: string;
  /** Seconds the run's segments ran, paused time excluded (IB31). The wall-clock abort uses the same sum. */
  active_s?: number;
  tool_calls: SessionToolCall[];
  /** Present only for a fixture run. Each row is the four act fields. */
  fixture_acts?: ReadonlyArray<FixtureActRecord>;
  /** Present only for a fixture run (CQ-AA15). One row per accepted write_plan: its candidate_ids. */
  fixture_plans?: ReadonlyArray<FixturePlanRecord>;
}

export interface FixturePlanRecord {
  candidate_ids: ReadonlyArray<string>;
}

/** Write agent-session.json. Tool inputs and stdout are dropped, so a secret in an input is not stored. */
export function writeSessionRecord(runDir: string, input: SessionRecordInput): void {
  if (typeof input.spend_usd !== "number" || Number.isNaN(input.spend_usd)) {
    throw new Error("spend_usd is not a number; agent-session.json was not written");
  }
  const body: Record<string, unknown> = {
    session_id: input.session_id,
    model_id: input.model_id,
    turn_count: input.turn_count,
    spend_usd: input.spend_usd,
    spend_label: "estimate",
    ...(input.spend_missing === true ? { spend_missing: true } : {}),
    ended_by: input.ended_by,
    ...(input.active_s !== undefined ? { active_s: input.active_s } : {}),
    tool_calls: input.tool_calls.map((call) => ({ name: call.name, exit_code: call.exit_code })),
  };
  if (input.fixture_acts !== undefined) body.fixture_acts = input.fixture_acts.map(copyFixtureAct);
  if (input.fixture_plans !== undefined) body.fixture_plans = input.fixture_plans.map(copyFixturePlan);
  fs.writeFileSync(path.join(runDir, "agent-session.json"), `${JSON.stringify(body)}\n`);
}

function copyFixturePlan(row: FixturePlanRecord): FixturePlanRecord {
  if (!Array.isArray(row.candidate_ids)) {
    throw new Error("fixture_plans candidate_ids is not a list; agent-session.json was not written");
  }
  for (const id of row.candidate_ids) {
    if (typeof id !== "string" || id === "") {
      throw new Error("fixture_plans candidate_id is empty; agent-session.json was not written");
    }
  }
  return { candidate_ids: [...row.candidate_ids] };
}

function copyFixtureAct(row: FixtureActRecord): FixtureActRecord {
  if (!Number.isInteger(row.step_index) || row.step_index < 0) {
    throw new Error("fixture_acts step_index is not an integer >= 0; agent-session.json was not written");
  }
  if (typeof row.candidate_id !== "string" || row.candidate_id === "") {
    throw new Error("fixture_acts candidate_id is empty; agent-session.json was not written");
  }
  if (typeof row.rung !== "string" || row.rung === "") {
    throw new Error("fixture_acts rung is empty; agent-session.json was not written");
  }
  if (typeof row.gesture !== "string" || row.gesture === "") {
    throw new Error("fixture_acts gesture is empty; agent-session.json was not written");
  }
  return {
    step_index: row.step_index,
    candidate_id: row.candidate_id,
    rung: row.rung,
    gesture: row.gesture,
  };
}
