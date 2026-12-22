import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { realCheck } from "./support/contract.js";
import { ROUTING_ROWS, RUN_FIXTURES, RUN_FIXTURES_DIR, fixtureDir } from "./support/run-fixtures.js";

// Task SR14 (spec ldatm-stage-runner, AC-SR1.4, AC-SR1.9, AC-SR6.2): the hand-written run folders. This file checks
// the set and what the real contract checker says of each folder's intake. `schema_check.py` accepted each intake,
// meta, verdict and trace file when the folders were written; no test here runs it, since the only helpers a test of
// this unit runs are `stage_contract.py` and `stage_tally.py`, which read files only.

/** The states a platform must have a folder for, beyond one for each row: both sides of AC-SR1.9. */
const WALKTHROUGH = ["04-walkthrough-wanted", "04-walkthrough-done"];

/** What is missing from a list of fixtures, by DR-SR1's rows and the two walkthrough folders, for each platform. Pure. */
export function missingFolders(fixtures: ReadonlyArray<{ name: string; platform: string; row: string; skillPath: boolean }>): string[] {
  const out: string[] = [];
  for (const platform of ["ios", "android"]) {
    const own = fixtures.filter((item) => item.platform === platform && !item.skillPath);
    for (const row of ROUTING_ROWS) if (!own.some((item) => item.row === row)) out.push(`${platform} has no folder for row ${row}`);
    for (const state of WALKTHROUGH) if (!own.some((item) => item.name === `${platform}-${state}`)) out.push(`${platform} has no ${state}`);
  }
  const skill = fixtures.filter((item) => item.skillPath).length;
  if (skill !== 3) out.push(`${skill} skill-path folders, not 3`);
  return out;
}

test("SR14 (AC-SR1.4, AC-SR1.9, AC-SR6.2): a folder for each row of DR-SR1 for iOS and for Android, the walkthrough-wanted folder with and without its trace file, and three in the skill path's shape", () => {
  assert.deepEqual(missingFolders(RUN_FIXTURES), []);
  // The folders on disk are the folders listed: none is unlisted, and none listed is missing.
  const onDisk = fs.readdirSync(RUN_FIXTURES_DIR, { withFileTypes: true }).filter((entry) => entry.isDirectory()).map((entry) => entry.name).sort();
  assert.deepEqual(onDisk, RUN_FIXTURES.map((item) => item.name).sort());
  assert.equal(new Set(onDisk).size, 35);
  for (const item of RUN_FIXTURES) {
    const names = fs.readdirSync(fixtureDir(item.name));
    assert.equal(names.includes("navigation-trace.json"), item.name.endsWith("04-walkthrough-done"), `${item.name}: the trace file`);
    // AC-SR6.2: the skill path leaves no file of the runner's or the app's.
    if (item.skillPath) assert.deepEqual(names.filter((name) => ["server-state.json", "run-events.jsonl", "helper-calls.jsonl", "agent-session.json", "runner-checkpoint"].includes(name)), [], item.name);
    // A folder's name is its run id, in every file that names one.
    for (const file of ["preflight.json", "intake.json", "author-meta.json", "verdict.json", "navigation-trace.json"]) {
      if (!names.includes(file)) continue;
      const held = JSON.parse(fs.readFileSync(path.join(fixtureDir(item.name), file), "utf8")) as { run_id?: unknown; target?: { platform?: unknown } };
      assert.equal(held.run_id, item.name, `${item.name}/${file}`);
      if (file === "intake.json") assert.equal(held.target?.platform, item.platform, item.name);
    }
  }
  // Bad examples: a set with one platform's row gone, and one with a skill-path folder gone.
  assert.deepEqual(missingFolders(RUN_FIXTURES.filter((item) => item.name !== "android-07-author-interrupted")), ["android has no folder for row 7"]);
  assert.deepEqual(missingFolders(RUN_FIXTURES.filter((item) => item.name !== "ios-04-walkthrough-done" && item.name !== "skill-ios-authored")), ["ios has no 04-walkthrough-done", "2 skill-path folders, not 3"]);
});

test("SR14 (ADR 0029): the real checker finds each fixture's intake valid, its approval hash right wherever a person approved it, and the Android target without a device adapter", async () => {
  const check = realCheck();
  const withIntake = RUN_FIXTURES.filter((item) => fs.existsSync(path.join(fixtureDir(item.name), "intake.json")));
  assert.equal(withIntake.length, 31);
  const answers = await Promise.all(withIntake.map((item) => check({ side: "entry", runDir: fixtureDir(item.name), mode: "start" })));
  for (const [at, item] of withIntake.entries()) {
    const got = answers[at];
    assert.equal(got?.kind, "answer", item.name);
    if (got?.kind !== "answer") continue;
    assert.equal(got.answer.blocked.includes("author.entry.intake_valid"), false, `${item.name}: the intake's schema`);
    // The hash beside an approved intake is the helper's own; only row 3's folder has none.
    assert.equal(got.answer.warned.includes("author.entry.intake_approved"), item.row === "3", `${item.name}: the approval hash`);
    // The table's device_adapters lacks Android today, so the Author's entry rule still blocks it.
    // AC-SR11.3 now names the gate's refusal (gate_refused): see "SR63 (AC-SR11.3)" in runner-adopted.test.ts.
    assert.equal(got.answer.blocked.includes("author.entry.platform_supported"), item.platform === "android", `${item.name}: the platform`);
  }
});
