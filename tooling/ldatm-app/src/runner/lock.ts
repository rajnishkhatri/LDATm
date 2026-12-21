import { randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { RUNNER_LOCK_FILE } from "../wire/limits.js";

/**
 * ADR 0031; spec ldatm-stage-runner, AC-SR7.1, AC-SR7.2, AC-SR7.6 and DR-SR6 (task SR51). The runner lock: one file
 * in the folder that holds the run folders, which names the one runner process that is live there. It is made with an
 * exclusive create and its whole text at once, so a reader sees a whole lock or none. It is removed when the runner
 * ends, and one whose process is no longer there is stale and is replaced, whole.
 *
 * Whether a process is there is asked with signal 0, which checks that the process id exists and sends nothing
 * (permission policy, row 13: the runner never signals a process by an id read from a file). A gap, stated: a process
 * id the system has given to another program makes a dead runner's lock read as held until that program ends.
 */

/** What of the process the lock needs. Handed in, so a test names a made-up process id and says which ids are alive. */
export interface RunnerProcess {
  pid: number;
  /** Whether a process has this id. */
  alive(pid: number): boolean;
  now(): number;
  /** A new random lock id. */
  newId(): string;
  /** One line on the runner's error stream. */
  say(line: string): void;
}

export interface LockRecord {
  schema: 1;
  lock_id: string;
  pid: number;
  run_id: string;
  since: string;
}

/** `holder` is the live runner's lock when one was read, or null when the lock changed hands as it was read. */
export type LockTaken = { taken: true; lock: LockRecord; release: () => void } | { taken: false; holder: LockRecord | null };

/** This process, as the runner's own: its id, signal 0 for another's, the clock, and the error stream. */
export function thisProcess(): RunnerProcess {
  return {
    pid: process.pid,
    alive(pid) {
      try {
        process.kill(pid, 0);
        return true;
      } catch (error) {
        // `EPERM`: the process is there and is another user's. Anything else: no process has the id.
        return (error as NodeJS.ErrnoException).code === "EPERM";
      }
    },
    now: Date.now,
    newId: randomUUID,
    say: (line) => void process.stderr.write(`${line}\n`),
  };
}

/** The lock's place for a run folder: beside it, in the folder that holds the run folders (DR-SR6). */
export function lockFileOf(runDir: string): string {
  return path.join(path.dirname(path.resolve(runDir)), RUNNER_LOCK_FILE);
}

function isRecord(value: unknown): value is LockRecord {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const { schema, lock_id, pid, run_id, since } = value as Record<string, unknown>;
  return schema === 1 && typeof lock_id === "string" && lock_id !== "" && typeof pid === "number" && Number.isInteger(pid) && pid > 0 && typeof run_id === "string" && typeof since === "string";
}

/** The lock as its file holds it. Null when there is no file, or its text is not a lock: it then names no process. */
export function readLock(runDir: string): LockRecord | null {
  let value: unknown;
  try {
    value = JSON.parse(fs.readFileSync(lockFileOf(runDir), "utf8")) as unknown;
  } catch {
    // No file, a file cut short, or text that is not JSON: no lock that names a process.
    return null;
  }
  return isRecord(value) ? value : null;
}

/** The lock of a runner that is live, or null: no lock, or one whose process is no longer there. Reads only. */
export function liveLock(runDir: string, alive: (pid: number) => boolean): LockRecord | null {
  const lock = readLock(runDir);
  return lock !== null && alive(lock.pid) ? lock : null;
}

/**
 * Takes the lock for a run, or says who holds it. It throws when the folder that holds the run folders is not there:
 * the runner makes no folder for its lock.
 */
export function takeLock(run: { runId: string; runDir: string }, by: RunnerProcess): LockTaken {
  const file = lockFileOf(run.runDir);
  const lock: LockRecord = { schema: 1, lock_id: by.newId(), pid: by.pid, run_id: run.runId, since: new Date(by.now()).toISOString() };
  const temporary = `${file}.${lock.lock_id}.tmp`;
  const release = (): void => {
    // Only this runner's own lock is removed: after a takeover the file is another runner's.
    if (readLock(run.runDir)?.lock_id === lock.lock_id) fs.rmSync(file, { force: true });
  };
  // A live runner's lock is seen before anything is written: a refused runner leaves the folder as it was.
  const live = liveLock(run.runDir, by.alive);
  if (live !== null) return { taken: false, holder: live };
  try {
    fs.writeFileSync(temporary, `${JSON.stringify(lock)}\n`, { flag: "wx" });
    try {
      // The exclusive create: a link fails when the name is taken, and the file it makes is whole from the start.
      fs.linkSync(temporary, file);
      return { taken: true, lock, release };
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
    }
    const held = readLock(run.runDir);
    if (held !== null && by.alive(held.pid)) return { taken: false, holder: held };
    // AC-SR7.2: stale. It is replaced whole, and the runner says so.
    by.say(`ldatm-app: took over a stale runner lock in ${path.dirname(file)}: ${held === null ? "it could not be read" : `process ${held.pid} of run ${held.run_id}, since ${held.since}, is no longer there`}`);
    fs.renameSync(temporary, file);
    // Two runners may both have found it stale: the one whose text the file now holds has it.
    const now = readLock(run.runDir);
    return now?.lock_id === lock.lock_id ? { taken: true, lock, release } : { taken: false, holder: now };
  } finally {
    fs.rmSync(temporary, { force: true });
  }
}
