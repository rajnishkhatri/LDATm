import assert from "node:assert/strict";
import { createHash } from "node:crypto";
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
    const standard = "# Only a git commit changes this file.\nbinaries/ios/WordPress.app\n";
    const cases: Array<{
      name: string;
      body: Record<string, unknown>;
      reason: RegExp;
      run?: string;
      code?: number;
      allow?: string;
    }> = [];

    const other = path.join(box.subjects, "binaries", "ios", "Other.app");
    fs.mkdirSync(other, { recursive: true });
    const evil = path.join(box.subjects, "binaries", "ios", "WordPress.app.evil");
    fs.mkdirSync(evil, { recursive: true });
    const escaped = path.join(outside, "escaped.app");
    fs.mkdirSync(escaped, { recursive: true });
    const link = path.join(box.subjects, "binaries", "ios", "linked.app");
    fs.symlinkSync(escaped, link);

    const outsideRun = path.join(outside, "run-out");
    fs.mkdirSync(outsideRun, { recursive: true });
    const outsideProse = path.join(outside, "prose.md");
    fs.writeFileSync(outsideProse, "outside\n");

    const good = { appPath: box.app, prosePath: box.prose };
    cases.push(
      { name: "app outside the prefix", body: intake({ ...good, appPath: other }), reason: /^app_path is outside the allowlist$/ },
      { name: "WordPress.app.evil", body: intake({ ...good, appPath: evil }), reason: /^app_path is outside the allowlist$/ },
      {
        name: "app symlink escapes the root",
        body: intake({ ...good, appPath: link }),
        reason: /^app_path is outside the subjects root$/,
        allow: "binaries/ios/linked.app\n",
      },
      {
        name: "run folder outside the root",
        body: intake(good),
        run: outsideRun,
        reason: /^run folder is outside the subjects root$/,
      },
      {
        name: "prose outside the root",
        body: intake({ ...good, prosePath: outsideProse }),
        reason: /^test_source\.path is outside the subjects root$/,
      },
      { name: "approved_by not hitl", body: intake({ ...good, approvedBy: "agent" }), reason: /^approval\.approved_by is not hitl$/ },
      { name: "provision pending", body: intake({ ...good, provision: "pending" }), reason: /^provision\.status is not ready$/ },
      { name: "platform android", body: intake({ ...good, platform: "android" }), reason: /^target\.platform is not ios$/ },
      { name: "stop_loss_usd 0", body: intake({ ...good, stopLoss: 0 }), reason: /^policies\.stop_loss_usd is not above 0$/ },
      { name: "invalid intake", body: intake(good), code: 2, reason: /^schema_check refused intake \(exit 2\)$/ },
      {
        name: "absolute allowlist entry",
        body: intake(good),
        allow: `${box.app}\n`,
        reason: /^allowlist entry is not a subjects-root-relative prefix: /,
      },
      {
        name: "allowlist entry with ..",
        body: intake(good),
        allow: "binaries/../../outside\n",
        reason: /^allowlist entry is not a subjects-root-relative prefix: /,
      },
      {
        name: "allowlist prefix that resolves outside the root",
        body: intake(good),
        allow: "binaries/ios/linked.app\nbinaries/ios/WordPress.app\n",
        reason: /^allowlist prefix binaries\/ios\/linked\.app resolves outside the subjects root$/,
      },
    );

    for (const item of cases) {
      // Each case writes its own allowlist, so no case inherits another case's file.
      fs.writeFileSync(box.allow, item.allow ?? standard);
      const runDir = item.run ?? box.run;
      writeIntake(runDir, item.body);
      const seen = spy(item.code ?? 0);
      const decision = await decide({
        runDir,
        subjectsRoot: box.subjects,
        allowlistPath: box.allow,
        pythonCmd: "python3 -B",
        helpersDir: "/helpers",
        execFile: seen.execFile,
      });
      assert.equal(decision.decision, "refuse", item.name);
      assert.match(decision.reason, item.reason, item.name);
      assert.ok(seen.calls.length <= 1, item.name);
      if (seen.calls.length === 1) {
        assert.ok(seen.calls[0].args.some((arg) => arg.endsWith("schema_check.py")), item.name);
        assert.equal(seen.calls[0].args.includes("author_observe_act.py"), false, item.name);
      }
    }

    const badPython = spy();
    fs.writeFileSync(box.allow, standard);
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
    assert.match(bad.reason, /shell metacharacter/);
    assert.equal(badPython.calls.length, 0);

    fs.writeFileSync(box.allow, standard);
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

test("a fixture path outside runs, a folder, a missing file, or an escaping symlink refuses", async () => {
  const box = world();
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), "aa-gate-fix-"));
  try {
    writeIntake(box.run, intake({ appPath: box.app, prosePath: box.prose }));
    const outsideFile = path.join(box.subjects, "prose", "screen.xml");
    fs.writeFileSync(outsideFile, "<hierarchy/>\n");
    const folder = path.join(box.subjects, "runs", "not-a-file");
    fs.mkdirSync(folder);
    const missing = path.join(box.subjects, "runs", "missing.xml");
    const escaped = path.join(outside, "escaped.xml");
    fs.writeFileSync(escaped, "<hierarchy/>\n");
    const link = path.join(box.subjects, "runs", "escape.xml");
    fs.symlinkSync(escaped, link);
    const good = path.join(box.subjects, "runs", "good.xml");
    fs.writeFileSync(good, "<hierarchy/>\n");
    const stayed = path.join(box.subjects, "runs", "stayed.xml");
    fs.writeFileSync(stayed, "<hierarchy/>\n");
    const inner = path.join(box.subjects, "runs", "inner.xml");
    fs.symlinkSync(stayed, inner);

    const cases: Array<{ name: string; fixtureSource: string; reason: RegExp }> = [
      {
        name: "outside runs",
        fixtureSource: outsideFile,
        reason: /^fixture source is not a file inside the subjects root runs directory$/,
      },
      { name: "folder", fixtureSource: folder, reason: /^fixture source is not a file$/ },
      { name: "missing file", fixtureSource: missing, reason: /^fixture source is missing$/ },
      {
        name: "symlink escapes",
        fixtureSource: link,
        reason: /^fixture source is not a file inside the subjects root runs directory$/,
      },
    ];
    for (const item of cases) {
      const seen = spy();
      const decision = await decide({
        runDir: box.run,
        subjectsRoot: box.subjects,
        allowlistPath: box.allow,
        pythonCmd: "python3 -B",
        helpersDir: "/helpers",
        execFile: seen.execFile,
        fixtureSource: item.fixtureSource,
      });
      assert.equal(decision.decision, "refuse", item.name);
      assert.match(decision.reason, item.reason, item.name);
      assert.equal(
        seen.calls.some((call) => call.args.some((arg) => arg.endsWith("author_observe_act.py"))),
        false,
        item.name,
      );
    }

    const allowed = spy();
    const yes = await decide({
      runDir: box.run,
      subjectsRoot: box.subjects,
      allowlistPath: box.allow,
      pythonCmd: "python3 -B",
      helpersDir: "/helpers",
      execFile: allowed.execFile,
      fixtureSource: good,
    });
    assert.equal(yes.decision, "allow");
    if (yes.decision === "allow") assert.equal(yes.fixtureSource, fs.realpathSync(good));

    const linked = spy();
    const kept = await decide({
      runDir: box.run,
      subjectsRoot: box.subjects,
      allowlistPath: box.allow,
      pythonCmd: "python3 -B",
      helpersDir: "/helpers",
      execFile: linked.execFile,
      fixtureSource: inner,
    });
    assert.equal(kept.decision, "allow");
    if (kept.decision === "allow") assert.equal(kept.fixtureSource, fs.realpathSync(stayed));
  } finally {
    fs.rmSync(box.root, { recursive: true, force: true });
    fs.rmSync(outside, { recursive: true, force: true });
  }
});

test("an unreadable fixture or a run folder that already holds author output refuses, and an allowed fixture carries its sha256", async () => {
  const box = world();
  try {
    writeIntake(box.run, intake({ appPath: box.app, prosePath: box.prose }));
    const good = path.join(box.subjects, "runs", "good.xml");
    fs.writeFileSync(good, "<hierarchy/>\n");
    const decideWith = (fixtureSource?: string) =>
      decide({
        runDir: box.run,
        subjectsRoot: box.subjects,
        allowlistPath: box.allow,
        pythonCmd: "python3 -B",
        helpersDir: "/helpers",
        execFile: spy().execFile,
        ...(fixtureSource !== undefined ? { fixtureSource } : {}),
      });

    // The observe handler re-checks these bytes before each spawn.
    const yes = await decideWith(good);
    assert.equal(yes.decision, "allow");
    if (yes.decision === "allow") {
      assert.equal(yes.fixtureSha256, createHash("sha256").update(fs.readFileSync(good)).digest("hex"));
    }

    // A file the helper can't read would fail every observe while the model spends turns.
    const locked = path.join(box.subjects, "runs", "locked.xml");
    fs.writeFileSync(locked, "<hierarchy/>\n");
    fs.chmodSync(locked, 0o000);
    try {
      const no = await decideWith(locked);
      assert.equal(no.decision, "refuse");
      assert.match(no.reason, /^fixture source can't be read/);
    } finally {
      fs.chmodSync(locked, 0o600);
    }

    // AC-AA11.4: an old run folder could end authored or keep an author-session.json.
    for (const name of [
      "author-steps.jsonl",
      "author-plan.json",
      "author-ir.json",
      "author-session.json",
      "author-meta.json",
      "agent-session.json",
      "flow.py",
      "sources",
    ]) {
      const target = path.join(box.run, name);
      if (name === "sources") fs.mkdirSync(target);
      else fs.writeFileSync(target, "{}\n");
      const stale = await decideWith(good);
      assert.equal(stale.decision, "refuse", name);
      assert.equal(stale.reason, `fixture run folder is not fresh: it already holds ${name}`, name);
      fs.rmSync(target, { recursive: true, force: true });
    }

    // The launcher's own files are not author output.
    fs.writeFileSync(path.join(box.run, "launch.log"), "");
    fs.writeFileSync(path.join(box.run, "launch.pid"), "1\n");
    assert.equal((await decideWith(good)).decision, "allow");

    // A live run is not held to this.
    fs.writeFileSync(path.join(box.run, "author-steps.jsonl"), "");
    assert.equal((await decideWith()).decision, "allow");
  } finally {
    fs.rmSync(box.root, { recursive: true, force: true });
  }
});

test("AP70 (AC-AP6.12): the gate reads the author's files and the platforms with a device adapter from the contract table", async () => {
  const box = world();
  try {
    writeIntake(box.run, intake({ appPath: box.app, prosePath: box.prose }));
    const good = path.join(box.subjects, "runs", "good.xml");
    fs.writeFileSync(good, "<hierarchy/>\n");
    const decideWith = (over: { contractPath?: string; fixtureSource?: string }) =>
      decide({
        runDir: box.run,
        subjectsRoot: box.subjects,
        allowlistPath: box.allow,
        pythonCmd: "python3 -B",
        helpersDir: "/helpers",
        execFile: spy().execFile,
        ...over,
      });
    // Files the gate's own copy never listed: the table's list is read.
    for (const name of ["run-events.jsonl", "helper-calls.jsonl", "pause-state.json", "seal-manifest.json"]) {
      fs.writeFileSync(path.join(box.run, name), "{}\n");
      const stale = await decideWith({ fixtureSource: good });
      assert.equal(stale.reason, `fixture run folder is not fresh: it already holds ${name}`, name);
      fs.rmSync(path.join(box.run, name));
    }
    // A made-up table: android has a device adapter and ios has none.
    const table = JSON.parse(fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "../../../ldatm-skills-bundle/_ldatm/schemas/stage-contract.json"), "utf8")) as { device_adapters: string[] };
    table.device_adapters = ["android"];
    const madeUp = path.join(box.root, "stage-contract.json");
    fs.writeFileSync(madeUp, JSON.stringify(table));
    const ios = await decideWith({ contractPath: madeUp });
    assert.equal(ios.reason, "target.platform is not android");
    writeIntake(box.run, intake({ appPath: box.app, prosePath: box.prose, platform: "android" }));
    assert.equal((await decideWith({ contractPath: madeUp })).decision, "allow");
    // A table that can't be read refuses.
    const none = await decideWith({ contractPath: path.join(box.root, "missing.json") });
    assert.equal(none.decision, "refuse");
    assert.match(none.reason, /^the stage contract table can't be read/);
  } finally {
    fs.rmSync(box.root, { recursive: true, force: true });
  }
});
