import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { after } from "node:test";
import { fileURLToPath } from "node:url";

import type { HookCallback, Options } from "@anthropic-ai/claude-agent-sdk";

import type { LoopRun } from "../../src/ports/stage.js";
import { PARITY_FILE as PARITY_PATH } from "../../src/wire/limits.js";
import type { QueryFn } from "../../src/adapters/claude-sdk/stream.js";
import type { AuthorArgs } from "../../src/args.js";
import { claudeRun, type RunPorts } from "../../src/cli.js";
import { defaultExecFile } from "../../src/exec.js";
import type { ExecFileFn } from "../../src/tools.js";

// The one entry the Claude-path tests call (plan ldatm-author-claude-adapter §1, wave 1). It has the runner's two
// signatures, so a test's assertions don't change when the driver behind it does (AC-CA1.2). Since wave 4 (task CA43)
// it calls the composition root's Claude path: the Claude adapter, the intake seam and the one driver.
//
// It also holds the parity recorder (AC-CA1.3, AC-CA9.2). For each run a test makes it keeps the run's ending, the
// files of AC-CA1.3, every helper call in order with its argv and stdin, the text each tool handler hands the model
// and each PreToolUse decision, with times, durations and temporary paths normalized. Runs are keyed by the test
// file and their order in it. With LDATM_PARITY=record it writes test/fixtures/claude-parity.json; otherwise it
// compares each run with that file, and at the end of the test file's process fails when a key of that file wasn't
// compared. Nothing here comes from a run folder: every run is a faked run in a temporary folder.

const APP_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const REPO_DIR = path.resolve(APP_DIR, "../..");
export const PARITY_FILE = path.join(APP_DIR, PARITY_PATH);
const RECORDING = process.env.LDATM_PARITY === "record";

/** The files of AC-CA1.3, read from the run folder after each run. */
export const PARITY_RUN_FILES = ["author-meta.json", "agent-session.json", "pause-state.json", "deferred-tool-use.json", "helper-calls.jsonl"] as const;

export interface ParityRun {
  key: string;
  file: string;
  order: number;
  entry: "runClaude" | "runClaudeEnded";
  ended: unknown;
  files: Record<string, unknown>;
  helpers: unknown[];
  tools: unknown[];
  gate: unknown[];
}

export interface ParityFile {
  about: string;
  runs: ParityRun[];
}

export async function runClaude(args: AuthorArgs, ports: RunPorts = {}): Promise<number> {
  return (await recorded("runClaude", args, ports)).exit;
}

export async function runClaudeEnded(args: AuthorArgs, ports: RunPorts = {}, admit?: () => Promise<boolean>): Promise<LoopRun> {
  return recorded("runClaudeEnded", args, ports, admit);
}

// ---- the recorder ----

/** The test file this process runs, as its source name: `dist/test/runner.test.js` gives `runner.test.ts`. */
function testFile(): string {
  return path.basename(process.argv[1] ?? "unknown.js").replace(/\.js$/, ".ts");
}

const FILE = testFile();
const made: ParityRun[] = [];
const compared = new Set<string>();

async function recorded(entry: ParityRun["entry"], args: AuthorArgs, ports: RunPorts, admit?: () => Promise<boolean>): Promise<LoopRun> {
  const open = { value: true };
  const helpers: unknown[] = [];
  const tools: unknown[] = [];
  const gate: unknown[] = [];
  const exec = ports.execFile ?? defaultExecFile;
  const execFile: ExecFileFn = async (file, argv, options) => {
    if (open.value) helpers.push({ file, args: [...argv], ...(options.input !== undefined ? { stdin: options.input } : {}) });
    return exec(file, argv, options);
  };
  const traced: RunPorts = { ...ports, execFile, ...(ports.query !== undefined ? { query: tracedQuery(ports.query, open, tools, gate) } : {}) };
  let ended: unknown;
  try {
    const ran = await claudeRun(args, traced).run(admit ?? (async () => true), new AbortController().signal);
    ended = ran;
    return ran;
  } catch (err) {
    ended = { threw: err instanceof Error ? err.message : String(err) };
    throw err;
  } finally {
    open.value = false;
    keep(entry, args.runDir, ended, helpers, tools, gate);
  }
}

/** The query with each tool handler and each PreToolUse callback traced while the run is open. */
function tracedQuery(query: QueryFn, open: { value: boolean }, tools: unknown[], gate: unknown[]): QueryFn {
  return (input) =>
    query({
      ...input,
      options: tracedOptions(input.options, open, gate),
      tools: input.tools.map((def) => ({
        ...def,
        handler: async (args: Record<string, unknown>, extra: unknown) => {
          const out = await def.handler(args, extra);
          if (open.value) {
            const content = out.content.map((block) => (block.type === "text" ? block.text : `[${block.type}]`));
            tools.push({ name: def.name, isError: out.isError === true, content });
          }
          return out;
        },
      })),
    });
}

function tracedOptions(options: Options, open: { value: boolean }, gate: unknown[]): Options {
  const matchers = options.hooks?.PreToolUse;
  if (matchers === undefined) return options;
  const wrap =
    (hook: HookCallback): HookCallback =>
    async (input, toolUseId, extra) => {
      const name = (input as { tool_name?: unknown }).tool_name;
      try {
        const output = await hook(input, toolUseId, extra);
        if (open.value) gate.push({ tool_name: name, output });
        return output;
      } catch (err) {
        if (open.value) gate.push({ tool_name: name, threw: err instanceof Error ? err.message : String(err) });
        throw err;
      }
    };
  return { ...options, hooks: { ...options.hooks, PreToolUse: matchers.map((matcher) => ({ ...matcher, hooks: matcher.hooks.map(wrap) })) } };
}

function readRunFile(runDir: string, name: string): unknown {
  const file = path.join(runDir, name);
  if (!fs.existsSync(file)) return null;
  const text = fs.readFileSync(file, "utf8");
  try {
    if (name.endsWith(".jsonl")) return text.split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as unknown);
    return JSON.parse(text) as unknown;
  } catch {
    // A file that doesn't parse is kept as its text, so a change in it still shows.
    return { unparsed: text };
  }
}

function keep(entry: ParityRun["entry"], runDir: string, ended: unknown, helpers: unknown[], tools: unknown[], gate: unknown[]): void {
  const order = made.length + 1;
  const files: Record<string, unknown> = {};
  for (const name of PARITY_RUN_FILES) files[name] = readRunFile(runDir, name);
  const paths = new Paths();
  const run: ParityRun = {
    key: `${FILE}#${order}`,
    file: FILE,
    order,
    entry,
    ended: normalize(ended, paths),
    files: normalize(files, paths) as Record<string, unknown>,
    helpers: normalize(helpers, paths) as unknown[],
    tools: normalize(tools, paths) as unknown[],
    gate: normalize(gate, paths) as unknown[],
  };
  made.push(run);
  if (RECORDING) return;
  const want = expected().get(run.key);
  compared.add(run.key);
  assert.ok(want !== undefined, `parity: ${run.key} is not in ${path.relative(APP_DIR, PARITY_FILE)}; a run was added or the file wasn't recorded`);
  assert.deepEqual(run, want, `parity: ${run.key} differs from ${path.relative(APP_DIR, PARITY_FILE)}`);
}

// ---- normalizing times, durations and temporary paths ----

const TIME = /\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?/g;
/** Numbers under these keys are durations: `active_s` and `duration_s` today. */
const DURATION_KEY = /(?:^|_)(?:s|ms)$/;

/**
 * The folders that stand for `<home>`: this machine's home, and the home named by the tracked `.ldatm/binding.toml`.
 * The binding holds its owner's absolute paths (the helpers' Python among them), so on any other machine (the CI
 * runner, a second Mac) those paths are not under `os.homedir()`, and the record must not depend on where it runs.
 * Longest first, so a home inside another is replaced before it.
 */
const HOMES = [...new Set([os.homedir(), bindingHome()].filter((home): home is string => home !== undefined && home.length > 1))]
  .sort((a, b) => b.length - a.length);

/** The home folder (`/Users/<name>` or `/home/<name>`) that the tracked binding's `subjects_root` lies under, if any. */
function bindingHome(): string | undefined {
  const file = path.join(REPO_DIR, ".ldatm/binding.toml");
  if (!fs.existsSync(file)) return undefined;
  const root = /^\s*subjects_root\s*=\s*"([^"]+)"/m.exec(fs.readFileSync(file, "utf8"))?.[1];
  return root === undefined ? undefined : /^\/(?:Users|home)\/[^/]+(?=\/|$)/.exec(root)?.[0];
}

/** Temporary folders, numbered in the order a run first names them, so two folders never collapse into one. */
class Paths {
  private readonly seen = new Map<string, string>();
  private readonly roots: string[];

  constructor() {
    const tmp = os.tmpdir();
    const real = fs.realpathSync(tmp);
    this.roots = [...new Set([real, tmp, "/private/tmp", "/tmp"])].sort((a, b) => b.length - a.length);
  }

  text(value: string): string {
    let out = value;
    for (const root of this.roots) {
      const at = new RegExp(`${escape(root)}/([^/"'\\s]+)`, "g");
      out = out.replace(at, (_whole, name: string) => this.name(`${root}/${name}`));
    }
    out = out.split(REPO_DIR).join("<repo>");
    for (const home of HOMES) out = out.split(home).join("<home>");
    return out.replace(TIME, "<time>");
  }

  private name(folder: string): string {
    const real = folder.startsWith("/private/") ? folder.slice("/private".length) : folder;
    const known = this.seen.get(real);
    if (known !== undefined) return known;
    const fresh = `<tmp${this.seen.size + 1}>`;
    this.seen.set(real, fresh);
    return fresh;
  }
}

function escape(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function normalize(value: unknown, paths: Paths, key = ""): unknown {
  if (typeof value === "string") return paths.text(value);
  if (typeof value === "number") return DURATION_KEY.test(key) ? "<n>" : value;
  if (Array.isArray(value)) return value.map((item) => normalize(item, paths));
  if (value !== null && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [name, item] of Object.entries(value)) out[name] = normalize(item, paths, name);
    return out;
  }
  return value;
}

// ---- the parity file ----

let cache: Map<string, ParityRun> | undefined;

function expected(): Map<string, ParityRun> {
  if (cache === undefined) {
    cache = new Map();
    if (fs.existsSync(PARITY_FILE)) {
      for (const run of readParity().runs) if (run.file === FILE) cache.set(run.key, run);
    }
  }
  return cache;
}

export function readParity(file = PARITY_FILE): ParityFile {
  return JSON.parse(fs.readFileSync(file, "utf8")) as ParityFile;
}

const ABOUT =
  "The parity record of plan ldatm-author-claude-adapter (AC-CA1.3). Written by test/support/claude-run.ts with LDATM_PARITY=record from faked runs in temporary folders; nothing here comes from a run folder. Re-recorded only on the owner's yes.";

/** Record mode: replace this test file's runs in the parity file, under a lock, since test files run in parallel. */
function write(): void {
  const lock = `${PARITY_FILE}.lock`;
  const wait = new Int32Array(new SharedArrayBuffer(4));
  for (let tries = 0; ; tries += 1) {
    try {
      fs.mkdirSync(lock);
      break;
    } catch (err) {
      if ((err as NodeJS.ErrnoException).code !== "EEXIST" || tries > 600) throw err;
      Atomics.wait(wait, 0, 0, 50);
    }
  }
  try {
    const kept = fs.existsSync(PARITY_FILE) ? readParity().runs.filter((run) => run.file !== FILE) : [];
    const runs = [...kept, ...made].sort((a, b) => (a.file === b.file ? a.order - b.order : a.file < b.file ? -1 : 1));
    fs.writeFileSync(PARITY_FILE, `${JSON.stringify({ about: ABOUT, runs } satisfies ParityFile, null, 1)}\n`);
  } finally {
    fs.rmdirSync(lock);
  }
}

after(() => {
  if (RECORDING) {
    write();
    return;
  }
  const missed = [...expected().keys()].filter((key) => !compared.has(key));
  assert.deepEqual(missed, [], `parity: runs of ${FILE} in the parity file that no test made`);
});
