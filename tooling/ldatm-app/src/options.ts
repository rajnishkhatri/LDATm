import type {
  HookCallback,
  Options,
  PreToolUseHookInput,
  SyncHookJSONOutput,
} from "@anthropic-ai/claude-agent-sdk";

import { ALLOWED_TOOL_NAMES, ASK_TOOL, TOOL_NAMES } from "./tools.js";

/**
 * The AA43 permission policy table, repository-relative. It holds one row per capability,
 * each tool's prompt-injection exposure and its decision, and whether the owner approved it.
 * This module enforces the table; it does not record the approval.
 */
export const PERMISSION_POLICY_DOC = "docs/sdd/plans/ldatm-author-agent.permission-policy.md";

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

/** The six allow rules. `mcp__ldatm__ask` is not one: it runs only after `askDeferGate` allows it. */
export function allowedToolNames(): string[] {
  return ALLOWED_TOOL_NAMES.map((name) => `mcp__${AUTHOR_SERVER}__${name}`);
}

/** The seven names the closed-set guard passes: the six plus `ask`. */
export function closedSetNames(): string[] {
  return TOOL_NAMES.map((name) => `mcp__${AUTHOR_SERVER}__${name}`);
}

/** Exact-string matcher: only letters, digits and `_` (mirror:hooks.md#matchers). */
export const ASK_MATCHER = `mcp__${AUTHOR_SERVER}__${ASK_TOOL}`;

/**
 * Set to `1` on an arm C resume: Claude Code skips the deferred call instead of replaying it, and "Claude can
 * still repeat the call" (mirror:claude-code-env-vars.md#variables). It needs Claude Code v2.1.328 or later
 * (2.1.337 is bundled) and is ignored in a settings `env` block, so it goes in the SDK `env` option. IB35
 * (2026-12-09): a replayed call either closed unrun or ran beside a second call; with this set, the runner's
 * resume prompt asks for the call again and `askDeferGate` allows it only when its input matches the bound answer.
 */
export const SKIP_DEFERRED_ON_RESUME = "CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME";

/** Closed set for the PreToolUse guard. A missing name or input throws so onFailure "block" denies the call. */
export function decideClosedSet(toolName: unknown, toolInput: unknown): "pass" | "deny" {
  if (typeof toolName !== "string" || toolName.length === 0) {
    throw new Error("PreToolUse guard: tool_name is missing; the call is blocked");
  }
  if (toolInput === undefined) {
    throw new Error("PreToolUse guard: tool_input is missing; the call is blocked");
  }
  if (closedSetNames().includes(toolName)) return "pass";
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
      permissionDecisionReason: `${input.tool_name} is not one of the seven author tools. Call ${closedSetNames().join(", ")} instead.`,
    },
  };
};

/** The PreToolUse callbacks `options` registers, in order: the ones the SDK will call. */
export function registeredPreToolUseHooks(options: Options): HookCallback[] {
  return (options.hooks?.PreToolUse ?? []).flatMap((matcher) => matcher.hooks);
}

/** Calls one PreToolUse callback with the arguments the SDK passes: input, tool_use_id, { signal }. */
export async function invokePreToolUseHook(
  hook: HookCallback,
  input: PreToolUseHookInput,
  signal: AbortSignal,
): Promise<SyncHookJSONOutput> {
  const output = await hook(input, input.tool_use_id, { signal });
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
  /** `askDeferGate` bound to the run's ask store. Required: no run registers `ask` without its gate. */
  askGate: HookCallback;
  /**
   * Arm C `--resume`: the paused session and what it already used. The caps become the stop-loss caps minus
   * the recorded spend and turns, so one run's stop-loss holds across every resume (permission policy).
   */
  resume?: { sessionId: string; spentUsd: number; turns: number };
}

export function authorOptions(input: AuthorOptionsInput): Options {
  const budget = spendCap(input.stopLossUsd) - (input.resume?.spentUsd ?? 0);
  const turns = TURN_CAP - (input.resume?.turns ?? 0);
  if (!(budget > 0) || !(turns > 0)) {
    throw new Error(`a resume has no budget left (spend ${budget}, turns ${turns}); the runner ends it before a model call`);
  }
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
    maxTurns: turns,
    // mirror:agent-loop.md#budget-headroom
    maxBudgetUsd: budget,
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
      PreToolUse: [
        { hooks: [closedSetGuard], onFailure: "block" },
        // Arm C permission policy: defer until a person's answer is bound to this exact input.
        { matcher: ASK_MATCHER, hooks: [input.askGate], onFailure: "block" },
      ],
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
      // mirror:claude-code-env-vars.md#variables: a resume skips the deferred call instead of replaying it.
      ...(input.resume !== undefined ? { [SKIP_DEFERRED_ON_RESUME]: "1" } : {}),
    },
    // mirror:typescript.md#options
    abortController: input.abortController,
    // mirror:custom-tools.md#call-a-custom-tool
    mcpServers: input.mcpServers ?? {},
    // mirror:sessions.md#resume-by-id: a resume restores no permission mode, so dontAsk above is passed again.
    ...(input.resume !== undefined ? { resume: input.resume.sessionId } : {}),
  } satisfies Options;
  return options;
}
