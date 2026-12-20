/**
 * Typed text in a model row (spec ldatm-author-lean-loop, L16 and AC-LL7.3; spec ldatm-author-claude-adapter,
 * AC-CA5.1). Moved here from `adapters/claude-sdk/loop.ts`, so both model loops write `[typed]` by one rule. A loop
 * keeps the set of values its segments typed through `act` and hands it in. This module imports nothing.
 */

/** A letter or a digit: what a whole typed value may not touch on a side where it starts or ends with one. */
const WORDLIKE = /[\p{L}\p{N}]/u;

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * AC-CA5.1: each typed value in `text` becomes `[typed]` (review finding 5). One pass over the text, the longest value
 * first, so a value is never matched inside a marker already placed. A value matches only as a whole: on a side where
 * it starts or ends with a letter or digit, no letter or digit may touch it there, so a typed `e` is not found inside
 * "the".
 */
export function redactTyped(text: string, typed: ReadonlySet<string>): string {
  const values = [...typed].filter((value) => value !== "").sort((a, b) => b.length - a.length);
  if (values.length === 0) return text;
  const whole = values.map((value) => {
    const before = WORDLIKE.test(value.slice(0, 1)) ? "(?<![\\p{L}\\p{N}])" : "";
    const after = WORDLIKE.test(value.slice(-1)) ? "(?![\\p{L}\\p{N}])" : "";
    return `${before}${escapeRegExp(value)}${after}`;
  });
  return text.replace(new RegExp(whole.join("|"), "gu"), "[typed]");
}
