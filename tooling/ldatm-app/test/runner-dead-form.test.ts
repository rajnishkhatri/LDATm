import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { RUNNER_LOCK_FILE } from "../src/wire/limits.js";
import { AdoptedRuns } from "./support/adopted.js";
import { runFixture } from "./support/run-fixtures.js";
import type { Ran } from "./support/whole-run.js";

// Task SR73 (spec ldatm-stage-runner, AC-SR5.5; review finding SRR7): a form whose process is gone is served again.
// `server-state.json` outlives the form's server after a restart or a killed process. Before this task the intake stage
// ran nothing while the file was there, so every resume ended paused with the dead address. Now a state file whose
// `pid` names no live process (signal 0 only) is taken as no form served, and the helper's `start` is run again. A
// live form is left alone, as wave 3's choice 11 says: a second `start` would give the folder a new token.
//
// Phase 8's scratch run 6, as a test: the fixture folder `ios-02-form-served`, adopted under a made-up subjects root
// and resumed by the app's own `run resume` in a process of its own, whose process is the real one, so whether the
// form's process is there is asked with a real signal 0. The old address is made another port than the one the
// stand-in `start` serves at, so the result shows which form it names. Every helper is a stand-in.

const OLD_URL = "http://127.0.0.1:49999/";
const NEW_URL = "http://127.0.0.1:49200/";

/** A process id that no process has now: a process that has started and ended. */
function deadPid(): number {
  const ran = spawnSync(process.execPath, ["-e", "process.stdout.write(String(process.pid))"], { encoding: "utf8" });
  return Number(ran.stdout);
}

function pauseOf(ran: Ran): Record<string, unknown> {
  assert.ok(ran.result !== null, `one JSON line on standard output; the error stream said: ${ran.stderr}`);
  return { code: ran.code, ending: ran.result.ending, url: (ran.result.pause as { url?: unknown } | undefined)?.url };
}

/** The served-form fixture, its state file naming a process id and the old address. */
function servedBy(runs: AdoptedRuns, pid: number): string {
  const fixture = runFixture("ios-02-form-served");
  assert.deepEqual(fixture.route, { next: "intake", mode: "resume" });
  const dir = runs.adopt(fixture.name);
  const file = path.join(dir, "server-state.json");
  const state = JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, unknown>;
  fs.writeFileSync(file, `${JSON.stringify({ ...state, url: OLD_URL, port: 49999, pid, run_dir: dir }, null, 2)}\n`);
  return dir;
}

test("SR73 (AC-SR5.5; review finding SRR7): a state file whose process is gone is no form served: run resume runs intake_form.py start once and ends paused with the new form's address", async () => {
  const runs = new AdoptedRuns();
  try {
    const dir = servedBy(runs, deadPid());
    assert.deepEqual(pauseOf(runs.resumeAt(dir)), { code: 5, ending: "paused", url: NEW_URL });
    assert.deepEqual(runs.since(0, "runner"), ["start"], "the form was served again, once");
    // The new form is live (the stand-in's form process is this test's own): the next resume runs nothing and names it.
    assert.deepEqual(pauseOf(runs.resumeAt(dir)), { code: 5, ending: "paused", url: NEW_URL });
    assert.deepEqual(runs.since(0, "runner"), ["start"], "no second start for a live form");
    assert.equal(fs.existsSync(path.join(runs.runsDir, RUNNER_LOCK_FILE)), false);
  } finally {
    runs.dispose();
  }
});

test("SR73 (AC-SR5.5, AC-SR3.2): a state file whose process is live is a form served: run resume runs nothing and ends paused with its address, as before", async () => {
  const runs = new AdoptedRuns();
  try {
    // This test's own process stands for the form's server: it is there while the resume runs.
    const dir = servedBy(runs, process.pid);
    const before = fs.readFileSync(path.join(dir, "server-state.json"), "utf8");
    assert.deepEqual(pauseOf(runs.resumeAt(dir)), { code: 5, ending: "paused", url: OLD_URL });
    assert.deepEqual(runs.since(0, "runner"), []);
    assert.equal(fs.readFileSync(path.join(dir, "server-state.json"), "utf8"), before, "the live form's state file is left alone");
  } finally {
    runs.dispose();
  }
});
