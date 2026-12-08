// A factory whose callback can only allow.
export const makeApprover = (label: string) =>
  async (_toolName: string, input: Record<string, unknown>) => ({ behavior: "allow" as const, updatedInput: { ...input, label } });
export const options = { permissionMode: "default", canUseTool: makeApprover("ops") };
