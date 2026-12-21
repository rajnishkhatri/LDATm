import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { MemorySaver, type BaseCheckpointSaver, type Checkpoint, type CheckpointMetadata, type CheckpointTuple, type PendingWrite } from "@langchain/langgraph-checkpoint";

import { checkpointFiles, CheckpointRefused } from "../src/adapters/checkpoint-file/files.js";
import { FileSaver } from "../src/adapters/langgraph/saver.js";
import { CHECKPOINT_FOLDER } from "../src/wire/limits.js";

// Spec ldatm-stage-runner, AC-SR4.2, AC-SR4.6 and AC-SR4.7 (task SR43): the typed saver over the checkpoint files.
// LangGraph's own validation package is not installed (the approval sheet's P5), so the reference here is the
// package's own in-memory saver: both are handed the same calls, in the shape LangGraph 1.8.1 was seen to make them,
// and must answer the same. The files are real ones, in a temporary folder that stands in for a run folder.

const RUN = "run-1";
const A = "1f1fccf3-8dea-6060-ffff-5e70221bdd25";
const B = "1f1fccf3-8e02-6700-8000-2aca4f211a6e";
const C = "1f1fccf3-8e0e-6a51-8002-64deab756057";
const WAIT = "c7947eac-0e47-5d62-ad4b-59f597446ff4";
const NONE = "00000000-0000-0000-0000-000000000000";
const POINTER = { run_id: RUN, stage: "author", segment: 2, pause: { kind: "ask", id: "ask-1" } };

const thread = { configurable: { thread_id: RUN } };
const at = (id: string) => ({ configurable: { thread_id: RUN, checkpoint_ns: "", checkpoint_id: id } });

function checkpoint(id: string, values: Record<string, unknown>, step: number): [Checkpoint, CheckpointMetadata] {
  const versions = Object.fromEntries(Object.keys(values).map((channel) => [channel, step + 2]));
  return [{ v: 4, id, ts: `2026-12-20T23:43:5${step + 1}.774Z`, channel_values: values, channel_versions: versions, versions_seen: { __input__: {}, __start__: { __start__: 1 } } }, { source: step < 0 ? "input" : "loop", step, parents: {} }];
}

const FIRST = checkpoint(A, { __start__: { run_id: RUN, stage: null, segment: 0, pause: null }, __pregel_tasks: [] }, -1);
const SECOND = checkpoint(B, { run_id: RUN, stage: null, segment: 0, pause: null, __pregel_tasks: [], "branch:to:author": "__start__" }, 0);
const THIRD = checkpoint(C, { ...POINTER, __pregel_tasks: [], "branch:to:wait": "author" }, 1);

function fileSaver(): { saver: FileSaver; dir: string } {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "sr-saver-"));
  return { saver: new FileSaver(checkpointFiles({ runDir: dir, runId: RUN }), RUN), dir };
}

/** The three checkpoints of a run that waits on an ask, with the writes LangGraph makes between them. */
async function threeCheckpoints(saver: BaseCheckpointSaver): Promise<void> {
  const first = await saver.put({ configurable: { thread_id: RUN, checkpoint_ns: "" } }, ...FIRST, { __start__: 1 });
  assert.deepEqual(first, at(A));
  await saver.putWrites(first, [["run_id", RUN], ["stage", null], ["segment", 0], ["pause", null], ["branch:to:author", "__start__"]], "a6722e84-42cd-5d3f-b90d-034c58560c30", "~__pregel_pull, __start__");
  const second = await saver.put(first, ...SECOND, { run_id: 2 });
  await saver.putWrites(second, [["stage", "author"], ["segment", 2], ["pause", { kind: "ask", id: "ask-1" }], ["branch:to:wait", "author"]], "6f34dbae-0f77-5341-b701-b964fe42d27f", "~__pregel_pull, author");
  const third = await saver.put(second, ...THIRD, { stage: 3 });
  assert.deepEqual(third, at(C));
  await saver.putWrites(third, [["__interrupt__", [{ id: "72d6df0c4c5a54d6b66a3d47de9ee3c8", value: POINTER }]]], WAIT, "~__pregel_pull, wait");
}

async function listed(saver: BaseCheckpointSaver, ...rest: Parameters<BaseCheckpointSaver["list"]> extends [unknown, ...infer R] ? R : never): Promise<CheckpointTuple[]> {
  const out: CheckpointTuple[] = [];
  for await (const tuple of saver.list(thread, ...rest)) out.push(tuple);
  return out;
}

test("SR43 (AC-SR4.6): the saver answers a put-then-get as LangGraph's own in-memory saver does, from files a second saver reads too", async () => {
  const { saver, dir } = fileSaver();
  const reference = new MemorySaver();
  assert.equal(await saver.getTuple(thread), undefined);
  await threeCheckpoints(saver);
  await threeCheckpoints(reference);

  // The newest checkpoint, with its parent and what it waits on; then each one by its id.
  const newest = await saver.getTuple(thread);
  assert.deepEqual(newest, await reference.getTuple(thread));
  assert.deepEqual(newest?.checkpoint, THIRD[0]);
  assert.deepEqual(newest?.metadata, THIRD[1]);
  assert.deepEqual(newest?.parentConfig, at(B));
  assert.deepEqual(newest?.config, { configurable: { thread_id: RUN, checkpoint_id: C, checkpoint_ns: "" } });
  for (const id of [A, B, C]) assert.deepEqual(await saver.getTuple(at(id)), await reference.getTuple(at(id)), id);
  assert.equal((await saver.getTuple(at(A)))?.parentConfig, undefined);
  assert.deepEqual(await saver.get(thread), THIRD[0]);
  assert.equal(await saver.getTuple(at("1f1fccf3-0000-6000-8000-000000000000")), undefined);

  // The list: newest first, by a limit, before an id, by a metadata field, and for one id.
  assert.deepEqual(await listed(saver), await listed(reference));
  assert.deepEqual((await listed(saver)).map((tuple) => tuple.checkpoint.id), [C, B, A]);
  assert.deepEqual((await listed(saver, { limit: 2 })).map((tuple) => tuple.checkpoint.id), [C, B]);
  assert.deepEqual((await listed(saver, { before: at(C) })).map((tuple) => tuple.checkpoint.id), [B, A]);
  assert.deepEqual((await listed(saver, { filter: { source: "input" } })).map((tuple) => tuple.checkpoint.id), [A]);
  assert.deepEqual(await listed(saver, { limit: 2 }), await listed(reference, { limit: 2 }));
  assert.deepEqual(await listed(saver, { before: at(C), filter: { source: "loop" } }), await listed(reference, { before: at(C), filter: { source: "loop" } }));

  // Nothing is kept in memory: a saver made now, as a new process makes one, reads the same.
  const again = new FileSaver(checkpointFiles({ runDir: dir, runId: RUN }), RUN);
  assert.deepEqual(await again.getTuple(thread), newest);
  assert.deepEqual(fs.readdirSync(path.join(dir, CHECKPOINT_FOLDER)).sort(), [`cp-${A}.json`, `cp-${B}.json`, `cp-${C}.json`, `w-${A}.json`, `w-${B}.json`, `w-${C}.json`]);

  // A value that is not there is not kept, as with any JSON store: the file holds what the store checked.
  const [bare, meta] = checkpoint("1f1fccf3-9000-6000-8000-000000000000", { run_id: RUN, stage: undefined, __pregel_tasks: [] }, 2);
  await saver.put(at(C), bare, meta);
  assert.deepEqual((await saver.getTuple(thread))?.checkpoint.channel_values, { run_id: RUN, __pregel_tasks: [] });
});

test("SR43 (AC-SR3.6): pending writes are kept by task and index, a marked write replaces its own kind, and they come back in the engine's order", async () => {
  const { saver } = fileSaver();
  const reference = new MemorySaver();
  for (const each of [saver, reference]) {
    await threeCheckpoints(each);
    // A resume: first under no task, then as the waiting task's own, beside the interrupt it answers.
    await each.putWrites(at(C), [["__resume__", { id: "ask-1" }]], NONE, "");
    await each.putWrites(at(C), [["__resume__", [{ id: "ask-1" }]]], WAIT, "~__pregel_pull, wait");
    // The same task writes again: a plain write keeps what was first written at its index, a marked one is replaced.
    await each.putWrites(at(B), [["stage", "intake"], ["segment", 9]], "6f34dbae-0f77-5341-b701-b964fe42d27f", "~__pregel_pull, author");
    await each.putWrites(at(C), [["__interrupt__", [{ id: "0000", value: POINTER }]]], WAIT, "~__pregel_pull, wait");
  }
  const waiting = (await saver.getTuple(at(C)))?.pendingWrites;
  assert.deepEqual(waiting, [
    [NONE, "__resume__", { id: "ask-1" }],
    [WAIT, "__resume__", [{ id: "ask-1" }]],
    [WAIT, "__interrupt__", [{ id: "0000", value: POINTER }]],
  ]);
  assert.deepEqual(waiting, (await reference.getTuple(at(C)))?.pendingWrites);
  const earlier = (await saver.getTuple(at(B)))?.pendingWrites;
  assert.deepEqual(earlier, [
    ["6f34dbae-0f77-5341-b701-b964fe42d27f", "stage", "author"],
    ["6f34dbae-0f77-5341-b701-b964fe42d27f", "segment", 2],
    ["6f34dbae-0f77-5341-b701-b964fe42d27f", "pause", { kind: "ask", id: "ask-1" }],
    ["6f34dbae-0f77-5341-b701-b964fe42d27f", "branch:to:wait", "author"],
  ]);
  assert.deepEqual(earlier, (await reference.getTuple(at(B)))?.pendingWrites);
  // A checkpoint with no write kept has an empty list, not a missing one.
  const { saver: bare } = fileSaver();
  await bare.put({ configurable: { thread_id: RUN, checkpoint_ns: "" } }, ...FIRST);
  assert.deepEqual((await bare.getTuple(thread))?.pendingWrites, []);
  // Writes with no checkpoint to belong to are a fault of the caller.
  await assert.rejects(bare.putWrites(thread, [["stage", "intake"]], WAIT), /no thread or no checkpoint/);
});

test("SR43 (AC-SR4.5, AC-SR4.7): deleteThread throws this run's checkpoint away and no other thread's; another run's thread is neither read nor written", async () => {
  const { saver, dir } = fileSaver();
  await threeCheckpoints(saver);
  fs.writeFileSync(path.join(dir, "intake.json"), "{}");
  const other = { configurable: { thread_id: "run-2" } };
  assert.equal(await saver.getTuple(other), undefined);
  const none: CheckpointTuple[] = [];
  for await (const tuple of saver.list(other)) none.push(tuple);
  assert.deepEqual(none, []);
  await assert.rejects(saver.put({ configurable: { thread_id: "run-2", checkpoint_ns: "" } }, ...FIRST), (err: unknown) => err instanceof CheckpointRefused && /names the run run-2, not run-1/.test(err.message));
  await assert.rejects(saver.putWrites({ configurable: { thread_id: "run-2", checkpoint_ns: "", checkpoint_id: A } }, [["stage", "intake"]], WAIT), CheckpointRefused);
  await assert.rejects(saver.put({ configurable: { checkpoint_ns: "" } }, ...FIRST), /no thread/);
  await assert.rejects(saver.put({ configurable: { thread_id: RUN, checkpoint_ns: "child:1" } }, ...FIRST), /root namespace only/);
  assert.equal(await saver.getTuple({ configurable: { thread_id: RUN, checkpoint_ns: "child:1" } }), undefined);

  await saver.deleteThread("run-2");
  assert.equal((await saver.getTuple(thread))?.checkpoint.id, C, "another thread's delete removes nothing");
  await saver.deleteThread(RUN);
  assert.equal(await saver.getTuple(thread), undefined);
  assert.deepEqual(fs.readdirSync(dir), ["intake.json"]);
});

test("SR43 (AC-SR4.1, AC-SR4.6): what DR-SR5 doesn't allow is refused by the store and thrown out of the saver, and no file is written for it", async () => {
  const { saver, dir } = fileSaver();
  const [prose, meta] = checkpoint(A, { run_id: RUN, prose: "Tap the login button", __pregel_tasks: [] }, 0);
  await assert.rejects(saver.put({ configurable: { thread_id: RUN, checkpoint_ns: "" } }, prose, meta), (err: unknown) => err instanceof CheckpointRefused && /channel prose/.test(err.message));
  assert.deepEqual(fs.readdirSync(dir), []);
  await saver.put({ configurable: { thread_id: RUN, checkpoint_ns: "" } }, ...FIRST);
  // An error's message, a resume that carries an answer, and metadata that carries a write's text.
  const bad: PendingWrite[][] = [[["__error__", { message: "the stage broke on screen Login", name: "Error" }]], [["__resume__", { id: "ask-1", answer: "use the other account" }]], [["answer", "yes"]]];
  for (const writes of bad) await assert.rejects(saver.putWrites(at(A), writes, WAIT, "~__pregel_pull, wait"), CheckpointRefused, JSON.stringify(writes));
  await assert.rejects(saver.put(at(A), SECOND[0], { ...SECOND[1], writes: { author: { note: "text" } } } as CheckpointMetadata), (err: unknown) => err instanceof CheckpointRefused && /key writes/.test(err.message));
  assert.deepEqual(fs.readdirSync(path.join(dir, CHECKPOINT_FOLDER)), [`cp-${A}.json`]);
});

test("SR43 (AC-SR4.2): a checkpoint file that is cut short or deleted is absent: the newest one that can be read is the checkpoint, and with none there is none", async () => {
  const { saver, dir } = fileSaver();
  await threeCheckpoints(saver);
  const folder = path.join(dir, CHECKPOINT_FOLDER);
  // The pending writes of the newest are cut short: the checkpoint is read, and it waits on nothing.
  fs.writeFileSync(path.join(folder, `w-${C}.json`), fs.readFileSync(path.join(folder, `w-${C}.json`), "utf8").slice(0, 30));
  assert.equal((await saver.getTuple(thread))?.checkpoint.id, C);
  assert.deepEqual((await saver.getTuple(thread))?.pendingWrites, []);
  // The newest checkpoint is cut short: the one before it is the newest.
  fs.writeFileSync(path.join(folder, `cp-${C}.json`), fs.readFileSync(path.join(folder, `cp-${C}.json`), "utf8").slice(0, 30));
  assert.equal((await saver.getTuple(thread))?.checkpoint.id, B);
  assert.equal(await saver.getTuple(at(C)), undefined);
  assert.deepEqual((await listed(saver)).map((tuple) => tuple.checkpoint.id), [B, A]);
  fs.rmSync(path.join(folder, `cp-${B}.json`));
  fs.writeFileSync(path.join(folder, `cp-${A}.json`), "not json");
  assert.equal(await saver.getTuple(thread), undefined);
  assert.deepEqual(await listed(saver), []);
});
