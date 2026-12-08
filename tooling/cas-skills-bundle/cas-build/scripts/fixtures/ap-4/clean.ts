// AP-4 clean: the current systemPrompt preset form; nested keys (inside hooks,
// mcpServers, env) are not top-level options and are not checked.
import { query } from "@anthropic-ai/claude-agent-sdk";

export function run(prompt: string) {
  return query({
    prompt,
    options: {
      model: "sonnet",
      cwd: process.cwd(),
      settingSources: [],
      systemPrompt: { type: "preset", preset: "claude_code", append: "Be terse." },
      env: { ...process.env, appendSystemPrompt: "not an option key" },
      mcpServers: {},
      maxTurns: 3,
      maxBudgetUsd: 0.1,
      permissionMode: "dontAsk",
      allowedTools: ["Read"],
    },
  });
}
