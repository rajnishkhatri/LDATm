import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { contractCheck, readAnswer, type CheckExec, type CheckRequest } from "../src/stages/contract.js";
import { example, realCheck } from "./support/contract.js";
import { RUN_FIXTURES, copyFixture, fixtureDir } from "./support/run-fixtures.js";

// Spec ldatm-stage-runner, AC-SR2.9 (task SR22): the contract check names the stage it asks about. The Author's own
// calls name none and still ask about the Author stage, so `contract.test.ts` holds as it is.

const answerFor = (stage: string, side: "entry" | "exit"): string => JSON.stringify({ stage, side, state: "none", blocked: [], warned: [], not_checked: [] });

test("SR22 (AC-SR2.9): the checker is called with the stage's name, the side, the mode and the claimed outcome; a call that names no stage asks about the Author stage", async () => {
  const seen: Array<readonly string[]> = [];
  const exec: CheckExec = async (_file, args) => {
    seen.push(args);
    return { code: 0, stdout: answerFor(args[3] ?? "", args[4] === "exit" ? "exit" : "entry") };
  };
  const check = contractCheck({ python: ["python3", "-B"], helpersDir: "/h", exec });
  const script = path.join("/h", "stage_contract.py");
  const replay = await check({ stage: "replay", side: "exit", runDir: "/r", mode: "start", claimed: "done", ledger: "/l" });
  const intake = await check({ stage: "intake", side: "entry", runDir: "/r", mode: "resume" });
  const author = await check({ side: "entry", runDir: "/r", mode: "start" });
  assert.deepEqual(seen, [
    ["-B", script, "check", "replay", "exit", "--run-dir", "/r", "--mode", "start", "--claimed", "done", "--ledger", "/l"],
    ["-B", script, "check", "intake", "entry", "--run-dir", "/r", "--mode", "resume"],
    ["-B", script, "check", "author", "entry", "--run-dir", "/r", "--mode", "start"],
  ]);
  assert.equal(replay.kind === "answer" && replay.answer.stage, "replay");
  assert.equal(intake.kind === "answer" && intake.answer.stage, "intake");
  assert.equal(author.kind === "answer" && author.answer.stage, "author");
});

test("SR22 (AC-SR2.2, AC-SR2.9): an answer about another stage is not the checker's answer", async () => {
  // The bad example of the task: a replay check that gets the Author's answer.
  assert.deepEqual(readAnswer(0, answerFor("author", "entry"), "entry", "replay"), { kind: "unavailable", why: "the output is not the checker's answer" });
  assert.equal(readAnswer(0, answerFor("replay", "entry"), "entry", "replay").kind, "answer");
  assert.equal(readAnswer(0, answerFor("replay", "entry"), "entry").kind, "unavailable", "with no stage named, the answer must be the Author's");
  assert.equal(readAnswer(0, answerFor("author", "entry"), "entry").kind, "answer");
  const stuck: CheckExec = async () => ({ code: 0, stdout: answerFor("author", "exit") });
  const got = await contractCheck({ python: ["python3"], helpersDir: "/h", exec: stuck })({ stage: "report", side: "exit", runDir: "/r", mode: "start", claimed: "done" });
  assert.equal(got.kind, "unavailable");
});

// Task SR21 (spec ldatm-stage-runner, DR-SR3; AC-SR2.1, AC-SR2.3): the rules of intake, replay and report,
// applied, over the hand-written folders. Each state of a folder names the checks its row of the routing table would
// meet, and the rule ids each must block. The checker is the real one, and it reads only.

type Ask = Omit<CheckRequest, "runDir"> & { blocked: string[]; notChecked?: string[] };

const INTAKE_EXIT = ["intake.exit.intake_valid", "intake.exit.person_approved", "intake.exit.device_ready", "intake.exit.approved_hash"];
const NEITHER = ["report.entry.replay_ended", "report.entry.or_author_failed"];
/** An intake that is approved and provisioned: done on exit, and refused a second start. */
const INTAKE_DONE: Ask[] = [
  { stage: "intake", side: "exit", mode: "resume", claimed: "done", blocked: [] },
  { stage: "intake", side: "entry", mode: "start", blocked: ["intake.entry.not_approved"] },
];

/** What each state's folder must be told, by the name the folder has after its platform. */
const ASKS: Record<string, Ask[]> = {
  "01-fresh": [
    { stage: "intake", side: "entry", mode: "start", blocked: [] },
    { stage: "intake", side: "exit", mode: "start", claimed: "paused", blocked: [] },
  ],
  "02-form-served": [
    { stage: "intake", side: "entry", mode: "resume", blocked: [] },
    // The task's red-first case: a paused intake has no intake.json yet, and its exit is not refused.
    { stage: "intake", side: "exit", mode: "resume", claimed: "paused", blocked: [] },
    { stage: "intake", side: "exit", mode: "resume", claimed: "done", blocked: INTAKE_EXIT },
    { stage: "intake", side: "exit", mode: "resume", blocked: [], notChecked: INTAKE_EXIT },
  ],
  "03-not-approved": [{ stage: "intake", side: "exit", mode: "resume", claimed: "done", blocked: ["intake.exit.device_ready", "intake.exit.approved_hash"] }],
  "03a-provision-pending": [
    { stage: "intake", side: "entry", mode: "resume", blocked: [] },
    { stage: "intake", side: "exit", mode: "resume", claimed: "done", blocked: ["intake.exit.device_ready"] },
    { stage: "intake", side: "exit", mode: "resume", claimed: "failed", blocked: [] },
  ],
  "03a-provision-failed": [
    { stage: "intake", side: "entry", mode: "resume", blocked: [] },
    { stage: "intake", side: "exit", mode: "resume", claimed: "done", blocked: ["intake.exit.device_ready"] },
    { stage: "intake", side: "exit", mode: "resume", claimed: "failed", blocked: [] },
  ],
  "04-walkthrough-wanted": INTAKE_DONE,
  "04-walkthrough-done": INTAKE_DONE,
  "05-intake-ready": [...INTAKE_DONE, { stage: "replay", side: "entry", mode: "start", blocked: ["replay.entry.authored"] }, { stage: "report", side: "entry", mode: "start", blocked: NEITHER }],
  "06-ask-open": [{ stage: "replay", side: "entry", mode: "start", blocked: ["replay.entry.authored"] }, { stage: "report", side: "entry", mode: "start", blocked: NEITHER }],
  "06-review-open": [{ stage: "replay", side: "entry", mode: "start", blocked: ["replay.entry.authored"] }],
  "07-author-interrupted": [{ stage: "replay", side: "entry", mode: "start", blocked: ["replay.entry.authored"] }, { stage: "report", side: "entry", mode: "start", blocked: NEITHER }],
  // No fixture is sealed, so the seal rule is not checked when no ledger is named, and refuses when one is.
  "08-authored": [
    { stage: "replay", side: "entry", mode: "start", blocked: [], notChecked: ["replay.entry.sealed"] },
    { stage: "replay", side: "entry", mode: "start", ledger: "/no/such/ledger.jsonl", blocked: ["replay.entry.sealed"] },
    { stage: "replay", side: "exit", mode: "start", claimed: "done", blocked: ["replay.exit.rows_for_profile", "replay.exit.every_row_has_outcome", "replay.exit.failures_have_cause"] },
    { stage: "report", side: "entry", mode: "start", blocked: NEITHER },
  ],
  "09-author-failed": [{ stage: "report", side: "entry", mode: "start", blocked: [] }, { stage: "replay", side: "entry", mode: "start", blocked: ["replay.entry.authored"] }],
  "09-replayed": [
    { stage: "replay", side: "exit", mode: "start", claimed: "done", blocked: [] },
    { stage: "report", side: "entry", mode: "start", blocked: [] },
    { stage: "report", side: "exit", mode: "start", claimed: "done", blocked: ["report.exit.verdict_valid", "report.exit.log_unchanged", "report.exit.page_present"] },
  ],
  "10-reported": [{ stage: "report", side: "exit", mode: "start", claimed: "done", blocked: [] }, { stage: "report", side: "entry", mode: "start", blocked: [] }],
  // A run whose Author stage failed has a verdict and no replay log.
  "10-failed-reported": [{ stage: "report", side: "exit", mode: "start", claimed: "done", blocked: [] }, { stage: "report", side: "entry", mode: "start", blocked: [] }],
};

const stateOf = (name: string): string => name.replace(/^(ios|android|skill-ios|skill-android)-/, "");
/** The three skill-path folders are named by what they hold. */
const SKILL_STATES: Record<string, string> = { "intake-ready": "05-intake-ready", authored: "08-authored", replayed: "09-replayed" };

test("SR21 (DR-SR3; AC-SR2.1, AC-SR2.3): every fixture folder gets the answer its row expects from the real checker, for iOS and Android alike", async () => {
  const check = realCheck();
  const asked: Array<{ name: string; ask: Ask }> = [];
  for (const item of RUN_FIXTURES) {
    const state = item.skillPath ? SKILL_STATES[stateOf(item.name)] : stateOf(item.name);
    const asks = state === undefined ? undefined : ASKS[state];
    assert.ok(asks !== undefined && asks.length > 0, `${item.name}: no check is named for its state`);
    for (const ask of asks) asked.push({ name: item.name, ask });
  }
  assert.equal(new Set(asked.map((one) => stateOf(one.name))).size >= Object.keys(ASKS).length, true);
  // Twelve checker processes at a time.
  for (let at = 0; at < asked.length; at += 12) {
    const part = asked.slice(at, at + 12);
    const answers = await Promise.all(part.map(({ name, ask }) => {
      const { blocked: _blocked, notChecked: _notChecked, ...request } = ask;
      return check({ ...request, runDir: fixtureDir(name) });
    }));
    for (const [index, { name, ask }] of part.entries()) {
      const got = answers[index];
      const label = `${name}: ${ask.stage} ${ask.side} ${ask.mode} ${ask.claimed ?? "no claim"}${ask.ledger === undefined ? "" : " with a ledger"}`;
      assert.equal(got?.kind, "answer", label);
      if (got?.kind !== "answer") continue;
      assert.deepEqual(got.answer.blocked, ask.blocked, label);
      assert.deepEqual(got.answer.not_checked, ask.notChecked ?? [], label);
      assert.equal(got.answer.stage, ask.stage, label);
    }
  }
});

test("SR21 (DR-SR3): the Author's own entry is as before on every folder, apart from the fresh-folder rule, which no longer counts the runner's rows", async () => {
  const check = realCheck();
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "sr-contract-"));
  try {
    // The table's device_adapters lacks Android, so the Author's entry rule still blocks an Android intake.
    // AC-SR11.3 now names the gate's refusal (gate_refused): see "SR63 (AC-SR11.3)" in runner-adopted.test.ts.
    for (const platform of ["ios", "android"] as const) {
      const got = await check({ stage: "author", side: "entry", runDir: fixtureDir(`${platform}-05-intake-ready`), mode: "start" });
      assert.deepEqual(got.kind === "answer" && got.answer.blocked, platform === "android" ? ["author.entry.platform_supported"] : [], platform);
      assert.deepEqual(got.kind === "answer" && got.answer.warned, [], platform);
    }
    // The fresh-folder rule: the events file and helper-calls.jsonl are the runner's too; any other file of the list is Author output.
    const run = copyFixture("ios-05-intake-ready", root);
    for (const name of ["run-events.jsonl", "helper-calls.jsonl"]) fs.writeFileSync(path.join(run, name), "{}\n");
    const rowsOnly = await check({ side: "entry", runDir: run, mode: "start" });
    assert.deepEqual(rowsOnly.kind === "answer" && rowsOnly.answer.warned, []);
    fs.writeFileSync(path.join(run, "author-steps.jsonl"), "{}\n");
    const used = await check({ side: "entry", runDir: run, mode: "start" });
    assert.deepEqual(used.kind === "answer" && used.answer.warned, ["author.entry.fresh"]);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("SR21 (DR-SR3): a sealed run passes replay's entry with its ledger, a replayed one replay's exit and report's entry, a reported one report's exit; resolve has no applied rule", async () => {
  const check = realCheck();
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "sr-contract-"));
  try {
    const ledger = path.join(root, "ledger.jsonl");
    const pass = async (state: "authored" | "replayed" | "reported", request: Omit<CheckRequest, "runDir" | "ledger">): Promise<void> => {
      const run = path.join(root, `${state}-${request.stage}-${request.side}`);
      example(state, run, ledger);
      const got = await check({ ...request, runDir: run, ledger });
      assert.deepEqual(got.kind === "answer" && { blocked: got.answer.blocked, not_checked: got.answer.not_checked }, { blocked: [], not_checked: [] }, `${state}: ${request.stage} ${request.side}`);
    };
    await pass("authored", { stage: "replay", side: "entry", mode: "start" });
    await pass("replayed", { stage: "replay", side: "exit", mode: "start", claimed: "done" });
    await pass("replayed", { stage: "report", side: "entry", mode: "start" });
    await pass("reported", { stage: "report", side: "exit", mode: "start", claimed: "done" });
    // Resolve's three rules stay unapplied (the owner's answer E3), so the checker refuses to answer for it: exit 3.
    const resolve = await check({ stage: "resolve", side: "entry", runDir: fixtureDir("ios-05-intake-ready"), mode: "start" });
    assert.deepEqual(resolve, { kind: "unavailable", why: "exit 3" });
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
