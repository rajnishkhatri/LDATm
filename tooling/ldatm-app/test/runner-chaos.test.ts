import assert from "node:assert/strict";
import test, { after } from "node:test";

import { ENGINE_NAMES } from "../src/wire/limits.js";
import { chaosRuns } from "./support/chaos.js";
import { STAGE_ENDINGS, chaosCase, endingName, rowFindings } from "./support/chaos-cases.js";

// Spec ldatm-stage-runner, AC-SR7.7 and DR-SR7; ADR 0031 FF-31.6 and FF-31.11 (task SR61). The chaos fixtures: a
// process of the runner is killed at each of DR-SR7's five points, after each stage where the point applies, and the
// run is resumed by the app's own command until it is done. Every device effect is counted once.
//
// The five points, and where their cases are:
//   1. after a stage function returned, before `stage_ended`              both engines   this file
//   2. after `stage_ended`, before the engine's checkpoint write          both engines   runner-chaos-ended.test.ts
//   3. after the checkpoint write, before the next stage's entry check    both engines   runner-chaos-ended.test.ts
//   4. after a `paused` row, before the interrupt's checkpoint write      LangGraph      runner-chaos-writes.test.ts
//   5. mid checkpoint write: a temporary file left, a target cut short    LangGraph      runner-chaos-writes.test.ts
// For the plain loop, which keeps no checkpoint, points 2 and 3 are one point (the spec's wording).
//
// The cases are in three files so they run side by side. What dies is `test/support/runner-child.js`, the test's own
// composition of the runner with the point in it (task SR60); what resumes is the app's command.
//
// First, the red case the task asks for: an engine that trusts its checkpoint and whose node does not ask the run
// folder what is next runs the replay a second time. It is a test double (`test/support/trusting-engine.ts`), and it
// is the engine the probe's S4 found (spec §3.3).

const runs = chaosRuns();
after(() => runs.dispose());

/** A process killed at point 2 after the replay: its log is in the run folder, and the checkpoint is from before the replay. */
function killedAfterTheReplay(): ReturnType<typeof runs.of> {
  const run = runs.of("langgraph");
  run.restore("answered");
  const died = run.child("resume", { chaos: { at: "before-write", after: "replay", outcome: "done" } });
  assert.equal(died.signal, "SIGKILL", died.stderr);
  assert.deepEqual(run.effects(), { provision: 1, replay: 1 });
  return run;
}

test("SR61 red (AC-SR7.7, spec §3.3 S4): an engine that trusts its checkpoint, with the node's route check removed, runs the replay on the device twice", () => {
  const run = killedAfterTheReplay();
  const resumed = run.child("resume", { engine: "trusting" });
  assert.equal(resumed.signal, null, resumed.stderr);
  // Until task SR70 this was a fault a person would not see: the run ended done, with exit 0. Since SR70 the report's
  // entry rule asks `replay_complete`, so the log of two rows a `single` run left is refused there: the run ends
  // failed at the report and no verdict is built. The device was driven twice all the same.
  assert.equal(resumed.code, 2, resumed.stderr);
  const result = JSON.parse(resumed.stdout) as Record<string, unknown>;
  assert.deepEqual({ ending: result.ending, stage: result.stage, reason: result.reason }, { ending: "failed", stage: "report", reason: "entry_check_failed" });
  // The device effect, counted over both processes: twice.
  assert.deepEqual(run.effects(), { provision: 1, replay: 2 });
  assert.deepEqual(run.names("runner"), ["preflight", "start", "provision", "replay", "replay"]);
  // The rows show a second replay segment, started after the first had ended done. What the second run left in the
  // run folder is for the contract checker to judge, and is not this test's subject: the device was driven twice.
  const replays = run.rows().filter((row) => row.stage === "replay");
  assert.deepEqual(replays.map((row) => `${String(row.type)} ${String(row.segment)}`).slice(0, 3), ["stage_started 1", "stage_ended 1", "stage_started 2"]);
  assert.equal(replays[1]?.outcome, "done");
});

test("SR61 (AC-SR4.3, §3.5 rule 2): the same engine with the node's route check runs the replay once", () => {
  const run = killedAfterTheReplay();
  const resumed = run.child("resume", { engine: "trusting-asking" });
  assert.equal(resumed.code, 0, resumed.stderr);
  assert.deepEqual(run.effects(), { provision: 1, replay: 1 });
  assert.deepEqual(run.names("runner"), ["preflight", "start", "provision", "replay", "build", "schema_check"]);
  assert.deepEqual(rowFindings(run.rows(), null), []);
});

test("SR61 (AC-SR7.7): the app's own engine, resumed in the test's composition from the same death, runs the replay once", () => {
  const run = killedAfterTheReplay();
  const resumed = run.child("resume", {});
  assert.equal(resumed.code, 0, resumed.stderr);
  assert.deepEqual(run.effects(), { provision: 1, replay: 1 });
  assert.deepEqual(rowFindings(run.rows(), null), []);
});

// Point 1, after each stage's every ending, for both engines.
for (const engine of ENGINE_NAMES) {
  for (const ending of STAGE_ENDINGS) {
    test(`SR61 (AC-SR7.7, DR-SR7 point 1): engine ${engine}, killed after the stage function returned and before stage_ended, ${endingName(ending)}: each device effect once`, () => {
      chaosCase(runs.of(engine), ending, { at: "returned" });
    });
  }
}
