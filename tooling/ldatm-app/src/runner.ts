import { execFile as execFileCb } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { fileURLToPath } from "node:url";
import { query, type Options, type SDKResultMessage, type SdkMcpToolDefinition } from "@anthropic-ai/claude-agent-sdk";

import { readBinding, repositoryRoot } from "./binding.js";
import { decide } from "./gate.js";
import { writeFailure } from "./meta.js";
import { AUTHOR_SERVER, authorOptions, spendCap } from "./options.js";
import { writeSessionRecord } from "./session-record.js";
import { terminalReason, type TerminalPrefix } from "./terminal.js";
import { buildAuthorTools, createAuthorServer, type ToolHost } from "./tools-sdk.js";
import type { ExecFileFn, FixtureAct, FixturePlan, ToolContext } from "./tools.js";
import { userPrompt, type PromptIntake } from "./user-prompt.js";

export type ResultSubtype = SDKResultMessage["subtype"];

/** What the runner reads from the SDK stream. Tool results reach the runner through the tool host, never here. */
export type LoopEvent =
  | { type: "session"; session_id: string }
  | {
      type: "result";
      subtype: ResultSubtype;
      session_id: string;
      num_turns: number;
      total_cost_usd: number;
      is_error?: boolean;
      stop_reason?: string | null;
      result?: string;
      errors?: string[];
    };

export interface QueryInput {
  prompt: string;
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
}

export interface RunPorts {
  execFile?: ExecFileFn;
  allowlistPath?: string;
  appDir?: string;
  now?: () => number;
  query?: QueryFn;
  timer?: TimerFn;
  log?: (line: string) => void;
}

type Ending =
  | { kind: "authored" }
  | { kind: "terminal"; prefix: TerminalPrefix; reason: string }
  | { kind: "max_turns"; turns: number }
  | { kind: "stop_loss_usd"; spent: number }
  | { kind: "stop_loss_minutes"; minutes: number }
  | { kind: "ended_without_finalize" }
  | { kind: "runner_error"; className: string };

type RunIntake = ToolContext["intake"] &
  PromptIntake & {
    test_source?: { path?: unknown };
    policies?: { stop_loss_usd?: unknown; stop_loss_minutes?: unknown };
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
    },
    strict: true,
  });
  const runDir = values["run-dir"];
  const subjectsRoot = values["subjects-root"];
  const model = values.model;
  if (typeof runDir !== "string" || typeof subjectsRoot !== "string" || typeof model !== "string") {
    throw new Error("usage: --run-dir <dir> --subjects-root <dir> --model <id> [--fixture-source <path>]");
  }
  const parsed: AuthorArgs = { runDir, subjectsRoot, model };
  const fixtureSource = values["fixture-source"];
  if (typeof fixtureSource === "string") parsed.fixtureSource = fixtureSource;
  return parsed;
}

/**
 * One Author run. A throw from here means no model call was made (exit 2).
 * Once the loop has started, every fault is mapped to an exit code instead.
 */
export async function runAuthor(args: AuthorArgs, ports: RunPorts = {}): Promise<number> {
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
    ...(args.fixtureSource !== undefined ? { fixtureSource: args.fixtureSource } : {}),
  });
  if (gate.decision === "refuse") {
    log(`refused before any model call: ${gate.reason}`);
    return 2;
  }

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
  const cap = spendCap(stopLossUsd);
  // The gate has already realpath-checked test_source.path inside the subjects root.
  const prompt = userPrompt(intake, fs.readFileSync(prosePath, "utf8"));
  const systemPrompt = fs.readFileSync(promptPath(), "utf8");

  const now = ports.now ?? Date.now;
  const started = now();
  const abort = new AbortController();
  const toolCalls: Array<{ name: string; exit_code: number }> = [];
  const fixtureActs: FixtureAct[] = [];
  const fixturePlans: FixturePlan[] = [];
  const captured = { sessionId: "", turns: 0, spend: 0 };
  const state: { ending?: Ending; sawFinalize: boolean } = { sawFinalize: false };

  // The first ending wins. Every ending that is not the SDK's own result aborts the query,
  // which also kills a helper that is still running (AC-AA5.1, AC-AA6.3).
  const stop = (ending: Ending): void => {
    if (state.ending) return;
    state.ending = ending;
    abort.abort();
  };

  const host: ToolHost = {
    ctx: toolContext(args, binding, exec, intake, abort.signal, gate.fixtureSource, gate.fixtureSha256),
    stopped: () => state.ending !== undefined,
    onResult: (name, result) => {
      toolCalls.push({ name, exit_code: result.exit_code });
      if (result.fixtureAct) fixtureActs.push(result.fixtureAct);
      if (result.fixturePlan) fixturePlans.push(result.fixturePlan);
      if (name === "finalize" && result.exit_code === 0) state.sawFinalize = true;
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
  });

  const limitMs = Math.min(Math.max((stopLossMinutes + 2) * 60_000, 0), MAX_TIMER_MS);
  const cancelTimer = (ports.timer ?? realTimer)(() => {
    stop({ kind: "stop_loss_minutes", minutes: Math.floor((now() - started) / 60_000) });
  }, limitMs);

  let failed = false;
  let thrown: unknown;
  try {
    const events = (ports.query ?? liveQuery)({ prompt, options, tools });
    for await (const event of events) {
      captured.sessionId = event.session_id;
      if (event.type === "session") continue;
      // Record the result's figures first, whatever ended the run.
      captured.turns = event.num_turns;
      captured.spend = event.total_cost_usd;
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

  // finalize exit 0 has set `status: authored`, which no later write changes, so the run is authored.
  const ending: Ending = state.sawFinalize
    ? { kind: "authored" }
    : (state.ending ?? (failed ? { kind: "runner_error", className: errorClass(thrown) } : { kind: "ended_without_finalize" }));

  let code = exitCode(ending);
  try {
    writeEndingMeta(args.runDir, ending, cap);
  } catch (err) {
    log(`author-meta.json was not updated: ${err instanceof Error ? err.message : "write failed"}`);
    code = 1;
  }
  try {
    writeSessionRecord(args.runDir, {
      session_id: captured.sessionId,
      model_id: args.model,
      turn_count: captured.turns,
      spend_usd: captured.spend,
      ended_by: endedBy(ending),
      tool_calls: toolCalls,
      ...(args.fixtureSource !== undefined ? { fixture_acts: fixtureActs, fixture_plans: fixturePlans } : {}),
    });
  } catch (err) {
    log(`agent-session.json was not written: ${err instanceof Error ? err.message : "write failed"}`);
    code = 1;
  }
  return code;
}

function classifyResult(event: Extract<LoopEvent, { type: "result" }>): Ending {
  switch (event.subtype) {
    case "success":
      if (event.is_error) return { kind: "runner_error", className: "SDKResult" };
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

function writeEndingMeta(runDir: string, ending: Ending, cap: number): void {
  switch (ending.kind) {
    case "authored":
      return;
    case "terminal":
      if (ending.prefix !== "no_progress:") writeFailure(runDir, ending.reason);
      return;
    case "max_turns":
      writeFailure(runDir, `max_turns: ${ending.turns}`);
      return;
    case "stop_loss_usd":
      writeFailure(runDir, `stop_loss_usd: ${ending.spent} of ${cap}`);
      return;
    case "stop_loss_minutes":
      if (!existingNoProgress(runDir)) writeFailure(runDir, `stop_loss_minutes: ${ending.minutes}`);
      return;
    case "ended_without_finalize":
      writeFailure(runDir, "no_progress: loop ended without finalize");
      return;
    case "runner_error":
      writeFailure(runDir, `no_progress: runner_error ${ending.className}`);
      return;
    default: {
      const unhandled: never = ending;
      throw new Error(`unhandled ending ${String(unhandled)}`);
    }
  }
}

function endedBy(ending: Ending): string {
  if (ending.kind === "terminal") return ending.prefix.slice(0, -1);
  return ending.kind;
}

function exitCode(ending: Ending): number {
  if (ending.kind === "authored") return 0;
  if (ending.kind === "runner_error") return 1;
  return 3;
}

function errorClass(err: unknown): string {
  return err instanceof Error ? err.constructor.name : "Error";
}

function copiedReason(prefix: TerminalPrefix, stdout: string, metaReasonText: string | null): string {
  if (prefix === "resolve_studio:") return stdout.trim();
  if (prefix === "no_progress:") return metaReasonText ?? prefix;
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

const liveQuery: QueryFn = ({ prompt, options }) => liveLoop(prompt, options);

async function* liveLoop(prompt: string, options: Options): AsyncIterable<LoopEvent> {
  // mirror:agent-loop.md#handle-the-result
  let announced = false;
  for await (const message of query({ prompt, options })) {
    // Keep the session id from the first message, so an aborted run still records it.
    if (!announced && "session_id" in message && typeof message.session_id === "string" && message.session_id !== "") {
      announced = true;
      yield { type: "session", session_id: message.session_id };
    }
    if (message.type === "result") yield sdkResult(message);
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
  };
  if (message.subtype === "success") return { ...common, result: message.result };
  return { ...common, errors: message.errors };
}

function promptPath(): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/author-system.md");
}

function appDirFromHere(): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
}

const defaultExecFile: ExecFileFn = (file, args, options) =>
  new Promise((resolve, reject) => {
    execFileCb(file, args, { ...options, encoding: "utf8", maxBuffer: 8 * 1024 * 1024 }, (err, stdout, stderr) => {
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
  });
