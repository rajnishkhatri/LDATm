import assert from "node:assert/strict";
import test from "node:test";

import { toolDispatcher, tracedDispatcher, type Handled } from "../src/stages/dispatcher.js";
import type { RowBody } from "../src/wire/events.js";

// The dispatcher behind the port (ADR 0028, rule 11) and its traced wrapper (ADR 0027). No helper, no model, no key.

function spy(reply: Handled = { exit_code: 0, stdout: '{"result":"ok"}' }) {
  const ran: string[] = [];
  return { ran, handler: async (name: string): Promise<Handled> => { ran.push(name); return reply; } };
}

function rows(): { rows: RowBody[]; write: (row: RowBody) => void } {
  const out: RowBody[] = [];
  return { rows: out, write: (row) => out.push(row) };
}

test("AP81 (AC-AP7.1): a tool outside the segment's allowed set is refused, no handler runs, the loop gets a refusal, and a tool_refused row is written", async () => {
  const handler = spy();
  const sink = rows();
  const tools = tracedDispatcher(toolDispatcher(["ask", "read_answer"], handler.handler), { write: sink.write, part: "read", turn: () => 3 });
  const got = await tools.call("act", { candidate_id: "row-1", text: "typed words" }, "call-1");
  assert.deepEqual(handler.ran, [], "no handler ran");
  assert.equal(got.ok, false);
  assert.match(got.text, /^act refused: not one of the tools this segment may call \(ask, read_answer\)/);
  assert.deepEqual(sink.rows, [{ type: "tool_refused", part: "read", turn: 3, call_id: "call-1", name: "act", reason: got.text, fields: ["candidate_id", "text"] }]);
});

test("AP81 (AC-AP5.8): a tool inside the set runs its handler once and writes a tool_call row and a tool_result row with no result text", async () => {
  const handler = spy({ exit_code: 0, stdout: '{"result":"ok","rows":12}' });
  const sink = rows();
  const tools = tracedDispatcher(toolDispatcher(["observe", "finalize"], handler.handler), { write: sink.write, part: "author", turn: () => 1 });
  const got = await tools.call("observe", { step_index: 1 }, "call-2");
  assert.deepEqual(handler.ran, ["observe"]);
  assert.equal(got.ok, true);
  assert.deepEqual(sink.rows.map((row) => row.type), ["tool_call", "tool_result"]);
  assert.deepEqual(sink.rows[0], { type: "tool_call", part: "author", turn: 1, call_id: "call-2", name: "observe", input: { step_index: 1 } });
  assert.deepEqual(sink.rows[1], { type: "tool_result", part: "author", turn: 1, call_id: "call-2", name: "observe", ok: true, bytes: Buffer.byteLength(got.text) });
  assert.equal("text" in (sink.rows[1] as object), false);
});

test("AP81: a handler that throws reaches the dispatcher's watcher as a fault and the loop as a failed result; the call never throws", async () => {
  const faults: string[] = [];
  const tools = toolDispatcher(["stamp"], async () => { throw new TypeError("spawn failed"); }, { onFault: (name) => faults.push(name) });
  const got = await tools.call("stamp", {}, "call-3");
  assert.equal(got.ok, false);
  assert.match(got.text, /^stamp could not run its helper/);
  assert.deepEqual(faults, ["stamp"]);
});

test("AP81: a handler's pause reaches the loop, and a non-zero exit is not ok", async () => {
  const paused = await toolDispatcher(["ask"], async () => ({ exit_code: 2, stdout: "", paused: "ask" })).call("ask", {}, "call-4");
  assert.deepEqual([paused.ok, paused.paused], [false, "ask"]);
  const failed = await toolDispatcher(["lint"], async () => ({ exit_code: 3, stdout: "lint failed" })).call("lint", {}, "call-5");
  assert.equal(failed.ok, false);
  assert.equal(failed.paused, undefined);
});

import { readAskState, type ToolContext } from "../src/tools.js";
import type { AskReading } from "../src/ports/tool-dispatcher.js";
import { askStatus, fakeHelpers } from "./support/fake-helpers.js";

/** A tool context whose helpers are faked: only `execFile` is used, and it spawns nothing. */
function fakeContext(execFile: ToolContext["execFile"]): ToolContext {
  return { runDir: "/nowhere/run-1", helpersDir: "/nowhere/helpers", pythonCmd: "python3", appiumPython: "python3", modelId: "m", ledgerPath: "/nowhere/ledger.jsonl", intake: {}, execFile };
}

test("CA22 (plan §3.2): askState then call for one call id spawns ask-status once, and the handler gets that reading", async () => {
  const helpers = fakeHelpers({ "ask-status": askStatus("answered") });
  const ctx = fakeContext(helpers.execFile);
  const handed: Array<AskReading | undefined> = [];
  const handler = async (_name: string, input: unknown, _callId: string, asked?: AskReading): Promise<Handled> => {
    handed.push(asked);
    const state = asked ?? (await readAskState(input as Record<string, unknown>, ctx));
    return { exit_code: 0, stdout: JSON.stringify(state) };
  };
  const tools = tracedDispatcher(toolDispatcher(["ask"], handler, {}, (input) => readAskState(input, ctx)), { write: () => {}, part: "author", turn: () => 1 });
  const reading = await tools.askState({ step_index: 1 }, "call-1");
  assert.deepEqual(await tools.askState({ step_index: 1 }, "call-1"), reading, "a second reading of the same call id is the first one");
  await tools.call("ask", { step_index: 1 }, "call-1");
  assert.deepEqual(helpers.subs(), ["ask-status"]);
  assert.deepEqual(handed, [reading]);
  // A call with no reading before it reads as it does today, in its own handler.
  await tools.call("ask", { step_index: 1 }, "call-2");
  assert.deepEqual(helpers.subs(), ["ask-status", "ask-status"]);
  assert.deepEqual(handed, [reading, undefined]);
});

test("CA22 (plan §3.2): every handled call hands back the helper's own result beside its text; a refused one hands back none", async () => {
  const reply: Handled = { exit_code: 5, stdout: '{"result":"awaiting_review"}', record: { n: 1 }, paused: "review" };
  const tools = toolDispatcher(["finalize"], async () => reply);
  const got = await tools.call("finalize", {}, "call-1");
  assert.deepEqual(got.helper, { exit_code: 5, stdout: '{"result":"awaiting_review"}', record: { n: 1 } });
  assert.equal(got.paused, "review");
  assert.equal((await tools.call("act", {}, "call-2")).helper, undefined);
});

test("CA22: a dispatcher built with no ask reader rejects askState, so a gate that asks it fails closed", async () => {
  const tools = toolDispatcher(["ask"], async () => ({ exit_code: 0, stdout: "" }));
  await assert.rejects(tools.askState({}, "call-1"), /no ask reader/);
});
