// First, before any LangChain module is loaded: the four tracing variables are switched off (AC-SR10.2).
import "./tracing-off.js";

import { Annotation, END, START, StateGraph, interrupt } from "@langchain/langgraph";
import type { BaseCheckpointSaver } from "@langchain/langgraph-checkpoint";

import type { PauseKind, RunnerStage } from "../../ports/run-commands.js";
import { STAGE_NAMES } from "../../wire/events.js";

/**
 * ADR 0031, rules 1 to 3 and 9; spec ldatm-stage-runner §3.4 and §3.5, AC-SR3.3, AC-SR3.6 and AC-SR10.6 (task SR44).
 * The graph's shape and nothing of an advance: one node for each stage the runner runs, one wait node, and edges that
 * ask what is next. What a node or an edge does is handed in as `Steps`, which the engine builds for one advance.
 *
 * The three rules the spec's probe found (§3.5):
 * 1. `interrupt()` sits alone in the wait node. A stage node never calls it, so a resume has no effect to repeat.
 * 2. Every node and every edge asks the run folder what is next before it acts.
 * 3. A resume carries the pause's id and nothing else.
 *
 * No node has a retry policy, a cache policy or an error handler, and the graph has no node defaults: a blind retry
 * can run a device step twice (FF-31.9).
 *
 * Read in `@langchain/langgraph` 1.8.1: `StateGraph`, `addNode`, `addConditionalEdges` and `compile` in
 * `dist/graph/state.d.ts` and `dist/graph/graph.d.ts`; `Annotation` in `dist/graph/annotation.d.ts`; `interrupt` in
 * `dist/interrupt.d.ts`; `START` and `END` in `dist/constants.d.ts`.
 */

export type Pause = { kind: PauseKind; id: string };

/** The stages the runner runs, in the pipeline's order. Resolve is not one of them. */
export const GRAPH_STAGES: readonly RunnerStage[] = STAGE_NAMES.filter((stage): stage is RunnerStage => stage !== "resolve");
export const WAIT_NODE = "wait";

/** DR-SR5's four state channels: the pause pointer and nothing else. */
const State = Annotation.Root({
  run_id: Annotation<string>(),
  stage: Annotation<RunnerStage | null>(),
  segment: Annotation<number>(),
  pause: Annotation<Pause | null>(),
});
export type GraphState = typeof State.State;

/** What the graph asks of one advance. None of the three may throw: an error's text would be written to the checkpoint. */
export interface Steps {
  /** An edge's question: the stage to go to, or null when the advance is over. */
  next(): RunnerStage | null;
  /**
   * A stage node's work. It asks the run folder first, and returns null when the stage is not the one to run and
   * nothing was done. `segment` is the count the pointer carries if the stage pauses.
   */
  stage(stage: RunnerStage, segment: number): Promise<{ pause: Pause | null } | null>;
  /** The wait node, after a resume: whether the resume named the pause the checkpoint waits on. */
  resumed(agrees: boolean): void;
}

export function stageGraph(steps: Steps, checkpointer: BaseCheckpointSaver) {
  const next = (): string => steps.next() ?? END;

  const node = (stage: RunnerStage) => async (state: GraphState): Promise<Partial<GraphState>> => {
    const segment = (state.segment ?? 0) + 1;
    const out = await steps.stage(stage, segment);
    return out === null ? { pause: null } : { stage, segment, pause: out.pause };
  };

  // The one pause for every human step. Its only work is the interrupt, so running it again on a resume repeats
  // nothing. What it hands out is the pause pointer; what comes back is `{ id }`.
  const wait = (state: GraphState): Partial<GraphState> => {
    const got: unknown = interrupt({ run_id: state.run_id, stage: state.stage, segment: state.segment, pause: state.pause });
    const id: unknown = typeof got === "object" && got !== null ? (got as Record<string, unknown>).id : undefined;
    steps.resumed(state.pause !== null && id === state.pause.id);
    return { pause: null };
  };

  const graph = new StateGraph(State)
    .addNode("intake", node("intake"))
    .addNode("author", node("author"))
    .addNode("replay", node("replay"))
    .addNode("report", node("report"))
    .addNode(WAIT_NODE, wait)
    .addConditionalEdges(START, next, [...GRAPH_STAGES, END])
    .addConditionalEdges(WAIT_NODE, next, [...GRAPH_STAGES, END]);
  for (const stage of GRAPH_STAGES) graph.addConditionalEdges(stage, (state: GraphState) => (state.pause ? WAIT_NODE : next()), [...GRAPH_STAGES, WAIT_NODE, END]);
  return graph.compile({ checkpointer });
}
