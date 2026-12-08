import type { HookCallback, HookCallbackMatcher, HookJSONOutput } from "@anthropic-ai/claude-agent-sdk";
const deny = (reason: string): HookJSONOutput => ({
  hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: reason },
});
const guard: HookCallback = async (input) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  return deny("no");
};
const logger: HookCallback = async () => ({});
const guardMatcher: HookCallbackMatcher = { matcher: "Bash", hooks: [guard], onFailure: "block" };
export const options = {
  hooks: { PreToolUse: [guardMatcher, { matcher: "Read", hooks: [logger] }] },
};
