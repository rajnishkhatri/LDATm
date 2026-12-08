const guard = async (input: any) => ({ hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: "x" } });
export const options = {
  tools: ["Read", "Write", "Edit"],
  hooks: { PreToolUse: [{ matcher: "Write|Edit", hooks: [guard], onFailure: "block" }] },
};
