// The page's limits module, read by Node with no build step: node --test tests/limits.test.mjs
import assert from "node:assert/strict";
import test from "node:test";

import * as limits from "../static/limits.mjs";

test("FF-32.17 (ADR 0032): every export of limits.mjs is a plain number above zero", () => {
  const names = Object.keys(limits);
  assert.ok(names.length > 0, "limits.mjs exports nothing");
  for (const name of names) {
    assert.equal(typeof limits[name], "number", `${name} is not a number`);
    assert.ok(Number.isFinite(limits[name]) && limits[name] > 0, `${name} is not above zero`);
  }
});

test("FF-32.17 (ADR 0032): the page's module holds DR-CN13's stream cap and body limit under their names", () => {
  assert.ok(Number.isInteger(limits.OPEN_STREAMS));
  assert.ok(Number.isInteger(limits.COMMAND_BODY_BYTES));
});
