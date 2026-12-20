import assert from "node:assert/strict";

import type { ChatInput, ChatMessage, ChatReply, ModelClient, ToolCall } from "../../src/adapters/lean/client.js";
import { leanLoop, type Timer } from "../../src/adapters/lean/loop.js";
import { memoryStore, type LeanStateStore } from "../../src/adapters/lean/state.js";
import type { SegmentInput, SegmentOutcome, ToolResult } from "../../src/ports/author-loop.js";

/**
 * A lean loop's world for a test (moved from `test/lean-loop.test.ts` in wave 4, so `test/lean-pause.test.ts` shares
 * it): a scripted model client, so there is no HTTP; a fake clock and a fake time-cap timer; a dispatcher that is a
 * list; and a state store, a memory store unless one is handed in. No model is called and no address is reached.
 */

export const ALL = ["observe", "act", "write_plan", "stamp", "lint", "ask", "read_answer", "finalize"];
/** A made-up row's prices, in US dollars per million tokens. */
export const PRICES = { usd_per_mtok_in: 3, usd_per_mtok_out: 15 };
export const START = 5_000_000;
export const CAPS = { turns: 40, usd: 5, ms: 60_000 };
export const USAGE = { input: 1000, output: 100 };

/** One scripted answer of the model client: a reply, or a function that makes one from the request (it may throw or wait). */
export type Step = ChatReply | ((input: ChatInput) => ChatReply | Promise<ChatReply>);

let endpointIds = 0;
/** A tool call as an endpoint sends one. `args` that is text is sent as it is, so a test can send arguments that aren't JSON. */
export function call(name: string, args: unknown = {}): ToolCall {
  endpointIds += 1;
  return { id: `endpoint-call-${endpointIds}`, name, argumentsText: typeof args === "string" ? args : JSON.stringify(args) };
}

/** A reply with usable token counts. */
export function say(text: string, toolCalls: ToolCall[] = [], finish = toolCalls.length > 0 ? "tool_calls" : "stop"): ChatReply {
  return { ok: true, text, toolCalls, finish, usage: USAGE };
}

export type Dispatched = { name: string; input: unknown; callId: string; signal?: AbortSignal };
export type Row = { kind: "model_turn" | "thinking"; part: string; turn: number; text: string; stopReason?: string };
export type Tools = (name: string, input: unknown, callId: string) => ToolResult | Promise<ToolResult>;

/** A helper result that worked, as the dispatcher hands one on. */
export const worked = (stdout = "{}"): ToolResult => ({ ok: true, text: stdout, helper: { exit_code: 0, stdout } });

export function world(steps: Step[], options: { allowed?: readonly string[]; tools?: Tools; prices?: typeof PRICES; store?: LeanStateStore } = {}) {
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
  const store = options.store ?? memoryStore();
  const loop = leanLoop({ client, prices: options.prices ?? PRICES, store, now: () => now, timer });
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
  return { loop, segment, requests, dispatched, rows, timers, store, advance: (ms: number) => { now += ms; } };
}

export function usageOk(out: SegmentOutcome): void {
  for (const value of [out.usage.turns, out.usage.usd, out.usage.ms]) assert.ok(Number.isFinite(value) && value >= 0, JSON.stringify(out.usage));
}
