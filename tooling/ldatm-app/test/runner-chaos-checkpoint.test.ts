import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test, { after } from "node:test";

import { EVENTS_FILE } from "../src/wire/events.js";
import { chaosRuns, type ChaosRun } from "./support/chaos.js";
import { PAUSES, checkpointCases, control, toTheEnd, type Told } from "./support/chaos-checkpoint-cases.js";
import { preflights } from "./support/child-stand-ins.js";

// Spec ldatm-stage-runner, AC-SR4.2, AC-SR4.3, AC-SR4.8 and AC-SR9.1; ADR 0031 FF-31.6 (task SR62). Over separate
// processes of the app's own command:
//
// 1. At each of the run's two pauses, the checkpoint is deleted, damaged or made stale, and the run is taken to its
//    end. It runs the same stages, with the same helper calls and the same rows, as with the checkpoint in place.
//    This file holds the cases of the intake's approval; `runner-chaos-checkpoint-ask.test.ts` holds the Author's ask.
// 2. A whole run whose events file can't be written ends as the writable one does.
//
// The checkpoint is the LangGraph engine's: the plain loop keeps none. The in-process cases of the same rules are in
// `runner-resume.test.ts` and `runner-checkpoint.test.ts`; here every advance is a process of its own, so what a case
// changes on disk is all that the next advance has.

const runs = chaosRuns();
after(() => runs.dispose());

const APPROVAL = PAUSES[0];
assert.ok(APPROVAL !== undefined && APPROVAL.at === "served");
checkpointCases(() => runs.of("langgraph"), APPROVAL, test);

test("SR62 (AC-SR4.8): the plain loop, which keeps no checkpoint, ends a run from each pause with the same helper calls and rows as the LangGraph engine does", () => {
  for (const pause of PAUSES) {
    const expected = control(runs.of("langgraph"), pause.at);
    const plain = runs.of("plain");
    plain.restore(pause.at);
    assert.equal(fs.existsSync(plain.checkpointFolder), false);
    const told = toTheEnd(plain);
    assert.deepEqual(told.endings, expected.endings);
    assert.deepEqual(told.runner, expected.runner);
    assert.deepEqual(told.author, expected.author);
    assert.deepEqual(told.rows, expected.rows);
  }
});

// ---------------------------------------------------------------------------------------------------------------
// The events file unwritable for a whole run
// ---------------------------------------------------------------------------------------------------------------

/**
 * A whole run from a folder as the intake helper's preflight leaves it, begun by `run resume`: `run start` makes its
 * own folder and refuses one that is there, so a folder whose events file is unwritable from its first row can only
 * be one the test made. `unwritable`: a folder is where the events file should be, so every write of a row fails.
 */
function wholeRunFromPreflight(run: ChaosRun, unwritable: boolean): Told & { eventsIsFolder: boolean; listing: string[] } {
  run.restore("fresh");
  preflights(run.runDir);
  if (unwritable) fs.mkdirSync(path.join(run.runDir, EVENTS_FILE));
  const told = toTheEnd(run, !unwritable);
  const eventsIsFolder = fs.statSync(path.join(run.runDir, EVENTS_FILE)).isDirectory();
  return { ...told, eventsIsFolder, listing: fs.readdirSync(run.runDir).filter((name) => name !== EVENTS_FILE).sort() };
}

for (const engine of ["langgraph", "plain"] as const) {
  test(`SR62 (AC-SR9.1): a whole run whose events file can't be written ends as the writable one does, engine ${engine}`, () => {
    const run = runs.of(engine);
    const writable = wholeRunFromPreflight(run, false);
    assert.deepEqual(writable.endings, ["5 paused at glance", "5 paused at ask-0001", "0 done"]);
    assert.ok(writable.rows.length > 0);

    const broken = wholeRunFromPreflight(run, true);
    // No row was written, in any of the three processes: the folder is still where the file should be, and empty.
    assert.equal(broken.eventsIsFolder, true);
    assert.deepEqual(fs.readdirSync(path.join(run.runDir, EVENTS_FILE)), []);
    // The same endings and exit codes, the same helper calls on both sides, and the same files in the run folder.
    assert.deepEqual(broken.endings, writable.endings);
    assert.deepEqual(broken.runner, writable.runner);
    assert.deepEqual(broken.author, writable.author);
    assert.deepEqual(broken.listing, writable.listing);
    assert.deepEqual(run.effects(), { provision: 1, replay: 1 });
  });
}
