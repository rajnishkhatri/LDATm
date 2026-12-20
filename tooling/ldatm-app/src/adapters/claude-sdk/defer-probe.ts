/**
 * IB35: the live proof of arm C's defer round trip on the installed SDK (cas-guard step 7, the live layer).
 *
 * One real `query()` through the runner's own loop (`liveQuery`) and options (`authorOptions`), behind the real
 * matcher `mcp__ldatm__ask` and the real `askDeferGate`. Only two things are stand-ins: the `ask` tool, which
 * re-checks an in-memory answer store instead of spawning `ask-status`, and that store, keyed by
 * `canonical(input)` instead of the helper's `canonical_json` (the helper stays the only normaliser in a run).
 * No device, helper or run folder.
 *
 * The first segment must end `tool_deferred` with the ask call. The probe then binds an answer and resumes
 * the stored session as the runner does, with `dontAsk` and the same gate. Both results' turn and cost figures
 * are recorded as reported, to check the runner's assumptions.
 *
 * `--resume-prompt` picks the resume:
 * - `recall` (the default, the runner's resume since the owner approved it on 2026-12-09): `authorOptions` sets
 *   `SKIP_DEFERRED_ON_RESUME`, so Claude Code skips the paused call (mirror:claude-code-env-vars.md#variables),
 *   and the prompt is the runner's `recallPrompt`. The paused call must never reach the gate again; the model's
 *   new call with the same input must be allowed, run once, and its result must reach the model.
 * - `empty-string`, `empty-stream`, `open-stream`: the replay shapes of runs 1 to 3 (2026-12-09), kept to check
 *   later SDK releases. The probe removes `SKIP_DEFERRED_ON_RESUME`, so the paused call is replayed
 *   (mirror:claude-code-hooks.md#defer-a-tool-call-for-later), and it must reach the gate again, be allowed, run
 *   once and reach the model. Run 1's `prompt: ""` closed the call unrun; the two streams ended
 *   `tool_deferred_unavailable`.
 *
 * Run it only with the owner's approval:
 * `node dist/src/adapters/claude-sdk/defer-probe.js --model <id> [--stop-loss-usd <n>] [--resume-prompt <shape>]`.
 * The key comes from the environment the SDK already reads, never argv. Exit 0 pass, 1 fail, 2 refused.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

import {
  createSdkMcpServer,
  tool,
  type HookCallback,
  type HookJSONOutput,
  type SDKUserMessage,
  type SdkMcpToolDefinition,
} from "@anthropic-ai/claude-agent-sdk";

import { ASK_MATCHER, AUTHOR_SERVER, SKIP_DEFERRED_ON_RESUME, authorOptions, spendCap } from "./options.js";
import { liveQuery, type LoopEvent, type QueryFn } from "./stream.js";
import { recallPrompt } from "./resume.js";
import { askDeferGate } from "./tools-sdk.js";
import { toolShapes } from "../../tool-shapes.js";
import { ASK_TOOL, TOOL_DESCRIPTIONS, type AskState } from "../../tools.js";

/** A synthetic ask input in the shape the ask tool registers. */
export const PROBE_ASK_INPUT: Record<string, unknown> = {
  step_index: 1,
  trigger: "T1",
  prose_step: "E",
  proposal: "The site title row shows the My Site screen.",
  reason: "No row says My Site.",
  rows: ["site-title-button"],
  observe_path: "sources/observe-0002.xml",
};

// As the skip-switch PoC's (5 of 5 live passes): no "reply ERROR" line, which ended run 1, because a skipped call
// is closed with an error result before the recall prompt arrives.
const SYSTEM_PROMPT = [
  "You are a probe of a tool-approval round trip. You have one tool, ask.",
  "Call ask alone in your turn, with exactly the JSON input you are given, unchanged.",
  "When ask returns, reply with the value of answer_token from its result, verbatim, and nothing else.",
].join("\n");

const DEFAULT_SEGMENT_MS = 5 * 60_000;

export const RESUME_PROMPTS = ["recall", "empty-string", "empty-stream", "open-stream"] as const;
export type ResumePrompt = (typeof RESUME_PROMPTS)[number];

type PromptFor = (ended: Promise<void>) => string | AsyncIterable<SDKUserMessage>;

/** The resume's prompt for each shape. `ended` settles once the segment has its result, or stops. */
function resumePrompt(shape: ResumePrompt, deferredId: string): PromptFor {
  if (shape === "recall") return () => recallPrompt(deferredId);
  if (shape === "empty-stream") {
    return () =>
      (async function* (): AsyncGenerator<SDKUserMessage> {
        // Ends at once with no message.
      })();
  }
  if (shape === "open-stream") {
    return (ended) =>
      (async function* (): AsyncGenerator<SDKUserMessage> {
        await ended;
      })();
  }
  return () => "";
}

export interface ProbeInput {
  model: string;
  stopLossUsd: number;
  /** The SDK loop. Defaults to the runner's live loop; tests pass a stand-in. */
  query?: QueryFn;
  cwd?: string;
  segmentMs?: number;
  /** The resume's shape. Default `recall`, the runner's. */
  resumePrompt?: ResumePrompt;
}

export interface ProbeCheck {
  label: string;
  ok: boolean;
  detail: string;
}

export interface SegmentFigures {
  session_id: string;
  subtype?: string;
  stop_reason?: string | null;
  terminal_reason?: string;
  num_turns?: number;
  total_cost_usd?: number;
  error?: string;
}

export interface GateCall {
  segment: 1 | 2;
  /** The call the gate saw: in `recall`, the paused call's id must not come back in segment 2. */
  tool_use_id: string;
  decision: string;
  /** Whether the gate saw the same input the first result deferred. Set once that input is known. */
  input_matches_deferred?: boolean;
}

export interface ProbeReport {
  passed: boolean;
  checks: ProbeCheck[];
  cap_usd: number;
  /** The resume's shape: `recall` is the runner's; the others are runs 1 to 3's replay shapes. */
  resume_prompt: ResumePrompt;
  /** Whether the resume's env set `SKIP_DEFERRED_ON_RESUME`. */
  resume_skips_deferred?: boolean;
  /** `deferred_tool_use.id` from the first result. */
  deferred_tool_use_id?: string;
  first: SegmentFigures;
  second?: SegmentFigures;
  gate_calls: GateCall[];
  handler_runs: number;
}

type ResultEvent = Extract<LoopEvent, { type: "result" }>;

interface Segment {
  sessionId: string;
  result?: ResultEvent;
  error?: string;
}

/** Key order and nesting normalised, for comparing two inputs and keying the stand-in store. */
export function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (typeof value === "object" && value !== null) {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${canonical(record[key])}`)
      .join(",")}}`;
  }
  return JSON.stringify(value);
}

export function parseProbeArgs(argv: string[]): { model: string; stopLossUsd: number; resumePrompt: ResumePrompt } {
  const { values } = parseArgs({
    args: argv,
    options: { model: { type: "string" }, "stop-loss-usd": { type: "string" }, "resume-prompt": { type: "string" } },
    strict: true,
  });
  const model = values.model;
  if (typeof model !== "string" || model === "") throw new Error("usage: --model <id> [--stop-loss-usd <n>]");
  const raw = values["stop-loss-usd"];
  const stopLossUsd = raw === undefined ? 1 : Number(raw);
  if (!Number.isFinite(stopLossUsd) || !(stopLossUsd > 0)) throw new Error("--stop-loss-usd must be a number above 0");
  const shape = values["resume-prompt"] ?? "recall";
  if (!RESUME_PROMPTS.includes(shape as ResumePrompt)) throw new Error(`--resume-prompt must be one of ${RESUME_PROMPTS.join(", ")}`);
  return { model, stopLossUsd, resumePrompt: shape as ResumePrompt };
}

export async function runDeferProbe(input: ProbeInput): Promise<ProbeReport> {
  const query = input.query ?? liveQuery;
  const shape = input.resumePrompt ?? "recall";
  const cap = spendCap(input.stopLossUsd);
  const nonce = `probe-${crypto.randomBytes(8).toString("hex")}`;
  const answered = new Set<string>();
  const gateCalls: Array<GateCall & { key: string }> = [];
  let segmentNo: 1 | 2 = 1;
  let handlerRuns = 0;

  const readAsk = async (toolInput: Record<string, unknown>): Promise<AskState> =>
    answered.has(canonical(toolInput)) ? { status: "answered" } : { status: "unasked" };
  const realGate = askDeferGate(readAsk);
  // Records each decision of the real gate; a throw propagates, so onFailure "block" still blocks.
  const recordedGate: HookCallback = async (hookInput, toolUseId, hookOptions) => {
    const out = await realGate(hookInput, toolUseId, hookOptions);
    if (hookInput.hook_event_name === "PreToolUse" && hookInput.tool_name === ASK_MATCHER) {
      gateCalls.push({
        segment: segmentNo,
        tool_use_id: toolUseId ?? hookInput.tool_use_id,
        decision: decisionOf(out),
        key: canonical(hookInput.tool_input),
      });
    }
    return out;
  };
  const askTool = standInAsk(answered, nonce, () => {
    handlerRuns += 1;
  });
  const tools: Array<SdkMcpToolDefinition<any>> = [askTool];
  const cwd = input.cwd ?? fs.mkdtempSync(path.join(os.tmpdir(), "ldatm-defer-probe-"));
  const base = {
    model: input.model,
    cwd,
    stopLossUsd: input.stopLossUsd,
    systemPrompt: SYSTEM_PROMPT,
    // mirror:custom-tools.md#call-a-custom-tool
    mcpServers: { [AUTHOR_SERVER]: createSdkMcpServer({ name: AUTHOR_SERVER, version: "0.0.0", tools }) },
    askGate: recordedGate,
  };
  const segmentMs = input.segmentMs ?? DEFAULT_SEGMENT_MS;
  const checks: ProbeCheck[] = [];
  const check = (label: string, ok: boolean, detail: string): void => {
    checks.push({ label, ok, detail });
  };

  const firstAbort = new AbortController();
  const firstPrompt = `Call ask with this input:\n${JSON.stringify(PROBE_ASK_INPUT)}`;
  const first = await runSegment(query, () => firstPrompt,
    authorOptions({ ...base, abortController: firstAbort }), tools, firstAbort, segmentMs);
  const deferred = first.result?.deferred_tool_use;
  const deferredKey = deferred ? canonical(deferred.input) : undefined;
  const firstDeferred = first.result?.subtype === "success"
    && (first.result.stop_reason === "tool_deferred" || first.result.terminal_reason === "tool_deferred");
  check("first-deferred", firstDeferred, describe(first));
  check("deferred-names-ask", deferred?.name === ASK_MATCHER, `deferred_tool_use.name ${String(deferred?.name)}`);
  const lastFirst = [...gateCalls].reverse().find((call) => call.segment === 1);
  check("deferred-input-gated", lastFirst?.decision === "defer" && lastFirst.key === deferredKey,
    `the gate's last decision ${String(lastFirst?.decision)}; same input as deferred: ${String(lastFirst?.key === deferredKey)}`);
  check("no-run-before-answer", handlerRuns === 0, `handler runs before an answer: ${handlerRuns}`);

  let skipsDeferred: boolean | undefined;
  const report = (second?: Segment): ProbeReport => ({
    passed: checks.every((item) => item.ok),
    checks,
    cap_usd: cap,
    resume_prompt: shape,
    ...(skipsDeferred !== undefined ? { resume_skips_deferred: skipsDeferred } : {}),
    ...(deferred !== undefined ? { deferred_tool_use_id: deferred.id } : {}),
    first: figures(first),
    ...(second ? { second: figures(second) } : {}),
    gate_calls: gateCalls.map(({ key, ...call }) => ({
      ...call,
      ...(deferredKey !== undefined ? { input_matches_deferred: key === deferredKey } : {}),
    })),
    handler_runs: handlerRuns,
  });
  const resumeLabels = [
    "same-session",
    ...(shape === "recall" ? ["skip-in-env", "deferred-call-skipped"] : []),
    "resume-gate-allows",
    "handler-once",
    "model-got-result",
    "under-cap",
  ];
  const notReached = "not reached: the first segment left no deferred ask call to resume";
  if (!firstDeferred || deferred === undefined || deferredKey === undefined || first.sessionId === "") {
    for (const label of resumeLabels) check(label, false, notReached);
    return report();
  }

  // A person's answer, bound to the exact input the gate deferred. Then resume as the shape says.
  answered.add(deferredKey);
  segmentNo = 2;
  const firstResult = first.result as ResultEvent;
  const secondAbort = new AbortController();
  let resumeOptions;
  try {
    resumeOptions = authorOptions({
      ...base,
      abortController: secondAbort,
      resume: { sessionId: first.sessionId, spentUsd: firstResult.total_cost_usd, turns: firstResult.num_turns },
    });
  } catch (err) {
    for (const label of resumeLabels) check(label, false, `no resume: ${err instanceof Error ? err.message : String(err)}`);
    return report();
  }
  if (shape !== "recall") {
    // The replay shapes reproduce runs 1 to 3, which had no skip switch.
    const { [SKIP_DEFERRED_ON_RESUME]: _skip, ...env } = resumeOptions.env ?? {};
    resumeOptions = { ...resumeOptions, env };
  }
  skipsDeferred = resumeOptions.env?.[SKIP_DEFERRED_ON_RESUME] === "1";
  const second = await runSegment(query, resumePrompt(shape, deferred.id), resumeOptions, tools, secondAbort, segmentMs);
  const resumedSession = second.result?.session_id ?? second.sessionId;
  check("same-session", resumedSession === first.sessionId, `resumed ${resumedSession}, stored ${first.sessionId}`);
  const resumed = gateCalls.filter((call) => call.segment === 2);
  const seen = resumed.map((call) => `${call.tool_use_id === deferred.id ? "paused-id" : "new-id"}:${call.decision}`).join(", ") || "none";
  if (shape === "recall") {
    check("skip-in-env", skipsDeferred, `${SKIP_DEFERRED_ON_RESUME} in the resume's env: ${String(skipsDeferred)}`);
    check("deferred-call-skipped", !resumed.some((call) => call.tool_use_id === deferred.id), `segment 2 gate calls: ${seen}`);
  }
  // recall: a new call with the paused call's input; a replay shape: the paused call itself, or a repeat.
  const allowed = resumed.some((call) => call.decision === "allow" && call.key === deferredKey
    && (shape !== "recall" || call.tool_use_id !== deferred.id));
  check("resume-gate-allows", allowed, `segment 2 gate calls: ${seen}`);
  check("handler-once", handlerRuns === 1, `handler runs with a bound answer: ${handlerRuns}`);
  const text = second.result?.subtype === "success" ? (second.result.result ?? "") : "";
  const stillDeferred = second.result?.stop_reason === "tool_deferred" || second.result?.terminal_reason === "tool_deferred";
  check("model-got-result", second.result?.subtype === "success" && !stillDeferred && text.includes(nonce), describe(second));
  // Whichever way a resumed result reports cost, the sum is an upper bound on what the two segments spent.
  const spent = firstResult.total_cost_usd + (second.result?.total_cost_usd ?? Number.POSITIVE_INFINITY);
  check("under-cap", spent <= cap, `first ${firstResult.total_cost_usd} + second ${String(second.result?.total_cost_usd)} against ${cap}`);
  return report(second);
}

/** The stand-in `ask`: the real name, description, shape and annotations, over the in-memory store. */
function standInAsk(answered: Set<string>, nonce: string, ran: () => void): SdkMcpToolDefinition<any> {
  return tool(
    ASK_TOOL,
    TOOL_DESCRIPTIONS.ask,
    toolShapes.ask,
    async (args) => {
      try {
        // As the real handler does: return only an answer bound to this exact input.
        if (!answered.has(canonical(args))) {
          return {
            content: [{ type: "text" as const, text: "ask: no bound answer for this exact input. Call ask alone in a turn and wait." }],
            isError: true,
          };
        }
        ran();
        return {
          content: [{ type: "text" as const, text: JSON.stringify({ status: "answered", choice: "A", ask_id: "ask-probe", answer_token: nonce }) }],
        };
      } catch (err) {
        return { content: [{ type: "text" as const, text: `ask: ${err instanceof Error ? err.message : "failed"}` }], isError: true };
      }
    },
    // mirror:custom-tools.md#add-tool-annotations
    { annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true } },
  );
}

async function runSegment(
  query: QueryFn,
  promptFor: PromptFor,
  options: ReturnType<typeof authorOptions>,
  tools: ReadonlyArray<SdkMcpToolDefinition<any>>,
  abort: AbortController,
  segmentMs: number,
): Promise<Segment> {
  const segment: Segment = { sessionId: "" };
  let end = (): void => undefined;
  const ended = new Promise<void>((resolve) => {
    end = resolve;
  });
  const timer = setTimeout(() => abort.abort(), segmentMs);
  timer.unref();
  try {
    for await (const event of query({ prompt: promptFor(ended), options, tools })) {
      if (event.type === "session") {
        segment.sessionId = event.session_id;
      } else if (event.type === "result") {
        segment.result = event;
        // An open input stream ends once the segment has its result, so the session can close.
        end();
      }
    }
  } catch (err) {
    // mirror:agent-loop.md#handle-the-result: a single-shot query() throws after an error result.
    segment.error = err instanceof Error ? err.message : String(err);
  } finally {
    end();
    clearTimeout(timer);
  }
  if (segment.sessionId === "" && segment.result) segment.sessionId = segment.result.session_id;
  return segment;
}

function decisionOf(out: HookJSONOutput): string {
  if (!("hookSpecificOutput" in out)) return "none";
  const specific = out.hookSpecificOutput;
  return specific?.hookEventName === "PreToolUse" ? (specific.permissionDecision ?? "none") : "none";
}

function figures(segment: Segment): SegmentFigures {
  const result = segment.result;
  return {
    session_id: segment.sessionId,
    ...(result ? { subtype: result.subtype, stop_reason: result.stop_reason } : {}),
    ...(result?.terminal_reason !== undefined ? { terminal_reason: result.terminal_reason } : {}),
    ...(result ? { num_turns: result.num_turns, total_cost_usd: result.total_cost_usd } : {}),
    ...(segment.error !== undefined ? { error: segment.error } : {}),
  };
}

function describe(segment: Segment): string {
  if (segment.error !== undefined) return `threw: ${segment.error}`;
  const result = segment.result;
  if (!result) return "no result";
  return `${result.subtype}, stop_reason ${String(result.stop_reason)}, terminal_reason ${String(result.terminal_reason)}`;
}

/** Compare real paths: node runs a symlinked entry from its real path, and argv[1] keeps the link. */
function invokedDirectly(): boolean {
  const entry = process.argv[1];
  if (entry === undefined) return false;
  try {
    return fs.realpathSync(entry) === fs.realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
}

if (invokedDirectly()) {
  let args: ReturnType<typeof parseProbeArgs> | undefined;
  try {
    args = parseProbeArgs(process.argv.slice(2));
  } catch (err) {
    console.error(err instanceof Error ? err.message : "defer-probe: bad arguments");
    process.exit(2);
  }
  const report = await runDeferProbe(args);
  console.log(JSON.stringify(report, null, 2));
  process.exit(report.passed ? 0 : 1);
}
