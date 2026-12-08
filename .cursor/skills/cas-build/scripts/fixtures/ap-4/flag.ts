// AP-4: option keys that are not in the current Options table.
import { query } from "@anthropic-ai/claude-agent-sdk";

export function run(prompt: string) {
  return query({
    prompt,
    options: { // expect: AP-8
      model: "sonnet",
      cwd: process.cwd(),
      settingSources: [],
      appendSystemPrompt: "Be terse.", // expect: AP-4
      outputStyle: "concise", // expect: AP-4
      maxTurns: 3,
      maxBudgetUsd: 0.1,
      permissionMode: "dontAsk",
      allowedTools: ["Read"],
    },
  });
}
