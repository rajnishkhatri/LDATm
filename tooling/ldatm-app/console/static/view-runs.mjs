// The run list (spec ldatm-console, AC-CN1.42 to 1.47, AC-CN5.16; DR-CN11, DR-CN12; ADR 0032). Pure functions from
// the page's view, the server's listing and what a person set on the list, to trees. The time is handed in.
//
// The list opens from the run's name in the top bar, as a dialog under it, and adds no column to the layout. The
// server orders the runs (run_list.py); the page groups them in that order. Every text of a run is a text.
import { span } from "./now.mjs";
import { NAMES } from "./state.mjs";
import { h, icon } from "./tree.mjs";
import { segmented } from "./view-device.mjs";
import { runName } from "./view-now.mjs";

// The board's words, where DR-CN11 names a filter box and gives none.
const FIND = "Find a run by id, app or device";
import { STATES } from "./view-strip.mjs";

/** The groups a person may show, and their words (DR-CN11). */
export const SHOWS = ["all", "needs_you", "going", "ended"];
const SHOW_WORDS = { all: "All", needs_you: "Needs you", going: "Going", ended: "Ended" };
/** The groups in the server's order, each with its icon and its word (AC-CN1.45, AC-CN5.16). */
const GROUPS = {
  needs_you: { word: "Needs you", icon: "person" },
  going: { word: "Going", icon: "spin" },
  ended: { word: "Ended", icon: "check-circle" },
  unreadable: { word: "Can't be read", icon: "alert" },
};
const UNREADABLE = { word: "can't be read", icon: "alert", tone: "unreadable" };

const said = (text) => (typeof text === "string" && text !== "" ? text : null);

/** What a person set on the list: whether it is open, what the box holds, and which group is shown. */
export const closed = () => ({ open: false, filter: "", show: "all" });
export const toggle = (list) => ({ ...list, open: !list.open });
export const close = (list) => ({ ...list, open: false });
export const filtered = (list, filter) => ({ ...list, filter: String(filter) });
export const showing = (list, show) => (SHOWS.includes(show) ? { ...list, show } : list);

/** The runs of the server's listing, or none while there is none. */
export function runsOf(listing) {
  return Array.isArray(listing?.runs) ? listing.runs.filter((line) => line !== null && typeof line === "object" && typeof line.run_id === "string") : [];
}

/** AC-CN1.47: how many runs other than the open one need a person. */
export function othersWaiting(listing, openId) {
  return runsOf(listing).filter((line) => line.needs_you === true && line.run_id !== openId).length;
}

/** The top bar's run name: a button that opens the list, and the count beside it (AC-CN1.43, AC-CN1.47). */
export function runButton(view, listing, list) {
  const count = othersWaiting(listing, view.id);
  return [
    h("button", { key: "name", class: "run-button", type: "button", "data-do": "runs", "aria-expanded": list.open ? "true" : "false", "aria-haspopup": "dialog" }, runName(view), icon("chevron")),
    count === 0 ? null : h("span", { key: "count", class: "run-count" }, icon("hand"), count === 1 ? "1 other needs you" : `${count} others need you`),
  ].filter(Boolean);
}

/** Whether a run's id, app or device holds what the box holds, case aside (AC-CN1.45). */
export function matches(line, filter) {
  const looked = String(filter).trim().toLowerCase();
  return looked === "" || [line.run_id, line.app, line.device].some((part) => typeof part === "string" && part.toLowerCase().includes(looked));
}

/** "started 2026-12-20 09:01 UTC", or nothing when the run's files give no time. */
function started(at) {
  const ms = Date.parse(at ?? "");
  return Number.isFinite(ms) ? `started ${new Date(ms).toISOString().slice(0, 16).replace("T", " ")} UTC` : null;
}

/**
 * One run: a button that opens it, with its state's icon and words (AC-CN1.44). The open run is marked "Open now".
 * An ended run's line carries its ending's sentence, shown unchanged under the line (AC-CN5.9).
 */
function runRow(line, openId, nowMs) {
  const here = line.run_id === openId;
  const drawn = line.unreadable === true ? UNREADABLE : STATES[line.state] ?? STATES.waiting;
  const where = line.unreadable === true ? drawn.word : [NAMES[line.stage] ?? said(line.stage), drawn.word].filter(Boolean).join(" · ");
  const since = Date.parse(line.waiting_since ?? "");
  const known = line.unreadable === true ? [] : [
    said(line.app) && h("span", { key: "app", class: "run-app" }, line.app),
    [line.platform, line.device, line.version].some(said) ? h("span", { key: "device", class: "run-device" }, [line.platform, line.device, line.version].filter(said).join(" · ")) : null,
  ];
  const when = line.unreadable === true ? null : started(line.started_at);
  const sentence = line.unreadable === true || line.group !== "ended" ? null : said(line.sentence);
  return h(
    "li",
    { key: line.run_id, class: `run-row is-${drawn.tone}` },
    h(
      "button",
      { class: "run-open", type: "button", "data-do": "open", "data-key": line.run_id, "aria-current": here ? "true" : null },
      icon(drawn.icon),
      h("span", { key: "id", class: "run-id" }, line.run_id),
      ...known,
      h("span", { key: "state", class: "run-state" }, where),
      when === null ? null : h("span", { key: "started", class: "run-started" }, when),
      line.needs_you === true && Number.isFinite(since) ? h("span", { key: "waiting", class: "run-waiting" }, `waiting ${span(Math.max(0, nowMs - since))}`) : null,
      here ? h("span", { key: "here", class: "run-here" }, "Open now") : null,
      sentence === null ? null : h("span", { key: "sentence", class: "run-sentence" }, sentence),
    ),
  );
}

/** A count beside a word, as the list's control and its group titles show it. */
const counted = (word, count) => [word, " ", h("span", { key: "count", class: "run-n" }, String(count))];

/**
 * The list: the box, the control for the groups, then the groups, and `foot` under them, where the attention
 * controls are (DR-CN11); null while it is closed (AC-CN1.43, AC-CN1.45).
 */
export function runList(view, listing, list, nowMs, foot = null) {
  if (!list.open) return null;
  const every = runsOf(listing);
  const kept = every.filter((line) => matches(line, list.filter));
  const shown = list.show === "all" ? kept : kept.filter((line) => line.group === list.show);
  const count = (show) => (show === "all" ? kept.length : kept.filter((line) => line.group === show).length);
  const control = segmented("Show", "show", SHOWS.map((show) => [show, null, counted(SHOW_WORDS[show], count(show))]), list.show);
  const groups = Object.keys(GROUPS)
    .map((group) => [group, shown.filter((line) => line.group === group)])
    .filter(([, lines]) => lines.length > 0)
    .map(([group, lines]) => h(
      "div",
      { key: group, class: "run-group" },
      h("h3", { class: "run-group-title" }, icon(GROUPS[group].icon), counted(GROUPS[group].word, lines.length)),
      h("ul", { class: "run-rows" }, lines.map((line) => runRow(line, view.id, nowMs))),
    ));
  return h(
    "div",
    { key: "list", class: "run-list", role: "dialog", "aria-label": "Runs" },
    h("div", { key: "head", class: "run-list-head" },
      h("input", { key: "filter", class: "run-filter", type: "search", value: list.filter, "aria-label": FIND, placeholder: FIND }),
      control,
      // Under 760 px the list is the whole page and hides the run's name; a phone has no Escape key.
      h("button", { key: "close", class: "run-close", type: "button", "data-do": "close" }, icon("x"), "Close")),
    groups.length > 0 ? h("div", { key: "groups", class: "run-groups" }, groups) : h("p", { key: "none", class: "run-none" }, every.length === 0 ? "No runs yet." : "No run matches the filter."),
    foot === null ? null : h("div", { key: "foot", class: "run-list-foot" }, foot),
  );
}
