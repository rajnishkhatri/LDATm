import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { langGraphEngine } from "../src/adapters/langgraph/engine.js";
import { plainLoop } from "../src/adapters/plain-loop/engine.js";
import type { EngineEnding, EngineInput, StageEngine } from "../src/ports/engine.js";
import type { RunnerStage } from "../src/ports/run-commands.js";
import type { StageOutcome } from "../src/ports/stage.js";
import { ENGINE_MAX_STEPS } from "../src/wire/limits.js";
import { ENGINE_CASES, engineSuite, MemoryCheckpoints } from "./support/engine-suite.js";

// Spec ldatm-stage-runner, AC-SR12.4 and FF-31.13 (task SR37): the shared engine suite, run for each engine behind the
// `StageEngine` port. This wave runs it for the plain loop. The LangGraph engine of the next wave is run through the
// same suite here, by one more call of `engineSuite`, with `keepsCheckpoint: true`.

const runnerError = (stage: RunnerStage): EngineEnding => ({ kind: "failed", outcome: { stage, outcome: "failed", reason: "runner_error", class: "runner", checks: [] } });

/** The loop both broken engines share: the port's three steps, with one of the two rules left out, or neither. */
function loopWithout(rule: "once" | "bound" | "neither"): StageEngine {
  return {
    async advance(input: EngineInput): Promise<EngineEnding> {
      const ran = new Map<RunnerStage, StageOutcome>();
      for (let steps = 0; ; steps += 1) {
        const route = input.route(input.run.runDir);
        if (route.next === "done") return { kind: "done" };
        if (route.next === "blocked") return { kind: "blocked", why: route.why ?? "" };
        const before = ran.get(route.next);
        if (rule !== "once" && before !== undefined) return before.outcome === "failed" ? { kind: "failed", outcome: before } : runnerError(route.next);
        if (rule !== "bound" && steps >= input.maxSteps) return runnerError(route.next);
        const out = await input.stages[route.next](input.run, input.signal);
        ran.set(route.next, out);
        if (out.outcome === "paused") return { kind: "paused", pointer: { run_id: input.run.runId, stage: route.next, segment: steps + 1, pause: out.pause } };
      }
    },
  };
}

test("SR37 (AC-SR12.2, AC-SR7.8, FF-31.13): the shared engine suite fails for an engine that runs a named stage twice, and for one that goes past its step bound", async () => {
  // Red first, kept as the suite's own bad examples. An engine that forgets what ran: a failed intake is run until the bound.
  const twice = await engineSuite({ make: () => loopWithout("once"), keepsCheckpoint: false });
  assert.ok(twice.some((line) => /^a failed intake \(ios\): the stage calls: got \["intake","intake",/.test(line)), twice.join("\n"));
  assert.ok(twice.some((line) => /^a done stage named again \(android\): the stage calls: got \["replay","replay",/.test(line)), twice.join("\n"));
  // An engine that ignores its bound: the third stage of a run bounded at two is started.
  const unbounded = await engineSuite({ make: () => loopWithout("bound"), keepsCheckpoint: false });
  assert.deepEqual(unbounded.filter((line) => line.startsWith("a bound of two steps (ios)")).slice(0, 2), [
    'a bound of two steps (ios): the ending: got {"kind":"done"}, wanted {"kind":"failed","outcome":{"stage":"report","outcome":"failed","reason":"runner_error","class":"runner","checks":[]}}',
    'a bound of two steps (ios): the stage calls: got ["author","replay","report"], wanted ["author","replay"]',
  ]);
  // Each breaks its own rule and no other case.
  assert.deepEqual([...new Set(twice.map((line) => line.split(" (")[0]))], ["a failed intake", "a done stage named again"]);
  assert.deepEqual([...new Set(unbounded.map((line) => line.split(" (")[0]))], ["a bound of two steps"]);
  // The same loop with both rules passes, so the two findings above are about the rules and not about the loop.
  assert.deepEqual(await engineSuite({ make: () => loopWithout("neither"), keepsCheckpoint: false }), []);
});

test("SR37 (AC-SR12.5): the shared engine suite fails for an engine that writes to the checkpoint store while saying it keeps no checkpoint, and for one that throws", async () => {
  const writing: StageEngine = {
    advance: async (input) => {
      input.checkpoints.write("cp-1.json", { run_id: input.run.runId });
      return plainLoop().advance(input);
    },
  };
  const wrote = await engineSuite({ make: () => writing, keepsCheckpoint: false });
  assert.ok(wrote.length > 0 && wrote.every((line) => /writes to the checkpoint store by an engine that keeps none: got [1-9]/.test(line)), wrote.join("\n"));
  // The same engine, said to keep a checkpoint, is not held to that.
  assert.deepEqual(await engineSuite({ make: () => writing, keepsCheckpoint: true }), []);
  const throwing: StageEngine = { advance: async () => { throw new Error("the engine broke"); } };
  const threw = await engineSuite({ make: () => throwing, keepsCheckpoint: false });
  assert.ok(threw.some((line) => line.includes('got {"threw":"the engine broke"}')), threw.join("\n"));
});

test("SR37 (AC-SR3.3, AC-SR7.8, AC-SR12.2, AC-SR12.4, AC-SR12.5, FF-31.13): the plain loop passes every case of the shared engine suite", async () => {
  assert.deepEqual(ENGINE_CASES, ["a run with two pauses", "a failed intake", "a failed Author stage", "a blocked folder", "a bound of two steps", "a done stage named again"]);
  assert.deepEqual(await engineSuite({ make: () => plainLoop(), keepsCheckpoint: false }), []);
});

test("SR44 (AC-SR3.3, AC-SR7.8, AC-SR12.2, AC-SR12.4, FF-31.13): the LangGraph engine passes every case of the shared engine suite, as the plain loop does", async () => {
  assert.deepEqual(await engineSuite({ make: () => langGraphEngine(), keepsCheckpoint: true }), []);
});

test("SR37 (AC-SR12.5, AC-SR7.8): the plain loop never touches the checkpoint store, and its step bound is the port's own number", async () => {
  // A store that refuses every use: the plain loop is handed it and ends as it would with any other.
  const refusing = new Proxy(new MemoryCheckpoints(), { get: (_target, name) => { throw new Error(`the plain loop used the checkpoint store: ${String(name)}`); } });
  let asked = 0;
  const ending = await plainLoop().advance({
    run: { runId: "run-1", runDir: "/runs/run-1" },
    stages: { intake: async () => ({ stage: "intake", outcome: "done" }), author: async () => ({ stage: "author", outcome: "done" }), replay: async () => ({ stage: "replay", outcome: "done" }), report: async () => ({ stage: "report", outcome: "done" }) },
    route: () => (asked += 1) === 1 ? { next: "intake", mode: "start" } : { next: "done" },
    openPause: () => null,
    checkpoints: refusing,
    signal: new AbortController().signal,
    maxSteps: ENGINE_MAX_STEPS,
  });
  assert.deepEqual(ending, { kind: "done" });
  assert.equal(asked, 2, "the route was asked before the stage and after it");
  assert.equal(ENGINE_MAX_STEPS, 12);
});

test("SR37 (AC-SR12.5, AC-SR10.5, AC-SR3.3): the plain loop's source imports the engine port and the reasons and nothing else: no file system, no process, no adapter and no stage", () => {
  const file = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src/adapters/plain-loop/engine.ts");
  const text = fs.readFileSync(file, "utf8");
  assert.deepEqual(importsIn(text), ["../../ports/engine.js", "../../ports/run-commands.js", "../../ports/stage.js", "../../wire/reasons.js"]);
  // Bad example.
  assert.deepEqual(importsIn('import fs from "node:fs";\nimport type { A } from "../../ports/engine.js";\nconst x = await import("../langgraph/engine.js");\n'), ["../../ports/engine.js", "../langgraph/engine.js", "node:fs"]);
});

/** Every module a source text names in an import, sorted. Pure. */
export function importsIn(text: string): string[] {
  const code = text.replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
  return [...new Set([...code.matchAll(/\bfrom\s+"([^"]+)"|\bimport\s*\(\s*"([^"]+)"\s*\)|\bimport\s+"([^"]+)"/g)].map((match) => match[1] ?? match[2] ?? match[3] ?? ""))].sort();
}
