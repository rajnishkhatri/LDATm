import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test, { mock } from "node:test";

import { runAuthorStage } from "../src/stages/author.js";
import { contractCheck, readAnswer, type CheckExec, type CheckResult, type ContractCheck } from "../src/stages/contract.js";
import { EventsWriter } from "../src/adapters/events-file/writer.js";
import type { LoopRun } from "../src/ports/stage.js";
import { CHECK_TIMEOUT_MS } from "../src/wire/limits.js";
import { example, HELPERS_DIR, realCheck } from "./support/contract.js";

const ANSWER = JSON.stringify({ stage: "author", side: "entry", state: "none", blocked: [], warned: [], not_checked: [] });

test("ADR 0029 FF-29.7: the checker is spawned with no shell, by the python argv it is given, with the run folder, mode, claim and ledger", async () => {
  const seen: Array<{ file: string; args: readonly string[]; shell: unknown }> = [];
  const exec: CheckExec = async (file, args, options) => {
    seen.push({ file, args, shell: options.shell });
    return { code: 0, stdout: ANSWER.replace('"entry"', '"exit"') };
  };
  const check = contractCheck({ python: ["python3", "-B"], helpersDir: "/h", exec });
  const got = await check({ side: "exit", runDir: "/r", mode: "start", claimed: "done", ledger: "/l" });
  assert.equal(got.kind, "answer");
  assert.deepEqual(seen, [{
    file: "python3",
    args: ["-B", path.join("/h", "stage_contract.py"), "check", "author", "exit", "--run-dir", "/r", "--mode", "start", "--claimed", "done", "--ledger", "/l"],
    shell: false,
  }]);
});

test("ADR 0029 FF-29.7: a spawn error, a timeout and output that isn't the answer each give an unavailable checker", async () => {
  const unavailable = (result: CheckResult) => result.kind === "unavailable";
  // A spawn error, faked and real.
  const failing: CheckExec = async () => { throw Object.assign(new Error("spawn python3 ENOENT"), { code: "ENOENT" }); };
  assert.ok(unavailable(await contractCheck({ python: ["python3"], helpersDir: "/h", exec: failing })({ side: "entry", runDir: "/r", mode: "start" })));
  assert.ok(unavailable(await contractCheck({ python: ["/no/such/python3"], helpersDir: HELPERS_DIR })({ side: "entry", runDir: "/r", mode: "start" })));
  // A timeout, at the limit from limits.ts: the spawn is aborted.
  mock.timers.enable({ apis: ["setTimeout"] });
  try {
    let signal: AbortSignal | undefined;
    const hung: CheckExec = (_file, _args, options) => { signal = options.signal; return new Promise(() => {}); };
    const pending = contractCheck({ python: ["python3"], helpersDir: "/h", exec: hung })({ side: "entry", runDir: "/r", mode: "start" });
    let settled = false;
    void pending.then(() => { settled = true; });
    mock.timers.tick(CHECK_TIMEOUT_MS - 1);
    await Promise.resolve();
    assert.equal(settled, false, "not before the limit");
    mock.timers.tick(1);
    assert.ok(unavailable(await pending));
    assert.equal(signal?.aborted, true);
  } finally {
    mock.timers.reset();
  }
  // Output that isn't the answer.
  assert.ok(unavailable(readAnswer(0, "hello", "entry")));
  assert.ok(unavailable(readAnswer(3, ANSWER, "entry")), "the checker's own refusal, exit 3");
  assert.ok(unavailable(readAnswer(0, ANSWER, "exit")), "an answer for the other side");
  assert.ok(unavailable(readAnswer(0, ANSWER.replace("[],", '["author.entry.intake_valid"],'), "entry")), "exit 0 with a block");
  assert.deepEqual(readAnswer(0, ANSWER, "entry"), { kind: "answer", answer: JSON.parse(ANSWER) });
});

test("ADR 0029 FF-29.7: the real checker answers for an example folder", async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ldatm-check-"));
  try {
    const run = path.join(root, "run-1");
    example("fresh", run);
    const got = await realCheck()({ side: "entry", runDir: run, mode: "start" });
    assert.deepEqual(got, { kind: "answer", answer: { stage: "author", side: "entry", state: "none", blocked: [], warned: [], not_checked: [] } });
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("ADR 0029 FF-29.7, AC-AP6.3: an unavailable checker on entry starts no loop and exits 2; on exit it gives check_unavailable, exit 4, and changes no file", async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ldatm-check-"));
  try {
    const run = path.join(root, "run-1");
    example("authored", run, path.join(root, "ledger.jsonl"));
    const before = fs.readdirSync(run).map((name) => [name, fs.statSync(path.join(run, name)).isFile() ? fs.readFileSync(path.join(run, name), "utf8") : ""]);
    const down: ContractCheck = async () => ({ kind: "unavailable", why: "down" });
    const downOnExit: ContractCheck = async (request) => (request.side === "exit" ? { kind: "unavailable", why: "down" } : { kind: "answer", answer: { stage: "author", side: "entry", state: "authored", blocked: [], warned: [], not_checked: [] } });
    for (const [check, side] of [[down, "entry"], [downOnExit, "exit"]] as const) {
      let loops = 0;
      const out = await runAuthorStage({ runId: "run-1", runDir: run }, new AbortController().signal, {
        openEvents: (r) => new EventsWriter({ runDir: r.runDir, runId: r.runId, stage: "author" }),
        card: () => { throw new Error("no card"); },
        run: async (admit): Promise<LoopRun> => {
          if (!(await admit())) return { exit: 2, ending: { kind: "gate_refused" }, usage: { turns: 0, usd: 0, tool_calls: 0 } };
          loops += 1;
          return { exit: 0, ending: { kind: "authored" }, usage: { turns: 0, usd: 0, tool_calls: 0 } };
        },
        mode: "start",
        check,
      });
      assert.equal(loops, side === "entry" ? 0 : 1, side);
      assert.equal(out.exit, side === "entry" ? 2 : 4, side);
      assert.deepEqual(out.outcome, { stage: "author", outcome: "failed", reason: "check_unavailable", class: "infra", checks: [] }, side);
      const after = fs.readdirSync(run).filter((name) => name !== "run-events.jsonl").map((name) => [name, fs.statSync(path.join(run, name)).isFile() ? fs.readFileSync(path.join(run, name), "utf8") : ""]);
      assert.deepEqual(after, before, side);
    }
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
