import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { ENGINE_NAMES, RUNNER_LOCK_FILE } from "../src/wire/limits.js";
import { AdoptedRuns } from "./support/adopted.js";
import { OPTIONS, withCommands } from "./support/commands-bench.js";
import { runFixture } from "./support/run-fixtures.js";
import { REVIEW_DECISION_FILE } from "./support/stand-in-helpers.js";
import type { Ran } from "./support/whole-run.js";

// Task SR71 (spec ldatm-stage-runner, AC-SR5.13; permission policy, row 6; review finding SRR5): when the route names
// the Author stage in mode `resume` and the Author's status is `awaiting_review`, the runner runs the Author helper's
// `review-status` with the binding's ledger, and routes the folder again by what it left, before it calls the Author
// stage. Before this task a person's review decision was never applied by the runner, and every resume ended paused.
//
// Phase 8's scratch run 4, as a test: the fixture folder `ios-06-review-open`, adopted under a made-up subjects root
// and resumed by the app's own `run resume` in a process of its own, for each engine. The runner's helpers are
// stand-ins: `review-status` reads the decision file the review form leaves, seals the folder for an approval as the
// checker's own `authored` example, and ends the Author's state failed for a rejection. The Author stage is the
// scripted loop. Nothing here reads the subjects workspace or a real run folder.

function ended(ran: Ran): Record<string, unknown> {
  assert.ok(ran.result !== null, `one JSON line on standard output; the error stream said: ${ran.stderr}`);
  const out: Record<string, unknown> = { code: ran.code, ending: ran.result.ending };
  for (const key of ["stage", "reason"] as const) if (key in ran.result) out[key] = ran.result[key];
  if ("pause" in ran.result) out.pause = (ran.result.pause as { kind: string }).kind;
  return out;
}

function decides(dir: string, decision: "approve" | "reject"): void {
  fs.writeFileSync(path.join(dir, REVIEW_DECISION_FILE), `${JSON.stringify({ decision, reason: "made-up" })}\n`);
}

async function withRuns(engine: string, use: (runs: AdoptedRuns, dir: string) => void): Promise<void> {
  const runs = new AdoptedRuns(engine);
  try {
    const fixture = runFixture("ios-06-review-open");
    assert.deepEqual(fixture.route, { next: "author", mode: "resume" });
    use(runs, runs.adopt(fixture.name));
    assert.equal(fs.existsSync(path.join(runs.runsDir, RUNNER_LOCK_FILE)), false, "no runner lock is left");
  } finally {
    runs.dispose();
  }
}

/** The runner's calls of `review-status` since a count, with their whole argument lists. */
function reviewCalls(runs: AdoptedRuns, since: number): Array<{ helper: string | undefined; args: string[] | undefined }> {
  return runs.calls().slice(since).filter((call) => call.side === "runner" && call.name === "review-status").map((call) => ({ helper: call.helper, args: call.args }));
}

for (const engine of ENGINE_NAMES) {
  test(`SR71 (AC-SR5.13; review finding SRR5): with no decision a resume asks review-status once and ends paused at the review; once the person approves, one resume applies it and goes on to replay and report, engine ${engine}`, async () => {
    await withRuns(engine, (runs, dir) => {
      const ledger = path.join(runs.subjects, "ledger", "authored.jsonl");
      const asked = [{ helper: "author_observe_act.py", args: ["review-status", "--run-dir", dir, "--ledger", ledger] }];

      // No decision yet: the helper is asked once, says pending, and the Author stage ends at the review as it did.
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 5, ending: "paused", pause: "review" });
      assert.deepEqual(reviewCalls(runs, 0), asked, "review-status was asked once, as an argument list, with the binding's ledger");
      assert.deepEqual(runs.since(0, "runner"), ["review-status"], "nothing else of the runner's ran");
      assert.equal(JSON.parse(fs.readFileSync(path.join(dir, "author-meta.json"), "utf8")).status, "awaiting_review");

      // The person approves in the review form. One resume applies the decision and goes on to the end.
      decides(dir, "approve");
      assert.equal((runs.statusAt(dir).result?.pause as { answered?: unknown } | null)?.answered, true);
      const before = runs.calls().length;
      const rowsBefore = runs.rowsAt(dir).length;
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 0, ending: "done" });
      assert.deepEqual(runs.since(before, "runner"), ["review-status", "replay", "build", "schema_check"]);
      assert.deepEqual(reviewCalls(runs, before), asked);
      assert.deepEqual(runs.since(before, "author"), [], "the Author stage was not called: the route went on to replay");
      assert.equal(JSON.parse(fs.readFileSync(path.join(dir, "author-meta.json"), "utf8")).status, "authored");
      // The second resume's rows: the replay's and the report's, and no Author row. The runner writes no row of its own
      // for the helper.
      assert.deepEqual(runs.rowsAt(dir).slice(rowsBefore).filter((row) => row.type === "stage_started").map((row) => row.stage), ["replay", "report"]);
    });
  });

  test(`SR71 (AC-SR5.13): a rejecting decision is applied by one resume, which goes on to the report, engine ${engine}`, async () => {
    await withRuns(engine, (runs, dir) => {
      decides(dir, "reject");
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 0, ending: "done" });
      assert.deepEqual(runs.since(0, "runner"), ["review-status", "build", "schema_check"]);
      assert.deepEqual(runs.since(0, "author"), []);
      assert.equal(JSON.parse(fs.readFileSync(path.join(dir, "author-meta.json"), "utf8")).status, "attempted_and_failed");
      assert.equal(fs.existsSync(path.join(dir, "replay-log.jsonl")), false, "nothing was replayed");
      assert.equal(JSON.parse(fs.readFileSync(path.join(dir, "verdict.json"), "utf8")).runs_executed, 0);
    });
  });
}

test("SR71 (AC-SR5.13): review-status is asked only for a run awaiting review: a run whose Author stage is next for an ask, or not yet started, is not asked", async () => {
  for (const fixture of ["ios-06-ask-open", "ios-05-intake-ready"]) {
    const runs = new AdoptedRuns();
    try {
      runs.resumeAt(runs.adopt(fixture));
      assert.equal(runs.since(0, "runner").includes("review-status"), false, fixture);
    } finally {
      runs.dispose();
    }
  }
});

test("SR71 (AC-SR5.13, AC-SR5.1): a review-status that can't be started or passes its cap ends the run failed at the Author stage with helper_unavailable; one the stop ends is run_stopped; a refusal is said on the error stream and the Author stage ends at the review as before", async () => {
  for (const [fault, reason] of [["spawn", "helper_unavailable"], ["timeout", "helper_unavailable"], ["aborted", "run_stopped"]] as const) {
    await withCommands(async (bench) => {
      const dir = bench.copy("ios-06-review-open");
      decides(dir, "approve");
      bench.standIns["review-status"] = () => ({ fault });
      bench.author = async () => {
        throw new Error("the Author stage was not expected to run");
      };
      const result = await bench.commands().resume({ runDir: dir }, OPTIONS(bench.subjects));
      assert.deepEqual(result.ending === "failed" ? { stage: result.stage, reason: result.reason, stopped: result.stopped } : result, { stage: "author", reason, stopped: fault === "aborted" }, fault);
      assert.deepEqual(bench.names(), ["review-status"], fault);
      assert.equal(fs.existsSync(bench.lockFile), false);
    });
  }
  await withCommands(async (bench) => {
    const dir = bench.copy("ios-06-review-open");
    decides(dir, "approve");
    bench.standIns["review-status"] = () => ({ exit: 2, stdout: JSON.stringify({ result: "refused", reason: "ledger_missing", status: "awaiting_review" }) });
    let calledAuthor = 0;
    bench.author = async () => {
      calledAuthor += 1;
      return { stage: "author", outcome: "paused", pause: { kind: "review", id: "review" } };
    };
    const result = await bench.commands().resume({ runDir: dir }, OPTIONS(bench.subjects));
    assert.equal(result.ending, "paused");
    assert.equal(calledAuthor, 1, "the review stays open, and the Author stage is called as before");
    assert.ok(bench.said.some((line) => line.includes("review-status ended 2") && line.includes("ledger_missing")), bench.said.join("\n"));
  });
});
