import { execFile as execFileCb } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { fileURLToPath } from "node:url";
import { query, type Options, type SDKMessage, type SDKResultMessage, type SDKUserMessage, type SdkMcpToolDefinition } from "@anthropic-ai/claude-agent-sdk";

import { apiErrorLine, apiErrorText, classifyApiError } from "./api-error.js";
import { readBinding, repositoryRoot } from "./binding.js";
import { INTAKE_CWD, runIntake, type IntakeRun } from "./intake-agent.js";
import { INTAKE_REPORT_FILE, intakeUsage } from "./intake-report.js";
import { decide } from "./gate.js";
import { traceHelpers } from "./helper-trace.js";
import { APP_LABEL, writeFailure, type FailureAuthor } from "./meta.js";
import { ASK_MATCHER, AUTHOR_SERVER, TURN_CAP, authorOptions, readOptions, spendCap } from "./options.js";
import { writeSessionRecord } from "./session-record.js";
import { transcriptSpend } from "./transcript-spend.js";
import { terminalReason, type TerminalPrefix } from "./terminal.js";
import { askDeferGate, buildAuthorTools, createAuthorServer, type ToolHost } from "./tools-sdk.js";
import { readAskState, spawnHelper, type ExecFileFn, type FixtureAct, type FixturePlan, type ToolContext } from "./tools.js";
import { userPrompt, type PromptIntake } from "./user-prompt.js";
import type { LoopRun } from "./ports/stage.js";
import type { RunEnding } from "./wire/reasons.js";

export type ResultSubtype = SDKResultMessage["subtype"];

/** A tool call the gate deferred: `deferred_tool_use` on the result (mirror:typescript.md, `SDKResultMessage`). */
export interface DeferredToolUse {
  id: string;
  name: string;
  input: Record<string, unknown>;
}

/**
 * The exit code of a paused run: neither authored nor failed, waiting for a person (AC-IB4.1). It is the
 * helper's `PAUSED_EXIT` too, so a launcher reads one code for both.
 */
export const PAUSED_EXIT = 5;

/** The deferred ask input, written byte for byte as the proposal `ask-open` reads and hashes. */
const DEFERRED_INPUT_FILE = "deferred-tool-use.json";

/** What the runner reads from the SDK stream. Tool results reach the runner through the tool host, never here. */
export type LoopEvent =
  | { type: "session"; session_id: string }
  /** One model turn: an assistant message id not seen before. Counted only when no result event comes. */
  | { type: "step"; session_id: string }
  | {
      type: "result";
      subtype: ResultSubtype;
      session_id: string;
      num_turns: number;
      total_cost_usd: number;
      is_error?: boolean;
      stop_reason?: string | null;
      terminal_reason?: string;
      deferred_tool_use?: DeferredToolUse;
      result?: string;
      errors?: string[];
      /** The last assistant message's `error`, such as `billing_error` (mirror:typescript.md, `SDKAssistantMessage`). */
      api_error?: string;
      /** That message's text, where Claude Code puts the API's own error message (`api-error.ts`). */
      api_error_text?: string;
    };

export interface QueryInput {
  /** A string, or a message stream (mirror:streaming-vs-single-mode.md). IB35 probes which resumes a deferred call. */
  prompt: string | AsyncIterable<SDKUserMessage>;
  options: Options;
  /** The tool definitions the in-process server holds, so a scripted query can call the real handlers. */
  tools: ReadonlyArray<SdkMcpToolDefinition<any>>;
}

export type QueryFn = (input: QueryInput) => AsyncIterable<LoopEvent>;

/** Start the wall-clock timer and return its cancel. */
export type TimerFn = (fire: () => void, ms: number) => () => void;

export interface AuthorArgs {
  runDir: string;
  subjectsRoot: string;
  model: string;
  /** Operator path. Absent on a live run. */
  fixtureSource?: string;
  /** Arm C: resume a run that paused on an ask, once a person's answer is bound to it. */
  resume?: boolean;
  /** ADR 0026: false (`--no-intake`) starts the author with no earlier-runs list and makes no intake call. */
  intake?: boolean;
  /** ADR 0028, rule 6: the loop `--loop` names. Absent means the composition root's default, `claude-sdk`. */
  loop?: string;
  /** ADR 0028, rule 12: the script the scripted loop plays. Only `--loop scripted` reads it. */
  script?: string;
}

export interface RunPorts {
  execFile?: ExecFileFn;
  allowlistPath?: string;
  appDir?: string;
  now?: () => number;
  query?: QueryFn;
  timer?: TimerFn;
  log?: (line: string) => void;
  /** The session's total cost when the query gave no result event. */
  transcriptSpend?: (sessionId: string, floor: number) => Promise<number | null>;
}

type Ending =
  | { kind: "authored" }
  | { kind: "terminal"; prefix: TerminalPrefix; reason: string }
  | { kind: "max_turns"; turns: number }
  | { kind: "stop_loss_usd"; spent: number }
  | { kind: "stop_loss_minutes"; minutes: number }
  | { kind: "ended_without_finalize" }
  | { kind: "runner_error"; className: string }
  /** AC-AP2.1: the API refused on a usage limit or on the account. `line` is the SDK's code and the API's own text. */
  | { kind: "api_stop"; fault: "usage_limit" | "auth"; line: string }
  | { kind: "deferred"; deferred: DeferredToolUse }
  | { kind: "paused_review" }
  | { kind: "paused_unavailable" };

/** What a resumed segment carries from the segments before it. */
interface Prior {
  sessionId: string;
  openId: string;
  /** `deferred_tool_use.id` from `pause-state.json`: the paused ask call the resume prompt names. */
  deferredId: string;
  spentUsd: number;
  turns: number;
  activeMs: number;
  toolCalls: Array<{ name: string; exit_code: number }>;
}

type RunIntake = ToolContext["intake"] &
  PromptIntake & {
    test_source?: { path?: unknown };
    policies?: { stop_loss_usd?: unknown; stop_loss_minutes?: unknown };
    target?: { platform?: unknown; build?: { bundle_id?: unknown } | null };
  };

/** setTimeout fires at once above this many milliseconds, so the limit is clamped to it. */
const MAX_TIMER_MS = 2 ** 31 - 1;

export function parseAuthorArgs(argv: string[]): AuthorArgs {
  const { values } = parseArgs({
    args: argv,
    options: {
      "run-dir": { type: "string" },
      "subjects-root": { type: "string" },
      model: { type: "string" },
      "fixture-source": { type: "string" },
      resume: { type: "boolean" },
      "no-intake": { type: "boolean" },
      loop: { type: "string" },
      script: { type: "string" },
    },
    strict: true,
  });
  const runDir = values["run-dir"];
  const subjectsRoot = values["subjects-root"];
  const model = values.model;
  if (typeof runDir !== "string" || typeof subjectsRoot !== "string" || typeof model !== "string") {
    throw new Error("usage: --run-dir <dir> --subjects-root <dir> --model <id> [--fixture-source <path> | --resume] [--no-intake] [--loop <name>] [--script <file>]");
  }
  const parsed: AuthorArgs = { runDir, subjectsRoot, model };
  if (values["no-intake"] === true) parsed.intake = false;
  if (typeof values.loop === "string") parsed.loop = values.loop;
  if (typeof values.script === "string") parsed.script = values.script;
  const fixtureSource = values["fixture-source"];
  if (typeof fixtureSource === "string") parsed.fixtureSource = fixtureSource;
  if (values.resume === true) {
    // A fixture run has no device to rebuild, and its gate refuses a folder that already holds Author output.
    if (parsed.fixtureSource !== undefined) throw new Error("--resume does not take --fixture-source: a fixture run has no device to rebuild");
    parsed.resume = true;
  }
  return parsed;
}

/**
 * One Author run. A throw from here means no model call was made (exit 2).
 * Once the loop has started, every fault is mapped to an exit code instead.
 */
export async function runAuthor(args: AuthorArgs, ports: RunPorts = {}): Promise<number> {
  return (await runAuthorEnded(args, ports)).exit;
}

/**
 * The second entry (spec ldatm-author-port, plan §2.1): the same run, with its ending and its usage beside the exit
 * code, for the author stage function. `admit` is called once the gate has passed and before anything else; the run
 * goes on only when it returns true. The runner's own `Ending` is a `RunEnding`, so a kind added to one and not the
 * other doesn't compile.
 */
export async function runAuthorEnded(args: AuthorArgs, ports: RunPorts = {}, admit?: () => Promise<boolean>): Promise<LoopRun> {
  const ended = (exit: number, ending: RunEnding, usage: LoopRun["usage"] = { turns: 0, usd: 0, tool_calls: 0 }): LoopRun => ({ exit, ending, usage });
  const log = ports.log ?? ((line: string) => console.error(line));
  const appDir = ports.appDir ?? appDirFromHere();
  const binding = readBinding(appDir);
  const exec = ports.execFile ?? defaultExecFile;
  const root = repositoryRoot(appDir);
  const gate = await decide({
    runDir: args.runDir,
    subjectsRoot: args.subjectsRoot,
    allowlistPath: ports.allowlistPath ?? path.join(root, ".ldatm", "subjects-allowlist.txt"),
    pythonCmd: binding.python_cmd,
    helpersDir: binding.helpers_dir,
    execFile: exec,
    contractPath: path.join(binding.helpers_dir, "schemas", "stage-contract.json"),
    ...(args.fixtureSource !== undefined ? { fixtureSource: args.fixtureSource } : {}),
  });
  if (gate.decision === "refuse") {
    log(`refused before any model call: ${gate.reason}`);
    return ended(2, { kind: "gate_refused" });
  }
  if (admit !== undefined && !(await admit())) return ended(2, { kind: "gate_refused" });

  const intake = JSON.parse(fs.readFileSync(path.join(args.runDir, "intake.json"), "utf8")) as RunIntake;
  const stopLossUsd = intake.policies?.stop_loss_usd;
  const stopLossMinutes = intake.policies?.stop_loss_minutes;
  if (typeof stopLossUsd !== "number" || typeof stopLossMinutes !== "number") {
    throw new Error("intake policies.stop_loss_usd and stop_loss_minutes must be numbers");
  }
  const prosePath = intake.test_source?.path;
  if (typeof prosePath !== "string" || prosePath === "") {
    throw new Error("intake test_source.path is missing");
  }
  // ADR 0026, AC-26.7: the intake agent's spend and time come off the run's stop-loss, on every segment. A resume
  // reads them from the report the first segment wrote; the first segment updates them once intake has run.
  let used = intakeUsage(args.runDir);
  const fullCap = spendCap(stopLossUsd);
  const fullLimitMs = Math.min(Math.max((stopLossMinutes + 2) * 60_000, 0), MAX_TIMER_MS);
  let cap = fullCap - used.spentUsd;
  let limitMs = fullLimitMs - used.activeMs;
  const abort = new AbortController();
  // The gate has passed, so the run folder is the run's own: from here each helper call is also logged there.
  const ctx = toolContext(args, binding, traceHelpers(exec, args.runDir), intake, abort.signal, gate.fixtureSource, gate.fixtureSha256);
  let prior: Prior | undefined;
  if (args.resume === true) {
    const ready = await prepareResume(ctx, cap, limitMs, log, { model: args.model, stopLossUsd, otherSpendUsd: used.spentUsd, ports });
    if ("exit" in ready) return ended(ready.exit, resumeEnding(ready.exit, args.runDir));
    prior = ready.prior;
  }
  const pinned = await spawnHelper("author_observe_act.py", "python", ["start-record", "--run-dir", args.runDir], ctx);
  if (pinned.code !== 0) {
    writeFailure(args.runDir, "start_record_unavailable", { agent: APP_LABEL, model: args.model });
    log("start record unavailable; the run ended before a model call");
    return ended(3, { kind: "terminal", reason: "start_record_unavailable" });
  }
  // The gate has already realpath-checked test_source.path inside the subjects root. A resume skips the
  // paused call (`SKIP_DEFERRED_ON_RESUME`, set by authorOptions) and sends the fixed recall prompt, so the
  // model calls ask again and the gate checks that new call against the bound answer.
  let earlier: IntakeRun | null = null;
  if (!prior && args.intake !== false) {
    earlier = await runIntake({
      runDir: args.runDir,
      outFile: path.join(args.runDir, INTAKE_REPORT_FILE),
      cwd: path.join(args.runDir, INTAKE_CWD),
      testPath: prosePath,
      prose: fs.readFileSync(prosePath, "utf8"),
      platform: typeof intake.target?.platform === "string" ? intake.target.platform : null,
      appId: typeof intake.target?.build?.bundle_id === "string" ? intake.target.build.bundle_id : null,
      model: args.model,
      query: ports.query ?? liveQuery,
      ...(ports.now !== undefined ? { now: ports.now } : {}),
      ...(ports.timer !== undefined ? { timer: ports.timer } : {}),
      transcriptSpend: ports.transcriptSpend ?? transcriptSpend,
      log,
    });
    log(`intake: ${earlier.outcome}${earlier.reason ? ` (${earlier.reason})` : ""}; ${earlier.candidates.length} candidates, ${earlier.earlier_answers.length} earlier answers, cost ${earlier.cost_usd.toFixed(2)} USD`);
    // AC-AP2.2 (amends AC-26.6): after a usage-limit or auth fault the author would meet the same fault on its first call.
    if (earlier.api_fault !== undefined) {
      writeFailure(args.runDir, apiStopReason(earlier.api_fault.class, earlier.api_fault.line), { agent: APP_LABEL, model: args.model });
      log(`the intake agent ended on an API ${earlier.api_fault.class === "usage_limit" ? "usage limit" : "account fault"}; the author was not started`);
      return ended(INFRA_STOP_EXIT, { kind: "api_stop", fault: earlier.api_fault.class });
    }
    used = intakeUsage(args.runDir);
    cap = fullCap - used.spentUsd;
    limitMs = fullLimitMs - used.activeMs;
    if (!(cap > 0) || !(limitMs > 0)) {
      writeFailure(args.runDir, `stop_loss_usd: intake left no budget (${used.spentUsd} of ${fullCap})`, { agent: APP_LABEL, model: args.model });
      log("the intake agent used up the run's stop-loss; the author was not started");
      return ended(3, { kind: "stop_loss_usd" });
    }
  }
  const prompt = prior ? recallPrompt(prior.deferredId) : userPrompt(intake, fs.readFileSync(prosePath, "utf8"), earlier);
  const systemPrompt = fs.readFileSync(promptPath(), "utf8");

  const now = ports.now ?? Date.now;
  const started = now();
  const toolCalls: Array<{ name: string; exit_code: number }> = [];
  const fixtureActs: FixtureAct[] = [];
  const fixturePlans: FixturePlan[] = [];
  // What the earlier segments used stands until this one adds to it.
  const captured = { sessionId: "", turns: prior?.turns ?? 0, spend: prior?.spentUsd ?? 0 };
  let sawResult = false;
  const state: { ending?: Ending; sawFinalize: boolean } = { sawFinalize: false };

  // The first ending wins. Every ending that is not the SDK's own result aborts the query,
  // which also kills a helper that is still running (AC-AA5.1, AC-AA6.3).
  const stop = (ending: Ending): void => {
    if (state.ending) return;
    state.ending = ending;
    abort.abort();
  };

  const host: ToolHost = {
    ctx,
    stopped: () => state.ending !== undefined,
    onResult: (name, result) => {
      toolCalls.push({ name, exit_code: result.exit_code });
      if (result.fixtureAct) fixtureActs.push(result.fixtureAct);
      if (result.fixturePlan) fixturePlans.push(result.fixturePlan);
      if (name === "finalize" && result.exit_code === 0) state.sawFinalize = true;
      // AC-IB6.7: the run ends paused for review; the helper serves and applies the decision, never the model.
      if (name === "finalize" && result.exit_code === PAUSED_EXIT && helperResult(result.stdout) === "awaiting_review") {
        log(`paused for a person's review: ${String(parseObject(result.stdout)?.url)}`);
        stop({ kind: "paused_review" });
        return;
      }
      const reasonInMeta = metaReason(args.runDir);
      const prefix = terminalReason(name, result.exit_code, result.stdout, reasonInMeta);
      if (prefix) stop({ kind: "terminal", prefix, reason: copiedReason(prefix, result.stdout, reasonInMeta) });
    },
    // A call made after the run ended is refused without a spawn; it is still in the ordered list.
    onRefused: (name) => {
      toolCalls.push({ name, exit_code: 2 });
    },
    // A handler that throws could not run its helper: a runner fault, plan §4.
    onFault: (name, err) => {
      toolCalls.push({ name, exit_code: 1 });
      stop({ kind: "runner_error", className: errorClass(err) });
    },
  };
  const tools = buildAuthorTools(host);
  const options = authorOptions({
    model: args.model,
    cwd: args.runDir,
    stopLossUsd,
    systemPrompt,
    abortController: abort,
    mcpServers: { [AUTHOR_SERVER]: createAuthorServer(host, tools) },
    askGate: askDeferGate((input) => readAskState(input, host.ctx)),
    otherSpendUsd: used.spentUsd,
    ...(prior ? { resume: { sessionId: prior.sessionId, spentUsd: prior.spentUsd, turns: prior.turns } } : {}),
  });

  // Paused time is never on this clock: it runs only while a segment runs, less the active time already used.
  const priorMs = prior?.activeMs ?? 0;
  const cancelTimer = (ports.timer ?? realTimer)(() => {
    stop({ kind: "stop_loss_minutes", minutes: Math.floor((priorMs + now() - started) / 60_000) });
  }, limitMs - priorMs);

  let failed = false;
  let thrown: unknown;
  try {
    const events = (ports.query ?? liveQuery)({ prompt, options, tools });
    for await (const event of events) {
      captured.sessionId = event.session_id;
      if (event.type === "session") continue;
      if (event.type === "step") {
        captured.turns += 1;
        continue;
      }
      sawResult = true;
      if (event.api_error !== undefined) log(`the SDK reported an API error: ${apiErrorLine(event)}`);
      // Record the result's figures first, whatever ended the run. A resumed session's cost "continues from
      // the total its transcript saved" (sdk.d.ts, total_cost_usd), so the recorded spend never goes back.
      captured.turns = (prior?.turns ?? 0) + event.num_turns;
      captured.spend = Math.max(event.total_cost_usd, prior?.spentUsd ?? 0);
      if (!state.ending) state.ending = classifyResult(event);
    }
  } catch (err) {
    // After an abort the SDK rejects the iteration; the ending that aborted it stands.
    if (!state.ending) {
      failed = true;
      thrown = err;
    }
  } finally {
    cancelTimer();
  }

  // AC-AA9.1: an ending that aborts the query gets no result event, so its turns are the steps counted above and
  // its cost is the transcript's total. With neither, the record says this segment's spend is missing.
  let spendMissing = false;
  if (!sawResult && captured.sessionId !== "") {
    const total = await (ports.transcriptSpend ?? transcriptSpend)(captured.sessionId, captured.spend);
    if (total === null) spendMissing = true;
    else captured.spend = Math.max(total, captured.spend);
  }

  // finalize exit 0 has set `status: authored`, which no later write changes, so the run is authored.
  let ending: Ending = state.sawFinalize
    ? { kind: "authored" }
    : (state.ending ?? (failed ? { kind: "runner_error", className: errorClass(thrown) } : { kind: "ended_without_finalize" }));
  const sessionId = captured.sessionId !== "" ? captured.sessionId : (prior?.sessionId ?? "");
  if (ending.kind === "deferred") {
    ending = await openAsk(ending.deferred, ctx, { sessionId, spend: captured.spend, turns: captured.turns }, log);
  } else if (ending.kind === "paused_unavailable" && prior) {
    ending = await repause(prior, ctx, { sessionId, spend: captured.spend, turns: captured.turns }, log);
  }

  let code = exitCode(ending);
  try {
    writeEndingMeta(args.runDir, ending, cap, { agent: APP_LABEL, model: args.model });
  } catch (err) {
    log(`author-meta.json was not updated: ${err instanceof Error ? err.message : "write failed"}`);
    code = 1;
  }
  try {
    writeSessionRecord(args.runDir, {
      session_id: sessionId,
      model_id: args.model,
      turn_count: captured.turns,
      spend_usd: captured.spend,
      ...(spendMissing ? { spend_missing: true } : {}),
      ended_by: endedBy(ending),
      active_s: (priorMs + now() - started) / 1000,
      tool_calls: [...(prior?.toolCalls ?? []), ...toolCalls],
      ...(args.fixtureSource !== undefined ? { fixture_acts: fixtureActs, fixture_plans: fixturePlans } : {}),
    });
  } catch (err) {
    log(`agent-session.json was not written: ${err instanceof Error ? err.message : "write failed"}`);
    code = 1;
  }
  const usage = {
    turns: Math.max(0, captured.turns - (prior?.turns ?? 0)),
    usd: Math.max(0, captured.spend - (prior?.spentUsd ?? 0)),
    tool_calls: toolCalls.length,
  };
  // A record that could not be written turns the exit into 1, a runner fault, whatever the loop's own ending.
  return ended(code, code === exitCode(ending) ? ending : { kind: "runner_error", className: "record_write" }, usage);
}

/** A resume that ended before its device segment, read from its exit code and from what the helpers wrote. */
function resumeEnding(exit: number, runDir: string): RunEnding {
  if (exit === PAUSED_EXIT) {
    const review = readObject(path.join(runDir, "pause-state.json")) === null && readObject(path.join(runDir, "author-meta.json"))?.status === "awaiting_review";
    return review ? { kind: "paused_review" } : { kind: "still_paused" };
  }
  // A person's stop, or a cap already spent: the helper or the runner stored the reason.
  if (exit === 3) return { kind: "terminal", reason: metaReason(runDir) ?? "" };
  if (exit === 1) return { kind: "runner_error", className: "pause" };
  return { kind: "gate_refused" };
}

function classifyResult(event: Extract<LoopEvent, { type: "result" }>): Ending {
  // The deferred tool is missing in the resumed session: the run stays paused, never success (policy row).
  if (event.stop_reason === "tool_deferred_unavailable" || event.terminal_reason === "tool_deferred_unavailable") {
    return { kind: "paused_unavailable" };
  }
  // AC-AP2.1, DR-AP1: a usage limit or an account fault ends the run, whatever the subtype; every other code ends as today.
  const stopped = apiStop(event);
  if (stopped) return stopped;
  switch (event.subtype) {
    case "success":
      if (event.is_error) return { kind: "runner_error", className: event.api_error === undefined ? "SDKResult" : `SDKResult (${apiErrorLine(event)})` };
      if (event.stop_reason === "tool_deferred" || event.terminal_reason === "tool_deferred") {
        return event.deferred_tool_use ? { kind: "deferred", deferred: event.deferred_tool_use } : { kind: "runner_error", className: "tool_deferred" };
      }
      if (event.stop_reason === "refusal") return { kind: "runner_error", className: "refusal" };
      // A finalize that exited 0 is checked by the caller; a success without one ended without finalize.
      return { kind: "ended_without_finalize" };
    case "error_max_turns":
      return { kind: "max_turns", turns: event.num_turns };
    case "error_max_budget_usd":
      return { kind: "stop_loss_usd", spent: event.total_cost_usd };
    case "error_during_execution":
      return { kind: "runner_error", className: "error_during_execution" };
    case "error_max_structured_output_retries":
      return { kind: "ended_without_finalize" };
    default: {
      const unhandled: never = event.subtype;
      return { kind: "runner_error", className: String(unhandled) };
    }
  }
}

/** The ending for an API error that DR-AP1 classes as a usage limit or an auth fault, or null for any other. */
export function apiStop(event: { api_error?: string; api_error_text?: string }): Extract<Ending, { kind: "api_stop" }> | null {
  const fault = classifyApiError(event.api_error, event.api_error_text);
  if (fault === "other") return null;
  return { kind: "api_stop", fault, line: apiErrorLine(event) ?? fault };
}

/** AC-AP2.4: the reason's prefix names the class, and the API's own line follows, so the class can be worked out again. */
export function apiStopReason(fault: "usage_limit" | "auth", line: string): string {
  return `${fault === "usage_limit" ? "api_usage_limit" : "api_auth"}: ${line}`;
}

function writeEndingMeta(runDir: string, ending: Ending, cap: number, by: FailureAuthor): void {
  switch (ending.kind) {
    case "authored":
      return;
    case "terminal":
      if (ending.prefix !== "no_progress:") writeFailure(runDir, ending.reason, by);
      return;
    case "max_turns":
      writeFailure(runDir, `max_turns: ${ending.turns}`, by);
      return;
    case "stop_loss_usd":
      writeFailure(runDir, `stop_loss_usd: ${ending.spent} of ${cap}`, by);
      return;
    case "stop_loss_minutes":
      if (!existingNoProgress(runDir)) writeFailure(runDir, `stop_loss_minutes: ${ending.minutes}`, by);
      return;
    case "ended_without_finalize":
      writeFailure(runDir, "no_progress: loop ended without finalize", by);
      return;
    case "runner_error":
      writeFailure(runDir, `no_progress: runner_error ${ending.className}`, by);
      return;
    case "api_stop":
      writeFailure(runDir, apiStopReason(ending.fault, ending.line), by);
      return;
    case "deferred":
    case "paused_review":
    case "paused_unavailable":
      // Paused: neither authored nor failed. The helper owns pause-state.json and the review (AC-IB4.1).
      return;
    default: {
      const unhandled: never = ending;
      throw new Error(`unhandled ending ${String(unhandled)}`);
    }
  }
}

function endedBy(ending: Ending): string {
  if (ending.kind === "terminal") return ending.prefix.slice(0, -1);
  if (ending.kind === "deferred") return "tool_deferred";
  if (ending.kind === "paused_review") return "awaiting_review";
  if (ending.kind === "paused_unavailable") return "tool_deferred_unavailable";
  if (ending.kind === "api_stop") return ending.fault === "usage_limit" ? "api_usage_limit" : "api_auth";
  return ending.kind;
}

/** DR-AP2: an infrastructure stop. A batch must not start another run. */
export const INFRA_STOP_EXIT = 4;

function exitCode(ending: Ending): number {
  if (ending.kind === "authored") return 0;
  if (ending.kind === "runner_error") return 1;
  if (ending.kind === "api_stop") return INFRA_STOP_EXIT;
  if (ending.kind === "deferred" || ending.kind === "paused_review" || ending.kind === "paused_unavailable") return PAUSED_EXIT;
  return 3;
}

/** The helper's `result` or `status` field from its one JSON line, or null. */
function helperResult(stdout: string): string | null {
  const parsed = parseObject(stdout);
  if (parsed === null) return null;
  if (typeof parsed.result === "string") return parsed.result;
  return typeof parsed.status === "string" ? parsed.status : null;
}

function parseObject(text: string): Record<string, unknown> | null {
  try {
    const parsed = JSON.parse(text) as unknown;
    return typeof parsed === "object" && parsed !== null && !Array.isArray(parsed) ? (parsed as Record<string, unknown>) : null;
  } catch {
    // Not one JSON object: the caller treats it as no result.
    return null;
  }
}

function readObject(file: string): Record<string, unknown> | null {
  if (!fs.existsSync(file)) return null;
  return parseObject(fs.readFileSync(file, "utf8"));
}

type Usage = { sessionId: string; spend: number; turns: number };

/** The `failure_reason` `author_observe_act.py` writes when the device is lost (AC-AS5.2). */
const DEVICE_LOST = "no_progress: device_lost";

/**
 * On `tool_deferred`: write the deferred input as the proposal, then `ask-open` serves the form, appends the
 * ask with the input's sha256, and pauses with `session_id` and `deferred_tool_use` in pause-state.json.
 */
async function openAsk(deferred: DeferredToolUse, ctx: ToolContext, usage: Usage, log: (line: string) => void): Promise<Ending> {
  if (deferred.name !== ASK_MATCHER) return { kind: "runner_error", className: `tool_deferred ${deferred.name}` };
  const stepIndex = deferred.input.step_index;
  if (!Number.isInteger(stepIndex)) return { kind: "runner_error", className: "tool_deferred step_index" };
  try {
    fs.writeFileSync(path.join(ctx.runDir, DEFERRED_INPUT_FILE), JSON.stringify(deferred.input));
  } catch (err) {
    // DR-AP2: the pause's proposal could not be written, so no ask opens. A record write, as the meta and session writes.
    log(`${DEFERRED_INPUT_FILE} was not written: ${err instanceof Error ? err.message : "write failed"}`);
    return { kind: "runner_error", className: "record_write" };
  }
  const ran = await spawnHelper("author_observe_act.py", "appium", [
    "ask-open", "--run-dir", ctx.runDir, "--step-index", String(stepIndex), "--proposal", DEFERRED_INPUT_FILE,
    "--arm", "C", "--session-id", usage.sessionId, "--spend-usd", String(usage.spend), "--turns", String(usage.turns),
    "--tool-use-id", deferred.id, "--tool-name", deferred.name,
  ], ctx);
  if (ran.code !== 0) {
    log(`ask-open exited ${ran.code}: ${ran.stdout.trim()}`);
    // AC-AS10.7: the helper found the device lost and ended the run itself. Its reason stands, and exit is 3.
    const reason = metaReason(ctx.runDir);
    if (ran.code === 3 && reason !== null && reason.startsWith(DEVICE_LOST)) return { kind: "terminal", prefix: "no_progress:", reason };
    return { kind: "runner_error", className: "ask_open" };
  }
  const opened = parseObject(ran.stdout);
  log(`paused for a person's answer to ${String(opened?.ask_id)}: ${String(opened?.url)}`);
  return { kind: "deferred", deferred };
}

/**
 * Pause again on the same open ask, to record what a segment used: its session id, spend and turns. While
 * pause-state.json is there, the helper keeps the first `paused_at` and the `deferred_tool_use` first written,
 * so `--resume` still finds the call. `call` passes the paused call again where that file is gone (`repause`).
 */
async function pauseAgain(
  openId: string,
  ctx: ToolContext,
  usage: Usage,
  log: (line: string) => void,
  call: readonly string[] = [],
): Promise<boolean> {
  const ran = await spawnHelper("author_observe_act.py", "appium", [
    "pause", "--run-dir", ctx.runDir, "--open-kind", "ask", "--open-id", openId, "--arm", "C",
    "--session-id", usage.sessionId, "--spend-usd", String(usage.spend), "--turns", String(usage.turns), ...call,
  ], ctx);
  if (ran.code !== 0) log(`pause exited ${ran.code}: ${ran.stdout.trim()}`);
  return ran.code === 0;
}

/**
 * The resumed session lost the deferred tool: pause again on the same ask, so `--resume` still finds it. The
 * helper's `resume` removed pause-state.json before this segment, so no earlier call is there to keep: the
 * paused call is passed again, with its input from the file `openAsk` wrote when the ask was deferred.
 */
async function repause(prior: Prior, ctx: ToolContext, usage: Usage, log: (line: string) => void): Promise<Ending> {
  const call = ["--tool-use-id", prior.deferredId, "--tool-name", ASK_MATCHER, "--proposal", DEFERRED_INPUT_FILE];
  if (!(await pauseAgain(prior.openId, ctx, usage, log, call))) return { kind: "runner_error", className: "pause" };
  log("the deferred tool was not in the resumed session; the run stays paused");
  return { kind: "paused_unavailable" };
}

/** What a read segment needs beyond the tool context: the run's model, its stop-loss and the runner's ports. */
interface ReadDeps {
  model: string;
  stopLossUsd: number;
  /** ADR 0026, AC-26.7: the intake agent's spend, taken off the same stop-loss. */
  otherSpendUsd: number;
  ports: RunPorts;
}

/** How a read segment's query ended: `ok` only for a `success` result. Anything else leaves the run paused. */
type ReadEnding = { ok: true; deferred: boolean } | { ok: false; why: string };

function classifyRead(event: Extract<LoopEvent, { type: "result" }>): ReadEnding {
  if (event.stop_reason === "tool_deferred_unavailable" || event.terminal_reason === "tool_deferred_unavailable") {
    return { ok: false, why: "tool_deferred_unavailable" };
  }
  switch (event.subtype) {
    case "success":
      if (event.is_error) return { ok: false, why: `an SDK error result${event.api_error !== undefined ? `: ${apiErrorLine(event)}` : ""}` };
      if (event.stop_reason === "refusal") return { ok: false, why: "a model refusal" };
      // A deferred ask in a read segment opens no form: the open ask's own status decides what follows.
      return { ok: true, deferred: event.stop_reason === "tool_deferred" || event.terminal_reason === "tool_deferred" };
    case "error_max_turns":
      return { ok: false, why: `max_turns: ${event.num_turns}` };
    case "error_max_budget_usd":
      return { ok: false, why: `stop_loss_usd: ${event.total_cost_usd}` };
    case "error_during_execution":
      return { ok: false, why: "error_during_execution" };
    case "error_max_structured_output_retries":
      return { ok: false, why: "error_max_structured_output_retries" };
    default: {
      const unhandled: never = event.subtype;
      return { ok: false, why: String(unhandled) };
    }
  }
}

/**
 * The read segment (free-text spec AC-FA5.3 to AC-FA5.6; plan section 1, choice 4; owner-approved policy rows
 * of 2026-12-12): one `query()` on the paused session, with `readOptions` and the fixed read prompt, in which
 * the run's agent calls `ask` again and sends its reading through `read_answer`. No device session is open and
 * the helper's `resume` has not run. It never calls `ask-open`: a deferred `ask` here opens no form.
 *
 * Whatever the query's result, what it used is recorded: through the helper's `pause`, which keeps the
 * deferred call as first written, and in agent-session.json. Returns the usage after the segment, and `ok`
 * only when the result was `success`; the caller reads `ask-status` again to see what the reading did.
 */
async function readSegment(
  ctx: ToolContext,
  paused: Prior,
  limitMs: number,
  deps: ReadDeps,
  log: (line: string) => void,
): Promise<{ exit: number } | { prior: Prior; ended: ReadEnding }> {
  const now = deps.ports.now ?? Date.now;
  const abort = new AbortController();
  const readCtx: ToolContext = { ...ctx, signal: abort.signal };
  const toolCalls: Array<{ name: string; exit_code: number }> = [];
  const state: { stopped?: string } = {};
  // An abort here ends the read segment only. The run stays paused, and the ask's status decides the exit.
  const stop = (why: string): void => {
    if (state.stopped !== undefined) return;
    state.stopped = why;
    abort.abort();
  };
  const host: ToolHost = {
    ctx: readCtx,
    stopped: () => state.stopped !== undefined,
    onResult: (name, result) => {
      toolCalls.push({ name, exit_code: result.exit_code });
    },
    onRefused: (name) => {
      toolCalls.push({ name, exit_code: 2 });
    },
    onFault: (name, err) => {
      toolCalls.push({ name, exit_code: 1 });
      stop(`runner_error ${errorClass(err)}`);
    },
  };
  const tools = buildAuthorTools(host);
  const options = readOptions({
    model: deps.model,
    cwd: ctx.runDir,
    stopLossUsd: deps.stopLossUsd,
    otherSpendUsd: deps.otherSpendUsd,
    systemPrompt: fs.readFileSync(promptPath(), "utf8"),
    abortController: abort,
    mcpServers: { [AUTHOR_SERVER]: createAuthorServer(host, tools) },
    askGate: askDeferGate((input) => readAskState(input, readCtx)),
    resume: { sessionId: paused.sessionId, spentUsd: paused.spentUsd, turns: paused.turns },
  });

  const started = now();
  const cancelTimer = (deps.ports.timer ?? realTimer)(() => {
    stop(`stop_loss_minutes: ${Math.floor((paused.activeMs + now() - started) / 60_000)}`);
  }, limitMs - paused.activeMs);
  const used = { sessionId: paused.sessionId, spend: paused.spentUsd, turns: paused.turns };
  let ended: ReadEnding | undefined;
  let sawResult = false;
  try {
    // The prompt's one slot is the paused call's id. The answer text reaches the agent as the ask tool's result.
    const events = (deps.ports.query ?? liveQuery)({ prompt: readPrompt(paused.deferredId), options, tools });
    for await (const event of events) {
      if (event.session_id !== "") used.sessionId = event.session_id;
      if (event.type === "session" || event.type === "step") continue;
      // AC-FA5.6: read turns count toward the run's caps, whatever ended the segment.
      sawResult = true;
      used.turns = paused.turns + event.num_turns;
      used.spend = Math.max(event.total_cost_usd, paused.spentUsd);
      ended ??= classifyRead(event);
    }
  } catch (err) {
    // A single-shot query() throws after an error result, and after an abort; the first ending stands.
    ended ??= { ok: false, why: state.stopped ?? `runner_error ${errorClass(err)}` };
  } finally {
    cancelTimer();
  }
  if (state.stopped !== undefined) ended = { ok: false, why: state.stopped };
  ended ??= { ok: false, why: "the query ended with no result" };
  if (!sawResult) {
    // AC-FA5.6: a segment that ended with no result event (a throw, the wall clock, a tool fault) reports no
    // turns and no cost, yet it started a query. It counts as one turn, so resumes on a lasting fault reach the
    // turn cap and stop. Its cost is unknown and stays out of the spend.
    used.turns = paused.turns + 1;
    log("the read segment gave no result event: it is counted as one turn, and its cost is unknown");
  }

  const after: Prior = {
    ...paused,
    sessionId: used.sessionId,
    spentUsd: used.spend,
    turns: used.turns,
    activeMs: paused.activeMs + now() - started,
    toolCalls: [...paused.toolCalls, ...toolCalls],
  };
  // The spend is recorded before anything else is decided: one run's stop-loss holds across every resume.
  if (!(await pauseAgain(paused.openId, ctx, { sessionId: after.sessionId, spend: after.spentUsd, turns: after.turns }, log))) {
    writeFailure(ctx.runDir, "no_progress: runner_error pause", { agent: APP_LABEL, model: ctx.modelId });
    return { exit: 1 };
  }
  try {
    writeSessionRecord(ctx.runDir, {
      session_id: after.sessionId,
      model_id: deps.model,
      turn_count: after.turns,
      spend_usd: after.spentUsd,
      ended_by: "read_segment",
      active_s: after.activeMs / 1000,
      tool_calls: after.toolCalls,
    });
  } catch (err) {
    log(`agent-session.json was not written: ${err instanceof Error ? err.message : "write failed"}`);
    return { exit: 1 };
  }
  return { prior: after, ended };
}

/**
 * `--resume` (permission policy row "Paused exit and --resume"): no device-segment model call until
 * `ask-status` reports a bound answer and the helper's `resume` reports `matched` or `rebuilt`. When the
 * latest submit is an answer text nobody has read (`to_read`), a read segment runs first (owner's approval of
 * 2026-12-12): one model turn with no device, after which `ask-status` is read again. Returns the exit code
 * instead when the run stays paused (no answer, a reading that needs the person, a read segment that did not
 * end in success, a blocked screen, a review), ends (a C answer, no budget), or is refused.
 */
async function prepareResume(
  ctx: ToolContext,
  cap: number,
  limitMs: number,
  log: (line: string) => void,
  deps: ReadDeps,
): Promise<{ exit: number } | { prior: Prior }> {
  const state = readObject(path.join(ctx.runDir, "pause-state.json"));
  if (state === null) {
    if (readObject(path.join(ctx.runDir, "author-meta.json"))?.status === "awaiting_review") {
      log("the run awaits review: the helper applies the decision (review-status), never a model; nothing to resume");
      return { exit: PAUSED_EXIT };
    }
    log("--resume refused: the run has no pause-state.json");
    return { exit: 2 };
  }
  const open = state.open as { kind?: unknown; id?: unknown } | undefined;
  const sessionId = state.session_id;
  if (open?.kind !== "ask" || typeof open.id !== "string" || state.arm !== "C" || typeof sessionId !== "string" || sessionId === "") {
    log("--resume refused: pause-state.json names no arm C ask with a session_id");
    return { exit: 2 };
  }
  const deferred = state.deferred_tool_use as { id?: unknown; name?: unknown } | undefined;
  // The id goes into the resume prompt, so only an id's own characters are accepted.
  if (typeof deferred?.id !== "string" || !TOOL_USE_ID.test(deferred.id) || deferred.name !== ASK_MATCHER) {
    log("--resume refused: pause-state.json names no deferred ask call to recall");
    return { exit: 2 };
  }
  const openId: string = open.id;
  const askStatus = () => spawnHelper("author_observe_act.py", "python", ["ask-status", "--run-dir", ctx.runDir, "--ask-id", openId], ctx);
  const session = readObject(path.join(ctx.runDir, "agent-session.json"));
  let prior: Prior = {
    sessionId,
    openId,
    deferredId: deferred.id,
    spentUsd: typeof state.spend_usd === "number" ? state.spend_usd : 0,
    turns: typeof state.turns === "number" ? state.turns : 0,
    activeMs: typeof session?.active_s === "number" ? session.active_s * 1000 : 0,
    toolCalls: Array.isArray(session?.tool_calls) ? (session.tool_calls as Prior["toolCalls"]) : [],
  };
  let asked = await askStatus();
  let read = false;
  if (asked.code === 0 && helperResult(asked.stdout) === "to_read") {
    // AC-FA5.3: the latest submit is an answer text nobody has read. The run's agent reads it in a read
    // segment, before any device session opens. A segment with no cap left never calls the model.
    const spent = capsSpent(prior, cap, limitMs);
    if (spent !== null) return endBeforeQuery(ctx.runDir, spent, log, { agent: APP_LABEL, model: ctx.modelId });
    log(`${open.id}: the person answered in their own words; the agent reads the answer before the device resumes`);
    const segment = await readSegment(ctx, prior, limitMs, deps, log);
    if ("exit" in segment) return segment;
    prior = segment.prior;
    if (!segment.ended.ok) {
      // Any result other than success leaves the run paused, never success (permission policy row).
      log(`the read segment ended without success (${segment.ended.why}); the run stays paused`);
      // AC-FA6.3: the reading may have bound before the segment ended. The next --resume finds `answered` and
      // reads nothing, so the reading's sentence is printed here, in the run that bound it, or never.
      const left = await askStatus();
      if (left.code === 0 && helperResult(left.stdout) === "answered") {
        log(`${boundLine(openId, left.stdout)} No form is open: run --resume again to go on.`);
      }
      return { exit: PAUSED_EXIT };
    }
    if (segment.ended.deferred) log("an ask deferred in the read segment opens no form; the open ask decides what follows");
    read = true;
    asked = await askStatus();
  }
  const status = helperResult(asked.stdout);
  const reason = parseObject(asked.stdout)?.reason;
  if (asked.code === 0 && status === "to_read") {
    log(`${open.id}: the read segment sent no reading that code accepted; the run stays paused, and the next --resume reads again`);
    return { exit: PAUSED_EXIT };
  }
  if (asked.code === 0 && status === "pending") {
    if (read) {
      // AC-FA5.5: the reading needs a confirm, or asks the person back. The helper served the next form.
      log(`${open.id}: the reading needs the person: ${String(parseObject(asked.stdout)?.url)}; the run stays paused`);
      return { exit: PAUSED_EXIT };
    }
    log(`no bound answer yet for ${open.id}; the run stays paused`);
    return { exit: PAUSED_EXIT };
  }
  if (asked.code === 2 && (reason === "answer_unbound" || reason === "answer_unreadable")) {
    log(`${open.id}: ${String(reason)}; the answer was set aside and the run stays paused`);
    return { exit: PAUSED_EXIT };
  }
  if (asked.code === 0 && status === "stopped") {
    log(`${open.id}: the person chose to stop the run; the helper recorded attempted_and_failed`);
    return { exit: 3 };
  }
  if (asked.code !== 0 || status !== "answered") {
    log(`--resume refused: ask-status exited ${asked.code} (${asked.stdout.trim()})`);
    return { exit: 2 };
  }
  if (read) {
    // AC-FA6.3: a checked reading bound with no confirm. The reading's sentence is printed, so the person
    // who is not asked again can see what was understood.
    log(boundLine(openId, asked.stdout));
  }
  // Caps across a resume: one run's stop-loss holds, so a segment with nothing left never calls the model.
  const spent = capsSpent(prior, cap, limitMs);
  if (spent !== null) return endBeforeQuery(ctx.runDir, spent, log, { agent: APP_LABEL, model: ctx.modelId });
  const resumed = await spawnHelper("author_observe_act.py", "appium", ["resume", "--run-dir", ctx.runDir], ctx);
  if (resumed.code === PAUSED_EXIT) {
    log(`${String(parseObject(resumed.stdout)?.reason ?? "resume_blocked")}; the run stays paused`);
    return { exit: PAUSED_EXIT };
  }
  if (resumed.code !== 0) {
    log(`--resume refused: the helper's resume exited ${resumed.code} (${resumed.stdout.trim()})`);
    return { exit: 2 };
  }
  return { prior };
}

/** AC-FA6.3: what the terminal says when a checked reading bound with no confirm: the reading's own sentence. */
function boundLine(openId: string, askStatusStdout: string): string {
  const summary = parseObject(askStatusStdout)?.summary;
  return `${openId}: the agent's reading bound with no confirm. It read the answer as: ${typeof summary === "string" ? summary : "(no sentence was recorded)"}`;
}

/** The stop-loss a paused run has already used up, as its failure reason, or null while every cap has room. */
function capsSpent(prior: Prior, cap: number, limitMs: number): string | null {
  if (cap - prior.spentUsd <= 0) return `stop_loss_usd: ${prior.spentUsd} of ${cap}`;
  if (TURN_CAP - prior.turns <= 0) return `max_turns: ${prior.turns}`;
  if (limitMs - prior.activeMs <= 0) return `stop_loss_minutes: ${Math.floor(prior.activeMs / 60_000)}`;
  return null;
}

/** A tool_use id as the API writes it, e.g. `toolu_01AbC…`: letters, digits, `_` and `-` only. */
const TOOL_USE_ID = /^[A-Za-z0-9_-]{1,128}$/;

const RECALL_SLOT = "{{tool_use_id}}";

/**
 * The arm C resume prompt (owner-approved policy, 2026-12-09). The paused call was skipped, not replayed
 * (`SKIP_DEFERRED_ON_RESUME`), so this asks for it again by id without quoting its input: the gate allows the
 * new call only when its input matches the bound answer, and a changed input defers again and re-pauses.
 * The IB35 skip-switch PoC passed 5 of 5 live runs with this text. The text is model-facing, so it lives in
 * `prompts/resume-recall.md`, which the eval binding's version files hash (owner, 2026-12-09).
 */
export function recallPrompt(toolUseId: string): string {
  return fillRecall(fs.readFileSync(recallPath(), "utf8"), toolUseId);
}

/** The template with its one slot filled. The id goes in literally (no replacement patterns). */
export function fillRecall(template: string, toolUseId: string): string {
  return fillSlot(template, toolUseId, "resume-recall.md");
}

/**
 * The read segment's prompt (free-text spec AC-FA5.3, AC-FA8.3; owner-approved policy row "Paused exit and
 * --resume", 2026-12-12). It is a fixed file with one slot, the paused call's id. It tells the agent to call
 * `ask` again with the same input and then `read_answer`, and it holds the reading rules. It never holds an
 * answer text: that reaches the agent as the `ask` tool's result (plan section 1, choice 5). The text is
 * model-facing, so it lives in `prompts/resume-read.md`, beside the recall prompt.
 */
export function readPrompt(toolUseId: string): string {
  return fillRead(fs.readFileSync(readPath(), "utf8"), toolUseId);
}

/** The read template with its one slot filled, as `fillRecall` fills the recall template. */
export function fillRead(template: string, toolUseId: string): string {
  return fillSlot(template, toolUseId, "resume-read.md");
}

function fillSlot(template: string, toolUseId: string, file: string): string {
  const parts = template.trimEnd().split(RECALL_SLOT);
  if (parts.length !== 2) throw new Error(`prompts/${file} must hold ${RECALL_SLOT} exactly once`);
  return parts.join(toolUseId);
}

function endBeforeQuery(runDir: string, reason: string, log: (line: string) => void, by: FailureAuthor): { exit: number } {
  writeFailure(runDir, reason, by);
  log(`--resume ended the run before a model call: ${reason}`);
  return { exit: 3 };
}

function errorClass(err: unknown): string {
  return err instanceof Error ? err.constructor.name : "Error";
}

function copiedReason(prefix: TerminalPrefix, stdout: string, metaReasonText: string | null): string {
  if (prefix === "resolve_studio:") return stdout.trim();
  if (prefix === "no_progress:") return metaReasonText ?? prefix;
  if (prefix === "prose_changed:" || prefix === "start_record_unavailable:") return prefix.slice(0, -1);
  try {
    const parsed = JSON.parse(stdout) as { reason?: unknown };
    if (typeof parsed.reason === "string") return parsed.reason;
  } catch {
    // stdout was not stamp JSON; the prefix is the reason we already classified
  }
  return prefix;
}

function existingNoProgress(runDir: string): boolean {
  const reason = metaReason(runDir);
  return reason !== null && reason.startsWith("no_progress:");
}

function metaReason(runDir: string): string | null {
  const file = path.join(runDir, "author-meta.json");
  if (!fs.existsSync(file)) return null;
  try {
    const parsed = JSON.parse(fs.readFileSync(file, "utf8")) as { failure_reason?: unknown };
    return typeof parsed.failure_reason === "string" ? parsed.failure_reason : null;
  } catch {
    return null;
  }
}

function toolContext(
  args: AuthorArgs,
  binding: { python_cmd: string; appium_python: string; helpers_dir: string },
  exec: ExecFileFn,
  intake: RunIntake,
  signal: AbortSignal,
  fixtureSource?: string,
  fixtureSha256?: string,
): ToolContext {
  return {
    runDir: args.runDir,
    helpersDir: binding.helpers_dir,
    pythonCmd: binding.python_cmd,
    appiumPython: binding.appium_python,
    modelId: args.model,
    ledgerPath: path.join(args.subjectsRoot, "ledger", "authored.jsonl"),
    intake,
    execFile: exec,
    signal,
    ...(fixtureSource !== undefined ? { fixtureSource } : {}),
    ...(fixtureSha256 !== undefined ? { fixtureSha256 } : {}),
  };
}

const realTimer: TimerFn = (fire, ms) => {
  const handle = setTimeout(fire, ms);
  return () => clearTimeout(handle);
};

/** The SDK loop a live run uses. Exported for the IB35 defer probe, so it drives the SDK the same way. */
export const liveQuery: QueryFn = ({ prompt, options }) => liveLoop(prompt, options);

function liveLoop(prompt: string | AsyncIterable<SDKUserMessage>, options: Options): AsyncIterable<LoopEvent> {
  return loopEvents(query({ prompt, options }));
}

/** The SDK's message stream as the events the runner reads. */
export async function* loopEvents(messages: AsyncIterable<SDKMessage>): AsyncIterable<LoopEvent> {
  // mirror:agent-loop.md#handle-the-result
  let announced = false;
  let apiError: string | undefined;
  let apiText: string | undefined;
  const steps = new Set<string>();
  for await (const message of messages) {
    // Keep the session id from the first message, so an aborted run still records it.
    if (!announced && "session_id" in message && typeof message.session_id === "string" && message.session_id !== "") {
      announced = true;
      yield { type: "session", session_id: message.session_id };
    }
    if (message.type === "assistant") {
      apiError = message.error;
      apiText = message.error === undefined ? undefined : apiErrorText(message.message.content);
      // mirror:cost-tracking.md: one step can send several assistant messages that share one id.
      if (!steps.has(message.message.id)) {
        steps.add(message.message.id);
        yield { type: "step", session_id: message.session_id };
      }
    }
    if (message.type === "result") {
      yield {
        ...sdkResult(message),
        ...(apiError !== undefined ? { api_error: apiError } : {}),
        ...(apiError !== undefined && apiText !== undefined ? { api_error_text: apiText } : {}),
      };
    }
  }
}

function sdkResult(message: SDKResultMessage): Extract<LoopEvent, { type: "result" }> {
  const common = {
    type: "result" as const,
    subtype: message.subtype,
    session_id: message.session_id,
    num_turns: message.num_turns,
    total_cost_usd: message.total_cost_usd,
    is_error: message.is_error,
    stop_reason: message.stop_reason,
    ...(message.terminal_reason !== undefined ? { terminal_reason: message.terminal_reason } : {}),
  };
  if (message.subtype === "success") {
    return { ...common, result: message.result, ...(message.deferred_tool_use ? { deferred_tool_use: message.deferred_tool_use } : {}) };
  }
  return { ...common, errors: message.errors };
}

function promptPath(): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/author-system.md");
}

function recallPath(): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/resume-recall.md");
}

function readPath(): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/resume-read.md");
}

function appDirFromHere(): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
}

export const defaultExecFile: ExecFileFn = (file, args, options) =>
  new Promise((resolve, reject) => {
    const { input, ...spawnOptions } = options;
    const child = execFileCb(file, args, { ...spawnOptions, encoding: "utf8", maxBuffer: 8 * 1024 * 1024 }, (err, stdout, stderr) => {
      // A numeric code is the helper's own exit. Anything else (spawn failure, abort, signal) rejects.
      const code = err && typeof (err as { code?: unknown }).code === "number" ? (err as { code: number }).code : undefined;
      if (code !== undefined) {
        resolve({ code, stdout: stdout ?? "", stderr: stderr ?? "" });
        return;
      }
      if (err) {
        reject(err);
        return;
      }
      resolve({ code: 0, stdout: stdout ?? "", stderr: stderr ?? "" });
    });
    // The helper reads a tool input from stdin (ask-status --input -); every other helper gets an empty stdin.
    // A child that failed to spawn, or exited before reading, makes this write emit EPIPE or
    // ERR_STREAM_DESTROYED on stdin. The exit callback above already reports that run; with a cut input the
    // helper refuses input_unreadable, which the ask gate blocks on. Unhandled, the event would crash the runner.
    child.stdin?.on("error", () => undefined);
    child.stdin?.end(input ?? "");
  });
