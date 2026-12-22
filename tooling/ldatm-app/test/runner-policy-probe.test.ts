import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import ts from "typescript";

import { SCRIPTED_LABEL } from "../src/adapters/scripted/loop.js";
import type { Route } from "../src/ports/engine.js";
import { runCommands } from "../src/runner/commands.js";
import { REGISTERED_TOOL_NAMES } from "../src/tools.js";
import { ENGINE_NAMES, LOOP_NAMES, VENDOR_PACKAGES } from "../src/wire/limits.js";
import { AdoptedRuns } from "./support/adopted.js";
import { CommandsBench, OPTIONS, ROUTING } from "./support/commands-bench.js";
import { RUN_FIXTURES } from "./support/run-fixtures.js";
import { APP_DIR } from "./support/scripted-run.js";
import { PROCESS_TEST_MS } from "./support/stand-in-helpers.js";

// The permission policy's offline probe (docs/sdd/plans/ldatm-stage-runner.permission-policy.md, rows 1 and 3; spec
// ldatm-stage-runner, AC-SR11.2 and AC-SR1.8; task SR65). Three cases, each a rule that is shown its bad example:
//
// 1. The card's tool list is the loop's own. The runner writes no card and has no tool list.
// 2. The Author stage isn't started in a folder with no approval file.
// 3. The runner's own code holds no SDK option.
//
// No model is called and no key is read. What the probe knows of the SDK it reads from the installed package's own
// type file at test time (the first of the app's `VENDOR_PACKAGES`, its `sdk.d.ts`, the type `Options`), not from
// memory: an SDK that adds an option adds it to the rule. The package and its adapter's folder are named through the
// app's own lists, so this file names no vendor.

// ---------------------------------------------------------------------------------------------------------------
// 1. The card's tool list is the loop's own
// ---------------------------------------------------------------------------------------------------------------

type Row = Record<string, unknown>;

/**
 * What must hold of a run's rows for policy row 3: one card, written by the Author stage, whose tool list is the
 * loop's own; and no other row with a tool list. The findings, none when all hold.
 */
export function cardFindings(rows: readonly Row[], loopTools: readonly string[], loopLabel: string): string[] {
  const out: string[] = [];
  const cards = rows.filter((row) => row.type === "run_card");
  if (cards.length !== 1) out.push(`${cards.length} card rows, not one`);
  for (const card of cards) {
    if (card.stage !== "author") out.push(`a card row of the ${String(card.stage)} stage`);
    if (card.agent !== loopLabel) out.push(`a card row by ${String(card.agent)}, not the loop's own label ${loopLabel}`);
    if (JSON.stringify(card.tools_allowed) !== JSON.stringify(loopTools)) out.push(`the card's tool list is ${JSON.stringify(card.tools_allowed)}, not the loop's own`);
  }
  for (const row of rows) if (row.type !== "run_card" && "tools_allowed" in row) out.push(`a ${String(row.type)} row with a tool list`);
  return out;
}

/** A card row with the times and the order number set aside, and the approval hash, which is the folder's own. */
function cardOf(rows: readonly Row[]): Row {
  const card = rows.find((row) => row.type === "run_card");
  assert.ok(card !== undefined, "the run has a card row");
  const { seq: _seq, at: _at, run_id: _run, intake: _intake, ...rest } = card;
  return rest;
}

test("SR65 (policy row 3, AC-SR11.2): the card of a run the runner drives is the Author loop's own card, with the loop's own tool list, for both engines; the runner writes no card and no tool list", () => {
  const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => ["PATH", "HOME", "TMPDIR", "LANG", "LC_ALL"].includes(name)));
  const authorChild = path.join(path.dirname(fileURLToPath(import.meta.url)), "support", "author-child.js");

  // The Author stage with no runner around it, on a folder that is ready for it: the card the loop itself writes.
  const alone = new AdoptedRuns();
  let own: Row;
  try {
    const dir = alone.adopt("ios-05-intake-ready");
    const ran = spawnSync(process.execPath, [authorChild, alone.bench, alone.subjects, dir, "start"], { env, encoding: "utf8", timeout: PROCESS_TEST_MS });
    assert.equal(ran.status, 5, `the Author stage alone ends at its ask: ${ran.stdout} ${ran.stderr}`);
    assert.deepEqual(cardFindings(alone.rowsAt(dir), REGISTERED_TOOL_NAMES, SCRIPTED_LABEL), []);
    own = cardOf(alone.rowsAt(dir));
  } finally {
    alone.dispose();
  }
  assert.deepEqual(own.tools_allowed, [...REGISTERED_TOOL_NAMES]);

  for (const engine of ENGINE_NAMES) {
    const run = new AdoptedRuns(engine);
    try {
      // The same folder, driven by the app's own `run resume`, to the run's end.
      const dir = run.adopt("ios-05-intake-ready");
      assert.equal(run.resumeAt(dir).code, 5);
      run.answersAt(dir);
      assert.equal(run.resumeAt(dir).code, 0);
      const rows = run.rowsAt(dir);
      assert.deepEqual(cardFindings(rows, REGISTERED_TOOL_NAMES, SCRIPTED_LABEL), [], engine);
      // Field for field the card the loop writes with no runner: the runner added nothing to it and changed nothing.
      assert.deepEqual(cardOf(rows), own, engine);
      // The rows the runner itself wrote, the replay's and the report's, name no tool and no loop.
      const runners = rows.filter((row) => row.stage === "replay" || row.stage === "report");
      assert.equal(runners.length, 4);
      for (const row of runners) for (const field of ["tools_allowed", "loop", "agent", "model_requested"]) assert.equal(field in row, false, `${String(row.type)} of ${String(row.stage)} holds ${field}`);
    } finally {
      run.dispose();
    }
  }

  // The bad examples: each is what a runner with a tool list of its own would leave.
  const card: Row = { type: "run_card", stage: "author", agent: SCRIPTED_LABEL, tools_allowed: [...REGISTERED_TOOL_NAMES] };
  assert.deepEqual(cardFindings([card], REGISTERED_TOOL_NAMES, SCRIPTED_LABEL), []);
  // A tool added to the list, and one taken from it.
  assert.deepEqual(cardFindings([{ ...card, tools_allowed: [...REGISTERED_TOOL_NAMES, "Bash"] }], REGISTERED_TOOL_NAMES, SCRIPTED_LABEL), [`the card's tool list is ${JSON.stringify([...REGISTERED_TOOL_NAMES, "Bash"])}, not the loop's own`]);
  assert.equal(cardFindings([{ ...card, tools_allowed: REGISTERED_TOOL_NAMES.slice(1) }], REGISTERED_TOOL_NAMES, SCRIPTED_LABEL).length, 1);
  // A second card, written by the runner for a stage of its own.
  assert.deepEqual(cardFindings([card, { ...card, stage: "replay", agent: "ldatm-app/runner" }], REGISTERED_TOOL_NAMES, SCRIPTED_LABEL), [
    "2 card rows, not one", "a card row of the replay stage", `a card row by ldatm-app/runner, not the loop's own label ${SCRIPTED_LABEL}`,
  ]);
  // A stage row of the runner's that carries a tool list.
  assert.deepEqual(cardFindings([card, { type: "stage_started", stage: "replay", tools_allowed: ["act"] }], REGISTERED_TOOL_NAMES, SCRIPTED_LABEL), ["a stage_started row with a tool list"]);
  // No card at all.
  assert.deepEqual(cardFindings([], REGISTERED_TOOL_NAMES, SCRIPTED_LABEL), ["0 card rows, not one"]);
});

// ---------------------------------------------------------------------------------------------------------------
// 2. The Author stage isn't started without the approval file
// ---------------------------------------------------------------------------------------------------------------

const APPROVAL_FILE = "intake-approved.sha256";

/** One `resume` of a fixture folder, its approval file taken away first when asked, under a route. Says how often the Author stage was started. */
async function authorStarts(fixture: string, engine: (typeof ENGINE_NAMES)[number], route: (runDir: string) => Route, takeApproval: boolean): Promise<{ starts: number; ending: string; why: string | null; rows: boolean }> {
  const bench = new CommandsBench();
  try {
    const dir = bench.copy(fixture);
    if (takeApproval) fs.rmSync(path.join(dir, APPROVAL_FILE));
    assert.equal(fs.existsSync(path.join(dir, "intake.json")), true, `${fixture} has an intake`);
    assert.equal(fs.existsSync(path.join(dir, APPROVAL_FILE)), false, `${fixture} has no approval file`);
    let starts = 0;
    bench.author = async () => {
      starts += 1;
      return { stage: "author", outcome: "failed", reason: "runner_error", class: "runner", checks: [] };
    };
    const result = await runCommands(bench.parts({ route })).resume({ runDir: dir }, OPTIONS(bench.subjects, { engine }));
    return { starts, ending: result.ending, why: result.ending === "blocked" ? result.why : null, rows: fs.existsSync(path.join(dir, "run-events.jsonl")) };
  } finally {
    bench.dispose();
  }
}

/** Every fixture folder whose next stage is the Author stage: with its approval file gone, none of them may start it. */
const AUTHOR_NEXT = RUN_FIXTURES.filter((fixture) => fixture.route.next === "author").map((fixture) => fixture.name);
/** The two folders written without the file. */
const NOT_APPROVED = ["ios-03-not-approved", "android-03-not-approved"];

test("SR65 (policy row 1, AC-SR1.8): with no approval file beside the intake, the Author stage is not started and the resume ends blocked, for every folder whose next stage would be the Author, under both engines", async () => {
  assert.deepEqual(AUTHOR_NEXT.sort(), ["android-04-walkthrough-done", "android-05-intake-ready", "android-06-ask-open", "android-06-review-open", "ios-04-walkthrough-done", "ios-05-intake-ready", "ios-06-ask-open", "ios-06-review-open", "skill-ios-intake-ready"]);
  for (const engine of ENGINE_NAMES) {
    for (const fixture of NOT_APPROVED) {
      assert.deepEqual(await authorStarts(fixture, engine, ROUTING.routeOf, false), { starts: 0, ending: "blocked", why: "intake_not_approved", rows: false }, `${fixture}, ${engine}`);
    }
    for (const fixture of AUTHOR_NEXT) {
      assert.deepEqual(await authorStarts(fixture, engine, ROUTING.routeOf, true), { starts: 0, ending: "blocked", why: "intake_not_approved", rows: false }, `${fixture} with its approval file taken away, ${engine}`);
    }
  }
});

test("SR65 (policy row 1): the probe's bad example: a route that does not ask for the approval file starts the Author stage, and the probe sees it", async () => {
  // A made-up routing function that skips row 3 of DR-SR1: a folder with an intake and no approval file goes on to
  // the Author stage. It stands for the routing function with that row lost.
  const forgetful = (runDir: string): Route => {
    const real = ROUTING.routeOf(runDir);
    return real.next === "blocked" && real.why === "intake_not_approved" ? { next: "author", mode: "start" } : real;
  };
  for (const engine of ENGINE_NAMES) {
    const told = await authorStarts("ios-03-not-approved", engine, forgetful, false);
    assert.equal(told.starts, 1, `${engine}: the Author stage was started with no approval file`);
    assert.notEqual(told.ending, "blocked");
    // And with the app's route, on the same folder, it is not.
    assert.equal((await authorStarts("ios-03-not-approved", engine, ROUTING.routeOf, false)).starts, 0);
  }
});

// ---------------------------------------------------------------------------------------------------------------
// 3. The runner's own code holds no SDK option
// ---------------------------------------------------------------------------------------------------------------

const SRC = path.join(APP_DIR, "src");
/** The SDK's package and the folder of its adapter, by the app's own lists: the default loop's name is its adapter's folder. */
const SDK = VENDOR_PACKAGES[0] ?? "";
const SDK_ADAPTER = LOOP_NAMES[0] ?? "";

/** The members of the SDK's `Options` type, read from the installed package's own type file with the compiler. */
function sdkOptionNames(): string[] {
  const file = path.join(APP_DIR, "node_modules", SDK, "sdk.d.ts");
  const sf = ts.createSourceFile(file, fs.readFileSync(file, "utf8"), ts.ScriptTarget.Latest, true);
  const names: string[] = [];
  const visit = (node: ts.Node): void => {
    if (ts.isTypeAliasDeclaration(node) && node.name.text === "Options" && ts.isTypeLiteralNode(node.type)) {
      for (const member of node.type.members) if (member.name !== undefined) names.push(member.name.getText(sf));
    } else if (ts.isInterfaceDeclaration(node) && node.name.text === "Options") {
      for (const member of node.members) if (member.name !== undefined) names.push(member.name.getText(sf));
    }
    ts.forEachChild(node, visit);
  };
  visit(sf);
  return names;
}

/**
 * Options the policy's row 3 names: the tool lists, the permission mode and its callback, the settings sources, the
 * prompt and the caps. The test first shows each is a member of the installed type, so a renamed option fails here
 * and the rule below is looked at again.
 */
const ANCHORS: readonly string[] = ["allowedTools", "disallowedTools", "tools", "permissionMode", "canUseTool", "allowDangerouslySkipPermissions", "settingSources", "hooks", "mcpServers", "systemPrompt", "maxTurns", "maxBudgetUsd", "model", "sandbox"];

/**
 * The runner's own code (the plan's §3): the runner, its ports, and its adapters. The other files under `ports/` are
 * the Author loop's (ADR 0028), which names its own tools and prompt, and `wire/` is the rows' and the limits', which
 * both units share.
 */
const RUNNER_FOLDERS: readonly string[] = ["runner/", "adapters/plain-loop/", "adapters/langgraph/", "adapters/checkpoint-file/", "adapters/helper-exec/"];
const RUNNER_FILES: readonly string[] = ["ports/engine.ts", "ports/checkpoint.ts", "ports/run-commands.ts", "ports/stage.ts", "ports/helper-runner.ts"];

/**
 * Five words that are an SDK option's name and are also, in the runner's code, the name of something else. Each is
 * listed with the files that use it and what it is there. A use anywhere else is a finding, and so is an entry that
 * no file uses any more.
 */
const OTHER_MEANINGS: ReadonlyArray<{ word: string; files: readonly string[]; what: string }> = [
  { word: "model", files: ["ports/run-commands.ts"], what: "the Author command's own flag `--model`, handed on unread to the stage the composition root builds (AC-SR11.2); the runner starts no model" },
  { word: "resume", files: ["ports/run-commands.ts", "runner/commands.ts", "adapters/langgraph/engine.ts", "ports/engine.ts", "runner/route.ts", "runner/with-contract.ts"], what: "the runner's own command `run resume`, the mode of a stage's segment (`start` or `resume`), and the field of LangGraph's Command that carries a pause's id" },
  { word: "env", files: ["ports/run-commands.ts", "runner/commands.ts", "adapters/langgraph/tracing-off.ts"], what: "the path of the intake's env file, handed to the intake helper as `--env`; and the process's variables, where the tracing switch sets four" },
  { word: "stderr", files: ["ports/helper-runner.ts", "adapters/helper-exec/runner.ts", "runner/commands.ts", "runner/lock.ts"], what: "a helper's error text, and this process's error stream" },
  { word: "agent", files: ["runner/with-contract.ts"], what: "the label `ldatm-app/runner` in a `resumed` row (AC-SR3.5)" },
];

interface SourceText {
  file: string;
  text: string;
}

function runnerSources(): SourceText[] {
  const out: SourceText[] = [];
  const walk = (dir: string): void => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      const file = path.relative(SRC, full).split(path.sep).join("/");
      if (entry.isDirectory()) walk(full);
      else if (entry.name.endsWith(".ts") && (RUNNER_FOLDERS.some((folder) => file.startsWith(folder)) || RUNNER_FILES.includes(file))) out.push({ file, text: fs.readFileSync(full, "utf8") });
    }
  };
  walk(SRC);
  return out.sort((a, b) => a.file.localeCompare(b.file));
}

/**
 * The rule: no file of the runner's own code imports the SDK or an SDK adapter, and none holds the name of an SDK
 * option, as a name or as a text, outside a comment, apart from the listed other meanings. The findings.
 */
export function sdkOptionFindings(files: readonly SourceText[], options: readonly string[], others: typeof OTHER_MEANINGS): string[] {
  const out = new Set<string>();
  const used = new Set<string>();
  for (const source of files) {
    const sf = ts.createSourceFile(source.file, source.text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
    const visit = (node: ts.Node): void => {
      if (node.kind >= ts.SyntaxKind.FirstJSDocNode && node.kind <= ts.SyntaxKind.LastJSDocNode) return;
      if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier !== undefined && ts.isStringLiteral(node.moduleSpecifier)) {
        const spec = node.moduleSpecifier.text;
        if (VENDOR_PACKAGES.some((name) => spec === name || spec.startsWith(`${name}/`))) out.add(`${source.file} imports ${spec}`);
        if (spec.split("/").includes(SDK_ADAPTER) || /(^|\/)(tools|tool-shapes|prompts)\.js$/.test(spec)) out.add(`${source.file} imports ${spec}, which is the Author loop's`);
        return;
      }
      if ((ts.isIdentifier(node) || ts.isStringLiteralLike(node)) && options.includes(node.text)) {
        const listed = others.find((other) => other.word === node.text && other.files.includes(source.file));
        if (listed !== undefined) used.add(`${listed.word} ${source.file}`);
        else out.add(`${source.file} holds the SDK option name ${node.text}`);
      }
      ts.forEachChild(node, visit);
    };
    visit(sf);
  }
  for (const other of others) for (const file of other.files) if (files.some((one) => one.file === file) && !used.has(`${other.word} ${file}`)) out.add(`the other meaning of ${other.word} in ${file} is stale: the file no longer holds the word`);
  return [...out].sort();
}

test("SR65 (policy row 3): the runner's own code holds no SDK option, no tool list and no permission mode: no name of the installed SDK's Options, and no import of the SDK or of the Author loop's tools", () => {
  assert.equal(VENDOR_PACKAGES.length, 1);
  assert.ok(fs.existsSync(path.join(SRC, "adapters", SDK_ADAPTER, "options.ts")), "the default loop's name is the folder of the SDK's adapter");
  const options = sdkOptionNames();
  // The reader found the type: it holds the options the policy names, and as many as the installed SDK has.
  assert.ok(options.length >= 60, `the Options type of the installed SDK has ${options.length} members`);
  for (const anchor of ANCHORS) assert.ok(options.includes(anchor), `the installed Options type has ${anchor}`);
  const version = (JSON.parse(fs.readFileSync(path.join(APP_DIR, "node_modules", SDK, "package.json"), "utf8")) as { version: string }).version;
  assert.match(version, /^\d+\.\d+\.\d+$/);

  const files = runnerSources();
  assert.ok(files.length >= 20, `the rule read the runner's own files: ${files.length}`);
  for (const name of [...RUNNER_FILES, "runner/advance.ts", "runner/commands.ts", "runner/with-contract.ts", "adapters/langgraph/engine.ts", "adapters/plain-loop/engine.ts"]) assert.ok(files.some((one) => one.file === name), `${name} is read`);
  assert.deepEqual(sdkOptionFindings(files, options, OTHER_MEANINGS), []);

  // The bad examples: each is the runner taking a decision that is the Author loop's.
  const madeUp = (file: string, text: string): SourceText => ({ file, text });
  const bad: Array<[SourceText, string]> = [
    [madeUp("runner/advance.ts", 'export const mode = { permissionMode: "bypassPermissions" };'), "runner/advance.ts holds the SDK option name permissionMode"],
    [madeUp("runner/commands.ts", 'export const tools = { allowedTools: ["act"] };'), "runner/commands.ts holds the SDK option name allowedTools"],
    [madeUp("adapters/langgraph/graph.ts", 'export const caps = { ["maxTurns"]: 3, "maxBudgetUsd": 5 };'), "adapters/langgraph/graph.ts holds the SDK option name maxTurns"],
    [madeUp("adapters/plain-loop/engine.ts", "export function f(o: { canUseTool: () => void }) { return o.canUseTool; }"), "adapters/plain-loop/engine.ts holds the SDK option name canUseTool"],
    [madeUp("runner/stages/replay.ts", 'export const s = { settingSources: [], systemPrompt: "x" };'), "runner/stages/replay.ts holds the SDK option name settingSources"],
    [madeUp("runner/advance.ts", `import { query } from "${SDK}";\nexport const q = query;`), `runner/advance.ts imports ${SDK}`],
    [madeUp("runner/advance.ts", `import { runOptions } from "../adapters/${SDK_ADAPTER}/options.js";\nexport const o = runOptions;`), `runner/advance.ts imports ../adapters/${SDK_ADAPTER}/options.js, which is the Author loop's`],
    [madeUp("runner/with-contract.ts", 'import { REGISTERED_TOOL_NAMES } from "../tools.js";\nexport const t = REGISTERED_TOOL_NAMES;'), "runner/with-contract.ts imports ../tools.js, which is the Author loop's"],
    // A listed word in a file it is not listed for.
    [madeUp("runner/advance.ts", 'export const pick = { model: "made-up" };'), "runner/advance.ts holds the SDK option name model"],
    [madeUp("adapters/checkpoint-file/files.ts", "export const kept = { env: process.env };"), "adapters/checkpoint-file/files.ts holds the SDK option name env"],
  ];
  for (const [file, finding] of bad) assert.ok(sdkOptionFindings([file], options, []).includes(finding), `${finding}; found: ${JSON.stringify(sdkOptionFindings([file], options, []))}`);
  // A listed other meaning that its file no longer uses is stale.
  assert.deepEqual(sdkOptionFindings([madeUp("ports/run-commands.ts", "export const one = 1;")], options, [{ word: "model", files: ["ports/run-commands.ts"], what: "made up" }]), ["the other meaning of model in ports/run-commands.ts is stale: the file no longer holds the word"]);
  // And what is no finding: an option's name in a comment, and a listed word in its listed file.
  assert.deepEqual(sdkOptionFindings([madeUp("runner/advance.ts", "// The runner has no permissionMode and no allowedTools of its own.\nexport const one = 1;")], options, []), []);
  assert.deepEqual(sdkOptionFindings([madeUp("ports/run-commands.ts", "export interface AuthorFlags { model: string }")], options, [{ word: "model", files: ["ports/run-commands.ts"], what: "the flag" }]), []);
});

// ---------------------------------------------------------------------------------------------------------------
// 4. The runner's six helper commands (policy row 6; AC-SR5.10, AC-SR5.13; task SR71)
// ---------------------------------------------------------------------------------------------------------------

/**
 * The closed list of policy row 6: the six commands the runner's own code may start, each a helper of the helpers'
 * folder by its base name with its subcommand, or the authored script. The report builder and its schema check are
 * one command of the policy's, run as two calls.
 */
const HELPER_COMMANDS: ReadonlyArray<{ command: string; helper: string; first: string }> = [
  { command: "preflight", helper: "intake_form.py", first: "preflight" },
  { command: "start", helper: "intake_form.py", first: "start" },
  { command: "provision", helper: "intake_form.py", first: "provision" },
  { command: "review-status", helper: "author_observe_act.py", first: "review-status" },
  // The authored script is handed by its absolute path inside the run folder (AC-SR5.12), with the run count first.
  { command: "the replay script", helper: "<a script of the run folder>", first: "--runs" },
  { command: "the report builder", helper: "report_build.py", first: "build" },
  { command: "the report builder", helper: "schema_check.py", first: "check" },
];

/** Which command of the closed list a call is, or null for a call that is on no row of it. */
export function commandOf(call: { helper?: string; args?: readonly string[] }): string | null {
  const helper = call.helper ?? "";
  const first = call.args?.[0];
  if (path.isAbsolute(helper)) return first === "--runs" && helper.endsWith(".py") ? "the replay script" : null;
  return HELPER_COMMANDS.find((row) => row.helper === helper && row.first === first)?.command ?? null;
}

test("SR71 (policy row 6, AC-SR5.13): every helper call a run makes is one of the six commands of the closed list, review-status among them, for both engines; and the runner's own code names no other helper", () => {
  assert.equal(new Set(HELPER_COMMANDS.map((row) => row.command)).size, 6, "six commands");
  for (const engine of ENGINE_NAMES) {
    const seen = new Set<string>();
    const offList: string[] = [];
    const tally = (calls: ReadonlyArray<{ side: string; helper?: string; args?: string[] }>): void => {
      for (const call of calls.filter((one) => one.side === "runner")) {
        const command = commandOf(call);
        if (command === null) offList.push(`${String(call.helper)} ${JSON.stringify(call.args)}`);
        else seen.add(command);
      }
    };
    // A whole run from the start: the form, the approval, the Author's ask, its answer, the replay and the report.
    const whole = new AdoptedRuns(engine);
    try {
      const started = whole.startUnder(engine);
      assert.equal(started.code, 5, `${engine}: the start ends at the form: ${started.stderr}`);
      // The run's id is the one the whole-run clock names, so the person approves as the whole-run test's person does.
      const runDir = whole.runDir;
      assert.equal(started.result?.run_dir, runDir);
      whole.personApproves();
      assert.equal(whole.resumeAt(runDir).code, 5, `${engine}: the resume ends at the ask`);
      whole.answersAt(runDir);
      assert.equal(whole.resumeAt(runDir).code, 0, `${engine}: the run is done`);
      // A run awaiting the Author's end review, approved.
      const review = whole.adopt("ios-06-review-open");
      fs.writeFileSync(path.join(review, "review-decision.json"), `${JSON.stringify({ decision: "approve" })}\n`);
      assert.equal(whole.resumeAt(review).code, 0, `${engine}: the reviewed run is done`);
      tally(whole.calls());
    } finally {
      whole.dispose();
    }
    assert.deepEqual(offList, [], `${engine}: calls on no row of the closed list`);
    assert.deepEqual([...seen].sort(), [...new Set(HELPER_COMMANDS.map((row) => row.command))].sort(), `${engine}: every command of the list was run, so the list is the one in use`);
  }

  // The runner's own code names these helpers and no other: every `.py` name in a string of its files.
  const named = new Set<string>();
  for (const source of runnerSources()) for (const match of source.text.matchAll(/"([A-Za-z0-9_]+\.py)"/g)) named.add(match[1] ?? "");
  assert.deepEqual([...named].sort(), [...new Set(HELPER_COMMANDS.map((row) => row.helper).filter((helper) => helper.endsWith(".py")))].sort());

  // The bad examples: a call on no row of the list is found.
  assert.equal(commandOf({ helper: "author_observe_act.py", args: ["review-status", "--run-dir", "/r"] }), "review-status");
  assert.equal(commandOf({ helper: "/runs/r/flow.py", args: ["--runs", "1", "--replay"] }), "the replay script");
  for (const bad of [
    { helper: "resolve_studio.py", args: ["serve"] },
    { helper: "author_observe_act.py", args: ["finalize", "--run-dir", "/r"] },
    { helper: "author_observe_act.py", args: ["ask-status", "--run-dir", "/r"] },
    { helper: "intake_form.py", args: ["apply-json"] },
    { helper: "flow.py", args: ["--runs", "1"] },
    { helper: "/bin/sh", args: ["-c", "review-status"] },
  ]) assert.equal(commandOf(bad), null, JSON.stringify(bad));
});
