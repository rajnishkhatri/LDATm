// The page's stream client, read by Node with no build step: node --test tests/client.test.mjs
// No browser and no network: the clock, the timers, `EventSource` and `fetch` are stand-ins written here, and a
// test steps the clock by hand.
import assert from "node:assert/strict";
import test from "node:test";

import { CONNECTION, watch } from "../static/client.mjs";
import { FALLBACK_REQUEST_S, NO_SIGNAL_AFTER_S, RECONNECTING_AFTER_S } from "../static/limits.mjs";
import { settle, world as bare } from "./stand_in_world.mjs";

const SECOND = 1000;
const START = "3fa9c210";
const row = (n) => ({ key: `turn:${n}`, order: [n, 2, n], kind: "turn" });
const event = (n) => ({ id: `${START}.${n}`, event: "row", data: row(n) });

/** A stand-in world with the client started on it: what it gave is kept in `events` and `states`. */
function world() {
  const w = bare();
  w.watch = (run = "app-pass") => watch(run, {
    EventSource: w.EventSource, fetch: w.fetch, setTimeout: w.setTimeout, clearTimeout: w.clearTimeout, now: () => w.now,
    onEvents: (events) => w.events.push(...events), onConnection: (state) => w.states.push([state, w.now]),
  });
  return w;
}

/** A world whose page is on an open stream, after one empty catch-up. */
async function onAStream() {
  const w = world();
  w.answer = () => w.up({ start: START, cursor: `${START}.0`, more: false, events: [] });
  const watching = w.watch();
  await settle();
  w.streams[0].opens();
  return { w, watching };
}

test("AC-CN1.9 (ADR 0032): a page first asks for the rows there are, a page at a time, and then opens the stream from the cursor it reached", async () => {
  const w = world();
  const pages = [
    { start: START, cursor: `${START}.2`, more: true, events: [{ event: "reset", data: {} }, event(1), event(2)] },
    { start: START, cursor: `${START}.3`, more: false, events: [event(3)] },
  ];
  w.answer = () => w.up(pages.shift());
  const watching = w.watch("app-pass");
  await settle();
  assert.deepEqual(w.asked.map((request) => request.url), ["/api/runs/app-pass/rows", `/api/runs/app-pass/rows?after=${START}.2`]);
  assert.deepEqual(w.streams.map((stream) => stream.url), [`/api/runs/app-pass/stream?after=${START}.3`]);
  assert.deepEqual(w.events.map((e) => e.event), ["reset", "row", "row", "row"]);
  w.streams[0].opens();
  w.streams[0].sends("row", row(4), `${START}.4`);
  w.streams[0].sends("gone", { key: "turn:1" }, `${START}.5`);
  w.streams[0].sends("reset", {}, `${START}.5`);
  assert.deepEqual(w.events.slice(4), [event(4), { id: `${START}.5`, event: "gone", data: { key: "turn:1" } }, { event: "reset", data: {} }]);
  await w.pass(60 * SECOND);
  assert.equal(watching.connection(), "live");
  assert.deepEqual(w.states, []);
  assert.equal(w.asked.length, 2, "a page on an open stream asks for nothing more");
});

test("AC-CN1.15 (ADR 0032): a dropped stream reads Reconnecting at 2 seconds and No signal at 15, and Live again when the stream is back", async () => {
  const { w, watching } = await onAStream();
  w.streams[0].sends("row", row(1), `${START}.1`);
  w.answer = w.down;
  w.now = 100 * SECOND;
  w.streams[0].drops();
  const dropped = w.now;
  assert.equal(watching.connection(), "live");
  await w.pass(RECONNECTING_AFTER_S * SECOND - 1);
  assert.equal(watching.connection(), "live", "a short blip shows nothing");
  await w.pass(1);
  assert.equal(watching.connection(), "reconnecting");
  await w.pass((NO_SIGNAL_AFTER_S - RECONNECTING_AFTER_S) * SECOND - 1);
  assert.equal(watching.connection(), "reconnecting");
  await w.pass(1);
  assert.equal(watching.connection(), "none");
  await w.pass(30 * SECOND);
  assert.equal(watching.connection(), "none");
  // The stream is back: the newest stream the client opened is answered.
  w.open().at(-1).opens();
  assert.equal(watching.connection(), "live");
  assert.deepEqual(w.states, [["reconnecting", dropped + RECONNECTING_AFTER_S * SECOND], ["none", dropped + NO_SIGNAL_AFTER_S * SECOND], ["live", w.now]]);
  assert.deepEqual(CONNECTION, ["live", "reconnecting", "none"]);
});

test("AC-CN1.9 (ADR 0032): while the stream is down the page asks for rows by plain requests every two seconds, from its cursor, until the stream is back", async () => {
  const { w } = await onAStream();
  w.streams[0].sends("row", row(1), `${START}.1`);
  w.asked.length = 0;
  w.answer = w.down;
  w.streams[0].drops();
  const dropped = w.now;
  await w.pass(11 * SECOND);
  assert.deepEqual(w.asked.map((request) => request.at - dropped), [1, 2, 3, 4, 5].map((n) => n * FALLBACK_REQUEST_S * SECOND));
  assert.ok(w.asked.every((request) => request.url === `/api/runs/app-pass/rows?after=${START}.1`));
  // Each round also tries the stream again, one at a time, from the same cursor.
  assert.equal(w.open().length, 1);
  assert.ok(w.streams.slice(1).every((stream) => stream.url === `/api/runs/app-pass/stream?after=${START}.1`));
  w.open()[0].opens();
  const asked = w.asked.length;
  await w.pass(60 * SECOND);
  assert.equal(w.asked.length, asked, "the plain requests stop when the stream is back");
  assert.equal(w.timers.length, 0);
});

test("AC-CN1.9 (ADR 0032): rows that land while the stream is down reach the page by the plain requests, and the stream then starts after them", async () => {
  const { w, watching } = await onAStream();
  w.streams[0].sends("row", row(1), `${START}.1`);
  const replies = [
    { start: START, cursor: `${START}.3`, more: false, events: [event(2), event(3)] },
    { start: START, cursor: `${START}.3`, more: false, events: [] },
  ];
  w.answer = () => w.up(replies.shift() ?? { start: START, cursor: `${START}.3`, more: false, events: [] });
  w.streams[0].drops();
  w.failing = true; // the stream can't be opened again: each try fails at once
  await w.pass(FALLBACK_REQUEST_S * SECOND);
  assert.deepEqual(w.events.map((e) => e.id), [`${START}.1`, `${START}.2`, `${START}.3`]);
  await w.pass(60 * SECOND);
  // The server answers every request, so the page never says it has no signal: it says it is reconnecting.
  assert.equal(watching.connection(), "reconnecting");
  assert.deepEqual(w.states.map(([state]) => state), ["reconnecting"]);
  assert.equal(w.streams.at(-1).url, `/api/runs/app-pass/stream?after=${START}.3`);
});

test("AC-CN1.15 (ADR 0032): after No signal, a server that answers a plain request again reads Reconnecting, and Live only when the stream is back", async () => {
  const { w, watching } = await onAStream();
  w.answer = w.down;
  w.streams[0].drops();
  w.failing = true;
  await w.pass(NO_SIGNAL_AFTER_S * SECOND);
  assert.equal(watching.connection(), "none");
  w.answer = () => w.up({ start: START, cursor: `${START}.0`, more: false, events: [] });
  await w.pass(FALLBACK_REQUEST_S * SECOND);
  assert.equal(watching.connection(), "reconnecting");
  w.failing = false;
  await w.pass(FALLBACK_REQUEST_S * SECOND);
  w.open().at(-1).opens();
  assert.deepEqual(w.states.map(([state]) => state), ["reconnecting", "none", "reconnecting", "live"]);
});

test("AC-CN1.9 (ADR 0032): a stream that can't be opened at all is treated as a dropped one", async () => {
  const w = world();
  w.answer = w.down;
  const watching = w.watch();
  await settle();
  assert.equal(w.streams.length, 1, "the stream is tried though the first request failed");
  w.streams[0].drops();
  await w.pass(RECONNECTING_AFTER_S * SECOND);
  assert.equal(watching.connection(), "reconnecting");
  assert.equal(w.asked.length, 2);
  await w.pass(NO_SIGNAL_AFTER_S * SECOND);
  assert.equal(watching.connection(), "none");
});

test("AC-CN1.15 (ADR 0032): an event on a stream that was thought dropped is the stream back", async () => {
  const { w, watching } = await onAStream();
  w.answer = w.down;
  w.streams[0].drops();
  await w.pass(RECONNECTING_AFTER_S * SECOND);
  assert.equal(watching.connection(), "reconnecting");
  w.open()[0].sends("row", row(1), `${START}.1`);
  assert.equal(watching.connection(), "live");
  assert.deepEqual(w.events, [event(1)]);
});

test("AC-CN1.9 (ADR 0032): a stream the client closed says nothing more, and a stopped client asks for nothing and opens nothing", async () => {
  const { w, watching } = await onAStream();
  const first = w.streams[0];
  w.answer = w.down;
  first.drops();
  assert.ok(first.closed);
  first.sends("row", row(9), `${START}.9`);
  first.opens();
  assert.deepEqual(w.events, []);
  assert.equal(watching.connection(), "live");
  watching.stop();
  assert.equal(w.timers.length, 0);
  assert.equal(w.open().length, 0);
  const asked = w.asked.length;
  await w.pass(60 * SECOND);
  assert.equal(w.asked.length, asked);
  assert.deepEqual(w.states, []);
});

test("AC-CN5.2 (ADR 0032): the client asks its own server only, by a path, with the run's id as one part of it", async () => {
  const w = world();
  w.answer = () => w.up({ start: START, cursor: `${START}.0`, more: false, events: [] });
  w.watch("run a/b?c#d");
  await settle();
  const urls = [...w.asked.map((request) => request.url), ...w.streams.map((stream) => stream.url)];
  assert.deepEqual(urls, ["/api/runs/run%20a%2Fb%3Fc%23d/rows", `/api/runs/run%20a%2Fb%3Fc%23d/stream?after=${START}.0`]);
  assert.ok(w.asked.every((request) => (request.options?.method ?? "GET") === "GET" && request.options?.body === undefined), "AC-CN1.41: the page sends no command");
});
