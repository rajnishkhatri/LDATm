// AP-5 clean: skills enabled through the skills option; TodoWrite only with the
// documented opt-out set in env. 'Skill' in an explicit tools list is correct.
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: ["project"],
  systemPrompt: "Use skills when relevant.",
  maxTurns: 10,
  maxBudgetUsd: 0.5,
  permissionMode: "dontAsk",
  tools: ["Read", "Skill", "TodoWrite"],
  allowedTools: ["Read", "TodoWrite"],
  skills: ["pdf"],
  env: { ...process.env, CLAUDE_CODE_ENABLE_TASKS: "0" },
};
