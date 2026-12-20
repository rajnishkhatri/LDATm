import type { FaultClass } from "../../ports/author-loop.js";
import { LEAN_ATTEMPT_TIMEOUT_MS, LEAN_ATTEMPTS, LEAN_MAX_OUTPUT_TOKENS, LEAN_MAX_RESPONSE_BYTES } from "../../wire/limits.js";
import { CODE, ReplayExhausted, classify, errorCode, holdsKey, isRecord, retryWaitMs, type Answer, type Fault, type Tokens } from "./faults.js";
import type { Profile } from "./profiles.js";

/**
 * The model client (spec ldatm-author-lean-loop, AC-LL2, AC-LL3, DR-LL3; plan §3.1): the seam between the lean loop
 * and an endpoint, and its one real form, the HTTP client. The loop sends a conversation and tool definitions and gets
 * one reply or one fault; it knows nothing of HTTP. This is the only source file that calls `fetch`, and the only
 * place the lean adapter retries (AC-LL2.9, AC-LL2.10).
 */

/** `id` is the endpoint's own, used only to pair a result with its call inside the conversation (AC-LL5.7). */
export type ToolCall = { id: string; name: string; argumentsText: string };
export type ChatMessage =
  | { role: "system" | "user"; content: string }
  | { role: "assistant"; content: string; toolCalls: ToolCall[] }
  | { role: "tool"; toolCallId: string; content: string };
export type ToolDef = { name: string; description: string; parameters: Record<string, unknown> };
/**
 * `usage` is there only when both token counts are whole numbers, 0 or more (AC-LL4.6). Reasoning text is dropped
 * (AC-LL7.5). A fault holds `reply` when a reply came and was not handed on, cut short or refused: it is a turn, and
 * its tokens were spent (AC-LL4.10, AC-LL4.11).
 */
export type ChatReply =
  | { ok: true; text: string; toolCalls: ToolCall[]; finish: string; usage?: Tokens }
  | { ok: false; class: FaultClass; reason: string; reply?: { usage?: Tokens } };
/** `deadline` is the segment's, on the clock the client was built with. */
export type ChatInput = { messages: ChatMessage[]; tools: ToolDef[]; deadline: number; signal: AbortSignal };
/** `chat` never throws. */
export interface ModelClient {
  chat(input: ChatInput): Promise<ChatReply>;
}
/** Everything the HTTP client touches outside itself, handed in so a test fakes each. `sleep` ends early when its signal aborts. */
export type HttpDeps = { fetch: typeof fetch; env: Readonly<Record<string, string | undefined>>; now: () => number; sleep: (ms: number, signal: AbortSignal) => Promise<void> };

/** DR-LL3: one message in the endpoint's shape. A reply that held only tool calls has no text, sent as null. */
function wire(message: ChatMessage): Record<string, unknown> {
  if (message.role === "tool") return { role: "tool", tool_call_id: message.toolCallId, content: message.content };
  if (message.role !== "assistant") return { role: message.role, content: message.content };
  const calls = message.toolCalls.map((call) => ({ id: call.id, type: "function", function: { name: call.name, arguments: call.argumentsText } }));
  return { role: "assistant", content: message.content === "" ? null : message.content, ...(calls.length > 0 ? { tool_calls: calls } : {}) };
}

/** The body's text, or undefined when it is larger than `cap` bytes. */
async function readCapped(response: Response, cap: number): Promise<string | undefined> {
  if (response.body === null) return "";
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return Buffer.concat(chunks).toString("utf8");
    size += value.byteLength;
    if (size > cap) {
      await reader.cancel();
      return undefined;
    }
    chunks.push(value);
  }
}

/** DR-LL3, "read from the reply": a 2xx body as a reply, or the row of DR-LL1 it falls under (AC-LL2.5 to AC-LL2.7). */
function readReply(body: unknown): ChatReply | Answer {
  const choice = isRecord(body) && Array.isArray(body.choices) ? (body.choices[0] as unknown) : undefined;
  const message = isRecord(choice) ? choice.message : undefined;
  if (!isRecord(body) || !isRecord(choice) || !isRecord(message)) return { kind: "bad_response" };
  // A finish reason is the endpoint's own text, and it goes to the model row. One that hasn't a code's shape is dropped.
  const finish = typeof choice.finish_reason === "string" && CODE.test(choice.finish_reason) ? choice.finish_reason : "";
  const counts = isRecord(body.usage) ? [body.usage.prompt_tokens, body.usage.completion_tokens] : [];
  const usable = counts.length === 2 && counts.every((count) => typeof count === "number" && Number.isInteger(count) && count >= 0);
  const spent = usable ? { usage: { input: counts[0] as number, output: counts[1] as number } } : {};
  if ((typeof message.refusal === "string" && message.refusal !== "") || finish === "content_filter") return { kind: "refusal", reply: spent };
  // No tool call of a cut reply is handed on: its arguments may be cut short.
  if (finish === "length") return { kind: "output_cut", reply: spent };
  const raw = message.tool_calls ?? [];
  if (!Array.isArray(raw)) return { kind: "bad_response" };
  const toolCalls: ToolCall[] = [];
  for (const item of raw as unknown[]) {
    const fn = isRecord(item) ? item.function : undefined;
    if (!isRecord(item) || !isRecord(fn) || typeof item.id !== "string" || item.id === "" || typeof fn.name !== "string" || fn.name === "" || typeof fn.arguments !== "string") {
      return { kind: "bad_response" };
    }
    toolCalls.push({ id: item.id, name: fn.name, argumentsText: fn.arguments });
  }
  const text = typeof message.content === "string" ? message.content : "";
  return { ok: true, text, toolCalls, finish, ...spent };
}

export function httpClient(profile: Profile, deps: HttpDeps): ModelClient {
  const url = `${profile.base_url.replace(/\/+$/, "")}/chat/completions`;

  /** One attempt: the request, and what came back. It never rejects. */
  async function send(input: ChatInput, key: string | undefined, signal: AbortSignal): Promise<ChatReply | Answer> {
    const body = {
      model: profile.model,
      messages: input.messages.map(wire),
      tools: input.tools.map((item) => ({ type: "function", function: { name: item.name, description: item.description, parameters: item.parameters } })),
      max_tokens: profile.max_output_tokens ?? LEAN_MAX_OUTPUT_TOKENS,
      stream: false,
      ...(profile.one_call_per_reply === true ? { parallel_tool_calls: false } : {}),
    };
    // AC-LL3.1: the key's one place. A redirect is not followed, so no other host is sent it: its status comes back
    // as it is, and the fault table ends the call on it (AC-LL2.8).
    const headers = { "content-type": "application/json", ...(key !== undefined ? { authorization: `Bearer ${key}` } : {}) };
    try {
      const response = await deps.fetch(url, { method: "POST", headers, body: JSON.stringify(body), redirect: "manual", signal });
      const text = await readCapped(response, LEAN_MAX_RESPONSE_BYTES);
      let parsed: unknown;
      try {
        parsed = text === undefined ? undefined : JSON.parse(text);
      } catch {
        // Not JSON. `JSON.parse` never gives undefined, so undefined below means "no body the client can read".
        parsed = undefined;
      }
      if (response.status >= 200 && response.status < 300) {
        const read: ChatReply | Answer = parsed === undefined ? { kind: "bad_response" } : readReply(parsed);
        // AC-LL3.1: the endpoint was sent the key. A reply that holds it, whole or as a piece, in any field at all is
        // not handed on: nothing of it reaches a row, the conversation or a helper. A fault carries none of the body's text.
        return "ok" in read && holdsKey(parsed, key) ? { kind: "bad_response" } : read;
      }
      const code = errorCode(parsed);
      // An endpoint that echoes the key, or a piece of it, as its error code doesn't get it into a reason line.
      const safe = code !== undefined && !holdsKey(code, key) ? { code } : {};
      return { kind: "status", status: response.status, ...safe, retryAfter: response.headers.get("retry-after") };
    } catch (err) {
      // The connection failed, the request was aborted, or the body broke off. AC-LL9.1: a stand-in with no reply left.
      return { kind: err instanceof ReplayExhausted ? "replay_exhausted" : "network" };
    }
  }

  async function attempts(input: ChatInput): Promise<ChatReply> {
    const key = profile.key_env === undefined ? undefined : deps.env[profile.key_env];
    // The composition root refuses such a start (AC-LL1.3). Here it fails closed: no request leaves without the key.
    if (profile.key_env !== undefined && (key === undefined || key === "")) return { ok: false, class: "auth", reason: "key_unset" };
    const cancelled: ChatReply = { ok: false, class: "other", reason: "cancelled" };
    let last: Fault & { reply?: { usage?: Tokens } } = { class: "retries_exhausted", reason: "timeout" };
    for (let tried = 1; tried <= LEAN_ATTEMPTS; tried += 1) {
      if (input.signal.aborted) return cancelled;
      const left = input.deadline - deps.now();
      if (left <= 0) break;
      const call = new AbortController();
      const timer = new AbortController();
      const stop = (): void => call.abort();
      input.signal.addEventListener("abort", stop, { once: true });
      // AC-LL2.10: the attempt ends at its timeout, or at the segment's deadline if that is sooner.
      const sent = send(input, key, call.signal);
      const timeout = deps.sleep(Math.min(LEAN_ATTEMPT_TIMEOUT_MS, left), timer.signal).then((): Answer => ({ kind: "timeout" }));
      const out = await Promise.race([sent, timeout]);
      timer.abort();
      call.abort();
      input.signal.removeEventListener("abort", stop);
      if (input.signal.aborted) return cancelled;
      if ("ok" in out) return out;
      const verdict = classify(out);
      last = { class: verdict.class, reason: verdict.reason, ...("reply" in out && out.reply !== undefined ? { reply: out.reply } : {}) };
      if (!verdict.retry) break;
      // AC-LL2.3: the wait the endpoint asked for, capped, and never past the deadline. With no header there is no wait.
      const wait = tried < LEAN_ATTEMPTS ? Math.min(retryWaitMs(out.kind === "status" ? out.retryAfter : null, deps.now()), input.deadline - deps.now()) : 0;
      if (wait > 0) await deps.sleep(wait, input.signal);
    }
    return { ok: false, ...last };
  }

  // A handed-in clock or sleep that threw ends the call as a fault. The words are fixed: an error's own text could hold anything.
  return { chat: (input) => attempts(input).catch((): ChatReply => ({ ok: false, class: "other", reason: "client_error" })) };
}
