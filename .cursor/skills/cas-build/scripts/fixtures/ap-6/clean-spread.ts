// AP-6/AP-7 are skipped (info line, exit 0) when the object spreads another
// object, because the missing keys may come from the spread.
import { query, type Options } from "@anthropic-ai/claude-agent-sdk";

export function run(prompt: string, base: Options) {
  return query({
    prompt,
    options: {
      ...base,
      model: "sonnet",
    },
  });
}
