import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { checkpointFiles } from "../../src/adapters/checkpoint-file/files.js";
import { EventsWriter } from "../../src/adapters/events-file/writer.js";
import { langGraphEngine } from "../../src/adapters/langgraph/engine.js";
import { plainLoop } from "../../src/adapters/plain-loop/engine.js";
import type { HelperRunner } from "../../src/ports/helper-runner.js";
import type { EngineName, RunCommands, RunnerStage, RunOptions } from "../../src/ports/run-commands.js";
import type { StageFn } from "../../src/ports/stage.js";
import { runCommands, type RunnerParts } from "../../src/runner/commands.js";
import type { RunnerProcess } from "../../src/runner/lock.js";
import { authorFilesOf, openPause, routing } from "../../src/runner/route.js";
import { intakeStage } from "../../src/runner/stages/intake.js";
import { replayStage } from "../../src/runner/stages/replay.js";
import { reportStage } from "../../src/runner/stages/report.js";
import type { SignalName } from "../../src/runner/stop.js";
import { contracting, selfContracted } from "../../src/runner/with-contract.js";
import type { ContractCheck } from "../../src/stages/contract.js";
import { RUNNER_LOCK_FILE } from "../../src/wire/limits.js";
import { passAll } from "./advance-bench.js";
import { HELPERS_DIR } from "./contract.js";
import { copyFixture } from "./run-fixtures.js";
import { standInHelpers, type HelperCall, type HelperReply, type StandIn } from "./stand-in-helpers.js";

/**
 * A subjects root in a temporary place with a runs folder in it, and the runner's commands over the real route, the
 * real wrapper and the three real stage functions, for the tests of the command seam (tasks SR53 and SR55). The
 * helpers are stand-ins that start no process, the Author stage is a stand-in a test sets, the process is made up
 * (its id, which ids are alive, its clock, its signals, its timer), and `sleep` moves the made-up clock and waits on
 * nothing. No helper, no device and no model is started, and nothing outside the temporary folder is read but the
 * contract table and the fixture folders.
 */

export const TABLE = path.join(HELPERS_DIR, "schemas", "stage-contract.json");
export const ROUTING = routing(authorFilesOf(TABLE));

export const OPTIONS = (root: string, over: Partial<RunOptions> = {}): RunOptions => ({ subjectsRoot: root, author: { model: "none" }, ...over });

export class CommandsBench {
  readonly root = fs.mkdtempSync(path.join(os.tmpdir(), "sr-cmd-"));
  readonly subjects = path.join(this.root, "subjects");
  readonly runsDir = path.join(this.subjects, "runs");
  /** A test's prose as a file that is there, outside the subjects root: `start` takes a test only when it names a file. */
  readonly prose = path.join(this.root, "tests", "sample-flow.md");
  clock = Date.parse("2026-12-20T10:11:12Z");
  alive = new Set<number>([4242]);
  said: string[] = [];
  /** The engines asked for, in order. */
  engines: EngineName[] = [];
  /** How often the stages of an advance were built. */
  composed = 0;
  /** Every `sleep` asked for, in milliseconds. */
  slept: number[] = [];
  /** What happens when the made-up clock has moved on by a sleep. */
  onSleep: (() => void) | null = null;
  /** The stand-ins for the helper commands, by name. `preflight` makes the folder, as the helper does. */
  standIns: Partial<Record<string, StandIn>> = {};
  /** What the runner's helper runner was asked, in order. */
  calls: HelperCall[] = [];
  /** The Author stage. Absent: one that throws, for a test that should never reach it. */
  author: StageFn | null = null;
  /** In place of the real check. */
  check: ContractCheck = passAll;
  /** Why the Author flags are refused, for a test of that. */
  refuse: string | null = null;
  private handlers = new Map<SignalName, Set<() => void>>();
  private ticks: Array<() => void> = [];
  private ids = 0;

  constructor() {
    fs.mkdirSync(this.runsDir, { recursive: true });
    fs.mkdirSync(path.dirname(this.prose));
    fs.writeFileSync(this.prose, "Open the editor.\nAdd a gallery block.\n");
  }

  dispose(): void {
    fs.rmSync(this.root, { recursive: true, force: true });
  }

  /** A copy of a fixture folder in the runs folder. Its folder name is its run id. */
  copy(name: string): string {
    return copyFixture(name, this.runsDir);
  }

  process(pid = 4242): RunnerProcess {
    return { pid, alive: (other) => this.alive.has(other), groupAlive: () => false, now: () => this.clock, newId: () => `lock-${pid}-${(this.ids += 1)}`, say: (line) => this.said.push(line) };
  }

  /** The helper runner the commands and the stages get: the stand-ins, with `preflight` added. */
  helpers(): HelperRunner {
    const inner = standInHelpers(Object.fromEntries(Object.entries(this.standIns).filter(([name]) => name !== "preflight")) as Record<string, StandIn>);
    return async (call, signal) => {
      if (call.args[0] !== "preflight") {
        const ran = await inner.run(call, signal);
        this.calls.push(inner.calls.at(-1) as HelperCall);
        return ran;
      }
      const at = call.args.indexOf("--run-id");
      const root = call.args[call.args.indexOf("--subjects-root") + 1] ?? "";
      const runDir = path.join(root, "runs", at === -1 ? "run-unnamed" : (call.args[at + 1] ?? ""));
      const recorded: HelperCall = { name: "preflight", helper: call.helper, args: call.args, capMs: call.capMs, runDir };
      this.calls.push(recorded);
      const stand = this.standIns.preflight;
      const reply: HelperReply = stand !== undefined ? (stand(recorded) ?? {}) : (preflights(runDir), {});
      return { exit: reply.fault !== undefined ? null : (reply.exit ?? 0), stdout: reply.stdout ?? "", stderr: reply.stderr ?? "", ...(reply.fault !== undefined ? { fault: reply.fault } : {}) };
    };
  }

  parts(over: Partial<RunnerParts> = {}): RunnerParts {
    const helpers = this.helpers();
    return {
      route: ROUTING.routeOf,
      openPause,
      engine: async (name) => {
        this.engines.push(name);
        return name === "plain" ? plainLoop() : langGraphEngine();
      },
      stages: (_run, options) => {
        if (this.refuse !== null) return { refused: this.refuse };
        this.composed += 1;
        const { withContract } = contracting({
          check: this.check,
          mode: (runDir) => ROUTING.routeOf(runDir).mode ?? "start",
          openEvents: (run, stage) => new EventsWriter({ runDir: run.runDir, runId: run.runId, stage }),
          openPause,
        });
        const author: StageFn =
          this.author ??
          (async () => {
            throw new Error("the Author stage was not expected to run");
          });
        return {
          intake: withContract("intake", intakeStage({ helpers, subjectsRoot: options.subjectsRoot, alive: (pid) => this.alive.has(pid) })),
          author: selfContracted(author),
          replay: withContract("replay", replayStage({ helpers, subjectsRoot: options.subjectsRoot })),
          report: withContract("report", reportStage({ helpers, subjectsRoot: options.subjectsRoot })),
        } satisfies Record<RunnerStage, StageFn>;
      },
      checkpoints: (run) => checkpointFiles(run),
      helpers,
      process: this.process(),
      stopWatch: {
        signals: {
          on: (name, handler) => {
            const set = this.handlers.get(name) ?? new Set();
            set.add(handler);
            this.handlers.set(name, set);
            return () => set.delete(handler);
          },
        },
        timer: (fire) => {
          this.ticks.push(fire);
          return () => {
            this.ticks = this.ticks.filter((one) => one !== fire);
          };
        },
      },
      sleep: async (ms) => {
        this.slept.push(ms);
        this.clock += ms;
        this.onSleep?.();
      },
      ...over,
    };
  }

  commands(over: Partial<RunnerParts> = {}): RunCommands {
    return runCommands(this.parts(over));
  }

  /** How many handlers are on for a signal now. */
  listening(name: SignalName): number {
    return this.handlers.get(name)?.size ?? 0;
  }

  send(name: SignalName): void {
    for (const handler of [...(this.handlers.get(name) ?? [])]) handler();
  }

  get lockFile(): string {
    return path.join(this.runsDir, RUNNER_LOCK_FILE);
  }

  /** Writes a runner lock, as another runner would hold it. */
  lockedBy(pid: number, runId: string, lockId = `lock-${pid}`): void {
    fs.writeFileSync(this.lockFile, `${JSON.stringify({ schema: 1, lock_id: lockId, pid, run_id: runId, since: "2026-12-20T10:00:00.000Z" })}\n`);
  }

  /** The names of the helper calls, in order. */
  names(): string[] {
    return this.calls.map((call) => call.name);
  }
}

/** `preflight`, as the helper leaves a new run folder: the folder and its preflight file. */
export function preflights(runDir: string): void {
  fs.mkdirSync(runDir, { recursive: true });
  fs.writeFileSync(path.join(runDir, "preflight.json"), `${JSON.stringify({ run_id: path.basename(runDir), run_dir: runDir }, null, 2)}\n`);
}

export async function withCommands<T>(use: (bench: CommandsBench) => Promise<T>): Promise<T> {
  const bench = new CommandsBench();
  try {
    return await use(bench);
  } finally {
    bench.dispose();
  }
}
