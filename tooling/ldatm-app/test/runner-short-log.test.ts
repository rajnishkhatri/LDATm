import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { RUNNER_LOCK_FILE } from "../src/wire/limits.js";
import { AdoptedRuns } from "./support/adopted.js";
import { runFixture } from "./support/run-fixtures.js";
import { replays } from "./support/stand-in-helpers.js";
import { approvedHash, type Ran } from "./support/whole-run.js";

// Task SR70 (spec ldatm-stage-runner, DR-SR3's seventh change; review finding SRR4): a replay log cut short is refused
// at the report's entry. The rule `report.entry.replay_ended` asks `replay_complete`: every row has a result, and the
// log holds as many rows as the intake's run profile names. It keeps its `any_of` group with
// `report.entry.or_author_failed`, so a run whose Author stage failed, and which has no log, still goes to the report.
//
// Phase 8's scratch run 3, as a test: a rehearsal log of 3 whole rows of 20 is resumed through the app's own
// `run resume`, the route and the helpers' real checker, in a process of its own, under the default engine. The folders
// are copies of the hand-written fixtures under a made-up subjects root, and every helper is a stand-in.

const ENTRY_GROUP = ["report.entry.replay_ended", "report.entry.or_author_failed"];

function ended(ran: Ran): Record<string, unknown> {
  assert.ok(ran.result !== null, `one JSON line on standard output; the error stream said: ${ran.stderr}`);
  const out: Record<string, unknown> = { code: ran.code, ending: ran.result.ending };
  for (const key of ["stage", "reason", "checks"] as const) if (key in ran.result) out[key] = ran.result[key];
  return out;
}

/** A copy of the replayed fixture whose intake names a profile, and whose log holds `rows` whole rows. */
function replayedWith(runs: AdoptedRuns, profile: "single" | "rehearsal", rows: number): string {
  const fixture = runFixture("ios-09-replayed");
  assert.deepEqual(fixture.route, { next: "report", mode: "start" });
  const dir = runs.adopt(fixture.name);
  const intakeFile = path.join(dir, "intake.json");
  const intake = JSON.parse(fs.readFileSync(intakeFile, "utf8")) as Record<string, unknown>;
  intake.run_profile = profile;
  fs.writeFileSync(intakeFile, `${JSON.stringify(intake, null, 2)}\n`);
  fs.writeFileSync(path.join(dir, "intake-approved.sha256"), `${approvedHash(intake)}\n`);
  fs.rmSync(path.join(dir, "replay-log.jsonl"));
  replays(dir, rows);
  return dir;
}

async function withRuns(use: (runs: AdoptedRuns) => void): Promise<void> {
  const runs = new AdoptedRuns();
  try {
    use(runs);
    assert.equal(fs.existsSync(path.join(runs.runsDir, RUNNER_LOCK_FILE)), false, "no runner lock is left");
  } finally {
    runs.dispose();
  }
}

test("SR70 (DR-SR3; review finding SRR4): a rehearsal log of 3 whole rows of 20 ends failed at the report's entry with entry_check_failed, naming report.entry.replay_ended, and no verdict is written", async () => {
  await withRuns((runs) => {
    const dir = replayedWith(runs, "rehearsal", 3);
    assert.deepEqual(ended(runs.resumeAt(dir)), { code: 2, ending: "failed", stage: "report", reason: "entry_check_failed", checks: ENTRY_GROUP });
    assert.deepEqual(runs.since(0, "runner"), [], "the report's helper was not run");
    assert.equal(fs.existsSync(path.join(dir, "verdict.json")), false, "no verdict.json");
    assert.equal(fs.existsSync(path.join(dir, "verdict.html")), false, "no verdict.html");
    assert.deepEqual(runs.rowsAt(dir).map((row) => `${String(row.type)} ${String(row.stage)} ${String(row.reason ?? "")}`.trim()), ["stage_started report", "stage_ended report entry_check_failed"]);
    // The README's way out: with the short log deleted, the route names the replay again.
    fs.rmSync(path.join(dir, "replay-log.jsonl"));
    const status = runs.statusAt(dir);
    assert.equal(status.result?.next, "replay", `run status after the log was deleted: ${status.lines.join("\n")}`);
  });
});

test("SR70 (DR-SR3): a whole rehearsal log of 20 and a single log of 1 still pass the report's entry, and the report is built", async () => {
  await withRuns((runs) => {
    for (const [profile, rows] of [["rehearsal", 20], ["single", 1]] as const) {
      const before = runs.calls().length;
      const dir = replayedWith(runs, profile, rows);
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 0, ending: "done" }, `${profile} with ${rows} rows`);
      assert.deepEqual(runs.since(before, "runner"), ["build", "schema_check"], `${profile}: the report was built once`);
      const verdict = JSON.parse(fs.readFileSync(path.join(dir, "verdict.json"), "utf8")) as { runs_executed: number };
      assert.equal(verdict.runs_executed, rows);
      fs.rmSync(dir, { recursive: true });
    }
  });
});

test("SR70 (DR-SR3, the any_of group): a run whose Author stage failed, with no replay log, still passes the report's entry", async () => {
  await withRuns((runs) => {
    const fixture = runFixture("ios-09-author-failed");
    assert.deepEqual(fixture.route, { next: "report", mode: "start" });
    const dir = runs.adopt(fixture.name);
    assert.equal(fs.existsSync(path.join(dir, "replay-log.jsonl")), false);
    assert.deepEqual(ended(runs.resumeAt(dir)), { code: 0, ending: "done" });
    assert.deepEqual(runs.since(0, "runner"), ["build", "schema_check"]);
  });
});
