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
