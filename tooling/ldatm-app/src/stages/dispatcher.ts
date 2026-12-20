import type { AskReading, ToolDispatcher, ToolResult } from "../ports/tool-dispatcher.js";
import type { Part, RowBody } from "../wire/events.js";
import type { ToolResult as HandlerResult } from "../tools.js";

/**
 * The dispatcher a loop behind the port calls (ADR 0028, rule 11; spec ldatm-author-port, AC-AP7.1), and the traced
 * wrapper that writes the three tool rows (ADR 0027; AC-AP5.8). The handler is today's `callTool`, which the driver
 * hands in; it already refuses an unknown name. The allowed set is a second check, by name, before any handler runs.
 */

/** A handler's result, and whether the call paused the run (a deferred ask, or a finalize that awaits review). */
export type Handled = HandlerResult & { paused?: "ask" | "review" };

/** `asked` is the reading `askState` took for this call id, when a loop's gate asked first (plan ldatm-author-claude-adapter §3.2). */
export type Handler = (name: string, input: unknown, callId: string, asked?: AskReading, signal?: AbortSignal) => Promise<Handled>;

/** Reads the ask store for one ask input: the driver hands `readAskState` bound to the run's tool context. */
export type AskReader = (input: Record<string, unknown>, callId: string) => Promise<AskReading>;

/** What the driver watches: exactly one call per tool call, as the runner's tool host has it. */
export interface DispatchWatch {
  onResult?: (name: string, result: Handled) => void;
  onRefused?: (name: string) => void;
  onFault?: (name: string, err: unknown) => void;
}

export function toolDispatcher(allowed: readonly string[], handler: Handler, watch: DispatchWatch = {}, readAsk?: AskReader): ToolDispatcher {
  // One reading per call id, taken when the gate asks and handed to that call's handler, so the helper is asked as
  // often as today. Only a reading that was taken is kept: a gate whose reading throws blocks the call.
  const readings = new Map<string, AskReading>();
  return {
    allowed,
    askState: async (input, callId) => {
      const kept = readings.get(callId);
      if (kept !== undefined) return kept;
      if (readAsk === undefined) throw new Error("this dispatcher has no ask reader: the composition root built it without one");
      const reading = await readAsk(input, callId);
      readings.set(callId, reading);
      return reading;
    },
    call: async (name, input, callId, signal) => {
      const asked = readings.get(callId);
      readings.delete(callId);
      if (!allowed.includes(name)) {
        watch.onRefused?.(name);
        return { ok: false, text: `${name} refused: not one of the tools this segment may call (${allowed.join(", ")}). Call one of those, or end the turn.` };
      }
      let result: Handled;
      try {
        result = await handler(name, input, callId, asked, signal);
      } catch (err) {
        // A handler that throws couldn't run its helper: the driver ends the run as the runner does (plan §4).
        watch.onFault?.(name, err);
        return { ok: false, text: `${name} could not run its helper (${err instanceof Error ? err.constructor.name : "Error"}).`, fault: err instanceof Error ? err.message : String(err) };
      }
      watch.onResult?.(name, result);
      const { paused, ...helper } = result;
      return { ok: result.exit_code === 0, text: resultText(result), ...(paused !== undefined ? { paused } : {}), helper };
    },
  };
}

/** The text a model would read: the handler's own text where it set one, else its exit code, output and error. */
function resultText(result: HandlerResult): string {
  if (result.text !== undefined) return result.text;
  return JSON.stringify({ exit_code: result.exit_code, stdout: result.stdout, ...(result.error !== undefined ? { error: result.error } : {}) });
}

/** Where the traced wrapper writes, and the part and turn its rows carry. */
export interface ToolTrace {
  write: (row: RowBody) => void;
  part: Part;
  turn: () => number;
}

/**
 * DR-AP5: `act`'s `text` becomes `[typed]` and its `text_env` becomes `[key]`. Every other field of a tool's input is
 * kept as the model wrote it. Pure: the input is not changed.
 */
export function redactInput(name: string, input: unknown): unknown {
  if (name !== "act" || typeof input !== "object" || input === null || Array.isArray(input)) return input;
  const out: Record<string, unknown> = { ...(input as Record<string, unknown>) };
  if ("text" in out) out.text = "[typed]";
  if ("text_env" in out) out.text_env = "[key]";
  return out;
}

/**
 * The traced dispatcher (a Decorator, ADR 0028's note). A refused call writes `tool_refused` with the refusal the app
 * wrote and the input's field names, never their values. A call that runs writes `tool_call` with the redacted input,
 * then `tool_result` with whether it worked and its size, never its text (AC-AP5.8).
 */
export function tracedDispatcher(inner: ToolDispatcher, trace: ToolTrace, redact: (name: string, input: unknown) => unknown = redactInput): ToolDispatcher {
  return {
    allowed: inner.allowed,
    askState: (input, callId) => inner.askState(input, callId),
    call: async (name, input, callId, signal) => {
      const where = { part: trace.part, turn: trace.turn(), call_id: callId, name };
      if (!inner.allowed.includes(name)) {
        const refused: ToolResult = await inner.call(name, input, callId, signal);
        const fields = typeof input === "object" && input !== null && !Array.isArray(input) ? Object.keys(input) : [];
        trace.write({ type: "tool_refused", ...where, reason: refused.text, fields });
        return refused;
      }
      trace.write({ type: "tool_call", ...where, input: redact(name, input) });
      const result = await inner.call(name, input, callId, signal);
      trace.write({ type: "tool_result", ...where, ok: result.ok, bytes: Buffer.byteLength(result.text, "utf8") });
      return result;
    },
  };
}
