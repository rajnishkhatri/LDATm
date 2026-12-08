// AP-5: CLAUDE_CODE_ENABLE_TASKS is set, but to "1" (Task tools on), so
// TodoWrite is not provided. Only "0" (or 0) is the documented opt-out.
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Plan, then work.",
  maxTurns: 4,
  maxBudgetUsd: 0.2,
  permissionMode: "dontAsk",
  allowedTools: ["Read", "TodoWrite"], // expect: AP-5
  env: { ...process.env, CLAUDE_CODE_ENABLE_TASKS: "1" },
};
