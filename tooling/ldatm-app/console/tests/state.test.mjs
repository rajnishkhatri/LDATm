// The page's reducer, read by Node with no build step: node --test tests/state.test.mjs
// The rows are the golden rows of the fixture folders. The shuffles come from a seeded generator, so a failure
// can be run again; no test reads a clock or a random source.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";

import * as appends from "./bad_examples/fold_appends.mjs";
import * as state from "../static/state.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const FOLDERS = readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length)).sort();
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const START = "3fa9c210";
const SHUFFLES = 5;

/** The events a page gets for rows published in this order: each with the cursor after it as its id. */
const published = (rows, start = START, from = 0) => rows.map((row, at) => ({ id: `${start}.${from + at + 1}`, event: "row", data: row }));

/** A seeded generator (mulberry32), so every shuffle is the same at every run. */
function seeded(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32;
  };
}

function shuffled(list, random) {
  const out = [...list];
  for (let at = out.length - 1; at > 0; at -= 1) {
    const other = Math.floor(random() * (at + 1));
    [out[at], out[other]] = [out[other], out[at]];
  }
  return out;
}

/** FF-32.10's check on one reducer: what differs between folding a run's events once in order and folding them shuffled and twice. */
function foldProblems(reducer, names) {
  const problems = [];
  for (const name of names) {
    const events = published(rowsOf(name));
    const once = reducer.view(events.reduce(reducer.reduce, reducer.initial(name)));
    const random = seeded(name.length);
    for (let round = 0; round < SHUFFLES; round += 1) {
      const mixed = shuffled([...events, ...events], random);
      const again = reducer.view(mixed.reduce(reducer.reduce, reducer.initial(name)));
      if (JSON.stringify(again) !== JSON.stringify(once)) {
        problems.push(`${name}: folded shuffled and twice, the view has ${again.rows.length} rows where folding once in order gives ${once.rows.length}`);
        break;
      }
    }
  }
  return problems;
}

test("FF-32.10 (ADR 0032): folding a run's rows in any order, and twice, gives the same view as folding them once in order, for every golden file", () => {
  assert.equal(FOLDERS.length, 18);
  assert.deepEqual(foldProblems(state, FOLDERS), []);
});

test("FF-32.10 (ADR 0032): the fold check fails on its bad example, a reducer that adds every row it is given", () => {
  const problems = foldProblems(appends, FOLDERS);
  assert.equal(problems.length, FOLDERS.length);
  assert.equal(problems[0], "android-author-running: folded shuffled and twice, the view has 20 rows where folding once in order gives 10");
});

test("AC-CN1.11 (ADR 0032): the same row arriving twice is shown once", () => {
  const [first] = published(rowsOf("app-pass"));
  const view = state.view([first, first].reduce(state.reduce, state.initial("app-pass")));
  assert.equal(view.rows.length, 1);
});

test("AC-CN1.11 (ADR 0032): a row that arrives with a key the page already has replaces that row, in its new place", () => {
  const rows = rowsOf("app-ask-open");
  const held = published(rows).reduce(state.reduce, state.initial("app-ask-open"));
  const waiting = rows.find((row) => row.key === "stage:replay");
  const moved = { ...waiting, state: "running", order: [waiting.order[0] + 100, 1, 4], at: "2026-12-20T09:02:49.600Z" };
  const next = state.reduce(held, { id: `${START}.${rows.length + 1}`, event: "row", data: moved });
  const view = state.view(next);
  assert.equal(view.rows.length, rows.length);
  assert.equal(view.rows.filter((row) => row.key === "stage:replay").length, 1);
  assert.equal(view.rows.at(-1).key, "stage:replay");
  assert.equal(view.stages[3].state, "running");
  // An older copy that arrives late doesn't put the old row back.
  const late = state.reduce(next, published(rows).find((event) => event.data.key === "stage:replay"));
  assert.equal(state.view(late).stages[3].state, "running");
});

test("AC-CN1.12 (ADR 0032): a page opened in the middle of a run shows the rows a page open from the start shows, in the same order", () => {
  for (const name of FOLDERS) {
    const events = published(rowsOf(name));
    // Open from the start: each event as it is published, off the stream.
    const fromStart = events.reduce(state.reduce, state.initial(name));
    // Opened in the middle: a reset, the rows so far in pages of the rows route, then the stream for the rest.
    const half = Math.floor(events.length / 2);
    let joined = state.fold(state.initial(name), [{ event: "reset", data: {} }, ...events.slice(0, half)]);
    joined = state.fold(joined, events.slice(Math.max(0, half - 2)));  // the stream starts a little before where the page was
    assert.deepEqual(state.view(joined), state.view(fromStart), name);
  }
});

test("AC-CN1.12 (ADR 0032): a reset drops the run's rows, and the rows that follow it are the view", () => {
  const old = published(rowsOf("app-author-running")).reduce(state.reduce, state.initial("x"));
  const fresh = published(rowsOf("app-pass"), "0badf00d");
  const next = state.fold(old, [{ event: "reset", data: {} }, ...fresh]);
  assert.deepEqual(state.view(next), state.view(state.fold(state.initial("x"), fresh)));
  // A row of the server's last start can't hide a row of the new one, though its count was higher.
  assert.equal(state.view(next).rows.length, rowsOf("app-pass").length);
});

test("AC-CN1.11 (ADR 0032): a row that is gone is taken away by its key, and a late copy of it doesn't bring it back", () => {
  const rows = rowsOf("retry-waiting");
  const events = published(rows);
  const wait = events.find((event) => event.data.kind === "wait");
  assert.ok(wait, "the fixture has a wait");
  const gone = { id: `${START}.${rows.length + 1}`, event: "gone", data: { key: wait.data.key } };
  const without = state.view(state.fold(state.initial("retry-waiting"), [...events, gone]));
  assert.equal(without.rows.length, rows.length - 1);
  assert.ok(!without.rows.some((row) => row.key === wait.data.key));
  // In any order, and twice: the removal still wins over the row it removes.
  const random = seeded(7);
  for (let round = 0; round < SHUFFLES; round += 1) {
    const mixed = shuffled([...events, gone, ...events, gone], random);
    assert.deepEqual(state.view(state.fold(state.initial("retry-waiting"), mixed)), without);
  }
  // Published again later, the row is back.
  const back = state.reduce(state.fold(state.initial("retry-waiting"), [...events, gone]), { ...wait, id: `${START}.${rows.length + 2}` });
  assert.equal(state.view(back).rows.length, rows.length);
});

test("AC-CN1.25 (ADR 0032): a row that lands, late and with an earlier time, is put in its place, and the rows already shown stay the same rows in the same order", () => {
  const rows = rowsOf("app-author-running");
  const events = published(rows);
  const late = events.find((event) => event.data.kind === "step");
  const before = state.fold(state.initial("app-author-running"), events.filter((event) => event !== late));
  const shown = state.view(before).rows;
  const after = state.view(state.reduce(before, late)).rows;
  assert.equal(after.length, shown.length + 1);
  assert.deepEqual(after.map((row) => row.key), rows.map((row) => row.key));
  const kept = after.filter((row) => row.key !== late.data.key);
  kept.forEach((row, at) => assert.equal(row, shown[at], `${row.key} is not the row that was shown`));
});

test("AC-CN1.11 (ADR 0032): the reducer changes neither the state it is given nor the event", () => {
  const events = published(rowsOf("app-pass"));
  const held = state.fold(state.initial("app-pass"), events.slice(0, 5));
  const keys = state.view(held).rows.map((row) => row.key);
  const frozen = Object.freeze({ ...events[5], data: Object.freeze({ ...events[5].data }) });
  const next = state.reduce(held, frozen);
  assert.notEqual(next, held);
  assert.deepEqual(state.view(held).rows.map((row) => row.key), keys);
  assert.equal(state.view(next).rows.length, keys.length + 1);
});

test("AC-CN1.11 (ADR 0032): an event the page doesn't know, or a row with no key, changes nothing", () => {
  const held = state.fold(state.initial("app-pass"), published(rowsOf("app-pass")));
  for (const event of [{ event: "ping", data: {} }, { id: `${START}.999`, event: "row", data: { kind: "turn" } }, { event: "gone", data: {} }, {}, null]) {
    assert.deepEqual(state.view(state.reduce(held, event)), state.view(held));
  }
});

test("AC-CN1.19 (ADR 0032): the view names the run, the five stages in order, the open waits and the ending", () => {
  const open = state.view(state.fold(state.initial("app-ask-open"), published(rowsOf("app-ask-open"))));
  assert.equal(open.run.run_id, "app-ask-open");
  assert.deepEqual(open.stages.map((row) => row?.stage), ["intake", "resolve", "author", "replay", "report"]);
  assert.deepEqual(open.waits.map((row) => row.key), ["wait:ask:ask-0001:1"]);
  assert.equal(open.ending, null);
  const ended = state.view(state.fold(state.initial("app-infra"), published(rowsOf("app-infra"))));
  assert.equal(ended.ending.ending, "infra");
  assert.deepEqual(ended.waits, []);
  const empty = state.view(state.initial(null));
  assert.deepEqual(empty, { id: null, run: null, stages: [null, null, null, null, null], waits: [], ending: null, rows: [] });
});

test("AC-CN1.12 (ADR 0032): 4,501 rows fold in order, by key", () => {
  const rows = Array.from({ length: 4501 }, (_, at) => ({ key: `turn:${at}`, order: [at % 97, 2, at], kind: "turn" }));
  const view = state.view(state.fold(state.initial("big"), published(rows)));
  assert.equal(view.rows.length, rows.length);
  for (let at = 1; at < view.rows.length; at += 1) {
    const [a, b] = [view.rows[at - 1].order, view.rows[at].order];
    assert.ok(a[0] < b[0] || (a[0] === b[0] && a[2] < b[2]), `row ${at} is out of order`);
  }
});
