import fs from "node:fs";
import path from "node:path";

import { EVENTS_FILE, EVENTS_SCHEMA, PAUSE_KINDS, type PauseKind, type RowBody, type StageName } from "../../wire/events.js";
import { ROW_TEXT_CHARS } from "../../wire/limits.js";

export interface EventsWriterInput {
  runDir: string;
  runId: string;
  stage: StageName;
  now?: () => Date;
}

/**
 * The one writer of `run-events.jsonl` (ADR 0027, rules 7 and 8; AC-AP5.1 to AC-AP5.4, AC-AP5.9). It appends in line,
 * with no background thread. It gives a row its `seq` before the write, so a row that can't be written leaves a gap
 * that can be seen. No error from it reaches the caller: tracing never stops or changes a run.
 */
export class EventsWriter {
  readonly file: string;
  /** This start of the stage: one more than the stage's start rows already in the file. */
  readonly segment: number;
  private seq: number;
  private card: boolean;
  private dropped = 0;
  private damaged = 0;
  private unresumed: { kind: PauseKind; id: string } | null;

  constructor(private readonly input: EventsWriterInput) {
    this.file = path.join(input.runDir, EVENTS_FILE);
    const found = this.open();
    this.seq = found.lastSeq + 1;
    this.card = found.card;
    this.segment = found.starts + 1;
    this.unresumed = found.unresumed;
  }

  /** The `seq` the next row will get. */
  get nextSeq(): number {
    return this.seq;
  }

  hasCard(): boolean {
    return this.card;
  }

  counts(): { dropped: number; damaged: number } {
    return { dropped: this.dropped, damaged: this.damaged };
  }

  /**
   * This stage's last `paused` row that no `resumed` row of the stage has followed, or none (spec ldatm-stage-runner,
   * AC-SR3.5). It is what the file says, this writer's own rows included.
   */
  pending(): { kind: PauseKind; id: string } | null {
    return this.unresumed;
  }

  write(body: RowBody): void {
    const seq = this.seq;
    this.seq += 1;
    // The common fields first, then the type's own, so every row reads the same way.
    const { type: _type, ...own } = cut(body);
    const row = {
      schema: EVENTS_SCHEMA,
      run_id: this.input.runId,
      seq,
      at: (this.input.now ?? (() => new Date()))().toISOString(),
      type: body.type,
      stage: this.input.stage,
      segment: this.segment,
      ...own,
    };
    try {
      fs.appendFileSync(this.file, `${JSON.stringify(row)}\n`, { encoding: "utf8", mode: 0o600 });
      if (body.type === "run_card") this.card = true;
      if (body.type === "paused") this.unresumed = { kind: body.kind, id: body.open_id };
      if (body.type === "resumed") this.unresumed = null;
    } catch {
      // AC-AP5.1: the row is dropped and counted; the count goes on the stage's end row.
      this.dropped += 1;
    }
  }

  /**
   * Read what is there: the last `seq` that parses, whether a card exists, how many times this stage started, and
   * the stage's pause that no row has resumed.
   * AC-AP5.2: a file that doesn't end in a newline gets one first, and one damaged row is counted.
   */
  private open(): { lastSeq: number; card: boolean; starts: number; unresumed: { kind: PauseKind; id: string } | null } {
    let text: string;
    try {
      text = fs.readFileSync(this.file, "utf8");
    } catch {
      // No file yet, or one that can't be read: the first write creates it, or is dropped and counted.
      return { lastSeq: 0, card: false, starts: 0, unresumed: null };
    }
    let lastSeq = 0;
    let card = false;
    let starts = 0;
    let unresumed: { kind: PauseKind; id: string } | null = null;
    for (const line of text.split("\n")) {
      if (line.trim() === "") continue;
      let row: unknown;
      try {
        row = JSON.parse(line);
      } catch {
        // A torn or foreign line: skipped here; the tally counts it (AC-AP5.11).
        continue;
      }
      if (typeof row !== "object" || row === null) continue;
      const r = row as { seq?: unknown; type?: unknown; stage?: unknown; kind?: unknown; open_id?: unknown };
      if (typeof r.seq === "number" && Number.isInteger(r.seq) && r.seq > lastSeq) lastSeq = r.seq;
      if (r.type === "run_card") card = true;
      if (r.type === "stage_started" && r.stage === this.input.stage) starts += 1;
      if (r.stage === this.input.stage && r.type === "resumed") unresumed = null;
      if (r.stage === this.input.stage && r.type === "paused") {
        const kind = PAUSE_KINDS.find((item) => item === r.kind);
        unresumed = kind !== undefined && typeof r.open_id === "string" ? { kind, id: r.open_id } : null;
      }
    }
    if (text !== "" && !text.endsWith("\n")) {
      this.damaged += 1;
      try {
        fs.appendFileSync(this.file, "\n", "utf8");
      } catch {
        // The next write fails the same way and is counted as dropped.
      }
    }
    return { lastSeq, card, starts, unresumed };
  }
}

/** AC-AP5.9: a `text` over the limit is cut, and `cut` says so. */
function cut(body: RowBody): RowBody {
  if (!("text" in body) || typeof body.text !== "string") return body;
  if (body.text.length <= ROW_TEXT_CHARS) return { ...body, cut: false };
  return { ...body, text: body.text.slice(0, ROW_TEXT_CHARS), cut: true };
}
