// A fully visible composition: the shared base lacks the caps, but every part
// of what reaches query() is in this file, so the rules judge the union.
import { query } from "@anthropic-ai/claude-agent-sdk";

const common = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
};

export function run(prompt: string) {
  const options = {
    ...common,
    systemPrompt: "Summarize.",
    maxTurns: 4,
    maxBudgetUsd: 0.2,
    permissionMode: "dontAsk",
    allowedTools: ["Read"],
  };
  return query({ prompt, options });
}
