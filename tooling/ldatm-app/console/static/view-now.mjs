// The "Running now" line, and the connection as the page shows it (spec ldatm-console, AC-CN1.15, 1.17, 1.21, AC-CN5.16; DR-CN11; ADR 0032).
// Pure functions from the page's view to trees. The time is handed in; nothing here reads a clock or touches the page.
// Until the run list's view is built, the run's name in the top bar is drawn here too.
import { runningNow, span } from "./now.mjs";
import { h, icon } from "./tree.mjs";

/** DR-CN11's labels for the line's states. Each state has an icon and a word (AC-CN5.16). */
const LINES = {
  idle: { label: "NOTHING RUNNING", icon: "dots-circle", tone: "idle" },
  running: { label: "RUNNING NOW", icon: "dot", tone: "running" },
  needs_you: { label: "NEEDS YOU", icon: "hand", tone: "needs" },
  quiet: { label: "QUIET", icon: "clock", tone: "quiet" },
  finished: { label: "FINISHED", icon: "alert", tone: "finished" },
};
/** A finished line takes its icon and its tone from the ending's kind (DR-CN5). */
const ENDINGS = {
  pass: { icon: "check-circle", tone: "pass" },
  refused: { icon: "ban", tone: "refused" },
  failed: { icon: "x-circle", tone: "failed" },
  infra: { icon: "plug-off", tone: "infra" },
  crashed: { icon: "bolt", tone: "crashed" },
  stopped: { icon: "square", tone: "stopped" },
};
/** DR-CN11: the connection as a dot and "Live", a dashed pill "Reconnecting", or an error pill "No signal". */
const PILLS = {
  live: { word: "Live", icon: "dot" },
  reconnecting: { word: "Reconnecting", icon: "refresh" },
  none: { word: "No signal", icon: "signal-off" },
};
const NEEDS_TITLE = "#needs-title";

/** AC-CN1.21: the line, in one of its five states, with the time running or waiting on the right. */
export function now(view, nowMs) {
  const line = runningNow(view.rows, nowMs);
  const ending = line.state === "finished" && Object.hasOwn(ENDINGS, view.ending?.ending) ? ENDINGS[view.ending.ending] : {};
  const drawn = { ...LINES[line.state], ...ending };
  const time = line.ms === null ? null : line.state === "needs_you" ? `waiting ${span(line.ms)}` : span(line.ms);
  return h(
    "div",
    { class: `now is-${drawn.tone}` },
    h("span", { class: "now-icon" }, icon(drawn.icon)),
    h("span", { class: "now-label" }, drawn.label),
    h("p", { class: "now-sentence" }, line.sentence),
    time === null ? null : h("span", { key: "time", class: "now-time" }, time),
    // A link inside the page: it moves the focus to the Needs you region, as the skip link does.
    line.state === "needs_you" ? h("a", { key: "go", class: "now-go", href: NEEDS_TITLE }, icon("arrow-down"), "Go to the form") : null,
  );
}

/** The connection's indicator in the top bar. */
export function pill(connection) {
  const drawn = PILLS[connection];
  return h("span", { class: `pill is-${connection}` }, icon(drawn.icon), drawn.word);
}

/** DR-CN11: the "No signal" band under "Running now", or nothing while there is a signal. */
export function band(connection) {
  if (connection !== "none") return null;
  return h(
    "p",
    { class: "band" },
    icon("signal-off"),
    h("span", {}, h("strong", {}, "No signal."), " The page shows the last state it had and reconnects by itself. Nothing you send can arrive until then."),
  );
}

/** The open run in the top bar: its id, its app and its device, as the run's own files name them. */
export function runName(view) {
  const run = view.run;
  if (run === null) return h("span", {}, view.id ?? "No run open");
  const system = [run.platform, run.version].filter((part) => typeof part === "string" && part !== "").join(" ");
  const parts = [run.run_id ?? view.id, run.app, run.device, system].filter((part) => typeof part === "string" && part !== "");
  return h("span", {}, parts.join(" · "));
}
