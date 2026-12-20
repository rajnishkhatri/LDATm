import fs from "node:fs";
import path from "node:path";

import type { HelperRunner } from "../../ports/helper-runner.js";
import type { StageFn } from "../../ports/stage.js";
import { HELPER_CAPS_MS } from "../../wire/limits.js";
import { failedWith, faultOutcome } from "./outcome.js";

/**
 * ADR 0031; spec ldatm-stage-runner, AC-SR5.3 and AC-SR5.9. The report stage as a stage function: it runs the report
 * builder and then the verdict's schema check, once each and in that order, and reports what the files show
 * afterwards. It calls no model, does nothing to a device and needs no engine (AC-SR5.4).
 *
 * Neither helper's exit code decides the outcome (AC-SR5.3). With the verdict pair there the stage reports `done`, and
 * the exit rules say whether the verdict is valid and counts the log's rows. With no pair the builder left no report.
 */

const VERDICT_FILE = "verdict.json";
const PAGE_FILE = "verdict.html";

export interface ReportStageInput {
  helpers: HelperRunner;
  /** The subjects workspace, as the binding names it. */
  subjectsRoot: string;
  /** The cap of each of the two commands, in milliseconds. Absent: `HELPER_CAPS_MS.report`. */
  capMs?: number;
}

export function reportStage(input: ReportStageInput): StageFn {
  const capMs = input.capMs ?? HELPER_CAPS_MS.report;
  return async (run, signal) => {
    const build = ["build", "--run-dir", run.runDir, "--subjects-root", input.subjectsRoot];
    const built = faultOutcome("report", await input.helpers({ helper: "report_build.py", args: build, capMs }, signal));
    if (built !== null) return built;
    const check = ["check", "verdict", path.join(run.runDir, VERDICT_FILE)];
    const checked = faultOutcome("report", await input.helpers({ helper: "schema_check.py", args: check, capMs }, signal));
    if (checked !== null) return checked;
    const has = (name: string): boolean => fs.existsSync(path.join(run.runDir, name));
    return has(VERDICT_FILE) && has(PAGE_FILE) ? { stage: "report", outcome: "done" } : failedWith("report", "helper_unavailable");
  };
}
