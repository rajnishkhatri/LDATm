import assert from "node:assert/strict";
import test from "node:test";

import { COMMON_FIELDS, ROW_FIELDS, ROW_TYPES, validateRow } from "../src/wire/events.js";
import { REASONS, REASON_PREFIXES, RUN_ENDING_KINDS, codeForEnding, deriveCode, exitCodeFor, type ReasonCode, type RunEnding } from "../src/wire/reasons.js";

const CARD = {
  schema: 1, run_id: "run-1", seq: 1, at: "2026-12-19T00:00:00.000Z", type: "run_card", stage: "author", segment: 1,
  agent: "ldatm-app", loop: "claude-sdk", model_requested: "model-m", platform: "ios", fixture: false,
  skill_tree: { head: "abc", dirty: false }, packages: { node: "22.14.0" }, tools_allowed: ["observe"],
  caps: { turns: 150, usd: 24, minutes: 60 }, intake: { approved_sha256: null, run_profile: "single", policies: {} },
};

test("AP50: validateRow refuses a row of an unknown type, a row missing run_id, and a row with one field too many", () => {
  assert.deepEqual(validateRow(CARD), []);
  assert.deepEqual(validateRow({ ...CARD, type: "chat" }), ["type chat is not one of the ten"]);
  const { run_id: _dropped, ...noRunId } = CARD;
  assert.deepEqual(validateRow(noRunId), ["run_id is missing or not a non-empty string"]);
  assert.deepEqual(validateRow({ ...CARD, secret: "x" }), ["run_card has no field secret"]);
  assert.deepEqual(validateRow({ ...CARD, agent: undefined }), ["run_card lacks agent"]);
  assert.deepEqual(validateRow({ ...CARD, seq: 0 }), ["seq is not an integer from 1"]);
  assert.deepEqual(validateRow("a row"), ["a row is a JSON object"]);
  const ended = { ...CARD, type: "stage_ended", outcome: "failed", reason: "max_turns", class: "cap", ms: 5, usage: { turns: 1, usd: 0, tool_calls: 0 }, exit: { blocked: [], warned: [] }, dropped_rows: 0, damaged_rows: 0 };
  for (const key of ["agent", "loop", "model_requested", "platform", "fixture", "skill_tree", "packages", "tools_allowed", "caps", "intake"]) delete (ended as Record<string, unknown>)[key];
  assert.deepEqual(validateRow(ended), []);
  const { class: _c, ...done } = ended;
  assert.deepEqual(validateRow({ ...done, outcome: "done", reason: "authored" }), [], "class is there only when failed");
});

test("AP50: the ten row types, the seven common fields, and model rows with part and turn", () => {
  assert.deepEqual([...ROW_TYPES], ["run_card", "stage_started", "stage_ended", "paused", "resumed", "model_turn", "thinking", "tool_call", "tool_result", "tool_refused"]);
  assert.deepEqual([...COMMON_FIELDS], ["schema", "run_id", "seq", "at", "type", "stage", "segment"]);
  for (const type of ["model_turn", "thinking", "tool_call", "tool_result", "tool_refused"] as const) assert.ok(ROW_FIELDS[type].required.includes("part") && ROW_FIELDS[type].required.includes("turn"), type);
  for (const type of ["run_card", "stage_started", "stage_ended", "paused", "resumed"] as const) assert.ok(!ROW_FIELDS[type].required.includes("part"), type);
});

/** Every kind of `RunEnding`, with the code and exit it must give. A kind left out here fails the count below. */
const ENDINGS: Array<{ ending: RunEnding; code: ReasonCode; exit: number }> = [
  { ending: { kind: "authored" }, code: "authored", exit: 0 },
  { ending: { kind: "terminal", reason: "resolve_studio: blind control" }, code: "resolve_studio", exit: 3 },
  { ending: { kind: "terminal", reason: "no_progress: device_lost" }, code: "device_lost", exit: 3 },
  { ending: { kind: "max_turns" }, code: "max_turns", exit: 3 },
  { ending: { kind: "stop_loss_usd" }, code: "stop_loss_usd", exit: 3 },
  { ending: { kind: "stop_loss_minutes" }, code: "stop_loss_minutes", exit: 3 },
  { ending: { kind: "ended_without_finalize" }, code: "ended_without_finalize", exit: 3 },
  { ending: { kind: "runner_error", className: "TypeError" }, code: "runner_error", exit: 1 },
  { ending: { kind: "runner_error", className: "refusal" }, code: "model_refusal", exit: 1 },
  { ending: { kind: "api_stop", fault: "usage_limit" }, code: "api_usage_limit", exit: 4 },
  { ending: { kind: "api_stop", fault: "auth" }, code: "api_auth", exit: 4 },
  { ending: { kind: "deferred" }, code: "ask_open", exit: 5 },
  { ending: { kind: "paused_review" }, code: "awaiting_review", exit: 5 },
  { ending: { kind: "paused_unavailable" }, code: "ask_unavailable", exit: 5 },
  { ending: { kind: "gate_refused" }, code: "gate_refused", exit: 2 },
  { ending: { kind: "still_paused" }, code: "ask_open", exit: 5 },
];

test("AP50: every way the runner ends maps to one reason code, and its exit code follows DR-AP2", () => {
  const kinds = new Set(ENDINGS.map((item) => item.ending.kind));
  assert.equal(kinds.size, RUN_ENDING_KINDS.length, "every kind of RunEnding is listed");
  assert.deepEqual([...kinds].sort(), [...RUN_ENDING_KINDS].sort());
  for (const item of ENDINGS) {
    const code = codeForEnding(item.ending);
    assert.equal(code, item.code, JSON.stringify(item.ending));
    assert.equal(exitCodeFor(code, "loop"), item.exit, code);
  }
});

test("AP50: a stored reason derives its code by the longest prefix; an unknown prefix is unmapped", () => {
  assert.equal(deriveCode("no_progress: device_lost"), "device_lost");
  assert.equal(deriveCode("no_progress: loop ended without finalize"), "ended_without_finalize");
  assert.equal(deriveCode("no_progress: runner_error refusal"), "model_refusal");
  assert.equal(deriveCode("no_progress: runner_error SDKResult"), "runner_error");
  assert.equal(deriveCode("no_progress: 3 failed acts"), "no_progress");
  assert.equal(deriveCode("api_usage_limit: unknown: API Error: 400"), "api_usage_limit");
  assert.equal(deriveCode("start_record_unavailable"), "start_record_unavailable");
  assert.equal(deriveCode("ask_stopped: the person stopped"), "ask_stopped");
  assert.equal(deriveCode("unlocated"), "unmapped");
  assert.equal(deriveCode(""), "unmapped");
  assert.equal(REASONS.unmapped.class, "unknown");
});

test("AP50 (DR-AP2): a check that can't run exits 2 on entry and 4 on exit", () => {
  assert.equal(exitCodeFor("check_unavailable", "entry"), 2);
  assert.equal(exitCodeFor("check_unavailable", "exit"), 4);
  assert.equal(exitCodeFor("entry_check_failed", "entry"), 2);
  assert.equal(exitCodeFor("exit_check_failed", "exit"), 3);
});

// --- ADR 0029 FF-29.5: the app's codes are the table's. ---

import { readFileSync } from "node:fs";
import { join } from "node:path";

import { HELPERS_DIR } from "./support/contract.js";

interface TableReason { code: string; class: string | null; outcome: string; prefixes: string[] }

/** Where the app's codes, classes, outcomes and prefixes differ from a table's. Pure. */
function reasonDrift(table: { reasons: TableReason[] }): string[] {
  const out: string[] = [];
  const mine = new Map(Object.entries(REASONS).map(([code, entry]) => [code, entry]));
  const theirs = new Map(table.reasons.map((entry) => [entry.code, entry]));
  for (const code of new Set([...mine.keys(), ...theirs.keys()])) {
    const a = mine.get(code);
    const b = theirs.get(code);
    if (a === undefined || b === undefined) {
      out.push(`${code} is only in the ${a === undefined ? "table" : "app"}`);
      continue;
    }
    if (a.class !== b.class || a.outcome !== b.outcome) out.push(`${code}: app ${a.outcome}/${String(a.class)}, table ${b.outcome}/${String(b.class)}`);
    const appPrefixes = REASON_PREFIXES.filter((item) => item.code === code).map((item) => item.prefix).sort();
    if (JSON.stringify(appPrefixes) !== JSON.stringify([...b.prefixes].sort())) out.push(`${code}: prefixes differ`);
  }
  return out;
}

test("ADR 0029 FF-29.5: the codes, classes, outcomes and prefixes in reasons.ts equal the contract table's, and every ending maps to exactly one code", () => {
  const table = JSON.parse(readFileSync(join(HELPERS_DIR, "schemas", "stage-contract.json"), "utf8")) as { reasons: TableReason[] };
  assert.deepEqual(reasonDrift(table), []);
  for (const kind of RUN_ENDING_KINDS) {
    const codes = ENDINGS.filter((item) => item.ending.kind === kind).map((item) => codeForEnding(item.ending));
    assert.ok(codes.length > 0 && codes.every((code) => code in REASONS), kind);
  }
  // Bad example: a made-up table with one more code.
  const more = { reasons: [...table.reasons, { code: "made_up", class: "agent", outcome: "failed", prefixes: ["made_up:"] }] };
  assert.deepEqual(reasonDrift(more), ["made_up is only in the table"]);
});

test("ADR 0027 FF-27.M1: the tally's list of row types is the wire's ten", () => {
  const text = readFileSync(join(HELPERS_DIR, "stage_tally.py"), "utf8");
  const line = text.split("\n").find((row) => row.startsWith("EVENT_TYPES = ("));
  assert.ok(line, "stage_tally.py has its EVENT_TYPES line");
  assert.deepEqual([...line.matchAll(/"([a-z_]+)"/g)].map((match) => match[1]), [...ROW_TYPES]);
});
