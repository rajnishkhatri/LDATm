import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { lockFileOf, liveLock, readLock, takeLock } from "../src/runner/lock.js";
import { RUNNER_LOCK_FILE } from "../src/wire/limits.js";
import { withBench } from "./support/advance-bench.js";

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

test("SR51: a runs folder that is not there holds no lock and gives none: nothing is made for it", async () => {
  await withBench([], async (bench) => {
    const nowhere = { runId: "run-1", runDir: path.join(bench.root, "no-such-runs", "run-1") };
    assert.equal(readLock(nowhere.runDir), null);
    assert.throws(() => takeLock(nowhere, bench.process()), /ENOENT/);
    assert.equal(fs.existsSync(path.join(bench.root, "no-such-runs")), false);
  });
});
