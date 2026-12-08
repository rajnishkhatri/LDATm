// AP-2: a named callback wired into a PreToolUse matcher, and a matcher list
// passed to PreToolUse by name.
import type { HookJSONOutput, HookCallbackMatcher, Options } from "@anthropic-ai/claude-agent-sdk";

async function blockSecrets(input: any): Promise<HookJSONOutput> {
  if (String(input.tool_input?.file_path ?? "").endsWith(".env")) return { continue: false }; // expect: AP-2
  return {};
}

const bashMatchers: HookCallbackMatcher[] = [
  { matcher: "Bash", hooks: [async () => ({ continue: false, stopReason: "no bash" })] }, // expect: AP-2
];

export const options: Options = {
  model: "sonnet",
  cwd: process.cwd(),
  settingSources: [],
  systemPrompt: "Edit files.",
  maxTurns: 10,
  maxBudgetUsd: 0.5,
  permissionMode: "dontAsk",
  allowedTools: ["Read", "Edit"],
  hooks: {
    PreToolUse: [{ matcher: "Edit", hooks: [blockSecrets] }, ...bashMatchers],
  },
};
