// The page's keys, read by Node with no build step: node --test tests/keys.test.mjs
// keys.mjs is pure: it is told the key and where the focus is, and says what the page does, or null.
import assert from "node:assert/strict";
import test from "node:test";

import { act, KEYS } from "../static/keys.mjs";

const press = (key, where = {}, more = {}) => act({ key, ...more }, { text: false, timeline: false, row: false, segmented: false, ...where });
const TIMELINE = { timeline: true };
const ROW = { timeline: true, row: true };
const RUNS = { runs: true };
const RUN = { runs: true, run: true };
const PLACES = [{}, TIMELINE, ROW, { segmented: true }, RUNS, RUN, { runs: true, segmented: true }];
const OTHERS = [
  ..."abcdefghijklmopqrstuvwxyz0123456789", " ", "Tab", "PageUp", "PageDown", "Delete", "Backspace", "F1", "F5", "?", "/", "+", "-", "j", "k", "Shift", "Control", "Meta", "Alt", "Unidentified", "", undefined,
];

test("AC-CN5.22 (ADR 0032): the keys of DR-CN12, each where the table says, do what the table says", () => {
  assert.equal(press("n"), "needs");
  assert.equal(press("N", {}, { shiftKey: true }), "needs");
  assert.equal(press("n", ROW), "needs");
  assert.equal(press("n", { segmented: true }), "needs");
  assert.equal(press("End", TIMELINE), "latest");
  assert.equal(press("Home", TIMELINE), "first");
  assert.equal(press("Escape", TIMELINE), "clear");
  assert.equal(press("ArrowUp", TIMELINE), "up");
  assert.equal(press("ArrowDown", TIMELINE), "down");
  assert.equal(press("Enter", ROW), "show");
  assert.equal(press("ArrowLeft", { segmented: true }), "left");
  assert.equal(press("ArrowRight", { segmented: true }), "right");
  assert.deepEqual(KEYS, ["n", "End", "Home", "Escape", "ArrowUp", "ArrowDown", "Enter", "ArrowLeft", "ArrowRight"]);
});

test("AC-CN5.22 (ADR 0032): End in a text box doesn't jump the timeline: no key acts while the focus is in a text box", () => {
  for (const key of [...KEYS, "N"]) {
    for (const where of PLACES) assert.equal(press(key, { ...where, text: true }), null, `${key} in a text box`);
  }
  // A text box inside the timeline is a text box first.
  assert.equal(press("End", { text: true, timeline: true, row: true }), null);
});

test("AC-CN5.22 (ADR 0032): a key acts only in its own place, and the page has no other key", () => {
  // The timeline's keys do nothing outside it; a segmented control's keys do nothing outside one.
  for (const key of ["End", "Home", "Escape", "ArrowUp", "ArrowDown", "Enter"]) {
    assert.equal(press(key), null, key);
    assert.equal(press(key, { segmented: true }), null, key);
  }
  for (const key of ["ArrowLeft", "ArrowRight"]) {
    for (const where of [{}, TIMELINE, ROW]) assert.equal(press(key, where), null, key);
  }
  // Return shows a row's screen only on a row: on a button of the timeline's header it is the button's own.
  assert.equal(press("Enter", TIMELINE), null);
  for (const key of OTHERS) {
    for (const where of PLACES) assert.equal(press(key, where), null, `${JSON.stringify(key)} is no key of the page`);
  }
});

test("AC-CN5.22 (ADR 0032): a key held with Control, Command or Option is the browser's or the system's, and the page leaves it", () => {
  for (const held of ["ctrlKey", "metaKey", "altKey"]) {
    assert.equal(press("n", {}, { [held]: true }), null, held);
    assert.equal(press("End", TIMELINE, { [held]: true }), null, held);
    assert.equal(press("ArrowLeft", { segmented: true }, { [held]: true }), null, held);
  }
  // A key the page is still told of while a person writes with an input method is theirs too.
  assert.equal(press("Enter", ROW, { isComposing: true }), null);
});

test("AC-CN5.22 (ADR 0032): in the run list, Escape closes it, Up and Down move between its runs, and Return on a run opens it", () => {
  assert.equal(press("Escape", RUNS), "close");
  assert.equal(press("Escape", RUN), "close");
  assert.equal(press("ArrowUp", RUNS), "previous");
  assert.equal(press("ArrowDown", RUN), "next");
  assert.equal(press("Enter", RUN), "open");
  assert.equal(press("n", RUN), "needs");
  // Return is a run's only where a run has the focus; the list's segmented control keeps Left and Right, and Escape still closes.
  assert.equal(press("Enter", RUNS), null);
  assert.equal(press("ArrowLeft", { runs: true, segmented: true }), "left");
  assert.equal(press("Escape", { runs: true, segmented: true }), "close");
  // The timeline's own keys are not the list's.
  for (const key of ["End", "Home"]) assert.equal(press(key, RUN), null, key);
  // In the list's filter box, a text box, no key acts: Escape there is the box's own.
  for (const key of ["Escape", "ArrowUp", "ArrowDown", "Enter", "n"]) assert.equal(press(key, { runs: true, text: true }), null, key);
  // The page has the same keys as before, in one more place.
  assert.deepEqual(KEYS, ["n", "End", "Home", "Escape", "ArrowUp", "ArrowDown", "Enter", "ArrowLeft", "ArrowRight"]);
});
