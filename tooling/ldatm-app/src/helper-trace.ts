import fs from "node:fs";
import path from "node:path";
import { performance } from "node:perf_hooks";

import type { ExecFileFn } from "./tools.js";

/** One line per Python helper process the app started in this run, in the order they ended. The viewer reads it. */
export const HELPER_TRACE_FILE = "helper-calls.jsonl";

export interface HelperCall {
  started_at: string;
  duration_s: number;
  script: string;
  command: string;
  /** What follows the command. The run folder reads `<run>`, and a typed `--text` value is left out. */
  args: string[];
  /** null when the process gave no exit code of its own: it did not start, or the run ended and stopped it. */
  exit_code: number | null;
  stdout_bytes: number;
  stderr_bytes: number;
  /** Why it failed, as far as stderr can say it without quoting the run (`stderrReason`). */
  error?: string;
}

/**
 * The app's `execFile`, with each helper call written to `helper-calls.jsonl` in the run folder. What the
 * caller gets is unchanged, and a line that can't be written is dropped: the trace never ends or changes a
 * run. stdin, stdout and stderr are not copied, because they can hold the person's words or a typed value.
 */
export function traceHelpers(exec: ExecFileFn, runDir: string): ExecFileFn {
  return async (file, args, options) => {
    const started = new Date().toISOString();
    const from = performance.now();
    const write = (end: Pick<HelperCall, "exit_code" | "stdout_bytes" | "stderr_bytes" | "error">): void => {
      const at = args.findIndex((arg) => arg.endsWith(".py"));
      const line: HelperCall = {
        started_at: started,
        duration_s: Math.round(performance.now() - from) / 1000,
        script: path.basename(args[at] ?? file),
        command: args[at + 1] ?? "",
        args: args.slice(at + 2).map((arg) => (arg.startsWith("--text=") ? "--text=<left out>" : arg === runDir ? "<run>" : arg)),
        ...end,
      };
      try {
        fs.appendFileSync(path.join(runDir, HELPER_TRACE_FILE), `${JSON.stringify(line)}\n`, { mode: 0o600 });
      } catch {
        // The run matters more than its trace.
      }
    };
    try {
      const ran = await exec(file, args, options);
      const error = ran.code === 0 ? undefined : stderrReason(ran.stderr);
      write({ exit_code: ran.code, stdout_bytes: Buffer.byteLength(ran.stdout), stderr_bytes: Buffer.byteLength(ran.stderr), ...(error ? { error } : {}) });
      return ran;
    } catch (err) {
      const code = (err as NodeJS.ErrnoException).code;
      write({ exit_code: null, stdout_bytes: 0, stderr_bytes: 0, error: options.signal?.aborted ? "stopped: the run ended" : `did not finish: ${typeof code === "string" ? code : "stopped by a signal"}` });
      throw err;
    }
  };
}

/**
 * The type of the Python exception, or argparse's own line, from the last line of stderr. An exception's
 * message is left out: it can quote a command line or a value. argparse quotes only argv, which never
 * carries a secret (AC-AA8.1).
 */
function stderrReason(stderr: string): string | undefined {
  const last = stderr.trimEnd().split("\n").at(-1) ?? "";
  const usage = /^\S+\.py(?: [\w-]+)?: error: (.*)$/.exec(last)?.[1];
  if (usage !== undefined) return usage.slice(0, 200);
  return /^([A-Za-z_][\w.]*)(?::|$)/.exec(last)?.[1]?.match(/(?:Error|Exception|Exit|Interrupt|Expired|Timeout)$/) ? last.split(":")[0] : undefined;
}
