// Following the timeline's newest row, read by Node with no build step: node --test tests/follow.test.mjs
// follow.mjs is pure: it is told how far the person is from the end and which rows there are, and says whether the
// timeline follows and how many rows are new. The page's wiring of it is tested in main.test.mjs.
import assert from "node:assert/strict";
import test from "node:test";

import * as follow from "../static/follow.mjs";
import { FOLLOW_THRESHOLD_PX } from "../static/limits.mjs";

const KEYS = ["run", "stage:author", "turn:3", "step:1"];

test("AC-CN1.24 (ADR 0032): within 48 px of the end the timeline follows; one pixel further up it stops, and comes back when the person returns", () => {
  assert.equal(FOLLOW_THRESHOLD_PX, 48);
  const start = follow.start();
  assert.deepEqual([start.following, start.fresh], [true, 0]);
  assert.equal(follow.scrolled(start, 0).following, true);
  assert.equal(follow.scrolled(start, FOLLOW_THRESHOLD_PX).following, true);
  assert.equal(follow.scrolled(start, FOLLOW_THRESHOLD_PX + 1).following, false);
  const away = follow.landed(follow.scrolled(follow.landed(start, KEYS), 400), [...KEYS, "turn:7"]);
  assert.deepEqual([away.following, away.fresh], [false, 1]);
  const back = follow.scrolled(away, FOLLOW_THRESHOLD_PX);
  assert.deepEqual([back.following, back.fresh], [true, 0]);
});

test("AC-CN1.25 (ADR 0032): a row arriving while the person has scrolled up is counted and asks for no move; the count is one", () => {
  const up = follow.scrolled(follow.landed(follow.start(), KEYS), 400);
  assert.deepEqual([up.following, up.fresh], [false, 0]);
  const one = follow.landed(up, [...KEYS, "turn:7"]);
  assert.deepEqual([one.following, one.fresh, one.added], [false, 1, 1]);
  assert.equal(follow.toEnd(up, one), false, "the page is not moved");
  // The same rows drawn again, as the page does each second, count nothing more.
  const again = follow.landed(one, [...KEYS, "turn:7"]);
  assert.deepEqual([again.fresh, again.added], [1, 0]);
  // A row that changes, such as a wait that is answered, keeps its key and is no new row.
  assert.equal(follow.landed(again, [...KEYS, "turn:7"]).fresh, 1);
  const three = follow.landed(again, [...KEYS, "turn:7", "refusal:8", "step:2"]);
  assert.equal(three.fresh, 3);
});

test("AC-CN1.24 (ADR 0032): while it follows, a new row asks the page to go to the end and nothing is counted", () => {
  const before = follow.landed(follow.start(), KEYS);
  const after = follow.landed(before, [...KEYS, "turn:7"]);
  assert.deepEqual([after.following, after.fresh, after.added], [true, 0, 1]);
  assert.equal(follow.toEnd(before, after), true);
  // The same rows again move nothing: a person 30 px up is not pulled down each second.
  assert.equal(follow.toEnd(after, follow.landed(after, [...KEYS, "turn:7"])), false);
});

test("AC-CN1.24 (ADR 0032): Jump to latest follows again, clears the count and asks for the end", () => {
  const away = follow.landed(follow.scrolled(follow.landed(follow.start(), KEYS), 400), [...KEYS, "turn:7", "step:2"]);
  assert.equal(away.fresh, 2);
  const jumped = follow.latest(away);
  assert.deepEqual([jumped.following, jumped.fresh], [true, 0]);
  assert.equal(follow.toEnd(away, jumped), true);
});

test("AC-CN1.24 (ADR 0032): the distance from the end is what is left to scroll, and a timeline that doesn't scroll is at its end", () => {
  assert.equal(follow.gap({ scrollHeight: 1000, scrollTop: 552, clientHeight: 400 }), 48);
  assert.equal(follow.gap({ scrollHeight: 300, scrollTop: 0, clientHeight: 300 }), 0);
  // A browser may give a part of a pixel; a size that isn't a number is no distance.
  assert.equal(follow.gap({ scrollHeight: 1000, scrollTop: 599.6, clientHeight: 400 }), 0);
  assert.equal(follow.gap({ scrollHeight: undefined, scrollTop: 0, clientHeight: 0 }), 0);
});
