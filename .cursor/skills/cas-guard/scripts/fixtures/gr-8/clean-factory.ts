// A factory builds the callback (the iteration-3 guardrails shape). Its body denies.
type Ask = (q: string) => Promise<boolean>;
export function makeApprover(ask: Ask) {
  return async (toolName: string, input: Record<string, unknown>) => {
    if (toolName === "Bash" && (await ask(String(input.command)))) return { behavior: "allow" as const, updatedInput: input };
    return { behavior: "deny" as const, message: `${toolName} isn't allowed` };
  };
}
const terminalAsk: Ask = async () => false;
export const options = { permissionMode: "default", canUseTool: makeApprover(terminalAsk) };
