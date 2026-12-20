import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import test, { type TestContext } from "node:test";

import { TURN_CAP, spendCap } from "../src/adapters/claude-sdk/options.js";
import type { Profile } from "../src/adapters/lean/profiles.js";
import { parseReplay, replayFetch, REPLAY_PROFILE, type ReplayReply } from "../src/adapters/lean/replay.js";
import { main } from "../src/cli.js";
import type { StageOutcome } from "../src/ports/stage.js";
import { realCheck } from "./support/contract.js";
import { fileProblems, redactionProblems, unended } from "./support/events-rules.js";
import type { FakeCall, FakeReply } from "./support/fake-helpers.js";
import { endpoint, leanSegment, listed, reply, toolCall, type Tokens } from "./support/lean-run.js";
import { APP_DIR, finalizesAuthored, storyHelpers } from "./support/scripted-run.js";
import { eventRows, inWorld, type World } from "./support/world.js";

// The fixture-mode probe (ADR 0030 FF-30.2; spec ldatm-author-lean-loop, AC-LL9.1 to AC-LL9.5, AC-LL7.6; task LL53):
// one lean run end to end from a replay file, through the command line, the author stage, the port, the driver's own
// dispatcher, the events writer and the real contract checker. It runs on the world and the fake helpers FF-28.9 uses.
// The replay file is written by hand and holds no text of any run. No model, no key, no device, no network address.

/** The story, in order: the replies of the first call, then those of the resume. */
function probeReplies(): ReplayReply[] {
  const read = parseReplay(fs.readFileSync(path.join(APP_DIR, "test", "fixtures", "lean-probe.replay.json"), "utf8"));
  assert.ok(read.ok, read.ok ? "" : read.problem);
  return read.replies;
}

/** The first call plays the replies up to the ask that pauses the run. The resume, a new call, plays the rest. */
const FIRST_CALL = 2;
/** What the story types through `act` in its resumed call. No events row may hold it (FF-27.5, AC-LL7.3). */
const TYPED = "made-up title 4417";

function mockRealFetch(t: TestContext): { calls: () => number } {
  const real = t.mock.method(globalThis, "fetch", () => Promise.reject(new Error("the probe called the real fetch")));
  return { calls: () => real.mock.callCount() };
}

/**
 * The story: a first call from the command line, in fixture mode, that pauses on an ask; a person's answer; and a
 * resume in a new call, through the stage function, since the command line resumes no fixture run. `replies` is the
 * whole story's; `finalize` is the fake helper that authors.
 */
async function story(box: World, options: { replies?: ReplayReply[]; finalize?: (call: FakeCall) => FakeReply } = {}) {
  const replies = options.replies ?? probeReplies();
  const person = { answered: false };
  const helpers = storyHelpers(box, {
    // The ask store: no answer is bound for the ask's input until the person answers, between the two calls.
    "ask-status": (call) => ({ code: 0, stdout: JSON.stringify({ status: call.args.includes("--ask-id") || person.answered ? "answered" : "unasked" }) }),
    finalize: options.finalize ?? finalizesAuthored(box),
  });
  const fixture = path.join(box.subjects, "runs", "page.xml");
  fs.writeFileSync(fixture, "<hierarchy/>\n");
  const replay = path.join(box.subjects, "lean-probe.replay.json");
  fs.writeFileSync(replay, JSON.stringify({ schema: 1, replies }));
  const logs: string[] = [];
  // AC-LL9.5: a replayed run reads no key. Every read of the environment the root is handed is kept.
  const envReads: string[] = [];
  const env = new Proxy<Record<string, string | undefined>>({}, {
    get: (_target, name) => {
      envReads.push(String(name));
      return undefined;
    },
  });
  const first = await main(
    ["--run-dir", box.run, "--subjects-root", box.subjects, "--loop", "lean", "--model", "replay", "--replay", replay, "--fixture-source", fixture],
    { execFile: helpers.execFile, allowlistPath: box.allowlist, env, log: (line) => logs.push(line) },
    { check: realCheck() },
  );
  const paused = fs.existsSync(path.join(box.run, "pause-state.json")) ? (JSON.parse(fs.readFileSync(path.join(box.run, "pause-state.json"), "utf8")) as Record<string, unknown>) : null;
  let second: { outcome: StageOutcome; exit: number } | undefined;
  if (first === 5) {
    person.answered = true;
    const start = { profile: REPLAY_PROFILE, fetch: replayFetch(replies.slice(FIRST_CALL)), live: false };
    second = await leanSegment(box, start, { mode: "resume", execFile: helpers.execFile, check: realCheck(), env, log: (line) => logs.push(line) });
  }
  return { first, second, helpers, logs, envReads, paused };
}

test("ADR 0030 FF-30.2: the fixture-mode probe: one lean run from a replay file goes end to end through the command line, the stage, the port, the dispatcher, the events writer and the real checker: a pause, a resume in a new call, a finish, and the outcome done", async (t) => {
  const real = mockRealFetch(t);
  await inWorld(async (box) => {
    const { first, second, helpers, logs, envReads, paused } = await story(box);
    assert.equal(first, 5, logs.join("\n"));
    assert.deepEqual(second, { outcome: { stage: "author", outcome: "done" }, exit: 0 }, logs.join("\n"));

    // The helpers the two calls ran, in order. The recalled ask reads the ask store twice: the driver decides whether
    // it waits, then the ask handler returns the bound answer.
    assert.deepEqual(helpers.subs().filter((sub) => sub !== "schema_check"), [
      "start-record", "observe", "ask-status", "ask-open",
      "ask-status", "resume", "start-record", "ask-status", "ask-status", "act", "stamp", "finalize",
    ]);

    // AC-LL6.4, AC-LL6.7, AC-LL6.9: what the first call left for the resume. The pause names the lean loop, the saved
    // file and its hash, and the loop's own id for the paused call; the file is the owner's only.
    const saved = fs.readFileSync(path.join(box.run, "lean-conversation.json"), "utf8");
    const hash = createHash("sha256").update(saved).digest("hex");
    assert.equal(paused?.session_id, `ldatm-app/lean:lean-conversation.json#${hash}`);
    const deferred = paused?.deferred_tool_use as { id: string; name: string; input: Record<string, unknown> };
    assert.match(deferred.id, /^lean-[0-9a-f]{8}-3$/, "the ask was the third call of the first segment, after observe and the refused call");
    assert.equal(deferred.name, "ask");
    assert.equal(deferred.input.proposal, "The site title row shows the My Site screen.");
    assert.equal(fs.statSync(path.join(box.run, "lean-conversation.json")).mode & 0o777, 0o600);
    const conversation = JSON.parse(saved) as { label: string; model: string; paused_call: unknown; messages: Array<{ role: string }> };
    assert.deepEqual([conversation.label, conversation.model, conversation.paused_call], ["ldatm-app/lean", "replay", { id: deferred.id, name: "ask" }]);
    // The system prompt, the first message, and two replies, each followed by a result for each of its calls.
    assert.deepEqual(conversation.messages.map((message) => message.role), ["system", "user", "assistant", "tool", "tool", "assistant", "tool"]);

    // The events file: both calls' segments ended, and the rows a lean run writes.
    const rows = eventRows(box.run) ?? [];
    const text = fs.readFileSync(path.join(box.run, "run-events.jsonl"), "utf8");
    const ends = rows.filter((row) => row.type === "stage_ended");
    assert.deepEqual(ends.map((row) => [row.segment, row.outcome, row.reason]), [[1, "paused", "ask_open"], [2, "done", "authored"]]);
    for (const end of ends) assert.deepEqual((end.exit as { blocked: string[] }).blocked, []);
    // A replayed run costs nothing: the built-in row's prices are zero. Its turns and tool calls are counted.
    assert.deepEqual(ends.map((row) => row.usage), [{ turns: 2, usd: 0, tool_calls: 3 }, { turns: 4, usd: 0, tool_calls: 4 }]);
    const card = rows[0] ?? {};
    assert.deepEqual([card.type, card.agent, card.loop, card.model_requested, card.fixture], ["run_card", "ldatm-app/lean", "lean", "replay", true]);
    assert.deepEqual(rows.filter((row) => row.type === "paused" || row.type === "resumed").map((row) => [row.type, row.segment, row.open_id]), [["paused", 1, "ask-0001"], ["resumed", 2, "ask-0001"]]);
    // AC-LL7.2, AC-LL7.3: one row for each reply that holds text, with its part, turn and finish reason, and what the
    // run typed shown as `[typed]`. The last reply holds no text and writes none.
    assert.deepEqual(rows.filter((row) => row.type === "model_turn").map((row) => [row.segment, row.part, row.turn, row.text, row.stop_reason]), [
      [1, "author", 1, "I look at the screen first.", "tool_calls"],
      [1, "author", 2, "No row on this screen says My Site, so I ask the person.", "tool_calls"],
      [2, "author", 1, "I make the same ask again, to read the person's answer.", "tool_calls"],
      [2, "author", 2, "The person answered. I type [typed] into the title field.", "tool_calls"],
      [2, "author", 3, "The field holds [typed]. I stamp the plan.", "tool_calls"],
    ]);
    assert.equal(rows.some((row) => row.type === "thinking"), false);
    // AC-LL5.1: the name the segment may not call went to the dispatcher, which refused it and wrote the row.
    const refused = rows.filter((row) => row.type === "tool_refused");
    assert.deepEqual(refused.map((row) => [row.segment, row.turn, row.name, row.fields]), [[1, 1, "open_shell", ["command"]]]);
    // The calls that ran, by segment and turn. The `act` row holds `[typed]`, not the text.
    assert.deepEqual(rows.filter((row) => row.type === "tool_call").map((row) => [row.segment, row.turn, row.name]), [
      [1, 1, "observe"], [1, 2, "ask"], [2, 1, "ask"], [2, 2, "act"], [2, 3, "stamp"], [2, 3, "finalize"],
    ]);
    assert.equal((rows.find((row) => row.type === "tool_call" && row.name === "act")?.input as { text: string }).text, "[typed]");

    // AC-LL7.6: ADR 0027's three rules hold for a lean run's file, and each finds its fault in a bad example of it.
    assert.deepEqual(fileProblems(rows), []);
    assert.deepEqual(unended(rows), []);
    assert.deepEqual(redactionProblems(text, [TYPED]), []);
    assert.deepEqual(fileProblems(rows.map((row) => (row.type === "model_turn" ? { ...row, extra: 1 } : row))).slice(0, 1), ["row 3: model_turn has no field extra"]);
    assert.deepEqual(unended(rows.filter((row) => !(row.type === "stage_ended" && row.segment === 2))), [2]);
    assert.deepEqual(redactionProblems(text.replace("[typed] into", `${TYPED} into`), [TYPED]), ["the planted string made… is in the file"]);

    // AC-LL9.4: the run folder holds no file the contract table doesn't list, and the check can fail.
    const allowed = listed(box.run);
    const stray = (): string[] => fs.readdirSync(box.run).filter((name) => !allowed.has(name));
    assert.deepEqual(stray(), [], "the run folder holds a file the contract table doesn't list");
    assert.ok(fs.readdirSync(box.run).includes("lean-conversation.json"));
    fs.writeFileSync(path.join(box.run, "notes.txt"), "made up\n");
    assert.deepEqual(stray(), ["notes.txt"]);

    // AC-LL9.5: no key was read, in either call.
    assert.deepEqual(envReads, []);
  });
  // AC-LL9.5, AC-LL11.5: no network call.
  assert.equal(real.calls(), 0);
});

test("LL53 (AC-LL9.3): the probe can fail: the same story with the script left out by the fake finalize ends failed with exit_check_failed", async (t) => {
  const real = mockRealFetch(t);
  await inWorld(async (box) => {
    const { first, second } = await story(box, { finalize: finalizesAuthored(box, ["flow.py"]) });
    assert.equal(first, 5);
    assert.equal(second?.outcome.outcome, "failed");
    assert.equal(second?.outcome.outcome === "failed" && second.outcome.reason, "exit_check_failed");
    assert.ok(second?.outcome.outcome === "failed" && second.outcome.checks.includes("author.exit.authored_has_script"));
    assert.equal(second?.exit, 3);
  });
  assert.equal(real.calls(), 0);
});

test("LL53 (AC-LL9.1, AC-LL9.3): the same story without its finalize reply ends failed: the replay runs out, the client's fault is replay_exhausted, and no file claims the run was authored", async (t) => {
  const real = mockRealFetch(t);
  await inWorld(async (box) => {
    const { first, second, helpers } = await story(box, { replies: probeReplies().slice(0, -1) });
    assert.equal(first, 5);
    assert.deepEqual(second, { outcome: { stage: "author", outcome: "failed", reason: "runner_error", class: "runner", checks: [] }, exit: 1 });
    assert.equal(helpers.subs().includes("finalize"), false);
    const meta = JSON.parse(fs.readFileSync(path.join(box.run, "author-meta.json"), "utf8")) as Record<string, unknown>;
    assert.deepEqual([meta.status, meta.failure_reason], ["attempted_and_failed", "no_progress: runner_error replay_exhausted"]);
    const end = (eventRows(box.run) ?? []).filter((row) => row.type === "stage_ended").at(-1) ?? {};
    assert.deepEqual([end.segment, end.outcome, end.reason, end.usage], [2, "failed", "runner_error", { turns: 3, usd: 0, tool_calls: 3 }]);
  });
  assert.equal(real.calls(), 0);
});

// --- The caps through the stage (AC-LL9.6; task LL54): a made-up profile row with prices, and a fake endpoint. ---

/**
 * A made-up row for a host off this machine. At 1000 US dollars a million tokens, 5000 tokens cost 5 dollars, so the
 * sums below are whole numbers. The host ends in `.invalid`, and every request goes to the fake endpoint.
 */
const PRICED: Profile = { name: "made-up-model", model: "made-up-wire-id", base_url: "https://endpoint.invalid/v1", key_env: "MADE_UP_KEY", usd_per_mtok_in: 1000, usd_per_mtok_out: 1000, data_terms_accepted: "2026-12-20" };
const ENV = { MADE_UP_KEY: "MARKER-not-a-real-value-2b8e" };
/** The world's intake sets a stop-loss of 25 dollars, so the run's spend cap is 24 (`spendCap`). */
const SPEND_CAP = spendCap(25);
const ASK = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The row.", reason: "No row says so.", rows: ["row-1"], observe_path: "sources/observe-0001.xml" };
const tokens = (count: number): Tokens => ({ prompt_tokens: count, completion_tokens: 0 });

/**
 * A run of two segments. The first observes, asks and pauses, and each of its two replies used `firstTokens`. The
 * second makes the ask again and observes twice, at 5 dollars a reply, and then would finalize.
 */
async function twoSegments(box: World, firstTokens: number) {
  const person = { answered: false };
  const helpers = storyHelpers(box, {
    "ask-status": (call) => ({ code: 0, stdout: JSON.stringify({ status: call.args.includes("--ask-id") || person.answered ? "answered" : "unasked" }) }),
  });
  const one = endpoint([reply("I look first.", [toolCall("call_1", "observe", { step_index: 1 })], tokens(firstTokens)), reply("I must ask.", [toolCall("call_2", "ask", ASK)], tokens(firstTokens))]);
  const first = await leanSegment(box, { profile: PRICED, fetch: one.fetch, live: true }, { mode: "start", execFile: helpers.execFile, check: realCheck(), env: ENV });
  person.answered = true;
  const two = endpoint([
    reply("I make the same ask again.", [toolCall("call_3", "ask", ASK)], tokens(5000)),
    reply("I look again.", [toolCall("call_4", "observe", { step_index: 2 })], tokens(5000)),
    reply("And once more.", [toolCall("call_5", "observe", { step_index: 3 })], tokens(5000)),
    reply(null, [toolCall("call_6", "finalize")], tokens(1000)),
  ]);
  const second = await leanSegment(box, { profile: PRICED, fetch: two.fetch, live: true }, { mode: "resume", execFile: helpers.execFile, check: realCheck(), env: ENV });
  const ends = (eventRows(box.run) ?? []).filter((row) => row.type === "stage_ended").map((row) => [row.segment, row.outcome, row.reason, row.usage]);
  const record = JSON.parse(fs.readFileSync(path.join(box.run, "agent-session.json"), "utf8")) as { spend_usd: number; turn_count: number };
  return { first, second, ends, record, requests: [one.sent.length, two.sent.length] };
}

test("LL54 (AC-LL9.6, AC-LL4.11): through the stage, a lean run of two segments ends on the spend cap only when the two segments' spends are added, and its end row holds the usage", async (t) => {
  const real = mockRealFetch(t);
  assert.equal(SPEND_CAP, 24);
  await inWorld(async (box) => {
    // The first segment spends 10 dollars and the second 15: each is under the cap of 24, and together they are 25.
    const run = await twoSegments(box, 5000);
    assert.equal(run.first.exit, 5);
    assert.deepEqual(run.second, { outcome: { stage: "author", outcome: "failed", reason: "stop_loss_usd", class: "cap", checks: [] }, exit: 3 });
    // The second segment was handed what was left, 14 dollars, and stopped before its fourth model call.
    assert.deepEqual(run.requests, [2, 3]);
    assert.deepEqual(run.ends, [
      [1, "paused", "ask_open", { turns: 2, usd: 10, tool_calls: 2 }],
      [2, "failed", "stop_loss_usd", { turns: 3, usd: 15, tool_calls: 3 }],
    ]);
    // The run's record holds the sum, since the lean loop's spend is an estimate for one segment, not a session total.
    assert.deepEqual(run.record, { ...run.record, spend_usd: 25, turn_count: 5 });
    // The driver's reason names the last segment's own spend, which is under the cap: only the sum reached it.
    const meta = JSON.parse(fs.readFileSync(path.join(box.run, "author-meta.json"), "utf8")) as Record<string, unknown>;
    assert.equal(meta.failure_reason, "stop_loss_usd: 15 of 24");
  });
  await inWorld(async (box) => {
    // The same second segment after a first one that spent 2 dollars: 2 and 15 are 17, under the cap, so the run goes
    // on to its finalize reply and ends done.
    const run = await twoSegments(box, 1000);
    assert.deepEqual(run.second, { outcome: { stage: "author", outcome: "done" }, exit: 0 });
    assert.deepEqual(run.requests, [2, 4]);
    assert.deepEqual(run.ends, [
      [1, "paused", "ask_open", { turns: 2, usd: 2, tool_calls: 2 }],
      [2, "done", "authored", { turns: 4, usd: 16, tool_calls: 4 }],
    ]);
    assert.equal(run.record.spend_usd, 18);
  });
  assert.equal(real.calls(), 0);
});

test("LL54 (AC-LL9.6, AC-LL4.2): through the stage, a lean run ends on the turn cap the root hands it, and its end row holds the usage", async (t) => {
  const real = mockRealFetch(t);
  await inWorld(async (box) => {
    const helpers = storyHelpers(box);
    // An endpoint that never stops: every reply calls observe again, and uses 8 tokens.
    const net = endpoint((before) => reply(null, [toolCall(`call_${before + 1}`, "observe", { step_index: 1 })], tokens(8)));
    const ran = await leanSegment(box, { profile: PRICED, fetch: net.fetch, live: true }, { mode: "start", execFile: helpers.execFile, check: realCheck(), env: ENV });
    assert.deepEqual(ran, { outcome: { stage: "author", outcome: "failed", reason: "max_turns", class: "cap", checks: [] }, exit: 3 });
    // Exactly the cap's model calls, each with its one tool call, and no more.
    assert.equal(net.sent.length, TURN_CAP);
    assert.equal(helpers.subs().filter((sub) => sub === "observe").length, TURN_CAP);
    const end = (eventRows(box.run) ?? []).find((row) => row.type === "stage_ended") ?? {};
    const usage = end.usage as { turns: number; usd: number; tool_calls: number };
    assert.deepEqual([end.outcome, end.reason, usage.turns, usage.tool_calls], ["failed", "max_turns", TURN_CAP, TURN_CAP]);
    // 150 replies of 8 tokens at 1000 dollars a million: 1.2 dollars, as a sum of fractions.
    assert.ok(Math.abs(usage.usd - 1.2) < 1e-9, String(usage.usd));
    const meta = JSON.parse(fs.readFileSync(path.join(box.run, "author-meta.json"), "utf8")) as Record<string, unknown>;
    assert.equal(meta.failure_reason, `max_turns: ${TURN_CAP}`);
  });
  assert.equal(real.calls(), 0);
});
