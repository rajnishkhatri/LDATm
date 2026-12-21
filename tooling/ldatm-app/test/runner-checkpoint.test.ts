import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { checkpointFiles } from "../src/adapters/checkpoint-file/files.js";
import { langGraphEngine } from "../src/adapters/langgraph/engine.js";
import { CHECKPOINT_BOOKKEEPING_PREFIXES, CHECKPOINT_FILE_BYTES, CHECKPOINT_FOLDER, CHECKPOINT_STATE_CHANNELS, RUN_ID_PATTERN } from "../src/wire/limits.js";
import { engineSuite } from "./support/engine-suite.js";
import { World } from "./support/engine-world.js";

// Spec ldatm-stage-runner, AC-SR4.4 to AC-SR4.7, DR-SR5 and FF-31.4 (task SR46): what the LangGraph engine leaves in
// `<run_dir>/runner-checkpoint/`, read from the files themselves. The store's own tests hold what it refuses
// (test/runner-checkpoint-files.test.ts); this one holds what a run writes, with a checker written here, apart from
// the store's, so that a store that let something through would be found.

const POINTER_KEYS = ["run_id", "stage", "segment", "pause", "kind", "id", "value"];
/** Every text of a checkpoint that is not a time or a task's path: an id, a stage, a kind. Never a sentence or a path. */
const ID = /^[A-Za-z0-9._:-]{1,200}$/;
const NAME = /^(cp|w)-[A-Za-z0-9-]{1,80}\.json$/;
const TIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/;
/** A task's path, as LangGraph writes it: `~__pregel_pull, <node>`. */
const TASK_PATH = /^[A-Za-z0-9._:~, -]{0,200}$/;

const sameKeys = (value: object, keys: readonly string[]): boolean => JSON.stringify(Object.keys(value).sort()) === JSON.stringify([...keys].sort());
const isChannel = (name: string): boolean => CHECKPOINT_STATE_CHANNELS.includes(name) || CHECKPOINT_BOOKKEEPING_PREFIXES.some((prefix) => name.startsWith(prefix));

/** What a channel or a write holds: pointer keys only, and no text that is not an id. */
function wrongValue(where: string, value: unknown, out: string[]): void {
  if (typeof value === "string") {
    if (!ID.test(value)) out.push(`${where} holds a text that is not an id`);
  } else if (Array.isArray(value)) {
    value.forEach((item, at) => wrongValue(`${where}[${at}]`, item, out));
  } else if (typeof value === "object" && value !== null) {
    for (const [key, inner] of Object.entries(value)) {
      if (!POINTER_KEYS.includes(key)) out.push(`${where} has the key ${key}`);
      wrongValue(`${where}.${key}`, inner, out);
    }
  }
}

/** FF-31.4, first sentence: what is wrong with one checkpoint file, by DR-SR5. An empty list when nothing is. */
function wrongIn(name: string, text: string, runId: string): string[] {
  const out: string[] = [];
  if (!NAME.test(name)) return [`${name} is not a checkpoint file's name`];
  if (Buffer.byteLength(text) > CHECKPOINT_FILE_BYTES) out.push(`${name} is over ${CHECKPOINT_FILE_BYTES} bytes`);
  let file: Record<string, unknown>;
  try {
    file = JSON.parse(text) as Record<string, unknown>;
  } catch {
    return [...out, `${name} is not JSON: a write is whole or absent`];
  }
  if (file.thread !== runId || !new RegExp(RUN_ID_PATTERN).test(runId)) out.push(`${name} names the thread ${String(file.thread)}`);
  const channels: string[] = [];
  if (name.startsWith("cp-")) {
    if (!sameKeys(file, ["thread", "parent", "checkpoint", "metadata"])) out.push(`${name} has the keys ${Object.keys(file).join(", ")}`);
    const checkpoint = (file.checkpoint ?? {}) as Record<string, unknown>;
    if (!sameKeys(checkpoint, ["v", "id", "ts", "channel_values", "channel_versions", "versions_seen"])) out.push(`${name}, the checkpoint has the keys ${Object.keys(checkpoint).join(", ")}`);
    if (`cp-${String(checkpoint.id)}.json` !== name) out.push(`${name} holds the checkpoint ${String(checkpoint.id)}`);
    if (typeof checkpoint.ts !== "string" || !TIME.test(checkpoint.ts)) out.push(`${name}, ts is not a time`);
    if (file.parent !== null) wrongValue(`${name}, parent`, file.parent, out);
    const values = (checkpoint.channel_values ?? {}) as Record<string, unknown>;
    for (const [channel, value] of Object.entries(values)) {
      channels.push(channel);
      wrongValue(`${name}, channel ${channel}`, value, out);
    }
    const seen = (checkpoint.versions_seen ?? {}) as Record<string, Record<string, unknown>>;
    channels.push(...Object.keys((checkpoint.channel_versions ?? {}) as object), ...Object.values(seen).flatMap((item) => Object.keys(item)));
    for (const node of Object.keys(seen)) if (!ID.test(node)) out.push(`${name}, versions_seen names ${node}`);
    const metadata = (file.metadata ?? {}) as Record<string, unknown>;
    if (!sameKeys(metadata, ["source", "step", "parents"])) out.push(`${name}, the metadata has the keys ${Object.keys(metadata).join(", ")}`);
    if (typeof metadata.source !== "string" || !ID.test(metadata.source) || !Number.isInteger(metadata.step) || JSON.stringify(metadata.parents) !== "{}") out.push(`${name}, the metadata is not a source, a step and no parents`);
  } else {
    if (!sameKeys(file, ["thread", "checkpoint_id", "writes"])) out.push(`${name} has the keys ${Object.keys(file).join(", ")}`);
    if (`w-${String(file.checkpoint_id)}.json` !== name) out.push(`${name} holds the writes of ${String(file.checkpoint_id)}`);
    for (const [at, write] of ((file.writes ?? []) as Record<string, unknown>[]).entries()) {
      if (!sameKeys(write, ["task", "path", "idx", "channel", "value"])) out.push(`${name}, write ${at} has the keys ${Object.keys(write).join(", ")}`);
      if (typeof write.task !== "string" || !ID.test(write.task) || typeof write.path !== "string" || !TASK_PATH.test(write.path) || !Number.isInteger(write.idx)) out.push(`${name}, write ${at} is not a task, a path and an index`);
      channels.push(String(write.channel));
      wrongValue(`${name}, write ${at}`, write.value, out);
    }
  }
  for (const channel of new Set(channels)) if (!isChannel(channel)) out.push(`${name} has the channel ${channel}`);
  return out;
}

/** Everything of a run folder outside its checkpoint folder: each path with its text, or its link's target. */
function outside(runDir: string): string[] {
  const out: string[] = [];
  const walk = (dir: string): void => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      const name = path.relative(runDir, full);
      if (name === CHECKPOINT_FOLDER) continue;
      if (entry.isDirectory()) {
        out.push(`${name}/`);
        walk(full);
      } else out.push(`${name}\n${entry.isSymbolicLink() ? fs.readlinkSync(full) : fs.readFileSync(full, "utf8")}`);
    }
  };
  walk(runDir);
  return out.sort();
}

test("SR46 (FF-31.4, AC-SR4.4, AC-SR4.6, DR-SR5): through the fixture runs of the shared suite, the run with two pauses among them, every checkpoint file has only DR-SR5's keys, is under 16 KB and is whole", async () => {
  /** Every file seen in a checkpoint folder after any advance: run id, then name, then its text. */
  const seen = new Map<string, Map<string, string>>();
  const wrong = await engineSuite({
    keepsCheckpoint: true,
    make: () => ({
      advance: async (input) => {
        const folder = path.join(input.run.runDir, CHECKPOINT_FOLDER);
        try {
          return await langGraphEngine().advance({ ...input, checkpoints: checkpointFiles(input.run) });
        } finally {
          const files = seen.get(input.run.runId) ?? new Map<string, string>();
          seen.set(input.run.runId, files);
          if (fs.existsSync(folder)) for (const name of fs.readdirSync(folder)) files.set(name, fs.readFileSync(path.join(folder, name), "utf8"));
        }
      },
    }),
  });
  // The engine passes the whole suite with its checkpoint on disk, in the run folder, as a real run has it.
  assert.deepEqual(wrong, []);

  for (const [runId, files] of seen) for (const [name, text] of files) assert.deepEqual(wrongIn(name, text, runId), [], `${runId} ${name}`);

  // The run with two pauses, for each platform: six advances, four of them resumes.
  for (const runId of ["ios-01-fresh", "android-01-fresh"]) {
    const files = seen.get(runId);
    assert.ok(files !== undefined && files.size >= 12, `${runId} left ${files?.size ?? 0} files`);
    const writes = [...files].filter(([name]) => name.startsWith("w-")).flatMap(([, text]) => (JSON.parse(text) as { writes: { channel: string; value: unknown }[] }).writes);
    const waits = writes.filter((write) => write.channel === "__interrupt__").map((write) => JSON.stringify((write.value as { value: { stage: string; pause: unknown } }[])[0]?.value.pause));
    assert.deepEqual([...new Set(waits)].sort(), ['{"kind":"approval","id":"glance"}', '{"kind":"ask","id":"ask-1"}'], "both pauses were waited on");
    const resumes = [...new Set(writes.filter((write) => write.channel === "__resume__").map((write) => JSON.stringify(write.value)))].sort();
    assert.deepEqual(resumes, ['[{"id":"ask-1"}]', '[{"id":"glance"}]', '{"id":"ask-1"}', '{"id":"glance"}'], "a resume is the pause's id and nothing else");
    const biggest = Math.max(...[...files.values()].map((text) => Buffer.byteLength(text)));
    assert.ok(biggest < 2_048, `the biggest file of ${runId} is ${biggest} bytes`);
  }
  // Runs that never paused left a checkpoint too, and blocked runs left none.
  assert.ok((seen.get("ios-05-intake-ready")?.size ?? 0) > 0);
  for (const blocked of ["ios-07-author-interrupted", "android-03-not-approved", "ios-04-walkthrough-wanted"]) assert.equal(seen.get(blocked)?.size, 0, blocked);
});

test("SR46 (FF-31.4): the checker fails on each made-up bad file", () => {
  const ID_A = "1f1fccf3-8dea-6060-ffff-5e70221bdd25";
  const cp = (over: Record<string, unknown> = {}, values: Record<string, unknown> = {}): string =>
    JSON.stringify({
      thread: "run-1",
      parent: null,
      checkpoint: { v: 4, id: ID_A, ts: "2026-12-20T23:43:51.774Z", channel_values: { run_id: "run-1", stage: "author", segment: 1, pause: { kind: "ask", id: "ask-1" }, __pregel_tasks: [], "branch:to:wait": "author", ...values }, channel_versions: { run_id: 2 }, versions_seen: { __input__: {} } },
      metadata: { source: "loop", step: 1, parents: {} },
      ...over,
    });
  const w = (value: unknown, channel = "__resume__"): string => JSON.stringify({ thread: "run-1", checkpoint_id: ID_A, writes: [{ task: "c7947eac-0e47-5d62-ad4b-59f597446ff4", path: "~__pregel_pull, wait", idx: -4, channel, value }] });
  const one = (name: string, text: string): string[] => wrongIn(name, text, "run-1");

  // The good ones, so that each bad one below differs in one thing.
  assert.deepEqual(one(`cp-${ID_A}.json`, cp()), []);
  assert.deepEqual(one(`w-${ID_A}.json`, w({ id: "ask-1" })), []);
  assert.deepEqual(one(`w-${ID_A}.json`, w([{ id: "0000", value: { run_id: "run-1", stage: "author", segment: 1, pause: { kind: "ask", id: "ask-1" } } }], "__interrupt__")), []);

  // A key that is not DR-SR5's: a channel of the test's prose, a top key, a key of the metadata.
  assert.deepEqual(one(`cp-${ID_A}.json`, cp({}, { prose: "login" })), [`cp-${ID_A}.json has the channel prose`]);
  assert.deepEqual(one(`cp-${ID_A}.json`, cp({ screen: "Login" })), [`cp-${ID_A}.json has the keys thread, parent, checkpoint, metadata, screen`]);
  assert.deepEqual(one(`cp-${ID_A}.json`, cp({ metadata: { source: "loop", step: 1, parents: {}, writes: { author: { stage: "author" } } } })), [`cp-${ID_A}.json, the metadata has the keys source, step, parents, writes`]);
  // AC-SR4.6: a sentence, an answer's text, a credential's shape, a path outside the run folder.
  assert.deepEqual(one(`cp-${ID_A}.json`, cp({}, { __start__: { run_id: "run-1", stage: "Tap the login button" } })), [`cp-${ID_A}.json, channel __start__.stage holds a text that is not an id`]);
  assert.deepEqual(one(`w-${ID_A}.json`, w({ id: "ask-1", answer: "yes" })), [`w-${ID_A}.json, write 0 has the key answer`]);
  assert.deepEqual(one(`w-${ID_A}.json`, w({ id: "use the other account" })), [`w-${ID_A}.json, write 0.id holds a text that is not an id`]);
  assert.deepEqual(one(`w-${ID_A}.json`, w({ id: "Bearer abc/def+ghi=" })), [`w-${ID_A}.json, write 0.id holds a text that is not an id`]);
  assert.deepEqual(one(`cp-${ID_A}.json`, cp({}, { __start__: { run_id: "/Users/someone/.ssh/id_rsa" } })), [`cp-${ID_A}.json, channel __start__.run_id holds a text that is not an id`]);
  assert.deepEqual(one(`w-${ID_A}.json`, w({ message: "the stage broke", name: "Error" }, "__error__")).length, 3);
  // Another run's thread, a file over the bound, a cut file, a file whose name is not its id, a name that is not one.
  assert.deepEqual(one(`cp-${ID_A}.json`, cp({ thread: "run-2" })), [`cp-${ID_A}.json names the thread run-2`]);
  const big = cp({}, { __pregel_tasks: Array.from({ length: 2_000 }, () => "aaaaaaaa") });
  assert.deepEqual(one(`cp-${ID_A}.json`, big), [`cp-${ID_A}.json is over 16384 bytes`]);
  assert.deepEqual(one(`cp-${ID_A}.json`, cp().slice(0, 60)), [`cp-${ID_A}.json is not JSON: a write is whole or absent`]);
  assert.deepEqual(one("cp-1f1fccf3-0000-6000-8000-000000000000.json", cp()), [`cp-1f1fccf3-0000-6000-8000-000000000000.json holds the checkpoint ${ID_A}`]);
  assert.deepEqual(one(`cp-${ID_A}.json.4242.tmp`, cp()), [`cp-${ID_A}.json.4242.tmp is not a checkpoint file's name`]);
});

test("SR46 (FF-31.4, AC-SR4.5): throwing the checkpoint away touches only its own folder, and a discard that touched another file would be seen", async () => {
  const world = new World(["author", "replay", "report"]);
  world.asks = { author: [{ kind: "ask", id: "ask-1" }] };
  // What else a run folder holds, and what could be taken for the checkpoint by its name.
  const dir = world.run.runDir;
  fs.writeFileSync(path.join(dir, "intake.json"), '{"approved":true}');
  fs.writeFileSync(path.join(dir, `${CHECKPOINT_FOLDER}.json`), "{}");
  fs.writeFileSync(path.join(dir, "cp-1f1fccf3-8dea-6060-ffff-5e70221bdd25.json"), "{}");
  fs.mkdirSync(path.join(dir, `${CHECKPOINT_FOLDER}-old`));
  fs.writeFileSync(path.join(dir, `${CHECKPOINT_FOLDER}-old`, "cp-1f1fccf3-8dea-6060-ffff-5e70221bdd25.json"), "{}");
  fs.mkdirSync(path.join(dir, "screens"));
  fs.writeFileSync(path.join(dir, "screens", "w-1.json"), "{}");
  const before = outside(dir);
  assert.equal(before.length, 7);

  // The engine throws it away: the files show another pause than the one the checkpoint waits on.
  await world.advance(langGraphEngine());
  const first = Object.keys(world.files());
  assert.ok(first.length >= 4);
  assert.deepEqual(outside(dir), before, "an advance writes nothing outside the checkpoint folder");
  world.open = { stage: "author", kind: "ask", id: "ask-2" };
  await world.advance(langGraphEngine());
  assert.deepEqual(Object.keys(world.files()).filter((name) => first.includes(name)), []);
  assert.deepEqual(outside(dir), before);

  // The store throws it away, with a file that is not its own in the folder: that file and the folder stay.
  fs.writeFileSync(path.join(world.folder, "notes.txt"), "left by a person");
  world.store.discard();
  assert.deepEqual(fs.readdirSync(world.folder), ["notes.txt"]);
  assert.deepEqual(outside(dir), before);
  fs.rmSync(path.join(world.folder, "notes.txt"));
  world.store.discard();
  assert.deepEqual(outside(dir), before);

  // The made-up bad examples: a discard that removes a look-alike beside the folder, and one that empties a sibling folder.
  fs.rmSync(path.join(dir, "cp-1f1fccf3-8dea-6060-ffff-5e70221bdd25.json"));
  assert.notDeepEqual(outside(dir), before);
  assert.equal(outside(dir).length, 6);
  fs.rmSync(path.join(dir, `${CHECKPOINT_FOLDER}-old`), { recursive: true });
  assert.equal(outside(dir).length, 4);
});
