// The page's self-check block, read by Node with no build step: node --test tests/selfcheck.test.mjs
// No browser: the document's rectangles are a stand-in's. The judging is selfcheck.py's, tested in test_selfcheck.py.
import assert from "node:assert/strict";
import test from "node:test";

import { asked, measure } from "../static/selfcheck.mjs";

/** A node with a rectangle, a tag, an id and a class. */
const node = (tagName, rect, attrs = {}) => ({ tagName, id: attrs.id ?? "", getAttribute: (name) => attrs[name] ?? null, getBoundingClientRect: () => rect });
const rect = (left, top, width, height) => ({ left, top, width, height });

function documentOf(nodes) {
  const byId = new Map(nodes.filter((one) => one.id !== "").map((one) => [one.id, one]));
  return {
    documentElement: { scrollWidth: 375 },
    getElementById: (id) => byId.get(id) ?? null,
    querySelectorAll: (selector) => (selector.startsWith("#") ? nodes.filter((one) => selector.split(", ").includes(`#${one.id}`)) : nodes.filter((one) => ["BUTTON", "A", "INPUT"].includes(one.tagName))),
    querySelector: (selector) => nodes.find((one) => selector.includes(`"${one.getAttribute("data-do")}"`)) ?? null,
  };
}

test("AC-CN5.4 to 5.8 (ADR 0032): the page measures its regions, their order, its low controls, its Send button and its script errors", () => {
  const nodes = [
    node("SECTION", rect(0, 100, 375, 200.4), { id: "needs" }),
    node("SECTION", rect(0, 300.4, 375, 400), { id: "device" }),
    node("SECTION", rect(0, 700.6, 375, 900), { id: "timeline" }),
    node("A", rect(-9999, 0, 1, 1), { class: "skip" }),
    node("BUTTON", rect(10, 10, 100, 44)),
    node("BUTTON", rect(10, 60, 100, 32.2), { class: "run-button" }),
    node("BUTTON", rect(10, 820, 100, 44), { "data-do": "send" }),
  ];
  const block = measure(documentOf(nodes), { innerWidth: 375, innerHeight: 812 }, 0);
  assert.deepEqual(block.regions.needs, { left: 0, top: 100, width: 375, height: 200 });
  assert.deepEqual(block.order, ["needs", "device", "timeline"]);
  assert.equal(block.controls, 3, "a control too small to see is not counted");
  assert.deepEqual(block.low, ["button.run-button 32"]);
  assert.deepEqual(block.send, { left: 10, top: 820, width: 100, height: 44, inside: false });
  assert.deepEqual([block.width, block.height, block.scrollWidth, block.errors], [375, 812, 375, 0]);
  // A page with no Send button and no region of that name says so.
  const bare = measure(documentOf([node("SECTION", rect(0, 0, 10, 10), { id: "needs" })]), { innerWidth: 10, innerHeight: 10 }, 2);
  assert.deepEqual([bare.send, bare.regions.device, bare.errors], [null, null, 2]);
});

test("the plan's §5: only ?selfcheck=1 asks for the block", () => {
  assert.equal(asked("?selfcheck=1"), true);
  assert.equal(asked("?run=a&selfcheck=1"), true);
  for (const search of ["", "?selfcheck=0", "?selfcheck", undefined]) assert.equal(asked(search), false, String(search));
});
