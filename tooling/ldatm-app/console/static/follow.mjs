// Following the timeline's newest row (spec ldatm-console, AC-CN1.24, AC-CN1.25; ADR 0032). Pure: the page tells it
// how far the person is from the timeline's end and which rows are drawn, and it says whether the timeline
// follows, how many rows are new since it stopped, and whether the page is to go to the end. It never moves
// anything itself, so a row that lands while a person reads further up moves nothing.
import { FOLLOW_THRESHOLD_PX } from "./limits.mjs";

/** A timeline nobody has scrolled: it follows. `keys` are the rows drawn last; `added` is how many of them were new. */
export const start = () => ({ following: true, fresh: 0, added: 0, keys: [] });

/** How far the timeline's place is from its end, in whole pixels. A place that doesn't scroll is at its end. */
export function gap({ scrollHeight, scrollTop, clientHeight }) {
  const left = Math.round(scrollHeight - scrollTop - clientHeight);
  return Number.isFinite(left) && left > 0 ? left : 0;
}

/** The person scrolled, and is this far from the end. Within the threshold the timeline follows, and no row is new. */
export function scrolled(state, gapPx) {
  const following = gapPx <= FOLLOW_THRESHOLD_PX;
  return { ...state, following, fresh: following ? 0 : state.fresh, added: 0 };
}

/** These rows are drawn now. A key not drawn before is a new row; while the timeline doesn't follow, it is counted. */
export function landed(state, keys) {
  const known = new Set(state.keys);
  const added = keys.filter((key) => !known.has(key)).length;
  return { following: state.following, fresh: state.following ? 0 : state.fresh + added, added, keys: [...keys] };
}

/** "Jump to latest", or the End key: follow again. */
export const latest = (state) => ({ ...state, following: true, fresh: 0, added: 0 });

/** Whether the page is to go to the timeline's end: it follows, and a row was added or the person just asked for the end. */
export function toEnd(before, after) {
  return after.following && (after.added > 0 || !before.following);
}
