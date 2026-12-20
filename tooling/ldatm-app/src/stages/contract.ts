import { execFile } from "node:child_process";
import path from "node:path";

import type { StageName } from "../wire/events.js";
import type { Outcome } from "../wire/reasons.js";
import { CHECK_TIMEOUT_MS } from "../wire/limits.js";

/** The checker's answer (plan §3.2). */
export interface ContractAnswer {
  stage: string;
  side: "entry" | "exit";
  state: string;
  blocked: string[];
  warned: string[];
  not_checked: string[];
}

/** An answer, or a checker that couldn't be used: it didn't start, didn't end in time, or printed something else. */
export type CheckResult = { kind: "answer"; answer: ContractAnswer } | { kind: "unavailable"; why: string };

export interface CheckRequest {
  /** The stage the check is about (spec ldatm-stage-runner, AC-SR2.9). A request that names none asks about the Author stage. */
  stage?: StageName;
  side: "entry" | "exit";
  runDir: string;
  mode: "start" | "resume";
  claimed?: Outcome;
  ledger?: string;
}

export type ContractCheck = (request: CheckRequest) => Promise<CheckResult>;

export type CheckExec = (
  file: string,
  args: readonly string[],
  options: { shell: false; signal: AbortSignal },
) => Promise<{ code: number; stdout: string }>;

/**
 * A stage's contract check (ADR 0029, AC-AP6.3, AC-AP6.6): `stage_contract.py check <stage> <side>`, spawned with no
 * shell and a time limit. Its exit 0 or 2 with its one JSON object is an answer; anything else is unavailable. The
 * stage is the request's own (spec ldatm-stage-runner, AC-SR2.9), and the Author stage when the request names none.
 */
export function contractCheck(input: {
  python: readonly string[];
  helpersDir: string;
  exec?: CheckExec;
  timeoutMs?: number;
}): ContractCheck {
  const exec = input.exec ?? spawnNoShell;
  const limit = input.timeoutMs ?? CHECK_TIMEOUT_MS;
  const script = path.join(input.helpersDir, "stage_contract.py");
  return async (request) => {
    const [file, ...head] = input.python;
    if (file === undefined) return { kind: "unavailable", why: "no python command" };
    const stage = request.stage ?? "author";
    const args = [...head, script, "check", stage, request.side, "--run-dir", request.runDir, "--mode", request.mode];
    if (request.claimed !== undefined) args.push("--claimed", request.claimed);
    if (request.ledger !== undefined) args.push("--ledger", request.ledger);
    const abort = new AbortController();
    let timer: NodeJS.Timeout | undefined;
    const late = new Promise<CheckResult>((resolve) => {
      timer = setTimeout(() => {
        abort.abort();
        resolve({ kind: "unavailable", why: `no answer within ${limit} ms` });
      }, limit);
    });
    const ran = exec(file, args, { shell: false, signal: abort.signal }).then(
      (out): CheckResult => readAnswer(out.code, out.stdout, request.side, stage),
      (err: unknown): CheckResult => ({ kind: "unavailable", why: `did not run: ${err instanceof Error ? err.message : String(err)}` }),
    );
    try {
      return await Promise.race([ran, late]);
    } finally {
      clearTimeout(timer);
    }
  };
}

/** Exit 0 or 2 and one answer object for this stage and side; anything else is unavailable. Pure. */
export function readAnswer(code: number, stdout: string, side: "entry" | "exit", stage: StageName = "author"): CheckResult {
  if (code !== 0 && code !== 2) return { kind: "unavailable", why: `exit ${code}` };
  let parsed: unknown;
  try {
    parsed = JSON.parse(stdout);
  } catch {
    return { kind: "unavailable", why: "the output is not JSON" };
  }
  const answer = parsed as Partial<ContractAnswer> | null;
  const ids = (value: unknown) => Array.isArray(value) && value.every((item) => typeof item === "string");
  if (
    typeof answer !== "object" || answer === null || Array.isArray(answer) || answer.stage !== stage || answer.side !== side ||
    typeof answer.state !== "string" || !ids(answer.blocked) || !ids(answer.warned) || !ids(answer.not_checked)
  ) {
    return { kind: "unavailable", why: "the output is not the checker's answer" };
  }
  if ((code === 2) !== (answer.blocked as string[]).length > 0) return { kind: "unavailable", why: `exit ${code} disagrees with the answer` };
  return { kind: "answer", answer: answer as ContractAnswer };
}

const spawnNoShell: CheckExec = (file, args, options) =>
  new Promise((resolve, reject) => {
    execFile(file, args, { shell: false, signal: options.signal, encoding: "utf8", maxBuffer: 1024 * 1024 }, (err, stdout) => {
      const code = err && typeof (err as { code?: unknown }).code === "number" ? (err as { code: number }).code : err ? undefined : 0;
      if (code === undefined) reject(err ?? new Error("the checker did not run"));
      else resolve({ code, stdout });
    });
  });
