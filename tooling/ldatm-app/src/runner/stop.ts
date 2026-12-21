import fs from "node:fs";
import path from "node:path";

import { RUNNER_STOP_FILE, STOP_POLL_MS } from "../wire/limits.js";

/**
 * ADR 0031; spec ldatm-stage-runner, AC-SR7.3 to AC-SR7.5, AC-SR8.3 and DR-SR6 (task SR52). The stop request and the
 * signals. A stop is one file in the run folder, written whole, that names the lock id of the runner it asks to
 * stop. The runner reads it once a second while it advances, and a request that names another lock id is not its own.
 * The file is never deleted: a later stop overwrites it, and a later runner has another lock id. Stopping signals no
 * process (permission policy, row 13): the runner that reads its own lock id aborts the signal of its own stage.
 *
 * The signals are AC-SR7.5's two, `SIGINT` and `SIGTERM`, and the hang-up signal, `SIGHUP` (review finding SRR1): a
 * terminal that is closed, or a remote shell that drops, sends it, and unhandled it would end the runner at once and
 * leave its helper running and its lock behind.
 */

export type SignalName = "SIGINT" | "SIGTERM" | "SIGHUP";
export const STOP_SIGNALS: readonly SignalName[] = ["SIGINT", "SIGTERM", "SIGHUP"];

/** Where the process's signals come from. `on` answers with what takes the handler away again. */
export interface SignalSource {
  on(name: SignalName, handler: () => void): () => void;
}

/** What the watch needs of the process. Handed in, so a test sends the signals and fires the second itself. */
export interface StopWatch {
  signals: SignalSource;
  /** Calls `fire` once, after `ms`. Answers with what cancels it. */
  timer: (fire: () => void, ms: number) => () => void;
}

export interface StopRecord {
  schema: 1;
  lock_id: string;
  requested_at: string;
}

/** This process's signals and a real timer. */
export function thisStopWatch(): StopWatch {
  return {
    signals: {
      on(name, handler) {
        process.on(name, handler);
        return () => void process.off(name, handler);
      },
    },
    timer(fire, ms) {
      const timer = setTimeout(fire, ms);
      return () => clearTimeout(timer);
    },
  };
}

export function stopFileOf(runDir: string): string {
  return path.join(runDir, RUNNER_STOP_FILE);
}

/** The stop request a run folder holds. Null when there is none, or its text is not one. */
export function readStop(runDir: string): StopRecord | null {
  let value: unknown;
  try {
    value = JSON.parse(fs.readFileSync(stopFileOf(runDir), "utf8")) as unknown;
  } catch {
    // No file, a file cut short, or text that is not JSON: no stop request.
    return null;
  }
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const { schema, lock_id, requested_at } = value as Record<string, unknown>;
  return schema === 1 && typeof lock_id === "string" && lock_id !== "" && typeof requested_at === "string" ? { schema: 1, lock_id, requested_at } : null;
}

/** Writes the stop request, whole or not at all (AC-SR8.3): a reader sees the old request or the new one. */
export function requestStop(runDir: string, lockId: string, now: number): void {
  const file = stopFileOf(runDir);
  const record: StopRecord = { schema: 1, lock_id: lockId, requested_at: new Date(now).toISOString() };
  const temporary = `${file}.${process.pid}.tmp`;
  try {
    fs.writeFileSync(temporary, `${JSON.stringify(record)}\n`);
    fs.renameSync(temporary, file);
  } finally {
    fs.rmSync(temporary, { force: true });
  }
}

/**
 * Watches for a stop of the runner that holds `lockId`: its own stop request, read once in `STOP_POLL_MS`, or one of
 * the signals of `STOP_SIGNALS`. `onStop` is called once. The answer ends the watch: the timer is cleared and the handlers are taken
 * away.
 */
export function watchStop(input: { runDir: string; lockId: string; watch: StopWatch; onStop: (by: "request" | SignalName) => void }): () => void {
  let seen = false;
  let cancel: (() => void) | null = null;
  const stop = (by: "request" | SignalName): void => {
    if (seen) return;
    seen = true;
    input.onStop(by);
  };
  const poll = (): void => {
    cancel = null;
    // AC-SR7.4: a request that names another lock id is another runner's, or an earlier one's.
    if (readStop(input.runDir)?.lock_id === input.lockId) stop("request");
    else if (!ended) cancel = input.watch.timer(poll, STOP_POLL_MS);
  };
  let ended = false;
  const off = STOP_SIGNALS.map((name) => input.watch.signals.on(name, () => stop(name)));
  cancel = input.watch.timer(poll, STOP_POLL_MS);
  return () => {
    ended = true;
    cancel?.();
    cancel = null;
    for (const take of off) take();
  };
}
