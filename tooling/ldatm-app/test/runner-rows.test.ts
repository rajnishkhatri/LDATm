import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { EventsWriter } from "../src/adapters/events-file/writer.js";
import type { StageFn, StageOutcome } from "../src/ports/stage.js";
import { openPause } from "../src/runner/route.js";
import { contracting, type ContractInput } from "../src/runner/with-contract.js";
import type { ContractCheck } from "../src/stages/contract.js";
import { EVENTS_FILE, validateRow, type RowBody, type StageName } from "../src/wire/events.js";
import { realCheck } from "./support/contract.js";
import { copyFixture } from "./support/run-fixtures.js";

// Spec ldatm-stage-runner, AC-SR3.4, AC-SR3.5, AC-SR6.4 and AC-SR9.1 to AC-SR9.4 (task SR24): the wrapper's rows through
// the one events writer, in real files. A writer is opened for each segment of each stage, so the order number is read
// from the file every time and the segment is counted from that stage's own start rows.

type Row = Record<string, unknown>;

function inTemp<T>(use: (dir: string) => Promise<T>): Promise<T> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "sr-rows-"));
  return use(dir).finally(() => fs.rmSync(dir, { recursive: true, force: true }));
}

function rowsOf(runDir: string): Row[] {
  return fs.readFileSync(path.join(runDir, EVENTS_FILE), "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as Row);
}

/** Where the order number fails to rise by one from the row before, as `row <n>: <seq>`. Pure. */
export function seqBreaks(rows: readonly Row[]): string[] {
  return rows.flatMap((row, at) => (at === 0 || row.seq === (rows[at - 1]?.seq as number) + 1 ? [] : [`row ${at + 1}: ${String(row.seq)}`]));
}

const passAll: ContractCheck = async (request) => ({ kind: "answer", answer: { stage: request.stage ?? "author", side: request.side, state: "none", blocked: [], warned: [], not_checked: [] } });

/** The wrapper as the composition root will build it: the real events writer, and the pause the files show. */
function compose(over: Partial<ContractInput> = {}): ContractInput {
  return {
    check: passAll,
    mode: () => "start",
    openEvents: (run, stage) => new EventsWriter({ runDir: run.runDir, runId: run.runId, stage }),
    openPause,
    ...over,
  };
}

const reports = (out: StageOutcome): StageFn => async () => out;
const done = (stage: StageName): StageFn => reports({ stage, outcome: "done" });
const SIGNAL = new AbortController().signal;
const CARD: RowBody = { type: "run_card", agent: "ldatm-app", loop: "scripted", model_requested: "model-x", platform: "ios", fixture: true, skill_tree: { head: null, dirty: null }, packages: {}, tools_allowed: [], caps: { turns: 1, usd: 1, minutes: 1 }, intake: { approved_sha256: null, run_profile: null, policies: {} } };
const ENDED: RowBody = { type: "stage_ended", outcome: "done", reason: "authored", ms: 1, usage: { turns: 2, usd: 0.5, tool_calls: 3 }, exit: { blocked: [], warned: [] }, dropped_rows: 0, damaged_rows: 0 };

test("SR24 (AC-SR6.4, AC-SR9.2, AC-SR9.3): each stage's rows carry the order number on from the file's last row, another writer's included, and count segments from that stage's own start rows", async () => {
  await inTemp(async (dir) => {
    const run = { runId: "run-1", runDir: dir };
    const { withContract } = contracting(compose());
    const paused: StageOutcome = { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
    await withContract("intake", reports(paused))(run, SIGNAL);
    await withContract("intake", done("intake"))(run, SIGNAL);
    // Another writer: the Author stage's own, in the same file.
    const author = new EventsWriter({ runDir: dir, runId: "run-1", stage: "author" });
    author.write(CARD);
    author.write({ type: "stage_started", mode: "start", entry: { blocked: [], warned: [] } });
    author.write(ENDED);
    // The same wrapped functions again, built before the Author's rows were written.
    const replay = withContract("replay", done("replay"));
    await replay(run, SIGNAL);
    await withContract("report", done("report"))(run, SIGNAL);
    await replay(run, SIGNAL);

    const rows = rowsOf(dir);
    assert.deepEqual(rows.map((row) => `${String(row.seq)} ${String(row.stage)}/${String(row.segment)} ${String(row.type)}`), [
      "1 intake/1 stage_started", "2 intake/1 paused", "3 intake/1 stage_ended",
      "4 intake/2 stage_started", "5 intake/2 stage_ended",
      "6 author/1 run_card", "7 author/1 stage_started", "8 author/1 stage_ended",
      "9 replay/1 stage_started", "10 replay/1 stage_ended",
      "11 report/1 stage_started", "12 report/1 stage_ended",
      "13 replay/2 stage_started", "14 replay/2 stage_ended",
    ]);
    assert.deepEqual(seqBreaks(rows), []);
    for (const row of rows) assert.deepEqual(validateRow(row), [], JSON.stringify(row));
    // AC-SR9.2: the wrapper adds no row type and no field. AC-SR9.3: a stage with no model has no usage.
    const own = rows.filter((row) => row.stage !== "author");
    assert.deepEqual([...new Set(own.map((row) => row.type))].sort(), ["paused", "stage_ended", "stage_started"]);
    for (const row of own.filter((item) => item.type === "stage_ended")) assert.deepEqual(row.usage, { turns: 0, usd: 0, tool_calls: 0 });
    assert.deepEqual(own.filter((row) => row.type === "stage_ended").map((row) => `${String(row.outcome)} ${String(row.reason)}`), ["paused awaiting_approval", "done stage_done", "done stage_done", "done stage_done", "done stage_done"]);
  });
  // Bad example: a second stage's rows that restart the order number.
  assert.deepEqual(seqBreaks([{ seq: 1 }, { seq: 2 }, { seq: 1 }, { seq: 2 }]), ["row 3: 1"]);
});

test("SR24 (AC-SR3.5, AC-SR9.4): a resumed stage whose pause has closed gets one resumed row before its stage function runs, with the kind, the id and the three names of a stage with no model", async () => {
  await inTemp(async (dir) => {
    const run = { runId: "ios-02-form-served", runDir: copyFixture("ios-02-form-served", dir) };
    const paused: StageOutcome = { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
    const failed: StageOutcome = { stage: "intake", outcome: "failed", reason: "provision_failed", class: "infra", checks: [] };
    const seenByFn: string[][] = [];
    const fn = (out: StageOutcome): StageFn => async (r) => {
      seenByFn.push(rowsOf(r.runDir).map((row) => String(row.type)));
      return out;
    };
    const { withContract } = contracting(compose({ mode: () => "resume" }));
    // Segment 1 pauses. Segment 2 is a resume with the form still unanswered: the pause is open, so nothing resumed.
    await withContract("intake", fn(paused))(run, SIGNAL);
    await withContract("intake", fn(paused))(run, SIGNAL);
    assert.equal(rowsOf(run.runDir).some((row) => row.type === "resumed"), false, "the pause is still open");
    // The person approves: the files show no open pause any more.
    fs.writeFileSync(path.join(run.runDir, "intake.json"), "{}\n");
    assert.equal(openPause(run.runDir), null);
    await withContract("intake", fn(failed))(run, SIGNAL);
    // Segment 4 resumes after a failure, not after a pause: the pause was resumed already.
    await withContract("intake", fn(failed))(run, SIGNAL);

    const rows = rowsOf(run.runDir);
    assert.deepEqual(rows.map((row) => `${String(row.segment)} ${String(row.type)}`), [
      "1 stage_started", "1 paused", "1 stage_ended",
      "2 stage_started", "2 paused", "2 stage_ended",
      "3 stage_started", "3 resumed", "3 stage_ended",
      "4 stage_started", "4 stage_ended",
    ]);
    const resumed = rows.find((row) => row.type === "resumed");
    assert.deepEqual({ kind: resumed?.kind, open_id: resumed?.open_id, agent: resumed?.agent, loop: resumed?.loop, model_requested: resumed?.model_requested }, { kind: "approval", open_id: "glance", agent: "ldatm-app/runner", loop: "none", model_requested: "none" });
    for (const row of rows) assert.deepEqual(validateRow(row), [], JSON.stringify(row));
    // Before the stage function ran: on its third call the file already held the resumed row.
    assert.deepEqual(seenByFn[2]?.slice(-2), ["stage_started", "resumed"]);
  });
});

test("SR24 (AC-SR3.5, AC-SR6.3): a run the runner never paused gets no resumed row, and neither does a stage whose entry check blocks", async () => {
  await inTemp(async (dir) => {
    // An adopted run: the skill path left no events file, so no pause of the runner's is on record.
    const adopted = { runId: "skill-ios-intake-ready", runDir: copyFixture("skill-ios-intake-ready", dir) };
    await contracting(compose({ mode: () => "resume" })).withContract("intake", done("intake"))(adopted, SIGNAL);
    assert.deepEqual(rowsOf(adopted.runDir).map((row) => row.type), ["stage_started", "stage_ended"]);
    // A paused intake whose resume is refused at entry: the stage function doesn't run, so nothing was resumed.
    const run = { runId: "ios-02-form-served", runDir: copyFixture("ios-02-form-served", dir) };
    await contracting(compose()).withContract("intake", reports({ stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } }))(run, SIGNAL);
    fs.writeFileSync(path.join(run.runDir, "intake.json"), "{}\n");
    const blocking: ContractCheck = async (request) => ({ kind: "answer", answer: { stage: request.stage ?? "author", side: request.side, state: "none", blocked: ["intake.entry.made_up"], warned: [], not_checked: [] } });
    await contracting(compose({ mode: () => "resume", check: blocking })).withContract("intake", done("intake"))(run, SIGNAL);
    assert.deepEqual(rowsOf(run.runDir).map((row) => row.type), ["stage_started", "paused", "stage_ended", "stage_started", "stage_ended"]);
  });
});

test("SR24 (AC-SR9.1): an events file that can't be written changes no outcome, and the dropped rows are counted in the next end row that is written", async () => {
  await inTemp(async (dir) => {
    const outcomes = async (runDir: string, breakFirst: boolean): Promise<StageOutcome[]> => {
      fs.mkdirSync(runDir);
      const run = { runId: path.basename(runDir), runDir };
      const { withContract } = contracting(compose());
      const out: StageOutcome[] = [];
      // A folder where the file should be: every write fails.
      if (breakFirst) fs.mkdirSync(path.join(runDir, EVENTS_FILE));
      out.push(await withContract("intake", reports({ stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } }))(run, SIGNAL));
      if (breakFirst) fs.rmdirSync(path.join(runDir, EVENTS_FILE));
      out.push(await withContract("replay", done("replay"))(run, SIGNAL));
      out.push(await withContract("report", done("report"))(run, SIGNAL));
      return out;
    };
    const writable = await outcomes(path.join(dir, "writable"), false);
    const broken = await outcomes(path.join(dir, "broken"), true);
    assert.deepEqual(broken, writable);
    assert.deepEqual(rowsOf(path.join(dir, "writable")).filter((row) => row.type === "stage_ended").map((row) => row.dropped_rows), [0, 0, 0]);
    // The intake's three rows were dropped. The replay's end row is the next one written, and it counts them once.
    assert.deepEqual(rowsOf(path.join(dir, "broken")).map((row) => `${String(row.stage)} ${String(row.type)} ${String(row.dropped_rows ?? "")}`.trim()), [
      "replay stage_started", "replay stage_ended 3", "report stage_started", "report stage_ended 0",
    ]);
  });
});

test("SR24 (AC-SR2.1, AC-SR2.3): with the real checker over a fixture folder, a blocked entry and a blocked exit change no file but the events file", async () => {
  await inTemp(async (dir) => {
    const listing = (runDir: string): string[] => fs.readdirSync(runDir).filter((name) => name !== EVENTS_FILE).sort().map((name) => `${name} ${fs.statSync(path.join(runDir, name)).isFile() ? fs.readFileSync(path.join(runDir, name), "utf8") : "dir"}`);
    const { withContract } = contracting(compose({ check: realCheck() }));
    // Entry: an interrupted Author run is no input for replay.
    const interrupted = { runId: "ios-07-author-interrupted", runDir: copyFixture("ios-07-author-interrupted", dir) };
    let calls = 0;
    const counted: StageFn = async () => { calls += 1; return { stage: "replay", outcome: "done" }; };
    const before = listing(interrupted.runDir);
    assert.deepEqual(await withContract("replay", counted)(interrupted, SIGNAL), { stage: "replay", outcome: "failed", reason: "entry_check_failed", class: "contract", checks: ["replay.entry.authored"] });
    assert.equal(calls, 0);
    assert.deepEqual(listing(interrupted.runDir), before);
    // Exit: a report stage that claims done and left no verdict.
    const replayed = { runId: "ios-09-replayed", runDir: copyFixture("ios-09-replayed", dir) };
    const held = listing(replayed.runDir);
    const blockedIds = ["report.exit.verdict_valid", "report.exit.log_unchanged", "report.exit.page_present"];
    assert.deepEqual(await withContract("report", done("report"))(replayed, SIGNAL), { stage: "report", outcome: "failed", reason: "exit_check_failed", class: "contract", checks: blockedIds });
    assert.deepEqual(listing(replayed.runDir), held);
    const end = rowsOf(replayed.runDir).at(-1);
    assert.deepEqual({ outcome: end?.outcome, reason: end?.reason, class: end?.class, exit: end?.exit }, { outcome: "failed", reason: "exit_check_failed", class: "contract", exit: { blocked: blockedIds, warned: [] } });
    // A served form: the intake pauses, the real checker lets a claimed pause out, and the rows say so.
    const served = { runId: "ios-02-form-served", runDir: copyFixture("ios-02-form-served", dir) };
    const pause: StageOutcome = { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
    assert.deepEqual(await contracting(compose({ check: realCheck(), mode: () => "resume" })).withContract("intake", reports(pause))(served, SIGNAL), pause);
    assert.deepEqual(rowsOf(served.runDir).map((row) => row.type), ["stage_started", "paused", "stage_ended"]);
  });
});
