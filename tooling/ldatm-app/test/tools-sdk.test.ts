import assert from "node:assert/strict";
import test from "node:test";

import { STEP_KEYS } from "../src/plan-schema.js";
import { REGISTERED_TOOL_NAMES, TOOL_DESCRIPTIONS, TOOL_NAMES, type ToolContext } from "../src/tools.js";
import { buildAuthorTools } from "../src/adapters/claude-sdk/tools-sdk.js";
import { authorSchemas, toolShapes } from "../src/tool-shapes.js";

const ctx: ToolContext = {
  runDir: "/tmp/run",
  helpersDir: "/helpers",
  pythonCmd: "python3 -B",
  appiumPython: "/opt/venv/bin/python -B",
  modelId: "model-m",
  ledgerPath: "/subjects/ledger/authored.jsonl",
  intake: { target: { login_profile: null }, credentials: { keys_present: [] } },
  execFile: async () => ({ code: 0, stdout: "", stderr: "" }),
};

test("the registered tool names are the eight, read_answer last, and each description comes from tools.ts (FA41)", () => {
  const tools = buildAuthorTools({ ctx });
  assert.deepEqual(
    tools.map((item) => item.name),
    ["observe", "act", "write_plan", "stamp", "lint", "finalize", "ask", "read_answer"],
  );
  assert.deepEqual(tools.map((item) => item.name), [...REGISTERED_TOOL_NAMES]);
  for (const item of tools) {
    assert.equal(item.description, TOOL_DESCRIPTIONS[item.name as (typeof REGISTERED_TOOL_NAMES)[number]]);
  }
});

test("each input schema rejects a field outside the plan table", () => {
  assert.equal(authorSchemas.observe.safeParse({ step_index: 0, xml: "/tmp/x" }).success, false);
  assert.equal(authorSchemas.act.safeParse({ step_index: 0, candidate_id: "c", rung: "id", gesture: "tap", selector: {} }).success, false);
  assert.equal(authorSchemas.write_plan.safeParse({ steps: [], selector: "no" }).success, false);
  assert.equal(authorSchemas.stamp.safeParse({ profile: "/tmp/p" }).success, false);
  assert.equal(authorSchemas.lint.safeParse({ run: "/tmp" }).success, false);
  assert.equal(authorSchemas.finalize.safeParse({ agent: "cursor" }).success, false);
});

test("a plan step may carry arrival_query and deadline_s, and an act still may not (AC-IB1.1, AC-IB1.5)", () => {
  const planStep = { step_index: 0, prose: "tap publish", candidate_id: "c1", authored_rung: "id" };
  assert.equal(
    authorSchemas.write_plan.safeParse({ steps: [{ ...planStep, arrival_query: "publishedNotice", deadline_s: 30 }] }).success,
    true,
  );
  assert.equal(authorSchemas.write_plan.safeParse({ steps: [{ ...planStep, arrival_query: 7 }] }).success, false);
  assert.equal(
    authorSchemas.act.safeParse({ step_index: 0, candidate_id: "c", rung: "id", gesture: "tap", arrival_query: "x" }).success,
    false,
  );
});

test("a plan step may carry assist_trigger, exactly type and label, and never a field that makes it an assist (IB54)", () => {
  const helper = { step_index: 0, prose: "dismiss the notice", candidate_id: "c1", authored_rung: "id", prose_ref: [], helper_kind: "dismiss" };
  const trigger = { type: "XCUIElementTypeOther", label: "App Update Available" };
  assert.equal(authorSchemas.write_plan.safeParse({ steps: [{ ...helper, assist_trigger: trigger }] }).success, true);
  assert.equal(authorSchemas.write_plan.safeParse({ steps: [{ ...helper, assist_trigger: { ...trigger, name: "x" } }] }).success, false);
  assert.equal(authorSchemas.write_plan.safeParse({ steps: [{ ...helper, assist_trigger: { label: trigger.label } }] }).success, false);
  for (const extra of [{ kind: "assist" }, { assist: "dismiss" }, { assist_max_firings: 1 }]) {
    assert.equal(
      authorSchemas.write_plan.safeParse({ steps: [{ ...helper, assist_trigger: trigger, ...extra }] }).success,
      false,
      JSON.stringify(extra),
    );
  }
});

test("the SDK step shape names exactly the step fields writePlan accepts (IB54)", () => {
  // A field in one and not the other is dropped or refused before the handler sees it.
  assert.deepEqual(Object.keys(toolShapes.write_plan.steps.element.shape).sort(), [...STEP_KEYS].sort());
});

test("the registered input schemas are the shapes the strict schemas are built from", () => {
  const tools = buildAuthorTools({ ctx });
  for (const item of tools) {
    const name = item.name as (typeof REGISTERED_TOOL_NAMES)[number];
    assert.equal(item.inputSchema, toolShapes[name], name);
    // ask is a strict union of two objects (AS59); its members are checked in the test below.
    if (name === "ask") continue;
    assert.deepEqual(Object.keys(authorSchemas[name].shape), Object.keys(toolShapes[name]), name);
  }
  assert.deepEqual(Object.keys(toolShapes.observe), ["step_index"]);
  assert.deepEqual(Object.keys(toolShapes.stamp), []);
  assert.deepEqual(Object.keys(toolShapes.lint), []);
  assert.deepEqual(Object.keys(toolShapes.finalize), []);
});

test("a field outside the shape that reaches a handler is refused with no spawn", async () => {
  let spawns = 0;
  const counting: ToolContext = {
    ...ctx,
    execFile: async () => {
      spawns += 1;
      return { code: 0, stdout: "", stderr: "" };
    },
  };
  const tools = buildAuthorTools({ ctx: counting });
  const extra: Record<string, Record<string, unknown>> = {
    observe: { step_index: 0, xml: "/etc/passwd" },
    act: { step_index: 0, candidate_id: "c1", rung: "id", gesture: "tap", selector: { id: "x" } },
    stamp: { profile: "/tmp/p" },
    lint: { run: "/tmp" },
    finalize: { agent: "cursor" },
  };
  for (const [name, args] of Object.entries(extra)) {
    const item = tools.find((entry) => entry.name === name);
    assert.ok(item, name);
    const out = await item.handler(args, {});
    assert.equal(out.isError, true, name);
  }
  assert.equal(spawns, 0);
});

test("act takes a prose step, a probe, and a refusal's next move (AC-AS10.1, AC-AS10.5)", async () => {
  const base = { step_index: 1, candidate_id: "c1", rung: "id", gesture: "tap" };
  assert.equal(authorSchemas.act.safeParse({ ...base, prose_ref: 1, expect: "leave", confidence: 0.9, reason: "the label" }).success, true);
  assert.equal(authorSchemas.act.safeParse({ ...base, prose_ref: [1] }).success, false);
  assert.equal(authorSchemas.act.safeParse({ ...base, prose_ref: "E" }).success, false);
  assert.equal(
    authorSchemas.act.safeParse({ ...base, helper: "probe", probe_for: [1, "Home"], confidence: 0.8 }).success,
    true,
  );
  const sentence = "The row matches a word the test says not to tap.";
  const tools = buildAuthorTools({
    ctx: {
      ...ctx,
      execFile: async () => ({
        code: 2,
        stdout: JSON.stringify({ refused: "dont_tap", next: "other_row", sentence }),
        stderr: "",
      }),
    },
  });
  const act = tools.find((item) => item.name === "act");
  assert.ok(act);
  const out = await act.handler({ ...base, prose_ref: 1, expect: "leave", confidence: 0.9, reason: "the label" }, {});
  const text = out.content.map((part) => ("text" in part ? part.text : "")).join("\n");
  assert.equal(text.includes("other_row"), true, text);
  assert.equal(text.includes(sentence), true, text);
  assert.equal(text.includes("Try a different candidate"), false, text);
  const credential = buildAuthorTools({
    ctx: {
      ...ctx,
      execFile: async () => ({
        code: 2,
        stdout: JSON.stringify({ refused: "free_text_credential", next: "fix_call", sentence: "Repeat the call with the field put right." }),
        stderr: "",
      }),
    },
  });
  const again = credential.find((item) => item.name === "act");
  assert.ok(again);
  const held = await again.handler({ ...base, prose_ref: 1, expect: "leave", confidence: 0.9, reason: "the label" }, {});
  const heldText = held.content.map((part) => ("text" in part ? part.text : "")).join("\n");
  assert.equal(heldText.includes("Repeat the call with the field put right."), true, heldText);
  assert.equal(heldText.includes("Try a different candidate"), false, heldText);
});

test("the ask schema takes the decision form and the signed form, and nothing between them (AC-AS10.1(g)-(m), (p))", () => {
  const decision = { phrase: "Continue", prose_ref: 1, step_index: 0, rows: ["c1", "c2"], pick: "c1", reasoning: "The first is the button.", confidence: 0.6 };
  const none = { phrase: "My Site", prose_ref: "E", step_index: 1, rows: [], pick: null, reasoning: "No item shows it.", confidence: null };
  const form = { observe_path: "sources/observe-0001.xml", step_index: 0, decisions: [decision, none] };
  assert.equal(authorSchemas.ask.safeParse(form).success, true, "the decision form, at step_index 0, with a null pick and empty rows");
  const signed = { step_index: 1, trigger: "T2", prose_step: "2", proposal: "Allow it.", reason: "The test needs photos.", rows: ["c1"], observe_path: "sources/observe-0002.xml" };
  assert.equal(authorSchemas.ask.safeParse(signed).success, true, "the signed form, as signed");
  assert.equal(authorSchemas.ask.safeParse({ ...signed, phrase: "Allow" }).success, true);
  for (const [label, input] of [
    ["the signed form at step_index 0", { ...signed, step_index: 0 }],
    ["both forms at once", { ...form, proposal: "Allow it.", reason: "r" }],
    ["late (AC-AS10.1(n))", { ...form, late: false }],
    ["prose_ref 0", { ...form, decisions: [{ ...decision, prose_ref: 0 }] }],
    ["prose_ref as a list", { ...form, decisions: [{ ...decision, prose_ref: [1] }] }],
    ["a decision with no pick field", { ...form, decisions: [{ phrase: "Continue", prose_ref: 1, step_index: 0, rows: [], reasoning: "r", confidence: null }] }],
    ["a decision with an extra field", { ...form, decisions: [{ ...decision, cause: "conflicting" }] }],
    ["a negative step_index", { ...form, step_index: -1 }],
    ["no observe_path", { step_index: 0, decisions: [decision] }],
  ] as const) {
    assert.equal(authorSchemas.ask.safeParse(input).success, false, label);
  }
  // The registered shape is the superset of both forms' fields: the SDK drops a field outside it before the handler.
  assert.deepEqual(
    Object.keys(toolShapes.ask).sort(),
    ["decisions", "observe_path", "phrase", "proposal", "prose_step", "reason", "rows", "step_index", "trigger"],
  );
  assert.deepEqual([...TOOL_NAMES].length, 7, "the device segment's closed tool set is still seven names");
  assert.deepEqual([...REGISTERED_TOOL_NAMES].length, 8, "and the server registers eight (FA41)");
});
