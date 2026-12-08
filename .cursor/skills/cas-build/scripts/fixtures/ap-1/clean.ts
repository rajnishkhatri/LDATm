// AP-1 clean: allowedTools paired with dontAsk; a second object pairs it with disallowedTools.
import { query, type Options } from "@anthropic-ai/claude-agent-sdk";

export const locked: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "You review code.",
  maxTurns: 5,
  maxBudgetUsd: 0.25,
  permissionMode: "dontAsk",
  allowedTools: ["Read", "Grep", "Glob"],
};

export function run(prompt: string) {
  return query({
    prompt,
    options: {
      model: "sonnet",
      cwd: process.cwd(),
      settingSources: [],
      systemPrompt: "You review code.",
      maxTurns: 5,
      maxBudgetUsd: 0.25,
      permissionMode: "default",
      allowedTools: ["Read"],
      disallowedTools: ["Bash", "Write"],
    },
  });
}
