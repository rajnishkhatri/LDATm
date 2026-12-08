// An identifier passed as options resolves to the nearest enclosing
// declaration. The module-level `options` is a fetch config, not SDK options,
// and must not be judged.
import { query } from "@anthropic-ai/claude-agent-sdk";

const options = { method: "GET", allowedTools: ["Bash"] };

export async function fetchJson(url: string) {
  return (await fetch(url, options as RequestInit)).json();
}

export function run(prompt: string) {
  const options = {
    model: "sonnet",
    cwd: process.cwd(),
    settingSources: [],
    systemPrompt: "Summarize.",
    maxTurns: 4,
    maxBudgetUsd: 0.2,
    permissionMode: "dontAsk",
    allowedTools: ["Read"],
  };
  return query({ prompt, options });
}
