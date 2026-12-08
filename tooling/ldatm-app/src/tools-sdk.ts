import { createSdkMcpServer, tool, type SdkMcpToolDefinition } from "@anthropic-ai/claude-agent-sdk";
import { z } from "zod";

import { AUTHOR_SERVER } from "./options.js";
import { callTool, TOOL_DESCRIPTIONS, TOOL_NAMES, type ToolContext, type ToolResult } from "./tools.js";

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
};

/** Strict copies of the tool inputs. A field outside plan §3 fails safeParse. */
export const authorSchemas = {
  observe: z.object({ step_index: z.number().int().nonnegative() }).strict(),
  act: z
    .object({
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
    })
    .strict(),
  write_plan: z.object({ steps: z.array(z.object(stepShape).strict()) }).strict(),
  stamp: z.object({}).strict(),
  lint: z.object({}).strict(),
  finalize: z.object({}).strict(),
};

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
    return tool(name, description, { step_index: z.number().int().nonnegative() }, (args) => run(name, args, host), {
      annotations,
    });
  }
  if (name === "act") {
    return tool(
      name,
      description,
      {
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
      },
      (args) => run(name, args, host),
      { annotations },
    );
  }
  if (name === "write_plan") {
    return tool(name, description, { steps: z.array(z.object(stepShape).strict()) }, (args) => run(name, args, host), {
      annotations,
    });
  }
  return tool(name, description, {}, (args) => run(name, args, host), { annotations });
}

function annotationsFor(name: (typeof TOOL_NAMES)[number]): {
  readOnlyHint: boolean;
  destructiveHint: boolean;
  idempotentHint: boolean;
} {
  // mirror:custom-tools.md#add-tool-annotations
  if (name === "lint") return { readOnlyHint: true, destructiveHint: false, idempotentHint: true };
  if (name === "observe") return { readOnlyHint: false, destructiveHint: false, idempotentHint: false };
  if (name === "act") return { readOnlyHint: false, destructiveHint: true, idempotentHint: false };
  if (name === "write_plan" || name === "stamp") return { readOnlyHint: false, destructiveHint: false, idempotentHint: true };
  return { readOnlyHint: false, destructiveHint: false, idempotentHint: false };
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
  const text = failed
    ? `${name} failed: ${result.error ?? `the helper exited ${result.exit_code}`}. ${JSON.stringify({
        exit_code: result.exit_code,
        stdout: result.stdout,
        record: result.record ?? null,
      })} Try a different candidate, or stop; do not repeat this refused call.`
    : JSON.stringify({ exit_code: result.exit_code, stdout: result.stdout, record: result.record ?? null });
  return { content: [{ type: "text", text }], isError: failed };
}
