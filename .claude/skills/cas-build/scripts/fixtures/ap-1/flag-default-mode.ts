// AP-1: permissionMode set, but not to "dontAsk", and no tools/disallowedTools.
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options: Options = {
  model: "sonnet",
  cwd: "/srv/agent",
  settingSources: ["project"],
  systemPrompt: { type: "preset", preset: "claude_code", append: "Answer briefly." },
  maxTurns: 8,
  maxBudgetUsd: 1,
  permissionMode: "default",
  allowedTools: ["Read"], // expect: AP-1
};
