import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import ts from "typescript";

import type { StageFn, StageOutcome } from "../src/ports/stage.js";
import { contracting, isContracted, selfContracted, type ContractInput, type StageRows } from "../src/runner/with-contract.js";
import type { CheckRequest, CheckResult, ContractCheck } from "../src/stages/contract.js";
import type { RowBody, StageName } from "../src/wire/events.js";

// Spec ldatm-stage-runner, AC-SR2.1 to AC-SR2.8 and AC-SR3.4 (task SR23): the wrapper that checks a stage in and out
// and writes its rows, and the marker that says a stage function came through it. Every part is a recording stand-in:
// the checker, the stage function and the recorder each add a line to one log, so the order of AC-SR2.5 can be read.

const RUN = { runId: "run-1", runDir: "/runs/run-1" };
const SIGNAL = new AbortController().signal;

type Reply = { blocked?: string[]; warned?: string[] } | "unavailable" | "throws";

interface Bench {
  log: string[];
  requests: CheckRequest[];
  rows: RowBody[];
  input: ContractInput;
}

/** A recording checker, mode and recorder. `entry` and `exit` say what the checker answers on each side. */
function bench(replies: { entry?: Reply; exit?: Reply } = {}, mode: "start" | "resume" = "start"): Bench {
  const log: string[] = [];
  const requests: CheckRequest[] = [];
  const rows: RowBody[] = [];
  const check: ContractCheck = async (request): Promise<CheckResult> => {
    log.push(`check ${request.side}${request.claimed === undefined ? "" : ` ${request.claimed}`}`);
    requests.push(request);
    const reply = replies[request.side] ?? {};
    if (reply === "throws") throw new Error("the checker broke");
    if (reply === "unavailable") return { kind: "unavailable", why: "down" };
    return { kind: "answer", answer: { stage: request.stage ?? "author", side: request.side, state: "none", blocked: reply.blocked ?? [], warned: reply.warned ?? [], not_checked: [] } };
  };
  const recorder: StageRows = {
    segment: 1,
    hasCard: () => false,
    write: (body) => { log.push(`row ${body.type}`); rows.push(body); },
    counts: () => ({ dropped: 0, damaged: 0 }),
    pending: () => null,
  };
  let clock = 1_000;
  const input: ContractInput = { check, mode: () => mode, openEvents: () => { log.push("open events"); return recorder; }, openPause: () => null, ledger: "/ledger.jsonl", now: () => (clock += 250) };
  return { log, requests, rows, input };
}

/** A stage function that records its call and reports what it is told to. */
function stageFn(log: string[], out: StageOutcome | Error): StageFn {
  return async (run, signal) => {
    log.push(`fn ${run.runId} ${signal === SIGNAL ? "signal" : "another signal"}`);
    if (out instanceof Error) throw out;
    return out;
  };
}

const ZERO = { turns: 0, usd: 0, tool_calls: 0 };
const NONE = { blocked: [], warned: [] };

test("SR23 (AC-SR2.5, AC-SR2.9): a wrapped stage runs the entry check, stage_started, the stage function, the exit check for the claimed outcome, then stage_ended", async () => {
  const b = bench({ entry: { warned: ["replay.entry.note"] }, exit: { warned: ["replay.exit.note"] } });
  const done: StageOutcome = { stage: "replay", outcome: "done" };
  const out = await contracting(b.input).withContract("replay", stageFn(b.log, done))(RUN, SIGNAL);
  assert.deepEqual(out, done);
  assert.deepEqual(b.log, ["check entry", "open events", "row stage_started", "fn run-1 signal", "check exit done", "row stage_ended"]);
  // AC-SR2.9: the stage's name, the side, the mode the route gave, and for the exit the claimed outcome.
  assert.deepEqual(b.requests, [
    { stage: "replay", side: "entry", runDir: RUN.runDir, mode: "start", ledger: "/ledger.jsonl" },
    { stage: "replay", side: "exit", runDir: RUN.runDir, mode: "start", claimed: "done", ledger: "/ledger.jsonl" },
  ]);
  assert.deepEqual(b.rows, [
    { type: "stage_started", mode: "start", entry: { blocked: [], warned: ["replay.entry.note"] } },
    { type: "stage_ended", outcome: "done", reason: "stage_done", ms: 250, usage: ZERO, exit: { blocked: [], warned: ["replay.exit.note"] }, dropped_rows: 0, damaged_rows: 0 },
  ]);
  // The mode is the route's: a resume is checked and recorded as one, and no ledger is named when none is given.
  const r = bench({}, "resume");
  const { ledger: _ledger, ...noLedger } = r.input;
  await contracting(noLedger).withContract("report", stageFn(r.log, { stage: "report", outcome: "done" }))(RUN, SIGNAL);
  assert.deepEqual(r.requests, [
    { stage: "report", side: "entry", runDir: RUN.runDir, mode: "resume" },
    { stage: "report", side: "exit", runDir: RUN.runDir, mode: "resume", claimed: "done" },
  ]);
  assert.deepEqual(r.rows[0], { type: "stage_started", mode: "resume", entry: NONE });
});

test("SR23 (AC-SR2.1): a blocked entry check calls no stage function, and writes stage_started then stage_ended failed with entry_check_failed and the ids that blocked", async () => {
  const b = bench({ entry: { blocked: ["replay.entry.authored", "replay.entry.sealed"], warned: ["replay.entry.note"] } });
  const out = await contracting(b.input).withContract("replay", stageFn(b.log, { stage: "replay", outcome: "done" }))(RUN, SIGNAL);
  assert.deepEqual(b.log, ["check entry", "open events", "row stage_started", "row stage_ended"]);
  assert.deepEqual(out, { stage: "replay", outcome: "failed", reason: "entry_check_failed", class: "contract", checks: ["replay.entry.authored", "replay.entry.sealed"] });
  assert.deepEqual(b.rows, [
    { type: "stage_started", mode: "start", entry: { blocked: ["replay.entry.authored", "replay.entry.sealed"], warned: ["replay.entry.note"] } },
    { type: "stage_ended", outcome: "failed", reason: "entry_check_failed", class: "contract", ms: 250, usage: ZERO, exit: { blocked: ["replay.entry.authored", "replay.entry.sealed"], warned: [] }, dropped_rows: 0, damaged_rows: 0 },
  ]);
});

test("SR23 (AC-SR2.2): a checker that can't be used ends the stage failed with check_unavailable: on entry the stage function isn't called, on exit its result doesn't stand", async () => {
  for (const reply of ["unavailable", "throws"] as const) {
    const entry = bench({ entry: reply });
    const refused = await contracting(entry.input).withContract("intake", stageFn(entry.log, { stage: "intake", outcome: "done" }))(RUN, SIGNAL);
    assert.deepEqual(entry.log, ["check entry", "open events", "row stage_started", "row stage_ended"], reply);
    assert.deepEqual(refused, { stage: "intake", outcome: "failed", reason: "check_unavailable", class: "infra", checks: [] }, reply);
    assert.deepEqual(entry.rows[1], { type: "stage_ended", outcome: "failed", reason: "check_unavailable", class: "infra", ms: 250, usage: ZERO, exit: NONE, dropped_rows: 0, damaged_rows: 0 }, reply);

    const exit = bench({ exit: reply });
    const undone = await contracting(exit.input).withContract("intake", stageFn(exit.log, { stage: "intake", outcome: "done" }))(RUN, SIGNAL);
    assert.deepEqual(exit.log, ["check entry", "open events", "row stage_started", "fn run-1 signal", "check exit done", "row stage_ended"], reply);
    assert.deepEqual(undone, { stage: "intake", outcome: "failed", reason: "check_unavailable", class: "infra", checks: [] }, reply);
    assert.deepEqual(exit.rows[1], { type: "stage_ended", outcome: "failed", reason: "check_unavailable", class: "infra", ms: 250, usage: ZERO, exit: NONE, dropped_rows: 0, damaged_rows: 0 }, reply);
  }
});

test("SR23 (AC-SR2.3): an exit check that blocks for the claimed outcome makes the outcome failed with exit_check_failed, whatever the stage function reported", async () => {
  const claims: StageOutcome[] = [
    { stage: "report", outcome: "done" },
    { stage: "report", outcome: "paused", pause: { kind: "approval", id: "glance" } },
    { stage: "report", outcome: "failed", reason: "helper_unavailable", class: "infra", checks: [] },
  ];
  for (const claim of claims) {
    const b = bench({ exit: { blocked: ["report.exit.verdict_valid"], warned: ["report.exit.note"] } });
    const out = await contracting(b.input).withContract("report", stageFn(b.log, claim))(RUN, SIGNAL);
    assert.deepEqual(b.log, ["check entry", "open events", "row stage_started", "fn run-1 signal", `check exit ${claim.outcome}`, "row stage_ended"], claim.outcome);
    assert.deepEqual(out, { stage: "report", outcome: "failed", reason: "exit_check_failed", class: "contract", checks: ["report.exit.verdict_valid"] }, claim.outcome);
    assert.deepEqual(b.rows[1], { type: "stage_ended", outcome: "failed", reason: "exit_check_failed", class: "contract", ms: 250, usage: ZERO, exit: { blocked: ["report.exit.verdict_valid"], warned: ["report.exit.note"] }, dropped_rows: 0, damaged_rows: 0 }, claim.outcome);
  }
});

test("SR23 (AC-SR2.4): a stage function that throws gets stage_ended with runner_error, and no exit check runs", async () => {
  const b = bench();
  const out = await contracting(b.input).withContract("replay", stageFn(b.log, new Error("the helper runner broke")))(RUN, SIGNAL);
  assert.deepEqual(b.log, ["check entry", "open events", "row stage_started", "fn run-1 signal", "row stage_ended"]);
  assert.deepEqual(out, { stage: "replay", outcome: "failed", reason: "runner_error", class: "runner", checks: [] });
  assert.deepEqual(b.rows[1], { type: "stage_ended", outcome: "failed", reason: "runner_error", class: "runner", ms: 250, usage: ZERO, exit: NONE, dropped_rows: 0, damaged_rows: 0 });
  // A stage function that throws before it returns a promise ends the same way.
  const sync = bench();
  const broken: StageFn = () => { sync.log.push("fn"); throw new Error("not even a promise"); };
  assert.equal((await contracting(sync.input).withContract("replay", broken)(RUN, SIGNAL)).outcome, "failed");
  assert.deepEqual(sync.log, ["check entry", "open events", "row stage_started", "fn", "row stage_ended"]);
});

test("SR23 (AC-SR3.4): a stage that reports paused gets a paused row with the kind and the id, then stage_ended paused, and the pause is the outcome", async () => {
  const b = bench();
  const paused: StageOutcome = { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };
  const out = await contracting(b.input).withContract("intake", stageFn(b.log, paused))(RUN, SIGNAL);
  assert.deepEqual(out, paused);
  assert.deepEqual(b.log, ["check entry", "open events", "row stage_started", "fn run-1 signal", "check exit paused", "row paused", "row stage_ended"]);
  assert.deepEqual(b.rows.slice(1), [
    { type: "paused", kind: "approval", open_id: "glance" },
    { type: "stage_ended", outcome: "paused", reason: "awaiting_approval", ms: 250, usage: ZERO, exit: NONE, dropped_rows: 0, damaged_rows: 0 },
  ]);
});

test("SR23 (AC-SR2.3, AC-SR5.2): a failed outcome whose exit check passes stands as the stage function reported it, with its reason and class in the end row", async () => {
  const b = bench();
  const failed: StageOutcome = { stage: "intake", outcome: "failed", reason: "provision_failed", class: "infra", checks: [] };
  const out = await contracting(b.input).withContract("intake", stageFn(b.log, failed))(RUN, SIGNAL);
  assert.deepEqual(out, failed);
  assert.deepEqual(b.log.slice(-2), ["check exit failed", "row stage_ended"]);
  assert.deepEqual(b.rows[1], { type: "stage_ended", outcome: "failed", reason: "provision_failed", class: "infra", ms: 250, usage: ZERO, exit: NONE, dropped_rows: 0, damaged_rows: 0 });
});

test("SR23 (AC-SR2.6): every ending the wrapper handles leaves one stage_ended after its stage_started", async () => {
  const endings: Array<{ replies: { entry?: Reply; exit?: Reply }; out: StageOutcome | Error }> = [
    { replies: {}, out: { stage: "replay", outcome: "done" } },
    { replies: {}, out: { stage: "replay", outcome: "paused", pause: { kind: "approval", id: "glance" } } },
    { replies: {}, out: { stage: "replay", outcome: "failed", reason: "helper_unavailable", class: "infra", checks: [] } },
    { replies: {}, out: new Error("thrown") },
    { replies: { entry: { blocked: ["x"] } }, out: { stage: "replay", outcome: "done" } },
    { replies: { entry: "unavailable" }, out: { stage: "replay", outcome: "done" } },
    { replies: { exit: { blocked: ["x"] } }, out: { stage: "replay", outcome: "done" } },
    { replies: { exit: "throws" }, out: { stage: "replay", outcome: "done" } },
  ];
  for (const [at, ending] of endings.entries()) {
    const b = bench(ending.replies);
    await contracting(b.input).withContract("replay", stageFn(b.log, ending.out))(RUN, SIGNAL);
    const types = b.rows.map((row) => row.type);
    assert.equal(types[0], "stage_started", `ending ${at}`);
    assert.equal(types.at(-1), "stage_ended", `ending ${at}`);
    assert.equal(types.filter((type) => type === "stage_started" || type === "stage_ended").length, 2, `ending ${at}`);
  }
});

test("SR23 (AC-SR2.7, AC-SR2.8): a stage function that came through withContract carries the marker, and one that is already wrapped is returned as it is, so nothing is checked or recorded twice", async () => {
  const b = bench();
  const plain = stageFn(b.log, { stage: "replay", outcome: "done" });
  const { withContract } = contracting(b.input);
  assert.equal(isContracted(plain), false);
  const wrapped = withContract("replay", plain);
  assert.notEqual(wrapped, plain);
  assert.equal(isContracted(wrapped), true);
  assert.equal(isContracted(plain), false, "wrapping marks the wrapper, not the function it was handed");
  assert.equal(withContract("replay", wrapped), wrapped);
  assert.equal(contracting(bench().input).withContract("replay", wrapped), wrapped, "whoever wrapped it");
  // The Author stage wraps itself: it is marked where it is built, and withContract hands it back untouched.
  const author = selfContracted(stageFn(b.log, { stage: "author", outcome: "done" }));
  assert.equal(isContracted(author), true);
  const same = withContract("author", author);
  assert.equal(same, author);
  await same(RUN, SIGNAL);
  assert.deepEqual(b.log, ["fn run-1 signal"], "no check and no row of the wrapper's");
  // The marker is not a property a caller can read or copy by name.
  assert.deepEqual(Object.keys(wrapped), []);
  assert.deepEqual(JSON.parse(JSON.stringify({ ...wrapped })), {});
});

/** What a source file of the runner imports at run time, and which modules of Node. Pure. */
export function runtimeImports(fileName: string, text: string): string[] {
  const sf = ts.createSourceFile(fileName, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
  const out: string[] = [];
  for (const statement of sf.statements) {
    if (!ts.isImportDeclaration(statement) || !ts.isStringLiteral(statement.moduleSpecifier)) continue;
    if (statement.importClause?.isTypeOnly === true) continue;
    out.push(statement.moduleSpecifier.text);
  }
  return out;
}

test("SR23 (AC-SR10.5, AC-SR2.3): the wrapper's file runs code of wire/ only: no adapter, no child process and no file system of its own", () => {
  const file = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src/runner/with-contract.ts");
  const text = fs.readFileSync(file, "utf8");
  assert.deepEqual(runtimeImports("with-contract.ts", text), ["../wire/reasons.js"]);
  assert.equal(/adapters\//.test(text.replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "")), false, "no adapter is named outside a comment");
  // Bad examples.
  assert.deepEqual(runtimeImports("x.ts", 'import fs from "node:fs";\nimport type { A } from "../ports/stage.js";\nimport { EventsWriter } from "../adapters/events-file/writer.js";\n'), ["node:fs", "../adapters/events-file/writer.js"]);
});

export type { StageName };
