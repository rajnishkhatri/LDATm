// Keys resolve in JavaScript order: the later permissionMode: "default" wins
// over the "dontAsk" that the spread of `base` brings in (SA-10).
import { query } from "@anthropic-ai/claude-agent-sdk";

const base = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Review code.",
  maxTurns: 4,
  maxBudgetUsd: 0.2,
  permissionMode: "dontAsk",
};

export function run(prompt: string) {
  const options = {
    ...base,
    permissionMode: "default",
    allowedTools: ["Read", "Bash"], // expect: AP-1
  };
  return query({ prompt, options });
}
