import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";

import { EventsWriter } from "../../src/adapters/events-file/writer.js";
import type { CheckpointFiles } from "../../src/ports/checkpoint.js";
import type { EngineEnding, StageEngine } from "../../src/ports/engine.js";
import type { RunnerStage } from "../../src/ports/run-commands.js";
import type { StageFn, StageOutcome } from "../../src/ports/stage.js";
import { authorFilesOf, openPause, routing } from "../../src/runner/route.js";
import { intakeStage } from "../../src/runner/stages/intake.js";
import { replayStage } from "../../src/runner/stages/replay.js";
import { reportStage } from "../../src/runner/stages/report.js";
import { contracting } from "../../src/runner/with-contract.js";
import type { ContractCheck } from "../../src/stages/contract.js";
import { EVENTS_FILE } from "../../src/wire/events.js";
import { ENGINE_MAX_STEPS } from "../../src/wire/limits.js";
import { HELPERS_DIR } from "./contract.js";
import { copyFixture, fixtureDir } from "./run-fixtures.js";
import { approves, provisions, standInHelpers, type StandIn, type StandIns } from "./stand-in-helpers.js";

/**
 * The shared engine suite (spec ldatm-stage-runner, AC-SR12.4 and FF-31.13; task SR37): one function that takes an
 * engine behind the `StageEngine` port and returns what is wrong, an empty list when nothing is. Every engine is held
 * to the same fixture runs, with the same stage calls, the same rows and the same endings. It was written before
 * either engine passed it, on the port's three steps:
 *
 * 1. Ask the route. `done` ends the advance done; `blocked` ends it blocked.
 * 2. If the stage named has already run in this advance, end with its outcome (AC-SR12.2).
 * 3. Run the stage. `paused` ends the advance paused. Anything else goes back to step 1.
 *
 * What is real and what is a stand-in. The routing function, the wrapper, the events writer and the intake, replay
 * and report stage functions are the app's own. The helpers are stand-ins that start no process and write what the
 * real helpers leave. The Author stage is a stand-in that writes the Author's files. The contract check passes
 * everything: the checker's own rules are held elsewhere, and the suite is about the stepping. No Python, no device,
 * no model and no key.
 *
 * A step is one stage run, so a bound of two lets two stages run (AC-SR7.8).
 *
 * The suite makes a new engine for every advance, as a new process would, and hands each advance of one run the same
 * checkpoint store, which stands in for that run's checkpoint files. A run is taken through its pauses over several
 * advances, with what a person does between them written into the folder by the suite.
 */

export interface EngineUnderTest {
  /** A new engine, as a new process builds one. Called once for every advance. */
  make: () => StageEngine | Promise<StageEngine>;
  /**
   * Whether the engine keeps a checkpoint. One that keeps none must write nothing to the store it is handed
   * (AC-SR12.5). One that keeps one may write there; what it writes is held by that engine's own tests (AC-SR4).
   */
  keepsCheckpoint: boolean;
}

/** The cases, each run once for each platform's fixture folders. */
export const ENGINE_CASES: readonly string[] = [
  "a run with two pauses",
  "a failed intake",
  "a failed Author stage",
  "a blocked folder",
  "a bound of two steps",
  "a done stage named again",
];

const PLATFORMS = ["ios", "android"] as const;
type Platform = (typeof PLATFORMS)[number];

const ROOT = "/subjects";
/** A form a fixture serves is taken as live (task SR73). */
const FORM_LIVE = (): boolean => true;
/** The routing function over the contract table's own list of the Author's files, as the composition root builds it. */
const ROUTING = routing(authorFilesOf(path.join(HELPERS_DIR, "schemas", "stage-contract.json")));

/** A check that blocks and warns nothing, about whichever stage it is asked. */
const passAll: ContractCheck = async (request) => ({ kind: "answer", answer: { stage: request.stage ?? "author", side: request.side, state: "none", blocked: [], warned: [], not_checked: [] } });

/** A checkpoint store in memory, shaped as the port: what one run folder's checkpoint files would hold. */
export class MemoryCheckpoints implements CheckpointFiles {
  private readonly held = new Map<string, string>();
  /** How many writes the store was handed. */
  writes = 0;

  read(name: string): unknown | undefined {
    const text = this.held.get(name);
    return text === undefined ? undefined : (JSON.parse(text) as unknown);
  }

  write(name: string, value: unknown): void {
    this.writes += 1;
    this.held.set(name, JSON.stringify(value));
  }

  names(): string[] {
    return [...this.held.keys()].sort();
  }

  discard(): void {
    this.held.clear();
  }
}

/** What the stand-in Author stage does when it is called. */
type AuthorPlan = "asks" | "authors" | "fails";

function copyFrom(fixture: string, names: readonly string[], runDir: string): void {
  for (const name of names) fs.copyFileSync(path.join(fixtureDir(fixture), name), path.join(runDir, name));
}

/**
 * A stand-in Author stage that leaves the files the real one leaves. `asks`: the first call opens an ask and pauses,
 * and a later call pauses again until `answered` is set, then authors. `authors`: a script and an authored state.
 * `fails`: a failed state, as a device lost in the middle leaves it.
 */
function authorStandIn(platform: Platform, plan: AuthorPlan, person: { answered: boolean }): StageFn {
  return async (run) => {
    const pauseFile = path.join(run.runDir, "pause-state.json");
    if (plan === "fails") {
      copyFrom(`${platform}-09-author-failed`, ["author-meta.json"], run.runDir);
      return { stage: "author", outcome: "failed", reason: "device_lost", class: "infra", checks: [] };
    }
    if (plan === "asks" && !fs.existsSync(pauseFile) && !fs.existsSync(path.join(run.runDir, "author-meta.json"))) {
      copyFrom(`${platform}-06-ask-open`, ["author-meta.json", "pause-state.json"], run.runDir);
      return { stage: "author", outcome: "paused", pause: { kind: "ask", id: "ask-1" } };
    }
    if (plan === "asks" && !person.answered) return { stage: "author", outcome: "paused", pause: { kind: "ask", id: "ask-1" } };
    fs.rmSync(pauseFile, { force: true });
    copyFrom(`${platform}-08-authored`, ["author-meta.json", "author-ir.json", "flow.py"], run.runDir);
    return { stage: "author", outcome: "done" };
  };
}

interface BenchOptions {
  platform: Platform;
  fixture: string;
  author?: AuthorPlan;
  helpers?: Partial<Record<string, StandIn>>;
  /** A stage function used in place of the app's own, unwrapped by the bench and wrapped like the others. */
  stages?: Partial<Record<RunnerStage, StageFn>>;
}

/** One run folder, its stand-ins, and everything the engine did to it. */
class Bench {
  readonly run: { runId: string; runDir: string };
  readonly helpers: StandIns;
  readonly store = new MemoryCheckpoints();
  readonly person = { answered: false };
  /** The stages the engine called, in order, in the advance that ran last. */
  calls: RunnerStage[] = [];
  /** What a stage call was handed that it should not have been. */
  readonly misuse: string[] = [];
  private readonly stages: Record<RunnerStage, StageFn>;
  private readonly signal = new AbortController().signal;
  private routed = 0;

  constructor(private readonly engine: EngineUnderTest, dir: string, options: BenchOptions) {
    const name = `${options.platform}-${options.fixture}`;
    this.run = { runId: name, runDir: copyFixture(name, dir) };
    this.helpers = standInHelpers(options.helpers);
    const own: Record<RunnerStage, StageFn> = {
      intake: intakeStage({ helpers: this.helpers.run, subjectsRoot: ROOT, alive: FORM_LIVE }),
      author: authorStandIn(options.platform, options.author ?? "authors", this.person),
      replay: replayStage({ helpers: this.helpers.run, subjectsRoot: ROOT }),
      report: reportStage({ helpers: this.helpers.run, subjectsRoot: ROOT }),
      ...options.stages,
    };
    const { withContract } = contracting({
      check: passAll,
      mode: (runDir) => ROUTING.routeOf(runDir).mode ?? "start",
      openEvents: (run, stage) => new EventsWriter({ runDir: run.runDir, runId: run.runId, stage }),
      openPause,
    });
    const recorded = (stage: RunnerStage): StageFn => {
      const fn = withContract(stage, own[stage]);
      return async (run, signal) => {
        this.calls.push(stage);
        // A runaway engine is stopped here: the throw is the engine's to deal with, and the suite reports the calls.
        if (this.calls.length > 40) throw new Error("more than 40 stage calls in one advance");
        if (run.runId !== this.run.runId || run.runDir !== this.run.runDir) this.misuse.push(`${stage} was handed another run`);
        if (signal !== this.signal) this.misuse.push(`${stage} was handed another signal`);
        return fn(run, signal);
      };
    };
    this.stages = { intake: recorded("intake"), author: recorded("author"), replay: recorded("replay"), report: recorded("report") };
  }

  /** One advance, by a new engine. A throw is caught and returned as its message. */
  async advance(maxSteps: number = ENGINE_MAX_STEPS): Promise<EngineEnding | { threw: string }> {
    this.calls = [];
    this.routed = 0;
    try {
      const engine = await this.engine.make();
      return await engine.advance({
        run: this.run,
        stages: this.stages,
        route: (runDir) => {
          this.routed += 1;
          if (this.routed > 200) throw new Error("the route was asked more than 200 times in one advance");
          return ROUTING.routeOf(runDir);
        },
        openPause,
        checkpoints: this.store,
        signal: this.signal,
        maxSteps,
      });
    } catch (err) {
      return { threw: err instanceof Error ? err.message : String(err) };
    }
  }

  /** The run's stage rows, one line each, in the file's order. */
  rows(): string[] {
    const file = path.join(this.run.runDir, EVENTS_FILE);
    if (!fs.existsSync(file)) return [];
    return fs.readFileSync(file, "utf8").split("\n").filter((text) => text !== "").map((text) => {
      const row = JSON.parse(text) as Record<string, unknown>;
      return [row.stage, row.type, row.mode, row.kind, row.outcome, row.reason, row.class].filter((part) => part !== undefined).join(" ");
    });
  }

  /** Every file of the run folder with its text, apart from the events file. */
  listing(): string[] {
    return fs.readdirSync(this.run.runDir).filter((name) => name !== EVENTS_FILE).sort().map((name) => `${name}\n${fs.readFileSync(path.join(this.run.runDir, name), "utf8")}`);
  }
}

/**
 * An ending as the suite compares it. A paused ending's pointer is compared by its run, stage and pause; its segment
 * is the engine's own count, so it is read as a whole number from 1 up and nothing more.
 */
function shapeOf(ending: EngineEnding | { threw: string }): unknown {
  if ("threw" in ending) return ending;
  if (ending.kind !== "paused") return ending;
  const { segment, ...pointer } = ending.pointer;
  return { kind: "paused", pointer: { ...pointer, segment: Number.isInteger(segment) && segment >= 1 ? "a count" : segment } };
}

const paused = (runId: string, stage: RunnerStage, kind: string, id: string): unknown => ({ kind: "paused", pointer: { run_id: runId, stage, pause: { kind, id }, segment: "a count" } });
const failedAt = (outcome: StageOutcome): unknown => ({ kind: "failed", outcome });

/** Collects what is wrong in one case, each line starting with the case's name. */
class Findings {
  readonly lines: string[] = [];
  constructor(private readonly name: string) {}

  same(what: string, actual: unknown, wanted: unknown): void {
    if (!isDeepStrictEqual(actual, wanted)) this.lines.push(`${this.name}: ${what}: got ${JSON.stringify(actual)}, wanted ${JSON.stringify(wanted)}`);
  }

  /** What holds for every case: the stages were handed the engine's own input, and an engine with no checkpoint wrote none. */
  close(bench: Bench, engine: EngineUnderTest): void {
    this.same("what a stage was handed", bench.misuse, []);
    if (!engine.keepsCheckpoint) this.same("writes to the checkpoint store by an engine that keeps none", bench.store.writes, 0);
  }
}

type Case = (engine: EngineUnderTest, dir: string, platform: Platform, found: Findings) => Promise<void>;

const CASES: Record<string, Case> = {
  // AC-SR3.2, AC-SR3.4, AC-SR12.5, AC-SR7.7: a whole run, from a fresh folder to the report, over six advances.
  "a run with two pauses": async (engine, dir, platform, found) => {
    const bench = new Bench(engine, dir, { platform, fixture: "01-fresh", author: "asks" });
    const id = bench.run.runId;

    found.same("advance 1, the ending", shapeOf(await bench.advance()), paused(id, "intake", "approval", "glance"));
    found.same("advance 1, the stage calls", bench.calls, ["intake"]);
    // Nothing answered: the pause stays open and nothing is done to a device.
    found.same("advance 2 with the form unanswered, the ending", shapeOf(await bench.advance()), paused(id, "intake", "approval", "glance"));
    found.same("advance 2, the stage calls", bench.calls, ["intake"]);
    found.same("the helper calls after two advances", bench.helpers.names(), ["start"]);

    approves(bench.run.runDir, platform);
    found.same("advance 3 after the approval, the ending", shapeOf(await bench.advance()), paused(id, "author", "ask", "ask-1"));
    found.same("advance 3, the stage calls", bench.calls, ["intake", "author"]);
    found.same("advance 4 with the ask unanswered, the ending", shapeOf(await bench.advance()), paused(id, "author", "ask", "ask-1"));
    found.same("advance 4, the stage calls", bench.calls, ["author"]);
    found.same("the device effects before the answer", bench.helpers.effects(), ["provision"]);

    bench.person.answered = true;
    found.same("advance 5 after the answer, the ending", shapeOf(await bench.advance()), { kind: "done" });
    found.same("advance 5, the stage calls", bench.calls, ["author", "replay", "report"]);
    found.same("advance 6 on a finished run, the ending", shapeOf(await bench.advance()), { kind: "done" });
    found.same("advance 6, the stage calls", bench.calls, []);

    found.same("the helper calls of the whole run", bench.helpers.names(), ["start", "provision", "replay", "build", "schema_check"]);
    found.same("the device effects of the whole run, each once", bench.helpers.effects(), ["provision", "replay"]);
    found.same("the rows of the whole run", bench.rows(), [
      "intake stage_started start", "intake paused approval", "intake stage_ended paused awaiting_approval",
      "intake stage_started resume", "intake paused approval", "intake stage_ended paused awaiting_approval",
      "intake stage_started resume", "intake resumed approval", "intake stage_ended done stage_done",
      "author stage_started start", "author paused ask", "author stage_ended paused ask_open",
      "author stage_started resume", "author paused ask", "author stage_ended paused ask_open",
      "author stage_started resume", "author stage_ended done stage_done",
      "replay stage_started start", "replay stage_ended done stage_done",
      "report stage_started start", "report stage_ended done stage_done",
    ]);
    found.close(bench, engine);
  },

  // AC-SR12.2, AC-SR5.2: a stage that failed and is named again by the route is not run again in that advance.
  "a failed intake": async (engine, dir, platform, found) => {
    let fails = true;
    const bench = new Bench(engine, dir, {
      platform,
      fixture: "03a-provision-pending",
      helpers: { provision: (call) => { provisions(call.runDir, fails ? "failed" : "ok"); return { exit: fails ? 2 : 0 }; } },
    });
    const outcome: StageOutcome = { stage: "intake", outcome: "failed", reason: "provision_failed", class: "infra", checks: [] };
    found.same("the ending", shapeOf(await bench.advance()), failedAt(outcome));
    found.same("the stage calls", bench.calls, ["intake"]);
    found.same("the helper calls", bench.helpers.names(), ["provision"]);
    found.same("the rows", bench.rows(), ["intake stage_started resume", "intake stage_ended failed provision_failed infra"]);
    // A later advance tries provisioning again, and the run goes on to its end with no pause.
    fails = false;
    found.same("the next advance, the ending", shapeOf(await bench.advance()), { kind: "done" });
    found.same("the next advance, the stage calls", bench.calls, ["intake", "author", "replay", "report"]);
    found.same("the device effects of both advances", bench.helpers.effects(), ["provision", "provision", "replay"]);
    found.close(bench, engine);
  },

  // The owner's answer E4: a failed Author stage goes on to the report, and the advance ends done.
  "a failed Author stage": async (engine, dir, platform, found) => {
    const bench = new Bench(engine, dir, { platform, fixture: "05-intake-ready", author: "fails" });
    found.same("the ending", shapeOf(await bench.advance()), { kind: "done" });
    found.same("the stage calls", bench.calls, ["author", "report"]);
    found.same("the helper calls", bench.helpers.names(), ["build", "schema_check"]);
    found.same("the rows", bench.rows(), [
      "author stage_started start", "author stage_ended failed device_lost infra",
      "report stage_started start", "report stage_ended done stage_done",
    ]);
    found.close(bench, engine);
  },

  // AC-SR1.1, AC-SR1.8, AC-SR1.9, AC-SR6.1: a blocked route runs no stage and writes nothing to the folder.
  "a blocked folder": async (engine, dir, platform, found) => {
    for (const [fixture, why] of [["07-author-interrupted", "author_interrupted"], ["03-not-approved", "intake_not_approved"], ["04-walkthrough-wanted", "walkthrough_needed"]] as const) {
      const bench = new Bench(engine, dir, { platform, fixture });
      const before = bench.listing();
      found.same(`${fixture}, the ending`, shapeOf(await bench.advance()), { kind: "blocked", why });
      found.same(`${fixture}, the stage calls`, bench.calls, []);
      found.same(`${fixture}, the rows`, bench.rows(), []);
      found.same(`${fixture}, the folder unchanged`, isDeepStrictEqual(bench.listing(), before), true);
      found.close(bench, engine);
    }
  },

  // AC-SR7.8: a three-stage run under a bound of two steps. Two stages run, and the third is not started.
  "a bound of two steps": async (engine, dir, platform, found) => {
    const bench = new Bench(engine, dir, { platform, fixture: "05-intake-ready", author: "authors" });
    const outcome: StageOutcome = { stage: "report", outcome: "failed", reason: "runner_error", class: "runner", checks: [] };
    found.same("the ending", shapeOf(await bench.advance(2)), failedAt(outcome));
    found.same("the stage calls", bench.calls, ["author", "replay"]);
    found.same("the helper calls", bench.helpers.names(), ["replay"]);
    // The files route the next advance, which has the bound of a real one.
    found.same("the next advance, the ending", shapeOf(await bench.advance()), { kind: "done" });
    found.same("the next advance, the stage calls", bench.calls, ["report"]);
    found.same("the device effects of both advances", bench.helpers.effects(), ["replay"]);
    found.close(bench, engine);
  },

  // AC-SR12.2, second sentence: a stage that said done and left the folder as it was is named again. It is not run
  // again, and the advance ends failed with runner_error.
  "a done stage named again": async (engine, dir, platform, found) => {
    const idle: StageFn = async () => ({ stage: "replay", outcome: "done" });
    const bench = new Bench(engine, dir, { platform, fixture: "08-authored", stages: { replay: idle } });
    const outcome: StageOutcome = { stage: "replay", outcome: "failed", reason: "runner_error", class: "runner", checks: [] };
    found.same("the ending", shapeOf(await bench.advance()), failedAt(outcome));
    found.same("the stage calls", bench.calls, ["replay"]);
    found.close(bench, engine);
  },
};

/** Runs every case for both platforms' fixture folders. Returns what is wrong, an empty list when nothing is. */
export async function engineSuite(engine: EngineUnderTest): Promise<string[]> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "sr-engine-"));
  const wrong: string[] = [];
  try {
    for (const name of ENGINE_CASES) {
      const run = CASES[name];
      if (run === undefined) throw new Error(`no engine case ${name}`);
      for (const platform of PLATFORMS) {
        const found = new Findings(`${name} (${platform})`);
        try {
          await run(engine, fs.mkdtempSync(path.join(dir, "case-")), platform, found);
        } catch (err) {
          found.lines.push(`${name} (${platform}): the case threw: ${err instanceof Error ? err.message : String(err)}`);
        }
        wrong.push(...found.lines);
      }
    }
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
  return wrong;
}
