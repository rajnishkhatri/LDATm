// The page's wiring (spec ldatm-console; ADR 0032). It composes the page's other modules and holds no rule of its own:
// the reducer folds, the client fetches, each view draws a tree, and `dom.mjs` alone changes the page.
// What the browser gives (the document, `fetch`, `EventSource`, the timers, the clock) is handed to `boot`, so a
// test hands in stand-ins. In a browser the last lines of this file hand in the real ones.
import * as announce from "./announce.mjs";
import * as attention from "./attention.mjs";
import * as selfcheck from "./selfcheck.mjs";
import { CONNECTION, watch } from "./client.mjs";
import * as page from "./dom.mjs";
import { patch, shown } from "./dom.mjs";
import * as follows from "./follow.mjs";
import { act } from "./keys.mjs";
import { RUN_LIST_POLL_S } from "./limits.mjs";
import * as picks from "./pick.mjs";
import { fold, initial, view } from "./state.mjs";
import { device, label, liveOf, shownRow } from "./view-device.mjs";
import { needs } from "./view-needs.mjs";
import { band, now, pill } from "./view-now.mjs";
import * as lists from "./view-runs.mjs";
import { strip } from "./view-strip.mjs";
import { header, jump, timeline, WORKING } from "./view-timeline.mjs";

/** The places of the page this file draws in or moves the focus to, by the id each has in index.html. */
export const PLACES = {
  stages: "stages", now: "now-line", signal: "signal", ports: "ports", run: "run-name", runList: "run-list", connection: "connection",
  sayPolite: "say-polite", sayNow: "say-now", selfcheck: "selfcheck", needsTitle: "needs-title", needsBody: "needs-body", deviceLabel: "device-label", device: "device-body", timelineHead: "timeline-head", rows: "timeline-rows", jump: "timeline-jump",
};
/** The intents of a segmented control's buttons. */
const SEGMENTED = ["mode", "side", "show"];

const SECOND_MS = 1000;
const HEALTH = "/api/health";
const RUNS = "/api/runs";
// AC-CN0.14: what the page asks when a person turns Live on, so the server reads the ports again.
const PORTS_AGAIN = "/api/health?ports=read";
const LIVE_LOST = "The live screen stopped.";
const NO_ANSWER = "The console didn't say whether the device's screen can be shown.";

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

/** A store that lasts as long as the page, for a browser that gives none. */
function memory() {
  const items = new Map();
  return { getItem: (name) => items.get(name) ?? null, setItem: (name, value) => items.set(name, String(value)) };
}

/**
 * Start the page. Resolves when the first look at the server is done; the page then goes on by its timers and its
 * stream. `storage`, `Notification` and `AudioContext` are the browser's, where it has them (AC-CN1.48 to 1.53).
 */
export async function boot({ document, location, fetch, EventSource, setTimeout, clearTimeout, setInterval, clock, storage, Notification, AudioContext, measure }) {
  const places = Object.fromEntries(Object.entries(PLACES).map(([name, id]) => [name, document.getElementById(id)]));
  let state = initial(null);
  let connection = CONNECTION[0];
  // What a person set, and whether the timeline follows its end. A row that lands changes neither.
  let ui = picks.start();
  let following = follows.start();
  // Live (AC-CN1.28, AC-CN1.35): the device view's answer while Live is on and the tab is seen, else null; the
  // round of asking it belongs to; and whether the live picture broke since Live was turned on.
  let answer = null;
  let round = 0;
  let lost = false;
  // The run list (AC-CN1.43 to 1.47): the server's listing, as last asked, and what a person set on the list.
  let listing = null;
  let list = lists.closed();
  // Attention (AC-CN1.48 to 1.53): the page's own store, what it holds, and the sound interface once there is one.
  const kept = storage ?? memory();
  let settings = attention.read(kept);
  let sound = null;
  // Announcements (AC-CN5.19, 5.23, 5.24): the queue and its timer; the open run's waits already said; whether the
  // page saw the run going, so that only an end it saw is said; whether "No signal" was said.
  let says = announce.quiet();
  let saying = null;
  let announced = new Set();
  let going = false;
  let endSaid = false;
  let noSignal = false;
  // The open run's watcher. Opening another run stops it first, so its stream closes, its place on the server is
  // given back, and what it still says reaches nothing (AC-CN1.11, AC-CN0.8).
  let watching = null;

  function draw() {
    const seen = view(state);
    const time = clock();
    patch(document, places.run, lists.runButton(seen, listing, list));
    patch(document, places.runList, lists.runList(seen, listing, list, time, attention.controls(settings, permission())));
    shown(places.runList, list.open);
    patch(document, places.connection, pill(connection));
    patch(document, places.stages, strip(seen));
    patch(document, places.now, now(seen, time));
    patch(document, places.signal, band(connection));
    patch(document, places.needsBody, needs(seen, time));
    patch(document, places.deviceLabel, label(seen));
    patch(document, places.device, device(seen, ui, answer));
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
    else if (what.do === "mode") {
      const was = ui.mode;
      ui = picks.mode(ui, what.key);
      if (ui.mode !== "live") stopLooking();
      else if (was !== "live") {
        lost = false;
        readPorts();
        startLooking();
      }
    }
    else if (what.do === "side") {
      const row = shownRow(view(state), ui);
      if (row !== null) ui = picks.side(ui, row.key, what.key);
    } else if (what.do === "latest") return latest();
    else if (what.do === "runs") return runsPressed();
    else if (what.do === "close") return closeList();
    else if (what.do === "show") list = lists.showing(list, what.key);
    else if (what.do === "open") return openFromList(what.key);
    else if (what.do === "sound") turnSound();
    else if (what.do === "notify") turnNotify();
    return draw();
  }

  /** The notification interface's permission, or "missing" where the browser has none (AC-CN1.48). */
  function permission() {
    return typeof Notification === "function" ? Notification.permission : "missing";
  }

  function keep(next) {
    settings = next;
    attention.write(kept, settings);
  }

  /** The sound switch. Turning it on is a click, so the sound interface is made now (AC-CN1.50). */
  function turnSound() {
    keep({ ...attention.read(kept), sound: !settings.sound });
    if (settings.sound) sound = attention.ready(AudioContext, sound);
  }

  /** The notification switch. The permission is asked here, on the person's click, and never on load (AC-CN1.52). */
  function turnNotify() {
    const now = permission();
    if (now === "missing" || now === "denied") return;
    const on = !(settings.notify && now === "granted");
    keep({ ...attention.read(kept), notify: on });
    if (on && now === "default") Notification.requestPermission().then(draw, draw);
  }

  /**
   * AC-CN1.49 to 1.53: the title while any listed run needs a person, and a tone and a notification once for each
   * new wait. The store is read again first: another tab of this browser may have signalled a wait already.
   */
  function signal() {
    const waits = attention.waitsOf(listing, view(state));
    page.title(document, attention.title(waits));
    const { fresh, settings: next } = attention.fresh(attention.read(kept), waits);
    if (fresh.length === 0) return;
    keep(next);
    if (settings.sound) sound = attention.tone(AudioContext, sound);
    if (settings.notify && permission() === "granted") {
      for (const wait of fresh) {
        const { title, body, tag } = attention.notice(wait);
        new Notification(title, { body, tag }); // eslint-disable-line no-new
      }
    }
  }

  /** One more to say; the queue says it when it is due (AC-CN5.24). */
  function say(item) {
    says = announce.add(says, item, clock());
    plan();
  }

  function plan() {
    if (saying !== null) clearTimeout(saying);
    const due = announce.dueAt(says);
    saying = due === null ? null : setTimeout(speak, Math.max(0, due - clock()));
  }

  function speak() {
    saying = null;
    const { say: said, queue } = announce.next(says, clock());
    says = queue;
    if (said !== null) patch(document, said.now ? places.sayNow : places.sayPolite, said.text);
    plan();
  }

  /** AC-CN5.23, AC-CN5.19: the open run's new waits, said once each, and its end, once, when the page saw it going. */
  function heard() {
    const seen = view(state);
    for (const wait of seen.waits) {
      if (announced.has(wait.key)) continue;
      announced.add(wait.key);
      say(announce.waitOpened(wait));
      if (announce.movesFocus(document.activeElement, document.body)) page.focus(places.needsTitle);
    }
    if (seen.ending === null) going = true;
    else if (going && !endSaid) {
      endSaid = true;
      say(announce.ended(seen.ending.sentence));
    }
  }

  /** The run's name in the top bar: the list opens, with the focus in its box; or it closes. */
  function runsPressed() {
    list = lists.toggle(list);
    draw();
    if (list.open) page.focus(page.field(places.runList) ?? places.runList);
  }

  /** Escape in the list: it closes, and the focus goes back to the run's name. */
  function closeList() {
    list = lists.close(list);
    draw();
    page.focus(page.control(places.run, "runs").node);
  }

  /** A run picked in the list: it opens, unless it is open already, and the list closes. */
  function openFromList(run) {
    if (run !== view(state).id) open(run);
    closeList();
  }

  /** Up and Down in the list: to the run before or after the one with the focus; from no run, to the first. */
  function stepRuns(from, by) {
    const all = page.controls(places.runList, "open");
    const at = all.indexOf(from);
    const to = at < 0 ? all[0] : all[at + by];
    if (to !== undefined) page.focus(to);
  }

  /** A click on a control the page drew. A control that goes with its press leaves the focus on the timeline. */
  function pressed(event) {
    const what = page.intent(event.target);
    if (what === null) return;
    does(what);
    if (!page.onPage(document, what.node) && !page.inside(places.run, document.activeElement)) page.focus(places.rows);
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
    const where = {
      text: page.writtenIn(from), timeline: timelined, row: page.rowOf(places.rows, from) !== null, segmented: on !== null && on.node === from && SEGMENTED.includes(on.do),
      runs: list.open && page.inside(places.runList, from), run: on !== null && on.node === from && on.do === "open",
    };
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
    else if (key === "close") closeList();
    else if (key === "previous") stepRuns(from, -1);
    else if (key === "next") stepRuns(from, 1);
    else if (key === "open") does(on);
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

  for (const host of [places.run, places.runList, places.device, places.rows, places.timelineHead, places.jump]) host.addEventListener("click", pressed);
  // AC-CN1.45: what a person writes in the list's box filters it as they write.
  places.runList.addEventListener("input", (event) => {
    list = lists.filtered(list, page.typed(event.target));
    draw();
  });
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
    if (address === liveOf(view(state).id)) {
      lost = true;
      answer = { mode: "none", reason: LIVE_LOST };
    } else ui = picks.unread(ui, address);
    draw();
  }, true);
  // AC-CN1.35: a hidden tab shows no live picture, so its stream is closed; seen again, Live asks at once.
  document.addEventListener("visibilitychange", () => {
    if (ui.mode !== "live") return;
    if (document.hidden === true) stopLooking();
    else startLooking();
    draw();
  });

  /** AC-CN0.14: the one line about the device's ports, when the server has one to give; none when it says there is none. */
  function showPorts(health) {
    if (health === null) return;
    const line = health?.ports?.line;
    const there = typeof line === "string" && line !== "";
    patch(document, places.ports, there ? line : []);
    shown(places.ports, there);
  }

  async function readPorts() {
    showPorts(await ask(fetch, PORTS_AGAIN));
  }

  /** No picture and no asking: the person left Live, or the tab is hidden. A round still being asked is let go. */
  function stopLooking() {
    round += 1;
    answer = null;
  }

  function startLooking() {
    stopLooking();
    look(round);
  }

  /** Ask the device view for the open run, draw what changed, and ask again in a few seconds while Live is on and seen. */
  async function look(mine) {
    const run = view(state).id;
    if (run === null) return;
    const got = await ask(fetch, `/api/runs/${encodeURIComponent(run)}/device`);
    if (mine !== round) return;
    let next = got?.mode === "stream" || got?.mode === "none" ? got : { mode: "none", reason: NO_ANSWER };
    // A picture that broke is not opened again by the page itself, until the device view says something else.
    if (lost && next.mode === "stream") next = answer;
    else lost = false;
    if (next?.mode !== answer?.mode || next?.reason !== answer?.reason) {
      answer = next;
      draw();
    }
    setTimeout(() => {
      if (mine === round) look(mine);
    }, RUN_LIST_POLL_S * SECOND_MS);
  }

  function open(run) {
    stopLooking();
    announced = new Set();
    going = false;
    endSaid = false;
    state = initial(run);
    ui = picks.start();
    following = follows.start();
    watching?.stop();
    draw();
    watching = watch(run, {
      EventSource, fetch, setTimeout, clearTimeout, now: clock,
      onEvents(events) {
        state = fold(state, events);
        draw();
        heard();
        signal();
      },
      onConnection(next) {
        connection = next;
        draw();
        // DR-CN12: "No signal" is said once it shows, and "Live again" only after it (AC-CN5.23).
        if (next === "none" && !noSignal) {
          noSignal = true;
          say(announce.NO_SIGNAL);
        } else if (next === "live" && noSignal) {
          noSignal = false;
          say(announce.LIVE_AGAIN);
        }
      },
    });
  }

  /**
   * The run list, asked now and every few seconds (AC-CN1.47). With no run open, the run the server picks is
   * opened (AC-CN1.46); while there is none, or no answer, the page asks again.
   */
  async function listRuns() {
    const got = await ask(fetch, RUNS);
    if (got !== null) {
      listing = got;
      if (view(state).id === null && typeof got.open === "string" && got.open !== "") open(got.open);
      else draw();
      signal();
    }
    setTimeout(listRuns, RUN_LIST_POLL_S * SECOND_MS);
  }

  draw();
  // The time running or waiting moves, and a run turns quiet, with no new row (AC-CN1.17, 1.21).
  setInterval(draw, SECOND_MS);

  showPorts(await ask(fetch, HEALTH));

  const named = runIn(location.search);
  if (named !== null) open(named);
  await listRuns();
  // The plan's §5: with ?selfcheck=1 the page writes what it measures of itself, once it has drawn, for selfcheck.py.
  if (selfcheck.asked(location.search) && typeof measure === "function") {
    setTimeout(() => patch(document, places.selfcheck, JSON.stringify(measure())), RUN_LIST_POLL_S * SECOND_MS / 2);
  }
}

/** The browser's local store, or none where the page may not use one. */
function storeOf() {
  try {
    return globalThis.localStorage;
  } catch {
    return undefined; // a browser that refuses the store to this page: the page keeps its settings in memory
  }
}

if (typeof document !== "undefined") {
  // Script errors, counted for the self-check (the plan's §5).
  let errors = 0;
  globalThis.addEventListener("error", () => { errors += 1; });
  globalThis.addEventListener("unhandledrejection", () => { errors += 1; });
  boot({
    document,
    location,
    fetch: (...parts) => fetch(...parts),
    EventSource,
    setTimeout: (...parts) => setTimeout(...parts),
    clearTimeout: (id) => clearTimeout(id),
    setInterval: (...parts) => setInterval(...parts),
    clock: () => Date.now(),
    storage: storeOf(),
    Notification: globalThis.Notification,
    AudioContext: globalThis.AudioContext,
    measure: () => selfcheck.measure(document, globalThis, errors),
  });
}
