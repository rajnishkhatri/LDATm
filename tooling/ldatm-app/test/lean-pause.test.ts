import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { readPrompt, recallPrompt } from "../src/adapters/claude-sdk/resume.js";
import type { ChatMessage } from "../src/adapters/lean/client.js";
import { LEAN_LABEL } from "../src/adapters/lean/loop.js";
import { startPrompt } from "../src/adapters/lean/prompts.js";
import { STATE_FILE, fileStore, loadSaved, memoryStore, opaqueOf, type LeanStateStore, type Saved } from "../src/adapters/lean/state.js";
import type { ResumeToken, SegmentOutcome, ToolResult } from "../src/ports/author-loop.js";
import { notRunText, pausedCallText, toolResultText } from "../src/tool-text.js";
import { CAPS, call, say, usageOk, worked, world, type Step, type Tools } from "./support/lean-world.js";

// LL40 to LL43 (spec ldatm-author-lean-loop, AC-LL6, AC-LL7.3, DR-LL4; plan §3.2, §3.3): the state store, and the
// lean loop's pause, resume and read. The model client is a script of replies, the clock and the timer are fakes, and
// the store is a memory store or a file store in a temporary folder outside this repository. No model is called, no
// address is reached and no key is read.

const LABEL = "ldatm-app/lean";

/** A signed-form ask input and a decision-form one, each as the strict schema accepts it. */
const ASK = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The row.", reason: "No row says so.", rows: ["row-1"], observe_path: "sources/observe-0001.xml" };
const ACT = { step_index: 1, candidate_id: "row-1", rung: "id", gesture: "type" };

/** The dispatcher of a run whose `ask` has no answer yet: it pauses. Every other tool works. */
const askPauses: Tools = (name) => (name === "ask" ? { ok: false, text: "deferred", paused: "ask" } : worked());

/** The saved conversation a store holds, read as the loop wrote it. */
function savedIn(store: LeanStateStore): Saved {
  return JSON.parse(store.load() ?? "null") as Saved;
}

/** A store that counts its saves, over a memory store. */
function counting(): { store: LeanStateStore; saves: string[] } {
  const inner = memoryStore();
  const saves: string[] = [];
  return { saves, store: { save: (text) => { saves.push(text); inner.save(text); }, load: () => inner.load() } };
}

const paused = (out: SegmentOutcome): Extract<SegmentOutcome, { kind: "paused" }> => {
  if (out.kind !== "paused") throw new Error(`the segment ended ${out.kind}${out.kind === "fault" ? ` (${out.reason})` : ""}, not paused`);
  return out;
};

/** A saved conversation written by hand, as DR-LL4 shapes one. */
const SAVED: Saved = {
  schema: 1,
  label: LABEL,
  model: "made-up-model",
  messages: [{ role: "system", content: "SYSTEM" }, { role: "user", content: "FIRST" }],
  paused_call: { id: "lean-0a1b2c3d-1", name: "ask" },
};

function tempDir(t: { after: (fn: () => void) => void }): string {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "lean-pause-"));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}

/** A store that holds one text from the start. */
function holding(text: string | undefined): LeanStateStore {
  const store = memoryStore();
  if (text !== undefined) store.save(text);
  return store;
}

// --- LL40: the state store ---

test("LL40 AC-LL6.7: the file store leaves exactly one file, lean-conversation.json, mode 0600, and no temporary file", (t) => {
  const dir = tempDir(t);
  const store = fileStore(dir);
  assert.equal(store.load(), undefined, "nothing is saved yet, and a load makes no file");
  assert.deepEqual(fs.readdirSync(dir), []);
  store.save("first text");
  assert.equal(STATE_FILE, "lean-conversation.json");
  assert.deepEqual(fs.readdirSync(dir), [STATE_FILE]);
  assert.equal(fs.statSync(path.join(dir, STATE_FILE)).mode & 0o777, 0o600);
  assert.equal(store.load(), "first text");
  // The next pause overwrites the one file, by a rename: the name then points at a new file, never at one half written.
  const before = fs.statSync(path.join(dir, STATE_FILE)).ino;
  store.save("second text");
  assert.notEqual(fs.statSync(path.join(dir, STATE_FILE)).ino, before, "the file was replaced, not written in place");
  assert.deepEqual(fs.readdirSync(dir), [STATE_FILE]);
  assert.equal(fs.statSync(path.join(dir, STATE_FILE)).mode & 0o777, 0o600);
  assert.equal(fileStore(dir).load(), "second text", "a new store object over the same folder reads it");
});

test("LL40 AC-LL6.7: a temporary file left behind with a wider mode doesn't widen the saved file", (t) => {
  const dir = tempDir(t);
  fs.writeFileSync(path.join(dir, `${STATE_FILE}.tmp`), "left by a save that broke off", { mode: 0o644 });
  fileStore(dir).save("the text");
  assert.deepEqual(fs.readdirSync(dir), [STATE_FILE]);
  assert.equal(fs.statSync(path.join(dir, STATE_FILE)).mode & 0o777, 0o600);
  assert.equal(fs.readFileSync(path.join(dir, STATE_FILE), "utf8"), "the text");
});

test("LL40 AC-LL6.7: a save that fails throws and leaves the earlier file whole", (t) => {
  const dir = tempDir(t);
  const store = fileStore(dir);
  store.save("the earlier text");
  // The temporary file's place is taken by a folder, so the write can't happen, whoever runs the test.
  fs.mkdirSync(path.join(dir, `${STATE_FILE}.tmp`));
  assert.throws(() => store.save("the later text"));
  assert.equal(store.load(), "the earlier text");
  assert.equal(fs.statSync(path.join(dir, STATE_FILE)).mode & 0o777, 0o600);
  // A folder that isn't there: the save throws and makes nothing.
  const gone = path.join(dir, "no-such-run");
  assert.throws(() => fileStore(gone).save("text"));
  assert.equal(fs.existsSync(gone), false);
});

test("LL40 plan §3.3: the memory store is a closure over one text, and two stores share nothing", () => {
  const store = memoryStore();
  assert.equal(store.load(), undefined);
  store.save("one");
  store.save("two");
  assert.equal(store.load(), "two");
  assert.equal(memoryStore().load(), undefined);
});

test("LL40 DR-LL4, AC-LL6.9: the opaque part is the file's name and the sha256 of the saved text, and holds none of the text", () => {
  const text = JSON.stringify(SAVED);
  const opaque = opaqueOf(text);
  assert.equal(opaque, `lean-conversation.json#${createHash("sha256").update(text).digest("hex")}`);
  assert.match(opaque, /^lean-conversation\.json#[0-9a-f]{64}$/);
  assert.notEqual(opaqueOf(`${text} `), opaque, "one more character is another hash");
});

test("LL40 DR-LL4, AC-LL6.2: a saved text loads only when it is the text the token names, is schema 1 and carries this loop's label", () => {
  const text = JSON.stringify(SAVED);
  assert.deepEqual(loadSaved(holding(text), opaqueOf(text), LABEL), SAVED);
  // Missing, and not the text the token's hash names.
  assert.equal(loadSaved(memoryStore(), opaqueOf(text), LABEL), undefined);
  assert.equal(loadSaved(holding(text), opaqueOf(`${text}\n`), LABEL), undefined);
  assert.equal(loadSaved(holding(text), "", LABEL), undefined);
  assert.equal(loadSaved(holding(text), opaqueOf(text).replace(STATE_FILE, "other.json"), LABEL), undefined);
  // The store can't read it.
  const broken: LeanStateStore = { save: () => {}, load: () => { throw new Error("EACCES: a made-up read failure"); } };
  assert.equal(loadSaved(broken, opaqueOf(text), LABEL), undefined);
  // The hash is the token's, and the text still isn't a saved conversation of this loop. Each is one change to a good one.
  const bad: unknown[] = [
    { ...SAVED, schema: 2 },
    { ...SAVED, schema: "1" },
    { ...SAVED, label: "ldatm-app/scripted" },
    { ...SAVED, model: 7 },
    { ...SAVED, messages: { role: "system" } },
    { ...SAVED, paused_call: undefined },
    { ...SAVED, paused_call: ["lean-0a1b2c3d-1", "ask"] },
    { ...SAVED, paused_call: { id: 3, name: "ask" } },
    { ...SAVED, paused_call: { id: "lean-0a1b2c3d-1" } },
    [SAVED],
    null,
    "a text",
  ];
  for (const value of bad) {
    const other = JSON.stringify(value);
    assert.equal(loadSaved(holding(other), opaqueOf(other), LABEL), undefined, other);
  }
  for (const other of ["", "{not json", `${text}}`]) assert.equal(loadSaved(holding(other), opaqueOf(other), LABEL), undefined, other);
});

// --- LL41: pause ---

test("LL41 AC-LL6.4, DR-LL4: a paused result saves the conversation once and returns the kind and a token whose opaque is the file's name and the saved text's hash", async () => {
  const { store, saves } = counting();
  const ask = call("ask", ASK);
  const w = world([say("I look.", [call("observe", { step_index: 1 })]), say("I must ask.", [ask])], { tools: askPauses, store });
  const out = paused(await w.loop.run(w.segment()));
  assert.equal(out.pause, "ask");
  assert.equal(saves.length, 1, "saved once");
  assert.equal(w.requests.length, 2, "no model call after the pause");
  assert.equal(out.usage.turns, 2);
  usageOk(out);
  const callId = w.dispatched[1]?.callId ?? "";
  assert.match(callId, /^lean-[0-9a-f]{8}-2$/);
  assert.deepEqual(out.token, { adapter: LEAN_LABEL, open: { kind: "ask", id: "", callId, callName: "ask" }, opaque: opaqueOf(saves[0] ?? "") });
  // DR-LL4, field by field and in its order. The model is the segment's profile name.
  const saved = savedIn(store);
  assert.deepEqual(Object.keys(saved), ["schema", "label", "model", "messages", "paused_call"]);
  assert.equal(saved.schema, 1);
  assert.equal(saved.label, "ldatm-app/lean");
  assert.equal(saved.model, "made-up-model");
  assert.deepEqual(saved.paused_call, { id: callId, name: "ask" });
  // What the model was sent and what it said, and the paused call answered in fixed words that name the loop's call id.
  const sent = w.requests[1]?.messages ?? [];
  assert.deepEqual(saved.messages, [
    ...sent,
    { role: "assistant", content: "I must ask.", toolCalls: [ask] },
    { role: "tool", toolCallId: ask.id, content: pausedCallText("ask", callId) },
  ]);
  assert.match(pausedCallText("ask", callId), new RegExp(`tool_use_id ${callId}\\b`));
  assert.deepEqual(loadSaved(store, out.token.opaque, LEAN_LABEL), saved, "the token names the text that was saved");
});

test("LL41 AC-LL6.4: a later call of the reply that paused isn't dispatched and is answered not run; an earlier one ran", async () => {
  const calls = [call("observe", { step_index: 1 }), call("ask", ASK), call("stamp"), call("finalize")];
  const w = world([say("", calls)], { tools: askPauses });
  const out = paused(await w.loop.run(w.segment()));
  assert.deepEqual(w.dispatched.map((item) => item.name), ["observe", "ask"]);
  assert.equal(w.requests.length, 1);
  const tools = savedIn(w.store).messages.filter((message): message is Extract<ChatMessage, { role: "tool" }> => message.role === "tool");
  assert.deepEqual(tools, [
    { role: "tool", toolCallId: calls[0]?.id, content: toolResultText("observe", { exit_code: 0, stdout: "{}" }).text },
    { role: "tool", toolCallId: calls[1]?.id, content: pausedCallText("ask", out.token.open.callId ?? "") },
    { role: "tool", toolCallId: calls[2]?.id, content: notRunText("stamp") },
    { role: "tool", toolCallId: calls[3]?.id, content: notRunText("finalize") },
  ]);
});

test("LL41 AC-LL6.4: a finalize that awaits review pauses as review, and the saved call is finalize", async () => {
  const w = world([say("Done.", [call("finalize")])], { tools: (name): ToolResult => (name === "finalize" ? { ok: true, text: "awaiting review", paused: "review" } : worked()) });
  const out = paused(await w.loop.run(w.segment()));
  assert.equal(out.pause, "review");
  assert.equal(out.token.open.kind, "review");
  assert.equal(out.token.open.callName, "finalize");
  assert.deepEqual(savedIn(w.store).paused_call, { id: out.token.open.callId, name: "finalize" });
});

test("LL41 AC-LL6.3: a store that can't save gives a fault of class other, reason state_write, and never a pause", async () => {
  const store: LeanStateStore = { save: () => { throw new Error("ENOSPC: a made-up write failure with words that must not be repeated"); }, load: () => undefined };
  const w = world([say("I must ask.", [call("ask", ASK)])], { tools: askPauses, store });
  const out = await w.loop.run(w.segment());
  assert.deepEqual({ kind: out.kind, class: out.kind === "fault" && out.class, reason: out.kind === "fault" && out.reason }, { kind: "fault", class: "other", reason: "state_write" });
  assert.equal(out.usage.turns, 1, "the fault carries the turn that ran");
  assert.equal(w.requests.length, 1);
});

test("LL41 AC-LL6.9: the token holds no text of the conversation", async () => {
  const w = world([say("WORDS-THE-MODEL-SAID", [call("act", { ...ACT, text: "TEXT-THE-RUN-TYPED" }), call("ask", { ...ASK, proposal: "PROPOSAL-TEXT" })])], {
    tools: (name) => (name === "ask" ? { ok: false, text: "deferred", paused: "ask" } : worked("SCREEN-TEXT")),
  });
  const out = paused(await w.loop.run(w.segment({ systemPrompt: "SYSTEM-PROMPT-TEXT", start: { kind: "first", message: "FIRST-MESSAGE-TEXT" } })));
  const stored = w.store.load() ?? "";
  const token = JSON.stringify(out.token);
  for (const text of ["SYSTEM-PROMPT-TEXT", "FIRST-MESSAGE-TEXT", "WORDS-THE-MODEL-SAID", "TEXT-THE-RUN-TYPED", "PROPOSAL-TEXT", "SCREEN-TEXT"]) {
    assert.ok(stored.includes(text), `the saved conversation holds ${text}, in clear (DR-LL4)`);
    assert.ok(!token.includes(text), `the token holds ${text}`);
  }
  assert.match(out.token.opaque, /^lean-conversation\.json#[0-9a-f]{64}$/);
  assert.deepEqual(Object.keys(out.token.open).sort(), ["callId", "callName", "id", "kind"], "no input and no text beside the call's id and name");
});

test("LL41 AC-LL4.4: a pause that came back after the deadline saves nothing: the time cap was first", async () => {
  const { store, saves } = counting();
  const w = world([say("", [call("ask", ASK)])], { store, tools: () => { w.advance(CAPS.ms); return { ok: false, text: "deferred", paused: "ask" }; } });
  const out = await w.loop.run(w.segment());
  assert.equal(out.kind === "stopped" && out.reason, "stop_loss_minutes");
  assert.deepEqual(saves, []);
});

// --- LL42: resume ---

/** A first segment that pauses at an ask, in an adapter object of its own. What it leaves is the store and the token. */
async function pauseFirst(store: LeanStateStore = memoryStore(), steps: Step[] = [say("I look.", [call("observe", { step_index: 1 })]), say("I must ask.", [call("ask", ASK)])]) {
  const w = world(steps, { tools: askPauses, store });
  const out = paused(await w.loop.run(w.segment()));
  return { store, token: out.token, callId: out.token.open.callId ?? "", saved: savedIn(store), text: store.load() ?? "", ids: w.dispatched.map((item) => item.callId) };
}

const resume = (token: ResumeToken, answer = "{}") => ({ start: { kind: "resume", token, answer } as const });
const faultOf = (out: SegmentOutcome): string => (out.kind === "fault" ? `${out.class} ${out.reason}` : out.kind);

test("LL42 plan §1, choice 8: the two start prompts are the Claude path's own files, unchanged, filled with the paused call's id", () => {
  const id = "lean-0a1b2c3d-4";
  assert.equal(startPrompt("resume", id), recallPrompt(id));
  assert.equal(startPrompt("read", id), readPrompt(id));
  assert.match(startPrompt("resume", id), /\(tool_use_id lean-0a1b2c3d-4\)/);
  assert.match(startPrompt("read", id), /\(tool_use_id lean-0a1b2c3d-4\)/);
  assert.notEqual(startPrompt("resume", id), startPrompt("read", id));
  // The id goes in as it is: no replacement pattern is read in it.
  assert.equal(startPrompt("resume", "$&-$1", () => "Call {{tool_use_id}} again.\n"), "Call $&-$1 again.");
  // A file that lost its slot, or holds it twice, fills no prompt: the model is never sent one with no id.
  assert.throws(() => startPrompt("resume", id, () => "Call ask again."), /resume-recall\.md must hold \{\{tool_use_id\}\} exactly once/);
  assert.throws(() => startPrompt("read", id, () => "{{tool_use_id}} and {{tool_use_id}}"), /resume-read\.md must hold \{\{tool_use_id\}\} exactly once/);
});

test("LL42 AC-LL6.5, AC-LL6.8: a new adapter object with the same store resumes from the token alone, and its first request ends with the recall prompt holding the paused call's id", async () => {
  const first = await pauseFirst();
  // A new world is a new adapter object and a new model client: nothing of the first is kept but the store.
  const w = world([say("", [call("ask", ASK)]), say("Stamped.", [call("stamp"), call("finalize")])], { store: first.store });
  const out = await w.loop.run(w.segment({ ...resume(first.token, "ANSWER-TEXT-MARKER"), systemPrompt: "A SYSTEM PROMPT THE RESUME IS HANDED" }));
  assert.equal(out.kind, "finalized", faultOf(out));
  assert.equal(out.usage.turns, 2, "the segment's own turns");
  // The conversation as it was saved, then the recall prompt as the next message, and nothing else.
  assert.deepEqual(w.requests[0]?.messages, [...first.saved.messages, { role: "user", content: recallPrompt(first.callId) }]);
  assert.ok(recallPrompt(first.callId).includes(`(tool_use_id ${first.callId})`));
  // The system prompt is the saved one, once, first.
  assert.deepEqual(w.requests[0]?.messages.filter((message) => message.role === "system"), [{ role: "system", content: "SYSTEM" }]);
  // The person's answer reaches the model as the ask tool's result, never as a prompt.
  assert.ok(!JSON.stringify(w.requests).includes("ANSWER-TEXT-MARKER"));
  assert.deepEqual(w.dispatched.map((item) => item.name), ["ask", "stamp", "finalize"]);
  // AC-LL5.7: the resumed segment's call ids are new.
  for (const item of w.dispatched) assert.match(item.callId, /^lean-[0-9a-f]{8}-[1-3]$/);
  assert.equal(new Set([...first.ids, ...w.dispatched.map((item) => item.callId)]).size, 5);
  // Saved only at a pause: a resume that finished leaves the file as it was.
  assert.equal(first.store.load(), first.text);
});

test("LL42 AC-LL6.8: a pause in a file store is resumed by a new adapter object over a new store object, from the token and the folder alone", async (t) => {
  const dir = tempDir(t);
  const first = await pauseFirst(fileStore(dir));
  assert.deepEqual(fs.readdirSync(dir), [STATE_FILE]);
  assert.equal(first.token.opaque, opaqueOf(fs.readFileSync(path.join(dir, STATE_FILE), "utf8")));
  // The token as a new process builds it from the pause file. The loop reads its label and its opaque part and nothing
  // else: the call the prompt names is the saved conversation's, which the hash covers.
  const token: ResumeToken = { adapter: first.token.adapter, open: { kind: "ask", id: "ask-0001", callId: "an-id-the-loop-never-gave", callName: "ask" }, opaque: first.token.opaque };
  const w = world([say("Done.", [call("finalize")])], { store: fileStore(dir) });
  const out = await w.loop.run(w.segment(resume(token)));
  assert.equal(out.kind, "finalized", faultOf(out));
  assert.deepEqual(w.requests[0]?.messages.at(-1), { role: "user", content: recallPrompt(first.callId) });
  assert.deepEqual(fs.readdirSync(dir), [STATE_FILE]);
});

test("LL42 AC-LL6.1, AC-LL6.2: a token from another label, a missing conversation and a changed conversation each give a fault of class other with no model call", async () => {
  const first = await pauseFirst();
  const changed = first.text.replace("I must ask.", "I must ask!");
  assert.notEqual(changed, first.text);
  const schema2 = JSON.stringify({ ...first.saved, schema: 2 });
  const unreadable: LeanStateStore = { save: () => {}, load: () => { throw new Error("EACCES: a made-up read failure"); } };
  const cases: Array<[what: string, store: LeanStateStore, token: ResumeToken, reason: string]> = [
    ["another loop's token", holding(first.text), { ...first.token, adapter: "ldatm-app/scripted" }, "other token_label"],
    ["the Claude loop's token", holding(first.text), { ...first.token, adapter: "ldatm-app" }, "other token_label"],
    ["no saved conversation", memoryStore(), first.token, "other no_saved_conversation"],
    ["a store that can't read", unreadable, first.token, "other no_saved_conversation"],
    ["a changed conversation", holding(changed), first.token, "other no_saved_conversation"],
    ["a token for another text", holding(first.text), { ...first.token, opaque: opaqueOf(changed) }, "other no_saved_conversation"],
    ["a token with no hash", holding(first.text), { ...first.token, opaque: STATE_FILE }, "other no_saved_conversation"],
    ["a conversation that isn't schema 1", holding(schema2), { ...first.token, opaque: opaqueOf(schema2) }, "other no_saved_conversation"],
  ];
  for (const [what, store, token, reason] of cases) {
    for (const start of [{ kind: "resume", token, answer: "{}" }, { kind: "read", token, prompt: "" }] as const) {
      const w = world([say("This reply must never be asked for.", [call("finalize")])], { store });
      const out = await w.loop.run(w.segment({ start }));
      assert.equal(faultOf(out), reason, `${what}, ${start.kind}`);
      assert.equal(w.requests.length, 0, `${what}, ${start.kind}: no model call`);
      assert.deepEqual(w.dispatched, []);
      assert.equal(out.usage.turns, 0);
      usageOk(out);
    }
  }
  // The good token over the good store still resumes: each case above is one change to it.
  const good = world([say("Done.", [call("finalize")])], { store: holding(first.text) });
  assert.equal((await good.loop.run(good.segment(resume(first.token)))).kind, "finalized");
});

test("LL42 AC-LL6.4: a resumed segment that pauses again saves the whole conversation under the new call, with a new opaque", async () => {
  const first = await pauseFirst();
  const again = call("ask", { ...ASK, step_index: 2 });
  const w = world([say("I ask again.", [call("ask", ASK)]), say("Another question.", [again])], { store: first.store, tools: (name, input) => (name === "ask" && (input as { step_index: number }).step_index === 2 ? { ok: false, text: "deferred", paused: "ask" } : worked()) });
  const out = paused(await w.loop.run(w.segment(resume(first.token))));
  const saved = savedIn(first.store);
  assert.notEqual(out.token.opaque, first.token.opaque);
  assert.equal(out.token.opaque, opaqueOf(first.store.load() ?? ""));
  assert.deepEqual(saved.paused_call, { id: w.dispatched[1]?.callId, name: "ask" });
  assert.equal(out.token.open.callId, saved.paused_call.id);
  assert.notEqual(saved.paused_call.id, first.callId);
  // What the model was sent and what it said: the first conversation, the recall prompt, and this segment's turns.
  assert.deepEqual(saved.messages.slice(0, first.saved.messages.length + 1), [...first.saved.messages, { role: "user", content: recallPrompt(first.callId) }]);
  assert.deepEqual(saved.messages.at(-1), { role: "tool", toolCallId: again.id, content: pausedCallText("ask", saved.paused_call.id) });
  // And that pause resumes in turn, with its own call named.
  const next = world([say("Done.", [call("finalize")])], { store: first.store });
  assert.equal((await next.loop.run(next.segment(resume(out.token)))).kind, "finalized");
  assert.deepEqual(next.requests[0]?.messages.at(-1), { role: "user", content: recallPrompt(saved.paused_call.id) });
});

test("LL42 AC-LL7.3: text the run typed before a pause shows as [typed] in a model row after a resume by a new adapter object", async () => {
  const first = await pauseFirst(memoryStore(), [say("I type it.", [call("act", { ...ACT, text: "typed-before-the-pause" }), call("act", { ...ACT, text_env: "MADE_UP_VARIABLE" })]), say("I must ask.", [call("ask", ASK)])]);
  const w = world([say("Earlier I typed typed-before-the-pause into the field.", [call("finalize")])], { store: first.store });
  assert.equal((await w.loop.run(w.segment(resume(first.token)))).kind, "finalized");
  assert.deepEqual(w.rows.map((row) => row.text), ["Earlier I typed [typed] into the field."]);
});

// --- LL43: read ---

const READ_TOOLS = ["ask", "read_answer"];
const READING = { ask_id: "ask-1", summary: "You picked the row.", sure: true, answers: [{ decision: 0, answer: "pick", row: "row-1", quote: "yes" }] };
const read = (token: ResumeToken) => ({ start: { kind: "read", token, prompt: "" } as const });

test("LL43 AC-LL6.6, AC-LL7.2: a read start's request ends with the read prompt and offers only the dispatcher's allowed names, and its model rows carry the part read", async () => {
  const first = await pauseFirst();
  const { store, saves } = counting();
  store.save(first.text);
  const w = world([say("I read the answer.", [call("ask", ASK)]), say("My reading.", [call("read_answer", READING)]), say("Sent.")], { store, allowed: READ_TOOLS });
  const out = await w.loop.run(w.segment(read(first.token)));
  assert.equal(out.kind === "stopped" && out.reason, "ended_without_finalize", faultOf(out));
  assert.equal(out.usage.turns, 3);
  assert.deepEqual(w.requests[0]?.messages, [...first.saved.messages, { role: "user", content: readPrompt(first.callId) }]);
  assert.ok(readPrompt(first.callId).includes(`(tool_use_id ${first.callId})`));
  for (const request of w.requests) assert.deepEqual(request.tools, READ_TOOLS);
  assert.deepEqual(w.dispatched.map((item) => item.name), ["ask", "read_answer"]);
  assert.deepEqual(w.rows.map((row) => [row.kind, row.part, row.turn]), [["model_turn", "read", 1], ["model_turn", "read", 2], ["model_turn", "read", 3]]);
  // It ended with no pause, so nothing was saved and the saved text is as it was.
  assert.deepEqual(saves, [first.text]);
  assert.equal(store.load(), first.text);
});

test("LL43 AC-LL6.6: after a read that ended without a pause, the resume starts from the conversation as it was saved, with none of the read's turns", async () => {
  const first = await pauseFirst();
  const reading = world([say("READ-SEGMENT-WORDS", [call("ask", ASK)]), say("Sent.")], { store: first.store, allowed: READ_TOOLS });
  await reading.loop.run(reading.segment(read(first.token)));
  const w = world([say("Done.", [call("finalize")])], { store: first.store });
  assert.equal((await w.loop.run(w.segment(resume(first.token)))).kind, "finalized");
  assert.deepEqual(w.requests[0]?.messages, [...first.saved.messages, { role: "user", content: recallPrompt(first.callId) }]);
  assert.ok(!JSON.stringify(w.requests).includes("READ-SEGMENT-WORDS"));
  assert.deepEqual(w.rows.map((row) => row.part), ["author"], "a resume's rows are the author part's");
});

test("LL43 AC-LL6.6: a read that ends paused saves the conversation and returns a new opaque, and the call the run paused on stays the one a resume recalls", async () => {
  const first = await pauseFirst();
  const other = call("ask", { ...ASK, proposal: "Another row." });
  const reading = call("read_answer", READING);
  const w = world([say("I ask something else.", [other, reading])], { store: first.store, allowed: READ_TOOLS, tools: askPauses });
  const out = paused(await w.loop.run(w.segment(read(first.token))));
  assert.equal(out.pause, "ask");
  assert.notEqual(out.token.opaque, first.token.opaque);
  assert.equal(out.token.opaque, opaqueOf(first.store.load() ?? ""));
  assert.deepEqual(w.dispatched.map((item) => item.name), ["ask"]);
  // What the model was sent and what it said: the first conversation, the read prompt, and the read segment's turn.
  const saved = savedIn(first.store);
  assert.deepEqual(saved.messages, [
    ...first.saved.messages,
    { role: "user", content: readPrompt(first.callId) },
    { role: "assistant", content: "I ask something else.", toolCalls: [other, reading] },
    { role: "tool", toolCallId: other.id, content: pausedCallText("ask", w.dispatched[0]?.callId ?? "") },
    { role: "tool", toolCallId: reading.id, content: notRunText("read_answer") },
  ]);
  // The driver's rule (drive.ts, readSegment): an ask the read segment deferred opens no form, so the call to recall
  // stays the one the run paused on. The saved conversation says the same.
  assert.deepEqual(saved.paused_call, first.saved.paused_call);
  // The token the driver builds for the resume that follows: the first pause's, with the read's opaque.
  const next = world([say("Done.", [call("finalize")])], { store: first.store });
  assert.equal((await next.loop.run(next.segment(resume({ ...first.token, opaque: out.token.opaque })))).kind, "finalized");
  assert.deepEqual(next.requests[0]?.messages, [...saved.messages, { role: "user", content: recallPrompt(first.callId) }]);
  // The first pause's own opaque no longer names the saved text.
  const stale = world([say("Never asked for.")], { store: first.store });
  assert.equal(faultOf(await stale.loop.run(stale.segment(resume(first.token)))), "other no_saved_conversation");
});
