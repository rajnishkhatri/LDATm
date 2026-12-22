// The timeline's view, read by Node with no build step: node --test tests/view-timeline.test.mjs
// A view is a pure function from the page's state to trees of plain objects; the rows are the golden rows.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";

import { all, classed, has, icons, one, words } from "./read_tree.mjs";
import * as pick from "../static/pick.mjs";
import * as state from "../static/state.mjs";
import { drawn, header, jump, timeline } from "../static/view-timeline.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const FOLDERS = readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length)).sort();
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const viewOf = (rows) => state.view(state.fold(state.initial("run"), rows.map((row, at) => ({ id: `s.${at + 1}`, event: "row", data: row }))));
const NOW = Date.parse("2026-12-20T09:10:00Z");
const NOBODY = pick.start();
const trees = (name, ui = NOBODY, now = NOW) => timeline(viewOf(rowsOf(name)), ui, now);
/** The timeline as a test reads it: each tree's key and the words it shows. */
const lines = (name, ui = NOBODY, now = NOW) => trees(name, ui, now).map((tree) => [tree.key, words(tree)]);
const treeOf = (name, key, ui = NOBODY) => trees(name, ui).find((tree) => tree.key === key);
/** A time after every row of the fixtures, as a row's `order` begins with: a row made by a test lands last. */
const LATER = Date.parse("2026-12-20T09:05:00Z") / 1000;
/** The kinds DR-CN4 lists. */
const KINDS = ["run", "stage", "turn", "thinking", "step", "refusal", "wait", "answer", "file", "replay", "ending", "note"];

test("AC-CN1.23 (ADR 0032): the timeline of an ask answered over three turns: the model on the left, the person on the right, the waits between, in the rows' order", () => {
  assert.deepEqual(lines("app-ask-answered"), [
    ["run", "Run started · agent ldatm-app/example · loop example · model model-x"],
    ["stage:intake", "Intake done · approved by a person"],
    ["stage:resolve", "Resolve skipped · no walkthrough was asked for"],
    ["stage:author", "Author started"],
    ["turn:3", "Model · turn 1authorI look at the screen first."],
    ["step:1", "1observe3 elements seen"],
    ["turn:6", "Model · turn 2authorTwo buttons could be the one the test means. I ask the person."],
    ["wait:ask:ask-0001:1", 'QuestionThe agent asks about "New note".answered after 1:50'],
    ["answer:ask:ask-0001:1", "Youthe plus button at the bottomAsked again"],
    ["wait:ask:ask-0001:2", "QuestionDo you mean the round button in the bottom corner?answered after 0:50"],
    ["answer:ask:ask-0001:2", "Youyes, the round one"],
    ["wait:ask:ask-0001:3", "QuestionYou mean the New note button, item 1.answered after 1:00"],
    ["answer:ask:ask-0001:3", "YouYes, do this"],
    ["turn:13", "Model · turn 1authorsegment 2The person confirmed the New note button. I go on."],
  ]);
  const drawnTrees = trees("app-ask-answered");
  assert.ok(has(treeOf("app-ask-answered", "turn:3"), "is-model"));
  assert.ok(has(treeOf("app-ask-answered", "answer:ask:ask-0001:1"), "is-person"));
  // AC-CN5.12: the answer the agent couldn't read is the person's row, marked, and the next form of the ask follows it.
  const at = drawnTrees.findIndex((tree) => tree.key === "answer:ask:ask-0001:1");
  assert.equal(words(one(drawnTrees[at], "bubble-flag")), "Asked again");
  assert.equal(drawnTrees[at + 1].key, "wait:ask:ask-0001:2");
  assert.equal(one(treeOf("app-ask-answered", "answer:ask:ask-0001:2"), "bubble-flag"), null);
});

test("AC-CN1.23 (ADR 0032): every row kind of DR-CN4 has a tree, each keyed by its row, and a kind the page doesn't know is said and not dropped", () => {
  const seen = new Set();
  for (const name of FOLDERS) {
    const view = viewOf(rowsOf(name));
    const made = timeline(view, NOBODY, NOW);
    const rows = drawn(view);
    rows.forEach((row) => seen.add(row.kind));
    // Every row the timeline draws is in a tree under its own key, or under the key of the model's bubble it belongs to.
    const keys = new Set(made.flatMap(all).map((node) => node.key).filter((key) => key !== null));
    for (const row of rows) assert.ok(keys.has(row.key), `${name}: ${row.key} is not drawn`);
    assert.equal(new Set(made.map((tree) => tree.key)).size, made.length, `${name}: two trees share a key`);
    // A stage that hasn't started, ended or been skipped has no separator (DR-CN11); every other row is drawn.
    const left = view.rows.filter((row) => !rows.includes(row));
    assert.ok(left.every((row) => row.kind === "stage" && ["waiting", "not_reached"].includes(row.state)), name);
  }
  assert.deepEqual([...seen].sort(), [...KINDS].sort());
  const odd = viewOf([{ key: "odd:1", order: [LATER, 1, 1], kind: "<b>cost</b>", at: null, stage: null, src: "files" }]);
  assert.deepEqual(timeline(odd, NOBODY, NOW).map((tree) => [tree.key, words(tree)]), [["odd:1", "A row of a kind this page doesn't know: <b>cost</b>"]]);
});

test("AC-CN1.23 (ADR 0032): a stage's separator says its start, its end or its skip, with the one fact or the reason", () => {
  assert.deepEqual(lines("app-pass").filter(([key]) => key.startsWith("stage:")), [
    ["stage:intake", "Intake done · approved by a person"],
    ["stage:resolve", "Resolve skipped · no walkthrough was asked for"],
    ["stage:author", "Author done · 6 model turns, 2 device steps, 0 questions"],
    ["stage:replay", "Replay done · 6 of 6 steps passed"],
    ["stage:report", "Report done · PASS"],
  ]);
  assert.deepEqual(lines("app-infra").filter(([key]) => key.startsWith("stage:")).at(-1), ["stage:author", "Author stopped"]);
  assert.deepEqual(lines("app-refused").filter(([key]) => key.startsWith("stage:")).at(-1), ["stage:author", "Author not started"]);
  assert.deepEqual(lines("app-crashed").filter(([key]) => key.startsWith("stage:")).at(-1), ["stage:author", "Author crashed"]);
  assert.deepEqual(lines("app-failed-cap").filter(([key]) => key.startsWith("stage:")).at(-1), ["stage:author", "Author failed"]);
  // A stage that waits for a person before it ever started says so; one that started and then paused says it started.
  assert.deepEqual(lines("walkthrough-needed").filter(([key]) => key.startsWith("stage:")).at(-1), ["stage:resolve", "Resolve waits for you"]);
  assert.deepEqual(lines("app-ask-open").filter(([key]) => key.startsWith("stage:")).at(-1), ["stage:author", "Author started"]);
  const odd = viewOf([{ key: "stage:replay", order: [LATER, 1, 4], kind: "stage", stage: "replay", state: "<i>held</i>", fact: null }]);
  assert.equal(words(timeline(odd, NOBODY, NOW)), "Replay <i>held</i>");
});

test("AC-CN1.22 (ADR 0032): a refused call shows the refusal and the names of the input's fields, never a value, and the run's later rows follow it", () => {
  const made = trees("app-author-running");
  const at = made.findIndex((tree) => tree.key === "refusal:8");
  const refused = made[at];
  assert.equal(words(refused), "actrefused · act refused: the plan has no step 3fields: step_index, candidate_id, gesture, text");
  assert.deepEqual(icons(refused), ["ban"]);
  assert.ok(has(refused, "refused"));
  assert.deepEqual(made.slice(at + 1).map((tree) => tree.key).filter((key) => key !== "working"), ["step:2", "step:3", "turn:13", "step:4"]);
  // The row has names only, so nothing else can be shown: a value put into the row by hand is in no tree.
  const rows = rowsOf("app-author-running").map((row) => (row.kind === "refusal" ? { ...row, input: { text: "a typed value" }, values: ["a typed value"] } : row));
  assert.ok(!words(timeline(viewOf(rows), NOBODY, NOW)).includes("a typed value"));
});

test("AC-CN1.23 (ADR 0032): a device step's row has its number, its verb, its detail and its result; a file row and a note row say what they hold", () => {
  const step = treeOf("app-author-running", "step:2");
  assert.equal(step.tag, "button");
  assert.deepEqual([words(one(step, "step-n")), words(one(step, "tag")), words(one(step, "step-detail")), words(one(step, "step-result"))], [
    "2", "act", 'tap "New note"', "done, the screen changed · settled in 0.8 s",
  ]);
  // A typed value is `[typed]` in the row it came from, and the page shows the row.
  assert.equal(words(one(treeOf("app-author-running", "step:4"), "step-detail")), 'type [typed] into "Title"');
  assert.equal(one(treeOf("app-author-running", "step:1"), "step-result"), null);
  assert.deepEqual(lines("app-pass").find(([key]) => key === "file"), ["file", "Scriptadd_note.py6 steps"]);
  assert.deepEqual(lines("damaged").find(([key]) => key === "note:unread"), [
    "note:unread",
    "3 rows of the events file couldn't be shown: 1 of a type this page doesn't know, 1 of a schema it doesn't know, 1 that can't be read as a row. 1 saved screen is missing.",
  ]);
  assert.deepEqual(lines("skill-path-authored").find(([key]) => key === "note:no_events"), ["note:no_events", "This run's agent wrote no model rows, so its model turns can't be shown."]);
});

test("AC-CN1.23 (ADR 0032): a replay row reads its place of how many, the step's words where the log has them, and pass or fail with the cause", () => {
  const made = trees("app-replay-failed");
  const read = (key) => words(one(made.find((tree) => tree.key === key), "step-line"));
  assert.equal(read("replay:1:2"), "2/6pass");
  assert.equal(read("replay:1:3"), "3/6fail · cause: app");
  assert.deepEqual(icons(made.find((tree) => tree.key === "replay:1:2")), ["check"]);
  assert.deepEqual(icons(made.find((tree) => tree.key === "replay:1:3")), ["x"]);
  assert.ok(has(made.find((tree) => tree.key === "replay:1:3"), "is-fail"));
  // Where a log holds the step's words, the row shows them between the two (DR-CN11: "3/6 · [the step] · pass").
  const rows = rowsOf("app-replay-failed").map((row) => (row.key === "replay:1:2" ? { ...row, words: 'Tap "Add attachment"' } : row));
  const withWords = timeline(viewOf(rows), NOBODY, NOW).find((tree) => tree.key === "replay:1:2");
  assert.equal(words(one(withWords, "step-line")), '2/6Tap "Add attachment"pass');
  // A second replay run's rows say which run they are of.
  const second = rowsOf("app-replay-failed").filter((row) => row.kind === "replay").map((row) => ({ ...row, key: row.key.replace(":1:", ":2:"), run: 2 }));
  const both = timeline(viewOf([...rowsOf("app-replay-failed"), ...second]), NOBODY, NOW);
  assert.equal(words(one(both.find((tree) => tree.key === "replay:2:3"), "step-line")), "run 2 · 3/6fail · cause: app");
});

test("AC-CN1.26 (ADR 0032): an open wait's row shows what is asked and how long it has waited; an answered one reads answered after, with the time", () => {
  const opened = Date.parse("2026-12-20T09:01:09.600Z");
  const open = (now) => timeline(viewOf(rowsOf("app-ask-open")), NOBODY, now).find((tree) => tree.key === "wait:ask:ask-0001:1");
  assert.equal(words(open(opened + 134000)), 'QuestionThe agent asks about "New note" and "Welcome".waiting 2:14');
  assert.equal(words(open(opened + 135000)), 'QuestionThe agent asks about "New note" and "Welcome".waiting 2:15');
  assert.ok(has(open(opened), "is-open"));
  assert.deepEqual(icons(open(opened)), ["hand"]);
  const closed = treeOf("app-ask-answered", "wait:ask:ask-0001:1");
  assert.ok(has(closed, "is-closed"));
  assert.equal(words(one(closed, "wait-time")), "answered after 1:50");
  // The six kinds of wait each have a word; a wait with no opening time shows no time it can't know.
  assert.equal(words(treeOf("intake-waiting", "wait:approval:glance:1")), "ApprovalThe intake is ready to check and approve.");
  assert.equal(words(one(treeOf("app-review-open", "wait:review:review:1"), "wait-kind")), "Review");
  assert.equal(words(one(treeOf("walkthrough-needed", "wait:walkthrough_needed:walkthrough:1"), "wait-kind")), "Walkthrough");
  assert.equal(words(one(treeOf("retry-waiting", "wait:retry_choice:retry:1"), "wait-kind")), "Retry or stop");
  assert.equal(words(one(treeOf("skill-path-authored", "wait:walkthrough_needed:walkthrough:1"), "wait-time")), "answered after 0:35");
});

test("AC-CN5.30 (ADR 0032): a model turn appears with its part and its turn number, and its thinking is folded with the number of sentences", () => {
  const bubble = treeOf("app-author-running", "thinking:3");
  // The thinking's row and the text's row of one turn are one bubble: no second bubble for turn 1.
  assert.equal(treeOf("app-author-running", "turn:4"), undefined);
  assert.deepEqual([words(one(bubble, "bubble-who")), words(one(bubble, "bubble-part"))], ["Model · turn 1", "author"]);
  const fold = one(bubble, "fold");
  assert.deepEqual([fold.tag, words(fold), fold.attrs["aria-expanded"]], ["button", "Thinking · 2 sentences", "false"]);
  assert.equal(one(bubble, "thinking"), null, "folded: the thinking's text is not on the page");
  assert.ok(!words(bubble).includes("The test starts on the notes list."));
  assert.equal(words(one(bubble, "bubble-text")), "I look at the screen first.");
  // A turn whose text was cut says so.
  const rows = rowsOf("app-author-running").map((row) => (row.key === "turn:7" ? { ...row, cut: true } : row));
  assert.equal(words(one(timeline(viewOf(rows), NOBODY, NOW).find((tree) => tree.key === "turn:7"), "bubble-cut")), "cut short");
  // One sentence is one sentence.
  const single = rowsOf("app-author-running").map((row) => (row.key === "thinking:3" ? { ...row, sentences: 1 } : row));
  assert.equal(words(one(timeline(viewOf(single), NOBODY, NOW), "fold")), "Thinking · 1 sentence");
});

test("AC-CN5.33 (ADR 0032): no tree says the model is writing: no badge, no caret, no placeholder for a text that isn't there", () => {
  for (const name of FOLDERS) {
    for (const ui of [NOBODY, { ...NOBODY, open: rowsOf(name).filter((row) => row.kind === "thinking").map((row) => row.key) }]) {
      const made = timeline(viewOf(rowsOf(name)), ui, NOW);
      assert.doesNotMatch(words(made), /writing|is typing|…|\.\.\./i, name);
      assert.deepEqual(made.flatMap(all).filter((node) => /caret|typing|placeholder|skeleton/.test(String(node.attrs?.class ?? ""))), [], name);
      // Every bubble of the model holds a whole row's text, or a fold: never an empty one waiting for its words.
      for (const bubble of classed(made, "is-model")) assert.ok(one(bubble, "bubble-text") !== null || one(bubble, "fold") !== null, name);
    }
  }
});

test("AC-CN1.25 (ADR 0032): each row's tree is keyed by its row and takes the focus by a key and not by Tab, so a landing row moves nothing and the timeline is one stop", () => {
  for (const name of FOLDERS) {
    for (const tree of trees(name)) {
      if (tree.key === "working") continue;
      assert.equal(tree.attrs.tabindex, "-1", `${name}: ${tree.key}`);
      for (const node of all(tree)) {
        if (node.tag === "button") assert.equal(node.attrs.tabindex, "-1", `${name}: a button inside ${tree.key}`);
      }
    }
  }
});

test("AC-CN1.24 (ADR 0032): the header says the row count and Following, and the pill says Jump to latest with the count of new rows", () => {
  const view = viewOf(rowsOf("app-author-running"));
  // Thirteen rows of DR-CN4; the thinking and the text of turn 1 are one bubble, so a person counts twelve.
  assert.equal(drawn(view).length, 13);
  assert.equal(timeline(view, NOBODY, NOW).filter((tree) => tree.key !== "working").length, 12);
  assert.equal(words(header(view, NOBODY, { following: true, fresh: 0 })), "12 rowsFollowing");
  assert.equal(words(header(view, NOBODY, { following: false, fresh: 2 })), "12 rows");
  assert.equal(words(header(viewOf(rowsOf("app-author-running").slice(0, 1)), NOBODY, { following: true, fresh: 0 })), "1 rowFollowing");
  assert.equal(jump({ following: true, fresh: 0 }), null);
  const pill = jump({ following: false, fresh: 1 });
  assert.deepEqual([pill.tag, words(pill), pill.attrs["data-do"], icons(pill)], ["button", "Jump to latest · 1 new", "latest", ["arrow-down"]]);
  assert.equal(words(jump({ following: false, fresh: 0 })), "Jump to latest · 0 new");
});

test("AC-CN5.30 (ADR 0032): a person unfolds a turn's thinking and folds it again; nothing else opens it, and no row that lands closes it", () => {
  const opened = pick.fold(NOBODY, "thinking:3");
  const bubble = treeOf("app-author-running", "thinking:3", opened);
  assert.equal(one(bubble, "fold").attrs["aria-expanded"], "true");
  assert.equal(words(one(bubble, "fold")), "Thinking · 2 sentences");
  assert.equal(words(one(bubble, "thinking")), rowsOf("app-author-running").find((row) => row.key === "thinking:3").text);
  // The thinking stands between its fold and the turn's text, in the bubble.
  assert.deepEqual(bubble.children.slice(1).map((node) => node.attrs.class), ["fold", "thinking", "bubble-text"]);
  // What a person opened stays open when a row lands: it is theirs, and is no part of the rows.
  const more = [...rowsOf("app-author-running"), { key: "turn:99", order: [LATER, 2, 99], kind: "turn", stage: "author", part: "author", turn: 5, segment: 1, text: "Next.", cut: false }];
  assert.notEqual(one(timeline(viewOf(more), opened, NOW).find((tree) => tree.key === "thinking:3"), "thinking"), null);
  const closed = pick.fold(opened, "thinking:3");
  assert.deepEqual(closed.open, []);
  assert.equal(one(treeOf("app-author-running", "thinking:3", closed), "thinking"), null);
});

test("AC-CN5.31 (ADR 0032): The model is working shows while the Author stage runs and its newest row is no model turn, and goes when a turn lands", () => {
  // The folder's newest row is device step 4.
  const rows = rowsOf("app-author-running");
  assert.equal(rows.filter((row) => row.stage === "author").at(-1).key, "step:4");
  const line = trees("app-author-running").at(-1);
  assert.deepEqual([line.key, words(line), icons(line)], ["working", "The model is working", ["spin"]]);
  assert.equal(trees("app-author-running").filter((tree) => tree.key === "working").length, 1, "one line");
  // A turn lands: the line goes. Its thinking alone is enough, for it is a row of the turn.
  const turn = { key: "turn:99", order: [LATER, 2, 99], kind: "turn", at: "2026-12-20T09:01:20Z", stage: "author", src: "events", part: "author", turn: 5, segment: 1, text: "I type the title.", cut: false };
  assert.equal(timeline(viewOf([...rows, turn]), NOBODY, NOW).some((tree) => tree.key === "working"), false);
  assert.equal(timeline(viewOf([...rows, { ...turn, key: "thinking:98", kind: "thinking", sentences: 1 }]), NOBODY, NOW).some((tree) => tree.key === "working"), false);
  // The next device step lands: the line is back, and it is the last line.
  const step = { ...rows.find((row) => row.key === "step:4"), key: "step:5", order: [LATER + 1, 3, 5], n: 5 };
  assert.equal(timeline(viewOf([...rows, turn, step]), NOBODY, NOW).at(-1).key, "working");
  // A stage that has just started has no turn yet: the model is working.
  const fresh = rows.filter((row) => row.kind === "run" || row.kind === "stage");
  assert.equal(timeline(viewOf(fresh), NOBODY, NOW).at(-1).key, "working");
});

test("AC-CN5.31 (ADR 0032): the line is not shown while the Author stage waits for a person, after it ended, or before it started", () => {
  for (const name of FOLDERS) {
    const rows = rowsOf(name);
    const author = rows.find((row) => row.key === "stage:author");
    const newest = rows.filter((row) => row.stage === "author").at(-1);
    const expected = author?.state === "running" && !["turn", "thinking"].includes(newest.kind);
    assert.equal(trees(name).some((tree) => tree.key === "working"), expected, name);
    if (author?.state !== "running") assert.ok(!words(trees(name)).includes("The model is working"), name);
  }
  // A person is asked: the run waits for them, and the line would say otherwise.
  assert.equal(rowsOf("app-ask-open").find((row) => row.key === "stage:author").state, "needs_you");
  assert.equal(trees("app-ask-open").some((tree) => tree.key === "working"), false);
  assert.equal(trees("app-pass").some((tree) => tree.key === "working"), false);
});

test("AC-CN1.36 (ADR 0032): when a person picks a step, the header says which step the device shows and offers Follow newest; the row is marked", () => {
  const view = viewOf(rowsOf("app-author-running"));
  const picked = pick.pick(NOBODY, "step:2");
  const head = header(view, picked, { following: true, fresh: 0 });
  assert.equal(words(head), "12 rowsDevice shows step 2Follow newest");
  const button = head.flatMap(all).find((node) => node.tag === "button");
  assert.deepEqual([words(button), button.attrs["data-do"], button.attrs.type], ["Follow newest", "clear", "button"]);
  // It says so whether or not the timeline follows its end: the two are different things.
  assert.equal(words(header(view, picked, { following: false, fresh: 3 })), "12 rowsDevice shows step 2Follow newest");
  // The picked row is in the selected colour with an eye icon, and says it is pressed; no other row is.
  const made = timeline(view, picked, NOW);
  const marked = made.filter((tree) => has(tree, "is-picked"));
  assert.deepEqual(marked.map((tree) => [tree.key, tree.attrs["aria-pressed"], icons(tree)]), [["step:2", "true", ["eye"]]]);
  assert.deepEqual(made.filter((tree) => tree.tag === "button" && tree.key !== "step:2").map((tree) => tree.attrs["aria-pressed"]), ["false", "false", "false"]);
  // Cleared, or a pick whose row isn't there: the header says Following again.
  assert.equal(words(header(view, pick.clear(picked), { following: true, fresh: 0 })), "12 rowsFollowing");
  assert.equal(words(header(view, pick.pick(NOBODY, "step:77"), { following: true, fresh: 0 })), "12 rowsFollowing");
  // A replay step is named as one.
  const replay = viewOf(rowsOf("app-replay-failed"));
  assert.match(words(header(replay, pick.pick(NOBODY, "replay:1:3"), { following: true, fresh: 0 })), /Device shows replay step 3 of 6Follow newest$/);
});

test("AC-CN5.25 (ADR 0032): a step row's label is DR-CN12's: its number and verb, the step, the result, and that it shows its screen on the device", () => {
  const label = (name, key) => treeOf(name, key).attrs["aria-label"];
  assert.equal(label("app-author-running", "step:2"), 'Step 2, act: tap "New note". done, the screen changed. Shows its screen on the device.');
  assert.equal(label("app-author-running", "step:4"), 'Step 4, act: type [typed] into "Title". done, the screen stayed. Shows its screen on the device.');
  // An observe step has no result of its own.
  assert.equal(label("app-author-running", "step:1"), "Step 1, observe: 2 elements seen. Shows its screen on the device.");
  assert.equal(label("app-replay-failed", "replay:1:3"), "Replay step 3 of 6. fail. Cause: app. Shows its screen on the device.");
  assert.equal(label("app-replay-failed", "replay:1:2"), "Replay step 2 of 6. pass. Shows its screen on the device.");
  // Every step row of every folder has one, and it begins with what the row is.
  for (const name of FOLDERS) {
    for (const tree of trees(name).filter((one) => one.tag === "button")) assert.match(tree.attrs["aria-label"], /^(Step \d+, [a-z]+: |Replay step \d+ of \d+).*Shows its screen on the device\.$/, `${name} ${tree.key}`);
  }
  // The fold is a button with its words; the two icon-and-word buttons of the header and the pill have their words too.
  assert.equal(words(one(treeOf("app-author-running", "thinking:3"), "fold")), "Thinking · 2 sentences");
});
