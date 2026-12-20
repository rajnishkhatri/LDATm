import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import type { Route } from "../../src/ports/engine.js";
import type { PauseKind, RunnerStage } from "../../src/ports/run-commands.js";

// The hand-written run folders of task SR14 (spec ldatm-stage-runner, DR-SR1; AC-SR1.4, AC-SR1.9, AC-SR6.2), and what
// each row of the routing table expects of its folder. The folders are sources, not compiled files, so they are read
// from `test/support/fixtures/runs/`, not from `dist/`.

/** From `dist/test/support/`. */
export const RUN_FIXTURES_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../test/support/fixtures/runs");

export interface OpenPause {
  stage: RunnerStage;
  kind: PauseKind;
  id: string;
}

export interface RunFixture {
  /** The folder's name, which is its run id. */
  name: string;
  platform: "ios" | "android";
  /** The row of DR-SR1 the folder is the example of. */
  row: string;
  route: Route;
  /** DR-SR2: the pause the folder's own files show, or none. */
  pause: OpenPause | null;
  /** The furthest stage the folder shows, as `stage_tally.py`'s `furthest_stage` names it, `resolve` read as `intake` (AC-SR1.7). */
  reached: "none" | "intake" | "author" | "replay" | "report";
  /** The folder has the shape the skill path leaves (AC-SR6.2). */
  skillPath: boolean;
}

type State = Pick<RunFixture, "row" | "route" | "pause" | "reached">;

/** Each state a folder is written in, by the name it has after its platform. */
const STATES: Record<string, State> = {
  "01-fresh": { row: "1", route: { next: "intake", mode: "start" }, pause: null, reached: "none" },
  "02-form-served": { row: "2", route: { next: "intake", mode: "resume" }, pause: { stage: "intake", kind: "approval", id: "glance" }, reached: "none" },
  "03-not-approved": { row: "3", route: { next: "blocked", why: "intake_not_approved" }, pause: null, reached: "intake" },
  "03a-provision-pending": { row: "3a", route: { next: "intake", mode: "resume" }, pause: null, reached: "intake" },
  "03a-provision-failed": { row: "3a", route: { next: "intake", mode: "resume" }, pause: null, reached: "intake" },
  "04-walkthrough-wanted": { row: "4", route: { next: "blocked", why: "walkthrough_needed" }, pause: null, reached: "intake" },
  // AC-SR1.9: with the trace file there, row 4 doesn't match and row 5 decides.
  "04-walkthrough-done": { row: "5", route: { next: "author", mode: "start" }, pause: null, reached: "intake" },
  "05-intake-ready": { row: "5", route: { next: "author", mode: "start" }, pause: null, reached: "intake" },
  "06-ask-open": { row: "6", route: { next: "author", mode: "resume" }, pause: { stage: "author", kind: "ask", id: "ask-1" }, reached: "author" },
  // A review keeps no pause state, so the pause is named by its kind, as the Author stage names it today.
  "06-review-open": { row: "6", route: { next: "author", mode: "resume" }, pause: { stage: "author", kind: "review", id: "review" }, reached: "author" },
  "07-author-interrupted": { row: "7", route: { next: "blocked", why: "author_interrupted" }, pause: null, reached: "author" },
  "08-authored": { row: "8", route: { next: "replay", mode: "start" }, pause: null, reached: "author" },
  "09-author-failed": { row: "9", route: { next: "report", mode: "start" }, pause: null, reached: "author" },
  "09-replayed": { row: "9", route: { next: "report", mode: "start" }, pause: null, reached: "replay" },
  "10-reported": { row: "10", route: { next: "done" }, pause: null, reached: "report" },
  "10-failed-reported": { row: "10", route: { next: "done" }, pause: null, reached: "report" },
};

function state(key: string): State {
  const found = STATES[key];
  if (found === undefined) throw new Error(`no fixture state ${key}`);
  return found;
}

const PLATFORMS = ["ios", "android"] as const;

export const RUN_FIXTURES: readonly RunFixture[] = [
  ...PLATFORMS.flatMap((platform) => Object.keys(STATES).map((key) => ({ name: `${platform}-${key}`, platform, ...state(key), skillPath: false }))),
  { name: "skill-ios-intake-ready", platform: "ios", ...state("05-intake-ready"), skillPath: true },
  { name: "skill-ios-authored", platform: "ios", ...state("08-authored"), skillPath: true },
  { name: "skill-android-replayed", platform: "android", ...state("09-replayed"), skillPath: true },
];

/** The rows of DR-SR1, in the table's order. */
export const ROUTING_ROWS: readonly string[] = ["1", "2", "3", "3a", "4", "5", "6", "7", "8", "9", "10"];

export function fixtureDir(name: string): string {
  return path.join(RUN_FIXTURES_DIR, name);
}

/** A fixture by its name. */
export function runFixture(name: string): RunFixture {
  const found = RUN_FIXTURES.find((item) => item.name === name);
  if (found === undefined) throw new Error(`no run fixture ${name}`);
  return found;
}

/** A copy of a fixture folder inside `into`, under the fixture's own name, so the copy's run id is the fixture's. Returns the copy's path. */
export function copyFixture(name: string, into: string): string {
  const to = path.join(into, name);
  fs.cpSync(fixtureDir(name), to, { recursive: true });
  return to;
}
