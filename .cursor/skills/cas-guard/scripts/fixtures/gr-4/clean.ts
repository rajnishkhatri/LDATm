import type { CanUseTool } from "@anthropic-ai/claude-agent-sdk";
const ask: CanUseTool = async (_t, input) => ({ behavior: "deny", message: "no" });
export const a = { permissionMode: "default", canUseTool: ask, agents: { x: { permissionMode: "dontAsk" } } };
