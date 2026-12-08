const guard = async (input: any) => ({ hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: "x" } });
export const options = {
  allowedTools: ["Bash", "Write"],
  hooks: { PreToolUse: [{ matcher: "Write|Edit", hooks: [guard], onFailure: "block" }] },
};
