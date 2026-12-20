/**
 * DRAFT (ADR 0028, rules 2 and 11; spec ldatm-author-port §7). The tools a segment may call, as a loop behind the
 * port sees them. Types only. It may change without a new ADR until the Claude SDK adapter passes the conformance
 * suite in track A.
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
}

export interface ToolDispatcher {
  /** The tool names this segment may call. Any other name is refused before a handler runs (AC-AP7.1). */
  readonly allowed: readonly string[];
  call(name: string, input: unknown, callId: string): Promise<ToolResult>;
}
