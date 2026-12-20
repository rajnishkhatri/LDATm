import {
  createSdkMcpServer,
  tool,
  type HookCallback,
  type SdkMcpToolDefinition,
  type SyncHookJSONOutput,
} from "@anthropic-ai/claude-agent-sdk";

import { AUTHOR_SERVER } from "./options.js";
import { askSchemaFor, toolShapes } from "../../tool-shapes.js";
import { toolResultText } from "../../tool-text.js";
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
  // The words are the shared function's, so the same helper result reads the same on every model loop (AC-LL5.6).
  const { text, failed } = toolResultText(name, result);
  return { content: [{ type: "text", text }], isError: failed };
}
