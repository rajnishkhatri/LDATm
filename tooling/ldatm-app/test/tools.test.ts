import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { readBinding } from "../src/binding.js";
import { callTool, type ExecFileFn, type ToolContext } from "../src/tools.js";

type Call = { file: string; args: readonly string[]; options: { shell: boolean } };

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
    intake: {
      target: { login_profile: null },
      credentials: { keys_present: ["WP_ADMIN_PASS"] },
    },
    execFile,
  };
  return { ctx, calls };
}

function runDir(): string {
  return fs.mkdtempSync(path.join(os.tmpdir(), "aa-tools-"));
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
    await callTool("stamp", {}, { ...stamp.ctx, intake: { target: { login_profile: null }, credentials: { keys_present: [] } } });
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

test("stamp adds --profile only when a profile is set, and finalize names ldatm-app", async () => {
  const run = runDir();
  try {
    const plain = harness(run);
    await callTool("stamp", {}, plain.ctx);
    assert.equal(plain.calls[0].args.includes("--profile"), false);

    const profiled = harness(run);
    profiled.ctx.intake = {
      target: { login_profile: "/tmp/pin-login.json" },
      credentials: { keys_present: [] },
    };
    await callTool("stamp", {}, profiled.ctx);
    assert.equal(flagValue(profiled.calls[0].args, "--profile"), "/tmp/pin-login.json");

    const fin = harness(run);
    await callTool("finalize", {}, fin.ctx);
    const args = fin.calls[0].args;
    assert.equal(flagValue(args, "--agent"), "ldatm-app");
    assert.equal(flagValue(args, "--model"), "ldatm-test-model");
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
      { step_index: 0, candidate_id: "-c1", rung: "id", gesture: "type", text: "--draft -10%", finished_query: "-x" },
      dashed.ctx,
    );
    const dashedArgs = dashed.calls[0].args;
    assert.equal(dashedArgs.includes("--candidate-id=-c1"), true);
    assert.equal(dashedArgs.includes("--text=--draft -10%"), true);
    assert.equal(dashedArgs.includes("--finished-query=-x"), true);

    const keyed = harness(run);
    await callTool("act", { step_index: 0, candidate_id: "c1", rung: "id", gesture: "type", text_env: "WP_ADMIN_PASS" }, keyed.ctx);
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
      { step_index: 0, candidate_id: "c-line", rung: "id", gesture: "tap" },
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
