import fs from "node:fs";
import path from "node:path";

import type { Route } from "../ports/engine.js";
import type { PauseKind, RunnerStage } from "../ports/run-commands.js";
import { EVENTS_FILE, PAUSE_KINDS, type StageName } from "../wire/events.js";

/**
 * ADR 0031, rule 1; spec ldatm-stage-runner, AC-SR1 and DR-SR1. The run folder decides what is next: this file reads
 * the folder and answers the next stage, `done` or `blocked`. It reads files only. It starts no process, writes no
 * file and reads no clock (AC-SR1.3), so the same folder gets the same answer twice (AC-SR1.6). It has no platform
 * branch: an iOS folder and an Android folder are routed by the same rows.
 *
 * It reads few fields, and it doesn't validate (plan §1, choice 7): a folder that looks right and isn't is caught by
 * the next stage's entry check, with the rule's id.
 */

/** The row of DR-SR1 that matched, or `unreadable` when a file a row needed could not be read (AC-SR1.2). */
export type RoutingRow = "1" | "2" | "3" | "3a" | "4" | "5" | "6" | "7" | "8" | "9" | "10" | "unreadable";

/** The furthest stage the folder shows, in the stage tally's words (AC-SR1.7). The route never names `resolve`. */
export type Reached = "none" | "intake" | "author" | "replay" | "report";

export interface RouteFacts {
  route: Route;
  row: RoutingRow;
  reached: Reached;
}

export interface Routing {
  routeOf: (runDir: string) => Route;
  /** The foundation's seam (spec ldatm-author-port §8.2), with its type as written there. */
  nextStage: (runDir: string) => StageName | "done" | "blocked";
}

/** The helpers' own call record. With the events file, it is in the table's list and is not Author output (DR-SR1). */
const HELPER_CALLS_FILE = "helper-calls.jsonl";
/** The two files of the Author stage the rows read by name. */
const PAUSE_STATE_FILE = "pause-state.json";
const AUTHOR_META_FILE = "author-meta.json";

/** The names in the run folder, or null when it can't be listed. */
function namesIn(runDir: string): ReadonlySet<string> | null {
  try {
    return new Set(fs.readdirSync(runDir));
  } catch {
    // No folder, a file in its place, or no permission: the caller answers `blocked` and names the folder.
    return null;
  }
}

/** A file of the run folder as a JSON object, or null when it can't be read, is not JSON or is not an object. */
export function objectIn(runDir: string, file: string): Record<string, unknown> | null {
  try {
    const held: unknown = JSON.parse(fs.readFileSync(path.join(runDir, file), "utf8"));
    return typeof held === "object" && held !== null && !Array.isArray(held) ? (held as Record<string, unknown>) : null;
  } catch {
    // AC-SR1.2: the route answers `blocked` with the file's name. It doesn't throw.
    return null;
  }
}

/**
 * Whether a provision status lets a run go past intake (DR-SR1, row 3a): `ready`, or what the intake helper leaves
 * for the platform it defers today. The one place under `src/runner/` that holds that status's name; the intake stage
 * asks here.
 */
export function isProvisioned(status: unknown): boolean {
  return status === "ready" || status === "deferred_android";
}

/** The intake's provision status as the file holds it, or undefined when the file or the field can't be read. */
export function provisionStatus(runDir: string): unknown {
  const provision = objectIn(runDir, "intake.json")?.provision;
  return typeof provision === "object" && provision !== null ? (provision as Record<string, unknown>).status : undefined;
}

function blocked(why: string, row: RoutingRow, reached: Reached): RouteFacts {
  return { route: { next: "blocked", why }, row, reached };
}

function unreadable(file: string, reached: Reached): RouteFacts {
  return blocked(`file_unreadable: ${file}`, "unreadable", reached);
}

function stage(next: RunnerStage, mode: "start" | "resume", row: RoutingRow, reached: Reached): RouteFacts {
  return { route: { next, mode }, row, reached };
}

/**
 * DR-SR1, row by row; the first row that matches wins. `authorFiles` is the contract table's list of the Author's
 * files (`authorFilesOf`). Besides the route it says which row matched and how far the folder got, which the route
 * itself doesn't carry.
 */
export function routeFacts(runDir: string, authorFiles: ReadonlySet<string>): RouteFacts {
  const names = namesIn(runDir);
  if (names === null) return unreadable(".", "none");
  const has = (name: string): boolean => names.has(name);

  // Rows 1 and 2: no intake yet. A form that was served is the open approval pause.
  if (!has("intake.json")) return has("server-state.json") ? stage("intake", "resume", "2", "none") : stage("intake", "start", "1", "none");
  // Row 3 (AC-SR1.8): no stage after intake starts on an intake no person approved through the form.
  if (!has("intake-approved.sha256")) return blocked("intake_not_approved", "3", "intake");
  const intake = objectIn(runDir, "intake.json");
  const provision = intake?.provision;
  const provisioned = typeof provision === "object" && provision !== null ? (provision as Record<string, unknown>).status : undefined;
  if (intake === null || typeof provisioned !== "string") return unreadable("intake.json", "intake");
  // Row 3a: approved and not provisioned. `deferred_android` is what the helper leaves for Android today.
  if (!isProvisioned(provisioned)) return stage("intake", "resume", "3a", "intake");
  // Row 4 (AC-SR1.9): a wanted walkthrough with no trace file. The runner never runs resolve; a person does it.
  const walkthrough = intake.want_resolve_walkthrough;
  if (walkthrough !== undefined && typeof walkthrough !== "boolean") return unreadable("intake.json", "intake");
  if (walkthrough === true && !has("navigation-trace.json")) return blocked("walkthrough_needed", "4", "intake");

  // Row 5: no Author file. The runner's own intake rows and the helpers' call record are not Author output.
  const authorOutput = has(PAUSE_STATE_FILE) || has(AUTHOR_META_FILE) || [...names].some((name) => authorFiles.has(name) && name !== EVENTS_FILE && name !== HELPER_CALLS_FILE);
  if (!authorOutput) return stage("author", "start", "5", "intake");
  // Row 6: an open pause. A pause on an ask can come before any meta file, so the pause state is looked for first.
  if (has(PAUSE_STATE_FILE)) return stage("author", "resume", "6", "author");
  let status: unknown;
  if (has(AUTHOR_META_FILE)) {
    status = objectIn(runDir, AUTHOR_META_FILE)?.status;
    if (typeof status !== "string") return unreadable(AUTHOR_META_FILE, "author");
  }
  if (status === "awaiting_review") return stage("author", "resume", "6", "author");
  // Row 7 (AC-SR1.1): Author output, no finished Author state and no open pause.
  if (status !== "authored" && status !== "attempted_and_failed") return blocked("author_interrupted", "7", "author");
  const replayed = has("replay-log.jsonl");
  // Row 8.
  if (status === "authored" && !replayed) return stage("replay", "start", "8", "author");
  // Row 9: a failed Author stage, or a replay log, and not both verdict files. A log cut short by a crash comes here
  // too, and the report's entry rule refuses it: the route doesn't count rows.
  if (!(has("verdict.json") && has("verdict.html"))) return stage("report", "start", "9", replayed ? "replay" : "author");
  // Row 10.
  return { route: { next: "done" }, row: "10", reached: "report" };
}

/** The route of a run folder (DR-SR1), given the contract table's list of the Author's files. */
export function routeOf(runDir: string, authorFiles: ReadonlySet<string>): Route {
  return routeFacts(runDir, authorFiles).route;
}

/**
 * The routing function and `nextStage` over one list of the Author's files, each taking the run folder alone, which
 * is the shape the engine port and the foundation's seam give them. `nextStage` returns the `next` of the routing
 * function and nothing else (AC-SR1.5).
 */
export function routing(authorFiles: Iterable<string>): Routing {
  const files: ReadonlySet<string> = new Set(authorFiles);
  return {
    routeOf: (runDir) => routeOf(runDir, files),
    nextStage: (runDir) => routeOf(runDir, files).next,
  };
}

/**
 * The Author's files, from the stage contract table (ADR 0029, rule 1; AC-AP6.12: the list lives in the table and
 * nowhere else). `contractTable` is the path of `schemas/stage-contract.json`. It throws, naming the file, when the
 * table can't be read or holds no such list: the caller is the composition, before any run is routed.
 */
export function authorFilesOf(contractTable: string): string[] {
  let files: unknown;
  try {
    const table = JSON.parse(fs.readFileSync(contractTable, "utf8")) as { stages?: { author?: { files?: unknown } } } | null;
    files = table?.stages?.author?.files;
  } catch (err) {
    throw new Error(`the stage contract table ${path.basename(contractTable)} can't be read: ${err instanceof Error ? err.message : "read failed"}`);
  }
  if (!Array.isArray(files) || files.length === 0 || !files.every((name): name is string => typeof name === "string")) {
    throw new Error(`the stage contract table ${path.basename(contractTable)} lacks the author's files`);
  }
  return files;
}

const NO_FILES: ReadonlySet<string> = new Set();

/**
 * The pause the run folder's own files show (DR-SR2), or null. A folder has an open pause exactly when row 2 or row 6
 * routes it, so the two readings can't disagree; neither row depends on the table's list.
 *
 * - Row 2: the intake's Glance form, kind `approval`, id `glance`.
 * - Row 6: the Author's pause, as the Author stage names it today. The pause state names the kind and the id; a
 *   review keeps no pause state and is named by its kind. The files don't tell `unavailable` from `ask` unless the
 *   pause state says so.
 */
export function openPause(runDir: string): { stage: RunnerStage; kind: PauseKind; id: string } | null {
  const row = routeFacts(runDir, NO_FILES).row;
  if (row === "2") return { stage: "intake", kind: "approval", id: "glance" };
  if (row !== "6") return null;
  const names = namesIn(runDir);
  if (names === null || !names.has(PAUSE_STATE_FILE)) return { stage: "author", kind: "review", id: "review" };
  const open = objectIn(runDir, PAUSE_STATE_FILE)?.open;
  const named = typeof open === "object" && open !== null ? (open as Record<string, unknown>) : {};
  const kind = PAUSE_KINDS.find((item) => item !== "approval" && item === named.kind) ?? "ask";
  return { stage: "author", kind, id: typeof named.id === "string" && named.id !== "" ? named.id : kind };
}
