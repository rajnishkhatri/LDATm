import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { stepActs, writePlan } from "../src/plan-schema.js";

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

// IB32: the routing fields (AC-AA4.3 row, AC-IB10.2). Code decides certainty, so no field declares it (AC-IB2.3).

const ROUTED = {
  prose_ref: [1, "E"],
  prose_targets: [{ phrase: "My Site", on: "after" }],
  binding_ref: "ask-0001",
  low_confidence: true,
};

test("prose_ref, prose_targets, binding_ref, low_confidence, helper_kind and setup_covers are accepted (AC-IB10.2)", () => {
  const dir = runDir();
  try {
    const plan = {
      steps: [step(ROUTED), step({ step_index: 1, prose_ref: [], helper_kind: "dismiss" }), step({ step_index: 2, prose_ref: [2] })],
      setup_covers: [1],
    };
    writePlan(dir, plan, { target: {} });
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, "author-plan.json"), "utf8")), plan);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("a plan or step that declares certainty, or carries any unknown field, is refused (AC-IB2.3)", () => {
  const cases: Array<[string, unknown, RegExp]> = [
    ["certain on a step", { steps: [step({ ...ROUTED, certain: true })] }, /certain/],
    ["certain on the plan", { steps: [step(ROUTED)], certain: true }, /certain|steps/],
    ["confidence on a step", { steps: [step({ confidence: 0.99 })] }, /confidence/],
    ["prose_ref not a list", { steps: [step({ prose_ref: "1" })] }, /prose_ref/],
    ["prose_ref 0", { steps: [step({ prose_ref: [0] })] }, /prose_ref/],
    ["prose_ref X", { steps: [step({ prose_ref: ["X"] })] }, /prose_ref/],
    ["an empty phrase", { steps: [step({ prose_targets: [{ phrase: "", on: "after" }] })] }, /prose_targets/],
    ["a side that is not own or after", { steps: [step({ prose_targets: [{ phrase: "My Site", on: "before" }] })] }, /prose_targets/],
    ["a target with an extra key", { steps: [step({ prose_targets: [{ phrase: "My Site", on: "own", sure: true }] })] }, /prose_targets/],
    ["a binding_ref that is not an ask id", { steps: [step({ binding_ref: "ask-1" })] }, /binding_ref/],
    ["low_confidence not a boolean", { steps: [step({ low_confidence: "yes" })] }, /low_confidence/],
    ["an unknown helper_kind", { steps: [step({ prose_ref: [], helper_kind: "skip" })] }, /helper_kind/],
    ["a helper_kind on a step a prose step names", { steps: [step({ prose_ref: [1], helper_kind: "dismiss" })] }, /helper_kind/],
    ["setup_covers not a list", { steps: [step()], setup_covers: "1" }, /setup_covers/],
    ["setup_covers with a boolean", { steps: [step()], setup_covers: [true] }, /setup_covers/],
  ];
  for (const [label, plan, reason] of cases) {
    const dir = runDir();
    try {
      assert.throws(() => writePlan(dir, plan, { target: {} }), reason, label);
      assert.equal(fs.existsSync(path.join(dir, "author-plan.json")), false, label);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  }
});

// IB54: an assist's trigger (AC-IB9.2). Only a person's review makes a step an assist (AC-IB6.7, AC-IB9.1).

const TRIGGER = { type: "XCUIElementTypeOther", label: "App Update Available" };

test("a dismiss or unplanned_screen helper step may carry assist_trigger (IB54, AC-IB9.2)", () => {
  const dir = runDir();
  try {
    const plan = {
      steps: [
        step({ prose_ref: [], helper_kind: "dismiss", assist_trigger: TRIGGER }),
        step({ step_index: 1, prose_ref: [], helper_kind: "unplanned_screen", assist_trigger: TRIGGER }),
        step({ step_index: 2, prose_ref: [1] }),
      ],
    };
    writePlan(dir, plan, { target: {} });
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, "author-plan.json"), "utf8")), plan);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("a malformed or misplaced trigger, or a field that makes a step an assist, is refused (IB54, AC-IB6.7)", () => {
  const helper = (extra: Record<string, unknown>) => step({ prose_ref: [], helper_kind: "dismiss", ...extra });
  const cases: Array<[string, unknown, RegExp]> = [
    ["a third trigger key", { steps: [helper({ assist_trigger: { ...TRIGGER, name: "notice" } })] }, /assist_trigger must be/],
    ["an empty label", { steps: [helper({ assist_trigger: { ...TRIGGER, label: "" } })] }, /assist_trigger must be/],
    ["a missing type", { steps: [helper({ assist_trigger: { label: TRIGGER.label } })] }, /assist_trigger must be/],
    ["a trigger that is not an object", { steps: [helper({ assist_trigger: TRIGGER.label })] }, /assist_trigger must be/],
    ["a trigger on a step a prose step names", { steps: [step({ prose_ref: [1], assist_trigger: TRIGGER })] }, /assist_trigger needs/],
    ["a trigger on a wait helper", { steps: [helper({ helper_kind: "wait", assist_trigger: TRIGGER })] }, /assist_trigger needs/],
    ["kind assist", { steps: [helper({ assist_trigger: TRIGGER, kind: "assist" })] }, /^Error: plan step rejected: kind$/],
    ["assist dismiss", { steps: [helper({ assist_trigger: TRIGGER, assist: "dismiss" })] }, /^Error: plan step rejected: assist$/],
    ["assist_max_firings", { steps: [helper({ assist_trigger: TRIGGER, assist_max_firings: 1 })] }, /^Error: plan step rejected: assist_max_firings$/],
  ];
  for (const [label, plan, reason] of cases) {
    const dir = runDir();
    try {
      assert.throws(() => writePlan(dir, plan, { target: {} }), (error: Error) => reason.test(String(error)), label);
      assert.equal(fs.existsSync(path.join(dir, "author-plan.json")), false, label);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  }
});

test("the plan's step filter matches the helper on a log with a detour (AC-AS8.8)", () => {
  const log = [
    { phase: "observe", step_index: 1 },
    { phase: "act", committed: true, step_index: 1, candidate_id: "failed", prose_ref: 1 },
    { phase: "observe", step_index: 1, trial_result: "failed", act_line: 2, off_path_set: { start_line: 1, return_taken: false, word: [1, "Go"] } },
    { phase: "act", committed: true, step_index: 1, candidate_id: "retry", prose_ref: 1 },
    { phase: "act", committed: true, step_index: 1, candidate_id: "probe", probe: true, helper: "probe" },
    { phase: "act", committed: true, step_index: 1, candidate_id: "back", helper: "return" },
    { phase: "act", committed: true, step_index: 1, candidate_id: "dismiss", helper: "dismiss" },
  ];
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
  const python = execFileSync(
    "python3",
    ["-B", "-c", "import json,sys\nsys.path.insert(0,'tooling/ldatm-skills-bundle/_ldatm')\nimport author_walk\nrows=json.load(sys.stdin)\nprint(json.dumps([row.get('candidate_id') for row in author_walk.step_acts(rows)]))"],
    { cwd: root, input: JSON.stringify(log), encoding: "utf8" },
  ).trim();
  const helper = JSON.parse(python) as string[];
  const local = stepActs(log).map((row) => row.candidate_id);
  assert.deepEqual(local, helper);
});

test("the plan's step filter matches the helper where a detour closes (AC-AS8.8, second review items 2 and F10)", () => {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
  const helperActs = (log: Array<Record<string, unknown>>): string[] =>
    JSON.parse(
      execFileSync(
        "python3",
        ["-B", "-c", "import json,sys\nsys.path.insert(0,'tooling/ldatm-skills-bundle/_ldatm')\nimport author_walk\nrows=json.load(sys.stdin)\nprint(json.dumps([row.get('candidate_id') for row in author_walk.step_acts(rows)]))"],
        { cwd: root, input: JSON.stringify(log), encoding: "utf8" },
      ).trim(),
    ) as string[];
  const cases: Array<{ name: string; log: Array<Record<string, unknown>>; want: string[] }> = [
    {
      name: "a failed trial that left its screen closes on the return check",
      log: [
        { phase: "observe", step_index: 1 },
        { phase: "act", committed: true, step_index: 1, candidate_id: "failed", prose_ref: 1 },
        { phase: "observe", step_index: 1, trial_result: "failed", act_line: 2, off_path_set: { start_line: 1, return_taken: false, word: [1, "Go"] } },
        { phase: "act", committed: true, step_index: 1, candidate_id: "back", helper: "return" },
        { phase: "act", committed: true, step_index: 1, candidate_id: "inside", helper: "dismiss" },
        { phase: "observe", step_index: 1, return_check: "passed" },
        { phase: "act", committed: true, step_index: 1, candidate_id: "outside", helper: "dismiss" },
        { phase: "act", committed: true, step_index: 1, candidate_id: "retry", prose_ref: 1 },
      ],
      want: ["outside", "retry"],
    },
    {
      name: "a person's pick that fails on its own screen closes on the judging line",
      log: [
        { phase: "observe", step_index: 1 },
        { phase: "act", committed: true, step_index: 1, candidate_id: "pick", prose_ref: 1, trial_for: [1, "Go"] },
        { phase: "observe", step_index: 1, trial_result: "failed", act_line: 2, lock_withdrawn: [{ prose_ref: 1, word: "Go", act_line: 2 }] },
        { phase: "act", committed: true, step_index: 1, candidate_id: "dismiss", helper: "dismiss" },
        { phase: "observe", step_index: 1 },
        { phase: "act", committed: true, step_index: 1, candidate_id: "retry", prose_ref: 1 },
      ],
      want: ["dismiss", "retry"],
    },
    {
      name: "a wrong_tap answer line waits for its return check",
      log: [
        { phase: "observe", step_index: 1 },
        { phase: "act", committed: true, step_index: 1, candidate_id: "left", prose_ref: 1, trial_for: [1, "Go"] },
        { phase: "observe", step_index: 1, trial_result: "worked", act_line: 2 },
        { phase: "ask_answer", ask_id: "q1", answers: [{ position: 0, answer: "wrong_tap", row: null }], act_line: 2, lock_withdrawn: [{ prose_ref: 1, word: "Go", act_line: 2 }] },
        { phase: "act", committed: true, step_index: 1, candidate_id: "inside", helper: "dismiss" },
        { phase: "observe", step_index: 1, return_check: "passed" },
        { phase: "act", committed: true, step_index: 1, candidate_id: "outside", helper: "dismiss" },
      ],
      want: ["outside"],
    },
    {
      name: "a failed step act that left its screen closes on the return check (AC-AS2.15)",
      log: [
        { phase: "observe", step_index: 2 },
        { phase: "act", committed: true, step_index: 2, candidate_id: "opened", prose_ref: 2, expect: "stay", settle_outcome: "departed" },
        { phase: "observe", step_index: 2, act_result: "failed", act_outcome: "left_screen", act_line: 2, off_path_set: { start_line: 1, return_taken: false, word: [2, "step 2"] } },
        { phase: "act", committed: true, step_index: 2, candidate_id: "back", helper: "return" },
        { phase: "act", committed: true, step_index: 2, candidate_id: "inside", helper: "dismiss" },
        { phase: "observe", step_index: 2, return_check: "passed" },
        { phase: "act", committed: true, step_index: 2, candidate_id: "outside", helper: "dismiss" },
        { phase: "act", committed: true, step_index: 2, candidate_id: "retry", prose_ref: 2 },
      ],
      want: ["outside", "retry"],
    },
    {
      name: "an alert after a step act judges nothing (AC-AS1.5)",
      log: [
        { phase: "observe", step_index: 2 },
        { phase: "act", committed: true, step_index: 2, candidate_id: "opened", prose_ref: 2, expect: "stay", settle_outcome: "departed" },
        { phase: "observe", step_index: 2, act_result: "alert", act_line: 2 },
        { phase: "act", committed: true, step_index: 2, candidate_id: "dismiss", helper: "dismiss" },
      ],
      want: ["opened", "dismiss"],
    },
  ];
  for (const item of cases) {
    const helper = helperActs(item.log);
    assert.deepEqual(helper, item.want, `helper: ${item.name}`);
    assert.deepEqual(stepActs(item.log).map((row) => row.candidate_id), helper, `app copy: ${item.name}`);
  }
});

test("a probe act is evidence for an ask, not the step's act, so a departed probe needs no arrival_query (AC-IB5.4)", () => {
  const dir = runDir();
  try {
    withActs(dir, [
      { step_index: 0, settle_outcome: "stayed" },
      { step_index: 0, settle_outcome: "departed", probe: true },
    ]);
    writePlan(dir, { steps: [step()] }, { target: {} });
    assert.equal(fs.existsSync(path.join(dir, "author-plan.json")), true);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
