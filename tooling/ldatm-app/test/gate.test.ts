import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { decide, type ExecFileFn } from "../src/gate.js";

type Call = { file: string; args: readonly string[]; options: { shell: boolean } };

function spy(code = 0): { execFile: ExecFileFn; calls: Call[] } {
  const calls: Call[] = [];
  const execFile: ExecFileFn = async (file, args, options) => {
    calls.push({ file, args, options });
    return { code, stdout: code === 0 ? "OK intake\n" : "", stderr: code === 0 ? "" : "INVALID intake\n" };
  };
  return { execFile, calls };
}

function intake(over: {
  appPath: string;
  prosePath: string;
  platform?: string;
  approvedBy?: string;
  provision?: string;
  stopLoss?: number;
}): Record<string, unknown> {
  return {
    schema_version: "1.0",
    run_id: "run-20261208-aa",
    started_at: "2026-12-08T00:00:00Z",
    finished_at: "2026-12-08T00:00:01Z",
    duration_s: 1,
    test_source: { kind: "prose", path: over.prosePath },
    target: {
      platform: over.platform ?? "ios",
      app_path: over.appPath,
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
      stop_loss_usd: over.stopLoss ?? 25,
    },
    approval: {
      approved_by: over.approvedBy ?? "hitl",
      approved_at: "2026-12-08T00:00:00Z",
      channel: "http_post",
    },
    provision: {
      status: over.provision ?? "ready",
      pins_verified: true,
      pin_deviations: [],
      session_boot_s: 1,
    },
  };
}

function world(): {
  root: string;
  subjects: string;
  app: string;
  run: string;
  prose: string;
  allow: string;
} {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "aa-gate-"));
  const subjects = path.join(root, "subjects");
  const app = path.join(subjects, "binaries", "ios", "WordPress.app");
  fs.mkdirSync(app, { recursive: true });
  const run = path.join(subjects, "runs", "run-1");
  fs.mkdirSync(run, { recursive: true });
  const prose = path.join(subjects, "prose", "case.md");
  fs.mkdirSync(path.dirname(prose), { recursive: true });
  fs.writeFileSync(prose, "Open the editor.\n");
  const allow = path.join(root, "subjects-allowlist.txt");
  fs.writeFileSync(allow, "# Only a git commit changes this file.\nbinaries/ios/WordPress.app\n");
  return { root, subjects, app, run, prose, allow };
}

function writeIntake(run: string, body: Record<string, unknown>): void {
  fs.writeFileSync(path.join(run, "intake.json"), `${JSON.stringify(body)}\n`);
}

test("the committed allowlist names WordPress.app and says a git commit changes it", () => {
  const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
  const file = path.resolve(appDir, "../../.ldatm/subjects-allowlist.txt");
  const text = fs.readFileSync(file, "utf8");
  assert.match(text, /git commit/);
  const entries = text
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "" && !line.startsWith("#"));
  assert.deepEqual(entries, ["binaries/ios/WordPress.app"]);
});

test("a missing, unreadable, or comments-only allowlist refuses with zero spawns", async () => {
  const box = world();
  try {
    const missing = spy();
    const missingDecision = await decide({
      runDir: box.run,
      subjectsRoot: box.subjects,
      allowlistPath: path.join(box.root, "missing.txt"),
      pythonCmd: "python3 -B",
      helpersDir: "/helpers",
      execFile: missing.execFile,
    });
    assert.equal(missingDecision.decision, "refuse");
    assert.equal(missing.calls.length, 0);

    const unreadablePath = path.join(box.root, "unreadable.txt");
    fs.writeFileSync(unreadablePath, "binaries/ios/WordPress.app\n");
    fs.chmodSync(unreadablePath, 0o000);
    const unreadable = spy();
    try {
      const unreadableDecision = await decide({
        runDir: box.run,
        subjectsRoot: box.subjects,
        allowlistPath: unreadablePath,
        pythonCmd: "python3 -B",
        helpersDir: "/helpers",
        execFile: unreadable.execFile,
      });
      assert.equal(unreadableDecision.decision, "refuse");
      assert.equal(unreadable.calls.length, 0);
    } finally {
      fs.chmodSync(unreadablePath, 0o644);
    }

    fs.writeFileSync(box.allow, "# only a comment\n\n");
    const comments = spy();
    const commentsDecision = await decide({
      runDir: box.run,
      subjectsRoot: box.subjects,
      allowlistPath: box.allow,
      pythonCmd: "python3 -B",
      helpersDir: "/helpers",
      execFile: comments.execFile,
    });
    assert.equal(commentsDecision.decision, "refuse");
    assert.equal(comments.calls.length, 0);
  } finally {
    fs.rmSync(box.root, { recursive: true, force: true });
  }
});

test("path, field, and schema refusals spawn at most schema_check and an allowed fixture allows", async () => {
  const box = world();
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), "aa-gate-out-"));
  try {
    const cases: Array<{ name: string; prepare: () => { runDir: string; subjects: string; code: number } }> = [];

    const other = path.join(box.subjects, "binaries", "ios", "Other.app");
    fs.mkdirSync(other, { recursive: true });
    const evil = path.join(box.subjects, "binaries", "ios", "WordPress.app.evil");
    fs.mkdirSync(evil, { recursive: true });
    const escaped = path.join(outside, "escaped.app");
    fs.mkdirSync(escaped, { recursive: true });
    const link = path.join(box.subjects, "binaries", "ios", "linked.app");
    fs.symlinkSync(escaped, link);
    fs.writeFileSync(box.allow, "# Only a git commit changes this file.\nbinaries/ios/WordPress.app\n");

    const outsideRun = path.join(outside, "run-out");
    fs.mkdirSync(outsideRun, { recursive: true });
    const outsideProse = path.join(outside, "prose.md");
    fs.writeFileSync(outsideProse, "outside\n");

    function stage(name: string, body: Record<string, unknown>, run = box.run, code = 0): void {
      cases.push({
        name,
        prepare: () => {
          writeIntake(run, body);
          return { runDir: run, subjects: box.subjects, code };
        },
      });
    }

    stage("app outside the prefix", intake({ appPath: other, prosePath: box.prose }));
    stage("WordPress.app.evil", intake({ appPath: evil, prosePath: box.prose }));
    cases.push({
      name: "symlink escapes the root",
      prepare: () => {
        fs.writeFileSync(box.allow, "# Only a git commit changes this file.\nbinaries/ios/linked.app\n");
        writeIntake(box.run, intake({ appPath: link, prosePath: box.prose }));
        return { runDir: box.run, subjects: box.subjects, code: 0 };
      },
    });
    cases.push({
      name: "run folder outside the root",
      prepare: () => {
        writeIntake(outsideRun, intake({ appPath: box.app, prosePath: box.prose }));
        return { runDir: outsideRun, subjects: box.subjects, code: 0 };
      },
    });
    stage("prose outside the root", intake({ appPath: box.app, prosePath: outsideProse }));
    stage("approved_by not hitl", intake({ appPath: box.app, prosePath: box.prose, approvedBy: "agent" }));
    stage("provision pending", intake({ appPath: box.app, prosePath: box.prose, provision: "pending" }));
    stage("platform android", intake({ appPath: box.app, prosePath: box.prose, platform: "android" }));
    stage("stop_loss_usd 0", intake({ appPath: box.app, prosePath: box.prose, stopLoss: 0 }));
    stage("invalid intake", intake({ appPath: box.app, prosePath: box.prose }), box.run, 2);

    for (const item of cases) {
      const prepared = item.prepare();
      const seen = spy(prepared.code ?? 0);
      const decision = await decide({
        runDir: prepared.runDir,
        subjectsRoot: prepared.subjects,
        allowlistPath: box.allow,
        pythonCmd: "python3 -B",
        helpersDir: "/helpers",
        execFile: seen.execFile,
      });
      assert.equal(decision.decision, "refuse", item.name);
      assert.ok(seen.calls.length <= 1, item.name);
      if (seen.calls.length === 1) {
        assert.ok(seen.calls[0].args.some((arg) => arg.endsWith("schema_check.py")), item.name);
        assert.equal(seen.calls[0].args.includes("author_observe_act.py"), false, item.name);
      }
    }

    const badPython = spy();
    writeIntake(box.run, intake({ appPath: box.app, prosePath: box.prose }));
    const bad = await decide({
      runDir: box.run,
      subjectsRoot: box.subjects,
      allowlistPath: box.allow,
      pythonCmd: "python3 -B; rm",
      helpersDir: "/helpers",
      execFile: badPython.execFile,
    });
    assert.equal(bad.decision, "refuse");
    assert.equal(badPython.calls.length, 0);

    fs.writeFileSync(box.allow, "# Only a git commit changes this file.\nbinaries/ios/WordPress.app\n");
    writeIntake(box.run, intake({ appPath: box.app, prosePath: box.prose }));
    const allowed = spy(0);
    const yes = await decide({
      runDir: box.run,
      subjectsRoot: box.subjects,
      allowlistPath: box.allow,
      pythonCmd: "python3 -B",
      helpersDir: "/helpers",
      execFile: allowed.execFile,
    });
    assert.equal(yes.decision, "allow");
    assert.equal(allowed.calls.length, 1);
    assert.equal(allowed.calls[0].options.shell, false);
    assert.equal(allowed.calls[0].file, "python3");
    assert.equal(allowed.calls[0].args[0], "-B");
    assert.ok(allowed.calls[0].args[1].endsWith(`${path.sep}schema_check.py`));
    assert.deepEqual(allowed.calls[0].args.slice(2), ["check", "intake", path.join(box.run, "intake.json")]);
  } finally {
    fs.rmSync(box.root, { recursive: true, force: true });
    fs.rmSync(outside, { recursive: true, force: true });
  }
});
