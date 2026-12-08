import type {
  HookCallback,
  Options,
  PreToolUseHookInput,
  SyncHookJSONOutput,
} from "@anthropic-ai/claude-agent-sdk";

import { TOOL_NAMES } from "./tools.js";

/**
 * AA43 permission approval.
 * Date: 2026-12-08.
 * Approver: the owner.
 */
export const PERMISSION_APPROVAL = {
  date: "2026-12-08",
  approver: "the owner",
} as const;

/** Workspace method: observe results carry page-source text. That text is untrusted. */
export const OBSERVE_INJECTION_EXPOSURE = "observe results carry page-source text";

/**
 * Bare names removed from context (mirror:permissions.md#allow-and-deny-rules).
 * `*` is not used: that glob also matches the six MCP tools, and a deny rule
 * is decided before an allow rule. There is no sandbox because Bash is removed,
 * so there is no shell to sandbox (mirror:typescript.md#sandboxsettings).
 */
export const REMOVED_BUILTINS = [
  "Bash",
  "PowerShell",
  "Read",
  "Glob",
  "Grep",
  "Write",
  "Edit",
  "NotebookEdit",
  "WebFetch",
  "WebSearch",
  "Skill",
  "Agent",
] as const;

/** In-process server name. MCP tool ids are `mcp__ldatm__<tool>`. mirror:mcp.md#tool-naming-convention */
export const AUTHOR_SERVER = "ldatm";

export const TURN_CAP = 150;

export function allowedToolNames(): string[] {
  return TOOL_NAMES.map((name) => `mcp__${AUTHOR_SERVER}__${name}`);
}

/** Closed set for the PreToolUse guard. A missing name or input throws so onFailure "block" denies the call. */
export function decideClosedSet(toolName: unknown, toolInput: unknown): "pass" | "deny" {
  if (typeof toolName !== "string" || toolName.length === 0) {
    throw new Error("PreToolUse guard: tool_name is missing; the call is blocked");
  }
  if (toolInput === undefined) {
    throw new Error("PreToolUse guard: tool_input is missing; the call is blocked");
  }
  if (allowedToolNames().includes(toolName)) return "pass";
  return "deny";
}

export const closedSetGuard: HookCallback = async (input, _toolUseID, _hookOptions) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  const decision = decideClosedSet(input.tool_name, input.tool_input);
  if (decision === "pass") return {};
  return {
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason: `${input.tool_name} is not one of the six author tools. Call ${allowedToolNames().join(", ")} instead.`,
    },
  };
};

export async function invokeClosedSetGuard(
  input: PreToolUseHookInput,
  signal: AbortSignal,
): Promise<SyncHookJSONOutput> {
  const output = await closedSetGuard(input, input.tool_use_id, { signal });
  if ("async" in output) {
    throw new Error("PreToolUse guard returned an async hook output; a closed-set decision must be sync");
  }
  return output;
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
    // mirror:permissions.md#allow-and-deny-rules
    disallowedTools: [...REMOVED_BUILTINS],
    // mirror:typescript.md#options
    tools: [],
    // mirror:hooks.md#block-the-action-when-a-callback-fails
    hooks: {
      PreToolUse: [{ hooks: [closedSetGuard], onFailure: "block" }],
    },
    // mirror:typescript.md#options
    plugins: [],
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
