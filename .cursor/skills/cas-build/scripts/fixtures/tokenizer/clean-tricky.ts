// Tokenizer edge cases. Nothing here is a finding.
/* A block comment with query({ options: { allowedTools: ["Bash"] } }) and
   continue: false and 'TodoWrite' and unstable_v2_prompt inside it. */
import { query, type Options } from "@anthropic-ai/claude-agent-sdk";

const re = /["'{}]+\/\*not a comment*\//g;
const ratio = 10 / 2 / 1;
const tpl = `braces { in } template ${JSON.stringify({ a: { b: 1 } })} and "quotes" 'too'`;
const s1 = 'a string with } and { and // not a comment';
const s2 = "PreToolUse continue: false";

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: `Use ${tpl.length > ratio ? "long" : "short"} answers. ${s1} ${s2} ${String(re)}`,
  maxTurns: 2,
  maxBudgetUsd: 0.05,
  permissionMode: "dontAsk",
  allowedTools: ["Read"],
  hooks: {},
};

export function run() {
  return query({ prompt: "hi", options });
}
