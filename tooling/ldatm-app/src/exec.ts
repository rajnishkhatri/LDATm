import { execFile as execFileCb } from "node:child_process";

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
