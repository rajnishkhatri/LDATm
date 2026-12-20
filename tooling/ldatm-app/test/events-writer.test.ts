import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { EventsWriter } from "../src/adapters/events-file/writer.js";
import { EVENTS_FILE, validateRow, type RowBody } from "../src/wire/events.js";
import { ROW_TEXT_CHARS } from "../src/wire/limits.js";

function dir(): string {
  return fs.mkdtempSync(path.join(os.tmpdir(), "aa-events-"));
}

function rows(runDir: string): Array<Record<string, unknown>> {
  return fs.readFileSync(path.join(runDir, EVENTS_FILE), "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as Record<string, unknown>);
}

const STARTED: RowBody = { type: "stage_started", mode: "start", entry: { blocked: [], warned: [] } };
const TURN = (text: string): RowBody => ({ type: "model_turn", part: "author", turn: 1, text, cut: false, stop_reason: null });

test("AP51 (AC-AP5.3, AC-AP5.4): the writer appends three rows, each valid, with seq 1, 2, 3 and the common fields", () => {
  const run = dir();
  try {
    const writer = new EventsWriter({ runDir: run, runId: "run-1", stage: "author", now: () => new Date("2026-12-19T00:00:00Z") });
    assert.equal(writer.segment, 1);
    assert.equal(writer.hasCard(), false);
    writer.write(STARTED);
    writer.write(TURN("I look at the screen first."));
    writer.write({ type: "stage_ended", outcome: "done", reason: "authored", ms: 5, usage: { turns: 1, usd: 0, tool_calls: 0 }, exit: { blocked: [], warned: [] }, dropped_rows: 0, damaged_rows: 0 });
    const read = rows(run);
    assert.deepEqual(read.map((row) => row.seq), [1, 2, 3]);
    for (const row of read) assert.deepEqual(validateRow(row), [], JSON.stringify(row));
    assert.deepEqual(Object.keys(read[0] ?? {}).slice(0, 7), ["schema", "run_id", "seq", "at", "type", "stage", "segment"]);
    assert.equal(read[0]?.at, "2026-12-19T00:00:00.000Z");
    assert.deepEqual(writer.counts(), { dropped: 0, damaged: 0 });
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("AP51 (AC-AP5.9): a text over the limit is cut and marked as cut", () => {
  const run = dir();
  try {
    const writer = new EventsWriter({ runDir: run, runId: "run-1", stage: "author" });
    writer.write(TURN("x".repeat(ROW_TEXT_CHARS + 10)));
    writer.write(TURN("short"));
    const [long, short] = rows(run);
    assert.equal((long?.text as string).length, ROW_TEXT_CHARS);
    assert.equal(long?.cut, true);
    assert.equal(short?.cut, false);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("AP51 (AC-AP5.1): a row that can't be written is dropped and counted, and no error reaches the caller", () => {
  const run = dir();
  try {
    fs.mkdirSync(path.join(run, EVENTS_FILE));
    const writer = new EventsWriter({ runDir: run, runId: "run-1", stage: "author" });
    assert.doesNotThrow(() => writer.write(STARTED));
    assert.doesNotThrow(() => writer.write(STARTED));
    assert.deepEqual(writer.counts(), { dropped: 2, damaged: 0 });
    assert.equal(writer.nextSeq, 3, "seq is given out before the write, so a dropped row leaves a gap");
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

/** FF-27.7: where `seq` fails to rise by one, as `at <row>: <seq>`. Pure. */
function seqBreaks(read: ReadonlyArray<Record<string, unknown>>): string[] {
  return read.flatMap((row, at) => (row.seq === at + 1 ? [] : [`at ${at + 1}: ${String(row.seq)}`]));
}

test("ADR 0027 FF-27.7: a second writer on the same file continues seq; after a torn last line it writes a newline first and counts one damaged row", () => {
  const run = dir();
  try {
    const first = new EventsWriter({ runDir: run, runId: "run-1", stage: "author" });
    first.write({ type: "run_card", agent: "ldatm-app", loop: "claude-sdk", model_requested: "m", platform: "ios", fixture: false, skill_tree: { head: null, dirty: null }, packages: {}, tools_allowed: [], caps: { turns: 1, usd: 1, minutes: 1 }, intake: { approved_sha256: null, run_profile: null, policies: {} } });
    first.write(STARTED);
    // A second process, a resume: it sees the card, continues seq, and is the stage's second segment.
    const second = new EventsWriter({ runDir: run, runId: "run-1", stage: "author" });
    assert.equal(second.hasCard(), true);
    assert.equal(second.segment, 2);
    second.write(STARTED);
    assert.deepEqual(seqBreaks(rows(run)), []);
    // A torn last line: a crash mid-write.
    fs.appendFileSync(path.join(run, EVENTS_FILE), '{"schema":1,"run_id":"run-1","seq":4,"ty');
    const third = new EventsWriter({ runDir: run, runId: "run-1", stage: "author" });
    assert.deepEqual(third.counts(), { dropped: 0, damaged: 1 });
    third.write(STARTED);
    const text = fs.readFileSync(path.join(run, EVENTS_FILE), "utf8");
    const last = JSON.parse(text.trimEnd().split("\n").at(-1) ?? "{}") as { seq?: number; segment?: number };
    assert.equal(last.seq, 4, "seq continues from the last row that parses");
    assert.equal(last.segment, 3);
    assert.ok(text.includes('"ty\n{'), "the torn line is closed by a newline before the next row");
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
  // Bad example: a writer that restarts seq at 1.
  assert.deepEqual(seqBreaks([{ seq: 1 }, { seq: 2 }, { seq: 1 }]), ["at 3: 1"]);
});
