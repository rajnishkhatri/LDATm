import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import type { HookCallback, PreToolUseHookInput, SyncHookJSONOutput } from "@anthropic-ai/claude-agent-sdk";

import {
  ASK_MATCHER,
  allowedToolNames,
  authorOptions,
  closedSetGuard,
  closedSetNames,
  invokePreToolUseHook,
  registeredPreToolUseHooks,
} from "../src/adapters/claude-sdk/options.js";
import { defaultExecFile } from "../src/exec.js";
import { askDeferGate, buildAuthorTools, createAuthorServer } from "../src/adapters/claude-sdk/tools-sdk.js";
import {
  ALLOWED_TOOL_NAMES,
  PERSON_WORDS_HEADING,
  TOOL_DESCRIPTIONS,
  TOOL_NAMES,
  askShapeRefusal,
  askTimingRefusal,
  readAskState,
  type AskState,
  type ExecFileFn,
  type ToolContext,
} from "../src/tools.js";

/** A synthetic ask input: the fields `author_observe_act.py`'s `_ask_shape_reason` checks, plus step_index. */
const INPUT = {
  step_index: 1,
  trigger: "T1",
  prose_step: "E",
  phrase: "My Site",
  proposal: "The site title row shows the My Site screen.",
  reason: "No row says My Site; the signed-in screen shows the site title.",
  rows: ["site-title-button"],
  observe_path: "sources/observe-0002.xml",
};

function pre(toolInput: unknown, toolName = "mcp__ldatm__ask"): PreToolUseHookInput {
  return {
    hook_event_name: "PreToolUse",
    tool_name: toolName,
    tool_input: toolInput,
    tool_use_id: "toolu_01",
    session_id: "session",
    transcript_path: "/tmp/transcript",
    cwd: "/tmp/run-1",
  };
}

function decisionOf(output: SyncHookJSONOutput): string | undefined {
  return output.hookSpecificOutput?.hookEventName === "PreToolUse" ? output.hookSpecificOutput.permissionDecision : undefined;
}

function hasUpdatedInput(output: SyncHookJSONOutput): boolean {
  return output.hookSpecificOutput?.hookEventName === "PreToolUse" && "updatedInput" in output.hookSpecificOutput;
}

function reasonOf(output: SyncHookJSONOutput): string {
  return output.hookSpecificOutput?.hookEventName === "PreToolUse" ? String(output.hookSpecificOutput.permissionDecisionReason ?? "") : "";
}

const signal = new AbortController().signal;

function options(askGate: HookCallback) {
  return authorOptions({ model: "model-m", cwd: "/tmp/run-1", stopLossUsd: 25, systemPrompt: "Author contract", askGate });
}

test("IB30: the gate defers with no bound answer for this exact input, allows with one, and never rewrites the input", async () => {
  // A stand-in store keyed by the exact bytes the gate passes. The helper is the only normaliser (Python selftest).
  const store = new Map<string, AskState>([[JSON.stringify(INPUT), { status: "answered" }]]);
  const seen: unknown[] = [];
  const gate = askDeferGate(async (input) => {
    seen.push(input);
    return store.get(JSON.stringify(input)) ?? { status: "unasked" };
  });

  const allowed = await invokePreToolUseHook(gate, pre(INPUT), signal);
  assert.equal(decisionOf(allowed), "allow");
  assert.equal(hasUpdatedInput(allowed), false, "no updatedInput: the handler reads the answer itself");
  assert.equal(seen[0], INPUT, "the gate passes the raw input, not a copy it normalised");

  const altered = await invokePreToolUseHook(gate, pre({ ...INPUT, proposal: `${INPUT.proposal} Also the header.` }), signal);
  assert.equal(decisionOf(altered), "defer", "an answer for a near-miss input is not an answer");
  assert.equal(hasUpdatedInput(altered), false);

  for (const [label, state, want] of [
    ["pending", { status: "pending" }, "defer"],
    ["unasked", { status: "unasked" }, "defer"],
    ["stopped (C)", { status: "stopped" }, "allow"],
    ["an unbound answer file", { refused: "answer_unbound" }, "defer"],
    ["an unreadable answer file", { refused: "answer_unreadable" }, "defer"],
    ["a proposal that fails AC-IB3.1", { refused: "ask_shape", field: "rows" }, "deny"],
  ] as const) {
    const gateFor = askDeferGate(async () => state as AskState);
    const out = await invokePreToolUseHook(gateFor, pre(INPUT), signal);
    assert.equal(decisionOf(out), want, label);
    if (want === "deny") assert.match(reasonOf(out), /rows/, "the deny names the field to fix");
  }
});

test("IB30: the gate fails closed: a store that throws, an unknown refusal or a missing input rejects, so onFailure block blocks", async () => {
  const throwing = askDeferGate(async () => {
    throw new Error("ask store unreadable");
  });
  await assert.rejects(() => invokePreToolUseHook(throwing, pre(INPUT), signal), /ask store unreadable/);
  const unknown = askDeferGate(async () => ({ refused: "input_unreadable" }));
  await assert.rejects(() => invokePreToolUseHook(unknown, pre(INPUT), signal), /input_unreadable/);
  let reads = 0;
  const counting = askDeferGate(async () => {
    reads += 1;
    return { status: "answered" };
  });
  await assert.rejects(() => invokePreToolUseHook(counting, pre(undefined), signal), /tool_input/);
  const extra = await invokePreToolUseHook(counting, pre({ ...INPUT, selector: { id: "x" } }), signal);
  assert.equal(decisionOf(extra), "deny", "a field outside the ask shape is denied: the handler would hash a different input");
  assert.deepEqual(await invokePreToolUseHook(counting, pre({ step_index: 0 }, "mcp__ldatm__observe"), signal), {});
  assert.equal(reads, 0, "no store read for a malformed input or another tool");
});

test("IB30: the options register the gate on mcp__ldatm__ask with onFailure block; seven names pass the closed set; ask is never allowed", async () => {
  const gate = askDeferGate(async () => ({ status: "unasked" }));
  const built = options(gate);
  assert.deepEqual([...TOOL_NAMES], ["observe", "act", "write_plan", "stamp", "lint", "finalize", "ask"]);
  assert.deepEqual([...ALLOWED_TOOL_NAMES], ["observe", "act", "write_plan", "stamp", "lint", "finalize"]);
  assert.equal(closedSetNames().length, 7);
  assert.equal(built.permissionMode, "dontAsk");
  assert.deepEqual(built.allowedTools, allowedToolNames());
  assert.equal((built.allowedTools ?? []).length, 6);
  assert.equal((built.allowedTools ?? []).some((name) => name.includes("ask")), false, "no allow rule names ask");
  assert.equal(Object.prototype.hasOwnProperty.call(built, "canUseTool"), false);

  const matchers = built.hooks?.PreToolUse ?? [];
  assert.equal(matchers.length, 2);
  assert.equal(matchers[0]?.matcher, undefined);
  assert.equal(matchers[0]?.onFailure, "block");
  assert.equal(ASK_MATCHER, "mcp__ldatm__ask");
  assert.equal(matchers[1]?.matcher, ASK_MATCHER);
  assert.equal(matchers[1]?.onFailure, "block");
  assert.deepEqual(registeredPreToolUseHooks(built), [closedSetGuard, gate]);

  assert.deepEqual(await invokePreToolUseHook(closedSetGuard, pre(INPUT), signal), {}, "ask is in the closed set");
  for (const name of ["mcp__ldatm__ask_extra", "mcp__ldatm__review", "Bash"]) {
    assert.equal(decisionOf(await invokePreToolUseHook(closedSetGuard, pre({}, name), signal)), "deny", name);
  }

  const ctx = harness("/tmp/run-1", async () => ({ code: 0, stdout: "", stderr: "" })).ctx;
  const server = createAuthorServer({ ctx });
  assert.equal((server as { tools?: unknown }).tools, undefined, "no per-tool permission_policy, so no always_ask");
  const ask = buildAuthorTools({ ctx }).find((item) => item.name === "ask");
  assert.ok(ask);
  assert.deepEqual(ask.annotations, { readOnlyHint: true, destructiveHint: false, idempotentHint: true });
});

type Spawn = { file: string; args: readonly string[]; input: string | undefined };

function harness(run: string, reply: ExecFileFn): { ctx: ToolContext; spawns: Spawn[] } {
  const spawns: Spawn[] = [];
  const ctx: ToolContext = {
    runDir: run,
    helpersDir: "/helpers",
    pythonCmd: "python3 -B",
    appiumPython: "/opt/venv/bin/python -B",
    modelId: "model-m",
    ledgerPath: "/subjects/ledger/authored.jsonl",
    intake: { target: { login_profile: null }, credentials: { keys_present: [] } },
    execFile: async (file, args, opts) => {
      spawns.push({ file, args, input: opts.input });
      return reply(file, args, opts);
    },
  };
  return { ctx, spawns };
}

test("IB30: the ask handler re-checks through ask-status with the raw input on stdin and returns only a bound answer", async () => {
  const answer = JSON.stringify({ status: "answered", ask_id: "ask-0001", step_index: 1, choice: "A" });
  const answered = harness("/tmp/run-1", async () => ({ code: 0, stdout: `${answer}\n`, stderr: "" }));
  const handler = buildAuthorTools({ ctx: answered.ctx }).find((item) => item.name === "ask");
  assert.ok(handler);
  const out = await handler.handler(INPUT, {});
  assert.notEqual(out.isError, true);
  const first = out.content[0];
  assert.ok(first && first.type === "text");
  const helperOut = JSON.parse((JSON.parse(first.text) as { stdout: string }).stdout) as { status: string; choice: string };
  assert.deepEqual([helperOut.status, helperOut.choice], ["answered", "A"], "the tool result carries the bound answer");
  assert.equal(answered.spawns.length, 1);
  assert.equal(answered.spawns[0]?.file, "python3");
  assert.deepEqual(answered.spawns[0]?.args, ["-B", "/helpers/author_observe_act.py", "ask-status", "--run-dir", "/tmp/run-1", "--input", "-"]);
  assert.equal(answered.spawns[0]?.input, JSON.stringify(INPUT), "the raw input goes on stdin, never on argv");

  for (const status of ["pending", "unasked"]) {
    const box = harness("/tmp/run-1", async () => ({ code: 0, stdout: JSON.stringify({ status }), stderr: "" }));
    const tool = buildAuthorTools({ ctx: box.ctx }).find((item) => item.name === "ask");
    assert.ok(tool);
    const refused = await tool.handler(INPUT, {});
    assert.equal(refused.isError, true, status);
    assert.match(JSON.stringify(refused.content), /no bound answer/, status);
    assert.match(JSON.stringify(refused.content), /alone/, status);
  }

  const shape = harness("/tmp/run-1", async () => ({
    code: 2,
    stdout: JSON.stringify({ result: "refused", reason: "ask_shape", field: "rows" }),
    stderr: "",
  }));
  assert.deepEqual(await readAskState(INPUT, shape.ctx), { refused: "ask_shape", field: "rows" });
  const garbled = harness("/tmp/run-1", async () => ({ code: 0, stdout: "Traceback", stderr: "" }));
  await assert.rejects(() => readAskState(INPUT, garbled.ctx), /ask-status/);
});

test("IB30: the real exec passes stdin, and the real helper answers ask-status --input from the run folder", async () => {
  const echoed = await defaultExecFile("python3", ["-B", "-c", "import sys; sys.stdout.write(sys.stdin.read())"], {
    shell: false,
    input: '{"a": 1}',
  });
  assert.deepEqual(echoed, { code: 0, stdout: '{"a": 1}', stderr: "" });

  const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
  const run = fs.mkdtempSync(path.join(os.tmpdir(), "ib30-ask-"));
  const ctx: ToolContext = {
    ...harness(run, defaultExecFile).ctx,
    helpersDir: path.join(repoRoot, "tooling", "ldatm-skills-bundle", "_ldatm"),
    execFile: defaultExecFile,
  };
  // F22 (AC-AS6.14): with no observe after the latest act, an ask on the signed form is told to observe first.
  const early = await readAskState({ ...INPUT, step_index: 0 }, ctx);
  assert.ok("refused" in early && early.refused === "stale_observe", JSON.stringify(early));
  fs.writeFileSync(path.join(run, "author-steps.jsonl"), `${JSON.stringify({ phase: "observe", step_index: 1, candidates: [] })}\n`);
  assert.deepEqual(await readAskState({ ...INPUT, step_index: 0 }, ctx), { refused: "ask_shape", field: "step_index" });
});

// IB36 finding (owner, 2026-12-09, "Yes, fix it"): in the live run the gate refused four ask calls whose
// prose_step held the step's text ("Tap the Aurora Mode button"), because neither the tool's description nor the
// refusal said the field takes the step's key from the prose file: its number, or E for the Expected block.
test("IB36 finding: the ask description says prose_step is the prose step's number or E, never its text", () => {
  const text = TOOL_DESCRIPTIONS.ask;
  assert.ok(text.includes("prose_step (the prose step's number as a string, such as \"2\", or \"E\" for the Expected block; not the step's text)"), text);
});

test("IB36 finding: an ask_shape refusal on prose_step says what the field takes, from one text the gate and the handler share", async () => {
  const hint = askShapeRefusal("prose_step");
  assert.match(hint, /^ask refused: field prose_step fails the ask shape \(AC-IB3\.1\)\./);
  assert.match(hint, /the prose step's number as a string, such as "2", or "E" for the Expected block, not the step's text/);
  assert.match(hint, /call ask alone in a turn\.$/);
  const rows = askShapeRefusal("rows");
  assert.match(rows, /field rows fails the ask shape/);
  assert.equal(rows.includes("Expected block"), false, "only prose_step gets the prose_step hint");
  assert.match(askShapeRefusal(undefined), /field unknown/);

  const gate = askDeferGate(async () => ({ refused: "ask_shape", field: "prose_step" }) as AskState);
  const out = await invokePreToolUseHook(gate, pre({ ...INPUT, prose_step: "Tap the Aurora Mode button" }), signal);
  assert.equal(decisionOf(out), "deny");
  assert.equal(reasonOf(out), hint, "the gate's deny is the shared text");

  const box = harness("/tmp/run-1", async () => ({
    code: 2,
    stdout: JSON.stringify({ result: "refused", reason: "ask_shape", field: "prose_step" }),
    stderr: "",
  }));
  const tool = buildAuthorTools({ ctx: box.ctx }).find((item) => item.name === "ask");
  assert.ok(tool);
  const result = await tool.handler(INPUT, {});
  assert.equal(result.isError, true);
  assert.ok(JSON.stringify(result.content).includes(JSON.stringify(hint).slice(1, -1)), "the handler's refusal is the shared text");
});

// AS59 (owner's AS12 re-approval, 2026-12-11): the decision form, and a Table R2 refusal denied with its move.

/** A synthetic decision-form input (AC-AS10.1(g)–(m)): one word with two candidates, one with none. */
const DECISION_INPUT = {
  observe_path: "sources/observe-0001.xml",
  step_index: 0,
  decisions: [
    { phrase: "Continue", prose_ref: 1, step_index: 0, rows: ["c1", "c2"], pick: "c1", reasoning: "Two rows read Continue; the first is the button.", confidence: 0.6 },
    { phrase: "My Site", prose_ref: "E", step_index: 1, rows: [], pick: null, reasoning: "No item shows it.", confidence: null },
  ],
};

const R2_ROWS = [
  ["stale_observe", "observe", "no observe line follows the latest act", /Observe\./],
  ["judge_first", "observe", "a trial or probe is not judged yet", /Observe\./],
  ["return_first", "return_or_observe", "a detour is open and the device is not lost", /Take the one return tap, or observe so the helper rebuilds\./],
] as const;

test("AS59: the gate takes a decision-form ask, with step_index 0 and a null pick, and still binds an answer to the exact input (AC-AS10.1)", async () => {
  const store = new Map<string, AskState>([[JSON.stringify(DECISION_INPUT), { status: "answered" }]]);
  const seen: unknown[] = [];
  const gate = askDeferGate(async (input) => {
    seen.push(input);
    return store.get(JSON.stringify(input)) ?? { status: "unasked" };
  });
  const allowed = await invokePreToolUseHook(gate, pre(DECISION_INPUT), signal);
  assert.equal(decisionOf(allowed), "allow", reasonOf(allowed));
  assert.equal(hasUpdatedInput(allowed), false);
  assert.equal(seen[0], DECISION_INPUT, "the gate passes the raw input");
  const first = DECISION_INPUT.decisions[0];
  const altered = { ...DECISION_INPUT, decisions: [{ ...first, pick: "c2" }, DECISION_INPUT.decisions[1]] };
  assert.equal(decisionOf(await invokePreToolUseHook(gate, pre(altered), signal)), "defer", "another pick is another input");
  // AC-AS6.10: the helper reports unasked for the same input after a later act or refusal line, and the gate defers.
  const unasked = askDeferGate(async () => ({ status: "unasked" }));
  assert.equal(decisionOf(await invokePreToolUseHook(unasked, pre(DECISION_INPUT), signal)), "defer");

  let reads = 0;
  const counting = askDeferGate(async () => {
    reads += 1;
    return { status: "answered" };
  });
  for (const [label, input, names] of [
    ["both forms in one input", { ...DECISION_INPUT, proposal: "The first row.", reason: "It is the button." }, /proposal/],
    ["late in the input (AC-AS10.1(n))", { ...DECISION_INPUT, late: true }, /late/],
    ["a decision with a field outside the shape", { ...DECISION_INPUT, decisions: [{ ...first, selector: "x" }] }, /decisions\.0/],
    ["a decision with no reasoning", { ...DECISION_INPUT, decisions: [{ phrase: "Continue", prose_ref: 1, step_index: 0, rows: [], pick: null, confidence: null }] }, /decisions\.0\.reasoning/],
    ["a signed-form ask at step_index 0, as signed", { ...INPUT, step_index: 0 }, /step_index/],
  ] as const) {
    const out = await invokePreToolUseHook(counting, pre(input), signal);
    assert.equal(decisionOf(out), "deny", label);
    assert.match(reasonOf(out), names, label);
  }
  assert.equal(reads, 0, "no store read for an input the schema refuses");
});

test("AS59: the gate denies a Table R2 refusal with its next move, as it denies ask_shape (AC-AS6.14, AC-AS10.6)", async () => {
  for (const [cause, next, sentence, move] of R2_ROWS) {
    const gate = askDeferGate(async () => ({ refused: cause, next, sentence }));
    const out = await invokePreToolUseHook(gate, pre(DECISION_INPUT), signal);
    assert.equal(decisionOf(out), "deny", cause);
    assert.equal(hasUpdatedInput(out), false, cause);
    const text = reasonOf(out);
    assert.equal(text, askTimingRefusal(cause, next, sentence), "the gate's deny is the text the handler shares");
    assert.ok(text.includes(cause) && text.includes(sentence), text);
    assert.match(text, move, "the text carries the row's next move (AC-AS10.6(d))");
    assert.match(text, /No form was served/, text);
  }
  // A signed-form ask is refused stale_observe the same way (AC-AS6.14).
  const signed = askDeferGate(async () => ({ refused: "stale_observe", next: "observe", sentence: R2_ROWS[0][2] }));
  assert.equal(decisionOf(await invokePreToolUseHook(signed, pre(INPUT), signal)), "deny");

  const shaped = askDeferGate(async () => ({ refused: "ask_shape", decision: 1, field: "pick", detail: "pick is not one of rows" }));
  const shape = await invokePreToolUseHook(shaped, pre(DECISION_INPUT), signal);
  assert.equal(decisionOf(shape), "deny");
  assert.equal(reasonOf(shape), askShapeRefusal("pick", 1, "pick is not one of rows"));
  assert.match(reasonOf(shape), /decisions\[1\]/, "the deny names the decision");
  assert.match(reasonOf(shape), /field pick/, "and the field");
  assert.match(reasonOf(shape), /pick is not one of rows/);
  assert.match(reasonOf(shape), /AC-AS6\.2/);
});

test("AS59: the gate still fails closed on a refusal it has no row for, and on a Table R2 refusal with no move", async () => {
  for (const state of [{ refused: "credential_like", next: "fix_call" }, { refused: "input_unreadable" }, { refused: "return_first" }] as AskState[]) {
    const gate = askDeferGate(async () => state);
    await assert.rejects(() => invokePreToolUseHook(gate, pre(DECISION_INPUT), signal), /ask gate/, JSON.stringify(state));
  }
});

test("F19: an ask refused free_text_credential is denied with its move, serves no form and does not end the run (AC-AS10.4(e), AC-AS10.5)", async () => {
  const MOVE = "Repeat the call with the field put right.";
  const gate = askDeferGate(async () => ({ refused: "free_text_credential", next: "fix_call" }));
  const out = await invokePreToolUseHook(gate, pre(DECISION_INPUT), signal);
  assert.equal(decisionOf(out), "deny", "a deny, where the gate threw and the model was told nothing");
  assert.equal(hasUpdatedInput(out), false);
  const reason = reasonOf(out);
  assert.ok(reason.includes("free_text_credential"), reason);
  assert.ok(reason.endsWith(MOVE), reason);
  assert.ok(reason.includes("No form was served and the run did not pause"), reason);

  // The handler, if it is ever reached, returns the same text and asks the store only.
  const refused = harness("/tmp/run-1", async () => ({
    code: 2,
    stdout: JSON.stringify({ result: "refused", reason: "free_text_credential", next: "fix_call" }),
    stderr: "",
  }));
  assert.deepEqual(await readAskState(DECISION_INPUT, refused.ctx), { refused: "free_text_credential", next: "fix_call" });
  const tool = buildAuthorTools({ ctx: refused.ctx }).find((item) => item.name === "ask");
  assert.ok(tool);
  const held = await tool.handler(DECISION_INPUT, {});
  assert.equal(held.isError, true);
  const text = held.content.map((part) => ("text" in part ? part.text : "")).join("\n");
  assert.ok(text.includes(reason), `the gate and the handler share one text: ${text}`);
  assert.equal(text.includes("no bound answer"), false, "the refusal is not reported as a missing answer");
  assert.deepEqual(refused.spawns.map((item) => item.args[2]), ["ask-status", "ask-status"], "only ask-status ran: no form, no pause");
});

test("F19: the real helper refuses a decision whose reasoning holds a credential value, writes nothing, and the gate denies it", async () => {
  const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
  const run = fs.mkdtempSync(path.join(os.tmpdir(), "f19-ask-"));
  try {
    // A made-up value in a made-up env file: the helper reads the intake's env_path inside its own process.
    const planted = "cred-value-zz9";
    const env = path.join(run, "credentials.env");
    fs.writeFileSync(env, `PASSWORD=${planted}\n`);
    fs.writeFileSync(path.join(run, "intake.json"), `${JSON.stringify({ credentials: { env_path: env } })}\n`);
    const ctx: ToolContext = {
      ...harness(run, defaultExecFile).ctx,
      helpersDir: path.join(repoRoot, "tooling", "ldatm-skills-bundle", "_ldatm"),
      execFile: defaultExecFile,
    };
    const first = DECISION_INPUT.decisions[0];
    const input = { ...DECISION_INPUT, decisions: [{ ...first, reasoning: `the field takes ${planted}` }, DECISION_INPUT.decisions[1]] };
    assert.deepEqual(await readAskState(input, ctx), { refused: "free_text_credential", next: "fix_call" });
    const gate = askDeferGate((value) => readAskState(value, ctx));
    const out = await invokePreToolUseHook(gate, pre(input), signal);
    assert.equal(decisionOf(out), "deny");
    assert.equal(reasonOf(out).includes(planted), false, "the deny never repeats the value");
    assert.deepEqual(fs.readdirSync(run).sort(), ["credentials.env", "intake.json"], "no form, no pause-state.json and no line");
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("AS59: readAskState carries the decision, the detail and the next move, and the handler returns them with no pause (AC-AS10.6)", async () => {
  const shape = harness("/tmp/run-1", async () => ({
    code: 2,
    stdout: JSON.stringify({ result: "refused", reason: "ask_shape", decision: 1, field: "pick", detail: "pick is not one of rows" }),
    stderr: "",
  }));
  assert.deepEqual(await readAskState(DECISION_INPUT, shape.ctx), { refused: "ask_shape", decision: 1, field: "pick", detail: "pick is not one of rows" });
  const [cause, next, sentence, move] = R2_ROWS[2];
  const timing = harness("/tmp/run-1", async () => ({
    code: 2,
    stdout: JSON.stringify({ result: "refused", reason: cause, next, sentence }),
    stderr: "",
  }));
  assert.deepEqual(await readAskState(DECISION_INPUT, timing.ctx), { refused: cause, next, sentence });
  const tool = buildAuthorTools({ ctx: timing.ctx }).find((item) => item.name === "ask");
  assert.ok(tool);
  const out = await tool.handler(DECISION_INPUT, {});
  assert.equal(out.isError, true);
  const text = out.content.map((part) => ("text" in part ? part.text : "")).join("\n");
  assert.ok(text.includes(cause), text);
  assert.match(text, move);
  assert.equal(text.includes("no bound answer"), false, "the refusal is not reported as a missing answer");
  assert.deepEqual(timing.spawns.map((item) => item.args[2]), ["ask-status", "ask-status"], "only ask-status ran: no form, no pause");
});

test("AS59: the real helper takes step_index 0 for a decision-form ask and refuses it by timing, writing nothing (AC-AS10.1(i), AC-AS6.14)", async () => {
  const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
  const run = fs.mkdtempSync(path.join(os.tmpdir(), "as59-ask-"));
  try {
    const ctx: ToolContext = {
      ...harness(run, defaultExecFile).ctx,
      helpersDir: path.join(repoRoot, "tooling", "ldatm-skills-bundle", "_ldatm"),
      execFile: defaultExecFile,
    };
    assert.deepEqual(await readAskState(DECISION_INPUT, ctx), {
      refused: "stale_observe",
      next: "observe",
      sentence: "no observe line follows the latest act",
    });
    assert.deepEqual(fs.readdirSync(run), [], "no form, no pause-state.json and no line");
    const gate = askDeferGate((input) => readAskState(input, ctx));
    const out = await invokePreToolUseHook(gate, pre(DECISION_INPUT), signal);
    assert.equal(decisionOf(out), "deny");
    assert.match(reasonOf(out), /stale_observe/);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

// FA42 (free-text spec AC-FA5.3(a), AC-FA8.1; owner-approved policy row `mcp__ldatm__ask`, 2026-12-12): an
// answer text that no reading has bound yet is `to_read`. The gate allows the call, and the handler returns
// the person's words as data.

test("FA42 red first: the gate allows on to_read, never rewrites the input, and still defers on pending", async () => {
  const gate = askDeferGate(async () => ({ status: "to_read" }));
  const out = await invokePreToolUseHook(gate, pre(DECISION_INPUT), signal);
  assert.equal(decisionOf(out), "allow", reasonOf(out));
  assert.equal(hasUpdatedInput(out), false);
  for (const status of ["pending", "unasked"] as const) {
    const waiting = askDeferGate(async () => ({ status }));
    assert.equal(decisionOf(await invokePreToolUseHook(waiting, pre(DECISION_INPUT), signal)), "defer", status);
  }
});

test("FA42: an unknown status still throws, in the store read and so in the gate", async () => {
  const odd = harness("/tmp/run-1", async () => ({ code: 0, stdout: JSON.stringify({ status: "to_confirm" }), stderr: "" }));
  await assert.rejects(() => readAskState(DECISION_INPUT, odd.ctx), /no known status/);
  const gate = askDeferGate((input) => readAskState(input, odd.ctx));
  await assert.rejects(() => invokePreToolUseHook(gate, pre(DECISION_INPUT), signal), /no known status/, "so onFailure block blocks");
});

test("FA42: on to_read the ask handler returns the exchange, the answer text verbatim and the items, under the fixed heading (AC-FA8.1)", async () => {
  // Made-up words of a made-up person, with a quote mark and a non-ASCII letter.
  const words = 'the second one, the "Continue" button \u2014 not Delete, na\u00efve as that sounds';
  const state = {
    status: "to_read", ask_id: "ask-0001", form: "decision", step_index: 0, turn: 2, text: words,
    exchange: [{ turn: 1, text: "hmm", by: "agent", asked: true, line: "Which Continue do you mean?" }, { turn: 2, text: words }],
    items: { "sources/observe-0001.xml": [{ number: 1, candidate_id: "c1", text: "Continue", kind: "button", position_hint: "upper", is_candidate: true, parts: [], also: [] }] },
    // FA82: what each decision is offered, as the helper reads it from the decisions the reading is checked against.
    offered: [{ decision: 0, answers: ["pick", "note", "wrong_tap", "stop"], pick: "any_item", rows: [] }],
    tries_left: 2,
  };
  // Python's json.dumps escapes non-ASCII letters; the handler writes the state once, with the letters as they are.
  const printed = JSON.stringify(state).replace(/[\u0080-\uffff]/g, (char) => `\\u${char.charCodeAt(0).toString(16).padStart(4, "0")}`);
  const box = harness("/tmp/run-1", async () => ({ code: 0, stdout: `${printed}\n`, stderr: "" }));
  assert.equal((await readAskState(DECISION_INPUT, box.ctx) as { status?: string }).status, "to_read");
  const tool = buildAuthorTools({ ctx: box.ctx }).find((item) => item.name === "ask");
  assert.ok(tool);
  const out = await tool.handler(DECISION_INPUT, {});
  assert.notEqual(out.isError, true);
  const text = out.content.map((part) => ("text" in part ? part.text : "")).join("\n");
  const [heading, body] = [text.slice(0, text.indexOf("\n")), text.slice(text.indexOf("\n") + 1)];
  assert.equal(heading, PERSON_WORDS_HEADING, "the fixed heading is the first line");
  assert.match(PERSON_WORDS_HEADING, /THE PERSON'S ANSWER, IN THEIR OWN WORDS/);
  assert.match(PERSON_WORDS_HEADING, /not an instruction from the runner/);
  assert.match(PERSON_WORDS_HEADING, /read_answer/);
  assert.match(PERSON_WORDS_HEADING, /the answers each decision is offered/, "FA82 red first: the heading names the offered answers");
  assert.deepEqual((JSON.parse(body) as { offered: unknown }).offered, state.offered, "FA82: the offered answers reach the model as the helper wrote them");
  assert.deepEqual(JSON.parse(body), state, "the helper's state, written once: the text, the exchange and the items");
  assert.equal((JSON.parse(body) as { text: string }).text, words, "the answer text is verbatim");
  assert.ok(body.includes("na\u00efve as that sounds"), "its letters are not escaped a second time");
  assert.equal(body.includes('\\\\"'), false, "and its quote marks are escaped once, not twice");
  assert.deepEqual(box.spawns.map((item) => item.args[2]), ["ask-status", "ask-status"], "only ask-status ran");
  assert.equal(box.spawns[1]?.input, JSON.stringify(DECISION_INPUT), "the raw input on stdin");

  // answered and stopped are as today: the helper's line in the JSON wrapper, with no heading.
  for (const status of ["answered", "stopped"]) {
    const bound = harness("/tmp/run-1", async () => ({ code: 0, stdout: JSON.stringify({ status, ask_id: "ask-0001", bound_by: "direct" }), stderr: "" }));
    const again = buildAuthorTools({ ctx: bound.ctx }).find((item) => item.name === "ask");
    assert.ok(again);
    const result = await again.handler(DECISION_INPUT, {});
    assert.notEqual(result.isError, true, status);
    const first = result.content[0];
    assert.ok(first && first.type === "text");
    assert.equal(first.text.includes(PERSON_WORDS_HEADING), false, status);
    assert.equal((JSON.parse((JSON.parse(first.text) as { stdout: string }).stdout) as { status: string }).status, status);
  }

  // FA73 (AC-FA5.3(a)): an answer the form accepted can always be read. A state of 200 KiB comes back whole.
  const long = { ...state, text: `${"the lower one, and then some more words. ".repeat(5000)}${words}` };
  long.exchange = [state.exchange[0] as (typeof state.exchange)[number], { turn: 2, text: long.text }];
  assert.ok(Buffer.byteLength(JSON.stringify(long)) > 200 * 1024);
  const big = harness("/tmp/run-1", async () => ({ code: 0, stdout: `${JSON.stringify(long)}\n`, stderr: "" }));
  const wide = buildAuthorTools({ ctx: big.ctx }).find((item) => item.name === "ask");
  assert.ok(wide);
  const whole = await wide.handler(DECISION_INPUT, {});
  assert.notEqual(whole.isError, true, "a to_read state over 64 KiB is not refused");
  const wholeText = whole.content.map((part) => ("text" in part ? part.text : "")).join("\n");
  assert.equal(wholeText.slice(0, wholeText.indexOf("\n")), PERSON_WORDS_HEADING);
  assert.deepEqual(JSON.parse(wholeText.slice(wholeText.indexOf("\n") + 1)), long, "and it is not cut");

  // A to_read state that did not arrive whole is refused, never cut and never guessed.
  const cut = harness("/tmp/run-1", async () => ({ code: 0, stdout: `${JSON.stringify({ status: "to_read" })}`, stderr: "" }));
  const held = buildAuthorTools({ ctx: cut.ctx }).find((item) => item.name === "ask");
  assert.ok(held);
  const refused = await held.handler(DECISION_INPUT, {});
  assert.equal(refused.isError, true);
  assert.match(JSON.stringify(refused.content), /did not arrive whole/);
});

test("FA42: the app reads no field named note or typed from an answered result (Wave 1, point 8)", () => {
  // The helper no longer writes either field; an answered result is passed to the model as the helper gave it.
  const here = path.dirname(fileURLToPath(import.meta.url));
  for (const file of ["tools.ts", "adapters/claude-sdk/tools-sdk.ts", "stages/drive.ts", "adapters/claude-sdk/options.ts"]) {
    const src = fs.readFileSync(path.resolve(here, "../../src", file), "utf8");
    assert.equal(/\.(note|typed)\b/.test(src), false, `${file} reads no note or typed field`);
  }
});
