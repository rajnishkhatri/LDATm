import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { SCRIPTED_LABEL, parseScript, scriptedLoop, type Script } from "../src/adapters/scripted/loop.js";
import type { SegmentInput, SegmentOutcome, ToolResult } from "../src/ports/author-loop.js";

// The scripted adapter (ADR 0028, rule 12; spec ldatm-author-port, AC-AP7.4, AC-AP7.6 to AC-AP7.8). It plays a script
// written by hand, calls no model and writes no file. One case for each step kind of plan §3.3.

type Seen = { calls: string[]; turns: string[]; thinking: string[] };

function segment(start: SegmentInput["start"], replies: Record<string, ToolResult> = {}, caps = { turns: 50, usd: 5, ms: 60_000 }, signal = new AbortController().signal) {
  const seen: Seen = { calls: [], turns: [], thinking: [] };
  const input: SegmentInput = {
    runId: "run-1",
    runDir: "/nowhere/run-1",
    modelId: "scripted",
    systemPrompt: "",
    start,
    caps,
    tools: { allowed: ["observe", "act", "stamp", "finalize", "ask"], askState: async () => Promise.reject(new Error("the scripted loop reads no ask state")), call: async (name) => { seen.calls.push(name); return replies[name] ?? { ok: true, text: "{}" }; } },
    trace: { modelTurn: (row) => seen.turns.push(`${row.part}:${row.turn}:${row.text}`), thinking: (row) => seen.thinking.push(`${row.part}:${row.turn}:${row.text}`) },
    signal,
  };
  return { input, seen };
}

function one(steps: Script["segments"][number]["steps"]): Script {
  return { schema: 1, segments: [{ start: "first", steps }] };
}

const FIRST = { kind: "first", message: "" } as const;

function usageOk(out: SegmentOutcome): void {
  for (const value of [out.usage.turns, out.usage.usd, out.usage.ms]) assert.ok(Number.isFinite(value) && value >= 0, JSON.stringify(out.usage));
}

test("AP82 (AC-AP7.8): say and think go to the sink as model rows; a script that ends without finalize stops ended_without_finalize", async () => {
  const { input, seen } = segment(FIRST);
  const out = await scriptedLoop(one([{ say: "I look first." }, { think: "The list is long." }])).run(input);
  assert.deepEqual(seen.turns, ["author:1:I look first."]);
  assert.deepEqual(seen.thinking, ["author:2:The list is long."]);
  assert.equal(out.kind, "stopped");
  assert.equal(out.kind === "stopped" && out.reason, "ended_without_finalize");
  assert.equal(out.usage.turns, 2);
  usageOk(out);
});

test("AP82 (AC-AP7.8): a call goes through the dispatcher, and a finish calls finalize and ends finalized", async () => {
  const { input, seen } = segment(FIRST);
  const out = await scriptedLoop(one([{ call: "observe", input: { step_index: 1 } }, { finalize: true }])).run(input);
  assert.deepEqual(seen.calls, ["observe", "finalize"]);
  assert.equal(out.kind, "finalized");
  usageOk(out);
});

test("AP82 (AC-AP7.8): a finalize that fails doesn't finish; the script goes on", async () => {
  const { input } = segment(FIRST, { finalize: { ok: false, text: "finalize failed" } });
  const out = await scriptedLoop(one([{ finalize: true }])).run(input);
  assert.equal(out.kind === "stopped" && out.reason, "ended_without_finalize");
});

test("AP82 (AC-AP7.8): each of the three pauses ends the segment paused with a token of this adapter, and a resume in a new adapter plays the next segment", async () => {
  const script: Script = {
    schema: 1,
    segments: [
      { start: "first", steps: [{ pause: "ask", input: { step_index: 2 } }] },
      { start: "resume", steps: [{ pause: "review" }] },
      { start: "resume", steps: [{ pause: "unavailable" }] },
      { start: "resume", steps: [{ finalize: true }] },
    ],
  };
  const replies = { ask: { ok: false, text: "deferred", paused: "ask" as const }, finalize: { ok: false, text: "awaiting review", paused: "review" as const } };
  const asked = await scriptedLoop(script).run(segment(FIRST, replies).input);
  assert.equal(asked.kind, "paused");
  if (asked.kind !== "paused") return;
  assert.equal(asked.pause, "ask");
  assert.equal(asked.token.adapter, SCRIPTED_LABEL);
  assert.deepEqual(asked.token.open, { kind: "ask", id: "", stepIndex: 2 });
  const reviewed = await scriptedLoop(script).run(segment({ kind: "resume", token: asked.token, answer: "" }, replies).input);
  assert.equal(reviewed.kind === "paused" && reviewed.pause, "review");
  if (reviewed.kind !== "paused") return;
  const lost = await scriptedLoop(script).run(segment({ kind: "resume", token: reviewed.token, answer: "" }, replies).input);
  assert.equal(lost.kind === "paused" && lost.pause, "unavailable");
  if (lost.kind !== "paused") return;
  const done = await scriptedLoop(script).run(segment({ kind: "resume", token: lost.token, answer: "" }).input);
  assert.equal(done.kind, "finalized");
});

test("AP82 (AC-AP7.4, AC-AP7.8): each fault class is returned with its class, never thrown, after one play of the script", async () => {
  for (const cls of ["usage_limit", "auth", "refusal", "retries_exhausted", "other"] as const) {
    const { input, seen } = segment(FIRST);
    const out = await scriptedLoop(one([{ call: "observe", input: { step_index: 1 } }, { fault: cls }])).run(input);
    assert.equal(out.kind, "fault", cls);
    assert.equal(out.kind === "fault" && out.class, cls);
    assert.deepEqual(seen.calls, ["observe"], `${cls}: no retry`);
    usageOk(out);
  }
});

test("AP82 (AC-AP7.6): a stall never ends by itself; the minutes cap stops it, and so does a cancel, which is safe to call twice", async () => {
  let fire = (): void => {};
  const timed = scriptedLoop(one([{ stall: true }]), { timer: (f) => { fire = f; return () => {}; } });
  const pending = timed.run(segment(FIRST).input);
  fire();
  const out = await pending;
  assert.equal(out.kind === "stopped" && out.reason, "stop_loss_minutes");
  usageOk(out);

  const loop = scriptedLoop(one([{ stall: true }]));
  const running = loop.run(segment(FIRST).input);
  await loop.cancel("run-1");
  await loop.cancel("run-1");
  const cancelled = await running;
  assert.equal(cancelled.kind === "stopped" && cancelled.reason, "cancelled");
  await loop.cancel("run-1");

  const outside = new AbortController();
  const aborted = scriptedLoop(one([{ stall: true }])).run(segment(FIRST, {}, undefined, outside.signal).input);
  outside.abort();
  assert.equal((await aborted).kind === "stopped", true);
});

test("AP82 (AC-AP7.6): the turn cap and the spend cap stop the segment, with what is left given, not the full cap", async () => {
  const turns = segment(FIRST, {}, { turns: 2, usd: 5, ms: 60_000 });
  const capped = await scriptedLoop(one([{ say: "one" }, { say: "two" }, { say: "three" }, { finalize: true }])).run(turns.input);
  assert.equal(capped.kind === "stopped" && capped.reason, "max_turns");
  assert.equal(capped.usage.turns, 2);
  assert.equal(turns.seen.turns.length, 2);
  const spend = await scriptedLoop(one([{ finalize: true }])).run(segment(FIRST, {}, { turns: 9, usd: 0, ms: 60_000 }).input);
  assert.equal(spend.kind === "stopped" && spend.reason, "stop_loss_usd");
});

test("AP82 (AC-AP7.7): the adapter writes no file, and a token of another adapter or a segment that doesn't match its start is a fault, not a throw", async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "aa-scripted-"));
  try {
    const { input } = segment(FIRST);
    await scriptedLoop(one([{ say: "hello" }, { call: "observe", input: { step_index: 0 } }, { finalize: true }])).run({ ...input, runDir: dir });
    assert.deepEqual(fs.readdirSync(dir), []);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
  const other = await scriptedLoop(one([{ finalize: true }])).run(segment({ kind: "resume", token: { adapter: "ldatm-app", open: { kind: "ask", id: "ask-1" }, opaque: "1" }, answer: "" }).input);
  assert.equal(other.kind, "fault");
  const wrong = await scriptedLoop(one([{ finalize: true }])).run(segment({ kind: "read", token: { adapter: SCRIPTED_LABEL, open: { kind: "ask", id: "ask-1" }, opaque: "0" }, prompt: "" }).input);
  assert.equal(wrong.kind, "fault");
});

test("AP82: parseScript takes plan §3.3's script and refuses a step it doesn't know, with the step's place", () => {
  const good = parseScript({ schema: 1, segments: [{ start: "first", steps: [{ say: "I look at the screen first." }, { call: "observe", input: { step_index: 1 } }, { pause: "ask" }] }, { start: "resume", steps: [{ call: "stamp", input: {} }, { finalize: true }] }] });
  assert.equal("error" in good, false);
  const bad = parseScript({ schema: 1, segments: [{ start: "first", steps: [{ shell: "rm -rf /" }] }] });
  assert.ok("error" in bad && /segment 1, step 1/.test(bad.error));
  assert.ok("error" in parseScript({ schema: 2, segments: [] }));
  assert.ok("error" in parseScript({ schema: 1, segments: [{ start: "first", steps: [{ fault: "money" }] }] }));
});
