import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { buildAuthorTools } from "../src/adapters/claude-sdk/tools-sdk.js";
import { askSchemaFor, authorSchemas, toolShapes } from "../src/tool-shapes.js";
import { REGISTERED_TOOL_NAMES, type RegisteredToolName, type ToolContext } from "../src/tools.js";

// LL20 (spec ldatm-author-lean-loop, AC-LL5.2, AC-LL1.9; plan §1 choice 4): the tool input shapes and the strict
// schemas live in one neutral file that both model loops import. No helper is spawned here.

const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src");

const ctx: ToolContext = {
  runDir: "/tmp/run",
  helpersDir: "/helpers",
  pythonCmd: "python3 -B",
  appiumPython: "/opt/venv/bin/python -B",
  modelId: "model-m",
  ledgerPath: "/subjects/ledger/authored.jsonl",
  intake: { target: { login_profile: null }, credentials: { keys_present: [] } },
  execFile: async () => {
    throw new Error("no helper is spawned in this test");
  },
};

/** One input each strict schema takes. `ask` has two forms; both are here. */
const GOOD: Record<RegisteredToolName, Record<string, unknown>> = {
  observe: { step_index: 0 },
  act: { step_index: 0, candidate_id: "c1", rung: "id", gesture: "tap" },
  write_plan: { steps: [{ step_index: 0, prose: "tap publish", candidate_id: "c1", authored_rung: "id" }] },
  stamp: {},
  lint: {},
  finalize: {},
  ask: { step_index: 1, trigger: "T2", prose_step: "2", proposal: "Allow it.", reason: "The test needs photos.", rows: ["c1"], observe_path: "sources/observe-0002.xml" },
  read_answer: { ask_id: "a1", summary: "The person picked the first row.", sure: true, answers: [{ decision: 0, answer: "pick", row: "c1", quote: "the first" }] },
};
const DECISION_FORM = { observe_path: "sources/observe-0001.xml", step_index: 0, decisions: [] };

test("LL20: the shared shapes are one per registered tool, and they are the objects tools-sdk.ts registers with the SDK", () => {
  assert.deepEqual(Object.keys(toolShapes), [...REGISTERED_TOOL_NAMES]);
  assert.deepEqual(Object.keys(authorSchemas), [...REGISTERED_TOOL_NAMES]);
  const tools = buildAuthorTools({ ctx });
  assert.equal(tools.length, REGISTERED_TOOL_NAMES.length);
  for (const item of tools) {
    // The same object, not a copy: a change to a shared shape is a change to what the Claude path registers.
    assert.equal(item.inputSchema, toolShapes[item.name as RegisteredToolName], item.name);
  }
});

test("LL20 AC-LL5.2: each strict schema takes a good input and refuses the same input with one field too many", () => {
  for (const name of REGISTERED_TOOL_NAMES) {
    assert.equal(authorSchemas[name].safeParse(GOOD[name]).success, true, `${name} takes its good input`);
    assert.equal(authorSchemas[name].safeParse({ ...GOOD[name], made_up: 1 }).success, false, `${name} refuses a field too many`);
  }
  assert.equal(authorSchemas.ask.safeParse(DECISION_FORM).success, true, "the decision form");
  assert.equal(authorSchemas.ask.safeParse({ ...DECISION_FORM, made_up: 1 }).success, false, "the decision form with a field too many");
  // A value of the wrong kind and a missing field are refused too.
  assert.equal(authorSchemas.observe.safeParse({ step_index: "0" }).success, false);
  assert.equal(authorSchemas.act.safeParse({ step_index: 0, rung: "id", gesture: "tap" }).success, false);
  // An input that isn't an object at all.
  for (const name of REGISTERED_TOOL_NAMES) assert.equal(authorSchemas[name].safeParse("{}").success, false, `${name} refuses a string`);
});

test("LL20: a refused ask input is read against the form it holds, so the first issue names that form's field", () => {
  const decision = askSchemaFor({ ...DECISION_FORM, step_index: -1 }).safeParse({ ...DECISION_FORM, step_index: -1 });
  assert.equal(decision.success, false);
  assert.deepEqual(decision.error?.issues[0]?.path, ["step_index"]);
  const signed = askSchemaFor({ ...GOOD.ask, trigger: "T9" }).safeParse({ ...GOOD.ask, trigger: "T9" });
  assert.equal(signed.success, false);
  assert.deepEqual(signed.error?.issues[0]?.path, ["trigger"]);
});

test("LL20: src/tool-shapes.ts imports zod and nothing else, and tools-sdk.ts gets the shapes from it", () => {
  const specs = (file: string): string[] => [...fs.readFileSync(path.join(SRC, file), "utf8").matchAll(/^(?:import|export)\b[^;]*?\bfrom\s+"([^"]+)"/gms)].map((hit) => hit[1] ?? "");
  assert.deepEqual(specs("tool-shapes.ts"), ["zod"]);
  assert.ok(specs("adapters/claude-sdk/tools-sdk.ts").includes("../../tool-shapes.js"));
  // Bad example: the same reading finds a second import in a made-up text.
  const madeUp = 'import { z } from "zod";\nimport { AUTHOR_SERVER } from "./adapters/claude-sdk/options.js";\n';
  assert.deepEqual([...madeUp.matchAll(/^(?:import|export)\b[^;]*?\bfrom\s+"([^"]+)"/gms)].map((hit) => hit[1]), ["zod", "./adapters/claude-sdk/options.js"]);
  // tools-sdk.ts declares no zod shape of its own any more.
  assert.equal(/\bz\.(object|string|number|enum|array|union|tuple|boolean|literal)\(/.test(fs.readFileSync(path.join(SRC, "adapters/claude-sdk/tools-sdk.ts"), "utf8")), false);
});
