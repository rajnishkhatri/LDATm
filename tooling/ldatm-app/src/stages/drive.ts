import fs from "node:fs";
import path from "node:path";

import { decide } from "../gate.js";
import { traceHelpers } from "../helper-trace.js";
import { INTAKE_REPORT_FILE, intakeUsage, writeReport, type IntakeReport } from "../intake-report.js";
import { writeFailure, type FailureAuthor } from "../meta.js";
import type { AuthorLoop, ResumeToken, SegmentOutcome, SegmentStart } from "../ports/author-loop.js";
import type { IntakeAgent } from "../ports/intake-agent.js";
import type { AdmittedRun, LoopRun } from "../ports/stage.js";
import type { AskReading } from "../ports/tool-dispatcher.js";
import type { TraceSink } from "../ports/trace-sink.js";
import { writeSessionRecord } from "../session-record.js";
import { terminalReason, type TerminalPrefix } from "../terminal.js";
import { REGISTERED_TOOL_NAMES, callTool, readAskState, spawnHelper, type ExecFileFn, type FixtureAct, type FixturePlan, type ToolContext, type ToolIntake } from "../tools.js";
import { userPrompt, type PromptIntake } from "../user-prompt.js";
import type { Part, RowBody, RunCard, Usage } from "../wire/events.js";
import type { RunEnding } from "../wire/reasons.js";
import { toolDispatcher, tracedDispatcher, type Handled } from "./dispatcher.js";

/**
 * The one driver (ADR 0028, rules 8 and 9; spec ldatm-author-port, AC-AP7.3, AC-AP7.11; spec
 * ldatm-author-claude-adapter, AC-CA1, AC-CA2.2, AC-CA3.5, AC-CA3.7, AC-CA7; plan §3.4). It owns the gate, the intake
 * seam, the caps, the pause and the records, for every loop behind the port. It admits a segment, calls the loop,
 * and records a pause through the helpers' own `ask-open` and `pause`. No new pause file is written and no helper
 * changes. It imports no vendor package.
 *
 * Since track A it is the only driver: `runner.ts`'s driver merged into it (task CA42), so the Claude path's endings,
 * reasons and records are the ones the runner wrote, and the parity record holds them (AC-CA1.3).
 */

/** A read start gets the two tools the Claude path's read segment passes (`options.ts:66`). */
export const READ_TOOLS: readonly string[] = ["ask", "read_answer"];

/** The file the deferred ask's input is written to, for `ask-open --proposal`, as the runner wrote it. */
const DEFERRED_INPUT_FILE = "deferred-tool-use.json";

/** The exit code of a paused run (AC-IB4.1); the helper's `PAUSED_EXIT` too. */
const PAUSED_EXIT = 5;

/** DR-AP2: an infrastructure stop. A batch must not start another run. */
const INFRA_STOP_EXIT = 4;

/** setTimeout fires at once above this many milliseconds, so the limit is clamped to it. */
const MAX_TIMER_MS = 2 ** 31 - 1;

/** The `failure_reason` `author_observe_act.py` writes when the device is lost (AC-AS5.2). */
const DEVICE_LOST = "no_progress: device_lost";

/** A paused call's id as a loop writes it: letters, digits, `_` and `-` only, so it is safe in a prompt. */
const CALL_ID = /^[A-Za-z0-9_-]{1,128}$/;

export interface DriveInput {
  args: { runDir: string; subjectsRoot: string; model: string; fixtureSource?: string; resume?: boolean; intake?: boolean };
  loop: AuthorLoop;
  /** The loop's name on the command line, for the `resumed` row. */
  loopName: string;
  helpers: { execFile: ExecFileFn; allowlistPath: string; pythonCmd: string; appiumPython: string; helpersDir: string; contractPath?: string };
  /** The caps the composition root hands over: the turn cap, the read cap and the spend cap. */
  caps: { turns: number; readTurns: number; spendCap: (stopLossUsd: number) => number };
  /** Where model rows, tool rows and the pause rows go: the run's events writer. It never throws. */
  rows: (row: RowBody) => void;
  systemPrompt?: string;
  /** AC-CA7.3: the intake agent, run on a first start only, and only when the composition root hands one. */
  intake?: IntakeAgent;
  /** How this loop's pauses are written and read. Absent: labelled pauses, and the ask called `ask`. */
  pauses?: PauseRules;
  /** The loop calls a model, so the log says "model call" where it names the first call a refusal came before. */
  callsModel?: boolean;
  now?: () => number;
  log?: (line: string) => void;
}

/** How a loop's pauses are written and read, which the composition root sets for the loop it builds. */
export interface PauseRules {
  /**
   * DR-CA3: the labels of the loops the composition root can build. A pause whose session id starts with none of them
   * was written by the loop whose pauses carry no label (`unlabelled`).
   */
  labels: readonly string[];
  /**
   * This loop's pauses carry its session id with no label, as they did before track A, so the helpers' files and
   * arguments stay as they are (AC-CA1.3, AC-CA1.4), and DR-CA3 reads them back as this loop's.
   */
  unlabelled: boolean;
  /**
   * The name this loop calls the ask tool by, when it recalls a paused call by its id on a resume (AC-CA3.8, AC-CA3.9):
   * a pause that names no such call is refused before `ask-status`, and a deferred call of another name opens no ask.
   */
  recall?: string;
  /**
   * The loop's own gate decides whether an ask waits (the Claude loop's PreToolUse gate, through `askState`), so the
   * driver reads the ask store for a call only when that gate handed it no reading: the helper is asked as often as
   * the runner asked it. Absent: the driver decides, for a loop with no gate (the scripted loop).
   */
  gated?: boolean;
}

/** What the segments before this one used, read from the pause state and `agent-session.json`. */
interface Prior {
  spentUsd: number;
  turns: number;
  activeMs: number;
  toolCalls: Array<{ name: string; exit_code: number }>;
}

/** The paused ask a resume goes back to. */
interface Paused {
  openId: string;
  token: ResumeToken;
  /** What `ask-status` said of the bound answer. */
  answer: string;
}

/**
 * How a segment or the run ends, with the detail the runner kept: each is a `RunEnding` (the stage function's type)
 * and holds what `failure_reason` is written from.
 */
export type Ending =
  | { kind: "authored" }
  | { kind: "terminal"; prefix?: TerminalPrefix; reason: string }
  | { kind: "max_turns"; turns: number }
  | { kind: "stop_loss_usd"; spent?: number }
  | { kind: "stop_loss_minutes"; minutes: number }
  | { kind: "ended_without_finalize" }
  | { kind: "runner_error"; className: string }
  | { kind: "api_stop"; fault: "usage_limit" | "auth"; line?: string }
  | { kind: "deferred"; deferred?: { id: string; name: string; input: Record<string, unknown> } }
  | { kind: "paused_review" }
  | { kind: "paused_unavailable" }
  | { kind: "gate_refused" }
  | { kind: "still_paused" };

/** What the driver saw through the dispatcher while a segment ran. The first ending it saw wins. */
interface Seen {
  finalized: boolean;
  ended?: Ending;
  /** The ask the handler deferred, for a loop with no gate of its own (the scripted loop). */
  deferred?: { callId: string; input: Record<string, unknown> };
  /** Each ask input the loop's own gate read through `askState`, by call id (plan §3.2). */
  asked: Map<string, Record<string, unknown>>;
  calls: Array<{ name: string; exit_code: number }>;
  fixtureActs: FixtureAct[];
  fixturePlans: FixturePlan[];
  /** A call's helper was killed by the loop's own stop: its fault is listed, and the loop's ending stands. */
  loopStopped?: boolean;
}

type RunIntake = ToolIntake &
  PromptIntake & {
    test_source?: { path?: unknown };
    policies?: { stop_loss_usd?: unknown; stop_loss_minutes?: unknown };
    target?: { platform?: unknown; build?: { bundle_id?: unknown } | null };
  };

export function drive(input: DriveInput): AdmittedRun {
  const once = async (admit: () => Promise<boolean>, signal: AbortSignal, abort: AbortController): Promise<LoopRun> => {
    const { args, loop } = input;
    const log = input.log ?? (() => {});
    const now = input.now ?? Date.now;
    const by: FailureAuthor = { agent: loop.label, model: args.model };
    const zero: Usage = { turns: 0, usd: 0, tool_calls: 0 };
    const done = (exit: number, ending: Ending, usage: Usage = zero): LoopRun => ({ exit, ending, usage });
    const rules: PauseRules = input.pauses ?? { labels: [loop.label], unlabelled: false };
    const askName = rules.recall ?? "ask";
    const call = input.callsModel === true ? "model call" : "loop call";
    const reported = loop.capabilities().spend === "reported";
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
      log(`refused before any ${call}: ${gate.reason}`);
      return done(2, { kind: "gate_refused" });
    }
    if (!(await admit())) return done(2, { kind: "gate_refused" });

    const runDir = args.runDir;
    const intake = JSON.parse(fs.readFileSync(path.join(runDir, "intake.json"), "utf8")) as RunIntake;
    const stopLossUsd = intake.policies?.stop_loss_usd;
    const stopLossMinutes = intake.policies?.stop_loss_minutes;
    if (typeof stopLossUsd !== "number" || typeof stopLossMinutes !== "number") throw new Error("intake policies.stop_loss_usd and stop_loss_minutes must be numbers");
    const prosePath = intake.test_source?.path;
    if (typeof prosePath !== "string" || prosePath === "") throw new Error("intake test_source.path is missing");
    // ADR 0026, AC-26.7: the intake agent's spend and time come off the run's stop-loss, on every segment. A resume
    // reads them from the report the first segment wrote; the first segment updates them once intake has run.
    let used = intakeUsage(runDir);
    const fullCap = input.caps.spendCap(stopLossUsd);
    const fullLimitMs = Math.min(Math.max((stopLossMinutes + 2) * 60_000, 0), MAX_TIMER_MS);
    let cap = fullCap - used.spentUsd;
    let limitMs = fullLimitMs - used.activeMs;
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

    /** The session id a pause and the record keep: the loop's log reference, else its token, labelled unless the loop's pauses carry none. */
    const sessionOf = (out: SegmentOutcome | undefined, token: ResumeToken | undefined): string => {
      if (out?.logRef !== undefined) return out.logRef;
      if (rules.unlabelled) return token?.opaque ?? "";
      return `${loop.label}:${token?.opaque ?? ""}`;
    };
    /** A segment's spend: a loop that reports its session's total gives the run's spend so far, which never goes back. */
    const spendAfter = (earlier: number, out: SegmentOutcome): number => (reported ? Math.max(out.usage.usd, earlier) : earlier + out.usage.usd);

    /** Record what a segment used through the helper's `pause`, which keeps the open ask and the first deferred call. */
    const pauseAgain = async (openId: string, sessionId: string, total: Prior, call: readonly string[] = []): Promise<boolean> => {
      const ran = await helper("appium", ["pause", "--run-dir", runDir, "--open-kind", "ask", "--open-id", openId, "--arm", "C", "--session-id", sessionId, "--spend-usd", String(total.spentUsd), "--turns", String(total.turns), ...call]);
      if (ran.code !== 0) log(`pause exited ${ran.code}: ${ran.stdout.trim()}`);
      return ran.code === 0;
    };

    /** One segment, with the dispatcher and the sink the driver builds for it. */
    const segment = async (start: SegmentStart, part: Part, allowed: readonly string[], caps: { turns: number; usd: number; ms: number }): Promise<{ out: SegmentOutcome; seen: Seen; ms: number }> => {
      const seen: Seen = { finalized: false, asked: new Map(), calls: [], fixtureActs: [], fixturePlans: [] };
      const stop = new AbortController();
      const halt = (ending: Ending): void => {
        seen.ended ??= ending;
        stop.abort();
      };
      abort.signal.addEventListener("abort", () => stop.abort(), { once: true });
      let turn = 0;
      const trace = modelRows(input.rows, (at) => {
        turn = at;
      });
      const late = { exit_code: 2, stdout: "", late: true } as const;
      /** Results that came back after the loop's own stop: the first ending stands, as in the runner (review finding 1). */
      const afterStop = new WeakSet<Handled>();
      const handler = async (name: string, toolInput: unknown, callId: string, asked?: AskReading, loopStop?: AbortSignal): Promise<Handled & { late?: true }> => {
        // A call made after the segment ended is listed with exit 2 and not run, as the runner's tool host did: ended by
        // the driver, or by the loop itself (its time cap, a cancel), which the loop's stop signal says.
        if (seen.ended !== undefined || stop.signal.aborted || loopStop?.aborted === true) return late;
        if (name === "ask" && rules.gated !== true && typeof toolInput === "object" && toolInput !== null && !Array.isArray(toolInput)) {
          // As the Claude path's ask gate decides: no bound answer for this exact input defers the call and pauses.
          // A loop whose own gate read the state already (askState) hands that reading here, so it is read once.
          const state = asked ?? (await readAskState(toolInput as Record<string, unknown>, ctx));
          const waiting = "status" in state ? state.status === "pending" || state.status === "unasked" : state.refused === "answer_unbound" || state.refused === "answer_unreadable";
          if (waiting) {
            seen.deferred = { callId, input: toolInput as Record<string, unknown> };
            return { exit_code: PAUSED_EXIT, stdout: "", paused: "ask" };
          }
        }
        // The loop's stop kills this call's helper, as the runner's abort did (its time cap, say); the loop's ending stands.
        const signals = loopStop !== undefined ? [ctx.signal, loopStop] : [ctx.signal];
        const result = await callTool(name, toolInput, { ...ctx, signal: AbortSignal.any(signals.filter((one): one is AbortSignal => one !== undefined)) }).catch((err: unknown) => {
          if (loopStop?.aborted === true) seen.loopStopped = true;
          throw err;
        });
        const handled: Handled = part === "author" && name === "finalize" && result.exit_code === PAUSED_EXIT && helperResult(result.stdout) === "awaiting_review" ? { ...result, paused: "review" } : result;
        // Read again after the await: the loop may have stopped while the helper ran.
        if (loopStopped(loopStop)) afterStop.add(handled);
        return handled;
      };
      const tools = tracedDispatcher(
        toolDispatcher(allowed, handler, {
          onResult: (name, result) => {
            if ((result as { late?: true }).late === true) {
              seen.calls.push({ name, exit_code: 2 });
              return;
            }
            seen.calls.push({ name, exit_code: result.exit_code });
            if (part !== "author") return;
            if (result.fixtureAct) seen.fixtureActs.push(result.fixtureAct);
            if (result.fixturePlan) seen.fixturePlans.push(result.fixturePlan);
            if (name === "finalize" && result.exit_code === 0) seen.finalized = true;
            // The loop stopped before this result came back: its ending was first, so the result ends nothing. A
            // finalize that exited 0 has still set `status: authored`, as it had in the runner.
            if (afterStop.has(result)) return;
            // AC-IB6.7: the run ends paused for review; the helper serves and applies the decision, never the model.
            if (result.paused === "review") {
              log(`paused for a person's review: ${String(parseObject(result.stdout)?.url)}`);
              halt({ kind: "paused_review" });
              return;
            }
            if (result.paused === "ask") return;
            const metaText = metaReason(runDir);
            const prefix = terminalReason(name, result.exit_code, result.stdout, metaText);
            if (prefix !== null) halt({ kind: "terminal", prefix, reason: copiedReason(prefix, result.stdout, metaText) });
          },
          onRefused: (name) => seen.calls.push({ name, exit_code: 2 }),
          // A handler that throws could not run its helper: a runner fault (plan §4).
          onFault: (name, err) => {
            seen.calls.push({ name, exit_code: 1 });
            // A helper the loop's own stop killed is not a runner fault: the loop's ending stands.
            if (seen.loopStopped === true) return;
            halt({ kind: "runner_error", className: errorClass(err) });
          },
        }, (askInput, callId) => {
          seen.asked.set(callId, askInput);
          return readAskState(askInput, ctx);
        }),
        { write: input.rows, part, turn: () => turn },
      );
      const out = await loop.run({ runId: path.basename(path.resolve(runDir)), runDir, modelId: args.model, systemPrompt: input.systemPrompt ?? "", start, caps, tools, trace, signal: stop.signal });
      // The segment's active time is the loop's own figure (the port's usage.ms), as the runner timed its query.
      return { out, seen, ms: out.usage.ms };
    };

    // --- A resume: the stored label must be this loop's (AC-AP7.3, DR-CA3); a read start reads an answer text first. ---
    let prior: Prior = { spentUsd: 0, turns: 0, activeMs: 0, toolCalls: [] };
    let paused: Paused | undefined;
    if (args.resume === true) {
      const ready = await prepareResume();
      if ("exit" in ready) return done(ready.exit, resumeEnding(ready.exit, runDir));
      ({ prior, paused } = ready);
    }

    const pinned = await helper("python", ["start-record", "--run-dir", runDir]);
    if (pinned.code !== 0) {
      writeFailure(runDir, "start_record_unavailable", by);
      log(`start record unavailable; the run ended before a ${call}`);
      return done(3, { kind: "terminal", reason: "start_record_unavailable" });
    }

    // --- The intake agent, on a first start only, through its seam (AC-CA7). ---
    let earlier: IntakeReport | null = null;
    if (paused === undefined && args.intake !== false && input.intake !== undefined) {
      const ran = await input.intake({
        runDir,
        prose: fs.readFileSync(prosePath, "utf8"),
        testPath: prosePath,
        platform: typeof intake.target?.platform === "string" ? intake.target.platform : null,
        appId: typeof intake.target?.build?.bundle_id === "string" ? intake.target.build.bundle_id : null,
        modelId: args.model,
        caps: { usd: cap, ms: limitMs },
        // AC-CA5.2: the intake agent's words are the run's model rows too, with the part `intake_agent` (review finding 4).
        trace: modelRows(input.rows),
        signal: abort.signal,
      });
      earlier = ran.report as IntakeReport;
      // AC-CA7.3: the driver writes the report the seam returned.
      try {
        writeReport(path.join(runDir, INTAKE_REPORT_FILE), earlier);
      } catch (err) {
        log(`${INTAKE_REPORT_FILE} was not written: ${err instanceof Error ? err.message : "write failed"}`);
      }
      log(`intake: ${ran.outcome}${ran.reason ? ` (${ran.reason})` : ""}; ${earlier.candidates.length} candidates, ${earlier.earlier_answers.length} earlier answers, cost ${ran.usage.usd.toFixed(2)} USD`);
      // AC-CA7.1, AC-AP2.2: after a usage-limit or auth fault the author would meet the same fault on its first call.
      if (ran.fault !== undefined) {
        writeFailure(runDir, apiStopReason(ran.fault.class, ran.fault.line), by);
        log(`the intake agent ended on an API ${ran.fault.class === "usage_limit" ? "usage limit" : "account fault"}; the author was not started`);
        return done(INFRA_STOP_EXIT, { kind: "api_stop", fault: ran.fault.class });
      }
      // AC-CA7.2: what the intake agent used comes off the caps before the author's first segment.
      used = intakeUsage(runDir);
      cap = fullCap - used.spentUsd;
      limitMs = fullLimitMs - used.activeMs;
      if (!(cap > 0) || !(limitMs > 0)) {
        writeFailure(runDir, `stop_loss_usd: intake left no budget (${used.spentUsd} of ${fullCap})`, by);
        log("the intake agent used up the run's stop-loss; the author was not started");
        return done(3, { kind: "stop_loss_usd" });
      }
    }

    // --- The segment. A resume skips the paused call and recalls it; the loop builds that message itself. ---
    const start: SegmentStart =
      paused !== undefined
        ? { kind: "resume", token: paused.token, answer: paused.answer }
        : { kind: "first", message: userPrompt(intake, fs.readFileSync(prosePath, "utf8"), earlier) };
    const { out, seen, ms } = await segment(start, "author", REGISTERED_TOOL_NAMES, {
      turns: input.caps.turns - prior.turns,
      usd: cap - prior.spentUsd,
      ms: limitMs - prior.activeMs,
    });
    const total: Prior = {
      spentUsd: spendAfter(prior.spentUsd, out),
      turns: prior.turns + out.usage.turns,
      activeMs: prior.activeMs + ms,
      toolCalls: [...prior.toolCalls, ...seen.calls],
    };
    const token = out.kind === "paused" ? out.token : paused?.token;
    const sessionId = sessionOf(out, token);
    // finalize exit 0 has set `status: authored`, which no later write changes, so the run is authored.
    let ending: Ending = seen.finalized ? { kind: "authored" } : (seen.ended ?? fromOutcome(out, total));
    if (ending.kind === "deferred") ending = await openAsk(out, seen, sessionId, total);
    else if (ending.kind === "paused_unavailable" && paused !== undefined) ending = await repause(paused, sessionId, total);

    let code = exitCode(ending);
    const reason = failureReason(ending, cap, runDir);
    try {
      if (reason !== null) writeFailure(runDir, reason, by);
    } catch (err) {
      log(`author-meta.json was not updated: ${err instanceof Error ? err.message : "write failed"}`);
      code = 1;
    }
    try {
      writeSessionRecord(runDir, {
        session_id: sessionId,
        model_id: args.model,
        turn_count: total.turns,
        spend_usd: total.spentUsd,
        ...(out.usage.usdMissing === true ? { spend_missing: true } : {}),
        ended_by: endedBy(ending),
        active_s: total.activeMs / 1000,
        tool_calls: total.toolCalls,
        ...(args.fixtureSource !== undefined ? { fixture_acts: seen.fixtureActs, fixture_plans: seen.fixturePlans } : {}),
      });
    } catch (err) {
      log(`agent-session.json was not written: ${err instanceof Error ? err.message : "write failed"}`);
      code = 1;
    }
    const usage: Usage = { turns: Math.max(0, total.turns - prior.turns), usd: Math.max(0, total.spentUsd - prior.spentUsd), tool_calls: seen.calls.length };
    // A record that could not be written turns the exit into 1, a runner fault, whatever the loop's own ending.
    return done(code, code === exitCode(ending) ? ending : { kind: "runner_error", className: "record_write" }, usage);

    /**
     * `--resume` (permission policy row "Paused exit and --resume"): no device segment until `ask-status` reports a
     * bound answer and the helper's `resume` reports `matched` or `rebuilt`. When the latest submit is an answer text
     * nobody has read (`to_read`), a read segment runs first. Returns the exit code instead when the run stays paused,
     * ends, or is refused. It is the one function here that reads the vendor's words in the helper's pause file (DR-CA2).
     */
    async function prepareResume(): Promise<{ exit: number } | { prior: Prior; paused: Paused }> {
      const state = readObject(path.join(runDir, "pause-state.json"));
      if (state === null) {
        if (readObject(path.join(runDir, "author-meta.json"))?.status === "awaiting_review") {
          log("the run awaits review: the helper applies the decision (review-status), never a model; nothing to resume");
          return { exit: PAUSED_EXIT };
        }
        log("--resume refused: the run has no pause-state.json");
        return { exit: 2 };
      }
      const open = state.open as { kind?: unknown; id?: unknown } | undefined;
      const stored = state.session_id;
      if (open?.kind !== "ask" || typeof open.id !== "string" || open.id === "" || state.arm !== "C" || typeof stored !== "string" || stored === "") {
        log("--resume refused: pause-state.json names no arm C ask with a session_id");
        return { exit: 2 };
      }
      // DR-CA3: a session id that starts with a known label is that loop's; one that starts with none is the unlabelled loop's.
      const owner = pauseOwner(stored, rules.labels);
      const mine = owner === null ? rules.unlabelled : owner === loop.label;
      if (!mine) {
        log(`--resume refused: the pause was written by another loop, not ${loop.label}`);
        return { exit: 2 };
      }
      const opaque = owner === null ? stored : stored.slice(owner.length + 1);
      const call = state.deferred_tool_use as { id?: unknown; name?: unknown } | undefined;
      const named = typeof call?.id === "string" && CALL_ID.test(call.id) && call.name === askName;
      // A loop that recalls the paused call by its id needs one: the id goes into its prompt, so only an id's own
      // characters are accepted.
      if (rules.recall !== undefined && !named) {
        log("--resume refused: pause-state.json names no deferred ask call to recall");
        return { exit: 2 };
      }
      const openId: string = open.id;
      const callOf = named ? { callId: call?.id as string, callName: askName } : {};
      let token: ResumeToken = { adapter: loop.label, open: { kind: "ask", id: openId, ...callOf }, opaque };
      const askStatus = () => helper("python", ["ask-status", "--run-dir", runDir, "--ask-id", openId]);
      const recorded = readObject(path.join(runDir, "agent-session.json"));
      let before: Prior = {
        spentUsd: typeof state.spend_usd === "number" ? state.spend_usd : 0,
        turns: typeof state.turns === "number" ? state.turns : 0,
        activeMs: typeof recorded?.active_s === "number" ? recorded.active_s * 1000 : 0,
        toolCalls: Array.isArray(recorded?.tool_calls) ? (recorded.tool_calls as Prior["toolCalls"]) : [],
      };
      let asked = await askStatus();
      let read = false;
      if (asked.code === 0 && helperResult(asked.stdout) === "to_read") {
        // AC-FA5.3: the latest submit is an answer text nobody has read. The run's agent reads it in a read segment,
        // before any device session opens. A segment with no cap left never calls the loop.
        const spent = capsSpent(before, cap, input.caps.turns, limitMs);
        if (spent !== null) return endBeforeLoop(spent);
        log(`${openId}: the person answered in their own words; the agent reads the answer before the device resumes`);
        const segmentRead = await readSegment(token, before);
        if ("exit" in segmentRead) return segmentRead;
        ({ before, token } = segmentRead);
        if (!segmentRead.sent) {
          // Any result other than success leaves the run paused, never success (permission policy row).
          log(`the read segment ended without success (${segmentRead.why}); the run stays paused`);
          // AC-FA6.3: the reading may have bound before the segment ended. The next --resume finds `answered` and reads
          // nothing, so the reading's sentence is printed here, in the run that bound it, or never.
          const left = await askStatus();
          if (left.code === 0 && helperResult(left.stdout) === "answered") log(`${boundLine(openId, left.stdout)} No form is open: run --resume again to go on.`);
          return { exit: PAUSED_EXIT };
        }
        read = true;
        asked = await askStatus();
      }
      const status = helperResult(asked.stdout);
      const why = parseObject(asked.stdout)?.reason;
      if (asked.code === 0 && status === "to_read") {
        log(`${openId}: the read segment sent no reading that code accepted; the run stays paused, and the next --resume reads again`);
        return { exit: PAUSED_EXIT };
      }
      if (asked.code === 0 && status === "pending") {
        // AC-FA5.5: after a read, the reading needs a confirm or asks the person back, and the helper served the next form.
        log(read ? `${openId}: the reading needs the person: ${String(parseObject(asked.stdout)?.url)}; the run stays paused` : `no bound answer yet for ${openId}; the run stays paused`);
        return { exit: PAUSED_EXIT };
      }
      if (asked.code === 2 && (why === "answer_unbound" || why === "answer_unreadable")) {
        log(`${openId}: ${String(why)}; the answer was set aside and the run stays paused`);
        return { exit: PAUSED_EXIT };
      }
      if (asked.code === 0 && status === "stopped") {
        log(`${openId}: the person chose to stop the run; the helper recorded attempted_and_failed`);
        return { exit: 3 };
      }
      if (asked.code !== 0 || status !== "answered") {
        log(`--resume refused: ask-status exited ${asked.code} (${asked.stdout.trim()})`);
        return { exit: 2 };
      }
      // AC-FA6.3: a checked reading bound with no confirm. Its sentence is printed for the person who is not asked again.
      if (read) log(boundLine(openId, asked.stdout));
      // Caps across a resume: one run's stop-loss holds, so a segment with nothing left never calls the loop.
      const spent = capsSpent(before, cap, input.caps.turns, limitMs);
      if (spent !== null) return endBeforeLoop(spent);
      const resumed = await helper("appium", ["resume", "--run-dir", runDir]);
      if (resumed.code === PAUSED_EXIT) {
        log(`${String(parseObject(resumed.stdout)?.reason ?? "resume_blocked")}; the run stays paused`);
        return { exit: PAUSED_EXIT };
      }
      if (resumed.code !== 0) {
        log(`--resume refused: the helper's resume exited ${resumed.code} (${resumed.stdout.trim()})`);
        return { exit: 2 };
      }
      input.rows({ type: "resumed", kind: "ask", open_id: openId, agent: loop.label, loop: input.loopName, model_requested: args.model });
      return { prior: before, paused: { openId, token, answer: asked.stdout.trim() } };
    }

    /**
     * The read segment (free-text spec AC-FA5.3 to AC-FA5.6): one segment on the paused session with the read tools only,
     * in which the run's agent calls `ask` again and sends its reading through `read_answer`. Whatever it ends as, what it
     * used is recorded, through the helper's `pause` and in `agent-session.json`. `sent` only for an ending that is
     * today's `success`: the caller reads `ask-status` again to see what the reading did.
     */
    async function readSegment(token: ResumeToken, before: Prior): Promise<{ exit: number } | { before: Prior; token: ResumeToken; sent: boolean; why: string }> {
      const read = await segment({ kind: "read", token, prompt: "" }, "read", READ_TOOLS, {
        turns: Math.min(input.caps.readTurns, input.caps.turns - before.turns),
        usd: cap - before.spentUsd,
        ms: limitMs - before.activeMs,
      });
      // The read segment's session goes on (its token's opaque part), but the call to recall stays the one the run paused
      // on: an ask the read segment deferred opens no form, so its call is not the proposal's (review finding 2).
      const next: ResumeToken = read.out.kind === "paused" ? { ...token, opaque: read.out.token.opaque } : token;
      // AC-FA5.6: a read segment the loop could not cost still started a model turn: it counts as one, as today.
      if (read.out.usage.usdMissing === true) log("the read segment gave no result event: it is counted as one turn, and its cost is unknown");
      const after: Prior = {
        spentUsd: spendAfter(before.spentUsd, read.out),
        turns: before.turns + read.out.usage.turns,
        activeMs: before.activeMs + read.ms,
        toolCalls: [...before.toolCalls, ...read.seen.calls],
      };
      const sessionId = sessionOf(read.out, next);
      // The spend is recorded before anything else is decided: one run's stop-loss holds across every resume.
      if (!(await pauseAgain(token.open.id, sessionId, after))) {
        writeFailure(runDir, "no_progress: runner_error pause", by);
        return { exit: 1 };
      }
      try {
        writeSessionRecord(runDir, { session_id: sessionId, model_id: args.model, turn_count: after.turns, spend_usd: after.spentUsd, ended_by: "read_segment", active_s: after.activeMs / 1000, tool_calls: after.toolCalls });
      } catch (err) {
        log(`agent-session.json was not written: ${err instanceof Error ? err.message : "write failed"}`);
        return { exit: 1 };
      }
      const { sent, why } = readSent(read.out, read.seen);
      if (sent && read.out.kind === "paused") log("an ask deferred in the read segment opens no form; the open ask decides what follows");
      return { before: after, token: next, sent, why };
    }

    function endBeforeLoop(reason: string): { exit: number } {
      writeFailure(runDir, reason, by);
      log(`--resume ended the run before a ${call}: ${reason}`);
      return { exit: 3 };
    }

    /**
     * The deferred ask, recorded as the runner recorded it: its input as the proposal, then `ask-open` serves the form,
     * appends the ask with the input's sha256, and pauses with the session id and the paused call (AC-CA3.8).
     */
    async function openAsk(paused: SegmentOutcome, saw: Seen, sessionId: string, at: Prior): Promise<Ending> {
      const open = paused.kind === "paused" ? paused.token.open : undefined;
      const named = open?.callId !== undefined && open.callName !== undefined;
      const callId = open?.callId ?? saw.deferred?.callId;
      const callName = open?.callName ?? askName;
      const askInput = callId !== undefined ? (saw.asked.get(callId) ?? (saw.deferred?.callId === callId ? saw.deferred.input : undefined) ?? open?.input) : undefined;
      if (callName !== askName) return { kind: "runner_error", className: `tool_deferred ${callName}` };
      const stepIndex = askInput?.step_index;
      if (callId === undefined || askInput === undefined || !Number.isInteger(stepIndex)) return { kind: "runner_error", className: "tool_deferred step_index" };
      try {
        fs.writeFileSync(path.join(runDir, DEFERRED_INPUT_FILE), JSON.stringify(askInput));
      } catch (err) {
        // DR-AP2: the pause's proposal could not be written, so no ask opens. A record write, as the meta and session writes.
        log(`${DEFERRED_INPUT_FILE} was not written: ${err instanceof Error ? err.message : "write failed"}`);
        return { kind: "runner_error", className: "record_write" };
      }
      const ran = await helper("appium", [
        "ask-open", "--run-dir", runDir, "--step-index", String(stepIndex), "--proposal", DEFERRED_INPUT_FILE,
        "--arm", "C", "--session-id", sessionId, "--spend-usd", String(at.spentUsd), "--turns", String(at.turns),
        "--tool-use-id", callId, "--tool-name", callName,
      ]);
      if (ran.code !== 0) {
        log(`ask-open exited ${ran.code}: ${ran.stdout.trim()}`);
        // AC-AS10.7: the helper found the device lost and ended the run itself. Its reason stands, and exit is 3.
        const reason = metaReason(runDir);
        if (ran.code === 3 && reason !== null && reason.startsWith(DEVICE_LOST)) return { kind: "terminal", prefix: "no_progress:", reason };
        return { kind: "runner_error", className: "ask_open" };
      }
      const opened = parseObject(ran.stdout);
      log(`paused for a person's answer to ${String(opened?.ask_id)}: ${String(opened?.url)}`);
      const state = readObject(path.join(runDir, "pause-state.json"));
      const openState = state?.open as { id?: unknown } | undefined;
      input.rows({ type: "paused", kind: "ask", open_id: typeof openState?.id === "string" ? openState.id : "ask", step_index: stepIndex as number });
      // A loop that named the paused call keeps it in the ending, as the runner's ending held the SDK's deferred call.
      return named ? { kind: "deferred", deferred: { id: callId, name: callName, input: askInput } } : { kind: "deferred" };
    }

    /**
     * The resumed loop lost the paused call: pause again on the same ask, so `--resume` still finds it. The helper's
     * `resume` removed pause-state.json before this segment, so the paused call is passed again, with its input from
     * the file `openAsk` wrote when the ask was deferred.
     */
    async function repause(was: Paused, sessionId: string, at: Prior): Promise<Ending> {
      const call = was.token.open.callId !== undefined ? ["--tool-use-id", was.token.open.callId, "--tool-name", was.token.open.callName ?? askName, "--proposal", DEFERRED_INPUT_FILE] : [];
      if (!(await pauseAgain(was.openId, sessionId, at, call))) return { kind: "runner_error", className: "pause" };
      log("the deferred tool was not in the resumed session; the run stays paused");
      return { kind: "paused_unavailable" };
    }
  };
  // When the run ends, a helper still running is killed: every helper of the run had this signal, as the runner's
  // query's abort was every helper's.
  return async (admit, signal) => {
    const abort = new AbortController();
    try {
      return await once(admit, signal, abort);
    } finally {
      abort.abort();
    }
  };
}

/** Whether a loop's stop signal has aborted, read at the moment of the call (not narrowed across an await). */
function loopStopped(signal: AbortSignal | undefined): boolean {
  return signal?.aborted === true;
}

/** The sink a loop or the intake seam writes its model rows to: the run's rows, with the turn each row names. */
function modelRows(rows: (row: RowBody) => void, onTurn: (turn: number) => void = () => {}): TraceSink {
  return {
    modelTurn: (row) => {
      onTurn(row.turn);
      rows({ type: "model_turn", part: row.part, turn: row.turn, text: row.text, cut: false, stop_reason: row.stopReason ?? null });
    },
    thinking: (row) => {
      onTurn(row.turn);
      rows({ type: "thinking", part: row.part, turn: row.turn, text: row.text, cut: false });
    },
  };
}

/** DR-CA3: the known label a pause's session id starts with (`<label>:`), the longest first; null when it starts with none. */
function pauseOwner(sessionId: string, labels: readonly string[]): string | null {
  return [...labels].sort((a, b) => b.length - a.length).find((label) => sessionId.startsWith(`${label}:`)) ?? null;
}

/**
 * What a segment's outcome ends the run as, when the driver saw nothing that ends it first (DR-CA1's last column).
 * `used` is the run's total after the segment. Exported for FF-28.13.
 */
export function fromOutcome(out: SegmentOutcome, used: Prior): Ending {
  switch (out.kind) {
    case "finalized":
      // The loop said it finished, but no finalize exited 0 through the dispatcher.
      return { kind: "ended_without_finalize" };
    case "paused":
      return out.pause === "ask" ? { kind: "deferred" } : out.pause === "review" ? { kind: "paused_review" } : { kind: "paused_unavailable" };
    case "stopped":
      if (out.reason === "cancelled") return { kind: "runner_error", className: "cancelled" };
      if (out.reason === "max_turns") return { kind: "max_turns", turns: out.usage.turns };
      if (out.reason === "stop_loss_usd") return { kind: "stop_loss_usd", spent: out.usage.usd };
      if (out.reason === "stop_loss_minutes") return { kind: "stop_loss_minutes", minutes: Math.floor(used.activeMs / 60_000) };
      return { kind: out.reason };
    case "fault":
      // ADR 0028, rule 8: no further loop starts in this run after a usage-limit or an auth fault.
      if (out.class === "usage_limit" || out.class === "auth") return { kind: "api_stop", fault: out.class, line: out.reason };
      // DR-CA1: the reason the runner wrote (`SDKResult (…)`, `error_during_execution`, an error's class) stands.
      return { kind: "runner_error", className: out.class === "other" ? out.reason : out.class };
    default: {
      const unhandled: never = out;
      throw new Error(`unhandled outcome ${String(unhandled)} after ${used.turns} turns`);
    }
  }
}

/** A read segment sent its reading when it ended as today's `success` did: stopped at the turn's end, or on a deferred ask. */
function readSent(out: SegmentOutcome, seen: Seen): { sent: boolean; why: string } {
  if (seen.ended !== undefined) return { sent: false, why: seen.ended.kind === "runner_error" ? `runner_error ${seen.ended.className}` : seen.ended.kind };
  if (out.kind === "stopped" && out.reason === "ended_without_finalize" && out.unsuccessful !== true) return { sent: true, why: "" };
  if (out.kind === "paused" && out.pause === "ask") return { sent: true, why: "" };
  if (out.kind === "paused") return { sent: false, why: out.pause === "unavailable" ? "tool_deferred_unavailable" : out.pause };
  if (out.kind === "fault") return { sent: false, why: out.reason };
  return { sent: false, why: out.kind === "stopped" ? out.reason : out.kind };
}

/** A resume that ended before its device segment, read from its exit code and from what the helpers wrote. */
function resumeEnding(exit: number, runDir: string): Ending {
  if (exit === PAUSED_EXIT) {
    const review = readObject(path.join(runDir, "pause-state.json")) === null && readObject(path.join(runDir, "author-meta.json"))?.status === "awaiting_review";
    return review ? { kind: "paused_review" } : { kind: "still_paused" };
  }
  // A person's stop, or a cap already spent: the helper or the driver stored the reason.
  if (exit === 3) return { kind: "terminal", reason: metaReason(runDir) ?? "" };
  if (exit === 1) return { kind: "runner_error", className: "pause" };
  return { kind: "gate_refused" };
}

/** AC-AP2.4: the reason's prefix names the class, and the loop's own line follows, so the class can be worked out again. */
export function apiStopReason(fault: "usage_limit" | "auth", line: string): string {
  return `${fault === "usage_limit" ? "api_usage_limit" : "api_auth"}: ${line}`;
}

/** The `failure_reason` the runner wrote for an ending, or null when the ending writes none. */
function failureReason(ending: Ending, cap: number, runDir: string): string | null {
  switch (ending.kind) {
    case "terminal":
      return ending.prefix === "no_progress:" || (ending.prefix === undefined && ending.reason.startsWith("no_progress:")) ? null : ending.reason;
    case "max_turns":
      return `max_turns: ${ending.turns}`;
    case "stop_loss_usd":
      return `stop_loss_usd: ${ending.spent ?? 0} of ${cap}`;
    case "stop_loss_minutes":
      return existingNoProgress(runDir) ? null : `stop_loss_minutes: ${ending.minutes}`;
    case "ended_without_finalize":
      return "no_progress: loop ended without finalize";
    case "runner_error":
      return `no_progress: runner_error ${ending.className}`;
    case "api_stop":
      return apiStopReason(ending.fault, ending.line ?? ending.fault);
    default:
      // Authored, or paused: neither authored nor failed. The helper owns pause-state.json and the review (AC-IB4.1).
      return null;
  }
}

function endedBy(ending: Ending): string {
  if (ending.kind === "terminal") return ending.prefix !== undefined ? ending.prefix.slice(0, -1) : "terminal";
  if (ending.kind === "deferred") return "tool_deferred";
  if (ending.kind === "paused_review") return "awaiting_review";
  if (ending.kind === "paused_unavailable") return "tool_deferred_unavailable";
  if (ending.kind === "api_stop") return ending.fault === "usage_limit" ? "api_usage_limit" : "api_auth";
  return ending.kind;
}

function exitCode(ending: Ending): number {
  if (ending.kind === "authored") return 0;
  if (ending.kind === "runner_error") return 1;
  if (ending.kind === "api_stop") return INFRA_STOP_EXIT;
  if (ending.kind === "gate_refused") return 2;
  if (ending.kind === "deferred" || ending.kind === "paused_review" || ending.kind === "paused_unavailable" || ending.kind === "still_paused") return PAUSED_EXIT;
  return 3;
}

/** The stop-loss already used up, as its failure reason, or null while every cap has room. */
function capsSpent(used: Prior, cap: number, turnCap: number, limitMs: number): string | null {
  if (cap - used.spentUsd <= 0) return `stop_loss_usd: ${used.spentUsd} of ${cap}`;
  if (turnCap - used.turns <= 0) return `max_turns: ${used.turns}`;
  if (limitMs - used.activeMs <= 0) return `stop_loss_minutes: ${Math.floor(used.activeMs / 60_000)}`;
  return null;
}

/** AC-FA6.3: what the terminal says when a checked reading bound with no confirm: the reading's own sentence. */
function boundLine(openId: string, askStatusStdout: string): string {
  const summary = parseObject(askStatusStdout)?.summary;
  return `${openId}: the agent's reading bound with no confirm. It read the answer as: ${typeof summary === "string" ? summary : "(no sentence was recorded)"}`;
}

/** The reason the runner copied for a stop the helpers named. */
function copiedReason(prefix: TerminalPrefix, stdout: string, metaText: string | null): string {
  if (prefix === "resolve_studio:") return stdout.trim();
  if (prefix === "no_progress:") return metaText ?? prefix;
  if (prefix === "prose_changed:" || prefix === "start_record_unavailable:") return prefix.slice(0, -1);
  const named = parseObject(stdout)?.reason;
  return typeof named === "string" ? named : prefix;
}

function existingNoProgress(runDir: string): boolean {
  const reason = metaReason(runDir);
  return reason !== null && reason.startsWith("no_progress:");
}

function errorClass(err: unknown): string {
  return err instanceof Error ? err.constructor.name : "Error";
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
 * own in `adapters/claude-sdk/card.ts`; the fields are the same.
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
