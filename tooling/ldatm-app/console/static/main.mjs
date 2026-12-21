// The page's wiring (spec ldatm-console; ADR 0032). It composes the page's other modules and holds no rule of its own:
// the reducer folds, the client fetches, each view draws a tree, and `dom.mjs` alone changes the page.
// What the browser gives (the document, `fetch`, `EventSource`, the timers, the clock) is handed to `boot`, so a
// test hands in stand-ins. In a browser the last lines of this file hand in the real ones.
import { CONNECTION, watch } from "./client.mjs";
import * as page from "./dom.mjs";
import { patch, shown } from "./dom.mjs";
import * as follows from "./follow.mjs";
import { act } from "./keys.mjs";
import { RUN_LIST_POLL_S } from "./limits.mjs";
import * as picks from "./pick.mjs";
import { fold, initial, view } from "./state.mjs";
import { device, label, shownRow } from "./view-device.mjs";
import { band, now, pill, runName } from "./view-now.mjs";
import { strip } from "./view-strip.mjs";
import { header, jump, timeline, WORKING } from "./view-timeline.mjs";

/** The places of the page this file draws in or moves the focus to, by the id each has in index.html. */
export const PLACES = {
  stages: "stages", now: "now-line", signal: "signal", ports: "ports", run: "run-name", connection: "connection",
  needsTitle: "needs-title", deviceLabel: "device-label", device: "device-body", timelineHead: "timeline-head", rows: "timeline-rows", jump: "timeline-jump",
};
/** The intents of a segmented control's buttons. */
const SEGMENTED = ["mode", "side"];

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
  // What a person set, and whether the timeline follows its end. A row that lands changes neither.
  let ui = picks.start();
  let following = follows.start();

  function draw() {
    const seen = view(state);
    const time = clock();
    patch(document, places.run, runName(seen));
    patch(document, places.connection, pill(connection));
    patch(document, places.stages, strip(seen));
    patch(document, places.now, now(seen, time));
    patch(document, places.signal, band(connection));
    patch(document, places.deviceLabel, label(seen));
    patch(document, places.device, device(seen, ui));
    // AC-CN1.24, AC-CN1.25: the rows are drawn where they stand; the page goes to the end only while it follows.
    const trees = timeline(seen, ui, time);
    patch(document, places.rows, trees);
    const next = follows.landed(following, trees.map((tree) => tree.key).filter((key) => key !== WORKING));
    if (follows.toEnd(following, next)) page.scrollTo(places.rows, true);
    following = next;
    patch(document, places.timelineHead, header(seen, ui, following));
    patch(document, places.jump, jump(following));
  }

  /** "Jump to latest", and the End key: to the timeline's end, following again. */
  function latest() {
    following = follows.latest(following);
    page.scrollTo(places.rows, true);
    draw();
  }

  /** What a control does: `what` is the intent the page drew on it, and the key it is about. */
  function does(what) {
    if (what.do === "pick") ui = picks.pick(ui, what.key);
    else if (what.do === "clear") ui = picks.clear(ui);
    else if (what.do === "fold") ui = picks.fold(ui, what.key);
    else if (what.do === "mode") ui = picks.mode(ui, what.key);
    else if (what.do === "side") {
      const row = shownRow(view(state), ui);
      if (row !== null) ui = picks.side(ui, row.key, what.key);
    } else if (what.do === "latest") return latest();
    return draw();
  }

  /** A click on a control the page drew. A control that goes with its press leaves the focus on the timeline. */
  function pressed(event) {
    const what = page.intent(event.target);
    if (what === null) return;
    does(what);
    if (!page.onPage(document, what.node)) page.focus(places.rows);
  }

  /** Up and Down in the timeline: to the row before or after the one with the focus; from no row, to the newest. */
  function step(from, by) {
    const all = page.rows(places.rows);
    const at = all.indexOf(page.rowOf(places.rows, from));
    const to = at < 0 ? all.at(-1) : all[at + by];
    if (to !== undefined) page.focus(to);
  }

  /** Return on a row: a step's screen on the device; a model's row folds or unfolds its thinking. */
  function show(from) {
    const row = page.rowOf(places.rows, from);
    const what = page.control(row, "pick") ?? page.control(row, "fold");
    if (what !== null) does(what);
  }

  /** DR-CN12's keys. A key the page takes is the page's alone; every other key is left as it was. */
  function keyed(event) {
    const from = event.target;
    const on = page.intent(from);
    const timelined = [places.rows, places.timelineHead, places.jump].some((host) => page.inside(host, from));
    const where = { text: page.writtenIn(from), timeline: timelined, row: page.rowOf(places.rows, from) !== null, segmented: on !== null && on.node === from && SEGMENTED.includes(on.do) };
    const key = act(event, where);
    if (key === null) return;
    event.preventDefault();
    if (key === "needs") page.focus(places.needsTitle);
    else if (key === "latest") {
      latest();
      const newest = page.rows(places.rows).at(-1);
      if (newest !== undefined) page.focus(newest);
      page.scrollTo(places.rows, true);
    } else if (key === "first") {
      const first = page.rows(places.rows)[0];
      if (first !== undefined) page.focus(first);
      page.scrollTo(places.rows, false);
    } else if (key === "clear") does({ do: "clear" });
    else if (key === "up") step(from, -1);
    else if (key === "down") step(from, 1);
    else if (key === "show") show(from);
    else {
      const next = page.beside(on.node, key === "left" ? -1 : 1);
      if (next === null) return;
      does(next);
      page.focus(next.node);
    }
  }

  for (const host of [places.device, places.rows, places.timelineHead, places.jump]) host.addEventListener("click", pressed);
  document.addEventListener("keydown", keyed);
  // AC-CN1.24: where the person scrolled to says whether the timeline follows.
  places.rows.addEventListener("scroll", () => {
    const next = follows.scrolled(following, follows.gap(page.place(places.rows)));
    const turned = next.following !== following.following;
    following = next;
    if (turned) draw();
  });
  // AC-CN1.27: a picture the browser couldn't load. The event doesn't rise, so it is taken on its way down.
  places.device.addEventListener("error", (event) => {
    const address = page.pictureOf(event.target);
    if (address === null) return;
    ui = picks.unread(ui, address);
    draw();
  }, true);

  function open(run) {
    state = initial(run);
    ui = picks.start();
    following = follows.start();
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
