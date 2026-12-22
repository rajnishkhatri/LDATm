/**
 * The rows of `run-events.jsonl` (ADR 0027; spec ldatm-author-port §6.1, AC-AP5.3). Schema 1. A change that
 * removes or renames a field is a new schema number. This module imports only other wire modules.
 */

import type { Outcome, ReasonClass, ReasonCode } from "./reasons.js";

export const EVENTS_FILE = "run-events.jsonl";
export const EVENTS_SCHEMA = 1;

export const ROW_TYPES = ["run_card", "stage_started", "stage_ended", "paused", "resumed", "model_turn", "thinking", "tool_call", "tool_result", "tool_refused"] as const;
export type RowType = (typeof ROW_TYPES)[number];

export const COMMON_FIELDS = ["schema", "run_id", "seq", "at", "type", "stage", "segment"] as const;

export const STAGE_NAMES = ["intake", "resolve", "author", "replay", "report"] as const;
export type StageName = (typeof STAGE_NAMES)[number];

/**
 * The pause kinds, a closed list (spec ldatm-stage-runner, DR-SR2 and AC-SR3.7). `ask`, `review` and `unavailable` are
 * the Author stage's. `approval` is the intake's Glance form, added for the stage runner by the owner's answer A4 of
 * 2026-12-20. No row type and no field came with it, so the schema number stays 1.
 */
export const PAUSE_KINDS = ["approval", "ask", "review", "unavailable"] as const;
export type PauseKind = (typeof PAUSE_KINDS)[number];

/** Which loop a model row came from inside a segment (spec §2). */
export type Part = "author" | "read" | "intake_agent";

/** Each type's own fields: those it must hold, and those it holds only sometimes. A row holds no other field. */
export const ROW_FIELDS: Record<RowType, { required: readonly string[]; optional: readonly string[] }> = {
  run_card: { required: ["agent", "loop", "model_requested", "platform", "fixture", "skill_tree", "packages", "tools_allowed", "caps", "intake"], optional: [] },
  stage_started: { required: ["mode", "entry"], optional: [] },
  stage_ended: { required: ["outcome", "reason", "ms", "usage", "exit", "dropped_rows", "damaged_rows"], optional: ["class"] },
  paused: { required: ["kind", "open_id"], optional: ["step_index"] },
  resumed: { required: ["kind", "open_id", "agent", "loop", "model_requested"], optional: [] },
  model_turn: { required: ["part", "turn", "text", "cut", "stop_reason"], optional: [] },
  thinking: { required: ["part", "turn", "text", "cut"], optional: [] },
  tool_call: { required: ["part", "turn", "call_id", "name", "input"], optional: [] },
  tool_result: { required: ["part", "turn", "call_id", "name", "ok", "bytes"], optional: ["ref"] },
  tool_refused: { required: ["part", "turn", "call_id", "name", "reason", "fields"], optional: [] },
};

/** Check ids that blocked or warned. Never a field's value (AC-AP5.7). */
export interface CheckIds {
  blocked: string[];
  warned: string[];
}

export interface Usage {
  turns: number;
  usd: number;
  tool_calls: number;
}

export interface RunCard {
  type: "run_card";
  agent: string;
  loop: string;
  model_requested: string;
  platform: string;
  fixture: boolean;
  skill_tree: { head: string | null; dirty: boolean | null };
  packages: Record<string, string>;
  tools_allowed: string[];
  caps: { turns: number; usd: number; minutes: number };
  intake: { approved_sha256: string | null; run_profile: string | null; policies: Record<string, unknown> };
}

export interface StageStarted {
  type: "stage_started";
  mode: "start" | "resume";
  entry: CheckIds;
}

export interface StageEnded {
  type: "stage_ended";
  outcome: Outcome;
  reason: ReasonCode;
  class?: ReasonClass;
  ms: number;
  usage: Usage;
  exit: CheckIds;
  dropped_rows: number;
  damaged_rows: number;
}

export interface PausedRow {
  type: "paused";
  kind: PauseKind;
  open_id: string;
  step_index?: number;
}

export interface ResumedRow {
  type: "resumed";
  kind: PauseKind;
  open_id: string;
  agent: string;
  loop: string;
  model_requested: string;
}

interface ModelFields {
  part: Part;
  turn: number;
}

export interface ModelTurnRow extends ModelFields {
  type: "model_turn";
  text: string;
  cut: boolean;
  stop_reason: string | null;
}

export interface ThinkingRow extends ModelFields {
  type: "thinking";
  text: string;
  cut: boolean;
}

export interface ToolCallRow extends ModelFields {
  type: "tool_call";
  call_id: string;
  name: string;
  input: unknown;
}

export interface ToolResultRow extends ModelFields {
  type: "tool_result";
  call_id: string;
  name: string;
  ok: boolean;
  bytes: number;
  ref?: { file: string; line: number };
}

export interface ToolRefusedRow extends ModelFields {
  type: "tool_refused";
  call_id: string;
  name: string;
  reason: string;
  fields: string[];
}

/** What a caller hands the writer: a type's own fields. The writer adds the common ones. */
export type RowBody = RunCard | StageStarted | StageEnded | PausedRow | ResumedRow | ModelTurnRow | ThinkingRow | ToolCallRow | ToolResultRow | ToolRefusedRow;

export interface Common {
  schema: typeof EVENTS_SCHEMA;
  run_id: string;
  seq: number;
  at: string;
  stage: StageName;
  segment: number;
}

export type EventRow = Common & RowBody;

function isInt(value: unknown, min: number): boolean {
  return typeof value === "number" && Number.isInteger(value) && value >= min;
}

/** AC-AP5.3: the problems with one row; an empty list when it is a valid row of schema 1. Pure. */
export function validateRow(row: unknown): string[] {
  if (typeof row !== "object" || row === null || Array.isArray(row)) return ["a row is a JSON object"];
  const r = row as Record<string, unknown>;
  const problems: string[] = [];
  if (r.schema !== EVENTS_SCHEMA) problems.push(`schema is not ${EVENTS_SCHEMA}`);
  if (typeof r.run_id !== "string" || r.run_id === "") problems.push("run_id is missing or not a non-empty string");
  if (!isInt(r.seq, 1)) problems.push("seq is not an integer from 1");
  if (typeof r.at !== "string" || r.at === "") problems.push("at is missing");
  if (!(STAGE_NAMES as readonly unknown[]).includes(r.stage)) problems.push("stage is not one of the five");
  if (!isInt(r.segment, 1)) problems.push("segment is not an integer from 1");
  if (!(ROW_TYPES as readonly unknown[]).includes(r.type)) {
    problems.push(`type ${String(r.type)} is not one of the ten`);
    return problems;
  }
  const type = r.type as RowType;
  const own = ROW_FIELDS[type];
  for (const key of own.required) if (r[key] === undefined) problems.push(`${type} lacks ${key}`);
  const known = new Set<string>([...COMMON_FIELDS, ...own.required, ...own.optional]);
  for (const key of Object.keys(r)) if (!known.has(key) && r[key] !== undefined) problems.push(`${type} has no field ${key}`);
  return problems;
}
