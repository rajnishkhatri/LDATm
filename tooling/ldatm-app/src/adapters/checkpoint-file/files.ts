import fs from "node:fs";
import path from "node:path";

import type { CheckpointFiles } from "../../ports/checkpoint.js";
import { PAUSE_KINDS, STAGE_NAMES } from "../../wire/events.js";
import { CHECKPOINT_BOOKKEEPING_PREFIXES, CHECKPOINT_FILE_BYTES, CHECKPOINT_FOLDER, CHECKPOINT_STATE_CHANNELS, RUN_ID_PATTERN } from "../../wire/limits.js";

/**
 * ADR 0031, rule 5; spec ldatm-stage-runner, AC-SR4.1, 4.2, 4.4 to 4.7 and DR-SR5 (task SR42). The checkpoint's files
 * on disk, behind the `CheckpointFiles` port: `<run_dir>/runner-checkpoint/cp-<id>.json` and `w-<id>.json`. Only an
 * engine that keeps a checkpoint writes here. This file knows no engine: it holds the store to what DR-SR5 allows,
 * whoever hands it a value.
 *
 * What it allows is a closed shape, checked on every write and again on every read:
 * - A channel is one of the four state channels, or its name starts with `__` or `branch:` (the engine's bookkeeping).
 * - A state channel holds its pointer field: the store's own run id, a stage the runner runs, a whole number, a pause.
 * - Inside bookkeeping, an object has pointer keys only (`run_id`, `stage`, `segment`, `pause`, `kind`, `id`, and
 *   `value` for what an interrupt wraps), each held to its own kind.
 * - Every text is an id: letters, digits, `.`, `_`, `:` and `-`, at most 200. So no file can hold test prose, a
 *   screen, an answer's text or a path (AC-SR4.6): none of them fits in an id.
 * - A file names the store's own run as its thread (AC-SR4.7), and is at most 16 KB (AC-SR4.1).
 *
 * A file that doesn't pass reads as absent (AC-SR4.2), as a missing or a cut one does, so a damaged checkpoint can't
 * hand the engine anything else. A write is whole or absent (AC-SR4.4): a temporary file beside the target, renamed.
 * `discard` removes this store's own files and no other (AC-SR4.5). A checkpoint folder that is a link is never used,
 * so nothing is written, read or removed outside the run folder.
 */

/** The store refused a write (AC-SR4.1). The engine's advance ends `failed` with `runner_error`. */
export class CheckpointRefused extends Error {}

const RUN_ID = new RegExp(RUN_ID_PATTERN);
/** `cp-<checkpoint id>.json` or `w-<checkpoint id>.json`. */
const NAME = /^(cp|w)-([A-Za-z0-9-]{1,80})\.json$/;
/** `<file>.<pid>.tmp`: what a write leaves when its process dies before the rename. */
const TEMPORARY = /^(cp|w)-[A-Za-z0-9-]{1,80}\.json\.\d+\.tmp$/;
/** Every text of a checkpoint that is not a time or a task's path. */
const ID = /^[A-Za-z0-9._:-]{1,200}$/;
/** The engine's own path of a task: node names with its separators. */
const TASK_PATH = /^[A-Za-z0-9._:~, -]{0,200}$/;
const TIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,9})?Z$/;
const SOURCES: readonly string[] = ["input", "loop", "update", "fork"];
const RUNNER_STAGES: readonly string[] = STAGE_NAMES.filter((stage) => stage !== "resolve");

type Fields = Record<string, unknown>;

function isObject(value: unknown): value is Fields {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isId(value: unknown): value is string {
  return typeof value === "string" && ID.test(value);
}

/** The first key of an object that is not one of those allowed, as what is wrong; null when every key is allowed. */
function strangeKey(value: Fields, allowed: readonly string[], where: string): string | null {
  const key = Object.keys(value).find((item) => !allowed.includes(item));
  return key === undefined ? null : `${where} has the key ${key}`;
}

function missingKey(value: Fields, wanted: readonly string[], where: string): string | null {
  const key = wanted.find((item) => !(item in value));
  return key === undefined ? null : `${where} lacks ${key}`;
}

/** What is wrong with a pointer field, by its key. */
function pointerField(key: string, value: unknown, runId: string, where: string): string | null {
  switch (key) {
    case "run_id":
      return value === runId ? null : `${where}: run_id is not this store's run`;
    case "stage":
      return value === null || (typeof value === "string" && RUNNER_STAGES.includes(value)) ? null : `${where}: stage is not a stage the runner runs`;
    case "segment":
      return Number.isInteger(value) && (value as number) >= 0 ? null : `${where}: segment is not a whole number`;
    case "pause":
      if (value === null) return null;
      if (!isObject(value)) return `${where}: pause is not a pause`;
      return strangeKey(value, ["kind", "id"], `${where}: pause`) ?? missingKey(value, ["kind", "id"], `${where}: pause`) ?? pointerField("kind", value.kind, runId, where) ?? pointerField("id", value.id, runId, where);
    case "kind":
      return typeof value === "string" && (PAUSE_KINDS as readonly string[]).includes(value) ? null : `${where}: kind is not a pause kind`;
    case "id":
      return isId(value) ? null : `${where}: id is not an id`;
    default:
      return bookkeeping(value, runId, where);
  }
}

const POINTER_KEYS: readonly string[] = ["run_id", "stage", "segment", "pause", "kind", "id", "value"];

/** What is wrong with a value of the engine's own bookkeeping: anything but ids, numbers and pointer fields. */
function bookkeeping(value: unknown, runId: string, where: string): string | null {
  if (value === null || typeof value === "boolean") return null;
  if (typeof value === "number") return Number.isFinite(value) ? null : `${where}: a number that is not finite`;
  if (typeof value === "string") return isId(value) ? null : `${where}: a text that is not an id`;
  if (Array.isArray(value)) {
    for (const item of value) {
      const wrong = bookkeeping(item, runId, where);
      if (wrong !== null) return wrong;
    }
    return null;
  }
  if (!isObject(value)) return `${where}: not a value a checkpoint holds`;
  const strange = strangeKey(value, POINTER_KEYS, where);
  if (strange !== null) return strange;
  for (const [key, item] of Object.entries(value)) {
    const wrong = pointerField(key, item, runId, where);
    if (wrong !== null) return wrong;
  }
  return null;
}

function isBookkeeping(channel: string): boolean {
  return ID.test(channel) && CHECKPOINT_BOOKKEEPING_PREFIXES.some((prefix) => channel.startsWith(prefix));
}

/** What is wrong with one channel's value: a state channel holds its pointer field, any other is bookkeeping. */
function channelValue(channel: string, value: unknown, runId: string): string | null {
  if (CHECKPOINT_STATE_CHANNELS.includes(channel)) return pointerField(channel, value, runId, `the channel ${channel}`);
  if (isBookkeeping(channel)) return bookkeeping(value, runId, `the channel ${channel}`);
  return `the channel ${channel} is not a state channel and not the engine's bookkeeping`;
}

function channelName(channel: string): string | null {
  return CHECKPOINT_STATE_CHANNELS.includes(channel) || isBookkeeping(channel) ? null : `the channel ${channel} is not a state channel and not the engine's bookkeeping`;
}

function isVersion(value: unknown): boolean {
  return (typeof value === "number" && Number.isFinite(value)) || isId(value);
}

function thread(value: Fields, runId: string): string | null {
  if (!RUN_ID.test(runId)) return "the run id is not one a checkpoint may name";
  return value.thread === runId ? null : `it names the run ${String(value.thread)}, not ${runId}`;
}

function checkpointFile(value: Fields, id: string, runId: string): string | null {
  const top = strangeKey(value, ["thread", "parent", "checkpoint", "metadata"], "the file") ?? missingKey(value, ["thread", "parent", "checkpoint", "metadata"], "the file") ?? thread(value, runId);
  if (top !== null) return top;
  if (value.parent !== null && !isId(value.parent)) return "parent is not an id";
  const { checkpoint, metadata } = value;
  if (!isObject(checkpoint)) return "checkpoint is not an object";
  const keys = ["v", "id", "ts", "channel_values", "channel_versions", "versions_seen"];
  const shape = strangeKey(checkpoint, keys, "checkpoint") ?? missingKey(checkpoint, keys, "checkpoint");
  if (shape !== null) return shape;
  if (checkpoint.id !== id) return "it names another checkpoint than its file's name";
  if (typeof checkpoint.v !== "number" || typeof checkpoint.ts !== "string" || !TIME.test(checkpoint.ts)) return "checkpoint has no version or no time";
  if (!isObject(checkpoint.channel_values) || !isObject(checkpoint.channel_versions) || !isObject(checkpoint.versions_seen)) return "checkpoint's channels are not objects";
  for (const [channel, held] of Object.entries(checkpoint.channel_values)) {
    const wrong = channelValue(channel, held, runId);
    if (wrong !== null) return wrong;
  }
  for (const [channel, version] of Object.entries(checkpoint.channel_versions)) {
    const wrong = channelName(channel) ?? (isVersion(version) ? null : `the version of ${channel} is not a version`);
    if (wrong !== null) return wrong;
  }
  for (const [node, seen] of Object.entries(checkpoint.versions_seen)) {
    if (!ID.test(node) || !isObject(seen)) return "versions_seen names a node that is not an id";
    for (const [channel, version] of Object.entries(seen)) {
      const wrong = channelName(channel) ?? (isVersion(version) ? null : `the version of ${channel} is not a version`);
      if (wrong !== null) return wrong;
    }
  }
  if (!isObject(metadata)) return "metadata is not an object";
  const meta = strangeKey(metadata, ["source", "step", "parents"], "metadata") ?? missingKey(metadata, ["source", "step", "parents"], "metadata");
  if (meta !== null) return meta;
  if (typeof metadata.source !== "string" || !SOURCES.includes(metadata.source) || !Number.isInteger(metadata.step) || !isObject(metadata.parents)) return "metadata is not a checkpoint's";
  return Object.entries(metadata.parents).every(([key, parent]) => (key === "" || ID.test(key)) && isId(parent)) ? null : "metadata's parents are not ids";
}

function writesFile(value: Fields, id: string, runId: string): string | null {
  const top = strangeKey(value, ["thread", "checkpoint_id", "writes"], "the file") ?? missingKey(value, ["thread", "checkpoint_id", "writes"], "the file") ?? thread(value, runId);
  if (top !== null) return top;
  if (value.checkpoint_id !== id) return "it names another checkpoint than its file's name";
  if (!Array.isArray(value.writes)) return "writes is not a list";
  for (const write of value.writes as unknown[]) {
    if (!isObject(write)) return "a write is not an object";
    const keys = ["task", "path", "idx", "channel", "value"];
    const shape = strangeKey(write, keys, "a write") ?? missingKey(write, keys, "a write");
    if (shape !== null) return shape;
    if (!isId(write.task) || typeof write.path !== "string" || !TASK_PATH.test(write.path) || !Number.isInteger(write.idx) || typeof write.channel !== "string") return "a write's task, path, index or channel is not the engine's";
    const wrong = channelValue(write.channel, write.value, runId);
    if (wrong !== null) return wrong;
  }
  return null;
}

/** What DR-SR5 doesn't allow in a value under a file name, for a run; null when the value may be written. Pure. */
export function whatIsWrong(name: string, value: unknown, runId: string): string | null {
  const named = NAME.exec(name);
  if (named === null) return "it is not a checkpoint file's name";
  if (!isObject(value)) return "the value is not an object";
  return named[1] === "cp" ? checkpointFile(value, named[2] ?? "", runId) : writesFile(value, named[2] ?? "", runId);
}

export function checkpointFiles(input: { runDir: string; runId: string }): CheckpointFiles {
  const folder = path.join(input.runDir, CHECKPOINT_FOLDER);

  /** `missing` before the first write; `link` when the name is not a real folder of the run folder. */
  const folderIs = (): "folder" | "missing" | "link" => {
    const stat = fs.lstatSync(folder, { throwIfNoEntry: false });
    if (stat === undefined) return "missing";
    return stat.isDirectory() ? "folder" : "link";
  };

  const own = (pattern: RegExp): string[] => (folderIs() === "folder" ? fs.readdirSync(folder, { withFileTypes: true }).filter((entry) => entry.isFile() && pattern.test(entry.name)).map((entry) => entry.name).sort() : []);

  return {
    read(name) {
      if (!NAME.test(name) || folderIs() !== "folder") return undefined;
      let value: unknown;
      try {
        // AC-SR4.2: a file that is missing, cut short or not JSON reads as absent.
        const text = fs.readFileSync(path.join(folder, name), "utf8");
        if (Buffer.byteLength(text) > CHECKPOINT_FILE_BYTES) return undefined;
        value = JSON.parse(text) as unknown;
      } catch {
        return undefined;
      }
      return whatIsWrong(name, value, input.runId) === null ? value : undefined;
    },

    write(name, value) {
      const wrong = whatIsWrong(name, value, input.runId);
      if (wrong !== null) throw new CheckpointRefused(`the checkpoint store refused ${name}: ${wrong}`);
      const text = JSON.stringify(value);
      const bytes = Buffer.byteLength(text);
      if (bytes > CHECKPOINT_FILE_BYTES) throw new CheckpointRefused(`the checkpoint store refused ${name}: it would hold ${bytes} bytes, over ${CHECKPOINT_FILE_BYTES}`);
      const state = folderIs();
      if (state === "link") throw new CheckpointRefused(`the checkpoint store refused ${name}: ${CHECKPOINT_FOLDER} is not a folder of the run folder`);
      if (state === "missing") fs.mkdirSync(folder);
      // AC-SR4.4: whole or absent. A reader sees the old file or the new one, never part of one.
      const target = path.join(folder, name);
      const temporary = `${target}.${process.pid}.tmp`;
      try {
        fs.writeFileSync(temporary, text);
        fs.renameSync(temporary, target);
      } finally {
        fs.rmSync(temporary, { force: true });
      }
    },

    names: () => own(NAME),

    discard() {
      if (folderIs() !== "folder") return;
      for (const name of [...own(NAME), ...own(TEMPORARY)]) fs.rmSync(path.join(folder, name), { force: true });
      // The folder goes with its last file, so the run folder is as it was before the first write.
      if (fs.readdirSync(folder).length === 0) fs.rmdirSync(folder);
    },
  };
}
