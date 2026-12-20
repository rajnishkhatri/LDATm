import assert from "node:assert/strict";
import test from "node:test";

import type { ChatInput, ChatMessage, ChatReply, ModelClient, ToolCall } from "../src/adapters/lean/client.js";
import { LEAN_LABEL, leanLoop, type Timer } from "../src/adapters/lean/loop.js";
import type { SegmentInput, SegmentOutcome, ToolResult, TraceSink } from "../src/ports/author-loop.js";
import { toolDispatcher, tracedDispatcher } from "../src/stages/dispatcher.js";
import { refusedInputText, toolResultText } from "../src/tool-text.js";
import type { RowBody } from "../src/wire/events.js";

// LL31 to LL35 (spec ldatm-author-lean-loop, AC-LL4, AC-LL5, AC-LL7, AC-LL8.2, and AC-LL2's classes as the loop hands
// them on; plan §3.2): the lean loop without pause, resume or read, which are wave 4's. The model client is a script
// of replies, so there is no HTTP here; the clock and the time-cap timer are fakes; the dispatcher is a list. No model
// is called, no address is reached and no key is read.

const ALL = ["observe", "act", "write_plan", "stamp", "lint", "ask", "read_answer", "finalize"];
/** A made-up row's prices, in US dollars per million tokens. */
const PRICES = { usd_per_mtok_in: 3, usd_per_mtok_out: 15 };
const START = 5_000_000;
const CAPS = { turns: 40, usd: 5, ms: 60_000 };
const USAGE = { input: 1000, output: 100 };

/** One scripted answer of the model client: a reply, or a function that makes one from the request (it may throw or wait). */
type Step = ChatReply | ((input: ChatInput) => ChatReply | Promise<ChatReply>);

let endpointIds = 0;
/** A tool call as an endpoint sends one. `args` that is text is sent as it is, so a test can send arguments that aren't JSON. */
function call(name: string, args: unknown = {}): ToolCall {
  endpointIds += 1;
  return { id: `endpoint-call-${endpointIds}`, name, argumentsText: typeof args === "string" ? args : JSON.stringify(args) };
}

/** A reply with usable token counts. */
function say(text: string, toolCalls: ToolCall[] = [], finish = toolCalls.length > 0 ? "tool_calls" : "stop"): ChatReply {
  return { ok: true, text, toolCalls, finish, usage: USAGE };
}

type Dispatched = { name: string; input: unknown; callId: string; signal?: AbortSignal };
type Row = { kind: "model_turn" | "thinking"; part: string; turn: number; text: string; stopReason?: string };
type Tools = (name: string, input: unknown, callId: string) => ToolResult | Promise<ToolResult>;

/** A helper result that worked, as the dispatcher hands one on. */
const worked = (stdout = "{}"): ToolResult => ({ ok: true, text: stdout, helper: { exit_code: 0, stdout } });

function world(steps: Step[], options: { allowed?: readonly string[]; tools?: Tools; prices?: typeof PRICES } = {}) {
  let now = START;
  const requests: Array<{ messages: ChatMessage[]; tools: string[]; deadline: number; signal: AbortSignal }> = [];
  const client: ModelClient = {
    chat: async (input) => {
      // The loop hands the same list each time and adds to it, so each request is copied as it was sent.
      requests.push({ messages: structuredClone(input.messages), tools: input.tools.map((item) => item.name), deadline: input.deadline, signal: input.signal });
      const next = steps.shift();
      if (next === undefined) throw new Error("the scripted client has no reply left");
      return typeof next === "function" ? next(input) : next;
    },
  };
  const dispatched: Dispatched[] = [];
  const rows: Row[] = [];
  const timers: Array<{ fire: () => void; ms: number; cleared: boolean }> = [];
  const timer: Timer = (fire, ms) => {
    const made = { fire, ms, cleared: false };
    timers.push(made);
    return () => {
      made.cleared = true;
    };
  };
  const allowed = options.allowed ?? ALL;
  const loop = leanLoop({ client, prices: options.prices ?? PRICES, now: () => now, timer });
  const segment = (over: Partial<SegmentInput> = {}): SegmentInput => ({
    runId: "run-1",
    runDir: "/nowhere/run-1",
    modelId: "made-up-model",
    systemPrompt: "SYSTEM",
    start: { kind: "first", message: "FIRST" },
    caps: CAPS,
    tools: {
      allowed,
      askState: async () => Promise.reject(new Error("the lean loop reads no ask state")),
      call: async (name, input, callId, signal) => {
        dispatched.push({ name, input, callId, ...(signal !== undefined ? { signal } : {}) });
        if (!allowed.includes(name)) return { ok: false, text: `${name} refused: not one of the tools this segment may call` };
        return options.tools !== undefined ? options.tools(name, input, callId) : worked();
      },
    },
    trace: {
      modelTurn: (row) => rows.push({ kind: "model_turn", ...row }),
      thinking: (row) => rows.push({ kind: "thinking", ...row }),
    },
    signal: new AbortController().signal,
    ...over,
  });
  return { loop, segment, requests, dispatched, rows, timers, advance: (ms: number) => { now += ms; } };
}

function usageOk(out: SegmentOutcome): void {
  for (const value of [out.usage.turns, out.usage.usd, out.usage.ms]) assert.ok(Number.isFinite(value) && value >= 0, JSON.stringify(out.usage));
}

// --- LL31: a start, a finish, and the ways a segment ends by itself ---

test("LL31 AC-LL4.9: a reply that calls finalize ends the segment finalized, with one model call", async () => {
  const w = world([say("Done.", [call("finalize")])]);
  const out = await w.loop.run(w.segment());
  assert.equal(out.kind, "finalized");
  assert.equal(w.requests.length, 1);
  assert.deepEqual(w.dispatched.map((item) => item.name), ["finalize"]);
  assert.equal(out.usage.turns, 1, "AC-LL4.10: one reply is one turn");
  usageOk(out);
  // The first request: the system prompt once, first, then the first message; every allowed tool is offered (AC-LL5.4).
  assert.deepEqual(w.requests[0]?.messages, [{ role: "system", content: "SYSTEM" }, { role: "user", content: "FIRST" }]);
  assert.deepEqual(w.requests[0]?.tools, ALL);
  assert.equal(w.requests[0]?.deadline, START + CAPS.ms, "the deadline is a time on the loop's clock");
});

test("LL31 AC-LL4.9: later tool calls of the reply that finalized don't run, and a finalize that failed doesn't end the segment", async () => {
  const w = world([say("", [call("finalize"), call("observe", { step_index: 1 })])]);
  assert.equal((await w.loop.run(w.segment())).kind, "finalized");
  assert.deepEqual(w.dispatched.map((item) => item.name), ["finalize"]);

  const failed = world([say("", [call("finalize")]), say("It was refused.")], { tools: () => ({ ok: false, text: "refused", helper: { exit_code: 2, stdout: "{}" } }) });
  const out = await failed.loop.run(failed.segment());
  assert.equal(out.kind === "stopped" && out.reason, "ended_without_finalize");
  assert.equal(failed.requests.length, 2);
});

test("LL31 AC-LL4.8: a reply with no tool call ends the segment ended_without_finalize", async () => {
  const w = world([say("I have nothing to do.")]);
  const out = await w.loop.run(w.segment());
  assert.equal(out.kind === "stopped" && out.reason, "ended_without_finalize");
  assert.equal(out.usage.turns, 1);
  assert.equal(w.requests.length, 1);
  assert.deepEqual(w.dispatched, []);
});

test("LL31 AC-LL4.7: a client that throws, and a dispatcher that throws, give a fault of class other, and run doesn't throw", async () => {
  for (const step of [() => { throw new TypeError("a made-up client failure with words that must not be repeated"); }, () => Promise.reject(new Error("rejected"))] as Step[]) {
    const w = world([step]);
    const out = await w.loop.run(w.segment());
    assert.equal(out.kind === "fault" && out.class, "other");
    assert.equal(out.usage.turns, 0, "no reply came, so no turn ran");
    usageOk(out);
    // The reason is fixed words and the error's class name, never its message.
    assert.match(out.kind === "fault" ? out.reason : "", /^loop_error (TypeError|Error)$/);
  }
  const w = world([say("", [call("observe", { step_index: 0 })])], { tools: () => { throw new Error("the dispatcher broke"); } });
  const out = await w.loop.run(w.segment());
  assert.equal(out.kind === "fault" && out.class, "other");
  assert.equal(out.usage.turns, 1, "the fault carries the turns that ran");
});

test("LL31 AC-LL8.2: the loop reports its label and what it can do", () => {
  const w = world([]);
  assert.equal(LEAN_LABEL, "ldatm-app/lean");
  assert.equal(w.loop.label, LEAN_LABEL);
  assert.deepEqual(w.loop.capabilities(), { pause: true, read: true, thinking: false, spend: "estimated" });
});

// --- LL32: tool calls ---

/** The tool messages of a request, as the model reads them: the endpoint's id of each call and the text. */
function results(messages: ChatMessage[] | undefined): Array<[id: string, text: string]> {
  return (messages ?? []).flatMap((message): Array<[string, string]> => (message.role === "tool" ? [[message.toolCallId, message.content]] : []));
}

test("LL32 AC-LL5.2: arguments that aren't a JSON object, and an input the strict schema refuses, are answered without a dispatcher call", async () => {
  const calls = [
    call("observe", "{not json"),
    call("observe", "[1, 2]"),
    call("observe", { step_index: 0, extra: 1 }),
    call("act", { step_index: 0 }),
    call("ask", { observe_path: "sources/observe-1.json", step_index: 0, decisions: "not a list" }),
    call("ask", { observe_path: "sources/observe-1.json", step_index: 1 }),
  ];
  const w = world([say("", calls), say("I will fix them.")]);
  const out = await w.loop.run(w.segment());
  assert.equal(out.kind === "stopped" && out.reason, "ended_without_finalize");
  assert.deepEqual(w.dispatched, [], "no call reached the dispatcher, so no helper was spawned");
  const got = results(w.requests[1]?.messages);
  assert.deepEqual(got.map(([id]) => id), calls.map((item) => item.id), "one result per call, paired by the endpoint's id");
  // The words are the shared file's (AC-LL5.6), and each names the tool and the first field at fault.
  assert.equal(got[0]?.[1], refusedInputText("observe", "input", "the arguments are not a JSON object"));
  assert.equal(got[1]?.[1], refusedInputText("observe", "input", "the arguments are not a JSON object"));
  assert.match(got[2]?.[1] ?? "", /^observe was not run: its input was refused at input: .*"extra".* call observe again\.$/);
  assert.match(got[3]?.[1] ?? "", /^act was not run: its input was refused at candidate_id: /);
  // An ask is read against the form its input takes, so the refusal names that form's field.
  assert.match(got[4]?.[1] ?? "", /^ask was not run: its input was refused at decisions: /);
  assert.match(got[5]?.[1] ?? "", /^ask was not run: its input was refused at trigger: /);
});

test("LL32 AC-LL5.1: a name outside the segment's allowed set reaches the dispatcher once, which refuses it; the loop keeps no list of its own", async () => {
  // A read segment's set. `act` is a known tool the set leaves out, and its input here would fail act's own schema.
  const w = world([say("", [call("act", { candidate_id: "row-1" }), call("made_up_tool", { a: 1 })]), say("Understood.")], { allowed: ["ask", "read_answer"] });
  await w.loop.run(w.segment());
  assert.deepEqual(w.requests[0]?.tools, ["ask", "read_answer"], "AC-LL5.4: the model is offered exactly the allowed names");
  assert.deepEqual(w.dispatched.map((item) => [item.name, item.input]), [["act", { candidate_id: "row-1" }], ["made_up_tool", { a: 1 }]]);
  assert.deepEqual(results(w.requests[1]?.messages).map(([, text]) => text), [
    "act refused: not one of the tools this segment may call",
    "made_up_tool refused: not one of the tools this segment may call",
  ]);
});

test("LL32 AC-LL5.5, AC-LL5.6, AC-LL5.8: two calls of one reply run in order, once each, and the next request holds one result per call in the shared wording", async () => {
  const screen = { exit_code: 0, stdout: '{"rows":3}', text: "the screen, as the helper words it" };
  const refused = { exit_code: 2, stdout: '{"refused":"avoided_row"}', error: "refused" };
  const first = [call("observe", { step_index: 0 }), call("act", { step_index: 0, candidate_id: "row-1", rung: "id", gesture: "tap" })];
  const w = world([say("Looking.", first), say("", [call("stamp")]), say("Stopping.")], {
    tools: (name) => (name === "observe" ? { ok: true, text: "x", helper: screen } : name === "act" ? { ok: false, text: "y", helper: refused } : worked()),
  });
  await w.loop.run(w.segment());
  assert.deepEqual(w.dispatched.map((item) => item.name), ["observe", "act", "stamp"], "in the order given, and none twice");
  assert.deepEqual(w.dispatched[1]?.input, { step_index: 0, candidate_id: "row-1", rung: "id", gesture: "tap" });
  assert.ok(w.dispatched.every((item) => item.signal instanceof AbortSignal), "each call carries the loop's stop signal");
  // The conversation after the first reply: the model's own turn with its calls, then one result per call.
  assert.deepEqual(w.requests[1]?.messages.slice(2), [
    { role: "assistant", content: "Looking.", toolCalls: first },
    { role: "tool", toolCallId: first[0]?.id, content: toolResultText("observe", screen).text },
    { role: "tool", toolCallId: first[1]?.id, content: toolResultText("act", refused).text },
  ]);
  assert.equal(results(w.requests[1]?.messages)[0]?.[1], "the screen, as the helper words it");
  assert.match(results(w.requests[1]?.messages)[1]?.[1] ?? "", /^act failed: refused\. /);
  assert.equal(results(w.requests[2]?.messages).length, 3, "the third request holds all three results");
});

test("LL32 AC-LL5.7: each call id is the loop's own, matches the pattern, and no two are equal across two segments", async () => {
  const story = (): Step[] => [say("", [call("observe", { step_index: 0 }), call("stamp")]), say("", [call("lint")]), say("Stopping.")];
  // Two segments of one adapter object, and one of a new object, as a resume in a new process would be.
  const one = world([...story(), ...story()]);
  await one.loop.run(one.segment());
  await one.loop.run(one.segment());
  const again = world(story());
  await again.loop.run(again.segment());
  const ids = [...one.dispatched, ...again.dispatched].map((item) => item.callId);
  assert.equal(ids.length, 9);
  for (const id of ids) {
    assert.match(id, /^[A-Za-z0-9_-]{1,128}$/);
    assert.match(id, /^lean-[0-9a-f]{8}-[1-9][0-9]*$/, "plan §3.4");
    assert.ok(!id.includes("endpoint-call"), "the endpoint's id never reaches the dispatcher");
  }
  assert.equal(new Set(ids).size, ids.length, "no two ids are equal");
});

test("LL32 AC-LL5.3: a result that carries the dispatcher's fault ends the segment as a fault of class other, and no later call runs", async () => {
  const w = world([say("", [call("observe", { step_index: 0 }), call("stamp")]), say("never asked for")], {
    tools: () => ({ ok: false, text: "observe could not run its helper (Error).", fault: "spawn failed at /a/made-up/path" }),
  });
  const out = await w.loop.run(w.segment());
  assert.equal(out.kind === "fault" && out.class, "other");
  assert.equal(out.kind === "fault" ? out.reason : "", "tool_fault observe", "fixed words and the tool's name, not the handler's message");
  assert.deepEqual(w.dispatched.map((item) => item.name), ["observe"]);
  assert.equal(w.requests.length, 1);
  assert.equal(out.usage.turns, 1);
});

// --- LL33: caps and cancel ---

/** A model call that never answers until its signal aborts, and then answers with `late`. */
const untilAborted = (late: ChatReply): Step => (input) => new Promise((resolve) => input.signal.addEventListener("abort", () => resolve(late), { once: true }));
const stopReason = (out: SegmentOutcome): string => (out.kind === "stopped" ? out.reason : out.kind);
/** A story that never ends by itself: each reply calls one tool. */
const endless = (): Step[] => Array.from({ length: 6 }, (_, at) => say(`Step ${at + 1}.`, [call("observe", { step_index: at })]));

test("LL33 AC-LL4.1: with no budget left when the segment starts, it ends stop_loss_usd with no model call", async () => {
  for (const usd of [0, -1]) {
    const w = world(endless());
    const out = await w.loop.run(w.segment({ caps: { ...CAPS, usd } }));
    assert.equal(stopReason(out), "stop_loss_usd");
    assert.equal(w.requests.length, 0);
    assert.deepEqual(out.usage, { turns: 0, usd: 0, ms: 0 });
  }
  // The spend is read first when a segment starts, as the other two loops read it: no budget is the ending even when
  // no turn and no time are left either, and the signal has already aborted.
  const stop = new AbortController();
  stop.abort();
  const w = world(endless());
  assert.equal(stopReason(await w.loop.run(w.segment({ caps: { turns: 0, usd: 0, ms: 0 }, signal: stop.signal }))), "stop_loss_usd");
});

test("LL33 AC-LL4.2: a turn cap of 2 makes exactly two model calls, and a cap of 0 makes none", async () => {
  const w = world(endless());
  const out = await w.loop.run(w.segment({ caps: { ...CAPS, turns: 2 } }));
  assert.equal(stopReason(out), "max_turns");
  assert.equal(w.requests.length, 2);
  assert.equal(out.usage.turns, 2);
  assert.deepEqual(w.dispatched.map((item) => item.name), ["observe", "observe"], "the second reply's call still ran");

  const none = world(endless());
  assert.equal(stopReason(await none.loop.run(none.segment({ caps: { ...CAPS, turns: 0 } }))), "max_turns");
  assert.equal(none.requests.length, 0);
});

test("LL33 AC-LL4.3: a spend cap passed by the second reply stops the third model call", async () => {
  // One reply costs 1000 x 3 / 1e6 + 100 x 15 / 1e6 = 0.0045, so two pass a cap of 0.008 and one doesn't.
  const w = world(endless());
  const out = await w.loop.run(w.segment({ caps: { ...CAPS, usd: 0.008 } }));
  assert.equal(stopReason(out), "stop_loss_usd");
  assert.equal(w.requests.length, 2, "the caps are checked before each model call, so the spend passes the cap by one reply at most");
  assert.ok(Math.abs(out.usage.usd - 0.009) < 1e-12, String(out.usage.usd));
  assert.equal(out.usage.turns, 2);
});

test("LL33 AC-LL4.11: a segment's spend is the sum, over its replies, of tokens times the row's prices", async () => {
  const counted = (input: number, output: number, toolCalls: ToolCall[] = []): ChatReply => ({ ok: true, text: "", toolCalls, finish: "stop", usage: { input, output } });
  const w = world([counted(2000, 300, [call("observe", { step_index: 0 })]), counted(5000, 50)], { prices: { usd_per_mtok_in: 0.5, usd_per_mtok_out: 4 } });
  const out = await w.loop.run(w.segment());
  // (2000 x 0.5 + 300 x 4 + 5000 x 0.5 + 50 x 4) / 1e6
  assert.ok(Math.abs(out.usage.usd - 0.0049) < 1e-12, String(out.usage.usd));
  assert.equal(out.usage.usdMissing, undefined);

  // A row with zero prices, as a model on this machine has: the spend stays 0 and never meets the cap.
  const free = world(endless().slice(0, 3).concat([say("Stopping.")]), { prices: { usd_per_mtok_in: 0, usd_per_mtok_out: 0 } });
  const freeOut = await free.loop.run(free.segment({ caps: { ...CAPS, usd: 0.000001 } }));
  assert.equal(stopReason(freeOut), "ended_without_finalize");
  assert.equal(freeOut.usage.usd, 0);
});

test("LL33 AC-LL4.4: a deadline passed during a tool call dispatches no later call, and the segment ends stop_loss_minutes", async () => {
  const w = world([say("", [call("observe", { step_index: 0 }), call("stamp")]), say("never asked for")], {
    tools: () => {
      w.advance(CAPS.ms + 1);
      return worked();
    },
  });
  const out = await w.loop.run(w.segment());
  assert.equal(stopReason(out), "stop_loss_minutes");
  assert.deepEqual(w.dispatched.map((item) => item.name), ["observe"]);
  assert.equal(w.requests.length, 1);
  assert.equal(out.usage.ms, CAPS.ms + 1);

  // No time left at the start: no model call.
  const none = world(endless());
  assert.equal(stopReason(await none.loop.run(none.segment({ caps: { ...CAPS, ms: 0 } }))), "stop_loss_minutes");
  assert.equal(none.requests.length, 0);

  // A finalize that came back after the deadline ends nothing: the time cap was first.
  const late = world([say("", [call("finalize")])], { tools: () => { late.advance(CAPS.ms); return worked(); } });
  assert.equal(stopReason(await late.loop.run(late.segment())), "stop_loss_minutes");
});

test("LL33 AC-LL4.4: at the time cap a request in flight is aborted, and the segment ends stop_loss_minutes whatever the request returned", async () => {
  for (const lateReply of [{ ok: false, class: "other", reason: "cancelled" }, say("Too late.", [call("observe", { step_index: 0 })])] as ChatReply[]) {
    const w = world([untilAborted(lateReply)]);
    const running = w.loop.run(w.segment());
    assert.equal(w.requests.length, 1, "the request is out");
    assert.deepEqual(w.timers.map((item) => [item.ms, item.cleared]), [[CAPS.ms, false]], "one timer, for what is left of the time cap");
    w.timers[0]?.fire();
    const out = await running;
    assert.equal(stopReason(out), "stop_loss_minutes");
    assert.equal(w.requests[0]?.signal.aborted, true, "the request in flight was aborted");
    assert.deepEqual(w.dispatched, [], "no tool call of the late reply ran");
    assert.equal(w.timers[0]?.cleared, true, "the timer is cleared when the segment ends");
  }

  // The same when the clock passes the deadline while the request is out, with no timer fired: a reply that came is
  // counted, since its turn and its tokens were spent, and none of its tool calls runs.
  const w = world([() => { w.advance(CAPS.ms); return say("Too late.", [call("observe", { step_index: 0 })]); }]);
  const out = await w.loop.run(w.segment());
  assert.equal(stopReason(out), "stop_loss_minutes");
  assert.deepEqual(w.dispatched, []);
  assert.equal(out.usage.turns, 1);
  assert.ok(Math.abs(out.usage.usd - 0.0045) < 1e-12);
});

test("LL33 AC-LL4.5: cancel called twice ends the segment cancelled once, whatever the aborted request returned", async () => {
  const w = world([untilAborted(say("Too late.", [call("observe", { step_index: 0 })]))]);
  const running = w.loop.run(w.segment());
  await w.loop.cancel("another-run");
  assert.equal(w.requests[0]?.signal.aborted, false, "a cancel for another run does nothing");
  await w.loop.cancel("run-1");
  await w.loop.cancel("run-1");
  const out = await running;
  assert.equal(stopReason(out), "cancelled");
  assert.equal(w.requests[0]?.signal.aborted, true);
  assert.deepEqual(w.dispatched, []);
  // After the segment ended there is nothing to cancel, and a cancel doesn't throw.
  await w.loop.cancel("run-1");

  // The segment's own signal does the same.
  const stop = new AbortController();
  const signalled = world([untilAborted({ ok: false, class: "other", reason: "cancelled" })]);
  const second = signalled.loop.run(signalled.segment({ signal: stop.signal }));
  stop.abort();
  assert.equal(stopReason(await second), "cancelled");

  // A signal that is already aborted: no model call.
  const before = world(endless());
  assert.equal(stopReason(await before.loop.run(before.segment({ signal: stop.signal }))), "cancelled");
  assert.equal(before.requests.length, 0);

  // A cancel during a tool call: no later call of the reply runs.
  const during = world([say("", [call("observe", { step_index: 0 }), call("stamp")])], { tools: async () => { await during.loop.cancel("run-1"); return worked(); } });
  assert.equal(stopReason(await during.loop.run(during.segment())), "cancelled");
  assert.deepEqual(during.dispatched.map((item) => item.name), ["observe"]);
  assert.equal(during.dispatched[0]?.signal?.aborted, true, "the call's signal is the loop's stop, so the driver can end its helper");
});

test("LL33 AC-LL4.6: a reply with no token counts ends the segment as a fault of class other, usage_missing, with usdMissing set", async () => {
  const w = world([say("First.", [call("observe", { step_index: 0 })]), { ok: true, text: "No counts.", toolCalls: [call("stamp")], finish: "tool_calls" }, say("never asked for")]);
  const out = await w.loop.run(w.segment());
  assert.deepEqual([out.kind, out.kind === "fault" && out.class, out.kind === "fault" && out.reason], ["fault", "other", "usage_missing"]);
  assert.equal(out.usage.usdMissing, true);
  assert.ok(Math.abs(out.usage.usd - 0.0045) < 1e-12, "what is known of the spend: the first reply's");
  assert.equal(out.usage.turns, 2, "the reply came, so it is a turn");
  assert.deepEqual(w.dispatched.map((item) => item.name), ["observe"], "no tool call of the uncounted reply ran: the loop doesn't go on uncapped");
  assert.equal(w.requests.length, 2);
});

// --- LL34: model rows ---

test("LL34 AC-LL7.2: a reply with text writes one model_turn row with its part, turn and finish reason, before its calls run; a reply with none writes none", async () => {
  const order: string[] = [];
  const w = world([say("Looking at the screen.", [call("observe", { step_index: 0 })]), say("", [call("stamp")]), { ok: true, text: "No finish reason.", toolCalls: [call("lint")], finish: "", usage: USAGE }, say("All done.")], {
    tools: (name) => {
      order.push(`call ${name}`);
      return worked();
    },
  });
  const base = w.segment();
  const out = await w.loop.run({ ...base, trace: { modelTurn: (row) => { order.push(`row ${row.turn}`); base.trace.modelTurn(row); }, thinking: base.trace.thinking } });
  assert.equal(stopReason(out), "ended_without_finalize");
  assert.deepEqual(w.rows, [
    { kind: "model_turn", part: "author", turn: 1, text: "Looking at the screen.", stopReason: "tool_calls" },
    { kind: "model_turn", part: "author", turn: 3, text: "No finish reason." },
    { kind: "model_turn", part: "author", turn: 4, text: "All done.", stopReason: "stop" },
  ]);
  assert.deepEqual(order, ["row 1", "call observe", "call stamp", "row 3", "call lint", "row 4"], "a reply's row is written before its first call is dispatched");
  assert.equal(out.usage.turns, 4);
});

/**
 * A segment's tools and sink as the driver wires them (`src/stages/drive.ts`): the sink's two calls move the turn, and
 * the traced dispatcher reads it when a call starts. The rows are what the events file would hold.
 */
function driverWiring(): { rows: RowBody[]; trace: TraceSink; tools: SegmentInput["tools"] } {
  const rows: RowBody[] = [];
  let turn = 0;
  const trace: TraceSink = {
    modelTurn: (row) => {
      turn = row.turn;
      rows.push({ type: "model_turn", part: row.part, turn: row.turn, text: row.text, cut: false, stop_reason: row.stopReason ?? null });
    },
    thinking: (row) => {
      turn = row.turn;
      rows.push({ type: "thinking", part: row.part, turn: row.turn, text: row.text, cut: false });
    },
  };
  const tools = tracedDispatcher(toolDispatcher(ALL, async () => ({ exit_code: 0, stdout: "{}" })), { write: (row) => rows.push(row), part: "author", turn: () => turn });
  return { rows, trace, tools };
}
const toolRowTurns = (rows: RowBody[]): Array<[string, number]> => rows.flatMap((row): Array<[string, number]> => (row.type === "tool_call" ? [[row.name, row.turn]] : []));

test("LL34 AC-LL7.4: the tool rows of a reply that held text carry that reply's turn", async () => {
  const w = world([say("One.", [call("observe", { step_index: 0 })]), say("Two.", [call("stamp"), call("lint")]), say("Three.")]);
  const wired = driverWiring();
  await w.loop.run(w.segment({ trace: wired.trace, tools: wired.tools }));
  assert.deepEqual(toolRowTurns(wired.rows), [["observe", 1], ["stamp", 2], ["lint", 2]]);
  assert.deepEqual(wired.rows.map((row) => row.type), ["model_turn", "tool_call", "tool_result", "model_turn", "tool_call", "tool_result", "tool_call", "tool_result", "model_turn"]);
});

// Parked (LL34, the second half of AC-LL7.4): the driver moves the turn its tool rows carry only when the sink gets a
// model_turn or thinking row (`drive.ts`, modelRows; `dispatcher.ts`, tracedDispatcher). A reply with no text writes no
// row (AC-LL7.2) and no thinking row is allowed (AC-LL7.5), so the port gives the loop no way to tell the driver the
// turn. It needs a change under src/ports/ or src/stages/, which this unit rules out; the same open reading as step
// 1's CAF3, part (b), and the owner's.
test("LL34 AC-LL7.4: the tool rows of a reply with no text still carry that reply's turn", { todo: "parked: needs a change under src/ports/ or src/stages/ (step 1's CAF3, part b); today such rows carry the turn before" }, async () => {
  const w = world([say("One.", [call("observe", { step_index: 0 })]), say("", [call("stamp")]), say("Three.")]);
  const wired = driverWiring();
  await w.loop.run(w.segment({ trace: wired.trace, tools: wired.tools }));
  assert.deepEqual(toolRowTurns(wired.rows), [["observe", 1], ["stamp", 2]]);
});

test("LL34 AC-LL7.3: text the run typed through act shows as [typed] in a model row, in the reply that types it and in every later one", async () => {
  const typing = call("act", { step_index: 0, candidate_id: "row-1", rung: "id", gesture: "type", text: "hunter-green" });
  const keyed = call("act", { step_index: 1, candidate_id: "row-2", rung: "id", gesture: "type", text_env: "MADE_UP_KEY_NAME" });
  const w = world([
    say('I will type "hunter-green" into the title.', [typing]),
    say("The title shows hunter-green now. Next the key MADE_UP_KEY_NAME.", [keyed]),
    say("Done: hunter-green is in the title."),
    say("A later segment still knows hunter-green."),
  ]);
  await w.loop.run(w.segment());
  // A second segment of the same adapter object: the loop keeps what its segments typed.
  await w.loop.run(w.segment());
  assert.deepEqual(w.rows.map((row) => row.text), [
    'I will type "[typed]" into the title.',
    "The title shows [typed] now. Next the key MADE_UP_KEY_NAME.",
    "Done: [typed] is in the title.",
    "A later segment still knows [typed].",
  ]);
  assert.ok(!JSON.stringify(w.rows).includes("hunter-green"));
  // The model's own conversation and the dispatcher keep the words as they are: only the rows are redacted.
  assert.deepEqual(w.dispatched[0]?.input, { step_index: 0, candidate_id: "row-1", rung: "id", gesture: "type", text: "hunter-green" });
  assert.ok(JSON.stringify(w.requests[1]?.messages).includes("hunter-green"));
});

test("LL34 AC-LL7.1: a sink that throws on the second row gives a fault with the turns that ran", async () => {
  const w = world(endless());
  let rows = 0;
  const out = await w.loop.run(w.segment({ trace: { modelTurn: () => { rows += 1; if (rows === 2) throw new Error("the sink broke"); }, thinking: () => {} } }));
  assert.deepEqual([out.kind, out.kind === "fault" && out.class, out.kind === "fault" && out.reason], ["fault", "other", "loop_error Error"]);
  assert.equal(out.usage.turns, 2, "one turn or more: the second reply came before its row failed");
  assert.deepEqual(w.dispatched.map((item) => item.name), ["observe"], "no call of the reply whose row failed ran");
  usageOk(out);
});

test("LL34 AC-LL7.5: no thinking row is written, even when a reply holds reasoning text beside its words", async () => {
  // The client's reply type has no field for reasoning text. An endpoint's own field names are handed over here as a client that kept them would.
  const reasoned: ChatReply = Object.assign(say("The answer.", [call("observe", { step_index: 0 })]), { reasoning: "made-up reasoning words", reasoning_content: "more made-up reasoning" });
  const w = world([reasoned, say("Done.")]);
  await w.loop.run(w.segment());
  assert.deepEqual(w.rows.map((row) => row.kind), ["model_turn", "model_turn"]);
  assert.ok(!JSON.stringify(w.rows).includes("made-up reasoning"));
  assert.ok(!JSON.stringify(w.requests[1]?.messages).includes("made-up reasoning"), "the reasoning text is dropped, and is not sent back");
  assert.equal(w.loop.capabilities().thinking, false);
});

// --- LL35: faults from the client ---

test("LL35 AC-LL2.1, AC-LL2.2, AC-LL2.6: each class the client can return ends the segment with that class and reason, with the turns that ran, and no tool call after it", async () => {
  const faults: Array<[cls: "usage_limit" | "auth" | "refusal" | "retries_exhausted" | "other", reason: string]> = [
    ["auth", "http_401 invalid_api_key"],
    ["auth", "http_403"],
    ["auth", "key_unset"],
    ["usage_limit", "http_402"],
    ["usage_limit", "http_429 insufficient_quota"],
    ["usage_limit", "http_429"],
    ["refusal", "refusal"],
    ["retries_exhausted", "http_503"],
    ["retries_exhausted", "timeout"],
    ["retries_exhausted", "network"],
    ["other", "http_400 context_length_exceeded"],
    ["other", "bad_response"],
    ["other", "output_cut"],
    ["other", "redirect"],
    ["other", "replay_exhausted"],
    ["other", "client_error"],
  ];
  for (const [cls, reason] of faults) {
    const w = world([say("One.", [call("observe", { step_index: 0 })]), { ok: false, class: cls, reason }, say("never asked for", [call("stamp")])]);
    const out = await w.loop.run(w.segment());
    assert.deepEqual([out.kind, out.kind === "fault" && out.class, out.kind === "fault" && out.reason], ["fault", cls, reason]);
    assert.equal(out.usage.turns, 1, `${reason}: the turns that ran`);
    assert.ok(Math.abs(out.usage.usd - 0.0045) < 1e-12 && out.usage.usdMissing === undefined, `${reason}: the spend of the reply that came`);
    assert.deepEqual(w.dispatched.map((item) => item.name), ["observe"], `${reason}: no tool call after the fault`);
    assert.equal(w.requests.length, 2, `${reason}: the loop doesn't ask again; retries are the client's (AC-LL2.10)`);
    assert.equal(w.rows.length, 1);
  }
  // A fault on the first model call: no turn ran.
  const first = world([{ ok: false, class: "auth", reason: "http_401" }]);
  const out = await first.loop.run(first.segment());
  assert.deepEqual([out.kind === "fault" && out.class, out.usage.turns, out.usage.usd], ["auth", 0, 0]);
});
