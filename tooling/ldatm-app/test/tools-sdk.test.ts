import assert from "node:assert/strict";
import test from "node:test";

import { TOOL_DESCRIPTIONS, TOOL_NAMES, type ToolContext } from "../src/tools.js";
import { authorSchemas, buildAuthorTools, toolShapes } from "../src/tools-sdk.js";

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

test("the registered tool names are the six and each description comes from tools.ts", () => {
  const tools = buildAuthorTools({ ctx });
  assert.deepEqual(
    tools.map((item) => item.name),
    [...TOOL_NAMES],
  );
  for (const item of tools) {
    assert.equal(item.description, TOOL_DESCRIPTIONS[item.name as (typeof TOOL_NAMES)[number]]);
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

test("the registered input schemas are the shapes the strict schemas are built from", () => {
  const tools = buildAuthorTools({ ctx });
  for (const item of tools) {
    const name = item.name as (typeof TOOL_NAMES)[number];
    assert.equal(item.inputSchema, toolShapes[name], name);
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
