import {
  createSdkMcpServer,
  tool,
  type HookCallback,
  type SdkMcpToolDefinition,
  type SyncHookJSONOutput,
} from "@anthropic-ai/claude-agent-sdk";
import { z } from "zod";

import { AUTHOR_SERVER } from "./options.js";
import {
  ASK_TOOL,
  askShapeRefusal,
  callTool,
  TOOL_DESCRIPTIONS,
  TOOL_NAMES,
  type AskState,
  type ToolContext,
  type ToolResult,
} from "./tools.js";

const rungs = ["id", "text", "structural", "offset+under-tap", "vision_crop"] as const;
const gestures = ["tap", "type", "scroll"] as const;

const stepShape = {
  step_index: z.number().int().nonnegative(),
  prose: z.string().min(1),
  candidate_id: z.string().min(1),
  authored_rung: z.enum(rungs),
  precondition_query: z.string().optional(),
  text: z.string().optional(),
  text_env: z.string().optional(),
  completion_claim: z.boolean().optional(),
  finished_query: z.string().optional(),
  in_progress_query: z.string().optional(),
  expected_count: z.number().int().nonnegative().optional(),
  end_state_block_query: z.string().optional(),
  write_claim: z.boolean().optional(),
  server_check: z.string().optional(),
  arrival_query: z.string().optional(),
  deadline_s: z.number().optional(),
  // AC-AA4.3 row, AC-IB10.2. writePlan checks the values; no field declares certainty (AC-IB2.3).
  prose_ref: z.array(z.union([z.number().int(), z.string()])).optional(),
  prose_targets: z.array(z.object({ phrase: z.string(), on: z.string() }).strict()).optional(),
  binding_ref: z.string().optional(),
  low_confidence: z.boolean().optional(),
  helper_kind: z.string().optional(),
  // IB54, AC-IB9.2: writePlan checks where a trigger may sit. No field makes a step an assist (AC-IB6.7).
  assist_trigger: z.object({ type: z.string(), label: z.string() }).strict().optional(),
};

/**
 * The input shape each tool registers, one per tool (plan §3). These objects are the single source:
 * `tool()` takes a raw shape, and the SDK wraps it in a plain object schema
 * (mirror:custom-tools.md#create-a-custom-tool), so a field outside the shape is dropped
 * before the handler runs and never reaches a helper's argv.
 */
export const toolShapes = {
  observe: { step_index: z.number().int().nonnegative() },
  act: {
    step_index: z.number().int().nonnegative(),
    candidate_id: z.string().min(1),
    rung: z.enum(rungs),
    gesture: z.enum(gestures),
    text: z.string().optional(),
    text_env: z.string().optional(),
    completion_claim: z.boolean().optional(),
    finished_query: z.string().optional(),
    in_progress_query: z.string().optional(),
    expected_count: z.number().int().nonnegative().optional(),
    end_state_block_query: z.string().optional(),
    write_claim: z.boolean().optional(),
    server_check: z.string().optional(),
    prose_ref: z.number().int().min(1).optional(),
    helper: z.enum(["dismiss", "unplanned_screen", "wait", "probe", "return"]).optional(),
    probe_for: z.tuple([z.union([z.number().int().min(1), z.literal("E")]), z.string().min(1)]).optional(),
    expect: z.enum(["leave", "stay"]).optional(),
    confidence: z.number().min(0).max(1).optional(),
    reason: z.string().optional(),
    instruction: z.string().optional(),
  },
  write_plan: {
    steps: z.array(z.object(stepShape).strict()),
    setup_covers: z.array(z.union([z.number().int(), z.string()])).optional(),
  },
  stamp: {},
  lint: {},
  finalize: {},
  // AC-IB3.1, AC-IB3.5: the fields `author_observe_act.py`'s ask shape check reads.
  ask: {
    step_index: z.number().int().positive(),
    trigger: z.enum(["T1", "T2", "T3", "T4", "T5"]),
    prose_step: z.string().min(1),
    proposal: z.string().min(1),
    reason: z.string().min(1),
    rows: z.array(z.string().min(1)).min(1),
    observe_path: z.string().min(1),
    phrase: z.string().optional(),
  },
} satisfies Record<(typeof TOOL_NAMES)[number], z.ZodRawShape>;

/** Strict schemas built from the registered shapes. A field outside plan §3 fails safeParse. */
export const authorSchemas = {
  observe: z.object(toolShapes.observe).strict(),
  act: z.object(toolShapes.act).strict(),
  write_plan: z.object(toolShapes.write_plan).strict(),
  stamp: z.object(toolShapes.stamp).strict(),
  lint: z.object(toolShapes.lint).strict(),
  finalize: z.object(toolShapes.finalize).strict(),
  ask: z.object(toolShapes.ask).strict(),
};

/** Reads the ask store for one input. The runner passes `readAskState` bound to the run's tool context. */
export type AskReader = (input: Record<string, unknown>) => Promise<AskState>;

function gateDecision(decision: "allow" | "deny" | "defer", reason: string): SyncHookJSONOutput {
  return { hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: decision, permissionDecisionReason: reason } };
}

/**
 * `askDeferGate` (arm C permission policy): `defer` while no answer is bound to this exact input, `allow` once
 * one is, never `updatedInput`. Registered with matcher `mcp__ldatm__ask` and `onFailure: "block"`, so a store
 * read that throws, or a state this gate doesn't know, blocks the call. It never catches into `{}`.
 *
 * A field outside the ask shape is denied before the store is read: the SDK strips it before the handler runs
 * (mirror:custom-tools.md#create-a-custom-tool), so the handler would look up a different input than the one
 * a person answered.
 */
export function askDeferGate(readAsk: AskReader): HookCallback {
  return async (input, _toolUseID, _hookOptions) => {
    if (input.hook_event_name !== "PreToolUse") return {};
    if (input.tool_name !== `mcp__${AUTHOR_SERVER}__${ASK_TOOL}`) return {};
    const toolInput = input.tool_input;
    if (typeof toolInput !== "object" || toolInput === null || Array.isArray(toolInput)) {
      throw new Error("ask gate: tool_input is missing; the call is blocked");
    }
    const parsed = authorSchemas.ask.safeParse(toolInput);
    if (!parsed.success) {
      const issue = parsed.error.issues[0];
      const where = issue && issue.path.length > 0 ? issue.path.join(".") : "input";
      return gateDecision("deny", `ask refused: ${where}: ${issue?.message ?? "not the ask shape"}. Fix it and call ask alone in a turn.`);
    }
    const state = await readAsk(toolInput as Record<string, unknown>);
    if ("status" in state) {
      if (state.status === "answered" || state.status === "stopped") return gateDecision("allow", "a person's answer is bound to this input");
      return gateDecision("defer", "waiting for a person's answer on the ask form");
    }
    if (state.refused === "ask_shape") {
      return gateDecision("deny", askShapeRefusal(state.field));
    }
    if (state.refused === "answer_unbound" || state.refused === "answer_unreadable") {
      return gateDecision("defer", "the answer file was not bound to the form's token; waiting for a bound answer");
    }
    throw new Error(`ask gate: ask-status refused ${state.refused}; the call is blocked`);
  };
}

/**
 * The runner's view of each tool call. Exactly one callback fires per call:
 * `onResult` when the handler ran, `onRefused` when the run had already ended,
 * `onFault` when the handler threw (a spawn failure, for example).
 */
export interface ToolHost {
  ctx: ToolContext;
  stopped?: () => boolean;
  onResult?: (name: string, result: ToolResult) => void;
  onRefused?: (name: string) => void;
  onFault?: (name: string, err: unknown) => void;
}

export function buildAuthorTools(host: ToolHost): Array<SdkMcpToolDefinition<any>> {
  return TOOL_NAMES.map((name) => defineTool(name, host));
}

export function createAuthorServer(host: ToolHost, tools: Array<SdkMcpToolDefinition<any>> = buildAuthorTools(host)) {
  // mirror:custom-tools.md#call-a-custom-tool
  return createSdkMcpServer({
    name: AUTHOR_SERVER,
    version: "0.0.0",
    tools,
  });
}

function defineTool(name: (typeof TOOL_NAMES)[number], host: ToolHost): SdkMcpToolDefinition<any> {
  const description = TOOL_DESCRIPTIONS[name];
  const annotations = annotationsFor(name);
  if (name === "observe") {
    return tool(name, description, toolShapes.observe, (args) => run(name, args, host), { annotations });
  }
  if (name === "act") {
    return tool(name, description, toolShapes.act, (args) => run(name, args, host), { annotations });
  }
  if (name === "write_plan") {
    return tool(name, description, toolShapes.write_plan, (args) => run(name, args, host), { annotations });
  }
  return tool(name, description, toolShapes[name], (args) => run(name, args, host), { annotations });
}

function annotationsFor(name: (typeof TOOL_NAMES)[number]): {
  readOnlyHint: boolean;
  destructiveHint: boolean;
  idempotentHint: boolean;
} {
  // mirror:custom-tools.md#add-tool-annotations
  if (name === "lint" || name === ASK_TOOL) return { readOnlyHint: true, destructiveHint: false, idempotentHint: true };
  if (name === "observe") return { readOnlyHint: false, destructiveHint: false, idempotentHint: false };
  if (name === "act") return { readOnlyHint: false, destructiveHint: true, idempotentHint: false };
  if (name === "write_plan" || name === "stamp") return { readOnlyHint: false, destructiveHint: false, idempotentHint: true };
  return { readOnlyHint: false, destructiveHint: false, idempotentHint: false };
}

function refusalAdvice(result: ToolResult): string {
  let parsed: { refused?: unknown; next?: unknown; sentence?: unknown } | undefined;
  try {
    const value = JSON.parse(result.stdout);
    if (value && typeof value === "object") parsed = value as { refused?: unknown; next?: unknown; sentence?: unknown };
  } catch {
    parsed = undefined;
  }
  if (parsed?.refused === "free_text_credential") return " Repeat the call with the field put right.";
  if (typeof parsed?.next === "string") {
    const sentence = typeof parsed.sentence === "string" ? ` ${parsed.sentence}` : "";
    return ` Next: ${parsed.next}.${sentence}`;
  }
  return result.fixtureAct === undefined ? " Try a different candidate, or stop; do not repeat this refused call." : "";
}

async function run(
  name: string,
  args: Record<string, unknown>,
  host: ToolHost,
): Promise<{ content: Array<{ type: "text"; text: string }>; isError?: boolean }> {
  if (host.stopped?.()) {
    host.onRefused?.(name);
    return {
      content: [{ type: "text", text: `${name} was not run: the run already ended. Do not call another tool.` }],
      isError: true,
    };
  }
  let result: ToolResult;
  try {
    result = await callTool(name, args, host.ctx);
  } catch (err) {
    // A throw here is a runner fault, not a bad argument: callTool returns refusals as results.
    // The host ends the run; the model is told not to retry.
    host.onFault?.(name, err);
    // mirror:custom-tools.md#handle-errors
    const message = err instanceof Error ? err.message : "unknown failure";
    return {
      content: [{ type: "text", text: `${name} failed: ${message}. The helper could not run, so the run ends here. Do not call another tool.` }],
      isError: true,
    };
  }
  host.onResult?.(name, result);
  const failed = result.exit_code !== 0 || result.error !== undefined;
  // A fixture act is recorded, not refused for something the model can fix. In a fixture run every act ends
  // here, so advice to try another candidate would steer the model into more rows (AC-AA11.3, DR-AA3).
  // A helper refusal carries its own next move. That sentence replaces the fixed advice (AC-AS10.5).
  const advice = refusalAdvice(result);
  const text = failed
    ? `${name} failed: ${result.error ?? `the helper exited ${result.exit_code}`}. ${JSON.stringify({
        exit_code: result.exit_code,
        stdout: result.stdout,
        record: result.record ?? null,
      })}${advice}`
    : JSON.stringify({ exit_code: result.exit_code, stdout: result.stdout, record: result.record ?? null });
  return { content: [{ type: "text", text }], isError: failed };
}
