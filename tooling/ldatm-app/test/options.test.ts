import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import type { PreToolUseHookInput } from "@anthropic-ai/claude-agent-sdk";

import {
  PERMISSION_POLICY_DOC,
  READ_TURN_CAP,
  REMOVED_BUILTINS,
  SKIP_DEFERRED_ON_RESUME,
  allowedToolNames,
  authorOptions,
  closedSetGuard,
  closedSetNames,
  invokePreToolUseHook,
  readAllowedToolNames,
  readOptions,
  readSetGuard,
  readSetNames,
  registeredPreToolUseHooks,
  spendCap,
} from "../src/adapters/claude-sdk/options.js";
import { askDeferGate } from "../src/adapters/claude-sdk/tools-sdk.js";
import { ALLOWED_TOOL_NAMES } from "../src/tools.js";

const askGate = askDeferGate(async () => ({ status: "unasked" }));

const APPROVED_ALLOWS = [
  "mcp__ldatm__observe",
  "mcp__ldatm__act",
  "mcp__ldatm__write_plan",
  "mcp__ldatm__stamp",
  "mcp__ldatm__lint",
  "mcp__ldatm__finalize",
] as const;

function preTool(toolName: string, toolInput: unknown): PreToolUseHookInput {
  return {
    hook_event_name: "PreToolUse",
    tool_name: toolName,
    tool_input: toolInput,
    tool_use_id: "tool-use",
    session_id: "session",
    transcript_path: "/tmp/transcript",
    cwd: "/tmp/run-1",
  };
}

test("the spend cap is 24, 1, 0.5 and 0.25 and never 0", () => {
  assert.equal(spendCap(25), 24);
  assert.equal(spendCap(2), 1);
  assert.equal(spendCap(1), 0.5);
  assert.equal(spendCap(0.5), 0.25);
  for (const policy of [25, 2, 1, 0.5]) assert.ok(spendCap(policy) > 0);
  assert.throws(() => spendCap(0), /0/);
});

test("the allow list is the six names, the turn cap is 150, and there is no settings source or subagent option", () => {
  const options = authorOptions({
    model: "model-m",
    cwd: "/tmp/run-1",
    stopLossUsd: 25,
    systemPrompt: "Author contract",
    askGate,
  });
  assert.equal(options.maxTurns, 150);
  assert.equal(options.maxBudgetUsd, 24);
  assert.deepEqual(options.settingSources, []);
  assert.equal(Object.prototype.hasOwnProperty.call(options, "agents"), false);
  assert.deepEqual(
    (options.allowedTools ?? []).map((name) => name.split("__").at(-1)),
    [...ALLOWED_TOOL_NAMES],
  );
  assert.equal((options.allowedTools ?? []).length, 6);
});

test("both segments ask for thinking summaries, so the transcript holds text the run viewer can show", () => {
  const author = authorOptions({ model: "model-m", cwd: "/tmp/run-1", stopLossUsd: 25, systemPrompt: "Author contract", askGate });
  for (const options of [author, readOptions(READ_BASE)]) {
    assert.deepEqual(options.thinking, { type: "adaptive", display: "summarized" });
  }
});

test("IB35: only a resume skips the deferred call, through the SDK env option, and its source page is in the mirror", () => {
  const base = { model: "model-m", cwd: "/tmp/run-1", stopLossUsd: 25, systemPrompt: "Author contract", askGate };
  assert.equal(SKIP_DEFERRED_ON_RESUME, "CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME");
  const first = authorOptions(base);
  assert.equal(first.env?.[SKIP_DEFERRED_ON_RESUME], undefined);
  assert.equal(first.env?.CLAUDE_CODE_DISABLE_AUTO_MEMORY, "1");
  const resumed = authorOptions({ ...base, resume: { sessionId: "sess-1", spentUsd: 1, turns: 2 } });
  assert.equal(resumed.env?.[SKIP_DEFERRED_ON_RESUME], "1");
  assert.equal(resumed.env?.CLAUDE_CODE_DISABLE_AUTO_MEMORY, "1");
  assert.equal(resumed.resume, "sess-1");
  assert.equal(resumed.permissionMode, "dontAsk");
  const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
  const page = fs.readFileSync(path.join(repo, "docs/reference/claude-agent-sdk/claude-code-env-vars.md"), "utf8");
  assert.match(page, /\| `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME` \| Set to `1` to skip a \[deferred tool call\]/);
  assert.match(page, /Ignored in a settings `env` block\. Requires Claude Code v2\.1\.328 or later/);
});

test("each option cites a mirror page", () => {
  const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
  const src = fs.readFileSync(path.join(appDir, "src/adapters/claude-sdk/options.ts"), "utf8");
  for (const key of [
    "model",
    "cwd",
    "settingSources",
    "systemPrompt",
    "maxTurns",
    "maxBudgetUsd",
    "permissionMode",
    "allowedTools",
    "tools",
    "disallowedTools",
    "hooks",
    "plugins",
  ]) {
    const at = src.indexOf(`\n    ${key}:`);
    assert.ok(at >= 0, key);
    const window = src.slice(Math.max(0, at - 240), at + 80);
    assert.match(window, /mirror:[\w.-]+\.md#[\w-]+/, key);
  }
});

test("AA43 allows only the six tools and denies every other call without asking", async () => {
  const options = authorOptions({
    model: "model-m",
    cwd: "/tmp/run-1",
    stopLossUsd: 25,
    systemPrompt: "Author contract",
    askGate,
  });
  assert.equal(options.permissionMode, "dontAsk");
  assert.deepEqual(options.tools, []);
  assert.deepEqual(options.plugins, []);
  assert.equal(Object.prototype.hasOwnProperty.call(options, "sandbox"), false);
  assert.equal(Object.prototype.hasOwnProperty.call(options, "canUseTool"), false);
  assert.deepEqual(options.allowedTools, [...APPROVED_ALLOWS]);
  for (const line of options.allowedTools ?? []) {
    assert.ok((APPROVED_ALLOWS as readonly string[]).includes(line), line);
    assert.equal(line.startsWith("mcp__ldatm__"), true, line);
  }
  const removed = [
    "Bash",
    "PowerShell",
    "Read",
    "Glob",
    "Grep",
    "Write",
    "Edit",
    "NotebookEdit",
    "WebFetch",
    "WebSearch",
    "Skill",
    "Agent",
  ];
  assert.deepEqual(REMOVED_BUILTINS, removed);
  assert.deepEqual(options.disallowedTools, removed);
  for (const name of options.disallowedTools ?? []) {
    assert.equal(name.includes("*"), false, name);
    assert.equal(name.startsWith("mcp__"), false, name);
    assert.equal(name.includes("("), false, name);
  }
  assert.deepEqual(Object.keys(options.hooks ?? {}), ["PreToolUse"]);
  // The closed-set guard on every call, then arm C's ask gate on mcp__ldatm__ask (ask.test.ts covers the gate).
  assert.equal(options.hooks?.PreToolUse?.length, 2);
  const matcher = options.hooks?.PreToolUse?.[0];
  assert.equal(matcher?.onFailure, "block");
  assert.equal(matcher?.matcher, undefined);

  // The SDK calls the callbacks registered in the options, so every decision below goes through them.
  const registered = registeredPreToolUseHooks(options);
  assert.deepEqual(registered, [closedSetGuard, askGate]);
  const guard = registered[0];
  assert.ok(guard);

  const signal = new AbortController().signal;
  for (const name of APPROVED_ALLOWS) {
    assert.deepEqual(await invokePreToolUseHook(guard, preTool(name, {}), signal), {}, name);
  }
  const denied = await invokePreToolUseHook(guard, preTool("Bash", { command: "ls" }), signal);
  assert.equal(denied.hookSpecificOutput?.hookEventName, "PreToolUse");
  if (denied.hookSpecificOutput?.hookEventName === "PreToolUse") {
    assert.equal(denied.hookSpecificOutput.permissionDecision, "deny");
  }
  const altered = await invokePreToolUseHook(guard, preTool("mcp__ldatm__observe_extra", { step_index: 0 }), signal);
  if (altered.hookSpecificOutput?.hookEventName === "PreToolUse") {
    assert.equal(altered.hookSpecificOutput.permissionDecision, "deny");
  } else {
    assert.fail("altered tool name was not denied");
  }
  // Under onFailure "block" a throw blocks the call. The guard must throw for an allowed name too,
  // not catch its own error and return {}, which would let the call through.
  await assert.rejects(() => invokePreToolUseHook(guard, preTool("mcp__ldatm__stamp", undefined), signal), /tool_input/);
  await assert.rejects(() => invokePreToolUseHook(guard, preTool("", {}), signal), /tool_name/);
});

/** The lines of one `## <heading>` section of a markdown document. */
function section(doc: string, heading: string): string[] {
  const start = doc.indexOf(`\n## ${heading}\n`);
  assert.ok(start >= 0, `section ${heading}`);
  const next = doc.indexOf("\n## ", start + 1);
  return doc.slice(start, next < 0 ? undefined : next).split("\n");
}

test("the AA43 policy table has a capability row and an exposure row for each of the six tools, and states its approval", () => {
  const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
  const doc = fs.readFileSync(path.join(repoRoot, PERMISSION_POLICY_DOC), "utf8");
  for (const heading of ["Policy table", "Prompt-injection exposure"]) {
    const lines = section(doc, heading);
    for (const name of allowedToolNames()) {
      const row = lines.find((line) => line.startsWith(`| \`${name}\``));
      assert.ok(row, `${heading}: no row for ${name}`);
      const cells = row.split("|").slice(1, -1).map((cell) => cell.trim());
      assert.ok(cells.length >= 3, `${heading}: ${name} has ${cells.length} cells`);
      for (const cell of cells) assert.notEqual(cell, "", `${heading}: ${name} has an empty cell`);
    }
  }
  // The approval is the owner's. The table says either that it is not approved, or who approved it and when.
  assert.match(doc, /^\*\*Approval:\*\* (NOT approved|approved by the owner on \d{4}-\d{2}-\d{2}, quoted below)\./m);
});

// FA43 (free-text spec AC-FA5.1, AC-FA5.3(c), AC-FA5.6, AC-FA5.7; owner-approved policy rows of 2026-12-12).

const READ_BASE = {
  model: "model-m",
  cwd: "/tmp/run-1",
  stopLossUsd: 25,
  systemPrompt: "Author contract",
  askGate,
  resume: { sessionId: "sess-1", spentUsd: 1.5, turns: 4 },
};

function decisionOf(output: Awaited<ReturnType<typeof invokePreToolUseHook>>): string | undefined {
  return output.hookSpecificOutput?.hookEventName === "PreToolUse" ? output.hookSpecificOutput.permissionDecision : undefined;
}

test("FA43 red first: readOptions allows no device tool: its one allow rule is read_answer, and its guard denies the six", async () => {
  const options = readOptions(READ_BASE);
  assert.deepEqual(options.allowedTools, ["mcp__ldatm__read_answer"]);
  for (const name of APPROVED_ALLOWS) {
    assert.equal((options.allowedTools ?? []).includes(name), false, `${name} has no allow rule in a read segment`);
  }
  const guard = registeredPreToolUseHooks(options)[0];
  assert.ok(guard);
  const signal = new AbortController().signal;
  for (const name of APPROVED_ALLOWS) {
    const out = await invokePreToolUseHook(guard, preTool(name, {}), signal);
    assert.equal(decisionOf(out), "deny", `${name} is denied by the read segment's closed-set guard`);
  }
});

test("FA43: the read segment's options are static: dontAsk, both hooks block on failure, a small turn cap, the run's model and its remaining spend", () => {
  const options = readOptions(READ_BASE);
  assert.equal(options.permissionMode, "dontAsk");
  assert.deepEqual(options.allowedTools, readAllowedToolNames());
  assert.deepEqual(readSetNames(), ["mcp__ldatm__ask", "mcp__ldatm__read_answer"]);
  assert.deepEqual(options.tools, []);
  assert.deepEqual(options.disallowedTools, [...REMOVED_BUILTINS]);
  assert.deepEqual(options.settingSources, []);
  assert.deepEqual(options.plugins, []);
  assert.equal(Object.prototype.hasOwnProperty.call(options, "canUseTool"), false);
  assert.equal(Object.prototype.hasOwnProperty.call(options, "sandbox"), false);
  assert.equal(Object.prototype.hasOwnProperty.call(options, "agents"), false);

  const matchers = options.hooks?.PreToolUse ?? [];
  assert.deepEqual(Object.keys(options.hooks ?? {}), ["PreToolUse"]);
  assert.equal(matchers.length, 2);
  assert.equal(matchers[0]?.matcher, undefined, "the closed-set guard runs on every call");
  assert.equal(matchers[0]?.onFailure, "block");
  assert.equal(matchers[1]?.matcher, "mcp__ldatm__ask");
  assert.equal(matchers[1]?.onFailure, "block");
  assert.deepEqual(registeredPreToolUseHooks(options), [readSetGuard, askGate], "the read guard, then the same ask gate");

  // AC-FA5.6: read turns count toward the run's caps. AC-FA5.7: the reader is the run's own model.
  assert.equal(READ_TURN_CAP, 6);
  assert.equal(options.maxTurns, 6, "the smaller of READ_TURN_CAP and the 146 turns left");
  assert.equal(readOptions({ ...READ_BASE, resume: { sessionId: "sess-1", spentUsd: 1.5, turns: 147 } }).maxTurns, 3, "the smaller is what is left");
  assert.equal(options.maxBudgetUsd, 24 - 1.5, "the spend cap minus the recorded spend");
  assert.equal(options.model, "model-m");
  assert.equal(options.model, authorOptions(READ_BASE).model, "one reader: the model the device segment runs with");
  assert.equal(options.systemPrompt, "Author contract");
  assert.equal(options.resume, "sess-1");
  assert.equal(options.env?.[SKIP_DEFERRED_ON_RESUME], "1", "the paused call is skipped, not replayed");
  assert.equal(options.env?.CLAUDE_CODE_DISABLE_AUTO_MEMORY, "1");
  assert.throws(() => readOptions({ ...READ_BASE, resume: { sessionId: "sess-1", spentUsd: 24, turns: 4 } }), /no budget left/);
  assert.throws(() => readOptions({ ...READ_BASE, resume: { sessionId: "sess-1", spentUsd: 1, turns: 150 } }), /no budget left/);
});

test("FA43: in a read segment only ask and read_answer pass the guard; in the device segment read_answer is denied and has no allow rule", async () => {
  const signal = new AbortController().signal;
  const read = registeredPreToolUseHooks(readOptions(READ_BASE))[0];
  assert.ok(read);
  assert.equal(read, readSetGuard);
  for (const name of readSetNames()) {
    assert.deepEqual(await invokePreToolUseHook(read, preTool(name, {}), signal), {}, name);
  }
  for (const name of ["Bash", "mcp__ldatm__read_answer_extra", "mcp__ldatm__review", "mcp__other__read_answer"]) {
    assert.equal(decisionOf(await invokePreToolUseHook(read, preTool(name, {}), signal)), "deny", name);
  }
  const denied = await invokePreToolUseHook(read, preTool("mcp__ldatm__act", { step_index: 0 }), signal);
  const reason = denied.hookSpecificOutput?.hookEventName === "PreToolUse" ? String(denied.hookSpecificOutput.permissionDecisionReason) : "";
  assert.match(reason, /paused on a person's answer/);
  assert.match(reason, /mcp__ldatm__ask and mcp__ldatm__read_answer/, "the deny says what to call instead");
  // The guard fails closed here too: a throw blocks under onFailure "block".
  await assert.rejects(() => invokePreToolUseHook(read, preTool("mcp__ldatm__read_answer", undefined), signal), /tool_input/);
  await assert.rejects(() => invokePreToolUseHook(read, preTool("", {}), signal), /tool_name/);

  const device = authorOptions({ model: "model-m", cwd: "/tmp/run-1", stopLossUsd: 25, systemPrompt: "Author contract", askGate });
  assert.equal(closedSetNames().includes("mcp__ldatm__read_answer"), false, "the device segment's closed set does not hold read_answer");
  assert.equal((device.allowedTools ?? []).includes("mcp__ldatm__read_answer"), false);
  const guard = registeredPreToolUseHooks(device)[0];
  assert.ok(guard);
  assert.equal(decisionOf(await invokePreToolUseHook(guard, preTool("mcp__ldatm__read_answer", {}), signal)), "deny");
});
