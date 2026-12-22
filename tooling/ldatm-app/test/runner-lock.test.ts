import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test, { type TestContext } from "node:test";

import { helperExec } from "../src/adapters/helper-exec/runner.js";
import type { GroupExecFn } from "../src/exec.js";
import { helperMarks, lockFileOf, liveLock, readHelper, readLock, takeLock, type LockTaken } from "../src/runner/lock.js";
import { RUNNER_HELPER_FILE, RUNNER_LOCK_FILE } from "../src/wire/limits.js";
import { withBench, type Bench } from "./support/advance-bench.js";

// Spec ldatm-stage-runner, AC-SR7.1, AC-SR7.2 and AC-SR7.6, DR-SR6 and FF-31.8 (task SR51): the runner lock. One file
// in the folder that holds the run folders names the one runner that is live. Every test works in a temporary folder
// with a made-up process id and a list of the ids that are alive: no process is started and none is signalled.

/** A promise a test settles by hand, for a stage that is still running. */
function gate(): { wait: Promise<void>; open: () => void } {
  let open = (): void => undefined;
  const wait = new Promise<void>((resolve) => (open = resolve));
  return { wait, open };
}

test("SR51 (DR-SR6): while a stage runs, runner.lock in the folder that holds the run folders names the runner: schema, lock id, process id, run id and the time", async () => {
  await withBench(["intake"], async (bench) => {
    let seen: Record<string, unknown> | null = null;
    bench.bodies.intake = async () => {
      seen = bench.lock();
      bench.todo.shift();
      return { stage: "intake", outcome: "done" };
    };
    assert.equal((await bench.advance()).ending, "done");
    assert.deepEqual(seen, { schema: 1, lock_id: "lock-4242-1", pid: 4242, run_id: "run-1", since: "2026-12-20T10:00:00.000Z" });
    assert.equal(bench.lockFile, path.join(bench.runsDir, RUNNER_LOCK_FILE));
    assert.equal(lockFileOf(bench.run.runDir), bench.lockFile);
  });
});

test("SR51 (AC-SR7.1, FF-31.8): with one advance running, a second one, of this run or of another in the same runs folder, ends refused with lock_held before any check or stage", async () => {
  await withBench(["intake"], async (bench) => {
    const hold = gate();
    const running = gate();
    bench.bodies.intake = async () => {
      running.open();
      await hold.wait;
      bench.todo.shift();
      return { stage: "intake", outcome: "done" };
    };
    const first = bench.advance();
    await running.wait;
    bench.alive.add(4243);

    const second = await bench.advance({ process: bench.process(4243) });
    assert.equal(second.ending, "refused");
    assert.equal(second.ending === "refused" && second.why, "lock_held");
    assert.match(second.ending === "refused" ? second.detail : "", /4242/);

    const beside = { runId: "run-2", runDir: path.join(bench.runsDir, "run-2") };
    fs.mkdirSync(beside.runDir);
    const third = await bench.advance({ run: beside, process: bench.process(4243) });
    assert.equal(third.ending === "refused" && third.why, "lock_held");
    assert.deepEqual(fs.readdirSync(beside.runDir), [], "nothing was written to the refused run's folder");

    // Refused before any check or stage: one stage call, one start row, and the first runner's lock untouched.
    assert.deepEqual(bench.calls, ["intake"]);
    assert.deepEqual(bench.rows(), ["intake stage_started start"]);
    assert.equal(bench.lock()?.pid, 4242);

    hold.open();
    assert.equal((await first).ending, "done");
    assert.equal(bench.lock(), null);
  });
});

test("SR51 (AC-SR7.2): a lock that names a process that is no longer there is taken over, whole, and the runner says so on its error stream", async () => {
  await withBench(["intake"], async (bench) => {
    fs.writeFileSync(bench.lockFile, `${JSON.stringify({ schema: 1, lock_id: "old", pid: 999, run_id: "run-0", since: "2026-12-19T08:00:00.000Z" })}\n`);
    let seen: Record<string, unknown> | null = null;
    bench.bodies.intake = async () => {
      seen = bench.lock();
      bench.todo.shift();
      return { stage: "intake", outcome: "done" };
    };
    assert.equal((await bench.advance()).ending, "done");
    assert.deepEqual(seen, { schema: 1, lock_id: "lock-4242-1", pid: 4242, run_id: "run-1", since: "2026-12-20T10:00:00.000Z" });
    assert.equal(bench.said.length, 1);
    assert.match(bench.said[0] ?? "", /stale/);
    assert.match(bench.said[0] ?? "", /999/);
    assert.equal(bench.lock(), null);
    assert.deepEqual(fs.readdirSync(bench.runsDir).sort(), ["run-1"], "no temporary file is left beside the lock");
  });
});

test("SR51 (AC-SR7.2): a lock file that can't be read names no process, so it is taken over and said too", async () => {
  await withBench(["intake"], async (bench) => {
    for (const text of ["", "{\"schema\": 1, \"lock_id\": \"cut", "[]", JSON.stringify({ schema: 1, lock_id: "x", pid: "4242", run_id: "r", since: "t" })]) {
      bench.todo = ["intake"];
      bench.said = [];
      fs.writeFileSync(bench.lockFile, text);
      assert.equal((await bench.advance()).ending, "done", text);
      assert.match(bench.said[0] ?? "", /stale/, text);
      assert.equal(bench.lock(), null, text);
    }
  });
});

test("SR51 (AC-SR7.1): a lock of a live process is never taken over, whatever its age", async () => {
  await withBench(["intake"], async (bench) => {
    bench.alive.add(777);
    const held = { schema: 1, lock_id: "theirs", pid: 777, run_id: "run-0", since: "2020-01-01T00:00:00.000Z" };
    fs.writeFileSync(bench.lockFile, `${JSON.stringify(held)}\n`);
    const result = await bench.advance();
    assert.equal(result.ending === "refused" && result.why, "lock_held");
    assert.deepEqual(bench.lock(), held);
    assert.deepEqual(bench.calls, []);
    assert.deepEqual(bench.said, []);
  });
});

test("SR51 (AC-SR7.6, FF-31.8): no lock is left after an advance that ends done, paused, failed or blocked, or after a throw", async () => {
  await withBench(["intake", "author"], async (bench) => {
    assert.equal((await bench.advance()).ending, "done");
    assert.equal(bench.lock(), null, "done");

    bench.todo = ["intake"];
    bench.bodies.intake = async () => {
      bench.open = { stage: "intake", kind: "approval", id: "glance" };
      return { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
    };
    assert.equal((await bench.advance()).ending, "paused");
    assert.equal(bench.lock(), null, "a paused run holds no lock");

    bench.open = null;
    bench.bodies.intake = async () => ({ stage: "intake", outcome: "failed", reason: "provision_failed", class: "infra", checks: [] });
    assert.equal((await bench.advance()).ending, "failed");
    assert.equal(bench.lock(), null, "failed");

    bench.blocked = "author_interrupted";
    assert.equal((await bench.advance()).ending, "blocked");
    assert.equal(bench.lock(), null, "blocked");

    // A throw that leaves the engine: the route throws once a stage has run.
    bench.blocked = null;
    bench.bodies = {};
    let asked = 0;
    bench.route = () => {
      asked += 1;
      if (asked > 2) throw new Error("the route broke");
      return { next: "intake", mode: "start" };
    };
    const thrown = await bench.advance();
    assert.equal(thrown.ending === "failed" && thrown.reason, "runner_error");
    assert.equal(bench.lock(), null, "a throw");
  });
});

test("SR51 (DR-SR6): the lock is made whole and exclusively, a release removes only the runner's own lock, and a lock is live only while its process is", async () => {
  await withBench([], async (bench) => {
    const mine = takeLock(bench.run, bench.process());
    assert.equal(mine.taken, true);
    assert.deepEqual(readLock(bench.run.runDir), { schema: 1, lock_id: "lock-4242-1", pid: 4242, run_id: "run-1", since: "2026-12-20T10:00:00.000Z" });
    assert.equal(liveLock(bench.run.runDir, (pid) => bench.alive.has(pid))?.lock_id, "lock-4242-1");
    assert.equal(liveLock(bench.run.runDir, () => false), null);

    // A second taker, alive or not, does not get a lock a live process holds.
    bench.alive.add(4243);
    const theirs = takeLock(bench.run, bench.process(4243));
    assert.equal(theirs.taken, false);
    assert.equal(!theirs.taken && theirs.holder?.pid, 4242);

    // The file now holds another runner's lock: this runner's release leaves it.
    const other = { schema: 1, lock_id: "another", pid: 4243, run_id: "run-9", since: "2026-12-20T10:00:05.000Z" };
    fs.writeFileSync(bench.lockFile, `${JSON.stringify(other)}\n`);
    if (mine.taken) mine.release();
    assert.deepEqual(bench.lock(), other);

    // And a release with no file at all is quiet.
    fs.rmSync(bench.lockFile);
    if (mine.taken) mine.release();
    assert.equal(bench.lock(), null);
  });
});

// ---- review finding SRR2 (2026-12-20): two takers of one stale lock ----

const STALE = { schema: 1, lock_id: "old", pid: 999, run_id: "run-0", since: "2026-12-19T08:00:00.000Z" };

/**
 * Runs `between` once, right after the taker that is running has read the lock file for the second time: its first
 * read is the look for a live runner, and its second is the one it decides "stale" on, after its exclusive create
 * found the name taken. So `between` runs after a taker read the stale lock and before it replaces it, which is where
 * a second taker's whole takeover fits. `reset` starts the count again for the next taker.
 */
function afterStaleRead(t: TestContext, lockFile: string, between: () => void): { reset: () => void; restore: () => void } {
  const read = fs.readFileSync;
  let reads = 0;
  const mocked = t.mock.method(fs, "readFileSync", ((file: fs.PathOrFileDescriptor, options?: unknown) => {
    const held = read(file, options as never);
    if (file === lockFile && (reads += 1) === 2) between();
    return held;
  }) as typeof fs.readFileSync);
  return { reset: () => (reads = 0), restore: () => mocked.mock.restore() };
}

test("SRR2 (AC-SR7.1, AC-SR7.2, FF-31.8): two takers that both read the same stale lock do not both take it: the one that replaced it first has it, and the other is refused and leaves that lock in place", async (t) => {
  await withBench([], async (bench) => {
    for (const unreadable of [false, true]) {
      bench.said = [];
      fs.writeFileSync(bench.lockFile, unreadable ? "{\"schema\": 1, \"lock_id\": \"cut" : `${JSON.stringify(STALE)}\n`);
      bench.alive.add(4243);
      let second: LockTaken | undefined;
      // The first taker has read the stale lock; before it replaces it, a second taker reads the same lock and takes it over.
      const hook = afterStaleRead(t, bench.lockFile, () => (second = takeLock({ runId: "run-2", runDir: path.join(bench.runsDir, "run-2") }, bench.process(4243))));
      const first = takeLock(bench.run, bench.process(4242));
      hook.restore();
      const what = unreadable ? "a lock that can't be read" : "a lock of a process that is gone";
      assert.equal(second?.taken, true, `${what}: the taker that replaced the stale lock first has it`);
      assert.equal(first.taken, false, `${what}: the taker that read the same stale lock does not have it too`);
      assert.equal(!first.taken && first.holder?.pid, 4243, `${what}: it is told who holds the lock`);
      assert.equal(bench.lock()?.lock_id, second?.taken === true ? second.lock.lock_id : "", `${what}: the holder's lock is the one in the file`);
      assert.deepEqual(fs.readdirSync(bench.runsDir).sort(), ["run-1", RUNNER_LOCK_FILE], `${what}: nothing is left beside the lock`);
      assert.equal(bench.said.filter((line) => /stale/.test(line)).length, 1, `${what}: only the taker that got the lock says it took one over`);
      if (second?.taken === true) second.release();
      assert.equal(bench.lock(), null);
    }
  });
});

test("SRR2 (AC-SR7.1, FF-31.8): however many takers read one stale lock before any replaces it, one of them has it", async (t) => {
  await withBench([], async (bench) => {
    fs.writeFileSync(bench.lockFile, `${JSON.stringify(STALE)}\n`);
    const taken: LockTaken[] = [];
    let pid = 4242;
    // Each taker reads the stale lock and, before it replaces it, lets the next one read it too.
    const next = (): void => {
      const mine = pid;
      pid += 1;
      bench.alive.add(mine);
      hook.reset();
      taken.push(takeLock(bench.run, bench.process(mine)));
    };
    const hook = afterStaleRead(t, bench.lockFile, () => {
      if (pid < 4247) next();
    });
    next();
    hook.restore();
    assert.equal(taken.length, 5);
    const holders = taken.filter((one) => one.taken);
    assert.equal(holders.length, 1, "one taker, and no more, has the lock");
    assert.equal(bench.lock()?.lock_id, holders[0]?.taken === true ? holders[0].lock.lock_id : "");
    assert.deepEqual(fs.readdirSync(bench.runsDir).sort(), ["run-1", RUNNER_LOCK_FILE]);
  });
});

/** Every removal of the lock file while the watch is on, as the text the file held when it was removed. */
function removals(t: TestContext, lockFile: string): { texts: string[]; restore: () => void } {
  const texts: string[] = [];
  const read = fs.readFileSync;
  const seen = (file: fs.PathLike): void => {
    if (file === lockFile && fs.existsSync(lockFile)) texts.push(read(lockFile, "utf8"));
  };
  const unlink = fs.unlinkSync;
  const rename = fs.renameSync;
  const rm = fs.rmSync;
  const mocks = [
    t.mock.method(fs, "unlinkSync", (file: fs.PathLike) => (seen(file), unlink(file))),
    t.mock.method(fs, "renameSync", (from: fs.PathLike, to: fs.PathLike) => (seen(from), seen(to), rename(from, to))),
    t.mock.method(fs, "rmSync", (file: fs.PathLike, options?: fs.RmOptions) => (seen(file), rm(file, options))),
  ];
  return { texts, restore: () => mocks.forEach((mock) => mock.mock.restore()) };
}

test("SRR2 (AC-SR7.1): a taker never removes a lock it did not read: with two takers, and with five, on one stale lock, the only lock file ever removed is the stale one, once", async (t) => {
  await withBench([], async (bench) => {
    for (const takers of [2, 5]) {
      const text = `${JSON.stringify(STALE)}\n`;
      fs.writeFileSync(bench.lockFile, text);
      let pid = 4242;
      const next = (): void => {
        const mine = pid;
        pid += 1;
        bench.alive.add(mine);
        hook.reset();
        takeLock(bench.run, bench.process(mine));
      };
      const hook = afterStaleRead(t, bench.lockFile, () => {
        if (pid < 4242 + takers) next();
      });
      const watch = removals(t, bench.lockFile);
      next();
      watch.restore();
      hook.restore();
      assert.deepEqual(watch.texts, [text], `${takers} takers`);
      fs.rmSync(bench.lockFile);
    }
  });
});

test("SRR2 (AC-SR7.1, AC-SR7.2): while one taker is replacing a stale lock, another that read the same lock is refused and removes nothing; a runner that made its lock as the stale one was removed is not written over", async (t) => {
  await withBench([], async (bench) => {
    const text = `${JSON.stringify(STALE)}\n`;
    bench.alive.add(4243);

    // The second taker comes by at the moment the first, which has the right to replace the lock, removes it.
    fs.writeFileSync(bench.lockFile, text);
    const unlink = fs.unlinkSync;
    let second: LockTaken | undefined;
    let during: string[] = [];
    let mocked = t.mock.method(fs, "unlinkSync", (file: fs.PathLike) => {
      if (file === bench.lockFile && second === undefined) {
        second = takeLock(bench.run, bench.process(4243));
        during = fs.readdirSync(bench.runsDir).filter((name) => name.endsWith(".stale"));
        assert.equal(fs.readFileSync(bench.lockFile, "utf8"), text, "the stale lock is as it was");
      }
      unlink(file);
    });
    const first = takeLock(bench.run, bench.process(4242));
    mocked.mock.restore();
    assert.equal(first.taken, true);
    assert.deepEqual(second, { taken: false, holder: null }, "refused, with no live holder to name yet");
    assert.equal(during.length, 1, "the right to replace the stale lock is one file while it is held");
    assert.equal(bench.lock()?.pid, 4242);
    assert.deepEqual(fs.readdirSync(bench.runsDir).sort(), ["run-1", RUNNER_LOCK_FILE]);
    if (first.taken) first.release();

    // A runner that came by while the name was free made its lock: the taker that removed the stale one is refused.
    fs.writeFileSync(bench.lockFile, text);
    const theirs = { schema: 1, lock_id: "theirs", pid: 4243, run_id: "run-2", since: "2026-12-20T10:00:01.000Z" };
    mocked = t.mock.method(fs, "unlinkSync", (file: fs.PathLike) => {
      unlink(file);
      if (file === bench.lockFile) fs.writeFileSync(bench.lockFile, `${JSON.stringify(theirs)}\n`, { flag: "wx" });
    });
    const late = takeLock(bench.run, bench.process());
    mocked.mock.restore();
    assert.deepEqual(late, { taken: false, holder: theirs });
    assert.deepEqual(bench.lock(), theirs);
    assert.deepEqual(fs.readdirSync(bench.runsDir).sort(), ["run-1", RUNNER_LOCK_FILE], "nothing of the refused taker is left");
    assert.equal(bench.said.filter((line) => /stale/.test(line)).length, 1, "only the first taker took a lock over");
  });
});

test("SRR2 (AC-SR7.2): a taker that died while it was replacing a stale lock does not keep the lock from being taken over: what it left is stale too, and the next taker replaces both", async (t) => {
  await withBench([], async (bench) => {
    fs.writeFileSync(bench.lockFile, `${JSON.stringify(STALE)}\n`);
    // The first taker's process ends as it removes the stale lock: nothing after that runs, and it cleans up nothing.
    bench.alive.add(4243);
    const killed = [t.mock.method(fs, "unlinkSync", () => {
      throw new Error("killed");
    }), t.mock.method(fs, "rmSync", () => undefined)];
    assert.throws(() => takeLock(bench.run, bench.process(4243)), /killed/);
    killed.forEach((mock) => mock.mock.restore());
    bench.alive.delete(4243);
    const left = fs.readdirSync(bench.runsDir).sort();
    assert.equal(left.filter((name) => name.endsWith(".stale")).length, 1, "the dead taker's right to replace the lock is left");
    assert.equal(bench.lock()?.pid, 999, "and so is the stale lock");

    const mine = takeLock(bench.run, bench.process(4242));
    assert.equal(mine.taken, true);
    assert.equal(bench.lock()?.pid, 4242);
    assert.equal(bench.said.filter((line) => /stale/.test(line) && /999/.test(line)).length, 1);
    // What is left is the dead taker's own temporary file, as a killed process leaves it. No right is left.
    assert.deepEqual(fs.readdirSync(bench.runsDir).sort(), ["run-1", RUNNER_LOCK_FILE, `${RUNNER_LOCK_FILE}.lock-4243-1.tmp`]);
    if (mine.taken) mine.release();
    assert.equal(bench.lock(), null);
  });
});

test("SRR2: a lock that is gone again by the time a taker reads it, after its exclusive create found the name taken, is no takeover: the taker makes its lock by the exclusive create and says nothing", async (t) => {
  await withBench([], async (bench) => {
    fs.writeFileSync(bench.lockFile, `${JSON.stringify(STALE)}\n`);
    // The lock is removed between the taker's failed create and its read, as its holder's release would remove it.
    const link = fs.linkSync;
    const mocked = t.mock.method(fs, "linkSync", (from: fs.PathLike, to: fs.PathLike) => {
      try {
        link(from, to);
      } catch (error) {
        if (to === bench.lockFile && fs.existsSync(bench.lockFile)) fs.rmSync(bench.lockFile);
        throw error;
      }
    });
    const mine = takeLock(bench.run, bench.process());
    mocked.mock.restore();
    assert.equal(mine.taken, true);
    assert.equal(bench.lock()?.pid, 4242);
    assert.deepEqual(bench.said, [], "nothing was taken over");
    assert.deepEqual(fs.readdirSync(bench.runsDir).sort(), ["run-1", RUNNER_LOCK_FILE]);
  });
});

test("SRR2 (AC-SR7.6, FF-31.8): after a stale lock was taken over, no lock and no file of the takeover is left when the advance ends done, paused or failed, or throws", async () => {
  await withBench(["intake"], async (bench) => {
    const stale = (): void => fs.writeFileSync(bench.lockFile, `${JSON.stringify(STALE)}\n`);
    const clean = (what: string): void => assert.deepEqual(fs.readdirSync(bench.runsDir).sort(), ["run-1"], what);

    stale();
    assert.equal((await bench.advance()).ending, "done");
    clean("done");

    stale();
    bench.todo = ["intake"];
    bench.bodies.intake = async () => {
      bench.open = { stage: "intake", kind: "approval", id: "glance" };
      return { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
    };
    assert.equal((await bench.advance()).ending, "paused");
    clean("paused");

    stale();
    bench.open = null;
    bench.bodies.intake = async () => ({ stage: "intake", outcome: "failed", reason: "provision_failed", class: "infra", checks: [] });
    assert.equal((await bench.advance()).ending, "failed");
    clean("failed");

    stale();
    bench.bodies = {};
    let asked = 0;
    bench.route = () => {
      asked += 1;
      if (asked > 2) throw new Error("the route broke");
      return { next: "intake", mode: "start" };
    };
    const thrown = await bench.advance();
    assert.equal(thrown.ending === "failed" && thrown.reason, "runner_error");
    clean("a throw");
    assert.equal(bench.said.filter((line) => /stale/.test(line)).length, 4, "each takeover was said");
  });
});

test("SR51: a runs folder that is not there holds no lock and gives none: nothing is made for it", async () => {
  await withBench([], async (bench) => {
    const nowhere = { runId: "run-1", runDir: path.join(bench.root, "no-such-runs", "run-1") };
    assert.equal(readLock(nowhere.runDir), null);
    assert.throws(() => takeLock(nowhere, bench.process()), /ENOENT/);
    assert.equal(fs.existsSync(path.join(bench.root, "no-such-runs")), false);
  });
});

// Task SR72 (spec ldatm-stage-runner, DR-SR6, AC-SR7.2 and AC-SR7.10; review finding SRR3): `runner-helper.json`
// beside the lock while a helper runs, and a stale lock read as held while the helper group that file names for the
// same lock id still has a process. The helper runner here is the real one over a made-up way of starting a process:
// it says a made-up process id was started, and starts nothing. The made-up groups that still have a process are the
// bench's own list. The process test with a real helper and SIGKILL is in `runner-hangup.test.ts`.

const DEAD_LOCK = { schema: 1, lock_id: "dead-runner", pid: 999, run_id: "run-0", since: "2026-12-19T08:00:00.000Z" };

/** A helper runner whose helper is "started" as process `pgid`; `during` runs while it is said to run. */
function fakeHelpers(pgid: number, marks: ReturnType<typeof helperMarks>, during: () => void = () => undefined): ReturnType<typeof helperExec> {
  const exec: GroupExecFn = async (_file, _args, options) => {
    options.onSpawn?.(pgid);
    during();
    return { code: 0, stdout: "", stderr: "" };
  };
  return helperExec({ python: ["python3"], scriptPython: ["python3"], helpersDir: "/helpers", exec, onGroup: marks.started });
}

function marksOf(bench: Bench): ReturnType<typeof helperMarks> {
  return helperMarks(bench.process());
}

function helperFile(bench: Bench): string {
  return path.join(bench.runsDir, RUNNER_HELPER_FILE);
}

test("SR72 (DR-SR6): while a helper the runner started runs, runner-helper.json beside the lock names the lock id, the helper's process group and the time, written whole; it is removed when the helper has ended", async () => {
  await withBench(["intake"], async (bench) => {
    const marks = marksOf(bench);
    let seen: Record<string, unknown> | null = null;
    let names: string[] = [];
    bench.bodies.intake = async (_run, signal) => {
      await fakeHelpers(5150, marks, () => {
        seen = JSON.parse(fs.readFileSync(helperFile(bench), "utf8")) as Record<string, unknown>;
        names = fs.readdirSync(bench.runsDir).sort();
      })({ helper: "intake_form.py", args: ["provision"], capMs: 10_000 }, signal);
      assert.equal(fs.existsSync(helperFile(bench)), false, "removed as soon as the helper has ended");
      bench.todo.shift();
      return { stage: "intake", outcome: "done" };
    };
    // Written whole: the text goes to a temporary file beside it, which is renamed over it. The renames are watched.
    const renames: Array<[string, string]> = [];
    const rename = fs.renameSync;
    fs.renameSync = (from: fs.PathLike, to: fs.PathLike): void => {
      renames.push([path.basename(String(from)), path.basename(String(to))]);
      rename(from, to);
    };
    try {
      assert.equal((await bench.advance({ helperMarks: marks })).ending, "done");
    } finally {
      fs.renameSync = rename;
    }
    assert.deepEqual(renames.filter(([, to]) => to === RUNNER_HELPER_FILE), [[`${RUNNER_HELPER_FILE}.4242.tmp`, RUNNER_HELPER_FILE]]);
    assert.deepEqual(seen, { schema: 1, lock_id: "lock-4242-1", pgid: 5150, since: "2026-12-20T10:00:00.000Z" });
    assert.deepEqual(names, ["run-1", RUNNER_HELPER_FILE, RUNNER_LOCK_FILE].sort(), "no temporary file is left beside it");
    assert.deepEqual(fs.readdirSync(bench.runsDir), ["run-1"]);
  });
});

test("SR72 (DR-SR6, AC-SR7.6): no runner-helper.json is left when an advance ends done, paused or failed, or throws, and none is written for a helper started with no lock held", async () => {
  await withBench(["intake"], async (bench) => {
    const marks = marksOf(bench);
    const helps = fakeHelpers(5150, marks);
    const endings: Array<[string, () => Promise<import("../src/ports/stage.js").StageOutcome>]> = [
      ["done", async () => (bench.todo.shift(), { stage: "intake", outcome: "done" })],
      ["paused", async () => ({ stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } })],
      ["failed", async () => ({ stage: "intake", outcome: "failed", reason: "provision_failed", class: "infra", checks: [] })],
      ["failed", async () => {
        throw new Error("the stage broke after its helper");
      }],
    ];
    for (const [ending, after] of endings) {
      bench.todo = ["intake"];
      bench.bodies.intake = async (_run, signal) => {
        await helps({ helper: "intake_form.py", args: ["provision"], capMs: 10_000 }, signal);
        return after();
      };
      assert.equal((await bench.advance({ helperMarks: marks })).ending, ending);
      assert.equal(fs.existsSync(helperFile(bench)), false, ending);
      assert.equal(bench.lock(), null, ending);
    }
    // After the advance has let its lock go, a helper is marked under no lock.
    await helps({ helper: "intake_form.py", args: ["start"], capMs: 10_000 }, new AbortController().signal);
    assert.deepEqual(fs.readdirSync(bench.runsDir), ["run-1"]);
  });
});

test("SR72 (AC-SR7.10; review finding SRR3): a lock whose process is gone, while the helper group runner-helper.json names for its lock id still has a process, is held: refused with lock_held before any stage, the group named on the error stream and in the detail, and nothing written", async () => {
  await withBench(["intake"], async (bench) => {
    fs.writeFileSync(bench.lockFile, `${JSON.stringify(DEAD_LOCK)}\n`);
    fs.writeFileSync(helperFile(bench), `${JSON.stringify({ schema: 1, lock_id: "dead-runner", pgid: 5150, since: "2026-12-19T08:00:01.000Z" })}\n`);
    bench.groups.add(5150);
    const before = new Map(fs.readdirSync(bench.runsDir).map((name) => [name, fs.statSync(path.join(bench.runsDir, name)).isFile() ? fs.readFileSync(path.join(bench.runsDir, name), "utf8") : "folder"]));
    const result = await bench.advance({ helperMarks: marksOf(bench) });
    assert.equal(result.ending, "refused");
    assert.equal(result.ending === "refused" && result.why, "lock_held");
    assert.match(result.ending === "refused" ? result.detail : "", /process group 5150/);
    assert.deepEqual(bench.calls, [], "no check or stage");
    assert.equal(bench.said.length, 1);
    assert.match(bench.said[0] ?? "", /process group 5150/);
    assert.doesNotMatch(bench.said[0] ?? "", /took over/);
    const after = new Map(fs.readdirSync(bench.runsDir).map((name) => [name, fs.statSync(path.join(bench.runsDir, name)).isFile() ? fs.readFileSync(path.join(bench.runsDir, name), "utf8") : "folder"]));
    assert.deepEqual(after, before, "the lock, the helper file and the folder are as they were");

    // The group ends: the lock is stale now, and is taken over; the dead runner's helper file goes with it.
    bench.groups.delete(5150);
    bench.said = [];
    assert.equal((await bench.advance({ helperMarks: marksOf(bench) })).ending, "done");
    assert.match(bench.said[0] ?? "", /took over a stale runner lock/);
    assert.deepEqual(fs.readdirSync(bench.runsDir), ["run-1"]);
  });
});

test("SR72 (AC-SR7.2): a helper file that names another lock id, can't be read, or names a group with no process does not hold a dead runner's lock", async () => {
  for (const [label, text, live] of [
    ["another lock id", JSON.stringify({ schema: 1, lock_id: "someone-else", pgid: 5150, since: "t" }), true],
    ["a group with no process", JSON.stringify({ schema: 1, lock_id: "dead-runner", pgid: 5150, since: "t" }), false],
    ["text cut short", '{"schema": 1, "lock_id": "dead-run', true],
    ["a group id that names every process", JSON.stringify({ schema: 1, lock_id: "dead-runner", pgid: 1, since: "t" }), true],
  ] as const) {
    await withBench(["intake"], async (bench) => {
      fs.writeFileSync(bench.lockFile, `${JSON.stringify(DEAD_LOCK)}\n`);
      fs.writeFileSync(helperFile(bench), text);
      if (live) bench.groups.add(5150).add(1);
      assert.equal((await bench.advance({ helperMarks: marksOf(bench) })).ending, "done", label);
      assert.match(bench.said[0] ?? "", /took over a stale runner lock/, label);
    });
  }
  // The file is read as a helper only when it is whole.
  await withBench(["intake"], async (bench) => {
    fs.writeFileSync(helperFile(bench), JSON.stringify({ schema: 1, lock_id: "x", pgid: 1, since: "t" }));
    assert.equal(readHelper(bench.run.runDir), null);
    fs.writeFileSync(helperFile(bench), JSON.stringify({ schema: 1, lock_id: "x", pgid: 77, since: "t" }));
    assert.deepEqual(readHelper(bench.run.runDir), { schema: 1, lock_id: "x", pgid: 77, since: "t" });
  });
});

test("SR72 (AC-SR7.1): a live runner's lock is refused as before, with no group named, whatever the helper file says", async () => {
  await withBench(["intake"], async (bench) => {
    bench.alive.add(777);
    fs.writeFileSync(bench.lockFile, `${JSON.stringify({ ...DEAD_LOCK, pid: 777 })}\n`);
    fs.writeFileSync(helperFile(bench), JSON.stringify({ schema: 1, lock_id: "dead-runner", pgid: 5150, since: "t" }));
    bench.groups.add(5150);
    const result = await bench.advance({ helperMarks: marksOf(bench) });
    assert.equal(result.ending === "refused" && result.why, "lock_held");
    assert.match(result.ending === "refused" ? result.detail : "", /process 777 holds it/);
    assert.deepEqual(bench.said, []);
  });
});
