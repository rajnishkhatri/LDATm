import assert from "node:assert/strict";
import test from "node:test";

import { httpClient, type ChatInput, type ChatMessage, type ChatReply, type ToolDef } from "../src/adapters/lean/client.js";
import type { Profile } from "../src/adapters/lean/profiles.js";
import { REPLAY_PROFILE, parseReplay, replayFetch } from "../src/adapters/lean/replay.js";
import { LEAN_ATTEMPT_TIMEOUT_MS, LEAN_ATTEMPTS, LEAN_MAX_OUTPUT_TOKENS, LEAN_MAX_RESPONSE_BYTES, LEAN_RETRY_AFTER_MAX_MS } from "../src/wire/limits.js";

// LL25 and LL26 (spec ldatm-author-lean-loop, AC-LL2, AC-LL3.1, AC-LL3.4, AC-LL4.12, AC-LL9.1, DR-LL3, DR-LL5): the
// HTTP client and the replay stand-in. Every `fetch` here is a fake, the clock and the sleep are fakes, and the
// environment is a plain object. No address is called and no key is read: the key's value is a made-up marker, and
// the hosts end in `.invalid`, which no network resolves.

const MARKER = "MARKER-not-a-real-value-7f3a";
const START = 1_000_000;

/** A made-up row for a host off this machine. */
const REMOTE: Profile = { name: "made-up-remote", model: "made-up-wire-id", base_url: "https://endpoint.invalid/v1", key_env: "MADE_UP_KEY", usd_per_mtok_in: 1, usd_per_mtok_out: 2, data_terms_accepted: "2026-12-20" };
/** A made-up row for a loopback host: no key variable. */
const LOCAL: Profile = { name: "made-up-local", model: "made-up-local-id", base_url: "http://localhost:8080/v1/", usd_per_mtok_in: 0, usd_per_mtok_out: 0 };

/** What the fake `fetch` does with one call, in order. */
type Scripted =
  | { status: number; headers?: Record<string, string>; body?: unknown; text?: string }
  /** Never answers; the attempt's timeout fires. */
  | { hang: true }
  /** Answers with headers, and then its body never ends; the attempt's timeout fires. */
  | { stall: true }
  /** Never answers, and no timeout fires: only an abort ends it. */
  | { pending: true }
  /** The connection fails. */
  | { fail: unknown }
  /** `fetch` itself throws, before it returns a promise. */
  | { throws: unknown };

interface Call {
  url: string;
  init: RequestInit;
  headers: Record<string, string>;
  body: Record<string, unknown>;
}

/**
 * The fakes one client is built from. The client starts an attempt's `fetch` and then asks for one sleep, the
 * attempt's timeout; a sleep it asks for at any other time is a wait between attempts. The fake tells them apart by
 * that order. A wait moves the clock and ends at once. A timeout moves the clock and ends only when the scripted answer
 * is one that never comes; otherwise it ends when the client aborts it, as a real timer would be cleared.
 */
function world(script: Scripted[], env: Record<string, string | undefined> = { MADE_UP_KEY: MARKER }) {
  let now = START;
  let inFlight: Scripted | undefined;
  const calls: Call[] = [];
  const sleeps: Array<{ kind: "timeout" | "wait"; ms: number }> = [];
  const fetchFake = ((url: unknown, init: RequestInit = {}) => {
    const next = script.shift();
    calls.push({ url: String(url), init, headers: init.headers as Record<string, string>, body: JSON.parse(String(init.body)) as Record<string, unknown> });
    if (next === undefined) return Promise.reject(new Error("the fake fetch has no answer left"));
    inFlight = next;
    if ("throws" in next) throw next.throws;
    if ("fail" in next) return Promise.reject(next.fail);
    if ("hang" in next || "pending" in next) {
      return new Promise<Response>((_resolve, reject) => init.signal?.addEventListener("abort", () => reject(new DOMException("This operation was aborted", "AbortError"))));
    }
    if ("stall" in next) {
      const never = new ReadableStream<Uint8Array>({ start: (controller) => controller.enqueue(new TextEncoder().encode('{"choices":[')) });
      return Promise.resolve(new Response(never, { status: 200 }));
    }
    const text = next.text ?? (next.body === undefined ? "" : JSON.stringify(next.body));
    const empty = next.status === 204 || next.status === 304 || (next.status >= 300 && next.status < 400);
    return Promise.resolve(new Response(empty ? null : text, { status: next.status, headers: next.headers ?? {} }));
  }) as typeof fetch;
  const sleep = async (ms: number, signal: AbortSignal): Promise<void> => {
    const started = inFlight;
    inFlight = undefined;
    if (started === undefined) {
      sleeps.push({ kind: "wait", ms });
      now += ms;
      return;
    }
    sleeps.push({ kind: "timeout", ms });
    if ("hang" in started || "stall" in started) {
      // A few turns of the event loop first, so the client is waiting on the answer, or inside the body, when it fires.
      for (let turn = 0; turn < 3; turn += 1) await new Promise((resolve) => setImmediate(resolve));
      now += ms;
      return;
    }
    await new Promise<void>((resolve) => (signal.aborted ? resolve() : signal.addEventListener("abort", () => resolve(), { once: true })));
  };
  return { calls, sleeps, env, deps: { fetch: fetchFake, env, now: () => now, sleep }, now: () => now };
}

const MESSAGES: ChatMessage[] = [
  { role: "system", content: "You author one mobile test." },
  { role: "user", content: "Begin." },
  { role: "assistant", content: "", toolCalls: [{ id: "call_a", name: "observe", argumentsText: '{"step_index":0}' }] },
  { role: "tool", toolCallId: "call_a", content: "the screen" },
  { role: "assistant", content: "I see the screen.", toolCalls: [] },
  { role: "user", content: "Go on." },
];
const TOOLS: ToolDef[] = [{ name: "observe", description: "Reads the screen.", parameters: { type: "object", properties: { step_index: { type: "integer" } }, required: ["step_index"], additionalProperties: false } }];

function input(over: Partial<ChatInput> = {}): ChatInput {
  return { messages: MESSAGES, tools: TOOLS, deadline: START + 3_600_000, signal: new AbortController().signal, ...over };
}

/** A 200 in the OpenAI chat-completions shape. */
function ok(message: Record<string, unknown>, extra: Record<string, unknown> = {}): Scripted {
  return { status: 200, body: { id: "x", choices: [{ index: 0, message: { role: "assistant", ...message }, finish_reason: "stop", ...extra }], usage: { prompt_tokens: 120, completion_tokens: 30, total_tokens: 150 } } };
}
const HELLO = ok({ content: "Hello." });
const error = (status: number, code?: string, headers?: Record<string, string>): Scripted => ({
  status,
  ...(headers !== undefined ? { headers } : {}),
  body: { error: { message: `Something failed for key ${MARKER}`, ...(code !== undefined ? { code } : {}) } },
});
const fault = (reply: ChatReply): { class: string; reason: string } => {
  assert.equal(reply.ok, false);
  assert.ok(!reply.ok);
  return { class: reply.class, reason: reply.reason };
};

test("LL25 AC-LL2.9, AC-LL3.4, DR-LL3: one POST to <base_url>/chat/completions whose body holds exactly DR-LL3's fields", async () => {
  const w = world([HELLO, HELLO, HELLO]);
  const reply = await httpClient({ ...REMOTE, max_output_tokens: 2048, one_call_per_reply: true }, w.deps).chat(input());
  assert.deepEqual(reply, { ok: true, text: "Hello.", toolCalls: [], finish: "stop", usage: { input: 120, output: 30 } });
  assert.equal(w.calls.length, 1);
  const call = w.calls[0];
  assert.ok(call);
  assert.equal(call.url, "https://endpoint.invalid/v1/chat/completions");
  assert.equal(call.init.method, "POST");
  assert.equal(call.init.redirect, "manual");
  assert.ok(call.init.signal instanceof AbortSignal);
  assert.deepEqual(Object.keys(call.init).sort(), ["body", "headers", "method", "redirect", "signal"]);
  assert.deepEqual(Object.keys(call.body).sort(), ["max_tokens", "messages", "model", "parallel_tool_calls", "stream", "tools"]);
  assert.deepEqual(call.body, {
    model: "made-up-wire-id",
    messages: [
      { role: "system", content: "You author one mobile test." },
      { role: "user", content: "Begin." },
      { role: "assistant", content: null, tool_calls: [{ id: "call_a", type: "function", function: { name: "observe", arguments: '{"step_index":0}' } }] },
      { role: "tool", tool_call_id: "call_a", content: "the screen" },
      { role: "assistant", content: "I see the screen." },
      { role: "user", content: "Go on." },
    ],
    tools: [{ type: "function", function: { name: "observe", description: "Reads the screen.", parameters: TOOLS[0]?.parameters } }],
    max_tokens: 2048,
    stream: false,
    parallel_tool_calls: false,
  });

  // AC-LL4.12: a row with no number sends the default limit. A row that doesn't ask for one call per reply sends no such
  // field, and no sampling field is ever sent. A base_url that ends in a slash gives the same address.
  const local = world([HELLO], {});
  await httpClient(LOCAL, local.deps).chat(input());
  assert.equal(local.calls[0]?.url, "http://localhost:8080/v1/chat/completions");
  assert.deepEqual(Object.keys(local.calls[0]?.body ?? {}).sort(), ["max_tokens", "messages", "model", "stream", "tools"]);
  assert.equal(local.calls[0]?.body.max_tokens, LEAN_MAX_OUTPUT_TOKENS);
  assert.equal(local.calls[0]?.body.stream, false);
});

test("LL25 AC-LL3.1: the key is read from the row's variable when a request is built, and is in one header and nowhere else", async () => {
  const w = world([HELLO, HELLO]);
  const client = httpClient(REMOTE, w.deps);
  await client.chat(input());
  const call = w.calls[0];
  assert.ok(call);
  assert.deepEqual(call.headers, { "content-type": "application/json", authorization: `Bearer ${MARKER}` });
  assert.equal(JSON.stringify(call.body).includes(MARKER), false);
  assert.equal(call.url.includes(MARKER), false);
  // Read when the request is built, not when the client is: a value the owner exports later is the one sent.
  w.env.MADE_UP_KEY = `${MARKER}-second`;
  await client.chat(input());
  assert.equal(w.calls[1]?.headers.authorization, `Bearer ${MARKER}-second`);

  // A loopback row with no key variable sends no Authorization header, whatever the environment holds.
  const local = world([HELLO], { MADE_UP_KEY: MARKER, OTHER: MARKER });
  await httpClient(LOCAL, local.deps).chat(input());
  assert.deepEqual(local.calls[0]?.headers, { "content-type": "application/json" });

  // A row that names a variable which is unset or empty sends nothing at all: the call ends as a sign-in fault.
  for (const env of [{}, { MADE_UP_KEY: "" }, { MADE_UP_KEY: undefined }]) {
    const none = world([HELLO], env);
    assert.deepEqual(fault(await httpClient(REMOTE, none.deps).chat(input())), { class: "auth", reason: "key_unset" });
    assert.equal(none.calls.length, 0);
  }
});

test("LL25 DR-LL3: a reply's text, tool calls, finish reason and token counts are read, and nothing else", async () => {
  const calls = [
    { id: "call_1", type: "function", function: { name: "observe", arguments: '{"step_index":0}' } },
    { id: "call_2", type: "function", function: { name: "act", arguments: "not json at all" } },
  ];
  const w = world([
    ok({ content: null, tool_calls: calls, reasoning_content: "I think, privately." }, { finish_reason: "tool_calls" }),
    ok({ content: "Done.", tool_calls: null, refusal: null }),
    ok({ content: "", refusal: "" }),
    ok({ content: [{ type: "text", text: "a list, not a text" }] }, { finish_reason: null }),
  ]);
  const client = httpClient(REMOTE, w.deps);
  assert.deepEqual(await client.chat(input()), {
    ok: true,
    text: "",
    // The arguments stay text: whether they are a JSON object is the loop's to say (AC-LL5.2).
    toolCalls: [
      { id: "call_1", name: "observe", argumentsText: '{"step_index":0}' },
      { id: "call_2", name: "act", argumentsText: "not json at all" },
    ],
    finish: "tool_calls",
    usage: { input: 120, output: 30 },
  });
  assert.deepEqual(await client.chat(input()), { ok: true, text: "Done.", toolCalls: [], finish: "stop", usage: { input: 120, output: 30 } });
  assert.deepEqual(await client.chat(input()), { ok: true, text: "", toolCalls: [], finish: "stop", usage: { input: 120, output: 30 } });
  assert.deepEqual(await client.chat(input()), { ok: true, text: "", toolCalls: [], finish: "", usage: { input: 120, output: 30 } });
});

test("LL25 AC-LL4.6: token counts that are missing, not whole numbers or negative are left out of the reply, for the loop to end the segment on", async () => {
  const withUsage = (usage: unknown): Scripted => ({ status: 200, body: { choices: [{ message: { content: "Hi." }, finish_reason: "stop" }], ...(usage !== undefined ? { usage } : {}) } });
  for (const usage of [undefined, null, {}, { prompt_tokens: 10 }, { completion_tokens: 10 }, { prompt_tokens: 1.5, completion_tokens: 2 }, { prompt_tokens: -1, completion_tokens: 2 }, { prompt_tokens: "10", completion_tokens: "2" }, { prompt_tokens: 10, completion_tokens: Number.NaN }]) {
    const w = world([withUsage(usage)]);
    assert.deepEqual(await httpClient(REMOTE, w.deps).chat(input()), { ok: true, text: "Hi.", toolCalls: [], finish: "stop" }, JSON.stringify(usage));
  }
  const zero = world([withUsage({ prompt_tokens: 0, completion_tokens: 0 })]);
  assert.deepEqual(await httpClient(REMOTE, zero.deps).chat(input()), { ok: true, text: "Hi.", toolCalls: [], finish: "stop", usage: { input: 0, output: 0 } });
});

test("LL25 AC-LL2.3, AC-LL2.10: a 503 and then a 200 give one reply after two attempts, with no wait the endpoint didn't ask for", async () => {
  const w = world([error(503), HELLO]);
  const reply = await httpClient(REMOTE, w.deps).chat(input());
  assert.equal(reply.ok, true);
  assert.equal(w.calls.length, 2);
  assert.deepEqual(w.calls[0]?.body, w.calls[1]?.body, "a retry repeats the same request");
  assert.deepEqual(w.sleeps.filter((item) => item.kind === "wait"), []);
  assert.deepEqual(w.sleeps, [{ kind: "timeout", ms: LEAN_ATTEMPT_TIMEOUT_MS }, { kind: "timeout", ms: LEAN_ATTEMPT_TIMEOUT_MS }]);
});

test("LL25 AC-LL2.3: three passing faults give retries_exhausted after exactly three attempts, and usage_limit when the last answer was a 429", async () => {
  assert.equal(LEAN_ATTEMPTS, 3);
  const cases: Array<[string, Scripted[], { class: string; reason: string }]> = [
    ["three 503s", [error(503), error(503), error(503), HELLO], { class: "retries_exhausted", reason: "http_503" }],
    ["a 500, a 408 and a 502", [error(500, "server_error"), error(408), error(502), HELLO], { class: "retries_exhausted", reason: "http_502" }],
    ["three 429s", [error(429, "rate_limit_exceeded"), error(429, "rate_limit_exceeded"), error(429, "rate_limit_exceeded"), HELLO], { class: "usage_limit", reason: "http_429 rate_limit_exceeded" }],
    ["two 503s and a 429", [error(503), error(503), error(429), HELLO], { class: "usage_limit", reason: "http_429" }],
    ["two 429s and a 503", [error(429), error(429), error(503), HELLO], { class: "retries_exhausted", reason: "http_503" }],
    ["three connection failures", [{ fail: new TypeError("fetch failed") }, { fail: new TypeError("fetch failed") }, { fail: new TypeError("fetch failed") }, HELLO], { class: "retries_exhausted", reason: "network" }],
    ["a fetch that throws before it returns", [{ throws: new Error(`boom ${MARKER}`) }, { throws: "a string" }, { throws: undefined }, HELLO], { class: "retries_exhausted", reason: "network" }],
  ];
  for (const [label, script, expected] of cases) {
    const w = world(script);
    assert.deepEqual(fault(await httpClient(REMOTE, w.deps).chat(input())), expected, label);
    assert.equal(w.calls.length, 3, label);
  }
});

test("LL25 AC-LL2.1, AC-LL2.2, AC-LL2.4: a sign-in fault, an empty quota and a refused request end the call after one attempt", async () => {
  const cases: Array<[Scripted, { class: string; reason: string }]> = [
    [error(401, "invalid_api_key"), { class: "auth", reason: "http_401 invalid_api_key" }],
    [error(403), { class: "auth", reason: "http_403" }],
    [error(402), { class: "usage_limit", reason: "http_402" }],
    [error(429, "insufficient_quota"), { class: "usage_limit", reason: "http_429 insufficient_quota" }],
    [error(400, "context_length_exceeded"), { class: "other", reason: "http_400 context_length_exceeded" }],
    [error(404), { class: "other", reason: "http_404" }],
    // With no code of the right shape, the error's type is the code (DR-LL3).
    [{ status: 400, body: { error: { message: `m ${MARKER}`, type: "invalid_request_error", code: null } } }, { class: "other", reason: "http_400 invalid_request_error" }],
    [{ status: 400, text: `<html>not json ${MARKER}</html>` }, { class: "other", reason: "http_400" }],
    [{ status: 400, body: { error: `a message, not an object ${MARKER}` } }, { class: "other", reason: "http_400" }],
  ];
  for (const [answer, expected] of cases) {
    const w = world([answer, HELLO]);
    assert.deepEqual(fault(await httpClient(REMOTE, w.deps).chat(input())), expected);
    assert.equal(w.calls.length, 1, JSON.stringify(expected));
    assert.deepEqual(w.sleeps.filter((item) => item.kind === "wait"), []);
  }
});

test("LL25 AC-LL2.3: Retry-After: 600 waits 60 s, and less when the segment's deadline is nearer; the client never waits past the deadline", async () => {
  // The endpoint asks for ten minutes; the cap is one.
  const capped = world([error(429, undefined, { "retry-after": "600" }), HELLO]);
  assert.equal((await httpClient(REMOTE, capped.deps).chat(input())).ok, true);
  assert.deepEqual(capped.sleeps.filter((item) => item.kind === "wait"), [{ kind: "wait", ms: LEAN_RETRY_AFTER_MAX_MS }]);
  assert.equal(capped.now(), START + 60_000);

  // A short wait is the endpoint's own.
  const short = world([error(503, undefined, { "retry-after": "2" }), error(503, undefined, { "Retry-After": "3" }), HELLO]);
  assert.equal((await httpClient(REMOTE, short.deps).chat(input())).ok, true);
  assert.deepEqual(short.sleeps.filter((item) => item.kind === "wait"), [{ kind: "wait", ms: 2_000 }, { kind: "wait", ms: 3_000 }]);

  // The deadline is 10 s away: the wait is 10 s, and no attempt is made at or after the deadline.
  const near = world([error(429, undefined, { "retry-after": "600" }), HELLO]);
  assert.deepEqual(fault(await httpClient(REMOTE, near.deps).chat(input({ deadline: START + 10_000 }))), { class: "usage_limit", reason: "http_429" });
  assert.deepEqual(near.sleeps, [{ kind: "timeout", ms: 10_000 }, { kind: "wait", ms: 10_000 }]);
  assert.equal(near.calls.length, 1);
  assert.equal(near.now(), START + 10_000);

  // A deadline already passed: no request at all.
  const late = world([HELLO]);
  assert.deepEqual(fault(await httpClient(REMOTE, late.deps).chat(input({ deadline: START }))), { class: "retries_exhausted", reason: "timeout" });
  assert.equal(late.calls.length, 0);
});

test("LL25 AC-LL2.10: an attempt that never answers ends at the timeout, or at the segment's deadline if that is sooner, and its request is aborted", async () => {
  const w = world([{ hang: true }, { hang: true }, { hang: true }, HELLO]);
  assert.deepEqual(fault(await httpClient(REMOTE, w.deps).chat(input())), { class: "retries_exhausted", reason: "timeout" });
  assert.equal(w.calls.length, 3);
  assert.deepEqual(w.sleeps, [1, 2, 3].map(() => ({ kind: "timeout", ms: LEAN_ATTEMPT_TIMEOUT_MS })));
  assert.equal(w.now(), START + 3 * LEAN_ATTEMPT_TIMEOUT_MS);
  for (const call of w.calls) assert.equal(call.init.signal?.aborted, true, "the request in flight is aborted");

  // One attempt times out and the next answers.
  const once = world([{ hang: true }, HELLO]);
  assert.equal((await httpClient(REMOTE, once.deps).chat(input())).ok, true);
  assert.equal(once.calls.length, 2);

  // The deadline is 150 s away: the first attempt gets 120 s, the second the 30 s that are left, and there is no third.
  const near = world([{ hang: true }, { hang: true }, HELLO]);
  assert.deepEqual(fault(await httpClient(REMOTE, near.deps).chat(input({ deadline: START + 150_000 }))), { class: "retries_exhausted", reason: "timeout" });
  assert.deepEqual(near.sleeps, [{ kind: "timeout", ms: 120_000 }, { kind: "timeout", ms: 30_000 }]);
  assert.equal(near.calls.length, 2);

  // An answer whose body never ends is an attempt that never answers.
  const stalled = world([{ stall: true }, HELLO]);
  assert.equal((await httpClient(REMOTE, stalled.deps).chat(input())).ok, true);
  assert.deepEqual(stalled.sleeps, [{ kind: "timeout", ms: LEAN_ATTEMPT_TIMEOUT_MS }, { kind: "timeout", ms: LEAN_ATTEMPT_TIMEOUT_MS }]);
});

test("LL25 AC-LL2.8: a redirect isn't followed: the call ends at once, and no request goes to the address it names", async () => {
  for (const status of [301, 302, 303, 307, 308]) {
    const w = world([{ status, headers: { location: `https://elsewhere.invalid/v1/chat/completions?k=${MARKER}` } }, HELLO]);
    assert.deepEqual(fault(await httpClient(REMOTE, w.deps).chat(input())), { class: "other", reason: "redirect" }, String(status));
    assert.equal(w.calls.length, 1);
    assert.equal(w.calls[0]?.init.redirect, "manual");
    assert.equal(w.calls[0]?.url, "https://endpoint.invalid/v1/chat/completions");
  }
});

test("LL25 AC-LL2.5: a 2xx body over the size cap, not JSON, or with no message is a bad_response, with no retry", async () => {
  const filler = "a".repeat(LEAN_MAX_RESPONSE_BYTES);
  const big = JSON.stringify({ choices: [{ message: { content: filler }, finish_reason: "stop" }], usage: { prompt_tokens: 1, completion_tokens: 1 } });
  assert.ok(Buffer.byteLength(big) > LEAN_MAX_RESPONSE_BYTES);
  const bad: Array<[string, Scripted]> = [
    ["a body over the cap, though it is good JSON", { status: 200, text: big }],
    ["not JSON", { status: 200, text: "<html>hello</html>" }],
    ["an empty body", { status: 200, text: "" }],
    ["JSON null", { status: 200, text: "null" }],
    ["no choices", { status: 200, body: { id: "x" } }],
    ["an empty choices list", { status: 200, body: { choices: [] } }],
    ["a choice with no message", { status: 200, body: { choices: [{ finish_reason: "stop" }] } }],
    ["a tool call with no id", ok({ content: null, tool_calls: [{ type: "function", function: { name: "observe", arguments: "{}" } }] })],
    ["a tool call with no name", ok({ content: null, tool_calls: [{ id: "call_1", type: "function", function: { arguments: "{}" } }] })],
    ["a tool call whose arguments aren't text", ok({ content: null, tool_calls: [{ id: "call_1", type: "function", function: { name: "observe", arguments: { step_index: 0 } } }] })],
    ["tool calls that aren't a list", ok({ content: null, tool_calls: "observe" })],
  ];
  for (const [label, answer] of bad) {
    const w = world([answer, HELLO]);
    assert.deepEqual(fault(await httpClient(REMOTE, w.deps).chat(input())), { class: "other", reason: "bad_response" }, label);
    assert.equal(w.calls.length, 1, label);
  }
  // A body of exactly the cap is read.
  const head = '{"choices":[{"message":{"content":"';
  const tail = '"},"finish_reason":"stop"}],"usage":{"prompt_tokens":1,"completion_tokens":1}}';
  const exact = head + "a".repeat(LEAN_MAX_RESPONSE_BYTES - head.length - tail.length) + tail;
  assert.equal(Buffer.byteLength(exact), LEAN_MAX_RESPONSE_BYTES);
  const fits = world([{ status: 200, text: exact }]);
  assert.equal((await httpClient(REMOTE, fits.deps).chat(input())).ok, true);
});

test("LL25 AC-LL2.6, AC-LL2.7: a refusal or a content filter is a refusal fault, and an output cut ends the call, each with no retry", async () => {
  const cases: Array<[Scripted, { class: string; reason: string }]> = [
    [ok({ content: null, refusal: `I can't help with that ${MARKER}.` }), { class: "refusal", reason: "refusal" }],
    [ok({ content: "" }, { finish_reason: "content_filter" }), { class: "refusal", reason: "refusal" }],
    [ok({ content: "I was say" }, { finish_reason: "length" }), { class: "other", reason: "output_cut" }],
    // AC-LL2.7: no tool call of a cut reply is handed on, because its arguments may be cut short.
    [ok({ content: null, tool_calls: [{ id: "call_1", type: "function", function: { name: "act", arguments: '{"step_index":0,"candi' } }] }, { finish_reason: "length" }), { class: "other", reason: "output_cut" }],
  ];
  for (const [answer, expected] of cases) {
    const w = world([answer, HELLO]);
    assert.deepEqual(fault(await httpClient(REMOTE, w.deps).chat(input())), expected);
    assert.equal(w.calls.length, 1);
  }
});

test("LL25 AC-LL2.11, AC-LL3.1: no fault reason holds the key, the endpoint's message, a header or an address", async () => {
  const leaky: Scripted[] = [
    error(401, "invalid_api_key", { "x-request-id": MARKER, "www-authenticate": `Bearer ${MARKER}` }),
    error(400, `code with the key ${MARKER}`),
    // An endpoint that echoes the key as its error code: the code has the shape a reason may hold, and is still left out.
    error(400, MARKER),
    { status: 400, body: { error: { message: "m", type: MARKER } } },
    { status: 500, text: MARKER },
    { status: 302, headers: { location: `https://elsewhere.invalid/?k=${MARKER}` } },
    { status: 200, text: MARKER },
    ok({ content: null, refusal: MARKER }),
    { fail: new Error(`connect ECONNREFUSED ${MARKER}`) },
  ];
  for (const answer of leaky) {
    const w = world([answer, answer, answer]);
    const reply = await httpClient(REMOTE, w.deps).chat(input());
    assert.ok(!reply.ok);
    assert.equal(JSON.stringify(reply).includes(MARKER), false, JSON.stringify(reply));
    assert.match(reply.reason, /^[a-z_]+( [A-Za-z0-9_.-]{1,64})?$|^http_\d{3}( [A-Za-z0-9_.-]{1,64})?$/);
  }
});

test("LLR1 AC-LL3.1: a 2xx reply that holds the key, whole or as a piece, in any field is a bad_response with no retry, and a row with no key is not searched", async () => {
  const args = (text: string): string => JSON.stringify({ step_index: 0, candidate_id: "row-1", rung: "id", gesture: "type", text });
  const calls = (id: string, name: string, text: string): Record<string, unknown> => ({ content: null, tool_calls: [{ id, type: "function", function: { name, arguments: text } }] });
  const holding: Array<[why: string, answer: Scripted]> = [
    ["the text", ok({ content: `Your key is ${MARKER}.` })],
    ["the text, a piece of it", ok({ content: `It starts ${MARKER.slice(0, 12)}.` })],
    ["a call's arguments", ok(calls("call_1", "act", args(MARKER)))],
    // Each character of the key as a JSON escape: the arguments text holds no piece of it, and what it parses to holds it all.
    ["a call's arguments, written with JSON escapes", ok(calls("call_1", "act", args("HERE").replace("HERE", [...MARKER].map((sign) => `\\u${sign.charCodeAt(0).toString(16).padStart(4, "0")}`).join(""))))],
    ["a field's name in a call's arguments", ok(calls("call_1", "observe", JSON.stringify({ step_index: 0, [MARKER]: true })))],
    ["a call's name", ok(calls("call_1", `tool_${MARKER}`, "{}"))],
    ["a call's id", ok(calls(MARKER, "observe", '{"step_index":0}'))],
    ["the finish reason", ok({ content: "Done." }, { finish_reason: MARKER })],
    ["reasoning text, which the client drops", ok({ content: "Done.", reasoning_content: MARKER })],
    ["a field outside the choice", { status: 200, body: { ...(HELLO as { body: Record<string, unknown> }).body, system_fingerprint: MARKER } }],
  ];
  for (const [why, answer] of holding) {
    const w = world([answer, HELLO]);
    const reply = await httpClient(REMOTE, w.deps).chat(input());
    assert.deepEqual(reply, { ok: false, class: "other", reason: "bad_response" }, why);
    assert.equal(w.calls.length, 1, why);
  }
  // Eight of the key's characters in a row count and fewer don't, and a reply to a row that names no key variable is not searched.
  const eight = world([ok({ content: "MARKER is a word, and not-a-re is eight." })]);
  assert.equal((await httpClient(REMOTE, eight.deps).chat(input())).ok, false, "not-a-re is eight of the key's characters, in a row");
  const short = world([ok({ content: "MARKER-, a-real, 7f3a: each under eight." })]);
  assert.equal((await httpClient(REMOTE, short.deps).chat(input())).ok, true);
  const local = world([ok({ content: `A local row has no key, so ${MARKER} is a text like any other.` })], { MADE_UP_KEY: MARKER });
  assert.equal((await httpClient(LOCAL, local.deps).chat(input())).ok, true);
});

test("LLR2 AC-LL2.11, AC-LL3.1: an error code that is a piece of the key, or holds one, is left out of the reason line", async () => {
  // The review's case: a key of 89 characters, and a 400 whose code is its first 64, the longest a code may be.
  const long = `made-up-${"0123456789abcdefghijklmnopqrstuvwxyz".repeat(3)}`.slice(0, 89);
  const cases: Array<[key: string, answer: Scripted, reason: string]> = [
    [long, error(400, long.slice(0, 64)), "http_400"],
    [long, error(400, long.slice(-64)), "http_400"],
    [long, error(401, `invalid_${long.slice(30, 38)}`), "http_401"],
    [long, { status: 400, body: { error: { message: "m", type: long.slice(10, 40) } } }, "http_400"],
    [MARKER, error(400, MARKER.slice(0, 20)), "http_400"],
    // A code that holds no run of eight of the key's characters stays.
    [long, error(400, `invalid_${long.slice(30, 37)}`), `http_400 invalid_${long.slice(30, 37)}`],
    [long, error(401, "invalid_api_key"), "http_401 invalid_api_key"],
  ];
  for (const [key, answer, reason] of cases) {
    const w = world([answer], { MADE_UP_KEY: key });
    assert.equal(fault(await httpClient(REMOTE, w.deps).chat(input())).reason, reason);
  }
});

test("LLR14 AC-LL7.2: a finish reason is handed on only when it has the shape of a code; any other text is dropped", async () => {
  const kept = ["stop", "tool_calls", "end_turn", "function_call", "a.b-c_d", "x".repeat(64)];
  const dropped = ["two words", "x".repeat(65), "x".repeat(300_000), "line\nbreak", "", "[typed]", "naïve", "see https://endpoint.invalid/"];
  for (const finish of [...kept, ...dropped]) {
    const w = world([ok({ content: "Done." }, { finish_reason: finish })]);
    const reply = await httpClient(LOCAL, w.deps).chat(input());
    assert.ok(reply.ok);
    assert.equal(reply.finish, kept.includes(finish) ? finish : "", finish.slice(0, 40));
  }
});

test("LLR5 AC-LL4.10, AC-LL4.11: a reply cut at its output limit, and a reply the model refused, come back as faults that carry the reply's token counts", async () => {
  const counts = { reply: { usage: { input: 120, output: 30 } } };
  const cases: Array<[Scripted, Record<string, unknown>]> = [
    [ok({ content: "I was say" }, { finish_reason: "length" }), { ok: false, class: "other", reason: "output_cut", ...counts }],
    [ok({ content: null, refusal: "I can't help with that." }), { ok: false, class: "refusal", reason: "refusal", ...counts }],
    [ok({ content: "" }, { finish_reason: "content_filter" }), { ok: false, class: "refusal", reason: "refusal", ...counts }],
    // The counts are unusable: the reply still came, and what it spent is not known.
    [{ status: 200, body: { choices: [{ message: { role: "assistant", content: "I was" }, finish_reason: "length" }] } }, { ok: false, class: "other", reason: "output_cut", reply: {} }],
    [{ status: 200, body: { choices: [{ message: { role: "assistant", refusal: "No." }, finish_reason: "stop" }], usage: { prompt_tokens: -1, completion_tokens: 3 } } }, { ok: false, class: "refusal", reason: "refusal", reply: {} }],
  ];
  for (const [answer, expected] of cases) {
    const w = world([answer, HELLO]);
    assert.deepEqual(await httpClient(REMOTE, w.deps).chat(input()), expected);
    assert.equal(w.calls.length, 1);
  }
  // No other fault is a reply that came: a status, a body that is no reply, and a connection that failed carry no counts.
  for (const answer of [error(400, "context_length_exceeded"), { status: 200, body: { note: "no choices", usage: { prompt_tokens: 5, completion_tokens: 5 } } }, { fail: new Error("connect failed") }] as Scripted[]) {
    const w = world([answer, answer, answer]);
    assert.equal("reply" in (await httpClient(REMOTE, w.deps).chat(input())), false);
  }
});

test("LL25 AC-LL4.4, AC-LL4.5: when the segment's signal aborts, the request in flight is aborted and the call ends with no retry", async () => {
  const w = world([{ pending: true }, HELLO]);
  const stop = new AbortController();
  const pending = httpClient(REMOTE, w.deps).chat(input({ signal: stop.signal }));
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(w.calls.length, 1);
  assert.equal(w.calls[0]?.init.signal?.aborted, false);
  stop.abort();
  assert.deepEqual(fault(await pending), { class: "other", reason: "cancelled" });
  assert.equal(w.calls[0]?.init.signal?.aborted, true);
  assert.equal(w.calls.length, 1);

  // A signal already aborted makes no request.
  const before = world([HELLO]);
  assert.deepEqual(fault(await httpClient(REMOTE, before.deps).chat(input({ signal: AbortSignal.abort() }))), { class: "other", reason: "cancelled" });
  assert.equal(before.calls.length, 0);

  // An abort during a wait between attempts ends the call when the wait ends.
  const waiting = world([error(503, undefined, { "retry-after": "30" }), HELLO]);
  const during = new AbortController();
  const slept = waiting.deps.sleep;
  waiting.deps.sleep = async (ms, signal) => {
    await slept(ms, signal);
    if (waiting.sleeps.at(-1)?.kind === "wait") during.abort();
  };
  assert.deepEqual(fault(await httpClient(REMOTE, waiting.deps).chat(input({ signal: during.signal }))), { class: "other", reason: "cancelled" });
  assert.equal(waiting.calls.length, 1);
});

test("LL25: chat never throws: a sleep that rejects and an answer that isn't a response come back as faults", async () => {
  const broken = world([HELLO]);
  broken.deps.sleep = () => Promise.reject(new Error(`the timer broke ${MARKER}`));
  assert.deepEqual(fault(await httpClient(REMOTE, broken.deps).chat(input())), { class: "other", reason: "client_error" });

  const odd = world([]);
  let asked = 0;
  odd.deps.fetch = (() => {
    asked += 1;
    return Promise.resolve({} as Response);
  }) as typeof fetch;
  // The timeout's sleep ends when the client aborts it, as the world's does for an answer.
  odd.deps.sleep = (_ms, signal) => new Promise<void>((resolve) => signal.addEventListener("abort", () => resolve(), { once: true }));
  assert.deepEqual(fault(await httpClient(REMOTE, odd.deps).chat(input())), { class: "retries_exhausted", reason: "network" });
  assert.equal(asked, LEAN_ATTEMPTS);
});

// --- LL26: the replay stand-in (DR-LL5, AC-LL9.1). ---

const replayText = (...replies: unknown[]): string => JSON.stringify({ schema: 1, replies });
const replayReply = (content: string): unknown => ({ status: 200, headers: {}, body: { choices: [{ message: { role: "assistant", content }, finish_reason: "stop" }], usage: { prompt_tokens: 10, completion_tokens: 2 } } });

/** The real client over the stand-in, with the world's fake clock and sleep and no environment. */
function replayClient(text: string) {
  const parsed = parseReplay(text);
  assert.ok(parsed.ok, parsed.ok ? "" : parsed.problem);
  const w = world([], {});
  // The stand-in is the client's `fetch`; a wrapper tells the world a call is in flight, as its own fake does.
  const stand = replayFetch(parsed.replies);
  let asked = 0;
  const counted = ((url: unknown, init?: RequestInit) => {
    asked += 1;
    return stand(url as string, init);
  }) as typeof fetch;
  w.deps.sleep = (_ms, signal) => new Promise<void>((resolve) => (signal.aborted ? resolve() : signal.addEventListener("abort", () => resolve(), { once: true })));
  return { client: httpClient(REPLAY_PROFILE, { ...w.deps, fetch: counted }), asked: () => asked };
}

test("LL26 DR-LL5: a replay file's replies come back in order through the real client, with its retries and its parsing", async () => {
  const { client, asked } = replayClient(
    replayText(
      replayReply("first"),
      { status: 503, headers: { "retry-after": "0" }, body: { error: { code: "overloaded" } } },
      replayReply("second"),
      { status: 200, headers: {}, body: { choices: [{ message: { content: null, tool_calls: [{ id: "call_1", type: "function", function: { name: "finalize", arguments: "{}" } }] }, finish_reason: "tool_calls" }], usage: { prompt_tokens: 20, completion_tokens: 5 } } },
    ),
  );
  assert.deepEqual(await client.chat(input()), { ok: true, text: "first", toolCalls: [], finish: "stop", usage: { input: 10, output: 2 } });
  // The 503 is an HTTP answer like any other: the client tries again and takes the next one.
  assert.deepEqual(await client.chat(input()), { ok: true, text: "second", toolCalls: [], finish: "stop", usage: { input: 10, output: 2 } });
  assert.deepEqual(await client.chat(input()), { ok: true, text: "", toolCalls: [{ id: "call_1", name: "finalize", argumentsText: "{}" }], finish: "tool_calls", usage: { input: 20, output: 5 } });
  assert.equal(asked(), 4);
});

test("LL26 AC-LL9.1: a call past the last reply is a fault of class other, reason replay_exhausted, after one attempt", async () => {
  const { client, asked } = replayClient(replayText(replayReply("only")));
  assert.equal((await client.chat(input())).ok, true);
  assert.deepEqual(fault(await client.chat(input())), { class: "other", reason: "replay_exhausted" });
  assert.equal(asked(), 2, "the call past the end is not tried again");
  assert.deepEqual(fault(await client.chat(input())), { class: "other", reason: "replay_exhausted" });
  // An empty file is exhausted at the first call.
  const empty = replayClient(replayText());
  assert.deepEqual(fault(await empty.client.chat(input())), { class: "other", reason: "replay_exhausted" });
});

test("LL26 AC-LL9.5: the replay profile is named replay, costs nothing, names no key variable, and its client sends no key", async () => {
  assert.equal(REPLAY_PROFILE.name, "replay");
  assert.equal(REPLAY_PROFILE.key_env, undefined);
  assert.equal(REPLAY_PROFILE.usd_per_mtok_in, 0);
  assert.equal(REPLAY_PROFILE.usd_per_mtok_out, 0);
  const seen: RequestInit[] = [];
  const stand = replayFetch([{ status: 200, headers: {}, body: { choices: [{ message: { content: "hi" }, finish_reason: "stop" }] } }]);
  const w = world([], { MADE_UP_KEY: MARKER });
  w.deps.sleep = (_ms, signal) => new Promise<void>((resolve) => signal.addEventListener("abort", () => resolve(), { once: true }));
  const spy = ((url: unknown, init?: RequestInit) => {
    seen.push(init ?? {});
    return stand(url as string, init);
  }) as typeof fetch;
  assert.equal((await httpClient(REPLAY_PROFILE, { ...w.deps, fetch: spy }).chat(input())).ok, true);
  assert.deepEqual(seen[0]?.headers, { "content-type": "application/json" });
});

test("LL26 DR-LL5: a file that isn't schema 1, or whose replies aren't HTTP answers, is refused", () => {
  assert.deepEqual(parseReplay(replayText()), { ok: true, replies: [] });
  const good = { status: 200, headers: { "retry-after": "1" }, body: { any: ["json"] } };
  assert.deepEqual(parseReplay(replayText(good)), { ok: true, replies: [good] });
  const bad: Array<[string, string, string]> = [
    ["not JSON", "{", "the replay file is not JSON"],
    ["a list", "[]", "the replay file is a JSON object with schema 1 and a replies list"],
    ["schema 2", JSON.stringify({ schema: 2, replies: [] }), "the replay file is not schema 1"],
    ["no schema", JSON.stringify({ replies: [] }), "the replay file is not schema 1"],
    ["no replies", JSON.stringify({ schema: 1 }), "the replay file is a JSON object with schema 1 and a replies list"],
    ["a field too many", JSON.stringify({ schema: 1, replies: [], recorded_from: "x" }), "the replay file has no field recorded_from"],
    ["a reply that isn't an object", replayText("200"), "replies[0] is not an object with status, headers and body"],
    ["a reply with no status", replayText({ headers: {}, body: {} }), "replies[0] is not an object with status, headers and body"],
    ["a reply with no headers", replayText(good, { status: 200, body: {} }), "replies[1] is not an object with status, headers and body"],
    ["a reply with no body", replayText({ status: 200, headers: {} }), "replies[0] is not an object with status, headers and body"],
    ["a reply with a field too many", replayText({ ...good, delay_ms: 5 }), "replies[0] is not an object with status, headers and body"],
    ["a status that isn't an HTTP status", replayText({ ...good, status: 99 }), "replies[0].status is not a whole number from 200 to 599"],
    ["a status as text", replayText({ ...good, status: "200" }), "replies[0].status is not a whole number from 200 to 599"],
    ["a header that isn't text", replayText({ ...good, headers: { "retry-after": 1 } }), "replies[0].headers is not an object of texts"],
    ["headers as a list", replayText({ ...good, headers: [] }), "replies[0].headers is not an object of texts"],
  ];
  for (const [label, text, problem] of bad) assert.deepEqual(parseReplay(text), { ok: false, problem }, label);
});
