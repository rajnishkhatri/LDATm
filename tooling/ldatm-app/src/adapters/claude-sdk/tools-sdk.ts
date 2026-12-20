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
  ASK_CREDENTIAL_CAUSE,
  ASK_TIMING_CAUSES,
  ASK_TOOL,
  askCredentialRefusal,
  askShapeRefusal,
  askTimingRefusal,
  callTool,
  READ_TOOL,
  REGISTERED_TOOL_NAMES,
  TOOL_DESCRIPTIONS,
  type RegisteredToolName,
  type AskState,
  type ToolContext,
  type ToolResult,
} from "../../tools.js";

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

const askTriggers = ["T1", "T2", "T3", "T4", "T5"] as const;

/**
 * One decision of a decision-form ask (AC-AS10.1(j)-(m)). All seven fields are present; `rows` is empty, and
 * `pick` and `confidence` are null, when the word has no candidate. The helper checks what the values mean
 * (AC-AS6.2) and names the decision and the field it refuses.
 */
const decisionShape = {
  phrase: z.string(),
  prose_ref: z.union([z.number().int().min(1), z.literal("E")]),
  step_index: z.number().int().nonnegative(),
  rows: z.array(z.string()),
  pick: z.string().nullable(),
  reasoning: z.string(),
  confidence: z.number().min(0).max(1).nullable(),
};

/** The signed form (AC-IB3.1, AC-IB3.5): the fields `author_observe_act.py`'s signed ask shape check reads. */
const askSignedShape = {
  step_index: z.number().int().positive(),
  trigger: z.enum(askTriggers),
  prose_step: z.string().min(1),
  proposal: z.string().min(1),
  reason: z.string().min(1),
  rows: z.array(z.string().min(1)).min(1),
  observe_path: z.string().min(1),
  phrase: z.string().optional(),
};

/** The decision form (AC-AS10.1(g)-(i)): `step_index` from 0, and no `late`, which code writes (n). */
const askDecisionShape = {
  observe_path: z.string().min(1),
  step_index: z.number().int().nonnegative(),
  decisions: z.array(z.object(decisionShape).strict()),
};

/**
 * One reading of a person's answer text (free-text spec AC-FA8.2). `answer` is an answer of Table R5 or, on the
 * signed form, `accept`, `pick` or `stop`; `row` is a candidate id for a `pick` and null otherwise. The helper,
 * not this schema, checks what the values mean: the quotes, what the ask offers, and whether a row can be
 * picked (AC-FA1). `question`, `kept` and `proposals` may be left out, as the helper reads them.
 */
const readingShape = {
  ask_id: z.string().min(1),
  summary: z.string().min(1),
  sure: z.boolean(),
  question: z.string().optional(),
  answers: z.array(
    z.object({
      decision: z.number().int().nonnegative(),
      answer: z.enum(["pick", "go_on", "wrong_tap", "back", "note", "stop", "accept"]),
      row: z.string().min(1).nullable(),
      quote: z.string(),
    }).strict(),
  ),
  kept: z.array(z.object({ kind: z.enum(["run_rule", "later_step", "tool_feedback", "other"]), text: z.string().min(1), quote: z.string() }).strict()).optional(),
  proposals: z.array(
    z.object({ decision: z.number().int().nonnegative(), row: z.string().min(1), confidence: z.enum(["high", "medium", "low"]), reason: z.string() }).strict(),
  ).optional(),
};

const askSignedSchema = z.object(askSignedShape).strict();
const askDecisionSchema = z.object(askDecisionShape).strict();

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
  // The superset of both ask forms' fields (AS59). `tool()` takes one raw shape, so the registered shape can't
  // say which fields go together: `authorSchemas.ask` does, and the gate denies an input it refuses.
  ask: {
    observe_path: askDecisionShape.observe_path,
    step_index: askDecisionShape.step_index,
    decisions: askDecisionShape.decisions.optional(),
    trigger: askSignedShape.trigger.optional(),
    prose_step: askSignedShape.prose_step.optional(),
    proposal: askSignedShape.proposal.optional(),
    reason: askSignedShape.reason.optional(),
    rows: askSignedShape.rows.optional(),
    phrase: askSignedShape.phrase,
  },
  read_answer: readingShape,
} satisfies Record<RegisteredToolName, z.ZodRawShape>;

/** Strict schemas built from the registered shapes. A field outside plan §3 fails safeParse. */
export const authorSchemas = {
  observe: z.object(toolShapes.observe).strict(),
  act: z.object(toolShapes.act).strict(),
  write_plan: z.object(toolShapes.write_plan).strict(),
  stamp: z.object(toolShapes.stamp).strict(),
  lint: z.object(toolShapes.lint).strict(),
  finalize: z.object(toolShapes.finalize).strict(),
  // A strict union: the signed form as signed (AC-AS10.1(p)), or the decision form. No input is both.
  ask: z.union([askSignedSchema, askDecisionSchema]),
  read_answer: z.object(toolShapes.read_answer).strict(),
};

/** An input that holds `decisions` is read as the decision form, so a refusal names that form's field. */
function askSchemaFor(input: Record<string, unknown>): typeof askSignedSchema | typeof askDecisionSchema {
  return "decisions" in input ? askDecisionSchema : askSignedSchema;
}

/** Reads the ask store for one input. The runner passes `readAskState` bound to the run's tool context. */
export type AskReader = (input: Record<string, unknown>) => Promise<AskState>;

function gateDecision(decision: "allow" | "deny" | "defer", reason: string): SyncHookJSONOutput {
  return { hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: decision, permissionDecisionReason: reason } };
}

/**
 * `askDeferGate` (arm C permission policy): `defer` while no answer is bound to this exact input, `allow` once
 * one is, or once an answer text for it waits to be read (`to_read`; owner's approval of 2026-12-12, task FA12),
 * never `updatedInput`. Registered with matcher `mcp__ldatm__ask` and `onFailure: "block"`, so a store
 * read that throws, or a state this gate doesn't know, blocks the call. It never catches into `{}`.
 *
 * The helper decides what "bound to this exact input" means (AC-AS6.10): it reports `unasked` for the same
 * input after a later act or refusal line, and this gate defers. An ask the helper refuses for its shape, or
 * by timing (Table R2: `stale_observe`, `judge_first`, `return_first`), is denied with the helper's reason and
 * next move, so no form is served and the run goes on (AC-AS6.14, AC-AS10.6; owner's re-approval, 2026-12-11).
 * An ask refused `free_text_credential` is denied the same way, with the move of AC-AS10.5 (owner's approval of
 * 2026-12-11, task F19). Any other refusal throws.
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
    const parsed = askSchemaFor(toolInput as Record<string, unknown>).safeParse(toolInput);
    if (!parsed.success) {
      const issue = parsed.error.issues[0];
      const where = issue && issue.path.length > 0 ? issue.path.join(".") : "input";
      return gateDecision("deny", `ask refused: ${where}: ${issue?.message ?? "not the ask shape"}. Fix it and call ask alone in a turn.`);
    }
    const state = await readAsk(toolInput as Record<string, unknown>);
    if ("status" in state) {
      if (state.status === "answered" || state.status === "stopped") return gateDecision("allow", "a person's answer is bound to this input");
      // AC-FA5.3(a): the person answered in their own words and no reading has bound yet. The handler returns
      // the words as data; nothing is bound until `read_answer` passes the helper's checks.
      if (state.status === "to_read") return gateDecision("allow", "a person's answer text for this input is waiting to be read");
      return gateDecision("defer", "waiting for a person's answer on the ask form");
    }
    if (state.refused === "ask_shape") {
      return gateDecision("deny", askShapeRefusal(state.field, state.decision, state.detail));
    }
    if (ASK_TIMING_CAUSES.includes(state.refused)) {
      // A Table R2 row always carries its move. One without it is a state this gate doesn't know: block.
      if (state.next === undefined) throw new Error(`ask gate: ask-status refused ${state.refused} with no next move; the call is blocked`);
      return gateDecision("deny", askTimingRefusal(state.refused, state.next, state.sentence));
    }
    if (state.refused === ASK_CREDENTIAL_CAUSE) {
      // AC-AS10.4(e), AC-AS10.5: nothing was written and no form was served; the model is told the move.
      return gateDecision("deny", askCredentialRefusal());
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
 *
 * A host runs each call either with `callTool` on its `ctx`, as the runner does, or through `call`, as the Claude
 * adapter does with the port's dispatcher (plan ldatm-author-claude-adapter §3.2). `call` returns the helper's own
 * result, so the model reads the same words either way; it throws where `callTool` would.
 */
export type ToolHost = {
  stopped?: () => boolean;
  onResult?: (name: string, result: ToolResult) => void;
  /** `args` is the refused call's input, so a host that lists the call through a dispatcher can hand it on. */
  onRefused?: (name: string, args?: Record<string, unknown>) => void | Promise<void>;
  onFault?: (name: string, err: unknown) => void;
} & (
  | { ctx: ToolContext; call?: undefined }
  | { ctx?: undefined; call: (name: string, args: Record<string, unknown>) => Promise<ToolResult> }
);

export function buildAuthorTools(host: ToolHost): Array<SdkMcpToolDefinition<any>> {
  // One server shape for every segment: the options, not the tool list, decide which names may run.
  return REGISTERED_TOOL_NAMES.map((name) => defineTool(name, host));
}

export function createAuthorServer(host: ToolHost, tools: Array<SdkMcpToolDefinition<any>> = buildAuthorTools(host)) {
  // mirror:custom-tools.md#call-a-custom-tool
  return createSdkMcpServer({
    name: AUTHOR_SERVER,
    version: "0.0.0",
    tools,
  });
}

function defineTool(name: RegisteredToolName, host: ToolHost): SdkMcpToolDefinition<any> {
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
  if (name === READ_TOOL) {
    return tool(name, description, toolShapes.read_answer, (args) => run(name, args, host), { annotations });
  }
  return tool(name, description, toolShapes[name], (args) => run(name, args, host), { annotations });
}

function annotationsFor(name: RegisteredToolName): {
  readOnlyHint: boolean;
  destructiveHint: boolean;
  idempotentHint: boolean;
} {
  // mirror:custom-tools.md#add-tool-annotations
  if (name === "lint" || name === ASK_TOOL) return { readOnlyHint: true, destructiveHint: false, idempotentHint: true };
  if (name === "observe") return { readOnlyHint: false, destructiveHint: false, idempotentHint: false };
  if (name === "act") return { readOnlyHint: false, destructiveHint: true, idempotentHint: false };
  if (name === "write_plan" || name === "stamp") return { readOnlyHint: false, destructiveHint: false, idempotentHint: true };
  // read_answer can bind the ask's answers or open the next form, and a second call for one text is another try.
  if (name === READ_TOOL) return { readOnlyHint: false, destructiveHint: false, idempotentHint: false };
  return { readOnlyHint: false, destructiveHint: false, idempotentHint: false };
}

/** What each next move of a refused reading tells the model to do (AC-FA1.4, `DR-FA1`). */
const READ_MOVES: Record<string, string> = {
  read_again: "Send one corrected reading for the same answer text.",
  paused: "The run pauses for the person. End your turn and call no other tool.",
};

function refusalAdvice(name: string, result: ToolResult): string {
  let parsed: { refused?: unknown; next?: unknown; sentence?: unknown } | undefined;
  try {
    const value = JSON.parse(result.stdout);
    if (value && typeof value === "object") parsed = value as { refused?: unknown; next?: unknown; sentence?: unknown };
  } catch {
    parsed = undefined;
  }
  if (parsed?.refused === "free_text_credential") return " Repeat the call with the field put right.";
  if (name === READ_TOOL) {
    const move = typeof parsed?.next === "string" ? READ_MOVES[parsed.next] : undefined;
    // A reading refused with no move (nothing is to be read, or the helper could not check it) is not retried.
    return move !== undefined ? ` Next: ${String(parsed?.next)}. ${move}` : " Do not send this reading again. End your turn.";
  }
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
    await host.onRefused?.(name, args);
    return {
      content: [{ type: "text", text: `${name} was not run: the run already ended. Do not call another tool.` }],
      isError: true,
    };
  }
  let result: ToolResult;
  try {
    result = host.call !== undefined ? await host.call(name, args) : await callTool(name, args, host.ctx);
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
  const advice = refusalAdvice(name, result);
  const text = failed
    ? `${name} failed: ${result.error ?? `the helper exited ${result.exit_code}`}. ${JSON.stringify({
        exit_code: result.exit_code,
        stdout: result.stdout,
        record: result.record ?? null,
      })}${advice}`
    : (result.text ?? JSON.stringify({ exit_code: result.exit_code, stdout: result.stdout, record: result.record ?? null }));
  return { content: [{ type: "text", text }], isError: failed };
}
