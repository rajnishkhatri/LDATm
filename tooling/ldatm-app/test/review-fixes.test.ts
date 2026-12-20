import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { claudeIntake } from "../src/adapters/claude-sdk/intake.js";
import { claudeLoop } from "../src/adapters/claude-sdk/loop.js";
import { recallPrompt } from "../src/adapters/claude-sdk/resume.js";
import type { LoopEvent, QueryFn, QueryInput } from "../src/adapters/claude-sdk/stream.js";
import { SCRIPTED_LABEL } from "../src/adapters/scripted/loop.js";
import { parseAuthorArgs } from "../src/args.js";
import { claudeRun } from "../src/cli.js";
import type { AuthorLoop, SegmentInput } from "../src/ports/author-loop.js";
import type { IntakeAgent } from "../src/ports/intake-agent.js";
import type { ToolDispatcher } from "../src/ports/tool-dispatcher.js";
import type { TraceSink } from "../src/ports/trace-sink.js";
import { drive } from "../src/stages/drive.js";
import type { ExecFileFn } from "../src/tools.js";
import type { RowBody } from "../src/wire/events.js";
import { HELPERS_DIR } from "./support/contract.js";
import { fakeHelpers, flag, pausesAgain, resumes } from "./support/fake-helpers.js";
import { argv, handTimer, inWorld, result, scripted, type World } from "./support/world.js";

// The fix round after the Stage-7 review of track A, step 1 (task list, "Phase 8 — Convergence", CAF1 to CAF5; review hand-over findings 1 to 5).
// Each test was seen failing against the code at a69a2c0 before its fix. Every run here is faked: the helpers, the
// query and the clock are written by hand, no model is called and no key is needed. These runs go through the
// composition root's `claudeRun` directly, not the parity recorder, so the parity file is not touched.

/** What the SDK does once its abort controller fires: the iteration rejects. */
function throwIfAborted(input: QueryInput): void {
  if (input.options.abortController?.signal.aborted) {
    const err = new Error("Claude Code process aborted by user");
    err.name = "AbortError";
    throw err;
  }
}

function readJson(file: string): Record<string, unknown> {
  return JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, unknown>;
}

/** One faked run on the Claude path, as the composition root wires it, with the driver's rows kept. */
async function claudePath(box: World, ports: { execFile: ExecFileFn; query: QueryFn; timer?: ReturnType<typeof handTimer>["timer"] }, more: string[] = []) {
  const rows: RowBody[] = [];
  const logs: string[] = [];
  const args = parseAuthorArgs(argv(box, ...more));
  const ran = await claudeRun(args, { allowlistPath: box.allowlist, log: (line) => logs.push(line), timer: handTimer().timer, ...ports }, (row) => rows.push(row)).run(async () => true, new AbortController().signal);
  return { ran, rows, logs };
}

// --- Finding 1: a tool call made after the adapter's own time cap runs no helper, and the first ending wins. ---

test("CAF1 finding 1: tool calls made after the adapter's time cap fired run no helper; each is listed with exit 2, and the run ends stop_loss_minutes", async () => {
  await inWorld(async (box) => {
    const clock = handTimer();
    const helpers = fakeHelpers();
    const said: Array<{ isError: boolean; text: string }> = [];
    const { query } = scripted(async function* (call, input) {
      yield { type: "session", session_id: "sess-clock" };
      clock.fire();
      // The SDK may still run the handlers of calls it had already sent, after the abort.
      said.push(await call("observe", { step_index: 0 }));
      said.push(await call("finalize"));
      throwIfAborted(input);
      yield result("success");
    });
    const { ran } = await claudePath(box, { execFile: helpers.execFile, query, timer: clock.timer });
    assert.deepEqual(helpers.subs().filter((sub) => sub === "observe" || sub === "finalize"), [], "no helper ran after the stop");
    assert.equal(ran.exit, 3);
    const record = readJson(path.join(box.run, "agent-session.json"));
    assert.equal(record.ended_by, "stop_loss_minutes");
    assert.deepEqual(record.tool_calls, [{ name: "observe", exit_code: 2 }, { name: "finalize", exit_code: 2 }]);
    assert.ok(said.every((out) => out.isError && out.text.includes("was not run: the run already ended")), JSON.stringify(said));
  });
});

test("CAF1 finding 1: a call in flight when the time cap fires, whose helper then ends the run, doesn't replace stop_loss_minutes: the first ending wins", async () => {
  await inWorld(async (box) => {
    const clock = handTimer();
    let release = (): void => {};
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    const fake = fakeHelpers({ observe: { code: 4, stdout: "resolve_studio: step 0 has no row a person named" } });
    // A helper that finishes as the abort comes: it answers after the clock fired.
    const execFile: ExecFileFn = async (file, args, options) => {
      if (args.includes("observe")) await held;
      return fake.execFile(file, args, options);
    };
    const { query } = scripted(async function* (call, input) {
      yield { type: "session", session_id: "sess-clock" };
      const pending = call("observe", { step_index: 0 });
      await new Promise((resolve) => setImmediate(resolve));
      clock.fire();
      release();
      await pending;
      throwIfAborted(input);
      yield result("success");
    });
    const { ran } = await claudePath(box, { execFile, query, timer: clock.timer });
    assert.equal(ran.exit, 3);
    const record = readJson(path.join(box.run, "agent-session.json"));
    assert.equal(record.ended_by, "stop_loss_minutes");
    assert.deepEqual(record.tool_calls, [{ name: "observe", exit_code: 4 }]);
    assert.match(String(readJson(path.join(box.run, "author-meta.json")).failure_reason), /^stop_loss_minutes: /);
  });
});

// --- Finding 2: after a read segment ends on a deferred ask, the device segment recalls the first paused call. ---

const ASK_INPUT = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The site title row shows the My Site screen.", reason: "No row says My Site.", rows: ["site-title-button"], observe_path: "sources/observe-0002.xml" };
const PAUSED_ASK = { id: "toolu_01", name: "mcp__ldatm__ask", input: ASK_INPUT };

function pausedOnAsk(box: World): void {
  const state = { open: { kind: "ask", id: "ask-0001" }, arm: "C", session_id: "sess-1", committed_steps: 1, paused_at: "2026-12-20T12:00:00Z", spend_usd: 1.5, turns: 4, deferred_tool_use: PAUSED_ASK };
  fs.writeFileSync(path.join(box.run, "pause-state.json"), `${JSON.stringify(state)}\n`);
  fs.writeFileSync(path.join(box.run, "agent-session.json"), `${JSON.stringify({ session_id: "sess-1", turn_count: 4, spend_usd: 1.5, ended_by: "tool_deferred", active_s: 600, tool_calls: [{ name: "observe", exit_code: 0 }] })}\n`);
  fs.writeFileSync(path.join(box.run, "deferred-tool-use.json"), JSON.stringify(ASK_INPUT));
}

test("CAF2 finding 2: after a read segment ends on a deferred ask, the device segment recalls the first paused call, and a lost call pauses again on it", async () => {
  await inWorld(async (box) => {
    pausedOnAsk(box);
    let read = false;
    const helpers = fakeHelpers({
      // The answer is to be read first; once the read segment has run, it is bound.
      "ask-status": () => ({ code: 0, stdout: JSON.stringify(read ? { status: "answered", ask_id: "ask-0001", summary: "Go on." } : { status: "to_read", ask_id: "ask-0001" }) }),
      pause: (call) => {
        read = true;
        return pausesAgain()(call);
      },
      resume: resumes(),
    });
    const { query, seen } = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      if (seen.length === 1) {
        // The read segment: the model calls ask with a changed input, and the gate defers that new call.
        yield result("success", { stop_reason: "tool_deferred", deferred_tool_use: { id: "toolu_09", name: "mcp__ldatm__ask", input: { ...ASK_INPUT, proposal: "Another." } }, num_turns: 1, total_cost_usd: 1.6 });
        return;
      }
      // The device segment: the resumed session lost the deferred tool.
      yield result("success", { stop_reason: "tool_deferred_unavailable", num_turns: 1, total_cost_usd: 1.7 });
    });
    const { ran } = await claudePath(box, { execFile: helpers.execFile, query }, ["--resume"]);
    assert.equal(seen.length, 2, "a read segment, then a device segment");
    assert.equal(seen[1]?.prompt, recallPrompt("toolu_01"), "the device segment recalls the call the run paused on");
    const pauses = helpers.calls.filter((call) => call.sub === "pause");
    assert.equal(pauses.length, 2, "one pause after the read segment, one after the lost call");
    assert.equal(flag(pauses[1]?.args ?? [], "--tool-use-id"), "toolu_01", "the pause names the call the proposal file holds");
    assert.equal(ran.exit, 5);
  });
});

// --- Finding 3 (a): on the Claude path a tool row carries the turn its call came in. ---

test("CAF3 finding 3a: a turn's words reach the sink before its first tool call, so its tool rows carry that turn", async () => {
  await inWorld(async (box) => {
    const helpers = fakeHelpers();
    const { query } = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-1" };
      yield { type: "step", session_id: "sess-1" };
      yield { type: "words", session_id: "sess-1", blocks: [{ kind: "text", text: "I look at the screen first." }], typed: [], stop_reason: "tool_use" };
      await call("observe", { step_index: 0 });
      yield { type: "step", session_id: "sess-1" };
      yield { type: "words", session_id: "sess-1", blocks: [{ kind: "text", text: "Then I finish." }], typed: [], stop_reason: "tool_use" };
      await call("finalize");
      yield result("success", { num_turns: 2 });
    });
    const { rows } = await claudePath(box, { execFile: helpers.execFile, query });
    const seen = rows.filter((row) => row.type === "model_turn" || row.type === "tool_call" || row.type === "tool_result").map((row) => `${row.type}:${String((row as { name?: string }).name ?? "")}:${String((row as { turn?: number }).turn)}`);
    assert.deepEqual(seen, ["model_turn::1", "tool_call:observe:1", "tool_result:observe:1", "model_turn::2", "tool_call:finalize:2", "tool_result:finalize:2"]);
  });
});

// --- Finding 4: the intake agent's words are model rows, with the part intake_agent (AC-CA5.2). ---

function sinkRows(): TraceSink & { rows: Array<Record<string, unknown>> } {
  const rows: Array<Record<string, unknown>> = [];
  return { rows, modelTurn: (row) => rows.push({ type: "model_turn", ...row }), thinking: (row) => rows.push({ type: "thinking", ...row }) };
}

test("CAF4 finding 4: the Claude intake seam hands the sink one row per text and thinking block, with the part intake_agent, the turn and the stop reason", async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "aa-caf1-intake-"));
  try {
    const runs = path.join(root, "runs");
    const testPath = path.join(root, "corpus", "gallery-block.md");
    fs.mkdirSync(path.dirname(testPath), { recursive: true });
    fs.writeFileSync(testPath, "1. Navigate to the \"My Site\" tab.\n");
    const earlier = path.join(runs, "run-20261201-000000-gallery-block");
    fs.mkdirSync(earlier, { recursive: true });
    fs.writeFileSync(path.join(earlier, "intake.json"), JSON.stringify({ target: { platform: "ios", build: { bundle_id: "org.wordpress" } }, test_source: { path: testPath } }));
    fs.writeFileSync(path.join(earlier, "verdict.json"), JSON.stringify({ verdict: "PASS" }));
    fs.writeFileSync(path.join(earlier, "gallery-block.py"), "tap('floatingCreateButton')");
    const current = path.join(runs, "run-20261220-000000-gallery-block-now");
    fs.mkdirSync(current, { recursive: true });
    const seen: QueryInput[] = [];
    const query: QueryFn = (input) => {
      seen.push(input);
      return (async function* (): AsyncGenerator<LoopEvent> {
        yield { type: "session", session_id: "sess-i" };
        yield { type: "step", session_id: "sess-i" };
        yield { type: "words", session_id: "sess-i", blocks: [{ kind: "thinking", text: "One earlier run passed." }, { kind: "text", text: "I read its script." }], typed: [], stop_reason: "end_turn" };
        yield { type: "result", subtype: "success", session_id: "sess-i", num_turns: 1, total_cost_usd: 0.05, is_error: false };
      })();
    };
    const trace = sinkRows();
    const ran = await claudeIntake({ query, timer: handTimer().timer })({ runDir: current, prose: "1. Navigate to the \"My Site\" tab.\n", testPath, platform: "ios", appId: "org.wordpress", modelId: "model-m", caps: { usd: 1, ms: 60_000 }, trace, signal: new AbortController().signal });
    assert.equal(seen.length, 1, "an earlier run was found, so the intake agent made its query");
    assert.equal(ran.usage.usd, 0.05);
    assert.deepEqual(trace.rows, [
      { type: "thinking", part: "intake_agent", turn: 1, text: "One earlier run passed." },
      { type: "model_turn", part: "intake_agent", turn: 1, text: "I read its script.", stopReason: "end_turn" },
    ]);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("CAF4 finding 4: the driver hands the intake seam a sink whose rows reach the run's rows", async () => {
  await inWorld(async (box) => {
    const helpers = fakeHelpers();
    const rows: RowBody[] = [];
    const intake: IntakeAgent = async (input) => {
      input.trace.thinking({ part: "intake_agent", turn: 1, text: "Looking at one run." });
      input.trace.modelTurn({ part: "intake_agent", turn: 1, text: "One candidate.", stopReason: "end_turn" });
      const report = { schema_version: 1, written_at: "2026-12-20T00:00:00Z", outcome: "ready", reason: null, model: "m", session_id: "sess-i", cost_usd: 0, turns: 1, duration_ms: 0, hide_same_test: false, runs: [], intent: null, candidates: [], dropped: [], earlier_answers: [], dropped_answers: [], open_questions: [] };
      return { report, usage: { usd: 0, ms: 0 }, outcome: "ready" };
    };
    const loop: AuthorLoop = {
      label: SCRIPTED_LABEL,
      capabilities: () => ({ pause: false, read: false, thinking: false, spend: "none" }),
      run: async () => ({ usage: { turns: 0, usd: 0, ms: 0 }, kind: "stopped", reason: "ended_without_finalize" }),
      cancel: async () => {},
    };
    await drive({
      args: { runDir: box.run, subjectsRoot: box.subjects, model: "model-m" },
      loop,
      loopName: "scripted",
      helpers: { execFile: helpers.execFile, allowlistPath: box.allowlist, pythonCmd: "python3", appiumPython: "python3", helpersDir: HELPERS_DIR },
      caps: { turns: 150, readTurns: 6, spendCap: (usd) => usd },
      rows: (row) => rows.push(row),
      intake,
    })(async () => true, new AbortController().signal);
    assert.deepEqual(rows.filter((row) => row.type === "thinking" || row.type === "model_turn"), [
      { type: "thinking", part: "intake_agent", turn: 1, text: "Looking at one run.", cut: false },
      { type: "model_turn", part: "intake_agent", turn: 1, text: "One candidate.", cut: false, stop_reason: "end_turn" },
    ]);
  });
});

// --- Finding 5: typed text is redacted as whole values, never inside a word or inside a marker already placed. ---

test("CAF5 finding 5: a short typed value is [typed] only where it stands alone, and a later value never lands inside a [typed] marker", async () => {
  const rows: Array<Record<string, unknown>> = [];
  const trace: TraceSink = { modelTurn: (row) => rows.push(row), thinking: (row) => rows.push(row) };
  const tools: ToolDispatcher = {
    allowed: ["act"],
    askState: async () => ({ status: "answered" }),
    call: async () => ({ ok: true, text: "{}", helper: { exit_code: 0, stdout: "{}" } }),
  };
  const query: QueryFn = (input) =>
    (async function* (): AsyncGenerator<LoopEvent> {
      yield { type: "session", session_id: "sess-1" };
      yield { type: "step", session_id: "sess-1" };
      yield { type: "words", session_id: "sess-1", blocks: [], typed: ["e", "hello"], stop_reason: "tool_use" };
      const act = input.tools.find((item) => item.name === "act");
      assert.ok(act);
      await act.handler({ step_index: 0, candidate_id: "c1", rung: "id", gesture: "type", text: "e" }, {});
      yield { type: "step", session_id: "sess-1" };
      yield { type: "words", session_id: "sess-1", blocks: [{ kind: "text", text: "I typed e and hello, and now I will tap the result." }], typed: [], stop_reason: "end_turn" };
      yield { type: "result", subtype: "success", session_id: "sess-1", num_turns: 2, total_cost_usd: 0.1, is_error: false };
    })();
  const segment: SegmentInput = { runId: "run-1", runDir: os.tmpdir(), modelId: "model-m", systemPrompt: "S", start: { kind: "first", message: "Go." }, caps: { turns: 40, usd: 5, ms: 60_000 }, tools, trace, signal: new AbortController().signal };
  await claudeLoop({ query, timer: handTimer().timer }).run(segment);
  assert.deepEqual(rows.map((row) => row.text), ["I typed [typed] and [typed], and now I will tap the result."]);
});
