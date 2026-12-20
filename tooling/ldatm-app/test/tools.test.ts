import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { SCRIPTED_LABEL, scriptedLoop } from "../src/adapters/scripted/loop.js";
import { readBinding } from "../src/binding.js";
import { parseAuthorArgs } from "../src/args.js";
import { runClaudeEnded } from "./support/claude-run.js";
import { writeSessionRecord } from "../src/session-record.js";
import { drive } from "../src/stages/drive.js";
import { TOOL_DESCRIPTIONS, callTool, type ExecFileFn, type ToolContext } from "../src/tools.js";
import { HELPERS_DIR } from "./support/contract.js";
import { fakeHelpers, flag } from "./support/fake-helpers.js";
import { argv as worldArgv, handTimer, inWorld, result, scripted } from "./support/world.js";

type Call = { file: string; args: readonly string[]; options: { shell: boolean; input?: string } };

function harness(run: string): { ctx: ToolContext; calls: Call[] } {
  const calls: Call[] = [];
  const execFile: ExecFileFn = async (file, args, options) => {
    calls.push({ file, args, options });
    return { code: 0, stdout: "", stderr: "" };
  };
  const ctx: ToolContext = {
    runDir: run,
    helpersDir: "/helpers",
    pythonCmd: "python3 -B",
    appiumPython: "/opt/venv/bin/python -B",
    modelId: "ldatm-test-model",
    ledgerPath: "/subjects/ledger/authored.jsonl",
    intake: {
      target: { login_profile: null },
      credentials: { keys_present: ["WP_ADMIN_PASS"] },
    },
    execFile,
  };
  return { ctx, calls };
}

/** An intake for `stamp` with `test_source.path` set to `testPath`, or with no `test_source` when it is undefined. */
function stampIntake(testPath?: unknown): ToolContext["intake"] {
  const intake: Record<string, unknown> = { target: { login_profile: null }, credentials: { keys_present: [] } };
  if (testPath !== undefined) intake.test_source = { kind: "prose", path: testPath };
  return intake as ToolContext["intake"];
}

/** A harness whose fake spawn records what `author-meta.json` held at the moment of the spawn. */
function stampHarness(run: string, testPath?: unknown): { ctx: ToolContext; calls: Call[]; metaAtSpawn: Array<string | null> } {
  const { ctx, calls } = harness(run);
  const metaAtSpawn: Array<string | null> = [];
  const meta = path.join(run, "author-meta.json");
  ctx.execFile = async (file, args, options) => {
    calls.push({ file, args, options });
    metaAtSpawn.push(fs.existsSync(meta) ? fs.readFileSync(meta, "utf8") : null);
    return { code: 0, stdout: "", stderr: "" };
  };
  ctx.intake = stampIntake(testPath);
  return { ctx, calls, metaAtSpawn };
}

function runDir(): string {
  return fs.mkdtempSync(path.join(os.tmpdir(), "aa-tools-"));
}

const SECURE = "XCUIElementTypeSecureTextField";

/** What an act that names a prose step declares (AC-AS10.1(d)). */
const DECLARED = { expect: "leave", confidence: 0.9, reason: "the visible label" } as const;

/** Appends one observe row, the shape `ladder_index.candidate_table` gives each candidate (only the fields AC-AA8.4 reads). */
function writeObserve(run: string, stepIndex: number, candidates: Array<{ candidate_id: string; type: string }>): void {
  fs.appendFileSync(
    path.join(run, "author-steps.jsonl"),
    `${JSON.stringify({ phase: "observe", step_index: stepIndex, candidates })}\n`,
  );
}

function sha256(file: string): string {
  return createHash("sha256").update(fs.readFileSync(file)).digest("hex");
}

function flagValue(args: readonly string[], flag: string): string | undefined {
  const joined = args.find((arg) => arg.startsWith(`${flag}=`));
  if (joined !== undefined) return joined.slice(flag.length + 1);
  const index = args.indexOf(flag);
  return index === -1 ? undefined : args[index + 1];
}

test("spawns are execFile arrays and interpreters keep their -B prefix", async () => {
  const run = runDir();
  const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
  const binding = readBinding(appDir);
  try {
    const stamp = harness(run);
    await callTool("stamp", {}, { ...stamp.ctx, intake: stampIntake("/corpus/seed-test.md") });
    assert.equal(stamp.calls.length, 1);
    assert.equal(Array.isArray(stamp.calls[0].args), true);
    assert.equal(stamp.calls[0].options.shell, false);
    assert.equal(stamp.calls[0].file, "python3");
    assert.equal(stamp.calls[0].args[0], "-B");
    assert.ok(stamp.calls[0].args[1].endsWith(`${path.sep}author_stamp.py`));
    assert.equal(stamp.calls[0].args[2], "stamp");

    const observe = harness(run);
    observe.ctx.appiumPython = binding.appium_python;
    observe.ctx.helpersDir = binding.helpers_dir;
    await callTool("observe", { step_index: 1 }, observe.ctx);
    assert.equal(observe.calls.length, 1);
    assert.equal(observe.calls[0].options.shell, false);
    assert.ok(observe.calls[0].file.includes(`${path.sep}appium-venv${path.sep}`));
    assert.ok(observe.calls[0].file.endsWith(`${path.sep}python`));
    assert.equal(observe.calls[0].args[0], "-B");
    assert.ok(observe.calls[0].args[1].endsWith(`${path.sep}author_observe_act.py`));
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("a binding value with a shell metacharacter throws before any spawn", async () => {
  const run = runDir();
  try {
    for (const pythonCmd of ["python3;id", "python3 | cat", "python3 $HOME", 'python3 "x"']) {
      const box = harness(run);
      box.ctx.pythonCmd = pythonCmd;
      await assert.rejects(() => callTool("lint", {}, box.ctx), /shell metacharacter/);
      assert.equal(box.calls.length, 0);
    }
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("observe xml, an unknown key, and both text fields refuse with zero spawns", async () => {
  const run = runDir();
  try {
    for (const [name, input] of [
      ["observe", { step_index: 1, xml: "/tmp/page.xml" }],
      ["act", { step_index: 1, candidate_id: "c1", rung: "id", gesture: "type", text_env: "NOT_A_KEY" }],
      ["act", { step_index: 1, candidate_id: "c1", rung: "id", gesture: "type", text: "hello", text_env: "WP_ADMIN_PASS" }],
    ] as const) {
      const box = harness(run);
      const result = await callTool(name, input, box.ctx);
      assert.equal(box.calls.length, 0, name);
      assert.notEqual(result.exit_code, 0);
    }
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("AC-AA8.4: a key name is typed only into a secure text field from the latest observe of its step", async () => {
  const keyed = { step_index: 1, candidate_id: "c1", rung: "id", gesture: "type", text_env: "WP_ADMIN_PASS", prose_ref: 1, ...DECLARED } as const;
  const refusedCases: Array<[string, (run: string) => void]> = [
    ["a plain text field", (run) => writeObserve(run, 1, [{ candidate_id: "c1", type: "XCUIElementTypeTextField" }])],
    ["a candidate missing from that observe", (run) => writeObserve(run, 1, [{ candidate_id: "c2", type: SECURE }])],
    ["no observe of that step", (run) => writeObserve(run, 0, [{ candidate_id: "c1", type: SECURE }])],
    ["no author-steps.jsonl at all", () => {}],
    [
      "an earlier secure row and a later plain row for the step",
      (run) => {
        writeObserve(run, 1, [{ candidate_id: "c1", type: SECURE }]);
        writeObserve(run, 1, [{ candidate_id: "c1", type: "XCUIElementTypeTextField" }]);
      },
    ],
    [
      "a line that is not JSON",
      (run) => {
        writeObserve(run, 1, [{ candidate_id: "c1", type: SECURE }]);
        fs.appendFileSync(path.join(run, "author-steps.jsonl"), "{not json\n");
      },
    ],
  ];
  for (const [label, setup] of refusedCases) {
    const run = runDir();
    try {
      setup(run);
      const box = harness(run);
      const result = await callTool("act", keyed, box.ctx);
      assert.equal(box.calls.length, 0, label);
      assert.notEqual(result.exit_code, 0, label);
      assert.match(result.error ?? "", /no helper was spawned/, label);
    } finally {
      fs.rmSync(run, { recursive: true, force: true });
    }
  }

  const run = runDir();
  try {
    writeObserve(run, 1, [{ candidate_id: "c1", type: "XCUIElementTypeTextField" }]);
    writeObserve(run, 1, [
      { candidate_id: "c0", type: "XCUIElementTypeTextField" },
      { candidate_id: "c1", type: SECURE },
    ]);
    const secure = harness(run);
    await callTool("act", keyed, secure.ctx);
    assert.equal(secure.calls.length, 1);
    assert.equal(flagValue(secure.calls[0].args, "--text-env"), "WP_ADMIN_PASS");

    // Non-secret text on a plain field is not affected.
    const plain = harness(run);
    await callTool("act", { step_index: 1, candidate_id: "c0", rung: "id", gesture: "type", text: "hello", prose_ref: 1, ...DECLARED }, plain.ctx);
    assert.equal(plain.calls.length, 1);
    assert.equal(flagValue(plain.calls[0].args, "--text"), "hello");
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("stamp adds --profile only when a profile is set, and finalize names the model and the binding's ledger", async () => {
  const run = runDir();
  try {
    const plain = harness(run);
    plain.ctx.intake = stampIntake("/corpus/seed-test.md");
    await callTool("stamp", {}, plain.ctx);
    assert.equal(plain.calls[0].args.includes("--profile"), false);

    const profiled = harness(run);
    profiled.ctx.intake = {
      target: { login_profile: "/tmp/pin-login.json" },
      credentials: { keys_present: [] },
      test_source: { path: "/corpus/seed-test.md" },
    };
    await callTool("stamp", {}, profiled.ctx);
    assert.equal(flagValue(profiled.calls[0].args, "--profile"), "/tmp/pin-login.json");

    const fin = harness(run);
    await callTool("finalize", {}, fin.ctx);
    const args = fin.calls[0].args;
    // The agent is the loop's label: ADR 0028 FF-28.8, below, replaces ADR 0021's check of a fixed flag here.
    assert.equal(flagValue(args, "--model"), "ldatm-test-model");
    // AC-IB7.3: finalize seals onto the ledger the binding names; the run folder never chooses it.
    assert.equal(flagValue(args, "--ledger"), "/subjects/ledger/authored.jsonl");
    assert.equal(args.filter((arg) => arg === "--ledger").length, 1);
    assert.equal(args.includes("cursor"), false);
    assert.equal(args.includes("claude"), false);
    for (const box of [plain, profiled, fin]) {
      assert.equal(box.calls[0].args.filter((arg) => arg === "--run-dir").length, 1);
      assert.equal(flagValue(box.calls[0].args, "--run-dir"), run);
    }
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("write_plan spawns nothing and act flags use the plan table", async () => {
  const run = runDir();
  try {
    const planBox = harness(run);
    const plan = {
      steps: [{ step_index: 0, prose: "tap create", candidate_id: "c1", authored_rung: "id" }],
    };
    await callTool("write_plan", plan, planBox.ctx);
    assert.equal(planBox.calls.length, 0);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(run, "author-plan.json"), "utf8")), plan);

    const act = harness(run);
    await callTool(
      "act",
      {
        step_index: 2,
        candidate_id: "c9",
        rung: "text",
        gesture: "tap",
        prose_ref: 1,
        ...DECLARED,
        text: "hello",
        finished_query: "Saved",
        in_progress_query: "Saving",
        expected_count: 3,
        end_state_block_query: "block",
        server_check: "not_checked",
        completion_claim: true,
        write_claim: false,
      },
      act.ctx,
    );
    const args = act.calls[0].args;
    assert.equal(args.includes("--step_index"), false);
    assert.equal(flagValue(args, "--step-index"), "2");
    assert.equal(flagValue(args, "--candidate-id"), "c9");
    assert.equal(flagValue(args, "--rung"), "text");
    assert.equal(flagValue(args, "--gesture"), "tap");
    assert.equal(flagValue(args, "--text"), "hello");
    assert.equal(flagValue(args, "--text-env"), undefined);
    assert.equal(flagValue(args, "--finished-query"), "Saved");
    assert.equal(flagValue(args, "--in-progress-query"), "Saving");
    assert.equal(flagValue(args, "--expected-count"), "3");
    assert.equal(flagValue(args, "--end-state-block-query"), "block");
    assert.equal(flagValue(args, "--server-check"), "not_checked");
    assert.equal(args.includes("--completion-claim"), true);
    assert.equal(args[args.indexOf("--completion-claim") + 1]?.startsWith("--") ?? true, true);
    assert.equal(args.includes("--write-claim"), false);
    assert.equal(args.filter((arg) => arg === "--run-dir").length, 1);
    // Each act value is one argv item, so a value that starts with "-" cannot read as an option.
    assert.equal(args.includes("--text=hello"), true);
    assert.equal(args.includes("--text"), false);

    const dashed = harness(run);
    await callTool(
      "act",
      { step_index: 0, candidate_id: "-c1", rung: "id", gesture: "type", text: "--draft -10%", finished_query: "-x", prose_ref: 1, ...DECLARED },
      dashed.ctx,
    );
    const dashedArgs = dashed.calls[0].args;
    assert.equal(dashedArgs.includes("--candidate-id=-c1"), true);
    assert.equal(dashedArgs.includes("--text=--draft -10%"), true);
    assert.equal(dashedArgs.includes("--finished-query=-x"), true);

    // AC-AA8.4: a key name needs the candidate to be a secure text field in the latest observe of its step.
    writeObserve(run, 0, [{ candidate_id: "c1", type: SECURE }]);
    const keyed = harness(run);
    await callTool("act", { step_index: 0, candidate_id: "c1", rung: "id", gesture: "type", text_env: "WP_ADMIN_PASS", prose_ref: 1, ...DECLARED }, keyed.ctx);
    assert.equal(flagValue(keyed.calls[0].args, "--text-env"), "WP_ADMIN_PASS");
    assert.equal(flagValue(keyed.calls[0].args, "--text"), undefined);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("observe and act return the appended jsonl line, none, or an error over 64 KiB", async () => {
  const run = runDir();
  try {
    const observeCalls: Call[] = [];
    const observeExec: ExecFileFn = async (file, args, options) => {
      observeCalls.push({ file, args, options });
      fs.appendFileSync(
        path.join(run, "author-steps.jsonl"),
        `${JSON.stringify({ phase: "observe", candidate_id: "c-line" })}\n`,
      );
      return { code: 0, stdout: "", stderr: "" };
    };
    const observe = await callTool("observe", { step_index: 0 }, { ...harness(run).ctx, execFile: observeExec });
    assert.deepEqual(observe.record, { phase: "observe", candidate_id: "c-line" });

    const actCalls: Call[] = [];
    const actExec: ExecFileFn = async (file, args, options) => {
      actCalls.push({ file, args, options });
      fs.appendFileSync(
        path.join(run, "author-steps.jsonl"),
        `${JSON.stringify({ phase: "act", committed: false })}\n`,
      );
      return { code: 2, stdout: "", stderr: "" };
    };
    const act = await callTool(
      "act",
      { step_index: 0, candidate_id: "c-line", rung: "id", gesture: "tap", prose_ref: 1, ...DECLARED },
      { ...harness(run).ctx, execFile: actExec },
    );
    assert.equal(act.exit_code, 2);
    assert.deepEqual(act.record, { phase: "act", committed: false });

    const none = await callTool("observe", { step_index: 1 }, harness(run).ctx);
    assert.equal("record" in none, false);

    const marker = "MARKER70";
    const huge = JSON.stringify({ phase: "observe", marker, pad: "x".repeat(70 * 1024) });
    assert.ok(Buffer.byteLength(huge) > 64 * 1024);
    const hugeExec: ExecFileFn = async () => {
      fs.appendFileSync(path.join(run, "author-steps.jsonl"), `${huge}\n`);
      return { code: 0, stdout: "", stderr: "" };
    };
    const oversized = await callTool("observe", { step_index: 2 }, { ...harness(run).ctx, execFile: hugeExec });
    assert.equal("record" in oversized, false);
    assert.match(oversized.error ?? "", /64 KiB/);
    assert.equal(JSON.stringify(oversized).includes(marker), false);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("a fixture observe passes one xml path and a fixture act records four keys without spawning", async () => {
  const run = runDir();
  const fixture = path.join(run, "screen.xml");
  fs.writeFileSync(fixture, "<hierarchy/>\n");
  const actInput = { step_index: 3, candidate_id: "c-named", rung: "text", gesture: "tap" as const };
  const namedAct = { ...actInput, prose_ref: 1, ...DECLARED };
  try {
    const observe = harness(run);
    observe.ctx.fixtureSource = fixture;
    observe.ctx.fixtureSha256 = sha256(fixture);
    await callTool("observe", { step_index: 0 }, observe.ctx);
    const xmls = observe.calls[0].args.filter((arg) => arg === "--xml" || arg.startsWith("--xml="));
    assert.equal(xmls.length, 1);
    assert.equal(flagValue(observe.calls[0].args, "--xml"), fixture);

    const sent = harness(run);
    sent.ctx.fixtureSource = fixture;
    sent.ctx.fixtureSha256 = sha256(fixture);
    const modelXml = await callTool("observe", { step_index: 0, xml: fixture }, sent.ctx);
    assert.equal(sent.calls.length, 0);
    assert.notEqual(modelXml.exit_code, 0);

    const literal = harness(run);
    literal.ctx.fixtureSource = fixture;
    const typed = await callTool("act", { ...namedAct, text: "hello" }, literal.ctx);
    assert.equal(literal.calls.length, 0);
    assert.notEqual(typed.exit_code, 0);
    assert.match(typed.error ?? "", /recorded screen and no device/);
    assert.deepEqual(typed.fixtureAct, actInput);
    assert.deepEqual(Object.keys(typed.fixtureAct ?? {}).sort(), ["candidate_id", "gesture", "rung", "step_index"]);
    assert.equal(JSON.stringify(typed).includes("hello"), false);

    // AC-AA8.4 runs before the fixture record (AC-AA11.3): a key name needs a secure field in the latest observe of its step.
    writeObserve(run, 3, [
      { candidate_id: "c-named", type: SECURE },
      { candidate_id: "c-plain", type: "XCUIElementTypeTextField" },
    ]);
    const keyed = harness(run);
    keyed.ctx.fixtureSource = fixture;
    const secret = await callTool("act", { ...namedAct, text_env: "WP_ADMIN_PASS" }, keyed.ctx);
    assert.equal(keyed.calls.length, 0);
    assert.deepEqual(secret.fixtureAct, actInput);
    assert.equal(JSON.stringify(secret).includes("WP_ADMIN_PASS"), false);

    writeSessionRecord(run, {
      session_id: "sess-fix",
      model_id: "model-m",
      turn_count: 1,
      spend_usd: 0,
      ended_by: "ended_without_finalize",
      tool_calls: [{ name: "act", exit_code: 2, input: { text: "hello", text_env: "WP_ADMIN_PASS" } }],
      fixture_acts: [typed.fixtureAct ?? actInput, secret.fixtureAct ?? actInput],
    });
    const raw = fs.readFileSync(path.join(run, "agent-session.json"), "utf8");
    assert.equal(raw.includes("hello"), false);
    assert.equal(raw.includes("WP_ADMIN_PASS"), false);
    const body = JSON.parse(raw) as { fixture_acts?: unknown };
    assert.deepEqual(body.fixture_acts, [actInput, actInput]);

    for (const input of [
      { ...namedAct, text: "hello", text_env: "WP_ADMIN_PASS" },
      { ...namedAct, text_env: "NOT_A_KEY" },
      { ...namedAct, candidate_id: "c-plain", text_env: "WP_ADMIN_PASS" },
    ]) {
      const refused = harness(run);
      refused.ctx.fixtureSource = fixture;
      const result = await callTool("act", input, refused.ctx);
      assert.equal(refused.calls.length, 0);
      assert.equal(result.fixtureAct, undefined);
    }
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("a fixture observe re-checks the fixture bytes, and a changed or unhashed fixture spawns nothing", async () => {
  const run = runDir();
  const fixture = path.join(run, "screen.xml");
  fs.writeFileSync(fixture, "<hierarchy/>\n");
  const gated = sha256(fixture);
  try {
    const same = harness(run);
    same.ctx.fixtureSource = fixture;
    same.ctx.fixtureSha256 = gated;
    await callTool("observe", { step_index: 0 }, same.ctx);
    assert.equal(same.calls.length, 1);

    // A runner fault, not a refusal: the run ends rather than observing another screen.
    fs.writeFileSync(fixture, '<hierarchy changed="1"/>\n');
    const changed = harness(run);
    changed.ctx.fixtureSource = fixture;
    changed.ctx.fixtureSha256 = gated;
    await assert.rejects(callTool("observe", { step_index: 0 }, changed.ctx), /fixture source changed after the gate/);
    assert.equal(changed.calls.length, 0);

    const unhashed = harness(run);
    unhashed.ctx.fixtureSource = fixture;
    await assert.rejects(callTool("observe", { step_index: 0 }, unhashed.ctx), /fixture source/);
    assert.equal(unhashed.calls.length, 0);

    fs.rmSync(fixture);
    const gone = harness(run);
    gone.ctx.fixtureSource = fixture;
    gone.ctx.fixtureSha256 = gated;
    await assert.rejects(callTool("observe", { step_index: 0 }, gone.ctx), /fixture source/);
    assert.equal(gone.calls.length, 0);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("a fixture act or plan refuses a candidate_id that reads as a secret or a key name, and records nothing", async () => {
  const run = runDir();
  const fixture = path.join(run, "screen.xml");
  try {
    // AC-AA9.2 and AC-AA11.3: agent-session.json never holds a secret-like value or a key name.
    for (const candidateId of ["WP_ADMIN_PASS", "password=hunter2", "API_TOKEN=abc"]) {
      const acted = harness(run);
      acted.ctx.fixtureSource = fixture;
      const result = await callTool("act", { step_index: 0, candidate_id: candidateId, rung: "id", gesture: "tap" }, acted.ctx);
      assert.equal(acted.calls.length, 0, candidateId);
      assert.notEqual(result.exit_code, 0, candidateId);
      assert.equal(result.fixtureAct, undefined, candidateId);
      assert.equal(JSON.stringify(result).includes(candidateId), false, candidateId);

      const planned = harness(run);
      planned.ctx.fixtureSource = fixture;
      const plan = await callTool(
        "write_plan",
        { steps: [{ step_index: 0, prose: "Tap it.", candidate_id: candidateId, authored_rung: "id" }] },
        planned.ctx,
      );
      assert.notEqual(plan.exit_code, 0, candidateId);
      assert.equal(plan.fixturePlan, undefined, candidateId);
      assert.equal(fs.existsSync(path.join(run, "author-plan.json")), false, candidateId);
      assert.equal(JSON.stringify(plan).includes(candidateId), false, candidateId);
    }

    // On a live run the act line goes to author-steps.jsonl, and the helper's own argv check applies.
    const live = harness(run);
    await callTool("act", { step_index: 0, candidate_id: "WP_ADMIN_PASS", rung: "id", gesture: "tap", prose_ref: 1, ...DECLARED }, live.ctx);
    assert.equal(live.calls.length, 1);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("a fixture write_plan hands its candidate_ids to the session record, and a live one does not", async () => {
  const run = runDir();
  try {
    const steps = [
      { step_index: 0, prose: "Open the palette.", candidate_id: "c3", authored_rung: "id" },
      { step_index: 1, prose: "Pick Default.", candidate_id: "c45", authored_rung: "text" },
    ];
    const fixture = harness(run);
    fixture.ctx.fixtureSource = path.join(run, "screen.xml");
    const planned = await callTool("write_plan", { steps }, fixture.ctx);
    assert.equal(planned.exit_code, 0);
    assert.deepEqual(planned.fixturePlan, { candidate_ids: ["c3", "c45"] });
    assert.equal(fixture.calls.length, 0);

    const live = harness(run);
    const plain = await callTool("write_plan", { steps }, live.ctx);
    assert.equal(plain.exit_code, 0);
    assert.equal(plain.fixturePlan, undefined);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("stamp writes a draft author-meta.json named after the intake's test file before it spawns (AC-AA4.6)", async () => {
  const run = runDir();
  try {
    const stamp = stampHarness(run, "/corpus/ldatm-seed-tests/seed8-self-hosted-login.md");
    const result = await callTool("stamp", {}, stamp.ctx);
    assert.equal(result.exit_code, 0);
    assert.equal(stamp.calls.length, 1);
    assert.equal(stamp.metaAtSpawn.length, 1);
    assert.deepEqual(JSON.parse(stamp.metaAtSpawn[0] ?? "null"), { script_path: "seed8-self-hosted-login.py", status: "draft" });
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("stamp leaves an existing author-meta.json byte for byte and still spawns (AC-AA4.6)", async () => {
  const run = runDir();
  try {
    const meta = path.join(run, "author-meta.json");
    const before = '{"script_path": "chosen-earlier.py", "status": "draft", "note": 1}\n';
    fs.writeFileSync(meta, before);
    const stamp = stampHarness(run, "/corpus/seed8-self-hosted-login.md");
    await callTool("stamp", {}, stamp.ctx);
    assert.equal(stamp.calls.length, 1);
    assert.equal(fs.readFileSync(meta, "utf8"), before);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("stamp refuses without spawning or writing when the intake gives no usable script name (AC-AA4.5)", async () => {
  for (const testPath of [undefined, "", 42, "/corpus/replay_runtime.md", "/corpus/Replay_Runtime.md"]) {
    const run = runDir();
    try {
      const stamp = stampHarness(run, testPath);
      const result = await callTool("stamp", {}, stamp.ctx);
      const label = JSON.stringify(testPath ?? null);
      assert.equal(stamp.calls.length, 0, label);
      assert.notEqual(result.exit_code, 0, label);
      assert.match(result.error ?? "", /test_source\.path/, label);
      assert.equal(fs.existsSync(path.join(run, "author-meta.json")), false, label);
    } finally {
      fs.rmSync(run, { recursive: true, force: true });
    }
  }
});

test("F23: act with prose_ref declares expect, confidence and a one-line reason, or no helper is spawned (AC-AS10.1(d))", async () => {
  const run = runDir();
  try {
    const base = { step_index: 1, candidate_id: "c1", rung: "id", gesture: "tap", prose_ref: 1 };
    const full = { ...base, ...DECLARED };
    const without = (key: string): Record<string, unknown> => Object.fromEntries(Object.entries(full).filter(([name]) => name !== key));
    const cases: Array<[string, Record<string, unknown>, string[]]> = [
      ["none of the three", base, ["expect", "confidence", "reason"]],
      ["no expect", without("expect"), ["expect"]],
      ["no confidence", without("confidence"), ["confidence"]],
      ["no reason", without("reason"), ["reason"]],
      ["an expect that is neither leave nor stay", { ...full, expect: "maybe" }, ["expect"]],
      ["a confidence above 1", { ...full, confidence: 1.5 }, ["confidence"]],
      ["a confidence that is no number", { ...full, confidence: "high" }, ["confidence"]],
      ["a blank reason", { ...full, reason: "  " }, ["reason"]],
      ["a reason of two lines", { ...full, reason: "the label\nand the place" }, ["reason"]],
    ];
    for (const [label, input, fields] of cases) {
      const box = harness(run);
      const result = await callTool("act", input, box.ctx);
      assert.equal(box.calls.length, 0, label);
      assert.notEqual(result.exit_code, 0, label);
      assert.match(result.error ?? "", /^act refused: /, label);
      for (const field of ["expect", "confidence", "reason"]) {
        assert.equal(new RegExp(`\\b${field} \\(`).test(result.error ?? ""), fields.includes(field), `${label}: ${field}: ${result.error}`);
      }
      assert.ok((result.error ?? "").includes("Repeat the call with the field put right."), label);
    }
    // A complete act spawns, and a helper act, which tries no word, needs none of the three.
    for (const input of [full, { step_index: 1, candidate_id: "c1", rung: "id", gesture: "tap", helper: "return" }]) {
      const box = harness(run);
      await callTool("act", input, box.ctx);
      assert.equal(box.calls.length, 1, JSON.stringify(input));
    }
    assert.match(TOOL_DESCRIPTIONS.act, /With prose_ref, also give expect \(leave or stay\), confidence \(0 to 1\) and reason \(one line\)/);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("act free text goes on stdin, and exactly one of prose_ref and helper is required (AC-AS10.1, AC-AS10.2, AC-AS10.4)", async () => {
  const run = runDir();
  try {
    const box = harness(run);
    const reason = "the visible label";
    const instruction = "Tap the quoted Go";
    await callTool(
      "act",
      { step_index: 1, candidate_id: "c1", rung: "id", gesture: "tap", prose_ref: 1, expect: "leave", confidence: 0.9, reason, instruction },
      box.ctx,
    );
    const args = box.calls[0]?.args ?? [];
    const joined = args.join("\n");
    assert.equal(joined.includes(reason), false);
    assert.equal(joined.includes(instruction), false);
    assert.deepEqual(JSON.parse(box.calls[0].options.input ?? "{}"), { reason, instruction });
    assert.equal(args.includes("--free-text=-"), true);

    for (const input of [
      { step_index: 1, candidate_id: "c1", rung: "id", gesture: "tap" },
      { step_index: 1, candidate_id: "c1", rung: "id", gesture: "tap", prose_ref: 1, ...DECLARED, helper: "probe" },
    ]) {
      const refused = harness(run);
      const result = await callTool("act", input, refused.ctx);
      assert.equal(refused.calls.length, 0);
      assert.notEqual(result.exit_code, 0);
    }

    const secret = harness(run);
    const hidden = await callTool(
      "act",
      { step_index: 1, candidate_id: "c1", rung: "id", gesture: "type", prose_ref: 1, ...DECLARED, text: "password: hunter2" },
      secret.ctx,
    );
    assert.equal(secret.calls.length, 0);
    assert.notEqual(hidden.exit_code, 0);
    assert.equal(JSON.stringify(hidden).includes("hunter2"), false);

    const description = TOOL_DESCRIPTIONS.act;
    assert.equal(description.includes("Try candidates"), true);
    assert.equal(description.includes("Probe once"), true);
    assert.equal(/ask (the person|which|for a word you should try)/i.test(description), false);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("probe_for reaches the helper as one --probe-for=<pair> item, so a word that starts with - is not an option", async () => {
  const run = runDir();
  try {
    const box = harness(run);
    const probeFor = ["E", "-My Site"];
    await callTool(
      "act",
      { step_index: 1, candidate_id: "c1", rung: "id", gesture: "tap", helper: "probe", probe_for: probeFor, confidence: 0.8 },
      box.ctx,
    );
    const args = box.calls[0]?.args ?? [];
    assert.deepEqual(args.filter((item) => item.startsWith("--probe-for")), [`--probe-for=${JSON.stringify(probeFor)}`]);
    assert.equal(args.includes("-My Site"), false);
    // The helper's own parser reads the argv the app sends; run_act is replaced, so nothing runs.
    const act = args.slice(args.indexOf("act"));
    const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
    const parsed = execFileSync(
      "python3",
      [
        "-B",
        "-c",
        "import json,sys\nsys.path.insert(0,'tooling/ldatm-skills-bundle/_ldatm')\nimport author_observe_act as m\nseen={}\nm.run_act=lambda *a,**k: seen.update(k) or 0\nm.main(json.load(sys.stdin))\nprint(json.dumps(seen.get('probe_for')))",
      ],
      { cwd: root, input: JSON.stringify(act), encoding: "utf8" },
    ).trim();
    assert.deepEqual(JSON.parse(parsed), probeFor);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});

test("ADR 0028 FF-28.8: finalize gets the loop's label: ldatm-app/scripted through the scripted loop, and exactly ldatm-app through the Claude loop", async () => {
  // The scripted loop, through the driver over the port.
  await inWorld(async (box) => {
    const helpers = fakeHelpers();
    const loop = scriptedLoop({ schema: 1, segments: [{ start: "first", steps: [{ finalize: true }] }] });
    const ran = await drive({
      args: parseAuthorArgs(worldArgv(box)),
      loop,
      loopName: "scripted",
      helpers: { execFile: helpers.execFile, allowlistPath: box.allowlist, pythonCmd: "python3", appiumPython: "python3", helpersDir: HELPERS_DIR },
      caps: { turns: 150, readTurns: 6, spendCap: (usd: number) => usd },
      rows: () => {},
    })(async () => true, new AbortController().signal);
    assert.equal(ran.exit, 0);
    const fin = helpers.calls.find((call) => call.sub === "finalize");
    assert.equal(flag(fin?.args ?? [], "--agent"), SCRIPTED_LABEL);
  });
  // The Claude loop, through the runner.
  await inWorld(async (box) => {
    const helpers = fakeHelpers();
    const query = scripted(async function* (call) {
      await call("finalize");
      yield result("success");
    }).query;
    const ran = await runClaudeEnded(parseAuthorArgs(worldArgv(box)), { execFile: helpers.execFile, query, timer: handTimer().timer, allowlistPath: box.allowlist, log: () => {} });
    assert.equal(ran.exit, 0);
    const fin = helpers.calls.find((call) => call.sub === "finalize");
    assert.equal(flag(fin?.args ?? [], "--agent"), "ldatm-app");
  });
  // The tool context: a label it is given, and ldatm-app when it is given none.
  const run = runDir();
  try {
    const plain = harness(run);
    await callTool("finalize", {}, plain.ctx);
    assert.equal(flagValue(plain.calls[0].args, "--agent"), "ldatm-app");
    const labelled = harness(run);
    labelled.ctx.agent = SCRIPTED_LABEL;
    await callTool("finalize", {}, labelled.ctx);
    assert.equal(flagValue(labelled.calls[0].args, "--agent"), SCRIPTED_LABEL);
  } finally {
    fs.rmSync(run, { recursive: true, force: true });
  }
});
