/**
 * Spec ldatm-stage-runner §8 (AC-SR5.1, AC-SR5.10). How a stage function runs one Python helper command: an argument
 * list, never a shell, with a time cap. Types only. A test hands a stand-in that writes fixture files and starts no
 * process.
 */

/**
 * `exit` is null when the helper never exited by itself. `fault` says why there is no trustworthy exit: the helper
 * couldn't be started, it passed its cap, or the stage's signal aborted it.
 */
export type HelperRunner = (
  call: { helper: string; args: string[]; capMs: number },
  signal: AbortSignal,
) => Promise<{ exit: number | null; stdout: string; stderr: string; fault?: "spawn" | "timeout" | "aborted" }>;
