import { Command, isInterrupted } from "@langchain/langgraph";

import { stageGraph, type Steps } from "../../src/adapters/langgraph/graph.js";
import { FileSaver } from "../../src/adapters/langgraph/saver.js";
import type { CheckpointPointers } from "../../src/ports/checkpoint.js";
import type { EngineEnding, EngineInput, StageEngine } from "../../src/ports/engine.js";
import type { RunnerStage } from "../../src/ports/run-commands.js";
import type { StageOutcome } from "../../src/ports/stage.js";
import { REASONS } from "../../src/wire/reasons.js";

/**
 * A test double of the LangGraph engine, for the chaos fixtures' red case (spec ldatm-stage-runner §3.3, the probe's
 * S4; task SR61). It is the engine a reader of LangGraph's examples would write: it **trusts its checkpoint**. Where
 * the app's engine compares what the checkpoint waits on with the pause the run folder shows and throws the checkpoint
 * away when they differ (§3.5, rule 3), this one goes on from wherever the checkpoint says it was.
 *
 * `nodeAsksRoute` is the one thing a test turns: whether a stage node asks the run folder what is next before it runs
 * its stage (§3.5, rule 2).
 * - `false`: the node's route check is removed. A process that died after the replay ran and before its checkpoint
 *   was written is resumed into the replay node again, and the device effect runs twice.
 * - `true`: the node asks first, finds that the files name another stage, and does nothing. Once.
 *
 * It is built on the app's own graph and saver, so the only differences are the two named here. It lives under
 * `test/`, is never the engine of a command line, and is loaded only by the chaos child when a test asks for it.
 *
 * Read in `@langchain/langgraph` 1.8.1: `invoke(input | Command | null, options)` in `dist/pregel/index.d.ts` (a null
 * input goes on from the thread's checkpoint), `getState` and `tasks[].interrupts` in `dist/pregel/types.d.ts`,
 * `Command` and `isInterrupted` in `dist/constants.d.ts`.
 */

const runnerError = (stage: RunnerStage): EngineEnding => ({ kind: "failed", outcome: { stage, outcome: "failed", reason: "runner_error", class: REASONS.runner_error.class, checks: [] } });

export function trustingEngine(options: { nodeAsksRoute: boolean }): StageEngine {
  return {
    async advance(input: EngineInput): Promise<EngineEnding> {
      const { runId, runDir } = input.run;
      const first = input.route(runDir);
      if (first.next === "done") return { kind: "done" };
      if (first.next === "blocked") return { kind: "blocked", why: first.why ?? "blocked" };

      const ran = new Map<RunnerStage, StageOutcome>();
      let at: RunnerStage = first.next;
      let ending: EngineEnding | undefined;
      let pausedAt: CheckpointPointers | undefined;

      const steps: Steps = {
        next() {
          if (ending !== undefined) return null;
          const route = input.route(runDir);
          if (route.next === "done") ending = { kind: "done" };
          else if (route.next === "blocked") ending = { kind: "blocked", why: route.why ?? "blocked" };
          else {
            at = route.next;
            const before = ran.get(route.next);
            if (before !== undefined) ending = before.outcome === "failed" ? { kind: "failed", outcome: before } : runnerError(route.next);
            else if (ran.size >= input.maxSteps) ending = runnerError(route.next);
            else return route.next;
          }
          return null;
        },
        async stage(stage, segment) {
          if (ending !== undefined || ran.has(stage)) return null;
          // The one line a test turns. Without it the node runs its stage because the checkpoint says it is the
          // node's turn, whatever the run folder shows.
          if (options.nodeAsksRoute && input.route(runDir).next !== stage) return null;
          at = stage;
          const out = await input.stages[stage](input.run, input.signal);
          ran.set(stage, out);
          if (out.outcome !== "paused") return { pause: null };
          pausedAt = { run_id: runId, stage, segment, pause: out.pause };
          return { pause: out.pause };
        },
        resumed() {
          // The double trusts the resume too.
        },
      };

      const saver = new FileSaver(input.checkpoints, runId);
      const graph = stageGraph(steps, saver);
      const config = { configurable: { thread_id: runId }, recursionLimit: 2 * input.maxSteps + 2, durability: "sync" as const };
      let result: unknown;
      if (input.checkpoints.names().length === 0) {
        result = await graph.invoke({ run_id: runId, stage: null, segment: 0, pause: null }, config);
      } else {
        // The checkpoint is trusted: a waiting interrupt is resumed with its own id, and anything else goes on from
        // where the checkpoint says the graph was. Nothing is compared with the run folder and nothing is thrown away.
        const waiting = (await graph.getState(config)).tasks.flatMap((task) => task.interrupts).map((waits) => waits.value as { pause?: { id?: string } } | undefined);
        const id = waiting[0]?.pause?.id;
        result = waiting.length > 0 ? await graph.invoke(new Command({ resume: { id } }), config) : await graph.invoke(null, config);
      }
      if (ending !== undefined) return ending;
      if (isInterrupted(result) && pausedAt !== undefined) return { kind: "paused", pointer: pausedAt };
      // A graph that ran to its end from the checkpoint, with no edge left to ask the route: the folder says.
      const last = input.route(runDir);
      if (last.next === "done") return { kind: "done" };
      return last.next === "blocked" ? { kind: "blocked", why: last.why ?? "blocked" } : runnerError(at);
    },
  };
}
