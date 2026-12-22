// The page's signals that a run needs a person, read by Node with no build step: node --test tests/attention.test.mjs
// No browser: the page's local store, the notification interface and the sound interface are stand-ins written here.
import assert from "node:assert/strict";
import test from "node:test";

import { all, icons, words } from "./read_tree.mjs";
import * as attention from "../static/attention.mjs";
import { SIGNALLED_KEPT } from "../static/limits.mjs";
import { sounds, store } from "./stand_in_browser.mjs";

const line = (run_id, waits) => ({ run_id, needs_you: waits.length > 0, waits: waits.map(([key, kind]) => ({ key, kind, since: null })) });
const LISTING = { runs: [line("run-a", [["wait:ask:ask-0001:1", "ask"]]), line("run-b", [["wait:approval:glance:1", "approval"]]), line("run-c", [])] };
const NO_VIEW = { id: null, waits: [] };

test("AC-CN1.53 (ADR 0032): a reload doesn't signal again: the ids of waits already signalled are kept in the page's own store", () => {
  const kept = store();
  const first = attention.fresh(attention.read(kept), attention.waitsOf(LISTING, NO_VIEW));
  assert.deepEqual(first.fresh.map((wait) => wait.id), ["run-a wait:ask:ask-0001:1", "run-b wait:approval:glance:1"]);
  attention.write(kept, first.settings);
  // The page is loaded again, or opened in a second tab: the same waits are not signalled again.
  const again = attention.fresh(attention.read(kept), attention.waitsOf(LISTING, NO_VIEW));
  assert.deepEqual(again.fresh, []);
  // A new wait is.
  const more = { runs: [...LISTING.runs, line("run-d", [["wait:review:review:1", "review"]])] };
  assert.deepEqual(attention.fresh(attention.read(kept), attention.waitsOf(more, NO_VIEW)).fresh.map((wait) => wait.id), ["run-d wait:review:review:1"]);
});

test("AC-CN1.53 (ADR 0032): the store keeps the newest 200 ids, and a store that can't be read is a store with nothing in it", () => {
  let settings = attention.read(store());
  for (let n = 0; n < SIGNALLED_KEPT + 50; n += 1) settings = attention.fresh(settings, [{ id: `run wait:${n}`, run: "run", kind: "ask" }]).settings;
  assert.equal(settings.signalled.length, SIGNALLED_KEPT);
  assert.equal(settings.signalled.at(-1), `run wait:${SIGNALLED_KEPT + 49}`);
  assert.ok(!settings.signalled.includes("run wait:0"));
  for (const text of ["not json", "[]", "null", '{"signalled": "x", "sound": "yes"}', '{"signalled": [1, null, "ok"]}']) {
    const read = attention.read(store({ [attention.STORE]: text }));
    assert.deepEqual([read.sound, read.notify], [false, false], text);
    assert.ok(read.signalled.every((id) => typeof id === "string"), text);
  }
  assert.deepEqual(attention.read(undefined), { sound: false, notify: false, signalled: [] });
  // What the store holds: the two settings and the ids, and nothing of a run but a wait's id.
  const kept = store();
  attention.write(kept, { sound: true, notify: false, signalled: ["run-a wait:ask:ask-0001:1"] });
  assert.deepEqual(JSON.parse(kept.items.get(attention.STORE)), { sound: true, notify: false, signalled: ["run-a wait:ask:ask-0001:1"] });
});

test("AC-CN1.49 (ADR 0032): while a wait is open in any listed run, the tab's title starts with ● Needs you", () => {
  assert.equal(attention.title(attention.waitsOf(LISTING, NO_VIEW)), "● Needs you · LDATm console");
  assert.equal(attention.title([]), "LDATm console");
  // The open run's own waits count as soon as its rows say so, before the list is asked again; one wait counts once.
  const view = { id: "run-c", waits: [{ key: "wait:ask:ask-0002:1", wait: "ask", stage: "author" }] };
  assert.deepEqual(attention.waitsOf({ runs: [line("run-c", [])] }, view).map((wait) => wait.id), ["run-c wait:ask:ask-0002:1"]);
  assert.equal(attention.waitsOf({ runs: [line("run-c", [["wait:ask:ask-0002:1", "ask"]])] }, view).length, 1);
  assert.deepEqual(attention.waitsOf(null, NO_VIEW), []);
});

test("AC-CN1.51 (ADR 0032): a notification names the run and the kind of wait, and holds no question, no test prose and no screen text", () => {
  const view = { id: "run-a", waits: [{ key: "wait:ask:ask-0001:1", wait: "ask", stage: "author", asked: "Is the private thing on the screen the button?" }] };
  const [wait] = attention.waitsOf({ runs: [] }, view);
  assert.deepEqual(attention.notice(wait), { title: "A run needs you", body: "run-a: Question", tag: "run-a wait:ask:ask-0001:1" });
  for (const [kind, said] of [["approval", "Approval"], ["review", "Review"], ["retry_choice", "Retry or stop"], ["walkthrough_needed", "Walkthrough"], ["something", "A wait"]]) {
    assert.equal(attention.notice({ id: "x", run: "run-b", kind }).body, `run-b: ${said}`);
  }
  assert.ok(!JSON.stringify(attention.notice(wait)).includes("private"));
});

test("AC-CN1.50 (ADR 0032): the tone is made in the page, one short note, with no sound file", () => {
  const audio = sounds();
  const context = attention.tone(audio.AudioContext);
  assert.equal(context, audio.made[0]);
  assert.equal(audio.tones(), 1);
  assert.equal(audio.made.length, 1);
  assert.ok(audio.made[0].notes[0].frequency.value > 0);
  // A second tone uses the same sound interface.
  assert.equal(attention.tone(audio.AudioContext, context), context);
  assert.deepEqual([audio.made.length, audio.tones()], [1, 2]);
  // A browser with no sound interface: no tone, and nothing fails.
  assert.equal(attention.tone(undefined), null);
  assert.equal(attention.ready(undefined), null);
});

test("AC-CN1.48 (ADR 0032): the two switches say their state in words; with no notification interface, or one refused, the control says so", () => {
  const settings = { sound: false, notify: false, signalled: [] };
  const drawn = (with_, permission) => attention.controls(with_, permission);
  const switches = (trees) => [trees].flat(Infinity).flatMap(all).filter((node) => node.attrs?.role === "switch");
  const [sound, notify] = switches(drawn(settings, "default"));
  assert.deepEqual([sound.tag, sound.attrs["data-do"], sound.attrs["aria-checked"], words(sound)], ["button", "sound", "false", "Sound when a run needs youOff"]);
  assert.deepEqual([notify.attrs["data-do"], notify.attrs["aria-checked"], words(notify)], ["notify", "false", "Notify me when a run needs youOff"]);
  const on = switches(drawn({ ...settings, sound: true, notify: true }, "granted"));
  assert.deepEqual(on.map((node) => [node.attrs["aria-checked"], words(node).endsWith("On")]), [["true", true], ["true", true]]);
  // Turned on, but the browser hasn't said yes yet: still off, in words.
  assert.equal(switches(drawn({ ...settings, notify: true }, "default"))[1].attrs["aria-checked"], "false");
  for (const [permission, said] of [["denied", "The browser blocks notifications for this page."], ["missing", "This browser can't show notifications."]]) {
    const trees = drawn({ ...settings, notify: true }, permission);
    const notifySwitch = switches(trees)[1];
    assert.deepEqual([notifySwitch.attrs.disabled, notifySwitch.attrs["aria-checked"]], [true, "false"], permission);
    assert.ok(words(trees).includes(said), permission);
    // The sound switch still works.
    assert.equal(switches(trees)[0].attrs.disabled ?? false, false);
  }
  assert.deepEqual(icons(drawn(settings, "denied")), ["alert"], "the note has an icon and words, as every state does (AC-CN5.16)");
});
