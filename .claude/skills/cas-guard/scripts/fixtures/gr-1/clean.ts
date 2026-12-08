import type { Options } from "@anthropic-ai/claude-agent-sdk";
// permissionMode: "bypassPermissions" was removed on purpose
export const note = 'never use permissionMode: "bypassPermissions" here';
export const options: Options = { permissionMode: "dontAsk", allowedTools: ["Read"] };
