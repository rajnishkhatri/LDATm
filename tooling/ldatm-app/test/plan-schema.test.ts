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

/** author-steps.jsonl with one committed act per entry, as the act helper appends them. */
function withActs(dir: string, acts: Array<Record<string, unknown>>): void {
  const lines = acts.map((act) => JSON.stringify({ phase: "act", committed: true, ...act }));
  fs.writeFileSync(path.join(dir, "author-steps.jsonl"), `${lines.join("\n")}\n`);
}

test("arrival_query, deadline_s and a claim with no in-progress query are accepted (AC-IB1.1, AC-IB1.2, AC-IB1.5)", () => {
  const dir = runDir();
  const plan = {
    steps: [
      step({ arrival_query: "publishedNotice", deadline_s: 30, completion_claim: true, finished_query: "publishedNotice" }),
    ],
  };
  try {
    withActs(dir, [{ step_index: 0, settle_outcome: "departed" }]);
    writePlan(dir, plan, { target: {} });
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, "author-plan.json"), "utf8")), plan);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("a departed step with no arrival_query is refused and no plan is written (AC-IB1.1)", () => {
  for (const missing of [{}, { arrival_query: "" }, { arrival_query: null }]) {
    const dir = runDir();
    try {
      withActs(dir, [
        { step_index: 0, settle_outcome: "stayed" },
        { step_index: 0, settle_outcome: "departed" },
      ]);
      assert.throws(() => writePlan(dir, { steps: [step(missing)] }, { target: {} }), /arrival_query/);
      assert.equal(fs.existsSync(path.join(dir, "author-plan.json")), false);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  }
});

test("a step whose committed act stayed needs no arrival_query", () => {
  const dir = runDir();
  try {
    withActs(dir, [
      { step_index: 0, settle_outcome: "departed", committed: false },
      { step_index: 0, settle_outcome: "stayed" },
    ]);
    writePlan(dir, { steps: [step()] }, { target: {} });
    assert.equal(fs.existsSync(path.join(dir, "author-plan.json")), true);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("deadline_s outside 15 to 120 is refused (AC-IB1.5)", () => {
  for (const deadline of [14, 121, true, "30", Number.NaN]) {
    const dir = runDir();
    try {
      assert.throws(
        () => writePlan(dir, { steps: [step({ arrival_query: "publishedNotice", deadline_s: deadline })] }, { target: {} }),
        /deadline_s/,
        String(deadline),
      );
      assert.equal(fs.existsSync(path.join(dir, "author-plan.json")), false);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  }
});

test("a jsonl line that is not JSON refuses the plan rather than skipping the departed check", () => {
  const dir = runDir();
  try {
    fs.writeFileSync(path.join(dir, "author-steps.jsonl"), "{not json\n");
    assert.throws(() => writePlan(dir, { steps: [step()] }, { target: {} }), /not JSON/);
    assert.equal(fs.existsSync(path.join(dir, "author-plan.json")), false);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
