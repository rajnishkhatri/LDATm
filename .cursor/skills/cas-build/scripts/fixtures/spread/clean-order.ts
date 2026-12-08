// Keys resolve in JavaScript order: the later permissionMode: "dontAsk" wins
// over the "default" that the spread of `base` brings in (SA-10).
import { query } from "@anthropic-ai/claude-agent-sdk";

const base = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Review code.",
  maxTurns: 4,
  maxBudgetUsd: 0.2,
  permissionMode: "default",
};

export function run(prompt: string) {
  const options = {
    ...base,
    permissionMode: "dontAsk",
    allowedTools: ["Read", "Bash"],
  };
  return query({ prompt, options });
}
