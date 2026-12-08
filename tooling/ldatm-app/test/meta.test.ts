import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { writeFailure } from "../src/meta.js";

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
      writeFailure(run, reason);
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
  const run = dir();
  const original = `${JSON.stringify({ status: "attempted_and_failed", failure_reason: "no_progress: helper", run_id: "r1" })}\n`;
  fs.writeFileSync(path.join(run, "author-meta.json"), original);
  try {
    writeFailure(run, "stop_loss_minutes: 62");
    assert.equal(fs.readFileSync(path.join(run, "author-meta.json"), "utf8"), original);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("authored is unchanged", () => {
  const run = dir();
  const original = `${JSON.stringify({ status: "authored", failure_reason: null, script_path: "flow.py" })}\n`;
  fs.writeFileSync(path.join(run, "author-meta.json"), original);
  try {
    writeFailure(run, "max_turns: 150");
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
    writeFailure(run, "max_turns: 150");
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
