// First, before any LangChain module is loaded: the four tracing variables are switched off (AC-SR10.2).
import "./tracing-off.js";

import { Command, GraphRecursionError, isInterrupted } from "@langchain/langgraph";

import type { CheckpointPointers } from "../../ports/checkpoint.js";
import type { EngineEnding, EngineInput, Route, StageEngine } from "../../ports/engine.js";
import type { RunnerStage } from "../../ports/run-commands.js";
import type { StageOutcome } from "../../ports/stage.js";
import { REASONS } from "../../wire/reasons.js";
import { stageGraph, type Steps } from "./graph.js";
import { FileSaver } from "./saver.js";

/**
 * ADR 0031, rules 1 to 5; spec ldatm-stage-runner §3.4, §8, AC-SR3, AC-SR4, AC-SR7.8 and AC-SR12 (tasks SR44 and
 * SR45). The default engine behind the engine port: the port's three steps as a LangGraph graph with a checkpoint.
 * It decides no order (every edge and every node asks the route), reads no file of the run, and what it keeps
 * between advances is the pause pointer, in the store it is handed.
 *
 * One advance:
 * 1. Ask the route, before the store is touched. `done` and `blocked` end the advance here, with nothing written and
 *    nothing thrown away (AC-SR6.1).
 * 2. Compare what the checkpoint waits on with the open pause the run folder shows. The same pause: resume the graph
 *    with `{ id }` and nothing else (AC-SR3.6). Anything else, in either direction: throw the checkpoint away and
 *    start the graph from its first edge, so the files route (AC-SR4.3, AC-SR4.8).
 * 3. The graph runs: an edge asks the route, a stage node asks it again and runs its stage once, a paused stage
 *    goes to the wait node, which interrupts. That ends the advance `paused`.
 *
 * The step bound. A step is one stage run, and this engine counts the runs itself, as the plain loop does: LangGraph's
 * recursion limit counts the wait node too and stops one step early (seen: a limit of 2 fails a run of two stages),
 * so it can't be the bound. It is set above the bound, as the backstop for a route that never settles: that ends
 * `failed` with `runner_error` too (AC-SR7.8).
 *
 * Nothing is thrown inside the graph. LangGraph writes a node's error, message and all, to the checkpoint, and the
 * store refuses a message (AC-SR4.6). So a throw of the route or of a stage is kept here, the graph is walked to its
 * end, and the throw leaves `advance` as it would leave the plain loop.
 *
 * Read in `@langchain/langgraph` 1.8.1: `invoke`, `getState` and the `durability` option in `dist/pregel/index.d.ts`
 * and `dist/pregel/types.d.ts`; `Command` and `isInterrupted` in `dist/constants.d.ts`; `GraphRecursionError` in
 * `dist/errors.d.ts`.
 */

const runnerError = (stage: RunnerStage): EngineEnding => ({ kind: "failed", outcome: { stage, outcome: "failed", reason: "runner_error", class: REASONS.runner_error.class, checks: [] } });

/** Whether the one thing the checkpoint waits on is the pause the run folder shows open: the same run, stage and id. */
function samePause(waiting: unknown[], open: { stage: RunnerStage; id: string } | null, runId: string): open is { stage: RunnerStage; id: string } {
  const [value] = waiting;
  if (waiting.length !== 1 || open === null || typeof value !== "object" || value === null) return false;
  const { run_id, stage, pause } = value as Record<string, unknown>;
  return run_id === runId && stage === open.stage && typeof pause === "object" && pause !== null && (pause as Record<string, unknown>).id === open.id;
}

export function langGraphEngine(): StageEngine {
  return {
    async advance(input: EngineInput): Promise<EngineEnding> {
      const { runId, runDir } = input.run;
      // Step 1: the run folder says what is next. A run that is done or blocked has no use for its checkpoint.
      const first = input.route(runDir);
      if (first.next === "done") return { kind: "done" };
      if (first.next === "blocked") return { kind: "blocked", why: first.why ?? "blocked" };

      /** The stages this advance has run, each with what it reported. A step is one stage run. */
      const ran = new Map<RunnerStage, StageOutcome>();
      /** The stage the advance is at: the one a runner's error is reported against. */
      let at: RunnerStage = first.next;
      let ending: EngineEnding | undefined;
      let pausedAt: CheckpointPointers | undefined;
      let thrown: { error: unknown } | undefined;
      let mismatch = false;

      const over = (): boolean => ending !== undefined || thrown !== undefined || mismatch;
      const ask = (): Route | null => {
        try {
          return input.route(runDir);
        } catch (error) {
          thrown = { error };
          return null;
        }
      };

      const steps: Steps = {
        next() {
          if (over()) return null;
          const route = ask();
          if (route === null) return null;
          if (route.next === "done") ending = { kind: "done" };
          else if (route.next === "blocked") ending = { kind: "blocked", why: route.why ?? "blocked" };
          else {
            at = route.next;
            // AC-SR12.2: a stage runs once in an advance. Named again, a failed stage ends the advance with its own
            // outcome, and one that said done and left the folder as it was is the runner's error.
            const before = ran.get(route.next);
            if (before !== undefined) ending = before.outcome === "failed" ? { kind: "failed", outcome: before } : runnerError(route.next);
            // AC-SR7.8: the stage that would pass the bound is not started.
            else if (ran.size >= input.maxSteps) ending = runnerError(route.next);
            else return route.next;
          }
          return null;
        },
        async stage(stage, segment) {
          if (over()) return null;
          // The stage files win: a node whose stage is not the next one does nothing.
          const route = ask();
          if (route === null || route.next !== stage || ran.has(stage) || ran.size >= input.maxSteps) return null;
          at = stage;
          let out: StageOutcome;
          try {
            out = await input.stages[stage](input.run, input.signal);
          } catch (error) {
            thrown = { error };
            return null;
          }
          ran.set(stage, out);
          if (out.outcome !== "paused") return { pause: null };
          pausedAt = { run_id: runId, stage, segment, pause: out.pause };
          return { pause: out.pause };
        },
        resumed(agrees) {
          if (!agrees) mismatch = true;
        },
      };

      const saver = new FileSaver(input.checkpoints, runId);
      const graph = stageGraph(steps, saver);
      const config = { configurable: { thread_id: runId }, recursionLimit: 2 * input.maxSteps + 2, durability: "sync" as const };
      let result: unknown;
      try {
        // Step 2. With no file there is nothing to compare and nothing to throw away.
        const kept = input.checkpoints.names().length > 0;
        const waiting = kept ? (await graph.getState(config)).tasks.flatMap((task) => task.interrupts).map((waits) => waits.value) : [];
        const open = input.openPause(runDir);
        if (samePause(waiting, open, runId)) {
          result = await graph.invoke(new Command({ resume: { id: open.id } }), config);
        } else {
          if (kept) await saver.deleteThread(runId);
          result = await graph.invoke({ run_id: runId, stage: null, segment: 0, pause: null }, config);
        }
      } catch (error) {
        // Two failures are the runner's own error (AC-SR4.1, AC-SR7.8): the store refused a write, or the graph
        // passed its recursion limit. Either leaves a checkpoint that says less than the run folder, so it goes.
        if (saver.refused === undefined && !(error instanceof GraphRecursionError)) throw error;
        await saver.deleteThread(runId);
        return runnerError(at);
      }

      if (thrown !== undefined) throw thrown.error;
      if (mismatch) {
        // AC-SR3.1. The resume that named another pause is in the checkpoint's writes now, and would be handed to
        // the wait node again; the checkpoint goes, and the next advance routes by the files.
        await saver.deleteThread(runId);
        return { kind: "refused", why: "pause_mismatch" };
      }
      if (ending !== undefined) return ending;
      if (isInterrupted(result) && pausedAt !== undefined) return { kind: "paused", pointer: pausedAt };
      // The graph stopped with no ending, no pause and no throw: the engine can't say what happened.
      return runnerError(at);
    },
  };
}
