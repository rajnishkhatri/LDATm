// AP-7 clean: settingSources set explicitly (satisfies Options form).
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Summarize.",
  maxTurns: 4,
  maxBudgetUsd: 0.2,
  permissionMode: "dontAsk",
  allowedTools: ["Read"],
} satisfies Options;
