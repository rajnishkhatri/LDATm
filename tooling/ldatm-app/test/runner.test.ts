import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import type { ExecFileFn } from "../src/gate.js";
import { parseAuthorArgs, runAuthor, type LoopEvent } from "../src/runner.js";

function world(): { root: string; subjects: string; run: string } {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "aa-runner-"));
  const subjects = path.join(root, "subjects");
  const app = path.join(subjects, "binaries", "ios", "WordPress.app");
  fs.mkdirSync(app, { recursive: true });
  const run = path.join(subjects, "runs", "run-1");
  fs.mkdirSync(run, { recursive: true });
  const prose = path.join(subjects, "prose", "case.md");
  fs.mkdirSync(path.dirname(prose), { recursive: true });
  fs.writeFileSync(prose, "Open the editor.\n");
  const intake = {
    schema_version: "1.0",
    run_id: "run-20261208-aa",
    started_at: "2026-12-08T00:00:00Z",
    finished_at: "2026-12-08T00:00:01Z",
    duration_s: 1,
    test_source: { kind: "prose", path: prose },
    target: {
      platform: "ios",
      app_path: app,
      device_name: "iPhone 16",
      udid: "SIM-UDID-1",
      platform_version: "18.0",
      appium_url: "http://127.0.0.1:4723",
      login_profile: null,
    },
    credentials: { env_path: "/tmp/.env", keys_present: ["WP_ADMIN_PASS"] },
    run_profile: "single",
    policies: {
      on_subject_unreachable: "stop",
      on_unlocated_step: "resolve_studio",
      on_weaker_rung: "amber_continue",
      stop_loss_minutes: 60,
      stop_loss_usd: 25,
    },
    approval: { approved_by: "hitl", approved_at: "2026-12-08T00:00:00Z", channel: "http_post" },
    provision: { status: "ready", pins_verified: true, pin_deviations: [], session_boot_s: 1 },
  };
  fs.writeFileSync(path.join(run, "intake.json"), `${JSON.stringify(intake)}\n`);
  return { root, subjects, run };
}

function spy(): { execFile: ExecFileFn; calls: number } {
  const state = { calls: 0 };
  const execFile: ExecFileFn = async () => {
    state.calls += 1;
    return { code: 0, stdout: "OK intake\n", stderr: "" };
  };
  return { execFile, get calls() { return state.calls; } } as { execFile: ExecFileFn; calls: number };
}

function meta(run: string): { status?: string; failure_reason?: string } {
  const file = path.join(run, "author-meta.json");
  if (!fs.existsSync(file)) return {};
  return JSON.parse(fs.readFileSync(file, "utf8")) as { status?: string; failure_reason?: string };
}

function session(run: string): { ended_by?: string } {
  return JSON.parse(fs.readFileSync(path.join(run, "agent-session.json"), "utf8")) as { ended_by?: string };
}

test("parseArgs takes run-dir, subjects-root and model", () => {
  assert.deepEqual(parseAuthorArgs(["--run-dir", "/r", "--subjects-root", "/s", "--model", "m"]), {
    runDir: "/r",
    subjectsRoot: "/s",
    model: "m",
  });
});

test("a refused gate exits 2 with no loop and at most one schema_check", async () => {
  const box = world();
  const seen = spy();
  let loops = 0;
  try {
    const before = fs.readFileSync(path.join(box.run, "intake.json"));
    const code = await runAuthor(
      { runDir: box.run, subjectsRoot: box.subjects, model: "model-m" },
      {
        execFile: seen.execFile,
        allowlistPath: path.join(box.root, "missing-allowlist.txt"),
        loop: () => {
          loops += 1;
          return (async function* () {})();
        },
      },
    );
    assert.equal(code, 2);
    assert.equal(loops, 0);
    assert.ok(seen.calls <= 1);
    assert.equal(fs.existsSync(path.join(box.run, "agent-session.json")), false);
    assert.deepEqual(fs.readFileSync(path.join(box.run, "intake.json")), before);
  } finally {
    fs.rmSync(box.root, { recursive: true, force: true });
  }
});

test("scripted endings follow the plan", async () => {
  const cases: Array<{
    name: string;
    events: LoopEvent[];
    expectCode: number;
    ended?: string;
    reason?: string;
    metaUntouched?: string;
    pulls?: number;
  }> = [
    {
      name: "authored",
      events: [
        { type: "tool", name: "finalize", exit_code: 0, stdout: "", meta_reason: null },
        { type: "result", subtype: "success", session_id: "sess-a", num_turns: 4, total_cost_usd: 1.5, is_error: false, result: "done" },
      ],
      expectCode: 0,
      ended: "authored",
    },
    {
      name: "resolve_studio",
      events: [
        { type: "tool", name: "observe", exit_code: 4, stdout: "resolve_studio: blind control\n", meta_reason: null },
        { type: "tool", name: "act", exit_code: 0, stdout: "", meta_reason: null },
      ],
      expectCode: 3,
      ended: "resolve_studio",
      reason: "resolve_studio: blind control",
      pulls: 1,
    },
    {
      name: "login_profile_miss",
      events: [
        {
          type: "tool",
          name: "stamp",
          exit_code: 2,
          stdout: `${JSON.stringify({ reason: "login_profile_miss: steps", result: "refused" })}\n`,
          meta_reason: null,
        },
        { type: "tool", name: "finalize", exit_code: 0, stdout: "", meta_reason: null },
      ],
      expectCode: 3,
      ended: "login_profile_miss",
      reason: "login_profile_miss: steps",
      pulls: 1,
    },
    {
      name: "no_progress",
      events: [{ type: "tool", name: "act", exit_code: 3, stdout: "", meta_reason: "no_progress: breaker" }],
      expectCode: 3,
      ended: "no_progress",
      metaUntouched: `${JSON.stringify({ status: "attempted_and_failed", failure_reason: "no_progress: breaker" })}\n`,
      pulls: 1,
    },
    {
      name: "max_turns",
      events: [{ type: "result", subtype: "error_max_turns", session_id: "sess-t", num_turns: 150, total_cost_usd: 2 }],
      expectCode: 3,
      ended: "max_turns",
      reason: "max_turns: 150",
    },
    {
      name: "stop_loss_usd",
      events: [{ type: "result", subtype: "error_max_budget_usd", session_id: "sess-b", num_turns: 3, total_cost_usd: 24 }],
      expectCode: 3,
      ended: "stop_loss_usd",
      reason: "stop_loss_usd: 24 of 24",
    },
    {
      name: "ended_without_finalize",
      events: [{ type: "result", subtype: "success", session_id: "sess-e", num_turns: 2, total_cost_usd: 0.2, is_error: false, result: "stopped" }],
      expectCode: 3,
      ended: "ended_without_finalize",
      reason: "no_progress: loop ended without finalize",
    },
  ];

  for (const item of cases) {
    const box = world();
    const seen = spy();
    if (item.metaUntouched) fs.writeFileSync(path.join(box.run, "author-meta.json"), item.metaUntouched);
    const before = fs.readFileSync(path.join(box.run, "intake.json"));
    let pulls = 0;
    try {
      const code = await runAuthor(
        { runDir: box.run, subjectsRoot: box.subjects, model: "model-m" },
        {
          execFile: seen.execFile,
          loop: () =>
            (async function* () {
              for (const event of item.events) {
                pulls += 1;
                yield event;
              }
            })(),
        },
      );
      assert.equal(code, item.expectCode, item.name);
      if (item.pulls !== undefined) assert.equal(pulls, item.pulls, item.name);
      if (item.ended) assert.equal(session(box.run).ended_by, item.ended, item.name);
      if (item.name === "authored") assert.equal(fs.existsSync(path.join(box.run, "author-meta.json")), false);
      if (item.metaUntouched) {
        assert.equal(fs.readFileSync(path.join(box.run, "author-meta.json"), "utf8"), item.metaUntouched, item.name);
      } else if (item.reason) {
        assert.equal(meta(box.run).failure_reason, item.reason, item.name);
        assert.equal(meta(box.run).status, "attempted_and_failed", item.name);
      }
      assert.deepEqual(fs.readFileSync(path.join(box.run, "intake.json")), before, item.name);
    } finally {
      fs.rmSync(box.root, { recursive: true, force: true });
    }
  }
});

test("a fake clock at 62 minutes aborts and a thrown error exits 1", async () => {
  const clock = world();
  const seen = spy();
  let nowCalls = 0;
  let loops = 0;
  try {
    const before = fs.readFileSync(path.join(clock.run, "intake.json"));
    const code = await runAuthor(
      { runDir: clock.run, subjectsRoot: clock.subjects, model: "model-m" },
      {
        execFile: seen.execFile,
        now: () => {
          nowCalls += 1;
          return nowCalls === 1 ? 0 : 62 * 60 * 1000;
        },
        loop: () => {
          loops += 1;
          return (async function* () {})();
        },
      },
    );
    assert.equal(code, 3);
    assert.equal(loops, 0);
    assert.equal(meta(clock.run).failure_reason, "stop_loss_minutes: 62");
    assert.equal(session(clock.run).ended_by, "stop_loss_minutes");
    assert.deepEqual(fs.readFileSync(path.join(clock.run, "intake.json")), before);
  } finally {
    fs.rmSync(clock.root, { recursive: true, force: true });
  }

  const kept = world();
  const keptSpy = spy();
  const original = `${JSON.stringify({ status: "attempted_and_failed", failure_reason: "no_progress: helper" })}\n`;
  fs.writeFileSync(path.join(kept.run, "author-meta.json"), original);
  let keptNow = 0;
  try {
    const code = await runAuthor(
      { runDir: kept.run, subjectsRoot: kept.subjects, model: "model-m" },
      {
        execFile: keptSpy.execFile,
        now: () => {
          keptNow += 1;
          return keptNow === 1 ? 0 : 62 * 60 * 1000;
        },
        loop: () => (async function* () {})(),
      },
    );
    assert.equal(code, 3);
    assert.equal(fs.readFileSync(path.join(kept.run, "author-meta.json"), "utf8"), original);
    assert.equal(session(kept.run).ended_by, "stop_loss_minutes");
  } finally {
    fs.rmSync(kept.root, { recursive: true, force: true });
  }

  const boom = world();
  const boomSpy = spy();
  try {
    const before = fs.readFileSync(path.join(boom.run, "intake.json"));
    const code = await runAuthor(
      { runDir: boom.run, subjectsRoot: boom.subjects, model: "model-m" },
      {
        execFile: boomSpy.execFile,
        loop: () => {
          throw new Error("sdk down");
        },
      },
    );
    assert.equal(code, 1);
    assert.equal(meta(boom.run).failure_reason, "no_progress: runner_error Error");
    assert.equal(session(boom.run).ended_by, "runner_error");
    assert.deepEqual(fs.readFileSync(path.join(boom.run, "intake.json")), before);
  } finally {
    fs.rmSync(boom.root, { recursive: true, force: true });
  }
});
