// AP-3: the removed V2 session API.
import {
  unstable_v2_createSession, // expect: AP-3
  unstable_v2_prompt, // expect: AP-3
} from "@anthropic-ai/claude-agent-sdk";
import * as sdk from "@anthropic-ai/claude-agent-sdk";

export async function run() {
  const session = await unstable_v2_createSession({ model: "sonnet" });
  const resumed = await sdk.unstable_v2_resumeSession("abc"); // expect: AP-3
  return [session, resumed, unstable_v2_prompt];
}
