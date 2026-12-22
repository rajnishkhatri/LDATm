import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

import { AdoptedRuns } from "./support/adopted.js";
import { rowFindings } from "./support/chaos-cases.js";
import { stageRows } from "./support/whole-run.js";

// Spec ldatm-stage-runner, AC-SR12.6 and CQ-SR13; ADR 0031 FF-31.13 (task SR63): a run paused under one engine and
// resumed under the other, in either direction, at each of its two pauses. The stages that run, their helper calls
// and their rows are the same as with one engine throughout, and each device effect is counted once.
//
// Each command is a process of the app's own (`test/support/whole-run-child.js`), so an engine has nothing of the
// other's but what is on disk: the run folder, and the LangGraph engine's checkpoint folder in it.

interface Told {
  endings: string[];
  runner: string[];
  author: string[];
  rows: Array<Record<string, unknown>>;
  /** Whether the checkpoint folder is in the run folder at the end. */
  checkpoint: boolean;
}

/** The whole run, each of its three advances under the engine named for it. */
function wholeRun(engines: readonly [string, string, string]): Told {
  const run = new AdoptedRuns(engines[0]);
  try {
    const endings: string[] = [];
    const note = (ran: ReturnType<AdoptedRuns["resumeAt"]>): void => {
      endings.push(`${String(ran.code)} ${String(ran.result?.ending)} under ${String(ran.result?.engine)}${ran.result === null ? `: ${ran.stderr}` : ""}`);
    };
    note(run.startUnder(engines[0]));
    run.personApproves();
    note(run.resumeAt(run.runDir, engines[1]));
    run.personAnswers();
    note(run.resumeAt(run.runDir, engines[2]));
    assert.deepEqual(rowFindings(run.rows(), null), [], engines.join(", "));
    assert.equal(fs.existsSync(run.lockFile), false);
    return { endings, runner: run.names("runner"), author: run.names("author"), rows: stageRows(run.rows()), checkpoint: fs.existsSync(run.checkpointFolder) };
  } finally {
    run.dispose();
  }
}

const throughout = new Map<string, Told>();
function oneEngine(engine: string): Told {
  let told = throughout.get(engine);
  if (told === undefined) throughout.set(engine, (told = wholeRun([engine, engine, engine])));
  return told;
}

test("SR63 (AC-SR12.6): with one engine throughout, both engines run the same stages with the same helper calls and rows", () => {
  const langgraph = oneEngine("langgraph");
  const plain = oneEngine("plain");
  assert.deepEqual(langgraph.endings, ["5 paused under langgraph", "5 paused under langgraph", "0 done under langgraph"]);
  assert.deepEqual(plain.endings, ["5 paused under plain", "5 paused under plain", "0 done under plain"]);
  assert.deepEqual(langgraph.runner, ["preflight", "start", "provision", "replay", "build", "schema_check"]);
  assert.deepEqual(plain.runner, langgraph.runner);
  assert.deepEqual(plain.author, langgraph.author);
  assert.deepEqual(plain.rows, langgraph.rows);
  assert.equal(langgraph.checkpoint, true);
  assert.equal(plain.checkpoint, false);
});

const CHANGES: ReadonlyArray<{ name: string; engines: readonly [string, string, string]; checkpoint: boolean }> = [
  // The checkpoint the first engine left waits on the approval; the plain loop never reads it, and leaves it there.
  { name: "paused at the intake's approval under langgraph, resumed under plain", engines: ["langgraph", "plain", "plain"], checkpoint: true },
  // No checkpoint is there: the LangGraph engine starts from the files.
  { name: "paused at the intake's approval under plain, resumed under langgraph", engines: ["plain", "langgraph", "langgraph"], checkpoint: true },
  { name: "paused at the Author's ask under langgraph, resumed under plain", engines: ["langgraph", "langgraph", "plain"], checkpoint: true },
  { name: "paused at the Author's ask under plain, resumed under langgraph", engines: ["plain", "plain", "langgraph"], checkpoint: true },
  // And back: the checkpoint of the first advance waits on the approval, which the files have long left behind
  // when the LangGraph engine meets it again (AC-SR4.3).
  { name: "under langgraph, then plain, then langgraph again", engines: ["langgraph", "plain", "langgraph"], checkpoint: true },
  { name: "under plain, then langgraph, then plain again", engines: ["plain", "langgraph", "plain"], checkpoint: true },
];

for (const change of CHANGES) {
  test(`SR63 (AC-SR12.6, FF-31.13): a run ${change.name}: the same stages, helper calls and rows as with one engine throughout, and each device effect once`, () => {
    const expected = oneEngine("langgraph");
    const told = wholeRun(change.engines);
    assert.deepEqual(told.endings, [`5 paused under ${change.engines[0]}`, `5 paused under ${change.engines[1]}`, `0 done under ${change.engines[2]}`]);
    assert.deepEqual(told.runner, expected.runner);
    assert.deepEqual(told.author, expected.author);
    assert.deepEqual(told.rows, expected.rows);
    assert.equal(told.runner.filter((name) => name === "provision").length, 1);
    assert.equal(told.runner.filter((name) => name === "replay").length, 1);
    assert.equal(told.checkpoint, change.checkpoint);
  });
}
