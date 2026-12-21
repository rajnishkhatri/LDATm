// The page's wiring (spec ldatm-console; ADR 0032). It composes the page's other modules and holds no rule of its own:
// the reducer folds, the client fetches, each view draws a tree, and `dom.mjs` alone changes the page.
// What the browser gives (the document, `fetch`, `EventSource`, the timers, the clock) is handed to `boot`, so a
// test hands in stand-ins. In a browser the last lines of this file hand in the real ones.
import { CONNECTION, watch } from "./client.mjs";
import { patch, shown } from "./dom.mjs";
import { RUN_LIST_POLL_S } from "./limits.mjs";
import { fold, initial, view } from "./state.mjs";
import { band, now, pill, runName } from "./view-now.mjs";
import { strip } from "./view-strip.mjs";

/** The places of the page this file draws in, by the id each has in index.html. */
export const PLACES = { stages: "stages", now: "now-line", signal: "signal", ports: "ports", run: "run-name", connection: "connection" };

const SECOND_MS = 1000;
const HEALTH = "/api/health";
const RUNS = "/api/runs";

/** The run a page's address names with `?run=`, or null. */
export function runIn(search) {
  const named = new URLSearchParams(search).get("run");
  return named === null || named === "" ? null : named;
}

/** What one of the server's JSON routes gives, or null when the server didn't answer or refused. */
async function ask(fetch, path) {
  try {
    const reply = await fetch(path, { headers: { Accept: "application/json" } });
    return reply.ok ? await reply.json() : null;
  } catch {
    return null; // the server didn't answer; the caller says what the page does then
  }
}

/** Start the page. Resolves when the first look at the server is done; the page then goes on by its timers and its stream. */
export async function boot({ document, location, fetch, EventSource, setTimeout, clearTimeout, setInterval, clock }) {
  const places = Object.fromEntries(Object.entries(PLACES).map(([name, id]) => [name, document.getElementById(id)]));
  let state = initial(null);
  let connection = CONNECTION[0];

  function draw() {
    const seen = view(state);
    patch(document, places.run, runName(seen));
    patch(document, places.connection, pill(connection));
    patch(document, places.stages, strip(seen));
    patch(document, places.now, now(seen, clock()));
    patch(document, places.signal, band(connection));
  }

  function open(run) {
    state = initial(run);
    draw();
    watch(run, {
      EventSource, fetch, setTimeout, clearTimeout, now: clock,
      onEvents(events) {
        state = fold(state, events);
        draw();
      },
      onConnection(next) {
        connection = next;
        draw();
      },
    });
  }

  /** AC-CN1.46: with no run named, the run the server picks. While there is none, or no answer, ask again. */
  async function pick() {
    const listing = await ask(fetch, RUNS);
    if (typeof listing?.open === "string" && listing.open !== "") open(listing.open);
    else setTimeout(pick, RUN_LIST_POLL_S * SECOND_MS);
  }

  draw();
  // The time running or waiting moves, and a run turns quiet, with no new row (AC-CN1.17, 1.21).
  setInterval(draw, SECOND_MS);

  // AC-CN0.14: the one line about the device's ports, when the server has one to give.
  const line = (await ask(fetch, HEALTH))?.ports?.line;
  if (typeof line === "string" && line !== "") {
    patch(document, places.ports, line);
    shown(places.ports, true);
  }

  const named = runIn(location.search);
  if (named !== null) open(named);
  else await pick();
}

if (typeof document !== "undefined") {
  boot({
    document,
    location,
    fetch: (...parts) => fetch(...parts),
    EventSource,
    setTimeout: (...parts) => setTimeout(...parts),
    clearTimeout: (id) => clearTimeout(id),
    setInterval: (...parts) => setInterval(...parts),
    clock: () => Date.now(),
  });
}
