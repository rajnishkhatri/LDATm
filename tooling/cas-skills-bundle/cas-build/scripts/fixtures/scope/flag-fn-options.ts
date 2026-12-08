// A function whose declared return type is Options is an options root, in
// function and arrow form.
import { query, type Options } from "@anthropic-ai/claude-agent-sdk";

function buildOptions(): Options {
  return {
    model: "sonnet",
    cwd: process.cwd(),
    settingSources: [],
    systemPrompt: "Build.",
    maxTurns: 4,
    maxBudgetUsd: 0.2,
    permissionMode: "dontAsk",
    allowedTools: ["Bash", "Write"],
    appendSystemPrompt: "x", // expect: AP-4
  };
}

const reviewOptions = (): Options => ({
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Review.",
  maxTurns: 4,
  maxBudgetUsd: 0.2,
  permissionMode: "dontAsk",
  allowedTools: ["Read"],
  outputStyle: "terse", // expect: AP-4
});

export function run(prompt: string) {
  return [query({ prompt, options: buildOptions() }), query({ prompt, options: reviewOptions() })];
}
