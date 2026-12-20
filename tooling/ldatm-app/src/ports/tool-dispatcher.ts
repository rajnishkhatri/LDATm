/**
 * ADR 0028, rules 2 and 11; spec ldatm-author-port §7. The tools a segment may call, as a loop behind the port sees
 * them. Types only. Out of draft since track A, step 1 (AC-CA4.3): a change to these shapes is an amendment to
 * ADR 0028 (rule 2).
 */

/**
 * What a loop gets back from one tool call. Spec §7 names the type and leaves its shape to the plan; this is the
 * least a loop needs: whether the call worked, the text a model would read, and whether the call paused the run.
 */
export interface ToolResult {
  ok: boolean;
  /** The text a model would read. A refusal's text says what was refused and what to do instead. */
  text: string;
  /**
   * Set when the call paused the run, as a deferred `ask` or a `finalize` that awaits review does on the Claude path.
   * The loop then ends its segment `paused` with this kind.
   */
  paused?: "ask" | "review";
  /**
   * The helper's own result, for a call that ran a handler (plan ldatm-author-claude-adapter §3.2). A loop that
   * builds its own text from it, as the Claude adapter's tool server does, gives the model today's words.
   */
  helper?: HelperResult;
  /**
   * The handler's own error message, when it threw and so could not run its helper. A loop that words a fault itself,
   * as the Claude adapter's tool server does, gives the model today's words. Accepted by the owner, 2026-12-20 ("Accept the three port fields"; CA44).
   */
  fault?: string;
}

/** A structural copy of `tools.ts`'s `ToolResult`: a port imports nothing outside `ports/` and `wire/`. `test/ports.test.ts` checks the two are one type. */
export interface HelperResult {
  exit_code: number;
  stdout: string;
  record?: unknown;
  error?: string;
  text?: string;
  fixtureAct?: { step_index: number; candidate_id: string; rung: string; gesture: string };
  fixturePlan?: { candidate_ids: string[] };
}

/** What the helper says about one ask input: a structural copy of `tools.ts`'s `AskState`, checked as `HelperResult` is. */
export type AskReading =
  | { status: "answered" | "stopped" | "pending" | "unasked" | "to_read"; stdout?: string }
  | { refused: string; field?: string; decision?: number | null; detail?: string; next?: string; sentence?: string };

export interface ToolDispatcher {
  /** The tool names this segment may call. Any other name is refused before a handler runs (AC-AP7.1). */
  readonly allowed: readonly string[];
  /**
   * `signal`, when given, is aborted when the loop stops its segment while the call runs (its time cap, say): the
   * driver then kills the call's helper, and the loop's own ending stands. Accepted by the owner, 2026-12-20 ("Accept the three port fields"; CA44).
   */
  call(name: string, input: unknown, callId: string, signal?: AbortSignal): Promise<ToolResult>;
  /**
   * What the helper says about this ask input, for a loop whose ask gate decides before the call runs (plan §3.2).
   * Read once per call id: a later `call` with that id reuses the reading. A loop with no such gate never calls it.
   */
  askState(input: Record<string, unknown>, callId: string): Promise<AskReading>;
}
