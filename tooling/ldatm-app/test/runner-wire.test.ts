import assert from "node:assert/strict";
import fs, { readFileSync } from "node:fs";
import os from "node:os";
import path, { join } from "node:path";
import test from "node:test";

import { EventsWriter } from "../src/adapters/events-file/writer.js";
import type { StageOutcome } from "../src/ports/stage.js";
import { EVENTS_FILE, EVENTS_SCHEMA, PAUSE_KINDS, ROW_FIELDS, ROW_TYPES, validateRow, type PausedRow, type ResumedRow } from "../src/wire/events.js";
import { REASONS, exitCodeFor, type ReasonCode, type Side } from "../src/wire/reasons.js";
import { HELPERS_DIR } from "./support/contract.js";

// The stage runner's additions to the wire lists (spec ldatm-stage-runner, DR-SR4 and DR-SR2; tasks SR11 and SR12).
// The parity of the two reason lists is FF-29.5's, in `wire.test.ts`, which this file doesn't repeat.

interface TableReason { code: string; class: string | null; outcome: string; prefixes: string[] }

/** DR-SR4, row for row: the code, its outcome, its class, and its exit code. */
const RUNNER_REASONS: ReadonlyArray<{ code: ReasonCode; outcome: string; class: string | null; exit: number }> = [
  { code: "stage_done", outcome: "done", class: null, exit: 0 },
  { code: "awaiting_approval", outcome: "paused", class: null, exit: 5 },
  { code: "provision_failed", outcome: "failed", class: "infra", exit: 4 },
  { code: "helper_unavailable", outcome: "failed", class: "infra", exit: 4 },
  { code: "run_stopped", outcome: "failed", class: "person", exit: 3 },
];

test("SR11 (DR-SR4; AC-SR5.1, AC-SR5.2, AC-SR7.3): the runner's five reason codes are in the app's list and in the contract table, and each has DR-SR4's exit code", () => {
  const table = JSON.parse(readFileSync(join(HELPERS_DIR, "schemas", "stage-contract.json"), "utf8")) as { reasons: TableReason[] };
  for (const want of RUNNER_REASONS) {
    const mine = REASONS[want.code];
    assert.deepEqual({ outcome: mine.outcome, class: mine.class }, { outcome: want.outcome, class: want.class }, want.code);
    const theirs = table.reasons.filter((entry) => entry.code === want.code);
    assert.deepEqual(theirs, [{ code: want.code, class: want.class, outcome: want.outcome, prefixes: [] }], `${want.code} in the table`);
    // A stage with no model has no loop side; the code's exit is the same wherever it arose.
    for (const side of ["loop", "entry", "exit"] satisfies Side[]) assert.equal(exitCodeFor(want.code, side), want.exit, `${want.code} on ${side}`);
  }
  // DR-SR4: five codes, so the closed list goes from 26 to 31, in both places.
  assert.equal(Object.keys(REASONS).length, 31);
  assert.equal(table.reasons.length, 31);
  // The sixth code of the first draft went with the resolve stage (the owner's answer E3).
  assert.equal("awaiting_walkthrough" in REASONS, false);
  assert.equal(table.reasons.some((entry) => entry.code === "awaiting_walkthrough"), false);
});

test("SR12 (AC-SR3.7, DR-SR2; the owner's answer A4): a paused and a resumed row of kind approval are rows of schema 1, and a stage outcome can carry the kind", () => {
  // DR-SR2's closed list: the three kinds the Author stage has, and the one the intake's Glance form adds.
  assert.deepEqual([...PAUSE_KINDS], ["approval", "ask", "review", "unavailable"]);
  const paused: PausedRow = { type: "paused", kind: "approval", open_id: "glance" };
  // AC-SR9.4: a stage with no model names the runner, and no loop and no model.
  const resumed: ResumedRow = { type: "resumed", kind: "approval", open_id: "glance", agent: "ldatm-app/runner", loop: "none", model_requested: "none" };
  const outcome: StageOutcome = { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
  assert.equal(outcome.outcome === "paused" && outcome.pause.kind, "approval");
  const run = fs.mkdtempSync(path.join(os.tmpdir(), "sr-wire-"));
  try {
    const writer = new EventsWriter({ runDir: run, runId: "run-1", stage: "intake" });
    writer.write(paused);
    writer.write(resumed);
    const rows = readFileSync(path.join(run, EVENTS_FILE), "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as Record<string, unknown>);
    assert.deepEqual(rows.map((row) => [row.type, row.kind, row.open_id, row.stage, row.schema]), [
      ["paused", "approval", "glance", "intake", 1],
      ["resumed", "approval", "glance", "intake", 1],
    ]);
    for (const row of rows) assert.deepEqual(validateRow(row), [], JSON.stringify(row));
    assert.deepEqual(writer.counts(), { dropped: 0, damaged: 0 });
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
  // No new row type and no new field: the schema number stays 1 (ADR 0027, rule 5; AC-SR9.2).
  assert.equal(EVENTS_SCHEMA, 1);
  assert.equal(ROW_TYPES.length, 10);
  assert.deepEqual(ROW_FIELDS.paused, { required: ["kind", "open_id"], optional: ["step_index"] });
  assert.deepEqual(ROW_FIELDS.resumed, { required: ["kind", "open_id", "agent", "loop", "model_requested"], optional: [] });
});
