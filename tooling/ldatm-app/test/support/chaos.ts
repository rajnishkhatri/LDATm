import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import type { RunnerStage } from "../../src/ports/run-commands.js";
import { DEVICE_EFFECTS, PROCESS_TEST_MS } from "./stand-in-helpers.js";
import { WHOLE_RUN_CLOCK, WholeRun, type Ran } from "./whole-run.js";

/**
 * The test's side of the chaos fixtures (spec ldatm-stage-runner, AC-SR7.7 and DR-SR7; tasks SR60 to SR62): a whole
 * run whose one advance is started in `runner-child.js`, which ends its own process at a named point, and whose every
 * other command is the app's own, in `whole-run-child.js`. So the process that dies is the test's composition, and
 * the process that resumes is the app's.
 *
 * A case is one process that dies and one that resumes, as the plan's risk table asks. To get there without running
 * the run's first commands for every case, the run is taken to each of its states once and a copy of its whole
 * temporary root is kept. A case puts a copy back **in the same place**: the files of a run name their own folder,
 * the test's prose and the seal by absolute path, so a copy somewhere else would not be the same run.
 */

const CHILD = path.join(path.dirname(fileURLToPath(import.meta.url)), "runner-child.js");

/** The states a run is put back to. Each is what the app's own commands and a person leave. */
export const CHAOS_STATES = ["fresh", "served", "approved", "asked", "answered", "done"] as const;
export type ChaosState = (typeof CHAOS_STATES)[number];

/** Where `runner-child.js` ends its process: see that file. */
export interface ChaosPoint {
  at: "returned" | "ended" | "before-write" | "after-checkpoint" | "before-interrupt" | "mid-write";
  after: RunnerStage;
  /** The outcome the stage must have reported. Absent: any. */
  outcome?: "paused" | "done" | "failed";
  /** For `mid-write`: what is left of the write. */
  variant?: "temporary" | "cut";
  /** For `mid-write`: which of the store's files is cut, a checkpoint (`cp`) or its pending writes (`w`). Absent: the first written. */
  file?: "cp" | "w";
}

export interface ChaosPlan {
  chaos?: ChaosPoint;
  /** A test double in place of the engine the command names: `trusting-engine.ts`. */
  engine?: "trusting" | "trusting-asking";
}

/** What a process that was to die left. */
export interface Died {
  /** The signal that ended it: `SIGKILL` when it died at its point. */
  signal: string | null;
  code: number | null;
  stdout: string;
  stderr: string;
  /** The line it wrote to `chaos.jsonl` before it died, or null when it never reached its point. */
  note: (ChaosPoint & { pid: number; where: string; written: string[] }) | null;
}

export class ChaosRun extends WholeRun {
  private readonly kept = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "sr-chaos-")));
  private readonly made = new Set<ChaosState>();

  constructor(engine: "langgraph" | "plain") {
    super(engine);
  }

  override dispose(): void {
    super.dispose();
    fs.rmSync(this.kept, { recursive: true, force: true });
  }

  private flagsOf(): string[] {
    return ["--subjects-root", this.subjects, "--model", "scripted", "--loop", "scripted", "--engine", this.engine ?? "langgraph"];
  }

  /** The arguments of this run's `run start` and `run resume`, as the whole run's own commands write them. */
  argv(command: "start" | "resume"): string[] {
    return command === "start" ? ["run", "start", "--test", this.prose, "--platform", "ios", "--app", this.app, ...this.flagsOf()] : ["run", "resume", "--run-dir", this.runDir, ...this.flagsOf()];
  }

  private keep(state: ChaosState): void {
    fs.cpSync(this.root, path.join(this.kept, state), { recursive: true });
    this.made.add(state);
  }

  /** Takes the run through its first commands once, with the app's own child, and keeps a copy at each state. */
  private prepare(): void {
    if (this.made.size > 0) return;
    const must = (ran: Ran, code: number, what: string): void => {
      if (ran.code !== code) throw new Error(`the chaos run could not be prepared: ${what} ended ${String(ran.code)}, not ${code}: ${ran.stderr}`);
    };
    this.keep("fresh");
    must(this.start(), 5, "start");
    this.keep("served");
    this.personApproves();
    this.keep("approved");
    must(this.resume(), 5, "the resume after the approval");
    this.keep("asked");
    this.personAnswers();
    this.keep("answered");
    must(this.resume(), 0, "the resume after the answer");
    this.keep("done");
  }

  /** The copy kept of the whole root at a state: for a test that needs a file of another state. */
  keptRoot(state: ChaosState): string {
    this.prepare();
    return path.join(this.kept, state);
  }

  /** Puts the run back to a state: everything under its root is replaced by the copy kept of that state. */
  restore(state: ChaosState): void {
    this.prepare();
    for (const name of fs.readdirSync(this.root)) fs.rmSync(path.join(this.root, name), { recursive: true, force: true });
    fs.cpSync(path.join(this.kept, state), this.root, { recursive: true });
  }

  /** The command that advances a run from a state: `run start` on a fresh subjects root, `run resume` after it. */
  advancing(state: ChaosState): "start" | "resume" {
    return state === "fresh" ? "start" : "resume";
  }

  private notes(): Array<NonNullable<Died["note"]>> {
    const file = path.join(this.bench, "chaos.jsonl");
    if (!fs.existsSync(file)) return [];
    return fs.readFileSync(file, "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as NonNullable<Died["note"]>);
  }

  /** One advance in `runner-child.js`, under a plan. With a point in the plan, the process is expected to die there. */
  child(command: "start" | "resume", plan: ChaosPlan): Died {
    const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => ["PATH", "HOME", "TMPDIR", "LANG", "LC_ALL"].includes(name)));
    const before = this.notes().length;
    const ran = spawnSync(process.execPath, [CHILD, this.bench, WHOLE_RUN_CLOCK, JSON.stringify(plan), ...this.argv(command)], { env, encoding: "utf8", timeout: PROCESS_TEST_MS });
    const notes = this.notes();
    return { signal: ran.signal, code: ran.status, stdout: ran.stdout, stderr: ran.stderr, note: notes.length === before + 1 ? (notes.at(-1) ?? null) : null };
  }

  /** How often each device effect of the runner's helpers ran, over every process so far (AC-SR7.7). */
  effects(): Record<string, number> {
    const names = this.names("runner");
    return Object.fromEntries(DEVICE_EFFECTS.map((effect) => [effect, names.filter((name) => name === effect).length]));
  }

  /** How often each of the Author's own steps that must not repeat ran: the ask's form, the device session's rebuild, the seal. */
  authorOnce(): Record<string, number> {
    const names = this.names("author");
    return Object.fromEntries(["ask-open", "resume", "finalize"].map((step) => [step, names.filter((name) => name === step).length]));
  }

  /**
   * The start rows of the events file that no end row of the same stage and segment follows (AC-SR2.6), as
   * `<stage> <segment>`. A process that was killed between the two leaves one.
   */
  openStarts(): string[] {
    const rows = this.rows();
    const key = (row: Record<string, unknown>): string => `${String(row.stage)} ${String(row.segment)}`;
    const ended = new Set(rows.filter((row) => row.type === "stage_ended").map(key));
    return rows.filter((row) => row.type === "stage_started" && !ended.has(key(row))).map(key);
  }
}

/** One run for each engine, made when a test first asks and disposed by the test file's `after`. */
export function chaosRuns(): { of: (engine: "langgraph" | "plain") => ChaosRun; dispose: () => void } {
  const runs = new Map<string, ChaosRun>();
  return {
    of(engine) {
      let run = runs.get(engine);
      if (run === undefined) runs.set(engine, (run = new ChaosRun(engine)));
      return run;
    },
    dispose() {
      for (const run of runs.values()) run.dispose();
      runs.clear();
    },
  };
}
