// The run list's view, read by Node with no build step: node --test tests/view-runs.test.mjs
// A view is a pure function from the page's state to trees of plain objects. The listing is written here by hand,
// in the shape `GET /api/runs` gives (run_list.py).
import assert from "node:assert/strict";
import test from "node:test";

import { all, classed, has, icons, one, words } from "./read_tree.mjs";
import * as state from "../static/state.mjs";
import * as runs from "../static/view-runs.mjs";

const NOW = Date.parse("2026-12-20T10:00:00Z");
const line = (run_id, fields) => ({
  run_id, app: "Notes.app", platform: "ios", device: "iPhone 16", version: "18.0", started_at: "2026-12-20T09:00:00Z", stage: "author", state: "running",
  group: "going", needs_you: false, waits: [], waiting_since: null, ending: null, sentence: null, unreadable: false, ...fields,
});
// As the server orders them: those that need a person first, then going, then ended, the unreadable last.
const LISTING = {
  open: "wait-a",
  total: 6,
  runs: [
    line("wait-a", { state: "needs_you", group: "needs_you", needs_you: true, waiting_since: "2026-12-20T09:58:00Z", waits: [{ key: "wait:ask:ask-0001:1", kind: "ask", since: "2026-12-20T09:58:00Z" }] }),
    line("wait-b", { app: "Mail.app", stage: "intake", state: "needs_you", group: "needs_you", needs_you: true, waiting_since: null, waits: [{ key: "wait:approval:glance:1", kind: "approval", since: null }] }),
    line("going-c", { device: "Pixel 9", platform: "android", version: "15" }),
    line("ended-d", { state: "pass", group: "ended", ending: "pass", sentence: "The run passed." }),
    line("ended-e", { stage: "replay", state: "failed", group: "ended", ending: "failed", started_at: null }),
    { run_id: "broken-f", app: null, platform: null, device: null, version: null, started_at: null, stage: null, state: "unreadable", group: "unreadable", needs_you: false, waits: [], waiting_since: null, ending: null, sentence: null, unreadable: true },
  ],
};
const viewOf = (id) => state.view(state.initial(id));
const OPEN = { ...runs.closed(), open: true };
const ids = (trees) => classed(trees, "run-open").map((node) => node.attrs["data-key"]);

test("AC-CN1.47 (ADR 0032): with two waiting runs, the count beside the open run's name is one: the other run that needs a person", () => {
  assert.equal(runs.othersWaiting(LISTING, "wait-a"), 1);
  const bar = runs.runButton(viewOf("wait-a"), LISTING, runs.closed());
  assert.equal(words(one(bar, "run-count")), "1 other needs you");
  assert.deepEqual(icons(one(bar, "run-count")), ["hand"]);
  // With a run open that needs nobody, both are counted; with none waiting but the open one, there is no count.
  assert.equal(words(one(runs.runButton(viewOf("going-c"), LISTING, runs.closed()), "run-count")), "2 others need you");
  assert.equal(one(runs.runButton(viewOf("wait-a"), { ...LISTING, runs: LISTING.runs.filter((run) => run.run_id !== "wait-b") }, runs.closed()), "run-count"), null);
  assert.equal(one(runs.runButton(viewOf("wait-a"), null, runs.closed()), "run-count"), null);
});

test("AC-CN1.43 (ADR 0032): the run list opens from the run's name in the top bar, a button that says whether the list is open", () => {
  const [button] = runs.runButton(viewOf("wait-a"), LISTING, runs.closed());
  assert.deepEqual([button.tag, button.attrs["data-do"], button.attrs["aria-expanded"], button.attrs["aria-haspopup"]], ["button", "runs", "false", "dialog"]);
  assert.equal(words(button), "wait-a");
  assert.equal(runs.runButton(viewOf("wait-a"), LISTING, OPEN)[0].attrs["aria-expanded"], "true");
  assert.equal(runs.runList(viewOf("wait-a"), LISTING, runs.closed(), NOW), null, "a closed list draws nothing");
  const list = runs.runList(viewOf("wait-a"), LISTING, OPEN, NOW);
  assert.deepEqual([list.attrs.role, list.attrs["aria-label"]], ["dialog", "Runs"]);
});

test("AC-CN1.45 (ADR 0032): the runs that need a person come first, then those going, then the ended, each group under its name with its count", () => {
  const list = runs.runList(viewOf("wait-a"), LISTING, OPEN, NOW);
  assert.deepEqual(ids(list), ["wait-a", "wait-b", "going-c", "ended-d", "ended-e", "broken-f"]);
  assert.deepEqual(classed(list, "run-group-title").map(words), ["Needs you 2", "Going 1", "Ended 2", "Can't be read 1"]);
  // The control for All, Needs you, Going and Ended, with counts; one pressed.
  const show = classed(list, "seg")[0];
  assert.equal(show.attrs["aria-label"], "Show");
  assert.deepEqual(show.children.map((node) => [words(node), node.attrs["data-do"], node.attrs["data-key"], node.attrs["aria-pressed"]]), [
    ["All 6", "show", "all", "true"], ["Needs you 2", "show", "needs_you", "false"], ["Going 1", "show", "going", "false"], ["Ended 2", "show", "ended", "false"],
  ]);
  assert.deepEqual(ids(runs.runList(viewOf("wait-a"), LISTING, { ...OPEN, show: "ended" }, NOW)), ["ended-d", "ended-e"]);
  assert.deepEqual(ids(runs.runList(viewOf("wait-a"), LISTING, { ...OPEN, show: "needs_you" }, NOW)), ["wait-a", "wait-b"]);
});

test("AC-CN1.44 (ADR 0032): a row shows its state's icon, the id, the app, the platform and device in the run's words, the stage and state, when it started, and the waiting time", () => {
  const list = runs.runList(viewOf("wait-a"), LISTING, OPEN, NOW);
  const row = (id) => classed(list, "run-open").find((node) => node.attrs["data-key"] === id);
  assert.equal(words(row("wait-a")), "wait-aNotes.appios · iPhone 16 · 18.0Author · Needs youstarted 2026-12-20 09:00 UTCwaiting 2:00Open now");
  assert.deepEqual(icons(row("wait-a")), ["person"]);
  assert.equal(row("wait-a").attrs["aria-current"], "true");
  assert.equal(words(row("wait-b")), "wait-bMail.appios · iPhone 16 · 18.0Intake · Needs youstarted 2026-12-20 09:00 UTC");
  assert.equal(row("wait-b").attrs["aria-current"] ?? null, null);
  assert.equal(words(row("going-c")), "going-cNotes.appandroid · Pixel 9 · 15Author · Runningstarted 2026-12-20 09:00 UTC");
  assert.deepEqual([icons(row("ended-d")), words(one(row("ended-d"), "run-state"))], [["check-circle"], "Author · Passed"]);
  assert.equal(words(row("ended-e")), "ended-eNotes.appios · iPhone 16 · 18.0Replay · Failed here");
  // AC-CN1.42: a folder that can't be read: its id and "can't be read", and the list goes on.
  assert.equal(words(row("broken-f")), "broken-fcan't be read");
  assert.deepEqual(icons(row("broken-f")), ["alert"]);
  // Every row is a button that opens its run.
  for (const node of classed(list, "run-open")) assert.deepEqual([node.tag, node.attrs.type, node.attrs["data-do"]], ["button", "button", "open"]);
});

test("AC-CN1.45 (ADR 0032): a box filters what is listed by id, app or device, and the counts follow it", () => {
  const filtered = (filter) => ids(runs.runList(viewOf("wait-a"), LISTING, { ...OPEN, filter }, NOW));
  assert.deepEqual(filtered("mail"), ["wait-b"]);
  assert.deepEqual(filtered(" PIXEL "), ["going-c"]);
  assert.deepEqual(filtered("ended-"), ["ended-d", "ended-e"]);
  assert.deepEqual(filtered("iphone"), ["wait-a", "wait-b", "ended-d", "ended-e"]);
  assert.deepEqual(filtered(""), ["wait-a", "wait-b", "going-c", "ended-d", "ended-e", "broken-f"]);
  const none = runs.runList(viewOf("wait-a"), LISTING, { ...OPEN, filter: "nothing like it" }, NOW);
  assert.deepEqual(ids(none), []);
  assert.equal(words(one(none, "run-none")), "No run matches the filter.");
  assert.deepEqual(classed(none, "seg-button").map(words), ["All 0", "Needs you 0", "Going 0", "Ended 0"]);
  // The box: a search box with a name, holding what the person wrote.
  const box = all(runs.runList(viewOf("wait-a"), LISTING, { ...OPEN, filter: "mail" }, NOW)).find((node) => node.tag === "input");
  assert.deepEqual([box.attrs.type, box.attrs.value, box.attrs["aria-label"], box.attrs.placeholder], ["search", "mail", "Find a run by id, app or device", "Find a run by id, app or device"]);
  assert.equal(words(one(runs.runList(viewOf(null), { open: null, total: 0, runs: [] }, OPEN, NOW), "run-none")), "No runs yet.");
});

test("AC-CN1.45 (ADR 0032): what a person sets on the list: opening it, the filter and the group shown; closing it keeps the filter", () => {
  const start = runs.closed();
  assert.deepEqual(start, { open: false, filter: "", show: "all" });
  const opened = runs.toggle(start);
  assert.equal(opened.open, true);
  const set = runs.showing(runs.filtered(opened, "mail"), "needs_you");
  assert.deepEqual(set, { open: true, filter: "mail", show: "needs_you" });
  assert.deepEqual(runs.showing(set, "nothing"), set, "a group the list doesn't have changes nothing");
  assert.deepEqual(runs.close(set), { ...set, open: false });
});

test("AC-CN5.16 (ADR 0032): no state of a run is shown by colour alone: each row and each group has an icon and a word", () => {
  const list = runs.runList(viewOf("wait-a"), LISTING, OPEN, NOW);
  for (const node of [...classed(list, "run-open"), ...classed(list, "run-group-title")]) {
    assert.equal(icons(node).length > 0, true, words(node));
    assert.ok(has(node, "run-open") ? words(one(node, "run-state")) !== "" : words(node) !== "");
  }
});

test("AC-CN5.9 (ADR 0032; CNR2): an ended run's row shows its sentence unchanged, as the server's list gives it; a run going, waiting or unreadable shows none", () => {
  const list = runs.runList(viewOf("wait-a"), LISTING, OPEN, NOW);
  const row = (id) => classed(list, "run-open").find((node) => node.attrs["data-key"] === id);
  assert.deepEqual(classed(list, "run-sentence").map(words), ["The run passed."]);
  assert.equal(words(one(row("ended-d"), "run-sentence")), "The run passed.");
  for (const id of ["wait-a", "wait-b", "going-c", "ended-e", "broken-f"]) assert.equal(one(row(id), "run-sentence"), null, id);
  // The sentence is the line's own, word for word: markup stays text, and nothing is added or cut.
  const odd = "Stopped in Author: <b>the device</b> stopped answering. Not the test's fault. Don't start more runs until it's fixed.";
  const listing = { ...LISTING, runs: LISTING.runs.map((line) => (line.run_id === "ended-d" ? { ...line, state: "infra", ending: "infra", sentence: odd } : line)) };
  const node = one(runs.runList(viewOf("wait-a"), listing, OPEN, NOW), "run-sentence");
  assert.deepEqual([node.tag, node.children], ["span", [odd]]);
});
