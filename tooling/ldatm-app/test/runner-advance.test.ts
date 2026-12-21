import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { langGraphEngine } from "../src/adapters/langgraph/engine.js";
import { plainLoop } from "../src/adapters/plain-loop/engine.js";
import type { EngineEnding, EngineInput, StageEngine } from "../src/ports/engine.js";
import type { EngineName } from "../src/ports/run-commands.js";
import type { StageFn } from "../src/ports/stage.js";
import { isContracted } from "../src/runner/with-contract.js";
import { CHECKPOINT_FOLDER, ENGINE_MAX_STEPS, ENGINE_NAMES } from "../src/wire/limits.js";
import { listing, STAGES, withBench } from "./support/advance-bench.js";

// Spec ldatm-stage-runner, AC-SR2.8, AC-SR6.1, AC-SR6.3 and AC-SR12.8 (task SR50): one advance of one run. It takes
// the lock, hands the engine the route and the wrapped stages, and turns the engine's ending into the seam's result.
// The stages are the bench's stand-ins behind the real wrapper; no helper, no device and no model is started.

const ENGINES: ReadonlyArray<{ name: EngineName; engine: StageEngine }> = [
  { name: "langgraph", engine: langGraphEngine() },
  { name: "plain", engine: plainLoop() },
];

/** An engine that keeps what it was handed and ends as told. */
function recording(ending: EngineEnding = { kind: "done" }): { engine: StageEngine; got: EngineInput[] } {
  const got: EngineInput[] = [];
  return { got, engine: { advance: async (input) => (got.push(input), ending) } };
}

test("SR50 (plan §3): ENGINE_NAMES is the closed list of two, the default first", () => {
  assert.deepEqual([...ENGINE_NAMES], ["langgraph", "plain"]);
  assert.deepEqual(ENGINES.map((one) => one.name), [...ENGINE_NAMES]);
});

test("SR50 (AC-SR2.8): a stage function that did not come through withContract is refused, before the lock, the engine and any row", async () => {
  await withBench(["intake"], async (bench) => {
    for (const stage of STAGES) {
      const raw: StageFn = async () => ({ stage, outcome: "done" });
      const rec = recording();
      await assert.rejects(bench.advance({ stages: { ...bench.wrapped(), [stage]: raw } }, { name: "plain", engine: rec.engine }), new RegExp(`withContract.*${stage}|${stage}.*withContract`));
      assert.equal(rec.got.length, 0, stage);
    }
    assert.deepEqual(bench.calls, []);
    assert.deepEqual(bench.rows(), []);
    assert.deepEqual(fs.readdirSync(bench.runsDir), ["run-1"], "no lock was made");
  });
});

test("SR50 (AC-SR2.8, FF-31.2): every stage function the engine is handed is a wrapped one, and it gets the step bound of AC-SR7.8", async () => {
  await withBench(["intake"], async (bench) => {
    const rec = recording();
    assert.equal((await bench.advance({}, { name: "plain", engine: rec.engine })).ending, "done");
    const [got] = rec.got;
    assert.ok(got !== undefined);
    assert.deepEqual(Object.keys(got.stages).sort(), [...STAGES].sort());
    for (const stage of STAGES) assert.equal(isContracted(got.stages[stage]), true, stage);
    assert.equal(got.maxSteps, ENGINE_MAX_STEPS);
    assert.equal(got.maxSteps, 12);
    assert.deepEqual(got.run, bench.run);
    assert.equal(got.signal.aborted, false);
  });
});

test("SR50 (AC-SR6.1): a folder that routes to blocked ends blocked with the reason, and the folder's listing is unchanged, with either engine", async () => {
  for (const engine of ENGINES) {
    await withBench(["author"], async (bench) => {
      fs.writeFileSync(path.join(bench.run.runDir, "intake.json"), "{}\n");
      fs.mkdirSync(path.join(bench.run.runDir, "sources"));
      fs.writeFileSync(path.join(bench.run.runDir, "sources", "observe-0001.xml"), "<x/>\n");
      bench.blocked = "author_interrupted";
      const before = listing(bench.run.runDir);
      const result = await bench.advance({}, engine);
      assert.deepEqual(result, { ending: "blocked", run_id: "run-1", run_dir: bench.run.runDir, engine: engine.name, why: "author_interrupted" });
      assert.deepEqual(listing(bench.run.runDir), before, engine.name);
      assert.deepEqual(bench.calls, [], engine.name);
      assert.deepEqual(fs.readdirSync(bench.runsDir), ["run-1"], "the lock is gone again");
    });
  }
});

test("SR50 (AC-SR6.3, AC-SR12.8): a folder the runner never saw is served with no checkpoint and no file of the runner's, and the result names the engine that ran", async () => {
  for (const engine of ENGINES) {
    await withBench(["replay", "report"], async (bench) => {
      assert.equal(fs.existsSync(path.join(bench.run.runDir, CHECKPOINT_FOLDER)), false);
      const result = await bench.advance({}, engine);
      assert.deepEqual(result, { ending: "done", run_id: "run-1", run_dir: bench.run.runDir, engine: engine.name });
      assert.deepEqual(bench.calls, ["replay", "report"], engine.name);
      assert.deepEqual(bench.rows(), ["replay stage_started start", "replay stage_ended done stage_done", "report stage_started start", "report stage_ended done stage_done"], engine.name);
    });
  }
});

test("SR50: a pause ends the advance paused with the stage, the kind and the id, and a failed stage that the route names again ends it failed with the stage's own reason, class and checks", async () => {
  for (const engine of ENGINES) {
    await withBench(["intake", "author"], async (bench) => {
      bench.bodies.intake = async () => {
        bench.open = { stage: "intake", kind: "approval", id: "glance" };
        return { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
      };
      assert.deepEqual(await bench.advance({}, engine), { ending: "paused", run_id: "run-1", run_dir: bench.run.runDir, engine: engine.name, pause: { stage: "intake", kind: "approval", id: "glance", url: null } });

      bench.open = null;
      bench.bodies.intake = async () => ({ stage: "intake", outcome: "failed", reason: "provision_failed", class: "infra", checks: [] });
      assert.deepEqual(await bench.advance({}, engine), { ending: "failed", run_id: "run-1", run_dir: bench.run.runDir, engine: engine.name, stage: "intake", reason: "provision_failed", class: "infra", checks: [], stopped: false });
      assert.deepEqual(bench.calls, ["intake", "intake"], engine.name);
    });
  }
});

test("SR50 (AC-SR8.1): a run id the checkpoint's rule does not allow, or a run folder that is not a folder, is refused as bad_input and nothing is written", async () => {
  await withBench(["intake"], async (bench) => {
    const rec = recording();
    for (const runId of ["", "run 1", "run/1", "a".repeat(201)]) {
      const result = await bench.advance({ run: { runId, runDir: bench.run.runDir } }, { name: "plain", engine: rec.engine });
      assert.equal(result.ending === "refused" && result.why, "bad_input", runId);
    }
    const missing = await bench.advance({ run: { runId: "run-7", runDir: path.join(bench.runsDir, "run-7") } }, { name: "plain", engine: rec.engine });
    assert.equal(missing.ending === "refused" && missing.why, "bad_input");
    assert.equal(rec.got.length, 0);
    assert.deepEqual(fs.readdirSync(bench.runsDir), ["run-1"]);
    assert.deepEqual(fs.readdirSync(bench.run.runDir), []);
  });
});

test("SR50 (AC-SR3.1): an engine that refuses a resume for another pause ends the advance refused with pause_mismatch", async () => {
  await withBench(["intake"], async (bench) => {
    const result = await bench.advance({}, { name: "langgraph", engine: recording({ kind: "refused", why: "pause_mismatch" }).engine });
    assert.equal(result.ending === "refused" && result.why, "pause_mismatch");
    assert.notEqual(result.ending === "refused" && result.detail, "");
    assert.equal(bench.lock(), null);
  });
});

test("SR50: a throw that leaves the engine ends the advance failed with runner_error for the stage at hand, says what was thrown on the error stream, and keeps it out of the result", async () => {
  for (const engine of ENGINES) {
    await withBench(["intake", "author"], async (bench) => {
      let asked = 0;
      bench.route = () => {
        asked += 1;
        if (bench.calls.length > 0) throw new Error("the route broke: /subjects/secret-path");
        return { next: "intake", mode: "start" };
      };
      const result = await bench.advance({}, engine);
      assert.deepEqual(result, { ending: "failed", run_id: "run-1", run_dir: bench.run.runDir, engine: engine.name, stage: "intake", reason: "runner_error", class: "runner", checks: [], stopped: false });
      assert.ok(asked > 0);
      assert.equal(bench.said.some((line) => line.includes("the route broke")), true, engine.name);
      assert.equal(JSON.stringify(result).includes("secret-path"), false);
      assert.equal(bench.lock(), null);
    });
  }
});

test("SR50: a throw before the route has named a stage leaves the advance as a throw, with the lock released", async () => {
  await withBench(["intake"], async (bench) => {
    bench.route = () => {
      throw new Error("no route at all");
    };
    await assert.rejects(bench.advance(), /no route at all/);
    assert.equal(bench.lock(), null);
    assert.equal(bench.polling(), 0);
    assert.equal(bench.listening(), 0);
  });
});
