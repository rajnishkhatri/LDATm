// The page's run client: rows as they land, and the connection's state (spec ldatm-console, AC-CN1.9 and AC-CN1.15; ADR 0032).
// It touches nothing of the page. The browser's `EventSource` and `fetch`, the timers and the clock are handed in,
// so a test steps them by hand. It asks its own server only, by a path, and it sends no command (AC-CN1.41).
//
// A page first asks the rows route for what there is, a page at a time, and then opens the stream from the cursor
// it reached. If the stream can't be opened or drops, it asks the rows route every two seconds, and tries the
// stream again at each round, until the stream is back.
import { FALLBACK_REQUEST_S, NO_SIGNAL_AFTER_S, RECONNECTING_AFTER_S } from "./limits.mjs";

/** The connection's three states: on the stream; off it for 2 seconds; nothing heard from the server for 15. */
export const CONNECTION = ["live", "reconnecting", "none"];

const SECOND_MS = 1000;
const KINDS = ["reset", "row", "gone"];

/**
 * Watch one run. `onEvents` gets lists of {id, event, data} in the order the server gave them, for a reducer to
 * fold; `onConnection` gets the connection's state each time it changes. Returns `connection()` and `stop()`.
 */
export function watch(run, { EventSource, fetch, setTimeout, clearTimeout, now, onEvents, onConnection }) {
  const base = `/api/runs/${encodeURIComponent(run)}`;
  const timers = { reconnecting: null, none: null, fallback: null };
  let connection = CONNECTION[0];
  let cursor = null; // the id of the last event the page took
  let source = null; // the one stream, open or being opened
  let droppedAt = null; // when the stream dropped, while it is not back
  let asking = false;
  let stopped = false;

  const after = () => (cursor === null ? "" : `?after=${encodeURIComponent(cursor)}`);

  function show(next) {
    if (next === connection) return;
    connection = next;
    onConnection(next);
  }

  function clear(name) {
    if (timers[name] !== null) clearTimeout(timers[name]);
    timers[name] = null;
  }

  /** AC-CN1.15: "No signal" when the limit passes with nothing heard from the server. Each thing heard starts the count again. */
  function countToNone() {
    clear("none");
    timers.none = setTimeout(() => {
      timers.none = null;
      if (droppedAt !== null) show("none");
    }, NO_SIGNAL_AFTER_S * SECOND_MS);
  }

  /** The server answered a plain request while the stream is down: it is there, though the stream is not back. */
  function heard() {
    if (droppedAt === null) return;
    countToNone();
    if (connection === "none") show("reconnecting");
  }

  /** The stream opened, or gave an event. */
  function back() {
    if (droppedAt === null) return;
    droppedAt = null;
    for (const name of Object.keys(timers)) clear(name);
    show("live");
  }

  function dropped() {
    if (stopped || droppedAt !== null) return;
    droppedAt = now();
    // AC-CN1.15: "Reconnecting" only after 2 seconds, so a short blip shows nothing.
    timers.reconnecting = setTimeout(() => {
      timers.reconnecting = null;
      if (droppedAt !== null && connection === "live") show("reconnecting");
    }, RECONNECTING_AFTER_S * SECOND_MS);
    countToNone();
    timers.fallback = setTimeout(round, FALLBACK_REQUEST_S * SECOND_MS);
  }

  /** The rows after the cursor, by plain requests, until the server says there are no more. */
  async function ask() {
    if (asking) return;
    asking = true;
    try {
      for (;;) {
        const reply = await fetch(`${base}/rows${after()}`, { headers: { Accept: "application/json" } });
        if (stopped) return;
        heard();
        if (!reply.ok) return;
        const body = await reply.json();
        if (stopped) return;
        if (typeof body.cursor === "string") cursor = body.cursor;
        if (Array.isArray(body.events) && body.events.length > 0) onEvents(body.events);
        if (body.more !== true) return;
      }
    } catch {
      // The server did not answer, or its answer was cut. Nothing was heard: the next round asks again.
    } finally {
      asking = false;
    }
  }

  function open() {
    if (stopped || source !== null) return;
    const mine = new EventSource(`${base}/stream${after()}`);
    source = mine;
    mine.onopen = () => {
      if (source === mine) back();
    };
    for (const kind of KINDS) {
      mine.addEventListener(kind, (message) => {
        if (source !== mine) return; // a stream this client closed says nothing more
        const data = JSON.parse(message.data);
        back();
        if (kind === "reset") {
          onEvents([{ event: kind, data }]);
          return;
        }
        cursor = message.lastEventId;
        onEvents([{ id: message.lastEventId, event: kind, data }]);
      });
    }
    mine.onerror = () => {
      if (source !== mine) return;
      // Closed here, so the browser doesn't try again by itself: the rounds below do, from the page's own cursor.
      mine.close();
      source = null;
      dropped();
    };
  }

  /** AC-CN1.9: one round while the stream is down. The next is set first, so the requests are two seconds apart. */
  async function round() {
    timers.fallback = null;
    if (stopped || droppedAt === null) return;
    timers.fallback = setTimeout(round, FALLBACK_REQUEST_S * SECOND_MS);
    await ask();
    if (droppedAt !== null) open();
  }

  ask().then(open);

  return {
    connection: () => connection,
    stop() {
      stopped = true;
      for (const name of Object.keys(timers)) clear(name);
      source?.close();
      source = null;
    },
  };
}
