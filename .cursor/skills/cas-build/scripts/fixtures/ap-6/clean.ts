// AP-6 clean: both caps set.
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Summarize.",
  maxTurns: 4,
  maxBudgetUsd: 0.2,
  permissionMode: "dontAsk",
  allowedTools: ["Read"],
};
