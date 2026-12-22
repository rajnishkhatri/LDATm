import { createHash, randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { RUNNER_HELPER_FILE, RUNNER_LOCK_FILE } from "../wire/limits.js";

/**
 * ADR 0031; spec ldatm-stage-runner, AC-SR7.1, AC-SR7.2, AC-SR7.6 and DR-SR6 (task SR51). The runner lock: one file
 * in the folder that holds the run folders, which names the one runner process that is live there. It is made with an
 * exclusive create and its whole text at once, so a reader sees a whole lock or none. It is removed when the runner
 * ends, and one whose process is no longer there is stale and is replaced, whole.
 *
 * Only one of the takers that read the same stale lock replaces it, and a taker never removes a lock it did not read
 * (review finding SRR2). The right to replace a stale file is itself an exclusive create, under a name made from the
 * stale file's own text, so it is the right to replace that one lock and no other. The taker that has it removes the
 * lock only if the file still holds the text it read, and then makes its own lock by the same exclusive create as
 * with no lock there, so a runner that came by in between is not written over. A taker that died while it had the
 * right leaves that file behind, naming its own process; the file is then stale in turn and is replaced the same way.
 *
 * Whether a process is there is asked with signal 0, which checks that the process id exists and sends nothing
 * (permission policy, row 13: the runner never signals a process by an id read from a file). A gap, stated: a process
 * id the system has given to another program makes a dead runner's lock read as held until that program ends.
 *
 * A runner killed outright while a helper runs leaves the helper running, since a helper leads a process group of its
 * own (review finding SRR3). So while a helper runs, `runner-helper.json` beside the lock names its group under the
 * runner's lock id (DR-SR6), written whole when the helper is started and removed when it has ended. A lock whose
 * process is gone is stale only when no process is left in the group that file names for the same lock id: signal 0
 * to the group (AC-SR7.2, AC-SR7.10). A taker that replaces a stale lock removes that lock's helper file with it.
 */

/** What of the process the lock needs. Handed in, so a test names a made-up process id and says which ids are alive. */
export interface RunnerProcess {
  pid: number;
  /** Whether a process has this id. */
  alive(pid: number): boolean;
  /** Whether any process is left in the process group of this id: signal 0 to the group. */
  groupAlive(pgid: number): boolean;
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

/** The helper a runner started and that has not ended, as `runner-helper.json` names it (DR-SR6). */
export interface HelperRecord {
  schema: 1;
  lock_id: string;
  pgid: number;
  since: string;
}

/**
 * `holder` is the live runner's lock when one was read, or null when the lock changed hands as it was read. `helper`
 * is there when the holder's process is gone and a helper it started still runs (AC-SR7.10).
 */
export type LockTaken = { taken: true; lock: LockRecord; release: () => void } | { taken: false; holder: LockRecord | null; helper?: HelperRecord };

/** This process, as the runner's own: its id, signal 0 for another's, the clock, and the error stream. */
export function thisProcess(): RunnerProcess {
  const there = (target: number): boolean => {
    try {
      process.kill(target, 0);
      return true;
    } catch (error) {
      // `EPERM`: the process is there and is another user's. Anything else: no process has the id.
      return (error as NodeJS.ErrnoException).code === "EPERM";
    }
  };
  return {
    pid: process.pid,
    alive: (pid) => there(pid),
    // A negative id names a process group (POSIX). A group id below 2 is never a helper's, and -1 would name every process.
    groupAlive: (pgid) => Number.isInteger(pgid) && pgid > 1 && there(-pgid),
    now: Date.now,
    newId: randomUUID,
    say: (line) => void process.stderr.write(`${line}\n`),
  };
}

/** The lock's place for a run folder: beside it, in the folder that holds the run folders (DR-SR6). */
export function lockFileOf(runDir: string): string {
  return path.join(path.dirname(path.resolve(runDir)), RUNNER_LOCK_FILE);
}

/** The helper file's place for a run folder: beside the lock (DR-SR6). */
export function helperFileOf(runDir: string): string {
  return path.join(path.dirname(path.resolve(runDir)), RUNNER_HELPER_FILE);
}

function isRecord(value: unknown): value is LockRecord {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const { schema, lock_id, pid, run_id, since } = value as Record<string, unknown>;
  return schema === 1 && typeof lock_id === "string" && lock_id !== "" && typeof pid === "number" && Number.isInteger(pid) && pid > 0 && typeof run_id === "string" && typeof since === "string";
}

/** A file's text, or null when it can't be read: no file, or something that is not one. */
function textOf(file: string): string | null {
  try {
    return fs.readFileSync(file, "utf8");
  } catch {
    return null;
  }
}

/** The lock a text holds. Null for no text, a text cut short, or text that is not a lock: it then names no process. */
function lockIn(text: string | null): LockRecord | null {
  if (text === null) return null;
  let value: unknown;
  try {
    value = JSON.parse(text) as unknown;
  } catch {
    return null;
  }
  return isRecord(value) ? value : null;
}

/** The helper file as it is, or null when there is none or its text is not one: it then names no group. */
export function readHelper(runDir: string): HelperRecord | null {
  const text = textOf(helperFileOf(runDir));
  if (text === null) return null;
  let value: unknown;
  try {
    value = JSON.parse(text) as unknown;
  } catch {
    return null;
  }
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const { schema, lock_id, pgid, since } = value as Record<string, unknown>;
  const whole = schema === 1 && typeof lock_id === "string" && lock_id !== "" && typeof pgid === "number" && Number.isInteger(pgid) && pgid > 1 && typeof since === "string";
  return whole ? { schema: 1, lock_id, pgid, since } : null;
}

/** The helper a dead runner's lock still has running: the helper file names the lock's id and its group has a process. */
function helperStillRunning(runDir: string, lock: LockRecord, groupAlive: (pgid: number) => boolean): HelperRecord | null {
  const helper = readHelper(runDir);
  return helper !== null && helper.lock_id === lock.lock_id && groupAlive(helper.pgid) ? helper : null;
}

/**
 * The marks of the helpers a runner starts while it holds its lock (DR-SR6, AC-SR7.10). The advance says which lock it
 * holds, and the helper runner says when it has started a helper and when that helper has ended. Only a helper started
 * under a held lock is marked.
 */
export interface HelperMarks {
  /** The lock the runner holds now, or null once it is to be released. */
  hold(lock: { runDir: string; lockId: string } | null): void;
  /** A helper was started as the leader of its own process group. Returns what to call once it has ended. */
  started(pgid: number): () => void;
}

/**
 * The marks as files: `runner-helper.json` beside the lock, written whole (a temporary file renamed over it) when a
 * helper is started, and removed when it has ended if it still names that helper. A file that can't be written is
 * said on the error stream and the helper runs on: the mark guards a resume after a crash, and a stage is not failed
 * for it.
 */
export function helperMarks(by: Pick<RunnerProcess, "pid" | "now" | "say">): HelperMarks {
  let held: { runDir: string; lockId: string } | null = null;
  return {
    hold(lock) {
      held = lock;
    },
    started(pgid) {
      const lock = held;
      if (lock === null) return () => undefined;
      const file = helperFileOf(lock.runDir);
      const mark: HelperRecord = { schema: 1, lock_id: lock.lockId, pgid, since: new Date(by.now()).toISOString() };
      const temporary = `${file}.${by.pid}.tmp`;
      try {
        fs.writeFileSync(temporary, `${JSON.stringify(mark)}\n`);
        fs.renameSync(temporary, file);
      } catch (error) {
        fs.rmSync(temporary, { force: true });
        by.say(`ldatm-app: the helper file ${RUNNER_HELPER_FILE} could not be written (${(error as NodeJS.ErrnoException).code ?? "error"}); the helper in process group ${pgid} runs unmarked`);
        return () => undefined;
      }
      return () => {
        const now = readHelper(lock.runDir);
        if (now !== null && now.lock_id === mark.lock_id && now.pgid === mark.pgid) fs.rmSync(file, { force: true });
      };
    },
  };
}

/** The lock as its file holds it. Null when there is no file, or its text is not a lock: it then names no process. */
export function readLock(runDir: string): LockRecord | null {
  return lockIn(textOf(lockFileOf(runDir)));
}

/** The lock of a runner that is live, or null: no lock, or one whose process is no longer there. Reads only. */
export function liveLock(runDir: string, alive: (pid: number) => boolean): LockRecord | null {
  const lock = readLock(runDir);
  return lock !== null && alive(lock.pid) ? lock : null;
}

/** The exclusive create: a link fails when the name is taken, and the file it makes is whole from the start. */
function linked(from: string, name: string): boolean {
  try {
    fs.linkSync(from, name);
    return true;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
    return false;
  }
}

/**
 * Makes `own` the file at `name`, which held the stale text `stale` when it was read. It answers whether it did.
 *
 * The right to replace that text is an exclusive create of a name made from it, so two takers that read the same
 * stale file can't both replace it. The one that has the right removes the file only when it still holds that text:
 * a file another taker put there since is left alone. Then it makes its own by the exclusive create. A right whose
 * taker is no longer there is stale too, and is replaced by this same function.
 */
function replaceStale(name: string, stale: string, own: string, alive: (pid: number) => boolean): boolean {
  const right = `${name}.${createHash("sha256").update(stale).digest("hex").slice(0, 16)}.stale`;
  if (!linked(own, right)) {
    const text = textOf(right);
    // Gone again: the taker that had the right has finished, and this one read the stale file too late.
    if (text === null) return false;
    const other = lockIn(text);
    if (other !== null && alive(other.pid)) return false;
    if (!replaceStale(right, text, own, alive)) return false;
  }
  try {
    if (textOf(name) !== stale) return false;
    fs.unlinkSync(name);
    return linked(own, name);
  } finally {
    fs.rmSync(right, { force: true });
  }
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
  /** Refused. The holder is named only when the file holds a live runner's lock now. */
  const lost = (): LockTaken => ({ taken: false, holder: liveLock(run.runDir, by.alive) });
  // A live runner's lock is seen before anything is written: a refused runner leaves the folder as it was.
  const live = liveLock(run.runDir, by.alive);
  if (live !== null) return { taken: false, holder: live };
  try {
    fs.writeFileSync(temporary, `${JSON.stringify(lock)}\n`, { flag: "wx" });
    if (linked(temporary, file)) return { taken: true, lock, release };
    const stale = textOf(file);
    // No text: the lock was released as it was looked at, and the exclusive create decides.
    if (stale === null) return linked(temporary, file) ? { taken: true, lock, release } : lost();
    const held = lockIn(stale);
    if (held !== null && by.alive(held.pid)) return { taken: false, holder: held };
    // AC-SR7.10: the dead runner's helper still runs, so the lock is held, and nothing is written.
    const helper = held === null ? null : helperStillRunning(run.runDir, held, by.groupAlive);
    if (held !== null && helper !== null) return { taken: false, holder: held, helper };
    // AC-SR7.2: stale. It is replaced whole, by one taker, and the runner that has the lock says so.
    if (!replaceStale(file, stale, temporary, by.alive)) return lost();
    // The dead runner's helper file names a group that has ended: it goes with the lock it was written under.
    if (held !== null && readHelper(run.runDir)?.lock_id === held.lock_id) fs.rmSync(helperFileOf(run.runDir), { force: true });
    by.say(`ldatm-app: took over a stale runner lock in ${path.dirname(file)}: ${held === null ? "it could not be read" : `process ${held.pid} of run ${held.run_id}, since ${held.since}, is no longer there`}`);
    return { taken: true, lock, release };
  } finally {
    fs.rmSync(temporary, { force: true });
  }
}
