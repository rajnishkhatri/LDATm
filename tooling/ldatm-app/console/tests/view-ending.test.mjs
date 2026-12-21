// The timeline's final block, read by Node with no build step: node --test tests/view-ending.test.mjs
// A view is a pure function from the page's state to trees of plain objects; the rows are the golden rows.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";

import { classed, has, icons, one, words } from "./read_tree.mjs";
import * as pick from "../static/pick.mjs";
import * as state from "../static/state.mjs";
import { final, KINDS } from "../static/view-ending.mjs";
import { now } from "../static/view-now.mjs";
import { runList } from "../static/view-runs.mjs";
import { strip } from "../static/view-strip.mjs";
import { timeline } from "../static/view-timeline.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const FOLDERS = readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length)).sort();
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const viewOf = (rows) => state.view(state.fold(state.initial("run"), rows.map((row, at) => ({ id: `s.${at + 1}`, event: "row", data: row }))));
const NOW = Date.parse("2026-12-20T10:00:00Z");
const ENDED = FOLDERS.filter((name) => rowsOf(name).some((row) => row.kind === "ending"));
const blockOf = (view) => timeline(view, pick.start(), NOW).find((tree) => tree.key === "ending");
const withEnding = (name, fields) => viewOf(rowsOf(name).map((row) => (row.kind === "ending" ? { ...row, ...fields } : row)));
// A folder's line in the run list, as `run_list.entry` makes it from the same rows: the ending row's kind, stage and
// sentence, unchanged (test_run_list.py's test_an_ended_runs_sentence reads the same folders through the server's list).
const listLineOf = (name) => {
  const ending = rowsOf(name).find((row) => row.kind === "ending");
  return { run_id: name, stage: ending.stage, state: ending.ending, group: "ended", needs_you: false, waits: [], waiting_since: null, ending: ending.ending, sentence: ending.sentence, unreadable: false };
};
const listedSentence = (name, view) => words(one(runList(view, { open: null, total: 1, runs: [listLineOf(name)] }, { open: true, filter: "", show: "all" }, NOW), "run-sentence"));

test("AC-CN5.9 (ADR 0032): the Running now line, the final block and the run list show the same sentence in every ended folder; the chip too, where its stage didn't finish", () => {
  assert.deepEqual(ENDED, ["app-crashed", "app-failed-cap", "app-infra", "app-pass", "app-refused", "app-replay-failed", "runner-made"]);
  const four = (name, view) => {
    const chip = strip(view).find((tree) => tree.key === `stage:${view.ending.stage}`);
    return [words(one(chip, "chip-fact")), words(one(now(view, NOW), "now-sentence")), words(one(blockOf(view), "final-sentence")), listedSentence(name, view)];
  };
  const equal = [];
  for (const name of ENDED) {
    const view = viewOf(rowsOf(name));
    const [chip, line, block, list] = four(name, view);
    // The line, the block and the run list say the ending's sentence in every folder (CNR2: the run list).
    assert.deepEqual([line, block, list], [view.ending.sentence, view.ending.sentence, view.ending.sentence], name);
    const stage = view.rows.find((row) => row.key === `stage:${view.ending.stage}`);
    if (stage.state === "done") {
      // A stage that finished and holds the run's ending: Report of a passed run, Replay of a run whose replay failed.
      // Its chip is a finished stage's chip and gives its one fact, as AC-CN1.20 says (asserted in view-strip.test.mjs).
      // Settled by the owner's decision of 2026-12-21, AC-CN5.9's new text (wave 5's parked part of CN56).
      assert.equal(chip, stage.fact, name);
      continue;
    }
    assert.equal(chip, view.ending.sentence, name);
    equal.push(name);
  }
  assert.deepEqual(equal, ["app-crashed", "app-failed-cap", "app-infra", "app-refused"]);
  // The folder of the task's first check: an infrastructure stop, whose sentence has three parts.
  const sentence = "Stopped in Author: the device stopped answering. Not the test's fault. Don't start more runs until it's fixed.";
  assert.deepEqual(four("app-infra", viewOf(rowsOf("app-infra"))), [sentence, sentence, sentence, sentence]);
});

test("AC-CN5.9 (ADR 0032): the final block is the timeline's last row, keyed by the ending, with the icon and the word of its kind", () => {
  const read = (name) => {
    const made = timeline(viewOf(rowsOf(name)), pick.start(), NOW);
    const block = made.at(-1);
    return [block.key, block.attrs.class, icons(one(block, "final-head")), words(one(block, "final-word"))];
  };
  assert.deepEqual(read("app-pass"), ["ending", "row final is-pass", ["check-circle"], "PASS"]);
  assert.deepEqual(read("app-failed-cap"), ["ending", "row final is-failed", ["x-circle"], "FAILED"]);
  assert.deepEqual(read("app-replay-failed"), ["ending", "row final is-failed", ["x-circle"], "FAILED"]);
  assert.deepEqual(read("app-refused"), ["ending", "row final is-refused", ["ban"], "NOT STARTED"]);
  assert.deepEqual(read("app-infra"), ["ending", "row final is-infra", ["plug-off"], "STOPPED"]);
  assert.deepEqual(read("app-crashed"), ["ending", "row final is-crashed", ["bolt"], "CRASHED"]);
  // The sixth kind has no folder: a run a person stopped.
  const stopped = blockOf(withEnding("app-failed-cap", { ending: "stopped", word: "STOPPED BY YOU", sentence: "Stopped by you in Author." }));
  assert.deepEqual([stopped.attrs.class, icons(one(stopped, "final-head")), words(one(stopped, "final-word"))], ["row final is-stopped", ["square"], "STOPPED BY YOU"]);
  assert.deepEqual(KINDS, ["pass", "refused", "failed", "infra", "crashed", "stopped"]);
  // A kind the page doesn't know is still shown, with the row's own word and sentence and nothing made up.
  const odd = blockOf(withEnding("app-failed-cap", { ending: "<b>new</b>", word: "<i>NEW</i>", sentence: "<u>A new ending.</u>" }));
  assert.deepEqual([odd.attrs.class, icons(one(odd, "final-head")), words(one(odd, "final-word")), words(one(odd, "final-sentence")), one(odd, "final-next")], ["row final is-unknown", ["alert"], "<i>NEW</i>", "<u>A new ending.</u>", null]);
});

test("AC-CN5.10 (ADR 0032): the block shows the ending's sentence whole, and says what to do next for each kind", () => {
  const next = (name, fields = {}) => words(one(blockOf(withEnding(name, fields)), "final-next"));
  assert.equal(next("app-pass"), "Next: nothing. The verdict is in the report.");
  assert.equal(next("app-failed-cap"), "Next: look at the last rows above to see where it failed.");
  assert.equal(next("app-refused"), "Next: fix what the sentence names, then start the run again.");
  assert.equal(next("app-infra"), "Next: fix the device or its connection before any other run.");
  assert.equal(next("app-crashed"), "Next: read the runner's log for the error.");
  assert.equal(next("app-failed-cap", { ending: "stopped" }), "Next: start a new run when you are ready.");
  for (const name of ENDED) {
    const block = blockOf(viewOf(rowsOf(name)));
    assert.deepEqual(block.children.map((node) => node.attrs.class).filter((name) => name !== "final-step"), ["final-head", "final-sentence", "final-next"], name);
    // The block has no button and no command: C1 only shows.
    assert.deepEqual(classed(block, "final").length, 1);
    assert.ok(block.children.every((node) => node.tag !== "button" && node.tag !== "a"), name);
  }
});

test("AC-CN5.11 (ADR 0032): a failed replay step shows its number, fail, and the cause the log gives; words and a screen the log doesn't hold are not made up", () => {
  const view = viewOf(rowsOf("app-replay-failed"));
  const block = blockOf(view);
  assert.deepEqual(classed(block, "final-step").map(words), ["Replay step 3 of 6 · fail · cause: app"]);
  assert.deepEqual(icons(one(block, "final-step")), ["x"]);
  // The row holds no words and no screen at the source (wave 2's parked item); the block says only what the row has.
  const failed = view.rows.find((row) => row.key === "replay:1:3");
  assert.deepEqual([failed.words, failed.screen], [null, null]);
  // Where a log does hold the step's words, they stand between the number and the result.
  const worded = viewOf(rowsOf("app-replay-failed").map((row) => (row.key === "replay:1:3" ? { ...row, words: 'Tap "Save"' } : row)));
  assert.deepEqual(classed(blockOf(worded), "final-step").map(words), ['Replay step 3 of 6 · Tap "Save" · fail · cause: app']);
  // Two failed steps are two lines; a run that didn't end in Replay has none, and neither has one that passed.
  const two = viewOf(rowsOf("app-replay-failed").map((row) => (row.key === "replay:1:5" ? { ...row, result: "fail", cause: null } : row)));
  assert.deepEqual(classed(blockOf(two), "final-step").map(words), ["Replay step 3 of 6 · fail · cause: app", "Replay step 5 of 6 · fail"]);
  for (const name of ENDED.filter((one) => one !== "app-replay-failed")) assert.deepEqual(classed(blockOf(viewOf(rowsOf(name))), "final-step"), [], name);
});

test("AC-CN5.16 (ADR 0032): every kind of ending has an icon and a word in the block, and the block alone is a tree of the ending's row", () => {
  for (const name of ENDED) {
    const view = viewOf(rowsOf(name));
    const block = final(view.ending, view);
    assert.equal(icons(one(block, "final-head")).length, 1, name);
    assert.ok(words(one(block, "final-word")).length > 0, name);
    assert.ok(has(block, "final"));
    assert.equal(block.attrs.tabindex, "-1");
  }
});
