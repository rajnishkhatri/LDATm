import { validateRow } from "../../src/wire/events.js";

// ADR 0027's three rules over an events file, as pure checks a test hands rows or text to: FF-27.2, FF-27.3 and
// FF-27.5. They are the checks `stage-author.test.ts` holds for the Claude path's stage rows and the scripted loop,
// copied here so a test of another loop's rows applies the same ones (spec ldatm-author-lean-loop, AC-LL10.4 and
// AC-LL7.6). That file keeps its own copies: the lean-loop unit changes no existing test (AC-LL1.9).

/** FF-27.2: what is wrong with a file's rows: a row's shape, `seq` that doesn't rise by one, a card that isn't first. Pure. */
export function fileProblems(rows: ReadonlyArray<unknown>): string[] {
  const out: string[] = [];
  rows.forEach((row, at) => {
    for (const problem of validateRow(row)) out.push(`row ${at + 1}: ${problem}`);
    const seq = (row as { seq?: unknown }).seq;
    if (seq !== at + 1) out.push(`row ${at + 1}: seq is ${String(seq)}`);
  });
  const cardAt = rows.findIndex((row) => (row as { type?: unknown }).type === "run_card");
  if (cardAt !== 0) out.push(cardAt === -1 ? "no card" : `the card is row ${cardAt + 1}`);
  return out;
}

/** FF-27.3: the started segments with no end row, by segment number. Pure. */
export function unended(rows: ReadonlyArray<Record<string, unknown>>): number[] {
  const starts = rows.filter((row) => row.type === "stage_started").map((row) => row.segment as number);
  const ends = new Set(rows.filter((row) => row.type === "stage_ended").map((row) => row.segment as number));
  return starts.filter((segment) => !ends.has(segment));
}

/** FF-27.5: what in an events file breaks DR-AP5: a planted string anywhere, a result row with text, a refusal with values. Pure. */
export function redactionProblems(text: string, planted: readonly string[]): string[] {
  const out: string[] = [];
  for (const secret of planted) if (text.includes(secret)) out.push(`the planted string ${secret.slice(0, 4)}… is in the file`);
  for (const line of text.split("\n").filter((item) => item !== "")) {
    const row = JSON.parse(line) as Record<string, unknown>;
    if (row.type === "tool_result" && "text" in row) out.push(`tool_result ${String(row.call_id)} has a text field`);
    if (row.type === "tool_refused" && (!Array.isArray(row.fields) || row.fields.some((field) => typeof field !== "string"))) out.push(`tool_refused ${String(row.call_id)} holds more than field names`);
  }
  return out;
}
