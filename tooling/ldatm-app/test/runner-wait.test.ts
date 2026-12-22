import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { main } from "../src/cli.js";
import type { StageFn } from "../src/ports/stage.js";
import { exitCodeOf } from "../src/runner/commands.js";
import { WAIT_POLL_MS } from "../src/wire/limits.js";
import { passAll, stageRows } from "./support/advance-bench.js";
import { CommandsBench, OPTIONS, withCommands } from "./support/commands-bench.js";
import { fixtureDir } from "./support/run-fixtures.js";
import { approves, PROCESS_TEST_MS } from "./support/stand-in-helpers.js";

// Spec ldatm-stage-runner, AC-SR7.9 (task SR55): `--wait`. The command keeps watching an open pause by the status
// read, resumes when the pause closes, and ends `paused` when the cap passes. It is a loop around the advance, not a
// second path (plan §1, choice 4): between two advances no lock is held and no process of the runner's waits on a
// device. The clock is made up: `sleep` moves it and waits on nothing, so no test waits a real second.

/** The person answers the ask's form: the files the Author's form helper leaves. */
function answers(runDir: string, id = "ask-1"): void {
  fs.mkdirSync(path.join(runDir, "asks"), { recursive: true });
  fs.writeFileSync(path.join(runDir, "asks", `${id}.json`), "{}\n");
  fs.writeFileSync(path.join(runDir, "asks", `${id}.answer.json`), "{}\n");
}

/** An Author stand-in that leaves the files of a fixture folder, as the Author stage would, and reports what they show. */
function leaves(fixture: string, outcome: Awaited<ReturnType<StageFn>>, calls: string[]): StageFn {
  return async (run) => {
    calls.push(fixture);
    const from = fixtureDir(fixture);
    for (const name of fs.readdirSync(from)) {
      if (["intake.json", "intake-approved.sha256", "glance-csrf.token", "preflight.json", "server-state.json"].includes(name)) continue;
      fs.cpSync(path.join(from, name), path.join(run.runDir, name), { recursive: true });
    }
    if (outcome.outcome !== "paused") fs.rmSync(path.join(run.runDir, "pause-state.json"), { force: true });
    return outcome;
  };
}

const ASK: Awaited<ReturnType<StageFn>> = { stage: "author", outcome: "paused", pause: { kind: "ask", id: "ask-1" } };

test("SR55 (AC-SR7.9): with a wait, a pause that closes is resumed once: the answer is seen by the status read, one more advance runs, and the run goes on to its end", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-06-ask-open");
    const calls: string[] = [];
    // Unanswered, the Author stage pauses again (AC-SR3.2); answered, it authors.
    bench.author = async (run, signal) => (fs.existsSync(path.join(run.runDir, "asks", "ask-1.answer.json")) ? leaves("ios-08-authored", { stage: "author", outcome: "done" }, calls)(run, signal) : (calls.push("paused"), ASK));
    bench.onSleep = () => {
      if (bench.slept.length === 3) answers(runDir);
    };
    const result = await bench.commands().resume({ runDir }, OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 60 }));
    assert.deepEqual(result, { ending: "done", run_id: "ios-06-ask-open", run_dir: runDir, engine: "plain" });
    assert.deepEqual(calls, ["paused", "ios-08-authored"], "one advance at the pause, and one resume once it closed");
    assert.deepEqual(bench.slept, [WAIT_POLL_MS, WAIT_POLL_MS, WAIT_POLL_MS]);
    assert.equal(bench.engines.length, 2);
    assert.deepEqual(bench.names(), ["replay", "build", "schema_check"]);
    assert.deepEqual(stageRows(runDir).filter((row) => !row.startsWith("author")), ["replay stage_started start", "replay stage_ended done stage_done", "report stage_started start", "report stage_ended done stage_done"]);
    assert.equal(fs.existsSync(bench.lockFile), false);
  });
});

test("SR55 (AC-SR7.9): a pause that does not close ends paused when the cap passes: one advance, the status read once a second, no helper run and no lock held while waiting", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-02-form-served");
    const began = bench.clock;
    const locks: boolean[] = [];
    bench.onSleep = () => locks.push(fs.existsSync(bench.lockFile));
    const result = await bench.commands().resume({ runDir }, OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 5 }));
    assert.deepEqual(result, { ending: "paused", run_id: "ios-02-form-served", run_dir: runDir, engine: "plain", pause: { stage: "intake", kind: "approval", id: "glance", url: "http://127.0.0.1:49200/" } });
    assert.equal(exitCodeOf(result), 5);
    assert.deepEqual(bench.slept, [1000, 1000, 1000, 1000, 1000]);
    assert.equal(bench.clock - began, 5_000);
    assert.equal(bench.engines.length, 1, "one advance, and no resume");
    assert.deepEqual(bench.calls, []);
    assert.deepEqual(locks, [false, false, false, false, false]);
    assert.deepEqual(stageRows(runDir), ["intake stage_started resume", "intake paused approval", "intake stage_ended paused awaiting_approval"]);
  });
});

test("SR74 (AC-SR8.4): a signal between two status reads ends the wait at once with the paused result it holds: no further sleep, no advance, no lock, and the wait listens no more", async () => {
  for (const name of ["SIGINT", "SIGTERM", "SIGHUP"] as const) {
    await withCommands(async (bench) => {
      const runDir = bench.copy("ios-02-form-served");
      bench.onSleep = () => {
        if (bench.slept.length === 2) bench.send(name);
      };
      const result = await bench.commands().resume({ runDir }, OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 30 }));
      assert.deepEqual(result, { ending: "paused", run_id: "ios-02-form-served", run_dir: runDir, engine: "plain", pause: { stage: "intake", kind: "approval", id: "glance", url: "http://127.0.0.1:49200/" } }, name);
      assert.equal(exitCodeOf(result), 5);
      assert.deepEqual(bench.slept, [1000, 1000], `${name}: no status read after the signal`);
      assert.equal(bench.engines.length, 1, "no second advance");
      assert.equal(fs.existsSync(bench.lockFile), false);
      assert.ok(bench.said.some((line) => line.includes(`${name} ended the wait`)), name);
      // The wait took its handlers away: none of the three is listened for once the command has its result.
      assert.deepEqual(["SIGINT", "SIGTERM", "SIGHUP"].map((one) => bench.listening(one as typeof name)), [0, 0, 0], name);
      assert.deepEqual(stageRows(runDir), ["intake stage_started resume", "intake paused approval", "intake stage_ended paused awaiting_approval"]);
    });
  }
});

test("SR55 (AC-SR7.9): the cap is the whole wait: a cap that is no whole number of seconds ends on it, and the wait goes on to the next pause of the run inside the same cap", async () => {
  await withCommands(async (bench) => {
    const short = bench.copy("ios-02-form-served");
    await bench.commands().resume({ runDir: short }, OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 2.5 }));
    assert.deepEqual(bench.slept, [1000, 1000, 500]);

    // A start with a wait: the form is approved after two seconds, the run goes on to the Author's ask, and that pause
    // is watched for what is left of the cap.
    bench.slept = [];
    bench.calls = [];
    bench.clock += 60_000;
    const calls: string[] = [];
    bench.author = leaves("ios-06-ask-open", ASK, calls);
    const runDir = path.join(bench.runsDir, "run-20261220-101214");
    bench.onSleep = () => {
      if (bench.slept.length === 2) approves(runDir);
    };
    const began = bench.clock;
    const result = await bench.commands().start({ test: bench.prose, platform: "ios", options: OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 10 }) });
    assert.deepEqual(result, { ending: "paused", run_id: "run-20261220-101214", run_dir: runDir, engine: "plain", pause: { stage: "author", kind: "ask", id: "ask-1", url: null } });
    assert.equal(bench.clock - began, 10_000, "the cap is counted from the first pause, over both pauses");
    assert.equal(bench.slept.length, 10);
    assert.deepEqual(bench.names(), ["preflight", "start", "provision"], "provisioning ran once");
    assert.deepEqual(calls, ["ios-06-ask-open"], "the Author stage ran once, and was not resumed unanswered");
  });
});

// Review finding SRR13: with that return taken out of the command, it resumes the same pause without end. Nothing
// sleeps, so the made-up clock never moves and the cap never passes, and this test used to run until it was stopped by
// hand. Two things now end it: the Author stand-in throws on its third call, so a command that resumes again comes back
// with a result that is not the pause, and the test has a time limit, as the tests that start a process have.
test("SR55 (AC-SR7.9): a pause that closed and is found open again by the one resume is the caller's: the command ends paused and does not resume it again", { timeout: PROCESS_TEST_MS }, async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-06-ask-open");
    answers(runDir);
    let asked = 0;
    bench.author = async () => {
      asked += 1;
      if (asked > 2) throw new Error("the Author stage was resumed again for a pause it had already found open");
      return ASK;
    };
    const result = await bench.commands().resume({ runDir }, OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 3_600 }));
    assert.deepEqual(result, { ending: "paused", run_id: "ios-06-ask-open", run_dir: runDir, engine: "plain", pause: { stage: "author", kind: "ask", id: "ask-1", url: null } });
    assert.equal(asked, 2, "the first advance and one resume");
    assert.equal(bench.engines.length, 2, "two advances, and no third");
    assert.deepEqual(bench.slept, []);
  });
});

test("SR55: with no wait, or a wait of 0, the command ends at the first pause, and a result that is not a pause is not waited on", async () => {
  await withCommands(async (bench) => {
    for (const options of [OPTIONS(bench.subjects, { engine: "plain" }), OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 0 })]) {
      const runDir = bench.copy("ios-02-form-served");
      assert.equal((await bench.commands().resume({ runDir }, options)).ending, "paused");
      fs.rmSync(runDir, { recursive: true });
    }
    const done = await bench.commands().resume({ runDir: bench.copy("ios-09-replayed") }, OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 30 }));
    assert.equal(done.ending, "done");
    const blocked = await bench.commands().resume({ runDir: bench.copy("ios-07-author-interrupted") }, OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 30 }));
    assert.equal(blocked.ending, "blocked");
    assert.deepEqual(bench.slept, []);
    assert.equal(bench.engines.length, 4);
  });
});

test("SR55 (AC-SR7.9): a resume the wait makes that is refused, because another runner took the runs folder meanwhile, is the result", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-02-form-served");
    bench.onSleep = () => {
      if (bench.slept.length !== 1) return;
      approves(runDir);
      bench.alive.add(5151);
      bench.lockedBy(5151, "another-run");
    };
    const result = await bench.commands().resume({ runDir }, OPTIONS(bench.subjects, { engine: "plain", waitSeconds: 30 }));
    assert.equal(result.ending === "refused" && result.why, "lock_held");
    assert.deepEqual(bench.slept, [1000]);
    assert.deepEqual(bench.calls, []);
  });
});

test("SR55 (AC-SR7.9, AC-SR8.4): --wait on the command line is the cap in seconds: the command watches, and prints its one JSON line when the cap passes", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("android-02-form-served");
    const out: string[] = [];
    const parts = bench.parts();
    const code = await main(["run", "resume", "--run-dir", runDir, "--subjects-root", bench.subjects, "--model", "model-m", "--engine", "plain", "--wait", "3"], { log: () => undefined }, { check: passAll, helpers: parts.helpers, process: parts.process, stopWatch: parts.stopWatch, sleep: parts.sleep, out: (line) => out.push(line) });
    assert.equal(code, 5);
    assert.equal(out.length, 1);
    assert.equal((JSON.parse(out[0] ?? "null") as { ending: string }).ending, "paused");
    assert.deepEqual(bench.slept, [1000, 1000, 1000]);
  });
});
