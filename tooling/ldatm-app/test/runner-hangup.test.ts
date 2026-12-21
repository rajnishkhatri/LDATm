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
async function resumed(app: BoundApp, runDir: string, more: string[], send?: { name: SignalName; after: number }): Promise<Ended> {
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

      // The review's second step: the next resume finds no lock to take over, and no helper of the first still runs.
      app.waits(false);
      const second = await resumed(app, runDir, [...one.more]);
      assert.equal(second.signal, null, what);
      assert.doesNotMatch(second.err, /stale/, `${what}: no lock was left to take over`);
      assert.equal(app.calls().filter((call) => path.basename(call.file) === one.file).length, 2, `${what}: the helper was started once more, after the first had ended`);
      assert.equal(fs.existsSync(lockFile), false, what);
    }
  });
}
