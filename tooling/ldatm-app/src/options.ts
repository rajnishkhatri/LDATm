import type { Options } from "@anthropic-ai/claude-agent-sdk";

import { TOOL_NAMES } from "./tools.js";

/** In-process server name. MCP tool ids are `mcp__ldatm__<tool>`. mirror:mcp.md#tool-naming-convention */
export const AUTHOR_SERVER = "ldatm";

export const TURN_CAP = 150;

export function allowedToolNames(): string[] {
  return TOOL_NAMES.map((name) => `mcp__${AUTHOR_SERVER}__${name}`);
}

/** Spend cap: stop_loss_usd − 1 when the policy is above 2, otherwise half. Never 0. */
export function spendCap(stopLossUsd: number): number {
  if (typeof stopLossUsd !== "number" || !(stopLossUsd > 0)) {
    throw new Error(`stop_loss_usd ${String(stopLossUsd)} is not above 0; the gate refuses it before a model call`);
  }
  const cap = stopLossUsd > 2 ? stopLossUsd - 1 : stopLossUsd / 2;
  if (!(cap > 0)) {
    throw new Error(`spend cap for stop_loss_usd ${String(stopLossUsd)} was not above 0`);
  }
  return cap;
}

export interface AuthorOptionsInput {
  model: string;
  cwd: string;
  stopLossUsd: number;
  systemPrompt: string;
  mcpServers?: Options["mcpServers"];
  abortController?: AbortController;
}

export function authorOptions(input: AuthorOptionsInput): Options {
  const options = {
    // mirror:configuration.md#choose-a-model
    model: input.model,
    // mirror:configuration.md#set-the-working-directory
    cwd: input.cwd,
    // mirror:claude-code-features.md#control-filesystem-settings-with-settingsources
    settingSources: [],
    // mirror:typescript.md#options
    systemPrompt: input.systemPrompt,
    // mirror:configuration.md#limit-turns-and-spend
    maxTurns: TURN_CAP,
    // mirror:agent-loop.md#budget-headroom
    maxBudgetUsd: spendCap(input.stopLossUsd),
    // mirror:permissions.md#dont-ask-mode-dontask
    permissionMode: "dontAsk",
    // mirror:mcp.md#tool-naming-convention
    allowedTools: allowedToolNames(),
    // mirror:typescript.md#options
    tools: [],
    // mirror:typescript.md#options
    strictMcpConfig: true,
    // mirror:claude-code-features.md#what-settingsources-does-not-control
    skills: [],
    // mirror:claude-code-features.md#what-settingsources-does-not-control
    env: {
      ...process.env,
      CLAUDE_CODE_DISABLE_AUTO_MEMORY: "1",
    },
    // mirror:typescript.md#options
    abortController: input.abortController,
    // mirror:custom-tools.md#call-a-custom-tool
    mcpServers: input.mcpServers ?? {},
  } satisfies Options;
  return options;
}
