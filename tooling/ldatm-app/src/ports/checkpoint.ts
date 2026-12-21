/**
 * ADR 0031, rule 5; spec ldatm-stage-runner §8 and DR-SR5; spec ldatm-author-port §8.2. All a checkpoint may hold, and
 * the store an engine that keeps a checkpoint writes it through. Types only. The plain loop keeps no checkpoint and
 * ignores the store (AC-SR12.5).
 */

import type { StageName } from "../wire/events.js";

/**
 * The pause pointer, as the foundation spec wrote it. No message, no text, no tool input: never an answer and never a
 * file's text (AC-SR4.6).
 */
export type CheckpointPointers = { run_id: string; stage: StageName; segment: number; pause?: { kind: string; id: string } };

/** The checkpoint's files for one run folder: `<run_dir>/runner-checkpoint/` when they are on disk (DR-SR5). */
export interface CheckpointFiles {
  /** undefined when the file is absent or damaged. */
  read(name: string): unknown | undefined;
  /** Whole or absent. Refuses what DR-SR5 doesn't allow. */
  write(name: string, value: unknown): void;
  names(): string[];
  /** Removes this store's own files and no other. */
  discard(): void;
}

/**
 * DR-SR5: what a `cp-<checkpoint id>.json` file holds. `channel_values` has the four state channels and the engine's
 * own bookkeeping, whose names start with `__` or `branch:`. Every text in it is an id, a stage, a kind or a time.
 */
export interface CheckpointFile {
  /** The run id (AC-SR4.7). */
  thread: string;
  /** The checkpoint this one follows. */
  parent: string | null;
  checkpoint: {
    v: number;
    id: string;
    ts: string;
    channel_values: Record<string, unknown>;
    channel_versions: Record<string, number | string>;
    versions_seen: Record<string, Record<string, number | string>>;
  };
  metadata: { source: string; step: number; parents: Record<string, string> };
}

/** One write an engine's task made after the checkpoint it belongs to, kept until the next checkpoint. */
export interface CheckpointWrite {
  task: string;
  /** The engine's own path of the task, which orders the writes of one step. */
  path: string;
  idx: number;
  channel: string;
  /** A pointer field, a pause pointer, `{ id }`, or the engine's own mark. Never a text (AC-SR4.6). */
  value: unknown;
}

/** DR-SR5: what a `w-<checkpoint id>.json` file holds. */
export interface CheckpointWritesFile {
  thread: string;
  checkpoint_id: string;
  writes: CheckpointWrite[];
}
