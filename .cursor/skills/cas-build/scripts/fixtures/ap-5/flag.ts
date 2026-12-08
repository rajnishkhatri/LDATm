// AP-5: TodoWrite without the opt-out env var.
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Plan, then work.",
  maxTurns: 10,
  maxBudgetUsd: 0.5,
  permissionMode: "dontAsk",
  allowedTools: ["Read", "TodoWrite"], // expect: AP-5
};
