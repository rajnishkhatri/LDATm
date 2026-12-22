// The page's announcements, read by Node with no build step: node --test tests/announce.test.mjs
// announce.mjs is pure: it is told the time, and says what to announce and when.
import assert from "node:assert/strict";
import test from "node:test";

import * as announce from "../static/announce.mjs";
import { ANNOUNCE_EVERY_S } from "../static/limits.mjs";

const SECOND = 1000;
const wait = (n) => ({ kind: "wait", text: `Needs you: Author is paused. Question ${n}.`, now: true });

/** What the queue says over a stretch of time, stepping its clock a tenth of a second at a time: [time, text] each. */
function spoken(queue, until) {
  const said = [];
  for (let at = 0; at <= until; at += SECOND / 10) {
    const due = announce.dueAt(queue);
    if (due === null || due > at) continue;
    const step = announce.next(queue, at);
    queue = step.queue;
    said.push([at, step.say.text]);
  }
  return said;
}

test("AC-CN5.24 (ADR 0032): three waits in a second make one announcement: the newest", () => {
  let queue = announce.quiet();
  queue = announce.add(queue, wait(1), 0);
  queue = announce.add(queue, wait(2), 0.3 * SECOND);
  queue = announce.add(queue, wait(3), 0.6 * SECOND);
  assert.deepEqual(spoken(queue, 10 * SECOND), [[SECOND, "Needs you: Author is paused. Question 3."]]);
});

test("AC-CN5.24 (ADR 0032): at most one announcement every two seconds; of several waiting, the newest of each kind, in the order they came", () => {
  let queue = announce.quiet();
  queue = announce.add(queue, wait(1), 0);
  queue = announce.add(queue, { kind: "signal", text: "No signal. Trying to reconnect.", now: false }, 0.2 * SECOND);
  queue = announce.add(queue, { kind: "ending", text: "Run finished: PASS.", now: false }, 0.4 * SECOND);
  queue = announce.add(queue, { kind: "signal", text: "Live again.", now: false }, 0.5 * SECOND);
  const said = spoken(queue, 20 * SECOND);
  assert.deepEqual(said.map(([, text]) => text), ["Needs you: Author is paused. Question 1.", "Run finished: PASS.", "Live again."]);
  for (let at = 1; at < said.length; at += 1) assert.ok(said[at][0] - said[at - 1][0] >= ANNOUNCE_EVERY_S * SECOND);
  // A queue with nothing in it says nothing, and is due at no time.
  assert.equal(announce.dueAt(announce.quiet()), null);
  assert.deepEqual(announce.next(announce.quiet(), 0).say, null);
});

test("AC-CN5.24 (ADR 0032): after a quiet spell the next announcement waits only to gather what comes with it", () => {
  let queue = announce.quiet();
  queue = announce.add(queue, wait(1), 0);
  let step = announce.next(queue, announce.dueAt(queue));
  queue = step.queue;
  // Ten seconds later, one more: it is said a second after it came, not two after the last.
  queue = announce.add(queue, wait(2), 10 * SECOND);
  assert.equal(announce.dueAt(queue), 11 * SECOND);
  // One that comes half a second after an announcement waits for the two seconds to pass.
  step = announce.next(queue, 11 * SECOND);
  queue = announce.add(step.queue, wait(3), 11.5 * SECOND);
  assert.equal(announce.dueAt(queue), 11 * SECOND + ANNOUNCE_EVERY_S * SECOND);
});

test("AC-CN5.23 (ADR 0032): a wait is announced as DR-CN12 has it, assertively; a run's end and the signal politely", () => {
  assert.deepEqual(announce.waitOpened({ stage: "author", asked: 'The agent asks about "New note".' }), { kind: "wait", text: 'Needs you: Author is paused. The agent asks about "New note".', now: true });
  assert.deepEqual(announce.waitOpened({ stage: "intake", asked: null }), { kind: "wait", text: "Needs you: Intake is paused.", now: true });
  assert.deepEqual(announce.ended("Run finished: PASS."), { kind: "ending", text: "Run finished: PASS.", now: false });
  assert.deepEqual([announce.NO_SIGNAL.text, announce.NO_SIGNAL.now, announce.LIVE_AGAIN.text, announce.LIVE_AGAIN.now], ["No signal. Trying to reconnect.", false, "Live again.", false]);
});

test("AC-CN5.19 (ADR 0032): when a wait opens, the focus moves to the form's title only from nothing: never from a text box or another region", () => {
  const body = { tagName: "body" };
  assert.equal(announce.movesFocus(null, body), true);
  assert.equal(announce.movesFocus(body, body), true);
  for (const where of [{ tagName: "input" }, { tagName: "textarea" }, { tagName: "button" }, { tagName: "div" }]) assert.equal(announce.movesFocus(where, body), false);
});
