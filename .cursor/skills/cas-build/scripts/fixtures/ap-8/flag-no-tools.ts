// AP-8: none of allowedTools, tools and disallowedTools is set, so the tool
// surface is whatever the defaults and settings give.
import { query } from "@anthropic-ai/claude-agent-sdk";

export function run(prompt: string) {
  return query({
    prompt,
    options: { // expect: AP-8
      model: "sonnet",
      cwd: process.cwd(),
      settingSources: [],
      systemPrompt: { type: "preset", preset: "claude_code" },
      maxTurns: 4,
      maxBudgetUsd: 0.2,
      permissionMode: "default",
    },
  });
}
