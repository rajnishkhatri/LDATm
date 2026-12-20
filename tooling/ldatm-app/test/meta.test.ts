import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { writeFailure } from "../src/meta.js";

const BY = { agent: "ldatm-app", model: "model-m" };
import { apiStopReason } from "../src/stages/drive.js";

function dir(): string {
  return fs.mkdtempSync(path.join(os.tmpdir(), "aa-meta-"));
}

test("section 4 failure rows set status and failure_reason", () => {
  const reasons = [
    "resolve_studio: blind control",
    "login_profile_miss: steps",
    "max_turns: 150",
    "stop_loss_usd: 1.5 of 2",
    "stop_loss_minutes: 62",
  ];
  for (const reason of reasons) {
    const run = dir();
    try {
      writeFailure(run, reason, BY);
      const meta = JSON.parse(fs.readFileSync(path.join(run, "author-meta.json"), "utf8")) as {
        status: string;
        failure_reason: string;
      };
      assert.equal(meta.status, "attempted_and_failed");
      assert.equal(meta.failure_reason, reason);
    } finally {
      fs.rmSync(run, { recursive: true, force: true });
    }
  }
});

test("an existing no_progress reason is unchanged", () => {
  // Changed by AP70 (AC-AP6.11): the reason and status are kept, and the record gains the code that reason derives.
  const run = dir();
  const original = { status: "attempted_and_failed", failure_reason: "no_progress: helper", run_id: "r1" };
  fs.writeFileSync(path.join(run, "author-meta.json"), `${JSON.stringify(original)}\n`);
  try {
    writeFailure(run, "stop_loss_minutes: 62", BY);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(run, "author-meta.json"), "utf8")), { ...original, failure_code: "no_progress", ...BY });
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("authored is unchanged", () => {
  const run = dir();
  const original = `${JSON.stringify({ status: "authored", failure_reason: null, script_path: "flow.py" })}\n`;
  fs.writeFileSync(path.join(run, "author-meta.json"), original);
  try {
    writeFailure(run, "max_turns: 150", BY);
    assert.equal(fs.readFileSync(path.join(run, "author-meta.json"), "utf8"), original);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("other keys survive a JSON round trip and no write does not produce authored", () => {
  const run = dir();
  const prior = { run_id: "run-1", notes: "keep", nested: { a: 1 } };
  fs.writeFileSync(path.join(run, "author-meta.json"), `${JSON.stringify(prior)}\n`);
  try {
    writeFailure(run, "max_turns: 150", BY);
    const meta = JSON.parse(fs.readFileSync(path.join(run, "author-meta.json"), "utf8")) as Record<string, unknown>;
    assert.equal(JSON.stringify(meta.run_id), JSON.stringify(JSON.parse(JSON.stringify(prior.run_id))));
    assert.equal(JSON.stringify(meta.notes), JSON.stringify(JSON.parse(JSON.stringify(prior.notes))));
    assert.equal(JSON.stringify(meta.nested), JSON.stringify(JSON.parse(JSON.stringify(prior.nested))));
    assert.equal(meta.status, "attempted_and_failed");
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }

  const untouched = dir();
  try {
    assert.equal(fs.existsSync(path.join(untouched, "author-meta.json")), false);
  } finally {
    fs.rmSync(untouched, { recursive: true, force: true });
  }
});

test("AP24 (AC-AP2.4): an API stop is recorded as attempted_and_failed, its reason's prefix names the class, and the API's own line follows", () => {
  const line = "unknown: API Error: 400 You have reached your specified API usage limits.";
  for (const [fault, prefix] of [["usage_limit", "api_usage_limit: "], ["auth", "api_auth: "]] as const) {
    const run = dir();
    try {
      writeFailure(run, apiStopReason(fault, line), BY);
      const meta = JSON.parse(fs.readFileSync(path.join(run, "author-meta.json"), "utf8")) as { status: string; failure_reason: string };
      assert.equal(meta.status, "attempted_and_failed");
      assert.ok(meta.failure_reason.startsWith(prefix), meta.failure_reason);
      assert.equal(meta.failure_reason.slice(prefix.length), line, "the API's own line, so the class can be worked out again");
    } finally {
      fs.rmSync(run, { recursive: true, force: true });
    }
  }
});

test("AP70 (AC-AP6.11): a failure record carries failure_code, agent and model, and the code is the one the stored reason derives", () => {
  const cases: Array<{ prior?: Record<string, unknown>; reason: string; stored: string; code: string; by?: Record<string, string> }> = [
    { reason: "max_turns: 150", stored: "max_turns: 150", code: "max_turns" },
    { reason: "api_usage_limit: API Error: 400", stored: "api_usage_limit: API Error: 400", code: "api_usage_limit" },
    { reason: "unlocated", stored: "unlocated", code: "unmapped" },
    // Another writer's reason is kept, and the code follows it.
    { prior: { status: "attempted_and_failed", failure_reason: "no_progress: device_lost" }, reason: "stop_loss_minutes: 62", stored: "no_progress: device_lost", code: "device_lost" },
    // An agent and model another writer recorded are kept.
    { prior: { status: "draft", agent: "cursor", model: "grok-4.7" }, reason: "max_turns: 150", stored: "max_turns: 150", code: "max_turns", by: { agent: "cursor", model: "grok-4.7" } },
  ];
  for (const item of cases) {
    const run = dir();
    try {
      if (item.prior !== undefined) fs.writeFileSync(path.join(run, "author-meta.json"), `${JSON.stringify(item.prior)}\n`);
      writeFailure(run, item.reason, BY);
      const meta = JSON.parse(fs.readFileSync(path.join(run, "author-meta.json"), "utf8")) as Record<string, unknown>;
      assert.equal(meta.status, "attempted_and_failed", item.reason);
      assert.equal(meta.failure_reason, item.stored, item.reason);
      assert.equal(meta.failure_code, item.code, item.reason);
      assert.deepEqual({ agent: meta.agent, model: meta.model }, item.by ?? BY, item.reason);
    } finally {
      fs.rmSync(run, { recursive: true, force: true });
    }
  }
});
