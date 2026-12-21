// The page's wiring, read by Node with no build step: node --test tests/main.test.mjs
// No browser and no network: the document is the stand-in of tests/stand_in_page.mjs, and the clock, the timers,
// `EventSource` and `fetch` are the stand-ins of tests/stand_in_world.mjs.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { elements, page } from "./stand_in_page.mjs";
import { settle, world } from "./stand_in_world.mjs";
import { NO_SIGNAL_AFTER_S, RUN_LIST_POLL_S } from "../static/limits.mjs";
import { PLACES, boot, runIn } from "../static/main.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const SECOND = 1000;
const START = "3fa9c210";
const PORTS_LINE = "The device's ports answer on the network. Turn the macOS firewall on.";
const INDEX = new URL("../static/index.html", import.meta.url);

/** A page on the stand-ins: its server holds these runs' golden rows, and opens `open` for a page that names no run. */
function served({ open = null, line = null, search = "", runs = [] } = {}) {
  const w = world();
  w.replies = {
    "/api/health": () => w.up({ start: START, ports: { state: "known", line } }),
    "/api/runs": () => w.up({ runs: [], open, total: runs.length }),
  };
  for (const name of runs) {
    const rows = rowsOf(name);
    w.replies[`/api/runs/${name}/rows`] = () => w.up({
      start: START, cursor: `${START}.${rows.length}`, more: false,
      events: [{ event: "reset", data: {} }, ...rows.map((row, at) => ({ id: `${START}.${at + 1}`, event: "row", data: row }))],
    });
  }
  w.answer = (url) => (w.replies[url.split("?")[0]] ?? (() => ({ ok: false, status: 404, json: async () => ({ error: "not_found" }) })))();
  w.document = page(Object.values(PLACES));
  w.at = (name) => w.document.getElementById(PLACES[name]);
  w.boot = () => boot({
    document: w.document, location: { search }, fetch: w.fetch, EventSource: w.EventSource, setTimeout: w.setTimeout, clearTimeout: w.clearTimeout,
    setInterval: w.setInterval, clock: () => w.now,
  });
  return w;
}

const chipWords = (w) => w.at("stages").childNodes.map((chip) => chip.textContent);

test("AC-CN1.46 (ADR 0032): a page that names no run opens the run the server picks, and draws its strip and its Running now line from the rows", async () => {
  const w = served({ open: "app-ask-open", runs: ["app-ask-open"] });
  w.now = Date.parse("2026-12-20T09:01:09.600Z") + 134 * SECOND;
  await w.boot();
  await settle();
  assert.deepEqual(w.asked.map((request) => request.url), ["/api/health", "/api/runs", "/api/runs/app-ask-open/rows"]);
  assert.deepEqual(w.streams.map((stream) => stream.url), [`/api/runs/app-ask-open/stream?after=${START}.10`]);
  assert.deepEqual(chipWords(w), [
    "1IntakeDoneapproved by a person", "2ResolveSkippedno walkthrough was asked for", '3AuthorNeeds youThe agent asks about "New note" and "Welcome".',
    "4ReplayWaiting", "5ReportWaiting",
  ]);
  assert.equal(w.at("now").textContent, 'NEEDS YOUAuthor waits for you: The agent asks about "New note" and "Welcome".waiting 2:14Go to the form');
  assert.equal(w.at("run").textContent, "app-ask-open · Notes.app · iPhone 16 · ios 18.0");
  assert.equal(w.at("connection").textContent, "Live");
  assert.equal(w.at("signal").childNodes.length, 0);
  assert.ok(w.asked.every((request) => (request.options?.method ?? "GET") === "GET"), "AC-CN1.41: the page sends no command");
});

test("AC-CN1.21 (ADR 0032): the time waiting moves with the clock, with no new row, and the elements stay the same elements", async () => {
  const w = served({ open: "app-ask-open", runs: ["app-ask-open"] });
  w.now = Date.parse("2026-12-20T09:01:09.600Z") + 134 * SECOND;
  await w.boot();
  await settle();
  const go = elements(w.at("now")).find((node) => node.tagName === "a");
  const chips = [...w.at("stages").childNodes];
  await w.pass(3 * SECOND);
  assert.ok(w.at("now").textContent.includes("waiting 2:17"));
  assert.equal(elements(w.at("now")).find((node) => node.tagName === "a"), go, "the link a person may have the focus on is not made again");
  assert.deepEqual([...w.at("stages").childNodes], chips);
});

test("AC-CN1.17 (ADR 0032): a run turns quiet on the page with no new row", async () => {
  const w = served({ open: "app-author-running", runs: ["app-author-running"] });
  w.now = Date.parse("2026-12-20T09:01:16.700Z") + 119 * SECOND;
  await w.boot();
  await settle();
  assert.ok(w.at("now").textContent.startsWith("RUNNING NOW"));
  await w.pass(2 * SECOND);
  assert.ok(w.at("now").textContent.startsWith("QUIETQuiet in Author: no new record for 2:01."));
});

test("AC-CN1.11 (ADR 0032): a row that lands on the stream is drawn, in the chip it belongs to", async () => {
  const w = served({ open: "app-ask-open", runs: ["app-ask-open"] });
  await w.boot();
  await settle();
  w.streams[0].opens();
  const replay = rowsOf("app-ask-open").find((row) => row.key === "stage:replay");
  w.streams[0].sends("row", { ...replay, state: "running", at: "2026-12-20T09:03:00Z" }, `${START}.11`);
  assert.equal(chipWords(w)[3], "4ReplayRunning");
  w.streams[0].sends("reset", {});
  assert.deepEqual(chipWords(w), ["1IntakeWaiting", "2ResolveWaiting", "3AuthorWaiting", "4ReplayWaiting", "5ReportWaiting"]);
});

test("AC-CN1.15 (ADR 0032): a lost connection shows Reconnecting, then No signal with its band, and the page keeps the last state it had", async () => {
  const w = served({ open: "app-pass", runs: ["app-pass"] });
  await w.boot();
  await settle();
  w.streams[0].opens();
  const before = chipWords(w);
  w.answer = w.down;
  w.failing = true;
  w.streams[0].drops();
  await w.pass(3 * SECOND);
  assert.equal(w.at("connection").textContent, "Reconnecting");
  assert.equal(w.at("signal").childNodes.length, 0);
  await w.pass(NO_SIGNAL_AFTER_S * SECOND);
  assert.equal(w.at("connection").textContent, "No signal");
  assert.equal(w.at("signal").textContent, "No signal. The page shows the last state it had and reconnects by itself. Nothing you send can arrive until then.");
  assert.deepEqual(chipWords(w), before);
  w.failing = false;
  await w.pass(3 * SECOND);
  w.open().at(-1).opens();
  assert.equal(w.at("connection").textContent, "Live");
  assert.equal(w.at("signal").childNodes.length, 0);
});

test("AC-CN0.14 (ADR 0032): the page shows the ports line the server gives, as text, and shows nothing when there is none", async () => {
  const shown = served({ line: PORTS_LINE });
  shown.at("ports").setAttribute("hidden", "");
  await shown.boot();
  assert.equal(shown.at("ports").textContent, PORTS_LINE);
  assert.ok(!shown.at("ports").hasAttribute("hidden"));

  const none = served({ line: null });
  none.at("ports").setAttribute("hidden", "");
  await none.boot();
  assert.ok(none.at("ports").hasAttribute("hidden"));
  assert.equal(none.at("ports").textContent, "");

  const odd = served({ line: "<b>not known</b>" });
  await odd.boot();
  assert.equal(odd.at("ports").textContent, "<b>not known</b>");
  assert.equal(elements(odd.at("ports")).length, 0);
});

test("AC-CN1.46 (ADR 0032): a page whose address names a run opens that run, and doesn't ask which to open", async () => {
  const w = served({ open: "app-pass", runs: ["app-pass", "app-infra"], search: "?run=app-infra" });
  await w.boot();
  await settle();
  assert.deepEqual(w.asked.map((request) => request.url), ["/api/health", "/api/runs/app-infra/rows"]);
  assert.ok(w.at("now").textContent.startsWith("FINISHEDStopped in Author: the device stopped answering."));
  assert.equal(runIn("?run=app-infra"), "app-infra");
  assert.equal(runIn("?x=1&run=a%20b"), "a b");
  assert.equal(runIn(""), null);
  assert.equal(runIn("?run="), null);
});

test("AC-CN1.21 (ADR 0032): with no run to open the page says so, and asks again every five seconds until there is one", async () => {
  const w = served({ open: null, runs: ["app-pass"] });
  await w.boot();
  assert.equal(w.at("now").textContent, "NOTHING RUNNINGNo run is open.");
  assert.equal(w.at("run").textContent, "No run open");
  assert.equal(chipWords(w).length, 5);
  assert.equal(w.streams.length, 0);
  const asked = () => w.asked.filter((request) => request.url === "/api/runs").length;
  assert.equal(asked(), 1);
  await w.pass(RUN_LIST_POLL_S * SECOND);
  assert.equal(asked(), 2);
  // A server that doesn't answer is asked again too.
  w.answer = w.down;
  await w.pass(RUN_LIST_POLL_S * SECOND);
  assert.equal(asked(), 3);
  const up = served({ open: "app-pass", runs: ["app-pass"] });
  w.answer = up.answer;
  await w.pass(RUN_LIST_POLL_S * SECOND);
  assert.equal(asked(), 4);
  assert.ok(w.at("now").textContent.startsWith("FINISHEDRun finished: PASS."));
  await w.pass(4 * RUN_LIST_POLL_S * SECOND);
  assert.equal(asked(), 4, "once a run is open the page stops asking which to open");
});

test("AC-CN5.3 (ADR 0032): every place the wiring draws in is a place of the page as it is served", () => {
  const text = readFileSync(INDEX, "utf8");
  for (const id of ["icons", ...Object.values(PLACES)]) assert.equal(text.split(`id="${id}"`).length - 1, 1, id);
});
