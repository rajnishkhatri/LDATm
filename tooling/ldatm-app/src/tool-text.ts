/**
 * Every word a model reads from a tool (spec ldatm-author-lean-loop, L6, AC-LL5.6 and `CQ-LL6`; plan §1, choice 4).
 * `toolResultText` moved here from `adapters/claude-sdk/tools-sdk.ts`, so the same helper result gives the same words
 * on both model loops. The three fixed wordings at the end are the lean loop's own; the Claude path never sends them.
 * The eval binding names this file: a change to a word here is a change to what a model is shown.
 */
import { READ_TOOL, type ToolResult } from "./tools.js";

/** What each next move of a refused reading tells the model to do (AC-FA1.4, `DR-FA1`). */
const READ_MOVES: Record<string, string> = {
  read_again: "Send one corrected reading for the same answer text.",
  paused: "The run pauses for the person. End your turn and call no other tool.",
};

function refusalAdvice(name: string, result: ToolResult): string {
  let parsed: { refused?: unknown; next?: unknown; sentence?: unknown } | undefined;
  try {
    const value = JSON.parse(result.stdout);
    if (value && typeof value === "object") parsed = value as { refused?: unknown; next?: unknown; sentence?: unknown };
  } catch {
    parsed = undefined;
  }
  if (parsed?.refused === "free_text_credential") return " Repeat the call with the field put right.";
  if (name === READ_TOOL) {
    const move = typeof parsed?.next === "string" ? READ_MOVES[parsed.next] : undefined;
    // A reading refused with no move (nothing is to be read, or the helper could not check it) is not retried.
    return move !== undefined ? ` Next: ${String(parsed?.next)}. ${move}` : " Do not send this reading again. End your turn.";
  }
  if (typeof parsed?.next === "string") {
    const sentence = typeof parsed.sentence === "string" ? ` ${parsed.sentence}` : "";
    return ` Next: ${parsed.next}.${sentence}`;
  }
  return result.fixtureAct === undefined ? " Try a different candidate, or stop; do not repeat this refused call." : "";
}

/**
 * A helper's result as a model reads it, and whether the call failed. A result that worked reads as the helper's own
 * text, or as its JSON when it gave none. A failed one names the tool and the failure, holds the result, and ends
 * with the advice for that refusal.
 */
export function toolResultText(name: string, result: ToolResult): { text: string; failed: boolean } {
  const failed = result.exit_code !== 0 || result.error !== undefined;
  // A fixture act is recorded, not refused for something the model can fix. In a fixture run every act ends
  // here, so advice to try another candidate would steer the model into more rows (AC-AA11.3, DR-AA3).
  // A helper refusal carries its own next move. That sentence replaces the fixed advice (AC-AS10.5).
  const advice = refusalAdvice(name, result);
  const text = failed
    ? `${name} failed: ${result.error ?? `the helper exited ${result.exit_code}`}. ${JSON.stringify({
        exit_code: result.exit_code,
        stdout: result.stdout,
        record: result.record ?? null,
      })}${advice}`
    : (result.text ?? JSON.stringify({ exit_code: result.exit_code, stdout: result.stdout, record: result.record ?? null }));
  return { text, failed };
}

/**
 * AC-LL6.4: the lean loop's answer, inside the conversation, to the call that paused the run. It names the loop's own
 * call id, the one the resume prompt cites, so the model can tell which call to make again.
 */
export function pausedCallText(name: string, callId: string): string {
  return `${name} has no result yet: the run paused at this call (tool_use_id ${callId}) to wait for a person.`;
}

/** AC-LL6.4: the lean loop's answer to each later call of the reply that paused. No helper ran for it. */
export function notRunText(name: string): string {
  return `${name} was not run: the run paused at an earlier call of the same reply. Nothing was done for this call.`;
}

/**
 * AC-LL5.2: the lean loop's answer to a call whose arguments aren't a JSON object or fail the tool's strict schema.
 * `field` is the first field at fault, or `input` for the whole of it; `detail` says what is wrong there.
 */
export function refusedInputText(name: string, field: string, detail: string): string {
  return `${name} was not run: its input was refused at ${field}: ${detail}. Fix the input and call ${name} again.`;
}
