import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test, { after } from "node:test";
import ts from "typescript";

import { ENGINE_NAMES, LOOP_NAMES } from "../src/wire/limits.js";
import { chaosRuns, type ChaosRun } from "./support/chaos.js";
import { APP_DIR } from "./support/scripted-run.js";
import { alive } from "./support/stand-in-helpers.js";
import { stageRows } from "./support/whole-run.js";

// Spec ldatm-stage-runner, AC-SR7.7 and DR-SR7 (task SR60): the harness of the chaos fixtures. An advance runs in a
// process of its own, `test/support/runner-child.js`, which ends itself at a named point. Three things are shown here:
//
// 1. A source rule: nothing under `src/` is a test hook. The points are in the test's own composition.
// 2. The harness ends a child at point 1 and reports how it ended and what it left.
// 3. With no point named, the test's composition is the app's: a whole run through it gives the golden file's rows,
//    for both engines. So what a chaos case shows about the child holds for the app's own command.

const runs = chaosRuns();
after(() => runs.dispose());

// ---------------------------------------------------------------------------------------------------------------
// 1. The source rule
// ---------------------------------------------------------------------------------------------------------------

const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src");

interface SourceText {
  /** The path from `src/`, with `/`. */
  file: string;
  text: string;
}

function readSources(): SourceText[] {
  const out: SourceText[] = [];
  const walk = (dir: string): void => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.name.endsWith(".ts")) out.push({ file: path.relative(SRC, full).split(path.sep).join("/"), text: fs.readFileSync(full, "utf8") });
    }
  };
  walk(SRC);
  return out.sort((a, b) => a.file.localeCompare(b.file));
}

/** The folders that hold the stage runner's own code (the plan's §3): the runner, the ports, the wire and its adapters. */
const RUNNER_FOLDERS: readonly string[] = ["runner/", "ports/", "wire/", "adapters/plain-loop/", "adapters/langgraph/", "adapters/checkpoint-file/", "adapters/events-file/", "adapters/helper-exec/"];

/**
 * Every use the runner's own code makes of Node's `process` object, by file. Closed: a use that is not here is a
 * finding. None of them ends this process, and none reads what a caller could set to change what the code does:
 * - `runner/lock.ts`: this process's id, signal 0 to ask whether another process is there, and the error stream.
 * - `runner/stop.ts`: listening for the stop signals, no longer listening, and this process's id.
 * - `adapters/checkpoint-file/files.ts`: this process's id, in the name of the temporary file of a write.
 * - `adapters/langgraph/tracing-off.ts`: the tracing variables are **set**. `env` is never read there.
 */
const PROCESS_USES: Readonly<Record<string, readonly string[]>> = {
  "runner/lock.ts": ["pid", "kill", "stderr"],
  "runner/stop.ts": ["on", "off", "pid"],
  "adapters/checkpoint-file/files.ts": ["pid"],
  "adapters/langgraph/tracing-off.ts": ["env="],
};

/** The files that are a command's entry and so end their process with its exit code, and nothing else under `src/` does. */
const ENTRY_FILES: readonly string[] = ["cli.ts", `adapters/${LOOP_NAMES[0]}/intake-cli.ts`, `adapters/${LOOP_NAMES[0]}/defer-probe.ts`];

/** The only two files under `src/` that send a signal, and to whom: a helper's process group, and signal 0 to a lock's owner. */
const SIGNAL_FILES: readonly string[] = ["exec.ts", "runner/lock.ts"];

/**
 * Names a test hook is known by. A name or a text under `src/` that holds one, outside a comment, is a finding: code
 * that asks whether it runs under a test, or that names a point at which to fail.
 */
const HOOK_WORDS = /chaos|fail_?point|fault_?inject|test_?hook|test_?only|for_?test|under_?test|kill_?at|die_?at|crash_?at|__test|node_env|node_test/i;

/**
 * The rule: no test hook under `src/`. A test hook is code that ends its own process at a point, or that does
 * something else when a test asks for it by a variable, an argument or a name. A port that the composition root is
 * handed (`StagePorts`, `RunnerParts`) is not one: it is the seam every caller uses, with the app's own part as its
 * default, and it is a parameter, not a question the code asks about where it runs.
 */
export function testHooks(files: readonly SourceText[]): string[] {
  const out: string[] = [];
  for (const source of files) {
    const sf = ts.createSourceFile(source.file, source.text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
    const ofRunner = RUNNER_FOLDERS.some((folder) => source.file.startsWith(folder));
    const visit = (node: ts.Node): void => {
      if (node.kind >= ts.SyntaxKind.FirstJSDocNode && node.kind <= ts.SyntaxKind.LastJSDocNode) return;
      if (ts.isPropertyAccessExpression(node) && ts.isIdentifier(node.expression) && node.expression.text === "process") {
        const member = node.name.text;
        const call = ts.isCallExpression(node.parent) && node.parent.expression === node ? node.parent : undefined;
        if (["exit", "abort", "reallyExit"].includes(member) && !(member === "exit" && ENTRY_FILES.includes(source.file))) out.push(`${source.file} ends its process: process.${member}`);
        if (member === "kill") {
          if (!SIGNAL_FILES.includes(source.file)) out.push(`${source.file} sends a signal: process.kill`);
          if (call?.arguments[0]?.getText(sf).includes("process.pid") === true) out.push(`${source.file} sends a signal to its own process`);
        }
        if (ofRunner) {
          // `process.env[name] = value` sets a variable; anything else of `env` reads one.
          const holder = node.parent;
          const assigned = member === "env" && ts.isElementAccessExpression(holder) && ts.isBinaryExpression(holder.parent) && holder.parent.operatorToken.kind === ts.SyntaxKind.EqualsToken && holder.parent.left === holder;
          const use = assigned ? "env=" : member;
          if (!(PROCESS_USES[source.file] ?? []).includes(use)) out.push(`${source.file} uses process.${member}, which is not in the list of the runner's uses`);
        }
      }
      if ((ts.isIdentifier(node) || ts.isStringLiteralLike(node) || ts.isTemplateHead(node) || ts.isTemplateMiddle(node) || ts.isTemplateTail(node)) && HOOK_WORDS.test(node.text)) {
        out.push(`${source.file} holds a test hook's name: ${node.text.slice(0, 40)}`);
      }
      ts.forEachChild(node, visit);
    };
    visit(sf);
  }
  return [...new Set(out)];
}

const madeUp = (file: string, text: string): SourceText => ({ file, text });

test("SR60 (AC-SR7.7): a source rule finds no test hook under src/: nothing ends its own process at a point, and the runner's code asks nothing of its environment", () => {
  const tree = readSources();
  assert.ok(tree.length > 60, "the rule read the source tree");
  for (const listed of [...Object.keys(PROCESS_USES), ...ENTRY_FILES, ...SIGNAL_FILES]) assert.ok(tree.some((one) => one.file === listed), `${listed} is a file of the tree`);
  assert.deepEqual(testHooks(tree), []);

  // The bad examples: each is the hook a chaos point would be, were it written into the runner.
  const bad: Array<[SourceText, string]> = [
    // A stage wrapper that dies when a variable asks.
    [madeUp("runner/with-contract.ts", 'export function f() { if (process.env.LDATM_DIE === "replay") process.exit(137); }'), "runner/with-contract.ts ends its process: process.exit"],
    [madeUp("runner/with-contract.ts", 'export function f() { return process.env.LDATM_DIE; }'), "runner/with-contract.ts uses process.env, which is not in the list of the runner's uses"],
    // The checkpoint store killing its own process in the middle of a write.
    [madeUp("adapters/checkpoint-file/files.ts", 'export function w() { process.kill(process.pid, "SIGKILL"); }'), "adapters/checkpoint-file/files.ts sends a signal to its own process"],
    [madeUp("adapters/checkpoint-file/files.ts", 'export function w() { process.kill(1, "SIGKILL"); }'), "adapters/checkpoint-file/files.ts sends a signal: process.kill"],
    // The lock's file, which may send signal 0, sending one to itself.
    [madeUp("runner/lock.ts", "export function w() { process.kill(process.pid, 9); }"), "runner/lock.ts sends a signal to its own process"],
    // An engine that aborts, and one that reads its command line.
    [madeUp("adapters/langgraph/engine.ts", "export function w() { process.abort(); }"), "adapters/langgraph/engine.ts ends its process: process.abort"],
    [madeUp("adapters/plain-loop/engine.ts", 'export const dying = process.argv.includes("--die");'), "adapters/plain-loop/engine.ts uses process.argv, which is not in the list of the runner's uses"],
    // The tracing switch reading a variable instead of setting one.
    [madeUp("adapters/langgraph/tracing-off.ts", "export const on = process.env.LANGSMITH_TRACING;"), "adapters/langgraph/tracing-off.ts uses process.env, which is not in the list of the runner's uses"],
    // A point by name, anywhere under src/: an option, a variable's name in a text, a field.
    [madeUp("runner/advance.ts", "export interface AdvanceParts { chaosPoint?: string }"), "runner/advance.ts holds a test hook's name: chaosPoint"],
    [madeUp("stages/made-up.ts", 'export const name = "LDATM_TEST_HOOK";'), "stages/made-up.ts holds a test hook's name: LDATM_TEST_HOOK"],
    [madeUp("cli.ts", 'export const quiet = globalThis.process?.env["NODE_ENV"] === "test";'), "cli.ts holds a test hook's name: NODE_ENV"],
    [madeUp("adapters/events-file/writer.ts", "export function append(row: unknown, failPoint?: number) { return [row, failPoint]; }"), "adapters/events-file/writer.ts holds a test hook's name: failPoint"],
    // A file that is no command's entry ending the process.
    [madeUp("stages/made-up.ts", "export function stop() { process.exit(1); }"), "stages/made-up.ts ends its process: process.exit"],
  ];
  for (const [file, finding] of bad) assert.ok(testHooks([file]).includes(finding), `${finding}; found: ${JSON.stringify(testHooks([file]))}`);

  // And what is no finding: the same words in a comment, the entry's own exit, and the two allowed signals.
  assert.deepEqual(testHooks([madeUp("runner/advance.ts", "// A chaos point is in the test's composition, never here: no failPoint.\nexport const one = 1;")]), []);
  assert.deepEqual(testHooks([madeUp("cli.ts", "process.exit(await main(process.argv.slice(2)));")]), []);
  assert.deepEqual(testHooks([madeUp("runner/lock.ts", "export const there = (pid: number) => process.kill(pid, 0);")]), []);
  assert.deepEqual(testHooks([madeUp("adapters/langgraph/tracing-off.ts", 'for (const name of ["A"]) process.env[name] = "false";')]), []);
});

// ---------------------------------------------------------------------------------------------------------------
// 2. The harness ends a child at point 1 and reports its exit
// ---------------------------------------------------------------------------------------------------------------

test("SR60 (AC-SR7.7, DR-SR7 point 1): the harness ends a child after the replay stage function returned, and reports its signal, its point and what it left", () => {
  const run = runs.of("plain");
  run.restore("answered");
  const died = run.child("resume", { chaos: { at: "returned", after: "replay" } });

  // How it ended: by the signal, at the point, with no ending printed and no exit code of its own.
  assert.equal(died.signal, "SIGKILL", died.stderr);
  assert.equal(died.code, null);
  assert.equal(died.stdout, "", "the process printed no ending");
  assert.ok(died.note !== null, "the process wrote its point before it died");
  assert.equal(died.note.where, "the replay stage function returned done");
  assert.equal(alive(died.note.pid), false, "the process is gone");

  // What it left. The replay ran, once: the device effect happened before the point.
  assert.deepEqual(run.effects(), { provision: 1, replay: 1 });
  // The stage function returned and no end row was written: the one gap AC-SR2.6 names.
  assert.deepEqual(run.openStarts(), ["replay 1"]);
  assert.equal(run.rows().at(-1)?.type, "stage_started");
  // Nothing was released: the lock is still there, and it names the process that died.
  const lock = JSON.parse(fs.readFileSync(run.lockFile, "utf8")) as { pid: number };
  assert.equal(lock.pid, died.note.pid);
  // The process did not report its own end, which a process that returns from its command does.
  assert.equal(run.children().some((child) => child.pid === died.note?.pid), false);
});

test("SR60: a child with a point it never reaches ends as the app's own command does, and the harness says no point was met", () => {
  const run = runs.of("plain");
  run.restore("answered");
  // The intake stage does not run again from this state, so its point is never met.
  const ran = run.child("resume", { chaos: { at: "returned", after: "intake" } });
  assert.equal(ran.signal, null);
  assert.equal(ran.code, 0, ran.stderr);
  assert.equal(ran.note, null);
  assert.equal((JSON.parse(ran.stdout) as { ending: string }).ending, "done");
  assert.equal(fs.existsSync(run.lockFile), false);
});

// ---------------------------------------------------------------------------------------------------------------
// 3. With no point, the test's composition is the app's
// ---------------------------------------------------------------------------------------------------------------

const GOLDEN_FILE = path.join(APP_DIR, "test", "fixtures", "runner-golden.jsonl");

/** A whole run with every advance in `runner-child.js` and no point named. */
function wholeRunThroughTheChild(run: ChaosRun): void {
  const ended = (command: "start" | "resume", what: string): Record<string, unknown> => {
    const ran = run.child(command, {});
    assert.equal(ran.signal, null, `${what}: ${ran.stderr}`);
    const result = JSON.parse(ran.stdout) as Record<string, unknown>;
    return { code: ran.code, ending: result.ending, pause: (result.pause as { id?: string } | undefined)?.id ?? null };
  };
  run.restore("fresh");
  assert.deepEqual(ended("start", "start"), { code: 5, ending: "paused", pause: "glance" });
  assert.deepEqual(ended("resume", "resume, nothing approved"), { code: 5, ending: "paused", pause: "glance" });
  run.personApproves();
  assert.deepEqual(ended("resume", "resume, approved"), { code: 5, ending: "paused", pause: "ask-0001" });
  assert.deepEqual(ended("resume", "resume, nothing answered"), { code: 5, ending: "paused", pause: "ask-0001" });
  run.personAnswers();
  assert.deepEqual(ended("resume", "resume, answered"), { code: 0, ending: "done", pause: null });
}

for (const engine of ENGINE_NAMES) {
  test(`SR60 (AC-SR9.5): with no point named, a whole run through the chaos child gives the golden file's rows and the app's own helper calls, engine ${engine}`, () => {
    const run = runs.of(engine);
    wholeRunThroughTheChild(run);
    const golden = fs.readFileSync(GOLDEN_FILE, "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as Record<string, unknown>);
    assert.deepEqual(stageRows(run.rows()), golden);
    // The same helper calls, in the same order, as the whole run through the app's command makes (`runner-e2e.test.ts`).
    assert.deepEqual(run.names("runner"), ["preflight", "start", "provision", "replay", "build", "schema_check"]);
    assert.deepEqual(run.names("author"), ["start-record", "observe", "ask-status", "ask-open", "ask-status", "ask-status", "resume", "start-record", "stamp", "finalize"]);
    assert.equal(fs.existsSync(run.lockFile), false);
    assert.equal(fs.existsSync(run.checkpointFolder), engine === "langgraph", "only the default engine keeps a checkpoint");
  });
}
