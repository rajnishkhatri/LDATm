import type { HookCallback } from "@anthropic-ai/claude-agent-sdk";
declare function check(x: unknown): boolean;
const guard: HookCallback = async (input) => {
  try {
    if (!check(input)) {
      return { hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: "no" } };
    }
    return {};
  } catch (e) {
    return {};
  }
};
export const options = { hooks: { PreToolUse: [{ matcher: "Bash", hooks: [guard], onFailure: "block" }] } };
