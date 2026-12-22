import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { EVENTS_FILE } from "../src/wire/events.js";
import { CHECKPOINT_FOLDER, ENGINE_NAMES, RUNNER_LOCK_FILE } from "../src/wire/limits.js";
import { AdoptedRuns, newTopNames, tree } from "./support/adopted.js";
import { rowFindings } from "./support/chaos-cases.js";
import { example } from "./support/contract.js";
import { fixtureDir, runFixture } from "./support/run-fixtures.js";
import { PROCESS_TEST_MS } from "./support/stand-in-helpers.js";
import type { Ran } from "./support/whole-run.js";

// Spec ldatm-stage-runner, AC-SR1.9 and AC-SR6.1 to AC-SR6.5 (task SR63): adopted runs. A run folder the runner did
// not start is resumed by the app's own `run resume`, each command a process of its own, under both engines.
//
// - The three folders of task SR14 that have the shape the skill path leaves, each resumed to its end.
// - Folders that route to `blocked`: the resume ends blocked and writes nothing.
// - The folder that wants a walkthrough: blocked, then resumed once its trace file is there.
// - A run the runner started, taken on by the Author stage outside the runner, and resumed by the runner.
//
// The engine change at a pause (AC-SR12.6) is in `runner-engine-change.test.ts`.
//
// The folders are copies of the hand-written fixtures, under a made-up subjects root in a temporary folder
// (`test/support/adopted.ts` says the one thing a copy changes). No test here reads the subjects workspace, and no
// folder here came from a run. The Author stage is the scripted loop and every helper is a stand-in.

/** What the Author stage and its helpers leave in a run folder that it authors to the end, in these tests. */
const AUTHOR_LEAVES: readonly string[] = ["agent-session.json", "asks", "author-ir.json", "author-meta.json", "deferred-tool-use.json", "flow.py", "helper-calls.jsonl", "replay_runtime.py", "seal-manifest.json"];
/** What the replay script leaves, and what the report's helper leaves. */
const REPLAY_LEAVES: readonly string[] = ["replay-log.jsonl"];
const REPORT_LEAVES: readonly string[] = ["verdict.html", "verdict.json"];
/** The runner's own names in a run folder, by engine (AC-SR6.3, AC-SR6.5): its rows, and the default engine's checkpoint. */
const runnerOwn = (engine: string): string[] => (engine === "langgraph" ? [EVENTS_FILE, CHECKPOINT_FOLDER] : [EVENTS_FILE]);

const sorted = (...lists: ReadonlyArray<readonly string[]>): string[] => lists.flat().sort();

function ended(ran: Ran): { code: number | null; ending: unknown; stage?: unknown; reason?: unknown; why?: unknown; pause?: unknown; checks?: unknown } {
  assert.ok(ran.result !== null, `one JSON line on standard output; the error stream said: ${ran.stderr}`);
  const out: ReturnType<typeof ended> = { code: ran.code, ending: ran.result.ending };
  for (const key of ["stage", "reason", "why", "checks"] as const) if (key in ran.result) out[key] = ran.result[key];
  if ("pause" in ran.result) out.pause = (ran.result.pause as { id: string }).id;
  return out;
}

/** Every file the folder had before is still there (AC-SR6.5). Returns the names whose text changed. */
function keptAll(before: Map<string, string>, after: Map<string, string>): string[] {
  for (const name of before.keys()) assert.ok(after.has(name), `${name} is still in the run folder`);
  return [...before.keys()].filter((name) => after.get(name) !== before.get(name));
}

async function withRuns(engine: string, use: (runs: AdoptedRuns) => void): Promise<void> {
  const runs = new AdoptedRuns(engine);
  try {
    use(runs);
    assert.equal(fs.existsSync(path.join(runs.runsDir, RUNNER_LOCK_FILE)), false, "no runner lock is left");
  } finally {
    runs.dispose();
  }
}

for (const engine of ENGINE_NAMES) {
  // -------------------------------------------------------------------------------------------------------------
  // The three skill-path folders
  // -------------------------------------------------------------------------------------------------------------

  test(`SR63 (AC-SR6.2, AC-SR6.3): the skill path's intake-ready folder is resumed to its end, the Author's ask on the way, engine ${engine}`, async () => {
    await withRuns(engine, (runs) => {
      const fixture = runFixture("skill-ios-intake-ready");
      assert.deepEqual(fixture.route, { next: "author", mode: "start" });
      const dir = runs.adopt(fixture.name);
      const before = tree(dir);
      // The shape the skill path leaves: no events file, no checkpoint, no file of the app's.
      assert.deepEqual([...before.keys()], ["glance-csrf.token", "intake-approved.sha256", "intake.json", "preflight.json"]);

      // The Author stage starts, and asks.
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 5, ending: "paused", pause: "ask-0001" });
      assert.deepEqual(runs.since(0, "runner"), [], "no helper of the intake is run: the folder is provisioned already");
      assert.deepEqual(keptAll(before, tree(dir)), []);
      runs.answersAt(dir);
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 0, ending: "done" });

      // What ran, once each: the Author to its end, the replay, the report. No preflight, no form, no provisioning.
      assert.deepEqual(runs.since(0, "runner"), ["replay", "build", "schema_check"]);
      assert.deepEqual(runs.since(0, "author"), ["start-record", "observe", "ask-status", "ask-open", "ask-status", "resume", "start-record", "stamp", "finalize"]);
      const after = tree(dir);
      // New in the folder: what each stage's own helpers leave, and the runner's own. Nothing else.
      assert.deepEqual(newTopNames(before, after), sorted(AUTHOR_LEAVES, REPLAY_LEAVES, REPORT_LEAVES, runnerOwn(engine)));
      // The two files of the fixture whose text changed are the stand-in finalize's doing, not the runner's: it lays
      // down the checker's own authored example, whose intake and approval hash come with it.
      assert.deepEqual(keptAll(before, after), ["intake-approved.sha256", "intake.json"]);
      // AC-SR6.4: the rows start at 1 in a folder that had none, and every stage's rows are whole.
      assert.deepEqual(rowFindings(runs.rowsAt(dir), null), []);
      assert.deepEqual(runs.rowsAt(dir).filter((row) => row.type === "stage_started").map((row) => `${String(row.stage)} ${String(row.segment)} ${String(row.mode)}`), ["author 1 start", "author 2 resume", "replay 1 start", "report 1 start"]);
    });
  });

  test(`SR63 (AC-SR6.2): the skill path's authored folder, which is not sealed, ends failed at the replay's entry and nothing is replayed, engine ${engine}`, async () => {
    await withRuns(engine, (runs) => {
      const fixture = runFixture("skill-ios-authored");
      assert.deepEqual(fixture.route, { next: "replay", mode: "start" });
      const dir = runs.adopt(fixture.name);
      const before = tree(dir);
      // The route names the replay, and the replay's entry check asks for the seal. No fixture folder is sealed: a
      // seal binds files by absolute path, so it can't be a file of the repository (the fixtures' README).
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 2, ending: "failed", stage: "replay", reason: "entry_check_failed", checks: ["replay.entry.sealed"] });
      assert.deepEqual(runs.calls(), [], "no helper ran: nothing was replayed on a device");
      const after = tree(dir);
      assert.deepEqual(newTopNames(before, after), sorted(runnerOwn(engine)));
      assert.deepEqual(keptAll(before, after), []);
      assert.deepEqual(runs.rowsAt(dir).map((row) => `${String(row.seq)} ${String(row.type)} ${String(row.stage)}`), ["1 stage_started replay", "2 stage_ended replay"]);
    });
  });

  test(`SR63 (AC-SR6.2, AC-SR6.3): a sealed authored folder of the skill path's shape is replayed and reported, engine ${engine}`, async () => {
    await withRuns(engine, (runs) => {
      // Built at test time by the checker's own example, in the temporary subjects root, since a sealed folder can't
      // be a fixture. It has no events file, no checkpoint and no server state.
      const dir = path.join(runs.runsDir, "skill-ios-sealed");
      fs.mkdirSync(path.join(runs.subjects, "ledger"), { recursive: true });
      example("authored", dir, path.join(runs.subjects, "ledger", "authored.jsonl"));
      const before = tree(dir);
      assert.deepEqual([...before.keys()], ["author-ir.json", "author-meta.json", "flow.py", "intake-approved.sha256", "intake.json", "replay_runtime.py", "seal-manifest.json", "test.md"]);

      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 0, ending: "done" });
      assert.deepEqual(runs.since(0, "runner"), ["replay", "build", "schema_check"]);
      assert.deepEqual(runs.since(0, "author"), []);
      const after = tree(dir);
      assert.deepEqual(newTopNames(before, after), sorted(REPLAY_LEAVES, REPORT_LEAVES, runnerOwn(engine)));
      assert.deepEqual(keptAll(before, after), []);
      assert.deepEqual(rowFindings(runs.rowsAt(dir), null), []);
      // A second resume of a run that is done runs nothing and writes nothing.
      const done = tree(dir);
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 0, ending: "done" });
      assert.deepEqual(tree(dir), done);
      assert.deepEqual(runs.since(0, "runner"), ["replay", "build", "schema_check"]);
    });
  });

  test(`SR63 (AC-SR6.2, AC-SR6.3, AC-SR6.5): the skill path's replayed folder is reported, and no file but the report's, the events file and the checkpoint folder is new, engine ${engine}`, async () => {
    await withRuns(engine, (runs) => {
      const fixture = runFixture("skill-android-replayed");
      assert.deepEqual(fixture.route, { next: "report", mode: "start" });
      const dir = runs.adopt(fixture.name);
      const before = tree(dir);
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 0, ending: "done" });
      // Only the report ran. Nothing was done to a device, and the Author stage was not started.
      assert.deepEqual(runs.since(0, "runner"), ["build", "schema_check"]);
      assert.deepEqual(runs.since(0, "author"), []);
      const after = tree(dir);
      assert.deepEqual(newTopNames(before, after), sorted(REPORT_LEAVES, runnerOwn(engine)));
      assert.deepEqual(keptAll(before, after), []);
      assert.deepEqual(runs.rowsAt(dir).map((row) => `${String(row.seq)} ${String(row.type)} ${String(row.stage)} ${String(row.segment)}`), ["1 stage_started report 1", "2 stage_ended report 1"]);
    });
  });

  // -------------------------------------------------------------------------------------------------------------
  // Blocked
  // -------------------------------------------------------------------------------------------------------------

  for (const [name, why] of [
    // Row 3 of DR-SR1. An older run of the skill path, which has no approval hash, routes here.
    ["ios-03-not-approved", "intake_not_approved"],
    ["android-03-not-approved", "intake_not_approved"],
    ["ios-07-author-interrupted", "author_interrupted"],
  ] as const) {
    test(`SR63 (AC-SR6.1): the folder ${name} ends blocked with ${why}, and the resume writes nothing, engine ${engine}`, async () => {
      await withRuns(engine, (runs) => {
        assert.deepEqual(runFixture(name).route, { next: "blocked", why });
        const dir = runs.adopt(name);
        const before = tree(dir);
        const runsBefore = fs.readdirSync(runs.runsDir);
        assert.deepEqual(ended(runs.resumeAt(dir)), { code: 2, ending: "blocked", why });
        assert.deepEqual(tree(dir), before, "not a row, not a checkpoint, not a file");
        assert.deepEqual(fs.readdirSync(runs.runsDir), runsBefore, "and nothing beside the folder");
        assert.deepEqual(runs.calls(), []);
        const status = runs.statusAt(dir).result;
        assert.equal(status?.next, "blocked");
        assert.equal(status?.why, why);
        assert.deepEqual(tree(dir), before);
      });
    });
  }

  // -------------------------------------------------------------------------------------------------------------
  // The walkthrough-wanted folder
  // -------------------------------------------------------------------------------------------------------------

  test(`SR63 (AC-SR1.9, AC-SR6.1): the walkthrough-wanted folder is blocked and nothing is written; once its trace file is there, the resume starts the Author stage and the run goes to its end, engine ${engine}`, async () => {
    await withRuns(engine, (runs) => {
      const dir = runs.adopt("ios-04-walkthrough-wanted");
      const before = tree(dir);
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 2, ending: "blocked", why: "walkthrough_needed" });
      assert.deepEqual(tree(dir), before);
      assert.deepEqual(runs.calls(), []);

      // The skill path leaves the trace file: the runner never runs resolve (the owner's answer E3).
      fs.copyFileSync(path.join(fixtureDir("ios-04-walkthrough-done"), "navigation-trace.json"), path.join(dir, "navigation-trace.json"));
      const withTrace = tree(dir);
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 5, ending: "paused", pause: "ask-0001" });
      runs.answersAt(dir);
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 0, ending: "done" });
      assert.deepEqual(runs.since(0, "runner"), ["replay", "build", "schema_check"]);
      const after = tree(dir);
      assert.deepEqual(newTopNames(withTrace, after), sorted(AUTHOR_LEAVES, REPLAY_LEAVES, REPORT_LEAVES, runnerOwn(engine)));
      assert.equal(after.get("navigation-trace.json"), withTrace.get("navigation-trace.json"), "the trace file is as the skill path left it");
      assert.deepEqual(rowFindings(runs.rowsAt(dir), null), []);
      // No row and no stage names resolve.
      assert.equal(runs.rowsAt(dir).some((row) => row.stage === "resolve"), false);
    });
  });

  test(`SR63 (AC-SR1.9): the Android walkthrough-wanted folder is blocked; once its trace file is there, the route goes on to the Author stage, which does not start on a platform with no device adapter, engine ${engine}`, async () => {
    await withRuns(engine, (runs) => {
      const dir = runs.adopt("android-04-walkthrough-wanted");
      const before = tree(dir);
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 2, ending: "blocked", why: "walkthrough_needed" });
      assert.deepEqual(tree(dir), before);

      fs.copyFileSync(path.join(fixtureDir("android-04-walkthrough-done"), "navigation-trace.json"), path.join(dir, "navigation-trace.json"));
      const withTrace = tree(dir);
      assert.equal(runs.statusAt(dir).result?.next, "author", "with the trace file there, the route goes on to the Author stage");
      const now = ended(runs.resumeAt(dir));
      // What holds whichever of the Author's two refusals answers first: the run ends failed at the Author stage with
      // exit 2, nothing was done to a device, and no helper of the Author's ran but its gate's read of the intake.
      assert.deepEqual({ code: now.code, ending: now.ending, stage: now.stage }, { code: 2, ending: "failed", stage: "author" });
      assert.deepEqual(runs.since(0, "runner"), []);
      assert.deepEqual(runs.since(0, "author"), []);
      assert.deepEqual(keptAll(withTrace, tree(dir)), []);
    });
  });

  // -------------------------------------------------------------------------------------------------------------
  // Started by the runner, taken on by the Author stage, resumed by the runner
  // -------------------------------------------------------------------------------------------------------------

  test(`SR63 (AC-SR6.2, AC-SR6.4, AC-SR4.3): a run the runner started and paused at the Author's ask is taken on by the Author stage outside the runner, and the runner's resume replays and reports, each effect once, engine ${engine}`, async () => {
    await withRuns(engine, (runs) => {
      assert.deepEqual(ended(runs.startUnder(engine)), { code: 5, ending: "paused", pause: "glance" });
      runs.personApproves();
      assert.deepEqual(ended(runs.resumeAt(runs.runDir)), { code: 5, ending: "paused", pause: "ask-0001" });
      const atTheAsk = runs.rows().length;
      const checkpoint = fs.existsSync(runs.checkpointFolder) ? tree(runs.checkpointFolder) : null;
      assert.equal(checkpoint !== null, engine === "langgraph");

      // The person answers, and resumes the Author stage with no runner around it: no lock, no engine, no checkpoint.
      runs.personAnswers();
      const child = path.join(path.dirname(fileURLToPath(import.meta.url)), "support", "author-child.js");
      const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => ["PATH", "HOME", "TMPDIR", "LANG", "LC_ALL"].includes(name)));
      const author = spawnSync(process.execPath, [child, runs.bench, runs.subjects, runs.runDir, "resume"], { env, encoding: "utf8", timeout: PROCESS_TEST_MS });
      assert.equal(author.status, 0, author.stderr);
      assert.deepEqual(JSON.parse(author.stdout), { exit: 0, outcome: { stage: "author", outcome: "done" } });
      // The Author stage wrote its own rows, on from the runner's, and touched nothing of the runner's.
      const authored = runs.rows();
      assert.deepEqual(authored.slice(atTheAsk).filter((row) => ["stage_started", "resumed", "stage_ended"].includes(String(row.type))).map((row) => `${String(row.type)} ${String(row.stage)} ${String(row.segment)}`), ["stage_started author 2", "resumed author 2", "stage_ended author 2"]);
      if (checkpoint !== null) assert.deepEqual(tree(runs.checkpointFolder), checkpoint, "the checkpoint still waits on the ask, which the files no longer show");
      const status = runs.status().result;
      assert.equal(status?.next, "replay");
      assert.equal(status?.pause, null);

      // The runner's resume: the stale checkpoint is thrown away (AC-SR4.3), and the replay and the report run.
      assert.deepEqual(ended(runs.resumeAt(runs.runDir)), { code: 0, ending: "done" });
      assert.deepEqual(runs.names("runner"), ["preflight", "start", "provision", "replay", "build", "schema_check"]);
      assert.deepEqual(runs.names("author"), ["start-record", "observe", "ask-status", "ask-open", "ask-status", "resume", "start-record", "stamp", "finalize"]);
      // AC-SR6.4: the runner's rows carry the order number on from the Author's, and the Author's segments are
      // counted from its own start rows, whoever wrote them.
      const rows = runs.rows();
      assert.deepEqual(rowFindings(rows, null), []);
      assert.deepEqual(rows.slice(authored.length).map((row) => `${String(row.seq)} ${String(row.type)} ${String(row.stage)} ${String(row.segment)}`), [
        `${authored.length + 1} stage_started replay 1`, `${authored.length + 2} stage_ended replay 1`, `${authored.length + 3} stage_started report 1`, `${authored.length + 4} stage_ended report 1`,
      ]);
    });
  });
}

// AC-SR11.3 (task SR75, review finding SRR8): an Android run whose next stage is the Author ends `failed` at the
// Author stage with the reason `gate_refused`. The Author's gate (`src/gate.ts`, called from `src/stages/drive.ts`
// before the stage's entry check) refuses an intake whose platform the table's `device_adapters` lacks, so the entry
// check is never asked and no row is written. Nothing is done to a device, and no helper is run.
test("SR63 (AC-SR11.3): an Android run whose next stage is the Author ends failed at the Author stage with gate_refused, and no helper runs", { timeout: PROCESS_TEST_MS }, async () => {
  for (const engine of ENGINE_NAMES) {
    await withRuns(engine, (runs) => {
      const fixture = runFixture("android-05-intake-ready");
      assert.equal(fixture.route.next, "author");
      const dir = runs.adopt(fixture.name);
      const before = tree(dir);
      assert.deepEqual(ended(runs.resumeAt(dir)), { code: 2, ending: "failed", stage: "author", reason: "gate_refused", checks: [] }, engine);
      assert.deepEqual(runs.since(0, "runner"), [], `${engine}: no helper of the runner's`);
      assert.deepEqual(runs.since(0, "author"), [], `${engine}: no helper of the Author's`);
      assert.deepEqual(keptAll(before, tree(dir)), [], `${engine}: no file the folder had is changed`);
      // No row is written; the default engine's checkpoint folder is the only name added.
      assert.deepEqual(newTopNames(before, tree(dir)), runnerOwn(engine).filter((name) => name !== EVENTS_FILE), `${engine}: no row, and nothing else added`);
    });
  }
});
