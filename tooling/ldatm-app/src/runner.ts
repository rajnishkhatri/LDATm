import { execFile as execFileCb } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { fileURLToPath } from "node:url";
import { query, type SDKResultMessage } from "@anthropic-ai/claude-agent-sdk";

import { readBinding, repositoryRoot } from "./binding.js";
import { decide, type ExecFileFn } from "./gate.js";
import { writeFailure } from "./meta.js";
import { AUTHOR_SERVER, authorOptions, spendCap } from "./options.js";
import { writeSessionRecord } from "./session-record.js";
import { terminalReason, type TerminalPrefix } from "./terminal.js";
import { createAuthorServer, type ToolHost } from "./tools-sdk.js";
import type { ToolContext } from "./tools.js";

export type ResultSubtype = SDKResultMessage["subtype"];

export type LoopEvent =
  | { type: "tool"; name: string; exit_code: number; stdout: string; meta_reason: string | null }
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

export interface AuthorArgs {
  runDir: string;
  subjectsRoot: string;
  model: string;
}

export interface RunPorts {
  execFile?: ExecFileFn;
  allowlistPath?: string;
  appDir?: string;
  now?: () => number;
  loop?: () => AsyncIterable<LoopEvent>;
}

type Ending =
  | { kind: "authored" }
  | { kind: "terminal"; prefix: TerminalPrefix; reason: string }
  | { kind: "max_turns"; turns: number }
  | { kind: "stop_loss_usd"; spent: number; cap: number }
  | { kind: "stop_loss_minutes"; minutes: number }
  | { kind: "ended_without_finalize" }
  | { kind: "runner_error"; className: string };

export function parseAuthorArgs(argv: string[]): AuthorArgs {
  const { values } = parseArgs({
    args: argv,
    options: {
      "run-dir": { type: "string" },
      "subjects-root": { type: "string" },
      model: { type: "string" },
    },
    strict: true,
  });
  const runDir = values["run-dir"];
  const subjectsRoot = values["subjects-root"];
  const model = values.model;
  if (typeof runDir !== "string" || typeof subjectsRoot !== "string" || typeof model !== "string") {
    throw new Error("usage: --run-dir <dir> --subjects-root <dir> --model <id>");
  }
  return { runDir, subjectsRoot, model };
}

export async function runAuthor(args: AuthorArgs, ports: RunPorts = {}): Promise<number> {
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
  });
  if (gate.decision === "refuse") return 2;

  const intake = JSON.parse(fs.readFileSync(path.join(args.runDir, "intake.json"), "utf8")) as {
    policies?: { stop_loss_usd?: unknown; stop_loss_minutes?: unknown };
  };
  const stopLossUsd = intake.policies?.stop_loss_usd;
  const stopLossMinutes = intake.policies?.stop_loss_minutes;
  if (typeof stopLossUsd !== "number" || typeof stopLossMinutes !== "number") {
    throw new Error("intake policies.stop_loss_usd and stop_loss_minutes must be numbers");
  }
  const cap = spendCap(stopLossUsd);
  const started = ports.now?.() ?? Date.now();
  let elapsedMinutes = 0;
  const past = (): boolean => {
    const elapsed = (ports.now?.() ?? Date.now()) - started;
    if (elapsed >= (stopLossMinutes + 2) * 60_000) {
      elapsedMinutes = Math.floor(elapsed / 60_000);
      return true;
    }
    return false;
  };

  const toolCalls: Array<{ name: string; exit_code: number }> = [];
  let sawFinalize = false;
  let ending: Ending | undefined;
  let thrown: unknown;
  const captured = { sessionId: "", turns: 0, spend: 0 };

  const host: ToolHost = {
    ctx: toolContext(args, binding, exec),
    stopped: () => ending?.kind === "terminal",
    onResult: (name, result) => {
      toolCalls.push({ name, exit_code: result.exit_code });
      if (name === "finalize" && result.exit_code === 0) sawFinalize = true;
      const prefix = terminalReason(name, result.exit_code, result.stdout, metaReason(args.runDir));
      if (prefix) ending = { kind: "terminal", prefix, reason: copiedReason(prefix, result.stdout, metaReason(args.runDir)) };
    },
  };
  const prompt = fs.readFileSync(promptPath(), "utf8");
  const abort = new AbortController();
  const options = authorOptions({
    model: args.model,
    cwd: args.runDir,
    stopLossUsd,
    systemPrompt: prompt,
    abortController: abort,
    mcpServers: { [AUTHOR_SERVER]: createAuthorServer(host) },
  });

  try {
    if (past()) {
      ending = { kind: "stop_loss_minutes", minutes: elapsedMinutes };
    } else {
      const events = ports.loop ? ports.loop() : liveLoop(prompt, options);
      for await (const event of events) {
        if (past()) {
          ending = { kind: "stop_loss_minutes", minutes: elapsedMinutes };
          abort.abort();
          break;
        }
        if (event.type === "tool") {
          toolCalls.push({ name: event.name, exit_code: event.exit_code });
          if (event.name === "finalize" && event.exit_code === 0) sawFinalize = true;
          const prefix = terminalReason(event.name, event.exit_code, event.stdout, event.meta_reason);
          if (prefix) {
            ending = { kind: "terminal", prefix, reason: copiedReason(prefix, event.stdout, event.meta_reason) };
            abort.abort();
            break;
          }
        } else {
          captured.sessionId = event.session_id;
          captured.turns = event.num_turns;
          captured.spend = event.total_cost_usd;
          ending = classifyResult(event, sawFinalize);
        }
      }
    }
  } catch (err) {
    if (!ending) thrown = err;
  }

  if (!ending) {
    ending = thrown
      ? { kind: "runner_error", className: thrown instanceof Error ? thrown.constructor.name : "Error" }
      : { kind: "ended_without_finalize" };
  }

  const endedBy = applyEnding(args.runDir, ending, cap);
  writeSessionRecord(args.runDir, {
    session_id: captured.sessionId,
    model_id: args.model,
    turn_count: captured.turns,
    spend_usd: captured.spend,
    ended_by: endedBy,
    tool_calls: toolCalls,
  });
  return exitCode(ending);
}

function classifyResult(event: Extract<LoopEvent, { type: "result" }>, sawFinalize: boolean): Ending {
  // session_id is already stored on `captured` by the caller before this branch.
  switch (event.subtype) {
    case "success":
      if (event.is_error) return { kind: "runner_error", className: "SDKResult" };
      if (event.stop_reason === "refusal") return { kind: "runner_error", className: "refusal" };
      if (sawFinalize) return { kind: "authored" };
      return { kind: "ended_without_finalize" };
    case "error_max_turns":
      return { kind: "max_turns", turns: event.num_turns };
    case "error_max_budget_usd":
      return { kind: "stop_loss_usd", spent: event.total_cost_usd, cap: 0 };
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

function applyEnding(runDir: string, ending: Ending, cap: number): string {
  switch (ending.kind) {
    case "authored":
      return "authored";
    case "terminal":
      if (ending.prefix !== "no_progress:") writeFailure(runDir, ending.reason);
      return ending.prefix.slice(0, -1);
    case "max_turns":
      writeFailure(runDir, `max_turns: ${ending.turns}`);
      return "max_turns";
    case "stop_loss_usd":
      writeFailure(runDir, `stop_loss_usd: ${ending.spent} of ${cap}`);
      return "stop_loss_usd";
    case "stop_loss_minutes":
      if (!existingNoProgress(runDir)) writeFailure(runDir, `stop_loss_minutes: ${ending.minutes}`);
      return "stop_loss_minutes";
    case "ended_without_finalize":
      writeFailure(runDir, "no_progress: loop ended without finalize");
      return "ended_without_finalize";
    case "runner_error":
      writeFailure(runDir, `no_progress: runner_error ${ending.className}`);
      return "runner_error";
    default: {
      const unhandled: never = ending;
      throw new Error(`unhandled ending ${String(unhandled)}`);
    }
  }
}

function exitCode(ending: Ending): number {
  if (ending.kind === "authored") return 0;
  if (ending.kind === "runner_error") return 1;
  return 3;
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
): ToolContext {
  const intake = JSON.parse(fs.readFileSync(path.join(args.runDir, "intake.json"), "utf8")) as ToolContext["intake"];
  return {
    runDir: args.runDir,
    helpersDir: binding.helpers_dir,
    pythonCmd: binding.python_cmd,
    appiumPython: binding.appium_python,
    modelId: args.model,
    intake,
    execFile: exec,
  };
}

async function* liveLoop(prompt: string, options: ReturnType<typeof authorOptions>): AsyncIterable<LoopEvent> {
  // mirror:agent-loop.md#handle-the-result
  for await (const message of query({ prompt, options })) {
    if (message.type !== "result") continue;
    yield sdkResult(message);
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
