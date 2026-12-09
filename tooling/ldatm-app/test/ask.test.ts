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
} from "../src/options.js";
import { defaultExecFile } from "../src/runner.js";
import { askDeferGate, buildAuthorTools, createAuthorServer } from "../src/tools-sdk.js";
import {
  ALLOWED_TOOL_NAMES,
  TOOL_DESCRIPTIONS,
  TOOL_NAMES,
  askShapeRefusal,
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
