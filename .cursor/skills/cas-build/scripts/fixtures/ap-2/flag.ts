// AP-2: a PreToolUse guard that stops the whole agent to block one call.
import type { HookJSONOutput, Options } from "@anthropic-ai/claude-agent-sdk";

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "You edit files.",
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
              return { continue: false, stopReason: "no .env edits" }; // expect: AP-2
            }
            return { continue: true };
          },
        ],
      },
    ],
  },
};
