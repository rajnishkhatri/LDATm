import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

import { repositoryRoot } from "../../binding.js";
import { runIntake } from "./intake-agent.js";
import { liveQuery } from "./stream.js";
import { transcriptSpend } from "./transcript-spend.js";

/**
 * The `intake-only` command (ADR 0026, validation suite Tier 1): run the intake agent on one test with no device
 * and no author, and write its report where `--out` says. It makes one model call when an earlier run exists.
 */
export interface IntakeOnlyArgs {
  test: string;
  runsDir: string;
  model: string;
  out: string;
  platform: string | null;
  appId: string | null;
  hideSameTest: boolean;
}

export function parseIntakeOnlyArgs(argv: string[]): IntakeOnlyArgs {
  const { values } = parseArgs({
    args: argv,
    options: {
      test: { type: "string" },
      "runs-dir": { type: "string" },
      model: { type: "string" },
      out: { type: "string" },
      platform: { type: "string" },
      "app-id": { type: "string" },
      "hide-same-test": { type: "boolean" },
    },
    strict: true,
  });
  const { test, model, out } = values;
  const runsDir = values["runs-dir"];
  if (typeof test !== "string" || typeof runsDir !== "string" || typeof model !== "string" || typeof out !== "string") {
    throw new Error("usage: --test <file> --runs-dir <dir> --model <id> --out <report.json> [--platform ios] [--app-id <id>] [--hide-same-test]");
  }
  return {
    test,
    runsDir,
    model,
    out,
    platform: values.platform ?? null,
    appId: values["app-id"] ?? null,
    hideSameTest: values["hide-same-test"] === true,
  };
}

/** A report is a run artifact: it never goes inside this repository, and it never replaces a file. */
export function outRefusal(out: string, repoRoot: string): string | null {
  const file = path.resolve(out);
  const rel = path.relative(path.resolve(repoRoot), file);
  if (rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel))) return `--out ${out} is inside the repository; write it under the subjects workspace`;
  if (!file.endsWith(".json")) return `--out ${out} must end in .json`;
  if (fs.existsSync(file)) return `--out ${out} already exists`;
  if (!fs.existsSync(path.dirname(file))) return `the folder of --out ${out} does not exist`;
  return null;
}

export async function intakeOnly(args: IntakeOnlyArgs, log: (line: string) => void = (line) => console.error(line)): Promise<number> {
  const refusal = outRefusal(args.out, repositoryRoot(path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..")));
  if (refusal !== null) {
    log(refusal);
    return 2;
  }
  const out = path.resolve(args.out);
  const report = await runIntake({
    // No run folder: a name no run uses, so every run in the folder is an earlier run.
    runDir: path.join(path.resolve(args.runsDir), "run-intake-only"),
    outFile: out,
    cwd: path.join(path.dirname(out), `intake-agent-${path.basename(out, ".json")}`),
    testPath: args.test,
    prose: fs.readFileSync(args.test, "utf8"),
    platform: args.platform,
    appId: args.appId,
    hideSameTest: args.hideSameTest,
    model: args.model,
    query: liveQuery,
    transcriptSpend,
    log,
  });
  log(`intake-only: ${report.outcome}${report.reason ? ` (${report.reason})` : ""}; ${report.candidates.length} candidates, ${report.dropped.length} dropped, ${report.earlier_answers.length} earlier answers, cost ${report.cost_usd.toFixed(2)} USD`);
  return report.outcome === "ready" ? 0 : 1;
}

function invokedDirectly(): boolean {
  const entry = process.argv[1];
  if (entry === undefined) return false;
  try {
    return fs.realpathSync(entry) === fs.realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
}

if (invokedDirectly()) {
  try {
    process.exit(await intakeOnly(parseIntakeOnlyArgs(process.argv.slice(2))));
  } catch (err) {
    console.error(err instanceof Error ? err.message : "intake-only failed");
    process.exit(2);
  }
}
