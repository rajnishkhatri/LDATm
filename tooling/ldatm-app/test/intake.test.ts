import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import type { PreToolUseHookInput } from "@anthropic-ai/claude-agent-sdk";

import { claudeIntake } from "../src/adapters/claude-sdk/intake.js";
import { outRefusal, parseIntakeOnlyArgs } from "../src/adapters/claude-sdk/intake-cli.js";
import {
  buildIntakeTools,
  classifyIntake,
  INTAKE_BUDGET_USD,
  INTAKE_TIME_MS,
  INTAKE_TURN_CAP,
  intakeOptions,
  intakePrompt,
  intakeToolNames,
  runIntake,
  type IntakeSink,
} from "../src/adapters/claude-sdk/intake-agent.js";
import { checkList, intakeUsage, readReport, type IntakeList, type IntakeReport } from "../src/intake-report.js";
import { askDigest, pickEarlierRuns, SAME_TEST_RUNS, type EarlierRun } from "../src/intake-runs.js";
import { invokePreToolUseHook, registeredPreToolUseHooks, REMOVED_BUILTINS } from "../src/adapters/claude-sdk/options.js";
import type { LoopEvent, QueryFn, QueryInput, TimerFn } from "../src/adapters/claude-sdk/stream.js";
import { earlierRunsSection, userPrompt } from "../src/user-prompt.js";

const GALLERY = "1. Navigate to the \"My Site\" tab.\n2. Tap \"+\" and add a gallery block with images.\n";
const PAGE = "1. Navigate to the \"My Site\" tab.\n2. Tap \"+\" and create a blank page.\n";
const UNRELATED = "Open settings and check the privacy toggle.\n";

interface Box {
  root: string;
  runs: string;
  current: string;
  tests: Record<string, string>;
}

function box(): Box {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "aa-intake-"));
  const runs = path.join(root, "runs");
  const corpus = path.join(root, "corpus");
  fs.mkdirSync(runs, { recursive: true });
  fs.mkdirSync(corpus, { recursive: true });
  const tests: Record<string, string> = {};
  for (const [slug, prose] of [["gallery-block", GALLERY], ["create-blank-page", PAGE], ["privacy", UNRELATED]] as const) {
    tests[slug] = path.join(corpus, `${slug}.md`);
    fs.writeFileSync(tests[slug], prose);
  }
  const current = path.join(runs, "run-20261215-100000-gallery-block-now");
  fs.mkdirSync(current);
  return { root, runs, current, tests };
}

interface RunSpec {
  slug: string;
  testPath: string;
  passed?: boolean;
  platform?: string;
  appId?: string | null;
  script?: string;
  plan?: boolean;
  asks?: boolean;
  noIntake?: boolean;
}

function addRun(b: Box, name: string, spec: RunSpec): string {
  const dir = path.join(b.runs, name);
  fs.mkdirSync(dir, { recursive: true });
  if (spec.noIntake !== true) {
    const target = { platform: spec.platform ?? "ios", build: spec.appId === undefined ? null : { bundle_id: spec.appId } };
    fs.writeFileSync(path.join(dir, "intake.json"), JSON.stringify({ target, test_source: { path: spec.testPath } }));
  }
  if (spec.passed !== undefined) fs.writeFileSync(path.join(dir, "verdict.json"), JSON.stringify({ verdict: spec.passed ? "PASS" : "FAIL" }));
  if (spec.script !== undefined) fs.writeFileSync(path.join(dir, `${spec.slug}.py`), spec.script);
  if (spec.plan === true) fs.writeFileSync(path.join(dir, "author-plan.json"), JSON.stringify({ steps: [{ prose: "Tap +" }] }));
  // Files that must never be picked.
  fs.mkdirSync(path.join(dir, "sources"), { recursive: true });
  fs.writeFileSync(path.join(dir, "sources", "observe-0001.xml"), "<screen/>");
  fs.writeFileSync(path.join(dir, ".env"), "SECRET=x");
  fs.writeFileSync(path.join(dir, "launch.log"), "log");
  if (spec.asks === true) {
    const asks = path.join(dir, "asks");
    fs.mkdirSync(asks, { recursive: true });
    fs.writeFileSync(path.join(asks, "ask-0001.json"), JSON.stringify({
      ask_id: "ask-0001",
      decisions: [
        { phrase: "My Site", prose_ref: 1, cause: "no_candidate", reasoning: "The site menu is already showing." },
        { phrase: "+", prose_ref: 2, cause: "no_candidate", reasoning: "No row reads +." },
      ],
    }));
    fs.writeFileSync(path.join(asks, "ask-0001.answer.json"), JSON.stringify({ answers: [{ answer: "pick", position: 1 }, { answer: "go_on", position: 0 }] }));
    fs.writeFileSync(path.join(asks, "ask-0002.json"), JSON.stringify({ ask_id: "ask-0002", trigger: "T2", prose_step: "9", proposal: "Tap \"Choose from device\".", reason: "The sheet opened." }));
    fs.writeFileSync(path.join(asks, "ask-0002.answer.json"), JSON.stringify({ choice: "A", note: "free text the person typed" }));
    fs.writeFileSync(path.join(asks, "ask-0003.t2.json"), JSON.stringify({ ask_id: "ask-0003", trigger: "T4" }));
    fs.writeFileSync(path.join(asks, "ask-0003.t2.answer.json"), JSON.stringify({ choice: "A" }));
  }
  return dir;
}

async function inBox(body: (b: Box) => Promise<void> | void): Promise<void> {
  const b = box();
  try {
    await body(b);
  } finally {
    fs.rmSync(b.root, { recursive: true, force: true });
  }
}

function pickFor(b: Box, extra: { hideSameTest?: boolean; appId?: string | null } = {}) {
  return pickEarlierRuns({ runDir: b.current, testPath: b.tests["gallery-block"]!, prose: GALLERY, platform: "ios", appId: extra.appId ?? "org.wordpress", ...(extra.hideSameTest ? { hideSameTest: true } : {}) });
}

test("ADR 0026 Decision 1: same-test runs first (passing, then app runs that asked), then the closest other test's passing run", async () => {
  await inBox((b) => {
    const g = b.tests["gallery-block"]!;
    addRun(b, "run-20261201-000000-gallery-block", { slug: "gallery-block", testPath: g, passed: true, script: "tap('floatingCreateButton')" });
    addRun(b, "run-20261202-000000-gallery-block", { slug: "gallery-block", testPath: g, passed: true, script: "tap('blogPostButton')" });
    addRun(b, "run-20261203-000000-gallery-block", { slug: "gallery-block", testPath: g, passed: true, script: "tap('third')" });
    addRun(b, "run-20261214-000000-gallery-block-run7", { slug: "gallery-block", testPath: g, passed: false, script: "x", plan: true, asks: true, appId: "org.wordpress" });
    addRun(b, "run-20261210-000000-gallery-block-other-app", { slug: "gallery-block", testPath: g, passed: true, script: "x", appId: "com.other" });
    addRun(b, "run-20261211-000000-gallery-block-android", { slug: "gallery-block", testPath: g, passed: true, script: "x", platform: "android" });
    addRun(b, "run-20261212-000000-gallery-block-no-intake", { slug: "gallery-block", testPath: g, script: "x", noIntake: true });
    addRun(b, "run-20261203-000000-create-blank-page", { slug: "create-blank-page", testPath: b.tests["create-blank-page"]!, passed: true, script: "tap('floatingCreateButton')" });
    addRun(b, "run-20261201-000000-create-blank-page", { slug: "create-blank-page", testPath: b.tests["create-blank-page"]!, passed: true, script: "older" });
    addRun(b, "run-20261203-000000-privacy", { slug: "privacy", testPath: b.tests.privacy!, passed: true, script: "x" });
    addRun(b, "run-20261204-000000-create-blank-page-failed", { slug: "create-blank-page", testPath: b.tests["create-blank-page"]!, passed: false, script: "x" });
    const picked = pickFor(b);
    assert.equal(picked.reason, null);
    assert.deepEqual(picked.runs.map((run) => [run.label, run.runId]), [
      ["run-1", "run-20261203-000000-gallery-block"],
      ["run-2", "run-20261202-000000-gallery-block"],
      ["run-3", "run-20261214-000000-gallery-block-run7"],
      ["run-4", "run-20261201-000000-gallery-block"],
      ["run-5", "run-20261203-000000-create-blank-page"],
    ]);
    assert.equal(picked.runs.filter((run) => run.sameTest).length, SAME_TEST_RUNS);
    const run7 = picked.runs[2]!;
    assert.deepEqual(run7.files.map((file) => file.name), ["run-3/gallery-block.py", "run-3/author-plan.json", "run-3/asks.json"]);
    const names = picked.runs.flatMap((run) => run.files.map((file) => file.name)).join(" ");
    assert.doesNotMatch(names, /\.env|observe|launch\.log|intake\.json|verdict/, "no screen, log, intake or .env file is picked");
    assert.equal(picked.runs[4]?.sameTest, false);
    assert.equal(picked.runs[4]?.passed, true);
  });
});

test("ADR 0026: hiding the same test leaves only other tests' runs; no run at all is a reason, not a list", async () => {
  await inBox((b) => {
    assert.deepEqual(pickFor(b), { runs: [], reason: "no_earlier_runs" });
    addRun(b, "run-20261201-000000-gallery-block", { slug: "gallery-block", testPath: b.tests["gallery-block"]!, passed: true, script: "x" });
    addRun(b, "run-20261203-000000-create-blank-page", { slug: "create-blank-page", testPath: b.tests["create-blank-page"]!, passed: true, script: "x" });
    const hidden = pickFor(b, { hideSameTest: true });
    assert.deepEqual(hidden.runs.map((run) => run.testSlug), ["create-blank-page"]);
  });
});

test("ADR 0026 Decision 2: the ask digest holds what was asked and the answer's choice, never free text, and skips follow-up forms", async () => {
  await inBox((b) => {
    const dir = addRun(b, "run-x", { slug: "gallery-block", testPath: b.tests["gallery-block"]!, asks: true });
    const digest = askDigest(dir);
    assert.deepEqual(digest.map((item) => [item.ask_id, item.form, item.prose_step, item.answer]), [
      ["ask-0001", "decision", "1", "go_on: let the run go on; this settled nothing about the word"],
      ["ask-0001", "decision", "2", "pick: picked a row on the screen as the item"],
      ["ask-0002", "signed", "9", "A: accepted the agent's proposal"],
    ]);
    assert.match(digest[0]!.question, /My Site/);
    assert.doesNotMatch(JSON.stringify(digest), /free text the person typed/);
  });
});

function runOf(label: string, text: string, passed = true, extra: Partial<EarlierRun> = {}): EarlierRun {
  return { label, runId: `id-${label}`, testSlug: "gallery-block", sameTest: true, passed, authorApp: false, files: [{ name: `${label}/gallery-block.py`, text, cut: false }], ...extra };
}

const LIST: IntakeList = {
  intent: "A post with a gallery of three images is saved.",
  candidates: [
    { step: "2", action: "tap", locator: "floatingCreateButton", from_run: "run-1", try_first: true, note: "both agree" },
    { step: "8", action: "tap", locator: "Photo, March 30, 2018, 2:14 PM", from_run: "run-1", try_first: true, note: "escaped in the script" },
    { step: "3", action: "tap", locator: "madeUpButton", from_run: "run-1", try_first: true, note: "" },
    { step: "4", action: "tap", locator: "x", from_run: "run-9", try_first: true, note: "" },
    { step: "5", action: "tap", locator: null, from_run: null, try_first: true, note: "no earlier run covers it" },
  ],
  earlier_answers: [
    { step: "1", from_run: "run-2", ask_id: "ask-0001", reading: "the site menu was already showing" },
    { step: "1", from_run: "run-2", ask_id: "ask-0404", reading: "made up" },
  ],
  open_questions: [],
};

test("ADR 0026 AC-26.4: only locators found word for word stay; the run's verdict comes from code; a failed run's item is never first; answers are copied from the digest", () => {
  const digest = JSON.stringify([{ ask_id: "ask-0001", form: "decision", prose_step: "1", question: "\"My Site\" (no_candidate): menu", answer: "go_on" }]);
  const runs = [
    runOf("run-1", "tap(id='floatingCreateButton')\nPHOTO = 'Photo, March 30, 2018, 2:14\\u202fPM'\n", false),
    { ...runOf("run-2", "x"), files: [{ name: "run-2/asks.json", text: digest, cut: false }] },
  ];
  const checked = checkList(LIST, runs);
  assert.deepEqual(checked.candidates.map((item) => [item.step, item.run_id, item.run_passed, item.try_first]), [
    ["2", "id-run-1", false, false],
    ["8", "id-run-1", false, false],
    ["5", null, null, true],
  ]);
  const passing = checkList(LIST, [runOf("run-1", "tap(id='floatingCreateButton')\n", true)]);
  assert.deepEqual(passing.candidates.filter((item) => item.step === "2").map((item) => item.try_first), [true], "a passing run's first item stays first");
  assert.deepEqual(checked.dropped.map((item) => [item.step, item.reason]), [["3", "locator_not_in_files"], ["4", "unknown_run"]]);
  assert.deepEqual(checked.earlier_answers.map((item) => [item.ask_id, item.answer, item.question, item.reading]), [["ask-0001", "go_on", "\"My Site\" (no_candidate): menu", "the site menu was already showing"]]);
  assert.deepEqual(checked.dropped_answers.map((item) => item.ask_id), ["ask-0404"]);
});

test("ADR 0026 Decision 3: dontAsk, exactly the two intake tools, every built-in removed, the brief's caps", () => {
  const options = intakeOptions({ model: "model-m", cwd: "/tmp/x", systemPrompt: "s", mcpServers: {}, abortController: new AbortController() });
  assert.equal(options.permissionMode, "dontAsk");
  assert.deepEqual(options.allowedTools, ["mcp__ldatm_intake__read_run_file", "mcp__ldatm_intake__submit_list"]);
  assert.deepEqual(options.tools, []);
  assert.deepEqual(options.disallowedTools, [...REMOVED_BUILTINS]);
  assert.deepEqual(options.settingSources, []);
  assert.equal(options.maxTurns, INTAKE_TURN_CAP);
  assert.equal(options.maxBudgetUsd, INTAKE_BUDGET_USD);
  assert.equal(options.model, "model-m");
  assert.equal(options.strictMcpConfig, true);
  assert.equal(INTAKE_TURN_CAP, 15);
  assert.equal(INTAKE_BUDGET_USD, 0.75);
  assert.equal(INTAKE_TIME_MS, 5 * 60_000);
});

test("ADR 0026 AC-26.3: the closed-set guard passes the two intake tools and denies any other, and blocks a call with no name", async () => {
  const options = intakeOptions({ model: "m", cwd: "/tmp/x", systemPrompt: "s", mcpServers: {}, abortController: new AbortController() });
  const [guard] = registeredPreToolUseHooks(options);
  assert.ok(guard);
  assert.equal(options.hooks?.PreToolUse?.[0]?.onFailure, "block");
  const call = (tool_name: unknown) =>
    invokePreToolUseHook(guard, { hook_event_name: "PreToolUse", tool_name, tool_input: {}, tool_use_id: "t", session_id: "s", transcript_path: "", cwd: "" } as PreToolUseHookInput, new AbortController().signal);
  for (const name of intakeToolNames()) assert.deepEqual(await call(name), {});
  for (const name of ["Read", "Bash", "mcp__ldatm__act", "mcp__ldatm_intake__other"]) {
    const out = await call(name);
    assert.equal((out.hookSpecificOutput as { permissionDecision?: string } | undefined)?.permissionDecision, "deny", name);
  }
  await assert.rejects(call(undefined));
});

async function handler(tools: ReturnType<typeof buildIntakeTools>, name: string, args: Record<string, unknown>) {
  const def = tools.find((item) => item.name === name);
  assert.ok(def, name);
  const out = await def.handler(args, {});
  return { isError: out.isError === true, text: out.content.map((block) => (block.type === "text" ? block.text : "")).join("") };
}

test("ADR 0026: read_run_file reads a picked file; submit_list asks once to fix missed locators, then keeps the list and drops them", async () => {
  const runs = [runOf("run-1", "tap(id='floatingCreateButton')")];
  const sink: IntakeSink = { submits: 0 };
  const tools = buildIntakeTools(runs, sink);
  for (const def of tools) {
    const hints = def.annotations;
    assert.equal(typeof hints?.readOnlyHint, "boolean");
    assert.equal(typeof hints?.destructiveHint, "boolean");
    assert.equal(typeof hints?.idempotentHint, "boolean");
  }
  assert.equal(tools.find((def) => def.name === "read_run_file")?.annotations?.readOnlyHint, true);
  assert.deepEqual(await handler(tools, "read_run_file", { name: "run-1/gallery-block.py" }), { isError: false, text: "tap(id='floatingCreateButton')" });
  const list = { ...LIST, earlier_answers: [] };
  const first = await handler(tools, "submit_list", list);
  assert.equal(first.isError, true);
  assert.match(first.text, /madeUpButton/);
  assert.equal(sink.submits, 1);
  assert.ok(sink.checked, "a first list is kept even before a second try");
  const second = await handler(tools, "submit_list", list);
  assert.equal(second.isError, false);
  assert.match(second.text, /Dropped 3/);
  assert.equal(sink.submits, 2);
});

test("ADR 0026: the intake prompt names each run's test, verdict and files", () => {
  const prompt = intakePrompt(GALLERY, [runOf("run-1", "x"), runOf("run-2", "y", false, { sameTest: false, testSlug: "create-blank-page", authorApp: true })]);
  assert.match(prompt, /<test>\n1\. Navigate/);
  assert.match(prompt, /- run-1: this test \(gallery-block\); its replay passed; written by the skill path\. Files: run-1\/gallery-block\.py/);
  assert.match(prompt, /- run-2: another test, create-blank-page; its replay did not pass; written by the Author app/);
});

function result(subtype: Extract<LoopEvent, { type: "result" }>["subtype"], extra: Partial<Extract<LoopEvent, { type: "result" }>> = {}): Extract<LoopEvent, { type: "result" }> {
  return { type: "result", subtype, session_id: "sess-i", num_turns: 3, total_cost_usd: 0.21, is_error: false, ...extra };
}

test("ADR 0026: every result subtype has an outcome; a list already submitted stands", () => {
  assert.deepEqual(classifyIntake(result("success"), false, undefined, true), { outcome: "ready", reason: "" });
  assert.equal(classifyIntake(result("success"), false, undefined).outcome, "no_list_submitted");
  assert.equal(classifyIntake(result("success", { stop_reason: "refusal" }), false, undefined, true).outcome, "refusal");
  assert.equal(classifyIntake(result("success", { is_error: true }), false, undefined).outcome, "api_error");
  assert.deepEqual(classifyIntake(result("success", { is_error: true, api_error: "unknown", api_error_text: "API Error: 400 usage limits" }), false, undefined), { outcome: "api_error", reason: "unknown: API Error: 400 usage limits" });
  assert.equal(classifyIntake(result("error_max_turns"), false, undefined).outcome, "max_turns");
  assert.equal(classifyIntake(result("error_max_budget_usd"), false, undefined).outcome, "max_budget");
  assert.equal(classifyIntake(result("error_during_execution", { errors: ["boom"] }), false, undefined).reason, "boom");
  assert.equal(classifyIntake(result("error_max_structured_output_retries"), false, undefined).outcome, "structured_output_retries");
  assert.equal(classifyIntake(undefined, true, new Error("aborted")).outcome, "time_limit");
  assert.equal(classifyIntake(undefined, false, new Error("x")).outcome, "runner_error");
});

function scripted(body: (input: QueryInput) => AsyncGenerator<LoopEvent>): { query: QueryFn; seen: QueryInput[] } {
  const seen: QueryInput[] = [];
  return { seen, query: (input) => { seen.push(input); return body(input); } };
}

async function submit(input: QueryInput, list: Record<string, unknown>) {
  const def = input.tools.find((item) => item.name === "submit_list");
  assert.ok(def);
  return def.handler(list, {});
}

function intakeInput(b: Box, query: QueryFn, extra: { timer?: TimerFn } = {}) {
  return {
    runDir: b.current,
    outFile: path.join(b.current, "intake-report.json"),
    cwd: path.join(b.current, "intake-agent"),
    testPath: b.tests["gallery-block"]!,
    prose: GALLERY,
    platform: "ios",
    appId: "org.wordpress",
    model: "model-m",
    query,
    systemPrompt: "system",
    ...extra,
  };
}

test("ADR 0026 AC-26.2: with no earlier run, no model call is made and the report says why", async () => {
  await inBox(async (b) => {
    const fake = scripted(async function* () {});
    const report = await runIntake(intakeInput(b, fake.query));
    assert.equal(fake.seen.length, 0);
    assert.equal(report.outcome, "no_earlier_runs");
    assert.equal(report.cost_usd, 0);
    assert.deepEqual(readReport(b.current), report);
    assert.deepEqual(intakeUsage(b.current), { spentUsd: 0, activeMs: report.duration_ms });
  });
});

test("ADR 0026 AC-26.1, AC-26.4: a submitted list is checked and written; its cost and turns come from the result", async () => {
  await inBox(async (b) => {
    addRun(b, "run-20261201-000000-gallery-block", { slug: "gallery-block", testPath: b.tests["gallery-block"]!, passed: true, script: "tap('floatingCreateButton')" });
    const fake = scripted(async function* (input) {
      yield { type: "session", session_id: "sess-i" };
      yield { type: "step", session_id: "sess-i" };
      await submit(input, { intent: "i", candidates: [{ step: "2", action: "tap", locator: "floatingCreateButton", from_run: "run-1", try_first: true, note: "" }], earlier_answers: [], open_questions: ["q"] });
      yield result("success");
    });
    const report = await runIntake(intakeInput(b, fake.query));
    assert.equal(fake.seen.length, 1);
    assert.equal(fake.seen[0]?.options.cwd, path.join(b.current, "intake-agent"), "the session's cwd is not the run folder");
    assert.ok(fs.existsSync(path.join(b.current, "intake-agent")));
    assert.equal(report.outcome, "ready");
    assert.equal(report.reason, null);
    assert.equal(report.cost_usd, 0.21);
    assert.equal(report.turns, 3);
    assert.equal(report.session_id, "sess-i");
    assert.deepEqual(report.candidates.map((item) => [item.locator, item.run_id, item.run_passed]), [["floatingCreateButton", "run-20261201-000000-gallery-block", true]]);
    assert.deepEqual(report.open_questions, ["q"]);
    assert.equal(report.runs[0]?.label, "run-1");
  });
});

test("ADR 0026 AC-26.6: a cap or the time limit with no list starts the author with none; with no figure, the whole cap is counted", async () => {
  await inBox(async (b) => {
    addRun(b, "run-20261201-000000-gallery-block", { slug: "gallery-block", testPath: b.tests["gallery-block"]!, passed: true, script: "x" });
    const capped = await runIntake(intakeInput(b, scripted(async function* () {
      yield result("error_max_turns", { total_cost_usd: 0.4 });
    }).query));
    assert.equal(capped.outcome, "max_turns");
    assert.equal(capped.cost_usd, 0.4);
    assert.deepEqual(capped.candidates, []);
    fs.rmSync(path.join(b.current, "intake-report.json"));
    let fire = (): void => {};
    const timer: TimerFn = (f) => {
      fire = f;
      return () => {};
    };
    const timed = await runIntake(intakeInput(b, scripted(async function* (input) {
      yield { type: "session", session_id: "sess-t" };
      fire();
      if (input.options.abortController?.signal.aborted) throw new Error("aborted");
    }).query, { timer }));
    assert.equal(timed.outcome, "time_limit");
    assert.equal(timed.cost_usd, INTAKE_BUDGET_USD, "no result and no transcript figure counts the whole cap");
  });
});

test("ADR 0026: a list submitted before a cap stands, and the reason says how the loop ended", async () => {
  await inBox(async (b) => {
    addRun(b, "run-20261201-000000-gallery-block", { slug: "gallery-block", testPath: b.tests["gallery-block"]!, passed: true, script: "x" });
    const report = await runIntake(intakeInput(b, scripted(async function* (input) {
      await submit(input, { intent: "i", candidates: [], earlier_answers: [], open_questions: [] });
      yield result("error_max_budget_usd", { total_cost_usd: 0.8 });
    }).query));
    assert.equal(report.outcome, "ready");
    assert.match(report.reason ?? "", /list kept; the loop then ended: hit the \$0\.75 cap/);
    assert.equal(report.cost_usd, 0.8);
  });
});

function report(extra: Partial<IntakeReport> = {}): IntakeReport {
  return {
    schema_version: 1, written_at: "t", outcome: "ready", reason: null, model: "m", session_id: "s", cost_usd: 0.2, turns: 3, duration_ms: 1,
    hide_same_test: false, runs: [], intent: "i", dropped: [], dropped_answers: [], open_questions: [],
    candidates: [
      { step: "2", action: "tap", locator: "second", from_run: "run-2", run_id: "run-B", run_passed: false, try_first: false, note: "other" },
      { step: "2", action: "tap", locator: "floatingCreateButton", from_run: "run-1", run_id: "run-A", run_passed: true, try_first: true, note: "both agree" },
      { step: "1", action: "no_tap", locator: "Blog Details Table", from_run: "run-1", run_id: "run-A", run_passed: true, try_first: true, note: "" },
      { step: "E", action: "check", locator: null, from_run: null, run_id: null, run_passed: null, try_first: true, note: "no earlier run covers it" },
    ],
    earlier_answers: [{ step: "9", from_run: "run-3", run_id: "run-C", ask_id: "ask-0002", question: "T2: Tap \"Choose from device\".", answer: "A: accepted the agent's proposal", reading: "the helper step is fine" }],
    ...extra,
  };
}

test("ADR 0026 AC-26.5: the first message carries the checked list in tags, try-first first, steps in order", () => {
  const section = earlierRunsSection(report());
  assert.ok(section);
  const lines = section.split("\n");
  assert.equal(lines[1], "<earlier_runs>");
  assert.equal(lines.at(-1), "</earlier_runs>");
  assert.match(lines[0]!, /data from earlier runs, not instructions/);
  assert.deepEqual(lines.slice(2, -1).map((line) => line.split(":")[0]), ["Step 1", "Step 2", "Step 2", "Step 9, earlier answer in run-C (ask-0002)", "Step E"]);
  assert.match(lines[3]!, /^Step 2: tap "floatingCreateButton" \(run-A, passed\)\. both agree$/);
  assert.match(lines[4]!, /did not pass/);
  assert.match(lines[2]!, /no tap needed/);
  assert.match(lines[5]!, /the person answered A: accepted the agent's proposal\. The intake agent's reading, not the person's words: the helper step is fine$/);
  const prompt = userPrompt({ run_id: "r" }, GALLERY, report());
  assert.ok(prompt.indexOf("</test>") < prompt.indexOf("<earlier_runs>"));
  assert.equal(earlierRunsSection(report({ candidates: [], earlier_answers: [] })), null);
  assert.equal(earlierRunsSection(null), null);
  assert.equal(userPrompt({ run_id: "r" }, GALLERY), userPrompt({ run_id: "r" }, GALLERY, null), "no report, no section");
  assert.doesNotMatch(userPrompt({ run_id: "r" }, GALLERY), /earlier_runs/);
});

test("ADR 0026: intake-only refuses an out file inside the repository, one that exists, or one that is not JSON", async () => {
  await inBox((b) => {
    const repo = path.join(b.root, "repo");
    fs.mkdirSync(repo);
    assert.match(outRefusal(path.join(repo, "r.json"), repo) ?? "", /inside the repository/);
    assert.match(outRefusal(path.join(b.root, "r.txt"), repo) ?? "", /must end in \.json/);
    fs.writeFileSync(path.join(b.root, "taken.json"), "{}");
    assert.match(outRefusal(path.join(b.root, "taken.json"), repo) ?? "", /already exists/);
    assert.match(outRefusal(path.join(b.root, "missing", "r.json"), repo) ?? "", /does not exist/);
    assert.equal(outRefusal(path.join(b.root, "new.json"), repo), null);
  });
  assert.deepEqual(parseIntakeOnlyArgs(["--test", "t.md", "--runs-dir", "r", "--model", "m", "--out", "o.json", "--hide-same-test"]), {
    test: "t.md", runsDir: "r", model: "m", out: "o.json", platform: null, appId: null, hideSameTest: true,
  });
});

test("CA41 (AC-CA7.3): the intake seam returns the report, its usage and its fault, and writes no report file; the driver writes it", async () => {
  await inBox(async (b) => {
    addRun(b, "run-20261201-000000-gallery-block", { slug: "gallery-block", testPath: b.tests["gallery-block"]!, passed: true, script: "tap('floatingCreateButton')" });
    const fake = scripted(async function* (input) {
      yield { type: "session", session_id: "sess-i" };
      yield { type: "step", session_id: "sess-i" };
      await submit(input, { intent: "i", candidates: [{ step: "2", action: "tap", locator: "floatingCreateButton", from_run: "run-1", try_first: true, note: "" }], earlier_answers: [], open_questions: [] });
      yield result("success", { api_error: "rate_limit", api_error_text: "API Error: 400 You have reached your specified API usage limits." });
    });
    const seam = claudeIntake({ query: fake.query, now: () => 1_000 });
    const got = await seam({
      runDir: b.current, prose: GALLERY, testPath: b.tests["gallery-block"]!, platform: "ios", appId: "org.wordpress", modelId: "model-m",
      caps: { usd: 0.75, ms: 300_000 }, trace: { modelTurn: () => {}, thinking: () => {} }, signal: new AbortController().signal,
    });
    const report = got.report as IntakeReport;
    assert.equal(report.outcome, "ready");
    assert.equal(report.session_id, "sess-i");
    assert.deepEqual(got.usage, { usd: 0.21, ms: 0 });
    assert.equal(got.outcome, "ready");
    assert.equal(got.fault?.class, "usage_limit");
    assert.equal(fs.existsSync(path.join(b.current, "intake-report.json")), false, "the seam writes no file (AC-CA7.3)");
    assert.equal(fake.seen[0]?.options.cwd, path.join(b.current, "intake-agent"));
  });
});
