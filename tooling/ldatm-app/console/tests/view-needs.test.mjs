// The Needs you panel's view, read by Node with no build step: node --test tests/view-needs.test.mjs
// A view is a pure function from the page's state to trees of plain objects; the rows are the golden rows.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";

import { all, classed, icons, one, words } from "./read_tree.mjs";
import * as state from "../static/state.mjs";
import { runningNow } from "../static/now.mjs";
import { formLink, needs } from "../static/view-needs.mjs";
import { strip } from "../static/view-strip.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const FOLDERS = readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).map((name) => name.slice(0, -".json".length)).sort();
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const viewOf = (rows, id) => state.view(state.fold(state.initial(id), rows.map((row, at) => ({ id: `s.${at + 1}`, event: "row", data: row }))));
const viewOfRun = (name) => viewOf(rowsOf(name), name);
const changed = (name, key, fields) => viewOf(rowsOf(name).map((row) => (row.key === key ? { ...row, ...fields } : row)), name);
const links = (trees) => [trees].flat(Infinity).flatMap(all).filter((node) => node.tag === "a");
const ASK = "wait:ask:ask-0001:1";
const ASKED_AT = Date.parse("2026-12-20T09:01:09.600Z");
const NOW = ASKED_AT + 134 * 1000;

test("AC-CN1.38 (ADR 0032): a form whose listener is gone shows no link, and the panel says the form isn't being served", () => {
  const made = needs(changed("app-ask-open", ASK, { served: false }), NOW);
  assert.deepEqual(links(made), []);
  assert.equal(words(one(made, "need-note")), "The form isn't being served, so there is no link to it.");
  // What is asked is still there: only the link is gone.
  assert.equal(words(one(made, "need-asked")), 'The agent asks about "New note" and "Welcome".');
  // A wait whose files give no address this page opens is the same.
  assert.deepEqual(links(needs(changed("app-ask-open", ASK, { address: null, served: true }), NOW)), []);
});

test("AC-CN1.39 (ADR 0032): an open wait shows the needs-you header, its stage and kind, what is asked, how long it has waited, and one link, Open the form, in a new tab", () => {
  const made = needs(viewOfRun("app-ask-open"), NOW);
  assert.equal(words(one(made, "needs-head")), "Needs you now");
  assert.deepEqual(icons(one(made, "needs-head")), ["hand"]);
  assert.ok(one(made, "needs-open") !== null, "the panel's ring");
  assert.equal(words(one(made, "need-what")), "Author · Question");
  assert.equal(words(one(made, "need-asked")), 'The agent asks about "New note" and "Welcome".');
  assert.equal(words(one(made, "need-time")), "waiting 2:14");
  assert.deepEqual(links(made).map((node) => [node.attrs.href, node.attrs.target, node.attrs.rel, words(node)]), [
    ["http://127.0.0.1:49301/", "_blank", "noopener noreferrer", "Open the form"],
  ]);
  assert.equal(one(made, "need-note"), null);
  // Each kind of wait the projection makes has its own words.
  const kinds = { "app-review-open": "Author · Review", "intake-waiting": "Intake · Approval", "retry-waiting": "Intake · Retry or stop", "walkthrough-needed": "Resolve · Walkthrough", "skill-path-ask-open": "Author · Question" };
  for (const [name, said] of Object.entries(kinds)) assert.equal(words(one(needs(viewOfRun(name), NOW), "need-what")), said, name);
  // A wait with no time it opened shows none.
  assert.equal(one(needs(viewOfRun("intake-waiting"), NOW), "need-time"), null);
});

test("AC-CN1.37 (ADR 0032): a form's address is checked against this Mac's pattern before a link is drawn", () => {
  for (const good of ["http://127.0.0.1:49301/", "http://localhost:1/", "http://127.0.0.1:65535/"]) assert.equal(formLink(good), good);
  for (const bad of ["http://127.0.0.1:49301", "http://127.0.0.1:49301/form", "https://127.0.0.1:49301/", "http://127.0.0.1.example.test:80/", "http://127.0.0.1@example.test:80/",
    "http://example.test:49301/", "javascript:alert(1)//127.0.0.1:1/", "//127.0.0.1:49301/", "http://127.0.0.1:/", "http://127.0.0.1:123456/", "http://[::1]:49301/", null, 49301, ""]) {
    assert.equal(formLink(bad), null, String(bad));
    assert.deepEqual(links(needs(changed("app-ask-open", ASK, { address: bad, served: true }), NOW)), [], String(bad));
  }
});

test("AC-CN1.40 (ADR 0032): while no wait is open, the panel reads Nothing needs you right now, and says it turns amber when something does", () => {
  for (const name of ["app-pass", "app-author-running", "app-ask-answered"]) {
    const made = needs(viewOfRun(name), NOW);
    assert.equal(words(one(made, "needs-empty-title")), "Nothing needs you right now.", name);
    assert.equal(words(one(made, "needs-empty-why")), "This panel turns amber when a run needs you.", name);
    assert.deepEqual([links(made), one(made, "needs-head")], [[], null], name);
  }
  // An approval answered while its stage still reads needs_you: since the owner's decision of 2026-12-21 (CNR4) the
  // panel says the answer is saved, with no link and no needs-you header, in place of "Nothing needs you right now.".
  const answered = needs(changed("intake-waiting", "wait:approval:glance:1", { state: "answered" }), NOW);
  assert.equal(words(answered), "Your answer is saved. The run goes on when whatever started it resumes it.");
  assert.deepEqual([links(answered), one(answered, "needs-head")], [[], null]);
  assert.equal(words(one(needs(state.view(state.initial(null)), NOW), "needs-empty-title")), "Nothing needs you right now.");
});

test("AC-CN1.40 (ADR 0032; CNR4, decided 2026-12-21): while a stage needs a person and its newest wait is answered, the panel says the answer is saved, with no link; the chip and the Running now line stay needs-you", () => {
  const SAVED = "Your answer is saved. The run goes on when whatever started it resumes it.";
  // An ask answered three times, and a run that was never resumed: its Author stage still reads needs_you.
  const view = changed("app-ask-answered", "stage:author", { state: "needs_you" });
  assert.equal(view.waits.length, 0, "no wait is open");
  const made = needs(view, NOW);
  assert.equal(words(made), SAVED);
  assert.deepEqual([links(made), one(made, "needs-head"), one(made, "needs-open"), one(made, "needs-empty-why")], [[], null, null, null]);
  assert.ok(one(made, "needs-saved") !== null);
  assert.ok(classed(strip(view), "is-needs").length > 0, "the chip stays needs-you");
  assert.equal(runningNow(view.rows, NOW).state, "needs_you", "the Running now line stays needs-you");
  // The newest wait of the stage decides: an older answered wait under an open one shows the open one.
  const open = viewOf(rowsOf("app-ask-answered").map((row) => (row.key === "stage:author" ? { ...row, state: "needs_you" } : row.key === "wait:ask:ask-0001:3" ? { ...row, state: "open", served: true, address: "http://127.0.0.1:49301/" } : row)), "app-ask-answered");
  assert.equal(words(one(needs(open, NOW), "needs-head")), "Needs you now");
  // A stage that needs a person with no wait of its own, and an answered wait in a stage that is running, read as before.
  for (const other of [changed("app-author-running", "stage:author", { state: "needs_you" }), viewOfRun("app-ask-answered")]) {
    assert.equal(words(one(needs(other, NOW), "needs-empty-title")), "Nothing needs you right now.");
  }
});

test("AC-CN1.39 (ADR 0032): the stage chip, the Running now line and the panel turn to the needs-you state together, for every golden file", () => {
  for (const name of FOLDERS) {
    const view = viewOfRun(name);
    const panel = one(needs(view, NOW), "needs-open") !== null;
    const line = runningNow(view.rows, NOW).state === "needs_you";
    const chip = classed(strip(view), "is-needs").length > 0;
    assert.deepEqual([panel, chip], [line, line], name);
  }
});

test("AC-CN1.39 (ADR 0032): two open waits are both shown, the newest first, each with its own link", () => {
  const rows = rowsOf("app-ask-open");
  const wait = rows.find((row) => row.key === ASK);
  const second = { ...wait, key: "wait:ask:ask-0001:2", turn: 2, order: [wait.order[0] + 60, wait.order[1], 2], opened_at: "2026-12-20T09:02:09.600Z", asked: "Which one?", address: "http://localhost:49302/" };
  const made = needs(viewOf([...rows, second], "app-ask-open"), NOW);
  assert.deepEqual(classed(made, "need-asked").map(words), ["Which one?", 'The agent asks about "New note" and "Welcome".']);
  assert.deepEqual(links(made).map((node) => node.attrs.href), ["http://localhost:49302/", "http://127.0.0.1:49301/"]);
  assert.equal(classed(made, "needs-head").length, 1);
});

test("AC-CN1.41 (ADR 0032): the panel sends nothing: it draws no button, no form and no intent, only the link to the form", () => {
  for (const name of FOLDERS) {
    for (const node of [needs(viewOfRun(name), NOW)].flat(Infinity).flatMap(all)) {
      assert.ok(!["button", "form", "input", "textarea", "select"].includes(node.tag), `${name}: ${node.tag}`);
      assert.equal(node.attrs?.["data-do"], undefined, name);
    }
  }
});
