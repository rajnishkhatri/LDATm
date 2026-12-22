// The "Running now" state, read by Node with no build step: node --test tests/now.test.mjs
// The rows are the golden rows of the fixture folders; the time is handed in, and no test reads a clock.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";

import { QUIET_S } from "../static/limits.mjs";
import { STATES, runningNow, span } from "../static/now.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const at = (text) => Date.parse(text);
const SECOND = 1000;
// The newest record of the app-author-running rows.
const NEWEST = "2026-12-20T09:01:16.700000+00:00";

test("AC-CN1.17 (ADR 0032): an open stage whose newest record is 121 seconds old reads quiet, with since when, and not running", () => {
  const now = runningNow(rowsOf("app-author-running"), at(NEWEST) + 121 * SECOND);
  assert.equal(now.state, "quiet");
  assert.equal(now.stage, "author");
  assert.equal(now.since, NEWEST);
  assert.equal(now.ms, 121 * SECOND);
  assert.equal(now.sentence, "Quiet in Author: no new record for 2:01. The run may be slow, or it may have stopped.");
  assert.ok(!/running/i.test(now.sentence));
});

test("AC-CN1.17 (ADR 0032): the line turns quiet at 120 seconds and not before", () => {
  const rows = rowsOf("app-author-running");
  assert.equal(runningNow(rows, at(NEWEST) + QUIET_S * SECOND - 1).state, "running");
  assert.equal(runningNow(rows, at(NEWEST) + QUIET_S * SECOND).state, "quiet");
});

test("AC-CN1.17 (ADR 0032): a new record ends the quiet", () => {
  const rows = rowsOf("app-author-running");
  const later = "2026-12-20T09:05:00Z";
  const turn = { ...rows.find((row) => row.kind === "turn"), key: "turn:99", at: later };
  assert.equal(runningNow(rows, at(later) + SECOND).state, "quiet");
  const now = runningNow([...rows, turn], at(later) + SECOND);
  assert.deepEqual([now.state, now.since, now.ms], ["running", "2026-12-20T09:01:00.100Z", at(later) + SECOND - at("2026-12-20T09:01:00.100Z")]);
});

test("AC-CN1.21 (ADR 0032): a running stage reads running, with the stage, the newest device step and the time running", () => {
  const now = runningNow(rowsOf("app-author-running"), at(NEWEST) + 30 * SECOND);
  assert.deepEqual(now, {
    state: "running", stage: "author", since: "2026-12-20T09:01:00.100Z", ms: 46600,
    sentence: "Author is running, at device step 4.",
  });
  const android = runningNow(rowsOf("android-author-running"), at(NEWEST));
  assert.deepEqual([android.state, android.stage], ["running", "author"]);
});

test("AC-CN1.21 (ADR 0032): an open wait reads needs you with the time waiting, however long it has waited", () => {
  const opened = "2026-12-20T09:01:09.600Z";
  for (const seconds of [1, 121, 7200]) {
    const now = runningNow(rowsOf("app-ask-open"), at(opened) + seconds * SECOND);
    assert.deepEqual(now, {
      state: "needs_you", stage: "author", since: opened, ms: seconds * SECOND,
      sentence: "Author waits for you: The agent asks about \"New note\" and \"Welcome\".",
    });
  }
  const two = rowsOf("app-ask-open");
  const second = { ...two.find((row) => row.kind === "wait"), key: "wait:review:review:1", opened_at: "2026-12-20T09:00:30Z" };
  assert.equal(runningNow([...two, second], at(opened)).since, "2026-12-20T09:00:30Z", "the wait that is open the longest");
});

test("AC-CN1.21 (ADR 0032): a wait with no known opening time reads needs you with no time", () => {
  const now = runningNow(rowsOf("intake-waiting"), at(NEWEST));
  assert.deepEqual([now.state, now.stage, now.since, now.ms], ["needs_you", "intake", null, null]);
});

test("AC-CN1.21 (ADR 0032): an ended run reads finished with the ending's own sentence and how long the run took", () => {
  const crashed = runningNow(rowsOf("app-crashed"), at(NEWEST) + 9999 * SECOND);
  assert.deepEqual(crashed, {
    state: "finished", stage: "author", since: "2026-12-20T09:01:30.000Z", ms: 90 * SECOND,
    sentence: "Crashed in Author: the runner stopped on an error. See the log.",
  });
  assert.equal(runningNow(rowsOf("app-pass"), at(NEWEST)).sentence, "Run finished: PASS.");
});

test("AC-CN1.21 (ADR 0032): no rows, and a run with no stage open, read idle", () => {
  assert.deepEqual(runningNow([], at(NEWEST)), { state: "idle", stage: null, since: null, ms: null, sentence: "No run is open." });
  const between = runningNow(rowsOf("skill-path-authored"), at(NEWEST) + 9999 * SECOND);
  assert.deepEqual(between, { state: "idle", stage: "report", since: null, ms: null, sentence: "Nothing is running. Report is next." });
});

test("AC-CN1.21 (ADR 0032): every fixture's rows give one of the five states, whatever the order of the rows, and the rows are left as they were", () => {
  const names = readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length));
  assert.ok(names.length > 0);
  const seen = new Set();
  for (const name of names) {
    const rows = rowsOf(name);
    const before = JSON.stringify(rows);
    const now = runningNow(rows, at(NEWEST));
    assert.ok(STATES.includes(now.state), `${name}: ${now.state}`);
    assert.equal(typeof now.sentence, "string");
    assert.deepEqual(runningNow([...rows].reverse(), at(NEWEST)), now, name);
    assert.deepEqual(runningNow(rows, at(NEWEST)), now, name);
    assert.equal(JSON.stringify(rows), before, name);
    seen.add(now.state);
  }
  assert.deepEqual([...seen].sort(), ["finished", "idle", "needs_you", "running"]);
  assert.deepEqual(STATES, ["idle", "running", "needs_you", "quiet", "finished"]);
});

test("AC-CN1.21 (ADR 0032): a span of time is written as minutes and seconds, with hours when there are any", () => {
  assert.deepEqual([0, 999, 59000, 61000, 121000, 3600000, 3723000].map(span), ["0:00", "0:00", "0:59", "1:01", "2:01", "1:00:00", "1:02:03"]);
});
