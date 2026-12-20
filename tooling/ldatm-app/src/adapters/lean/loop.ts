import type { AuthorLoop, FaultClass, ResumeToken, SegmentInput, SegmentOutcome, StopReason } from "../../ports/author-loop.js";
import { askSchemaFor, authorSchemas } from "../../tool-shapes.js";
import { notRunText, pausedCallText, refusedInputText, toolResultText } from "../../tool-text.js";
import { redactTyped } from "../../typed-redaction.js";
import type { ChatMessage, ModelClient, ToolCall } from "./client.js";
import { isRecord } from "./faults.js";
import type { Profile } from "./profiles.js";
import { startPrompt } from "./prompts.js";
import { loadSaved, opaqueOf, type LeanStateStore, type Saved } from "./state.js";
import { toolDefs } from "./tool-defs.js";

/**
 * The lean loop (spec ldatm-author-lean-loop, AC-LL4 to AC-LL7, AC-LL8.2; plan §3.2): the `AuthorLoop` whose turn loop
 * is our own code. It sends the conversation to a model client, runs the reply's tool calls through the dispatcher one
 * at a time, counts turns and spend itself, and at a pause saves the conversation through the store it was handed. It
 * knows nothing of HTTP, opens no file of a run, and never throws out of `run`: anything that goes wrong is a fault.
 */

export const LEAN_LABEL = "ldatm-app/lean";

/** A timer a test can fire by hand: it calls `fire` after `ms`, and the function it returns cancels it. */
export type Timer = (fire: () => void, ms: number) => () => void;

/**
 * `store` is where the conversation of a pause is saved and loaded. `now` is the clock the model client was built
 * with, since the deadline handed to it is a time on that clock.
 */
export type LeanDeps = { client: ModelClient; prices: Pick<Profile, "usd_per_mtok_in" | "usd_per_mtok_out">; store: LeanStateStore; now?: () => number; timer?: Timer };

/** The turns and spend of a segment and when it started, kept outside `play` so a caught throw still reports them. */
type Count = { turns: number; usd: number; started: number };

/** The reason the loop's stop is aborted with at the time cap, which tells it from a cancel. */
const TIME_CAP = "time_cap";

const realTimer: Timer = (fire, ms) => {
  const handle = setTimeout(fire, Math.min(ms, 2 ** 31 - 1));
  return () => clearTimeout(handle);
};

/** A call's arguments as the endpoint sent them: a JSON value, or undefined when the text isn't JSON. */
function parseArguments(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

/**
 * AC-LL5.2: the words the model reads in place of a result when a call isn't dispatched, or undefined when it is.
 * Arguments that aren't a JSON object never are. A name the segment allows is checked against its strict schema, `ask`
 * against the form its input takes. Any other name goes to the dispatcher, which refuses it and records that (AC-LL5.1).
 */
function refusal(name: string, input: unknown, allowed: readonly string[]): string | undefined {
  if (!isRecord(input)) return refusedInputText(name, "input", "the arguments are not a JSON object");
  if (!allowed.includes(name) || !Object.hasOwn(authorSchemas, name)) return undefined;
  const schema = name === "ask" ? askSchemaFor(input) : authorSchemas[name as keyof typeof authorSchemas];
  const issue = schema.safeParse(input).error?.issues[0];
  return issue === undefined ? undefined : refusedInputText(name, issue.path.join(".") || "input", issue.message);
}

export function leanLoop(deps: LeanDeps): AuthorLoop {
  const now = deps.now ?? Date.now;
  const running = new Map<string, AbortController>();
  /** Every text the run typed through `act`, written as `[typed]` in any later model row (AC-LL7.3). */
  const typed = new Set<string>();
  const noteTyped = (calls: readonly ToolCall[]): void => {
    for (const call of calls) {
      const input = call.name === "act" ? parseArguments(call.argumentsText) : undefined;
      if (isRecord(input) && typeof input.text === "string" && input.text !== "") typed.add(input.text);
    }
  };
  const usageOf = (count: Count): SegmentOutcome["usage"] => ({ turns: count.turns, usd: count.usd, ms: Math.max(0, now() - count.started) });

  /** `signal` is the loop's stop: the segment's own signal, a cancel, or the time cap. */
  async function play(segment: SegmentInput, signal: AbortSignal, count: Count): Promise<SegmentOutcome> {
    const stopped = (reason: StopReason): SegmentOutcome => ({ usage: usageOf(count), kind: "stopped", reason });
    const fault = (cls: FaultClass, reason: string): SegmentOutcome => ({ usage: usageOf(count), kind: "fault", class: cls, reason });
    const start = segment.start;
    // AC-LL4.1: no budget left, so no model call.
    if (!(segment.caps.usd > 0)) return stopped("stop_loss_usd");
    const messages: ChatMessage[] = [];
    const part = start.kind === "read" ? "read" : "author";
    /** The call a resume recalls. A read segment that pauses keeps it: the driver opens no form for an ask deferred there. */
    let recall: Saved["paused_call"] | undefined;
    if (start.kind === "first") messages.push({ role: "system", content: segment.systemPrompt }, { role: "user", content: start.message });
    else {
      // AC-LL6.1: a pause another loop wrote is not this loop's to go on from. No model call.
      if (start.token.adapter !== LEAN_LABEL) return fault("other", "token_label");
      // AC-LL6.2: the conversation is missing, can't be read, isn't schema 1 or isn't the text the token names. No
      // model call.
      const saved = loadSaved(deps.store, start.token.opaque, LEAN_LABEL);
      if (saved === undefined) return fault("other", "no_saved_conversation");
      // AC-LL6.5, AC-LL6.6: the conversation as it was saved, then the recall or the read prompt, which names the call
      // the run paused on. The person's answer is never in it: it comes as the `ask` tool's result.
      messages.push(...saved.messages, { role: "user", content: startPrompt(start.kind, saved.paused_call.id) });
      if (start.kind === "read") recall = saved.paused_call;
      // AC-LL7.3, AC-LL6.8: what the run typed before the pause is typed text in a new process too.
      for (const message of saved.messages) if (message.role === "assistant") noteTyped(message.toolCalls);
    }
    const tools = toolDefs(segment.tools.allowed);
    const deadline = count.started + segment.caps.ms;
    /** AC-LL4.4, AC-LL4.5: why the segment ends now, if it does: the stop signal first, then the clock. */
    const halted = (): StopReason | undefined => (signal.aborted ? (signal.reason === TIME_CAP ? "stop_loss_minutes" : "cancelled") : now() >= deadline ? "stop_loss_minutes" : undefined);
    // Plan §3.4: the loop's own id for each call. The eight digits are new for each segment, so no counter is saved.
    const idStem = `lean-${crypto.randomUUID().slice(0, 8)}`;
    let calls = 0;
    for (;;) {
      // Plan §3.2, step 2: the signal, the deadline, the turn cap, the spend cap, in that order, before each model call.
      const before = halted();
      if (before !== undefined) return stopped(before);
      if (count.turns >= segment.caps.turns) return stopped("max_turns");
      if (count.usd >= segment.caps.usd) return stopped("stop_loss_usd");
      const reply = await deps.client.chat({ messages, tools, deadline, signal });
      // AC-LL4.10, AC-LL4.11: a reply that came is a turn, and its tokens were spent, whatever ends the segment next. A
      // reply the client didn't hand on, cut at its output limit or refused, came too.
      const came = reply.ok ? reply : reply.reply;
      if (came !== undefined) count.turns += 1;
      if (came?.usage !== undefined) count.usd += (came.usage.input * deps.prices.usd_per_mtok_in + came.usage.output * deps.prices.usd_per_mtok_out) / 1_000_000;
      // The stop or the deadline came while the call was out: that ends the segment, whatever the client returned.
      const after = halted();
      if (after !== undefined) return stopped(after);
      // A fault from the client ends the segment with its class and reason. The client did the retrying (AC-LL2.10).
      // Such a reply with no usable counts keeps its class and reason, and the usage says the spend is not all there.
      if (!reply.ok) return { ...fault(reply.class, reply.reason), usage: { ...usageOf(count), ...(came !== undefined && came.usage === undefined ? { usdMissing: true as const } : {}) } };
      // AC-LL4.6: the spend can't be counted, so the loop doesn't go on uncapped. None of this reply's calls runs.
      if (reply.usage === undefined) return { usage: { ...usageOf(count), usdMissing: true }, kind: "fault", class: "other", reason: "usage_missing" };
      messages.push({ role: "assistant", content: reply.text, toolCalls: reply.toolCalls });
      const inputs = reply.toolCalls.map((call) => parseArguments(call.argumentsText));
      // AC-LL7.3: what this reply's `act` calls type is known before its row is written, so the row shows `[typed]`.
      noteTyped(reply.toolCalls);
      // AC-LL7.2: one row for a reply that holds text, written before its first call is dispatched, so the driver's
      // tool rows carry this turn (AC-LL7.4). A reply with no text writes none, and no `thinking` row is ever written (AC-LL7.5).
      if (reply.text !== "") segment.trace.modelTurn({ part, turn: count.turns, text: redactTyped(reply.text, typed), ...(reply.finish !== "" ? { stopReason: redactTyped(reply.finish, typed) } : {}) });
      // AC-LL4.8: a reply that calls no tool ends the segment.
      if (reply.toolCalls.length === 0) return stopped("ended_without_finalize");
      // AC-LL5.5: one at a time, in the order given. AC-LL5.8: each call goes to the dispatcher at most once.
      for (const [at, call] of reply.toolCalls.entries()) {
        const input = inputs[at];
        let text = refusal(call.name, input, segment.tools.allowed);
        if (text === undefined) {
          calls += 1;
          const got = await segment.tools.call(call.name, input, `${idStem}-${calls}`, signal);
          // A stop or the deadline that came while the call ran was first: this result ends nothing, and no later call runs.
          const cut = halted();
          if (cut !== undefined) return stopped(cut);
          // AC-LL5.3: the handler could not run its helper. The reason is fixed words and the tool's name.
          if (got.fault !== undefined) return fault("other", `tool_fault ${call.name}`);
          if (got.paused !== undefined) {
            // AC-LL6.4: the paused call is answered in fixed words that name the loop's id for it, and each later call
            // of the reply as not run.
            const paused = { id: `${idStem}-${calls}`, name: call.name };
            messages.push({ role: "tool", toolCallId: call.id, content: pausedCallText(call.name, paused.id) });
            for (const later of reply.toolCalls.slice(at + 1)) messages.push({ role: "tool", toolCallId: later.id, content: notRunText(later.name) });
            const kept: Saved = { schema: 1, label: LEAN_LABEL, model: segment.modelId, messages, paused_call: recall ?? paused };
            const saved = JSON.stringify(kept);
            // AC-LL6.3: a pause that can't be saved can't be resumed, so it is a fault and never a pause.
            try {
              deps.store.save(saved);
            } catch {
              return fault("other", "state_write");
            }
            // AC-LL6.9: the token names the call and the saved text's hash, and holds none of the conversation.
            const open: ResumeToken["open"] = { kind: got.paused, id: "", callId: paused.id, callName: call.name };
            return { usage: usageOf(count), kind: "paused", pause: got.paused, token: { adapter: LEAN_LABEL, open, opaque: opaqueOf(saved) } };
          }
          // AC-LL4.9: no further model call, and the reply's later calls don't run.
          if (call.name === "finalize" && got.ok) return { usage: usageOf(count), kind: "finalized" };
          // AC-LL5.6: a helper's result in the shared wording; a call the dispatcher refused, in the dispatcher's own.
          text = got.helper !== undefined ? toolResultText(call.name, got.helper).text : got.text;
        }
        // The endpoint's id pairs the result with its call inside the conversation, and goes nowhere else (AC-LL5.7).
        messages.push({ role: "tool", toolCallId: call.id, content: text });
      }
    }
  }

  return {
    label: LEAN_LABEL,
    capabilities: () => ({ pause: true, read: true, thinking: false, spend: "estimated" }),
    run: async (segment) => {
      const own = new AbortController();
      running.set(segment.runId, own);
      const count: Count = { turns: 0, usd: 0, started: now() };
      // AC-LL4.4: at the time cap the stop aborts a request in flight, and a tool call's helper through the dispatcher.
      const clearTimer = (deps.timer ?? realTimer)(() => own.abort(TIME_CAP), segment.caps.ms);
      try {
        return await play(segment, AbortSignal.any([segment.signal, own.signal]), count);
      } catch (err) {
        // AC-LL4.7: never thrown. The reason is fixed words and the error's class: an error's own text could hold anything.
        return { usage: usageOf(count), kind: "fault", class: "other", reason: `loop_error ${err instanceof Error ? err.constructor.name : "Error"}` };
      } finally {
        clearTimer();
        if (running.get(segment.runId) === own) running.delete(segment.runId);
      }
    },
    // AC-LL4.5: safe to call twice, and when nothing runs.
    cancel: async (runId) => running.get(runId)?.abort(),
  };
}
