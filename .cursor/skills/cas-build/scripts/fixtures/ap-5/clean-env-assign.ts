// AP-5 clean: the opt-out set on process.env before the query starts.
import type { Options } from "@anthropic-ai/claude-agent-sdk";

process.env.CLAUDE_CODE_ENABLE_TASKS = "0";

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Plan, then work.",
  maxTurns: 4,
  maxBudgetUsd: 0.2,
  permissionMode: "dontAsk",
  allowedTools: ["Read", "TodoWrite"],
};
