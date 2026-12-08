import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { authorOptions, spendCap } from "../src/options.js";
import { TOOL_NAMES } from "../src/tools.js";

test("the spend cap is 24, 1, 0.5 and 0.25 and never 0", () => {
  assert.equal(spendCap(25), 24);
  assert.equal(spendCap(2), 1);
  assert.equal(spendCap(1), 0.5);
  assert.equal(spendCap(0.5), 0.25);
  for (const policy of [25, 2, 1, 0.5]) assert.ok(spendCap(policy) > 0);
  assert.throws(() => spendCap(0), /0/);
});

test("the tool list is the six names, the turn cap is 150, and there is no settings source or subagent option", () => {
  const options = authorOptions({
    model: "model-m",
    cwd: "/tmp/run-1",
    stopLossUsd: 25,
    systemPrompt: "Author contract",
  });
  assert.equal(options.maxTurns, 150);
  assert.equal(options.maxBudgetUsd, 24);
  assert.deepEqual(options.settingSources, []);
  assert.equal(Object.prototype.hasOwnProperty.call(options, "agents"), false);
  assert.deepEqual(
    (options.allowedTools ?? []).map((name) => name.split("__").at(-1)),
    [...TOOL_NAMES],
  );
  assert.equal((options.allowedTools ?? []).length, 6);
});

test("each option cites a mirror page", () => {
  const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
  const src = fs.readFileSync(path.join(appDir, "src/options.ts"), "utf8");
  for (const key of ["model", "cwd", "settingSources", "systemPrompt", "maxTurns", "maxBudgetUsd", "permissionMode", "allowedTools", "tools"]) {
    const at = src.indexOf(`\n    ${key}:`);
    assert.ok(at >= 0, key);
    const window = src.slice(Math.max(0, at - 240), at + 80);
    assert.match(window, /mirror:[\w.-]+\.md#[\w-]+/, key);
  }
});
