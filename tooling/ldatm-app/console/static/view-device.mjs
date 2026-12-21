// The device panel (spec ldatm-console, AC-CN1.27, AC-CN1.29 to 1.32, AC-CN1.36, AC-CN5.11, AC-CN5.26; DR-CN11, DR-CN12;
// ADR 0032). Pure functions from the page's view and what a person set to trees.
//
// A picture's address is always the console's own screen route, built here from the run's id and the name a row
// gives; a row's text is never an address. A step with no screen to show gets the empty box and never another
// step's picture. Which kind of device a run uses is a label of the run's own words: nothing here depends on it.
import { PERCENT } from "./limits.mjs";
import { MODES, sideOf } from "./pick.mjs";
import { h, icon } from "./tree.mjs";
import { stepName } from "./view-timeline.mjs";

/** A run's id and a saved screen's name, as the server takes them. A name is under the run's `sources/`. */
const RUN = /^[A-Za-z0-9._-]+$/;
const SCREEN = /^sources\/([A-Za-z0-9][A-Za-z0-9_.-]*\.png)$/;
const DOTS = new Set([".", ".."]);
const GESTURE = /^[a-z_]+(?= |$)/;
const BOX = ["left", "top", "width", "height"];
const FULL = BOX.length;
const NOTHING = "Nothing seen yet";
const UNREAD = "This step's screen can't be read";
const MODE_WORDS = { live: ["live", "Live"], saved: ["camera", "What the agent saw"] };

const said = (text) => (typeof text === "string" && text !== "" ? text : null);
const upper = (text) => text.charAt(0).toUpperCase() + text.slice(1);
const joined = (parts) => parts.filter((part) => part !== null).join(" · ");

/** The console's own address of a run's saved screen, from the name a row gives; null when either is not one the server takes. */
export function screenOf(run, name) {
  if (typeof run !== "string" || !RUN.test(run) || DOTS.has(run) || typeof name !== "string") return null;
  const found = SCREEN.exec(name);
  return found === null ? null : `/api/runs/${run}/screen/${found[1]}`;
}

const isStep = (row) => row.kind === "step" || row.kind === "replay";

/**
 * AC-CN1.29: the step whose screen the panel shows: the one a person picked, while its row is there; else the
 * newest device step, or the newest replay step that names a screen. Null while the run has none.
 */
export function shownRow(view, ui) {
  const picked = ui.picked === null ? undefined : view.rows.find((row) => row.key === ui.picked && isStep(row));
  if (picked !== undefined) return picked;
  return view.rows.filter((row) => row.kind === "step" || (row.kind === "replay" && said(row.screen) !== null)).at(-1) ?? null;
}

/** DR-CN11: the header's label: the device in the run's own words. A label and not a control. */
export function label(view) {
  const run = view.run;
  if (run === null) return [];
  const words = joined([said(run.device), said(run.version)]);
  return [said(run.platform) === null ? null : h("span", { key: "kind", class: "tag" }, run.platform), words === "" ? null : h("span", { key: "words", class: "device-words" }, words)].filter(Boolean);
}

/** A named group of buttons, each saying whether it is pressed (DR-CN12). `options` are [key, icon or null, words]. */
export function segmented(name, intent, options, pressed) {
  return h(
    "div",
    { key: intent, class: "seg", role: "group", "aria-label": name },
    options.map(([key, drawing, words]) => h("button", { key, class: "seg-button", type: "button", "data-do": intent, "data-key": key, "aria-pressed": key === pressed ? "true" : "false" },
      drawing === null ? null : icon(drawing), words)),
  );
}

const emptyBox = (title, why = null) => h("div", { key: "empty", class: "empty" }, h("span", { class: "empty-title" }, title), why === null ? null : h("span", { class: "empty-why" }, why));

/** AC-CN1.30: a marker's box, when the row has one: four percentages of the picture, and nothing else. */
function boxOf(row) {
  const box = row.box;
  if (box === null || typeof box !== "object" || Array.isArray(box) || Object.keys(box).length !== FULL) return null;
  const inside = BOX.every((side) => typeof box[side] === "number" && box[side] >= 0 && box[side] <= PERCENT);
  return inside ? Object.fromEntries(BOX.map((side) => [side, box[side]])) : null;
}

/** DR-CN12: "What the agent saw at step 4, before the tap." */
function altOf(row, side) {
  if (row.kind === "replay") return `The screen at ${stepName(row)}.`;
  if (row.verb !== "act") return `What the agent saw at ${stepName(row)}.`;
  const gesture = GESTURE.exec(row.detail ?? "");
  return `What the agent saw at ${stepName(row)}, ${side} the ${gesture === null ? "act" : gesture[0].replaceAll("_", " ")}.`;
}

/** What stands in the frame for one side of a step: its picture with its marker, or the empty box that says why not. */
function shot(view, ui, row, side) {
  const name = row.kind === "replay" ? row.screen : row[side];
  const missing = Array.isArray(row.missing) && row.missing.includes(side);
  // An act's next screen that no row names yet has not been seen. Every other absent screen can't be read.
  if (name === null && side === "after" && !missing) return emptyBox(NOTHING);
  const address = screenOf(view.id, name);
  if (address === null || missing || ui.unread.includes(address)) return emptyBox(UNREAD);
  const box = side === "before" && row.verb === "act" ? boxOf(row) : null;
  return h(
    "div",
    { key: "shot", class: "shot" },
    h("img", { key: address, class: "shot-picture", src: address, alt: altOf(row, side) }),
    box === null ? null : h("span", { class: "marker", role: "img", "aria-label": `Marker 1: ${row.target?.text ?? ""}`, style: box }),
  );
}

/** DR-CN11: the caption under the frame: the step, "Before:" or "After:" and the step's words, then the result and the settle time. */
function caption(row, side) {
  const step = h("span", { class: "cap-step" }, upper(stepName(row)));
  if (row.kind === "replay") {
    const result = joined([said(row.result) ?? "no result", said(row.cause) && `cause: ${row.cause}`]);
    return h("figcaption", { key: "caption", class: "caption" }, step, said(row.words) === null ? null : h("span", { class: "cap-words" }, row.words), h("span", { class: "cap-result" }, result));
  }
  const words = row.verb === "act" ? `${upper(side)}: ${row.detail ?? ""}` : joined([said(row.verb), said(row.detail)]);
  const result = joined([said(row.result), Number.isFinite(row.settle_s) ? `settled in ${row.settle_s} s` : null]);
  return h("figcaption", { key: "caption", class: "caption" }, step, h("span", { class: "cap-words" }, words), result === "" ? null : h("span", { class: "cap-result" }, result));
}

/** The saved screen of one step: Before and After for an act, the frame with its camera badge, the caption. */
function saved(view, ui) {
  const row = shownRow(view, ui);
  if (row === null) return [h("figure", { key: "frame", class: "frame is-saved" }, emptyBox(NOTHING))];
  const act = row.kind === "step" && row.verb === "act";
  const side = act ? sideOf(ui, row.key) : "before";
  return [
    act ? segmented("Before or after", "side", [["before", null, "Before"], ["after", null, "After"]], side) : null,
    h("figure", { key: "frame", class: "frame is-saved" }, h("span", { key: "badge", class: "badge" }, icon("camera"), upper(stepName(row))), shot(view, ui, row, side), caption(row, side)),
  ];
}

const LOOKING = "Looking for the device's screen";
const NO_REASON = "The console gave no reason.";

/** The console's own address of a run's live screen; null when the run's id is not one the server takes. */
export function liveOf(run) {
  return typeof run === "string" && RUN.test(run) && !DOTS.has(run) ? `/api/runs/${run}/live` : null;
}

/**
 * Live (AC-CN1.28, AC-CN1.33): the frame and its badge, and in it the live picture when the device view answered
 * "stream"; else "No live screen" with the reason the adapter gave, as text. `answer` is null while it is asked.
 * The picture is view only: it is no control, so a click or a key on it does nothing.
 */
function live(view, answer) {
  const address = answer?.mode === "stream" ? liveOf(view.id) : null;
  const inside = answer === null ? emptyBox(LOOKING)
    : address !== null ? h("div", { key: "shot", class: "shot" }, h("img", { key: address, class: "shot-picture", src: address, alt: "The device's screen, live." }))
      : emptyBox("No live screen", said(answer?.mode === "none" ? answer.reason : null) ?? NO_REASON);
  return [h("figure", { key: "frame", class: "frame is-live", "aria-label": "Live device screen, view only." }, h("span", { key: "badge", class: "badge" }, icon("live"), "LIVE · View only"), inside)];
}

/** The device panel's body: the mode, then what the mode shows. */
export function device(view, ui, answer = null) {
  const mode = segmented("Screen", "mode", [...MODES].reverse().map((key) => [key, ...MODE_WORDS[key]]), ui.mode);
  return [mode, ...(ui.mode === "live" ? live(view, answer) : saved(view, ui))].filter(Boolean);
}
