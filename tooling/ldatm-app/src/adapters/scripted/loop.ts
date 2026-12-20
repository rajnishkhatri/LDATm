import type { AuthorLoop, FaultClass, ResumeToken, SegmentInput, SegmentOutcome, StopReason } from "../../ports/author-loop.js";
import type { Part } from "../../wire/events.js";

/**
 * The scripted adapter (ADR 0028, rule 12; spec ldatm-author-port, AC-AP7.8; plan §3.3). It plays a script written by
 * hand, calls no model, imports no vendor package and writes no file. Its tool calls go through the dispatcher it is
 * handed, and its model rows through the sink. It never throws out of `run`: anything that goes wrong is a fault.
 *
 * Every step is one turn. The token's opaque part is the index of the script's next segment, so a resume in another
 * process, with a new adapter, plays on from there: the first segment of its start's kind at or after that index.
 */

export const SCRIPTED_LABEL = "ldatm-app/scripted";
export const SCRIPTED_MODEL = "scripted";

const FAULTS: readonly FaultClass[] = ["usage_limit", "auth", "refusal", "retries_exhausted", "other"];
const PAUSES = ["ask", "review", "unavailable"] as const;
const STARTS = ["first", "resume", "read"] as const;

export type Step =
  | { say: string }
  | { think: string }
  | { call: string; input?: unknown }
  | { pause: (typeof PAUSES)[number]; input?: Record<string, unknown> }
  | { finalize: true }
  | { fault: FaultClass }
  | { stall: true };

export interface Script {
  schema: 1;
  segments: Array<{ start: (typeof STARTS)[number]; steps: Step[] }>;
}

/** A timer the tests can fire by hand: it calls `fire` after `ms`, and the function it returns cancels it. */
export type Timer = (fire: () => void, ms: number) => () => void;

const realTimer: Timer = (fire, ms) => {
  const handle = setTimeout(fire, Math.min(Math.max(ms, 0), 2 ** 31 - 1));
  return () => clearTimeout(handle);
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** One step, or why it isn't one. Each step has exactly one key of its kind, and `call` and `pause` may add `input`. */
function parseStep(raw: unknown): Step | string {
  if (!isRecord(raw)) return "a step is an object";
  const keys = Object.keys(raw);
  const only = (...allowed: string[]): boolean => keys.every((key) => allowed.includes(key));
  if (typeof raw.say === "string" && only("say")) return { say: raw.say };
  if (typeof raw.think === "string" && only("think")) return { think: raw.think };
  if (typeof raw.call === "string" && raw.call !== "" && only("call", "input")) return { call: raw.call, ...("input" in raw ? { input: raw.input } : {}) };
  if ((PAUSES as readonly unknown[]).includes(raw.pause) && only("pause", "input") && (raw.input === undefined || isRecord(raw.input))) {
    return { pause: raw.pause as (typeof PAUSES)[number], ...(isRecord(raw.input) ? { input: raw.input } : {}) };
  }
  if (raw.finalize === true && only("finalize")) return { finalize: true };
  if ((FAULTS as readonly unknown[]).includes(raw.fault) && only("fault")) return { fault: raw.fault as FaultClass };
  if (raw.stall === true && only("stall")) return { stall: true };
  return `not a step: ${keys.join(", ") || "no key"}`;
}

/** Plan §3.3's script, or the first thing wrong with it. Pure. */
export function parseScript(raw: unknown): Script | { error: string } {
  if (!isRecord(raw) || raw.schema !== 1 || !Array.isArray(raw.segments) || raw.segments.length === 0) {
    return { error: "a script is { schema: 1, segments: [...] } with at least one segment" };
  }
  const segments: Script["segments"] = [];
  for (const [at, segment] of raw.segments.entries()) {
    if (!isRecord(segment) || !(STARTS as readonly unknown[]).includes(segment.start) || !Array.isArray(segment.steps)) {
      return { error: `segment ${at + 1}: it needs a start (first, resume or read) and a list of steps` };
    }
    const steps: Step[] = [];
    for (const [index, item] of segment.steps.entries()) {
      const step = parseStep(item);
      if (typeof step === "string") return { error: `segment ${at + 1}, step ${index + 1}: ${step}` };
      steps.push(step);
    }
    segments.push({ start: segment.start as (typeof STARTS)[number], steps });
  }
  return { schema: 1, segments };
}

export function scriptedLoop(script: Script, options: { timer?: Timer; now?: () => number } = {}): AuthorLoop {
  const now = options.now ?? Date.now;
  const timer = options.timer ?? realTimer;
  const running = new Map<string, AbortController>();

  /** The turns a segment has played and when it started, kept outside `play` so a caught throw still reports them. */
  type Count = { turns: number; started: number };
  const usageOf = (count: Count) => ({ turns: count.turns, usd: 0, ms: Math.max(0, now() - count.started) });

  async function play(segment: SegmentInput, stop: AbortController, why: { timedOut: boolean }, count: Count): Promise<SegmentOutcome> {
    const usage = () => usageOf(count);
    const stopped = (reason: StopReason): SegmentOutcome => ({ usage: usage(), kind: "stopped", reason });
    const fault = (cls: FaultClass, reason: string): SegmentOutcome => ({ usage: usage(), kind: "fault", class: cls, reason });

    const start = segment.start;
    let index = 0;
    if (start.kind !== "first") {
      if (start.token.adapter !== SCRIPTED_LABEL) return fault("other", `the token was written by ${start.token.adapter}, not ${SCRIPTED_LABEL}`);
      // The next segment of this kind at or after the token's index: a read segment that ended with no new token
      // (stopped, as a read start that sent its reading does) is passed over by the resume that follows it.
      const from = Number(start.token.opaque);
      index = Number.isInteger(from) && from >= 0 ? script.segments.findIndex((item, at) => at >= from && item.start === start.kind) : -1;
    }
    const current = script.segments[index];
    if (current === undefined || current.start !== start.kind) return fault("other", `the script has no ${start.kind} segment from ${start.kind === "first" ? 1 : start.token.opaque}`);
    const part: Part = start.kind === "read" ? "read" : "author";
    const pausedAt = (kind: "ask" | "review" | "unavailable", stepIndex?: number): SegmentOutcome => {
      const token: ResumeToken = {
        adapter: SCRIPTED_LABEL,
        open: { kind: kind === "review" ? "review" : "ask", id: "", ...(stepIndex !== undefined ? { stepIndex } : {}) },
        opaque: String(index + 1),
      };
      return { usage: usage(), kind: "paused", pause: kind, token };
    };
    if (!(segment.caps.usd > 0)) return stopped("stop_loss_usd");

    for (const [at, step] of current.steps.entries()) {
      if (stop.signal.aborted) return stopped(why.timedOut ? "stop_loss_minutes" : "cancelled");
      if (count.turns >= segment.caps.turns) return stopped("max_turns");
      count.turns += 1;
      const turns = count.turns;
      const callId = `scripted-${index + 1}-${at + 1}`;
      if ("say" in step) segment.trace.modelTurn({ part, turn: turns, text: step.say });
      else if ("think" in step) segment.trace.thinking({ part, turn: turns, text: step.think });
      else if ("call" in step) {
        const got = await segment.tools.call(step.call, step.input ?? {}, callId);
        if (got.paused !== undefined) return pausedAt(got.paused);
      } else if ("finalize" in step) {
        const got = await segment.tools.call("finalize", {}, callId);
        if (got.paused !== undefined) return pausedAt(got.paused);
        if (got.ok) return { usage: usage(), kind: "finalized" };
      } else if ("pause" in step) {
        if (step.pause === "unavailable") return pausedAt("unavailable");
        const input = step.input ?? {};
        const got = await segment.tools.call(step.pause === "ask" ? "ask" : "finalize", step.pause === "ask" ? input : {}, callId);
        const stepIndex = typeof input.step_index === "number" ? input.step_index : undefined;
        if (got.paused !== undefined) return pausedAt(got.paused, got.paused === "ask" ? stepIndex : undefined);
        if (step.pause === "review" && got.ok) return { usage: usage(), kind: "finalized" };
      } else if ("fault" in step) return fault(step.fault, `scripted fault: ${step.fault}`);
      else {
        // A stall never ends by itself: only a cap or a cancel ends it (AC-AP7.6).
        await new Promise<void>((resolve) => {
          if (stop.signal.aborted) resolve();
          else stop.signal.addEventListener("abort", () => resolve(), { once: true });
        });
      }
    }
    if (stop.signal.aborted) return stopped(why.timedOut ? "stop_loss_minutes" : "cancelled");
    return stopped("ended_without_finalize");
  }

  return {
    label: SCRIPTED_LABEL,
    capabilities: () => ({ pause: true, read: true, thinking: true, spend: "none" }),
    run: async (segment) => {
      const stop = new AbortController();
      const why = { timedOut: false };
      running.set(segment.runId, stop);
      const onAbort = (): void => stop.abort();
      segment.signal.addEventListener("abort", onAbort, { once: true });
      if (segment.signal.aborted) stop.abort();
      const cancelTimer = timer(() => {
        why.timedOut = true;
        stop.abort();
      }, segment.caps.ms);
      const count = { turns: 0, started: now() };
      try {
        return await play(segment, stop, why, count);
      } catch (err) {
        // AC-AP7.4: never thrown. A dispatcher or sink that throws ends the segment as a fault, with the turns that ran (AC-AP7.6).
        return { usage: usageOf(count), kind: "fault", class: "other", reason: `the scripted loop failed: ${err instanceof Error ? err.message : "unknown"}` };
      } finally {
        cancelTimer();
        segment.signal.removeEventListener("abort", onAbort);
        if (running.get(segment.runId) === stop) running.delete(segment.runId);
      }
    },
    cancel: async (runId) => {
      running.get(runId)?.abort();
    },
  };
}
