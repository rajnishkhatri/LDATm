import fs from "node:fs";
import path from "node:path";

import type { CheckpointFiles } from "../ports/checkpoint.js";
import type { Route, StageEngine } from "../ports/engine.js";
import type { HelperRunner } from "../ports/helper-runner.js";
import type { EngineName, PauseKind, RunCommands, RunnerStage, RunOptions, RunResult, RunStatus, StartInput } from "../ports/run-commands.js";
import type { StageFn } from "../ports/stage.js";
import { ENGINE_NAMES, HELPER_CAPS_MS, WAIT_POLL_MS } from "../wire/limits.js";
import { exitCodeFor } from "../wire/reasons.js";
import { advance, refused } from "./advance.js";
import { liveLock, type HelperMarks, type LockRecord, type RunnerProcess } from "./lock.js";
import { objectIn } from "./route.js";
import { faultOutcome } from "./stages/outcome.js";
import { readStop, requestStop, STOP_SIGNALS, type SignalName, type StopWatch } from "./stop.js";

/**
 * ADR 0031, rule 10; spec ldatm-stage-runner, AC-SR8, AC-SR12.1, AC-SR12.3 and DR-SR8 (task SR53). The command seam
 * over the advance: `start`, `resume`, `stop` and `status` for one run. The command line is one adapter of it. What
 * the commands need of the composition root is handed in as `RunnerParts`; nothing here imports an adapter.
 *
 * - `start` takes a test only when it names a file. It names a new run folder by the second, as the intake helper
 *   does, takes the lock, makes the folder by the helper's `preflight`, and advances. It never runs `preflight` on a folder that is already there: `preflight`
 *   deletes an intake and its form's token, so on a folder a person approved it would delete the approval.
 * - `resume` advances a folder, whoever made it. It never runs `preflight`.
 * - Both, under the lock and before the engine: when the route names the Author stage in mode `resume` and the
 *   Author's status is `awaiting_review`, the Author helper's `review-status` applies the person's review decision,
 *   and the engine then routes the folder by what it left (AC-SR5.13; permission policy, row 6).
 * - `stop` writes the stop request for the live runner of the run, and signals nothing.
 * - `status` reads files only: the route, the open pause, the lock and the stop request. It goes through no engine,
 *   builds no stage and runs no helper, `review-status` included: whether a pause was answered is read from the
 *   files the forms leave, an answer file beside the form's request.
 */

export interface RunnerParts {
  route: (runDir: string) => Route;
  openPause: (runDir: string) => { stage: RunnerStage; kind: PauseKind; id: string } | null;
  /** The engine of a name. The composition root loads the default engine's adapter only when it is asked for (AC-SR12.7). */
  engine: (name: EngineName) => Promise<StageEngine>;
  /** The four stage functions of one advance, each wrapped, with the Author stage built from the flags (AC-SR11.2); or why the flags are refused. It starts nothing and writes nothing. */
  stages: (run: { runId: string; runDir: string }, options: RunOptions) => Record<RunnerStage, StageFn> | { refused: string };
  checkpoints: (run: { runId: string; runDir: string }) => CheckpointFiles;
  /** Runs the intake helper's `preflight` for `start`, and `review-status`. */
  helpers: HelperRunner;
  /** The marks of the helpers the helper runner starts, told which lock each advance holds (DR-SR6). Absent: none. */
  helperMarks?: HelperMarks;
  process: RunnerProcess;
  stopWatch: StopWatch;
  /** Waits between two status reads of `--wait`. */
  sleep: (ms: number) => Promise<void>;
}

/** Input a command can't take, where the seam has no result to say so: `status` of a folder that is not there. */
export class BadInput extends Error {
  override name = "BadInput";
}

/** AC-SR12.1, AC-SR12.3: the engine a command names. None means the first of the list; a name outside it is null. */
export function engineNamed(name: string | undefined): EngineName | null {
  if (name === undefined) return ENGINE_NAMES[0];
  return ENGINE_NAMES.find((one) => one === name) ?? null;
}

/**
 * AC-SR8.5, DR-AP2: the exit code of `start` and `resume`. 0 done, 1 a runner error, 2 refused or blocked, 3 a stage
 * finished failed, 4 an infra stop, 5 paused. A result does not say which side of a stage a checker failed on, so a
 * checker that couldn't be used is an infra stop, 4, on either side.
 */
export function exitCodeOf(result: RunResult): number {
  switch (result.ending) {
    case "done":
      return 0;
    case "paused":
      return 5;
    case "blocked":
    case "refused":
      return 2;
    case "failed":
      return exitCodeFor(result.reason, "exit");
    default: {
      const unhandled: never = result;
      throw new Error(`unhandled ending ${String(unhandled)}`);
    }
  }
}

const HELPER = "intake_form.py";
/** The Author's helper, of which the runner runs `review-status` only (permission policy, row 6). */
const AUTHOR_HELPER = "author_observe_act.py";
const AUTHOR_META = "author-meta.json";
const RUNS_FOLDER = "runs";
/** The intake form's state file, and the Author review's two (the helpers' own names). */
const FORM_STATE = "server-state.json";
const REVIEW_STATE = "review-server.json";
const REVIEW_ANSWER = "review-decision.json";
const ASKS_FOLDER = "asks";
/** An ask's id, as the Author's form helper takes one: it becomes part of a file name. */
const ASK_ID = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/;
/** A form's address, as the helpers write it: this machine, a port. */
const FORM_URL = /^http:\/\/127\.0\.0\.1:\d{1,5}\/$/;

const isFolder = (dir: string): boolean => fs.statSync(dir, { throwIfNoEntry: false })?.isDirectory() === true;

/** Whether a path names a file, a link to one included. A path that can't be looked at names none. */
function isFile(file: string): boolean {
  try {
    return fs.statSync(file).isFile();
  } catch {
    // No such path, a part of it that is not a folder, or no permission: not a file this command can hand on.
    return false;
  }
}

/** `run-YYYYMMDD-HHMMSS` in UTC: the name the intake helper gives a run folder it names itself. */
function runIdAt(now: number): string {
  const [date = "", time = ""] = new Date(now).toISOString().split("T");
  return `run-${date.replaceAll("-", "")}-${time.slice(0, 8).replaceAll(":", "")}`;
}

/** The base name of the newest form of an ask: `<id>`, or `<id>.t<n>` for the highest turn that has a request. */
function newestForm(runDir: string, id: string): string | null {
  if (!ASK_ID.test(id)) return null;
  let names: string[];
  try {
    names = fs.readdirSync(path.join(runDir, ASKS_FOLDER));
  } catch {
    // No asks folder: the Author's helper has served no form in this run folder.
    return null;
  }
  let newest: { turn: number; stem: string } | null = null;
  for (const name of names) {
    if (!name.endsWith(".json") || !(name === `${id}.json` || name.startsWith(`${id}.t`))) continue;
    const stem = name.slice(0, -".json".length);
    const turn = stem === id ? 1 : Number(/^\.t([1-9]\d{0,3})$/.exec(stem.slice(id.length))?.[1] ?? Number.NaN);
    if (Number.isInteger(turn) && (newest === null || turn > newest.turn)) newest = { turn, stem };
  }
  return newest === null ? null : newest.stem;
}

/** The form's address in a helper's own state file, or null. It is shown, never followed (AC-SR8.6). */
function urlIn(runDir: string, file: string): string | null {
  const url = objectIn(runDir, file)?.url;
  return typeof url === "string" && FORM_URL.test(url) ? url : null;
}

function formUrl(runDir: string, pause: { stage: RunnerStage; kind: PauseKind; id: string }): string | null {
  if (pause.kind === "approval") return urlIn(runDir, FORM_STATE);
  if (pause.kind === "review") return urlIn(runDir, REVIEW_STATE);
  if (pause.kind !== "ask") return null;
  const stem = newestForm(runDir, pause.id);
  return stem === null ? null : urlIn(runDir, path.join(ASKS_FOLDER, `${stem}.server.json`));
}

/**
 * Whether the open pause was answered, as far as the files say. An approval is open only while nobody approved, so it
 * is `false`. An ask or a review is answered once its form left its answer file. `null`: the files can't say.
 */
function answered(runDir: string, pause: { kind: PauseKind; id: string }): boolean | null {
  if (pause.kind === "approval") return false;
  if (pause.kind === "review") return fs.existsSync(path.join(runDir, REVIEW_ANSWER));
  if (pause.kind !== "ask" || !ASK_ID.test(pause.id)) return null;
  const stem = newestForm(runDir, pause.id);
  return stem !== null && fs.existsSync(path.join(runDir, ASKS_FOLDER, `${stem}.answer.json`));
}

export function runCommands(parts: RunnerParts): RunCommands {
  /** The lock of the runner that is live on this run, or null. */
  const liveOn = (runDir: string, runId: string): LockRecord | null => {
    const lock = liveLock(runDir, parts.process.alive);
    return lock !== null && lock.run_id === runId ? lock : null;
  };

  /** What `start` and `resume` both refuse before anything is taken or written (AC-SR8.1). */
  const optionsWrong = (options: RunOptions): string | null => {
    if (engineNamed(options.engine) === null) return `--engine must be one of: ${ENGINE_NAMES.join(", ")}`;
    if (options.waitSeconds !== undefined && !(Number.isFinite(options.waitSeconds) && options.waitSeconds >= 0)) return "--wait must be a number of seconds, 0 or more";
    if (typeof options.subjectsRoot !== "string" || !isFolder(options.subjectsRoot)) return "the subjects root is not a folder";
    return null;
  };

  /**
   * AC-SR5.13: the Author's end review, closed by the Author helper's own `review-status` before the Author stage is
   * called. Under the lock, ahead of the engine, which then routes the folder by what the helper left: an approval it
   * sealed goes on to replay, a rejection to the report, and a review with no decision yet to the Author stage, which
   * ends at the review as before. A helper that could not be run, or passed its cap, ends the run `failed` at the
   * Author stage; a refusal by the helper is said on the error stream, and the review stays open.
   */
  const closeReview = async (run: { runId: string; runDir: string }, options: RunOptions, engine: EngineName, signal: AbortSignal): Promise<RunResult | null> => {
    const route = parts.route(run.runDir);
    if (route.next !== "author" || route.mode !== "resume" || objectIn(run.runDir, AUTHOR_META)?.status !== "awaiting_review") return null;
    const args = ["review-status", "--run-dir", run.runDir, "--ledger", path.join(path.resolve(options.subjectsRoot), "ledger", "authored.jsonl")];
    const ran = await parts.helpers({ helper: AUTHOR_HELPER, args, capMs: HELPER_CAPS_MS.reviewStatus }, signal);
    const fault = faultOutcome("author", ran);
    if (fault !== null) return { ending: "failed", run_id: run.runId, run_dir: run.runDir, engine, stage: "author", reason: fault.reason, class: fault.class, checks: [], stopped: ran.fault === "aborted" };
    // The helper's own words go to the error stream, cut short, and never into the result (AC-SR8.6).
    if (ran.exit !== 0) parts.process.say(`ldatm-app: the Author helper's review-status ended ${String(ran.exit)}, and the review stays open: ${`${ran.stdout} ${ran.stderr}`.trim().slice(0, 500)}`);
    return null;
  };

  /** One advance of a run. `before` runs under the lock, ahead of the engine, and then the review is closed if it can be. */
  const advanceOnce = async (run: { runId: string; runDir: string }, options: RunOptions, before?: (signal: AbortSignal) => Promise<RunResult | null>): Promise<RunResult> => {
    const name = engineNamed(options.engine);
    if (name === null) return refused("bad_input", `--engine must be one of: ${ENGINE_NAMES.join(", ")}`);
    const stages = parts.stages(run, options);
    if ("refused" in stages) return refused("bad_input", stages.refused);
    const result = await advance({
      run,
      engine: { name, engine: await parts.engine(name) },
      stages,
      route: parts.route,
      openPause: parts.openPause,
      checkpoints: parts.checkpoints(run),
      process: parts.process,
      stopWatch: parts.stopWatch,
      ...(parts.helperMarks !== undefined ? { helperMarks: parts.helperMarks } : {}),
      before: async (signal) => (await before?.(signal)) ?? (await closeReview(run, options, name, signal)),
    });
    // The form's address is read from the helper's own state file, and is in the result only.
    return result.ending === "paused" ? { ...result, pause: { ...result.pause, url: formUrl(run.runDir, result.pause) } } : result;
  };

  const status = async (run: { runDir: string }): Promise<RunStatus> => {
    const runDir = path.resolve(run.runDir);
    if (!isFolder(runDir)) throw new BadInput("the run folder is not there");
    const runId = path.basename(runDir);
    const route = parts.route(runDir);
    const open = parts.openPause(runDir);
    const live = liveOn(runDir, runId);
    return {
      run_id: runId,
      run_dir: runDir,
      next: route.next,
      why: route.why ?? null,
      pause: open === null ? null : { stage: open.stage, kind: open.kind, id: open.id, answered: answered(runDir, open) },
      live: live === null ? null : { lock_id: live.lock_id, pid: live.pid, since: live.since },
      // A stop request is never deleted, so only one that names the live runner counts.
      stop_requested: live !== null && readStop(runDir)?.lock_id === live.lock_id,
    };
  };

  /**
   * AC-SR7.9: `--wait`. A loop around the advance, never a second path: it watches the open pause by the status read,
   * resumes once when the pause closes, and ends `paused` when the cap passes. The cap is counted from the first
   * pause, over every pause the run comes to. A pause is closed when the files no longer show it, or show its answer.
   * A pause the one resume finds open again is the caller's: resuming it again would start the stage once more for
   * nothing, and for the Author stage that is a segment that spends.
   *
   * Task SR74 (AC-SR8.4): between two advances the wait listens for the three signals itself, and one of them ends the
   * wait with the `paused` result it holds, which the command prints and exits 5 on. No lock is held then, and nothing
   * is written. While an advance runs, its own stop watch has the signals (AC-SR7.5).
   */
  const waited = async (first: RunResult, options: RunOptions): Promise<RunResult> => {
    const seconds = options.waitSeconds ?? 0;
    if (first.ending !== "paused" || seconds <= 0) return first;
    const run = { runId: first.run_id, runDir: first.run_dir };
    const until = parts.process.now() + seconds * 1_000;
    let result: RunResult = first;
    while (result.ending === "paused") {
      const watched = result.pause;
      const same = (pause: { stage: RunnerStage; kind: PauseKind; id: string } | null): boolean => pause !== null && pause.stage === watched.stage && pause.kind === watched.kind && pause.id === watched.id;
      let closed = false;
      let heard: SignalName | null = null;
      let wake: (() => void) | null = null;
      const off = STOP_SIGNALS.map((name) =>
        parts.stopWatch.signals.on(name, () => {
          heard ??= name;
          wake?.();
        }),
      );
      try {
        for (;;) {
          const now = await status(run);
          if (heard !== null) break;
          closed = !same(now.pause) || now.pause?.answered === true;
          const left = until - parts.process.now();
          if (closed || left <= 0) break;
          await new Promise<void>((resolve) => {
            wake = resolve;
            void parts.sleep(Math.min(WAIT_POLL_MS, left)).then(resolve);
          });
          wake = null;
        }
      } finally {
        for (const one of off) one();
      }
      if (heard !== null) {
        parts.process.say(`ldatm-app: ${heard} ended the wait; the run is still paused`);
        return result;
      }
      if (!closed) return result;
      const next = await advanceOnce(run, options);
      if (next.ending === "paused" && same(next.pause)) return next;
      result = next;
    }
    return result;
  };

  return {
    async start(input: StartInput): Promise<RunResult> {
      const wrong = optionsWrong(input.options);
      if (wrong !== null) return refused("bad_input", wrong);
      if (typeof input.test !== "string" || input.test === "") return refused("bad_input", "start needs a test");
      // Review finding SRR10: the helper's `preflight` takes any path, so a test that is not a file is refused here,
      // before the lock and before a run folder is made for it. The path stays out of the result (AC-SR8.6).
      if (!isFile(input.test)) return refused("bad_input", "--test does not name a file");
      const root = path.resolve(input.options.subjectsRoot);
      const runId = runIdAt(parts.process.now());
      const run = { runId, runDir: path.join(root, RUNS_FOLDER, runId) };
      const first = await advanceOnce(run, input.options, async (signal) => {
        // Under the lock. A folder of this name is another start's of the same second, or an older run's: it is not
        // preflighted again.
        if (fs.existsSync(run.runDir)) return refused("bad_input", `a run folder named ${runId} is already there; start again`);
        const args = ["preflight", "--subjects-root", root, "--run-id", runId, "--test", input.test, "--platform", input.platform];
        if (input.app !== undefined) args.push("--app", input.app);
        if (input.env !== undefined) args.push("--env", input.env);
        if (input.profile !== undefined) args.push("--profile", input.profile);
        const ran = await parts.helpers({ helper: HELPER, args, capMs: HELPER_CAPS_MS.preflight }, signal);
        const fault = faultOutcome("intake", ran);
        if (fault !== null) return { ending: "failed", run_id: runId, run_dir: run.runDir, engine: engineNamed(input.options.engine) ?? ENGINE_NAMES[0], stage: "intake", reason: fault.reason, class: fault.class, checks: [], stopped: ran.fault === "aborted" };
        if (ran.exit === 0 && isFolder(run.runDir)) return null;
        // The helper's own words go to the error stream, cut short, and never into the result (AC-SR8.6).
        parts.process.say(`ldatm-app: the intake helper's preflight ended ${String(ran.exit)}: ${ran.stderr.trim().slice(0, 500)}`);
        return refused("bad_input", `the intake helper's preflight refused the input (it ended ${String(ran.exit)}); its own message is on the error stream`);
      });
      return waited(first, input.options);
    },

    async resume(run, options): Promise<RunResult> {
      const wrong = optionsWrong(options);
      if (wrong !== null) return refused("bad_input", wrong);
      const runDir = path.resolve(run.runDir);
      if (!isFolder(runDir)) return refused("bad_input", "the run folder is not there");
      return waited(await advanceOnce({ runId: path.basename(runDir), runDir }, options), options);
    },

    async stop(run) {
      const runDir = path.resolve(run.runDir);
      const live = isFolder(runDir) ? liveOn(runDir, path.basename(runDir)) : null;
      // AC-SR8.3: with no live runner of this run, nothing is written.
      if (live === null) return { stop: "not_running" };
      requestStop(runDir, live.lock_id, parts.process.now());
      return { stop: "requested", lock_id: live.lock_id };
    },

    status,
  };
}
