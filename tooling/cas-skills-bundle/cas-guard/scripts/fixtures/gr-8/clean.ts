import { approve } from "./approve";
export const a = { permissionMode: "default", canUseTool: approve };
export const b = {
  canUseTool: async (_t: string, input: Record<string, unknown>) =>
    Math.random() > 2 ? { behavior: "allow" as const, updatedInput: input } : { behavior: "deny" as const, message: "no" },
};
