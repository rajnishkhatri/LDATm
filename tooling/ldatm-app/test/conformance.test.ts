import assert from "node:assert/strict";
import test from "node:test";

import { scriptedLoop, type Script } from "../src/adapters/scripted/loop.js";
import { retryingAdapter, staleToolsAdapter, throwingAdapter } from "./support/broken-adapters.js";
import { CLAUDE_SCENARIOS, claudeFactory } from "./support/claude-scenarios.js";
import { conformance, type LoopFactory, type Scenario } from "./support/conformance.js";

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
