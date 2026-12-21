// The "Running now" line's state (spec ldatm-console, AC-CN1.17 and AC-CN1.21; ADR 0032).
// One pure function of a run's console rows and of the time: it reads no clock and touches nothing of the page.
// The page calls it again with the time now, so a run turns quiet with no new row.
import { QUIET_S } from "./limits.mjs";

export const STATES = ["idle", "running", "needs_you", "quiet", "finished"];

const STAGES = { intake: "Intake", resolve: "Resolve", author: "Author", replay: "Replay", report: "Report" };
const SECOND_MS = 1000;
const MINUTE_S = 60;
// The fields of a row that hold the time of a record.
const TIMES = ["at", "opened_at", "answered_at", "ended_at"];

const two = (n) => String(n).padStart(2, "0");
const nameOf = (stage) => STAGES[stage] ?? "The run";
const timeOf = (text) => (typeof text === "string" && Number.isFinite(Date.parse(text)) ? Date.parse(text) : null);
const between = (from, to) => (from === null || to === null ? null : Math.max(0, to - from));

/** A span of time as m:ss, or h:mm:ss when it has hours. */
export function span(ms) {
  const seconds = Math.floor(ms / SECOND_MS);
  const minutes = Math.floor(seconds / MINUTE_S);
  const hours = Math.floor(minutes / MINUTE_S);
  const tail = `${two(seconds % MINUTE_S)}`;
  return hours > 0 ? `${hours}:${two(minutes % MINUTE_S)}:${tail}` : `${minutes}:${tail}`;
}

/** The text of the newest time any row holds, or null. */
function newest(rows) {
  let found = null;
  for (const row of rows) {
    for (const field of TIMES) {
      const time = timeOf(row[field]);
      if (time !== null && (found === null || time > timeOf(found))) found = row[field];
    }
  }
  return found;
}

/**
 * AC-CN1.21: the line's state, the stage it is about, the one sentence, the moment the shown time counts from
 * (`since`, as the rows write it) and that time in milliseconds (`ms`). `since` and `ms` are null where no row
 * gives a time. The rows may come in any order.
 */
export function runningNow(rows, nowMs) {
  const stages = rows.filter((row) => row.kind === "stage");
  const ending = rows.find((row) => row.kind === "ending");
  if (ending) {
    const run = rows.find((row) => row.kind === "run");
    const ms = between(timeOf(run?.started_at), timeOf(ending.at));
    return { state: "finished", stage: ending.stage ?? null, since: ending.at ?? null, ms, sentence: ending.sentence };
  }
  const waits = rows.filter((row) => row.kind === "wait" && row.state === "open");
  const asking = stages.find((row) => row.state === "needs_you");
  if (waits.length > 0 || asking) {
    const timed = waits.filter((row) => timeOf(row.opened_at) !== null).sort((a, b) => timeOf(a.opened_at) - timeOf(b.opened_at));
    const first = timed[0] ?? waits[0];
    const stage = first?.stage ?? asking?.stage ?? null;
    const since = timed[0]?.opened_at ?? null;
    const asked = first?.asked ? `: ${first.asked}` : ".";
    return { state: "needs_you", stage, since, ms: between(timeOf(since), nowMs), sentence: `${nameOf(stage)} waits for you${asked}` };
  }
  const open = stages.filter((row) => row.state === "running").at(-1);
  if (!open) {
    const next = stages.find((row) => row.state === "waiting");
    if (rows.length === 0) return { state: "idle", stage: null, since: null, ms: null, sentence: "No run is open." };
    const sentence = next ? `Nothing is running. ${nameOf(next.stage)} is next.` : "Nothing is running.";
    return { state: "idle", stage: next?.stage ?? null, since: null, ms: null, sentence };
  }
  const last = newest(rows);
  const still = between(timeOf(last), nowMs);
  if (still !== null && still >= QUIET_S * SECOND_MS) {
    // AC-CN1.17: said as a guess, because the rows can't tell a slow run from one that stopped.
    const sentence = `Quiet in ${nameOf(open.stage)}: no new record for ${span(still)}. The run may be slow, or it may have stopped.`;
    return { state: "quiet", stage: open.stage, since: last, ms: still, sentence };
  }
  const steps = rows.filter((row) => row.kind === "step" && row.stage === open.stage && Number.isFinite(row.n));
  const step = steps.length > 0 ? `, at device step ${Math.max(...steps.map((row) => row.n))}` : "";
  return { state: "running", stage: open.stage, since: open.at ?? null, ms: between(timeOf(open.at), nowMs), sentence: `${nameOf(open.stage)} is running${step}.` };
}
