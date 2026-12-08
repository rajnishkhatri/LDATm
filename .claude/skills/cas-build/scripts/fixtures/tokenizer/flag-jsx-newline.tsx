import { query } from "@anthropic-ai/claude-agent-sdk";
const banner = <b>agent</b>;
query({ prompt: "hi", options: { allowedTools: ["Bash"], appendSystemPrompt: "x" } }); // expect: AP-1, AP-4, AP-6, AP-7, AP-8
