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
  assert.equal(classed(w.at("device"), "empty-title")[0].textContent, "No live screen");
  assert.deepEqual(picture(), []);
  assert.equal(w.at("timelineHead").textContent, "13 rowsFollowing");
  mode("saved").send("click");
  assert.equal(badge(), "Step 5", "back on the newest step, not on the step picked before");
  assert.ok(w.asked.every((request) => (request.options?.method ?? "GET") === "GET"), "AC-CN1.41: the page sent no command");
  assert.deepEqual(w.asked.map((request) => request.url.split("?")[0]), ["/api/health", "/api/runs", "/api/runs/app-author-running/rows"], "and asked for nothing more");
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
