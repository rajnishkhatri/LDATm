export const options = {
  hooks: {
    PreToolUse: [
      {
        matcher: "WebFetch",
        onFailure: "continue",
        hooks: [async () => ({ hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: 'deny', permissionDecisionReason: "x" } })],
      },
    ],
  },
};
