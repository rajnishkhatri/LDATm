import type { CanUseTool } from "@anthropic-ai/claude-agent-sdk";
const ask: CanUseTool = async (_t, input) => ({ behavior: "deny", message: "no" });
export const a = { permissionMode: "dontAsk", allowedTools: ["Read"], canUseTool: ask };
export const b = {
  canUseTool: ask,
  // cas-guard-allow GR-1: fixture
  permissionMode: "bypassPermissions",
};
