import type { HookCallback, Options } from "@anthropic-ai/claude-agent-sdk";

import { apiErrorLine, classifyApiError } from "../../api-error.js";
import { APP_LABEL } from "../../meta.js";
import { AUTHOR_SERVER, READ_TURN_CAP, authorOptions, readOptions } from "./options.js";
import type { AuthorLoop, FaultClass, ResumeToken, SegmentInput, SegmentOutcome, StopReason } from "../../ports/author-loop.js";
import { askDeferGate, buildAuthorTools, createAuthorServer, type ToolHost } from "./tools-sdk.js";
import { ASK_TOOL, type ToolResult as HelperResult } from "../../tools.js";
import type { Part } from "../../wire/events.js";
import { transcriptSpend as readTranscriptSpend } from "./transcript-spend.js";
import { TOOL_USE_ID, readOpaque, readPrompt, recallPrompt, writeOpaque } from "./resume.js";
import { liveQuery, type DeferredToolUse, type LoopEvent, type QueryFn, type TimerFn } from "./stream.js";

/**
 * The Claude adapter (ADR 0028, rules 1, 7, 8 and 10; spec ldatm-author-claude-adapter, AC-CA3; plan §2.1): an
 * `AuthorLoop` over the SDK's `query()`. It runs one segment and returns an outcome by DR-CA1. It never throws out of
 * `run`, writes no file, and keeps every vendor word inside this folder: the session id is the token's opaque part,
 * and what crosses the port is a fault class.
 *
 * Its tools go through the dispatcher it is handed. The SDK's own tool rules stay beside it (AC-CA6.2): the options
 * are today's `authorOptions` and `readOptions`, with the segment's caps, and the ask gate is today's `askDeferGate`,
 * which reads the ask's state through the dispatcher (plan §3.2).
 */

/** setTimeout fires at once above this many milliseconds, so the limit is clamped to it. */
const MAX_TIMER_MS = 2 ** 31 - 1;

export interface ClaudeLoopDeps {
  /** The SDK loop. A test hands a faked one; the live run uses `liveQuery`. */
  query?: QueryFn;
  timer?: TimerFn;
  now?: () => number;
  /** The session's total cost from its transcript, for a segment that ended with no result event. */
  transcriptSpend?: (sessionId: string, floor: number) => Promise<number | null>;
}

type Result = Extract<LoopEvent, { type: "result" }>;

/** DR-CA1 without the usage: what one SDK result makes of the segment. */
type Verdict =
  | { kind: "paused"; pause: "ask"; call: DeferredToolUse }
  | { kind: "paused"; pause: "unavailable" }
  | { kind: "stopped"; reason: StopReason }
  | { kind: "fault"; class: FaultClass; reason: string };

/** Why the adapter aborted its query, when it did. The first cause wins. */
interface Stopping {
  controller: AbortController;
  cause?: "time" | "cancel" | "pause";
  /** A tool call whose result paused the run (`ToolResult.paused`): the loop ends its segment paused with that kind. */
  paused?: { kind: "ask" | "review"; callId: string; callName: string };
}

const realTimer: TimerFn = (fire, ms) => {
  const handle = setTimeout(fire, ms);
  return () => clearTimeout(handle);
};

/** DR-CA1, row by row, as `runner.ts`'s `classifyResult` decides each today. */
function classify(event: Result): Verdict {
  // The deferred tool is missing in the resumed session: the run stays paused, never success (policy row).
  if (event.stop_reason === "tool_deferred_unavailable" || event.terminal_reason === "tool_deferred_unavailable") return { kind: "paused", pause: "unavailable" };
  // DR-AP1: a usage limit or an account fault ends the run, whatever the subtype, and is never retried (ADR 0028, rule 8).
  const fault = classifyApiError(event.api_error, event.api_error_text);
  if (fault !== "other") return { kind: "fault", class: fault, reason: apiErrorLine(event) ?? fault };
  switch (event.subtype) {
    case "success":
      if (event.is_error) return { kind: "fault", class: "other", reason: event.api_error === undefined ? "SDKResult" : `SDKResult (${apiErrorLine(event)})` };
      if (event.stop_reason === "tool_deferred" || event.terminal_reason === "tool_deferred") {
        return event.deferred_tool_use ? { kind: "paused", pause: "ask", call: event.deferred_tool_use } : { kind: "fault", class: "other", reason: "tool_deferred" };
      }
      if (event.stop_reason === "refusal") return { kind: "fault", class: "refusal", reason: "refusal" };
      return { kind: "stopped", reason: "ended_without_finalize" };
    case "error_max_turns":
      return { kind: "stopped", reason: "max_turns" };
    case "error_max_budget_usd":
      return { kind: "stopped", reason: "stop_loss_usd" };
    case "error_during_execution":
      return { kind: "fault", class: "other", reason: "error_during_execution" };
    case "error_max_structured_output_retries":
      return { kind: "stopped", reason: "ended_without_finalize" };
    default: {
      const unhandled: never = event.subtype;
      return { kind: "fault", class: "other", reason: String(unhandled) };
    }
  }
}

/** The same JSON for the same input, whatever the order of its keys: the SDK hands a handler its parsed input. */
function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (typeof value === "object" && value !== null) {
    const entries = Object.entries(value as Record<string, unknown>).filter(([, item]) => item !== undefined).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
    return `{${entries.map(([key, item]) => `${JSON.stringify(key)}:${canonical(item)}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

/** A letter or a digit: what a whole typed value may not touch on a side where it starts or ends with one. */
const WORDLIKE = /[\p{L}\p{N}]/u;

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * AC-CA5.1: each typed value in `text` becomes `[typed]` (review finding 5). One pass over the text, the longest value
 * first, so a value is never matched inside a marker already placed. A value matches only as a whole: on a side where
 * it starts or ends with a letter or digit, no letter or digit may touch it there, so a typed `e` is not found inside
 * "the".
 */
function redactTyped(text: string, typed: ReadonlySet<string>): string {
  const values = [...typed].filter((value) => value !== "").sort((a, b) => b.length - a.length);
  if (values.length === 0) return text;
  const whole = values.map((value) => {
    const before = WORDLIKE.test(value.slice(0, 1)) ? "(?<![\\p{L}\\p{N}])" : "";
    const after = WORDLIKE.test(value.slice(-1)) ? "(?![\\p{L}\\p{N}])" : "";
    return `${before}${escapeRegExp(value)}${after}`;
  });
  return text.replace(new RegExp(whole.join("|"), "gu"), "[typed]");
}

function errorClass(err: unknown): string {
  return err instanceof Error ? err.constructor.name : "Error";
}

export function claudeLoop(deps: ClaudeLoopDeps = {}): AuthorLoop {
  const query = deps.query ?? liveQuery;
  const timer = deps.timer ?? realTimer;
  const now = deps.now ?? Date.now;
  const transcriptSpend = deps.transcriptSpend ?? readTranscriptSpend;
  const running = new Map<string, Stopping>();
  /** Every text this adapter's segments typed through `act`, written as `[typed]` in any later model row (AC-CA5.1). */
  const typed = new Set<string>();
  const redact = (text: string): string => redactTyped(text, typed);
  /**
   * A read segment's session, by the session it resumed: a later resume of that session in this process resumes the
   * read's own, as the runner's device segment did (AC-FA5.3). Kept here, since only the adapter reads the token's opaque part.
   */
  const continued = new Map<string, string>();
  /** The adapter's own ids for calls the SDK doesn't name to a handler: unique across this adapter's segments. */
  let made = 0;

  /** `started` is the segment's one start time, read once as the runner read it (the time cap counts from it). */
  async function play(segment: SegmentInput, stopping: Stopping, started: number): Promise<SegmentOutcome> {
    const start = segment.start;
    const stop = stopping.controller;
    let turns = 0;
    const usage = (usd = 0, missing = false): SegmentOutcome["usage"] => ({ turns, usd, ms: Math.max(0, now() - started), ...(missing ? { usdMissing: true as const } : {}) });
    const fault = (cls: FaultClass, reason: string): SegmentOutcome => ({ usage: usage(), kind: "fault", class: cls, reason });
    const stopped = (reason: StopReason): SegmentOutcome => ({ usage: usage(), kind: "stopped", reason });

    // --- A resume or a read: the token must be this loop's, with a session and a paused call it can read (AC-CA3.4). ---
    let resumed: string | undefined;
    let pausedCall: string | undefined;
    if (start.kind !== "first") {
      if (start.token.adapter !== APP_LABEL) return fault("other", `the token was written by ${start.token.adapter}, not ${APP_LABEL}`);
      const session = readOpaque(start.token.opaque);
      if (session === null) return fault("other", "the token's opaque part is not a session this loop can resume");
      const callId = start.token.open.callId;
      if (callId === undefined || !TOOL_USE_ID.test(callId)) return fault("other", "the token names no paused call this loop can recall");
      resumed = continued.get(session) ?? session;
      pausedCall = callId;
    }
    // What is left of each cap (ADR 0028, rule 9). A read segment keeps today's own turn cap under the run's (AC-CA3.9).
    const turnCap = start.kind === "read" ? Math.min(READ_TURN_CAP, segment.caps.turns) : segment.caps.turns;
    if (!(segment.caps.usd > 0)) return stopped("stop_loss_usd");
    if (!(turnCap > 0)) return stopped("max_turns");
    if (!(segment.caps.ms > 0)) return stopped("stop_loss_minutes");
    if (stop.signal.aborted) return stopped("cancelled");

    const part: Part = start.kind === "read" ? "read" : "author";
    // AC-CA5.1, AC-CA5.2: a turn's rows are held until its first tool call, its next step, its result or the stream's
    // end, since the SDK streams a turn's text before the act call that types it, and then each is written with typed
    // text as `[typed]`: one row per text or thinking block, with the part, the turn and the message's stop reason.
    const held: Array<{ kind: "text" | "thinking"; text: string; turn: number; stopReason: string | null }> = [];
    const flush = (): void => {
      for (const row of held.splice(0)) {
        const text = redact(row.text);
        if (row.kind === "thinking") segment.trace.thinking({ part, turn: row.turn, text });
        else segment.trace.modelTurn({ part, turn: row.turn, text, ...(row.stopReason !== null ? { stopReason: row.stopReason } : {}) });
      }
    };

    // --- Tools through the dispatcher. An ask the gate read runs under the gate's id, so its reading is taken once. ---
    const asks = new Map<string, string>();
    let finalized = false;
    const idFor = (name: string, args: Record<string, unknown>): string => {
      if (name === ASK_TOOL) {
        const key = canonical(args);
        const gated = asks.get(key);
        if (gated !== undefined) {
          asks.delete(key);
          return gated;
        }
      }
      made += 1;
      return `${APP_LABEL}-call-${made}`;
    };
    const host: ToolHost = {
      call: async (name, args): Promise<HelperResult> => {
        const callId = idFor(name, args);
        if (name === "act" && typeof args.text === "string" && args.text !== "") typed.add(args.text);
        // The turn's words go to the sink before its first call reaches the dispatcher, so the driver's tool rows carry
        // this turn (review finding 3, part a). The call's typed text is known by now, so it is already `[typed]`.
        flush();
        const got = await segment.tools.call(name, args, callId, stop.signal);
        if (name === "finalize" && got.ok) finalized = true;
        if (got.paused !== undefined && stopping.paused === undefined) {
          stopping.paused = { kind: got.paused, callId, callName: `mcp__${AUTHOR_SERVER}__${name}` };
          stopping.cause ??= "pause";
          stop.abort();
        }
        if (got.helper !== undefined) return got.helper;
        // A dispatcher that gives no helper's result: the model reads its own text.
        if (got.ok) return { exit_code: 0, stdout: "", text: got.text };
        if (!segment.tools.allowed.includes(name)) return { exit_code: 2, stdout: "", error: got.text };
        // The handler could not run its helper: the model is told so in today's words, with the handler's own message.
        throw new Error(got.fault ?? got.text);
      },
      stopped: () => stop.signal.aborted,
      // A call after the segment ended is not run here; it goes through the dispatcher, which lists it (plan §3.2). It
      // carries the loop's stop, already aborted, so the driver answers it without running a helper, whatever ended
      // the segment: the time cap and a cancel included (review finding 1).
      onRefused: async (name, args = {}) => {
        await segment.tools.call(name, args, idFor(name, args), stop.signal);
      },
    };
    const askGate: HookCallback = (input, toolUseID, options) => {
      const callId = toolUseID ?? (input.hook_event_name === "PreToolUse" ? input.tool_use_id : "");
      return askDeferGate(async (askInput) => {
        asks.set(canonical(askInput), callId);
        return segment.tools.askState(askInput, callId);
      })(input, toolUseID, options);
    };
    const tools = buildAuthorTools(host);
    const shared = {
      model: segment.modelId,
      cwd: segment.runDir,
      // The options work the caps out from the run's stop-loss. Behind the port the driver has already done that, so they
      // are handed one above the segment's spend cap, and both caps are then set to the segment's own (AC-CA3.7).
      stopLossUsd: segment.caps.usd + 1,
      systemPrompt: segment.systemPrompt,
      abortController: stop,
      mcpServers: { [AUTHOR_SERVER]: createAuthorServer(host, tools) },
      askGate,
    };
    const resume = resumed !== undefined ? { sessionId: resumed, spentUsd: 0, turns: 0 } : undefined;
    const built = start.kind === "read" && resume !== undefined ? readOptions({ ...shared, resume }) : authorOptions({ ...shared, ...(resume !== undefined ? { resume } : {}) });
    const options = { ...built, maxTurns: turnCap, maxBudgetUsd: segment.caps.usd } satisfies Options;
    const prompt = start.kind === "first" ? start.message : start.kind === "resume" ? recallPrompt(pausedCall ?? "") : readPrompt(pausedCall ?? "");

    // --- The query. The first ending wins: an abort before the result, or the result's own (DR-CA1). ---
    const cancelTimer = timer(() => {
      stopping.cause ??= "time";
      stop.abort();
    }, Math.min(segment.caps.ms, MAX_TIMER_MS));
    let seenSession = "";
    let last: Result | undefined;
    let verdict: Verdict | undefined;
    let thrown: { err: unknown } | undefined;
    try {
      for await (const event of query({ prompt, options, tools })) {
        if (event.session_id !== "") seenSession = event.session_id;
        if (event.type === "session") continue;
        if (event.type === "step") {
          flush();
          turns += 1;
          continue;
        }
        if (event.type === "words") {
          for (const value of event.typed) typed.add(value);
          for (const block of event.blocks) held.push({ ...block, turn: turns, stopReason: event.stop_reason });
          continue;
        }
        flush();
        last = event;
        if (verdict === undefined && !stop.signal.aborted) verdict = classify(event);
      }
      flush();
    } catch (err) {
      // After an abort the SDK rejects the iteration; the cause that aborted it stands. Any other throw is a fault, and
      // the query is aborted so nothing of it runs on.
      if (!stop.signal.aborted) {
        thrown = { err };
        stop.abort();
      }
      // The rows of the turn the throw cut short are still the model's words.
      try {
        flush();
      } catch (sinkErr) {
        thrown ??= { err: sinkErr };
      }
    } finally {
      cancelTimer();
    }

    const session = seenSession !== "" ? seenSession : resumed;
    if (start.kind === "read" && resumed !== undefined && session !== undefined && session !== resumed) {
      const from = readOpaque(start.token.opaque);
      if (from !== null) continued.set(from, session);
    }
    const logRef = session !== undefined ? { logRef: session } : {};
    // AC-AA9.1: with no result, the turns are the steps counted; a read segment counts one (AC-FA5.6), as today.
    if (last !== undefined) turns = last.num_turns;
    else if (start.kind === "read") turns = 1;
    let usd = last?.total_cost_usd ?? 0;
    let missing = false;
    if (last === undefined && start.kind !== "read" && seenSession !== "") {
      // An ending that aborted the query has no result: its cost is the transcript's total, or it is missing (AC-CA3.3).
      const total = await transcriptSpend(seenSession, 0);
      if (total === null) missing = true;
      else usd = Math.max(total, usd);
    } else if (last === undefined && start.kind === "read") {
      // AC-FA5.6: a read segment with no result reports no cost, and its cost is unknown, as today.
      missing = true;
    }
    const used = usage(usd, missing);
    const token = (open: ResumeToken["open"]): ResumeToken => ({ adapter: APP_LABEL, open, opaque: writeOpaque(session ?? "") });

    if (stopping.paused !== undefined) {
      const { kind, callId, callName } = stopping.paused;
      return { usage: used, ...logRef, kind: "paused", pause: kind, token: token({ kind, id: "", callId, callName }) };
    }
    if (verdict === undefined) {
      if (stopping.cause === "time") return { usage: used, ...logRef, kind: "stopped", reason: "stop_loss_minutes" };
      if (stopping.cause === "cancel") return { usage: used, ...logRef, kind: "stopped", reason: "cancelled" };
      if (thrown !== undefined) return { usage: used, ...logRef, kind: "fault", class: "other", reason: errorClass(thrown.err) };
      // The stream ended with no result and nothing aborted it: today's `ended_without_finalize`, unless a finalize ran.
      if (finalized) return { usage: used, ...logRef, kind: "finalized" };
      return { usage: used, ...logRef, kind: "stopped", reason: "ended_without_finalize", unsuccessful: true };
    }
    switch (verdict.kind) {
      case "paused":
        if (verdict.pause === "unavailable") {
          return { usage: used, ...logRef, kind: "paused", pause: "unavailable", token: token(start.kind === "first" ? { kind: "ask", id: "" } : start.token.open) };
        }
        {
          const stepIndex = verdict.call.input.step_index;
          // The seventh draft change ("Add open.input"): the call's input, for a call the gate never read through the
          // dispatcher, so the driver has the proposal it writes. A call the gate read is already the dispatcher's.
          const gateRead = [...asks.values()].includes(verdict.call.id);
          const open: ResumeToken["open"] = {
            kind: "ask",
            id: "",
            ...(Number.isInteger(stepIndex) ? { stepIndex: stepIndex as number } : {}),
            callId: verdict.call.id,
            callName: verdict.call.name,
            ...(gateRead ? {} : { input: verdict.call.input as Record<string, unknown> }),
          };
          return { usage: used, ...logRef, kind: "paused", pause: "ask", token: token(open) };
        }
      case "stopped":
        // DR-CA1, "success, any other": a finalize that exited 0 through the dispatcher makes the segment finalized.
        if (verdict.reason === "ended_without_finalize" && finalized && last?.subtype === "success") return { usage: used, ...logRef, kind: "finalized" };
        return { usage: used, ...logRef, kind: "stopped", reason: verdict.reason, ...(verdict.reason === "ended_without_finalize" && last?.subtype !== "success" ? { unsuccessful: true as const } : {}) };
      case "fault":
        return { usage: used, ...logRef, kind: "fault", class: verdict.class, reason: verdict.reason };
      default: {
        const unhandled: never = verdict;
        return { usage: used, ...logRef, kind: "fault", class: "other", reason: `unhandled verdict ${String(unhandled)}` };
      }
    }
  }

  return {
    label: APP_LABEL,
    capabilities: () => ({ pause: true, read: true, thinking: true, spend: "reported" }),
    run: async (segment) => {
      const stopping: Stopping = { controller: new AbortController() };
      running.set(segment.runId, stopping);
      const onAbort = (): void => {
        stopping.cause ??= "cancel";
        stopping.controller.abort();
      };
      segment.signal.addEventListener("abort", onAbort, { once: true });
      if (segment.signal.aborted) onAbort();
      const started = now();
      try {
        return await play(segment, stopping, started);
      } catch (err) {
        // AC-AP7.4: never thrown. A prompt file that can't be read, or options that can't be built, is a fault.
        return { usage: { turns: 0, usd: 0, ms: Math.max(0, now() - started) }, kind: "fault", class: "other", reason: errorClass(err) };
      } finally {
        segment.signal.removeEventListener("abort", onAbort);
        if (running.get(segment.runId) === stopping) running.delete(segment.runId);
      }
    },
    cancel: async (runId) => {
      const stopping = running.get(runId);
      if (stopping === undefined) return;
      stopping.cause ??= "cancel";
      stopping.controller.abort();
    },
  };
}
