import assert from "node:assert/strict";
import test from "node:test";

import { scriptedLoop, type Script } from "../src/adapters/scripted/loop.js";
import { retryingAdapter, staleToolsAdapter, throwingAdapter } from "./support/broken-adapters.js";
import { CLAUDE_SCENARIOS, claudeFactory } from "./support/claude-scenarios.js";
import { conformance, type LoopFactory, type Scenario } from "./support/conformance.js";
import { LEAN_SCENARIOS, leanFactory } from "./support/lean-scenarios.js";

// The conformance suite (ADR 0028, rule 13), run for the scripted adapter and for three broken ones. No model, no key.

const SCRIPTS: Record<Scenario, Script["segments"]> = {
  finish: [{ start: "first", steps: [{ say: "I look first." }, { call: "observe", input: { step_index: 1 } }, { finalize: true }] }],
  pause_resume: [
    { start: "first", steps: [{ call: "observe", input: { step_index: 1 } }, { pause: "ask", input: { step_index: 1 } }] },
    { start: "resume", steps: [{ call: "stamp", input: {} }, { finalize: true }] },
  ],
  read: [
    { start: "first", steps: [{ pause: "ask", input: { step_index: 1 } }] },
    { start: "read", steps: [{ call: "act", input: { candidate_id: "row-1" } }, { pause: "ask", input: { step_index: 1 } }] },
  ],
  fault_usage_limit: [{ start: "first", steps: [{ call: "observe", input: { step_index: 1 } }, { fault: "usage_limit" }] }],
  fault_auth: [{ start: "first", steps: [{ call: "observe", input: { step_index: 1 } }, { fault: "auth" }] }],
  fault_refusal: [{ start: "first", steps: [{ call: "observe", input: { step_index: 1 } }, { fault: "refusal" }] }],
  many_turns: [{ start: "first", steps: [{ say: "one" }, { say: "two" }, { say: "three" }, { finalize: true }] }],
  stall: [{ start: "first", steps: [{ stall: true }] }],
};

const scripted: LoopFactory = (scenario) => scriptedLoop({ schema: 1, segments: SCRIPTS[scenario] });

test("ADR 0028 FF-28.4: the conformance suite passes for the scripted adapter", async () => {
  assert.deepEqual(await conformance(scripted), []);
});

test("ADR 0028 FF-28.4: the conformance suite fails for each of three broken adapters: one that calls a tool outside the set, one that retries a usage-limit fault, and one that throws where it should return a fault", async () => {
  const stale = await conformance(staleToolsAdapter(scripted));
  assert.ok(stale.some((line) => /^read: a read start reached a device tool: act/.test(line)), stale.join("\n"));
  const retrying = await conformance(retryingAdapter(scripted));
  assert.ok(retrying.some((line) => /^fault usage_limit: the segment was played 2 times/.test(line)), retrying.join("\n"));
  const throwing = await conformance(throwingAdapter(scripted));
  assert.ok(throwing.some((line) => /^fault usage_limit: run threw/.test(line)), throwing.join("\n"));
});

// FF-28.12 (spec ldatm-author-claude-adapter, AC-CA4.1, AC-CA4.2): the same suite over the Claude adapter, each scenario a
// faked query() (test/support/claude-scenarios.ts). No model, no key.

test("ADR 0028 FF-28.12: the conformance suite passes for the Claude adapter with a faked query() for each scenario, and fails when a scenario is missing", async () => {
  // The bad example: a read start that never reads plays the finish scenario instead, and the suite says so.
  const noRead = await conformance(claudeFactory({ ...CLAUDE_SCENARIOS, read: CLAUDE_SCENARIOS.finish }));
  assert.ok(noRead.some((line) => /^read: the first segment ended finalized, not paused/.test(line)), noRead.join("\n"));
  assert.deepEqual(await conformance(claudeFactory()), []);
});

test("ADR 0028 FF-28.12: the conformance suite fails for each of the three broken adapters wrapped around the Claude adapter", async () => {
  const claude = claudeFactory();
  const stale = await conformance(staleToolsAdapter(claude));
  assert.ok(stale.some((line) => /^read: a read start reached a device tool: act/.test(line)), stale.join("\n"));
  const retrying = await conformance(retryingAdapter(claude));
  assert.ok(retrying.some((line) => /^fault usage_limit: the segment was played 2 times/.test(line)), retrying.join("\n"));
  const throwing = await conformance(throwingAdapter(claude));
  assert.ok(throwing.some((line) => /^fault usage_limit: run threw/.test(line)), throwing.join("\n"));
});

// FF-30.1 (spec ldatm-author-lean-loop, AC-LL8.1; plan §3.6): the same suite over the lean adapter, each scenario a list
// of endpoint answers behind a fake fetch (test/support/lean-scenarios.ts). No model, no key, no address.

test("ADR 0030 FF-30.1: the conformance suite passes for the lean adapter in all eight scenarios, with a new adapter object for the resume, and fails for each of the three broken wrappers around it", async (t) => {
  // Every model call goes to the fake the factory hands the client. The real `fetch` is never called.
  const real = t.mock.method(globalThis, "fetch", () => Promise.reject(new Error("a conformance run called the real fetch")));
  const scenarios: Scenario[] = ["finish", "pause_resume", "read", "fault_usage_limit", "fault_auth", "fault_refusal", "many_turns", "stall"];
  assert.deepEqual(Object.keys(LEAN_SCENARIOS).sort(), [...scenarios].sort());

  // Red first: the three broken wrappers, each around a working lean adapter, and each found.
  const stale = await conformance(staleToolsAdapter(leanFactory().factory));
  assert.ok(stale.some((line) => /^read: a read start reached a device tool: act/.test(line)), stale.join("\n"));
  const retrying = await conformance(retryingAdapter(leanFactory().factory));
  assert.ok(retrying.some((line) => /^fault usage_limit: the segment was played 2 times/.test(line)), retrying.join("\n"));
  const throwing = await conformance(throwingAdapter(leanFactory().factory));
  assert.ok(throwing.some((line) => /^fault usage_limit: run threw/.test(line)), throwing.join("\n"));
  // And a bad example of the factory itself: a read scenario that never pauses plays the finish scenario, and the suite says so.
  const noRead = await conformance(leanFactory({ ...LEAN_SCENARIOS, read: LEAN_SCENARIOS.finish }).factory);
  assert.ok(noRead.some((line) => /^read: the first segment ended finalized, not paused/.test(line)), noRead.join("\n"));

  const lean = leanFactory();
  assert.deepEqual(await conformance(lean.factory), []);
  // AC-LL8.1: the resume ran in an adapter object of its own, from the token and the store the first one left.
  assert.ok(lean.made.pause_resume >= 2, `pause_resume was played by ${lean.made.pause_resume} adapter object(s)`);
  for (const scenario of scenarios) assert.ok(lean.made[scenario] >= 1, `${scenario} was never played`);
  assert.equal(real.mock.callCount(), 0);
});
