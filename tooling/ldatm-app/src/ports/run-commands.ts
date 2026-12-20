/**
 * ADR 0031, rule 10; spec ldatm-stage-runner, DR-SR8. The command seam: how something outside the runner starts,
 * resumes, stops and asks after one run. The command line is one adapter of it, and a console would be another.
 * Types only. Progress is not on this seam: a caller follows `run-events.jsonl`.
 */

import type { PauseKind, StageName } from "../wire/events.js";
import type { ReasonClass, ReasonCode } from "../wire/reasons.js";

/** DR-SR2's closed list. One definition, in `wire/events.ts`, which the rows and the stage port use too. */
export type { PauseKind } from "../wire/events.js";

/** The two engines behind the engine port. Absent in an option means the first. */
export type EngineName = "langgraph" | "plain";

/** The stages the runner runs. Never resolve, which stays with the skill path (the owner's answer E3). */
export type RunnerStage = Exclude<StageName, "resolve">;

/**
 * The Author flags the app's command takes today, less the run folder, the subjects root and `--resume`, which the
 * runner sets itself. The command takes no flag for a cap: the caps come from the loop and from the intake's policies.
 * They are handed in on every start and resume, and no file keeps them (CQ-SR8).
 */
export interface AuthorFlags {
  /** The model asked for. Nothing is defaulted to a provider. */
  model: string;
  /** The loop `--loop` names. Absent: the composition root's default. */
  loop?: string;
  /** Operator path. Absent on a live run. */
  fixtureSource?: string;
  /** false starts the Author with no earlier-runs list and makes no intake-agent call. */
  intake?: boolean;
  /** The script the scripted loop plays. */
  script?: string;
  /** The replay file the lean loop plays in place of an endpoint. */
  replay?: string;
}

export interface RunOptions {
  subjectsRoot: string;
  /** Absent: "langgraph". */
  engine?: EngineName;
  /** The Author flags the app's command takes today: the loop, the model asked for, the caps. Nothing is defaulted to a provider. */
  author: AuthorFlags;
  /** Seconds to keep watching an open pause. Absent: end at the first pause. */
  waitSeconds?: number;
}

export interface StartInput {
  test: string;
  platform: "ios" | "android";
  app?: string;
  env?: string;
  profile?: "single" | "rehearsal";
  options: RunOptions;
}

export type RunResult =
  | { ending: "done"; run_id: string; run_dir: string; engine: EngineName }
  | { ending: "paused"; run_id: string; run_dir: string; engine: EngineName; pause: { stage: RunnerStage; kind: PauseKind; id: string; url: string | null } }
  | { ending: "failed"; run_id: string; run_dir: string; engine: EngineName; stage: RunnerStage; reason: ReasonCode; class: ReasonClass; checks: string[]; stopped: boolean }
  | { ending: "blocked"; run_id: string; run_dir: string; engine: EngineName; why: string }
  | { ending: "refused"; why: "lock_held" | "bad_input" | "pause_mismatch"; detail: string };

export interface RunStatus {
  run_id: string;
  run_dir: string;
  next: RunnerStage | "done" | "blocked";
  why: string | null;
  pause: { stage: RunnerStage; kind: PauseKind; id: string; answered: boolean | null } | null;
  live: { lock_id: string; pid: number; since: string } | null;
  stop_requested: boolean;
}

export interface RunCommands {
  /** Makes the run folder by the intake helper's preflight, then advances. */
  start(input: StartInput): Promise<RunResult>;
  /** Advances a run folder, whoever made it. */
  resume(run: { runDir: string }, options: RunOptions): Promise<RunResult>;
  stop(run: { runDir: string }): Promise<{ stop: "requested"; lock_id: string } | { stop: "not_running" }>;
  status(run: { runDir: string }): Promise<RunStatus>;
}
