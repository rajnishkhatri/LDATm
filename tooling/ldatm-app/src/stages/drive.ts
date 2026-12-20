import fs from "node:fs";
import path from "node:path";

import { decide } from "../gate.js";
import { traceHelpers } from "../helper-trace.js";
import { writeFailure } from "../meta.js";
import type { AuthorLoop, ResumeToken, SegmentOutcome, SegmentStart } from "../ports/author-loop.js";
import type { AdmittedRun, LoopRun } from "../ports/stage.js";
import type { TraceSink } from "../ports/trace-sink.js";
import { writeSessionRecord } from "../session-record.js";
import { terminalReason } from "../terminal.js";
import { REGISTERED_TOOL_NAMES, callTool, readAskState, spawnHelper, type ExecFileFn, type ToolContext, type ToolIntake } from "../tools.js";
import type { Part, RowBody, RunCard, Usage } from "../wire/events.js";
import { codeForEnding, exitCodeFor, type RunEnding } from "../wire/reasons.js";
import { toolDispatcher, tracedDispatcher, type Handled } from "./dispatcher.js";

/**
 * The driver over the port (ADR 0028, rules 8 and 9; spec ldatm-author-port, AC-AP7.3, AC-AP7.11; plan §3.4). It owns
 * what the runner owns on the Claude path: the gate, the caps and the pause. It admits a segment, calls the loop, and
 * records a pause through the helpers' own `ask-open` and `pause`, with the token kept in the field that holds the
 * session id, as `<label>:<opaque>`. No new pause file is written and no helper changes. It imports no vendor package.
 *
 * Until track A there are two drivers: `runner.ts` for the Claude path and this one (risk R3). The stage function wraps
 * both, so the stage rows, the checks and the outcome are one piece of code.
 */

/** A read start gets the two tools the Claude path's read segment passes (`options.ts:66`). */
export const READ_TOOLS: readonly string[] = ["ask", "read_answer"];

/** The file the deferred ask's input is written to, for `ask-open --proposal`, as the runner writes it. */
const DEFERRED_INPUT_FILE = "deferred-tool-use.json";

/** setTimeout fires at once above this many milliseconds, so the limit is clamped to it. */
const MAX_TIMER_MS = 2 ** 31 - 1;

export interface DriveInput {
  args: { runDir: string; subjectsRoot: string; model: string; fixtureSource?: string; resume?: boolean };
  loop: AuthorLoop;
  /** The loop's name on the command line, for the `resumed` row. */
  loopName: string;
  helpers: { execFile: ExecFileFn; allowlistPath: string; pythonCmd: string; appiumPython: string; helpersDir: string; contractPath?: string };
  /** The Claude path's caps, which the composition root hands over: the turn cap, the read cap and the spend cap. */
  caps: { turns: number; readTurns: number; spendCap: (stopLossUsd: number) => number };
  /** Where model rows, tool rows and the pause rows go: the run's events writer. It never throws. */
  rows: (row: RowBody) => void;
  systemPrompt?: string;
  now?: () => number;
  log?: (line: string) => void;
}

/** What the segments before this one used, read from the pause state and `agent-session.json`. */
interface Prior {
  spentUsd: number;
  turns: number;
  activeMs: number;
  toolCalls: Array<{ name: string; exit_code: number }>;
}

/** What the driver saw through the dispatcher while a segment ran. The first ending it saw wins. */
interface Seen {
  finalized: boolean;
  ended?: RunEnding;
  deferred?: { callId: string; input: Record<string, unknown> };
  calls: Array<{ name: string; exit_code: number }>;
}

type Ended = { done: LoopRun };

export function drive(input: DriveInput): AdmittedRun {
  return async (admit, signal) => {
    const { args, loop } = input;
    const log = input.log ?? (() => {});
    const now = input.now ?? Date.now;
    const by = { agent: loop.label, model: args.model };
    const zero: Usage = { turns: 0, usd: 0, tool_calls: 0 };
    const end = (ending: RunEnding, usage: Usage = zero): LoopRun => ({ exit: exitCodeFor(codeForEnding(ending), "loop"), ending, usage });
    const h = input.helpers;

    const gate = await decide({
      runDir: args.runDir,
      subjectsRoot: args.subjectsRoot,
      allowlistPath: h.allowlistPath,
      pythonCmd: h.pythonCmd,
      helpersDir: h.helpersDir,
      execFile: h.execFile,
      contractPath: h.contractPath ?? path.join(h.helpersDir, "schemas", "stage-contract.json"),
      ...(args.fixtureSource !== undefined ? { fixtureSource: args.fixtureSource } : {}),
    });
    if (gate.decision === "refuse") {
      log(`refused before any loop call: ${gate.reason}`);
      return end({ kind: "gate_refused" });
    }
    if (!(await admit())) return end({ kind: "gate_refused" });

    const runDir = args.runDir;
    const intake = JSON.parse(fs.readFileSync(path.join(runDir, "intake.json"), "utf8")) as ToolIntake & { policies?: { stop_loss_usd?: unknown; stop_loss_minutes?: unknown } };
    const stopLossUsd = intake.policies?.stop_loss_usd;
    const stopLossMinutes = intake.policies?.stop_loss_minutes;
    if (typeof stopLossUsd !== "number" || typeof stopLossMinutes !== "number") throw new Error("intake policies.stop_loss_usd and stop_loss_minutes must be numbers");
    const cap = input.caps.spendCap(stopLossUsd);
    const limitMs = Math.min(Math.max((stopLossMinutes + 2) * 60_000, 0), MAX_TIMER_MS);
    const abort = new AbortController();
    signal.addEventListener("abort", () => abort.abort(), { once: true });
    const ctx: ToolContext = {
      runDir,
      helpersDir: h.helpersDir,
      pythonCmd: h.pythonCmd,
      appiumPython: h.appiumPython,
      modelId: args.model,
      ledgerPath: path.join(args.subjectsRoot, "ledger", "authored.jsonl"),
      intake,
      // The gate has passed, so the run folder is the run's own: each helper call is also logged there.
      execFile: traceHelpers(h.execFile, runDir),
      signal: abort.signal,
      ...(gate.fixtureSource !== undefined ? { fixtureSource: gate.fixtureSource } : {}),
      ...(gate.fixtureSha256 !== undefined ? { fixtureSha256: gate.fixtureSha256 } : {}),
      // ADR 0028, rule 10: finalize records the loop's own label.
      agent: loop.label,
    };
    const helper = (which: "python" | "appium", argv: string[]) => spawnHelper("author_observe_act.py", which, argv, ctx);
    const sessionOf = (token: ResumeToken | undefined): string => `${loop.label}:${token?.opaque ?? ""}`;

    /** Record what a segment used through the helper's `pause`, which keeps the open ask and the first deferred call. */
    const pauseAgain = async (openId: string, token: ResumeToken | undefined, used: Prior): Promise<boolean> => {
      const ran = await helper("appium", ["pause", "--run-dir", runDir, "--open-kind", "ask", "--open-id", openId, "--arm", "C", "--session-id", sessionOf(token), "--spend-usd", String(used.spentUsd), "--turns", String(used.turns)]);
      if (ran.code !== 0) log(`pause exited ${ran.code}: ${ran.stdout.trim()}`);
      return ran.code === 0;
    };

    /** One segment, with the dispatcher and the sink the driver builds for it. */
    const segment = async (start: SegmentStart, part: Part, allowed: readonly string[], caps: { turns: number; usd: number; ms: number }): Promise<{ out: SegmentOutcome; seen: Seen }> => {
      const seen: Seen = { finalized: false, calls: [] };
      const stop = new AbortController();
      const halt = (ending: RunEnding): void => {
        seen.ended ??= ending;
        stop.abort();
      };
      abort.signal.addEventListener("abort", () => stop.abort(), { once: true });
      let turn = 0;
      const trace: TraceSink = {
        modelTurn: (row) => {
          turn = row.turn;
          input.rows({ type: "model_turn", part: row.part, turn: row.turn, text: row.text, cut: false, stop_reason: row.stopReason ?? null });
        },
        thinking: (row) => {
          turn = row.turn;
          input.rows({ type: "thinking", part: row.part, turn: row.turn, text: row.text, cut: false });
        },
      };
      const handler = async (name: string, toolInput: unknown, callId: string): Promise<Handled> => {
        if (name === "ask" && typeof toolInput === "object" && toolInput !== null && !Array.isArray(toolInput)) {
          // As the Claude path's ask gate decides: no bound answer for this exact input defers the call and pauses.
          const state = await readAskState(toolInput as Record<string, unknown>, ctx);
          const waiting = "status" in state ? state.status === "pending" || state.status === "unasked" : state.refused === "answer_unbound" || state.refused === "answer_unreadable";
          if (waiting) {
            seen.deferred = { callId, input: toolInput as Record<string, unknown> };
            return { exit_code: 5, stdout: "", paused: "ask" };
          }
        }
        const result = await callTool(name, toolInput, ctx);
        if (name === "finalize" && result.exit_code === 5 && helperResult(result.stdout) === "awaiting_review") return { ...result, paused: "review" };
        return result;
      };
      const tools = tracedDispatcher(
        toolDispatcher(allowed, handler, {
          onResult: (name, result) => {
            seen.calls.push({ name, exit_code: result.exit_code });
            if (name === "finalize" && result.exit_code === 0) seen.finalized = true;
            if (result.paused === "review") halt({ kind: "paused_review" });
            const metaText = metaReason(runDir);
            const prefix = terminalReason(name, result.exit_code, result.stdout, metaText);
            if (prefix !== null) halt({ kind: "terminal", reason: copiedReason(prefix, result.stdout, metaText) });
          },
          onRefused: (name) => seen.calls.push({ name, exit_code: 2 }),
          onFault: (name, err) => {
            seen.calls.push({ name, exit_code: 1 });
            halt({ kind: "runner_error", className: err instanceof Error ? err.constructor.name : "Error" });
          },
        }),
        { write: input.rows, part, turn: () => turn },
      );
      const out = await loop.run({ runId: path.basename(path.resolve(runDir)), runDir, modelId: args.model, systemPrompt: input.systemPrompt ?? "", start, caps, tools, trace, signal: stop.signal });
      return { out, seen };
    };

    // --- A resume: the stored label must be this loop's (AC-AP7.3); a read start reads an answer text first. ---
    let prior: Prior = { spentUsd: 0, turns: 0, activeMs: 0, toolCalls: [] };
    let start: SegmentStart = { kind: "first", message: "" };
    let openId: string | undefined;
    if (args.resume === true) {
      const ready = await prepareResume();
      if ("done" in ready) return ready.done;
      ({ prior, start, openId } = ready);
    }
    async function prepareResume(): Promise<Ended | { prior: Prior; start: SegmentStart; openId: string }> {
      const state = readObject(path.join(runDir, "pause-state.json"));
      if (state === null) {
        if (readObject(path.join(runDir, "author-meta.json"))?.status === "awaiting_review") {
          log("the run awaits review: the helper applies the decision, never a loop; nothing to resume");
          return { done: end({ kind: "paused_review" }) };
        }
        log("--resume refused: the run has no pause-state.json");
        return { done: end({ kind: "gate_refused" }) };
      }
      const session = state.session_id;
      const label = `${loop.label}:`;
      if (typeof session !== "string" || !session.startsWith(label)) {
        log(`--resume refused: the pause was written by another loop, not ${loop.label}`);
        return { done: end({ kind: "gate_refused" }) };
      }
      const open = state.open as { kind?: unknown; id?: unknown } | undefined;
      if (open?.kind !== "ask" || typeof open.id !== "string" || open.id === "") {
        log("--resume refused: pause-state.json names no open ask");
        return { done: end({ kind: "gate_refused" }) };
      }
      const id = open.id;
      let token: ResumeToken = { adapter: loop.label, open: { kind: "ask", id }, opaque: session.slice(label.length) };
      const recorded = readObject(path.join(runDir, "agent-session.json"));
      let used: Prior = {
        spentUsd: typeof state.spend_usd === "number" ? state.spend_usd : 0,
        turns: typeof state.turns === "number" ? state.turns : 0,
        activeMs: typeof recorded?.active_s === "number" ? recorded.active_s * 1000 : 0,
        toolCalls: Array.isArray(recorded?.tool_calls) ? (recorded.tool_calls as Prior["toolCalls"]) : [],
      };
      const askStatus = async () => {
        const ran = await helper("python", ["ask-status", "--run-dir", runDir, "--ask-id", id]);
        return { code: ran.code, status: ran.code === 0 ? helperResult(ran.stdout) : null, stdout: ran.stdout };
      };
      let asked = await askStatus();
      if (asked.status === "to_read") {
        // AC-FA5.3, as on the Claude path: the person's answer text is read in a segment with no device tool.
        const spent = capsSpent(used, cap, input.caps.turns, limitMs);
        if (spent !== null) return { done: failBeforeLoop(spent) };
        const started = now();
        const read = await segment({ kind: "read", token, prompt: "" }, "read", READ_TOOLS, {
          turns: Math.min(input.caps.readTurns, input.caps.turns - used.turns),
          usd: cap - used.spentUsd,
          ms: limitMs - used.activeMs,
        });
        if (read.out.kind === "paused") token = read.out.token;
        used = after(used, read.out, read.seen, now() - started);
        if (!(await pauseAgain(id, token, used))) {
          writeFailure(runDir, "no_progress: runner_error pause", by);
          return { done: end({ kind: "runner_error", className: "pause" }) };
        }
        record(used, token, "read_segment");
        const sent = read.out.kind === "paused" || (read.out.kind === "stopped" && read.out.reason === "ended_without_finalize");
        if (!sent) {
          log(`the read segment ended ${read.out.kind}; the run stays paused`);
          return { done: end({ kind: "still_paused" }) };
        }
        asked = await askStatus();
      }
      if (asked.status === "pending" || asked.status === "to_read") {
        log(`no bound answer yet for ${id}; the run stays paused`);
        return { done: end({ kind: "still_paused" }) };
      }
      if (asked.status === "stopped") return { done: end({ kind: "terminal", reason: metaReason(runDir) ?? "ask_stopped:" }) };
      if (asked.status !== "answered") {
        log(`--resume refused: ask-status exited ${asked.code}`);
        return { done: end({ kind: "gate_refused" }) };
      }
      const spent = capsSpent(used, cap, input.caps.turns, limitMs);
      if (spent !== null) return { done: failBeforeLoop(spent) };
      const resumed = await helper("appium", ["resume", "--run-dir", runDir]);
      if (resumed.code === 5) return { done: end({ kind: "still_paused" }) };
      if (resumed.code !== 0) {
        log(`--resume refused: the helper's resume exited ${resumed.code}`);
        return { done: end({ kind: "gate_refused" }) };
      }
      input.rows({ type: "resumed", kind: "ask", open_id: id, agent: loop.label, loop: input.loopName, model_requested: args.model });
      return { prior: used, start: { kind: "resume", token, answer: asked.stdout.trim() }, openId: id };
    }

    function failBeforeLoop(reason: string): LoopRun {
      writeFailure(runDir, reason, by);
      log(`the run ended before a loop call: ${reason}`);
      return end({ kind: "terminal", reason });
    }

    function record(used: Prior, token: ResumeToken | undefined, endedBy: string): void {
      writeSessionRecord(runDir, { session_id: sessionOf(token), model_id: args.model, turn_count: used.turns, spend_usd: used.spentUsd, ended_by: endedBy, active_s: used.activeMs / 1000, tool_calls: used.toolCalls });
    }

    // --- The segment. ---
    const pinned = await helper("python", ["start-record", "--run-dir", runDir]);
    if (pinned.code !== 0) {
      writeFailure(runDir, "start_record_unavailable", by);
      return end({ kind: "terminal", reason: "start_record_unavailable" });
    }
    const started = now();
    const { out, seen } = await segment(start, "author", REGISTERED_TOOL_NAMES, {
      turns: input.caps.turns - prior.turns,
      usd: cap - prior.spentUsd,
      ms: limitMs - prior.activeMs,
    });
    const used = after(prior, out, seen, now() - started);
    const token = out.kind === "paused" ? out.token : start.kind === "first" ? undefined : start.token;
    let ending = seen.finalized ? ({ kind: "authored" } as RunEnding) : (seen.ended ?? fromOutcome(out, used));
    if (ending.kind === "deferred") ending = await openAsk(seen, token, used);
    else if (ending.kind === "paused_unavailable") ending = openId !== undefined && (await pauseAgain(openId, token, used)) ? ending : { kind: "runner_error", className: "pause" };

    const usage: Usage = { turns: out.usage.turns, usd: out.usage.usd, tool_calls: seen.calls.length };
    try {
      const reason = failureReason(ending, used, cap);
      if (reason !== null) writeFailure(runDir, reason, by);
      record(used, token, codeForEnding(ending));
    } catch (err) {
      log(`a record was not written: ${err instanceof Error ? err.message : "write failed"}`);
      return end({ kind: "runner_error", className: "record_write" }, usage);
    }
    return end(ending, usage);

    /** The deferred ask, recorded as the runner records it: its input as the proposal, then `ask-open` (plan §3.4). */
    async function openAsk(saw: Seen, paused: ResumeToken | undefined, total: Prior): Promise<RunEnding> {
      const deferred = saw.deferred;
      const stepIndex = deferred?.input.step_index;
      if (deferred === undefined || !Number.isInteger(stepIndex)) return { kind: "runner_error", className: "tool_deferred step_index" };
      try {
        fs.writeFileSync(path.join(runDir, DEFERRED_INPUT_FILE), JSON.stringify(deferred.input));
      } catch (err) {
        // DR-AP2: the pause's proposal could not be written, so no ask opens. A record write, as the runner records it.
        log(`${DEFERRED_INPUT_FILE} was not written: ${err instanceof Error ? err.message : "write failed"}`);
        return { kind: "runner_error", className: "record_write" };
      }
      const ran = await helper("appium", [
        "ask-open", "--run-dir", runDir, "--step-index", String(stepIndex), "--proposal", DEFERRED_INPUT_FILE,
        "--arm", "C", "--session-id", sessionOf(paused), "--spend-usd", String(total.spentUsd), "--turns", String(total.turns),
        "--tool-use-id", deferred.callId, "--tool-name", "ask",
      ]);
      if (ran.code !== 0) {
        log(`ask-open exited ${ran.code}: ${ran.stdout.trim()}`);
        const reason = metaReason(runDir);
        if (ran.code === 3 && reason !== null && reason.startsWith("no_progress: device_lost")) return { kind: "terminal", reason };
        return { kind: "runner_error", className: "ask_open" };
      }
      const state = readObject(path.join(runDir, "pause-state.json"));
      const open = state?.open as { id?: unknown } | undefined;
      input.rows({ type: "paused", kind: "ask", open_id: typeof open?.id === "string" ? open.id : "ask", step_index: stepIndex as number });
      return { kind: "deferred" };
    }
  };
}

/** What a segment's outcome ends the run as, when the driver saw nothing that ends it first. */
function fromOutcome(out: SegmentOutcome, used: Prior): RunEnding {
  switch (out.kind) {
    case "finalized":
      // The loop said it finished, but no finalize exited 0 through the dispatcher.
      return { kind: "ended_without_finalize" };
    case "paused":
      return out.pause === "ask" ? { kind: "deferred" } : out.pause === "review" ? { kind: "paused_review" } : { kind: "paused_unavailable" };
    case "stopped":
      return out.reason === "cancelled" ? { kind: "runner_error", className: "cancelled" } : { kind: out.reason };
    case "fault":
      // ADR 0028, rule 8: no further loop starts in this run after a usage-limit or an auth fault.
      if (out.class === "usage_limit" || out.class === "auth") return { kind: "api_stop", fault: out.class };
      return { kind: "runner_error", className: out.class };
    default: {
      const unhandled: never = out;
      throw new Error(`unhandled outcome ${String(unhandled)} after ${used.turns} turns`);
    }
  }
}

/** The `failure_reason` the runner writes for the same ending, or null when the ending writes none. */
function failureReason(ending: RunEnding, used: Prior, cap: number): string | null {
  switch (ending.kind) {
    case "terminal":
      return ending.reason.startsWith("no_progress:") ? null : ending.reason;
    case "max_turns":
      return `max_turns: ${used.turns}`;
    case "stop_loss_usd":
      return `stop_loss_usd: ${used.spentUsd} of ${cap}`;
    case "stop_loss_minutes":
      return `stop_loss_minutes: ${Math.floor(used.activeMs / 60_000)}`;
    case "ended_without_finalize":
      return "no_progress: loop ended without finalize";
    case "runner_error":
      return `no_progress: runner_error ${ending.className}`;
    case "api_stop":
      return `${ending.fault === "usage_limit" ? "api_usage_limit" : "api_auth"}: the loop reported a ${ending.fault} fault`;
    default:
      return null;
  }
}

function after(prior: Prior, out: SegmentOutcome, seen: Seen, ms: number): Prior {
  return { spentUsd: prior.spentUsd + out.usage.usd, turns: prior.turns + out.usage.turns, activeMs: prior.activeMs + ms, toolCalls: [...prior.toolCalls, ...seen.calls] };
}

/** The stop-loss already used up, as its failure reason, or null while every cap has room. */
function capsSpent(used: Prior, cap: number, turnCap: number, limitMs: number): string | null {
  if (cap - used.spentUsd <= 0) return `stop_loss_usd: ${used.spentUsd} of ${cap}`;
  if (turnCap - used.turns <= 0) return `max_turns: ${used.turns}`;
  if (limitMs - used.activeMs <= 0) return `stop_loss_minutes: ${Math.floor(used.activeMs / 60_000)}`;
  return null;
}

/** The reason the runner copies for a stop the helpers named (`runner.ts`, `copiedReason`). */
function copiedReason(prefix: string, stdout: string, metaText: string | null): string {
  if (prefix === "resolve_studio:") return stdout.trim();
  if (prefix === "no_progress:") return metaText ?? prefix;
  if (prefix === "prose_changed:" || prefix === "start_record_unavailable:") return prefix.slice(0, -1);
  const named = parseObject(stdout)?.reason;
  return typeof named === "string" ? named : prefix;
}

function metaReason(runDir: string): string | null {
  const reason = readObject(path.join(runDir, "author-meta.json"))?.failure_reason;
  return typeof reason === "string" ? reason : null;
}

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

/**
 * The run card of a loop behind the port (ADR 0027, rule 9; spec §6.1): what was asked for. The Claude path builds its
 * own in its shim; the fields are the same.
 */
export function portCard(input: { runDir: string; fixture: boolean; label: string; loopName: string; model: string; appDir: string; caps: { turns: number; spendCap: (usd: number) => number } }): RunCard {
  const intake = readObject(path.join(input.runDir, "intake.json")) ?? {};
  const object = (value: unknown): Record<string, unknown> => (typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Record<string, unknown>) : {});
  const target = object(intake.target);
  const policies = object(intake.policies);
  const skill = object(object(intake.provision).skill_tree);
  const packages: Record<string, string> = {};
  for (const [name, version] of Object.entries(object((readObject(path.join(input.appDir, "package.json")) ?? {}).dependencies))) if (typeof version === "string") packages[name] = version;
  packages.node = process.versions.node;
  let approved: string | null = null;
  try {
    const text = fs.readFileSync(path.join(input.runDir, "intake-approved.sha256"), "utf8").trim();
    approved = /^[0-9a-f]{64}$/.test(text) ? text : null;
  } catch {
    // Not every run has the file: the card says null.
  }
  const usd = policies.stop_loss_usd;
  const minutes = policies.stop_loss_minutes;
  return {
    type: "run_card",
    agent: input.label,
    loop: input.loopName,
    model_requested: input.model,
    platform: typeof target.platform === "string" ? target.platform : "unknown",
    fixture: input.fixture,
    skill_tree: { head: typeof skill.head === "string" ? skill.head : null, dirty: typeof skill.dirty === "boolean" ? skill.dirty : null },
    packages,
    tools_allowed: [...REGISTERED_TOOL_NAMES],
    caps: { turns: input.caps.turns, usd: typeof usd === "number" && usd > 0 ? input.caps.spendCap(usd) : 0, minutes: typeof minutes === "number" ? minutes : 0 },
    intake: { approved_sha256: approved, run_profile: typeof intake.run_profile === "string" ? intake.run_profile : null, policies },
  };
}
