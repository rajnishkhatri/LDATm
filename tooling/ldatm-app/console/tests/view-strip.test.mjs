// The stage strip's view, read by Node with no build step: node --test tests/view-strip.test.mjs
// A view is a pure function from the page's state to trees of plain objects; the rows are the golden rows.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";

import * as state from "../static/state.mjs";
import { STATES, strip } from "../static/view-strip.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const FOLDERS = readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length)).sort();
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const viewOf = (rows) => state.view(state.fold(state.initial("run"), rows.map((row, at) => ({ id: `s.${at + 1}`, event: "row", data: row }))));

/** A chip as a test reads it: [number, name, icon, state word, second line or null, classes]. */
function read(chip) {
  const part = (name) => chip.children.find((child) => child.attrs.class === name);
  const words = (node) => (node ? node.children.filter((child) => typeof child === "string").join("") : null);
  const held = part("chip-state");
  const icons = held.children.filter((child) => child.tag === "svg").map((svg) => svg.children[0].attrs.href);
  return [words(part("chip-n")), words(part("chip-name")), icons.join(" "), words(held.children.find((child) => child.attrs?.class === "chip-word")), words(part("chip-fact")), chip.attrs.class];
}

const chips = (name) => strip(viewOf(rowsOf(name))).map(read);

test("AC-CN1.19 (ADR 0032): the strip shows the five stages in order, each in its state, for a run that waits for a person", () => {
  assert.deepEqual(chips("app-ask-open"), [
    ["1", "Intake", "#i-check-circle", "Done", "approved by a person", "chip is-done"],
    ["2", "Resolve", "#i-skip", "Skipped", "no walkthrough was asked for", "chip is-skipped"],
    ["3", "Author", "#i-person", "Needs you", 'The agent asks about "New note" and "Welcome".', "chip is-needs"],
    ["4", "Replay", "#i-dots-circle", "Waiting", null, "chip is-waiting"],
    ["5", "Report", "#i-dots-circle", "Waiting", null, "chip is-waiting"],
  ]);
});

test("AC-CN1.20 (ADR 0032): a finished stage's chip shows its one fact, and a skipped stage's chip its reason", () => {
  const pass = chips("app-pass");
  assert.deepEqual(pass.map((chip) => chip[3]), ["Done", "Skipped", "Done", "Done", "Done"]);
  const rows = rowsOf("app-pass").filter((row) => row.kind === "stage");
  assert.deepEqual(pass.map((chip) => chip[4]), rows.map((row) => row.fact));
  assert.ok(pass.every((chip) => typeof chip[4] === "string" && chip[4].length > 0));
});

test("AC-CN1.16 (ADR 0032): the stage a run ended in keeps its ending, with the ending's own sentence, and every later stage reads Not reached", () => {
  const ending = rowsOf("app-infra").find((row) => row.kind === "ending");
  assert.deepEqual(chips("app-infra").slice(2), [
    ["3", "Author", "#i-plug-off", "Stopped here", ending.sentence, "chip is-infra"],
    ["4", "Replay", "#i-dots-circle", "Not reached", null, "chip is-not-reached"],
    ["5", "Report", "#i-dots-circle", "Not reached", null, "chip is-not-reached"],
  ]);
  assert.deepEqual(chips("app-crashed")[2].slice(2, 4), ["#i-bolt", "Crashed here"]);
  assert.deepEqual(chips("app-failed-cap")[2].slice(2, 4), ["#i-x-circle", "Failed here"]);
  assert.deepEqual(chips("app-refused")[2].slice(2, 4), ["#i-ban", "Refused"]);
  for (const name of ["app-crashed", "app-failed-cap", "app-refused"]) {
    assert.equal(chips(name)[2][4], rowsOf(name).find((row) => row.kind === "ending").sentence, name);
  }
});

test("AC-CN1.19 (ADR 0032): every golden file gives five chips in order, from stage rows and from files alike, and a running stage reads Running", () => {
  for (const name of FOLDERS) {
    const drawn = chips(name);
    assert.deepEqual(drawn.map((chip) => chip.slice(0, 2)), [["1", "Intake"], ["2", "Resolve"], ["3", "Author"], ["4", "Replay"], ["5", "Report"]], name);
    const rows = rowsOf(name).filter((row) => row.kind === "stage");
    assert.deepEqual(drawn.map((chip) => chip[3]), rows.map((row) => STATES[row.state].word), name);
  }
  assert.deepEqual(chips("app-author-running")[2].slice(2, 6), ["#i-spin", "Running", null, "chip is-running"]);
  assert.deepEqual(chips("skill-path-authored").map((chip) => chip[3]), rowsOf("skill-path-authored").filter((row) => row.kind === "stage").map((row) => STATES[row.state].word));
});

test("AC-CN5.16 (ADR 0032): each stage's chip has an icon and a word, and no two states share a word", () => {
  // DR-CN3's seven states and DR-CN5's six ending kinds.
  const all = ["waiting", "running", "needs_you", "done", "skipped", "not_reached", "pass", "refused", "failed", "infra", "crashed", "stopped"];
  assert.deepEqual(Object.keys(STATES).sort(), [...all].sort());
  assert.equal(new Set(all.map((name) => STATES[name].word)).size, all.length);
  for (const name of all) {
    const view = viewOf([{ key: "stage:author", order: [1, 1, 3], kind: "stage", stage: "author", state: name, fact: null }]);
    const [, , icons, word] = read(strip(view)[2]);
    assert.match(icons, /^#i-[a-z-]+$/, name);
    assert.ok(word.length > 0, name);
  }
});

test("AC-CN1.19 (ADR 0032): a stage with no row yet reads Waiting, and a state the page doesn't know is shown as the row wrote it, with an icon", () => {
  assert.deepEqual(strip(state.view(state.initial(null))).map(read).map((chip) => chip.slice(2)), Array(5).fill(["#i-dots-circle", "Waiting", null, "chip is-waiting"]));
  const odd = viewOf([{ key: "stage:replay", order: [1, 1, 4], kind: "stage", stage: "replay", state: "<b>paused</b>", fact: null, reason: null }]);
  assert.deepEqual(read(strip(odd)[3]), ["4", "Replay", "#i-alert", "<b>paused</b>", null, "chip is-unknown"]);
});

test("AC-CN1.18 (ADR 0032): a stage that ended with no ending row yet shows its reason code, never the word unknown", () => {
  const rows = rowsOf("app-infra").filter((row) => row.kind !== "ending");
  assert.equal(chips("app-infra")[2][3], "Stopped here");
  assert.deepEqual(read(strip(viewOf(rows))[2]).slice(3, 5), ["Stopped here", "reason code device_lost"]);
});

test("AC-CN1.25 (ADR 0032): each chip is keyed by its stage, so the page keeps its element when a row lands", () => {
  assert.deepEqual(strip(viewOf(rowsOf("app-pass"))).map((chip) => [chip.tag, chip.key]), [
    ["li", "stage:intake"], ["li", "stage:resolve"], ["li", "stage:author"], ["li", "stage:replay"], ["li", "stage:report"],
  ]);
});

test("AC-CN5.25 (ADR 0032): a stage chip's label is DR-CN12's: its number, its name, its state, then its second line", () => {
  const labels = (name) => strip(viewOf(rowsOf(name))).map((chip) => chip.attrs["aria-label"]);
  assert.deepEqual(labels("app-ask-open"), [
    "Stage 1, Intake: done. approved by a person",
    "Stage 2, Resolve: skipped. no walkthrough was asked for",
    'Stage 3, Author: needs you. The agent asks about "New note" and "Welcome".',
    "Stage 4, Replay: waiting.",
    "Stage 5, Report: waiting.",
  ]);
  const ending = rowsOf("app-infra").find((row) => row.kind === "ending");
  assert.deepEqual(labels("app-infra").slice(2), [`Stage 3, Author: stopped here. ${ending.sentence}`, "Stage 4, Replay: not reached.", "Stage 5, Report: not reached."]);
  for (const name of FOLDERS) {
    for (const label of labels(name)) assert.match(label, /^Stage [1-5], (Intake|Resolve|Author|Replay|Report): [a-z ]+\.( .+)?$/, name);
  }
});
