// The page's keys (spec ldatm-console, AC-CN5.22; DR-CN12; ADR 0032). Pure: it is told the key and where the focus
// is, and says what the page does, or null. The page has the keys of DR-CN12 and no other, and none of them acts
// while the focus is in a text box.

/** Each key of DR-CN12 as the browser names it, with what it does. `N` is taken in either case. */
const ANYWHERE = { n: "needs" };
const IN_TIMELINE = { End: "latest", Home: "first", Escape: "clear", ArrowUp: "up", ArrowDown: "down" };
const ON_ROW = { Enter: "show" };
const IN_SEGMENTED = { ArrowLeft: "left", ArrowRight: "right" };
const IN_RUNS = { Escape: "close", ArrowUp: "previous", ArrowDown: "next" };
const ON_RUN = { Enter: "open" };

/** The page's keys, each once: a key may act in more than one place. */
export const KEYS = [...new Set([ANYWHERE, IN_TIMELINE, ON_ROW, IN_SEGMENTED, IN_RUNS, ON_RUN].flatMap((table) => Object.keys(table)))];

const from = (table, key) => (Object.hasOwn(table, key) ? table[key] : null);

/**
 * What a key does. `where` says where the focus is: `text` in a text box, `timeline` in the Run timeline, `row`
 * on one of its rows, `segmented` on a button of a segmented control, `runs` in the run list, `run` on one of its runs.
 *
 * "needs" moves the focus to the Needs you title; "latest" jumps to the newest row and follows again; "first" goes
 * to the first row; "clear" clears the picked step; "up" and "down" move between rows; "show" shows a row's
 * screen; "left" and "right" change a segmented control's pick; "close" closes the run list; "previous" and
 * "next" move between its runs; "open" opens a run.
 */
export function act(event, where) {
  if (where.text || event.ctrlKey || event.metaKey || event.altKey || event.isComposing || typeof event.key !== "string") return null;
  if (where.segmented && from(IN_SEGMENTED, event.key) !== null) return from(IN_SEGMENTED, event.key);
  if (where.run && from(ON_RUN, event.key) !== null) return from(ON_RUN, event.key);
  if (where.runs) return from(IN_RUNS, event.key) ?? from(ANYWHERE, event.key.toLowerCase());
  if (where.segmented) return from(ANYWHERE, event.key.toLowerCase());
  if (where.row && from(ON_ROW, event.key) !== null) return from(ON_ROW, event.key);
  if (where.timeline && from(IN_TIMELINE, event.key) !== null) return from(IN_TIMELINE, event.key);
  return from(ANYWHERE, event.key.toLowerCase());
}
