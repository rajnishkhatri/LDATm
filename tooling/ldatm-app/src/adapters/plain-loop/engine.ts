import type { EngineEnding, EngineInput, StageEngine } from "../../ports/engine.js";
import type { RunnerStage } from "../../ports/run-commands.js";
import type { StageOutcome } from "../../ports/stage.js";
import { REASONS } from "../../wire/reasons.js";

/**
 * ADR 0031, rule 4; spec ldatm-stage-runner §8, AC-SR7.8, AC-SR12.2 and AC-SR12.5; the owner's answer E10, "Build
 * both". The second engine behind the engine port: the port's three steps as a loop, with no package. It keeps no
 * checkpoint and writes no file: it never touches the store it is handed, and a later advance routes by the run
 * folder's files alone. It decides no order (it asks the route before every stage), reads no file of the run, and
 * holds a stage's outcome only until its advance ends.
 */

const runnerError = (stage: RunnerStage): EngineEnding => ({ kind: "failed", outcome: { stage, outcome: "failed", reason: "runner_error", class: REASONS.runner_error.class, checks: [] } });

export function plainLoop(): StageEngine {
  return {
    async advance(input: EngineInput): Promise<EngineEnding> {
      /** The stages this advance has run, each with what it reported. A step is one stage run. */
      const ran = new Map<RunnerStage, StageOutcome>();
      for (;;) {
        // Step 1: the run folder says what is next.
        const route = input.route(input.run.runDir);
        if (route.next === "done") return { kind: "done" };
        if (route.next === "blocked") return { kind: "blocked", why: route.why ?? "blocked" };
        // Step 2 (AC-SR12.2): a stage runs once in an advance. Named again, a failed stage ends the advance with its
        // own outcome, and one that said done and left the folder as it was is the runner's error.
        const before = ran.get(route.next);
        if (before !== undefined) return before.outcome === "failed" ? { kind: "failed", outcome: before } : runnerError(route.next);
        // AC-SR7.8: the stage that would pass the bound is not started.
        if (ran.size >= input.maxSteps) return runnerError(route.next);
        // Step 3: a pause ends the advance, with the pointer and nothing else of the stage's result.
        const out = await input.stages[route.next](input.run, input.signal);
        ran.set(route.next, out);
        if (out.outcome === "paused") return { kind: "paused", pointer: { run_id: input.run.runId, stage: route.next, segment: ran.size, pause: out.pause } };
      }
    },
  };
}
