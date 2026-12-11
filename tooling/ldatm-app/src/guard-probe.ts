import {
  ASK_MATCHER,
  REMOVED_BUILTINS,
  authorOptions,
  closedSetGuard,
  invokePreToolUseHook,
  registeredPreToolUseHooks,
} from "./options.js";
import { askDeferGate } from "./tools-sdk.js";
import type { AskState } from "./tools.js";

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

/** A synthetic ask input, the shape the ask tool registers. */
const ASK_INPUT = {
  step_index: 1,
  trigger: "T1",
  prose_step: "E",
  proposal: "The site title row shows the My Site screen.",
  reason: "No row says My Site.",
  rows: ["site-title-button"],
  observe_path: "sources/observe-0002.xml",
};

/** A synthetic decision-form ask input (ask-on-screen spec AC-AS10.1): one word with two candidates, one with none. */
const DECISION_INPUT = {
  observe_path: "sources/observe-0001.xml",
  step_index: 0,
  decisions: [
    { phrase: "Continue", prose_ref: 1, step_index: 0, rows: ["c1", "c2"], pick: "c1", reasoning: "The first is the button.", confidence: 0.6 },
    { phrase: "My Site", prose_ref: "E", step_index: 1, rows: [], pick: null, reasoning: "No item shows it.", confidence: null },
  ],
};

/**
 * A stand-in for the helper's ask store, keyed by the exact bytes the gate passes. It is not a normaliser: the
 * helper's `canonical_json` is the only one, and its selftest covers key order. `throwing` makes the read fail.
 */
const store: { answered: Set<string>; throwing: boolean; refusal: AskState | null } = { answered: new Set<string>(), throwing: false, refusal: null };
const askGate = askDeferGate(async (input): Promise<AskState> => {
  if (store.throwing) throw new Error("probe: the ask store read failed");
  if (store.refusal !== null) return store.refusal;
  return store.answered.has(JSON.stringify(input)) ? { status: "answered" } : { status: "unasked" };
});

const options = authorOptions({
  model: "model-m",
  cwd: "/tmp/probe",
  stopLossUsd: 25,
  systemPrompt: "Author contract",
  askGate,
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
    matchers.length === 2 &&
      matchers[0]?.onFailure === "block" &&
      matchers[0]?.matcher === undefined &&
      matchers[1]?.onFailure === "block" &&
      matchers[1]?.matcher === ASK_MATCHER,
    JSON.stringify(matchers.map((m) => ({ matcher: m.matcher, onFailure: m.onFailure, hooks: m.hooks.length }))),
  ) && ok;
ok =
  check("hook-is-guard", hooks.length === 2 && hooks[0] === closedSetGuard && hooks[1] === askGate, `${hooks.length} hook(s)`) &&
  ok;
ok = check("ask-not-allowed", !allows.some((name) => name.endsWith("__ask")), allows.join(",")) && ok;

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

  const askPasses = await invokePreToolUseHook(guard, pre("mcp__ldatm__ask", ASK_INPUT), signal);
  ok = check("closed-set-ask", Object.keys(askPasses).length === 0, JSON.stringify(askPasses)) && ok;
  const eighth = await invokePreToolUseHook(guard, pre("mcp__ldatm__review", {}), signal);
  ok = check("denied-eighth", decision(eighth) === "deny", JSON.stringify(eighth)) && ok;

  // A throw blocks under onFailure "block". It must happen for an allowed name too.
  let threw = false;
  try {
    await invokePreToolUseHook(guard, pre("mcp__ldatm__stamp", undefined), signal);
  } catch (err) {
    threw = err instanceof Error && /tool_input/.test(err.message);
  }
  ok = check("throw-missing-input", threw, threw ? "threw" : "returned") && ok;
}

// Arm C's ask gate, through the callback the options register on mcp__ldatm__ask (policy §4).
const gate = hooks[1];
if (gate === undefined) {
  ok = check("ask-gate", false, "no ask gate is registered") && ok;
} else {
  const none = await invokePreToolUseHook(gate, pre("mcp__ldatm__ask", ASK_INPUT), signal);
  ok = check("ask-no-answer-defers", decision(none) === "defer", JSON.stringify(none)) && ok;
  store.answered.add(JSON.stringify(ASK_INPUT));
  const bound = await invokePreToolUseHook(gate, pre("mcp__ldatm__ask", ASK_INPUT), signal);
  const rewrote = bound.hookSpecificOutput?.hookEventName === "PreToolUse" && "updatedInput" in bound.hookSpecificOutput;
  ok = check("ask-bound-allows", decision(bound) === "allow" && !rewrote, JSON.stringify(bound)) && ok;
  const near = await invokePreToolUseHook(gate, pre("mcp__ldatm__ask", { ...ASK_INPUT, rows: ["site-title-label"] }), signal);
  ok = check("ask-altered-defers", decision(near) === "defer", JSON.stringify(near)) && ok;
  store.throwing = true;
  let blocked = false;
  try {
    await invokePreToolUseHook(gate, pre("mcp__ldatm__ask", ASK_INPUT), signal);
  } catch (err) {
    blocked = err instanceof Error && /store read failed/.test(err.message);
  }
  ok = check("ask-store-throw-blocks", blocked, blocked ? "threw, so onFailure block blocks" : "returned") && ok;
  store.throwing = false;

  // The decision form and the Table R2 refusals (owner's AS12 re-approval, 2026-12-11).
  const reasonOf = (output: Awaited<ReturnType<typeof invokePreToolUseHook>>): string =>
    output.hookSpecificOutput?.hookEventName === "PreToolUse" ? String(output.hookSpecificOutput.permissionDecisionReason ?? "") : "";
  const askDecision = (input: unknown) => invokePreToolUseHook(gate, pre("mcp__ldatm__ask", input), signal);
  const unasked = await askDecision(DECISION_INPUT);
  ok = check("decision-no-answer-defers", decision(unasked) === "defer", JSON.stringify(unasked)) && ok;
  store.answered.add(JSON.stringify(DECISION_INPUT));
  const answered = await askDecision(DECISION_INPUT);
  const changed = answered.hookSpecificOutput?.hookEventName === "PreToolUse" && "updatedInput" in answered.hookSpecificOutput;
  ok = check("decision-bound-allows", decision(answered) === "allow" && !changed, JSON.stringify(answered)) && ok;
  const [first, second] = DECISION_INPUT.decisions;
  const otherPick = await askDecision({ ...DECISION_INPUT, decisions: [{ ...first, pick: "c2" }, second] });
  ok = check("decision-altered-defers", decision(otherPick) === "defer", JSON.stringify(otherPick)) && ok;
  for (const [label, input] of [
    ["decision-both-forms-denied", { ...DECISION_INPUT, proposal: "The first row.", reason: "It is the button." }],
    ["decision-late-denied", { ...DECISION_INPUT, late: true }],
    ["decision-extra-field-denied", { ...DECISION_INPUT, decisions: [{ ...first, selector: "x" }] }],
  ] as const) {
    const out = await askDecision(input);
    ok = check(label, decision(out) === "deny", reasonOf(out)) && ok;
  }
  for (const [cause, next, move] of [
    ["stale_observe", "observe", "Observe."],
    ["judge_first", "observe", "Observe."],
    ["return_first", "return_or_observe", "Take the one return tap, or observe so the helper rebuilds."],
  ] as const) {
    store.refusal = { refused: cause, next, sentence: "probe" };
    const out = await askDecision(DECISION_INPUT);
    const text = reasonOf(out);
    ok = check(`decision-${cause}-denied-with-move`, decision(out) === "deny" && text.includes(cause) && text.includes(move), text) && ok;
  }
  store.refusal = { refused: "ask_shape", decision: 1, field: "pick", detail: "probe" };
  const shaped = await askDecision(DECISION_INPUT);
  ok = check("decision-shape-denied-names-decision", decision(shaped) === "deny" && reasonOf(shaped).includes("decisions[1], field pick"), reasonOf(shaped)) && ok;
  // Owner's approval of 2026-12-11 (task F19): a credential value in an ask's free text is denied with its move.
  store.refusal = { refused: "free_text_credential", next: "fix_call" };
  const credential = await askDecision(DECISION_INPUT);
  ok = check(
    "decision-credential-denied-with-move",
    decision(credential) === "deny" && reasonOf(credential).includes("free_text_credential") &&
      reasonOf(credential).endsWith("Repeat the call with the field put right."),
    reasonOf(credential),
  ) && ok;
  for (const [label, state] of [
    ["decision-unknown-refusal-blocks", { refused: "credential_like", next: "fix_call" }],
    ["decision-timing-without-move-blocks", { refused: "return_first" }],
  ] as const) {
    store.refusal = state;
    let stopped = false;
    try {
      await askDecision(DECISION_INPUT);
    } catch (err) {
      stopped = err instanceof Error && /ask gate/.test(err.message);
    }
    ok = check(label, stopped, stopped ? "threw, so onFailure block blocks" : "returned") && ok;
  }
  store.refusal = null;
}

if (!ok) process.exitCode = 1;
