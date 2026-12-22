import { parseArgs } from "node:util";

import type { RunOptions, StartInput } from "./ports/run-commands.js";

/**
 * The Author command's arguments (plan ldatm-author-claude-adapter §2.1, task CA40): taken out of `runner.ts`
 * unchanged, so the composition root and the driver read one parser. It imports no vendor package.
 */

export interface AuthorArgs {
  runDir: string;
  subjectsRoot: string;
  model: string;
  /** Operator path. Absent on a live run. */
  fixtureSource?: string;
  /** Arm C: resume a run that paused on an ask, once a person's answer is bound to it. */
  resume?: boolean;
  /** ADR 0026: false (`--no-intake`) starts the author with no earlier-runs list and makes no intake call. */
  intake?: boolean;
  /** ADR 0028, rule 6: the loop `--loop` names. Absent means the composition root's default, `claude-sdk`. */
  loop?: string;
  /** ADR 0028, rule 12: the script the scripted loop plays. Only `--loop scripted` reads it. */
  script?: string;
  /** Spec ldatm-author-lean-loop, AC-LL1.6: the replay file the lean loop plays in place of an endpoint. Only `--loop lean` reads it. */
  replay?: string;
}

export function parseAuthorArgs(argv: string[]): AuthorArgs {
  const { values } = parseArgs({
    args: argv,
    options: {
      "run-dir": { type: "string" },
      "subjects-root": { type: "string" },
      model: { type: "string" },
      "fixture-source": { type: "string" },
      resume: { type: "boolean" },
      "no-intake": { type: "boolean" },
      loop: { type: "string" },
      script: { type: "string" },
      replay: { type: "string" },
    },
    strict: true,
  });
  const runDir = values["run-dir"];
  const subjectsRoot = values["subjects-root"];
  const model = values.model;
  if (typeof runDir !== "string" || typeof subjectsRoot !== "string" || typeof model !== "string") {
    throw new Error("usage: --run-dir <dir> --subjects-root <dir> --model <id> [--fixture-source <path> | --resume] [--no-intake] [--loop <name>] [--script <file>] [--replay <file>]");
  }
  const parsed: AuthorArgs = { runDir, subjectsRoot, model };
  if (values["no-intake"] === true) parsed.intake = false;
  if (typeof values.loop === "string") parsed.loop = values.loop;
  if (typeof values.script === "string") parsed.script = values.script;
  if (typeof values.replay === "string") parsed.replay = values.replay;
  const fixtureSource = values["fixture-source"];
  if (typeof fixtureSource === "string") parsed.fixtureSource = fixtureSource;
  if (values.resume === true) {
    // A fixture run has no device to rebuild, and its gate refuses a folder that already holds Author output.
    if (parsed.fixtureSource !== undefined) throw new Error("--resume does not take --fixture-source: a fixture run has no device to rebuild");
    parsed.resume = true;
  }
  return parsed;
}

/**
 * The stage runner's command line (spec ldatm-stage-runner, DR-SR8, AC-SR8.1 and AC-SR8.4; task SR54): what follows
 * the first argument `run`. Four commands, each with its own flags. `start` and `resume` take the Author command's
 * flags too, less `--run-dir` for `start` and `--resume` for both: the runner sets those itself. The two closed values
 * a helper is handed, the platform and the profile, are checked here. The engine's name is carried as written, and
 * the command seam checks it against its list (AC-SR12.1).
 */
export type RunArgs =
  | { command: "start"; test: string; platform: StartInput["platform"]; app?: string; env?: string; profile?: NonNullable<StartInput["profile"]>; options: RunOptionsAsWritten }
  | { command: "resume"; runDir: string; options: RunOptionsAsWritten }
  | { command: "stop"; runDir: string }
  | { command: "status"; runDir: string };

/** `RunOptions` as the command line holds them: the engine's name is not yet checked. */
export type RunOptionsAsWritten = Omit<RunOptions, "engine"> & { engine?: string };

export const RUN_COMMANDS = ["start", "resume", "stop", "status"] as const;
const PLATFORMS: ReadonlyArray<StartInput["platform"]> = ["ios", "android"];
const PROFILES: ReadonlyArray<NonNullable<StartInput["profile"]>> = ["single", "rehearsal"];

const RUN_USAGE =
  "usage: run start --test <file> --platform ios|android --subjects-root <dir> --model <id> [--app <path>] [--env <file>] [--profile single|rehearsal] [--engine <name>] [--wait <seconds>] [the Author flags]" +
  " | run resume --run-dir <dir> --subjects-root <dir> --model <id> [--engine <name>] [--wait <seconds>] [the Author flags]" +
  " | run stop --run-dir <dir> | run status --run-dir <dir>";

/** The flags `start` and `resume` share: the runner's two and the Author command's, less the ones the runner sets. */
const ADVANCE_FLAGS = {
  "subjects-root": { type: "string" },
  model: { type: "string" },
  engine: { type: "string" },
  wait: { type: "string" },
  loop: { type: "string" },
  "fixture-source": { type: "string" },
  "no-intake": { type: "boolean" },
  script: { type: "string" },
  replay: { type: "string" },
} as const;

/** Throws with a line that starts `run ` or `usage: run ` for arguments it can't take. */
export function parseRunArgs(argv: string[]): RunArgs {
  const [command, ...rest] = argv;
  const known = RUN_COMMANDS.find((one) => one === command);
  if (known === undefined) throw new Error(RUN_USAGE);
  const need = (value: unknown, flag: string): string => {
    if (typeof value !== "string" || value === "") throw new Error(`run ${known} needs ${flag}. ${RUN_USAGE}`);
    return value;
  };
  const parse = <T extends Record<string, { type: "string" | "boolean" }>>(options: T) => {
    try {
      return parseArgs({ args: rest, options, strict: true, allowPositionals: false }).values as Record<string, string | boolean | undefined>;
    } catch (err) {
      throw new Error(`run ${known}: ${err instanceof Error ? err.message : "arguments not understood"}`);
    }
  };
  if (known === "stop" || known === "status") return { command: known, runDir: need(parse({ "run-dir": { type: "string" } })["run-dir"], "--run-dir") };

  const values = known === "start" ? parse({ ...ADVANCE_FLAGS, test: { type: "string" }, platform: { type: "string" }, app: { type: "string" }, env: { type: "string" }, profile: { type: "string" } }) : parse({ ...ADVANCE_FLAGS, "run-dir": { type: "string" } });
  const author: RunOptions["author"] = { model: need(values.model, "--model") };
  if (typeof values.loop === "string") author.loop = values.loop;
  if (typeof values["fixture-source"] === "string") author.fixtureSource = values["fixture-source"];
  if (values["no-intake"] === true) author.intake = false;
  if (typeof values.script === "string") author.script = values.script;
  if (typeof values.replay === "string") author.replay = values.replay;
  const options: RunOptionsAsWritten = { subjectsRoot: need(values["subjects-root"], "--subjects-root"), author };
  if (typeof values.engine === "string") options.engine = values.engine;
  if (typeof values.wait === "string") {
    const seconds = values.wait.trim() === "" ? Number.NaN : Number(values.wait);
    if (!Number.isFinite(seconds) || seconds < 0) throw new Error(`run ${known}: --wait takes a number of seconds, 0 or more`);
    options.waitSeconds = seconds;
  }

  if (known === "resume") return { command: "resume", runDir: need(values["run-dir"], "--run-dir"), options };
  const test = need(values.test, "--test");
  const platform = PLATFORMS.find((one) => one === values.platform);
  if (platform === undefined) throw new Error(`run start needs --platform, one of: ${PLATFORMS.join(", ")}`);
  const start: Extract<RunArgs, { command: "start" }> = { command: "start", test, platform, options };
  if (typeof values.app === "string") start.app = values.app;
  if (typeof values.env === "string") start.env = values.env;
  if (values.profile !== undefined) {
    const profile = PROFILES.find((one) => one === values.profile);
    if (profile === undefined) throw new Error(`run start: --profile is one of: ${PROFILES.join(", ")}`);
    start.profile = profile;
  }
  return start;
}
