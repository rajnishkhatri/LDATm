import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

import { Annotation, END, START, StateGraph } from "@langchain/langgraph";
import { MemorySaver } from "@langchain/langgraph-checkpoint";

import { langGraphEngine } from "../src/adapters/langgraph/engine.js";
import { GRAPH_STAGES, WAIT_NODE, stageGraph, type Steps } from "../src/adapters/langgraph/graph.js";
import { CHECKPOINT_FOLDER, ENGINE_MAX_STEPS } from "../src/wire/limits.js";
import { World, pausedAt } from "./support/engine-world.js";

// Spec ldatm-stage-runner, AC-SR3.6, AC-SR4.1, AC-SR4.6, AC-SR6.1, AC-SR7.8, AC-SR10.6 and FF-31.9 (task SR44): what
// the LangGraph engine does that the shared suite doesn't look at. The suite holds it to the same stage calls, rows
// and endings as the plain loop (test/runner-engines.test.ts); here it runs over the real checkpoint files.

const idle: Steps = { next: () => null, stage: async () => null, resumed: () => {} };
const failedAt = (stage: string): unknown => ({ kind: "failed", outcome: { stage, outcome: "failed", reason: "runner_error", class: "runner", checks: [] } });

/** FF-31.9: every place LangGraph 1.8.1 keeps a retry policy for a node, read from a compiled graph. */
function retryPolicies(graph: unknown): string[] {
  const found: string[] = [];
  const compiled = graph as { nodes: Record<string, { retryPolicy?: unknown }>; retryPolicy?: unknown; builder: { nodes: Record<string, { retryPolicy?: unknown }>; _nodeDefaults?: Record<string, unknown> } };
  for (const [name, node] of Object.entries(compiled.nodes)) if (node.retryPolicy !== undefined) found.push(`node ${name}`);
  for (const [name, node] of Object.entries(compiled.builder.nodes)) if (node.retryPolicy !== undefined) found.push(`node ${name} as it was added`);
  if (compiled.retryPolicy !== undefined) found.push("the graph");
  if (compiled.builder._nodeDefaults?.retryPolicy !== undefined) found.push("the node defaults");
  return found;
}

test("SR44 (AC-SR10.6, FF-31.9): the graph is four stage nodes and one wait node, and none has a retry policy; a graph with one is found", () => {
  const graph = stageGraph(idle, new MemorySaver());
  assert.deepEqual(Object.keys(graph.nodes).filter((name) => name !== START).sort(), [...GRAPH_STAGES, WAIT_NODE].sort());
  assert.deepEqual([...GRAPH_STAGES], ["intake", "author", "replay", "report"]);
  assert.deepEqual(retryPolicies(graph), []);

  // The made-up bad examples: a policy on one node, and one given to every node as a default.
  const State = Annotation.Root({ stage: Annotation<string>() });
  const onNode = new StateGraph(State).addNode("replay", () => ({}), { retryPolicy: { maxAttempts: 3 } }).addEdge(START, "replay").addEdge("replay", END).compile();
  assert.deepEqual(retryPolicies(onNode), ["node replay", "node replay as it was added"]);
  const byDefault = new StateGraph(State).setNodeDefaults({ retryPolicy: { maxAttempts: 2 } }).addNode("replay", () => ({})).addEdge(START, "replay").addEdge("replay", END).compile();
  assert.notDeepEqual(retryPolicies(byDefault), []);
});

test("SR44 (AC-SR3.6, AC-SR4.6): over the real checkpoint files, a run with two pauses calls each stage as the route says, and a resume hands the graph the pause's id and nothing else", async () => {
  const world = new World(["intake", "author", "replay", "report"]);
  world.asks = { intake: [{ kind: "approval", id: "glance" }], author: [{ kind: "ask", id: "ask-1" }] };
  const seen: string[] = [];
  const step = async (): Promise<unknown> => {
    const ending = await world.advance(langGraphEngine());
    seen.push(`${JSON.stringify(pausedAt(ending))} ${world.calls.join(",")}`);
    return ending;
  };
  await step();
  await step();
  world.answer();
  const third = await step();
  await step();
  world.answer();
  await step();
  await step();
  assert.deepEqual(seen, [
    '{"stage":"intake","pause":{"kind":"approval","id":"glance"}} intake',
    '{"stage":"intake","pause":{"kind":"approval","id":"glance"}} intake',
    '{"stage":"author","pause":{"kind":"ask","id":"ask-1"}} intake,author',
    '{"stage":"author","pause":{"kind":"ask","id":"ask-1"}} author',
    '{"kind":"done"} author,replay,report',
    '{"kind":"done"} ',
  ]);
  // The pointer: the run, the stage, the pause, and a count of the stage runs the checkpoint has seen.
  assert.deepEqual(third, { kind: "paused", pointer: { run_id: "run-1", stage: "author", segment: 4, pause: { kind: "ask", id: "ask-1" } } });

  // Every resume the checkpoint was handed, as it is on disk: `{ id }` under no task, and a list of it under the wait task.
  const resumes: unknown[] = [];
  for (const [name, file] of Object.entries(world.files())) {
    if (!name.startsWith("w-")) continue;
    for (const write of (file as { writes: { channel: string; value: unknown }[] }).writes) if (write.channel === "__resume__") resumes.push(write.value);
  }
  assert.equal(resumes.length, 8, "four resumes, each kept twice by LangGraph");
  for (const value of resumes) assert.ok(["glance", "ask-1"].some((id) => JSON.stringify(value) === JSON.stringify({ id }) || JSON.stringify(value) === JSON.stringify([{ id }])), JSON.stringify(value));
});

test("SR44 (AC-SR7.8): the bound counts stage runs, and a route that never settles ends failed with runner_error at the graph's own limit, with no stage run", async () => {
  // Twelve stage runs can't happen with four stages, so the bound is shown small: three stages under a bound of three run.
  const three = new World(["author", "replay", "report"]);
  assert.deepEqual(await three.advance(langGraphEngine(), 3), { kind: "done" });
  assert.deepEqual(three.calls, ["author", "replay", "report"]);
  const two = new World(["author", "replay", "report"]);
  assert.deepEqual(await two.advance(langGraphEngine(), 2), failedAt("report"));
  assert.deepEqual(two.calls, ["author", "replay"]);
  const none = new World(["author"]);
  assert.deepEqual(await none.advance(langGraphEngine(), 0), failedAt("author"));
  assert.deepEqual(none.calls, []);

  // The route names one stage to an edge and another to the node the edge chose, for ever. No stage runs, so the
  // count of stage runs never ends it: LangGraph's recursion limit does.
  const world = new World(["intake"]);
  world.route = () => ({ next: world.asked % 2 === 1 ? "intake" : "author", mode: "start" });
  const ending = await world.advance(langGraphEngine());
  assert.equal(ending.kind, "failed");
  assert.deepEqual(ending.kind === "failed" && [ending.outcome.reason, ending.outcome.class], ["runner_error", "runner"]);
  assert.deepEqual(world.calls, []);
  assert.ok(world.asked > ENGINE_MAX_STEPS && world.asked <= 4 * ENGINE_MAX_STEPS + 8, `the route was asked ${world.asked} times`);
  assert.equal(fs.existsSync(world.folder), false, "the checkpoint of an advance that ended on the engine's own error is thrown away");
  // The files route the next advance.
  world.route = null;
  assert.deepEqual(await world.advance(langGraphEngine()), { kind: "done" });
  assert.deepEqual(world.calls, ["intake"]);
});

test("SR44 (AC-SR4.1): a pause the store refuses ends the advance failed with runner_error at that stage, and leaves no checkpoint", async () => {
  const world = new World(["author", "replay"]);
  // An id is letters, digits and four marks. This one is a sentence, which no checkpoint file may hold.
  world.asks = { author: [{ kind: "ask", id: "Which account should the test sign in with?" }] };
  assert.deepEqual(await world.advance(langGraphEngine()), failedAt("author"));
  assert.deepEqual(world.calls, ["author"]);
  assert.equal(fs.existsSync(world.folder), false);
  assert.deepEqual(fs.readdirSync(world.run.runDir), []);
});

test("SR44 (AC-SR4.6): a stage or a route that throws is thrown out of the advance as it is, and no checkpoint file holds its message", async () => {
  const world = new World(["intake", "author"]);
  const broke = new Error("the stage broke on the screen Login");
  world.stages = { author: async () => { throw broke; } };
  await assert.rejects(world.advance(langGraphEngine()), (err: unknown) => err === broke);
  assert.deepEqual(world.calls, ["intake", "author"]);
  assert.equal(JSON.stringify(world.files()).includes("Login"), false);
  assert.equal(Object.keys(world.files()).some((name) => name.startsWith("cp-")), true);

  // The next advance starts from the files: intake is done, and the Author stage is called again.
  world.stages = {};
  assert.deepEqual(await world.advance(langGraphEngine()), { kind: "done" });
  assert.deepEqual(world.calls, ["author"]);

  const lost = new World(["intake", "author"]);
  lost.route = () => {
    if (lost.asked >= 4) throw new Error("the run folder at /subjects/runs/run-1 can't be read");
    return { next: lost.todo[0] ?? "done", mode: "start" };
  };
  await assert.rejects(lost.advance(langGraphEngine()), /can't be read/);
  assert.deepEqual(lost.calls, ["intake"]);
  assert.equal(JSON.stringify(lost.files()).includes("subjects"), false);
});

test("SR44 (AC-SR6.1): a run that is done or blocked is ended before the store is touched: nothing is written, and a checkpoint that is there is left as it is", async () => {
  const fresh = new World([]);
  assert.deepEqual(await fresh.advance(langGraphEngine()), { kind: "done" });
  fresh.blocked = "author_interrupted";
  assert.deepEqual(await fresh.advance(langGraphEngine()), { kind: "blocked", why: "author_interrupted" });
  assert.deepEqual(fs.readdirSync(fresh.run.runDir), []);
  assert.equal(fresh.asked, 1);

  // A paused run that then shows blocked: its checkpoint is neither resumed nor thrown away.
  const world = new World(["author"]);
  world.asks = { author: [{ kind: "ask", id: "ask-1" }] };
  await world.advance(langGraphEngine());
  const before = JSON.stringify(world.files());
  const times = fs.readdirSync(world.folder).map((name) => fs.statSync(`${world.folder}/${name}`).mtimeMs);
  world.blocked = "author_interrupted";
  assert.deepEqual(await world.advance(langGraphEngine()), { kind: "blocked", why: "author_interrupted" });
  assert.deepEqual(world.calls, []);
  assert.equal(JSON.stringify(world.files()), before);
  assert.deepEqual(fs.readdirSync(world.folder).map((name) => fs.statSync(`${world.folder}/${name}`).mtimeMs), times);
  assert.deepEqual(fs.readdirSync(world.run.runDir), [CHECKPOINT_FOLDER]);
});
