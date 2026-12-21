import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { TRACING_VARIABLES } from "../src/adapters/langgraph/tracing-off.js";
import { ENGINE_NAMES } from "../src/wire/limits.js";
import { listing } from "./support/advance-bench.js";
import { fixtureDir } from "./support/run-fixtures.js";
import { APP_DIR } from "./support/scripted-run.js";
import { DEVICE_EFFECTS, alive } from "./support/stand-in-helpers.js";
import { WHOLE_RUN_ID, WholeRun, approvedHash, stageRows, withWholeRun, type Ran } from "./support/whole-run.js";

// Spec ldatm-stage-runner, AC-SR3.2, AC-SR9.5, AC-SR12.4, AC-SR12.7; ADR 0031 FF-31.5 and FF-31.12 (task SR56). One
// whole run of the stage runner, over separate processes, once for each engine: `run start` ends at the intake form;
// a resume with nothing approved ends there again; the person approves; a resume provisions and goes on to the
// Author's ask; a resume with nothing answered ends there again; the person answers; a resume authors, replays and
// reports. Two pauses, six processes that advance, and a status read between them.
//
// What runs and what stands in is said in `test/support/whole-run-child.ts`. In short: the command line and all of the
// runner are the app's own, the contract check is the helpers' real checker, the Author stage is the scripted loop,
// and every helper is a stand-in that counts its calls in a file outside the run folder. No device, no model, no
// network address, and no wait on a real clock for a cap.
//
// The golden file `test/fixtures/runner-golden.jsonl` is written by hand from the spec's row rules (AC-SR2.5, AC-SR3.4,
// AC-SR3.5, AC-SR9.2 to AC-SR9.4), and is the same file for both engines: an engine changes no row.

const GOLDEN_FILE = path.join(APP_DIR, "test", "fixtures", "runner-golden.jsonl");

function golden(): Array<Record<string, unknown>> {
  return fs.readFileSync(GOLDEN_FILE, "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as Record<string, unknown>);
}

/** One command's ending as the tests read it: the exit code and the one JSON line. */
function ended(ran: Ran, what: string): { code: number | null; result: Record<string, unknown> } {
  assert.equal(ran.lines.length, 1, `${what}: one line on standard output, not ${JSON.stringify(ran.lines)}; the error stream said: ${ran.stderr}`);
  assert.ok(ran.result !== null, `${what}: the line is one JSON object`);
  return { code: ran.code, result: ran.result };
}

const INTAKE_PAUSE = { stage: "intake", kind: "approval", id: "glance", url: "http://127.0.0.1:49200/" };
const ASK_PAUSE = { stage: "author", kind: "ask", id: "ask-0001", url: "http://127.0.0.1:49201/" };

/** What every command of a whole run is held to, whatever it did: its own process, which is gone, and no lock left. */
function left(run: WholeRun, ran: Ran, pids: number[], what: string): void {
  assert.ok(ran.child !== null, `${what}: the process reported its own end; the error stream said: ${ran.stderr}`);
  assert.equal(pids.includes(ran.child.pid), false, `${what}: a process of its own`);
  pids.push(ran.child.pid);
  assert.equal(alive(ran.child.pid), false, `${what}: the process has ended (AC-SR7.6)`);
  assert.equal(fs.existsSync(run.lockFile), false, `${what}: no runner lock is left`);
  assert.equal(fs.existsSync(run.stopFile), false, `${what}: no stop request was written`);
}

/** The whole run for one engine. Returns what the test of both compares. */
function wholeRun(run: WholeRun, engine: string): { rows: Array<Record<string, unknown>>; runner: string[]; author: string[] } {
  const pids: number[] = [];
  const base = { run_id: WHOLE_RUN_ID, run_dir: run.runDir, engine };
  const advanced: Ran[] = [];
  const advance = (ran: Ran, what: string): { code: number | null; result: Record<string, unknown> } => {
    left(run, ran, pids, what);
    advanced.push(ran);
    return ended(ran, what);
  };
  const status = (what: string): Record<string, unknown> => {
    const before = listing(run.runDir);
    const calls = run.calls().length;
    const ran = run.status();
    left(run, ran, pids, what);
    const { code, result } = ended(ran, what);
    assert.equal(code, 0, what);
    assert.deepEqual(listing(run.runDir), before, `${what}: status changes no file (AC-SR8.2)`);
    assert.equal(run.calls().length, calls, `${what}: status runs no helper`);
    // AC-SR12.7: a command that advances nothing loads no engine.
    assert.deepEqual(Object.values(ran.child?.tracing ?? {}), [null, null, null, null], what);
    return result;
  };

  // 1. `run start`: the folder is made by the helper's preflight, and the intake form is served.
  let now = advance(run.start(), "start");
  assert.deepEqual(now, { code: 5, result: { ending: "paused", ...base, pause: INTAKE_PAUSE } });
  assert.deepEqual(run.names("runner"), ["preflight", "start"]);
  assert.deepEqual(status("status at the form"), { run_id: WHOLE_RUN_ID, run_dir: run.runDir, next: "intake", why: null, pause: { stage: "intake", kind: "approval", id: "glance", answered: false }, live: null, stop_requested: false });

  // 2. A resume with nothing approved (AC-SR3.2): the pause stays open, and no helper is run.
  now = advance(run.resume(), "resume, nothing approved");
  assert.deepEqual(now, { code: 5, result: { ending: "paused", ...base, pause: INTAKE_PAUSE } });
  assert.deepEqual(run.names("runner"), ["preflight", "start"], "a resume with nothing approved changes no count");
  assert.deepEqual(run.names("author"), []);

  // 3. The person approves. The resume provisions, once, and the Author stage starts and asks.
  run.personApproves();
  now = advance(run.resume(), "resume, approved");
  assert.deepEqual(now, { code: 5, result: { ending: "paused", ...base, pause: ASK_PAUSE } });
  assert.deepEqual(run.names("runner"), ["preflight", "start", "provision"]);
  assert.deepEqual(run.names("author"), ["start-record", "observe", "ask-status", "ask-open"]);
  assert.deepEqual(status("status at the ask").pause, { stage: "author", kind: "ask", id: "ask-0001", answered: false });

  // 4. A resume with nothing answered (AC-SR3.2): the Author stage reads the ask's status and does nothing else.
  now = advance(run.resume(), "resume, nothing answered");
  assert.deepEqual(now, { code: 5, result: { ending: "paused", ...base, pause: ASK_PAUSE } });
  assert.deepEqual(run.names("runner"), ["preflight", "start", "provision"], "a resume with nothing answered changes no count");
  assert.deepEqual(run.names("author"), ["start-record", "observe", "ask-status", "ask-open", "ask-status"], "the one call is a read: nothing is done to a device");

  // 5. The person answers. The resume authors, replays and reports.
  run.personAnswers();
  assert.deepEqual(status("status, answered").pause, { stage: "author", kind: "ask", id: "ask-0001", answered: true });
  now = advance(run.resume(), "resume, answered");
  assert.deepEqual(now, { code: 0, result: { ending: "done", ...base } });
  assert.deepEqual(run.names("runner"), ["preflight", "start", "provision", "replay", "build", "schema_check"]);
  assert.deepEqual(run.names("author"), ["start-record", "observe", "ask-status", "ask-open", "ask-status", "ask-status", "resume", "start-record", "stamp", "finalize"]);
  const rowsAtTheEnd = run.rows().length;

  // 6. A resume of a run that is done: done again, with no stage, no helper and no row.
  now = advance(run.resume(), "resume, done");
  assert.deepEqual(now, { code: 0, result: { ending: "done", ...base } });
  assert.equal(run.calls().length, 16 + run.calls().filter((call) => call.side === "author" && call.name === "schema_check").length);
  assert.equal(run.rows().length, rowsAtTheEnd);
  assert.deepEqual(status("status, done"), { run_id: WHOLE_RUN_ID, run_dir: run.runDir, next: "done", why: null, pause: null, live: null, stop_requested: false });

  // FF-31.5: the counting stand-in saw each device effect once, across every pause and resume and all six processes.
  for (const effect of DEVICE_EFFECTS) assert.equal(run.names("runner").filter((name) => name === effect).length, 1, `${effect} ran once`);
  // The Author's own device steps, through its helpers: the device session is rebuilt once, and the script sealed once.
  for (const once of ["ask-open", "resume", "finalize"]) assert.equal(run.names("author").filter((name) => name === once).length, 1, `the Author's ${once} ran once`);
  const perProcess = advanced.map((ran) => run.calls().filter((call) => call.pid === ran.child?.pid && DEVICE_EFFECTS.includes(call.name)).map((call) => call.name));
  assert.deepEqual(perProcess, [[], [], ["provision"], [], ["replay"], []], "which process did which device effect");

  // AC-SR12.7: the tracing variables say which adapter a process loaded. The LangGraph adapter sets them when it is
  // loaded; a process that ran the plain loop leaves them as it found them, which is unset.
  assert.deepEqual(Object.keys(advanced[0]?.child?.tracing ?? {}), [...TRACING_VARIABLES]);
  for (const ran of advanced) assert.deepEqual(Object.values(ran.child?.tracing ?? {}), engine === "langgraph" ? ["false", "false", "false", "false"] : [null, null, null, null]);
  // The plain loop keeps no checkpoint (AC-SR4.6); a run that is done has no use for one either.
  if (engine === "plain") assert.equal(fs.existsSync(run.checkpointFolder), false);

  // The events file as a whole: order numbers run on by one across the six processes and both writers, and every
  // start row has its end row, of the same stage and segment, before the next start (AC-SR2.6).
  const rows = run.rows();
  assert.deepEqual(rows.map((row) => row.seq), rows.map((_, at) => at + 1));
  const stage = rows.filter((row) => row.type === "stage_started" || row.type === "stage_ended");
  assert.equal(stage.length % 2, 0);
  for (let at = 0; at < stage.length; at += 2) assert.deepEqual([stage[at]?.type, stage[at + 1]?.type, stage[at + 1]?.stage, stage[at + 1]?.segment], ["stage_started", "stage_ended", stage[at]?.stage, stage[at]?.segment]);
  return { rows: stageRows(rows), runner: run.names("runner"), author: run.names("author") };
}

test("SR56: the support's approval hash is the intake helper's: for a fixture folder the helper's hash was written for, it gives the folder's own hash, and a changed approved field changes it", () => {
  for (const name of ["ios-03a-provision-pending", "android-03a-provision-pending", "ios-08-authored"]) {
    const dir = fixtureDir(name);
    const intake = JSON.parse(fs.readFileSync(path.join(dir, "intake.json"), "utf8")) as Record<string, unknown>;
    const written = fs.readFileSync(path.join(dir, "intake-approved.sha256"), "utf8").trim();
    assert.equal(approvedHash(intake), written, name);
    // What provisioning writes is no part of it; what the person approved is.
    assert.equal(approvedHash({ ...intake, provision: { status: "ready" }, finished_at: "later", duration_s: 99.5 }), written, name);
    assert.notEqual(approvedHash({ ...intake, run_profile: "rehearsal" }), written, name);
  }
});

for (const engine of ENGINE_NAMES) {
  test(`SR56 (AC-SR9.5, AC-SR3.2, AC-SR12.4, FF-31.5, FF-31.12; engine ${engine}): one whole run over separate processes, with two pauses: the stage rows equal the hand-written golden file, every device effect is counted once, and a resume with nothing answered changes no count`, async () => {
    // The default engine is asked for by naming none (AC-SR12.3), so the same run also shows what runs then.
    await withWholeRun(engine === ENGINE_NAMES[0] ? undefined : engine, (run) => {
      // AC-SR12.4: both engines are held to the same golden file here, and inside `wholeRun` to the same helper calls
      // in the same order, written out once.
      const made = wholeRun(run, engine).rows;
      const rows = golden();
      assert.deepEqual(made, rows);
      // Bad examples, each made from this run's own rows: the comparison that just passed fails on every one.
      const changed = made.map((row, at) => (at === 8 ? { ...row, reason: "authored" } : row));
      const shape = made.map((row, at) => (at === 1 ? { ...row, step_index: 1 } : row));
      const missing = made.filter((_, at) => at !== 7);
      const swapped = [...made.slice(0, 17), made[19], made[20], made[17], made[18]];
      for (const [what, bad] of Object.entries({ "a changed reason": changed, "a field added": shape, "a missing resumed row": missing, "report before replay": swapped })) {
        assert.throws(() => assert.deepEqual(bad, rows), assert.AssertionError, what);
      }
    });
  });
}

test("SR56 (FF-31.12): the golden file is written by hand and says what the run is: two pauses, each opened and resumed once, four stages, with the times and the order numbers set aside and nothing else", () => {
  const rows = golden();
  assert.equal(rows.length, 21);
  assert.deepEqual(rows.filter((row) => row.type === "resumed").map((row) => [row.stage, row.kind, row.open_id, row.agent, row.loop, row.model_requested]), [["intake", "approval", "glance", "ldatm-app/runner", "none", "none"], ["author", "ask", "ask-0001", "ldatm-app/scripted", "scripted", "scripted"]]);
  assert.deepEqual(rows.filter((row) => row.type === "paused").map((row) => [row.stage, row.segment, row.kind, row.open_id]), [["intake", 1, "approval", "glance"], ["intake", 2, "approval", "glance"], ["author", 1, "ask", "ask-0001"]]);
  assert.deepEqual([...new Set(rows.map((row) => row.stage))], ["intake", "author", "replay", "report"]);
  assert.deepEqual([...new Set(rows.map((row) => row.run_id))], [WHOLE_RUN_ID]);
  for (const row of rows) assert.deepEqual([row.seq, row.at, "ms" in row ? row.ms : "<ms>"], ["<seq>", "<at>", "<ms>"]);
  // AC-SR9.3: a stage with no model spends nothing.
  for (const row of rows.filter((one) => one.type === "stage_ended" && one.stage !== "author")) assert.deepEqual(row.usage, { turns: 0, usd: 0, tool_calls: 0 });
  // The other golden file is the Author stage's own, and is not this one.
  assert.notEqual(fs.readFileSync(GOLDEN_FILE, "utf8"), fs.readFileSync(path.join(APP_DIR, "test", "fixtures", "events-golden.jsonl"), "utf8"));
});

test("SR56 (AC-SR3.1, FF-31.5): over processes, a resume whose checkpoint waits on another pause than the open one is refused with pause_mismatch and exit 2: no stage runs, no helper is called, and the next resume goes by the files", async () => {
  await withWholeRun("langgraph", (run) => {
    assert.equal(run.start().code, 5);
    run.personApproves();
    assert.equal(run.resume().code, 5);
    const calls = run.calls().length;
    const rows = run.rows().length;
    // The checkpoint's wait is changed under it, as `runner-resume.test.ts` does it: the files show `ask-0001` open,
    // and the checkpoint's node now holds `ask-9`.
    const newest = fs.readdirSync(run.checkpointFolder).filter((name) => name.startsWith("cp-")).sort().at(-1) ?? "";
    const file = path.join(run.checkpointFolder, newest);
    const held = JSON.parse(fs.readFileSync(file, "utf8")) as { checkpoint: { channel_values: { pause: { kind: string; id: string } } } };
    assert.deepEqual(held.checkpoint.channel_values.pause, { kind: "ask", id: "ask-0001" });
    held.checkpoint.channel_values.pause.id = "ask-9";
    fs.writeFileSync(file, JSON.stringify(held));

    const refused = ended(run.resume(), "the refused resume");
    assert.equal(refused.code, 2);
    assert.deepEqual([refused.result.ending, refused.result.why], ["refused", "pause_mismatch"]);
    assert.equal(run.calls().length, calls, "no helper of either side was called");
    assert.equal(run.rows().length, rows, "no stage ran: no row");
    assert.equal(fs.existsSync(run.checkpointFolder), false, "the checkpoint that was handed the wrong resume is thrown away");
    assert.equal(fs.existsSync(run.lockFile), false);

    // The next resume routes by the files: nothing was answered, so the Author stage pauses on its ask again; then the
    // answer is given and the run goes to its end with each device effect once.
    const again = ended(run.resume(), "the next resume");
    assert.deepEqual([again.code, again.result.ending, again.result.pause], [5, "paused", ASK_PAUSE]);
    run.personAnswers();
    assert.equal(run.resume().code, 0);
    for (const effect of DEVICE_EFFECTS) assert.equal(run.names("runner").filter((name) => name === effect).length, 1, `${effect} ran once`);
  });
});

test("SR56 (AC-SR4.7, FF-31.5): over processes, a checkpoint that is another run's is not resumed: the run goes by its own files, and each device effect still runs once", async () => {
  await withWholeRun("langgraph", async (other) => {
    assert.equal(other.start().code, 5);
    other.personApproves();
    assert.equal(other.resume().code, 5);
    await withWholeRun("langgraph", (run) => {
      assert.equal(run.start().code, 5);
      run.personApproves();
      assert.equal(run.resume().code, 5);
      // The other run's checkpoint, put where this run's was, under another run id.
      fs.rmSync(run.checkpointFolder, { recursive: true });
      fs.mkdirSync(run.checkpointFolder);
      for (const name of fs.readdirSync(other.checkpointFolder)) {
        const text = fs.readFileSync(path.join(other.checkpointFolder, name), "utf8").split(WHOLE_RUN_ID).join("run-20261220-090000");
        fs.writeFileSync(path.join(run.checkpointFolder, name), text);
      }
      const paused = ended(run.resume(), "the resume over another run's checkpoint");
      assert.deepEqual([paused.code, paused.result.ending, paused.result.pause], [5, "paused", ASK_PAUSE]);
      assert.deepEqual(run.names("author").slice(-1), ["ask-status"], "the stage was asked once, and read the ask's status");
      run.personAnswers();
      assert.equal(run.resume().code, 0);
      for (const effect of DEVICE_EFFECTS) assert.equal(run.names("runner").filter((name) => name === effect).length, 1, `${effect} ran once`);
    });
  });
});

test("SR56 (AC-SR7.1, AC-SR8.3): over processes, a command that finds a live runner's lock is refused with lock_held and exit 2 and changes nothing; stop then asks that runner by its lock id and signals nothing", async () => {
  await withWholeRun("plain", (run) => {
    assert.equal(run.start().code, 5);
    // A live runner on this run: the lock names this test's own process, which is alive and is no runner.
    const lock = { schema: 1, lock_id: "lock-of-the-test", pid: process.pid, run_id: WHOLE_RUN_ID, since: "2026-12-20T10:00:00.000Z" };
    fs.writeFileSync(run.lockFile, `${JSON.stringify(lock)}\n`);
    const before = listing(run.runDir);
    const calls = run.calls().length;
    const refused = ended(run.resume(), "resume with a live runner");
    assert.equal(refused.code, 2);
    assert.deepEqual([refused.result.ending, refused.result.why], ["refused", "lock_held"]);
    assert.deepEqual(listing(run.runDir), before);
    assert.equal(run.calls().length, calls);
    assert.deepEqual(JSON.parse(fs.readFileSync(run.lockFile, "utf8")), lock, "the live runner's lock is left as it was");

    const live = ended(run.status(), "status with a live runner").result;
    assert.deepEqual([live.live, live.stop_requested], [{ lock_id: "lock-of-the-test", pid: process.pid, since: "2026-12-20T10:00:00.000Z" }, false]);
    const asked = ended(run.stop(), "stop");
    assert.deepEqual(asked, { code: 0, result: { stop: "requested", lock_id: "lock-of-the-test" } });
    assert.equal((JSON.parse(fs.readFileSync(run.stopFile, "utf8")) as { lock_id: string }).lock_id, "lock-of-the-test");
    assert.equal(ended(run.status(), "status after stop").result.stop_requested, true);
    // This process was named by the lock and is still here: `stop` wrote a file and signalled nothing (policy, row 13).
    assert.equal(alive(process.pid), true);

    // The runner is gone: its lock is stale, the next resume takes it over and says so, and the old stop request names
    // a lock that is no longer held, so it stops nothing (AC-SR7.2, AC-SR7.4).
    fs.writeFileSync(run.lockFile, `${JSON.stringify({ ...lock, pid: 2 ** 22 + 1 })}\n`);
    const taken = run.resume();
    assert.equal(taken.code, 5);
    assert.match(taken.stderr, /took over a stale runner lock/);
    assert.equal(fs.existsSync(run.lockFile), false);
    assert.equal(fs.existsSync(run.stopFile), true, "the old request is left where it is");
  });
});
