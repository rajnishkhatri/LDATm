import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import type { ToolDef } from "../src/adapters/lean/client.js";
import { toolDefs } from "../src/adapters/lean/tool-defs.js";
import { toolShapes } from "../src/tool-shapes.js";
import { REGISTERED_TOOL_NAMES, TOOL_DESCRIPTIONS } from "../src/tools.js";
import { APP_DIR } from "./support/scripted-run.js";

// LL30 (spec ldatm-author-lean-loop, AC-LL5.4; plan §2.1): what the lean loop offers a model. One definition for each
// name the dispatcher allows, with its text from `TOOL_DESCRIPTIONS` and the JSON Schema of its shared input shape.
// The golden file is written by hand from `src/tool-shapes.ts`, so a change in a shape shows as a failed comparison.

type Golden = { tools: Array<{ name: string; parameters: Record<string, unknown> }> };

const golden = JSON.parse(fs.readFileSync(path.join(APP_DIR, "test", "fixtures", "lean-tool-defs.golden.json"), "utf8")) as Golden;

/** The definition the golden file and `TOOL_DESCRIPTIONS` give for one name. */
function expected(name: string): ToolDef {
  const entry = golden.tools.find((item) => item.name === name);
  assert.ok(entry !== undefined, `the golden file has no entry for ${name}`);
  return { name, description: TOOL_DESCRIPTIONS[name as keyof typeof TOOL_DESCRIPTIONS], parameters: entry.parameters };
}

/** What differs between the definitions and the golden file, by tool name. An empty list when nothing does. */
function differences(defs: readonly ToolDef[]): string[] {
  const out: string[] = [];
  if (defs.length !== golden.tools.length) out.push(`${defs.length} definitions, and the golden file holds ${golden.tools.length}`);
  for (const def of defs) {
    try {
      assert.deepStrictEqual(def, expected(def.name));
    } catch {
      out.push(def.name);
    }
  }
  return out;
}

test("LL30 AC-LL5.4: for the eight tools, the definitions equal the golden file, each with its text from TOOL_DESCRIPTIONS", () => {
  assert.deepEqual(golden.tools.map((item) => item.name), [...REGISTERED_TOOL_NAMES], "the golden file holds the eight registered tools, in their order");
  const defs = toolDefs(REGISTERED_TOOL_NAMES);
  assert.deepEqual(defs.map((def) => def.name), [...REGISTERED_TOOL_NAMES]);
  for (const def of defs) {
    assert.equal(def.description, TOOL_DESCRIPTIONS[def.name as keyof typeof TOOL_DESCRIPTIONS], `${def.name}: the description is the one in TOOL_DESCRIPTIONS`);
    assert.deepStrictEqual(def.parameters, expected(def.name).parameters, `${def.name}: the parameters equal the golden file's`);
  }
  assert.deepEqual(differences(defs), []);
});

test("LL30 AC-LL5.4: a read segment's two names give two definitions, in the order the dispatcher allows them", () => {
  const defs = toolDefs(["ask", "read_answer"]);
  assert.deepStrictEqual(defs, [expected("ask"), expected("read_answer")]);
  assert.deepStrictEqual(toolDefs(["read_answer"]), [expected("read_answer")]);
  assert.deepStrictEqual(toolDefs([]), []);
});

test("LL30: a changed shape fails the golden comparison", () => {
  const defs = toolDefs(REGISTERED_TOOL_NAMES);
  // Three bad examples, each a definition as a changed shape would give it: a field more, a field no longer required, a type changed.
  const tamper = (name: string, change: (parameters: { properties: Record<string, unknown>; required?: string[] }) => void): ToolDef[] =>
    defs.map((def) => {
      if (def.name !== name) return def;
      const parameters = structuredClone(def.parameters) as { properties: Record<string, unknown>; required?: string[] };
      change(parameters);
      return { ...def, parameters };
    });
  assert.deepEqual(differences(tamper("observe", (p) => { p.properties.note = { type: "string" }; })), ["observe"]);
  assert.deepEqual(differences(tamper("act", (p) => { p.required = (p.required ?? []).filter((field) => field !== "rung"); })), ["act"]);
  assert.deepEqual(differences(tamper("read_answer", (p) => { p.properties.sure = { type: "string" }; })), ["read_answer"]);
  // A changed description is a changed definition too.
  assert.deepEqual(differences(defs.map((def) => (def.name === "lint" ? { ...def, description: `${def.description} More.` } : def))), ["lint"]);
  assert.deepEqual(differences(defs.slice(1)).slice(0, 1), ["7 definitions, and the golden file holds 8"]);
});

test("LL30: each definition is a closed object schema over its shared shape's own fields", () => {
  for (const def of toolDefs(REGISTERED_TOOL_NAMES)) {
    const parameters = def.parameters as { type?: unknown; properties?: Record<string, unknown>; additionalProperties?: unknown };
    assert.equal(parameters.type, "object", def.name);
    // AC-LL5.2 refuses a field outside the shape, and the definition says so to the model.
    assert.equal(parameters.additionalProperties, false, def.name);
    assert.deepEqual(Object.keys(parameters.properties ?? {}), Object.keys(toolShapes[def.name as keyof typeof toolShapes]), def.name);
  }
});

test("LL30: a name with no shared shape has no definition, and asking for one throws", () => {
  assert.throws(() => toolDefs(["observe", "made_up_tool"]), /made_up_tool/);
});
