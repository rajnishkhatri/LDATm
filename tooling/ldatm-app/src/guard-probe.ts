import {
  REMOVED_BUILTINS,
  authorOptions,
  closedSetGuard,
  invokePreToolUseHook,
  registeredPreToolUseHooks,
} from "./options.js";

const SIX = [
  "mcp__ldatm__observe",
  "mcp__ldatm__act",
  "mcp__ldatm__write_plan",
  "mcp__ldatm__stamp",
  "mcp__ldatm__lint",
  "mcp__ldatm__finalize",
];

function pre(toolName: string, toolInput: unknown) {
  return {
    hook_event_name: "PreToolUse" as const,
    tool_name: toolName,
    tool_input: toolInput,
    tool_use_id: "probe",
    session_id: "probe",
    transcript_path: "/tmp/probe-transcript",
    cwd: "/tmp/probe",
  };
}

function check(label: string, ok: boolean, detail: string): boolean {
  console.log(`${ok ? "pass" : "fail"} ${label}: ${detail}`);
  return ok;
}

function decision(output: Awaited<ReturnType<typeof invokePreToolUseHook>>): string | undefined {
  return output.hookSpecificOutput?.hookEventName === "PreToolUse" ? output.hookSpecificOutput.permissionDecision : undefined;
}

const options = authorOptions({
  model: "model-m",
  cwd: "/tmp/probe",
  stopLossUsd: 25,
  systemPrompt: "Author contract",
});
const allows = options.allowedTools ?? [];
const removed = options.disallowedTools ?? [];
const matchers = options.hooks?.PreToolUse ?? [];
const hooks = registeredPreToolUseHooks(options);
const signal = new AbortController().signal;
let ok = true;
ok = check("dontAsk", options.permissionMode === "dontAsk", String(options.permissionMode)) && ok;
ok = check("tools-empty", Array.isArray(options.tools) && options.tools.length === 0, JSON.stringify(options.tools)) && ok;
ok = check("no-sandbox", Object.prototype.hasOwnProperty.call(options, "sandbox") === false, "sandbox absent") && ok;
ok = check("builtins-removed", REMOVED_BUILTINS.every((name) => removed.includes(name)), removed.join(",")) && ok;
ok = check("allow-six", JSON.stringify(allows) === JSON.stringify(SIX), allows.join(",")) && ok;
ok =
  check(
    "hook-registered",
    matchers.length === 1 && matchers[0]?.onFailure === "block" && matchers[0]?.matcher === undefined,
    JSON.stringify(matchers.map((m) => ({ matcher: m.matcher, onFailure: m.onFailure, hooks: m.hooks.length }))),
  ) && ok;
ok = check("hook-is-guard", hooks.length === 1 && hooks[0] === closedSetGuard, `${hooks.length} hook(s)`) && ok;

// Every decision goes through the callback the options register, the one the SDK calls.
const guard = hooks[0];
if (guard === undefined) {
  ok = check("decisions", false, "no PreToolUse hook is registered") && ok;
} else {
  for (const name of SIX) {
    const allowed = await invokePreToolUseHook(guard, pre(name, {}), signal);
    ok = check(`allowed ${name}`, Object.keys(allowed).length === 0, JSON.stringify(allowed)) && ok;
  }
  const denied = await invokePreToolUseHook(guard, pre("Bash", { command: "ls" }), signal);
  ok = check("denied-bash", decision(denied) === "deny", JSON.stringify(denied)) && ok;

  const altered = await invokePreToolUseHook(guard, pre("mcp__ldatm__observe_extra", { step_index: 0 }), signal);
  ok = check("denied-altered", decision(altered) === "deny", JSON.stringify(altered)) && ok;

  // A throw blocks under onFailure "block". It must happen for an allowed name too.
  let threw = false;
  try {
    await invokePreToolUseHook(guard, pre("mcp__ldatm__stamp", undefined), signal);
  } catch (err) {
    threw = err instanceof Error && /tool_input/.test(err.message);
  }
  ok = check("throw-missing-input", threw, threw ? "threw" : "returned") && ok;
}

if (!ok) process.exitCode = 1;
