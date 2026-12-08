// AP-8 clean: every BD-2 key is set; disallowedTools alone is enough of a tool
// policy, and a composed base counts (keys resolve in JavaScript order).
import { query, type Options } from "@anthropic-ai/claude-agent-sdk";

const base = { model: "sonnet", cwd: process.cwd(), settingSources: [] };

export const options: Options = {
  ...base,
  systemPrompt: "Answer questions about this repository.",
  maxTurns: 6,
  maxBudgetUsd: 0.3,
  permissionMode: "default",
  disallowedTools: ["Bash", "Write", "Edit"],
};

export function run(prompt: string) {
  return query({ prompt, options });
}
