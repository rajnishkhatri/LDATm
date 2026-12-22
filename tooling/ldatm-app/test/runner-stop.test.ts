import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { EventsWriter } from "../src/adapters/events-file/writer.js";
import { langGraphEngine } from "../src/adapters/langgraph/engine.js";
import { plainLoop } from "../src/adapters/plain-loop/engine.js";
import type { HelperRunner } from "../src/ports/helper-runner.js";
import type { EngineName, RunnerStage, RunResult } from "../src/ports/run-commands.js";
import type { StageFn, StageOutcome } from "../src/ports/stage.js";
import { authorFilesOf, openPause, routing } from "../src/runner/route.js";
import { intakeStage } from "../src/runner/stages/intake.js";
import { replayStage } from "../src/runner/stages/replay.js";
import { reportStage } from "../src/runner/stages/report.js";
import { readStop, requestStop, STOP_SIGNALS, stopFileOf } from "../src/runner/stop.js";
import { contracting } from "../src/runner/with-contract.js";
import { RUNNER_STOP_FILE, STOP_POLL_MS } from "../src/wire/limits.js";
import { Bench, stageRows, withBench } from "./support/advance-bench.js";
import { HELPERS_DIR, realCheck } from "./support/contract.js";
import { copyFixture } from "./support/run-fixtures.js";

// Spec ldatm-stage-runner, AC-SR7.3 to AC-SR7.5 and DR-SR6 (task SR52): the stop request and the signals. A stop
// is a file in the run folder that names the live runner's lock id; the runner reads it once a second while a stage
// runs. Here the second is a timer a test fires, the signals are ones a test sends to a made-up source, and the slow
// helper is a stand-in that ends only when the stage's signal is aborted. No process is started or signalled.

const ROOT = "/subjects";
/** A form a fixture serves is taken as live (task SR73). */
const FORM_LIVE = (): boolean => true;

/** A stand-in helper that never ends by itself: it ends when the stage's signal is aborted, as the real runner's does. */
function slowHelper(): { run: HelperRunner; started: Promise<void>; calls: string[] } {
  const calls: string[] = [];
  let begun = (): void => undefined;
  const started = new Promise<void>((resolve) => (begun = resolve));
  const run: HelperRunner = (call, signal) =>
    new Promise((resolve) => {
      calls.push([call.helper, ...call.args].join(" "));
      const end = (): void => resolve({ exit: null, stdout: "", stderr: "", fault: "aborted" });
      if (signal.aborted) end();
      else signal.addEventListener("abort", end, { once: true });
      begun();
    });
  return { run, started, calls };
}

/** The bench with a slow intake: the route names the Author stage once intake has been called. */
function slowIntake(bench: Bench): ReturnType<typeof slowHelper> {
  const slow = slowHelper();
  const intake = intakeStage({ helpers: slow.run, subjectsRoot: ROOT, alive: FORM_LIVE });
  bench.bodies.intake = async (run, signal) => {
    bench.todo.shift();
    return intake(run, signal);
  };
  return slow;
}

const lockIdOf = (bench: Bench): string => String(bench.lock()?.lock_id);

const STOPPED_INTAKE = (bench: Bench, engine: EngineName = "plain"): RunResult => ({ ending: "failed", run_id: "run-1", run_dir: bench.run.runDir, engine, stage: "intake", reason: "run_stopped", class: "person", checks: [], stopped: true });

test("SR52 (DR-SR6): a stop request is one file in the run folder, written whole, that names a lock id and the time; a later one overwrites it", async () => {
  await withBench([], async (bench) => {
    assert.equal(readStop(bench.run.runDir), null);
    requestStop(bench.run.runDir, "lock-a", Date.parse("2026-12-20T10:00:03Z"));
    assert.equal(stopFileOf(bench.run.runDir), path.join(bench.run.runDir, RUNNER_STOP_FILE));
    assert.deepEqual(JSON.parse(fs.readFileSync(bench.stopFile, "utf8")), { schema: 1, lock_id: "lock-a", requested_at: "2026-12-20T10:00:03.000Z" });
    requestStop(bench.run.runDir, "lock-b", Date.parse("2026-12-20T10:00:09Z"));
    assert.deepEqual(readStop(bench.run.runDir), { schema: 1, lock_id: "lock-b", requested_at: "2026-12-20T10:00:09.000Z" });
    assert.deepEqual(fs.readdirSync(bench.run.runDir), [RUNNER_STOP_FILE], "one file, and no temporary one beside it");
    // A file that is cut short or is not a stop request reads as none.
    for (const text of ["", "{\"schema\": 1, \"lock_id\"", "[]", JSON.stringify({ schema: 1, lock_id: 7, requested_at: "t" })]) {
      fs.writeFileSync(bench.stopFile, text);
      assert.equal(readStop(bench.run.runDir), null, text);
    }
  });
});

test("SR52 (AC-SR7.3): a stop request that names the running runner's lock id aborts the stage that is running, its end row says run_stopped, no further stage runs, and the advance ends failed with run_stopped and stopped", async () => {
  for (const engine of [{ name: "plain" as const, engine: plainLoop() }, { name: "langgraph" as const, engine: langGraphEngine() }]) {
    await withBench(["intake", "author", "replay", "report"], async (bench) => {
      const slow = slowIntake(bench);
      const running = bench.advance({}, engine);
      await slow.started;
      // The poll reads the folder once a second: a tick with no stop file changes nothing.
      assert.equal(bench.polling(), 1);
      assert.equal(bench.tick(), 1);
      assert.equal(bench.polling(), 1, "the poll waits for its next second");
      requestStop(bench.run.runDir, lockIdOf(bench), bench.clock);
      bench.tick();
      assert.deepEqual(await running, STOPPED_INTAKE(bench, engine.name));
      assert.deepEqual(bench.rows(), ["intake stage_started start", "intake stage_ended failed run_stopped person"], engine.name);
      assert.deepEqual(bench.calls, ["intake"], "the route named the Author stage, and it was not run");
      assert.equal(slow.calls.length, 1);
      // The stop request is never deleted, the lock is released, and the poll and the handlers are gone.
      assert.equal(readStop(bench.run.runDir)?.lock_id, "lock-4242-1");
      assert.equal(bench.lock(), null);
      assert.equal(bench.polling(), 0);
      assert.equal(bench.listening(), 0);
    });
  }
});

test("SR52 (AC-SR7.4): a stop request that names another lock id is ignored, and so is the one an earlier runner was sent", async () => {
  await withBench(["intake"], async (bench) => {
    requestStop(bench.run.runDir, "lock-4242-0", bench.clock);
    const hold = slowHelper();
    let release = (): void => undefined;
    const held = new Promise<void>((resolve) => (release = resolve));
    bench.bodies.intake = async () => {
      void hold.run({ helper: "x", args: [], capMs: 1 }, new AbortController().signal);
      await held;
      bench.todo.shift();
      return { stage: "intake", outcome: "done" };
    };
    const before = fs.readFileSync(bench.stopFile, "utf8");
    const running = bench.advance();
    await hold.started;
    for (let second = 0; second < 5; second += 1) assert.equal(bench.tick(), 1, `second ${second}`);
    release();
    assert.deepEqual(await running, { ending: "done", run_id: "run-1", run_dir: bench.run.runDir, engine: "plain" });
    assert.deepEqual(bench.rows(), ["intake stage_started start", "intake stage_ended done stage_done"]);
    assert.equal(fs.readFileSync(bench.stopFile, "utf8"), before, "the stop request is left as it was");
  });
});

test("SR52 (AC-SR7.5): SIGINT and SIGTERM do what a stop request does", async () => {
  for (const name of ["SIGINT", "SIGTERM"] as const) {
    await withBench(["intake", "author"], async (bench) => {
      const slow = slowIntake(bench);
      const running = bench.advance();
      await slow.started;
      assert.equal(bench.listening(), 3, "one handler for each signal while the advance runs");
      bench.send(name);
      // A second signal while the stage ends changes nothing.
      bench.send(name);
      assert.deepEqual(await running, STOPPED_INTAKE(bench), name);
      assert.deepEqual(bench.rows(), ["intake stage_started start", "intake stage_ended failed run_stopped person"], name);
      assert.deepEqual(bench.calls, ["intake"], name);
      assert.equal(fs.existsSync(bench.stopFile), false, "a signal writes no stop request");
      assert.equal(bench.listening(), 0);
      assert.equal(bench.polling(), 0);
    });
  }
});

test("SRR1 (AC-SR7.5; review finding SRR1): a hang-up signal, SIGHUP, does what a stop request does too, so a closed terminal ends the stage that is running and releases the lock", async () => {
  for (const engine of [{ name: "plain" as const, engine: plainLoop() }, { name: "langgraph" as const, engine: langGraphEngine() }]) {
    await withBench(["intake", "author"], async (bench) => {
      const slow = slowIntake(bench);
      const running = bench.advance({}, engine);
      await slow.started;
      assert.deepEqual(STOP_SIGNALS, ["SIGINT", "SIGTERM", "SIGHUP"]);
      assert.equal(bench.listening(), 3, "one handler for each of the three signals while the advance runs");
      bench.send("SIGHUP");
      assert.deepEqual(await running, STOPPED_INTAKE(bench, engine.name), engine.name);
      assert.deepEqual(bench.rows(), ["intake stage_started start", "intake stage_ended failed run_stopped person"], engine.name);
      assert.deepEqual(bench.calls, ["intake"], "the route named the Author stage, and it was not run");
      assert.equal(slow.calls.length, 1);
      assert.deepEqual(bench.said, ["ldatm-app: stopping run run-1 (SIGHUP)"]);
      assert.equal(fs.existsSync(bench.stopFile), false, "a signal writes no stop request");
      assert.equal(bench.lock(), null);
      assert.equal(bench.listening(), 0);
      assert.equal(bench.polling(), 0);
    });
  }
});

test("SR52 (plan §3): the stop poll is one timer of one second, and it and the signal handlers end with the advance however it ends", async () => {
  await withBench(["intake"], async (bench) => {
    const waits: number[] = [];
    const base = bench.input();
    const result = await bench.advance({ stopWatch: { signals: base.stopWatch.signals, timer: (fire, ms) => (waits.push(ms), base.stopWatch.timer(fire, ms)) } });
    assert.equal(result.ending, "done");
    assert.deepEqual(waits, [STOP_POLL_MS]);
    assert.equal(STOP_POLL_MS, 1000);
    assert.equal(bench.polling(), 0);
    assert.equal(bench.listening(), 0);

    bench.todo = ["intake"];
    bench.bodies.intake = async () => {
      bench.open = { stage: "intake", kind: "approval", id: "glance" };
      return { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
    };
    assert.equal((await bench.advance()).ending, "paused");
    assert.equal(bench.polling(), 0);
    assert.equal(bench.listening(), 0);
  });
});

test("SR52 (AC-SR7.3, DR-SR4's stated gap): a stop during the Author stage, which records itself, ends the advance with that stage's own outcome and stopped, and runs no further stage", async () => {
  await withBench(["author", "replay", "report"], async (bench) => {
    let begun = (): void => undefined;
    const started = new Promise<void>((resolve) => (begun = resolve));
    // The Author stage maps a cancel to runner_error today (DR-SR4): the stand-in does the same.
    bench.bodies.author = (_run, signal) =>
      new Promise<StageOutcome>((resolve) => {
        bench.todo.shift();
        signal.addEventListener("abort", () => resolve({ stage: "author", outcome: "failed", reason: "runner_error", class: "runner", checks: [] }), { once: true });
        begun();
      });
    const running = bench.advance();
    await started;
    requestStop(bench.run.runDir, lockIdOf(bench), bench.clock);
    bench.tick();
    assert.deepEqual(await running, { ending: "failed", run_id: "run-1", run_dir: bench.run.runDir, engine: "plain", stage: "author", reason: "runner_error", class: "runner", checks: [], stopped: true });
    assert.deepEqual(bench.calls, ["author"]);
  });
});

test("SR52 (AC-SR7.3): a stage that ended done just as the stop came in is the last one: the next stage is not run, and the advance ends failed with run_stopped and stopped for it", async () => {
  await withBench(["intake", "author"], async (bench) => {
    bench.bodies.intake = async () => {
      bench.todo.shift();
      bench.send("SIGTERM");
      return { stage: "intake", outcome: "done" };
    };
    assert.deepEqual(await bench.advance(), { ending: "failed", run_id: "run-1", run_dir: bench.run.runDir, engine: "plain", stage: "intake", reason: "run_stopped", class: "person", checks: [], stopped: true });
    assert.deepEqual(bench.calls, ["intake"]);
    assert.deepEqual(bench.rows(), ["intake stage_started start", "intake stage_ended done stage_done"]);
  });
});

test("SR52: a stop that comes in as a stage pauses leaves the pause as the ending, and one that finds the run done leaves it done", async () => {
  await withBench(["intake"], async (bench) => {
    bench.bodies.intake = async () => {
      bench.open = { stage: "intake", kind: "approval", id: "glance" };
      bench.send("SIGINT");
      return { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
    };
    assert.equal((await bench.advance()).ending, "paused");
    bench.open = null;
    bench.bodies.intake = async () => {
      bench.todo.shift();
      bench.send("SIGINT");
      return { stage: "intake", outcome: "done" };
    };
    assert.equal((await bench.advance()).ending, "done");
  });
});

// ---- on the stage function, and wrapped with the real checker ----

const TABLE = path.join(HELPERS_DIR, "schemas", "stage-contract.json");
const ROUTING = routing(authorFilesOf(TABLE));
const ABORTED = (() => {
  const stop = new AbortController();
  stop.abort();
  return stop.signal;
})();

function inTemp<T>(use: (dir: string) => Promise<T>): Promise<T> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "sr-stop-"));
  return use(dir).finally(() => fs.rmSync(dir, { recursive: true, force: true }));
}

/** A copy of a fixture folder as a run inside a runs folder of its own. */
function runOf(name: string, dir: string): { runId: string; runDir: string } {
  const runs = fs.mkdtempSync(path.join(dir, "runs-"));
  return { runId: name, runDir: copyFixture(name, runs) };
}

const stopped = (stage: RunnerStage): StageOutcome => ({ stage, outcome: "failed", reason: "run_stopped", class: "person", checks: [] });

test("SR52 (AC-SR7.3, DR-SR4): on the stage function, a replay or a report whose helper was ended by the stage's signal reports failed with run_stopped, for either platform", async () => {
  await inTemp(async (dir) => {
    for (const platform of ["ios", "android"] as const) {
      const slow = slowHelper();
      assert.deepEqual(await replayStage({ helpers: slow.run, subjectsRoot: ROOT })(runOf(`${platform}-08-authored`, dir), ABORTED), stopped("replay"), platform);
      assert.deepEqual(await reportStage({ helpers: slow.run, subjectsRoot: ROOT })(runOf(`${platform}-09-replayed`, dir), ABORTED), stopped("report"), platform);
      assert.equal(slow.calls.length, 2, platform);
    }
  });
});

/** One advance of a copied fixture folder with the real route, the real checker and one real stage function over a slow helper. */
async function stoppedAdvance(bench: Bench, run: { runId: string; runDir: string }, stage: "intake" | "replay" | "report"): Promise<{ result: RunResult; rows: string[] }> {
  const slow = slowHelper();
  const { withContract } = contracting({
    check: realCheck(),
    mode: (runDir) => ROUTING.routeOf(runDir).mode ?? "start",
    openEvents: (one, name) => new EventsWriter({ runDir: one.runDir, runId: one.runId, stage: name }),
    openPause,
  });
  const never: StageFn = async () => {
    throw new Error("a stage that should not run");
  };
  const real = { intake: intakeStage, replay: replayStage, report: reportStage }[stage]({ helpers: slow.run, subjectsRoot: ROOT, alive: FORM_LIVE });
  const stages = { intake: withContract("intake", never), author: withContract("author", never), replay: withContract("replay", never), report: withContract("report", never), [stage]: withContract(stage, real) };
  const running = bench.advance({ run, stages, route: ROUTING.routeOf, openPause });
  await slow.started;
  bench.send("SIGTERM");
  return { result: await running, rows: stageRows(run.runDir) };
}

test("SR52 (AC-SR7.3): through the advance and the real checker, a stopped intake ends failed with run_stopped, in the row and in the result", async () => {
  await withBench([], async (bench) => {
    for (const platform of ["ios", "android"] as const) {
      const run = { runId: `${platform}-03a-provision-pending`, runDir: copyFixture(`${platform}-03a-provision-pending`, bench.runsDir) };
      const { result, rows } = await stoppedAdvance(bench, run, "intake");
      assert.deepEqual(result, { ending: "failed", run_id: run.runId, run_dir: run.runDir, engine: "plain", stage: "intake", reason: "run_stopped", class: "person", checks: [], stopped: true }, platform);
      assert.equal(rows.at(-1), "intake stage_ended failed run_stopped person", platform);
    }
  });
});

// The two tests below state what AC-SR7.3 asks of a stopped replay and a stopped report that the runner's own wrapper
// records. They were `todo` from wave 5 until the owner accepted the sixth change to DR-SR3 on 2026-12-20: the table's
// exit rules of replay and report are checked for a claimed `done` only, so a stopped stage that left no full log or
// no verdict keeps `run_stopped` in its row and in the result. Their assertions are as wave 5 wrote them.
test("SR52 (AC-SR7.3): through the advance and the real checker, a stopped replay ends failed with run_stopped, in the row and in the result", async () => {
  await withBench([], async (bench) => {
    for (const platform of ["ios", "android"] as const) {
      const run = { runId: `${platform}-08-authored`, runDir: copyFixture(`${platform}-08-authored`, bench.runsDir) };
      const { result, rows } = await stoppedAdvance(bench, run, "replay");
      assert.deepEqual(result, { ending: "failed", run_id: run.runId, run_dir: run.runDir, engine: "plain", stage: "replay", reason: "run_stopped", class: "person", checks: [], stopped: true }, platform);
      assert.equal(rows.at(-1), "replay stage_ended failed run_stopped person", platform);
    }
  });
});

test("SR52 (AC-SR7.3): through the advance and the real checker, a stopped report ends failed with run_stopped, in the row and in the result", async () => {
  await withBench([], async (bench) => {
    for (const platform of ["ios", "android"] as const) {
      const run = { runId: `${platform}-09-replayed`, runDir: copyFixture(`${platform}-09-replayed`, bench.runsDir) };
      const { result, rows } = await stoppedAdvance(bench, run, "report");
      assert.deepEqual(result, { ending: "failed", run_id: run.runId, run_dir: run.runDir, engine: "plain", stage: "report", reason: "run_stopped", class: "person", checks: [], stopped: true }, platform);
      assert.equal(rows.at(-1), "report stage_ended failed run_stopped person", platform);
    }
  });
});

test("SR52 (AC-SR7.3): whatever today's table makes of the reason, a stopped replay or report is marked stopped in the result, its stage has an end row, and no further stage runs", async () => {
  await withBench([], async (bench) => {
    for (const [stage, fixture] of [["replay", "ios-08-authored"], ["report", "ios-09-replayed"], ["replay", "android-08-authored"], ["report", "android-09-replayed"]] as const) {
      const run = { runId: fixture, runDir: copyFixture(fixture, bench.runsDir) };
      const { result, rows } = await stoppedAdvance(bench, run, stage);
      assert.equal(result.ending, "failed", fixture);
      assert.equal(result.ending === "failed" && result.stopped, true, fixture);
      assert.equal(result.ending === "failed" && result.stage, stage, fixture);
      assert.match(rows.at(-1) ?? "", new RegExp(`^${stage} stage_ended failed `), fixture);
      assert.equal(rows.filter((row) => row.includes("stage_started")).length, 1, fixture);
      assert.equal(bench.lock(), null, fixture);
    }
  });
});
