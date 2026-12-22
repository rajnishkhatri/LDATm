import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import type { RunnerStage } from "../../src/ports/run-commands.js";
import type { ChaosPoint, ChaosRun, ChaosState } from "./chaos.js";
import { alive } from "./stand-in-helpers.js";

/**
 * The chaos cases themselves (spec ldatm-stage-runner, AC-SR7.7 and DR-SR7; task SR61): one process that dies at a
 * point, then the app's own `run resume` until the run is done, with the person's two acts where the run waits for
 * them. A case holds for the whole run what AC-SR7.7 asks of the resume: every device effect is counted once.
 */

/** The six ways a stage ends in the whole run, the state the run is in before the advance that ends it so, and what the resume after a death there ends with. */
export interface StageEnding {
  after: RunnerStage;
  outcome: "paused" | "done";
  state: ChaosState;
  /** The segment of the stage that the dying process runs. */
  segment: number;
  /** The first resume after the death: its exit code, and the pause it ends at, or null when it ends the run. */
  then: { code: 5; pause: "glance" | "ask-0001" } | { code: 0; pause: null };
}

export const STAGE_ENDINGS: readonly StageEnding[] = [
  // The form is served and nothing is approved: the resume finds the form open and ends there again.
  { after: "intake", outcome: "paused", state: "fresh", segment: 1, then: { code: 5, pause: "glance" } },
  // The approval was read and the device provisioned: the resume starts the Author stage, which asks.
  { after: "intake", outcome: "done", state: "approved", segment: 2, then: { code: 5, pause: "ask-0001" } },
  // The Author stage asked: the resume finds the ask open and ends there again.
  { after: "author", outcome: "paused", state: "approved", segment: 1, then: { code: 5, pause: "ask-0001" } },
  // The ask was answered and the script sealed: the resume replays and reports.
  { after: "author", outcome: "done", state: "answered", segment: 2, then: { code: 0, pause: null } },
  // The replay ran: the resume reports.
  { after: "replay", outcome: "done", state: "answered", segment: 1, then: { code: 0, pause: null } },
  // The report was built: the resume finds the run done.
  { after: "report", outcome: "done", state: "answered", segment: 1, then: { code: 0, pause: null } },
];

export const endingName = (ending: StageEnding): string => `${ending.after} ended ${ending.outcome}`;

const STAGES: readonly RunnerStage[] = ["intake", "author", "replay", "report"];

/**
 * What the rows of a run's events file must hold after any number of deaths and resumes (AC-SR2.5, AC-SR2.6, AC-SR9.3):
 * the findings, none when all hold. `gap` is the one start row a process killed at point 1 left without its end row,
 * as `<stage> <segment>`, or null.
 */
export function rowFindings(rows: ReadonlyArray<Record<string, unknown>>, gap: string | null): string[] {
  const out: string[] = [];
  rows.forEach((row, at) => {
    if (row.seq !== at + 1) out.push(`row ${at + 1} has the order number ${String(row.seq)}`);
  });
  for (const stage of STAGES) {
    const mine = rows.filter((row) => row.stage === stage && ["stage_started", "stage_ended", "paused", "resumed"].includes(String(row.type)));
    const segments = [...new Set(mine.map((row) => Number(row.segment)))];
    if (segments.some((segment, at) => segment !== at + 1)) out.push(`${stage}: its segments are ${segments.join(", ")}, not 1, 2, …`);
    for (const segment of segments) {
      const types = mine.filter((row) => row.segment === segment).map((row) => String(row.type));
      const name = `${stage} ${segment}`;
      if (types[0] !== "stage_started" || types.filter((type) => type === "stage_started").length !== 1) out.push(`${name}: not one start row, first: ${types.join(", ")}`);
      const ends = types.filter((type) => type === "stage_ended").length;
      if (name === gap ? ends !== 0 : ends !== 1 || types.at(-1) !== "stage_ended") out.push(`${name}: ${ends} end rows in ${types.join(", ")}`);
    }
    const done = mine.filter((row) => row.type === "stage_ended" && row.outcome === "done").length;
    const failed = mine.filter((row) => row.type === "stage_ended" && row.outcome === "failed").length;
    if (failed !== 0) out.push(`${stage}: ended failed`);
    if (done > 1) out.push(`${stage}: ended done ${done} times`);
    const resumed = mine.filter((row) => row.type === "resumed").length;
    if (resumed > 1) out.push(`${stage}: ${resumed} resumed rows for its one pause`);
  }
  return out;
}

/** What the dying process wrote of itself, checked against the point the case names. */
function atItsPoint(run: ChaosRun, ending: StageEnding, point: Pick<ChaosPoint, "at" | "variant" | "file">, where: string, written: readonly string[], what: string): void {
  const rows = run.rows();
  const ofStage = rows.filter((row) => row.stage === ending.after && row.segment === ending.segment);
  const ended = ofStage.filter((row) => row.type === "stage_ended");
  if (point.at === "returned") {
    assert.equal(where, ending.after === "author" ? `the Author's loop returned ${ending.outcome}` : `the ${ending.after} stage function returned ${ending.outcome}`, what);
    assert.deepEqual(ended, [], `${what}: the stage's end row is not written`);
    assert.deepEqual(run.openStarts(), [`${ending.after} ${ending.segment}`], `${what}: the one start row with no end row (AC-SR2.6)`);
    return;
  }
  assert.equal(ended.length, 1, `${what}: the stage's end row is written`);
  assert.equal(ended[0]?.outcome, ending.outcome, what);
  assert.equal(rows.at(-1), ended[0], `${what}: nothing is written after the end row`);
  assert.deepEqual(run.openStarts(), [], what);
  if (point.at === "ended") assert.equal(where, `the ${ending.after} stage ended ${ending.outcome}`, what);
  if (point.at === "before-write") {
    assert.match(where, /^before the write of (cp|w)-/, what);
    assert.deepEqual(written, [], `${what}: no store write since the stage ended`);
  }
  if (point.at === "after-checkpoint") {
    assert.match(where, /^after the write of cp-/, what);
    assert.ok(fs.existsSync(path.join(run.checkpointFolder, written.at(-1) ?? "none")), `${what}: the checkpoint is on disk`);
  }
  if (point.at === "before-interrupt") {
    assert.match(where, /^before the interrupt's write, w-/, what);
    assert.equal(ofStage.filter((row) => row.type === "paused").length, 1, `${what}: the stage's paused row is written`);
  }
  if (point.at === "mid-write") {
    assert.match(where, new RegExp(`^in the middle of the write of ${point.file ?? "(cp|w)"}-.* \\(${point.variant ?? "temporary"}\\)$`), what);
    const files = fs.readdirSync(run.checkpointFolder);
    if (point.variant === "cut") {
      const unread = files.filter((name) => name.endsWith(".json")).filter((name) => {
        try {
          JSON.parse(fs.readFileSync(path.join(run.checkpointFolder, name), "utf8"));
          return false;
        } catch {
          return true;
        }
      });
      assert.equal(unread.length, 1, `${what}: one file of the store is cut short`);
    } else {
      assert.equal(files.filter((name) => name.endsWith(".tmp")).length, 1, `${what}: the store's temporary file is left`);
    }
  }
}

/** One chaos case, from the death to the run's end. */
export function chaosCase(run: ChaosRun, ending: StageEnding, point: Pick<ChaosPoint, "at" | "variant" | "file">): void {
  const what = `${run.engine ?? "langgraph"}, ${point.at}${point.file !== undefined ? ` ${point.file}` : ""}${point.variant !== undefined ? ` ${point.variant}` : ""}, after ${endingName(ending)}`;
  run.restore(ending.state);

  // The process that dies.
  const died = run.child(run.advancing(ending.state), { chaos: { ...point, after: ending.after, outcome: ending.outcome } });
  assert.equal(died.signal, "SIGKILL", `${what}: the process was to die at its point; it ended ${String(died.code)}: ${died.stdout} ${died.stderr}`);
  assert.ok(died.note !== null, `${what}: the process wrote its point`);
  const dead = died.note.pid;
  assert.equal(alive(dead), false, what);
  assert.equal(died.stdout, "", `${what}: a process that died printed no ending`);
  atItsPoint(run, ending, point, died.note.where, died.note.written, what);
  assert.equal((JSON.parse(fs.readFileSync(run.lockFile, "utf8")) as { pid: number }).pid, dead, `${what}: the lock is left, and names the process that died`);
  for (const [effect, count] of Object.entries(run.effects())) assert.ok(count <= 1, `${what}: ${effect} ran ${count} times before the death`);

  // The resume, by the app's own command.
  const first = run.resume();
  assert.match(first.stderr, new RegExp(`took over a stale runner lock in .*: process ${dead} of run`), `${what}: the dead process's lock is taken over, and said (AC-SR7.3)`);
  assert.equal(first.code, ending.then.code, `${what}: the resume: ${JSON.stringify(first.result)} ${first.stderr}`);
  assert.equal(first.result?.ending, ending.then.pause === null ? "done" : "paused", what);
  assert.equal((first.result?.pause as { id?: string } | undefined)?.id ?? null, ending.then.pause, what);
  assert.equal(fs.existsSync(run.lockFile), false, `${what}: the resume left no lock`);

  // On to the run's end: the person approves, and answers, where the run waits for them.
  let last = first;
  for (let turn = 0; last.result?.ending === "paused"; turn++) {
    assert.ok(turn < 3, `${what}: the run does not end: ${JSON.stringify(last.result)}`);
    const waitsOn = (last.result.pause as { id: string }).id;
    const answered = waitsOn === "glance" ? fs.existsSync(path.join(run.runDir, "intake-approved.sha256")) : fs.existsSync(path.join(run.runDir, "asks", `${waitsOn}.answer.json`));
    assert.equal(answered, false, `${what}: a pause that is answered is still open after a resume`);
    if (waitsOn === "glance") run.personApproves();
    else run.personAnswers(waitsOn);
    last = run.resume();
  }
  assert.equal(last.code, 0, `${what}: the run ends done: ${JSON.stringify(last.result)} ${last.stderr}`);
  assert.equal(last.result?.ending, "done", what);

  // AC-SR7.7: every device effect is counted once, over every process of the run. So is each helper of the runner,
  // and each step of the Author stage that must not repeat.
  assert.deepEqual(run.effects(), { provision: 1, replay: 1 }, what);
  assert.deepEqual(run.names("runner"), ["preflight", "start", "provision", "replay", "build", "schema_check"], what);
  assert.deepEqual(run.authorOnce(), { "ask-open": 1, resume: 1, finalize: 1 }, what);
  // The rows: the order numbers run on, every stage's rows are whole, and the only start row with no end row is the
  // one the process killed at point 1 left.
  assert.deepEqual(rowFindings(run.rows(), point.at === "returned" ? `${ending.after} ${ending.segment}` : null), [], what);
  assert.equal(fs.existsSync(run.lockFile), false, what);
}
