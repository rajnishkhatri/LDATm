import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import type { PreToolUseHookInput } from "@anthropic-ai/claude-agent-sdk";

import {
  OBSERVE_INJECTION_EXPOSURE,
  PERMISSION_APPROVAL,
  REMOVED_BUILTINS,
  authorOptions,
  invokeClosedSetGuard,
  spendCap,
} from "../src/options.js";
import { TOOL_NAMES } from "../src/tools.js";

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

test("the tool list is the six names, the turn cap is 150, and there is no settings source or subagent option", () => {
  const options = authorOptions({
    model: "model-m",
    cwd: "/tmp/run-1",
    stopLossUsd: 25,
    systemPrompt: "Author contract",
  });
  assert.equal(options.maxTurns, 150);
  assert.equal(options.maxBudgetUsd, 24);
  assert.deepEqual(options.settingSources, []);
  assert.equal(Object.prototype.hasOwnProperty.call(options, "agents"), false);
  assert.deepEqual(
    (options.allowedTools ?? []).map((name) => name.split("__").at(-1)),
    [...TOOL_NAMES],
  );
  assert.equal((options.allowedTools ?? []).length, 6);
});

test("each option cites a mirror page", () => {
  const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
  const src = fs.readFileSync(path.join(appDir, "src/options.ts"), "utf8");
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
  const matcher = options.hooks?.PreToolUse?.[0];
  assert.equal(matcher?.onFailure, "block");
  assert.equal(matcher?.matcher, undefined);
  assert.equal(PERMISSION_APPROVAL.date, "2026-12-08");
  assert.equal(PERMISSION_APPROVAL.approver, "the owner");
  assert.match(OBSERVE_INJECTION_EXPOSURE, /page-source text/);

  const signal = new AbortController().signal;
  const allowed = await invokeClosedSetGuard(preTool("mcp__ldatm__observe", { step_index: 0 }), signal);
  assert.deepEqual(allowed, {});
  const denied = await invokeClosedSetGuard(preTool("Bash", { command: "ls" }), signal);
  assert.equal(denied.hookSpecificOutput?.hookEventName, "PreToolUse");
  if (denied.hookSpecificOutput?.hookEventName === "PreToolUse") {
    assert.equal(denied.hookSpecificOutput.permissionDecision, "deny");
  }
  const altered = await invokeClosedSetGuard(preTool("mcp__ldatm__observe_extra", { step_index: 0 }), signal);
  if (altered.hookSpecificOutput?.hookEventName === "PreToolUse") {
    assert.equal(altered.hookSpecificOutput.permissionDecision, "deny");
  } else {
    assert.fail("altered tool name was not denied");
  }
  await assert.rejects(() => invokeClosedSetGuard(preTool("Bash", undefined), signal), /tool_input/);
});
