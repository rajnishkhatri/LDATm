// The page's wiring, read by Node with no build step: node --test tests/main.test.mjs
// No browser and no network: the document is the stand-in of tests/stand_in_page.mjs, and the clock, the timers,
// `EventSource` and `fetch` are the stand-ins of tests/stand_in_world.mjs.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { elements, page } from "./stand_in_page.mjs";
import { settle, world } from "./stand_in_world.mjs";
import { notices, sounds, store } from "./stand_in_browser.mjs";
import { ANNOUNCE_EVERY_S, NO_SIGNAL_AFTER_S, RUN_LIST_POLL_S } from "../static/limits.mjs";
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
  w.boot = (browser = {}) => boot({
    document: w.document, location: { search }, fetch: w.fetch, EventSource: w.EventSource, setTimeout: w.setTimeout, clearTimeout: w.clearTimeout,
    setInterval: w.setInterval, clock: () => w.now, ...browser,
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
  // The run list is asked for the count in the top bar (AC-CN1.47, wave 6); the run the server would pick is not opened.
  assert.deepEqual(w.asked.map((request) => request.url), ["/api/health", "/api/runs/app-infra/rows", "/api/runs"]);
  assert.deepEqual(w.streams.map((stream) => stream.url.split("?")[0]), ["/api/runs/app-infra/stream"]);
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
  // Once a run is open the page doesn't open another; it still asks for the list, for the count in the top bar (AC-CN1.47, wave 6).
  assert.equal(asked(), 8);
  assert.equal(w.streams.length, 1, "once a run is open the page opens no other");
});

test("AC-CN5.3 (ADR 0032): every place the wiring draws in is a place of the page as it is served", () => {
  const text = readFileSync(INDEX, "utf8");
  for (const id of ["icons", ...Object.values(PLACES)]) assert.equal(text.split(`id="${id}"`).length - 1, 1, id);
});

// Wave 5: the timeline and the device panel, on the stand-ins. The stand-in document lays nothing out: every row is
// 40 px high, and a test gives the timeline a height so it scrolls.
const ROW_PX = 40;
const VIEW_PX = 200;
const AUTHOR_END = Date.parse("2026-12-20T09:01:16.700Z");
const tagged = (host, tag) => elements(host).filter((node) => node.tagName === tag);
const classed = (host, name) => elements(host).filter((node) => (node.getAttribute("class") ?? "").split(" ").includes(name));
const rowOf = (w, key) => elements(w.at("rows")).find((node) => node.getAttribute("data-key") === key);
const laterRow = (name, key, fields) => {
  const rows = rowsOf(name);
  const like = rows.find((row) => row.key === key);
  return { ...like, order: [rows.at(-1).order[0] + 60, like.order[1], 99], ...fields };
};
const TURN = { key: "turn:99", kind: "turn", turn: 4, text: "I look again.", at: "2026-12-20T09:02:16Z" };

/** A page that has an open run's rows, with a timeline short enough to scroll. */
async function opened(name) {
  const w = served({ open: name, runs: [name] });
  w.now = AUTHOR_END + SECOND;
  w.at("rows").viewHeight = VIEW_PX;
  await w.boot();
  await settle();
  w.streams[0].opens();
  w.lands = (row, count) => w.streams[0].sends("row", row, `${START}.${count}`);
  return w;
}

test("AC-CN1.24 (ADR 0032): the timeline follows the newest row while the person is within 48 px of its end", async () => {
  const w = await opened("app-author-running");
  const rows = w.at("rows");
  // 12 rows and the one line, at 40 px each: the page went to the end when the rows landed.
  assert.equal(rows.childNodes.length, 13);
  assert.equal(rows.scrollTop, 13 * ROW_PX - VIEW_PX);
  assert.equal(w.at("timelineHead").textContent, "12 rowsFollowing");
  assert.equal(w.at("jump").childNodes.length, 0);
  // 40 px up is within the threshold: a row lands, and the page is at the end again.
  rows.scrollTop -= ROW_PX;
  assert.equal(w.at("timelineHead").textContent, "12 rowsFollowing");
  w.lands(laterRow("app-author-running", "turn:13", TURN), 16);
  assert.equal(rows.childNodes.length, 13, "the turn landed and the line went");
  assert.equal(rows.scrollTop, 13 * ROW_PX - VIEW_PX);
  assert.equal(w.at("timelineHead").textContent, "13 rowsFollowing");
});

test("AC-CN1.25 (ADR 0032): a row arriving while the person has scrolled up doesn't move the position, and the count is one", async () => {
  const w = await opened("app-author-running");
  const rows = w.at("rows");
  rows.scrollTop = ROW_PX;
  const reading = [...rows.childNodes].slice(0, 6);
  assert.equal(w.at("timelineHead").textContent, "12 rows", "it follows no longer");
  assert.equal(w.at("jump").textContent, "Jump to latest · 0 new");
  w.lands(laterRow("app-author-running", "turn:13", TURN), 16);
  assert.equal(rows.scrollTop, ROW_PX, "the position didn't move");
  assert.deepEqual([...rows.childNodes].slice(0, 6), reading, "the rows being read are the same elements");
  assert.equal(w.at("jump").textContent, "Jump to latest · 1 new");
  // The clock's own drawing, each second, counts nothing and moves nothing.
  await w.pass(3 * SECOND);
  assert.deepEqual([rows.scrollTop, w.at("jump").textContent], [ROW_PX, "Jump to latest · 1 new"]);
  // The pill: to the end, following again, and the pill is gone.
  tagged(w.at("jump"), "button")[0].send("click");
  assert.equal(rows.scrollTop, rows.scrollHeight - VIEW_PX);
  assert.equal(w.at("jump").childNodes.length, 0);
  assert.equal(w.at("timelineHead").textContent, "13 rowsFollowing");
  assert.equal(w.document.activeElement, rows, "the focus doesn't fall off the page with the pill");
});

test("AC-CN1.36 (ADR 0032): a picked step's screen stays when a row lands; Follow newest, Escape in the timeline and Live clear the pick", async () => {
  const w = await opened("app-author-running");
  const badge = () => classed(w.at("device"), "badge")[0].textContent;
  const picture = () => tagged(w.at("device"), "img").map((node) => node.getAttribute("src"));
  assert.deepEqual([badge(), picture()], ["Step 4", ["/api/runs/app-author-running/screen/observe-0003.png"]]);
  assert.equal(w.at("deviceLabel").textContent, "iosiPhone 16 · 18.0");
  rowOf(w, "step:2").send("click");
  assert.deepEqual([badge(), picture()], ["Step 2", ["/api/runs/app-author-running/screen/observe-0001.png"]]);
  assert.equal(w.at("timelineHead").textContent, "12 rowsDevice shows step 2Follow newest");
  assert.equal(rowOf(w, "step:2").getAttribute("aria-pressed"), "true");
  // A newer step lands: the picked screen is not replaced.
  const shown = tagged(w.at("device"), "img")[0];
  w.lands(laterRow("app-author-running", "step:3", { key: "step:5", n: 5, before: "sources/observe-0005.png" }), 16);
  assert.deepEqual([badge(), picture()], ["Step 2", ["/api/runs/app-author-running/screen/observe-0001.png"]]);
  assert.equal(tagged(w.at("device"), "img")[0], shown, "the same picture element: nothing was loaded again");
  // "Follow newest".
  tagged(w.at("timelineHead"), "button")[0].send("click");
  assert.deepEqual([badge(), picture()], ["Step 5", ["/api/runs/app-author-running/screen/observe-0005.png"]]);
  assert.equal(w.at("timelineHead").textContent, "13 rowsFollowing");
  assert.equal(w.document.activeElement, w.at("rows"));
  // Escape, in the timeline.
  rowOf(w, "step:2").send("click");
  assert.equal(badge(), "Step 2");
  assert.equal(rowOf(w, "step:1").send("keydown", { key: "Escape" }).defaultPrevented, true);
  assert.equal(badge(), "Step 5");
  // Escape outside the timeline is not the page's key.
  rowOf(w, "step:2").send("click");
  assert.equal(w.at("device").send("keydown", { key: "Escape" }).defaultPrevented, false);
  assert.equal(badge(), "Step 2");
  // Switching to Live.
  const mode = (key) => elements(w.at("device")).find((node) => node.getAttribute("data-do") === "mode" && node.getAttribute("data-key") === key);
  mode("live").send("click");
  assert.equal(classed(w.at("device"), "empty-title")[0].textContent, "Looking for the device's screen");
  assert.deepEqual(picture(), []);
  assert.equal(w.at("timelineHead").textContent, "13 rowsFollowing");
  mode("saved").send("click");
  assert.equal(badge(), "Step 5", "back on the newest step, not on the step picked before");
  assert.ok(w.asked.every((request) => (request.options?.method ?? "GET") === "GET"), "AC-CN1.41: the page sent no command");
  assert.deepEqual(w.asked.map((request) => request.url.split("?")[0]), ["/api/health", "/api/runs", "/api/runs/app-author-running/rows", "/api/health", "/api/runs/app-author-running/device"],
    "and asked for nothing more than Live asks");
});

test("AC-CN1.31 (ADR 0032): Before and After are pressed on the page, for the step shown, and the next step opens on Before", async () => {
  const w = await opened("app-author-running");
  const side = (key) => elements(w.at("device")).find((node) => node.getAttribute("data-do") === "side" && node.getAttribute("data-key") === key);
  rowOf(w, "step:2").send("click");
  assert.deepEqual([side("before").getAttribute("aria-pressed"), side("after").getAttribute("aria-pressed")], ["true", "false"]);
  side("after").send("click");
  assert.deepEqual(tagged(w.at("device"), "img").map((node) => [node.getAttribute("src"), node.getAttribute("alt")]), [
    ["/api/runs/app-author-running/screen/observe-0003.png", "What the agent saw at step 2, after the tap."],
  ]);
  rowOf(w, "step:4").send("click");
  assert.equal(side("before").getAttribute("aria-pressed"), "true");
  rowOf(w, "step:1").send("click");
  assert.equal(side("before"), undefined, "an observe step has no Before and no After");
});

test("AC-CN1.27 (ADR 0032): a picture the browser can't load becomes the empty box, and no other picture takes its place", async () => {
  const w = await opened("app-author-running");
  const picture = tagged(w.at("device"), "img")[0];
  picture.send("error");
  assert.deepEqual(tagged(w.at("device"), "img"), []);
  assert.equal(classed(w.at("device"), "empty")[0].textContent, "This step's screen can't be read");
  // Another step that names another picture still shows its own.
  rowOf(w, "step:1").send("click");
  assert.deepEqual(tagged(w.at("device"), "img").map((node) => node.getAttribute("src")), ["/api/runs/app-author-running/screen/observe-0001.png"]);
});

test("AC-CN5.22 (ADR 0032): End in a text box doesn't jump the timeline, and N in one moves no focus; outside a text box both act", async () => {
  const w = await opened("app-author-running");
  const rows = w.at("rows");
  rows.scrollTop = 0;
  assert.equal(w.at("jump").textContent, "Jump to latest · 0 new");
  for (const tag of ["input", "textarea", "select"]) {
    const box = w.document.createElement(tag);
    rows.parentNode.appendChild(box); // a text box, wherever the page may come to have one
    box.focus();
    assert.equal(box.send("keydown", { key: "End" }).defaultPrevented, false, tag);
    assert.equal(box.send("keydown", { key: "n" }).defaultPrevented, false, tag);
    assert.deepEqual([rows.scrollTop, w.document.activeElement], [0, box], tag);
    rows.parentNode.removeChild(box);
  }
  // A box a person writes in that is no form field.
  const written = w.document.createElement("div");
  written.setAttribute("contenteditable", "true");
  rows.appendChild(written);
  assert.equal(written.send("keydown", { key: "End" }).defaultPrevented, false);
  rows.removeChild(written);
  assert.equal(rows.scrollTop, 0);
  // In the timeline, End jumps to the latest row and follows again.
  const first = rows.childNodes[0];
  assert.equal(first.send("keydown", { key: "End" }).defaultPrevented, true);
  assert.equal(rows.scrollTop, rows.scrollHeight - VIEW_PX);
  assert.equal(w.at("jump").childNodes.length, 0);
  assert.equal(w.document.activeElement, rows.childNodes[11], "the focus is on the newest row");
  // N, anywhere but a text box, moves the focus to the Needs you title.
  assert.equal(w.at("stages").send("keydown", { key: "n" }).defaultPrevented, true);
  assert.equal(w.document.activeElement, w.at("needsTitle"));
  // A key that is not the page's is left alone, and so is one held with Command.
  assert.equal(first.send("keydown", { key: "j" }).defaultPrevented, false);
  assert.equal(first.send("keydown", { key: "End", metaKey: true }).defaultPrevented, false);
});

test("AC-CN5.20 (ADR 0032): Up and Down move between the timeline's rows, Home goes to the first, and Return shows a row's screen", async () => {
  const w = await opened("app-author-running");
  const rows = w.at("rows");
  const at = () => [...rows.childNodes].indexOf(w.document.activeElement);
  // From the timeline itself, the first press goes to the newest row; the line that is no row is passed over.
  rows.focus();
  rows.send("keydown", { key: "ArrowUp" });
  assert.equal(at(), 11);
  assert.equal(rows.childNodes[12].getAttribute("tabindex"), null);
  w.document.activeElement.send("keydown", { key: "ArrowDown" });
  assert.equal(at(), 11, "there is no row after the newest");
  w.document.activeElement.send("keydown", { key: "ArrowUp" });
  w.document.activeElement.send("keydown", { key: "ArrowUp" });
  assert.equal(at(), 9);
  assert.equal(w.document.activeElement.getAttribute("data-key"), "step:3");
  // Return on a step shows its screen on the device.
  assert.equal(w.document.activeElement.send("keydown", { key: "Enter" }).defaultPrevented, true);
  assert.equal(classed(w.at("device"), "badge")[0].textContent, "Step 3");
  assert.equal(at(), 9, "the focus stays on the row");
  // Home goes to the first row, which is above the threshold, so the timeline stops following.
  w.document.activeElement.send("keydown", { key: "Home" });
  assert.deepEqual([at(), rows.scrollTop], [0, 0]);
  assert.equal(w.at("jump").textContent, "Jump to latest · 0 new");
  w.document.activeElement.send("keydown", { key: "ArrowUp" });
  assert.equal(at(), 0, "there is no row before the first");
  // Return on a model's row unfolds its thinking, and folds it again.
  for (let step = 0; step < 4; step += 1) w.document.activeElement.send("keydown", { key: "ArrowDown" });
  const bubble = w.document.activeElement;
  assert.ok(bubble.textContent.startsWith("Model · turn 1"));
  assert.equal(classed(bubble, "thinking").length, 0);
  bubble.send("keydown", { key: "Enter" });
  assert.equal(classed(bubble, "thinking")[0].textContent, rowsOf("app-author-running").find((row) => row.key === "thinking:3").text);
  assert.equal(w.document.activeElement, bubble);
  // The fold is a button too: a click folds it.
  classed(bubble, "fold")[0].send("click");
  assert.equal(classed(bubble, "thinking").length, 0);
});

test("AC-CN5.20 (ADR 0032): Left and Right change a segmented control's pick and move the focus with it", async () => {
  const w = await opened("app-author-running");
  const pressed = (intent) => elements(w.at("device")).filter((node) => node.getAttribute("data-do") === intent).map((node) => node.getAttribute("aria-pressed"));
  const button = (intent, key) => elements(w.at("device")).find((node) => node.getAttribute("data-do") === intent && node.getAttribute("data-key") === key);
  button("mode", "saved").focus();
  assert.deepEqual(pressed("mode"), ["false", "true"]);
  assert.equal(button("mode", "saved").send("keydown", { key: "ArrowLeft" }).defaultPrevented, true);
  assert.deepEqual(pressed("mode"), ["true", "false"]);
  assert.equal(w.document.activeElement, button("mode", "live"));
  // There is nothing left of the first button: the pick stays.
  assert.equal(button("mode", "live").send("keydown", { key: "ArrowLeft" }).defaultPrevented, true);
  assert.deepEqual(pressed("mode"), ["true", "false"]);
  button("mode", "live").send("keydown", { key: "ArrowRight" });
  assert.deepEqual(pressed("mode"), ["false", "true"]);
  // Before and After, on the newest step, an act.
  button("side", "before").focus();
  button("side", "before").send("keydown", { key: "ArrowRight" });
  assert.deepEqual(pressed("side"), ["false", "true"]);
  assert.equal(w.document.activeElement, button("side", "after"));
  // Up and Down are the timeline's, and do nothing here.
  assert.equal(button("side", "after").send("keydown", { key: "ArrowUp" }).defaultPrevented, false);
});

test("AC-CN1.33 (ADR 0032): a click or a key on the device's picture does nothing", async () => {
  const w = await opened("app-author-running");
  const before = w.at("device").textContent;
  const picture = tagged(w.at("device"), "img")[0];
  picture.send("click");
  assert.equal(picture.send("keydown", { key: "Enter" }).defaultPrevented, false);
  assert.equal(w.at("device").textContent, before);
  assert.equal(tagged(w.at("device"), "img")[0], picture);
});

test("AC-CN1.36 (ADR 0032): opening another run starts from nothing picked", async () => {
  const w = served({ search: "?run=app-pass", runs: ["app-pass"] });
  w.at("rows").viewHeight = VIEW_PX;
  await w.boot();
  await settle();
  assert.equal(w.at("timelineHead").textContent.endsWith("Following"), true);
  // The run ended: the timeline's last row is the final block, and no line says the model is working.
  assert.ok(w.at("rows").textContent.endsWith("PASSRun finished: PASS.Next: nothing. The verdict is in the report."));
  assert.ok(!w.at("rows").textContent.includes("The model is working"));
});

/** Live's two answers on the stand-in server, and what a test does to the tab. */
function withDevice(w, answer) {
  w.replies["/api/runs/app-author-running/device"] = () => (answer === null ? w.down() : w.up(answer));
}
const modeButton = (w, key) => elements(w.at("device")).find((node) => node.getAttribute("data-do") === "mode" && node.getAttribute("data-key") === key);
const livePictures = (w) => tagged(w.at("device"), "img");
const deviceAsks = (w) => w.asked.filter((request) => request.url === "/api/runs/app-author-running/device").length;
function tab(w, hidden) {
  w.document.hidden = hidden;
  w.document.listeners.filter((one) => one.kind === "visibilitychange").forEach((one) => one.run({ type: "visibilitychange" }));
}

test("AC-CN1.35 (ADR 0032): Live shows the live picture; hiding the tab and leaving Live take it off the page, its address let go, and stop the asking", async () => {
  const w = await opened("app-author-running");
  withDevice(w, { mode: "stream", reason: null });
  modeButton(w, "live").send("click");
  await settle();
  assert.deepEqual(livePictures(w).map((node) => node.getAttribute("src")), ["/api/runs/app-author-running/live"]);
  const shown = livePictures(w)[0];
  // While Live is on and seen, the device view is asked again every few seconds; a picture that is still right stays the same element.
  await w.pass(RUN_LIST_POLL_S * SECOND);
  assert.equal(deviceAsks(w), 2);
  assert.equal(livePictures(w)[0], shown, "the stream is not opened again");
  // AC-CN1.33: a click on the picture does nothing, and asks for nothing.
  const asked = w.asked.length;
  shown.send("click");
  shown.send("keydown", { key: "Enter" });
  assert.equal(w.asked.length, asked);
  assert.equal(livePictures(w)[0], shown);
  // The tab is hidden: the picture goes, its address let go, and nothing is asked while it is hidden.
  tab(w, true);
  assert.deepEqual(livePictures(w), []);
  assert.equal(shown.getAttribute("src"), null);
  await w.pass(3 * RUN_LIST_POLL_S * SECOND);
  assert.equal(deviceAsks(w), 2);
  // Seen again: asked at once, and the picture is back.
  tab(w, false);
  await settle();
  assert.equal(deviceAsks(w), 3);
  const back = livePictures(w)[0];
  assert.equal(back.getAttribute("src"), "/api/runs/app-author-running/live");
  // The person leaves Live: the picture goes, and the asking stops.
  modeButton(w, "saved").send("click");
  assert.deepEqual(livePictures(w).map((node) => node.getAttribute("src")), ["/api/runs/app-author-running/screen/observe-0003.png"]);
  assert.equal(back.getAttribute("src"), null);
  await w.pass(3 * RUN_LIST_POLL_S * SECOND);
  assert.equal(deviceAsks(w), 3);
  assert.ok(w.asked.every((request) => (request.options?.method ?? "GET") === "GET"), "AC-CN1.33, AC-CN1.41: the page sends nothing to the device, and no command");
});

test("AC-CN1.28 (ADR 0032): Live says No live screen with the device view's reason, follows its answer, and a picture that breaks says it stopped", async () => {
  const w = await opened("app-author-running");
  const why = () => classed(w.at("device"), "empty-why").map((node) => node.textContent);
  withDevice(w, { mode: "none", reason: "Nothing is sending the device's screen on this Mac." });
  modeButton(w, "live").send("click");
  await settle();
  assert.deepEqual(why(), ["Nothing is sending the device's screen on this Mac."]);
  assert.deepEqual(livePictures(w), []);
  // The stream starts: at the next look, the picture is there.
  withDevice(w, { mode: "stream", reason: null });
  await w.pass(RUN_LIST_POLL_S * SECOND);
  const shown = livePictures(w)[0];
  assert.equal(shown.getAttribute("src"), "/api/runs/app-author-running/live");
  // The picture breaks (the stream ended, or two pages already watch): the panel says so, and doesn't open it again by itself.
  shown.send("error");
  assert.deepEqual(why(), ["The live screen stopped."]);
  assert.equal(shown.getAttribute("src"), null);
  await w.pass(RUN_LIST_POLL_S * SECOND);
  assert.deepEqual([why(), livePictures(w)], [["The live screen stopped."], []]);
  // Until the device view says something else, or the person turns Live on again.
  withDevice(w, { mode: "none", reason: "Nothing is sending the device's screen on this Mac." });
  await w.pass(RUN_LIST_POLL_S * SECOND);
  assert.deepEqual(why(), ["Nothing is sending the device's screen on this Mac."]);
  withDevice(w, null);
  await w.pass(RUN_LIST_POLL_S * SECOND);
  assert.deepEqual(why(), ["The console didn't say whether the device's screen can be shown."]);
  // A saved picture that breaks is still a saved screen that can't be read, as before.
  assert.equal(w.at("connection").textContent, "Live");
});

test("AC-CN0.14 (ADR 0032): turning Live on reads the ports again, and the page shows the line the server now gives, or takes it away", async () => {
  const w = await opened("app-author-running");
  withDevice(w, { mode: "none", reason: "Nothing is sending the device's screen on this Mac." });
  assert.equal(w.at("ports").textContent, "");
  w.replies["/api/health"] = () => w.up({ start: START, ports: { state: "open", line: PORTS_LINE } });
  modeButton(w, "live").send("click");
  await settle();
  assert.ok(w.asked.some((request) => request.url === "/api/health?ports=read"));
  assert.equal(w.at("ports").textContent, PORTS_LINE);
  assert.equal(w.at("ports").getAttribute("hidden"), null);
  modeButton(w, "saved").send("click");
  w.replies["/api/health"] = () => w.up({ start: START, ports: { state: "closed", line: null } });
  modeButton(w, "live").send("click");
  await settle();
  assert.equal(w.at("ports").textContent, "");
  assert.equal(w.at("ports").getAttribute("hidden"), "");
  assert.equal(w.asked.filter((request) => request.url === "/api/health?ports=read").length, 2);
});

test("AC-CN1.39 (ADR 0032): a wait that opens on the stream turns the chip, the Running now line and the Needs you panel together, and an answer turns them back", async () => {
  const w = await opened("app-author-running");
  const panel = () => w.at("needsBody").textContent;
  assert.equal(panel(), "Nothing needs you right now.This panel turns amber when a run needs you.");
  // The server's next read gives the two rows together: the wait, and the Author stage that waits on it.
  const wait = { ...rowsOf("app-ask-open").find((row) => row.kind === "wait"), order: [Date.parse("2026-12-20T09:01:17Z") / 1000, 1, 1] };
  const running = rowsOf("app-author-running").find((row) => row.key === "stage:author");
  w.lands(wait, 13);
  w.lands(rowsOf("app-ask-open").find((row) => row.key === "stage:author"), 14);
  assert.ok(panel().startsWith('Needs you nowAuthor · QuestionThe agent asks about "New note" and "Welcome".waiting'), panel());
  assert.deepEqual(tagged(w.at("needsBody"), "a").map((node) => [node.getAttribute("href"), node.getAttribute("target"), node.textContent]), [["http://127.0.0.1:49301/", "_blank", "Open the form"]]);
  assert.ok(w.at("now").textContent.startsWith("NEEDS YOU"));
  assert.equal(classed(w.at("stages"), "is-needs").length, 1);
  // The form's listener goes: the server's next row says so, and the link goes.
  w.lands({ ...wait, served: false }, 15);
  assert.deepEqual(tagged(w.at("needsBody"), "a"), []);
  assert.ok(panel().endsWith("The form isn't being served, so there is no link to it."));
  // Answered.
  w.lands({ ...wait, state: "answered", address: null, served: false, answered_at: "2026-12-20T09:01:30Z" }, 16);
  w.lands(running, 17);
  assert.equal(panel(), "Nothing needs you right now.This panel turns amber when a run needs you.");
  assert.equal(classed(w.at("stages"), "is-needs").length, 0);
  assert.ok(w.asked.every((request) => (request.options?.method ?? "GET") === "GET"), "AC-CN1.41: the page sends no command");
});

/** A listing in the shape GET /api/runs gives, for runs whose golden rows the stand-in server holds. */
function listed(w, lines) {
  const base = { app: "Notes.app", platform: "ios", device: "iPhone 16", version: "18.0", started_at: "2026-12-20T09:00:00Z", stage: "author", waits: [], waiting_since: null, ending: null, sentence: null, unreadable: false };
  const runs = lines.map(([run_id, group]) => ({ ...base, run_id, group, state: group === "needs_you" ? "needs_you" : group === "ended" ? "pass" : "running", needs_you: group === "needs_you" }));
  w.replies["/api/runs"] = () => w.up({ runs, open: runs[0].run_id, total: runs.length });
}

test("AC-CN1.43 (ADR 0032): the run list opens from the run's name, its box filters, Up, Down and Return open a run, and Escape closes it; the count is beside the name", async () => {
  const w = served({ open: "app-ask-open", runs: ["app-ask-open", "app-review-open", "app-pass"] });
  listed(w, [["app-ask-open", "needs_you"], ["app-review-open", "needs_you"], ["app-pass", "ended"]]);
  await w.boot();
  await settle();
  const button = () => tagged(w.at("run"), "button")[0];
  const runButtons = () => elements(w.at("runList")).filter((node) => node.getAttribute("data-do") === "open");
  // AC-CN1.47: two runs wait; one is open, so the count beside its name is one.
  assert.equal(classed(w.at("run"), "run-count")[0].textContent, "1 other needs you");
  assert.equal(w.at("runList").getAttribute("hidden"), "");
  // The name opens the list, as a dialog, with the focus in its box.
  button().send("click");
  assert.equal(w.at("runList").getAttribute("hidden"), null);
  assert.equal(button().getAttribute("aria-expanded"), "true");
  assert.deepEqual(runButtons().map((node) => node.getAttribute("data-key")), ["app-ask-open", "app-review-open", "app-pass"]);
  const box = tagged(w.at("runList"), "input")[0];
  assert.equal(w.document.activeElement, box);
  // AC-CN5.22: in the box, the list's keys are the box's own.
  assert.equal(box.send("keydown", { key: "ArrowDown" }).defaultPrevented, false);
  // What a person writes filters the list as they write; the box is the same box.
  box.value = "review";
  box.send("input");
  assert.deepEqual(runButtons().map((node) => node.getAttribute("data-key")), ["app-review-open"]);
  assert.equal(tagged(w.at("runList"), "input")[0], box);
  box.value = "";
  box.send("input");
  // Up and Down move between runs; Return opens the run with the focus, and the list closes.
  const [first, second] = runButtons();
  first.focus();
  assert.equal(first.send("keydown", { key: "ArrowDown" }).defaultPrevented, true);
  assert.equal(w.document.activeElement, second);
  assert.equal(second.send("keydown", { key: "ArrowUp" }).defaultPrevented, true);
  assert.equal(w.document.activeElement, first);
  first.send("keydown", { key: "ArrowDown" });
  assert.equal(second.send("keydown", { key: "Enter" }).defaultPrevented, true);
  await settle();
  assert.equal(w.at("runList").getAttribute("hidden"), "");
  assert.ok(w.asked.some((request) => request.url === "/api/runs/app-review-open/rows"));
  assert.equal(w.document.activeElement, button(), "the focus goes back to the run's name");
  assert.ok(button().textContent.startsWith("app-review-open"));
  // The count follows the open run: the other run that waits is now app-ask-open.
  assert.equal(classed(w.at("run"), "run-count")[0].textContent, "1 other needs you");
  // Escape closes the list, from a run or from its control, and the focus goes back to the name.
  button().send("click");
  const show = elements(w.at("runList")).find((node) => node.getAttribute("data-do") === "show" && node.getAttribute("data-key") === "ended");
  show.send("click");
  assert.deepEqual(runButtons().map((node) => node.getAttribute("data-key")), ["app-pass"]);
  assert.equal(runButtons()[0].getAttribute("aria-current"), null);
  show.focus();
  assert.equal(show.send("keydown", { key: "Escape" }).defaultPrevented, true);
  assert.equal(w.at("runList").getAttribute("hidden"), "");
  assert.equal(w.document.activeElement, button());
  // Its Close button closes it too, for a narrow window where the list is the whole page and there is no Escape key.
  button().send("click");
  const close = elements(w.at("runList")).find((node) => node.getAttribute("data-do") === "close");
  assert.deepEqual([close.tagName, close.textContent], ["button", "Close"]);
  close.send("click");
  assert.equal(w.at("runList").getAttribute("hidden"), "");
  assert.equal(w.document.activeElement, button());
  // The run that is open already: picking it only closes the list, and opens nothing again.
  const streams = w.streams.length;
  button().send("click");
  elements(w.at("runList")).find((node) => node.getAttribute("data-do") === "show" && node.getAttribute("data-key") === "all").send("click");
  runButtons().find((node) => node.getAttribute("data-key") === "app-review-open").send("click");
  assert.equal(w.streams.length, streams);
  assert.equal(w.at("runList").getAttribute("hidden"), "");
  assert.ok(w.asked.every((request) => (request.options?.method ?? "GET") === "GET"), "AC-CN1.41: the page sends no command");
});

test("AC-CN1.43, AC-CN1.11, AC-CN0.8 (ADR 0032; CNR1): a run opened from the list closes the stream of the run open before, and that stream's events change nothing", async () => {
  const w = served({ open: "app-ask-open", runs: ["app-ask-open", "app-pass"] });
  listed(w, [["app-ask-open", "needs_you"], ["app-pass", "ended"]]);
  await w.boot();
  await settle();
  const [first] = w.streams;
  first.opens();
  assert.equal(first.url, `/api/runs/app-ask-open/stream?after=${START}.10`);
  tagged(w.at("run"), "button")[0].send("click");
  elements(w.at("runList")).find((node) => node.getAttribute("data-do") === "open" && node.getAttribute("data-key") === "app-pass").send("click");
  await settle();
  const passed = ["1IntakeDoneapproved by a person", "2ResolveSkippedno walkthrough was asked for", "3AuthorDone6 model turns, 2 device steps, 0 questions", "4ReplayDone6 of 6 steps passed", "5ReportDonePASS"];
  // The first run's stream is closed, so its place on the server is given back; the one open stream is the new run's.
  assert.equal(first.closed, true, "the stream of the run open before is closed");
  assert.deepEqual(w.open().map((stream) => stream.url.split("?")[0]), ["/api/runs/app-pass/stream"]);
  w.streams.at(-1).opens();
  const before = chipWords(w);
  assert.deepEqual(before, passed);
  // What the first stream still says reaches nothing: no reset, no row, no drop.
  first.sends("reset", {});
  first.sends("row", { ...rowsOf("app-ask-open").find((row) => row.key === "stage:replay"), state: "running", at: "2026-12-20T09:03:00Z" }, `${START}.11`);
  first.drops();
  await w.pass(NO_SIGNAL_AFTER_S * SECOND);
  assert.deepEqual(chipWords(w), before);
  assert.ok(w.at("now").textContent.startsWith("FINISHEDRun finished: PASS."));
  assert.equal(w.at("connection").textContent, "Live");
  assert.equal(w.open().length, 1, "one stream is open");
  // Switching back and forth keeps one stream open, however many times (the server's eight places, AC-CN0.8).
  for (const run of ["app-ask-open", "app-pass", "app-ask-open", "app-pass", "app-ask-open", "app-pass", "app-ask-open", "app-pass"]) {
    tagged(w.at("run"), "button")[0].send("click");
    elements(w.at("runList")).find((node) => node.getAttribute("data-do") === "open" && node.getAttribute("data-key") === run).send("click");
    await settle();
  }
  assert.equal(w.streams.length, 10);
  assert.deepEqual(w.open().map((stream) => stream.url.split("?")[0]), ["/api/runs/app-pass/stream"]);
});

/** The run list's foot: the two attention switches, found by their intent. The list is opened first if it is closed. */
function switchOf(w, does) {
  if (w.at("runList").getAttribute("hidden") !== null) tagged(w.at("run"), "button")[0].send("click");
  return elements(w.at("runList")).find((node) => node.getAttribute("data-do") === does);
}

/** A listing with one run waiting on one wait. */
const waitingIn = (run, key, kind) => ({ runs: [{ run_id: run, needs_you: true, group: "needs_you", state: "needs_you", waits: [{ key, kind, since: null }] }], open: run, total: 1 });

test("AC-CN1.53 (ADR 0032): a wait is signalled once, by the title, a tone and a notification; a reload doesn't signal it again", async () => {
  const kept = store();
  const audio = sounds();
  const told = notices("default");
  const browser = { storage: kept, Notification: told.Notification, AudioContext: audio.AudioContext };
  const w = served({ open: "app-pass", runs: ["app-pass"] });
  listed(w, [["app-pass", "ended"]]);
  await w.boot(browser);
  await settle();
  assert.equal(w.document.title, "LDATm console");
  // AC-CN1.52: nothing is asked on load; the switches say they are off.
  assert.deepEqual(told.asked, []);
  assert.equal(audio.made.length, 0);
  assert.equal(switchOf(w, "sound").getAttribute("aria-checked"), "false");
  // A click turns the sound on, and makes the sound interface; a click on the other asks for notifications, once.
  switchOf(w, "sound").send("click");
  assert.equal(switchOf(w, "sound").getAttribute("aria-checked"), "true");
  assert.equal(audio.made.length, 1);
  switchOf(w, "notify").send("click");
  await settle();
  assert.deepEqual(told.asked, [true]);
  assert.equal(switchOf(w, "notify").getAttribute("aria-checked"), "true");
  // A wait opens in another run: the title, one tone, one notification with the run and the kind of wait only.
  w.replies["/api/runs"] = () => w.up(waitingIn("run-b", "wait:ask:ask-0001:1", "ask"));
  await w.pass(RUN_LIST_POLL_S * SECOND);
  assert.equal(w.document.title, "● Needs you · LDATm console");
  assert.equal(audio.tones(), 1);
  assert.deepEqual(told.shown, [{ title: "A run needs you", body: "run-b: Question", tag: "run-b wait:ask:ask-0001:1" }]);
  // Asked again, the same wait signals nothing more.
  await w.pass(RUN_LIST_POLL_S * SECOND);
  assert.deepEqual([audio.tones(), told.shown.length], [1, 1]);
  // The page is loaded again over the same store: the title says so, and nothing sounds or shows again.
  const again = served({ open: "app-pass", runs: ["app-pass"] });
  again.replies["/api/runs"] = w.replies["/api/runs"];
  await again.boot(browser);
  await settle();
  assert.equal(again.document.title, "● Needs you · LDATm console");
  assert.deepEqual([audio.tones(), told.shown.length, told.asked.length], [1, 1, 1]);
  assert.equal(switchOf(again, "sound").getAttribute("aria-checked"), "true", "the settings outlast a reload");
});

test("AC-CN1.48 (ADR 0032): with no notification interface, or one the browser refused, the control says so and the other signals still work", async () => {
  for (const [Notification, said] of [[undefined, "This browser can't show notifications."], [notices("denied").Notification, "The browser blocks notifications for this page."]]) {
    const audio = sounds();
    const w = served({ open: "app-pass", runs: ["app-pass"] });
    listed(w, [["app-pass", "ended"]]);
    await w.boot({ storage: store(), Notification, AudioContext: audio.AudioContext });
    await settle();
    assert.equal(switchOf(w, "notify").getAttribute("disabled"), "");
    assert.ok(w.at("runList").textContent.includes(said));
    switchOf(w, "notify").send("click");
    switchOf(w, "sound").send("click");
    w.replies["/api/runs"] = () => w.up(waitingIn("run-b", "wait:review:review:1", "review"));
    await w.pass(RUN_LIST_POLL_S * SECOND);
    assert.equal(w.document.title, "● Needs you · LDATm console");
    assert.equal(audio.tones(), 1);
  }
});

test("AC-CN5.23, AC-CN5.19 (ADR 0032): an open wait is announced once, assertively; the focus moves to the form's title only from nothing", async () => {
  const w = served({ open: "app-ask-open", runs: ["app-ask-open"] });
  await w.boot();
  await settle();
  // Gathered for a moment, then said; the focus was on nothing, so it moved to the form's title.
  assert.equal(w.at("sayNow").textContent, "");
  assert.equal(w.document.activeElement, w.at("needsTitle"));
  await w.pass(ANNOUNCE_EVERY_S * SECOND);
  assert.match(w.at("sayNow").textContent, /^Needs you: Author is paused\./);
  assert.equal(w.at("sayPolite").textContent, "");
  // The stream starts again with the same rows: nothing is said again, and the focus stays in the list's text box.
  w.at("sayNow").textContent = "";
  tagged(w.at("run"), "button")[0].send("click");
  const box = tagged(w.at("runList"), "input")[0];
  assert.equal(w.document.activeElement, box);
  const stream = w.streams[0];
  stream.sends("reset", {});
  rowsOf("app-ask-open").forEach((row, at) => stream.sends("row", row, `${START}.${at + 1}`));
  await w.pass(4 * ANNOUNCE_EVERY_S * SECOND);
  assert.equal(w.at("sayNow").textContent, "");
  assert.equal(w.document.activeElement, box, "the focus stays in the text box");
});

test("AC-CN5.23 (ADR 0032): No signal is said once, Live again only after it, politely", async () => {
  const w = served({ open: "app-pass", runs: ["app-pass"] });
  await w.boot();
  await settle();
  w.streams[0].opens();
  w.answer = w.down;
  w.streams[0].drops();
  await w.pass((NO_SIGNAL_AFTER_S + ANNOUNCE_EVERY_S) * SECOND);
  assert.equal(w.at("sayPolite").textContent, "No signal. Trying to reconnect.");
  assert.equal(w.at("sayNow").textContent, "");
});

test("the plan's §5: with ?selfcheck=1 the page writes what it measured of itself, as text, once it has drawn; without, nothing", async () => {
  for (const [search, wanted] of [["?selfcheck=1", '{"width":1440,"note":"<b>text</b>"}'], ["", ""]]) {
    const w = served({ open: "app-pass", runs: ["app-pass"], search });
    let measured = 0;
    await w.boot({ measure: () => { measured += 1; return { width: 1440, note: "<b>text</b>" }; } });
    await settle();
    await w.pass(RUN_LIST_POLL_S * SECOND);
    assert.equal(w.at("selfcheck").textContent, wanted, search);
    assert.equal(measured, wanted === "" ? 0 : 1);
    assert.deepEqual(elements(w.at("selfcheck")), [], "the block is text, not markup");
  }
});
