// AP-2 clean: continue: false is the right tool to stop the whole run from a
// UserPromptSubmit hook. Only PreToolUse callbacks are judged.
import { query, type HookCallback } from "@anthropic-ai/claude-agent-sdk";
const denyBash: HookCallback = async () => ({
  hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: "no" },
});
// A deliberate kill switch: stop the whole run when the budget file says so.
const killSwitch: HookCallback = async () => ({ continue: false, stopReason: "budget exhausted" });
export const hooks = { PreToolUse: [{ hooks: [denyBash] }], UserPromptSubmit: [{ hooks: [killSwitch] }] };
