import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { TURN_CAP, spendCap } from "../src/adapters/claude-sdk/options.js";
import { abortableSleep, main } from "../src/cli.js";
import { parseAuthorArgs } from "../src/args.js";
import { systemPrompt } from "../src/prompts.js";
import { REGISTERED_TOOL_NAMES, type ExecFileFn } from "../src/tools.js";
import { LOOP_NAMES } from "../src/wire/limits.js";
import { passAll } from "./support/contract.js";
import { fakeHelpers } from "./support/fake-helpers.js";
import { eventRows, inWorld } from "./support/world.js";

// The composition root's selector (ADR 0028, rule 6). No model is called and no key is needed.

function counting(): { execFile: ExecFileFn; spawned: () => number } {
  let spawned = 0;
  const execFile: ExecFileFn = async () => {
    spawned += 1;
    return { code: 0, stdout: "", stderr: "" };
  };
  return { execFile, spawned: () => spawned };
}

const BASE = ["--run-dir", "/nowhere/run", "--subjects-root", "/nowhere", "--model", "model-m"];

test("AP45 (AC-AP4.3): --loop naming a loop the composition root doesn't know is refused with exit 2 before any process is spawned", async () => {
  const helper = counting();
  const logs: string[] = [];
  const code = await main([...BASE, "--loop", "nothing"], { execFile: helper.execFile, log: (line) => logs.push(line) });
  assert.equal(code, 2);
  assert.equal(helper.spawned(), 0);
  assert.match(logs.join("\n"), /--loop nothing: no such loop; the loops are claude-sdk/);
});

test("AP45 (AC-AP4.5): --loop claude-sdk is accepted, and with no --loop the loop is claude-sdk", async () => {
  assert.equal(parseAuthorArgs([...BASE, "--loop", "claude-sdk"]).loop, "claude-sdk");
  assert.equal(parseAuthorArgs(BASE).loop, undefined, "the default is the composition root's, so parsed arguments are unchanged");
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "aa-loop-"));
  try {
    for (const argv of [[...BASE, "--loop", "claude-sdk"], BASE]) {
      const logs: string[] = [];
      const code = await main(argv, { execFile: counting().execFile, allowlistPath: path.join(dir, "none.txt"), log: (line) => logs.push(line) });
      // The loop was accepted: the run reached the gate, which refuses on the missing allowlist before any spawn.
      assert.equal(code, 2);
      assert.match(logs.join("\n"), /^refused before any model call: allowlist missing/m, argv.join(" "));
    }
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

// --- Wave 7: the scripted loop's rules on the command line (ADR 0028, rule 12). ---

/** A subjects root with a fixture page and a script under it, and no allowlist, so an accepted run stops at the gate. */
function scriptedBox(): { dir: string; argv: (...more: string[]) => string[] } {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "aa-scripted-cli-"));
  const run = path.join(dir, "runs", "run-1");
  fs.mkdirSync(run, { recursive: true });
  fs.writeFileSync(path.join(dir, "runs", "page.xml"), "<hierarchy/>\n");
  fs.writeFileSync(path.join(dir, "story.json"), JSON.stringify({ schema: 1, segments: [{ start: "first", steps: [{ finalize: true }] }] }));
  return { dir, argv: (...more) => ["--run-dir", run, "--subjects-root", dir, "--loop", "scripted", ...more] };
}

test("ADR 0028 FF-28.5: --loop scripted is refused without --fixture-source, with --resume, or with a model other than scripted; each exits 2 with zero spawns", async () => {
  const box = scriptedBox();
  try {
    const fixture = path.join(box.dir, "runs", "page.xml");
    const script = path.join(box.dir, "story.json");
    const cases: Array<{ argv: string[]; says: RegExp }> = [
      { argv: box.argv("--model", "scripted", "--script", script), says: /--loop scripted needs --fixture-source/ },
      { argv: box.argv("--model", "scripted", "--script", script, "--resume"), says: /--loop scripted does not take --resume/ },
      { argv: box.argv("--model", "model-m", "--script", script, "--fixture-source", fixture), says: /--loop scripted takes --model scripted, not model-m/ },
    ];
    for (const item of cases) {
      const helper = counting();
      const logs: string[] = [];
      const code = await main(item.argv, { execFile: helper.execFile, allowlistPath: path.join(box.dir, "none.txt"), log: (line) => logs.push(line) });
      assert.equal(code, 2, item.argv.join(" "));
      assert.equal(helper.spawned(), 0, item.argv.join(" "));
      assert.match(logs.join("\n"), item.says);
    }
  } finally {
    fs.rmSync(box.dir, { recursive: true, force: true });
  }
});

test("AP85: a missing --script is a usage error, a script outside the subjects root or not a script is refused, and a good command line reaches the gate", async () => {
  const box = scriptedBox();
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), "aa-outside-"));
  try {
    const fixture = path.join(box.dir, "runs", "page.xml");
    fs.writeFileSync(path.join(outside, "story.json"), JSON.stringify({ schema: 1, segments: [{ start: "first", steps: [{ finalize: true }] }] }));
    fs.writeFileSync(path.join(box.dir, "bad.json"), JSON.stringify({ schema: 1, segments: [{ start: "first", steps: [{ shell: "ls" }] }] }));
    const cases: Array<{ argv: string[]; says: RegExp }> = [
      { argv: box.argv("--model", "scripted", "--fixture-source", fixture), says: /--loop scripted needs --script <file>/ },
      { argv: box.argv("--model", "scripted", "--fixture-source", fixture, "--script", path.join(outside, "story.json")), says: /--script: the file is outside the subjects root/ },
      { argv: box.argv("--model", "scripted", "--fixture-source", fixture, "--script", path.join(box.dir, "bad.json")), says: /--script: segment 1, step 1: not a step: shell/ },
      { argv: box.argv("--model", "scripted", "--fixture-source", fixture, "--script", path.join(box.dir, "story.json")), says: /^refused before any loop call: allowlist missing/m },
    ];
    for (const item of cases) {
      const helper = counting();
      const logs: string[] = [];
      const code = await main(item.argv, { execFile: helper.execFile, allowlistPath: path.join(box.dir, "none.txt"), log: (line) => logs.push(line) });
      assert.equal(code, 2, item.argv.join(" "));
      assert.equal(helper.spawned(), 0, item.argv.join(" "));
      assert.match(logs.join("\n"), item.says);
    }
    assert.equal(parseAuthorArgs(box.argv("--model", "scripted", "--script", "s.json")).script, "s.json");
  } finally {
    fs.rmSync(box.dir, { recursive: true, force: true });
    fs.rmSync(outside, { recursive: true, force: true });
  }
});

// --- Track A, step 2, wave 5: the lean loop on the command line (spec ldatm-author-lean-loop, AC-LL1, DR-LL6). ---

test("LL50 (AC-LL1.6): --replay is read as the replay file's path, absent it is left out, and with no value it is a usage error that exits 2 with zero spawns", async () => {
  assert.equal(parseAuthorArgs([...BASE, "--loop", "lean", "--replay", "story.replay.json"]).replay, "story.replay.json");
  assert.equal("replay" in parseAuthorArgs([...BASE, "--loop", "lean"]), false);
  assert.throws(() => parseAuthorArgs([...BASE, "--replay"]), /--replay/);
  // The usage line names the flag, so a person who left out its value reads where it goes.
  assert.throws(() => parseAuthorArgs(["--replay", "story.replay.json"]), /usage: .*\[--replay <file>\]/);
  const helper = counting();
  const logs: string[] = [];
  const code = await main([...BASE, "--loop", "lean", "--replay"], { execFile: helper.execFile, log: (line) => logs.push(line) });
  assert.equal(code, 2);
  assert.equal(helper.spawned(), 0);
  assert.match(logs.join("\n"), /--replay/);
});

/** A made-up value that stands for a secret: no log line may hold it. */
const MARKER = "MARKER-not-a-real-value-7f3a";

/** Made-up rows of a profile table (DR-LL2). The host ending in `.invalid` resolves on no network, and no test calls it. */
const ROW = { name: "made-up-model", model: "made-up-wire-id", base_url: "https://endpoint.invalid/v1", key_env: "MADE_UP_KEY", usd_per_mtok_in: 1, usd_per_mtok_out: 2, data_terms_accepted: "2026-12-20" };
const LOCAL_ROW = { name: "local-model", model: "made-up-wire-id", base_url: "http://localhost:9/v1", usd_per_mtok_in: 0, usd_per_mtok_out: 0 };

/** A `fetch` that counts its calls and answers each with one reply that calls no tool. */
function countingFetch(): { fetch: typeof fetch; sent: Array<{ url: string; headers: Record<string, string>; body: Record<string, unknown> }> } {
  const sent: Array<{ url: string; headers: Record<string, string>; body: Record<string, unknown> }> = [];
  const fake = async (url: unknown, init: RequestInit = {}): Promise<Response> => {
    sent.push({ url: String(url), headers: init.headers as Record<string, string>, body: JSON.parse(String(init.body)) as Record<string, unknown> });
    return new Response(JSON.stringify({ choices: [{ index: 0, message: { role: "assistant", content: "I stop here." }, finish_reason: "stop" }], usage: { prompt_tokens: 100, completion_tokens: 10 } }), { status: 200 });
  };
  return { fetch: fake as typeof fetch, sent };
}

/**
 * A subjects root with a run folder, a fixture page, a replay file and a profile table, and no allowlist, so a start
 * the root accepts stops at the gate. Everything is written by hand, under the system's temporary folder.
 */
function leanBox(): { dir: string; run: string; fixture: string; replay: string; table: (text: unknown) => string; argv: (...more: string[]) => string[] } {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "aa-lean-cli-"));
  const run = path.join(dir, "runs", "run-1");
  fs.mkdirSync(run, { recursive: true });
  const fixture = path.join(dir, "runs", "page.xml");
  fs.writeFileSync(fixture, "<hierarchy/>\n");
  const replay = path.join(dir, "story.replay.json");
  fs.writeFileSync(replay, JSON.stringify({ schema: 1, replies: [] }));
  let tables = 0;
  const table = (text: unknown): string => {
    tables += 1;
    const file = path.join(dir, `profiles-${tables}.json`);
    fs.writeFileSync(file, typeof text === "string" ? text : JSON.stringify(text));
    return file;
  };
  return { dir, run, fixture, replay, table, argv: (...more) => ["--run-dir", run, "--subjects-root", dir, "--loop", "lean", ...more] };
}

type LeanCase = { why: string; argv: string[]; table?: string; env?: Record<string, string>; says: RegExp };

test("ADR 0030 FF-30.8 (AC-LL1.1 to AC-LL1.6, DR-LL6): every refused start of --loop lean exits 2 with zero spawns, zero fetch calls and no events file", async (t) => {
  const real = t.mock.method(globalThis, "fetch", () => Promise.reject(new Error("a refused start called the real fetch")));
  const box = leanBox();
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), "aa-outside-"));
  try {
    const good = box.table({ schema: 1, profiles: [ROW, LOCAL_ROW] });
    const keyed = { MADE_UP_KEY: "made-up-key-value" };
    const fx = ["--fixture-source", box.fixture];
    fs.writeFileSync(path.join(outside, "story.replay.json"), JSON.stringify({ schema: 1, replies: [] }));
    const notReplay = path.join(box.dir, "bad.replay.json");
    fs.writeFileSync(notReplay, JSON.stringify({ schema: 2, replies: [] }));
    const script = path.join(box.dir, "story.json");
    fs.writeFileSync(script, JSON.stringify({ schema: 1, segments: [{ start: "first", steps: [{ finalize: true }] }] }));
    const noTerms = { ...ROW, name: "no-terms" } as Record<string, unknown>;
    delete noTerms.data_terms_accepted;
    const cases: LeanCase[] = [
      // AC-LL1.1: the model names no row. The message names the model and the table's path.
      { why: "AC-LL1.1 no such row", argv: box.argv("--model", "nobody", ...fx), table: good, env: keyed, says: new RegExp(`--model nobody: no row of ${good.replace(/[.\\]/g, "\\$&")} has that name`) },
      // The table the repository ships has no row, so no model starts a live-mode run until the owner adds one.
      { why: "AC-LL1.1 the shipped table", argv: box.argv("--model", "made-up-model", ...fx), env: keyed, says: /--model made-up-model: no row of .*\.ldatm[\\/]model-profiles\.json has that name/ },
      // `replay` is no row's name: without --replay it selects nothing.
      { why: "AC-LL1.1 replay without --replay", argv: box.argv("--model", "replay", ...fx), table: good, says: /--model replay: no row of / },
      // AC-LL1.2: a table that can't be read, isn't schema 1, or holds one bad row, though --model names a good one.
      { why: "AC-LL1.2 unreadable", argv: box.argv("--model", "made-up-model", ...fx), table: path.join(box.dir, "no-such-table.json"), env: keyed, says: /no-such-table\.json: the table can't be read/ },
      { why: "AC-LL1.2 schema", argv: box.argv("--model", "made-up-model", ...fx), table: box.table({ schema: 2, profiles: [ROW] }), env: keyed, says: /schema: the table is schema 1/ },
      { why: "AC-LL1.2 bad row", argv: box.argv("--model", "made-up-model", ...fx), table: box.table({ schema: 1, profiles: [ROW, { ...LOCAL_ROW, base_url: "http://endpoint.invalid/v1" }] }), env: keyed, says: /profiles\[1\]\.base_url: / },
      // AC-LL1.3: the row's key variable is unset, or empty. The message names the variable.
      { why: "AC-LL1.3 unset", argv: box.argv("--model", "made-up-model", ...fx), table: good, says: /--model made-up-model: the environment variable MADE_UP_KEY is unset or empty/ },
      { why: "AC-LL1.3 empty", argv: box.argv("--model", "made-up-model", ...fx), table: good, env: { MADE_UP_KEY: "" }, says: /the environment variable MADE_UP_KEY is unset or empty/ },
      // AC-LL1.4: no --fixture-source, and the row doesn't say device_runs: true.
      { why: "AC-LL1.4 absent", argv: box.argv("--model", "made-up-model"), table: good, env: keyed, says: /--model made-up-model: the row runs on fixtures only .*--fixture-source/ },
      { why: "AC-LL1.4 false", argv: box.argv("--model", "local-model"), table: box.table({ schema: 1, profiles: [{ ...LOCAL_ROW, device_runs: false }] }), says: /--model local-model: the row runs on fixtures only/ },
      // AC-LL1.5: a host off this machine, and no date for its data terms.
      { why: "AC-LL1.5", argv: box.argv("--model", "no-terms", ...fx), table: box.table({ schema: 1, profiles: [noTerms] }), env: keyed, says: /--model no-terms: the row's host is not on this machine, and the row has no data_terms_accepted date/ },
      // AC-LL1.6: --replay without a fixture, with --resume, with another model, with another loop, or with a file
      // that is outside the subjects root or is no replay file; and --script on the lean loop.
      { why: "AC-LL1.6 no fixture", argv: box.argv("--model", "replay", "--replay", box.replay), says: /--replay needs --fixture-source/ },
      { why: "AC-LL1.6 resume", argv: box.argv("--model", "replay", "--replay", box.replay, "--resume"), says: /--replay does not take --resume/ },
      { why: "AC-LL1.6 model", argv: box.argv("--model", "made-up-model", "--replay", box.replay, ...fx), table: good, env: keyed, says: /--replay takes --model replay, not made-up-model/ },
      { why: "AC-LL1.6 default loop", argv: ["--run-dir", box.run, "--subjects-root", box.dir, "--model", "replay", "--replay", box.replay, ...fx], says: /--replay goes with --loop lean, not --loop claude-sdk/ },
      { why: "AC-LL1.6 scripted loop", argv: ["--run-dir", box.run, "--subjects-root", box.dir, "--loop", "scripted", "--model", "scripted", "--script", script, "--replay", box.replay, ...fx], says: /--replay goes with --loop lean, not --loop scripted/ },
      { why: "AC-LL1.6 outside", argv: box.argv("--model", "replay", "--replay", path.join(outside, "story.replay.json"), ...fx), says: /--replay: the file is outside the subjects root/ },
      { why: "AC-LL1.6 missing", argv: box.argv("--model", "replay", "--replay", path.join(box.dir, "no-such.replay.json"), ...fx), says: /--replay: can't be found \(ENOENT\)/ },
      { why: "AC-LL1.6 not a replay file", argv: box.argv("--model", "replay", "--replay", notReplay, ...fx), says: /--replay: the replay file is not schema 1/ },
      { why: "AC-LL1.6 --script", argv: box.argv("--model", "replay", "--replay", box.replay, "--script", script, ...fx), says: /--loop lean does not take --script/ },
    ];
    for (const item of cases) {
      const helper = counting();
      const net = countingFetch();
      const logs: string[] = [];
      const code = await main(item.argv, {
        execFile: helper.execFile,
        allowlistPath: path.join(box.dir, "none.txt"),
        ...(item.table !== undefined ? { profilesPath: item.table } : {}),
        env: { ANOTHER_KEY: MARKER, ...item.env },
        fetch: net.fetch,
        log: (line) => logs.push(line),
      });
      assert.equal(code, 2, item.why);
      assert.equal(helper.spawned(), 0, item.why);
      assert.equal(net.sent.length, 0, item.why);
      assert.deepEqual(fs.readdirSync(box.run), [], `${item.why}: the run folder holds a file`);
      assert.match(logs.join("\n"), item.says, item.why);
      // AC-LL1.3: a refusal names a variable and never a value of the environment.
      assert.equal(logs.join("\n").includes(MARKER) || logs.join("\n").includes("made-up-key-value"), false, item.why);
    }
    assert.equal(real.mock.callCount(), 0);
  } finally {
    fs.rmSync(box.dir, { recursive: true, force: true });
    fs.rmSync(outside, { recursive: true, force: true });
  }
});

test("LLR11 (AC-LL1.4): --resume on a row that doesn't say device_runs: true is refused without the advice to give --fixture-source, which --resume doesn't take", async (t) => {
  const real = t.mock.method(globalThis, "fetch", () => Promise.reject(new Error("a refused start called the real fetch")));
  const box = leanBox();
  try {
    const table = box.table({ schema: 1, profiles: [ROW] });
    const refusedWith = async (...more: string[]): Promise<string> => {
      const helper = counting();
      const net = countingFetch();
      const logs: string[] = [];
      const code = await main(box.argv("--model", "made-up-model", ...more), { execFile: helper.execFile, allowlistPath: path.join(box.dir, "none.txt"), profilesPath: table, env: { MADE_UP_KEY: "made-up-key-value" }, fetch: net.fetch, log: (line) => logs.push(line) });
      assert.deepEqual([code, helper.spawned(), net.sent.length, fs.readdirSync(box.run)], [2, 0, 0, []], more.join(" "));
      return logs.join("\n");
    };
    const resumed = await refusedWith("--resume");
    assert.match(resumed, /--model made-up-model: the row runs on fixtures only \(its device_runs is not true\), and --resume continues a device run/);
    assert.equal(resumed.includes("give --fixture-source"), false, resumed);
    // The advice the old words gave is itself refused, and a start keeps the advice, which is right for it.
    assert.match(await refusedWith("--resume", "--fixture-source", box.fixture), /--resume does not take --fixture-source/);
    assert.match(await refusedWith(), /the row runs on fixtures only \(its device_runs is not true\); give --fixture-source/);
    assert.equal(real.mock.callCount(), 0);
  } finally {
    fs.rmSync(box.dir, { recursive: true, force: true });
  }
});

test("LL51 (AC-LL1.7, AC-LL1.9): a good --replay line and a good live-mode line reach the gate with no fetch call, and with no --loop the loop is still claude-sdk", async (t) => {
  const real = t.mock.method(globalThis, "fetch", () => Promise.reject(new Error("a start that stopped at the gate called the real fetch")));
  const box = leanBox();
  try {
    const good = box.table({ schema: 1, profiles: [ROW, { ...LOCAL_ROW, device_runs: true }] });
    const fx = ["--fixture-source", box.fixture];
    const cases: LeanCase[] = [
      // A replayed run calls no model, so the gate's line says "loop call"; a live-mode run's says "model call".
      { why: "replay", argv: box.argv("--model", "replay", "--replay", box.replay, ...fx), says: /^refused before any loop call: allowlist missing/m },
      { why: "live mode on a fixture", argv: box.argv("--model", "made-up-model", ...fx), table: good, env: { MADE_UP_KEY: MARKER }, says: /^refused before any model call: allowlist missing/m },
      // A row for this machine needs no key and no date, and with device_runs: true it needs no fixture (AC-LL1.4, AC-LL1.5).
      { why: "live mode, a row that may run on a device", argv: box.argv("--model", "local-model"), table: good, says: /^refused before any model call: allowlist missing/m },
      { why: "live mode, --resume", argv: box.argv("--model", "local-model", "--resume"), table: good, says: /^refused before any model call: allowlist missing/m },
    ];
    for (const item of cases) {
      const helper = counting();
      const net = countingFetch();
      const logs: string[] = [];
      const code = await main(item.argv, {
        execFile: helper.execFile,
        allowlistPath: path.join(box.dir, "none.txt"),
        ...(item.table !== undefined ? { profilesPath: item.table } : {}),
        env: item.env ?? {},
        fetch: net.fetch,
        log: (line) => logs.push(line),
      });
      assert.equal(code, 2, item.why);
      assert.match(logs.join("\n"), item.says, item.why);
      assert.equal(helper.spawned(), 0, item.why);
      assert.equal(net.sent.length, 0, item.why);
      assert.equal(logs.join("\n").includes(MARKER), false, item.why);
    }
    assert.equal(real.mock.callCount(), 0);
    // AC-LL1.9: `lean` is a loop the root knows, and the default is unchanged.
    assert.deepEqual(LOOP_NAMES, ["claude-sdk", "scripted", "lean"]);
    const logs: string[] = [];
    assert.equal(await main([...BASE, "--loop", "nothing"], { execFile: counting().execFile, log: (line) => logs.push(line) }), 2);
    assert.match(logs.join("\n"), /--loop nothing: no such loop; the loops are claude-sdk, scripted, lean/);
  } finally {
    fs.rmSync(box.dir, { recursive: true, force: true });
  }
});

test("LL51 (AC-LL1.7, AC-LL1.8): a lean run's card holds the label ldatm-app/lean, the model as --model gave it and the eight tools, and its one model call goes to the row's address with the row's wire id", async (t) => {
  const real = t.mock.method(globalThis, "fetch", () => Promise.reject(new Error("a faked run called the real fetch")));
  await inWorld(async (box) => {
    const fixture = path.join(box.subjects, "runs", "page.xml");
    fs.writeFileSync(fixture, "<hierarchy/>\n");
    const table = path.join(box.root, "profiles.json");
    fs.writeFileSync(table, JSON.stringify({ schema: 1, profiles: [ROW] }));
    const net = countingFetch();
    const logs: string[] = [];
    const code = await main(
      ["--run-dir", box.run, "--subjects-root", box.subjects, "--loop", "lean", "--model", "made-up-model", "--fixture-source", fixture],
      { execFile: fakeHelpers().execFile, allowlistPath: box.allowlist, profilesPath: table, env: { MADE_UP_KEY: MARKER }, fetch: net.fetch, log: (line) => logs.push(line) },
      { check: passAll },
    );
    // The one reply calls no tool, so the run ends without finalize: exit 3.
    assert.equal(code, 3, logs.join("\n"));
    const rows = eventRows(box.run) ?? [];
    const card = rows[0] ?? {};
    assert.equal(card.type, "run_card");
    assert.equal(card.agent, "ldatm-app/lean");
    assert.equal(card.loop, "lean");
    assert.equal(card.model_requested, "made-up-model");
    assert.equal(card.fixture, true);
    assert.deepEqual(card.tools_allowed, [...REGISTERED_TOOL_NAMES]);
    assert.equal((card.tools_allowed as string[]).length, 8);
    // AC-LL1.7: the caps the Claude path gets: its turn cap, and its spend cap over the intake's stop-loss.
    assert.deepEqual(card.caps, { turns: TURN_CAP, usd: spendCap(25), minutes: 60 });
    // The composition: one request, to the row's address, with the wire id, the key in its one header, and the
    // system prompt first. No intake agent ran, so no report of one is in the folder.
    assert.equal(net.sent.length, 1);
    assert.equal(net.sent[0]?.url, "https://endpoint.invalid/v1/chat/completions");
    assert.equal(net.sent[0]?.body.model, "made-up-wire-id");
    assert.equal(net.sent[0]?.headers.authorization, `Bearer ${MARKER}`);
    const messages = net.sent[0]?.body.messages as Array<{ role: string; content: string }>;
    assert.deepEqual(messages.map((message) => message.role), ["system", "user"]);
    assert.equal(messages[0]?.content, systemPrompt());
    assert.equal((net.sent[0]?.body.tools as unknown[]).length, 8);
    assert.equal(fs.existsSync(path.join(box.run, "intake-report.json")), false);
    const turn = rows.find((row) => row.type === "model_turn") ?? {};
    assert.deepEqual([turn.part, turn.turn, turn.text], ["author", 1, "I stop here."]);
    const end = rows.find((row) => row.type === "stage_ended") ?? {};
    assert.deepEqual([end.outcome, end.reason], ["failed", "ended_without_finalize"]);
    // 100 tokens in at 1 USD a million and 10 out at 2: the estimate, not a bill.
    assert.deepEqual(end.usage, { turns: 1, usd: (100 * 1 + 10 * 2) / 1_000_000, tool_calls: 0 });
    assert.equal(fs.readFileSync(path.join(box.run, "run-events.jsonl"), "utf8").includes(MARKER), false);
    assert.equal(logs.join("\n").includes(MARKER), false);
  });
  assert.equal(real.mock.callCount(), 0);
});

test("LL51: the wait the root hands the lean loop's client ends at its time, ends at once when its signal aborts, and leaves no timer behind", async () => {
  const timers = (): number => process.getActiveResourcesInfo().filter((name) => name === "Timeout").length;
  const before = timers();
  const started = Date.now();
  await abortableSleep(20, new AbortController().signal);
  assert.ok(Date.now() - started >= 15, "the wait ended before its time");
  // A wait of ten minutes, aborted: it ends now, and its timer is gone.
  const stop = new AbortController();
  const long = abortableSleep(600_000, stop.signal);
  assert.equal(timers(), before + 1);
  stop.abort();
  await long;
  assert.equal(timers(), before);
  // A signal that has aborted already starts no timer.
  await abortableSleep(600_000, stop.signal);
  assert.equal(timers(), before);
  assert.ok(Date.now() - started < 5_000);
});
