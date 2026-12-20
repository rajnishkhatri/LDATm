import fs from "node:fs";
import path from "node:path";

import type { HelperRunner } from "../../ports/helper-runner.js";
import type { StageFn } from "../../ports/stage.js";
import { HELPER_CAPS_MS } from "../../wire/limits.js";
import { objectIn } from "../route.js";
import { failedWith, faultOutcome } from "./outcome.js";

/**
 * ADR 0031; spec ldatm-stage-runner, AC-SR5.3, AC-SR5.8 and AC-SR5.12. The replay stage as a stage function: it runs
 * the authored script once, with the run count the intake's `run_profile` names, the replay flag and the ledger, and
 * reports what the files show afterwards. It calls no model and needs no engine (AC-SR5.4). It has no branch for a
 * platform (AC-SR5.11).
 *
 * Only a file inside the run folder is run (AC-SR5.12): the base name of the meta's `script_path`, which must be a
 * plain file there. A path that climbs out of the folder is never followed, and neither is a link. That the file is
 * the one the Author stage sealed is the entry rule `replay.entry.sealed`'s to say, not this function's.
 *
 * A script that fails a test exits non-zero and leaves its rows, so the exit code decides nothing (AC-SR5.3): a log
 * means the replay ran, and the exit rules count its rows. No log means the script left nothing.
 */

const META_FILE = "author-meta.json";
const INTAKE_FILE = "intake.json";
const LOG_FILE = "replay-log.jsonl";

/** AC-SR5.8: the runs each profile names. */
const RUNS = new Map<unknown, number>([["single", 1], ["rehearsal", 20]]);

export interface ReplayStageInput {
  helpers: HelperRunner;
  /** The subjects workspace, as the binding names it. The ledger is `<root>/ledger/authored.jsonl`. */
  subjectsRoot: string;
  /** The cap for each run of the script, in milliseconds. Absent: `HELPER_CAPS_MS.replayRun`. */
  capPerRunMs?: number;
}

/** The authored script as a file of the run folder, or null when the meta names none that is one. */
function scriptIn(runDir: string): string | null {
  const named = objectIn(runDir, META_FILE)?.script_path;
  if (typeof named !== "string") return null;
  const file = path.resolve(runDir, path.basename(named));
  // A base name has no separator, so the file is in the run folder or is the folder above it. No such file, a folder
  // and a link are all refused: `lstat` doesn't follow a link, so one that leads out of the folder is not a file.
  return fs.lstatSync(file, { throwIfNoEntry: false })?.isFile() === true ? file : null;
}

export function replayStage(input: ReplayStageInput): StageFn {
  const capPerRunMs = input.capPerRunMs ?? HELPER_CAPS_MS.replayRun;
  return async (run, signal) => {
    const script = scriptIn(run.runDir);
    const runs = RUNS.get(objectIn(run.runDir, INTAKE_FILE)?.run_profile);
    // No script to run, or a profile that names no run count: nothing is run on a guess.
    if (script === null || runs === undefined) return failedWith("replay", "helper_unavailable");
    const args = ["--runs", String(runs), "--replay", "--ledger", path.join(input.subjectsRoot, "ledger", "authored.jsonl")];
    const fault = faultOutcome("replay", await input.helpers({ helper: script, args, capMs: runs * capPerRunMs }, signal));
    if (fault !== null) return fault;
    return fs.existsSync(path.join(run.runDir, LOG_FILE)) ? { stage: "replay", outcome: "done" } : failedWith("replay", "helper_unavailable");
  };
}
