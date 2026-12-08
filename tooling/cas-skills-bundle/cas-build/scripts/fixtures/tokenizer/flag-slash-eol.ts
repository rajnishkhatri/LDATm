// A "/" that is division, not a regex, at the end of a line must not eat the
// newline (or the first word of the next line).
import type { Options } from "@anthropic-ai/claude-agent-sdk";

let i = 0;
export const half = i++ / 2;
export const options: Options = { // expect: AP-6, AP-7, AP-8
  allowedTools: ["Read"], // expect: AP-1
};
