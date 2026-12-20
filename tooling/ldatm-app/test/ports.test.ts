import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import type { ResumeToken, SegmentOutcome } from "../src/ports/author-loop.js";
import type { AskReading, HelperResult } from "../src/ports/tool-dispatcher.js";
import type { AskState, ToolResult } from "../src/tools.js";

// The port's draft changes of plan ldatm-author-claude-adapter §3.1 to §3.3, checked by the compiler. A field that
// is missing, or a copy that drifts from its original, makes this file fail to compile, so `npm test` fails.

test("AC-CA1.4, AC-CA3.3, AC-CA3.8: an outcome carries usdMissing and logRef, and a token's open carries callId and callName", () => {
  const token: ResumeToken = { adapter: "ldatm-app", open: { kind: "ask", id: "ask-0001", callId: "call-1", callName: "mcp__ldatm__ask" }, opaque: "sess-1" };
  const paused: SegmentOutcome = { kind: "paused", pause: "ask", token, usage: { turns: 2, usd: 0.5, ms: 10, usdMissing: true }, logRef: "sess-1" };
  const plain: SegmentOutcome = { kind: "finalized", usage: { turns: 1, usd: 0.1, ms: 5 } };
  assert.equal(paused.usage.usdMissing, true);
  assert.equal(paused.logRef, "sess-1");
  assert.equal(plain.logRef, undefined);
  assert.deepEqual(token.open, { kind: "ask", id: "ask-0001", callId: "call-1", callName: "mcp__ldatm__ask" });
});

/** True only when A and B are the same type: each is assignable to the other, optional fields and all. */
type Same<A, B> = (<T>() => T extends A ? 1 : 2) extends <T>() => T extends B ? 1 : 2 ? true : false;

test("AC-CA6.1: the port's AskReading and HelperResult are the same types as tools.ts's AskState and ToolResult", () => {
  const reading: Same<AskReading, AskState> = true;
  const helper: Same<HelperResult, ToolResult> = true;
  assert.deepEqual([reading, helper], [true, true]);
});

test("Owner, 2026-12-20, \"Add open.input\": a token's open carries the paused call's input, the seventh draft change", () => {
  const input = { step_index: 1, proposal: "The row.", trigger: "T1" };
  const token: ResumeToken = { adapter: "ldatm-app", open: { kind: "ask", id: "", callId: "toolu_01", callName: "mcp__ldatm__ask", input }, opaque: "sess-1" };
  assert.deepEqual(token.open.input, input);
  const bare: ResumeToken = { adapter: "ldatm-app", open: { kind: "ask", id: "" }, opaque: "sess-1" };
  assert.equal(bare.open.input, undefined);
});

// CA70, AC-CA4.3: the port is out of draft. A file under src/ports/ says it is a draft by a DRAFT mark, or by saying
// its shapes may change without a new ADR. Read as text from the sources, since the compiled files keep no comment.
const PORTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src/ports");

/** Each line under the given files that says the port is a draft, as `file:line: text`. */
export function draftMarks(files: { file: string; text: string }[]): string[] {
  const found: string[] = [];
  for (const { file, text } of files) {
    text.split("\n").forEach((line, i) => {
      if (/\bDRAFT\b/.test(line) || /without a new ADR/i.test(line)) found.push(`${file}:${i + 1}: ${line.trim()}`);
    });
  }
  return found;
}

test("AC-CA4.3: no file under src/ports/ says the port is a draft", () => {
  const bad = [{ file: "made-up.ts", text: "/**\n * DRAFT (ADR 0028, rule 2). Types only.\n * These shapes may change without a new ADR until track A.\n */" }];
  assert.deepEqual(draftMarks(bad).map((m) => m.split(":").slice(0, 2).join(":")), ["made-up.ts:2", "made-up.ts:3"]);
  const files = fs.readdirSync(PORTS).filter((f) => f.endsWith(".ts")).sort().map((f) => ({ file: f, text: fs.readFileSync(path.join(PORTS, f), "utf8") }));
  assert.ok(files.length >= 5, `read ${files.length} port files`);
  assert.deepEqual(draftMarks(files), []);
});
