// AP-6: no maxBudgetUsd (typed options module).
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options: Options = { // expect: AP-6
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Summarize.",
  maxTurns: 4,
  permissionMode: "dontAsk",
  allowedTools: ["Read"],
};
