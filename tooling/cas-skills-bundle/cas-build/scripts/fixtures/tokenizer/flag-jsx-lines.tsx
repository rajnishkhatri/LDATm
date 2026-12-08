// Every line that ends in a JSX closing tag still counts: findings land on the right line.
import { query, type Options } from "@anthropic-ai/claude-agent-sdk";

export function A() {
  return (
    <div>
      <span>one</span>
      <span>two</span>
      <span>three</span>
      <span>four</span>
    </div>
  );
}

export const options: Options = { // expect: AP-6, AP-7, AP-8
  model: "sonnet",
  allowedTools: ["TodoWrite"], // expect: AP-1, AP-5
};
