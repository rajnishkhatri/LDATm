import { query } from '@anthropic-ai/claude-agent-sdk';
import { guardedOptions } from "./guardrails";

async function main() {
  const q = query({
    prompt: 'Hello, Claude! Please introduce yourself in one sentence.',
    options: {
      ...guardedOptions,
      maxTurns: 100,
      model: "sonnet",
      executable: "node", // Use the current node binary path
    },
  });

  for await (const message of q) {
    if (message.type === 'assistant' && message.message) {
      const textContent = message.message.content.find((c: any) => c.type === 'text');
      if (textContent && 'text' in textContent) {
        console.log('Claude says:', textContent.text);
      }
    }
  }
}

main().catch(console.error);
