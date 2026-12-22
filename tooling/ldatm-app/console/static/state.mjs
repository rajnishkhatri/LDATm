// The page's state for one run, and the one function that changes it (spec ldatm-console, AC-CN1.11, 1.12, 1.25; FF-32.10 of ADR 0032).
// Pure: it reads no clock, touches nothing of the page, and changes neither the state nor the event it is given.
//
// An event is what the rows route and the stream give: {id, event, data}.
//   reset  drops the run's rows.
//   row    adds the row, or replaces the row with the same key.
//   gone   takes away the row with data.key.
// An event's id is a cursor, "<start mark>.<count>", and the count goes up by one for each row or removal. The state
// keeps, for each key, the count of the newest event it took. An older event for that key changes nothing, so the
// same events folded in any order, and more than once, give the same rows.

export const STAGES = ["intake", "resolve", "author", "replay", "report"];
/** Each stage's name as the page writes it. */
export const NAMES = { intake: "Intake", resolve: "Resolve", author: "Author", replay: "Replay", report: "Report" };

/** The state of a page that holds no row yet. `id` is the run's id, or null while no run is open. */
export function initial(id = null) {
  return { id, rows: new Map(), newest: new Map(), order: [] };
}

/** The count in an event's id, or 0 for an event that has none. */
function countOf(id) {
  if (typeof id !== "string") return 0;
  const count = Number(id.slice(id.lastIndexOf(".") + 1));
  return Number.isInteger(count) && count > 0 ? count : 0;
}

/** DR-CN4: rows are shown by `order`: the time, a source rank, a line. Two rows with one order are placed by key. */
function before(a, b) {
  const [x, y] = [Array.isArray(a.order) ? a.order : [], Array.isArray(b.order) ? b.order : []];
  for (let at = 0; at < Math.max(x.length, y.length); at += 1) {
    const [p, q] = [x[at] ?? 0, y[at] ?? 0];
    if (p !== q) return p < q;
  }
  return a.key < b.key;
}

/** Where a row belongs among the keys in order: the first place whose row does not come before it. */
function placeOf(draft, row) {
  let [low, high] = [0, draft.order.length];
  while (low < high) {
    const middle = (low + high) >> 1;
    if (before(draft.rows.get(draft.order[middle]), row)) low = middle + 1;
    else high = middle;
  }
  return low;
}

function take(draft, key) {
  const row = draft.rows.get(key);
  if (row === undefined) return;
  const at = placeOf(draft, row);
  draft.order.splice(draft.order[at] === key ? at : draft.order.indexOf(key), 1);
  draft.rows.delete(key);
}

/** One event into a state this module made for itself. Says whether anything changed. */
function apply(draft, event) {
  if (event === null || typeof event !== "object") return false;
  if (event.event === "reset") {
    draft.rows.clear();
    draft.newest.clear();
    draft.order.length = 0;
    return true;
  }
  if (event.event !== "row" && event.event !== "gone") return false;
  const key = event.data?.key;
  if (typeof key !== "string" || key === "") return false;
  const count = countOf(event.id);
  const held = draft.newest.get(key);
  if (held !== undefined && count < held) return false; // older than what the page has for this key
  if (held !== undefined && count === held && count > 0) return false; // the same event, come again
  take(draft, key);
  if (event.event === "row") {
    draft.order.splice(placeOf(draft, event.data), 0, key);
    draft.rows.set(key, event.data);
  }
  draft.newest.set(key, count);
  return true;
}

/** The state after these events, in the order given. The state handed in is not changed. */
export function fold(state, events) {
  const draft = { id: state.id, rows: new Map(state.rows), newest: new Map(state.newest), order: [...state.order] };
  let changed = false;
  for (const event of events) changed = apply(draft, event) || changed;
  return changed ? draft : state;
}

/** The state after one event. */
export function reduce(state, event) {
  return fold(state, [event]);
}

/**
 * What the views draw: the run's row, the five stage rows in their order (null where the run has none yet), the
 * waits that are open, the ending if the run has one, and every row in the order they are shown.
 */
export function view(state) {
  const rows = state.order.map((key) => state.rows.get(key));
  const stages = STAGES.map((stage) => rows.find((row) => row.kind === "stage" && row.stage === stage) ?? null);
  return {
    id: state.id,
    run: rows.find((row) => row.kind === "run") ?? null,
    stages,
    waits: rows.filter((row) => row.kind === "wait" && row.state === "open"),
    ending: rows.find((row) => row.kind === "ending") ?? null,
    rows,
  };
}
