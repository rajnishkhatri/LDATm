import assert from "node:assert/strict";
import test from "node:test";

import { buildAuthorTools } from "../src/adapters/claude-sdk/tools-sdk.js";
import { notRunText, pausedCallText, refusedInputText, toolResultText } from "../src/tool-text.js";
import type { ToolResult } from "../src/tools.js";

// LL21 (spec ldatm-author-lean-loop, AC-LL5.6; plan §1 choice 4): every word a model reads from a tool is in
// `src/tool-text.ts`. The function that words a helper's result moved there from `tools-sdk.ts`; the three fixed
// wordings below are new, and only the lean loop uses them. No helper is spawned here.

const json = (result: ToolResult): string => JSON.stringify({ exit_code: result.exit_code, stdout: result.stdout, record: result.record ?? null });

test("LL21 AC-LL5.6: the three fixed wordings the lean loop gives a model: a paused call, a call not run, a refused input", () => {
  assert.equal(pausedCallText("ask", "lean-0a1b2c3d-4"), "ask has no result yet: the run paused at this call (tool_use_id lean-0a1b2c3d-4) to wait for a person.");
  assert.equal(notRunText("act"), "act was not run: the run paused at an earlier call of the same reply. Nothing was done for this call.");
  assert.equal(
    refusedInputText("observe", "step_index", "Invalid input: expected number, received string"),
    "observe was not run: its input was refused at step_index: Invalid input: expected number, received string. Fix the input and call observe again.",
  );
  // AC-LL5.2: the refusal names the tool and the field at fault; AC-LL6.4: the paused wording names the loop's call id.
  assert.match(refusedInputText("act", "input", "the arguments are not a JSON object"), /^act was not run: its input was refused at input: /);
  assert.ok(pausedCallText("finalize", "lean-ffffffff-12").includes("lean-ffffffff-12"));
});

test("LL21: a helper result that worked reads as the helper's own text, or as its JSON when it gave none", () => {
  const withText: ToolResult = { exit_code: 0, stdout: "{}", text: "the screen, as the helper words it" };
  assert.deepEqual(toolResultText("observe", withText), { text: "the screen, as the helper words it", failed: false });
  const plain: ToolResult = { exit_code: 0, stdout: '{"a":1}', record: { k: 1 } };
  assert.deepEqual(toolResultText("stamp", plain), { text: '{"exit_code":0,"stdout":"{\\"a\\":1}","record":{"k":1}}', failed: false });
  const noRecord: ToolResult = { exit_code: 0, stdout: "" };
  assert.deepEqual(toolResultText("lint", noRecord), { text: '{"exit_code":0,"stdout":"","record":null}', failed: false });
});

test("LL21: a failed helper result names the tool and the failure, holds the result, and ends with the advice for that refusal", () => {
  const moved: ToolResult = { exit_code: 2, stdout: JSON.stringify({ refused: "dont_tap", next: "other_row", sentence: "The row matches a word the test says not to tap." }) };
  assert.deepEqual(toolResultText("act", moved), {
    text: `act failed: the helper exited 2. ${json(moved)} Next: other_row. The row matches a word the test says not to tap.`,
    failed: true,
  });
  const noSentence: ToolResult = { exit_code: 2, stdout: JSON.stringify({ refused: "x", next: "observe_again" }) };
  assert.equal(toolResultText("act", noSentence).text, `act failed: the helper exited 2. ${json(noSentence)} Next: observe_again.`);

  // No move of its own: the fixed advice. An error message replaces the exit code; a zero exit with an error still failed.
  const bare: ToolResult = { exit_code: 0, stdout: "not json", error: "the page source is empty" };
  assert.deepEqual(toolResultText("observe", bare), {
    text: `observe failed: the page source is empty. ${json(bare)} Try a different candidate, or stop; do not repeat this refused call.`,
    failed: true,
  });
  // A fixture act is recorded, not refused for something the model can fix: no advice at all.
  const fixture: ToolResult = { exit_code: 3, stdout: "{}", fixtureAct: { step_index: 0, candidate_id: "c1", rung: "id", gesture: "tap" } };
  assert.equal(toolResultText("act", fixture).text, `act failed: the helper exited 3. ${json(fixture)}`);
  // A credential in a free-text field: put the field right and call again, whatever move the helper names.
  const credential: ToolResult = { exit_code: 2, stdout: JSON.stringify({ refused: "free_text_credential", next: "fix_call", sentence: "Ignored here." }) };
  assert.equal(toolResultText("act", credential).text, `act failed: the helper exited 2. ${json(credential)} Repeat the call with the field put right.`);
});

test("LL21: a refused reading is told its move, and one with no move is not sent again", () => {
  const again: ToolResult = { exit_code: 2, stdout: JSON.stringify({ refused: "quote_not_found", next: "read_again" }) };
  assert.equal(toolResultText("read_answer", again).text, `read_answer failed: the helper exited 2. ${json(again)} Next: read_again. Send one corrected reading for the same answer text.`);
  const paused: ToolResult = { exit_code: 2, stdout: JSON.stringify({ refused: "tries_used", next: "paused" }) };
  assert.equal(toolResultText("read_answer", paused).text, `read_answer failed: the helper exited 2. ${json(paused)} Next: paused. The run pauses for the person. End your turn and call no other tool.`);
  for (const stdout of [JSON.stringify({ refused: "nothing_to_read" }), JSON.stringify({ refused: "x", next: "made_up_move" }), "not json"]) {
    const none: ToolResult = { exit_code: 2, stdout };
    assert.equal(toolResultText("read_answer", none).text, `read_answer failed: the helper exited 2. ${json(none)} Do not send this reading again. End your turn.`, stdout);
  }
});

test("LL21: the Claude path's tool server hands a model the shared function's words for the same helper result", async () => {
  const results: ToolResult[] = [
    { exit_code: 0, stdout: "{}", text: "the screen" },
    { exit_code: 0, stdout: '{"ok":true}' },
    { exit_code: 2, stdout: JSON.stringify({ refused: "dont_tap", next: "other_row", sentence: "S." }) },
    { exit_code: 1, stdout: "", error: "boom" },
    { exit_code: 3, stdout: "{}", fixtureAct: { step_index: 0, candidate_id: "c1", rung: "id", gesture: "tap" } },
  ];
  for (const name of ["observe", "act", "read_answer", "finalize"]) {
    for (const result of results) {
      const tools = buildAuthorTools({ call: async () => result });
      const item = tools.find((entry) => entry.name === name);
      assert.ok(item, name);
      const out = await item.handler({}, {});
      const worded = toolResultText(name, result);
      assert.deepEqual(out.content, [{ type: "text", text: worded.text }], `${name}: ${result.stdout}`);
      assert.equal(out.isError, worded.failed, `${name}: ${result.stdout}`);
    }
  }
});
