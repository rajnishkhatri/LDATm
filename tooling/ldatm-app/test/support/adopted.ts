import fs from "node:fs";
import path from "node:path";

import { EVENTS_FILE } from "../../src/wire/events.js";
import { CHECKPOINT_FOLDER } from "../../src/wire/limits.js";
import { fixtureDir } from "./run-fixtures.js";
import { WholeRun, approvedHash, type CountedCall, type Ran } from "./whole-run.js";

/**
 * Adopted runs, for task SR63 (spec ldatm-stage-runner, AC-SR6.1 to AC-SR6.5): a run folder the runner did not start,
 * resumed by the app's own `run resume` in a process of its own. The folders are copies of the hand-written fixture
 * folders of task SR14, put under a made-up subjects root in a temporary folder. Nothing here reads the subjects
 * workspace, and no folder here came from a run.
 *
 * One thing is changed in a copy, and said here because it is not the fixture's own text: the intake names its prose
 * file and its app by absolute path, and the fixture's paths are made-up ones that are nowhere on disk. The Author's
 * gate reads both, so a copy's intake names the prose and the app of this subjects root, and its approval hash is
 * written again over the changed intake, as `WholeRun.personApproves` does for the whole run.
 */
export class AdoptedRuns extends WholeRun {
  /** A copy of a fixture folder under this subjects root's runs folder, under the fixture's own name. Returns its path. */
  adopt(fixture: string): string {
    const to = path.join(this.runsDir, fixture);
    fs.cpSync(fixtureDir(fixture), to, { recursive: true });
    const intakeFile = path.join(to, "intake.json");
    if (fs.existsSync(intakeFile)) {
      const intake = JSON.parse(fs.readFileSync(intakeFile, "utf8")) as Record<string, unknown>;
      intake.test_source = { ...(intake.test_source as Record<string, unknown>), path: this.prose };
      intake.target = { ...(intake.target as Record<string, unknown>), app_path: this.app };
      fs.writeFileSync(intakeFile, `${JSON.stringify(intake, null, 2)}\n`);
      if (fs.existsSync(path.join(to, "intake-approved.sha256"))) fs.writeFileSync(path.join(to, "intake-approved.sha256"), `${approvedHash(intake)}\n`);
    }
    return to;
  }

  private advanceFlags(engine: string | undefined): string[] {
    return ["--subjects-root", this.subjects, "--model", "scripted", "--loop", "scripted", ...(engine !== undefined ? ["--engine", engine] : [])];
  }

  /** `run resume` on a folder, under the engine named, or under this object's own. */
  resumeAt(runDir: string, engine: string | undefined = this.engine): Ran {
    return this.command(["run", "resume", "--run-dir", runDir, ...this.advanceFlags(engine)]);
  }

  /** `run start`, under the engine named. */
  startUnder(engine: string): Ran {
    return this.command(["run", "start", "--test", this.prose, "--platform", "ios", "--app", this.app, ...this.advanceFlags(engine)]);
  }

  statusAt(runDir: string): Ran {
    return this.command(["run", "status", "--run-dir", runDir]);
  }

  /** The person answers an ask of a folder through its form. */
  answersAt(runDir: string, id = "ask-0001"): void {
    fs.writeFileSync(path.join(runDir, "asks", `${id}.answer.json`), `${JSON.stringify({ id, choice: "made-up" })}\n`);
  }

  rowsAt(runDir: string): Array<Record<string, unknown>> {
    const file = path.join(runDir, EVENTS_FILE);
    if (!fs.existsSync(file)) return [];
    return fs.readFileSync(file, "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as Record<string, unknown>);
  }

  /** The calls made since a count of them, by side. */
  since(count: number, side: CountedCall["side"]): string[] {
    return this.calls().slice(count).filter((call) => call.side === side && !(side === "author" && call.name === "schema_check")).map((call) => call.name);
  }
}

/** Every file under a run folder with its text, and every folder, sorted: what a test compares before and after. */
export function tree(runDir: string): Map<string, string> {
  const out = new Map<string, string>();
  const walk = (dir: string): void => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(dir, entry.name);
      const name = path.relative(runDir, full).split(path.sep).join("/");
      if (entry.isDirectory()) {
        out.set(`${name}/`, "folder");
        walk(full);
      } else out.set(name, fs.readFileSync(full, "utf8"));
    }
  };
  walk(runDir);
  return out;
}

/** The names at the top of a run folder that are in `after` and not in `before`. */
export function newTopNames(before: Map<string, string>, after: Map<string, string>): string[] {
  const top = (names: Iterable<string>): Set<string> => new Set([...names].map((name) => name.split("/")[0] ?? name));
  const had = top(before.keys());
  return [...top(after.keys())].filter((name) => !had.has(name)).sort();
}

/** The runner's own two names in a run folder (AC-SR6.3, AC-SR6.5): its rows, and its engine's checkpoint. */
export const RUNNER_OWN: readonly string[] = [EVENTS_FILE, CHECKPOINT_FOLDER];
