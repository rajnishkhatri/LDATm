// What a person set on the page, read by Node with no build step: node --test tests/pick.test.mjs
import assert from "node:assert/strict";
import test from "node:test";

import * as pick from "../static/pick.mjs";

test("AC-CN1.36 (ADR 0032): picking a step shows its saved screen on Before; Follow newest, Escape and Live clear the pick", () => {
  const start = pick.start();
  assert.deepEqual(start, { picked: null, side: null, mode: "saved", open: [], unread: [] });
  const picked = pick.pick(start, "step:2");
  assert.deepEqual([picked.picked, picked.mode, pick.sideOf(picked, "step:2")], ["step:2", "saved", "before"]);
  // "Follow newest" and the Escape key are the same thing to the page's state.
  assert.equal(pick.clear(picked).picked, null);
  // Switching to Live clears the pick; coming back shows the newest step, not the step picked before.
  const live = pick.mode(picked, "live");
  assert.deepEqual([live.mode, live.picked], ["live", null]);
  assert.deepEqual([pick.mode(live, "saved").mode, pick.mode(live, "saved").picked], ["saved", null]);
  // Picking a step while Live is on goes to its saved screen (DR-CN12: the row shows its screen on the device).
  assert.deepEqual([pick.pick(live, "step:3").mode, pick.pick(live, "step:3").picked], ["saved", "step:3"]);
  // A mode the page doesn't have changes nothing.
  assert.equal(pick.mode(picked, "edit"), picked);
});

test("AC-CN1.31 (ADR 0032): Before or After is chosen for one step, and the next step opens on Before", () => {
  const after = pick.side(pick.pick(pick.start(), "step:2"), "step:2", "after");
  assert.equal(pick.sideOf(after, "step:2"), "after");
  assert.equal(pick.sideOf(after, "step:4"), "before");
  assert.equal(pick.sideOf(pick.pick(after, "step:4"), "step:4"), "before");
  // Chosen for the newest step while none is picked, it holds for that step and not for the one that lands next.
  const unpicked = pick.side(pick.start(), "step:4", "after");
  assert.deepEqual([unpicked.picked, pick.sideOf(unpicked, "step:4"), pick.sideOf(unpicked, "step:5")], [null, "after", "before"]);
  assert.equal(pick.side(after, "step:2", "sideways"), after);
  // Picking the same step again keeps what was chosen for it.
  assert.equal(pick.sideOf(pick.pick(after, "step:2"), "step:2"), "after");
});

test("AC-CN5.30 (ADR 0032): a fold a person opened is theirs; picking, clearing and the mode leave it open", () => {
  const open = pick.fold(pick.start(), "thinking:3");
  assert.deepEqual(open.open, ["thinking:3"]);
  assert.deepEqual(pick.mode(pick.clear(pick.pick(open, "step:1")), "live").open, ["thinking:3"]);
  assert.deepEqual(pick.fold(open, "thinking:3").open, []);
});

test("AC-CN1.27 (ADR 0032): a picture the browser couldn't load is remembered by its address, once", () => {
  const failed = pick.unread(pick.unread(pick.start(), "/api/runs/a/screen/x.png"), "/api/runs/a/screen/x.png");
  assert.deepEqual(failed.unread, ["/api/runs/a/screen/x.png"]);
  assert.equal(pick.unread(failed, "/api/runs/a/screen/x.png"), failed, "nothing changed, so nothing is drawn again");
});
