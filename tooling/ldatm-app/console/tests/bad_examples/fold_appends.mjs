// A bad example for FF-32.10 (ADR 0032): a reducer that adds every row it is given, in the order it comes.
// The same row folded twice shows twice, and a shuffled stream gives a shuffled view.
export const initial = (id = null) => ({ id, rows: [] });

export function reduce(state, event) {
  return event?.event === "row" ? { ...state, rows: [...state.rows, event.data] } : state;
}

export const view = (state) => ({ rows: state.rows });
