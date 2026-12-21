// The device panel's view, read by Node with no build step: node --test tests/view-device.test.mjs
// A view is a pure function from the page's state to trees of plain objects; the rows are the golden rows.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";

import { all, classed, has, icons, one, words } from "./read_tree.mjs";
import * as pick from "../static/pick.mjs";
import * as state from "../static/state.mjs";
import { device, label, screenOf, shownRow } from "../static/view-device.mjs";
import { header, jump, timeline } from "../static/view-timeline.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const FOLDERS = readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length)).sort();
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const viewOf = (rows, id) => state.view(state.fold(state.initial(id), rows.map((row, at) => ({ id: `s.${at + 1}`, event: "row", data: row }))));
const viewOfRun = (name) => viewOf(rowsOf(name), name);
const NOBODY = pick.start();
const changed = (name, key, fields) => viewOf(rowsOf(name).map((row) => (row.key === key ? { ...row, ...fields } : row)), name);
const pictures = (trees) => [trees].flat(Infinity).flatMap(all).filter((node) => node.tag === "img");
const emptyBox = (trees) => one(trees, "empty");
/** The console's own screen route, with a run's id and a picture's name as the server takes them. */
const OWN_SCREEN = /^\/api\/runs\/[A-Za-z0-9._-]+\/screen\/[A-Za-z0-9][A-Za-z0-9_.-]*\.png$/;
const BOX = { left: 12.5, top: 80, width: 25, height: 6.25 };

test("AC-CN1.29 (ADR 0032): What the agent saw shows the saved screen of the newest step while none is picked", () => {
  const view = viewOfRun("app-author-running");
  assert.equal(shownRow(view, NOBODY).key, "step:4");
  const made = device(view, NOBODY);
  assert.deepEqual(pictures(made).map((node) => node.attrs.src), ["/api/runs/app-author-running/screen/observe-0003.png"]);
  assert.equal(words(one(made, "badge")), "Step 4");
  assert.deepEqual(icons(one(made, "badge")), ["camera"]);
  assert.ok(has(one(made, "frame"), "is-saved"));
  // The newest step is the newest device step: one more step, and the panel shows that one.
  const rows = rowsOf("app-author-running");
  const next = { ...rows.find((row) => row.key === "step:3"), key: "step:5", order: [rows.at(-1).order[0] + 5, 3, 5], n: 5, before: "sources/observe-0005.png" };
  assert.deepEqual(pictures(device(viewOf([...rows, next], "app-author-running"), NOBODY)).map((node) => node.attrs.src), ["/api/runs/app-author-running/screen/observe-0005.png"]);
  // A run with no device step yet has nothing to show, and says so.
  const none = device(viewOfRun("intake-waiting"), NOBODY);
  assert.equal(words(emptyBox(none)), "Nothing seen yet");
  assert.deepEqual(pictures(none), []);
  assert.equal(one(none, "caption"), null);
});

test("AC-CN1.27 (ADR 0032): a step whose saved screen is missing shows the empty box, and no picture from another step", () => {
  // The folder `damaged`: step 1's screen is named and is not in the folder.
  const view = viewOfRun("damaged");
  assert.deepEqual(view.rows.find((row) => row.key === "step:1").missing, ["before"]);
  const made = device(view, NOBODY);
  assert.equal(words(emptyBox(made)), "This step's screen can't be read");
  assert.deepEqual(pictures(made), [], "no picture at all");
  assert.equal(words(one(made, "badge")), "Step 1", "the panel still says which step it is of");
  // The newest step's screen is missing while the step before it has one: the last one is not shown in its place.
  const later = changed("app-author-running", "step:4", { missing: ["before"] });
  assert.deepEqual(pictures(device(later, NOBODY)), []);
  assert.equal(words(emptyBox(device(later, NOBODY))), "This step's screen can't be read");
  // The same when the browser couldn't load the picture: the page is told, and the box replaces it.
  const loaded = viewOfRun("app-author-running");
  const address = pictures(device(loaded, NOBODY))[0].attrs.src;
  const failed = pick.unread(NOBODY, address);
  assert.deepEqual(pictures(device(loaded, failed)), []);
  assert.equal(words(emptyBox(device(loaded, failed))), "This step's screen can't be read");
  // A step that names no screen at all.
  assert.equal(words(emptyBox(device(changed("app-author-running", "step:4", { before: null }), NOBODY))), "This step's screen can't be read");
});

test("AC-CN1.27 (ADR 0032): one step's picture is never another's element: a picture is keyed by its own address", () => {
  const view = viewOfRun("app-author-running");
  const [second, fourth] = [device(view, pick.pick(NOBODY, "step:2")), device(view, NOBODY)].map((made) => pictures(made)[0]);
  assert.notEqual(second.attrs.src, fourth.attrs.src);
  assert.deepEqual([second.key, fourth.key], [second.attrs.src, fourth.attrs.src]);
});

test("AC-CN1.31 (ADR 0032): an act offers Before and After and opens on Before with the target marked; an observe step has no After", () => {
  const view = changed("app-author-running", "step:2", { box: BOX });
  const act = device(view, pick.pick(NOBODY, "step:2"));
  const sides = classed(act, "seg").find((node) => node.attrs["aria-label"] === "Before or after");
  assert.deepEqual(sides.children.map((node) => [words(node), node.attrs["aria-pressed"], node.attrs["data-key"]]), [["Before", "true", "before"], ["After", "false", "after"]]);
  assert.deepEqual(pictures(act).map((node) => node.attrs.src), ["/api/runs/app-author-running/screen/observe-0001.png"]);
  assert.equal(classed(act, "marker").length, 1);
  // After: the screen that followed, and no marker on it, for the target was on the screen before.
  const after = device(view, pick.side(pick.pick(NOBODY, "step:2"), "step:2", "after"));
  assert.deepEqual(pictures(after).map((node) => node.attrs.src), ["/api/runs/app-author-running/screen/observe-0003.png"]);
  assert.deepEqual(classed(after, "marker"), []);
  assert.equal(classed(after, "seg").find((node) => node.attrs["aria-label"] === "Before or after").children[1].attrs["aria-pressed"], "true");
  // The next act a person picks opens on Before again: After was chosen for step 2, not for step 4.
  const other = device(view, pick.pick(pick.side(pick.pick(NOBODY, "step:2"), "step:2", "after"), "step:4"));
  assert.equal(classed(other, "seg").find((node) => node.attrs["aria-label"] === "Before or after").children[0].attrs["aria-pressed"], "true");
  // An act whose next screen hasn't been seen: After is offered, and its box says there is nothing yet.
  const unseen = device(view, pick.side(pick.pick(NOBODY, "step:4"), "step:4", "after"));
  assert.equal(words(emptyBox(unseen)), "Nothing seen yet");
  assert.deepEqual(pictures(unseen), []);
  // An observe step has one screen: no Before, no After.
  for (const key of ["step:1", "step:3"]) {
    const observe = device(view, pick.side(pick.pick(NOBODY, key), key, "after"));
    assert.equal(classed(observe, "seg").find((node) => node.attrs["aria-label"] === "Before or after"), undefined, key);
    assert.equal(pictures(observe).length, 1, key);
    assert.ok(!words(one(observe, "caption")).includes("After"), key);
  }
});

test("AC-CN1.30 (ADR 0032): a marker is placed by percentages of the picture, and is said as Marker 1 with the element's name", () => {
  const made = device(changed("app-author-running", "step:2", { box: BOX }), pick.pick(NOBODY, "step:2"));
  const marker = one(made, "marker");
  assert.deepEqual(marker.attrs.style, BOX);
  assert.deepEqual([marker.attrs.role, marker.attrs["aria-label"]], ["img", "Marker 1: New note"]);
  // The marker stands in the picture's own box, so its percentages are of the picture.
  const shot = one(made, "shot");
  assert.deepEqual(shot.children.map((node) => node.tag), ["img", "span"]);
  // No box in the row, as in every committed folder: no marker. A box that is no box: no marker, and nothing for the page to drop.
  assert.deepEqual(classed(device(viewOfRun("app-author-running"), pick.pick(NOBODY, "step:2")), "marker"), []);
  for (const box of [{ ...BOX, left: -1 }, { ...BOX, width: 101 }, { ...BOX, top: "80" }, { left: 1, top: 1 }, [1, 2, 3, 4], "0 0 10 10", { ...BOX, colour: "red" }]) {
    assert.deepEqual(classed(device(changed("app-author-running", "step:2", { box }), pick.pick(NOBODY, "step:2")), "marker"), [], JSON.stringify(box));
  }
  // The marker's name is the row's own words, as text.
  const named = device(changed("app-author-running", "step:2", { box: BOX, target: { id: "c2", text: '<img src=x onerror="1">' } }), pick.pick(NOBODY, "step:2"));
  assert.equal(one(named, "marker").attrs["aria-label"], 'Marker 1: <img src=x onerror="1">');
});

test("AC-CN1.32 (ADR 0032): the frame takes its shape from the picture: no tree gives the frame or the picture a size", () => {
  for (const name of FOLDERS) {
    const view = viewOfRun(name);
    for (const row of [null, ...view.rows.filter((one) => one.kind === "step" || one.kind === "replay")]) {
      const made = device(view, row === null ? NOBODY : pick.pick(NOBODY, row.key));
      for (const node of made.flatMap(all)) {
        assert.ok(!("width" in node.attrs) && !("height" in node.attrs), name);
        if (!has(node, "marker")) assert.equal(node.attrs.style, undefined, name);
      }
    }
  }
});

test("AC-CN1.29 (ADR 0032): a picture's address is always the console's own screen route, built from the row's name; no other address reaches the page", () => {
  let seen = 0;
  for (const name of FOLDERS) {
    const view = viewOfRun(name);
    for (const row of view.rows.filter((one) => one.kind === "step")) {
      for (const side of ["before", "after"]) {
        for (const node of pictures(device(view, pick.side(pick.pick(NOBODY, row.key), row.key, side)))) {
          seen += 1;
          assert.match(node.attrs.src, OWN_SCREEN);
          const named = row.verb === "act" && side === "after" ? row.after : row.before;
          assert.equal(node.attrs.src, `/api/runs/${name}/screen/${named.slice("sources/".length)}`);
        }
      }
    }
  }
  assert.ok(seen > 20, "the folders have pictures to show");
  // A row that names anything but a picture of the run's own folder gets no picture.
  const BAD = [
    "sources/../intake.json", "sources/a/b.png", "sources/.hidden.png", "sources/%2e%2e.png", "sources/x.png?y=1", "sources/x.png#y", "sources/x.jpg", "observe-0001.png",
    "/api/runs/other/screen/x.png", "//example.test/x.png", "https://example.test/x.png", "sources/https://example.test/x.png", "data:image/png;base64,AAAA", "", 7, {}, ["sources/x.png"],
  ];
  for (const before of BAD) {
    const made = device(changed("app-author-running", "step:4", { before }), NOBODY);
    assert.deepEqual(pictures(made), [], JSON.stringify(before));
    assert.equal(words(emptyBox(made)), "This step's screen can't be read", JSON.stringify(before));
    assert.equal(screenOf("app-author-running", before), null);
  }
  // A run whose id the server wouldn't take as an id gets no picture either.
  for (const id of ["..", ".", "a/b", "a b", "a?b", "", null]) {
    assert.equal(screenOf(id, "sources/observe-0001.png"), null, JSON.stringify(id));
    assert.deepEqual(pictures(device(viewOf(rowsOf("app-author-running"), id), NOBODY)), []);
  }
  assert.equal(screenOf("run_1.a-b", "sources/observe-0001.png"), "/api/runs/run_1.a-b/screen/observe-0001.png");
});

test("AC-CN5.26 (ADR 0032): the device's header is a label with the run's own words, and no switch", () => {
  const view = viewOfRun("app-author-running");
  const made = label(view);
  assert.equal(words(made), `${view.run.platform}${view.run.device} · ${view.run.version}`);
  assert.equal(words(one(made, "tag")), view.run.platform);
  assert.deepEqual(made.flatMap(all).filter((node) => ["button", "input", "select", "a"].includes(node.tag)), [], "nothing to press");
  // The words are the row's, whatever they are: a second kind of device needs no change to the page.
  const other = viewOf(rowsOf("app-author-running").map((row) => (row.kind === "run" ? { ...row, platform: "<b>other</b>", device: "Phone 9", version: null } : row)), "x");
  assert.equal(words(label(other)), "<b>other</b>Phone 9");
  assert.deepEqual(label(viewOf([], "x")), []);
});

test("AC-CN5.25 (ADR 0032): the mode is a named group whose buttons say whether they are pressed, and a saved screen says which step it is of", () => {
  const view = viewOfRun("app-author-running");
  const mode = (made) => classed(made, "seg").find((node) => node.attrs["aria-label"] === "Screen");
  const saved = mode(device(view, NOBODY));
  assert.equal(saved.attrs.role, "group");
  assert.deepEqual(saved.children.map((node) => [node.tag, words(node), node.attrs["aria-pressed"], node.attrs["data-do"], node.attrs["data-key"], icons(node)]), [
    ["button", "Live", "false", "mode", "live", ["live"]],
    ["button", "What the agent saw", "true", "mode", "saved", ["camera"]],
  ]);
  const read = (key, side) => pictures(device(view, pick.side(pick.pick(NOBODY, key), key, side)))[0].attrs.alt;
  assert.equal(read("step:2", "before"), "What the agent saw at step 2, before the tap.");
  assert.equal(read("step:2", "after"), "What the agent saw at step 2, after the tap.");
  assert.equal(read("step:4", "before"), "What the agent saw at step 4, before the type.");
  assert.equal(read("step:1", "before"), "What the agent saw at step 1.");
  // A step whose detail doesn't begin with a gesture is still said.
  const odd = pictures(device(changed("app-author-running", "step:4", { detail: "[something]" }), NOBODY))[0].attrs.alt;
  assert.equal(odd, "What the agent saw at step 4, before the act.");
});

test("AC-CN1.29 (ADR 0032): the caption says the step, Before or After with the step's words, then the result and the settle time", () => {
  const view = viewOfRun("app-author-running");
  const caption = (key, side) => one(device(view, pick.side(pick.pick(NOBODY, key), key, side)), "caption");
  assert.equal(caption("step:2", "before").tag, "figcaption");
  assert.deepEqual([words(one(caption("step:2", "before"), "cap-step")), words(one(caption("step:2", "before"), "cap-words")), words(one(caption("step:2", "before"), "cap-result"))], [
    "Step 2", 'Before: tap "New note"', "done, the screen changed · settled in 0.8 s",
  ]);
  assert.equal(words(one(caption("step:2", "after"), "cap-words")), 'After: tap "New note"');
  assert.equal(words(caption("step:1", "before")), "Step 1observe · 2 elements seen");
  assert.equal(one(caption("step:1", "before"), "cap-result"), null);
});

test("AC-CN1.29 (ADR 0032): Live is the second mode; while the device view is asked, it says it is looking, and shows no picture", () => {
  const view = viewOfRun("app-author-running");
  const made = device(view, pick.mode(NOBODY, "live"));
  assert.deepEqual(classed(made, "seg").find((node) => node.attrs["aria-label"] === "Screen").children.map((node) => node.attrs["aria-pressed"]), ["true", "false"]);
  assert.deepEqual(pictures(made), []);
  assert.ok(has(one(made, "frame"), "is-live"));
  assert.equal(one(made, "frame").attrs["aria-label"], "Live device screen, view only.");
  assert.equal(words(one(made, "badge")), "LIVE · View only");
  assert.equal(words(emptyBox(made)), "Looking for the device's screen");
  // Before and After, the caption and the markers belong to a saved screen.
  assert.equal(classed(made, "seg").length, 1);
  assert.equal(one(made, "caption"), null);
});

test("AC-CN1.28 (ADR 0032): when the device view answers none, Live says No live screen and the adapter's reason, as text", () => {
  const view = viewOfRun("app-author-running");
  const none = device(view, pick.mode(NOBODY, "live"), { mode: "none", reason: "<b>Nothing is sending the device's screen on this Mac.</b>" });
  assert.deepEqual(pictures(none), []);
  assert.equal(words(one(emptyBox(none), "empty-title")), "No live screen");
  assert.equal(words(one(emptyBox(none), "empty-why")), "<b>Nothing is sending the device's screen on this Mac.</b>");
  // An answer with no reason, or one the page can't read, still says why in the page's own words.
  for (const answer of [{ mode: "none" }, { mode: "none", reason: "" }, { mode: "elsewhere", reason: 7 }, {}]) {
    assert.equal(words(one(emptyBox(device(view, pick.mode(NOBODY, "live"), answer)), "empty-why")), "The console gave no reason.");
  }
});

test("AC-CN1.33 (ADR 0032): with a stream, Live shows the console's own live picture of the open run, which no click or key acts on", () => {
  const made = device(viewOfRun("app-author-running"), pick.mode(NOBODY, "live"), { mode: "stream", reason: null });
  assert.deepEqual(pictures(made).map((node) => node.attrs), [{ class: "shot-picture", src: "/api/runs/app-author-running/live", alt: "The device's screen, live." }]);
  assert.equal(emptyBox(made), null);
  assert.equal(words(one(made, "badge")), "LIVE · View only");
  // Nothing on the picture or around it is a control: no intent, no focus.
  for (const node of all(one(made, "frame"))) {
    assert.equal(node.attrs?.["data-do"], undefined);
    assert.equal(node.attrs?.tabindex, undefined);
  }
  // A run whose id the server wouldn't take gets no picture: the address is built only from an id it takes.
  for (const id of ["..", "a/b", "a?b", null]) {
    const view = { ...viewOfRun("app-author-running"), id };
    assert.deepEqual(pictures(device(view, pick.mode(NOBODY, "live"), { mode: "stream", reason: null })), [], String(id));
  }
});

test("AC-CN5.11 (ADR 0032): a replay step a person picks shows what its row has; with no screen in the row, the box says it can't be read", () => {
  const view = viewOfRun("app-replay-failed");
  // No replay row names a screen, so while none is picked the panel stays on the newest step that has one.
  assert.equal(shownRow(view, NOBODY).key, "step:1");
  const made = device(view, pick.pick(NOBODY, "replay:1:3"));
  assert.equal(shownRow(view, pick.pick(NOBODY, "replay:1:3")).key, "replay:1:3");
  assert.equal(words(one(made, "badge")), "Replay step 3 of 6");
  assert.equal(words(emptyBox(made)), "This step's screen can't be read");
  assert.deepEqual(pictures(made), []);
  assert.equal(words(one(made, "caption")), "Replay step 3 of 6fail · cause: app");
  // Where a log names the step's words and its screen, both are shown.
  const full = changed("app-replay-failed", "replay:1:3", { words: 'Tap "Save"', screen: "sources/replay-0003.png" });
  const shown = device(full, pick.pick(NOBODY, "replay:1:3"));
  assert.deepEqual(pictures(shown).map((node) => [node.attrs.src, node.attrs.alt]), [["/api/runs/app-replay-failed/screen/replay-0003.png", "The screen at replay step 3 of 6."]]);
  assert.equal(words(one(shown, "caption")), 'Replay step 3 of 6Tap "Save"fail · cause: app');
  assert.equal(shownRow(full, NOBODY).key, "replay:1:3", "the newest step that names a screen");
});

test("AC-CN1.36 (ADR 0032): a picked step's screen stays when a new row lands; the pick holds until it is cleared", () => {
  const rows = rowsOf("app-author-running");
  const picked = pick.pick(NOBODY, "step:2");
  const before = device(viewOf(rows, "app-author-running"), picked);
  assert.equal(words(one(before, "badge")), "Step 2");
  // A newer device step lands, and a turn after it.
  const last = rows.at(-1).order[0];
  const step = { ...rows.find((row) => row.key === "step:3"), key: "step:5", order: [last + 5, 3, 5], n: 5, before: "sources/observe-0005.png" };
  const turn = { key: "turn:99", order: [last + 6, 2, 99], kind: "turn", stage: "author", part: "author", turn: 4, segment: 1, text: "Next.", cut: false };
  const after = device(viewOf([...rows, step, turn], "app-author-running"), picked);
  assert.deepEqual(after, before, "the same trees: the same step, the same picture, the same side");
  assert.equal(shownRow(viewOf([...rows, step, turn], "app-author-running"), picked).key, "step:2");
  // Cleared, the panel follows the newest step again.
  const cleared = device(viewOf([...rows, step, turn], "app-author-running"), pick.clear(picked));
  assert.equal(words(one(cleared, "badge")), "Step 5");
  // A pick of a row that is no longer there, as after the page caught up from the start, shows the newest step.
  assert.equal(shownRow(viewOf(rows, "app-author-running"), pick.pick(NOBODY, "step:77")).key, "step:4");
});

test("AC-CN5.16 (ADR 0032): every icon the timeline and the device panel draw is one of the page's own drawings", () => {
  const page = readFileSync(new URL("../static/index.html", import.meta.url), "utf8");
  const drawings = new Set([...page.matchAll(/<symbol id="i-([a-z-]+)"/g)].map((found) => found[1]));
  const used = new Set();
  for (const name of FOLDERS) {
    const view = viewOfRun(name);
    const steps = view.rows.filter((row) => row.kind === "step" || row.kind === "replay");
    const open = view.rows.filter((row) => row.kind === "thinking").reduce((ui, row) => pick.fold(ui, row.key), NOBODY);
    for (const ui of [open, pick.mode(open, "live"), ...steps.map((row) => pick.pick(open, row.key))]) {
      const trees = [timeline(view, ui, Date.parse("2026-12-20T10:00:00Z")), header(view, ui, { following: true, fresh: 0 }), jump({ following: false, fresh: 1 }), device(view, ui), label(view)];
      icons(trees).forEach((icon) => used.add(icon));
    }
  }
  assert.deepEqual([...used].filter((icon) => !drawings.has(icon)), []);
  for (const icon of ["model", "chevron", "eye", "camera", "live", "file", "x", "hand", "ban", "spin", "arrow-down"]) assert.ok(used.has(icon), icon);
});
