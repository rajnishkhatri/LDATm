import type {
  HookCallback,
  Options,
  PreToolUseHookInput,
  SyncHookJSONOutput,
} from "@anthropic-ai/claude-agent-sdk";

import { ALLOWED_TOOL_NAMES, ASK_TOOL, READ_TOOL, TOOL_NAMES } from "../../tools.js";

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

/**
 * The turn cap of one read segment (free-text spec AC-FA5.3, AC-FA5.6). A read turn calls `ask`, then
 * `read_answer` at most `READ_TRIES` (2) times, then ends with text: four turns, counting "each turn with
 * tool calls, plus one for the final text-only response" (mirror:agent-loop.md#turns-and-messages). Two more
 * leave room for one denied call and one call out of order. The run's own cap still bounds it.
 */
export const READ_TURN_CAP = 6;

/** The six allow rules. `mcp__ldatm__ask` is not one: it runs only after `askDeferGate` allows it. */
export function allowedToolNames(): string[] {
  return ALLOWED_TOOL_NAMES.map((name) => `mcp__${AUTHOR_SERVER}__${name}`);
}

/** The seven names the device segment's closed-set guard passes: the six plus `ask`. Never `read_answer`. */
export function closedSetNames(): string[] {
  return TOOL_NAMES.map((name) => `mcp__${AUTHOR_SERVER}__${name}`);
}

/** The one allow rule of a read segment (owner-approved policy row `mcp__ldatm__read_answer`, 2026-12-12). */
export function readAllowedToolNames(): string[] {
  return [`mcp__${AUTHOR_SERVER}__${READ_TOOL}`];
}

/** The two names a read segment's closed-set guard passes: `ask`, which its gate decides, and `read_answer`. */
export function readSetNames(): string[] {
  return [ASK_TOOL, READ_TOOL].map((name) => `mcp__${AUTHOR_SERVER}__${name}`);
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
export function decideClosedSet(toolName: unknown, toolInput: unknown, names: readonly string[] = closedSetNames()): "pass" | "deny" {
  if (typeof toolName !== "string" || toolName.length === 0) {
    throw new Error("PreToolUse guard: tool_name is missing; the call is blocked");
  }
  if (toolInput === undefined) {
    throw new Error("PreToolUse guard: tool_input is missing; the call is blocked");
  }
  if (names.includes(toolName)) return "pass";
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

/**
 * The read segment's closed-set guard (free-text spec AC-FA5.1, AC-FA5.3(c); owner-approved policy row "the six
 * other tools, in a read segment", 2026-12-12). While a person's answer is open, only `ask` and `read_answer`
 * pass: every other name is denied, the six device and plan tools included. It checks names only, as the
 * device segment's guard does, and it throws on a missing name or input, so onFailure "block" blocks the call.
 */
export const readSetGuard: HookCallback = async (input, _toolUseID, _hookOptions) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  const decision = decideClosedSet(input.tool_name, input.tool_input, readSetNames());
  if (decision === "pass") return {};
  return {
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason: `${input.tool_name} cannot run while the run is paused on a person's answer. In this turn call only ${readSetNames().join(" and ")}. The other tools run after the answer is bound.`,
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
  /** ADR 0026, AC-26.7: what the intake agent spent before this run's author, taken off the same stop-loss. */
  otherSpendUsd?: number;
}

/** What differs between the device segment and a read segment: the allow rules, the guard and the turn cap. */
interface SegmentRules {
  allowedTools: string[];
  guard: HookCallback;
  maxTurns: number;
  budget: number;
}

/** The spend and turns one segment may still use: the stop-loss caps minus what earlier segments recorded. */
function remaining(input: AuthorOptionsInput): { budget: number; turns: number } {
  const budget = spendCap(input.stopLossUsd) - (input.resume?.spentUsd ?? 0) - (input.otherSpendUsd ?? 0);
  const turns = TURN_CAP - (input.resume?.turns ?? 0);
  if (!(budget > 0) || !(turns > 0)) {
    throw new Error(`a resume has no budget left (spend ${budget}, turns ${turns}); the runner ends it before a model call`);
  }
  return { budget, turns };
}

/** The device segment: the six allow rules, the seven-name closed set, and the run's remaining caps. */
export function authorOptions(input: AuthorOptionsInput): Options {
  const { budget, turns } = remaining(input);
  return segmentOptions(input, { allowedTools: allowedToolNames(), guard: closedSetGuard, maxTurns: turns, budget });
}

export interface ReadOptionsInput extends AuthorOptionsInput {
  /** A read segment is always a resume of the paused session. */
  resume: { sessionId: string; spentUsd: number; turns: number };
}

/**
 * The read segment (free-text spec AC-FA5.3, AC-FA5.6, AC-FA5.7; plan section 1, choice 4): one `query()` on
 * the paused session in which the run's own agent reads the person's answer text. Its limits are static:
 * `dontAsk`; one allow rule, `read_answer`; a closed set of `ask` and `read_answer`; the ask gate; both hooks
 * with onFailure "block"; the smaller of `READ_TURN_CAP` and the turns the run has left; the run's model and
 * its remaining spend. No device tool has an allow rule, and the guard denies each by name.
 */
export function readOptions(input: ReadOptionsInput): Options {
  const { budget, turns } = remaining(input);
  return segmentOptions(input, { allowedTools: readAllowedToolNames(), guard: readSetGuard, maxTurns: Math.min(READ_TURN_CAP, turns), budget });
}

function segmentOptions(input: AuthorOptionsInput, rules: SegmentRules): Options {
  const options = {
    // mirror:configuration.md#choose-a-model
    model: input.model,
    // mirror:configuration.md#set-the-working-directory
    cwd: input.cwd,
    // mirror:claude-code-features.md#control-filesystem-settings-with-settingsources
    settingSources: [],
    // mirror:typescript.md#options
    systemPrompt: input.systemPrompt,
    // mirror:typescript.md#thinkingconfig: the type is the default. "summarized" makes the transcript hold a summary
    // of the thinking, which the run viewer shows; without it, thinking blocks come back empty on current models.
    thinking: { type: "adaptive", display: "summarized" },
    // mirror:configuration.md#limit-turns-and-spend
    maxTurns: rules.maxTurns,
    // mirror:agent-loop.md#budget-headroom
    maxBudgetUsd: rules.budget,
    // mirror:permissions.md#dont-ask-mode-dontask
    permissionMode: "dontAsk",
    // mirror:mcp.md#tool-naming-convention
    allowedTools: rules.allowedTools,
    // mirror:permissions.md#allow-and-deny-rules
    disallowedTools: [...REMOVED_BUILTINS],
    // mirror:typescript.md#options
    tools: [],
    // mirror:hooks.md#block-the-action-when-a-callback-fails
    hooks: {
      PreToolUse: [
        { hooks: [rules.guard], onFailure: "block" },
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
