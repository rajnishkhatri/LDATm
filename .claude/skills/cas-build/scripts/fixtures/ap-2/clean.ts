// AP-2 clean: deny one call with permissionDecision. The phrase `continue: false`
// in this comment, and in the string below, must not be flagged.
import type { HookJSONOutput, Options } from "@anthropic-ai/claude-agent-sdk";

const note = "returning continue: false would stop the agent";

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: `You edit files. ${note}`,
  maxTurns: 10,
  maxBudgetUsd: 0.5,
  permissionMode: "dontAsk",
  allowedTools: ["Read", "Edit"],
  hooks: {
    PreToolUse: [
      {
        matcher: "Edit",
        hooks: [
          async (input: any): Promise<HookJSONOutput> => {
            if (String(input.tool_input?.file_path ?? "").endsWith(".env")) {
              return {
                hookSpecificOutput: {
                  hookEventName: "PreToolUse",
                  permissionDecision: "deny",
                  permissionDecisionReason: "Edits to .env are not allowed. Edit config/app.json instead.",
                },
              };
            }
            return { continue: true };
          },
        ],
      },
    ],
  },
};
