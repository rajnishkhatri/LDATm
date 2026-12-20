import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import type { SDKAssistantMessage, SDKMessage, SDKResultMessage } from "@anthropic-ai/claude-agent-sdk";

import { loopEvents, type QueryFn, type QueryInput } from "../src/adapters/claude-sdk/stream.js";
import { main } from "../src/cli.js";
import { EVENTS_FILE } from "../src/wire/events.js";
import { passAll } from "./support/contract.js";
import { fileProblems, redactionProblems, unended } from "./support/events-rules.js";
import { argv, eventRows, handTimer, helpers, inWorld } from "./support/world.js";

// Reading 10 of track A, step 1 (spec ldatm-author-lean-loop, AC-LL10.4; plan §3.8; task LL14). The rows only a Claude
// run writes, `model_turn` and `thinking`, go from SDK-shaped messages through the adapter's stream reader, the Claude
// loop, the author stage and the real events writer into a file, and ADR 0027's FF-27.2, FF-27.3 and FF-27.5 are
// applied to that file. The `query()` is a fake: no model, no key and no cost. Every message is written by hand.

type AssistantBody = SDKAssistantMessage["message"];
type Block = AssistantBody["content"][number];
type TextBlock = Extract<Block, { type: "text" }>;
type ThinkingBlock = Extract<Block, { type: "thinking" }>;
type ToolUseBlock = Extract<Block, { type: "tool_use" }>;

const SESSION = "sess-rows";
const TYPED = "planted-typed-4c1e";
const ACT = { step_index: 1, candidate_id: "row-1", rung: "accessibility_id", gesture: "type", text: TYPED, prose_ref: 1, expect: "stay", confidence: 0.9, reason: "type the title" };

/** The fields of a block the stream reader reads, typed by the SDK's own block types, so a renamed field doesn't compile. */
const text = (said: string): Pick<TextBlock, "type" | "text"> => ({ type: "text", text: said });
const thinking = (thought: string): Pick<ThinkingBlock, "type" | "thinking" | "signature"> => ({ type: "thinking", thinking: thought, signature: "sig" });
const toolUse = (id: string, name: string, input: Record<string, unknown>): Pick<ToolUseBlock, "type" | "id" | "name" | "input"> => ({ type: "tool_use", id, name: `mcp__ldatm__${name}`, input });

/** An assistant message as the SDK streams one: several messages share one id. Only the fields `loopEvents` reads are set. */
function assistant(id: string, content: Array<Partial<Block>>, stop: AssistantBody["stop_reason"] = null): SDKMessage {
  const read: Pick<SDKAssistantMessage, "type" | "session_id" | "parent_tool_use_id"> & { message: { id: AssistantBody["id"]; content: Array<Partial<Block>>; stop_reason: AssistantBody["stop_reason"] } } = {
    type: "assistant",
    session_id: SESSION,
    parent_tool_use_id: null,
    message: { id, content, stop_reason: stop },
  };
  return read as unknown as SDKMessage;
}

/** The result of a run that ended by itself, with the fields `sdkResult` reads. */
function success(turns: number, usd: number): SDKMessage {
  const read: Pick<Extract<SDKResultMessage, { subtype: "success" }>, "type" | "subtype" | "session_id" | "num_turns" | "total_cost_usd" | "is_error" | "stop_reason" | "result"> = {
    type: "result",
    subtype: "success",
    session_id: SESSION,
    num_turns: turns,
    total_cost_usd: usd,
    is_error: false,
    stop_reason: "end_turn",
    result: "done",
  };
  return read as unknown as SDKMessage;
}

/** Runs a registered tool's own handler, as the SDK does once it has streamed the tool use. */
async function runTool(input: QueryInput, name: string, args: Record<string, unknown>): Promise<void> {
  const def = input.tools.find((item) => item.name === name);
  assert.ok(def, `no registered tool ${name}`);
  await def.handler(args, {});
}

/**
 * Two turns. The first thinks, says what it will type, and types it through `act`. The second says it is done and
 * calls `finalize`. The SDK streams a turn's blocks as messages of one id, and runs a tool once its tool use is out.
 */
const twoTurns: QueryFn = (input) =>
  loopEvents(
    (async function* (): AsyncGenerator<SDKMessage> {
      yield assistant("m1", [thinking("The title field is empty. I should type the title first.")]);
      yield assistant("m1", [text(`I will type ${TYPED} into the title field.`)]);
      yield assistant("m1", [toolUse("toolu_01", "act", ACT)], "tool_use");
      await runTool(input, "act", ACT);
      yield assistant("m2", [text(`Done: ${TYPED} is in the title. I finish.`), toolUse("toolu_02", "finalize", {})], "tool_use");
      await runTool(input, "finalize", {});
      yield success(2, 0.5);
    })(),
  );

test("AC-LL10.4 (reading 10): the Claude adapter's model_turn and thinking rows, written through the author stage and the real events writer, hold FF-27.2, FF-27.3 and FF-27.5, with their part and turn and typed text as [typed]", async () => {
  await inWorld(async (box) => {
    const code = await main(argv(box), { execFile: helpers().execFile, query: twoTurns, timer: handTimer().timer, allowlistPath: box.allowlist, log: () => {} }, { check: passAll });
    assert.equal(code, 0);
    const rows = eventRows(box.run) ?? [];
    const file = fs.readFileSync(path.join(box.run, EVENTS_FILE), "utf8");

    // FF-27.2: every row has its type's fields and no other, seq rises by one, and the card is first.
    assert.deepEqual(fileProblems(rows), []);
    // FF-27.3: the one segment that started has its end row.
    assert.deepEqual(unended(rows), []);
    assert.equal(rows.filter((row) => row.type === "stage_started").length, 1);
    // FF-27.5: the typed text is nowhere in the file, in a model row or a tool row.
    assert.deepEqual(redactionProblems(file, [TYPED]), []);

    // The rows only a Claude run writes, with their part, turn, words and stop reason (AC-CA5.1, AC-CA5.2). A turn's
    // words come before its first call's rows, and those rows carry the same turn (step 1's fix CAF3).
    const shown = rows.slice(2, -1).map((row) => [row.type, row.part, row.turn, row.type === "model_turn" || row.type === "thinking" ? row.text : row.name]);
    assert.deepEqual(shown, [
      ["thinking", "author", 1, "The title field is empty. I should type the title first."],
      ["model_turn", "author", 1, "I will type [typed] into the title field."],
      ["tool_call", "author", 1, "act"],
      ["tool_result", "author", 1, "act"],
      ["model_turn", "author", 2, "Done: [typed] is in the title. I finish."],
      ["tool_call", "author", 2, "finalize"],
      ["tool_result", "author", 2, "finalize"],
    ]);
    const model = rows.filter((row) => row.type === "model_turn" || row.type === "thinking");
    assert.deepEqual(model.map((row) => [row.cut, row.stop_reason]), [[false, undefined], [false, null], [false, "tool_use"]], "thinking has no stop reason; a turn's row has its message's");
    assert.equal((rows.find((row) => row.type === "tool_call")?.input as { text?: unknown }).text, "[typed]");
    assert.deepEqual([rows[0]?.type, rows[1]?.type, rows.at(-1)?.type, rows.at(-1)?.reason], ["run_card", "stage_started", "stage_ended", "authored"]);

    // Bad examples: each check finds its fault in these rows, so a pass above is a check that looked.
    const said = model[1];
    const at = rows.indexOf(said as Record<string, unknown>) + 1;
    assert.deepEqual(fileProblems(rows.map((row) => (row === said ? { ...row, extra: 1 } : row))), [`row ${at}: model_turn has no field extra`], "a model row with a field too many");
    const { cut: _cut, ...uncut } = model[0] ?? {};
    assert.deepEqual(fileProblems(rows.map((row) => (row === model[0] ? uncut : row))), [`row ${at - 1}: thinking lacks cut`], "a thinking row with a field too few");
    assert.deepEqual(unended(rows.filter((row) => row.type !== "stage_ended")), [1], "a segment with no end row");
    const leaked = file.replace("I will type [typed]", `I will type ${TYPED}`);
    assert.notEqual(leaked, file);
    assert.deepEqual(redactionProblems(leaked, [TYPED]), ["the planted string plan… is in the file"], "a model row that holds the typed text");
  });
});
