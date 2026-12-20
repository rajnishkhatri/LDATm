import {
  ASK_MATCHER,
  REMOVED_BUILTINS,
  authorOptions,
  closedSetGuard,
  invokePreToolUseHook,
  readOptions,
  readSetGuard,
  registeredPreToolUseHooks,
} from "./options.js";
import { askDeferGate } from "./tools-sdk.js";
import type { AskState } from "../../tools.js";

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

// The read segment (owner-approved policy rows of 2026-12-12, task FA12; free-text spec AC-FA5.1, AC-FA5.3(c),
// AC-FA5.6, AC-FA5.7): the options a `--resume` runs with while a person's answer text is unread.
const read = readOptions({
  model: "model-m",
  cwd: "/tmp/probe",
  stopLossUsd: 25,
  systemPrompt: "Author contract",
  askGate,
  resume: { sessionId: "probe-session", spentUsd: 1.5, turns: 4 },
});
const readAllows = read.allowedTools ?? [];
const readMatchers = read.hooks?.PreToolUse ?? [];
const readHooks = registeredPreToolUseHooks(read);
ok = check("read-dontAsk", read.permissionMode === "dontAsk", String(read.permissionMode)) && ok;
ok = check("read-allow-one", JSON.stringify(readAllows) === JSON.stringify(["mcp__ldatm__read_answer"]), readAllows.join(",")) && ok;
ok = check("read-tools-empty", Array.isArray(read.tools) && read.tools.length === 0, JSON.stringify(read.tools)) && ok;
ok = check("read-builtins-removed", REMOVED_BUILTINS.every((name) => (read.disallowedTools ?? []).includes(name)), (read.disallowedTools ?? []).join(",")) && ok;
ok =
  check(
    "read-hooks-registered",
    readMatchers.length === 2 &&
      readMatchers[0]?.onFailure === "block" &&
      readMatchers[0]?.matcher === undefined &&
      readMatchers[1]?.onFailure === "block" &&
      readMatchers[1]?.matcher === ASK_MATCHER &&
      readHooks[0] === readSetGuard &&
      readHooks[1] === askGate,
    JSON.stringify(readMatchers.map((m) => ({ matcher: m.matcher, onFailure: m.onFailure, hooks: m.hooks.length }))),
  ) && ok;
ok = check("read-model-is-the-runs", read.model === options.model && read.model === "model-m", String(read.model)) && ok;
ok = check("read-turn-cap", read.maxTurns === 6, `maxTurns ${String(read.maxTurns)}, the smaller of READ_TURN_CAP and the 146 turns the run has left`) && ok;
ok = check("read-remaining-spend", read.maxBudgetUsd === 24 - 1.5, `maxBudgetUsd ${String(read.maxBudgetUsd)}`) && ok;
ok = check("read-resumes-session", read.resume === "probe-session", String(read.resume)) && ok;

const readGuard = readHooks[0];
const readGate = readHooks[1];
if (readGuard === undefined || readGate === undefined) {
  ok = check("read-decisions", false, "the read segment registers no guard or no ask gate") && ok;
} else {
  for (const name of SIX) {
    const out = await invokePreToolUseHook(readGuard, pre(name, {}), signal);
    ok = check(`read-denied ${name}`, decision(out) === "deny", JSON.stringify(out)) && ok;
  }
  const readAllowed = await invokePreToolUseHook(readGuard, pre("mcp__ldatm__read_answer", { ask_id: "ask-0001" }), signal);
  ok = check("read-allowed mcp__ldatm__read_answer", Object.keys(readAllowed).length === 0 && readAllows.includes("mcp__ldatm__read_answer"), JSON.stringify(readAllowed)) && ok;
  const readAsk = await invokePreToolUseHook(readGuard, pre("mcp__ldatm__ask", DECISION_INPUT), signal);
  ok = check("read-closed-set-ask", Object.keys(readAsk).length === 0, JSON.stringify(readAsk)) && ok;
  const readAltered = await invokePreToolUseHook(readGuard, pre("mcp__ldatm__read_answer_extra", {}), signal);
  ok = check("read-denied-altered", decision(readAltered) === "deny", JSON.stringify(readAltered)) && ok;
  const readBash = await invokePreToolUseHook(readGuard, pre("Bash", { command: "ls" }), signal);
  ok = check("read-denied-bash", decision(readBash) === "deny", JSON.stringify(readBash)) && ok;
  let readThrew = false;
  try {
    await invokePreToolUseHook(readGuard, pre("mcp__ldatm__read_answer", undefined), signal);
  } catch (err) {
    readThrew = err instanceof Error && /tool_input/.test(err.message);
  }
  ok = check("read-throw-missing-input", readThrew, readThrew ? "threw, so onFailure block blocks" : "returned") && ok;

  // The gate in a read segment: an unread answer text allows, a form with no submit defers, a store that throws blocks.
  store.refusal = { status: "to_read" };
  const toRead = await invokePreToolUseHook(readGate, pre("mcp__ldatm__ask", DECISION_INPUT), signal);
  const rewroteRead = toRead.hookSpecificOutput?.hookEventName === "PreToolUse" && "updatedInput" in toRead.hookSpecificOutput;
  ok = check("read-ask-to-read-allows", decision(toRead) === "allow" && !rewroteRead, JSON.stringify(toRead)) && ok;
  store.refusal = { status: "pending" };
  const waiting = await invokePreToolUseHook(readGate, pre("mcp__ldatm__ask", DECISION_INPUT), signal);
  ok = check("read-ask-pending-defers", decision(waiting) === "defer", JSON.stringify(waiting)) && ok;
  store.refusal = null;
  store.throwing = true;
  let readBlocked = false;
  try {
    await invokePreToolUseHook(readGate, pre("mcp__ldatm__ask", DECISION_INPUT), signal);
  } catch (err) {
    readBlocked = err instanceof Error && /store read failed/.test(err.message);
  }
  ok = check("read-ask-store-throw-blocks", readBlocked, readBlocked ? "threw, so onFailure block blocks" : "returned") && ok;
  store.throwing = false;
}

// The device segment: read_answer has no allow rule, and the closed-set guard denies the name.
if (guard !== undefined) {
  const deviceRead = await invokePreToolUseHook(guard, pre("mcp__ldatm__read_answer", { ask_id: "ask-0001" }), signal);
  ok = check("device-denied mcp__ldatm__read_answer", decision(deviceRead) === "deny" && !allows.includes("mcp__ldatm__read_answer"), JSON.stringify(deviceRead)) && ok;
}

if (!ok) process.exitCode = 1;
