import { query, type Options, type SDKMessage, type SDKResultMessage, type SDKUserMessage, type SdkMcpToolDefinition } from "@anthropic-ai/claude-agent-sdk";

import { apiErrorText } from "../../api-error.js";

/**
 * The SDK's message stream as the Claude adapter reads it (spec ldatm-author-claude-adapter §6.3; plan §2.1). Copied
 * from `runner.ts` in wave 3 (task CA30), so `runner.ts` never imports from an adapter; `runner.ts`'s copy goes with it
 * in wave 4 (CA45).
 */

export type ResultSubtype = SDKResultMessage["subtype"];

/** A tool call the gate deferred: `deferred_tool_use` on the result (mirror:typescript.md, `SDKResultMessage`). */
export interface DeferredToolUse {
  id: string;
  name: string;
  input: Record<string, unknown>;
}

/** What the adapter reads from the SDK stream. Tool results reach it through the tool host, never here. */
export type LoopEvent =
  | { type: "session"; session_id: string }
  /** One model turn: an assistant message id not seen before. Counted only when no result event comes. */
  | { type: "step"; session_id: string }
  /**
   * One assistant message's own words (task CA35, AC-CA5.2): its text and thinking blocks in order, and its stop reason
   * when it has one. `typed` is the text any `act` call in the message types, so the adapter can write it as `[typed]`
   * (AC-CA5.1); no other part of a tool call's input is here (AC-CA5.3). Yielded after the message's `step`, for a
   * message with a text or thinking block or a typed text.
   */
  | { type: "words"; session_id: string; blocks: Array<{ kind: "text" | "thinking"; text: string }>; stop_reason: string | null; typed: string[] }
  | {
      type: "result";
      subtype: ResultSubtype;
      session_id: string;
      num_turns: number;
      total_cost_usd: number;
      is_error?: boolean;
      stop_reason?: string | null;
      terminal_reason?: string;
      deferred_tool_use?: DeferredToolUse;
      result?: string;
      errors?: string[];
      /** The last assistant message's `error`, such as `billing_error` (mirror:typescript.md, `SDKAssistantMessage`). */
      api_error?: string;
      /** That message's text, where Claude Code puts the API's own error message (`api-error.ts`). */
      api_error_text?: string;
    };

export interface QueryInput {
  /** A string, or a message stream (mirror:streaming-vs-single-mode.md). IB35 probes which resumes a deferred call. */
  prompt: string | AsyncIterable<SDKUserMessage>;
  options: Options;
  /** The tool definitions the in-process server holds, so a scripted query can call the real handlers. */
  tools: ReadonlyArray<SdkMcpToolDefinition<any>>;
}

export type QueryFn = (input: QueryInput) => AsyncIterable<LoopEvent>;

/** Start the wall-clock timer and return its cancel. */
export type TimerFn = (fire: () => void, ms: number) => () => void;

/** The SDK loop a live run uses. */
export const liveQuery: QueryFn = ({ prompt, options }) => liveLoop(prompt, options);

function liveLoop(prompt: string | AsyncIterable<SDKUserMessage>, options: Options): AsyncIterable<LoopEvent> {
  return loopEvents(query({ prompt, options }));
}

/** The SDK's message stream as the events the adapter reads. */
export async function* loopEvents(messages: AsyncIterable<SDKMessage>): AsyncIterable<LoopEvent> {
  // mirror:agent-loop.md#handle-the-result
  let announced = false;
  let apiError: string | undefined;
  let apiText: string | undefined;
  const steps = new Set<string>();
  for await (const message of messages) {
    // Keep the session id from the first message, so an aborted run still records it.
    if (!announced && "session_id" in message && typeof message.session_id === "string" && message.session_id !== "") {
      announced = true;
      yield { type: "session", session_id: message.session_id };
    }
    if (message.type === "assistant") {
      apiError = message.error;
      apiText = message.error === undefined ? undefined : apiErrorText(message.message.content);
      // mirror:cost-tracking.md: one step can send several assistant messages that share one id.
      if (!steps.has(message.message.id)) {
        steps.add(message.message.id);
        yield { type: "step", session_id: message.session_id };
      }
      const words = wordsOf(message.message.content);
      if (words.blocks.length > 0 || words.typed.length > 0) yield { type: "words", session_id: message.session_id, ...words, stop_reason: message.message.stop_reason ?? null };
    }
    if (message.type === "result") {
      yield {
        ...sdkResult(message),
        ...(apiError !== undefined ? { api_error: apiError } : {}),
        ...(apiError !== undefined && apiText !== undefined ? { api_error_text: apiText } : {}),
      };
    }
  }
}

/** The act tool's name as the SDK calls it (mirror:mcp.md#tool-naming-convention). */
const ACT_TOOL = "mcp__ldatm__act";

/** An assistant message's text and thinking blocks, and the text its act calls type. Content the SDK left out reads as none. */
function wordsOf(content: unknown): { blocks: Array<{ kind: "text" | "thinking"; text: string }>; typed: string[] } {
  const blocks: Array<{ kind: "text" | "thinking"; text: string }> = [];
  const typed: string[] = [];
  if (!Array.isArray(content)) return { blocks, typed };
  for (const block of content as unknown[]) {
    if (typeof block !== "object" || block === null) continue;
    const item = block as { type?: unknown; text?: unknown; thinking?: unknown; name?: unknown; input?: unknown };
    if (item.type === "text" && typeof item.text === "string") blocks.push({ kind: "text", text: item.text });
    else if (item.type === "thinking" && typeof item.thinking === "string") blocks.push({ kind: "thinking", text: item.thinking });
    else if (item.type === "tool_use" && item.name === ACT_TOOL && typeof item.input === "object" && item.input !== null) {
      const text = (item.input as { text?: unknown }).text;
      if (typeof text === "string" && text !== "") typed.push(text);
    }
  }
  return { blocks, typed };
}

export function sdkResult(message: SDKResultMessage): Extract<LoopEvent, { type: "result" }> {
  const common = {
    type: "result" as const,
    subtype: message.subtype,
    session_id: message.session_id,
    num_turns: message.num_turns,
    total_cost_usd: message.total_cost_usd,
    is_error: message.is_error,
    stop_reason: message.stop_reason,
    ...(message.terminal_reason !== undefined ? { terminal_reason: message.terminal_reason } : {}),
  };
  if (message.subtype === "success") {
    return { ...common, result: message.result, ...(message.deferred_tool_use ? { deferred_tool_use: message.deferred_tool_use } : {}) };
  }
  return { ...common, errors: message.errors };
}
