import path from "node:path";

import { execInGroup, type GroupExecFn } from "../../exec.js";
import type { HelperRunner } from "../../ports/helper-runner.js";

/**
 * ADR 0031; spec ldatm-stage-runner, AC-SR5.1 and AC-SR5.10. The helper runner that starts a helper as a process: an
 * argument list, never a shell, the environment of this process as it is, and a time cap. A helper past its cap, or
 * one whose stage was stopped, is ended with its whole process group.
 *
 * A call names its helper in one of two ways, and nothing else is started:
 * - a base name, such as `report_build.py`: the file of that name in the helpers' folder, run by `python`;
 * - an absolute path: a script, run by `scriptPython`. The replay stage hands the authored script this way, and
 *   says itself that the file is inside the run folder (AC-SR5.12).
 *
 * `python` and `scriptPython` are the binding's two interpreter commands, each already split into its arguments.
 */
export interface HelperExecInput {
  python: readonly string[];
  scriptPython: readonly string[];
  helpersDir: string;
  /** How a process is started. Absent: `execInGroup`. */
  exec?: GroupExecFn;
  /**
   * Told the process group of each helper once it is started; what it returns is called once the helper has ended
   * (DR-SR6: the runner's `runner-helper.json`). Absent: nothing is told.
   */
  onGroup?: (pgid: number) => () => void;
}

type Fault = "spawn" | "timeout" | "aborted";

const noRun = (fault: Fault, why: string): { exit: null; stdout: string; stderr: string; fault: Fault } => ({ exit: null, stdout: "", stderr: why, fault });

/** The command of a call: the interpreter, its own arguments, then the file. Null for a name that is neither kind. */
function commandOf(input: HelperExecInput, helper: string): string[] | null {
  if (path.isAbsolute(helper)) return [...input.scriptPython, helper];
  const isBaseName = helper !== "" && helper !== "." && helper !== ".." && path.basename(helper) === helper && !helper.includes("/");
  return isBaseName ? [...input.python, path.join(input.helpersDir, helper)] : null;
}

export function helperExec(input: HelperExecInput): HelperRunner {
  const start = input.exec ?? execInGroup;
  return async (call, signal) => {
    const command = commandOf(input, call.helper);
    if (command === null) return noRun("spawn", `not a helper's base name or a script's absolute path: ${JSON.stringify(call.helper)}`);
    const [file, ...rest] = command;
    // An interpreter command with nothing in it leaves the helper's own file first, and that is not run by itself.
    if (file === undefined || rest.length === 0) return noRun("spawn", "no interpreter command");
    if (signal.aborted) return noRun("aborted", "the stage was stopped before the helper was started");

    const ended = new AbortController();
    let why: "timeout" | "aborted" | undefined;
    const end = (reason: "timeout" | "aborted"): void => {
      why ??= reason;
      ended.abort();
    };
    const timer = setTimeout(() => end("timeout"), call.capMs);
    const onStop = (): void => end("aborted");
    signal.addEventListener("abort", onStop, { once: true });
    let unmark: (() => void) | undefined;
    const onSpawn = input.onGroup === undefined ? undefined : (pgid: number): void => {
      unmark = input.onGroup?.(pgid);
    };
    try {
      const ran = await start(file, [...rest, ...call.args], { shell: false, signal: ended.signal, ...(onSpawn !== undefined ? { onSpawn } : {}) });
      // Ended by this runner: whatever code the process left is not the helper's own ending.
      if (why !== undefined) return { exit: null, stdout: ran.stdout, stderr: ran.stderr, fault: why };
      return { exit: ran.code, stdout: ran.stdout, stderr: ran.stderr };
    } catch (err) {
      return noRun(why ?? "spawn", err instanceof Error ? err.message : String(err));
    } finally {
      unmark?.();
      clearTimeout(timer);
      signal.removeEventListener("abort", onStop);
    }
  };
}
