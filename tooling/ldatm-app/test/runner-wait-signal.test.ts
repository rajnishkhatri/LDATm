import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import type { RunResult } from "../src/ports/run-commands.js";
import { exitCodeOf } from "../src/runner/commands.js";
import { STOP_SIGNALS } from "../src/runner/stop.js";
import { EVENTS_FILE } from "../src/wire/events.js";
import { RUNNER_LOCK_FILE } from "../src/wire/limits.js";
import { BoundApp } from "./support/bound-app.js";
import { PROCESS_TEST_MS } from "./support/stand-in-helpers.js";

// Task SR74 (spec ldatm-stage-runner, AC-SR8.4 and AC-SR7.9): a command waiting under `--wait` that gets `SIGINT`,
// `SIGTERM` or `SIGHUP` between two advances prints the `paused` result it holds and exits 5. Before this task the
// signal ended the process at once with no result, which AC-SR8.4's one JSON line does not allow. The runner is the
// app's own command in a process of its own, with the signal handlers the composition root builds; its helpers are
// stand-ins, and the form it watches is served by this test's own process, so no helper is started at all.

const CHILD = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "support", "own-helpers-child.js");

/** Waits until `ready` holds, a twentieth of a second at a time. */
async function until(ready: () => boolean, what: string): Promise<void> {
  const by = Date.now() + PROCESS_TEST_MS;
  while (!ready()) {
    if (Date.now() > by) throw new Error(`never: ${what}`);
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
}

for (const name of STOP_SIGNALS) {
  test(`SR74 (AC-SR8.4, AC-SR7.9): a command waiting under --wait that gets ${name} prints the paused result it holds, one JSON line, and exits 5, holding no lock; the run is still paused`, { timeout: 2 * PROCESS_TEST_MS }, async (t) => {
    const app = new BoundApp();
    t.after(() => app.dispose());
    const runDir = app.copy("ios-02-form-served");
    // The form is live: its process is this test's own (task SR73), so the resume serves nothing and waits on it.
    const stateFile = path.join(runDir, "server-state.json");
    fs.writeFileSync(stateFile, JSON.stringify({ ...(JSON.parse(fs.readFileSync(stateFile, "utf8")) as object), pid: process.pid, run_dir: runDir }));
    const lockFile = path.join(app.runsDir, RUNNER_LOCK_FILE);
    const rows = path.join(runDir, EVENTS_FILE);

    const child = spawn(process.execPath, [CHILD, app.appDir, "run", "resume", "--run-dir", runDir, "--subjects-root", app.subjects, "--model", "model-m", "--engine", "plain", "--wait", "30"], { stdio: ["ignore", "pipe", "pipe"] });
    let out = "";
    let err = "";
    child.stdout.setEncoding("utf8").on("data", (chunk: string) => (out += chunk));
    child.stderr.setEncoding("utf8").on("data", (chunk: string) => (err += chunk));
    const ended = new Promise<{ code: number | null; signal: NodeJS.Signals | null }>((resolve) => child.once("close", (code, signal) => resolve({ code, signal })));
    t.after(() => child.kill("SIGKILL"));

    // The first advance has ended paused and let the lock go: the command now waits between two advances.
    await until(() => fs.existsSync(rows) && fs.readFileSync(rows, "utf8").includes("stage_ended") && !fs.existsSync(lockFile), "the first advance ended");
    await new Promise((resolve) => setTimeout(resolve, 500));
    assert.equal(out, "", "nothing printed while it waits");
    const rowsBefore = fs.readFileSync(rows, "utf8");
    child.kill(name);
    const end = await ended;

    assert.equal(end.signal, null, `the command ended by itself and was not ended by ${name}; its error stream said: ${err}`);
    const lines = out.split("\n").filter((line) => line !== "");
    assert.equal(lines.length, 1, "one JSON line");
    const result = JSON.parse(lines[0] ?? "null") as RunResult;
    assert.deepEqual(result, { ending: "paused", run_id: "ios-02-form-served", run_dir: runDir, engine: "plain", pause: { stage: "intake", kind: "approval", id: "glance", url: "http://127.0.0.1:49200/" } });
    assert.equal(end.code, 5);
    assert.equal(end.code, exitCodeOf(result));
    assert.equal(fs.existsSync(lockFile), false, "no lock");
    assert.equal(fs.readFileSync(rows, "utf8"), rowsBefore, "no row written after the wait began");
    assert.deepEqual(app.calls(), [], "no helper started");
    // The run is still paused at the form.
    assert.match(rowsBefore.trim().split("\n").at(-1) ?? "", /"paused"|awaiting_approval/);
  });
}
