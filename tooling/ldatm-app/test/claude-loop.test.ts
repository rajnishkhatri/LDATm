import assert from "node:assert/strict";
import os from "node:os";
import test from "node:test";

import type { HookCallback, Options, SDKMessage } from "@anthropic-ai/claude-agent-sdk";

import { claudeLoop } from "../src/adapters/claude-sdk/loop.js";
import { TOOL_USE_ID, fillRead, fillRecall, readOpaque, readPauseSession, readPrompt, recallPrompt, writeOpaque } from "../src/adapters/claude-sdk/resume.js";
import { loopEvents, type LoopEvent, type QueryFn, type TimerFn } from "../src/adapters/claude-sdk/stream.js";
import { AUTHOR_SERVER, READ_TURN_CAP, SKIP_DEFERRED_ON_RESUME, TURN_CAP, allowedToolNames, authorOptions, readAllowedToolNames, readOptions, readSetGuard, registeredPreToolUseHooks, spendCap } from "../src/adapters/claude-sdk/options.js";
import type { ResumeToken, SegmentInput, SegmentOutcome } from "../src/ports/author-loop.js";
import type { AskReading, ToolDispatcher } from "../src/ports/tool-dispatcher.js";
import type { TraceSink } from "../src/ports/trace-sink.js";
import { fromOutcome } from "../src/stages/drive.js";
import type { RunEnding } from "../src/wire/reasons.js";
import { readPrompt as runnerRead, recallPrompt as runnerRecall } from "../src/adapters/claude-sdk/resume.js";
import { buildAuthorTools, createAuthorServer, type ToolHost } from "../src/adapters/claude-sdk/tools-sdk.js";
import type { ToolResult } from "../src/tools.js";
import { deferredResult, fakeQuery, result } from "./support/claude-scenarios.js";

// The Claude adapter behind the port (spec ldatm-author-claude-adapter, AC-CA3, AC-CA5; plan §2.2). Every query here is
// faked: it yields what the SDK would and calls no model. No key is needed.

// --- CA30: the stream, copied from runner.ts. The two cases below are runner.test.ts's own, run against the copy. ---

test("CA30 R2: the SDK stream gives one step per assistant message id, and a result names the API error", async () => {
  const said = (id: string, error?: string) => ({
    type: "assistant", session_id: "sess-1", parent_tool_use_id: null, message: { id }, ...(error ? { error } : {}),
  });
  async function* stream(): AsyncGenerator<never> {
    for (const message of [
      { type: "system", session_id: "sess-1" },
      said("m1"), said("m1"), said("m2", "billing_error"),
      { type: "result", subtype: "success", session_id: "sess-1", num_turns: 2, total_cost_usd: 0.5, is_error: true, stop_reason: "stop_sequence", result: "x" },
    ]) yield message as never;
  }
  const events: LoopEvent[] = [];
  for await (const event of loopEvents(stream())) events.push(event);
  assert.deepEqual(events.map((event) => event.type), ["session", "step", "step", "result"]);
  const last = events.at(-1);
  assert.equal(last?.type === "result" && last.api_error, "billing_error");
  assert.equal(last?.type === "result" && last.api_error_text, undefined, "no content, no text");
});

test("CA30 2026-12-15: a result carries the API's own error text beside the SDK's code, and only while the last message had an error", async () => {
  const said = (id: string, error?: string, text?: string) => ({
    type: "assistant", session_id: "s", parent_tool_use_id: null,
    message: { id, content: text === undefined ? [] : [{ type: "text", text }] }, ...(error ? { error } : {}),
  });
  const end = { type: "result", subtype: "success", session_id: "s", num_turns: 1, total_cost_usd: 0, is_error: true, stop_reason: null, result: "x" };
  async function* stream(messages: unknown[]): AsyncGenerator<never> {
    for (const message of messages) yield message as never;
  }
  const lastOf = async (messages: unknown[]) => {
    let last: LoopEvent | undefined;
    for await (const event of loopEvents(stream(messages))) last = event;
    return last?.type === "result" ? last : undefined;
  };
  const limited = await lastOf([said("m1", "unknown", "API Error: 400 You have reached\n your specified API usage limits."), end]);
  assert.deepEqual([limited?.api_error, limited?.api_error_text], ["unknown", "API Error: 400 You have reached your specified API usage limits."]);
  const recovered = await lastOf([said("m1", "unknown", "API Error: 500"), said("m2", undefined, "a normal reply"), end]);
  assert.deepEqual([recovered?.api_error, recovered?.api_error_text], [undefined, undefined]);
});

// --- CA31: the recall and read prompts, the token's opaque part, and DR-CA3's reading of a bare id. ---

test("CA31 AC-CA3.4: the opaque part is the SDK's session id, and one the adapter can't read is refused", () => {
  assert.equal(writeOpaque("8f3a2c1e-0b4d-4e5f-9a6b-7c8d9e0f1a2b"), "8f3a2c1e-0b4d-4e5f-9a6b-7c8d9e0f1a2b");
  assert.equal(readOpaque(writeOpaque("sess-1")), "sess-1");
  for (const bad of ["", " ", "sess 1", "sess-1\n", "../sess-1", "a".repeat(257)]) assert.equal(readOpaque(bad), null, JSON.stringify(bad));
});

test("CA31 DR-CA3: a bare session_id is the Claude loop's pause, whole; a labelled one is its label's", () => {
  const labels = ["ldatm-app", "ldatm-app/scripted"];
  assert.deepEqual(readPauseSession("8f3a2c1e-0b4d-4e5f-9a6b-7c8d9e0f1a2b", labels), { label: "ldatm-app", opaque: "8f3a2c1e-0b4d-4e5f-9a6b-7c8d9e0f1a2b" });
  assert.deepEqual(readPauseSession("sess-1", labels), { label: "ldatm-app", opaque: "sess-1" });
  assert.deepEqual(readPauseSession("ldatm-app:sess-1", labels), { label: "ldatm-app", opaque: "sess-1" });
  assert.deepEqual(readPauseSession("ldatm-app/scripted:3", labels), { label: "ldatm-app/scripted", opaque: "3" });
  // A label the composition root can't build is no label: the whole value is the Claude loop's opaque part, which it can't read.
  assert.deepEqual(readPauseSession("other-loop:7", labels), { label: "ldatm-app", opaque: "other-loop:7" });
  assert.equal(readOpaque("other-loop:7"), null);
  assert.equal(readPauseSession("", labels), null);
});

test("CA31: the recall and read prompts fill their one slot with the paused call's id, as runner.ts fills them", () => {
  assert.equal(fillRecall("Call {{tool_use_id}} again.\n", "toolu_01"), "Call toolu_01 again.");
  assert.equal(fillRead("Read for {{tool_use_id}}.", "toolu_02"), "Read for toolu_02.");
  assert.throws(() => fillRecall("no slot", "toolu_01"), /resume-recall\.md must hold \{\{tool_use_id\}\} exactly once/);
  assert.throws(() => fillRead("{{tool_use_id}} {{tool_use_id}}", "toolu_01"), /resume-read\.md must hold/);
  assert.equal(fillRecall("{{tool_use_id}}", "$&$1"), "$&$1", "the id goes in literally");
  assert.equal(recallPrompt("toolu_01"), runnerRecall("toolu_01"));
  assert.equal(readPrompt("toolu_01"), runnerRead("toolu_01"));
  assert.ok(TOOL_USE_ID.test("toolu_01AbC-_9") && !TOOL_USE_ID.test("toolu 01") && !TOOL_USE_ID.test(""));
});

// --- CA32: a tool host that calls a dispatcher instead of callTool. The model reads today's words, built from the helper's result. ---

async function handlerText(tools: ReturnType<typeof buildAuthorTools>, name: string, args: Record<string, unknown>): Promise<{ text: string; isError: boolean }> {
  const def = tools.find((item) => item.name === name);
  assert.ok(def, `no registered tool ${name}`);
  const out = await def.handler(args, {});
  return { text: out.content.map((block) => (block.type === "text" ? block.text : "")).join(""), isError: out.isError === true };
}

test("CA32 AC-CA6.1: a host with call and no ctx runs each tool through call, and the model reads the words callTool's result gives today", async () => {
  const calls: Array<[string, Record<string, unknown>]> = [];
  const replies: Record<string, ToolResult> = {
    observe: { exit_code: 0, stdout: '{"ok":true}' },
    lint: { exit_code: 0, stdout: "", text: "lint passed" },
    act: { exit_code: 2, stdout: '{"refused":"stale_observe","next":"observe","sentence":"Observe first."}', error: "refused" },
  };
  const seen: string[] = [];
  const host: ToolHost = {
    call: async (name, args) => {
      calls.push([name, args]);
      const reply = replies[name];
      if (reply === undefined) throw new Error("spawn python ENOENT");
      return reply;
    },
    onResult: (name, result) => seen.push(`${name}:${result.exit_code}`),
    onFault: (name) => seen.push(`${name}:fault`),
  };
  const tools = buildAuthorTools(host);
  assert.deepEqual(await handlerText(tools, "observe", { step_index: 1 }), { text: JSON.stringify({ exit_code: 0, stdout: '{"ok":true}', record: null }), isError: false });
  assert.deepEqual(await handlerText(tools, "lint", {}), { text: "lint passed", isError: false });
  const refused = await handlerText(tools, "act", { step_index: 1 });
  assert.equal(refused.isError, true);
  assert.equal(refused.text, `act failed: refused. ${JSON.stringify({ exit_code: 2, stdout: replies.act?.stdout, record: null })} Next: observe. Observe first.`);
  assert.deepEqual(await handlerText(tools, "stamp", {}), { text: "stamp failed: spawn python ENOENT. The helper could not run, so the run ends here. Do not call another tool.", isError: true });
  assert.deepEqual(calls.map(([name]) => name), ["observe", "lint", "act", "stamp"]);
  assert.deepEqual(calls[0]?.[1], { step_index: 1 });
  assert.deepEqual(seen, ["observe:0", "lint:0", "act:2", "stamp:fault"]);
});

test("CA32: a call after the run ended is not run; the host hears of it with the call's input, so a dispatcher can list it", async () => {
  const refused: Array<[string, Record<string, unknown> | undefined]> = [];
  const host: ToolHost = {
    call: async () => assert.fail("a call after the end ran"),
    stopped: () => true,
    onRefused: async (name, args) => {
      refused.push([name, args]);
    },
  };
  assert.deepEqual(await handlerText(buildAuthorTools(host), "observe", { step_index: 2 }), { text: "observe was not run: the run already ended. Do not call another tool.", isError: true });
  assert.deepEqual(refused, [["observe", { step_index: 2 }]]);
});

// --- CA33: claudeLoop(deps), the AuthorLoop over query(). ---

/** A dispatcher as the driver builds one, by hand: it logs every call and every ask reading, with the id each came with. */
function dispatcher(options: { allowed?: readonly string[]; reading?: AskReading; results?: Record<string, ToolResult> } = {}): ToolDispatcher & { log: string[] } {
  const log: string[] = [];
  const allowed = options.allowed ?? ["observe", "act", "write_plan", "stamp", "lint", "finalize", "ask", "read_answer"];
  return {
    log,
    allowed,
    askState: async (_input, callId) => {
      log.push(`askState ${callId}`);
      return options.reading ?? { status: "answered" };
    },
    call: async (name, _input, callId) => {
      log.push(`call ${name} ${callId}`);
      if (!allowed.includes(name)) return { ok: false, text: `${name} refused: not one of the tools this segment may call` };
      const helper = options.results?.[name] ?? { exit_code: 0, stdout: "{}" };
      return { ok: helper.exit_code === 0, text: "{}", helper };
    },
  };
}

const NO_SINK: TraceSink = { modelTurn: () => {}, thinking: () => {} };
const CAPS = { turns: 40, usd: 5, ms: 60_000 };

function segment(start: SegmentInput["start"], tools: ToolDispatcher = dispatcher(), more: Partial<SegmentInput> = {}): SegmentInput {
  return { runId: "run-1", runDir: os.tmpdir(), modelId: "model-m", systemPrompt: "SYSTEM", start, caps: CAPS, tools, trace: NO_SINK, signal: new AbortController().signal, ...more };
}

const FIRST = { kind: "first", message: "Author the test." } as const;
const TOKEN: ResumeToken = { adapter: "ldatm-app", open: { kind: "ask", id: "ask-0001", callId: "toolu_01", callName: "mcp__ldatm__ask" }, opaque: "sess-1" };
const ASK_INPUT = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The row.", reason: "No row says so.", rows: ["row-1"], observe_path: "sources/observe-0002.xml" };

test("CA33 AC-CA3.10: the Claude loop's label is ldatm-app, and its capabilities are pause, read, thinking and reported spend", () => {
  const loop = claudeLoop();
  assert.equal(loop.label, "ldatm-app");
  assert.deepEqual(loop.capabilities(), { pause: true, read: true, thinking: true, spend: "reported" });
});

test("CA33 AC-CA3.1: an SDK iteration that throws before a result is a fault of class other, named by the error's class, and never a throw", async () => {
  const { query } = fakeQuery(async function* () {
    yield { type: "session", session_id: "sess-1" };
    yield { type: "step", session_id: "sess-1" };
    throw new TypeError("the stream broke");
  });
  const out = await claudeLoop({ query, transcriptSpend: async () => 0.25 }).run(segment(FIRST));
  assert.equal(out.kind, "fault");
  assert.equal(out.kind === "fault" && out.class, "other");
  assert.equal(out.kind === "fault" && out.reason, "TypeError");
  assert.deepEqual([out.usage.turns, out.usage.usd, out.logRef], [1, 0.25, "sess-1"]);
});

test("CA33 AC-CA3.2: a usage-limit or auth error on the result is that fault, with the API's line, and the query is made once", async () => {
  for (const [code, text, cls] of [["unknown", "API Error: 400 You have reached your specified API usage limits.", "usage_limit"], ["authentication_failed", "Invalid API key", "auth"]] as const) {
    const { query, seen } = fakeQuery(async function* (sdk) {
      await sdk.call("observe", { step_index: 1 });
      yield result("error_during_execution", { is_error: true, api_error: code, api_error_text: text });
    });
    const out = await claudeLoop({ query }).run(segment(FIRST));
    assert.equal(out.kind === "fault" && out.class, cls);
    assert.ok(out.kind === "fault" && out.reason.includes(code), out.kind === "fault" ? out.reason : out.kind);
    assert.equal(seen.length, 1, "never retried");
  }
});

test("CA33 AC-CA3.3: when the driver aborts, the query is aborted and the segment ends cancelled with its turns and its spend from the transcript", async () => {
  const driver = new AbortController();
  const { query, seen } = fakeQuery(async function* (sdk) {
    yield { type: "session", session_id: "sess-9" };
    yield { type: "step", session_id: "sess-9" };
    yield { type: "step", session_id: "sess-9" };
    setImmediate(() => driver.abort());
    await sdk.stall();
  });
  const asked: Array<[string, number]> = [];
  const out = await claudeLoop({ query, transcriptSpend: async (id, floor) => (asked.push([id, floor]), 0.75) }).run(segment(FIRST, dispatcher(), { signal: driver.signal }));
  assert.deepEqual([out.kind, out.kind === "stopped" && out.reason], ["stopped", "cancelled"]);
  assert.deepEqual([out.usage.turns, out.usage.usd, out.usage.usdMissing], [2, 0.75, undefined]);
  assert.equal(seen[0]?.options.abortController?.signal.aborted, true, "the query was aborted");
  assert.deepEqual(asked, [["sess-9", 0]]);
  // With no transcript total, the outcome says the spend is missing.
  const again = fakeQuery(async function* (sdk) {
    yield { type: "session", session_id: "sess-9" };
    setImmediate(() => driver2.abort());
    await sdk.stall();
  });
  const driver2 = new AbortController();
  const missing = await claudeLoop({ query: again.query, transcriptSpend: async () => null }).run(segment(FIRST, dispatcher(), { signal: driver2.signal }));
  assert.deepEqual([missing.usage.usd, missing.usage.usdMissing], [0, true]);
});

test("CA33 AC-CA3.4: a token the adapter can't read is a fault of class other, and no query is made", async () => {
  const { query, seen } = fakeQuery(async function* () {
    yield result("success");
  });
  const loop = claudeLoop({ query });
  const bad: ResumeToken[] = [
    { ...TOKEN, opaque: "" },
    { ...TOKEN, opaque: "not a session id" },
    { ...TOKEN, adapter: "ldatm-app/scripted" },
    { ...TOKEN, open: { kind: "ask", id: "ask-0001" } },
    { ...TOKEN, open: { kind: "ask", id: "ask-0001", callId: "toolu 01" } },
  ];
  for (const token of bad) {
    for (const start of [{ kind: "resume", token, answer: "" }, { kind: "read", token, prompt: "" }] as const) {
      const out = await loop.run(segment(start));
      assert.equal(out.kind === "fault" && out.class, "other", JSON.stringify(token));
    }
  }
  assert.equal(seen.length, 0);
});

test("CA33 AC-CA3.7: the segment's caps are maxTurns and maxBudgetUsd, its time cap stops it as stop_loss_minutes, and no spend left makes no query", async () => {
  const fired = { at: (): void => {} };
  const { query, seen } = fakeQuery(async function* (sdk) {
    yield { type: "session", session_id: "sess-1" };
    setImmediate(() => fired.at());
    await sdk.stall();
  });
  const timer: TimerFn = (fire, ms) => {
    assert.equal(ms, 90_000);
    fired.at = fire;
    return () => {};
  };
  const out = await claudeLoop({ query, timer, transcriptSpend: async () => 1 }).run(segment(FIRST, dispatcher(), { caps: { turns: 12, usd: 3.5, ms: 90_000 } }));
  assert.deepEqual([out.kind, out.kind === "stopped" && out.reason], ["stopped", "stop_loss_minutes"]);
  assert.deepEqual([seen[0]?.options.maxTurns, seen[0]?.options.maxBudgetUsd], [12, 3.5]);
  for (const [caps, reason] of [[{ ...CAPS, usd: 0 }, "stop_loss_usd"], [{ ...CAPS, turns: 0 }, "max_turns"], [{ ...CAPS, ms: 0 }, "stop_loss_minutes"]] as const) {
    const none = await claudeLoop({ query }).run(segment(FIRST, dispatcher(), { caps }));
    assert.deepEqual([none.kind, none.kind === "stopped" && none.reason], ["stopped", reason]);
  }
  assert.equal(seen.length, 1);
});

test("CA33 AC-CA3.8: an ask the gate defers ends the segment paused, with the call's id, the SDK's name for the tool and the session id in the token", async () => {
  const tools = dispatcher({ reading: { status: "pending" } });
  const { query } = fakeQuery(async function* (sdk) {
    yield { type: "session", session_id: "sess-7" };
    const called = await sdk.call("ask", ASK_INPUT, "toolu_07");
    yield deferredResult(called, { session_id: "sess-7", num_turns: 3, total_cost_usd: 1.25 });
  });
  const out = await claudeLoop({ query }).run(segment(FIRST, tools));
  assert.equal(out.kind, "paused");
  assert.equal(out.kind === "paused" && out.pause, "ask");
  assert.deepEqual(out.kind === "paused" && out.token, { adapter: "ldatm-app", open: { kind: "ask", id: "", stepIndex: 1, callId: "toolu_07", callName: "mcp__ldatm__ask" }, opaque: "sess-7" });
  assert.deepEqual([out.usage.turns, out.usage.usd, out.logRef], [3, 1.25, "sess-7"]);
  assert.deepEqual(tools.log, ["askState toolu_07"], "the gate read the ask through the dispatcher, and the call never ran");
});

test("CA33: an ask the gate allows runs through the dispatcher under the gate's id, so the reading is taken once", async () => {
  const tools = dispatcher({ reading: { status: "answered" } });
  const { query } = fakeQuery(async function* (sdk) {
    const called = await sdk.call("ask", ASK_INPUT, "toolu_11");
    assert.equal(called.kind, "ran");
    await sdk.call("observe", { step_index: 2 }, "toolu_12");
    yield result("success");
  });
  const out = await claudeLoop({ query }).run(segment(FIRST, tools));
  assert.deepEqual([out.kind, out.kind === "stopped" && out.reason], ["stopped", "ended_without_finalize"]);
  assert.equal(tools.log[0], "askState toolu_11");
  assert.equal(tools.log[1], "call ask toolu_11");
  assert.match(tools.log[2] ?? "", /^call observe \S+$/);
});

test("CA33 AC-CA3.9: a resume resumes the opaque session with the deferred call skipped and today's recall prompt; a read uses today's read options and read prompt", async () => {
  const { query, seen } = fakeQuery(async function* () {
    yield result("success");
  });
  const loop = claudeLoop({ query });
  await loop.run(segment({ kind: "resume", token: TOKEN, answer: "{}" }));
  await loop.run(segment({ kind: "read", token: TOKEN, prompt: "" }, dispatcher(), { caps: { ...CAPS, turns: 40 } }));
  const [resumed, read] = seen;
  assert.equal(resumed?.options.resume, "sess-1");
  assert.equal(resumed?.options.env?.[SKIP_DEFERRED_ON_RESUME], "1");
  assert.equal(resumed?.prompt, recallPrompt("toolu_01"));
  assert.deepEqual(resumed?.options.allowedTools, allowedToolNames());
  assert.equal(read?.options.resume, "sess-1");
  assert.equal(read?.prompt, readPrompt("toolu_01"));
  assert.deepEqual(read?.options.allowedTools, readAllowedToolNames());
  assert.equal(read?.options.maxTurns, READ_TURN_CAP, "the read turn cap, under the run's own");
  assert.equal(registeredPreToolUseHooks(read?.options ?? {})[0], readSetGuard);
});

test("CA33 AC-CA6.1: for the same inputs the adapter's options deep-equal authorOptions' and readOptions', the hooks compared by what they register", async () => {
  const { query, seen } = fakeQuery(async function* () {
    yield result("success");
  });
  const loop = claudeLoop({ query });
  // What the driver hands a segment is what is left: the spend cap less the earlier spend, and the turn cap less the earlier turns.
  const stopLossUsd = 25;
  const spent = { spentUsd: 1.5, turns: 4 };
  await loop.run(segment(FIRST, dispatcher(), { caps: { turns: TURN_CAP, usd: spendCap(stopLossUsd), ms: 60_000 } }));
  await loop.run(segment({ kind: "resume", token: TOKEN, answer: "" }, dispatcher(), { caps: { turns: TURN_CAP - spent.turns, usd: spendCap(stopLossUsd) - spent.spentUsd, ms: 60_000 } }));
  await loop.run(segment({ kind: "read", token: TOKEN, prompt: "" }, dispatcher(), { caps: { turns: TURN_CAP - spent.turns, usd: spendCap(stopLossUsd) - spent.spentUsd, ms: 60_000 } }));
  const gate: HookCallback = async () => ({});
  // As the runner builds them: an abort controller and the author server, beside the ask gate.
  const server = createAuthorServer({ call: async () => ({ exit_code: 0, stdout: "" }) });
  const base = { model: "model-m", cwd: os.tmpdir(), stopLossUsd, systemPrompt: "SYSTEM", askGate: gate, abortController: new AbortController(), mcpServers: { [AUTHOR_SERVER]: server } };
  const today = [
    authorOptions(base),
    authorOptions({ ...base, resume: { sessionId: "sess-1", ...spent } }),
    readOptions({ ...base, resume: { sessionId: "sess-1", ...spent } }),
  ];
  const comparable = (options: Options) => {
    const { hooks, mcpServers, abortController, ...rest } = options;
    const [guard, ask] = hooks?.PreToolUse ?? [];
    return { ...rest, guard: guard?.hooks, guardBlocks: guard?.onFailure, askMatcher: ask?.matcher, askBlocks: ask?.onFailure, askHooks: ask?.hooks.length, servers: Object.keys(mcpServers ?? {}), aborts: abortController !== undefined };
  };
  assert.equal(seen.length, 3);
  for (const [at, options] of today.entries()) assert.deepEqual(comparable(seen[at]?.options ?? {}), comparable(options), `start ${at + 1}`);
});

// --- CA34, FF-28.13: DR-CA1, row by row. Each row's faked result gives the row's outcome, and fromOutcome the row's ending. ---

type Row = {
  name: string;
  /** What the faked query ends with: a result, or no result and the time cap or the driver's abort. */
  ends: LoopEvent | "time" | "abort";
  outcome: { kind: SegmentOutcome["kind"]; detail?: string };
  /** The run's ending, as today; null where DR-CA1 says the driver's own ending wins. */
  ending: { kind: RunEnding["kind"]; detail?: string } | null;
};

const DEFERRED = { id: "toolu_03", name: "mcp__ldatm__ask", input: ASK_INPUT };
const USAGE_LIMIT = { api_error: "unknown", api_error_text: "API Error: 400 You have reached your specified API usage limits." };

const DR_CA1: Row[] = [
  { name: "tool_deferred_unavailable", ends: result("success", { stop_reason: "tool_deferred_unavailable" }), outcome: { kind: "paused", detail: "unavailable" }, ending: { kind: "paused_unavailable" } },
  { name: "tool_deferred_unavailable as terminal_reason", ends: result("success", { terminal_reason: "tool_deferred_unavailable" }), outcome: { kind: "paused", detail: "unavailable" }, ending: { kind: "paused_unavailable" } },
  { name: "a usage limit, any subtype", ends: result("error_during_execution", { is_error: true, ...USAGE_LIMIT }), outcome: { kind: "fault", detail: "usage_limit" }, ending: { kind: "api_stop", detail: "usage_limit" } },
  { name: "an auth fault, any subtype", ends: result("success", { is_error: true, api_error: "authentication_failed" }), outcome: { kind: "fault", detail: "auth" }, ending: { kind: "api_stop", detail: "auth" } },
  { name: "success with is_error", ends: result("success", { is_error: true }), outcome: { kind: "fault", detail: "other" }, ending: { kind: "runner_error" } },
  { name: "success, tool_deferred, with deferred_tool_use", ends: result("success", { stop_reason: "tool_deferred", deferred_tool_use: DEFERRED }), outcome: { kind: "paused", detail: "ask" }, ending: { kind: "deferred" } },
  { name: "success, tool_deferred, without deferred_tool_use", ends: result("success", { stop_reason: "tool_deferred" }), outcome: { kind: "fault", detail: "other" }, ending: { kind: "runner_error" } },
  { name: "success, stop_reason refusal", ends: result("success", { stop_reason: "refusal" }), outcome: { kind: "fault", detail: "refusal" }, ending: { kind: "runner_error", detail: "refusal" } },
  { name: "success, any other", ends: result("success", { stop_reason: "end_turn" }), outcome: { kind: "stopped", detail: "ended_without_finalize" }, ending: { kind: "ended_without_finalize" } },
  { name: "error_max_turns", ends: result("error_max_turns", { is_error: true }), outcome: { kind: "stopped", detail: "max_turns" }, ending: { kind: "max_turns" } },
  { name: "error_max_budget_usd", ends: result("error_max_budget_usd", { is_error: true }), outcome: { kind: "stopped", detail: "stop_loss_usd" }, ending: { kind: "stop_loss_usd" } },
  { name: "error_during_execution", ends: result("error_during_execution", { is_error: true }), outcome: { kind: "fault", detail: "other" }, ending: { kind: "runner_error" } },
  { name: "error_max_structured_output_retries", ends: result("error_max_structured_output_retries", { is_error: true }), outcome: { kind: "stopped", detail: "ended_without_finalize" }, ending: { kind: "ended_without_finalize" } },
  { name: "no result, the time cap fired", ends: "time", outcome: { kind: "stopped", detail: "stop_loss_minutes" }, ending: { kind: "stop_loss_minutes" } },
  { name: "no result, the driver aborted", ends: "abort", outcome: { kind: "stopped", detail: "cancelled" }, ending: null },
];

function outcomeDetail(out: SegmentOutcome): string | undefined {
  if (out.kind === "paused") return out.pause;
  if (out.kind === "stopped") return out.reason;
  if (out.kind === "fault") return out.class;
  return undefined;
}

function endingDetail(ending: RunEnding): string | undefined {
  if (ending.kind === "api_stop") return ending.fault;
  if (ending.kind === "runner_error" && ending.className === "refusal") return "refusal";
  return undefined;
}

/** What is wrong with the adapter and fromOutcome against these rows; an empty list when every row holds. */
async function rowProblems(rows: readonly Row[]): Promise<string[]> {
  const problems: string[] = [];
  for (const row of rows) {
    const driver = new AbortController();
    const fire = { now: (): void => {} };
    const { query } = fakeQuery(async function* (sdk) {
      yield { type: "session", session_id: "sess-1" };
      yield { type: "step", session_id: "sess-1" };
      if (typeof row.ends !== "string") {
        yield row.ends;
        return;
      }
      setImmediate(() => (row.ends === "time" ? fire.now() : driver.abort()));
      await sdk.stall();
    });
    const timer: TimerFn = (onFire) => {
      fire.now = onFire;
      return () => {};
    };
    const out = await claudeLoop({ query, timer, transcriptSpend: async () => 0.5 }).run(segment(FIRST, dispatcher(), { signal: driver.signal }));
    const got = { kind: out.kind, detail: outcomeDetail(out) };
    if (got.kind !== row.outcome.kind || got.detail !== row.outcome.detail) problems.push(`${row.name}: outcome ${got.kind} ${String(got.detail)}, not ${row.outcome.kind} ${String(row.outcome.detail)}`);
    if (row.ending === null) continue;
    const ending = fromOutcome(out, { spentUsd: 0, turns: 0, activeMs: 0, toolCalls: [] });
    if (ending.kind !== row.ending.kind || (row.ending.detail !== undefined && endingDetail(ending) !== row.ending.detail)) {
      problems.push(`${row.name}: ending ${ending.kind} ${String(endingDetail(ending))}, not ${row.ending.kind} ${String(row.ending.detail)}`);
    }
  }
  return problems;
}

test("ADR 0028 FF-28.13: DR-CA1 row by row: each SDK result gives its outcome through the Claude adapter, and fromOutcome gives today's ending", async () => {
  assert.deepEqual(await rowProblems(DR_CA1), []);
  // The bad example: a copy of the table with two rows' outcomes swapped fails on both.
  const swapped = DR_CA1.map((row) => ({ ...row }));
  const [a, b] = [swapped[8], swapped[9]];
  assert.ok(a && b);
  [a.outcome, b.outcome] = [b.outcome, a.outcome];
  const problems = await rowProblems(swapped);
  assert.deepEqual(problems.map((line) => line.split(":")[0]), ["success, any other", "error_max_turns"], problems.join("\n"));
});

// --- CA35: model rows. One model_turn per text block and one thinking per thinking block, with part, turn and stop reason. ---

/** An assistant message as the SDK streams one: one completed block, several messages to one id. Only the fields loopEvents reads. */
function assistant(id: string, content: unknown[], stop: string | null = null): SDKMessage {
  return { type: "assistant", session_id: "sess-1", parent_tool_use_id: null, uuid: `u-${id}`, message: { id, content, stop_reason: stop } } as unknown as SDKMessage;
}

function sdkRun(messages: SDKMessage[]): QueryFn {
  return () =>
    loopEvents(
      (async function* () {
        yield* messages;
      })(),
    );
}

function sink(): TraceSink & { rows: Array<Record<string, unknown>> } {
  const rows: Array<Record<string, unknown>> = [];
  return {
    rows,
    modelTurn: (row) => rows.push({ type: "model_turn", ...row }),
    thinking: (row) => rows.push({ type: "thinking", ...row }),
  };
}

const PLANTED = { step_index: 1, candidate_id: "planted-row-77", rung: "id", gesture: "type", text: "hunter-two" };

test("CA35 AC-CA5.1 to AC-CA5.3: a model row per text and thinking block, with its part, turn and stop reason; typed text is [typed], and no tool input is in a row", async () => {
  const end = { type: "result", subtype: "success", session_id: "sess-1", num_turns: 2, total_cost_usd: 0.5, is_error: false, stop_reason: "end_turn", result: "done" } as unknown as SDKMessage;
  const messages = [
    assistant("m1", [{ type: "thinking", thinking: "I should look first.", signature: "sig" }]),
    assistant("m1", [{ type: "text", text: "I will type hunter-two into the field." }]),
    assistant("m1", [{ type: "tool_use", id: "toolu_01", name: "mcp__ldatm__act", input: PLANTED }], "tool_use"),
    assistant("m2", [{ type: "text", text: "Done: hunter-two is in." }, { type: "redacted_thinking", data: "x" }], "end_turn"),
    end,
  ];
  for (const [start, part] of [[FIRST, "author"], [{ kind: "read", token: TOKEN, prompt: "" }, "read"]] as const) {
    const trace = sink();
    const out = await claudeLoop({ query: sdkRun(messages) }).run(segment(start, dispatcher(), { trace }));
    assert.equal(out.kind, "stopped");
    assert.deepEqual(trace.rows, [
      { type: "thinking", part, turn: 1, text: "I should look first." },
      { type: "model_turn", part, turn: 1, text: "I will type [typed] into the field." },
      { type: "model_turn", part, turn: 2, text: "Done: [typed] is in.", stopReason: "end_turn" },
    ]);
    const all = JSON.stringify(trace.rows);
    for (const value of ["planted-row-77", "hunter-two", "toolu_01", "gesture"]) assert.ok(!all.includes(value), `${value} is in a model row`);
  }
});

test("CA35 AC-CA5.1: text typed through the act tool in an earlier turn is [typed] in a later row too", async () => {
  const trace = sink();
  const { query } = fakeQuery(async function* (sdk) {
    yield { type: "step", session_id: "sess-1" };
    await sdk.call("act", PLANTED);
    yield { type: "step", session_id: "sess-1" };
    yield* loopEvents(
      (async function* () {
        yield assistant("m2", [{ type: "text", text: "I typed hunter-two." }]);
      })(),
    );
    yield result("success");
  });
  await claudeLoop({ query }).run(segment(FIRST, dispatcher(), { trace }));
  assert.deepEqual(trace.rows.map((row) => row.text), ["I typed [typed]."]);
});
