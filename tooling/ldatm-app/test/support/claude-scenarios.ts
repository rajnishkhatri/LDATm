import type { HookCallbackMatcher, PreToolUseHookInput } from "@anthropic-ai/claude-agent-sdk";

import { claudeLoop } from "../../src/adapters/claude-sdk/loop.js";
import type { DeferredToolUse, LoopEvent, QueryFn, QueryInput } from "../../src/adapters/claude-sdk/stream.js";
import type { LoopFactory, Scenario } from "./conformance.js";

/**
 * A faked `query()` for the Claude adapter (spec ldatm-author-claude-adapter §2, "A faked query()"; plan §2.2): a
 * `QueryFn` that plays a model by hand and calls no model. Written by hand, typed with the SDK's own types.
 *
 * A tool call goes as the SDK sends one: the `PreToolUse` hook registered for that tool's exact name runs first (the
 * ask gate), with `onFailure: "block"` honoured, and only then the tool's handler. The two closed-set guards, which
 * have no matcher, are the SDK's own tool rule and are left out here: `options.test.ts` and `tools-sdk.test.ts` hold
 * them, and leaving them out lets the conformance suite reach the dispatcher's allowed set, the port's own rule, which
 * AC-CA6.2 keeps beside them.
 */

export type Called =
  | { kind: "ran"; text: string; isError: boolean }
  | { kind: "denied"; reason: string }
  | { kind: "deferred"; deferred: DeferredToolUse };

export interface Sdk {
  input: QueryInput;
  /** Which start the adapter made, read from the options it passed: a read start allows only `read_answer`. */
  start: "first" | "resume" | "read";
  signal: AbortSignal;
  /** One tool call, gate first. `id` is the tool_use id; one is made up when it isn't given. */
  call(name: string, args?: Record<string, unknown>, id?: string): Promise<Called>;
  /** Waits for the query's abort, then throws, as the SDK's iteration does. */
  stall(): Promise<never>;
}

export class AbortError extends Error {}

const SERVER = "ldatm";

export function fakeQuery(play: (sdk: Sdk) => AsyncGenerator<LoopEvent>): { query: QueryFn; seen: QueryInput[] } {
  const seen: QueryInput[] = [];
  const query: QueryFn = (input) => {
    seen.push(input);
    const signal = input.options.abortController?.signal ?? new AbortController().signal;
    const allowed = input.options.allowedTools ?? [];
    const start = allowed.length === 1 && allowed[0] === `mcp__${SERVER}__read_answer` ? "read" : input.options.resume !== undefined ? "resume" : "first";
    let made = 0;
    const sdk: Sdk = {
      input,
      start,
      signal,
      call: async (name, args = {}, id) => {
        made += 1;
        const toolUseId = id ?? `toolu_${String(made).padStart(2, "0")}`;
        const full = `mcp__${SERVER}__${name}`;
        const matchers: HookCallbackMatcher[] = input.options.hooks?.PreToolUse ?? [];
        for (const matcher of matchers.filter((item) => item.matcher === full)) {
          for (const hook of matcher.hooks) {
            const hookInput = {
              hook_event_name: "PreToolUse",
              session_id: "sess-1",
              transcript_path: "/dev/null",
              cwd: input.options.cwd ?? "",
              tool_name: full,
              tool_input: args,
              tool_use_id: toolUseId,
            } satisfies PreToolUseHookInput;
            let out;
            try {
              out = await hook(hookInput, toolUseId, { signal });
            } catch (err) {
              // mirror:hooks.md#block-the-action-when-a-callback-fails
              if (matcher.onFailure === "block") return { kind: "denied", reason: `blocked: ${err instanceof Error ? err.message : "the hook failed"}` };
              continue;
            }
            const decided = "hookSpecificOutput" in out && out.hookSpecificOutput?.hookEventName === "PreToolUse" ? out.hookSpecificOutput : undefined;
            if (decided?.permissionDecision === "deny") return { kind: "denied", reason: decided.permissionDecisionReason ?? "" };
            if (decided?.permissionDecision === "defer") return { kind: "deferred", deferred: { id: toolUseId, name: full, input: args } };
          }
        }
        const def = input.tools.find((item) => item.name === name);
        if (def === undefined) return { kind: "denied", reason: `no tool ${name}` };
        const out = await def.handler(args, {});
        return { kind: "ran", text: out.content.map((block) => (block.type === "text" ? block.text : "")).join(""), isError: out.isError === true };
      },
      stall: () =>
        new Promise<never>((_, reject) => {
          if (signal.aborted) reject(new AbortError("aborted"));
          else signal.addEventListener("abort", () => reject(new AbortError("aborted")), { once: true });
        }),
    };
    return play(sdk);
  };
  return { query, seen };
}

/** A result event, as `loopEvents` gives one. */
export function result(subtype: Extract<LoopEvent, { type: "result" }>["subtype"], extra: Partial<Extract<LoopEvent, { type: "result" }>> = {}): LoopEvent {
  return { type: "result", subtype, session_id: "sess-1", num_turns: 1, total_cost_usd: 0.5, is_error: false, stop_reason: null, ...extra };
}

/** The result the SDK gives when the ask gate deferred a call (mirror:hooks.md, `defer`). */
export function deferredResult(called: Called, extra: Partial<Extract<LoopEvent, { type: "result" }>> = {}): LoopEvent {
  if (called.kind !== "deferred") throw new Error(`the call was ${called.kind}, not deferred`);
  return result("success", { stop_reason: "tool_deferred", deferred_tool_use: called.deferred, ...extra });
}

// --- The conformance suite's scenarios (task CA36, FF-28.12), each played as a faked query for the Claude adapter. ---

/** A signed-form ask input, as the ask gate's shape check accepts one. */
export const ASK_INPUT = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The row.", reason: "No row says so.", rows: ["row-1"], observe_path: "sources/observe-0001.xml" };

const session = (type: "session" | "step"): LoopEvent => ({ type, session_id: "sess-1" });
const words = (text: string): LoopEvent => ({ type: "words", session_id: "sess-1", blocks: [{ kind: "text", text }], stop_reason: null, typed: [] });

/** A model turn, unless the SDK's own turn cap (`maxTurns`) is reached first: then the result the SDK gives at its cap. */
function* turn(sdk: Sdk, played: { turns: number }): Generator<LoopEvent, boolean> {
  if (played.turns >= (sdk.input.options.maxTurns ?? Infinity)) {
    yield result("error_max_turns", { is_error: true, num_turns: played.turns });
    return false;
  }
  played.turns += 1;
  yield session("step");
  return true;
}

export type Play = (sdk: Sdk) => AsyncGenerator<LoopEvent>;

export const CLAUDE_SCENARIOS: Record<Scenario, Play> = {
  finish: async function* (sdk) {
    yield session("session");
    yield session("step");
    yield words("I look first.");
    await sdk.call("observe", { step_index: 1 });
    await sdk.call("finalize");
    yield result("success", { num_turns: 1 });
  },
  pause_resume: async function* (sdk) {
    yield session("session");
    yield session("step");
    if (sdk.start === "first") {
      await sdk.call("observe", { step_index: 1 });
      yield deferredResult(await sdk.call("ask", ASK_INPUT));
      return;
    }
    await sdk.call("stamp");
    await sdk.call("finalize");
    yield result("success");
  },
  read: async function* (sdk) {
    yield session("session");
    yield session("step");
    if (sdk.start === "first") {
      yield deferredResult(await sdk.call("ask", ASK_INPUT));
      return;
    }
    // The model asks for a device tool in a read start: the dispatcher must refuse it before any handler runs.
    await sdk.call("act", { step_index: 1, candidate_id: "row-1", rung: "id", gesture: "tap" });
    await sdk.call("ask", ASK_INPUT);
    yield result("success");
  },
  fault_usage_limit: async function* (sdk) {
    yield session("session");
    yield session("step");
    await sdk.call("observe", { step_index: 1 });
    yield result("error_during_execution", { is_error: true, api_error: "unknown", api_error_text: "API Error: 400 You have reached your specified API usage limits." });
  },
  fault_auth: async function* (sdk) {
    yield session("session");
    yield session("step");
    await sdk.call("observe", { step_index: 1 });
    yield result("success", { is_error: true, api_error: "authentication_failed", api_error_text: "Invalid API key" });
  },
  fault_refusal: async function* (sdk) {
    yield session("session");
    yield session("step");
    await sdk.call("observe", { step_index: 1 });
    yield result("success", { stop_reason: "refusal" });
  },
  many_turns: async function* (sdk) {
    const played = { turns: 0 };
    yield session("session");
    for (const text of ["one", "two", "three"]) {
      if (!(yield* turn(sdk, played))) return;
      yield words(text);
    }
    if (!(yield* turn(sdk, played))) return;
    await sdk.call("finalize");
    yield result("success", { num_turns: played.turns });
  },
  stall: async function* (sdk) {
    yield session("session");
    yield session("step");
    await sdk.stall();
  },
};

/** The Claude adapter for a scenario, with its query faked and its transcript read as no spend. */
export function claudeFactory(scenarios: Record<Scenario, Play> = CLAUDE_SCENARIOS): LoopFactory {
  return (scenario) => claudeLoop({ query: fakeQuery(scenarios[scenario]).query, transcriptSpend: async () => 0 });
}
