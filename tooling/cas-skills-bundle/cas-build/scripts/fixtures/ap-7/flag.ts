// AP-7: settingSources omitted (satisfies Options form).
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options = { // expect: AP-7
  model: "sonnet",
  cwd: process.cwd(),
  systemPrompt: "Summarize.",
  maxTurns: 4,
  maxBudgetUsd: 0.2,
  permissionMode: "dontAsk",
  allowedTools: ["Read"],
} satisfies Options;
