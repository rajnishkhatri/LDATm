import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import type { ChaosRun, ChaosState } from "./chaos.js";
import { rowFindings } from "./chaos-cases.js";
import { stageRows } from "./whole-run.js";

/**
 * The cases of task SR62 (spec ldatm-stage-runner, AC-SR4.2, AC-SR4.3, AC-SR4.8; ADR 0031 FF-31.6): at a pause of the
 * whole run, the LangGraph engine's checkpoint is deleted, damaged or made stale, and the run is taken to its end by
 * the app's own command. What it is held to is the same run from the same pause with the checkpoint in place: the
 * same endings, the same helper calls on both sides, and the same stage rows.
 *
 * The two pauses' cases are in two test files, so they run side by side: `runner-chaos-checkpoint.test.ts` and
 * `runner-chaos-checkpoint-ask.test.ts`.
 */

export interface Told {
  /** Each resume's exit code and ending, in order. */
  endings: string[];
  runner: string[];
  author: string[];
  rows: Array<Record<string, unknown>>;
}

/**
 * From a pause to the run's end, by the app's command: a resume while the pause is still open, the person's act, and
 * the resumes that follow, with the person's other act where the run waits for it.
 */
export function toTheEnd(run: ChaosRun, rows = true): Told {
  const endings: string[] = [];
  const resume = (): Record<string, unknown> => {
    const ran = run.resume();
    const pause = (ran.result?.pause as { id?: string } | undefined)?.id;
    endings.push(`${String(ran.code)} ${String(ran.result?.ending)}${pause !== undefined ? ` at ${pause}` : ""}${ran.result === null ? ` ${ran.stderr}` : ""}`);
    return ran.result ?? {};
  };
  let last = resume();
  for (let turn = 0; last.ending === "paused"; turn++) {
    assert.ok(turn < 4, `the run does not end: ${endings.join(", ")}`);
    const id = (last.pause as { id: string }).id;
    if (id === "glance") run.personApproves();
    else run.personAnswers(id);
    last = resume();
  }
  return { endings, runner: run.names("runner"), author: run.names("author"), rows: rows ? stageRows(run.rows()) : [] };
}

/** The two pauses: the state the run is in at each, and the state whose checkpoint waits on the other pause. */
export interface PauseAt {
  name: string;
  at: ChaosState;
  other: ChaosState;
}

export const PAUSES: readonly PauseAt[] = [
  { name: "the intake's approval", at: "served", other: "asked" },
  { name: "the Author's ask", at: "asked", other: "served" },
];

export function files(run: ChaosRun): string[] {
  return fs.readdirSync(run.checkpointFolder).sort();
}

/** The newest checkpoint file: the ids are time-ordered, so the last name. */
function newest(run: ChaosRun): string {
  const name = files(run).filter((one) => one.startsWith("cp-")).at(-1);
  assert.ok(name !== undefined, "the pause left a checkpoint");
  return path.join(run.checkpointFolder, name);
}

/** What is done to the checkpoint at a pause. Each leaves the rest of the run folder as it was. */
export const CHANGES: ReadonlyArray<{ name: string; rule: string; change: (run: ChaosRun, pause: PauseAt) => void }> = [
  {
    name: "deleted",
    rule: "AC-SR4.8",
    change: (run) => fs.rmSync(run.checkpointFolder, { recursive: true }),
  },
  {
    name: "damaged: its newest file cut short",
    rule: "AC-SR4.2",
    change: (run) => {
      const file = newest(run);
      const text = fs.readFileSync(file, "utf8");
      fs.writeFileSync(file, text.slice(0, Math.floor(text.length / 2)));
    },
  },
  {
    name: "damaged: its newest file missing",
    rule: "AC-SR4.2",
    change: (run) => fs.rmSync(newest(run)),
  },
  {
    name: "damaged: every file not JSON",
    rule: "AC-SR4.2",
    change: (run) => {
      for (const name of files(run)) fs.writeFileSync(path.join(run.checkpointFolder, name), "not JSON {");
    },
  },
  {
    name: "damaged: every file empty",
    rule: "AC-SR4.2",
    change: (run) => {
      for (const name of files(run)) fs.writeFileSync(path.join(run.checkpointFolder, name), "");
    },
  },
  {
    name: "stale: it waits on the run's other pause",
    rule: "AC-SR4.3",
    change: (run, pause) => {
      fs.rmSync(run.checkpointFolder, { recursive: true });
      fs.cpSync(path.join(run.keptRoot(pause.other), path.relative(run.root, run.checkpointFolder)), run.checkpointFolder, { recursive: true });
    },
  },
  {
    name: "stale: it is the checkpoint of the run at its end, and waits on nothing",
    rule: "AC-SR4.3",
    change: (run) => {
      fs.rmSync(run.checkpointFolder, { recursive: true });
      fs.cpSync(path.join(run.keptRoot("done"), path.relative(run.root, run.checkpointFolder)), run.checkpointFolder, { recursive: true });
    },
  },
];

/** The run from each pause with its checkpoint in place: what every changed run is held to. Made once. */
const inPlace = new Map<string, Told>();
export function control(run: ChaosRun, at: ChaosState): Told {
  let told = inPlace.get(`${run.engine ?? ""} ${at}`);
  if (told === undefined) {
    run.restore(at);
    assert.ok(files(run).some((name) => name.startsWith("cp-")), "the pause left a checkpoint");
    told = toTheEnd(run);
    assert.equal(told.endings.at(-1), "0 done");
    assert.deepEqual(rowFindings(run.rows(), null), []);
    inPlace.set(`${run.engine ?? ""} ${at}`, told);
  }
  return told;
}


/** The cases of one pause: the checkpoint changed in each way, and the run taken to its end. */
export function checkpointCases(run: () => ChaosRun, pause: PauseAt, test: (name: string, fn: () => void) => void): void {
  for (const change of CHANGES) {
    test(`SR62 (${change.rule}, FF-31.6): at ${pause.name}, the checkpoint ${change.name}: the run goes on to its end with the same stages, helper calls and rows as with it in place`, () => {
      const one = run();
      const expected = control(one, pause.at);
      one.restore(pause.at);
      const text = (): string[] => (fs.existsSync(one.checkpointFolder) ? files(one).map((name) => `${name} ${fs.readFileSync(path.join(one.checkpointFolder, name), "utf8")}`) : []);
      const before = text();
      change.change(one, pause);
      assert.notDeepEqual(text(), before, "the case changed the checkpoint");
      const told = toTheEnd(one);
      assert.deepEqual(told.endings, expected.endings);
      assert.deepEqual(told.runner, expected.runner);
      assert.deepEqual(told.author, expected.author);
      assert.deepEqual(told.rows, expected.rows);
      assert.deepEqual(one.effects(), { provision: 1, replay: 1 });
      assert.deepEqual(rowFindings(one.rows(), null), []);
    });
  }
}
