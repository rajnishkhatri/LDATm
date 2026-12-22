import fs from "node:fs";
import path from "node:path";

import type { HelperRunner } from "../../ports/helper-runner.js";
import type { StageFn, StageOutcome } from "../../ports/stage.js";
import { HELPER_CAPS_MS } from "../../wire/limits.js";
import { isProvisioned, objectIn, provisionStatus } from "../route.js";
import { failedWith, faultOutcome } from "./outcome.js";

/**
 * ADR 0031; spec ldatm-stage-runner, AC-SR3.8, AC-SR5.2, AC-SR5.5 and AC-SR5.6. The intake stage as a stage function:
 * it decides from the run folder which command of the intake helper to run, runs it through the helper runner, and
 * reports what the files show afterwards (plan §1, choice 6). It needs no engine (AC-SR5.4), and it has no branch for
 * a platform: what differs there stays in the helper (AC-SR5.11).
 *
 * | The folder shows | It runs | It reports |
 * |---|---|---|
 * | No `intake.json`, no form served | `start` | `paused`, kind `approval`, id `glance` |
 * | No `intake.json`, a form served whose process is gone | `start` | the same, with the new form (AC-SR5.5) |
 * | No `intake.json`, a form served whose process is live | nothing | the same pause again (AC-SR3.2) |
 * | `intake.json`, not provisioned | `provision` | `done`, or `failed` with `provision_failed` |
 * | `intake.json`, provisioned | nothing | `done` |
 *
 * A form that is served is left alone: a second `start` would give the folder a new token, and an approval through
 * the form already open would no longer be bound to it. A form whose process is gone is served again (review finding
 * SRR7, task SR73): `server-state.json` outlives its server after a restart or a killed process, and nobody can answer
 * a form that nothing serves. Whether the process is there is asked with signal 0 only, through `alive` (permission
 * policy, row 13). A state file that names no process id is left alone, as before: the stage can't say it is gone.
 *
 * `provision` is called with no flag about asking. When the approved intake's policy says so, the helper serves its
 * own retry-or-stop page and waits on a person inside the call; the cap bounds that wait, and a helper past it is
 * ended and the stage ends `helper_unavailable` (AC-SR3.8). The status the helper left is not ready, so the next
 * advance routes here again and provisioning is tried again.
 */

const HELPER = "intake_form.py";
const INTAKE_FILE = "intake.json";
/** The file the helper's `start` writes once its form is served (DR-SR1, row 2). */
const FORM_FILE = "server-state.json";

const PAUSED: StageOutcome = { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
const DONE: StageOutcome = { stage: "intake", outcome: "done" };

export interface IntakeStageInput {
  helpers: HelperRunner;
  /** The subjects workspace, as the binding names it. */
  subjectsRoot: string;
  /** Whether a process has this id: signal 0 only. The runner's own process gives it. */
  alive: (pid: number) => boolean;
  /** The two caps, in milliseconds. Absent: `HELPER_CAPS_MS`, where `provision` is AC-SR3.8's 600 seconds. */
  caps?: { startMs?: number; provisionMs?: number };
}

export function intakeStage(input: IntakeStageInput): StageFn {
  const startMs = input.caps?.startMs ?? HELPER_CAPS_MS.start;
  const provisionMs = input.caps?.provisionMs ?? HELPER_CAPS_MS.provision;
  return async (run, signal) => {
    const has = (name: string): boolean => fs.existsSync(path.join(run.runDir, name));
    const args = (command: string): string[] => [command, "--run-dir", run.runDir, "--subjects-root", input.subjectsRoot];

    if (!has(INTAKE_FILE)) {
      const pid = objectIn(run.runDir, FORM_FILE)?.pid;
      const formGone = typeof pid === "number" && Number.isInteger(pid) && pid > 0 && !input.alive(pid);
      if (!has(FORM_FILE) || formGone) {
        // AC-SR5.5: the helper starts the form's server as a process of its own, which stays up after this one ends.
        const fault = faultOutcome("intake", await input.helpers({ helper: HELPER, args: args("start"), capMs: startMs }, signal));
        if (fault !== null) return fault;
        // The command ended by itself and no form is on record: there is no pause to report.
        if (!has(FORM_FILE)) return failedWith("intake", "helper_unavailable");
      }
      return PAUSED;
    }
    if (isProvisioned(provisionStatus(run.runDir))) return DONE;
    // AC-SR5.6. The helper itself refuses an intake that no person approved through this folder's form.
    const fault = faultOutcome("intake", await input.helpers({ helper: HELPER, args: args("provision"), capMs: provisionMs }, signal));
    if (fault !== null) return fault;
    // AC-SR5.2, AC-SR5.3: the status the helper left decides, never its exit code.
    return isProvisioned(provisionStatus(run.runDir)) ? DONE : failedWith("intake", "provision_failed");
  };
}
