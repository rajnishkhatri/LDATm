import { execFile as execFileCb, spawn } from "node:child_process";

import type { ExecFileFn } from "./tools.js";

/**
 * How a helper is spawned (plan ldatm-author-claude-adapter §2.1, task CA40): taken out of `runner.ts` unchanged. No
 * shell: the helper's file and its argv go to `execFile` as they are. It imports no vendor package.
 */
export const defaultExecFile: ExecFileFn = (file, args, options) =>
  new Promise((resolve, reject) => {
    const { input, ...spawnOptions } = options;
    const child = execFileCb(file, args, { ...spawnOptions, encoding: "utf8", maxBuffer: 8 * 1024 * 1024 }, (err, stdout, stderr) => {
      // A numeric code is the helper's own exit. Anything else (spawn failure, abort, signal) rejects.
      const code = err && typeof (err as { code?: unknown }).code === "number" ? (err as { code: number }).code : undefined;
      if (code !== undefined) {
        resolve({ code, stdout: stdout ?? "", stderr: stderr ?? "" });
        return;
      }
      if (err) {
        reject(err);
        return;
      }
      resolve({ code: 0, stdout: stdout ?? "", stderr: stderr ?? "" });
    });
    // The helper reads a tool input from stdin (ask-status --input -); every other helper gets an empty stdin.
    // A child that failed to spawn, or exited before reading, makes this write emit EPIPE or
    // ERR_STREAM_DESTROYED on stdin. The exit callback above already reports that run; with a cut input the
    // helper refuses input_unreadable, which the ask gate blocks on. Unhandled, the event would crash the runner.
    child.stdin?.on("error", () => undefined);
    child.stdin?.end(input ?? "");
  });

/**
 * How the stage runner's helper runner starts a helper (spec ldatm-stage-runner, AC-SR5.1 and AC-SR5.10). `code` is
 * null when the process was ended by a signal and never exited by itself.
 */
export type GroupExecFn = (
  file: string,
  args: readonly string[],
  options: { shell: false; signal: AbortSignal; onSpawn?: (pid: number) => void },
) => Promise<{ code: number | null; stdout: string; stderr: string }>;

/** What is kept of each output stream: its last part, so a helper that prints for hours can't fill memory. */
const GROUP_OUTPUT_CHARS = 1024 * 1024;

/**
 * A helper as the leader of a process group of its own, so that aborting the signal ends the helper and every process
 * it started (AC-SR5.1), not the helper alone as `defaultExecFile` does. No shell, an empty stdin, and the
 * environment of this process as it is: nothing is added to it (AC-SR5.10). A process that left the group by starting
 * a session of its own, as the intake form's server does, is not ended. POSIX only: a negative process id names a
 * group there.
 */
export const execInGroup: GroupExecFn = (file, args, options) =>
  new Promise((resolve, reject) => {
    if (options.signal.aborted) {
      reject(new Error("aborted before the helper was started"));
      return;
    }
    const child = spawn(file, [...args], { shell: false, detached: true, stdio: ["ignore", "pipe", "pipe"] });
    // The helper leads its group, so its process id is the group's (DR-SR6): said as soon as there is one.
    if (child.pid !== undefined) options.onSpawn?.(child.pid);
    let stdout = "";
    let stderr = "";
    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");
    child.stdout.on("data", (chunk: string) => { stdout = (stdout + chunk).slice(-GROUP_OUTPUT_CHARS); });
    child.stderr.on("data", (chunk: string) => { stderr = (stderr + chunk).slice(-GROUP_OUTPUT_CHARS); });
    let exited = false;
    // The output pipes close when every process that holds them has ended. One that left the group can hold them
    // open after the group is gone, so once the helper itself has exited an abort closes this end.
    const closePipes = (): void => {
      child.stdout.destroy();
      child.stderr.destroy();
    };
    const endGroup = (): void => {
      if (child.pid !== undefined) {
        try {
          process.kill(-child.pid, "SIGKILL");
        } catch (err) {
          // ESRCH: every process of the group has ended already. Anything else is a group that could not be ended.
          if ((err as { code?: string }).code !== "ESRCH") reject(err);
        }
      }
      if (exited) closePipes();
    };
    options.signal.addEventListener("abort", endGroup, { once: true });
    // The helper could not be started: no such file, or no permission to run it.
    child.once("error", (err) => {
      options.signal.removeEventListener("abort", endGroup);
      reject(err);
    });
    child.once("exit", () => {
      exited = true;
      if (options.signal.aborted) closePipes();
    });
    child.once("close", (code) => {
      options.signal.removeEventListener("abort", endGroup);
      resolve({ code, stdout, stderr });
    });
  });
