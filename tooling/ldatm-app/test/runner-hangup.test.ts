import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { exitCodeOf } from "../src/runner/commands.js";
import type { RunResult } from "../src/ports/run-commands.js";
import type { SignalName } from "../src/runner/stop.js";
import { RUNNER_LOCK_FILE } from "../src/wire/limits.js";
import { BoundApp } from "./support/bound-app.js";
import { endAll, gone, PROCESS_TEST_MS } from "./support/stand-in-helpers.js";

// Spec ldatm-stage-runner, AC-SR7.5 and AC-SR7.6; review finding SRR1 (2026-12-20): a signal sent to a real runner
// process while a helper runs. The runner is the app's own command in a process of its own, with the helper runner,
// the lock and the signal handlers the composition root builds. Every helper is a stand-in that a stand-in
// interpreter starts and that never ends by itself. No Python helper, no device and no model is started.

const CHILD = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "support", "own-helpers-child.js");

interface Ended {
  code: number | null;
  signal: NodeJS.Signals | null;
  out: string;
  err: string;
}

/** One `run resume` of a run folder, as a process. `send` is sent to it once its first helper is on record. */
async function resumed(app: BoundApp, runDir: string, more: string[], send?: { name: SignalName | "SIGKILL"; after: number }): Promise<Ended> {
  const child = spawn(process.execPath, [CHILD, app.appDir, "run", "resume", "--run-dir", runDir, "--subjects-root", app.subjects, "--model", "model-m", ...more], { stdio: ["ignore", "pipe", "pipe"] });
  let out = "";
  let err = "";
  child.stdout.setEncoding("utf8").on("data", (chunk: string) => (out += chunk));
  child.stderr.setEncoding("utf8").on("data", (chunk: string) => (err += chunk));
  const ended = new Promise<Ended>((resolve) => child.once("close", (code, signal) => resolve({ code, signal, out, err })));
  if (send !== undefined) {
    await app.started(send.after);
    child.kill(send.name);
  }
  return ended;
}

const CASES = [
  // Provisioning, by the binding's helper interpreter, under the plain loop.
  { fixture: "ios-03a-provision-pending", stage: "intake", label: "python", file: "intake_form.py", engine: "plain", more: ["--engine", "plain"] },
  // The authored script, by the binding's script interpreter, under the default engine.
  { fixture: "ios-08-authored", stage: "replay", label: "appium", file: "flow.py", engine: "langgraph", more: [] },
] as const;

for (const name of ["SIGHUP", "SIGTERM", "SIGINT"] as const) {
  test(`SRR1 (AC-SR7.5, AC-SR7.6): a runner process that gets ${name} while a helper runs ends the helper, releases the lock and prints a stopped result, for provisioning and for the replay script; the next resume takes over no lock and starts the helper once`, { timeout: 2 * PROCESS_TEST_MS }, async (t) => {
    for (const one of CASES) {
      const app = new BoundApp();
      t.after(() => {
        endAll(app.calls().map((call) => call.pid));
        app.dispose();
      });
      const runDir = app.copy(one.fixture);
      const lockFile = path.join(app.runsDir, RUNNER_LOCK_FILE);

      app.waits();
      const first = await resumed(app, runDir, [...one.more], { name, after: 1 });
      const what = `${name}, ${one.fixture}`;
      assert.equal(first.signal, null, `${what}: the runner ended by itself, and was not ended by the signal`);
      const lines = first.out.split("\n").filter((line) => line !== "");
      assert.equal(lines.length, 1, `${what}: one JSON line`);
      const result = JSON.parse(lines[0] ?? "null") as RunResult;
      assert.deepEqual(result, { ending: "failed", run_id: one.fixture, run_dir: runDir, engine: one.engine, stage: one.stage, reason: "run_stopped", class: "person", checks: [], stopped: true }, what);
      assert.equal(first.code, exitCodeOf(result), what);
      assert.match(first.err, new RegExp(`stopping run ${one.fixture} \\(${name}\\)`), what);

      const [helper, ...others] = app.calls();
      assert.deepEqual(others, [], `${what}: one helper was started`);
      assert.equal(helper?.label, one.label, what);
      assert.equal(path.basename(helper?.file ?? ""), one.file, what);
      assert.deepEqual(await gone([helper?.pid ?? 0]), [], `${what}: the helper was ended with the runner`);
      assert.equal(fs.existsSync(lockFile), false, `${what}: the lock was released`);
      assert.equal(fs.existsSync(path.join(app.runsDir, "runner-helper.json")), false, `${what}: no helper file is left (task SR72)`);

      // The review's second step: the next resume finds no lock to take over, and no helper of the first still runs.
      app.waits(false);
      const second = await resumed(app, runDir, [...one.more]);
      assert.equal(second.signal, null, what);
      assert.doesNotMatch(second.err, /stale/, `${what}: no lock was left to take over`);
      assert.equal(app.calls().filter((call) => path.basename(call.file) === one.file).length, 2, `${what}: the helper was started once more, after the first had ended`);
      assert.equal(fs.existsSync(lockFile), false, what);
      assert.equal(fs.existsSync(path.join(app.runsDir, "runner-helper.json")), false, what);
    }
  });
}

// Task SR72 (spec ldatm-stage-runner, DR-SR6, AC-SR7.2 and AC-SR7.10; review finding SRR3): a runner killed outright
// (SIGKILL) while a helper runs. The helper is the leader of a process group of its own, so it outlives the runner, and
// the lock is left. Phase 8's scratch run 1 with SIGKILL: before the fix, the next resume took the stale lock over and
// started the same helper beside the first. While a helper runs, the helper runner keeps `runner-helper.json` beside
// the lock, naming the helper's group; a stale lock whose helper group still has a process reads as held.

const HELPER_FILE = "runner-helper.json";

/** Whether a process group still has a process: signal 0 to the group. */
function groupAlive(pgid: number): boolean {
  try {
    process.kill(-pgid, 0);
    return true;
  } catch (err) {
    return (err as { code?: string }).code === "EPERM";
  }
}

test("SR72 (DR-SR6, AC-SR7.10; review finding SRR3): a runner killed outright while a helper runs leaves the helper running; the next resume ends refused with lock_held, names the helper's group and starts no second helper; once the helper has ended, the next resume takes the lock over and runs it once", { timeout: 2 * PROCESS_TEST_MS }, async (t) => {
  const app = new BoundApp();
  t.after(() => {
    endAll(app.calls().map((call) => call.pid));
    app.dispose();
  });
  const runDir = app.copy("ios-03a-provision-pending");
  const lockFile = path.join(app.runsDir, RUNNER_LOCK_FILE);
  const helperFile = path.join(app.runsDir, HELPER_FILE);

  // The first runner starts `provision`, which never ends by itself and has a child in its group, and is killed outright.
  app.waits(true, { child: true });
  const first = await resumed(app, runDir, ["--engine", "plain"], { name: "SIGKILL", after: 1 });
  assert.equal(first.signal, "SIGKILL", "the runner was killed and printed nothing");
  const [helper] = app.calls();
  assert.ok(helper !== undefined && helper.args[0] === "provision", "provision was started");
  assert.equal(groupAlive(helper.pid), true, "the helper outlived the runner, in its own group");
  assert.equal(fs.existsSync(lockFile), true, "the dead runner's lock is left");
  // DR-SR6: the file beside the lock names the helper's group, under the dead runner's lock id.
  const lock = JSON.parse(fs.readFileSync(lockFile, "utf8")) as { lock_id: string };
  const marked = JSON.parse(fs.readFileSync(helperFile, "utf8")) as Record<string, unknown>;
  assert.deepEqual({ schema: marked.schema, lock_id: marked.lock_id, pgid: marked.pgid }, { schema: 1, lock_id: lock.lock_id, pgid: helper.pid });
  assert.equal(typeof marked.since, "string");

  // AC-SR7.10: the next resume is refused before any check or stage, and names the group on the error stream.
  app.waits(false);
  const lockBefore = fs.readFileSync(lockFile, "utf8");
  const events = path.join(runDir, "run-events.jsonl");
  const rowsBefore = fs.existsSync(events) ? fs.readFileSync(events, "utf8") : null;
  const second = await resumed(app, runDir, ["--engine", "plain"]);
  assert.equal(second.signal, null);
  const refusal = JSON.parse(second.out.trim()) as RunResult;
  assert.equal(refusal.ending, "refused");
  assert.equal(refusal.ending === "refused" ? refusal.why : null, "lock_held");
  assert.equal(second.code, 2);
  assert.match(second.err, new RegExp(`process group ${helper.pid}\\b`), "the error stream names the helper's group");
  assert.doesNotMatch(second.err, /took over/);
  assert.equal(app.calls().length, 1, "no second helper was started");
  assert.equal(fs.readFileSync(lockFile, "utf8"), lockBefore, "the lock was left as it was");
  assert.equal(fs.existsSync(events) ? fs.readFileSync(events, "utf8") : null, rowsBefore, "the refused resume wrote no row");

  // The helper itself ends and its child is left in the group: the group still has a process, so the lock is held.
  assert.ok(helper.child !== undefined, "the helper started a child in its group");
  process.kill(helper.pid, "SIGKILL");
  assert.deepEqual(await gone([helper.pid]), []);
  assert.equal(groupAlive(helper.pid), true, "the child is left in the helper's group");
  const third = await resumed(app, runDir, ["--engine", "plain"]);
  assert.equal(third.code, 2);
  assert.match(third.err, new RegExp(`process group ${helper.pid}\\b`), "a group whose leader is gone is still named");
  assert.equal(app.calls().length, 1, "no second helper was started");

  // The group ends. The next resume takes the stale lock over, says so, and runs provision once more.
  endAll([helper.pid]);
  assert.deepEqual(await gone([helper.child]), []);
  assert.equal(groupAlive(helper.pid), false);
  const fourth = await resumed(app, runDir, ["--engine", "plain"]);
  assert.equal(fourth.signal, null);
  assert.match(fourth.err, /took over a stale runner lock/);
  assert.equal(app.calls().filter((call) => call.args[0] === "provision").length, 2, "provision ran once more, after the first had ended");
  assert.equal(fs.existsSync(lockFile), false, "the lock was released");
  assert.equal(fs.existsSync(helperFile), false, "no helper file is left");
});
