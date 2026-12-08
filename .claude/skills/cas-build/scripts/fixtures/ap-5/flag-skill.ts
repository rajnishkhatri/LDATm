// AP-5: 'Skill' listed in allowedTools instead of using the skills option.
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: ["project"],
  systemPrompt: "Use skills when relevant.",
  maxTurns: 10,
  maxBudgetUsd: 0.5,
  permissionMode: "dontAsk",
  allowedTools: [
    "Read",
    "Skill", // expect: AP-5
  ],
};
