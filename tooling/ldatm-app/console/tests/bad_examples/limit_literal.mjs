// A bad example for FF-32.17 (ADR 0032): limits written out again, away from limits.mjs.
const STREAMS = 8;

export function later(run, list) {
  setTimeout(run, 15000);
  return [STREAMS, list.slice(0, 2)];
}
