// AP-8: an options root that leaves model, cwd, systemPrompt and permissionMode
// to defaults. One finding per root, listing what is missing.
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export const options: Options = { // expect: AP-8
  settingSources: [],
  maxTurns: 4,
  maxBudgetUsd: 0.2,
  tools: ["Read"],
};
