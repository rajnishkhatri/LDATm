import { parseArgs } from "node:util";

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
