export const options = {
  permissionMode: "default",
  canUseTool: async (toolName: string, input: Record<string, unknown>) => ({ behavior: "allow" as const, updatedInput: input }),
};
