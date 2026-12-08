// Options reached through a same-file reference and spreads: a defaults object
// on `this`, merged with caller overrides the checker can't see. The trailing
// `...overrides` may supply permissionMode, tools or maxBudgetUsd, so AP-1's
// mode check and the missing-key rules are skipped with an info line (SA-10).
import { query } from "@anthropic-ai/claude-agent-sdk";

interface AgentOptions {
  model?: string;
  allowedTools?: string[];
  maxTurns?: number;
}

export class Client {
  private defaults: AgentOptions;

  constructor(base?: Partial<AgentOptions>) {
    this.defaults = {
      model: "sonnet",
      cwd: process.cwd(),
      settingSources: [],
      systemPrompt: "Help with email.",
      maxTurns: 20,
      allowedTools: ["Read", "Grep"],
      ...base,
    };
  }

  run(prompt: string, overrides?: Partial<AgentOptions>) {
    const merged = { ...this.defaults, ...overrides };
    return query({ prompt, options: merged });
  }
}
