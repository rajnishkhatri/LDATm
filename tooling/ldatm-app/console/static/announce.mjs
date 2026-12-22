// The page's announcements (spec ldatm-console, AC-CN5.19, 5.23, 5.24; DR-CN12; ADR 0032). Pure: it is told the
// time, and says what to announce and when. The page writes what it says into its two live regions.
import { ANNOUNCE_EVERY_S } from "./limits.mjs";
import { NAMES } from "./state.mjs";

const SECOND_MS = 1000;
const EVERY_MS = ANNOUNCE_EVERY_S * SECOND_MS;
// After a quiet spell, what comes is gathered for half the step before it is said, so a burst is one announcement.
const GATHER_MS = EVERY_MS / 2;

/**
 * A queue with nothing in it. `waiting` holds what is to be said, the newest of each kind, in the order it came;
 * `last` is when the last announcement was made; `from` when the first of what waits came into an empty queue.
 * An item is {kind, text, now}: `now` is said assertively, else politely.
 */
export const quiet = () => ({ waiting: [], last: null, from: null });

/** AC-CN5.24: one more to say. Of several waiting, only the newest of each kind is kept. */
export function add(queue, item, nowMs) {
  return { ...queue, waiting: [...queue.waiting.filter((one) => one.kind !== item.kind), item], from: queue.waiting.length === 0 ? nowMs : queue.from };
}

/** When the next announcement is due: once what came is gathered, and two seconds after the last; null with none waiting. */
export function dueAt(queue) {
  if (queue.waiting.length === 0) return null;
  const gathered = queue.from + GATHER_MS;
  return queue.last === null ? gathered : Math.max(gathered, queue.last + EVERY_MS);
}

/** The next announcement, said now, and the queue after it. */
export function next(queue, nowMs) {
  if (queue.waiting.length === 0) return { say: null, queue };
  const [say, ...rest] = queue.waiting;
  return { say, queue: { waiting: rest, last: nowMs, from: rest.length === 0 ? null : queue.from } };
}

/** DR-CN12's words. */
export const waitOpened = (wait) => ({ kind: "wait", text: `Needs you: ${NAMES[wait.stage] ?? "A stage"} is paused.${typeof wait.asked === "string" && wait.asked !== "" ? ` ${wait.asked}` : ""}`, now: true });
export const ended = (sentence) => ({ kind: "ending", text: sentence, now: false });
export const NO_SIGNAL = { kind: "signal", text: "No signal. Trying to reconnect.", now: false };
export const LIVE_AGAIN = { kind: "signal", text: "Live again.", now: false };
/** DR-CN12, AC-CN5.19: when a wait opens, the focus moves to the form's title only from nothing. */
export const movesFocus = (active, body) => active === null || active === undefined || active === body;
