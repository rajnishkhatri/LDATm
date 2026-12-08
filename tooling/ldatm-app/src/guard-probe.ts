import {
  OBSERVE_INJECTION_EXPOSURE,
  PERMISSION_APPROVAL,
  authorOptions,
  invokeClosedSetGuard,
} from "./options.js";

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

const options = authorOptions({
  model: "model-m",
  cwd: "/tmp/probe",
  stopLossUsd: 25,
  systemPrompt: "Author contract",
});
const allows = options.allowedTools ?? [];
const signal = new AbortController().signal;
let ok = true;
ok = check("approval", PERMISSION_APPROVAL.date === "2026-12-08" && PERMISSION_APPROVAL.approver === "the owner", `${PERMISSION_APPROVAL.date} ${PERMISSION_APPROVAL.approver}`) && ok;
ok = check("injection", OBSERVE_INJECTION_EXPOSURE === "observe results carry page-source text", OBSERVE_INJECTION_EXPOSURE) && ok;
ok = check("dontAsk", options.permissionMode === "dontAsk", String(options.permissionMode)) && ok;
ok = check("tools-empty", Array.isArray(options.tools) && options.tools.length === 0, JSON.stringify(options.tools)) && ok;
ok = check("no-sandbox", Object.prototype.hasOwnProperty.call(options, "sandbox") === false, "sandbox absent") && ok;
ok = check("bash-removed", (options.disallowedTools ?? []).includes("Bash"), (options.disallowedTools ?? []).join(",")) && ok;
ok =
  check(
    "allow-six",
    allows.length === 6 && allows.every((name) => name.startsWith("mcp__ldatm__")),
    allows.join(","),
  ) && ok;

const allowed = await invokeClosedSetGuard(pre("mcp__ldatm__observe", { step_index: 0 }), signal);
ok = check("allowed-observe", Object.keys(allowed).length === 0, JSON.stringify(allowed)) && ok;

const denied = await invokeClosedSetGuard(pre("Bash", { command: "ls" }), signal);
const deniedDecision =
  denied.hookSpecificOutput?.hookEventName === "PreToolUse" ? denied.hookSpecificOutput.permissionDecision : undefined;
ok = check("denied-bash", deniedDecision === "deny", JSON.stringify(denied)) && ok;

const altered = await invokeClosedSetGuard(pre("mcp__ldatm__observe_extra", { step_index: 0 }), signal);
const alteredDecision =
  altered.hookSpecificOutput?.hookEventName === "PreToolUse" ? altered.hookSpecificOutput.permissionDecision : undefined;
ok = check("denied-altered", alteredDecision === "deny", JSON.stringify(altered)) && ok;

let threw = false;
try {
  await invokeClosedSetGuard(pre("Bash", undefined), signal);
} catch (err) {
  threw = err instanceof Error && /tool_input/.test(err.message);
}
ok = check("throw-missing-input", threw, threw ? "threw" : "returned") && ok;

if (!ok) process.exitCode = 1;
