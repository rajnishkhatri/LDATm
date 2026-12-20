import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import type { ReplayReply } from "../src/adapters/lean/replay.js";
import { main } from "../src/cli.js";
import { realCheck } from "./support/contract.js";
import { endpoint, failure, filesUnder, reply, toolCall } from "./support/lean-run.js";
import { storyHelpers } from "./support/scripted-run.js";
import { eventRows, inWorld, type World } from "./support/world.js";

// The key never reaches the record (ADR 0030 FF-30.5; spec ldatm-author-lean-loop, AC-LL3.1, AC-LL3.5, AC-LL2.11;
// task LL56). Each run below goes through the command line in live mode on a page fixture, with a made-up profile
// row, a fake `fetch` and fake helpers. The key's value is a made-up marker. No model, no real key, no address.

/** The key's value in every run here. It is made up, and it has the shape an error code may have (AC-LL2.11). */
const MARKER = "MARKER-not-a-real-value-9c1d";
const ROW = { name: "made-up-model", model: "made-up-wire-id", base_url: "https://endpoint.invalid/v1", key_env: "MADE_UP_KEY", usd_per_mtok_in: 1, usd_per_mtok_out: 2, data_terms_accepted: "2026-12-20" };
const ASK = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The row.", reason: "No row says so.", rows: ["row-1"], observe_path: "sources/observe-0001.xml" };

/** Where a value is held: each file under the folders, by its path, and each log line, by its number. */
export function holders(value: string, folders: readonly string[], logs: readonly string[]): string[] {
  const out: string[] = [];
  for (const folder of folders) for (const item of filesUnder(folder)) if (item.text.includes(value)) out.push(`file ${item.file}`);
  logs.forEach((line, index) => {
    if (line.includes(value)) out.push(`log line ${index + 1}`);
  });
  return out;
}

/** An endpoint's error that repeats the key everywhere an error body can hold text, its code included. */
function echoes(status: number, headers: Record<string, string> = {}): ReplayReply {
  return { status, headers, body: { error: { code: MARKER, type: `invalid_${MARKER}`, message: `Incorrect key provided: ${MARKER}.`, param: MARKER }, detail: `Bearer ${MARKER}` } };
}

type Answers = readonly ReplayReply[] | ((before: number) => ReplayReply);
type Ran = { code: number; logs: string[]; sent: ReturnType<typeof endpoint>["sent"]; helperArgs: string; reason: unknown; found: string[] };

/** One run of `--loop lean` from the command line, in live mode on a fixture, and where the marker is afterwards. */
async function liveRun(box: World, answers: Answers | typeof fetch): Promise<Ran> {
  const helpers = storyHelpers(box, { "ask-status": { code: 0, stdout: JSON.stringify({ status: "unasked" }) } });
  const fixture = path.join(box.subjects, "runs", "page.xml");
  fs.writeFileSync(fixture, "<hierarchy/>\n");
  const table = path.join(box.subjects, "made-up-profiles.json");
  fs.writeFileSync(table, JSON.stringify({ schema: 1, profiles: [ROW] }));
  const net = typeof answers === "function" && answers.length !== 1 ? { fetch: answers as typeof fetch, sent: [] } : endpoint(answers as Answers);
  const logs: string[] = [];
  const code = await main(
    ["--run-dir", box.run, "--subjects-root", box.subjects, "--loop", "lean", "--model", "made-up-model", "--fixture-source", fixture],
    { execFile: helpers.execFile, allowlistPath: box.allowlist, profilesPath: table, env: { MADE_UP_KEY: MARKER }, fetch: net.fetch, log: (line) => logs.push(line) },
    { check: realCheck() },
  );
  const metaFile = path.join(box.run, "author-meta.json");
  const meta = fs.existsSync(metaFile) ? (JSON.parse(fs.readFileSync(metaFile, "utf8")) as Record<string, unknown>) : {};
  // The whole world is read: the run folder, with `lean-conversation.json` in it, and the ledger beside it.
  return { code, logs, sent: net.sent, helperArgs: JSON.stringify(helpers.calls), reason: meta.failure_reason, found: holders(MARKER, [box.subjects], logs) };
}

test("ADR 0030 FF-30.5 (AC-LL3.1, AC-LL3.5, AC-LL2.11): the key's value is in no file of the run folder and no log line, across a finish, a pause and each fault class, with the value in every error body", async (t) => {
  const real = t.mock.method(globalThis, "fetch", () => Promise.reject(new Error("the test called the real fetch")));

  // The check can fail: the marker planted in an events row, in the saved conversation and in a log line is found.
  await inWorld(async (box) => {
    assert.deepEqual(holders(MARKER, [box.run], []), []);
    fs.appendFileSync(path.join(box.run, "run-events.jsonl"), `${JSON.stringify({ type: "model_turn", text: `the key is ${MARKER}` })}\n`);
    fs.mkdirSync(path.join(box.run, "sources"), { recursive: true });
    fs.writeFileSync(path.join(box.run, "sources", "note.txt"), MARKER);
    assert.deepEqual(holders(MARKER, [box.run], ["a line", `authorization: Bearer ${MARKER}`]), ["file run-events.jsonl", "file sources/note.txt", "log line 2"]);
  });

  const observe = reply("I look first.", [toolCall("call_1", "observe", { step_index: 1 })]);
  const thrown: typeof fetch = () => Promise.reject(new Error(`connect failed for Bearer ${MARKER}`));
  const cases: Array<{ why: string; answers: Answers | typeof fetch; code: number; requests: number; reason?: RegExp }> = [
    // A run that finishes, and a run that pauses on an ask and so leaves the conversation in `lean-conversation.json`.
    { why: "finish", answers: [observe, reply("I stamp.", [toolCall("call_2", "stamp")]), reply(null, [toolCall("call_3", "finalize")])], code: 0, requests: 3 },
    { why: "pause", answers: [observe, reply("I must ask.", [toolCall("call_2", "ask", ASK)])], code: 5, requests: 2 },
    // Each fault class of the port, most after one good turn, so the fault comes to a run that already has rows. An
    // account fault exits 4 with the client's line in its reason; the others exit 1, and the driver's reason holds the
    // class, or for `other` the client's line. In none is there room for an endpoint's own words.
    { why: "auth, 401", answers: [observe, echoes(401)], code: 4, requests: 2, reason: /^api_auth: http_401$/ },
    { why: "auth, 403 on the first call", answers: [echoes(403)], code: 4, requests: 1, reason: /^api_auth: http_403$/ },
    { why: "usage_limit, 402", answers: [observe, echoes(402)], code: 4, requests: 2, reason: /^api_usage_limit: http_402$/ },
    { why: "usage_limit, 429 with a quota code", answers: [observe, failure(429, "insufficient_quota", `No credit left for ${MARKER}.`)], code: 4, requests: 2, reason: /^api_usage_limit: http_429 insufficient_quota$/ },
    { why: "retries_exhausted, 500 three times", answers: [observe, echoes(500), echoes(500), echoes(503)], code: 1, requests: 4, reason: /^no_progress: runner_error retries_exhausted$/ },
    { why: "retries_exhausted, a connection error whose text holds the key", answers: thrown, code: 1, requests: 0, reason: /^no_progress: runner_error retries_exhausted$/ },
    { why: "other, 400", answers: [observe, echoes(400)], code: 1, requests: 2, reason: /^no_progress: runner_error http_400$/ },
    { why: "other, a redirect to an address that holds the key", answers: [observe, echoes(302, { location: `https://elsewhere.invalid/?key=${MARKER}` })], code: 1, requests: 2, reason: /^no_progress: runner_error redirect$/ },
    { why: "other, a 200 that is no chat reply", answers: [observe, { status: 200, headers: {}, body: { note: `the key is ${MARKER}` } }], code: 1, requests: 2, reason: /^no_progress: runner_error bad_response$/ },
    { why: "refusal", answers: [observe, { status: 200, headers: {}, body: { choices: [{ index: 0, message: { role: "assistant", content: null, refusal: `I can't, and the key is ${MARKER}.` }, finish_reason: "stop" }], usage: { prompt_tokens: 100, completion_tokens: 10 } } }], code: 1, requests: 2, reason: /^no_progress: runner_error refusal$/ },
  ];
  for (const item of cases) {
    await inWorld(async (box) => {
      const ran = await liveRun(box, item.answers);
      assert.equal(ran.code, item.code, `${item.why}: ${ran.logs.join(" | ")}`);
      // The scenario is real: the run started, wrote its record, and every request carried the key, to the row's host only.
      assert.ok((eventRows(box.run) ?? []).some((row) => row.type === "stage_ended"), item.why);
      assert.equal(ran.sent.length, item.requests, item.why);
      for (const request of ran.sent) assert.deepEqual([request.url, request.headers.authorization], ["https://endpoint.invalid/v1/chat/completions", `Bearer ${MARKER}`], item.why);
      // The saved conversation is written at a pause, and only then. It holds the model's words in clear.
      const saved = path.join(box.run, "lean-conversation.json");
      assert.equal(fs.existsSync(saved), item.why === "pause", item.why);
      if (item.why === "pause") assert.ok(fs.readFileSync(saved, "utf8").includes("I must ask."), item.why);
      if (item.reason !== undefined) assert.match(String(ran.reason), item.reason, item.why);
      // FF-30.5: no file and no log line holds it, and no helper was handed it.
      assert.deepEqual(ran.found, [], item.why);
      assert.equal(ran.helperArgs.includes(MARKER), false, item.why);
    });
  }
  assert.equal(real.mock.callCount(), 0);
});
