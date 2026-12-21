import fs from "node:fs";
import path from "node:path";

import { EVENTS_FILE } from "../../src/wire/events.js";
import { WHOLE_RUN_ID, WholeRun } from "./whole-run.js";

/**
 * Makes one run folder as the stage runner leaves it, for the readers' tests (spec ldatm-stage-runner, AC-SR9.6;
 * task SR64): the run viewer's and the stage tally's, which are Python and read a run folder's files.
 *
 *   node runner-made-run.js <target folder> [engine]
 *
 * It runs the whole run of `whole-run.ts` in a temporary subjects root: `run start`, the person's approval, a
 * resume, the person's answer, a resume. Each command is a process of the app's own command line; the Author stage
 * is the scripted loop and every helper is a stand-in (`whole-run-child.ts`). Then it copies the runs folder to
 * `<target folder>/runs`, removes its temporary root, and prints one JSON line: the run's id, the engine, and how
 * many rows the events file holds, by type.
 *
 * No device, no model and no network address. The folder it makes is in the caller's temporary folder and is the
 * caller's to remove: nothing of it enters the repository.
 */

const [target, engine] = process.argv.slice(2);
if (target === undefined || !fs.existsSync(target) || !fs.statSync(target).isDirectory()) {
  console.error("usage: runner-made-run.js <target folder, which is there> [engine]");
  process.exit(64);
}

const run = new WholeRun(engine);
try {
  const steps: Array<[string, () => { code: number | null; stderr: string }, number]> = [
    ["run start", () => run.start(), 5],
    ["the resume after the approval", () => (run.personApproves(), run.resume()), 5],
    ["the resume after the answer", () => (run.personAnswers(), run.resume()), 0],
  ];
  for (const [what, step, code] of steps) {
    const ran = step();
    if (ran.code !== code) throw new Error(`${what} ended ${String(ran.code)}, not ${code}: ${ran.stderr}`);
  }
  const rows = run.rows();
  const byType: Record<string, number> = {};
  for (const row of rows) byType[String(row.type)] = (byType[String(row.type)] ?? 0) + 1;
  fs.cpSync(run.runsDir, path.join(target, "runs"), { recursive: true });
  console.log(JSON.stringify({ run_id: WHOLE_RUN_ID, engine: engine ?? "langgraph", events_file: EVENTS_FILE, rows: rows.length, by_type: byType }));
} finally {
  run.dispose();
}
