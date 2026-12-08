// An unseen spread LAST: `overrides` may replace permissionMode or add tools,
// maxBudgetUsd and settingSources, so AP-1's mode check, AP-6 and AP-7 are
// skipped with an info line instead of judged on the visible keys (SA-10).
import { query, type Options } from "@anthropic-ai/claude-agent-sdk";

export function run(prompt: string, overrides: Partial<Options>) {
  return query({
    prompt,
    options: {
      model: "sonnet",
      cwd: process.cwd(),
      systemPrompt: "Review code.",
      maxTurns: 4,
      permissionMode: "default",
      allowedTools: ["Read"],
      ...overrides,
    },
  });
}
