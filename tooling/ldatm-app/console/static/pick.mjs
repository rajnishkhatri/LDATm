// What a person set on the page (spec ldatm-console, AC-CN1.31, AC-CN1.36, AC-CN5.30; ADR 0032). Pure, and kept beside
// the reducer's state: a row that lands changes none of it, so a picked step holds until a person clears it.

/** The device panel's two modes (AC-CN1.29). */
export const MODES = ["saved", "live"];
const SIDES = ["before", "after"];

/**
 * A page nobody has touched. `picked` is the key of the step a person picked, or null while the panel follows the
 * newest; `side` is the Before or After a person chose, with the step it was chosen for; `open` holds the keys of
 * the thinking rows a person unfolded; `unread` the addresses of the pictures the browser couldn't load.
 */
export const start = () => ({ picked: null, side: null, mode: "saved", open: [], unread: [] });

/** A person picked a step: the panel shows its saved screen, and stops following the newest. */
export function pick(ui, key) {
  return { ...ui, picked: key, mode: "saved" };
}

/** "Follow newest", or Escape in the timeline: the panel follows the newest step again. */
export function clear(ui) {
  return ui.picked === null ? ui : { ...ui, picked: null };
}

/** A person chose Before or After, for this step. */
export function side(ui, key, to) {
  return SIDES.includes(to) ? { ...ui, side: { key, to } } : ui;
}

/** Which side of a step is shown: what a person chose for that step, and Before for every other (AC-CN1.31). */
export function sideOf(ui, key) {
  return ui.side !== null && ui.side.key === key ? ui.side.to : "before";
}

/** A person changed the mode. Switching to Live clears the pick (AC-CN1.36). */
export function mode(ui, to) {
  if (!MODES.includes(to)) return ui;
  return { ...ui, mode: to, picked: to === "live" ? null : ui.picked };
}

/** Fold or unfold one turn's thinking. */
export function fold(ui, key) {
  return { ...ui, open: ui.open.includes(key) ? ui.open.filter((one) => one !== key) : [...ui.open, key] };
}

/** The browser couldn't load the picture at this address: the panel shows the empty box in its place (AC-CN1.27). */
export function unread(ui, address) {
  return ui.unread.includes(address) ? ui : { ...ui, unread: [...ui.unread, address] };
}
