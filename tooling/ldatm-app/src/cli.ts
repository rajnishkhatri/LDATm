import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { legacyRun } from "./adapters/claude-sdk/legacy-run.js";
import { EventsWriter } from "./adapters/events-file/writer.js";
import { SCRIPTED_LABEL, SCRIPTED_MODEL, parseScript, scriptedLoop, type Script } from "./adapters/scripted/loop.js";
import { argvPrefix, readBinding, repositoryRoot } from "./binding.js";
import { READ_TURN_CAP, TURN_CAP, spendCap } from "./options.js";
import { defaultExecFile, parseAuthorArgs, type AuthorArgs, type RunPorts } from "./runner.js";
import { runAuthorStage } from "./stages/author.js";
import { contractCheck, type ContractCheck } from "./stages/contract.js";
import { drive, portCard } from "./stages/drive.js";
import { LOOP_NAMES } from "./wire/limits.js";

/**
 * The composition root (ADR 0028, rule 6): the only file under `src/` that may import from `src/adapters/`. It reads
 * the arguments, picks the loop by `--loop`, builds the events writer and the loop's run, and runs the author stage.
 * Every refusal before a run exits 2.
 */
export async function main(argv: string[], ports: RunPorts = {}, stagePorts: { check?: ContractCheck } = {}): Promise<number> {
  const log = ports.log ?? ((line: string) => console.error(line));
  let args;
  try {
    args = parseAuthorArgs(argv);
  } catch (err) {
    log(err instanceof Error ? err.message : "usage error");
    return 2;
  }
  // AC-AP4.3: an unknown loop is refused before any process is spawned.
  const loop = args.loop ?? LOOP_NAMES[0];
  if (loop === undefined || !LOOP_NAMES.includes(loop)) {
    log(`--loop ${String(args.loop)}: no such loop; the loops are ${LOOP_NAMES.join(", ")}`);
    return 2;
  }
  if (loop === "scripted") return scripted(args, ports, stagePorts, log);
  const runDir = args.runDir;
  const claude = legacyRun(args, {
    ...ports,
    log,
  });
  const stage = await runAuthorStage({ runId: path.basename(path.resolve(runDir)), runDir }, new AbortController().signal, {
    openEvents: (run) => new EventsWriter({ runDir: run.runDir, runId: run.runId, stage: "author" }),
    card: claude.card,
    run: async (admit, signal) => {
      try {
        return await claude.run(admit, signal);
      } catch (err) {
        // The stage reads the throw: before `admit` it is a refusal (exit 2), after it a runner fault (exit 1).
        log(err instanceof Error ? err.message : "runner failed");
        throw err;
      }
    },
    mode: args.resume === true ? "resume" : "start",
    check: stagePorts.check ?? helpersCheck(ports.appDir),
    ledger: path.join(args.subjectsRoot, "ledger", "authored.jsonl"),
  });
  return stage.exit;
}

/**
 * `--loop scripted` (ADR 0028, rule 12; AC-AP7.2; the approved policy of 2026-12-19). It runs only on a fixture run,
 * so it can reach no device; it never resumes from the command line; and its model is `scripted`, so its runs can't be
 * counted as a real model's. The script is the operator's own file, read from under the subjects root. Every refusal
 * here comes before any process is spawned, and exits 2.
 */
async function scripted(args: AuthorArgs, ports: RunPorts, stagePorts: { check?: ContractCheck }, log: (line: string) => void): Promise<number> {
  if (args.model !== SCRIPTED_MODEL) return refuse(log, `--loop scripted takes --model ${SCRIPTED_MODEL}, not ${args.model}`);
  if (args.resume === true) return refuse(log, "--loop scripted does not take --resume: a scripted run resumes only inside the tests");
  if (args.fixtureSource === undefined) return refuse(log, "--loop scripted needs --fixture-source: it never runs on a device");
  if (args.script === undefined) return refuse(log, "--loop scripted needs --script <file>");
  const script = readScript(args.script, args.subjectsRoot);
  if ("error" in script) return refuse(log, `--script: ${script.error}`);
  const appDir = ports.appDir ?? appDirFromHere();
  let binding;
  try {
    binding = readBinding(appDir);
  } catch (err) {
    return refuse(log, `the helpers' binding: ${err instanceof Error ? err.message : "unreadable"}`);
  }
  const runDir = args.runDir;
  const loop = scriptedLoop(script);
  let writer: EventsWriter | undefined;
  const caps = { turns: TURN_CAP, readTurns: READ_TURN_CAP, spendCap };
  const stage = await runAuthorStage({ runId: path.basename(path.resolve(runDir)), runDir }, new AbortController().signal, {
    openEvents: (run) => (writer = new EventsWriter({ runDir: run.runDir, runId: run.runId, stage: "author" })),
    card: () => portCard({ runDir, fixture: true, label: SCRIPTED_LABEL, loopName: "scripted", model: args.model, appDir, caps }),
    run: drive({
      args,
      loop,
      loopName: "scripted",
      helpers: {
        execFile: ports.execFile ?? defaultExecFile,
        allowlistPath: ports.allowlistPath ?? path.join(repositoryRoot(appDir), ".ldatm", "subjects-allowlist.txt"),
        pythonCmd: binding.python_cmd,
        appiumPython: binding.appium_python,
        helpersDir: binding.helpers_dir,
      },
      caps,
      rows: (row) => writer?.write(row),
      log,
      ...(ports.now !== undefined ? { now: ports.now } : {}),
    }),
    mode: "start",
    check: stagePorts.check ?? helpersCheck(ports.appDir),
    ledger: path.join(args.subjectsRoot, "ledger", "authored.jsonl"),
  });
  return stage.exit;
}

function refuse(log: (line: string) => void, line: string): number {
  log(line);
  return 2;
}

/** The script, read from under the subjects root by its real path, or why it can't be used. */
function readScript(file: string, subjectsRoot: string): Script | { error: string } {
  let real: string;
  let root: string;
  try {
    real = fs.realpathSync(file);
    root = fs.realpathSync(subjectsRoot);
  } catch (err) {
    return { error: `can't be found (${(err as NodeJS.ErrnoException).code ?? "realpath failed"})` };
  }
  const rel = path.relative(root, real);
  if (rel === "" || rel === ".." || rel.startsWith(`..${path.sep}`) || path.isAbsolute(rel)) return { error: "the file is outside the subjects root" };
  let raw: unknown;
  try {
    raw = JSON.parse(fs.readFileSync(real, "utf8"));
  } catch (err) {
    return { error: `not JSON (${err instanceof Error ? err.message : "read failed"})` };
  }
  return parseScript(raw);
}

/** The app's folder, from `dist/src/cli.js`. */
function appDirFromHere(): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
}

/**
 * The contract checker from the helpers' binding (ADR 0029). A binding that can't be read gives an unavailable check,
 * which the stage turns into `check_unavailable`.
 */
function helpersCheck(appDir: string | undefined): ContractCheck {
  return async (request) => {
    let check: ContractCheck;
    try {
      const binding = appDir === undefined ? readBinding() : readBinding(appDir);
      check = contractCheck({ python: argvPrefix(binding.python_cmd), helpersDir: binding.helpers_dir });
    } catch (err) {
      return { kind: "unavailable", why: `the helpers' binding: ${err instanceof Error ? err.message : "unreadable"}` };
    }
    return check(request);
  };
}

/** Compare real paths: node runs a symlinked entry from its real path, and argv[1] keeps the link. */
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
  process.exit(await main(process.argv.slice(2)));
}
