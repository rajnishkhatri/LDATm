// AP-3 clean: query() with streaming input. A local name that merely looks like
// the removed API, and the name in a string, are not imports from the SDK.
import { query, type SDKUserMessage } from "@anthropic-ai/claude-agent-sdk";

const unstable_v2_label = "unstable_v2_createSession was removed";

async function* turns(): AsyncIterable<SDKUserMessage> {
  yield {
    type: "user",
    message: { role: "user", content: unstable_v2_label },
    parent_tool_use_id: null,
  } as SDKUserMessage;
}

export function run() {
  return query({
    prompt: turns(),
    options: {
      model: "sonnet",
      cwd: process.cwd(),
      settingSources: [],
      systemPrompt: "Chat.",
      maxTurns: 20,
      maxBudgetUsd: 2,
      permissionMode: "dontAsk",
      allowedTools: ["Read"],
    },
  });
}
