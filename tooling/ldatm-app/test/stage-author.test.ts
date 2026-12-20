import assert from "node:assert/strict";
import test from "node:test";

import { main } from "../src/cli.js";
import { passAll } from "./support/contract.js";
import { argv, eventRows, handTimer, helpers, inWorld, result, scripted } from "./support/world.js";

test("AP52 (AC-AP5.5, AC-AP5.6, AC-AP5.10): an authored run on the Claude path writes the card first, one start row and one end row, and exits with the runner's own code", async () => {
  await inWorld(async (box) => {
    const fake = scripted(async function* (call) {
      yield { type: "session", session_id: "sess-a" };
      await call("finalize");
      yield result("success", { session_id: "sess-a", num_turns: 6, total_cost_usd: 2.25 });
    });
    // The faked helpers write no author files, so the contract's exit check is set aside here; FF-29.4 runs it.
    const code = await main(argv(box), { execFile: helpers().execFile, query: fake.query, timer: handTimer().timer, allowlistPath: box.allowlist, log: () => {} }, { check: passAll });
    assert.equal(code, 0);
    const rows = eventRows(box.run);
    assert.ok(rows, "the run has an events file");
    // The owner, 2026-12-20, "wire AP52's rows": the driver's rows for the finalize call sit between the stage rows.
    assert.deepEqual(rows.map((row) => row.type), ["run_card", "stage_started", "tool_call", "tool_result", "stage_ended"]);
    const [card, started] = rows;
    const ended = rows.at(-1);
    assert.equal(card?.agent, "ldatm-app");
    assert.equal(card?.loop, "claude-sdk");
    assert.equal(card?.model_requested, "model-m");
    assert.equal(card?.platform, "ios");
    assert.equal(card?.fixture, false);
    assert.equal(started?.mode, "start");
    assert.equal(ended?.outcome, "done");
    assert.equal(ended?.reason, "authored");
    assert.equal(ended?.segment, 1);
  });
});

// --- Wave 5's fitness functions over the Claude path's faked runs (ADR 0027). ---

import fs from "node:fs";
import path from "node:path";

import { EventsWriter } from "../src/adapters/events-file/writer.js";
import type { StageFn, StageRecorder } from "../src/ports/stage.js";
import type { QueryFn } from "../src/adapters/claude-sdk/stream.js";
import { parseAuthorArgs } from "../src/args.js";
import { claudeRun, type RunPorts } from "../src/cli.js";
import { runClaude } from "./support/claude-run.js";
import { authorStage, runAuthorStage } from "../src/stages/author.js";
import { EVENTS_FILE, ROW_TYPES, validateRow } from "../src/wire/events.js";
import { exitCodeFor, type ReasonCode } from "../src/wire/reasons.js";
import type { ExecFileFn } from "../src/tools.js";
import type { World } from "./support/world.js";

const DEFERRED = {
  id: "toolu_01",
  name: "mcp__ldatm__ask",
  input: { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The site title row shows the My Site screen.", reason: "No row says My Site.", rows: ["site-title-button"], observe_path: "sources/observe-0002.xml" },
};

/** One faked run on the Claude path, as the composition root wires it, with the writer the test can read. */
async function stageRun(box: World, ports: RunPorts, recorder?: (run: { runId: string; runDir: string }) => StageRecorder) {
  const args = parseAuthorArgs(argv(box));
  const claude = claudeRun(args, { allowlistPath: box.allowlist, log: () => {}, ...ports });
  let writer: EventsWriter | undefined;
  const out = await runAuthorStage({ runId: "run-1", runDir: box.run }, new AbortController().signal, {
    openEvents: recorder ?? ((run) => (writer = new EventsWriter({ runDir: run.runDir, runId: run.runId, stage: "author" }))),
    card: claude.card,
    run: claude.run,
    mode: "start",
    check: passAll,
  });
  return { ...out, writer };
}

/** The five endings of FF-27.3 on the Claude path, each a faked story, with the code each must end on. */
function stories(): Array<{ name: string; code: ReasonCode; ports: () => { execFile: ExecFileFn; query: QueryFn; timer?: RunPorts["timer"] } }> {
  return [
    {
      name: "a finish",
      code: "authored",
      ports: () => ({ execFile: helpers().execFile, query: scripted(async function* (call) { await call("finalize"); yield result("success"); }).query }),
    },
    {
      name: "a pause",
      code: "ask_open",
      ports: () => ({
        execFile: helpers({ "ask-open": { code: 0, stdout: JSON.stringify({ result: "ok", status: "pending", ask_id: "ask-0001", url: "http://127.0.0.1:9/" }) } }).execFile,
        query: scripted(async function* () { yield { type: "session", session_id: "sess-1" }; yield result("success", { stop_reason: "tool_deferred", deferred_tool_use: DEFERRED }); }).query,
      }),
    },
    {
      name: "a fault",
      code: "runner_error",
      ports: () => ({ execFile: helpers().execFile, query: scripted(async function* () { yield { type: "session", session_id: "sess-1" }; throw new TypeError("the SDK stream broke"); }).query }),
    },
    {
      name: "a cap",
      code: "max_turns",
      ports: () => ({ execFile: helpers().execFile, query: scripted(async function* () { yield result("error_max_turns", { num_turns: 150 }); }).query }),
    },
    {
      name: "a cancel",
      code: "stop_loss_minutes",
      ports: () => {
        // The run's wall clock aborts the query mid-loop; the SDK's iteration then rejects, as it does on an abort.
        const clock = handTimer();
        const query = scripted(async function* (_call, input) {
          yield { type: "session", session_id: "sess-1" };
          clock.fire();
          if (input.options.abortController?.signal.aborted) throw Object.assign(new Error("aborted"), { name: "AbortError" });
          yield result("success");
        }).query;
        return { execFile: helpers().execFile, query, timer: clock.timer };
      },
    },
  ];
}

/** FF-27.3: the started segments with no end row, by segment number. Pure. */
function unended(rows: ReadonlyArray<Record<string, unknown>>): number[] {
  const starts = rows.filter((row) => row.type === "stage_started").map((row) => row.segment as number);
  const ends = new Set(rows.filter((row) => row.type === "stage_ended").map((row) => row.segment as number));
  return starts.filter((segment) => !ends.has(segment));
}

/** FF-27.2: what is wrong with a file's rows: a row's shape, `seq` that doesn't rise by one, a card that isn't first. Pure. */
function fileProblems(rows: ReadonlyArray<unknown>): string[] {
  const out: string[] = [];
  rows.forEach((row, at) => {
    for (const problem of validateRow(row)) out.push(`row ${at + 1}: ${problem}`);
    const seq = (row as { seq?: unknown }).seq;
    if (seq !== at + 1) out.push(`row ${at + 1}: seq is ${String(seq)}`);
  });
  const cardAt = rows.findIndex((row) => (row as { type?: unknown }).type === "run_card");
  if (cardAt !== 0) out.push(cardAt === -1 ? "no card" : `the card is row ${cardAt + 1}`);
  return out;
}

test("AP52 (AC-AP8.3, AC-AP6.10): the author stage is a StageFn, its exit is the runner's own, and each outcome's code gives that exit", async () => {
  const fn: StageFn = authorStage({ openEvents: () => { throw new Error("not opened"); }, card: () => { throw new Error("no card"); }, run: async () => ({ exit: 2, ending: { kind: "gate_refused" }, usage: { turns: 0, usd: 0, tool_calls: 0 } }), mode: "start", check: passAll });
  assert.deepEqual(await fn({ runId: "r", runDir: "/nowhere" }, new AbortController().signal), { stage: "author", outcome: "failed", reason: "gate_refused", class: "contract", checks: [] });
  for (const story of stories()) {
    let own = -1;
    await inWorld(async (box) => {
      own = await runClaude(parseAuthorArgs(argv(box)), { allowlistPath: box.allowlist, log: () => {}, timer: handTimer().timer, ...story.ports() });
    });
    await inWorld(async (box) => {
      const out = await stageRun(box, { timer: handTimer().timer, ...story.ports() });
      assert.equal(out.exit, own, `${story.name}: the stage's exit is the runner's own`);
      const reason = out.outcome.outcome === "failed" ? out.outcome.reason : (eventRows(box.run)?.at(-1)?.reason as ReasonCode);
      assert.equal(reason, story.code, story.name);
      assert.equal(exitCodeFor(reason, "loop"), own, `${story.name}: DR-AP2`);
    });
  }
});

test("ADR 0027 FF-27.2: every row has the seven common fields, seq rises by one, each type is on the list with exactly its fields, and the card is first", async () => {
  for (const story of stories()) {
    await inWorld(async (box) => {
      await stageRun(box, { timer: handTimer().timer, ...story.ports() });
      const rows = eventRows(box.run) ?? [];
      assert.ok(rows.length >= 3, story.name);
      assert.deepEqual(fileProblems(rows), [], story.name);
      for (const row of rows) assert.ok((ROW_TYPES as readonly unknown[]).includes(row.type));
    });
  }
  // Bad examples: AP50's three rows, and a file whose card is second.
  await inWorld(async (box) => {
    await stageRun(box, { timer: handTimer().timer, ...stories()[0]!.ports() });
    const good = eventRows(box.run) ?? [];
    const [card, started, ended] = good;
    assert.deepEqual(fileProblems([{ ...card, type: "chat" }, started, ended]), ["row 1: type chat is not one of the ten", "no card"]);
    const { run_id: _r, ...noRunId } = card ?? {};
    assert.deepEqual(fileProblems([noRunId, started, ended]), ["row 1: run_id is missing or not a non-empty string"]);
    assert.deepEqual(fileProblems([{ ...card, extra: 1 }, started, ended]), ["row 1: run_card has no field extra"]);
    assert.deepEqual(fileProblems([{ ...started, seq: 1 }, { ...card, seq: 2 }, ended]), ["the card is row 2"]);
  });
});

test("ADR 0027 FF-27.3: every started segment has an end row, in five faked endings on the Claude path: a finish, a pause, a fault, a cap and a cancel", async () => {
  for (const story of stories()) {
    await inWorld(async (box) => {
      await stageRun(box, { timer: handTimer().timer, ...story.ports() });
      const rows = eventRows(box.run) ?? [];
      assert.deepEqual(rows.map((row) => row.type), ["run_card", "stage_started", "stage_ended"], story.name);
      assert.deepEqual(unended(rows), [], story.name);
      assert.equal(rows.at(-1)?.reason, story.code, story.name);
    });
  }
  // Bad example: an ending that returns before the end row is written.
  await inWorld(async (box) => {
    await stageRun(box, { timer: handTimer().timer, ...stories()[0]!.ports() });
    const rows = (eventRows(box.run) ?? []).filter((row) => row.type !== "stage_ended");
    assert.deepEqual(unended(rows), [1]);
  });
});

/** Every file in the run folder but the events file, with the clock fields and the world's temporary root set aside. */
function otherFiles(run: string, root: string): Record<string, string> {
  const out: Record<string, string> = {};
  const walk = (dir: string): void => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(dir, entry.name);
      const rel = path.relative(run, full);
      if (rel === EVENTS_FILE) continue;
      if (entry.isDirectory()) walk(full);
      else out[rel] = timeless(rel, fs.readFileSync(full, "utf8")).split(root).join("<root>");
    }
  };
  walk(run);
  return out;
}

/** `helper-calls.jsonl` and `agent-session.json` carry the wall clock; those fields are set to 0 so two runs compare. */
function timeless(rel: string, text: string): string {
  if (rel === "helper-calls.jsonl") return text.split("\n").map((line) => (line === "" ? line : JSON.stringify({ ...JSON.parse(line), started_at: 0, duration_s: 0 }))).join("\n");
  if (rel === "agent-session.json") return JSON.stringify({ ...JSON.parse(text), active_s: 0 });
  return text;
}

test("ADR 0027 FF-27.4: with the events file unwritable, a faked run ends with the same outcome, the same exit code and the same other files, and the dropped count is above zero", async () => {
  for (const story of stories()) {
    let plain: { exit: number; outcome: unknown; files: Record<string, string> } | undefined;
    await inWorld(async (box) => {
      const out = await stageRun(box, { timer: handTimer().timer, ...story.ports() });
      plain = { exit: out.exit, outcome: out.outcome, files: otherFiles(box.run, box.root) };
    });
    await inWorld(async (box) => {
      fs.mkdirSync(path.join(box.run, EVENTS_FILE));
      const out = await stageRun(box, { timer: handTimer().timer, ...story.ports() });
      assert.equal(out.exit, plain?.exit, story.name);
      assert.deepEqual(out.outcome, plain?.outcome, story.name);
      assert.deepEqual(otherFiles(box.run, box.root), plain?.files, story.name);
      assert.ok((out.writer?.counts().dropped ?? 0) >= 3, `${story.name}: the card, the start row and the end row were dropped and counted`);
    });
  }
  // Bad example: a writer that throws makes the run end differently.
  await inWorld(async (box) => {
    const throwing: StageRecorder = { segment: 1, hasCard: () => false, counts: () => ({ dropped: 0, damaged: 0 }), write: () => { throw new Error("EACCES"); } };
    const ended = await stageRun(box, { timer: handTimer().timer, ...stories()[0]!.ports() }, () => throwing).then((out) => out.exit, () => "threw");
    assert.notEqual(ended, 0, "a throwing writer changes the run's end: this is the failure FF-27.4 guards against");
  });
});

test("AP58 (AC-AP5.12): agent-session.json and helper-calls.jsonl from a faked run are the same with the stage around the runner as without it", async () => {
  for (const story of stories()) {
    let before: Record<string, string> | undefined;
    await inWorld(async (box) => {
      await runClaude(parseAuthorArgs(argv(box)), { allowlistPath: box.allowlist, log: () => {}, timer: handTimer().timer, ...story.ports() });
      before = otherFiles(box.run, box.root);
    });
    await inWorld(async (box) => {
      await stageRun(box, { timer: handTimer().timer, ...story.ports() });
      const after = otherFiles(box.run, box.root);
      assert.deepEqual(after, before, story.name);
      assert.ok("helper-calls.jsonl" in after, story.name);
    });
  }
});

// --- Wave 6: the stage contract on the author stage (ADR 0029). ---

import os from "node:os";
import { createHash } from "node:crypto";

import type { AdmittedRun, LoopRun } from "../src/ports/stage.js";
import type { RunCard } from "../src/wire/events.js";
import { example, realCheck } from "./support/contract.js";

const CARD: RunCard = {
  type: "run_card", agent: "fake", loop: "fake", model_requested: "model-x", platform: "ios", fixture: true,
  skill_tree: { head: null, dirty: null }, packages: {}, tools_allowed: [], caps: { turns: 1, usd: 1, minutes: 1 },
  intake: { approved_sha256: null, run_profile: null, policies: {} },
};
const ZERO = { turns: 0, usd: 0, tool_calls: 0 };

/** A faked loop that reports `claim` and counts its model and device calls. It writes no file. */
function fakeLoop(claim: LoopRun): { run: AdmittedRun; calls: () => { model: number; device: number } } {
  let model = 0;
  let device = 0;
  return {
    run: async (admit) => {
      if (!(await admit())) return { exit: 2, ending: { kind: "gate_refused" }, usage: ZERO };
      model += 1;
      device += 1;
      return claim;
    },
    calls: () => ({ model, device }),
  };
}

const AUTHORED: LoopRun = { exit: 0, ending: { kind: "authored" }, usage: ZERO };

/** A temporary subjects-like folder with one run folder and a ledger beside it. */
async function inFolder(body: (run: string, ledger: string) => Promise<void>): Promise<void> {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ldatm-contract-"));
  try {
    await body(path.join(root, "run-1"), path.join(root, "ledger", "authored.jsonl"));
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

function stageOver(run: string, ledger: string, loop: AdmittedRun, mode: "start" | "resume" = "start") {
  return runAuthorStage({ runId: "run-1", runDir: run }, new AbortController().signal, {
    openEvents: (r) => new EventsWriter({ runDir: r.runDir, runId: r.runId, stage: "author" }),
    card: () => CARD,
    run: loop,
    mode,
    check: realCheck(),
    ledger,
  });
}

function editJson(file: string, edit: (value: Record<string, unknown>) => void): void {
  const value = JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, unknown>;
  edit(value);
  fs.writeFileSync(file, `${JSON.stringify(value)}\n`);
}

/** sha256 of every file in the folder but the events file. */
function hashes(run: string): Record<string, string> {
  const out: Record<string, string> = {};
  const walk = (dir: string) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (path.relative(run, full) !== EVENTS_FILE) out[path.relative(run, full)] = createHash("sha256").update(fs.readFileSync(full)).digest("hex");
    }
  };
  walk(run);
  return out;
}

test("ADR 0029 FF-29.3: a blocking entry rule that fails makes no model call and no device call, ends failed with entry_check_failed and exit 2, and names the rule in both stage rows; a warning is recorded and the run goes on", async () => {
  await inFolder(async (run, ledger) => {
    example("fresh", run);
    editJson(path.join(run, "intake.json"), (intake) => { delete intake.run_id; });
    const loop = fakeLoop(AUTHORED);
    const out = await stageOver(run, ledger, loop.run);
    assert.deepEqual(loop.calls(), { model: 0, device: 0 });
    assert.equal(out.exit, 2);
    assert.deepEqual(out.outcome, { stage: "author", outcome: "failed", reason: "entry_check_failed", class: "contract", checks: ["author.entry.intake_valid"] });
    const rows = eventRows(run) ?? [];
    const started = rows.find((row) => row.type === "stage_started") as { entry?: { blocked: string[] } } | undefined;
    const ended = rows.find((row) => row.type === "stage_ended") as { reason?: string; exit?: { blocked: string[] } } | undefined;
    assert.deepEqual(started?.entry?.blocked, ["author.entry.intake_valid"]);
    assert.equal(ended?.reason, "entry_check_failed");
    assert.deepEqual(ended?.exit?.blocked, ["author.entry.intake_valid"]);
  });
  await inFolder(async (run, ledger) => {
    example("fresh", run);
    fs.writeFileSync(path.join(run, "intake-approved.sha256"), `${"0".repeat(64)}\n`);
    const loop = fakeLoop({ exit: 3, ending: { kind: "max_turns" }, usage: ZERO });
    await stageOver(run, ledger, loop.run);
    assert.equal(loop.calls().model, 1, "a warning lets the run go on");
    const started = (eventRows(run) ?? []).find((row) => row.type === "stage_started") as { entry?: { blocked: string[]; warned: string[] } } | undefined;
    assert.deepEqual(started?.entry, { blocked: [], warned: ["author.entry.intake_approved"] });
  });
});

test("ADR 0029 FF-29.4: a blocking exit rule that fails gives failed with exit_check_failed and exit 3, whatever the loop reported, and every other file in the run folder has the same hash before and after", async () => {
  // Bad example: a faked run that reports authored and leaves no script.
  await inFolder(async (run, ledger) => {
    example("fresh", run);
    const before = hashes(run);
    const out = await stageOver(run, ledger, fakeLoop(AUTHORED).run);
    assert.equal(out.exit, 3);
    assert.equal(out.outcome.outcome, "failed");
    assert.equal(out.outcome.outcome === "failed" ? out.outcome.reason : null, "exit_check_failed");
    assert.ok(out.outcome.outcome === "failed" && out.outcome.checks.includes("author.exit.outcome_matches"), JSON.stringify(out.outcome));
    assert.deepEqual(hashes(run), before);
    const ended = (eventRows(run) ?? []).at(-1) as { reason?: string; exit?: { blocked: string[] } } | undefined;
    assert.equal(ended?.reason, "exit_check_failed");
    assert.ok(ended?.exit?.blocked.includes("author.exit.meta_present"));
  });
  // The same folder state the loop reported: an authored, sealed example.
  await inFolder(async (run, ledger) => {
    example("authored", run, ledger);
    const out = await stageOver(run, ledger, fakeLoop(AUTHORED).run);
    assert.equal(out.exit, 0);
    assert.deepEqual(out.outcome, { stage: "author", outcome: "done" });
    const ended = (eventRows(run) ?? []).at(-1) as { exit?: { blocked: string[]; warned: string[] } } | undefined;
    assert.deepEqual(ended?.exit, { blocked: [], warned: [] });
  });
  // A loop that reports a failure over an authored folder: the files win.
  await inFolder(async (run, ledger) => {
    example("authored", run, ledger);
    const before = hashes(run);
    const out = await stageOver(run, ledger, fakeLoop({ exit: 3, ending: { kind: "max_turns" }, usage: ZERO }).run);
    assert.equal(out.exit, 3);
    assert.deepEqual(out.outcome, { stage: "author", outcome: "failed", reason: "exit_check_failed", class: "contract", checks: ["author.exit.outcome_matches"] });
    assert.deepEqual(hashes(run), before);
  });
  // A pause on an ask before any author-meta.json: the pause state shows the state, and the pause stays a pause.
  await inFolder(async (run, ledger) => {
    example("paused", run);
    fs.rmSync(path.join(run, "author-meta.json"));
    const out = await stageOver(run, ledger, fakeLoop({ exit: 5, ending: { kind: "deferred" }, usage: ZERO }).run);
    assert.equal(out.exit, 5);
    assert.deepEqual(out.outcome, { stage: "author", outcome: "paused", pause: { kind: "ask", id: "ask-1" } });
  });
  // Through the composition root: the faked helpers report authored and write no author file.
  await inWorld(async (box) => {
    const fake = scripted(async function* (call) { await call("finalize"); yield result("success"); });
    const code = await main(argv(box), { execFile: helpers().execFile, query: fake.query, timer: handTimer().timer, allowlistPath: box.allowlist, log: () => {} });
    assert.equal(code, 3);
    const ended = eventRows(box.run)?.at(-1) as { reason?: string; exit?: { blocked: string[] } } | undefined;
    assert.equal(ended?.reason, "exit_check_failed");
    assert.ok(ended?.exit?.blocked.includes("author.exit.meta_present"), JSON.stringify(ended));
  });
});

// --- Wave 7: FF-27.3 over the scripted loop, through the driver over the port (ADR 0027, ADR 0028). ---

import type { Script } from "../src/adapters/scripted/loop.js";
import { scriptedSegment, storyHelpers } from "./support/scripted-run.js";

const ASK = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The site title row shows the My Site screen.", reason: "No row says My Site.", rows: ["site-title-button"], observe_path: "sources/observe-0001.xml" };

/** The five endings of FF-27.3 as scripted stories, with the code each must end on. */
function scriptedStories(): Array<{ name: string; code: ReasonCode; steps: Script["segments"][number]["steps"]; cancel?: boolean }> {
  return [
    { name: "a finish", code: "authored", steps: [{ say: "Done." }, { finalize: true }] },
    { name: "a pause", code: "ask_open", steps: [{ pause: "ask", input: ASK }] },
    { name: "a fault", code: "api_usage_limit", steps: [{ call: "observe", input: { step_index: 1 } }, { fault: "usage_limit" }] },
    { name: "a cap", code: "max_turns", steps: Array.from({ length: 151 }, (_, at) => ({ say: `turn ${at + 1}` })) },
    { name: "a cancel", code: "runner_error", steps: [{ stall: true }], cancel: true },
  ];
}

test("ADR 0027 FF-27.3: every started segment has an end row, in the five endings as scripted stories through the port: a finish, a pause, a fault, a cap and a cancel", async () => {
  for (const story of scriptedStories()) {
    await inWorld(async (box) => {
      const outside = new AbortController();
      const helpers = storyHelpers(box, { finalize: { code: 0, stdout: JSON.stringify({ result: "authored" }) } });
      const running = scriptedSegment(box, { schema: 1, segments: [{ start: "first", steps: story.steps }] }, { mode: "start", helpers, check: passAll, signal: outside.signal });
      if (story.cancel === true) setTimeout(() => outside.abort(), 20);
      await running;
      const rows = eventRows(box.run) ?? [];
      assert.equal(rows.filter((row) => row.type === "stage_started").length, 1, story.name);
      assert.deepEqual(unended(rows), [], story.name);
      assert.equal(rows.at(-1)?.type, "stage_ended", story.name);
      assert.equal(rows.at(-1)?.reason, story.code, story.name);
      assert.deepEqual(fileProblems(rows), [], story.name);
    });
  }
});

import { toolDispatcher, tracedDispatcher } from "../src/stages/dispatcher.js";
import type { RowBody } from "../src/wire/events.js";

/** FF-27.5: what in an events file breaks DR-AP5: a planted string anywhere, a result row with text, a refusal with values. Pure. */
function redactionProblems(text: string, planted: readonly string[]): string[] {
  const out: string[] = [];
  for (const secret of planted) if (text.includes(secret)) out.push(`the planted string ${secret.slice(0, 4)}… is in the file`);
  for (const line of text.split("\n").filter((item) => item !== "")) {
    const row = JSON.parse(line) as Record<string, unknown>;
    if (row.type === "tool_result" && "text" in row) out.push(`tool_result ${String(row.call_id)} has a text field`);
    if (row.type === "tool_refused" && (!Array.isArray(row.fields) || row.fields.some((field) => typeof field !== "string"))) out.push(`tool_refused ${String(row.call_id)} holds more than field names`);
  }
  return out;
}

const TYPED = "planted-typed-7f3c";
const KEY = "PLANTED_KEY_9b1d";
const REFUSED = "planted-refused-2a6e";

test("ADR 0027 FF-27.5: a secret-like string typed in an act call never appears in the events file; no tool_result row has a text field; a refused call's row has field names only", async () => {
  await inWorld(async (box) => {
    const helpers = storyHelpers(box);
    const steps: Script["segments"][number]["steps"] = [
      { call: "act", input: { step_index: 1, candidate_id: "row-1", rung: "accessibility_id", gesture: "type", text: TYPED, prose_ref: "1", expect: "stay", confidence: 0.9, reason: "type the title" } },
      { call: "act", input: { step_index: 2, candidate_id: "row-2", rung: "accessibility_id", gesture: "type", text_env: KEY, prose_ref: "2", expect: "stay", confidence: 0.9, reason: "type the password" } },
      { call: "shell", input: { command: REFUSED } },
    ];
    await scriptedSegment(box, { schema: 1, segments: [{ start: "first", steps }] }, { mode: "start", helpers, check: passAll });
    const text = fs.readFileSync(path.join(box.run, EVENTS_FILE), "utf8");
    assert.deepEqual(redactionProblems(text, [TYPED, KEY, REFUSED]), []);
    const rows = (eventRows(box.run) ?? []).filter((row) => typeof row.type === "string" && row.type.startsWith("tool_"));
    assert.deepEqual(rows.map((row) => row.type), ["tool_call", "tool_result", "tool_call", "tool_result", "tool_refused"]);
    assert.equal((rows[0]?.input as { text?: unknown }).text, "[typed]");
    assert.equal((rows[2]?.input as { text_env?: unknown }).text_env, "[key]");
    assert.deepEqual(rows[4]?.fields, ["command"]);
  });
  // Bad example: a traced wrapper that copies the input as it is.
  const written: RowBody[] = [];
  const copying = tracedDispatcher(toolDispatcher(["act"], async () => ({ exit_code: 0, stdout: "{}" })), { write: (row) => written.push(row), part: "author", turn: () => 1 }, (_name, input) => input);
  await copying.call("act", { candidate_id: "row-1", text: TYPED }, "call-1");
  const leaked = written.map((row) => JSON.stringify({ schema: 1, run_id: "run-1", seq: 1, at: "t", stage: "author", segment: 1, ...row })).join("\n");
  assert.ok(redactionProblems(leaked, [TYPED]).some((line) => line.startsWith("the planted string")), "the check catches a copied input");
});

// --- Fix round 1, APF1: a failed pause write is a runner fault, in both drivers (DR-AP2, AC-AP5.6, AC-AP6.10). ---

/** The run's `author-meta.json` failure reason, or null. */
function failureReasonOf(run: string): unknown {
  const file = path.join(run, "author-meta.json");
  return fs.existsSync(file) ? (JSON.parse(fs.readFileSync(file, "utf8")) as { failure_reason?: unknown }).failure_reason ?? null : null;
}

/** What APF1 asks of a run whose pause write failed: runner_error, exit 1, an end row with the turns that ran, the reason in the meta. */
function pauseWriteFault(run: string, exit: number): string[] {
  const out: string[] = [];
  const end = (eventRows(run) ?? []).at(-1);
  if (exit !== 1) out.push(`exit ${exit}`);
  if (end?.type !== "stage_ended") out.push("no end row");
  if (end?.reason !== "runner_error") out.push(`end reason ${String(end?.reason)}`);
  if (!(((end?.usage as { turns?: number } | undefined)?.turns ?? 0) >= 1)) out.push(`end usage ${JSON.stringify(end?.usage)}`);
  const reason = failureReasonOf(run);
  if (reason !== "no_progress: runner_error record_write") out.push(`meta reason ${String(reason)}`);
  return out;
}

test("ADR 0027 FF-27.3: a deferred ask whose pause write fails ends runner_error, exit 1, with the segment's usage in its end row, on the Claude path", async () => {
  await inWorld(async (box) => {
    fs.mkdirSync(path.join(box.run, "deferred-tool-use.json"));
    const out = await stageRun(box, { timer: handTimer().timer, ...stories()[1]!.ports() });
    assert.deepEqual(pauseWriteFault(box.run, out.exit), []);
  });
});

test("ADR 0027 FF-27.3: a deferred ask whose pause write fails ends runner_error, exit 1, with the segment's usage in its end row, through the port", async () => {
  await inWorld(async (box) => {
    fs.mkdirSync(path.join(box.run, "deferred-tool-use.json"));
    const steps: Script["segments"][number]["steps"] = [{ say: "Looking." }, { pause: "ask", input: ASK }];
    const out = await scriptedSegment(box, { schema: 1, segments: [{ start: "first", steps }] }, { mode: "start", helpers: storyHelpers(box), check: passAll });
    assert.deepEqual(pauseWriteFault(box.run, out.exit), []);
  });
});

// --- Fix round 1, APF2: the stage tells a refusal from a fault (DR-AP2, AC-AP6.10). ---

/** The stage over a run that throws, before or after `admit`, with the sides the contract check was asked for. */
async function throwingStage(run: string, when: "before" | "after"): Promise<{ exit: number; sides: string[] }> {
  const sides: string[] = [];
  const out = await runAuthorStage({ runId: "run-1", runDir: run }, new AbortController().signal, {
    openEvents: (r) => new EventsWriter({ runDir: r.runDir, runId: r.runId, stage: "author" }),
    card: () => CARD,
    run: async (admit) => {
      if (when === "after" && !(await admit())) return { exit: 2, ending: { kind: "gate_refused" }, usage: ZERO };
      throw new Error(`the driver threw ${when} admit`);
    },
    mode: "start",
    check: async (request) => {
      sides.push(request.side);
      return passAll(request);
    },
  });
  return { exit: out.exit, sides };
}

test("AP52 (DR-AP2, AC-AP6.10): a run that throws after admit has opened the events file ends runner_error, exit 1, with no exit check; one that throws before admit stays gate_refused, exit 2, with no events file", async () => {
  await inFolder(async (run) => {
    fs.mkdirSync(run, { recursive: true });
    const out = await throwingStage(run, "after");
    const end = (eventRows(run) ?? []).at(-1);
    assert.equal(out.exit, 1);
    assert.equal(end?.type, "stage_ended");
    assert.equal(end?.reason, "runner_error");
    assert.equal(end?.outcome, "failed");
    assert.deepEqual(out.sides, ["entry"]);
  });
  await inFolder(async (run) => {
    fs.mkdirSync(run, { recursive: true });
    const out = await throwingStage(run, "before");
    assert.equal(out.exit, 2);
    assert.equal(eventRows(run), null);
    assert.deepEqual(out.sides, []);
  });
});
