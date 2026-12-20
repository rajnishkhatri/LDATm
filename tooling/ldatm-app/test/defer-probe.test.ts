import assert from "node:assert/strict";
import test from "node:test";

import type { PreToolUseHookInput } from "@anthropic-ai/claude-agent-sdk";

import { PROBE_ASK_INPUT, parseProbeArgs, runDeferProbe } from "../src/adapters/claude-sdk/defer-probe.js";
import { ASK_MATCHER, SKIP_DEFERRED_ON_RESUME, TURN_CAP, invokePreToolUseHook, registeredPreToolUseHooks, spendCap } from "../src/adapters/claude-sdk/options.js";
import { recallPrompt } from "../src/adapters/claude-sdk/resume.js";
import type { LoopEvent, QueryFn, QueryInput } from "../src/adapters/claude-sdk/stream.js";

// IB35: the probe's own logic, run against a stand-in for Claude Code. No model, no key, no device.
// The stand-in fires the registered PreToolUse hooks the way the hooks page describes the defer round trip
// (mirror:claude-code-hooks.md, "Defer a tool call for later"); the live run is what proves the SDK does.

const FIRST_COST = 0.02;
const FIRST_TURNS = 1;

function pre(toolInput: Record<string, unknown>, toolUseId: string): PreToolUseHookInput {
  return {
    hook_event_name: "PreToolUse",
    tool_name: ASK_MATCHER,
    tool_input: toolInput,
    tool_use_id: toolUseId,
    session_id: "sess-probe",
    transcript_path: "/tmp/probe-transcript",
    cwd: "/tmp/probe",
  };
}

/** Every registered PreToolUse hook on one ask call, combined by the hooks page's precedence. */
async function gate(input: QueryInput, toolInput: Record<string, unknown>, toolUseId = "toolu_probe"): Promise<string> {
  const decisions: string[] = [];
  for (const hook of registeredPreToolUseHooks(input.options)) {
    const out = await invokePreToolUseHook(hook, pre(toolInput, toolUseId), new AbortController().signal);
    const specific = out.hookSpecificOutput;
    if (specific?.hookEventName === "PreToolUse" && specific.permissionDecision) decisions.push(specific.permissionDecision);
  }
  // mirror:claude-code-hooks.md: deny > defer > ask > allow
  for (const decision of ["deny", "defer", "ask", "allow"]) if (decisions.includes(decision)) return decision;
  return "none";
}

/**
 * How the stand-in resumes. `rerun` follows the env-vars page: with `SKIP_DEFERRED_ON_RESUME` the paused call is
 * skipped and the model calls ask again (`toolu_probe2`); without it the paused call is replayed through the gate.
 * The others are the failures the probe must catch.
 */
type Resume = "rerun" | "answer-without-call" | "ignore-skip" | "changed-input";

/** Messages each resumed query's prompt stream sent, read after the result, as the SDK would keep reading. */
const streamed: number[] = [];

function emulated(onResume: Resume, firstCalls = true): { query: QueryFn; seen: QueryInput[] } {
  const seen: QueryInput[] = [];
  const query: QueryFn = (input) => {
    seen.push(input);
    return (async function* (): AsyncGenerator<LoopEvent> {
      const resumed = typeof input.options.resume === "string";
      const sessionId = resumed ? String(input.options.resume) : "sess-probe";
      yield { type: "session", session_id: sessionId };
      const base = { type: "result" as const, subtype: "success" as const, session_id: sessionId, is_error: false };
      if (!resumed) {
        if (!firstCalls) {
          yield { ...base, num_turns: 1, total_cost_usd: 0.01, stop_reason: "end_turn", result: "I did not call it." };
          return;
        }
        const decision = await gate(input, PROBE_ASK_INPUT);
        assert.equal(decision, "defer", "with no bound answer the real gate defers");
        yield {
          ...base,
          num_turns: FIRST_TURNS,
          total_cost_usd: FIRST_COST,
          stop_reason: "tool_deferred",
          deferred_tool_use: { id: "toolu_probe", name: ASK_MATCHER, input: { ...PROBE_ASK_INPUT } },
          result: "",
        };
        return;
      }
      if (onResume === "answer-without-call") {
        yield { ...base, num_turns: 2, total_cost_usd: 0.04, stop_reason: "end_turn", result: "No tool result." };
        return;
      }
      const skip = input.options.env?.[SKIP_DEFERRED_ON_RESUME] === "1" && onResume !== "ignore-skip";
      if (skip) assert.equal(input.prompt, recallPrompt("toolu_probe"), "a skipped call needs the recall prompt");
      const callId = skip ? "toolu_probe2" : "toolu_probe";
      const callInput = onResume === "changed-input" ? { ...PROBE_ASK_INPUT, reason: "A different reason." } : { ...PROBE_ASK_INPUT };
      const decision = await gate(input, callInput, callId);
      if (decision !== "allow") {
        yield {
          ...base,
          num_turns: 2,
          total_cost_usd: 0.03,
          stop_reason: "tool_deferred",
          deferred_tool_use: { id: callId, name: ASK_MATCHER, input: callInput },
          result: "",
        };
        return;
      }
      const ask = input.tools.find((item) => item.name === "ask");
      assert.ok(ask, "the stand-in server registers ask");
      const out = await ask.handler(callInput, {});
      const text = out.content.map((block) => (block.type === "text" ? block.text : "")).join("");
      const token = (JSON.parse(text) as { answer_token: string }).answer_token;
      yield { ...base, num_turns: 2, total_cost_usd: 0.05, stop_reason: "end_turn", result: token };
      if (typeof input.prompt !== "string") {
        let count = 0;
        for await (const _message of input.prompt) count += 1;
        streamed.push(count);
      }
    })();
  };
  return { query, seen };
}

function failing(report: Awaited<ReturnType<typeof runDeferProbe>>): string[] {
  return report.checks.filter((check) => !check.ok).map((check) => check.label);
}

test("IB35: recall, the default, skips the paused call, and the model's new call with the same input passes every check", async () => {
  const fake = emulated("rerun");
  const report = await runDeferProbe({ model: "model-m", stopLossUsd: 1, query: fake.query });
  assert.deepEqual(failing(report), []);
  assert.equal(report.passed, true);
  assert.equal(report.handler_runs, 1);
  assert.equal(seenOf(fake, 2).length, 2);
  const [first, second] = fake.seen as [QueryInput, QueryInput];
  assert.notEqual(first.prompt, "", "the first segment asks the model to call ask");
  assert.equal(first.options.permissionMode, "dontAsk");
  assert.equal(first.options.allowedTools?.includes(ASK_MATCHER), false, "ask has no allow rule; the gate is its only approver");
  assert.equal(first.options.maxBudgetUsd, spendCap(1));
  assert.equal(second.prompt, recallPrompt("toolu_probe"), "the runner's recall prompt, naming the paused call");
  assert.equal(second.options.env?.[SKIP_DEFERRED_ON_RESUME], "1", "the paused call is skipped, not replayed");
  assert.equal(first.options.env?.[SKIP_DEFERRED_ON_RESUME], undefined, "only the resume skips");
  assert.equal(report.resume_prompt, "recall");
  assert.equal(report.resume_skips_deferred, true);
  assert.equal(report.deferred_tool_use_id, "toolu_probe");
  assert.equal(second.options.resume, "sess-probe");
  assert.equal(second.options.permissionMode, "dontAsk", "a resume restores no permission mode, so dontAsk is passed again");
  assert.equal(second.options.maxBudgetUsd, spendCap(1) - FIRST_COST, "the cap minus the first segment's spend, as the runner does");
  assert.equal(second.options.maxTurns, TURN_CAP - FIRST_TURNS);
  assert.deepEqual(report.first, { session_id: "sess-probe", subtype: "success", stop_reason: "tool_deferred", num_turns: 1, total_cost_usd: 0.02 });
  assert.equal(report.second?.num_turns, 2, "the resumed result's figures are recorded as reported");
  assert.deepEqual(report.gate_calls.map((call) => [call.segment, call.tool_use_id, call.decision, call.input_matches_deferred]),
    [[1, "toolu_probe", "defer", true], [2, "toolu_probe2", "allow", true]]);
});

test("IB35: recall fails when Claude Code replays the paused call despite the switch", async () => {
  const fake = emulated("ignore-skip");
  const report = await runDeferProbe({ model: "model-m", stopLossUsd: 1, query: fake.query });
  assert.equal(report.passed, false);
  for (const label of ["deferred-call-skipped", "resume-gate-allows"]) {
    assert.ok(failing(report).includes(label), `${label} must fail, got ${failing(report).join(", ")}`);
  }
});

test("IB35: recall with a changed input defers again, runs nothing and fails", async () => {
  const fake = emulated("changed-input");
  const report = await runDeferProbe({ model: "model-m", stopLossUsd: 1, query: fake.query });
  assert.equal(report.passed, false);
  for (const label of ["resume-gate-allows", "handler-once", "model-got-result"]) {
    assert.ok(failing(report).includes(label), `${label} must fail, got ${failing(report).join(", ")}`);
  }
  assert.equal(failing(report).includes("deferred-call-skipped"), false);
  assert.equal(report.handler_runs, 0);
  assert.deepEqual(report.gate_calls.map((call) => [call.segment, call.decision, call.input_matches_deferred]),
    [[1, "defer", true], [2, "defer", false]]);
});

test("IB35: a resume that answers without running the deferred call fails the probe", async () => {
  const fake = emulated("answer-without-call");
  const report = await runDeferProbe({ model: "model-m", stopLossUsd: 1, query: fake.query });
  assert.equal(report.passed, false);
  for (const label of ["resume-gate-allows", "handler-once", "model-got-result"]) {
    assert.ok(failing(report).includes(label), `${label} must fail, got ${failing(report).join(", ")}`);
  }
  assert.equal(report.handler_runs, 0);
});

test("IB35: a first segment that never defers fails the probe and is not resumed", async () => {
  const fake = emulated("rerun", false);
  const report = await runDeferProbe({ model: "model-m", stopLossUsd: 1, query: fake.query });
  assert.equal(report.passed, false);
  assert.ok(failing(report).includes("first-deferred"));
  assert.equal(fake.seen.length, 1, "no resume without a deferred call");
  assert.equal(report.second, undefined);
});

test("IB35: a query that throws is a failed probe with the error recorded, not a crash", async () => {
  const query: QueryFn = () =>
    (async function* (): AsyncGenerator<LoopEvent> {
      yield { type: "session", session_id: "sess-probe" };
      throw new Error("Not logged in");
    })();
  const report = await runDeferProbe({ model: "model-m", stopLossUsd: 1, query });
  assert.equal(report.passed, false);
  assert.ok(failing(report).includes("first-deferred"));
  assert.match(report.first.error ?? "", /Not logged in/);
});

test("IB35: the probe takes --model and an optional --stop-loss-usd, and nothing that could carry a key", () => {
  assert.deepEqual(parseProbeArgs(["--model", "model-m"]), { model: "model-m", stopLossUsd: 1, resumePrompt: "recall" });
  assert.deepEqual(parseProbeArgs(["--model", "model-m", "--stop-loss-usd", "2"]), { model: "model-m", stopLossUsd: 2, resumePrompt: "recall" });
  assert.deepEqual(parseProbeArgs(["--model", "model-m", "--resume-prompt", "empty-string"]), { model: "model-m", stopLossUsd: 1, resumePrompt: "empty-string" });
  assert.deepEqual(parseProbeArgs(["--model", "model-m", "--resume-prompt", "open-stream"]), { model: "model-m", stopLossUsd: 1, resumePrompt: "open-stream" });
  assert.throws(() => parseProbeArgs(["--model", "model-m", "--resume-prompt", "hello"]), /resume-prompt/);
  assert.throws(() => parseProbeArgs([]), /--model/);
  assert.throws(() => parseProbeArgs(["--model", "model-m", "--stop-loss-usd", "0"]), /stop-loss-usd/);
  assert.throws(() => parseProbeArgs(["--model", "model-m", "--api-key", "x"]), /api-key|Unknown/i);
});

function seenOf(fake: { seen: QueryInput[] }, count: number): QueryInput[] {
  assert.equal(fake.seen.length, count, `expected ${count} query() calls`);
  return fake.seen;
}

// IB35 replan, owner-chosen ("Probe stream shapes"): run 1 showed `prompt: ""` closes the deferred call unrun.

test("IB35: --resume-prompt empty-stream resumes with a stream that sends no message", async () => {
  const fake = emulated("rerun");
  const before = streamed.length;
  const report = await runDeferProbe({ model: "model-m", stopLossUsd: 1, query: fake.query, resumePrompt: "empty-stream" });
  assert.deepEqual(failing(report), []);
  assert.equal(report.resume_prompt, "empty-stream");
  const second = fake.seen[1];
  assert.ok(second);
  assert.notEqual(typeof second.prompt, "string", "a stream, not a string");
  assert.equal(second.options.resume, "sess-probe");
  assert.equal(second.options.env?.[SKIP_DEFERRED_ON_RESUME], undefined, "a replay shape has no skip switch");
  assert.equal(report.resume_skips_deferred, false);
  assert.deepEqual(streamed.slice(before), [0], "the stream sent no message");
});

test("IB35: --resume-prompt open-stream holds the stream open until the result, then ends it with no message", async () => {
  const fake = emulated("rerun");
  const before = streamed.length;
  const report = await runDeferProbe({ model: "model-m", stopLossUsd: 1, query: fake.query, resumePrompt: "open-stream" });
  assert.deepEqual(failing(report), []);
  assert.equal(report.resume_prompt, "open-stream");
  assert.deepEqual(streamed.slice(before), [0], "the stream ended after the result, having sent nothing");
});

test("IB35: the empty-string shape resumes as run 1 did: no prompt, no skip switch, the paused call replayed", async () => {
  const fake = emulated("rerun");
  const report = await runDeferProbe({ model: "model-m", stopLossUsd: 1, query: fake.query, resumePrompt: "empty-string" });
  assert.deepEqual(failing(report), []);
  assert.equal(report.resume_prompt, "empty-string");
  assert.equal(fake.seen[1]?.prompt, "");
  assert.equal(fake.seen[1]?.options.env?.[SKIP_DEFERRED_ON_RESUME], undefined);
  assert.equal(fake.seen[1]?.options.env?.CLAUDE_CODE_DISABLE_AUTO_MEMORY, "1", "only the switch is removed");
  assert.deepEqual(report.gate_calls.map((call) => [call.segment, call.tool_use_id, call.decision]),
    [[1, "toolu_probe", "defer"], [2, "toolu_probe", "allow"]]);
  assert.equal(failing(report).includes("deferred-call-skipped"), false, "not a check on a replay shape");
  assert.equal(report.checks.some((check) => check.label === "deferred-call-skipped"), false);
});
