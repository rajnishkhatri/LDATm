import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { writeSessionRecord } from "../src/session-record.js";

test("agent-session.json stores the session fields and not a tool input", () => {
  const run = fs.mkdtempSync(path.join(os.tmpdir(), "aa-session-"));
  try {
    writeSessionRecord(run, {
      session_id: "sess-1",
      model_id: "model-m",
      turn_count: 4,
      spend_usd: 1.25,
      ended_by: "authored",
      tool_calls: [{ name: "act", exit_code: 0, input: { text: "fixture-secret-991" } }],
    });
    const raw = fs.readFileSync(path.join(run, "agent-session.json"), "utf8");
    const body = JSON.parse(raw) as Record<string, unknown>;
    assert.deepEqual(Object.keys(body).sort(), [
      "ended_by",
      "model_id",
      "session_id",
      "spend_label",
      "spend_usd",
      "tool_calls",
      "turn_count",
    ]);
    assert.equal(body.spend_label, "estimate");
    assert.equal(typeof body.spend_usd, "number");
    assert.equal(raw.includes("fixture-secret-991"), false);
    assert.deepEqual(body.tool_calls, [{ name: "act", exit_code: 0 }]);
    assert.deepEqual(Object.keys((body.tool_calls as Record<string, unknown>[])[0]).sort(), ["exit_code", "name"]);
    assert.equal(Object.hasOwn(body, "fixture_acts"), false);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("fixture_acts is written only when the run passes rows, and only as the four keys", () => {
  const run = fs.mkdtempSync(path.join(os.tmpdir(), "aa-session-fix-"));
  try {
    const row = {
      step_index: 2,
      candidate_id: "c-named",
      rung: "text",
      gesture: "tap",
      text: "hello",
      text_env: "WP_ADMIN_PASS",
    };
    writeSessionRecord(run, {
      session_id: "sess-fix",
      model_id: "model-m",
      turn_count: 1,
      spend_usd: 0,
      ended_by: "ended_without_finalize",
      tool_calls: [{ name: "act", exit_code: 2 }],
      fixture_acts: [row],
    });
    const raw = fs.readFileSync(path.join(run, "agent-session.json"), "utf8");
    const body = JSON.parse(raw) as { fixture_acts?: Array<Record<string, unknown>> };
    assert.deepEqual(body.fixture_acts, [
      { step_index: 2, candidate_id: "c-named", rung: "text", gesture: "tap" },
    ]);
    assert.equal(raw.includes("hello"), false);
    assert.equal(raw.includes("WP_ADMIN_PASS"), false);
    assert.deepEqual(Object.keys(body.fixture_acts?.[0] ?? {}).sort(), ["candidate_id", "gesture", "rung", "step_index"]);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("fixture_plans is written only when the run passes plans, and only as candidate_ids", () => {
  const run = fs.mkdtempSync(path.join(os.tmpdir(), "aa-session-plan-"));
  try {
    const base = {
      session_id: "sess-fix",
      model_id: "model-m",
      turn_count: 2,
      spend_usd: 0,
      ended_by: "ended_without_finalize",
      tool_calls: [{ name: "write_plan", exit_code: 0 }],
    };
    // CQ-AA15: every accepted plan of a fixture run, so a row planned and then overwritten is still graded.
    const plans = [
      { candidate_ids: ["c3", "c45"], prose: "Pick Default." },
      { candidate_ids: [] },
    ];
    writeSessionRecord(run, { ...base, fixture_acts: [], fixture_plans: plans });
    const raw = fs.readFileSync(path.join(run, "agent-session.json"), "utf8");
    const body = JSON.parse(raw) as { fixture_plans?: Array<Record<string, unknown>> };
    assert.deepEqual(body.fixture_plans, [{ candidate_ids: ["c3", "c45"] }, { candidate_ids: [] }]);
    assert.equal(raw.includes("Pick Default"), false);

    writeSessionRecord(run, base);
    const live = JSON.parse(fs.readFileSync(path.join(run, "agent-session.json"), "utf8")) as Record<string, unknown>;
    assert.equal(Object.hasOwn(live, "fixture_plans"), false);

    fs.rmSync(path.join(run, "agent-session.json"));
    assert.throws(
      () => writeSessionRecord(run, { ...base, fixture_acts: [], fixture_plans: [{ candidate_ids: ["c3", ""] }] }),
      /fixture_plans candidate_id is empty/,
    );
    assert.equal(fs.existsSync(path.join(run, "agent-session.json")), false);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});
