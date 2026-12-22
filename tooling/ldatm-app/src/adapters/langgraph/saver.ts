// First, before any LangChain module is loaded: the four tracing variables are switched off (AC-SR10.2).
import "./tracing-off.js";

import type { RunnableConfig } from "@langchain/core/runnables";
import {
  BaseCheckpointSaver,
  WRITES_IDX_MAP,
  compareWritesSortKeys,
  copyCheckpoint,
  getCheckpointId,
  writesSortKey,
  type Checkpoint,
  type CheckpointListOptions,
  type CheckpointMetadata,
  type CheckpointPendingWrite,
  type CheckpointTuple,
  type PendingWrite,
} from "@langchain/langgraph-checkpoint";

import type { CheckpointFile, CheckpointFiles, CheckpointWrite, CheckpointWritesFile } from "../../ports/checkpoint.js";

/**
 * ADR 0031, rule 5; spec ldatm-stage-runner, AC-SR4 and DR-SR5 (task SR43). LangGraph's saver over the
 * `CheckpointFiles` port: one `cp-<id>.json` for each checkpoint and one `w-<id>.json` for the writes made after it.
 * It keeps nothing in memory, so a new process reads what the last one wrote.
 *
 * What it leaves to the store behind the port: refusing a value DR-SR5 doesn't allow, refusing another run's thread,
 * the size of a file, and writing whole or not at all. A refused write throws out of the graph call, and the engine
 * ends its advance. A file the store reads as absent is absent here too: the newest checkpoint that can be read is
 * the checkpoint, and the engine compares what it waits on with the run folder before it trusts it (AC-SR4.3).
 *
 * Values are kept as plain JSON, with no serializer between: the graph's state is four pointer fields. A value is
 * taken through JSON before the store sees it, so what the store checks is what the file will hold.
 *
 * Written against `BaseCheckpointSaver` of `@langchain/langgraph-checkpoint` 1.2.3 (`dist/base.d.ts`), and after that
 * package's own `MemorySaver` (`dist/memory.js`): the same keys for a write, the same rule for which write replaces
 * which, the same order of pending writes. One namespace only, the root one: the graph has no subgraph.
 */

const CP = /^cp-(.+)\.json$/;

function plain<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function threadOf(config: RunnableConfig): string | undefined {
  const thread: unknown = config.configurable?.thread_id;
  return typeof thread === "string" ? thread : undefined;
}

function rootNamespace(config: RunnableConfig): boolean {
  const namespace: unknown = config.configurable?.checkpoint_ns;
  return namespace === undefined || namespace === "";
}

export class FileSaver extends BaseCheckpointSaver {
  constructor(
    private readonly files: CheckpointFiles,
    private readonly runId: string,
  ) {
    super();
  }

  /** Set when the store refused a write. The throw goes out through the graph call, and the engine ends on it (AC-SR4.1). */
  refused: { error: unknown } | undefined;

  private write(name: string, value: unknown): void {
    try {
      this.files.write(name, value);
    } catch (error) {
      this.refused = { error };
      throw error;
    }
  }

  /** The checkpoint ids the store holds, oldest first. An id is time-ordered, as the package's own saver relies on. */
  private ids(): string[] {
    return this.files.names().flatMap((name) => CP.exec(name)?.[1] ?? []).sort();
  }

  private file(id: string): CheckpointFile | undefined {
    return this.files.read(`cp-${id}.json`) as CheckpointFile | undefined;
  }

  /** The writes kept for a checkpoint, in the order the engine applies them: path, task, index. */
  private pending(id: string): CheckpointPendingWrite[] {
    const held = (this.files.read(`w-${id}.json`) as CheckpointWritesFile | undefined)?.writes ?? [];
    return [...held].sort((a, b) => compareWritesSortKeys(writesSortKey(a.path, a.task, a.idx), writesSortKey(b.path, b.task, b.idx))).map((write) => [write.task, write.channel, write.value]);
  }

  private tuple(file: CheckpointFile, config: RunnableConfig): CheckpointTuple {
    const tuple: CheckpointTuple = { config, checkpoint: file.checkpoint as Checkpoint, metadata: file.metadata as CheckpointMetadata, pendingWrites: this.pending(file.checkpoint.id) };
    if (file.parent !== null) tuple.parentConfig = { configurable: { thread_id: file.thread, checkpoint_ns: "", checkpoint_id: file.parent } };
    return tuple;
  }

  async getTuple(config: RunnableConfig): Promise<CheckpointTuple | undefined> {
    if (threadOf(config) !== this.runId || !rootNamespace(config)) return undefined;
    const asked = getCheckpointId(config);
    if (asked !== "") {
      const file = this.file(asked);
      return file === undefined ? undefined : this.tuple(file, config);
    }
    // The newest checkpoint that can be read. One the store reads as absent was never written, as far as a run goes.
    for (const id of this.ids().reverse()) {
      const file = this.file(id);
      if (file !== undefined) return this.tuple(file, { configurable: { thread_id: this.runId, checkpoint_id: id, checkpoint_ns: "" } });
    }
    return undefined;
  }

  async *list(config: RunnableConfig, options?: CheckpointListOptions): AsyncGenerator<CheckpointTuple> {
    const thread = threadOf(config);
    if ((thread !== undefined && thread !== this.runId) || !rootNamespace(config)) return;
    const only = getCheckpointId(config);
    const before = options?.before === undefined ? "" : getCheckpointId(options.before);
    let left = options?.limit;
    for (const id of this.ids().reverse()) {
      if ((only !== "" && id !== only) || (before !== "" && id >= before)) continue;
      const file = this.file(id);
      if (file === undefined) continue;
      const metadata = file.metadata as Record<string, unknown>;
      if (options?.filter !== undefined && !Object.entries(options.filter).every(([key, value]) => metadata[key] === value)) continue;
      if (left !== undefined) {
        if (left <= 0) return;
        left -= 1;
      }
      yield this.tuple(file, { configurable: { thread_id: this.runId, checkpoint_ns: "", checkpoint_id: id } });
    }
  }

  async put(config: RunnableConfig, checkpoint: Checkpoint, metadata: CheckpointMetadata): Promise<RunnableConfig> {
    const thread = threadOf(config);
    if (thread === undefined) throw new Error("the checkpoint saver was handed no thread: a checkpoint belongs to one run");
    if (!rootNamespace(config)) throw new Error("the checkpoint saver keeps the root namespace only: the graph has no subgraph");
    const parent: unknown = config.configurable?.checkpoint_id;
    const file: CheckpointFile = plain({ thread, parent: typeof parent === "string" ? parent : null, checkpoint: copyCheckpoint(checkpoint), metadata });
    this.write(`cp-${checkpoint.id}.json`, file);
    return { configurable: { thread_id: thread, checkpoint_ns: "", checkpoint_id: checkpoint.id } };
  }

  async putWrites(config: RunnableConfig, writes: PendingWrite[], taskId: string, taskPath?: string): Promise<void> {
    const thread = threadOf(config);
    const id: unknown = config.configurable?.checkpoint_id;
    if (thread === undefined || typeof id !== "string") throw new Error("the checkpoint saver was handed writes with no thread or no checkpoint");
    if (!rootNamespace(config)) throw new Error("the checkpoint saver keeps the root namespace only: the graph has no subgraph");
    const name = `w-${id}.json`;
    const held = (this.files.read(name) as CheckpointWritesFile | undefined)?.writes ?? [];
    const next: CheckpointWrite[] = [...held];
    writes.forEach(([channel, value], at) => {
      // A marked channel (an error, an interrupt, a resume) has its own index below zero and replaces what was kept
      // under it; any other write keeps its place in the list and is kept as first written.
      const idx = WRITES_IDX_MAP[channel] ?? at;
      const found = held.findIndex((write) => write.task === taskId && write.idx === idx);
      if (idx >= 0 && found !== -1) return;
      const write: CheckpointWrite = { task: taskId, path: taskPath ?? "", idx, channel, value };
      if (found === -1) next.push(write);
      else next[found] = write;
    });
    const file: CheckpointWritesFile = plain({ thread, checkpoint_id: id, writes: next });
    this.write(name, file);
  }

  /** Throws this run's checkpoint away. Another thread has nothing here, so there is nothing of it to delete. */
  async deleteThread(threadId: string): Promise<void> {
    if (threadId === this.runId) this.files.discard();
  }
}
