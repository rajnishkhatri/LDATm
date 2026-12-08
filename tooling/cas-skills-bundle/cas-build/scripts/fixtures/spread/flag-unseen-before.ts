// An unseen spread FIRST: the visible permissionMode: "default" comes after
// it, so nothing can override it and AP-1 is still judged. The missing-key
// rules (AP-6, AP-7, AP-8) are skipped, because `base` may supply those keys.
import { query, type Options } from "@anthropic-ai/claude-agent-sdk";

export function run(prompt: string, base: Partial<Options>) {
  return query({
    prompt,
    options: {
      ...base,
      permissionMode: "default",
      allowedTools: ["Read", "Bash"], // expect: AP-1
    },
  });
}
