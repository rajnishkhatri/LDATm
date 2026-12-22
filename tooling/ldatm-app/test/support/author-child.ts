import { benchNotes, scriptedAuthor } from "./child-stand-ins.js";

/**
 * The Author stage on its own, outside the stage runner, in a process of its own: for the adopted-run case where a run
 * the runner started is taken on by the Author command and then resumed by the runner (spec ldatm-stage-runner,
 * AC-SR6.2 and AC-SR6.4; task SR63).
 *
 *   node author-child.js <bench folder> <subjects root> <run folder> start|resume
 *
 * It is the scripted Author stage, built as `whole-run-child.js` builds it for the runner, and run once with no
 * runner around it: no lock, no engine, no checkpoint. The app's own Author command can't stand here, because it
 * refuses `--resume` for the scripted loop (ADR 0028, rule 12), and the scripted loop is the only Author a test runs.
 * What it shares with that command is the stage itself: the same driver, the same contract check, the same rows.
 */

const [benchDir, subjectsRoot, runDir, mode] = process.argv.slice(2);
if (benchDir === undefined || subjectsRoot === undefined || runDir === undefined || (mode !== "start" && mode !== "resume")) {
  console.error("usage: author-child.js <bench folder> <subjects root> <run folder> start|resume");
  process.exit(64);
}
const stage = scriptedAuthor(benchNotes(benchDir))({ runDir, subjectsRoot, model: "scripted", loop: "scripted", ...(mode === "resume" ? { resume: true } : {}) });
const ran = await stage({ runId: runDir.split("/").at(-1) ?? "", runDir }, new AbortController().signal);
console.log(JSON.stringify({ exit: ran.exit, outcome: ran.outcome }));
process.exitCode = ran.exit;
