import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { SCRIPTED_LABEL, scriptedLoop, type Script } from "../src/adapters/scripted/loop.js";
import type { AuthorLoop, SegmentInput, SegmentOutcome } from "../src/ports/author-loop.js";
import type { IntakeAgent } from "../src/ports/intake-agent.js";
import type { LoopRun } from "../src/ports/stage.js";
import { parseAuthorArgs } from "../src/args.js";
import { runClaudeEnded } from "./support/claude-run.js";
import { drive, type DriveInput } from "../src/stages/drive.js";
import { HELPERS_DIR } from "./support/contract.js";
import { askOpens, askStatus, fakeHelpers, flag, pausesAgain, resumes, type FakeScript } from "./support/fake-helpers.js";
import { argv, handTimer, inWorld, result, scripted, type World } from "./support/world.js";

// The driver over the port (ADR 0028, rules 8 and 9; spec ldatm-author-port, AC-AP7.3, AC-AP7.11). Fake helpers stand
// in for the Python ones, so no device is reached, and the loop is scripted, so no model is called.

/** The input the deferred ask carries on both paths: the same proposal, so the two pause files can be compared. */
const ASK_INPUT = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The site title row shows the My Site screen.", reason: "No row says My Site.", rows: ["site-title-button"], observe_path: "sources/observe-0002.xml" };

function driveInput(box: World, loop: AuthorLoop, helpers: ReturnType<typeof fakeHelpers>, more: string[] = []): DriveInput {
  return {
    args: parseAuthorArgs(argv(box, ...more)),
    loop,
    loopName: "scripted",
    helpers: { execFile: helpers.execFile, allowlistPath: box.allowlist, pythonCmd: "python3", appiumPython: "python3", helpersDir: HELPERS_DIR },
    caps: { turns: 150, readTurns: 6, spendCap: (usd) => usd },
    rows: () => {},
  };
}

async function driven(input: DriveInput): Promise<LoopRun> {
  return drive(input)(async () => true, new AbortController().signal);
}

/** A loop that counts its segments and plays nothing. */
function counting(): { loop: AuthorLoop; segments: SegmentInput[] } {
  const segments: SegmentInput[] = [];
  return {
    segments,
    loop: {
      label: SCRIPTED_LABEL,
      capabilities: () => ({ pause: true, read: true, thinking: false, spend: "none" }),
      run: async (segment) => {
        segments.push(segment);
        return { usage: { turns: 0, usd: 0, ms: 0 }, kind: "stopped", reason: "ended_without_finalize" };
      },
      cancel: async () => {},
    },
  };
}

const PAUSE_HELPERS: FakeScript = { "ask-open": askOpens(), "ask-status": askStatus("unasked"), pause: pausesAgain(), resume: resumes() };

test("AP84 (AC-AP7.11): a pause through the port writes what the runner's pause writes, through the same helper", async () => {
  let claude: { exit: number; askOpen: string[]; proposal: string } | undefined;
  await inWorld(async (box) => {
    const helpers = fakeHelpers(PAUSE_HELPERS);
    const query = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      yield result("success", { stop_reason: "tool_deferred", deferred_tool_use: { id: "toolu_01", name: "mcp__ldatm__ask", input: ASK_INPUT } });
    }).query;
    const ran = await runClaudeEnded(parseAuthorArgs(argv(box)), { execFile: helpers.execFile, query, timer: handTimer().timer, allowlistPath: box.allowlist, log: () => {} });
    const opened = helpers.calls.find((call) => call.sub === "ask-open");
    assert.ok(opened);
    claude = { exit: ran.exit, askOpen: opened.args.map((arg) => arg.split(box.run).join("<run>")), proposal: fs.readFileSync(path.join(box.run, "deferred-tool-use.json"), "utf8") };
  });
  await inWorld(async (box) => {
    const helpers = fakeHelpers(PAUSE_HELPERS);
    const script: Script = { schema: 1, segments: [{ start: "first", steps: [{ say: "I ask." }, { pause: "ask", input: ASK_INPUT }] }] };
    const ran = await driven(driveInput(box, scriptedLoop(script), helpers));
    assert.equal(ran.exit, 5);
    assert.deepEqual(ran.ending, { kind: "deferred" });
    assert.equal(ran.exit, claude?.exit);
    const opened = helpers.calls.find((call) => call.sub === "ask-open");
    assert.ok(opened, "the pause went through the helper's ask-open");
    const ours = opened.args.map((arg) => arg.split(box.run).join("<run>"));
    // The same flags in the same order. The values that name the loop's own words differ: the session id holds the
    // token (plan §3.4), the call id is the script's, and the tool name is the port's.
    const names = (args: readonly string[]) => args.filter((arg) => arg.startsWith("--"));
    assert.deepEqual(names(ours), names(claude?.askOpen ?? []));
    for (const same of ["--run-dir", "--step-index", "--proposal", "--arm"]) assert.equal(flag(ours, same), flag(claude?.askOpen ?? [], same), same);
    assert.equal(flag(ours, "--session-id"), `${SCRIPTED_LABEL}:1`);
    assert.equal(fs.readFileSync(path.join(box.run, "deferred-tool-use.json"), "utf8"), claude?.proposal);
    const state = JSON.parse(fs.readFileSync(path.join(box.run, "pause-state.json"), "utf8")) as { open: unknown; session_id: string };
    assert.deepEqual(state.open, { kind: "ask", id: "ask-0001" });
    assert.ok(!fs.existsSync(path.join(box.run, "resume-token.json")), "no new pause file");
  });
});

test("AP84 (AC-AP7.3): a resume whose pause another loop wrote is refused with exit 2, and the loop is called zero times", async () => {
  for (const session of ["sess-1", "ldatm-app:sess-1", "ldatm-app/other:1", ""]) {
    await inWorld(async (box) => {
      fs.writeFileSync(path.join(box.run, "pause-state.json"), JSON.stringify({ open: { kind: "ask", id: "ask-0001" }, arm: "C", session_id: session, spend_usd: 0.5, turns: 3 }));
      const helpers = fakeHelpers(PAUSE_HELPERS);
      const spy = counting();
      const ran = await driven(driveInput(box, spy.loop, helpers, ["--resume"]));
      assert.equal(ran.exit, 2, session);
      assert.deepEqual(ran.ending, { kind: "gate_refused" });
      assert.equal(spy.segments.length, 0, `${session}: the loop was called`);
      assert.deepEqual(helpers.subs().filter((sub) => sub !== "schema_check"), [], `${session}: a helper ran after the refusal`);
    });
  }
});

test("AP84: a read start gets ask and read_answer only, as on the Claude path; then the resume gets the eight tools and what is left of the caps", async () => {
  await inWorld(async (box) => {
    fs.writeFileSync(path.join(box.run, "pause-state.json"), JSON.stringify({ open: { kind: "ask", id: "ask-0001" }, arm: "C", session_id: `${SCRIPTED_LABEL}:1`, spend_usd: 0.5, turns: 3 }));
    let byId = 0;
    const helpers = fakeHelpers({ ...PAUSE_HELPERS, "ask-status": (call) => ({ code: 0, stdout: JSON.stringify({ status: call.args.includes("--ask-id") ? (byId++ === 0 ? "to_read" : "answered") : "to_read" }) }) });
    const seen: Array<{ kind: string; allowed: readonly string[]; turns: number }> = [];
    const inner = scriptedLoop({
      schema: 1,
      segments: [
        { start: "first", steps: [{ pause: "ask", input: ASK_INPUT }] },
        { start: "read", steps: [{ call: "ask", input: ASK_INPUT }, { call: "act", input: { candidate_id: "row-1" } }] },
        { start: "resume", steps: [{ finalize: true }] },
      ],
    });
    const loop: AuthorLoop = { ...inner, label: inner.label, run: (segment) => { seen.push({ kind: segment.start.kind, allowed: segment.tools.allowed, turns: segment.caps.turns }); return inner.run(segment); } };
    const ran = await driven(driveInput(box, loop, helpers, ["--resume"]));
    assert.deepEqual(seen.map((item) => item.kind), ["read", "resume"]);
    assert.deepEqual(seen[0]?.allowed, ["ask", "read_answer"]);
    assert.equal(seen[0]?.turns, 6, "a read start gets the read segment's cap");
    assert.deepEqual([...(seen[1]?.allowed ?? [])].sort(), ["act", "ask", "finalize", "lint", "observe", "read_answer", "stamp", "write_plan"]);
    assert.ok((seen[1]?.turns ?? 0) < 150, "the resume gets what is left of the turn cap");
    assert.equal(helpers.subs().includes("act"), false, "the read start reached no device tool");
    assert.ok(helpers.subs().includes("pause"), "the read segment's use was recorded through the pause helper");
    assert.equal(ran.exit, 0);
    assert.deepEqual(ran.ending, { kind: "authored" });
  });
});

// Task CA42 (spec ldatm-author-claude-adapter, AC-CA7, AC-CA3.5, AC-CA1.4, AC-CA3.3): what the one driver took in
// from the runner. A spy loop stands in for an adapter, so no model is called.

/** A loop that records its segments and ends each as `outcome` says. */
function spyLoop(label: string, spend: "reported" | "none", outcome: (segment: SegmentInput) => SegmentOutcome): { loop: AuthorLoop; segments: SegmentInput[] } {
  const segments: SegmentInput[] = [];
  return {
    segments,
    loop: {
      label,
      capabilities: () => ({ pause: true, read: true, thinking: true, spend }),
      run: async (segment) => {
        segments.push(segment);
        return outcome(segment);
      },
      cancel: async () => {},
    },
  };
}

/** An intake report as the seam returns it, with only what the driver reads. */
function intakeReport(costUsd: number): Record<string, unknown> {
  return { schema_version: 1, written_at: "2026-12-20T00:00:00Z", outcome: "ready", reason: null, model: "m", session_id: "sess-i", cost_usd: costUsd, turns: 1, duration_ms: 0, hide_same_test: false, runs: [], intent: null, candidates: [], dropped: [], earlier_answers: [], dropped_answers: [], open_questions: [] };
}

const CLAUDE_PAUSES = { labels: ["ldatm-app", SCRIPTED_LABEL], unlabelled: true, recall: "mcp__ldatm__ask" };

/** The world's command line without its `--no-intake`, so the intake seam is called. */
function withIntake(box: World): DriveInput["args"] {
  return { runDir: box.run, subjectsRoot: box.subjects, model: "model-m" };
}

test("CA42 (AC-CA7.1): an intake fault ends the run api_stop, exit 4, before any author segment; the driver writes the seam's report", async () => {
  await inWorld(async (box) => {
    const helpers = fakeHelpers();
    const spy = spyLoop("ldatm-app", "reported", () => ({ usage: { turns: 1, usd: 0, ms: 0 }, kind: "stopped", reason: "ended_without_finalize" }));
    const intake: IntakeAgent = async () => ({ report: intakeReport(0.1), usage: { usd: 0.1, ms: 0 }, fault: { class: "usage_limit", line: "rate_limit: API Error: 429" }, outcome: "api_error" });
    const ran = await driven({ ...driveInput(box, spy.loop, helpers), args: withIntake(box), intake, pauses: CLAUDE_PAUSES });
    assert.equal(ran.exit, 4);
    assert.deepEqual(ran.ending, { kind: "api_stop", fault: "usage_limit" });
    assert.equal(spy.segments.length, 0, "no author segment after an intake fault");
    const meta = JSON.parse(fs.readFileSync(path.join(box.run, "author-meta.json"), "utf8")) as { failure_reason: string };
    assert.equal(meta.failure_reason, "api_usage_limit: rate_limit: API Error: 429");
    assert.equal((JSON.parse(fs.readFileSync(path.join(box.run, "intake-report.json"), "utf8")) as { cost_usd: number }).cost_usd, 0.1);
  });
});

test("CA42 (AC-CA7.2, AC-CA7.3): intake that leaves no budget ends the run stop_loss_usd, exit 3; with no seam, or on a resume, no intake runs", async () => {
  await inWorld(async (box) => {
    const helpers = fakeHelpers();
    const spy = spyLoop("ldatm-app", "reported", () => ({ usage: { turns: 1, usd: 0, ms: 0 }, kind: "stopped", reason: "ended_without_finalize" }));
    const intake: IntakeAgent = async () => ({ report: intakeReport(30), usage: { usd: 30, ms: 0 }, outcome: "ready" });
    const ran = await driven({ ...driveInput(box, spy.loop, helpers), args: withIntake(box), intake, pauses: CLAUDE_PAUSES });
    assert.equal(ran.exit, 3);
    assert.deepEqual(ran.ending, { kind: "stop_loss_usd" });
    assert.equal(spy.segments.length, 0);
    const meta = JSON.parse(fs.readFileSync(path.join(box.run, "author-meta.json"), "utf8")) as { failure_reason: string };
    assert.equal(meta.failure_reason, "stop_loss_usd: intake left no budget (30 of 25)");
  });
  await inWorld(async (box) => {
    const spy = spyLoop("ldatm-app", "reported", () => ({ usage: { turns: 1, usd: 0, ms: 0 }, kind: "stopped", reason: "ended_without_finalize" }));
    let calls = 0;
    const intake: IntakeAgent = async () => (calls += 1, { report: intakeReport(0), usage: { usd: 0, ms: 0 }, outcome: "ready" });
    await driven({ ...driveInput(box, spy.loop, fakeHelpers(), ["--no-intake"]), intake, pauses: CLAUDE_PAUSES });
    assert.equal(calls, 0, "--no-intake runs no intake agent");
    assert.equal(spy.segments.length, 1);
    assert.equal(spy.segments[0]?.start.kind, "first");
    assert.ok(spy.segments[0]?.start.kind === "first" && spy.segments[0].start.message.includes("Open the editor."), "the first message is userPrompt's, with the test's prose");
  });
});

test("CA42 (AC-CA3.5, DR-CA3): a bare session_id resumes on the loop whose pauses carry no label, with the paused call in the token", async () => {
  await inWorld(async (box) => {
    const call = { id: "toolu_01", name: "mcp__ldatm__ask", input: ASK_INPUT };
    fs.writeFileSync(path.join(box.run, "pause-state.json"), JSON.stringify({ open: { kind: "ask", id: "ask-0001" }, arm: "C", session_id: "sess-1", spend_usd: 0.5, turns: 3, deferred_tool_use: call }));
    const helpers = fakeHelpers({ ...PAUSE_HELPERS, "ask-status": askStatus("answered") });
    const spy = spyLoop("ldatm-app", "reported", () => ({ usage: { turns: 2, usd: 1.25, ms: 0 }, logRef: "sess-1", kind: "stopped", reason: "ended_without_finalize" }));
    const ran = await driven({ ...driveInput(box, spy.loop, helpers, ["--resume"]), pauses: CLAUDE_PAUSES });
    assert.equal(spy.segments.length, 1);
    const start = spy.segments[0]?.start;
    assert.ok(start?.kind === "resume");
    assert.deepEqual(start.token, { adapter: "ldatm-app", open: { kind: "ask", id: "ask-0001", callId: "toolu_01", callName: "mcp__ldatm__ask" }, opaque: "sess-1" });
    assert.deepEqual(spy.segments[0]?.caps, { turns: 150 - 3, usd: 25 - 0.5, ms: (60 + 2) * 60_000 });
    assert.equal(ran.exit, 3);
    const record = JSON.parse(fs.readFileSync(path.join(box.run, "agent-session.json"), "utf8")) as { session_id: string; spend_usd: number; turn_count: number };
    // "Driver keeps larger" (owner, 2026-12-20): a loop that reports its session's total gives the run's spend so far.
    assert.deepEqual([record.session_id, record.spend_usd, record.turn_count], ["sess-1", 1.25, 5]);
  });
  await inWorld(async (box) => {
    // A pause that names no call to recall is refused before ask-status for that loop.
    fs.writeFileSync(path.join(box.run, "pause-state.json"), JSON.stringify({ open: { kind: "ask", id: "ask-0001" }, arm: "C", session_id: "sess-1", spend_usd: 0.5, turns: 3 }));
    const helpers = fakeHelpers(PAUSE_HELPERS);
    const spy = spyLoop("ldatm-app", "reported", () => ({ usage: { turns: 0, usd: 0, ms: 0 }, kind: "stopped", reason: "ended_without_finalize" }));
    const ran = await driven({ ...driveInput(box, spy.loop, helpers, ["--resume"]), pauses: CLAUDE_PAUSES });
    assert.equal(ran.exit, 2);
    assert.deepEqual(helpers.subs().filter((sub) => sub !== "schema_check"), []);
  });
});

test("CA42 (AC-CA1.4, AC-CA3.3): the loop's log reference is the record's session_id, and a spend it couldn't read is recorded as missing", async () => {
  await inWorld(async (box) => {
    const spy = spyLoop("ldatm-app", "reported", () => ({ usage: { turns: 2, usd: 0, ms: 0, usdMissing: true }, logRef: "sess-9", kind: "stopped", reason: "ended_without_finalize" }));
    await driven({ ...driveInput(box, spy.loop, fakeHelpers()), pauses: CLAUDE_PAUSES });
    const record = JSON.parse(fs.readFileSync(path.join(box.run, "agent-session.json"), "utf8")) as Record<string, unknown>;
    assert.deepEqual([record.session_id, record.spend_missing, record.turn_count], ["sess-9", true, 2]);
  });
});
