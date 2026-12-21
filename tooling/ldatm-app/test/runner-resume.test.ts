import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { checkpointFiles } from "../src/adapters/checkpoint-file/files.js";
import { langGraphEngine } from "../src/adapters/langgraph/engine.js";
import { CHECKPOINT_FOLDER } from "../src/wire/limits.js";
import { engineSuite } from "./support/engine-suite.js";
import { World, pausedAt } from "./support/engine-world.js";

// Spec ldatm-stage-runner, AC-SR3.1, AC-SR4.2, AC-SR4.3 and AC-SR4.8 (task SR45): the resume. Before the LangGraph
// engine resumes, it compares what the checkpoint waits on with the pause the run folder shows open. The same pause:
// it resumes by the pause's id. Anything else, in either direction: the checkpoint is thrown away and the files route.
// Over the real checkpoint files, in a temporary folder.

/** A run paused on the Author's first ask, with its checkpoint on disk. */
async function pausedOnAsk(): Promise<World> {
  const world = new World(["author", "replay", "report"]);
  world.asks = { author: [{ kind: "ask", id: "ask-1" }] };
  assert.deepEqual(pausedAt(await world.advance(langGraphEngine())), { stage: "author", pause: { kind: "ask", id: "ask-1" } });
  return world;
}

test("SR45 (AC-SR4.3): a checkpoint that waits on a pause the files no longer show is thrown away, and the files route", async () => {
  // The files show another pause: the first ask was answered and a second opened, by a hand other than this engine's.
  const other = await pausedOnAsk();
  const stale = Object.keys(other.files());
  other.open = { stage: "author", kind: "ask", id: "ask-2" };
  assert.deepEqual(pausedAt(await other.advance(langGraphEngine())), { stage: "author", pause: { kind: "ask", id: "ask-2" } });
  assert.deepEqual(other.calls, ["author"]);
  assert.deepEqual(Object.keys(other.files()).filter((name) => stale.includes(name)), [], "no file of the stale checkpoint is left");
  assert.equal(JSON.stringify(other.files()).includes("ask-1"), false);
  // And the new checkpoint is the one a resume goes by.
  other.answer();
  assert.deepEqual(await other.advance(langGraphEngine()), { kind: "done" });
  assert.deepEqual(other.calls, ["author", "replay", "report"]);

  // The files show no pause: the Author stage was finished outside the runner while the checkpoint still waited.
  const none = await pausedOnAsk();
  const waited = Object.keys(none.files());
  none.open = null;
  none.todo = ["replay", "report"];
  assert.deepEqual(await none.advance(langGraphEngine()), { kind: "done" });
  assert.deepEqual(none.calls, ["replay", "report"], "no Author call");
  assert.deepEqual(Object.keys(none.files()).filter((name) => waited.includes(name)), []);

  // The same id under another stage is another pause.
  const moved = await pausedOnAsk();
  const first = Object.keys(moved.files());
  moved.todo = ["replay", "report"];
  moved.open = { stage: "replay", kind: "ask", id: "ask-1" };
  moved.answer();
  assert.deepEqual(await moved.advance(langGraphEngine()), { kind: "done" });
  assert.deepEqual(moved.calls, ["replay", "report"]);
  assert.deepEqual(Object.keys(moved.files()).filter((name) => first.includes(name)), []);
});

test("SR45 (AC-SR4.3): the other direction: the files show a pause and the checkpoint waits on nothing, so the checkpoint is thrown away and the stage is called once", async () => {
  // A checkpoint that ran to its end: the last advance ended failed, and its files are still there.
  const world = new World(["author", "replay"]);
  world.stages = { author: async () => ({ stage: "author", outcome: "failed", reason: "device_lost", class: "infra", checks: [] }) };
  const failed = await world.advance(langGraphEngine());
  assert.equal(failed.kind, "failed");
  const ended = Object.keys(world.files());
  assert.notDeepEqual(ended, []);
  // Then the Author stage is run by another hand, and leaves an ask open.
  world.stages = {};
  world.open = { stage: "author", kind: "ask", id: "ask-1" };
  assert.deepEqual(pausedAt(await world.advance(langGraphEngine())), { stage: "author", pause: { kind: "ask", id: "ask-1" } });
  assert.deepEqual(world.calls, ["author"]);
  assert.deepEqual(Object.keys(world.files()).filter((name) => ended.includes(name)), []);
});

test("SR45 (AC-SR3.2, AC-SR4.3): a checkpoint that waits on the open pause is resumed, not thrown away: its files stay, and the stage is called once", async () => {
  const world = await pausedOnAsk();
  const first = Object.keys(world.files());
  assert.deepEqual(pausedAt(await world.advance(langGraphEngine())), { stage: "author", pause: { kind: "ask", id: "ask-1" } });
  assert.deepEqual(world.calls, ["author"]);
  assert.deepEqual(Object.keys(world.files()).filter((name) => first.includes(name)), first);
  world.answer();
  assert.deepEqual(await world.advance(langGraphEngine()), { kind: "done" });
  assert.deepEqual(world.calls, ["author", "replay", "report"]);
  assert.deepEqual(Object.keys(world.files()).filter((name) => first.includes(name)), first);
});

test("SR45 (AC-SR3.1): a resume that names a pause other than the one the checkpoint holds runs no stage and ends refused with pause_mismatch; the next advance routes by the files", async () => {
  const world = await pausedOnAsk();
  // The checkpoint's own state is changed under it, so that what it says it waits on is the open pause and what its
  // wait node holds is another. The resume names `ask-1`, and the node holds `ask-9`.
  const file = path.join(world.folder, world.newest());
  const held = JSON.parse(fs.readFileSync(file, "utf8")) as { checkpoint: { channel_values: { pause: { kind: string; id: string } } } };
  assert.deepEqual(held.checkpoint.channel_values.pause, { kind: "ask", id: "ask-1" });
  held.checkpoint.channel_values.pause.id = "ask-9";
  fs.writeFileSync(file, JSON.stringify(held));

  assert.deepEqual(await world.advance(langGraphEngine()), { kind: "refused", why: "pause_mismatch" });
  assert.deepEqual(world.calls, []);
  assert.equal(fs.existsSync(world.folder), false, "the checkpoint that was handed the wrong resume is thrown away");
  // Nothing was answered, so the files name the Author stage, and it pauses on its ask again.
  assert.deepEqual(pausedAt(await world.advance(langGraphEngine())), { stage: "author", pause: { kind: "ask", id: "ask-1" } });
  assert.deepEqual(world.calls, ["author"]);
});

test("SR45 (AC-SR4.2, AC-SR4.8): with the checkpoint cut short, half deleted or gone at a pause, the next advance calls the same stages", async () => {
  const damage: Record<string, (world: World) => void> = {
    "in place": () => {},
    "the folder deleted": (world) => fs.rmSync(world.folder, { recursive: true }),
    "the newest checkpoint cut short": (world) => fs.writeFileSync(path.join(world.folder, world.newest()), fs.readFileSync(path.join(world.folder, world.newest()), "utf8").slice(0, 40)),
    "the newest checkpoint not JSON": (world) => fs.writeFileSync(path.join(world.folder, world.newest()), "not json"),
    "every checkpoint deleted and the writes left": (world) => { for (const name of fs.readdirSync(world.folder)) if (name.startsWith("cp-")) fs.rmSync(path.join(world.folder, name)); },
    "the writes deleted and the checkpoints left": (world) => { for (const name of fs.readdirSync(world.folder)) if (name.startsWith("w-")) fs.rmSync(path.join(world.folder, name)); },
    "a file that is not the store's beside them": (world) => fs.writeFileSync(path.join(world.folder, "notes.txt"), "left by a person"),
  };
  for (const [what, harm] of Object.entries(damage)) {
    // Unanswered: the stage is called once and pauses again.
    const unanswered = await pausedOnAsk();
    harm(unanswered);
    assert.deepEqual(pausedAt(await unanswered.advance(langGraphEngine())), { stage: "author", pause: { kind: "ask", id: "ask-1" } }, what);
    assert.deepEqual(unanswered.calls, ["author"], what);
    // Answered: the run goes to its end, each stage once.
    const answered = await pausedOnAsk();
    harm(answered);
    answered.answer();
    assert.deepEqual(await answered.advance(langGraphEngine()), { kind: "done" }, what);
    assert.deepEqual(answered.calls, ["author", "replay", "report"], what);
  }
});

test("SR45 (AC-SR4.8, FF-31.13): with the checkpoint folder deleted before every advance, the engine passes the whole shared suite over real checkpoint files", async () => {
  const wrong = await engineSuite({
    keepsCheckpoint: true,
    make: () => ({
      advance: (input) => {
        fs.rmSync(path.join(input.run.runDir, CHECKPOINT_FOLDER), { recursive: true, force: true });
        return langGraphEngine().advance({ ...input, checkpoints: checkpointFiles(input.run) });
      },
    }),
  });
  assert.deepEqual(wrong, []);
});
