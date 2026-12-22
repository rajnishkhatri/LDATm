import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { checkpointFiles } from "../../src/adapters/checkpoint-file/files.js";
import { EventsWriter } from "../../src/adapters/events-file/writer.js";
import { plainLoop } from "../../src/adapters/plain-loop/engine.js";
import type { Route, StageEngine } from "../../src/ports/engine.js";
import type { EngineName, PauseKind, RunnerStage, RunResult } from "../../src/ports/run-commands.js";
import type { StageFn, StageOutcome } from "../../src/ports/stage.js";
import { advance, type AdvanceInput } from "../../src/runner/advance.js";
import type { RunnerProcess } from "../../src/runner/lock.js";
import type { SignalName, SignalSource } from "../../src/runner/stop.js";
import { contracting } from "../../src/runner/with-contract.js";
import type { ContractCheck } from "../../src/stages/contract.js";
import { EVENTS_FILE } from "../../src/wire/events.js";
import { RUNNER_LOCK_FILE, RUNNER_STOP_FILE } from "../../src/wire/limits.js";

/**
 * One run folder inside a runs folder, in a temporary place, for the tests of the advance, the lock and the stop
 * (tasks SR50 to SR52). The route and the stages are a few lines each, as in `engine-world.ts`: `todo` is the stages
 * still to run and `open` is the pause the files show. Every stage goes through the real wrapper and the real events
 * writer, over a check that passes everything. The process is handed in: a made-up process id, a list of the ids that
 * are alive, a clock that only moves when a test moves it, a timer that fires when a test says so, and signals a
 * test sends. No helper, no device, no model.
 */

export type OpenPause = { stage: RunnerStage; kind: PauseKind; id: string };

/** A check that blocks and warns nothing, about whichever stage it is asked. */
export const passAll: ContractCheck = async (request) => ({ kind: "answer", answer: { stage: request.stage ?? "author", side: request.side, state: "none", blocked: [], warned: [], not_checked: [] } });

export const STAGES: readonly RunnerStage[] = ["intake", "author", "replay", "report"];

/** What a stage body is handed besides the run and the signal: the bench, so it can move the world on. */
export type Body = (run: { runId: string; runDir: string }, signal: AbortSignal) => Promise<StageOutcome>;

export class Bench {
  readonly root = fs.mkdtempSync(path.join(os.tmpdir(), "sr-adv-"));
  readonly runsDir = path.join(this.root, "runs");
  readonly run: { runId: string; runDir: string };
  todo: RunnerStage[];
  open: OpenPause | null = null;
  blocked: string | null = null;
  /** The stage bodies called, in order, over every advance. */
  calls: RunnerStage[] = [];
  /** What the runner said on its error stream. */
  said: string[] = [];
  /** In place of the scripted body of a stage. */
  bodies: Partial<Record<RunnerStage, Body>> = {};
  /** In place of the scripted route. */
  route: ((runDir: string) => Route) | null = null;
  /** The process ids that are alive. This process's own made-up id is one of them. */
  alive = new Set<number>([4242]);
  /** The process groups that still have a process: a helper a dead runner started (AC-SR7.10). */
  groups = new Set<number>();
  clock = Date.parse("2026-12-20T10:00:00Z");
  /** The stop poll's waiting ticks. */
  private ticks: Array<() => void> = [];
  private handlers = new Map<SignalName, Set<() => void>>();
  private ids = 0;

  constructor(todo: RunnerStage[], runId = "run-1") {
    this.todo = todo;
    this.run = { runId, runDir: path.join(this.runsDir, runId) };
    fs.mkdirSync(this.run.runDir, { recursive: true });
  }

  dispose(): void {
    fs.rmSync(this.root, { recursive: true, force: true });
  }

  private scripted(stage: RunnerStage): Body {
    return async () => {
      if (this.todo[0] === stage) this.todo.shift();
      return { stage, outcome: "done" };
    };
  }

  /** The four stage functions, each through the real wrapper. `mode` is the scripted route's. */
  wrapped(): Record<RunnerStage, StageFn> {
    const { withContract } = contracting({
      check: passAll,
      mode: (runDir) => this.routeOf(runDir).mode ?? "start",
      openEvents: (run, stage) => new EventsWriter({ runDir: run.runDir, runId: run.runId, stage }),
      openPause: () => this.open,
    });
    const one = (stage: RunnerStage): StageFn =>
      withContract(stage, async (run, signal) => {
        this.calls.push(stage);
        if (this.calls.length > 40) throw new Error("more than 40 stage calls");
        return (this.bodies[stage] ?? this.scripted(stage))(run, signal);
      });
    return { intake: one("intake"), author: one("author"), replay: one("replay"), report: one("report") };
  }

  routeOf(runDir: string): Route {
    if (this.route !== null) return this.route(runDir);
    if (this.blocked !== null) return { next: "blocked", why: this.blocked };
    const next = this.todo[0];
    return next === undefined ? { next: "done" } : { next, mode: this.open === null ? "start" : "resume" };
  }

  process(pid = 4242): RunnerProcess {
    return {
      pid,
      alive: (other) => this.alive.has(other),
      groupAlive: (pgid) => this.groups.has(pgid),
      now: () => this.clock,
      newId: () => `lock-${pid}-${(this.ids += 1)}`,
      say: (line) => this.said.push(line),
    };
  }

  signals(): SignalSource {
    return {
      on: (name, handler) => {
        const set = this.handlers.get(name) ?? new Set();
        set.add(handler);
        this.handlers.set(name, set);
        return () => set.delete(handler);
      },
    };
  }

  /** The signal handlers the runner has in place now. */
  listening(): number {
    return [...this.handlers.values()].reduce((sum, set) => sum + set.size, 0);
  }

  /** The process gets a signal. */
  send(name: SignalName): void {
    for (const handler of [...(this.handlers.get(name) ?? [])]) handler();
  }

  /** The stop poll's timer fires once. Returns how many polls were waiting. */
  tick(): number {
    const due = this.ticks;
    this.ticks = [];
    for (const fire of due) fire();
    return due.length;
  }

  /** The polls waiting on the timer now. */
  polling(): number {
    return this.ticks.length;
  }

  input(over: Partial<AdvanceInput> = {}, engine: { name: EngineName; engine: StageEngine } = { name: "plain", engine: plainLoop() }): AdvanceInput {
    return {
      run: this.run,
      engine,
      stages: this.wrapped(),
      route: (runDir) => this.routeOf(runDir),
      openPause: () => this.open,
      checkpoints: checkpointFiles(this.run),
      process: this.process(),
      stopWatch: {
        signals: this.signals(),
        timer: (fire) => {
          this.ticks.push(fire);
          return () => {
            this.ticks = this.ticks.filter((one) => one !== fire);
          };
        },
      },
      ...over,
    };
  }

  advance(over: Partial<AdvanceInput> = {}, engine?: { name: EngineName; engine: StageEngine }): Promise<RunResult> {
    return advance(this.input(over, engine));
  }

  get lockFile(): string {
    return path.join(this.runsDir, RUNNER_LOCK_FILE);
  }

  get stopFile(): string {
    return path.join(this.run.runDir, RUNNER_STOP_FILE);
  }

  /** The runner lock as the file holds it, or null. */
  lock(): Record<string, unknown> | null {
    return fs.existsSync(this.lockFile) ? (JSON.parse(fs.readFileSync(this.lockFile, "utf8")) as Record<string, unknown>) : null;
  }

  /** The stage rows of the run, one line each: stage, type, mode or outcome, reason, class. */
  rows(): string[] {
    return stageRows(this.run.runDir);
  }
}

/** The stage rows of a run folder, one line each. */
export function stageRows(runDir: string): string[] {
  const file = path.join(runDir, EVENTS_FILE);
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, "utf8").split("\n").filter((text) => text !== "").map((text) => {
    const row = JSON.parse(text) as Record<string, unknown>;
    return [row.stage, row.type, row.mode, row.kind, row.outcome, row.reason, row.class].filter((part) => part !== undefined).join(" ");
  });
}

/** Every entry under a folder with its size and the time it was last changed, so a test can see nothing was touched. */
export function listing(dir: string): string[] {
  const out: string[] = [];
  const walk = (at: string): void => {
    for (const entry of fs.readdirSync(at, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(at, entry.name);
      const stat = fs.lstatSync(full);
      out.push(`${path.relative(dir, full)} ${entry.isDirectory() ? "dir" : stat.size} ${stat.mtimeMs}`);
      if (entry.isDirectory()) walk(full);
    }
  };
  walk(dir);
  return out;
}

export async function withBench<T>(todo: RunnerStage[], use: (bench: Bench) => Promise<T>): Promise<T> {
  const bench = new Bench(todo);
  try {
    return await use(bench);
  } finally {
    bench.dispose();
  }
}
