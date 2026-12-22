import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { CHECKPOINT_FOLDER, RUNNER_LOCK_FILE, RUNNER_STOP_FILE } from "../../src/wire/limits.js";
import { EVENTS_FILE } from "../../src/wire/events.js";
import { fixtureDir } from "./run-fixtures.js";
import { PROCESS_TEST_MS } from "./stand-in-helpers.js";

/**
 * A whole run of the stage runner over separate processes, for the whole-run test (task SR56) and for the tests that
 * build on its run (the chaos fixtures and the viewer's and the tally's cases of wave 6). Each command is one process
 * of `whole-run-child.js`, which says what in it is the app's own and what is a stand-in. Here is the other side: the
 * made-up subjects root in a temporary folder, what a person does between two commands, and what the processes left.
 *
 * Nothing here is a run folder of the subjects workspace, and nothing here reads one.
 */

const CHILD = path.join(path.dirname(fileURLToPath(import.meta.url)), "whole-run-child.js");

/** The clock every process of one whole run is handed, so the run's id is the same every time. */
export const WHOLE_RUN_CLOCK = "2026-12-20T10:11:12.000Z";
export const WHOLE_RUN_ID = "run-20261220-101112";

/**
 * What a process inherits of this one's environment, and nothing else: enough to find the interpreter the contract
 * checker runs under and a temporary folder. So no key reaches it, by which a stray model call could spend, and no
 * tracing variable, which would hide whether the process set one itself (AC-SR12.7).
 */
const INHERITED: readonly string[] = ["PATH", "HOME", "TMPDIR", "LANG", "LC_ALL"];

export interface Ran {
  /** The process's exit code. */
  code: number | null;
  /** Standard output, line by line. A command prints one line. */
  lines: string[];
  /** The one JSON line, parsed; null when standard output is not one JSON line. */
  result: Record<string, unknown> | null;
  stderr: string;
  /** What the process wrote about itself as it ended. */
  child: { pid: number; exit: number; tracing: Record<string, string | null> } | null;
}

export interface CountedCall {
  pid: number;
  side: "runner" | "author";
  name: string;
  /** A runner's call only: the helper as the call named it, and its whole argument list. */
  helper?: string;
  args?: string[];
}

/**
 * JSON as the intake helper writes it for the approval hash: keys in order, no space. It holds for what an intake of
 * these tests has in its approved part: text in ASCII, whole numbers, true, false and null. A fraction or a letter
 * outside ASCII would be written another way by the helper, and `approvedHash` is checked against a folder the helper's
 * own hash was written for.
 */
function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (typeof value === "object" && value !== null) {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record).sort().map((key) => `${JSON.stringify(key)}:${canonical(record[key])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

/** The hash of an intake's approved fields, as the intake helper's `approved_intake_sha256` computes it. */
export function approvedHash(intake: Record<string, unknown>): string {
  const approved: Record<string, unknown> = Object.fromEntries(Object.entries(intake).filter(([key]) => !["provision", "finished_at", "duration_s"].includes(key)));
  if (typeof approved.target === "object" && approved.target !== null && !Array.isArray(approved.target)) {
    approved.target = Object.fromEntries(Object.entries(approved.target).filter(([key]) => !["build", "login_profile"].includes(key)));
  }
  return createHash("sha256").update(canonical(approved), "utf8").digest("hex");
}

export class WholeRun {
  readonly root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "sr-whole-")));
  readonly subjects = path.join(this.root, "subjects");
  readonly runsDir = path.join(this.subjects, "runs");
  readonly bench = path.join(this.root, "bench");
  readonly prose = path.join(this.subjects, "tests", "sample-flow.md");
  readonly app = path.join(this.subjects, "binaries", "ios", "Sample.app");
  readonly runDir = path.join(this.runsDir, WHOLE_RUN_ID);

  /** `engine`: the engine the commands name; absent, they name none and the default runs. */
  constructor(readonly engine?: string) {
    fs.mkdirSync(this.runsDir, { recursive: true });
    fs.mkdirSync(this.bench);
    fs.mkdirSync(this.app, { recursive: true });
    fs.mkdirSync(path.dirname(this.prose), { recursive: true });
    fs.writeFileSync(this.prose, "Open the editor.\nAdd a gallery block.\n");
    // The Author's gate reads this list: the app's folder is under it.
    fs.writeFileSync(path.join(this.root, "allowlist.txt"), "binaries/ios/\n");
  }

  dispose(): void {
    fs.rmSync(this.root, { recursive: true, force: true });
  }

  /** One command in a process of its own. */
  command(argv: readonly string[]): Ran {
    const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => INHERITED.includes(name)));
    const before = this.children().length;
    const ran = spawnSync(process.execPath, [CHILD, this.bench, WHOLE_RUN_CLOCK, ...argv], { env, encoding: "utf8", timeout: PROCESS_TEST_MS });
    const lines = ran.stdout.split("\n").filter((line) => line !== "");
    let result: Record<string, unknown> | null = null;
    if (lines.length === 1) {
      try {
        const parsed = JSON.parse(lines[0] ?? "") as unknown;
        if (typeof parsed === "object" && parsed !== null && !Array.isArray(parsed)) result = parsed as Record<string, unknown>;
      } catch {
        result = null;
      }
    }
    const children = this.children();
    return { code: ran.status, lines, result, stderr: ran.stderr, child: children.length === before + 1 ? (children.at(-1) ?? null) : null };
  }

  private flags(): string[] {
    return ["--subjects-root", this.subjects, "--model", "scripted", "--loop", "scripted", ...(this.engine !== undefined ? ["--engine", this.engine] : [])];
  }

  start(): Ran {
    return this.command(["run", "start", "--test", this.prose, "--platform", "ios", "--app", this.app, ...this.flags()]);
  }

  resume(): Ran {
    return this.command(["run", "resume", "--run-dir", this.runDir, ...this.flags()]);
  }

  status(): Ran {
    return this.command(["run", "status", "--run-dir", this.runDir]);
  }

  stop(): Ran {
    return this.command(["run", "stop", "--run-dir", this.runDir]);
  }

  private jsonl<T>(file: string): T[] {
    const at = path.join(this.bench, file);
    if (!fs.existsSync(at)) return [];
    return fs.readFileSync(at, "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as T);
  }

  /** Every helper call of every process so far, in order: the counting stand-in. */
  calls(): CountedCall[] {
    return this.jsonl<CountedCall>("calls.jsonl");
  }

  /** The calls' names on one side, in order. The Author gate's schema check of the intake is a read, and is left out. */
  names(side: "runner" | "author"): string[] {
    return this.calls().filter((call) => call.side === side && !(side === "author" && call.name === "schema_check")).map((call) => call.name);
  }

  children(): Array<{ pid: number; exit: number; tracing: Record<string, string | null> }> {
    return this.jsonl("children.jsonl");
  }

  /**
   * The person approves the intake form: the helper leaves the intake, not provisioned yet, with the approval bound
   * to the served token, and the hash of its approved fields. The intake is the fixture folder's, with the run's own
   * id and with the test and the app under this subjects root, where the Author's gate looks for them.
   */
  personApproves(): void {
    const from = fixtureDir("ios-03a-provision-pending");
    const intake = JSON.parse(fs.readFileSync(path.join(from, "intake.json"), "utf8")) as Record<string, unknown>;
    intake.run_id = WHOLE_RUN_ID;
    intake.test_source = { ...(intake.test_source as Record<string, unknown>), path: this.prose };
    intake.target = { ...(intake.target as Record<string, unknown>), app_path: this.app };
    fs.copyFileSync(path.join(from, "glance-csrf.token"), path.join(this.runDir, "glance-csrf.token"));
    fs.writeFileSync(path.join(this.runDir, "intake.json"), `${JSON.stringify(intake, null, 2)}\n`);
    fs.writeFileSync(path.join(this.runDir, "intake-approved.sha256"), `${approvedHash(intake)}\n`);
  }

  /** The person answers the Author's ask through its form: the form helper leaves the answer file. */
  personAnswers(id = "ask-0001"): void {
    fs.writeFileSync(path.join(this.runDir, "asks", `${id}.answer.json`), `${JSON.stringify({ id, choice: "made-up" })}\n`);
  }

  /** Every row of the run's events file, parsed, in the file's order. */
  rows(): Array<Record<string, unknown>> {
    const file = path.join(this.runDir, EVENTS_FILE);
    if (!fs.existsSync(file)) return [];
    return fs.readFileSync(file, "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as Record<string, unknown>);
  }

  get lockFile(): string {
    return path.join(this.runsDir, RUNNER_LOCK_FILE);
  }

  /** The stop request's file, which is in the run folder (DR-SR6). */
  get stopFile(): string {
    return path.join(this.runDir, RUNNER_STOP_FILE);
  }

  get checkpointFolder(): string {
    return path.join(this.runDir, CHECKPOINT_FOLDER);
  }
}

/** The four row types the stage runner and the Author stage write for a stage itself (AC-SR9.2). */
export const STAGE_ROW_TYPES: readonly string[] = ["stage_started", "stage_ended", "paused", "resumed"];

/**
 * The stage rows of an events file as the golden file holds them (AC-SR9.5): every field of each row, with the times
 * and the order numbers set aside. A time is `at` and a stage's `ms`; an order number is `seq`.
 */
export function stageRows(rows: ReadonlyArray<Record<string, unknown>>): Array<Record<string, unknown>> {
  return rows
    .filter((row) => STAGE_ROW_TYPES.includes(String(row.type)))
    .map((row) => ({ ...row, seq: "<seq>", at: "<at>", ...("ms" in row ? { ms: "<ms>" } : {}) }));
}

export async function withWholeRun<T>(engine: string | undefined, use: (run: WholeRun) => Promise<T> | T): Promise<T> {
  const run = new WholeRun(engine);
  try {
    return await use(run);
  } finally {
    run.dispose();
  }
}
