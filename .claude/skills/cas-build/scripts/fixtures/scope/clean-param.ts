// An identifier passed as options resolves to the nearest declaration: here the
// parameter, not the unrelated fetch options object above it. Nothing is flagged.
import { query, type Options } from "@anthropic-ai/claude-agent-sdk";

export async function fetchJson(url: string) {
  const options = { method: "GET", headers: { accept: "application/json" } };
  return (await fetch(url, options)).json();
}

export function run(prompt: string, options: Options) {
  return query({ prompt, options });
}
