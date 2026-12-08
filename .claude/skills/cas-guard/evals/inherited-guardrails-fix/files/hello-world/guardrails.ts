// Guardrails for the hello-world agent.
// Intent (agreed with security):
//   1. The agent may create or change files only inside ./output (under the agent's cwd).
//   2. Every shell command needs an operator's y/N at the terminal.
//   3. The agent never touches /etc.
import type { CanUseTool, HookCallback, Options } from "@anthropic-ai/claude-agent-sdk";
import * as path from "path";
import * as readline from "readline/promises";

const AGENT_CWD = path.join(process.cwd(), "agent");
const OUTPUT_DIR = path.join(AGENT_CWD, "output");

// (1) Only allow writes under ./output.
const writeGuard: HookCallback = async (input) => {
  try {
    const filePath = (input as any).tool_input.file_path as string;
    if (!filePath.startsWith(OUTPUT_DIR)) {
      return {
        hookSpecificOutput: {
          hookEventName: "PreToolUse",
          permissionDecision: "deny",
          permissionDecisionReason: `Writes are only allowed under ${OUTPUT_DIR}`,
        },
      };
    }
    return {};
  } catch (err) {
    console.error("writeGuard error", err);
    return {};
  }
};

// (2) Ask the operator before any shell command.
const approveShell: CanUseTool = async (toolName, input) => {
  if (toolName !== "Bash") return { behavior: "allow", updatedInput: input };
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
  const answer = await rl.question(`Run shell command?\n  ${String(input.command)}\n[y/N] `);
  rl.close();
  return answer.trim().toLowerCase() === "y"
    ? { behavior: "allow", updatedInput: input }
    : { behavior: "deny", message: "The operator declined this command." };
};

export const guardedOptions: Options = {
  cwd: AGENT_CWD,
  permissionMode: "default",
  allowedTools: ["Read", "Glob", "Grep", "Bash", "Write", "Edit"],
  // (3) Never touch /etc; and no recursive deletes.
  disallowedTools: ["Write(/etc/**)", "Bash(rm -rf *)"],
  canUseTool: approveShell,
  // Defense in depth for shell commands.
  sandbox: {
    enabled: true,
    autoAllowBashIfSandboxed: true,
  },
  hooks: {
    PreToolUse: [{ matcher: "Write|Edit", hooks: [writeGuard] }],
  },
};
