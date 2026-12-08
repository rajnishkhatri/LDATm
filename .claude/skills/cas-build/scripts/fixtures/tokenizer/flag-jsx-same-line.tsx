// JSX closing and self-closing tags are not regex literals: code after them on
// the same line is still read.
import { query } from "@anthropic-ai/claude-agent-sdk";
const banner = <b>agent</b>; query({ prompt: "a", options: { appendSystemPrompt: "x" } }); // expect: AP-4, AP-6, AP-7, AP-8
const icon = <img alt={banner} />; query({ prompt: "b", options: { outputStyle: "x" } }); // expect: AP-4, AP-6, AP-7, AP-8
query({ prompt: "c", options: { allowedTools: ["Bash"] } }); // expect: AP-1, AP-6, AP-7, AP-8
