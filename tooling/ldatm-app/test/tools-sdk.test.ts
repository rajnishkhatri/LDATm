import assert from "node:assert/strict";
import test from "node:test";

import { TOOL_DESCRIPTIONS, TOOL_NAMES, type ToolContext } from "../src/tools.js";
import { authorSchemas, buildAuthorTools } from "../src/tools-sdk.js";

const ctx: ToolContext = {
  runDir: "/tmp/run",
  helpersDir: "/helpers",
  pythonCmd: "python3 -B",
  appiumPython: "/opt/venv/bin/python -B",
  modelId: "model-m",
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
