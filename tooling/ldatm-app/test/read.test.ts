import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { authorSchemas, buildAuthorTools, toolShapes } from "../src/tools-sdk.js";
import { READ_TOOL, REGISTERED_TOOL_NAMES, TOOL_DESCRIPTIONS, TOOL_NAMES, callTool, type ExecFileFn, type ToolContext } from "../src/tools.js";

// FA41 (free-text spec AC-FA8.2, AC-FA8.4): the tool `read_answer`. A fake helper answers; no model is called.

/** A reading as AC-FA8.2 shapes it, written by hand. The quotes are made-up words of a made-up person. */
const READING = {
  ask_id: "ask-0001",
  summary: "You want the lower Continue button.",
  sure: true,
  question: "",
  answers: [{ decision: 0, answer: "pick", row: "c2", quote: "number 2, the lower Continue" }],
  kept: [{ kind: "run_rule", text: "Never tap Delete in this run.", quote: "never tap Delete" }],
  proposals: [],
};

type Spawn = { file: string; args: readonly string[]; input: string | undefined };

function harness(run: string, reply: ExecFileFn): { ctx: ToolContext; spawns: Spawn[] } {
  const spawns: Spawn[] = [];
  const ctx: ToolContext = {
    runDir: run,
    helpersDir: "/helpers",
    pythonCmd: "python3 -B",
    appiumPython: "/opt/venv/bin/python -B",
    modelId: "model-m",
    ledgerPath: "/subjects/ledger/authored.jsonl",
    intake: { target: { login_profile: null }, credentials: { keys_present: [] } },
    execFile: async (file, args, opts) => {
      spawns.push({ file, args, input: opts.input });
      return reply(file, args, opts);
    },
  };
  return { ctx, spawns };
}

const BOUND = { result: "ok", outcome: "bound", status: "answered", ask_id: "ask-0001", form: "decision", step_index: 0,
  answers: [{ position: 0, phrase: "Continue", prose_ref: 1, answer: "pick", row: "c2", read: true }], bound_by: "checked_tap",
  summary: READING.summary };

test("FA41 red first: the read_answer handler passes the reading on stdin and nothing of it on argv", async () => {
  const run = fs.mkdtempSync(path.join(os.tmpdir(), "fa41-read-"));
  try {
    const box = harness(run, async () => ({ code: 0, stdout: `${JSON.stringify(BOUND)}\n`, stderr: "" }));
    const out = await callTool("read_answer", READING, box.ctx);
    assert.equal(box.spawns.length, 1, `one helper call: ${JSON.stringify(out)}`);
    const spawn = box.spawns[0];
    assert.ok(spawn);
    assert.equal(spawn.file, "python3");
    assert.deepEqual(spawn.args, ["-B", "/helpers/author_observe_act.py", "read-answer", "--run-dir", run, "--ask-id", "ask-0001", "--reading", "-"]);
    assert.equal(spawn.input, JSON.stringify(READING), "the reading goes on stdin, byte for byte");
    const argv = spawn.args.join("\n");
    for (const words of [READING.summary, READING.answers[0]?.quote ?? "", "never tap Delete", "Never tap Delete in this run.", "lower Continue"]) {
      assert.equal(argv.includes(words), false, `argv holds none of the reading's text: ${words}`);
    }
    assert.equal(out.exit_code, 0);
    assert.deepEqual(fs.readdirSync(run), [], "AC-FA8.4: the handler writes nothing but the helper call");
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

function readTool(ctx: ToolContext) {
  const tool = buildAuthorTools({ ctx }).find((item) => item.name === "read_answer");
  assert.ok(tool, "read_answer is registered");
  return tool;
}

function textOf(out: { content: Array<{ type: string; text?: string }> }): string {
  return out.content.map((part) => part.text ?? "").join("\n");
}

test("FA41: read_answer is the eighth registered tool, beside the seven of the device segment, with its own description and annotations", () => {
  assert.equal(READ_TOOL, "read_answer");
  assert.deepEqual([...REGISTERED_TOOL_NAMES], [...TOOL_NAMES, "read_answer"]);
  assert.equal(([...TOOL_NAMES] as string[]).includes("read_answer"), false, "the device segment's closed set does not hold it");
  const tool = readTool(harness("/tmp/run-1", async () => ({ code: 0, stdout: "", stderr: "" })).ctx);
  assert.equal(tool.description, TOOL_DESCRIPTIONS.read_answer);
  assert.equal(tool.inputSchema, toolShapes.read_answer);
  assert.deepEqual(tool.annotations, { readOnlyHint: false, destructiveHint: false, idempotentHint: false });
  for (const word of ["ask_id", "summary", "sure", "question", "answers", "kept", "proposals", "decision", "quote", "word for word", "bound, confirm, ask_back, or refused"]) {
    assert.ok(TOOL_DESCRIPTIONS.read_answer.includes(word), word);
  }
});

test("FA41: the reading schema is AC-FA8.2's, and refuses an unknown field or a wrong type", () => {
  const schema = authorSchemas.read_answer;
  assert.deepEqual(Object.keys(toolShapes.read_answer), ["ask_id", "summary", "sure", "question", "answers", "kept", "proposals"]);
  assert.equal(schema.safeParse(READING).success, true, "a full reading");
  assert.equal(schema.safeParse({ ask_id: "ask-0001", summary: "You said go on.", sure: false, answers: [{ decision: 0, answer: "go_on", row: null, quote: "go on" }] }).success, true,
    "question, kept and proposals may be left out, as the helper reads them");
  const signed = { ...READING, answers: [{ decision: 0, answer: "accept", row: null, quote: "yes" }] };
  assert.equal(schema.safeParse(signed).success, true, "the signed form's accept");
  const ask = { ...READING, sure: false, question: "Which Continue do you mean?", answers: [],
    proposals: [{ decision: 0, row: "c1", confidence: "low", reason: "It is the upper one." }] };
  assert.equal(schema.safeParse(ask).success, true, "an ask-back with a proposal");
  const first = READING.answers[0];
  for (const [label, input] of [
    ["an unknown field", { ...READING, certain: true }],
    ["an unknown field in an answer", { ...READING, answers: [{ ...first, typed: true }] }],
    ["an unknown field in a kept word", { ...READING, kept: [{ kind: "other", text: "t", quote: "q", binds: true }] }],
    ["an unknown field in a proposal", { ...ask, proposals: [{ decision: 0, row: "c1", confidence: "low", reason: "r", button: true }] }],
    ["sure as a string", { ...READING, sure: "true" }],
    ["a decision that is not an integer", { ...READING, answers: [{ ...first, decision: "0" }] }],
    ["an answer outside Table R5 and the signed form", { ...READING, answers: [{ ...first, answer: "typed" }] }],
    ["a row that is a number", { ...READING, answers: [{ ...first, row: 2 }] }],
    ["no quote", { ...READING, answers: [{ decision: 0, answer: "pick", row: "c2" }] }],
    ["a kept kind outside the four", { ...READING, kept: [{ kind: "lock", text: "t", quote: "q" }] }],
    ["a confidence that is a number", { ...ask, proposals: [{ decision: 0, row: "c1", confidence: 0.4, reason: "r" }] }],
    ["an empty summary", { ...READING, summary: "" }],
    ["no ask_id", { summary: "s", sure: true, answers: [] }],
  ] as const) {
    assert.equal(schema.safeParse(input).success, false, label);
  }
});

test("FA41: the handler returns each of the four outcomes as the helper gave it, with the next move, and writes no file", async () => {
  const confirm = { result: "ok", outcome: "confirm", status: "pending", ask_id: "ask-0001", turn: 2, url: "http://127.0.0.1:9/", next: "paused" };
  const askBack = { ...confirm, outcome: "ask_back" };
  const refusedOnce = { result: "refused", reason: "reading_quote", detail: "a quote is not in the person's words", tries_left: 1, next: "read_again" };
  const refusedTwice = { result: "refused", reason: "reading_row", detail: "row_avoided", tries_left: 0, next: "paused", status: "pending", turn: 2, url: "http://127.0.0.1:9/" };
  for (const [label, code, printed, isError, says] of [
    ["bound", 0, BOUND, false, /"outcome\\":\\"bound\\"/],
    ["confirm", 0, confirm, false, /"outcome\\":\\"confirm\\".*paused/],
    ["ask_back", 0, askBack, false, /"outcome\\":\\"ask_back\\".*paused/],
    ["refused, one try left", 2, refusedOnce, true, /reading_quote.*Next: read_again\. Send one corrected reading for the same answer text\./],
    ["refused, no try left", 2, refusedTwice, true, /reading_row.*Next: paused\. The run pauses for the person\. End your turn and call no other tool\./],
  ] as const) {
    const run = fs.mkdtempSync(path.join(os.tmpdir(), "fa41-out-"));
    try {
      const box = harness(run, async () => ({ code, stdout: `${JSON.stringify(printed)}\n`, stderr: "" }));
      const out = await readTool(box.ctx).handler(READING, {});
      const text = textOf(out);
      assert.equal(out.isError === true, isError, label);
      assert.ok(text.includes(JSON.stringify(`${JSON.stringify(printed)}\n`).slice(1, -1)), `${label}: the helper's line is in the result as given: ${text}`);
      assert.match(text, says, label);
      assert.equal(text.includes("Try a different candidate"), false, `${label}: no advice about candidates`);
      assert.equal(box.spawns.length, 1, label);
      assert.deepEqual(fs.readdirSync(run), [], `${label}: no file written`);
    } finally {
      fs.rmSync(run, { recursive: true, force: true });
    }
  }
  // Nothing to read: the helper refuses not_to_read with no move, and the model is told not to send it again.
  const none = harness("/tmp/run-1", async () => ({ code: 2, stdout: JSON.stringify({ result: "refused", reason: "not_to_read", ask_id: "ask-0001", status: "pending" }), stderr: "" }));
  const held = await readTool(none.ctx).handler(READING, {});
  assert.equal(held.isError, true);
  assert.match(textOf(held), /not_to_read.*Do not send this reading again\. End your turn\./);
});

test("FA41: a reading with a field outside AC-FA8.2, or an ask_id that is not an ask's id, reaches no helper", async () => {
  const box = harness("/tmp/run-1", async () => ({ code: 0, stdout: "{}", stderr: "" }));
  for (const [label, input, says] of [
    ["an unknown field", { ...READING, certain: true }, /field certain is not allowed/],
    ["an option as the ask_id", { ...READING, ask_id: "--run-dir=/etc" }, /ask_id/],
    ["a sentence as the ask_id", { ...READING, ask_id: "the second one" }, /ask_id/],
    ["no ask_id", { summary: "s", sure: true, answers: [] }, /ask_id/],
  ] as const) {
    const out = await callTool("read_answer", input, box.ctx);
    assert.equal(out.exit_code, 2, label);
    assert.match(out.error ?? "", says, label);
  }
  assert.equal(box.spawns.length, 0, "no helper was spawned");
});
