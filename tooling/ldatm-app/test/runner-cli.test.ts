import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { parseRunArgs } from "../src/args.js";
import { main, type StagePorts } from "../src/cli.js";
import { TRACING_VARIABLES } from "../src/adapters/langgraph/tracing-off.js";
import type { ExecFileFn } from "../src/tools.js";
import { ENGINE_NAMES, LOOP_NAMES, RUNNER_LOCK_FILE, RUNNER_STOP_FILE } from "../src/wire/limits.js";
import { listing, passAll, stageRows } from "./support/advance-bench.js";
import { CommandsBench, withCommands } from "./support/commands-bench.js";
import { APP_DIR } from "./support/scripted-run.js";
import { provisions } from "./support/stand-in-helpers.js";

// Spec ldatm-stage-runner, AC-SR8.4, AC-SR8.5, AC-SR8.7, AC-SR11.2, AC-SR12.1, AC-SR12.3 and AC-SR12.8 (task SR54):
// the command line as one adapter of the command seam. The first argument `run` is the stage runner's; its four
// commands each print one JSON line and exit with DR-AP2's code. The composition root is the real one: the real
// route, wrapper, stage functions and engines. The helpers are stand-ins, the process is made up, and the Author
// stage, where a test reaches it, stops at its own gate before any process is started. No model, no device.

interface Ran {
  code: number;
  /** What the command printed on standard output, one entry a line. */
  out: string[];
  logs: string[];
  /** The one JSON line, parsed. */
  json: () => Record<string, unknown>;
}

/** The stand-ins a test hands the composition root: the bench's helpers, process, signals, timer and sleep. */
function stagePorts(bench: CommandsBench, out: string[]): StagePorts {
  const parts = bench.parts();
  return { check: passAll, helpers: parts.helpers, process: parts.process, stopWatch: parts.stopWatch, sleep: parts.sleep, out: (line) => out.push(line) };
}

/** A helper process counter for the Author stage's own helpers: nothing is started, and each ask is counted. */
function counting(): { execFile: ExecFileFn; spawned: () => number } {
  let spawned = 0;
  return { execFile: async () => ((spawned += 1), { code: 0, stdout: "", stderr: "" }), spawned: () => spawned };
}

async function run(bench: CommandsBench, argv: string[], ports: Parameters<typeof main>[1] = {}): Promise<Ran> {
  const out: string[] = [];
  const logs: string[] = [];
  const code = await main(["run", ...argv], { log: (line) => logs.push(line), ...ports }, stagePorts(bench, out));
  return { code, out, logs, json: () => JSON.parse(out[0] ?? "null") as Record<string, unknown> };
}

const flags = (bench: CommandsBench, ...more: string[]): string[] => ["--subjects-root", bench.subjects, "--model", "model-m", ...more];

test("SR54 (AC-SR8.4): run status prints one JSON line, the status, and exits 0; it changes nothing", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-02-form-served");
    const before = listing(bench.root);
    const ran = await run(bench, ["status", "--run-dir", runDir]);
    assert.equal(ran.code, 0);
    assert.equal(ran.out.length, 1);
    assert.deepEqual(ran.json(), { run_id: "ios-02-form-served", run_dir: runDir, next: "intake", why: null, pause: { stage: "intake", kind: "approval", id: "glance", answered: false }, live: null, stop_requested: false });
    assert.deepEqual(listing(bench.root), before);
    assert.deepEqual(bench.calls, []);
  });
});

test("SR54 (AC-SR8.3, AC-SR8.4): run stop prints one JSON line and exits 0: not_running with no live runner, and requested with the lock id when one is live", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-05-intake-ready");
    const none = await run(bench, ["stop", "--run-dir", runDir]);
    assert.deepEqual([none.code, none.out.length, none.json()], [0, 1, { stop: "not_running" }]);
    assert.equal(fs.existsSync(path.join(runDir, RUNNER_STOP_FILE)), false);
    bench.alive.add(5151);
    bench.lockedBy(5151, "ios-05-intake-ready", "lock-live");
    const live = await run(bench, ["stop", "--run-dir", runDir]);
    assert.deepEqual([live.code, live.out.length, live.json()], [0, 1, { stop: "requested", lock_id: "lock-live" }]);
  });
});

test("SR54 (AC-SR12.3, AC-SR12.8, AC-SR8.5): run resume with no --engine runs langgraph and the result says so; --engine plain runs the plain loop; each prints one JSON line and exits 0 when the run is done", async () => {
  await withCommands(async (bench) => {
    for (const [engine, more] of [["langgraph", []], ["langgraph", ["--engine", "langgraph"]], ["plain", ["--engine", "plain"]]] as const) {
      const runDir = bench.copy("ios-09-replayed");
      const ran = await run(bench, ["resume", "--run-dir", runDir, ...flags(bench, ...more)]);
      assert.equal(ran.code, 0, more.join(" "));
      assert.equal(ran.out.length, 1);
      assert.deepEqual(ran.json(), { ending: "done", run_id: "ios-09-replayed", run_dir: runDir, engine });
      assert.deepEqual(stageRows(runDir), ["report stage_started start", "report stage_ended done stage_done"]);
      assert.equal(fs.existsSync(path.join(bench.runsDir, RUNNER_LOCK_FILE)), false);
      fs.rmSync(runDir, { recursive: true });
    }
    assert.deepEqual(bench.names(), ["build", "schema_check", "build", "schema_check", "build", "schema_check"]);
    // The default engine was loaded, so its tracing switch has run in this process (AC-SR10.2).
    for (const name of TRACING_VARIABLES) assert.equal(process.env[name], "false", name);
  });
});

test("SR54 (AC-SR12.1): --engine naming an engine outside the list ends refused with bad_input and exit 2, before any stage and with nothing written", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-09-replayed");
    const before = listing(bench.root);
    for (const other of ["other", "", "Plain", "langgraph,plain"]) {
      const ran = await run(bench, ["resume", "--run-dir", runDir, ...flags(bench, "--engine", other)]);
      assert.equal(ran.code, 2, other);
      assert.equal(ran.out.length, 1, other);
      assert.equal(ran.json().ending, "refused", other);
      assert.equal(ran.json().why, "bad_input", other);
      for (const name of ENGINE_NAMES) assert.match(String(ran.json().detail), new RegExp(name), other);
    }
    const start = await run(bench, ["start", "--test", "/t.md", "--platform", "ios", ...flags(bench, "--engine", "other")]);
    assert.deepEqual([start.code, start.json().why], [2, "bad_input"]);
    assert.deepEqual(listing(bench.root), before);
    assert.deepEqual(bench.calls, []);
  });
});

test("SR54 (AC-SR8.5, DR-AP2): the exit code follows the result: 5 paused, 2 blocked, 2 refused, 4 an infra stop, each with one JSON line", async () => {
  await withCommands(async (bench) => {
    const paused = await run(bench, ["resume", "--run-dir", bench.copy("ios-02-form-served"), ...flags(bench, "--engine", "plain")]);
    assert.deepEqual([paused.code, paused.out.length, paused.json().ending], [5, 1, "paused"]);
    assert.deepEqual(paused.json().pause, { stage: "intake", kind: "approval", id: "glance", url: "http://127.0.0.1:49200/" });

    const blocked = await run(bench, ["resume", "--run-dir", bench.copy("android-03-not-approved"), ...flags(bench)]);
    assert.deepEqual([blocked.code, blocked.out.length, blocked.json().ending, blocked.json().why, blocked.json().engine], [2, 1, "blocked", "intake_not_approved", "langgraph"]);

    bench.alive.add(5151);
    bench.lockedBy(5151, "another-run");
    const held = await run(bench, ["resume", "--run-dir", bench.copy("ios-09-replayed"), ...flags(bench)]);
    assert.deepEqual([held.code, held.out.length, held.json().ending, held.json().why], [2, 1, "refused", "lock_held"]);
    fs.rmSync(bench.lockFile);

    bench.standIns.provision = (call) => {
      provisions(call.runDir, "failed");
      return { exit: 2 };
    };
    const failed = await run(bench, ["resume", "--run-dir", bench.copy("ios-03a-provision-pending"), ...flags(bench, "--engine", "plain")]);
    assert.deepEqual([failed.code, failed.out.length], [4, 1]);
    assert.deepEqual(failed.json(), { ending: "failed", run_id: "ios-03a-provision-pending", run_dir: path.join(bench.runsDir, "ios-03a-provision-pending"), engine: "plain", stage: "intake", reason: "provision_failed", class: "infra", checks: [], stopped: false });
  });
});

test("SR54 (AC-SR8.4): run start makes the run folder by the helper's preflight and prints the pause as one JSON line, exit 5, for either platform", async () => {
  await withCommands(async (bench) => {
    for (const platform of ["ios", "android"]) {
      const ran = await run(bench, ["start", "--test", "/subjects/tests/sample-flow.md", "--platform", platform, "--profile", "single", ...flags(bench, "--engine", "plain")]);
      const runId = platform === "ios" ? "run-20261220-101112" : "run-20261220-101113";
      assert.deepEqual([ran.code, ran.out.length], [5, 1], platform);
      assert.deepEqual(ran.json(), { ending: "paused", run_id: runId, run_dir: path.join(bench.runsDir, runId), engine: "plain", pause: { stage: "intake", kind: "approval", id: "glance", url: "http://127.0.0.1:49200/" } });
      assert.deepEqual(bench.calls.at(-2)?.args.slice(0, 1), ["preflight"]);
      assert.equal(bench.calls.at(-2)?.args.includes(platform), true);
      bench.clock += 1_000;
    }
    assert.deepEqual(bench.names(), ["preflight", "start", "preflight", "start"]);
  });
});

test("SR54 (AC-SR8.1): a run command whose arguments are not valid prints one JSON line, refused with bad_input, exits 2 and writes nothing", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-09-replayed");
    const before = listing(bench.root);
    const bad: string[][] = [
      [],
      ["bogus"],
      ["status"],
      ["status", "--run-dir", path.join(bench.runsDir, "no-such-run")],
      ["status", "--run-dir", runDir, "--engine", "plain"],
      ["stop"],
      ["resume", "--run-dir", runDir],
      ["resume", "--run-dir", runDir, "--subjects-root", bench.subjects],
      ["resume", "--run-dir", runDir, ...flags(bench, "--wait", "soon")],
      ["resume", "--run-dir", runDir, ...flags(bench, "--wait", "-1")],
      ["resume", "--run-dir", runDir, ...flags(bench, "--resume")],
      ["resume", "--run-dir", path.join(bench.runsDir, "no-such-run"), ...flags(bench)],
      ["resume", runDir, ...flags(bench)],
      ["start", "--platform", "ios", ...flags(bench)],
      ["start", "--test", "/t.md", ...flags(bench)],
      ["start", "--test", "/t.md", "--platform", "windows", ...flags(bench)],
      ["start", "--test", "/t.md", "--platform", "ios", "--profile", "twice", ...flags(bench)],
      ["start", "--test", "/t.md", "--platform", "ios", "--run-dir", runDir, ...flags(bench)],
      ["start", "--test", "/t.md", "--platform", "ios", "--subjects-root", bench.subjects],
    ];
    for (const argv of bad) {
      const ran = await run(bench, argv);
      const what = argv.join(" ");
      assert.equal(ran.code, 2, what);
      assert.equal(ran.out.length, 1, what);
      assert.equal(ran.json().ending, "refused", what);
      assert.equal(ran.json().why, "bad_input", what);
      assert.notEqual(ran.json().detail, "", what);
    }
    assert.deepEqual(listing(bench.root), before);
    assert.deepEqual(bench.calls, []);
    assert.deepEqual(bench.engines, []);
  });
});

test("SR54 (AC-SR11.2): the Author stage the runner calls is the one the composition root builds from the command's flags, whichever loop they name: each loop's own start reaches the gate, and the result is that stage's outcome", async () => {
  await withCommands(async (bench) => {
    const page = path.join(bench.subjects, "page.xml");
    fs.writeFileSync(page, "<hierarchy/>\n");
    const script = path.join(bench.subjects, "story.json");
    fs.writeFileSync(script, JSON.stringify({ schema: 1, segments: [{ start: "first", steps: [{ finalize: true }] }] }));
    // The lean loop plays the app's own hand-written replay file, copied under the subjects root: no endpoint is called.
    const replay = path.join(bench.subjects, "probe.replay.json");
    fs.copyFileSync(path.join(APP_DIR, "test", "fixtures", "lean-probe.replay.json"), replay);
    // The gate's line names what the loop would have called first: a model for a loop that calls one, the loop otherwise.
    const loops: Array<{ more: string[]; says: RegExp }> = [
      { more: ["--model", "model-m"], says: /^refused before any model call: allowlist missing/m },
      { more: ["--model", "model-m", "--loop", String(LOOP_NAMES[0]), "--no-intake"], says: /^refused before any model call: allowlist missing/m },
      { more: ["--model", "scripted", "--loop", "scripted", "--fixture-source", page, "--script", script], says: /^refused before any loop call: allowlist missing/m },
      { more: ["--model", "replay", "--loop", "lean", "--fixture-source", page, "--replay", replay], says: /^refused before any loop call: allowlist missing/m },
    ];
    for (const loop of loops) {
      const runDir = bench.copy("ios-05-intake-ready");
      const helper = counting();
      const before = listing(runDir);
      const ran = await run(bench, ["resume", "--run-dir", runDir, "--subjects-root", bench.subjects, "--engine", "plain", ...loop.more], { execFile: helper.execFile, allowlistPath: path.join(bench.root, "none.txt") });
      const what = loop.more.join(" ");
      // The loop's own start was built and run: it reached the Author stage's gate, which refuses before any process.
      assert.match(ran.logs.join("\n"), loop.says, what);
      assert.equal(helper.spawned(), 0, what);
      assert.deepEqual(ran.json(), { ending: "failed", run_id: "ios-05-intake-ready", run_dir: runDir, engine: "plain", stage: "author", reason: "gate_refused", class: "contract", checks: [], stopped: false }, what);
      assert.equal(ran.code, 2, what);
      assert.deepEqual(listing(runDir), before, "a refused gate writes nothing");
      fs.rmSync(runDir, { recursive: true });
    }
    assert.deepEqual(bench.calls, [], "the runner's own helpers were not asked: the Author stage has its own");
  });
});

test("SR54 (AC-SR11.2, AC-SR8.1): Author flags the loop's own start refuses are refused by the run command too, in the loop's own words, before the lock and any stage", async () => {
  await withCommands(async (bench) => {
    const page = path.join(bench.subjects, "page.xml");
    fs.writeFileSync(page, "<hierarchy/>\n");
    const refusals: Array<{ more: string[]; says: RegExp; fixture?: string }> = [
      { more: ["--model", "model-m", "--loop", "nothing"], says: new RegExp(`--loop nothing: no such loop; the loops are ${LOOP_NAMES.join(", ")}`) },
      { more: ["--model", "model-m", "--replay", page], says: /--replay goes with --loop lean/ },
      { more: ["--model", "scripted", "--loop", "scripted"], says: /--loop scripted needs --fixture-source/ },
      { more: ["--model", "model-m", "--loop", "scripted", "--fixture-source", page], says: /--loop scripted takes --model scripted/ },
      // A resume of a paused Author stage takes no fixture source, as the Author command's own --resume takes none.
      { more: ["--model", "model-m", "--fixture-source", page], says: /--resume does not take --fixture-source/, fixture: "ios-06-ask-open" },
      // ADR 0028, rule 12: the command line never resumes the scripted loop, and the run command is that command line.
      { more: ["--model", "scripted", "--loop", "scripted"], says: /--loop scripted does not take --resume/, fixture: "ios-06-ask-open" },
    ];
    for (const refusal of refusals) {
      const runDir = bench.copy(refusal.fixture ?? "ios-05-intake-ready");
      const before = listing(bench.root);
      const ran = await run(bench, ["resume", "--run-dir", runDir, "--subjects-root", bench.subjects, ...refusal.more]);
      assert.deepEqual([ran.code, ran.out.length, ran.json().ending, ran.json().why], [2, 1, "refused", "bad_input"], refusal.more.join(" "));
      assert.match(String(ran.json().detail), refusal.says);
      assert.deepEqual(listing(bench.root), before);
      fs.rmSync(runDir, { recursive: true });
    }
    // A folder whose Author stage is behind it does not need the Author's flags to be runnable.
    const later = await run(bench, ["resume", "--run-dir", bench.copy("ios-09-replayed"), "--subjects-root", bench.subjects, "--model", "scripted", "--loop", "scripted", "--engine", "plain"]);
    assert.deepEqual([later.code, later.json().ending], [0, "done"]);
  });
});

test("SR54 (AC-SR8.7): without the first argument run, the app's command is the Author command as before: run is not one of its flags, and a run command's flags are not the Author command's", async () => {
  const logs: string[] = [];
  const out: string[] = [];
  const author = await main(["--run-dir", "/nowhere/run", "--subjects-root", "/nowhere", "--model", "model-m", "--loop", "nothing"], { log: (line) => logs.push(line) }, { out: (line) => out.push(line) });
  assert.equal(author, 2);
  assert.match(logs.join("\n"), /--loop nothing: no such loop/);
  assert.equal(out.length, 0, "the Author command prints no JSON line");
  for (const argv of [["--run-dir", "/nowhere/run", "--subjects-root", "/nowhere", "--model", "model-m", "--engine", "plain"], ["--run-dir", "/nowhere/run", "--subjects-root", "/nowhere", "--model", "model-m", "run"], ["status", "--run-dir", "/nowhere/run"]]) {
    const said: string[] = [];
    assert.equal(await main(argv, { log: (line) => said.push(line) }, { out: (line) => out.push(line) }), 2, argv.join(" "));
    assert.equal(said.length, 1, argv.join(" "));
  }
  assert.equal(out.length, 0);
});

test("SR54: the run command's arguments: four commands, each with its own flags, and the closed values checked where they are read", () => {
  assert.deepEqual(parseRunArgs(["status", "--run-dir", "/r/run-1"]), { command: "status", runDir: "/r/run-1" });
  assert.deepEqual(parseRunArgs(["stop", "--run-dir", "/r/run-1"]), { command: "stop", runDir: "/r/run-1" });
  assert.deepEqual(parseRunArgs(["resume", "--run-dir", "/r/run-1", "--subjects-root", "/r", "--model", "m"]), { command: "resume", runDir: "/r/run-1", options: { subjectsRoot: "/r", author: { model: "m" } } });
  assert.deepEqual(parseRunArgs(["resume", "--run-dir", "/r/run-1", "--subjects-root", "/r", "--model", "m", "--engine", "plain", "--wait", "90", "--loop", "lean", "--fixture-source", "/f", "--no-intake", "--script", "/s", "--replay", "/p"]), {
    command: "resume",
    runDir: "/r/run-1",
    options: { subjectsRoot: "/r", engine: "plain", waitSeconds: 90, author: { model: "m", loop: "lean", fixtureSource: "/f", intake: false, script: "/s", replay: "/p" } },
  });
  for (const platform of ["ios", "android"]) {
    assert.deepEqual(parseRunArgs(["start", "--test", "/t.md", "--platform", platform, "--app", "/a", "--env", "/e", "--profile", "rehearsal", "--subjects-root", "/r", "--model", "m"]), {
      command: "start",
      test: "/t.md",
      platform,
      app: "/a",
      env: "/e",
      profile: "rehearsal",
      options: { subjectsRoot: "/r", author: { model: "m" } },
    });
  }
  // The engine's name is carried as written: the command seam checks it against the list (AC-SR12.1).
  assert.equal(parseRunArgs(["resume", "--run-dir", "/r", "--subjects-root", "/r", "--model", "m", "--engine", "other"]).command, "resume");
  for (const bad of [[], ["bogus"], ["status"], ["start", "--test", "/t", "--platform", "tvos", "--subjects-root", "/r", "--model", "m"], ["resume", "--run-dir", "/r", "--subjects-root", "/r", "--model", "m", "--wait", "1e999"]]) {
    assert.throws(() => parseRunArgs(bad), /run /, bad.join(" "));
  }
});
