import assert from "node:assert/strict";
import http from "node:http";
import https from "node:https";
import net from "node:net";
import test from "node:test";

// Spec ldatm-stage-runner, AC-SR10.1 and AC-SR10.2, FF-31.7 (task SR41): with tracing asked for by the shell, the
// LangGraph engine attaches no tracer and makes no outbound call. This file is its own process, as every test file
// is, so what it sets in the environment and what it counts reach no other test.
//
// The order matters and is the point: the shell's setting is in place before any LangChain module is loaded, and the
// adapter's modules are loaded by `import()` inside the test, after it. The one module of the adapter the test loads
// is the engine, so an engine that stopped importing the switch first would leave the shell's setting in place and
// fail here. It is one test because a module is loaded once in a process: a second test could not ask again.

const FOUR = ["LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING", "LANGCHAIN_TRACING"] as const;

/** Every way out of the process, counted and refused: nothing in this file reaches a network address. */
const outbound = { fetch: 0, httpRequest: 0, httpsRequest: 0, socketConnect: 0 };
const refuse = (way: keyof typeof outbound) => (): never => {
  outbound[way] += 1;
  throw new Error(`an outbound call was tried: ${way}`);
};
globalThis.fetch = refuse("fetch");
http.request = refuse("httpRequest");
https.request = refuse("httpsRequest");
net.Socket.prototype.connect = refuse("socketConnect");

/** The handlers LangChain would attach to a run started now, by name. */
async function handlers(): Promise<string[]> {
  const { CallbackManager } = await import("@langchain/core/callbacks/manager");
  return CallbackManager.configure()?.handlers.map((handler) => handler.name) ?? [];
}

test("SR41 (AC-SR10.1, AC-SR10.2, FF-31.7): with tracing asked for in the environment, the LangGraph engine attaches no tracer, and a start and a resume through it make no outbound call", async () => {
  // What the switch is for: each of the four variables, alone, attaches the tracer that posts to the hosted platform.
  for (const name of FOUR) {
    for (const other of FOUR) delete process.env[other];
    process.env[name] = "true";
    assert.deepEqual(await handlers(), ["langchain_tracer"], name);
  }
  // The shell asks with all four.
  for (const name of FOUR) process.env[name] = "true";
  assert.deepEqual(await handlers(), ["langchain_tracer"]);

  // Loading the engine is what switches it off: its first import is the switch.
  const { langGraphEngine } = await import("../src/adapters/langgraph/engine.js");
  for (const name of FOUR) assert.equal(process.env[name], "false", name);
  assert.deepEqual(await handlers(), []);
  const off = await import("../src/adapters/langgraph/tracing-off.js");
  assert.deepEqual([...off.TRACING_VARIABLES].sort(), [...FOUR].sort());

  // A start that pauses, and a resume that goes to the run's end, over the real checkpoint files.
  const { World } = await import("./support/engine-world.js");
  const world = new World(["author", "replay", "report"]);
  world.asks = { author: [{ kind: "ask", id: "ask-1" }] };
  assert.equal((await world.advance(langGraphEngine())).kind, "paused");
  assert.deepEqual(outbound, { fetch: 0, httpRequest: 0, httpsRequest: 0, socketConnect: 0 }, "after the start");
  world.answer();
  assert.deepEqual(await world.advance(langGraphEngine()), { kind: "done" });
  assert.deepEqual(world.calls, ["author", "replay", "report"]);
  // What a tracer sends, it sends after the run: it is given the moment it would have used.
  await new Promise((resolve) => setTimeout(resolve, 300));
  assert.deepEqual(outbound, { fetch: 0, httpRequest: 0, httpsRequest: 0, socketConnect: 0 }, "after the resume");
  assert.deepEqual(await handlers(), []);
});
