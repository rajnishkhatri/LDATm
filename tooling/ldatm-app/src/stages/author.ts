import fs from "node:fs";
import path from "node:path";

import type { AdmittedRun, LoopRun, StageFn, StageOutcome, StageRecorder } from "../ports/stage.js";
import type { CheckIds, RunCard } from "../wire/events.js";
import { REASONS, codeForEnding, exitCodeFor, type ReasonCode } from "../wire/reasons.js";
import type { CheckRequest, ContractCheck } from "./contract.js";

/** What the composition root hands the author stage (ADR 0028, rule 6). Nothing here names an adapter. */
export interface AuthorStageInput {
  /** Opens the run's events file. Called only once the gate has taken the run folder as the run's own. */
  openEvents: (run: { runId: string; runDir: string }) => StageRecorder;
  /** The run card, built once the gate has passed (AC-AP5.5). */
  card: () => RunCard;
  /** The loop's run: on the Claude path, the runner through its shim. */
  run: AdmittedRun;
  mode: "start" | "resume";
  /** The contract check (ADR 0029). */
  check: ContractCheck;
  /** The seal ledger the exit check verifies against (AC-AP6.6). */
  ledger?: string;
  now?: () => number;
}

/**
 * The author stage (spec ldatm-author-port, AC-AP5.5, AC-AP5.6, AC-AP6.10): the card when there is none, a start row,
 * the run it is handed, and an end row with a typed outcome. The exit code is the runner's own. Tracing never stops or
 * changes the run (ADR 0027, rule 8): the writer swallows its own errors, and a card that can't be built is skipped.
 */
export async function runAuthorStage(
  run: { runId: string; runDir: string },
  signal: AbortSignal,
  input: AuthorStageInput,
): Promise<{ outcome: StageOutcome; exit: number }> {
  const now = input.now ?? Date.now;
  const started = now();
  let events: StageRecorder | undefined;
  // Set when the entry check refuses the run, or can't run: the loop never starts (AC-AP6.1, AC-AP6.3).
  let refused: { code: "entry_check_failed" | "check_unavailable"; ids: string[] } | undefined;
  const admit = async (): Promise<boolean> => {
    // The gate has taken the folder as the run's own. The entry check reads it before this stage writes anything.
    const entry = await ask(input.check, { side: "entry", runDir: run.runDir, mode: input.mode, ...ledger(input) });
    events = input.openEvents(run);
    if (!events.hasCard()) {
      const card = buildCard(input.card);
      if (card !== null) events.write(card);
    }
    events.write({ type: "stage_started", mode: input.mode, entry: entry.ids });
    if (entry.result === "blocked") refused = { code: "entry_check_failed", ids: entry.ids.blocked };
    if (entry.result === "unavailable") refused = { code: "check_unavailable", ids: [] };
    return refused === undefined;
  };

  let loop: LoopRun | undefined;
  let threw = false;
  try {
    loop = await input.run(admit, signal);
  } catch {
    // DR-AP2: a throw before `admit` is a refusal, exit 2, as before. A throw after it is a driver fault once the
    // segment has started: it ends runner_error, exit 1. Its usage is lost with the throw, so the end row says zero.
    loop = undefined;
    threw = true;
  }

  let code: ReasonCode;
  let exit: number;
  let checks: string[] = [];
  let exitIds: CheckIds = { blocked: [], warned: [] };
  if (refused !== undefined) {
    // AC-AP5.6: no exit check runs, so the end row's lists name the entry rules that refused the run.
    code = refused.code;
    exit = exitCodeFor(code, "entry");
    checks = refused.ids;
    exitIds = { blocked: refused.ids, warned: [] };
  } else if (loop === undefined && threw && events !== undefined) {
    // AC-AP6.10: no exit check, since the loop reported no state for the files to show.
    code = "runner_error";
    exit = exitCodeFor(code, "loop");
  } else if (loop === undefined) {
    code = "gate_refused";
    exit = 2;
  } else {
    code = codeForEnding(loop.ending);
    exit = loop.exit;
    if (events !== undefined && code !== "gate_refused") {
      // AC-AP6.2, AC-AP6.8: the files must show the state the loop reported. A block or a checker that can't run
      // changes the outcome and the exit code, and no file: the stage writes only its events.
      const claimed = REASONS[code].outcome;
      const out = await ask(input.check, { side: "exit", runDir: run.runDir, mode: input.mode, claimed, ...ledger(input) });
      exitIds = out.ids;
      if (out.result === "blocked") {
        code = "exit_check_failed";
        exit = exitCodeFor(code, "exit");
        checks = out.ids.blocked;
      } else if (out.result === "unavailable") {
        code = "check_unavailable";
        exit = exitCodeFor(code, "exit");
      }
    }
  }
  const outcome = toOutcome(code, run.runDir, checks);
  if (events !== undefined) {
    const { dropped, damaged } = events.counts();
    const cls = REASONS[code].class;
    events.write({
      type: "stage_ended",
      outcome: outcome.outcome,
      reason: code,
      ...(cls !== null ? { class: cls } : {}),
      ms: Math.max(0, now() - started),
      usage: loop?.usage ?? { turns: 0, usd: 0, tool_calls: 0 },
      exit: exitIds,
      dropped_rows: dropped,
      damaged_rows: damaged,
    });
  }
  return { outcome, exit };
}

/** One contract check, as the stage reads it: passed, blocked, or a checker that couldn't be used. */
async function ask(
  check: ContractCheck,
  request: CheckRequest,
): Promise<{ result: "passed" | "blocked" | "unavailable"; ids: CheckIds }> {
  let got;
  try {
    got = await check(request);
  } catch {
    // A check function that throws is a checker that couldn't be used (AC-AP6.3).
    return { result: "unavailable", ids: { blocked: [], warned: [] } };
  }
  if (got.kind === "unavailable") return { result: "unavailable", ids: { blocked: [], warned: [] } };
  const ids = { blocked: got.answer.blocked, warned: got.answer.warned };
  return { result: ids.blocked.length > 0 ? "blocked" : "passed", ids };
}

function ledger(input: AuthorStageInput): { ledger?: string } {
  return input.ledger !== undefined ? { ledger: input.ledger } : {};
}

/** The author stage as a `StageFn` (AC-AP8.3), for a caller that needs only the outcome. */
export function authorStage(input: AuthorStageInput): StageFn {
  return async (run, signal) => (await runAuthorStage(run, signal, input)).outcome;
}

function buildCard(card: () => RunCard): RunCard | null {
  try {
    return card();
  } catch {
    // The card reads intake.json and package.json. If either can't be read, the stage rows still go.
    return null;
  }
}

/** A code as a stage outcome. A pause names what is open, from the pause state the helper wrote. */
export function toOutcome(code: ReasonCode, runDir: string, checks: string[]): StageOutcome {
  const entry = REASONS[code];
  if (entry.outcome === "done") return { stage: "author", outcome: "done" };
  if (entry.outcome === "paused") {
    const kind = code === "awaiting_review" ? "review" : code === "ask_unavailable" ? "unavailable" : "ask";
    return { stage: "author", outcome: "paused", pause: { kind, id: openId(runDir) ?? kind } };
  }
  return { stage: "author", outcome: "failed", reason: code, class: entry.class, checks };
}

function openId(runDir: string): string | null {
  try {
    const state = JSON.parse(fs.readFileSync(path.join(runDir, "pause-state.json"), "utf8")) as { open?: { id?: unknown } };
    return typeof state.open?.id === "string" ? state.open.id : null;
  } catch {
    // No pause state (a review keeps none): the pause is named by its kind.
    return null;
  }
}
