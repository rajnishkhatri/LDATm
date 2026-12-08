import type { Options } from "@anthropic-ai/claude-agent-sdk";
export const options: Options = {
  permissionMode: "bypassPermissions",
  allowedTools: ["Read"],
};
export const other: Options = { allowDangerouslySkipPermissions: true, permissionMode: "plan" };
