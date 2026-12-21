import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { checkpointFiles, CheckpointRefused, whatIsWrong } from "../src/adapters/checkpoint-file/files.js";
import type { CheckpointFile, CheckpointWritesFile } from "../src/ports/checkpoint.js";
import { CHECKPOINT_FILE_BYTES, CHECKPOINT_FOLDER } from "../src/wire/limits.js";

// Spec ldatm-stage-runner, AC-SR4.1, 4.2, 4.4, 4.5 and 4.7, and DR-SR5 (task SR42): the checkpoint's files on disk,
// behind the `CheckpointFiles` port. Every test works in a temporary folder that stands in for a run folder.

const RUN = "run-1";
const ID = "1f1fccf3-8dea-6060-ffff-5e70221bdd25";
const NEXT = "1f1fccf3-8e02-6700-8000-2aca4f211a6e";
const TASK = "c7947eac-0e47-5d62-ad4b-59f597446ff4";

function runDir(): string {
  return fs.mkdtempSync(path.join(os.tmpdir(), "sr-checkpoint-"));
}

/** A checkpoint file of the shape the LangGraph engine writes while a run waits on an ask. */
function cp(over: Partial<CheckpointFile["checkpoint"]> = {}, top: Partial<CheckpointFile> = {}): CheckpointFile {
  return {
    thread: RUN,
    parent: null,
    checkpoint: {
      v: 4,
      id: ID,
      ts: "2026-12-20T23:43:56.774Z",
      channel_values: { run_id: RUN, stage: "author", segment: 2, pause: { kind: "ask", id: "ask-1" }, __pregel_tasks: [], "branch:to:wait": "author" },
      channel_versions: { __start__: 2, run_id: 2, stage: 4, segment: 4, pause: 4, "branch:to:wait": 4 },
      versions_seen: { __input__: {}, __start__: { __start__: 1 }, author: { "branch:to:author": 3 } },
      ...over,
    },
    metadata: { source: "loop", step: 2, parents: {} },
    ...top,
  };
}

const POINTER = { run_id: RUN, stage: "author", segment: 2, pause: { kind: "ask", id: "ask-1" } };

function writes(list: CheckpointWritesFile["writes"], top: Partial<CheckpointWritesFile> = {}): CheckpointWritesFile {
  return { thread: RUN, checkpoint_id: ID, writes: list, ...top };
}

const interruptWrite = { task: TASK, path: "~__pregel_pull, wait", idx: -3, channel: "__interrupt__", value: [{ id: "72d6df0c4c5a54d6b66a3d47de9ee3c8", value: POINTER }] };
const resumeWrite = { task: "00000000-0000-0000-0000-000000000000", path: "", idx: -4, channel: "__resume__", value: { id: "ask-1" } };

test("SR42 (AC-SR4.1, AC-SR4.6, DR-SR5): a value that is not a pause pointer or the engine's own bookkeeping is refused, and nothing is written", () => {
  const dir = runDir();
  const store = checkpointFiles({ runDir: dir, runId: RUN });
  const refused = (name: string, value: unknown, why: RegExp): void => {
    assert.throws(() => store.write(name, value), (err: unknown) => err instanceof CheckpointRefused && why.test(err.message), `${name}: ${JSON.stringify(value).slice(0, 120)}`);
  };
  // Red first: a state channel that is not one of the four, with a text in it.
  refused(`cp-${ID}.json`, cp({ channel_values: { ...cp().checkpoint.channel_values, prose: "Tap the login button and wait" } }), /channel prose/);
  // A key the pointers don't have, inside the engine's own bookkeeping.
  refused(`cp-${ID}.json`, cp({ channel_values: { ...cp().checkpoint.channel_values, __start__: { run_id: RUN, prose: "x" } } }), /key prose/);
  refused(`w-${ID}.json`, writes([{ ...interruptWrite, value: [{ id: "a", value: { ...POINTER, answer: "yes" } }] }]), /key answer/);
  // A text where an id belongs: an answer, a path, a screen. No text of a checkpoint has a space or a slash.
  refused(`w-${ID}.json`, writes([{ ...resumeWrite, value: { id: "please use the other account" } }]), /not an id/);
  refused(`w-${ID}.json`, writes([{ ...resumeWrite, value: { id: "../../outside/file" } }]), /not an id/);
  refused(`cp-${ID}.json`, cp({ channel_values: { ...cp().checkpoint.channel_values, pause: { kind: "ask", id: "x".repeat(201) } } }), /not an id/);
  refused(`cp-${ID}.json`, cp({ channel_values: { ...cp().checkpoint.channel_values, "branch:to:wait": "<XCUIElementTypeButton name='Log in'>" } }), /not an id/);
  // A pointer field of the wrong kind.
  refused(`cp-${ID}.json`, cp({ channel_values: { ...cp().checkpoint.channel_values, stage: "resolve" } }), /stage/);
  refused(`cp-${ID}.json`, cp({ channel_values: { ...cp().checkpoint.channel_values, segment: "2" } }), /segment/);
  refused(`cp-${ID}.json`, cp({ channel_values: { ...cp().checkpoint.channel_values, pause: { kind: "walkthrough", id: "w" } } }), /kind/);
  refused(`cp-${ID}.json`, cp({ channel_values: { ...cp().checkpoint.channel_values, pause: { kind: "ask", id: "ask-1", text: "x" } } }), /key text/);
  // A write to a channel that is neither a state channel nor bookkeeping; an error's message.
  refused(`w-${ID}.json`, writes([{ ...interruptWrite, channel: "answer", value: "yes" }]), /channel answer/);
  refused(`w-${ID}.json`, writes([{ task: TASK, path: "~__pregel_pull, wait", idx: -1, channel: "__error__", value: { message: "the stage broke", name: "Error" } }]), /key message/);
  // A field the file's own shape doesn't have; a name that is not a checkpoint file's; an id that is not the name's.
  refused(`cp-${ID}.json`, { ...cp(), prose: "x" }, /key prose/);
  refused(`cp-${ID}.json`, cp({}, { metadata: { source: "loop", step: 2, parents: {}, writes: { author: "text" } } as never }), /key writes/);
  refused("notes.json", cp(), /not a checkpoint file's name/);
  refused(`../cp-${ID}.json`, cp(), /not a checkpoint file's name/);
  refused(`cp-${NEXT}.json`, cp(), /names another checkpoint/);
  refused(`w-${NEXT}.json`, writes([interruptWrite]), /names another checkpoint/);
  refused(`cp-${ID}.json`, "a text", /not an object/);
  // Nothing was written, and no folder was made for a refused write.
  assert.deepEqual(store.names(), []);
  assert.deepEqual(fs.readdirSync(dir), []);
  // The checker is a pure function, and says nothing of a good file.
  assert.equal(whatIsWrong(`cp-${ID}.json`, cp(), RUN), null);
  assert.equal(whatIsWrong(`w-${ID}.json`, writes([interruptWrite, resumeWrite]), RUN), null);
});

test("SR42 (AC-SR4.7): a store made for one run folder refuses a write that names another run, or a run id DR-SR5 doesn't allow", () => {
  const dir = runDir();
  const store = checkpointFiles({ runDir: dir, runId: RUN });
  assert.throws(() => store.write(`cp-${ID}.json`, cp({}, { thread: "run-2" })), /names the run run-2, not run-1/);
  assert.throws(() => store.write(`w-${ID}.json`, writes([interruptWrite], { thread: "run-2" })), /names the run run-2, not run-1/);
  // A pointer inside the file that names another run.
  assert.throws(() => store.write(`cp-${ID}.json`, cp({ channel_values: { ...cp().checkpoint.channel_values, run_id: "run-2" } })), /run_id/);
  assert.throws(() => store.write(`w-${ID}.json`, writes([{ ...interruptWrite, value: [{ id: "a", value: { ...POINTER, run_id: "run-2" } }] }])), /run_id/);
  assert.deepEqual(fs.readdirSync(dir), []);
  // A run id with a slash or a space can't be a thread.
  for (const bad of ["../run-1", "run 1", "", "x".repeat(201)]) {
    const other = checkpointFiles({ runDir: dir, runId: bad });
    assert.throws(() => other.write(`cp-${ID}.json`, cp({ channel_values: { __pregel_tasks: [] } }, { thread: bad })), CheckpointRefused, JSON.stringify(bad));
  }
  assert.deepEqual(fs.readdirSync(dir), []);
});

test("SR42 (AC-SR4.1): a file that would pass 16 KB is refused, and one just under it is written", () => {
  const dir = runDir();
  const store = checkpointFiles({ runDir: dir, runId: RUN });
  const many = (count: number): CheckpointWritesFile => writes(Array.from({ length: count }, (_, at) => ({ ...interruptWrite, idx: at })));
  let fits = 1;
  while (Buffer.byteLength(JSON.stringify(many(fits + 1))) <= CHECKPOINT_FILE_BYTES) fits += 1;
  assert.ok(Buffer.byteLength(JSON.stringify(many(fits))) <= CHECKPOINT_FILE_BYTES);
  assert.ok(Buffer.byteLength(JSON.stringify(many(fits + 1))) > CHECKPOINT_FILE_BYTES);
  assert.throws(() => store.write(`w-${ID}.json`, many(fits + 1)), (err: unknown) => err instanceof CheckpointRefused && /would hold \d+ bytes, over 16384/.test(err.message));
  assert.deepEqual(fs.readdirSync(dir), []);
  store.write(`w-${ID}.json`, many(fits));
  assert.ok(fs.statSync(path.join(dir, CHECKPOINT_FOLDER, `w-${ID}.json`)).size <= CHECKPOINT_FILE_BYTES);
  assert.equal(CHECKPOINT_FILE_BYTES, 16_384);
});

test("SR42 (AC-SR4.4, DR-SR5): a write is whole: it goes to a temporary file in the same folder and is renamed, and what was written is read back", (t) => {
  const dir = runDir();
  const store = checkpointFiles({ runDir: dir, runId: RUN });
  assert.deepEqual(store.names(), []);
  assert.equal(store.read(`cp-${ID}.json`), undefined);
  store.write(`cp-${ID}.json`, cp());
  store.write(`w-${ID}.json`, writes([interruptWrite, resumeWrite]));
  store.write(`cp-${NEXT}.json`, cp({ id: NEXT }, { parent: ID }));
  assert.deepEqual(store.names(), [`cp-${ID}.json`, `cp-${NEXT}.json`, `w-${ID}.json`]);
  assert.deepEqual(store.read(`cp-${ID}.json`), cp());
  assert.deepEqual(store.read(`w-${ID}.json`), writes([interruptWrite, resumeWrite]));
  // The files are in the run folder's checkpoint folder and nowhere else, with no temporary file left.
  assert.deepEqual(fs.readdirSync(dir), [CHECKPOINT_FOLDER]);
  assert.deepEqual(fs.readdirSync(path.join(dir, CHECKPOINT_FOLDER)).sort(), [`cp-${ID}.json`, `cp-${NEXT}.json`, `w-${ID}.json`]);
  // A second write of a name replaces the file whole.
  store.write(`w-${ID}.json`, writes([interruptWrite]));
  assert.deepEqual(store.read(`w-${ID}.json`), writes([interruptWrite]));

  // The temporary file is `<file>.<pid>.tmp`, beside its target, and the target appears by a rename: seen by making
  // the rename fail. The target is then absent, not cut short.
  const target = path.join(dir, CHECKPOINT_FOLDER, `cp-${ID}.json`);
  fs.rmSync(target);
  fs.mkdirSync(target);
  fs.writeFileSync(path.join(target, "in-the-way"), "");
  assert.throws(() => store.write(`cp-${ID}.json`, cp()));
  assert.equal(store.read(`cp-${ID}.json`), undefined);
  assert.deepEqual(fs.readdirSync(path.join(dir, CHECKPOINT_FOLDER)).filter((name) => name.endsWith(".tmp")), [], "a failed write leaves no temporary file");

  // Review finding SRR12: the lines above hold for a store that writes its file in place too. What follows does not.
  // A file that is there is never written to: a write that fails at its last step leaves the old file whole, and what
  // had been written by then is the temporary file, with the whole new text in it.
  const held = path.join(dir, CHECKPOINT_FOLDER, `w-${ID}.json`);
  const old = fs.readFileSync(held, "utf8");
  const renames: Array<{ from: string; to: string; text: string; targetThen: string }> = [];
  const failing = t.mock.method(fs, "renameSync", (from: fs.PathLike, to: fs.PathLike) => {
    renames.push({ from: String(from), to: String(to), text: fs.readFileSync(from, "utf8"), targetThen: fs.readFileSync(to, "utf8") });
    throw new Error("the rename failed");
  });
  assert.throws(() => store.write(`w-${ID}.json`, writes([interruptWrite, resumeWrite])), /the rename failed/);
  failing.mock.restore();
  assert.deepEqual(renames, [{ from: `${held}.${process.pid}.tmp`, to: held, text: JSON.stringify(writes([interruptWrite, resumeWrite])), targetThen: old }], "the new text was whole in the temporary file, beside its target, while the target still held the old text");
  assert.equal(fs.readFileSync(held, "utf8"), old, "the old file is whole after the failed write");
  assert.deepEqual(store.read(`w-${ID}.json`), writes([interruptWrite]));
  assert.deepEqual(fs.readdirSync(path.join(dir, CHECKPOINT_FOLDER)).filter((name) => name.endsWith(".tmp")), [], "the failed write leaves no temporary file");

  // A write that works puts another file under the name, and does not need to write to the one that was there: a
  // file that can't be written to is replaced all the same.
  fs.chmodSync(held, 0o444);
  const before = fs.statSync(held).ino;
  store.write(`w-${ID}.json`, writes([interruptWrite, resumeWrite]));
  assert.notEqual(fs.statSync(held).ino, before, "the name holds a new file, not the old one written over");
  assert.deepEqual(store.read(`w-${ID}.json`), writes([interruptWrite, resumeWrite]));
});

test("SR42 (AC-SR4.2): a file that is cut short, not JSON or not a checkpoint's shape reads as absent, and a temporary file left behind changes no read", () => {
  const dir = runDir();
  const store = checkpointFiles({ runDir: dir, runId: RUN });
  store.write(`cp-${ID}.json`, cp());
  store.write(`w-${ID}.json`, writes([interruptWrite]));
  const folder = path.join(dir, CHECKPOINT_FOLDER);
  const whole = fs.readFileSync(path.join(folder, `cp-${ID}.json`), "utf8");

  // A temporary file a dead process left, with half a file in it, beside its target.
  fs.writeFileSync(path.join(folder, `cp-${ID}.json.4242.tmp`), whole.slice(0, 40));
  fs.writeFileSync(path.join(folder, `cp-${NEXT}.json.4242.tmp`), whole.slice(0, 40));
  assert.deepEqual(store.read(`cp-${ID}.json`), cp());
  assert.equal(store.read(`cp-${NEXT}.json`), undefined);
  assert.deepEqual(store.names(), [`cp-${ID}.json`, `w-${ID}.json`]);
  assert.equal(store.read(`cp-${ID}.json.4242.tmp`), undefined, "a temporary file is not a checkpoint file");

  // Cut short; not JSON; empty; JSON of another shape; a file another run's store wrote; a text that passed 16 KB.
  for (const text of [whole.slice(0, whole.length - 7), "not json", "", "[]", '{"thread":"run-1"}', JSON.stringify(cp({}, { thread: "run-2" })), JSON.stringify({ ...cp(), prose: "x" }), `${whole}${" ".repeat(CHECKPOINT_FILE_BYTES)}`]) {
    fs.writeFileSync(path.join(folder, `cp-${ID}.json`), text);
    assert.equal(store.read(`cp-${ID}.json`), undefined, text.slice(0, 60));
  }
  // The other file is still read, and a name that is not a checkpoint file's reads as absent.
  assert.deepEqual(store.read(`w-${ID}.json`), writes([interruptWrite]));
  fs.writeFileSync(path.join(folder, "notes.json"), whole);
  assert.equal(store.read("notes.json"), undefined);
  assert.equal(store.read(`../${CHECKPOINT_FOLDER}/w-${ID}.json`), undefined);
});

test("SR42 (AC-SR4.5): discard removes the store's own files and leaves a sibling file, and every other file of the run folder, alone", () => {
  const dir = runDir();
  const store = checkpointFiles({ runDir: dir, runId: RUN });
  fs.writeFileSync(path.join(dir, "intake.json"), "{}");
  fs.writeFileSync(path.join(dir, `cp-${ID}.json`), "a file of the run folder with a checkpoint's name");
  // Discarding with no checkpoint folder does nothing.
  store.discard();
  assert.deepEqual(fs.readdirSync(dir).sort(), [`cp-${ID}.json`, "intake.json"]);

  store.write(`cp-${ID}.json`, cp());
  store.write(`w-${ID}.json`, writes([interruptWrite]));
  const folder = path.join(dir, CHECKPOINT_FOLDER);
  fs.writeFileSync(path.join(folder, `w-${ID}.json.4242.tmp`), "half");
  fs.writeFileSync(path.join(folder, "sibling.txt"), "someone else's");
  fs.mkdirSync(path.join(folder, "cp-folder.json"));
  store.discard();
  assert.deepEqual(fs.readdirSync(folder).sort(), ["cp-folder.json", "sibling.txt"], "its own files and its own temporary files are gone");
  assert.equal(fs.readFileSync(path.join(folder, "sibling.txt"), "utf8"), "someone else's");
  assert.deepEqual(fs.readdirSync(dir).sort(), [`cp-${ID}.json`, "intake.json", CHECKPOINT_FOLDER]);
  assert.deepEqual(store.names(), []);

  // With nothing else in it, the folder goes too, and the run folder is as it was before the first write.
  fs.rmSync(path.join(folder, "sibling.txt"));
  fs.rmdirSync(path.join(folder, "cp-folder.json"));
  store.write(`cp-${ID}.json`, cp());
  store.discard();
  assert.deepEqual(fs.readdirSync(dir).sort(), [`cp-${ID}.json`, "intake.json"]);
});

test("SR42 (AC-SR4.5, AC-SR4.6): a checkpoint folder that is a link out of the run folder is not written to, read or emptied", () => {
  const dir = runDir();
  const elsewhere = runDir();
  fs.writeFileSync(path.join(elsewhere, `cp-${ID}.json`), JSON.stringify(cp()));
  fs.symlinkSync(elsewhere, path.join(dir, CHECKPOINT_FOLDER));
  const store = checkpointFiles({ runDir: dir, runId: RUN });
  assert.throws(() => store.write(`w-${ID}.json`, writes([interruptWrite])), (err: unknown) => err instanceof CheckpointRefused && /is not a folder of the run folder/.test(err.message));
  assert.equal(store.read(`cp-${ID}.json`), undefined);
  assert.deepEqual(store.names(), []);
  store.discard();
  assert.deepEqual(fs.readdirSync(elsewhere), [`cp-${ID}.json`], "the folder the link names is untouched");
});
