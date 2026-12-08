import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { writePlan } from "../src/plan-schema.js";

function step(extra: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    step_index: 0,
    prose: "tap create",
    candidate_id: "c1",
    authored_rung: "id",
    ...extra,
  };
}

function runDir(): string {
  return fs.mkdtempSync(path.join(os.tmpdir(), "aa-plan-"));
}

test("a plan with selector is rejected and author-plan.json is absent", () => {
  const dir = runDir();
  const calls: string[] = [];
  try {
    assert.throws(
      () => writePlan(dir, { steps: [step({ selector: { using: "id", value: "x" } })] }, { target: {} }, () => calls.push("spawn")),
      /selector/,
    );
    assert.equal(fs.existsSync(path.join(dir, "author-plan.json")), false);
    assert.equal(calls.length, 0);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("a missing candidate_id is rejected", () => {
  const dir = runDir();
  const broken = step();
  delete broken.candidate_id;
  try {
    assert.throws(() => writePlan(dir, { steps: [broken] }, { target: {} }), /candidate_id/);
    assert.equal(fs.existsSync(path.join(dir, "author-plan.json")), false);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("a credential key under a set profile is rejected and the same key with no profile is accepted", () => {
  const intake = {
    target: { login_profile: "/tmp/pin-login.json" },
    credentials: { keys_present: ["WP_ADMIN_PASS"] },
  };
  const rejected = runDir();
  const calls: string[] = [];
  try {
    assert.throws(
      () => writePlan(rejected, { steps: [step({ text_env: "WP_ADMIN_PASS" })] }, intake, () => calls.push("spawn")),
      /WP_ADMIN_PASS|credential/,
    );
    assert.equal(fs.existsSync(path.join(rejected, "author-plan.json")), false);
    assert.equal(calls.length, 0);
  } finally {
    fs.rmSync(rejected, { recursive: true, force: true });
  }

  const accepted = runDir();
  const plan = { steps: [step({ text_env: "WP_ADMIN_PASS", precondition_query: "Create" })] };
  try {
    writePlan(accepted, plan, { target: { login_profile: null }, credentials: { keys_present: ["WP_ADMIN_PASS"] } }, () => {
      calls.push("spawn");
    });
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(accepted, "author-plan.json"), "utf8")), plan);
    assert.equal(calls.length, 0);
  } finally {
    fs.rmSync(accepted, { recursive: true, force: true });
  }
});
