// AP-1: allowedTools used as a whitelist, inline query() options, no dontAsk/tools/disallowedTools.
import { query } from "@anthropic-ai/claude-agent-sdk";

export async function run(prompt: string) {
  for await (const message of query({
    prompt,
    options: { // expect: AP-8
      model: "sonnet",
      cwd: process.cwd(),
      settingSources: [],
      systemPrompt: "You review code.",
      maxTurns: 5,
      maxBudgetUsd: 0.25,
      allowedTools: ["Read", "Grep", "Glob"], // expect: AP-1
    },
  })) {
    console.log(message.type);
  }
}
