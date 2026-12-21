import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { checkpointFiles } from "../../src/adapters/checkpoint-file/files.js";
import type { CheckpointFiles } from "../../src/ports/checkpoint.js";
import type { EngineEnding, Route, StageEngine } from "../../src/ports/engine.js";
import type { PauseKind, RunnerStage } from "../../src/ports/run-commands.js";
import type { StageFn } from "../../src/ports/stage.js";
import { CHECKPOINT_FOLDER, ENGINE_MAX_STEPS } from "../../src/wire/limits.js";

/**
 * A small scripted run for an engine's own tests (tasks SR44 to SR46). Where the shared engine suite holds an engine
 * to the app's real routing and stage functions with a store in memory, this is the other half: a route and stages
 * that are a few lines each, so a test can set up exactly one thing, and the real checkpoint files in a temporary
 * folder that stands in for a run folder. No helper, no device, no model.
 *
 * What stands in for the run folder's files is the world's own fields: `todo` is the stages still to run, and `open`
 * is the pause the files show. A stage with an ask in `asks` opens it when it is first called and reports `paused`
 * for as long as nobody has answered. After `answer()` the pause is still open in the files, as an answered ask is:
 * the stage closes it when it is called again, and goes on. A test that wants a pause closed with no stage call, as
 * an approval or a hand on the folder does it, sets `open` to null itself.
 */

export type OpenPause = { stage: RunnerStage; kind: PauseKind; id: string };

export class World {
  readonly run: { runId: string; runDir: string };
  readonly store: CheckpointFiles;
  readonly signal = new AbortController().signal;
  todo: RunnerStage[];
  open: OpenPause | null = null;
  private answered = false;
  /** The asks each stage still has to open, in order. */
  asks: Partial<Record<RunnerStage, { kind: PauseKind; id: string }[]>> = {};
  /** When set, the route says blocked with this reason. */
  blocked: string | null = null;
  /** The stages called in the advance that ran last. */
  calls: RunnerStage[] = [];
  /** How often the route was asked in the advance that ran last. */
  asked = 0;
  /** In place of the scripted stage of that name. */
  stages: Partial<Record<RunnerStage, StageFn>> = {};
  /** In place of the scripted route. */
  route: (() => Route) | null = null;

  constructor(todo: RunnerStage[], runId = "run-1") {
    this.todo = todo;
    this.run = { runId, runDir: fs.mkdtempSync(path.join(os.tmpdir(), "sr-world-")) };
    this.store = checkpointFiles(this.run);
  }

  /** A person answers the open pause. It stays open in the files until its stage is called again. */
  answer(): void {
    this.answered = true;
  }

  private scripted(stage: RunnerStage): StageFn {
    return async () => {
      if (this.open !== null && this.open.stage === stage) {
        if (!this.answered) return { stage, outcome: "paused", pause: { kind: this.open.kind, id: this.open.id } };
        this.open = null;
        this.answered = false;
      }
      const ask = this.asks[stage]?.shift();
      if (ask !== undefined) {
        this.open = { stage, ...ask };
        return { stage, outcome: "paused", pause: ask };
      }
      if (this.todo[0] === stage) this.todo.shift();
      return { stage, outcome: "done" };
    };
  }

  async advance(engine: StageEngine, maxSteps: number = ENGINE_MAX_STEPS): Promise<EngineEnding> {
    this.calls = [];
    this.asked = 0;
    const recorded = (stage: RunnerStage): StageFn => async (run, signal) => {
      this.calls.push(stage);
      if (this.calls.length > 40) throw new Error("more than 40 stage calls in one advance");
      return (this.stages[stage] ?? this.scripted(stage))(run, signal);
    };
    return engine.advance({
      run: this.run,
      stages: { intake: recorded("intake"), author: recorded("author"), replay: recorded("replay"), report: recorded("report") },
      route: () => {
        this.asked += 1;
        if (this.asked > 200) throw new Error("the route was asked more than 200 times in one advance");
        if (this.route !== null) return this.route();
        if (this.blocked !== null) return { next: "blocked", why: this.blocked };
        const next = this.todo[0];
        return next === undefined ? { next: "done" } : { next, mode: this.open === null ? "start" : "resume" };
      },
      openPause: () => this.open,
      checkpoints: this.store,
      signal: this.signal,
      maxSteps,
    });
  }

  get folder(): string {
    return path.join(this.run.runDir, CHECKPOINT_FOLDER);
  }

  /** The checkpoint's files, by name, each parsed. An empty object when there is no folder. */
  files(): Record<string, unknown> {
    if (!fs.existsSync(this.folder)) return {};
    return Object.fromEntries(fs.readdirSync(this.folder).sort().map((name) => [name, JSON.parse(fs.readFileSync(path.join(this.folder, name), "utf8")) as unknown]));
  }

  /** The newest checkpoint file's name: a checkpoint id is ordered by time. */
  newest(): string {
    const name = fs.readdirSync(this.folder).filter((item) => item.startsWith("cp-")).sort().at(-1);
    if (name === undefined) throw new Error("no checkpoint file");
    return name;
  }
}

export const pausedAt = (ending: EngineEnding): unknown => (ending.kind === "paused" ? { stage: ending.pointer.stage, pause: ending.pointer.pause } : ending);
