const guard = async (input: any) => ({ hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: "x" } });
export const options = {
  sandbox: { enabled: true, allowUnsandboxedCommands: false },
  hooks: { PreToolUse: [{ matcher: "Write|Edit", hooks: [guard], onFailure: "block" }] },
};
