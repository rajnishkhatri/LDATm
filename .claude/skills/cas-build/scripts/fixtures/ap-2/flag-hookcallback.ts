// AP-2: a standalone HookCallback (not wired to a matcher in this file) may be
// a PreToolUse guard, so continue: false in it is flagged, quoted key or not.
import type { HookCallback } from "@anthropic-ai/claude-agent-sdk";
export const guard: HookCallback = async (input) => {
  if ((input as any).tool_name === "Bash") return { "continue": false, stopReason: "no bash" }; // expect: AP-2
  return { continue: false }; // expect: AP-2
};
