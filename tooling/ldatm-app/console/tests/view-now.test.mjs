// The "Running now" line's view and the connection's, read by Node with no build step: node --test tests/view-now.test.mjs
// The rows are the golden rows; the time is handed in.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { CONNECTION } from "../static/client.mjs";
import * as state from "../static/state.mjs";
import { band, now, pill, runName } from "../static/view-now.mjs";

const GOLDEN = new URL("../fixtures/golden/", import.meta.url);
const rowsOf = (name) => JSON.parse(readFileSync(new URL(`${name}.json`, GOLDEN), "utf8"));
const viewOf = (rows) => state.view(state.fold(state.initial("run"), rows.map((row, at) => ({ id: `s.${at + 1}`, event: "row", data: row }))));
const at = (text) => Date.parse(text);
const SECOND = 1000;

const words = (node) => node.children.map((child) => (typeof child === "string" ? child : words(child))).join("");
const part = (line, name) => line.children.find((child) => child.attrs.class === name) ?? null;
const icons = (node) => node.children.flatMap((child) => (typeof child === "string" ? [] : child.tag === "use" ? [child.attrs.href] : icons(child)));

/** The line as a test reads it: [classes, icon, label, sentence, time or null, the button's words or null]. */
function read(line) {
  const go = part(line, "now-go");
  return [line.attrs.class, icons(part(line, "now-icon")).join(" "), words(part(line, "now-label")), words(part(line, "now-sentence")),
    part(line, "now-time") && words(part(line, "now-time")), go && [go.tag, go.attrs.href, words(go)]];
}

test("AC-CN1.21 (ADR 0032): a running stage reads RUNNING NOW, with what the run is doing and the time running", () => {
  const line = now(viewOf(rowsOf("app-author-running")), at("2026-12-20T09:01:46.700Z"));
  assert.deepEqual(read(line), ["now is-running", "#i-dot", "RUNNING NOW", "Author is running, at device step 4.", "0:46", null]);
  assert.equal(line.tag, "div");
});

test("AC-CN1.21 (ADR 0032): an open wait reads NEEDS YOU, with what is asked, the time waiting, and Go to the form", () => {
  const line = now(viewOf(rowsOf("app-ask-open")), at("2026-12-20T09:01:09.600Z") + 134 * SECOND);
  assert.deepEqual(read(line), [
    "now is-needs", "#i-hand", "NEEDS YOU", 'Author waits for you: The agent asks about "New note" and "Welcome".', "waiting 2:14",
    ["a", "#needs-title", "Go to the form"],
  ]);
});

test("AC-CN1.17 (ADR 0032): a run with no new record for 120 seconds reads QUIET, and not running", () => {
  const line = now(viewOf(rowsOf("app-author-running")), at("2026-12-20T09:01:16.700Z") + 121 * SECOND);
  assert.deepEqual(read(line), ["now is-quiet", "#i-clock", "QUIET", "Quiet in Author: no new record for 2:01. The run may be slow, or it may have stopped.", "2:01", null]);
});

test("AC-CN1.21 (ADR 0032): a run that ended reads FINISHED, with the ending's own sentence, an icon for its kind, and how long the run took", () => {
  const wanted = { "app-pass": ["pass", "#i-check-circle"], "app-refused": ["refused", "#i-ban"], "app-failed-cap": ["failed", "#i-x-circle"],
    "app-replay-failed": ["failed", "#i-x-circle"], "app-infra": ["infra", "#i-plug-off"], "app-crashed": ["crashed", "#i-bolt"] };
  for (const [name, [kind, icon]] of Object.entries(wanted)) {
    const rows = rowsOf(name);
    const ending = rows.find((row) => row.kind === "ending");
    const [classes, drawn, label, sentence, time, go] = read(now(viewOf(rows), at("2027-01-01T00:00:00Z")));
    assert.deepEqual([classes, drawn, label, sentence, go], [`now is-${kind}`, icon, "FINISHED", ending.sentence, null], name);
    assert.match(time ?? "0:00", /^\d+:\d\d(:\d\d)?$/, name);
  }
  const stopped = [...rowsOf("app-infra").filter((row) => row.kind !== "ending"), { ...rowsOf("app-infra").find((row) => row.kind === "ending"), ending: "stopped", sentence: "You stopped the run in Author." }];
  assert.deepEqual(read(now(viewOf(stopped), 0)).slice(0, 4), ["now is-stopped", "#i-square", "FINISHED", "You stopped the run in Author."]);
});

test("AC-CN1.21 (ADR 0032): with no run, and between two stages, the line reads NOTHING RUNNING and gives no time", () => {
  assert.deepEqual(read(now(state.view(state.initial(null)), 0)), ["now is-idle", "#i-dots-circle", "NOTHING RUNNING", "No run is open.", null, null]);
  const between = read(now(viewOf(rowsOf("skill-path-authored").filter((row) => row.kind !== "ending")), 0));
  assert.deepEqual([between[0], between[2], between[4]], ["now is-idle", "NOTHING RUNNING", null]);
});

test("AC-CN5.16 (ADR 0032): each of the line's five states, and each ending kind, has an icon and a word", () => {
  const seen = new Set();
  for (const name of ["app-author-running", "app-ask-open", "app-pass", "app-refused", "app-failed-cap", "app-infra", "app-crashed", "intake-waiting", "walkthrough-needed"]) {
    const [classes, icon, label] = read(now(viewOf(rowsOf(name)), at("2026-12-20T09:01:20Z")));
    assert.match(icon, /^#i-[a-z-]+$/, name);
    assert.ok(label.length > 0, name);
    seen.add(classes);
  }
  assert.ok(seen.size >= 6);
});

test("AC-CN1.15 (ADR 0032): the connection reads Live, Reconnecting or No signal, each with an icon and a word, and No signal has its band", () => {
  const read3 = (name) => { const tree = pill(name); return [tree.attrs.class, icons(tree).join(" "), words(tree)]; };
  assert.deepEqual(CONNECTION.map(read3), [
    ["pill is-live", "#i-dot", "Live"], ["pill is-reconnecting", "#i-refresh", "Reconnecting"], ["pill is-none", "#i-signal-off", "No signal"],
  ]);
  assert.equal(band("live"), null);
  assert.equal(band("reconnecting"), null);
  const shown = band("none");
  assert.equal(shown.attrs.class, "band");
  assert.deepEqual(icons(shown), ["#i-signal-off"]);
  assert.equal(words(shown), "No signal. The page shows the last state it had and reconnects by itself. Nothing you send can arrive until then.");
});

test("AC-CN1.44 (ADR 0032): the top bar names the open run by its id, its app and its device, as the run's own files name them", () => {
  assert.equal(words(runName(viewOf(rowsOf("app-pass")))), "app-pass · Notes.app · iPhone 16 · ios 18.0");
  const droid = rowsOf("android-author-running").find((row) => row.kind === "run");
  assert.equal(words(runName(viewOf(rowsOf("android-author-running")))), ["android-author-running", droid.app, droid.device, `${droid.platform} ${droid.version}`].join(" · "));
  assert.equal(words(runName(state.view(state.initial(null)))), "No run open");
  assert.equal(words(runName(state.view(state.initial("run-7")))), "run-7");
});
