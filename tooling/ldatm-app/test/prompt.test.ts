import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { fillRecall, recallPrompt } from "../src/runner.js";

test("the author system prompt states the contract and no handler flags", () => {
  const prompt = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/author-system.md");
  const text = fs.readFileSync(prompt, "utf8");
  for (const phrase of ["strongest_unique", "not_checked", "no_progress:", "resolve_studio:", "login_profile_miss:"]) {
    assert.equal(text.includes(phrase), true, phrase);
  }
  const rule = text.split("\n\n").find((part) => part.includes("login profile") && part.includes("credential screen"));
  assert.ok(rule, "a set login profile rule must name the credential screen");
  assert.match(rule, /set/);
  assert.match(rule, /do not|must not/i);
  for (const flag of ["--profile", "--agent", "--model", "--run-dir"]) {
    assert.equal(text.includes(flag), false, flag);
  }
});

test("the completion pair comes from the screen the tap leads to, and lint follows stamp (AC-AA4.4, CQ-AA16)", () => {
  const prompt = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/author-system.md");
  const parts = fs.readFileSync(prompt, "utf8").split("\n\n");
  const pair = parts.find((part) => part.includes("completion claim"));
  assert.ok(pair, "a completion claim rule must exist");
  assert.match(pair, /in the plan/);
  assert.match(pair, /screen the tap leads to/);
  assert.match(pair, /not a row on the step's own observe/);
  assert.match(pair, /in-progress query/);
  assert.match(pair, /not a row on that screen/);
  const lint = parts.find((part) => part.includes("lint"));
  assert.ok(lint, "a lint rule must exist");
  assert.match(lint, /after stamp succeeds/);
});

test("the collection block query goes only with expected_count, from the step's own observe (AC-AA4.4, CQ-AA17)", () => {
  const prompt = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/author-system.md");
  const parts = fs.readFileSync(prompt, "utf8").split("\n\n");
  const block = parts.find((part) => part.includes("end_state_block_query"));
  assert.ok(block, "a collection block rule must exist");
  assert.match(block, /only with expected_count/);
  assert.match(block, /step's own observe/);
});

test("a step that leaves its screen names its arrival row, and the in-progress query is optional (AC-IB1.1, AC-IB1.2)", () => {
  const prompt = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/author-system.md");
  const parts = fs.readFileSync(prompt, "utf8").split("\n\n");
  const arrival = parts.find((part) => part.includes("arrival_query"));
  assert.ok(arrival, "an arrival rule must exist");
  assert.match(arrival, /departed/);
  assert.match(arrival, /screen the tap leads to/);
  assert.match(arrival, /not a row on the step's own observe/);
  assert.match(arrival, /keyboard/);
  assert.match(arrival, /deadline_s/);
  const pair = parts.find((part) => part.includes("completion claim"));
  assert.ok(pair, "a completion claim rule must exist");
  assert.match(pair, /only when/);
});

test("the prompt states the target, binding and ask rules, and that a helper refusal means ask or stop (AC-IB10.2)", () => {
  const prompt = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/author-system.md");
  const parts = fs.readFileSync(prompt, "utf8").split("\n\n");
  const targets = parts.find((part) => part.includes("prose_targets"));
  assert.ok(targets, "a targets rule must exist");
  for (const word of ["prose_ref", "verbatim", "helper_kind", "setup_covers"]) assert.match(targets, new RegExp(word), word);
  const ask = parts.find((part) => part.includes("call ask"));
  assert.ok(ask, "an ask rule must exist");
  assert.match(ask, /alone in a turn/);
  assert.match(ask, /binding_ref/);
  assert.match(ask, /pauses/);
  assert.match(ask, /never mark a step certain|no field marks a step certain/i);
  const refusals = parts.find((part) => part.includes("uncertain_step"));
  assert.ok(refusals, "a refusal rule must exist");
  for (const reason of ["uncertain_step", "unasked_deviation", "awaiting_review"]) assert.match(refusals, new RegExp(reason), reason);
  assert.match(refusals, /ask or stop/);
  assert.match(refusals, /never work around/i);
});

test("the prompt and the skill state try, probe, then the refusal's next move (AC-AS10.2, AC-AS2.8)", () => {
  const here = path.dirname(fileURLToPath(import.meta.url));
  const prompt = fs.readFileSync(path.resolve(here, "../../prompts/author-system.md"), "utf8");
  const skill = fs.readFileSync(path.resolve(here, "../../../ldatm-skills-bundle/ldatm-author/SKILL.md"), "utf8");
  const sentences = [
    "Name the prose step on every act",
    "the memory hit",
    "the row an instruction in the test singles out",
    "your own ranking",
    "each candidate at most once",
    "quote them in instruction",
    "in one line",
    "Never tap an avoided row",
    "tappable false",
    "Probe once for an expected word",
    "Never withdraw a lock",
    "wrong_tap",
    "several rows show",
    "the step types is not an item",
    "exactly as the prose writes it",
    "honest confidence",
    "no plan step for a detour",
    "helper unplanned_screen",
    "no assist_trigger",
    "expect: stay",
    "finished_query",
    "tapped item's value alone",
  ];
  const moves: Array<[string, string]> = [
    ["stale_observe", "Observe"],
    ["step_unnamed", "Repeat the call with the field put right"],
    ["judge_pending", "Observe"],
    ["off_path", "return tap"],
    ["return_limit", "Observe"],
    ["dont_tap", "Pick another row"],
    ["device_off_path", "Ask now"],
    ["ask_first", "Ask now"],
    ["conflicting", "Ask now"],
    ["low_confidence", "Ask now"],
    ["trial_cap", "Ask now"],
    ["probe_not_pending", "needs no probe"],
    ["probe_limit", "Ask now"],
    ["probe_repeat", "Pick another row"],
    ["arrival_pending", "Probe once"],
    ["step_done", "later step"],
    ["word_locked", "locked row"],
    ["trial_repeat", "Pick another row"],
    ["untappable", "Pick another row"],
    ["memory_first", "Pick another row"],
    ["memory_rejected", "Pick another row"],
    ["stay_unchecked", "Repeat the call with the field put right"],
    ["uncertain_step", "words it names"],
  ];
  for (const text of [prompt, skill]) {
    const flat = text.replace(/\s+/g, " ");
    for (const sentence of sentences) assert.equal(flat.includes(sentence), true, sentence);
    for (const [cause, move] of moves) {
      assert.equal(flat.includes(cause), true, cause);
      assert.equal(flat.includes(move), true, `${cause} ${move}`);
    }
    assert.equal(/named target that no row matches/.test(flat), false);
    assert.equal(/phrase the prose names that no row on the observe matches/.test(flat), false);
  }
});

test("the prompt states the assist trigger rule, and that a person, not the agent, makes an assist (IB54, AC-IB9.2)", () => {
  const prompt = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/author-system.md");
  const text = fs.readFileSync(prompt, "utf8");
  const rule = text.split("\n\n").find((part) => part.includes("assist_trigger"));
  assert.ok(rule, "an assist trigger rule must exist");
  assert.match(rule, /dismiss or unplanned_screen/);
  assert.match(rule, /own observe/);
  assert.match(rule, /copied exactly/);
  assert.match(rule, /error/);
  assert.match(rule, /person/);
  assert.match(rule, /you never make a step an assist/i);
  for (const field of ["assist_max_firings", "kind: assist", '"kind"']) assert.equal(text.includes(field), false, field);
});

// IB35 follow-up (owner, 2026-12-09, "Move it to prompts/"): the recall prompt is model-facing text, so it lives
// under prompts/, which the eval binding's version_files hash. In runner.ts the eval version could not see it.
const PROMPTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts");

test("the resume's recall prompt is read from prompts/resume-recall.md and keeps the PoC's text", () => {
  const template = fs.readFileSync(path.join(PROMPTS, "resume-recall.md"), "utf8");
  assert.equal(template.split("{{tool_use_id}}").length, 2, "exactly one {{tool_use_id}} slot");
  assert.equal(recallPrompt("toolu_01AbC"), template.trimEnd().replace("{{tool_use_id}}", "toolu_01AbC"));
  // Byte for byte the text the skip-switch PoC (5 of 5) and the IB35 recall probe (11 of 11) passed with.
  assert.equal(
    recallPrompt("toolu_01AbC"),
    "A person has answered the ask you made in your last turn (tool_use_id toolu_01AbC). " +
      "Call ask again, alone in your turn, with exactly the same input as that call.",
  );
  const runner = fs.readFileSync(path.resolve(PROMPTS, "../src/runner.ts"), "utf8");
  assert.equal(runner.includes("Call ask again"), false, "the text lives only under prompts/");
});

test("a recall template without exactly one slot is refused, and an id is inserted literally", () => {
  assert.throws(() => fillRecall("no slot here", "toolu_01"), /resume-recall\.md/);
  assert.throws(() => fillRecall("{{tool_use_id}} and {{tool_use_id}}", "toolu_01"), /resume-recall\.md/);
  assert.equal(fillRecall("id {{tool_use_id}}.\n", "toolu_$&_1"), "id toolu_$&_1.");
});
