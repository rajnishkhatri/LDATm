import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { CLAUDE_LOOP_LABEL, CLAUDE_LOOP_NAME, claudeCard } from "./adapters/claude-sdk/card.js";
import { claudeIntake } from "./adapters/claude-sdk/intake.js";
import { claudeLoop } from "./adapters/claude-sdk/loop.js";
import type { QueryFn, TimerFn } from "./adapters/claude-sdk/stream.js";
import { EventsWriter } from "./adapters/events-file/writer.js";
import { httpClient } from "./adapters/lean/client.js";
import { LEAN_LABEL, leanLoop } from "./adapters/lean/loop.js";
import { PROFILES_FILE, isLoopbackHost, loadProfiles, type Profile } from "./adapters/lean/profiles.js";
import { REPLAY_PROFILE, parseReplay, replayFetch } from "./adapters/lean/replay.js";
import { fileStore } from "./adapters/lean/state.js";
import { SCRIPTED_LABEL, SCRIPTED_MODEL, parseScript, scriptedLoop, type Script } from "./adapters/scripted/loop.js";
import { argvPrefix, readBinding, repositoryRoot } from "./binding.js";
import { parseAuthorArgs, type AuthorArgs } from "./args.js";
import { defaultExecFile } from "./exec.js";
import { ASK_MATCHER, READ_TURN_CAP, TURN_CAP, spendCap } from "./adapters/claude-sdk/options.js";
import type { AdmittedRun } from "./ports/stage.js";
import { systemPrompt } from "./prompts.js";
import type { ExecFileFn } from "./tools.js";
import { runAuthorStage } from "./stages/author.js";
import { contractCheck, type ContractCheck } from "./stages/contract.js";
import { drive, portCard, type PauseRules } from "./stages/drive.js";
import type { RowBody, RunCard } from "./wire/events.js";
import { LOOP_NAMES } from "./wire/limits.js";

/** What a caller may hand the composition in place of the real thing: the tests' fakes. No key, device or model. */
export interface RunPorts {
  execFile?: ExecFileFn;
  allowlistPath?: string;
  appDir?: string;
  now?: () => number;
  query?: QueryFn;
  timer?: TimerFn;
  log?: (line: string) => void;
  /** The session's total cost when the query gave no result event. */
  transcriptSpend?: (sessionId: string, floor: number) => Promise<number | null>;
  /** The lean loop's request function: Node's own `fetch` unless a test hands a fake. */
  fetch?: typeof fetch;
  /** Where the lean loop's key is read from: the process's environment unless a test hands a map. */
  env?: Readonly<Record<string, string | undefined>>;
  /** The profile table the lean loop reads: the repository's `.ldatm/model-profiles.json` unless a test hands a file. */
  profilesPath?: string;
}

/** DR-CA3: the labels of the loops this root can build, so a pause names the loop that wrote it. */
const LOOP_LABELS: readonly string[] = [CLAUDE_LOOP_LABEL, SCRIPTED_LABEL, LEAN_LABEL];

/**
 * The Claude path (spec ldatm-author-claude-adapter, AC-CA1.1, AC-CA1.5; plan §4; task CA43): the Claude adapter, the
 * intake seam and the one driver, with today's caps, prompt and helpers. It returns the run the author stage admits and
 * the run's card. `rows` is where the driver writes its rows: the events writer, once the stage has opened it.
 */
export function claudeRun(args: AuthorArgs, ports: RunPorts = {}, rows: (row: RowBody) => void = () => {}): { run: AdmittedRun; card: () => RunCard } {
  const appDir = ports.appDir ?? appDirFromHere();
  const log = ports.log ?? ((line: string) => console.error(line));
  const sdk = {
    ...(ports.query !== undefined ? { query: ports.query } : {}),
    ...(ports.now !== undefined ? { now: ports.now } : {}),
    ...(ports.timer !== undefined ? { timer: ports.timer } : {}),
    ...(ports.transcriptSpend !== undefined ? { transcriptSpend: ports.transcriptSpend } : {}),
  };
  const pauses: PauseRules = { labels: LOOP_LABELS, unlabelled: true, recall: ASK_MATCHER, gated: true };
  return {
    // A throw here comes before `admit`, so the stage reads it as a refusal (exit 2), as the runner's did.
    run: async (admit, signal) => {
      const binding = readBinding(appDir);
      return drive({
        args,
        loop: claudeLoop(sdk),
        loopName: CLAUDE_LOOP_NAME,
        helpers: {
          execFile: ports.execFile ?? defaultExecFile,
          allowlistPath: ports.allowlistPath ?? path.join(repositoryRoot(appDir), ".ldatm", "subjects-allowlist.txt"),
          pythonCmd: binding.python_cmd,
          appiumPython: binding.appium_python,
          helpersDir: binding.helpers_dir,
        },
        caps: { turns: TURN_CAP, readTurns: READ_TURN_CAP, spendCap },
        rows,
        systemPrompt: systemPrompt(),
        ...(args.intake !== false ? { intake: claudeIntake({ ...sdk, log }) } : {}),
        pauses,
        callsModel: true,
        log,
        ...(ports.now !== undefined ? { now: ports.now } : {}),
      })(admit, signal);
    },
    card: () => claudeCard(args, appDir),
  };
}

/**
 * The composition root (ADR 0028, rule 6): the only file under `src/` that may import from `src/adapters/`. It reads
 * the arguments, picks the loop by `--loop`, builds the events writer and the loop's run, and runs the author stage.
 * Every refusal before a run exits 2. It hands the lean loop Node's own `fetch` and never calls it (FF-30.3).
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
  // AC-LL1.6: only the lean loop plays a replay file.
  if (args.replay !== undefined && loop !== "lean") return refuse(log, `--replay goes with --loop lean, not --loop ${loop}`);
  if (loop === "scripted") return scripted(args, ports, stagePorts, log);
  if (loop === "lean") return lean(args, ports, stagePorts, log);
  const runDir = args.runDir;
  // The driver's own rows (tools, model turns) go to the run's events file, once the stage has opened it: the owner's
  // answer of 2026-12-20, "wire AP52's rows".
  let events: EventsWriter | undefined;
  const claude = claudeRun(args, { ...ports, log }, (row) => events?.write(row));
  const stage = await runAuthorStage({ runId: path.basename(path.resolve(runDir)), runDir }, new AbortController().signal, {
    openEvents: (run) => (events = new EventsWriter({ runDir: run.runDir, runId: run.runId, stage: "author" })),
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
      pauses: { labels: LOOP_LABELS, unlabelled: false },
      log,
      ...(ports.now !== undefined ? { now: ports.now } : {}),
    }),
    mode: "start",
    check: stagePorts.check ?? helpersCheck(ports.appDir),
    ledger: path.join(args.subjectsRoot, "ledger", "authored.jsonl"),
  });
  return stage.exit;
}

/**
 * What a lean run calls its model through, once its start is accepted: the profile row `--model` selected and the
 * request function. A replayed run has the built-in row `replay` and the replay stand-in, and calls no model.
 */
export interface LeanStart {
  profile: Profile;
  fetch: typeof fetch;
  /** The run calls a model. False for a replayed run. */
  live: boolean;
}

/**
 * Whether `--loop lean` may start (spec ldatm-author-lean-loop, AC-LL1.1 to AC-LL1.6, DR-LL6; plan §3.5): the start,
 * or the line that refuses it. Every refusal here comes before any process is spawned and exits 2. No client is built
 * here, so a refused start can call no address (FF-30.8). A refusal names a row, a field or a variable, never a value.
 */
function leanStart(args: AuthorArgs, ports: RunPorts, appDir: string): LeanStart | { refused: string } {
  const refused = (line: string): { refused: string } => ({ refused: line });
  if (args.script !== undefined) return refused("--loop lean does not take --script: a script is the scripted loop's");
  if (args.replay !== undefined) {
    // AC-LL1.6: a replayed run never reaches a device, never resumes from the command line, and its model is `replay`,
    // so it can't be counted as a real model's (`CQ-LL11`).
    if (args.resume === true) return refused("--replay does not take --resume: a replayed run resumes only inside the tests");
    if (args.fixtureSource === undefined) return refused("--replay needs --fixture-source: a replayed run never runs on a device");
    if (args.model !== REPLAY_PROFILE.name) return refused(`--replay takes --model ${REPLAY_PROFILE.name}, not ${args.model}`);
    const file = underRoot(args.replay, args.subjectsRoot);
    if ("error" in file) return refused(`--replay: ${file.error}`);
    let text: string;
    try {
      text = fs.readFileSync(file.real, "utf8");
    } catch (err) {
      return refused(`--replay: can't be read (${(err as NodeJS.ErrnoException).code ?? "read failed"})`);
    }
    const replay = parseReplay(text);
    if (!replay.ok) return refused(`--replay: ${replay.problem}`);
    return { profile: REPLAY_PROFILE, fetch: replayFetch(replay.replies), live: false };
  }
  let table: string;
  try {
    table = ports.profilesPath ?? path.join(repositoryRoot(appDir), PROFILES_FILE);
  } catch (err) {
    return refused(`the profile table: ${err instanceof Error ? err.message : "not found"}`);
  }
  // AC-LL1.2: one bad row refuses the whole table, whichever row `--model` names.
  const read = loadProfiles(table);
  if (!read.ok) return refused(`${table}: ${read.problem}`);
  const profile = read.profiles.find((row) => row.name === args.model);
  if (profile === undefined) return refused(`--model ${args.model}: no row of ${table} has that name`);
  const key = profile.key_env === undefined ? undefined : (ports.env ?? process.env)[profile.key_env];
  // AC-LL1.3. The key is read again when a request is built; here only whether it is there.
  if (profile.key_env !== undefined && (key === undefined || key === "")) return refused(`--model ${args.model}: the environment variable ${profile.key_env} is unset or empty`);
  // AC-LL1.4, `CQ-LL5`: a row runs on fixtures only unless it says otherwise. A resume is told so in its own words:
  // `--resume` doesn't take `--fixture-source`, so the advice a start gets would be refused next.
  if (args.fixtureSource === undefined && profile.device_runs !== true) {
    const only = `--model ${args.model}: the row runs on fixtures only (its device_runs is not true)`;
    return refused(args.resume === true ? `${only}, and --resume continues a device run: a fixture run is not resumed from the command line` : `${only}; give --fixture-source`);
  }
  // AC-LL1.5, `CQ-LL12`: what the model reads goes to the row's host, so a host off this machine needs the owner's date.
  if (!isLoopbackHost(new URL(profile.base_url).hostname) && profile.data_terms_accepted === undefined) {
    return refused(`--model ${args.model}: the row's host is not on this machine, and the row has no data_terms_accepted date`);
  }
  return { profile, fetch: ports.fetch ?? fetch, live: true };
}

/**
 * The lean path (spec ldatm-author-lean-loop, AC-LL1.7, AC-LL1.8; plan §3.5): the lean adapter over the HTTP client,
 * a file state store on the run folder, and the one driver, with the Claude path's caps and system prompt and no
 * intake agent. A pause written under any known loop label is read, and the paused call is recalled as `ask`. It
 * returns the run the author stage admits and the run's card, as `claudeRun` does.
 */
export function leanRun(args: AuthorArgs, start: LeanStart, ports: RunPorts = {}, rows: (row: RowBody) => void = () => {}): { run: AdmittedRun; card: () => RunCard } {
  const appDir = ports.appDir ?? appDirFromHere();
  const log = ports.log ?? ((line: string) => console.error(line));
  const now = ports.now ?? Date.now;
  const caps = { turns: TURN_CAP, readTurns: READ_TURN_CAP, spendCap };
  return {
    run: async (admit, signal) => {
      let binding;
      try {
        binding = readBinding(appDir);
      } catch (err) {
        // Before `admit`, so the stage reads the throw as a refusal (exit 2).
        log(`the helpers' binding: ${err instanceof Error ? err.message : "unreadable"}`);
        throw err;
      }
      // The loop's clock is the client's: the deadline it hands the client is a time on it.
      const client = httpClient(start.profile, { fetch: start.fetch, env: ports.env ?? process.env, now, sleep: abortableSleep });
      return drive({
        args,
        loop: leanLoop({ client, prices: start.profile, store: fileStore(args.runDir), now }),
        loopName: "lean",
        helpers: {
          execFile: ports.execFile ?? defaultExecFile,
          allowlistPath: ports.allowlistPath ?? path.join(repositoryRoot(appDir), ".ldatm", "subjects-allowlist.txt"),
          pythonCmd: binding.python_cmd,
          appiumPython: binding.appium_python,
          helpersDir: binding.helpers_dir,
        },
        caps,
        rows,
        systemPrompt: systemPrompt(),
        pauses: { labels: LOOP_LABELS, unlabelled: false, recall: "ask" },
        callsModel: start.live,
        log,
        ...(ports.now !== undefined ? { now: ports.now } : {}),
      })(admit, signal);
    },
    card: () => portCard({ runDir: args.runDir, fixture: args.fixtureSource !== undefined, label: LEAN_LABEL, loopName: "lean", model: args.model, appDir, caps }),
  };
}

/** `--loop lean`: the start's refusals, then the lean run through the author stage. */
async function lean(args: AuthorArgs, ports: RunPorts, stagePorts: { check?: ContractCheck }, log: (line: string) => void): Promise<number> {
  const start = leanStart(args, ports, ports.appDir ?? appDirFromHere());
  if ("refused" in start) return refuse(log, start.refused);
  let writer: EventsWriter | undefined;
  const built = leanRun(args, start, { ...ports, log }, (row) => writer?.write(row));
  const stage = await runAuthorStage({ runId: path.basename(path.resolve(args.runDir)), runDir: args.runDir }, new AbortController().signal, {
    openEvents: (run) => (writer = new EventsWriter({ runDir: run.runDir, runId: run.runId, stage: "author" })),
    card: built.card,
    run: built.run,
    mode: args.resume === true ? "resume" : "start",
    check: stagePorts.check ?? helpersCheck(ports.appDir),
    ledger: path.join(args.subjectsRoot, "ledger", "authored.jsonl"),
  });
  return stage.exit;
}

/**
 * The wait the lean loop's HTTP client is handed (wave 2, choice 20: the lean folder holds no real sleep). It ends at
 * its time, or at once when its signal aborts, and then leaves no timer behind to keep the process alive.
 */
export function abortableSleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (signal.aborted) {
      resolve();
      return;
    }
    const done = (): void => {
      clearTimeout(handle);
      signal.removeEventListener("abort", done);
      resolve();
    };
    const handle = setTimeout(done, ms);
    signal.addEventListener("abort", done, { once: true });
  });
}

function refuse(log: (line: string) => void, line: string): number {
  log(line);
  return 2;
}

/** The script, read from under the subjects root by its real path, or why it can't be used. */
function readScript(file: string, subjectsRoot: string): Script | { error: string } {
  const found = underRoot(file, subjectsRoot);
  if ("error" in found) return found;
  let raw: unknown;
  try {
    raw = JSON.parse(fs.readFileSync(found.real, "utf8"));
  } catch (err) {
    return { error: `not JSON (${err instanceof Error ? err.message : "read failed"})` };
  }
  return parseScript(raw);
}

/** An operator's file by its real path, which must be under the subjects root, or why it can't be used. */
function underRoot(file: string, subjectsRoot: string): { real: string } | { error: string } {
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
  return { real };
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
