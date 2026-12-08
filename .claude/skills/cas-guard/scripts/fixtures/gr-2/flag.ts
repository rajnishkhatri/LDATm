import type { HookCallback, HookJSONOutput } from "@anthropic-ai/claude-agent-sdk";
const deny = (reason: string): HookJSONOutput => ({
  hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: reason },
});
const guard: HookCallback = async (input) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  return deny("no");
};
export const options = {
  hooks: { PreToolUse: [{ matcher: "Bash", hooks: [guard] }] },
};
