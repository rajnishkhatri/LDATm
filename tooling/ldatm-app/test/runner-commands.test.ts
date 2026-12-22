import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import type { RunResult, RunStatus, StartInput } from "../src/ports/run-commands.js";
import type { StageFn } from "../src/ports/stage.js";
import { engineNamed, exitCodeOf } from "../src/runner/commands.js";
import { readStop } from "../src/runner/stop.js";
import { HELPER_CAPS_MS, RUNNER_STOP_FILE } from "../src/wire/limits.js";
import { listing, stageRows } from "./support/advance-bench.js";
import { CommandsBench, OPTIONS, ROUTING, withCommands } from "./support/commands-bench.js";
import { RUN_FIXTURES } from "./support/run-fixtures.js";
import { approves } from "./support/stand-in-helpers.js";

// Spec ldatm-stage-runner, AC-SR8.1 to AC-SR8.3, AC-SR8.5, AC-SR8.6 and DR-SR8 (task SR53): the command seam over the
// advance. `start` makes the run folder by the intake helper's preflight and advances; `resume` advances a folder,
// whoever made it; `stop` writes one file; `status` reads files and nothing else. The helpers are stand-ins, the
// process is made up, and every folder is a temporary one.

const STATUS_KEYS = ["live", "next", "pause", "run_dir", "run_id", "stop_requested", "why"];

const START = (bench: CommandsBench, over: Partial<StartInput> = {}): StartInput => ({ test: bench.prose, platform: "ios", options: OPTIONS(bench.subjects, { engine: "plain" }), ...over });

const neverAuthor: StageFn = async () => {
  throw new Error("the Author stage was not expected to run");
};

// ---- status ----

test("SR53 (AC-SR8.2): for every fixture folder, status changes no file, no listing and no time, runs no helper, builds no stage and asks for no engine, and it says what the route says", async () => {
  await withCommands(async (bench) => {
    const commands = bench.commands();
    for (const fixture of RUN_FIXTURES) {
      const runDir = bench.copy(fixture.name);
      const before = [listing(runDir), listing(bench.runsDir)];
      const status = await commands.status({ runDir });
      assert.deepEqual([listing(runDir), listing(bench.runsDir)], before, fixture.name);
      assert.deepEqual(Object.keys(status).sort(), STATUS_KEYS, fixture.name);
      assert.equal(status.run_id, fixture.name);
      assert.equal(status.run_dir, runDir);
      assert.equal(status.next, fixture.route.next, fixture.name);
      assert.equal(status.why, fixture.route.why ?? null, fixture.name);
      assert.deepEqual(status.pause === null ? null : { stage: status.pause.stage, kind: status.pause.kind, id: status.pause.id }, fixture.pause, fixture.name);
      assert.equal(status.live, null, fixture.name);
      assert.equal(status.stop_requested, false, fixture.name);
    }
    assert.deepEqual(bench.calls, []);
    assert.deepEqual(bench.engines, []);
    assert.equal(bench.composed, 0);
    assert.deepEqual(bench.said, []);
  });
});

test("SR53 (DR-SR8): status says whether an open pause was answered where the run folder's files show it: an unanswered form is false, an answered ask or review is true, and a pause whose files can't say is null", async () => {
  await withCommands(async (bench) => {
    const commands = bench.commands();
    const answered = async (runDir: string): Promise<boolean | null | undefined> => (await commands.status({ runDir })).pause?.answered;
    for (const platform of ["ios", "android"]) {
      assert.equal(await answered(bench.copy(`${platform}-02-form-served`)), false, platform);

      const ask = bench.copy(`${platform}-06-ask-open`);
      assert.equal(await answered(ask), false, platform);
      fs.mkdirSync(path.join(ask, "asks"));
      fs.writeFileSync(path.join(ask, "asks", "ask-1.json"), "{}\n");
      assert.equal(await answered(ask), false, "a request with no answer");
      fs.writeFileSync(path.join(ask, "asks", "ask-1.answer.json"), JSON.stringify({ choice: "A", text: "the answer's own words" }));
      assert.equal(await answered(ask), true, "the first form's answer");
      // A second form of the same ask is the newest: its answer is the one that counts.
      fs.writeFileSync(path.join(ask, "asks", "ask-1.t2.json"), "{}\n");
      assert.equal(await answered(ask), false, "the second form is open");
      fs.writeFileSync(path.join(ask, "asks", "ask-1.t2.answer.json"), "{}\n");
      assert.equal(await answered(ask), true, "the second form's answer");
      // AC-SR8.6: no answer text is in a status.
      assert.equal(JSON.stringify(await commands.status({ runDir: ask })).includes("own words"), false);

      const review = bench.copy(`${platform}-06-review-open`);
      assert.equal(await answered(review), false, platform);
      fs.writeFileSync(path.join(review, "review-decision.json"), "{}\n");
      assert.equal(await answered(review), true, platform);
      fs.rmSync(ask, { recursive: true });
      fs.rmSync(review, { recursive: true });
    }
    // A pause of the kind `unavailable` has no form that could be answered, and an id that is no ask's id names no file.
    const odd = bench.copy("ios-06-ask-open");
    const state = path.join(odd, "pause-state.json");
    fs.writeFileSync(state, JSON.stringify({ open: { kind: "unavailable", id: "ask-1" } }));
    assert.equal(await answered(odd), null);
    fs.writeFileSync(state, JSON.stringify({ open: { kind: "ask", id: "../../outside" } }));
    assert.equal(await answered(odd), null);
  });
});

test("SR53 (DR-SR8): status shows the live runner of this run and whether its stop was asked; a lock of a dead process, or of another run, is no live runner of this one", async () => {
  await withCommands(async (bench) => {
    const commands = bench.commands();
    const runDir = bench.copy("ios-05-intake-ready");
    const live = async (): Promise<Pick<RunStatus, "live" | "stop_requested">> => {
      const { live: one, stop_requested } = await commands.status({ runDir });
      return { live: one, stop_requested };
    };
    bench.alive.add(5151);
    bench.lockedBy(5151, "ios-05-intake-ready", "lock-a");
    assert.deepEqual(await live(), { live: { lock_id: "lock-a", pid: 5151, since: "2026-12-20T10:00:00.000Z" }, stop_requested: false });
    // A stop request that names an earlier runner's lock id is not this runner's.
    fs.writeFileSync(path.join(runDir, RUNNER_STOP_FILE), JSON.stringify({ schema: 1, lock_id: "lock-0", requested_at: "2026-12-20T09:00:00.000Z" }));
    assert.equal((await live()).stop_requested, false);
    fs.writeFileSync(path.join(runDir, RUNNER_STOP_FILE), JSON.stringify({ schema: 1, lock_id: "lock-a", requested_at: "2026-12-20T10:00:01.000Z" }));
    assert.equal((await live()).stop_requested, true);

    bench.lockedBy(5151, "another-run", "lock-a");
    assert.deepEqual(await live(), { live: null, stop_requested: false });
    bench.alive.delete(5151);
    bench.lockedBy(5151, "ios-05-intake-ready", "lock-a");
    assert.deepEqual(await live(), { live: null, stop_requested: false });
    assert.equal(JSON.parse(fs.readFileSync(bench.lockFile, "utf8")).pid, 5151, "status takes over no lock");
  });
});

test("SR53 (AC-SR8.1): status of a folder that is not there is refused as bad input, and nothing is made", async () => {
  await withCommands(async (bench) => {
    await assert.rejects(bench.commands().status({ runDir: path.join(bench.runsDir, "no-such-run") }), (error: Error) => error.name === "BadInput");
    assert.deepEqual(fs.readdirSync(bench.runsDir), []);
  });
});

// ---- stop ----

test("SR53 (AC-SR8.3): stop with no live runner of the run answers not_running and writes nothing; with one it writes the one stop file, whole, naming that runner's lock id, and signals nothing", async () => {
  await withCommands(async (bench) => {
    const commands = bench.commands();
    const runDir = bench.copy("ios-05-intake-ready");
    const before = [listing(runDir), listing(bench.runsDir)];
    assert.deepEqual(await commands.stop({ runDir }), { stop: "not_running" });
    bench.lockedBy(999, "ios-05-intake-ready");
    assert.deepEqual(await commands.stop({ runDir }), { stop: "not_running" }, "a lock of a process that is gone");
    fs.rmSync(bench.lockFile);
    assert.deepEqual([listing(runDir), listing(bench.runsDir)], before);
    bench.alive.add(5151);
    bench.lockedBy(5151, "another-run");
    assert.deepEqual(await commands.stop({ runDir }), { stop: "not_running" }, "the live runner is another run's");
    assert.equal(fs.existsSync(path.join(runDir, RUNNER_STOP_FILE)), false);
    assert.deepEqual(await commands.stop({ runDir: path.join(bench.runsDir, "no-such-run") }), { stop: "not_running" });

    bench.lockedBy(5151, "ios-05-intake-ready", "lock-live");
    const names = fs.readdirSync(runDir);
    assert.deepEqual(await commands.stop({ runDir }), { stop: "requested", lock_id: "lock-live" });
    assert.deepEqual(fs.readdirSync(runDir).filter((name) => !names.includes(name)), [RUNNER_STOP_FILE], "one file and nothing else");
    assert.deepEqual(readStop(runDir), { schema: 1, lock_id: "lock-live", requested_at: "2026-12-20T10:11:12.000Z" });
    assert.equal(JSON.parse(fs.readFileSync(bench.lockFile, "utf8")).lock_id, "lock-live", "the lock is the runner's to release");
    assert.deepEqual(bench.calls, []);
    assert.deepEqual(bench.engines, []);
  });
});

// ---- start ----

test("SR53 (DR-SR8, plan §3): start names a new run folder by the second, makes it by the intake helper's preflight once, under the lock, and advances: the form is served and the result is the pause with the form's address", async () => {
  await withCommands(async (bench) => {
    let lockAtPreflight: unknown = null;
    bench.standIns.preflight = (call) => {
      lockAtPreflight = JSON.parse(fs.readFileSync(bench.lockFile, "utf8"));
      fs.mkdirSync(call.runDir);
      fs.writeFileSync(path.join(call.runDir, "preflight.json"), "{}\n");
    };
    const result = await bench.commands().start(START(bench, { app: "/subjects/apps/Sample.app", env: "/subjects/sample.env", profile: "rehearsal" }));
    const runDir = path.join(bench.runsDir, "run-20261220-101112");
    assert.deepEqual(result, { ending: "paused", run_id: "run-20261220-101112", run_dir: runDir, engine: "plain", pause: { stage: "intake", kind: "approval", id: "glance", url: "http://127.0.0.1:49200/" } });
    assert.equal(exitCodeOf(result), 5);
    assert.deepEqual(bench.names(), ["preflight", "start"]);
    const [preflight] = bench.calls;
    assert.equal(preflight?.helper, "intake_form.py");
    assert.deepEqual(preflight?.args, ["preflight", "--subjects-root", bench.subjects, "--run-id", "run-20261220-101112", "--test", bench.prose, "--platform", "ios", "--app", "/subjects/apps/Sample.app", "--env", "/subjects/sample.env", "--profile", "rehearsal"]);
    assert.equal(preflight?.capMs, HELPER_CAPS_MS.preflight);
    assert.deepEqual(lockAtPreflight, { schema: 1, lock_id: "lock-4242-1", pid: 4242, run_id: "run-20261220-101112", since: "2026-12-20T10:11:12.000Z" });
    assert.deepEqual(stageRows(runDir), ["intake stage_started start", "intake paused approval", "intake stage_ended paused awaiting_approval"]);
    assert.equal(fs.existsSync(bench.lockFile), false, "a paused run holds no lock");
    // AC-SR8.6: the result holds no test prose and no path of the test.
    assert.equal(JSON.stringify(result).includes("sample-flow"), false);
  });
});

test("SR53: start hands the helper only the arguments the caller gave, for either platform", async () => {
  await withCommands(async (bench) => {
    const result = await bench.commands().start(START(bench, { platform: "android" }));
    assert.equal(result.ending, "paused");
    assert.deepEqual(bench.calls[0]?.args, ["preflight", "--subjects-root", bench.subjects, "--run-id", "run-20261220-101112", "--test", bench.prose, "--platform", "android"]);
  });
});

test("SR53 (the preflight reading): start never runs preflight on a folder that is there, so no approval is ever deleted by it; a run folder of the same second is refused as bad input with nothing written", async () => {
  await withCommands(async (bench) => {
    const taken = path.join(bench.runsDir, "run-20261220-101112");
    fs.mkdirSync(taken);
    approves(taken);
    const before = [listing(taken), listing(bench.runsDir)];
    const result = await bench.commands().start(START(bench));
    assert.equal(result.ending === "refused" && result.why, "bad_input");
    assert.equal(exitCodeOf(result), 2);
    assert.deepEqual(bench.calls, [], "preflight was not run");
    assert.deepEqual([listing(taken), listing(bench.runsDir)], before);
    // A second later the name is free.
    bench.clock += 1_000;
    assert.equal((await bench.commands().start(START(bench))).ending, "paused");
    assert.equal(fs.existsSync(path.join(taken, "intake.json")), true);
  });
});

test("SR53 (AC-SR7.1): start with a live runner in the runs folder ends refused with lock_held: no preflight, no folder, nothing written", async () => {
  await withCommands(async (bench) => {
    bench.alive.add(5151);
    bench.lockedBy(5151, "another-run");
    const before = listing(bench.subjects);
    const result = await bench.commands().start(START(bench));
    assert.equal(result.ending === "refused" && result.why, "lock_held");
    assert.equal(exitCodeOf(result), 2);
    assert.deepEqual(bench.calls, []);
    assert.deepEqual(listing(bench.subjects), before);
  });
});

test("SR53 (AC-SR8.1): input that is not valid ends refused with bad_input before the lock, the preflight and any stage, and writes nothing", async () => {
  await withCommands(async (bench) => {
    const before = listing(bench.root);
    const bad: Array<[string, StartInput]> = [
      ["no test", START(bench, { test: "" })],
      ["an engine outside the list", START(bench, { options: { ...OPTIONS(bench.subjects), engine: "other" as never } })],
      ["a subjects root that is not there", START(bench, { options: OPTIONS(path.join(bench.root, "nowhere"), { engine: "plain" }) })],
      ["a wait that is no number of seconds", START(bench, { options: OPTIONS(bench.subjects, { engine: "plain", waitSeconds: -1 }) })],
      ["a wait that is not finite", START(bench, { options: OPTIONS(bench.subjects, { engine: "plain", waitSeconds: Number.NaN }) })],
    ];
    for (const [what, input] of bad) {
      const result = await bench.commands().start(input);
      assert.equal(result.ending === "refused" && result.why, "bad_input", what);
      assert.notEqual(result.ending === "refused" && result.detail, "", what);
    }
    bench.refuse = "the scripted loop needs --script";
    const flags = await bench.commands().start(START(bench));
    assert.deepEqual(flags, { ending: "refused", why: "bad_input", detail: "the scripted loop needs --script" });
    const resumed = await bench.commands().resume({ runDir: path.join(bench.runsDir, "no-such-run") }, OPTIONS(bench.subjects));
    assert.equal(resumed.ending === "refused" && resumed.why, "bad_input");
    assert.deepEqual(listing(bench.root), before);
    assert.deepEqual(bench.calls, []);
    assert.deepEqual(bench.engines, []);
  });
});

test("SRR10 (AC-SR8.1; review finding SRR10): start with a test that names no file ends refused with bad_input before the lock and the preflight: no run folder is made and nothing is written", async () => {
  await withCommands(async (bench) => {
    const folder = path.join(bench.root, "tests");
    const link = path.join(bench.root, "tests", "dangling.md");
    fs.symlinkSync(path.join(bench.root, "tests", "gone.md"), link);
    // A live runner holds the lock: an input refused before the lock is bad input, not a held lock.
    bench.alive.add(5151);
    bench.lockedBy(5151, "another-run");
    const before = listing(bench.root);
    const none: Array<[string, string]> = [
      ["a path with no file", path.join(bench.root, "tests", "no-such-flow.md")],
      ["a folder", folder],
      ["a link to no file", link],
      ["a path under a file", path.join(bench.prose, "flow.md")],
    ];
    for (const [what, test] of none) {
      const result = await bench.commands().start(START(bench, { test }));
      assert.deepEqual(result, { ending: "refused", why: "bad_input", detail: "--test does not name a file" }, what);
      assert.equal(exitCodeOf(result), 2, what);
    }
    assert.deepEqual(listing(bench.root), before, "the runs folder and everything else is as it was");
    assert.deepEqual(bench.calls, [], "no preflight and no other helper was run");
    assert.deepEqual(bench.engines, []);
    assert.equal(bench.composed, 0);
    // The same start with a test that is a file gets as far as the lock.
    const held = await bench.commands().start(START(bench, { test: bench.prose }));
    assert.equal(held.ending === "refused" && held.why, "lock_held");
  });
});

test("SR53: a subjects root with no runs folder is refused as bad input: the runner makes no folder for its lock", async () => {
  await withCommands(async (bench) => {
    fs.rmdirSync(bench.runsDir);
    const result = await bench.commands().start(START(bench));
    assert.equal(result.ending === "refused" && result.why, "bad_input");
    assert.deepEqual(fs.readdirSync(bench.subjects), []);
    assert.deepEqual(bench.calls, []);
  });
});

test("SR53: a preflight the helper refuses ends refused with bad_input; one that could not be started or passed its cap ends failed with helper_unavailable for intake, exit 4; the lock is released each time", async () => {
  await withCommands(async (bench) => {
    bench.standIns.preflight = () => ({ exit: 2, stderr: "usage: intake_form.py preflight: error: argument --platform" });
    const refusedResult = await bench.commands().start(START(bench));
    assert.equal(refusedResult.ending === "refused" && refusedResult.why, "bad_input");
    assert.equal(bench.said.some((line) => line.includes("argument --platform")), true, "the helper's own words go to the error stream");
    assert.equal(JSON.stringify(refusedResult).includes("argument --platform"), false);
    assert.deepEqual(fs.readdirSync(bench.runsDir), []);

    for (const fault of ["spawn", "timeout"] as const) {
      bench.clock += 1_000;
      bench.standIns.preflight = () => ({ fault });
      const result = await bench.commands().start(START(bench));
      assert.equal(result.ending, "failed", fault);
      assert.deepEqual(result.ending === "failed" && [result.stage, result.reason, result.class, result.stopped], ["intake", "helper_unavailable", "infra", false], fault);
      assert.equal(exitCodeOf(result), 4);
      assert.equal(fs.existsSync(bench.lockFile), false, fault);
    }
    assert.deepEqual(bench.names(), ["preflight", "preflight", "preflight"]);
  });
});

// ---- resume ----

test("SR53 (AC-SR6.2): resume advances a folder whoever made it, never runs preflight, names the run by its folder, and uses the engine asked for, the default when none is", async () => {
  await withCommands(async (bench) => {
    const commands = bench.commands();
    const runDir = bench.copy("ios-09-replayed");
    const done = await commands.resume({ runDir }, OPTIONS(bench.subjects));
    assert.deepEqual(done, { ending: "done", run_id: "ios-09-replayed", run_dir: runDir, engine: "langgraph" });
    assert.equal(exitCodeOf(done), 0);
    assert.deepEqual(bench.names(), ["build", "schema_check"]);
    assert.deepEqual(bench.engines, ["langgraph"]);

    const again = bench.copy("android-09-replayed");
    assert.deepEqual(await commands.resume({ runDir: again }, OPTIONS(bench.subjects, { engine: "plain" })), { ending: "done", run_id: "android-09-replayed", run_dir: again, engine: "plain" });
    assert.deepEqual(bench.engines, ["langgraph", "plain"]);

    const blockedDir = bench.copy("ios-07-author-interrupted");
    const before = listing(blockedDir);
    const blocked = await commands.resume({ runDir: blockedDir }, OPTIONS(bench.subjects, { engine: "plain" }));
    assert.deepEqual(blocked, { ending: "blocked", run_id: "ios-07-author-interrupted", run_dir: blockedDir, engine: "plain", why: "author_interrupted" });
    assert.equal(exitCodeOf(blocked), 2);
    assert.deepEqual(listing(blockedDir), before, "AC-SR6.1");
    assert.equal(bench.names().includes("preflight"), false);
  });
});

test("SR53 (AC-SR3.2): a resume with the form unanswered runs no helper and ends paused again, with the form's address read from the helper's own state file", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-02-form-served");
    const result = await bench.commands().resume({ runDir }, OPTIONS(bench.subjects, { engine: "plain" }));
    assert.equal(result.ending === "paused" && result.pause.url, JSON.parse(fs.readFileSync(path.join(runDir, "server-state.json"), "utf8")).url);
    assert.deepEqual(bench.calls, []);
    // An address that is not a form's on this machine is not shown.
    fs.writeFileSync(path.join(runDir, "server-state.json"), JSON.stringify({ url: "https://example.invalid/steal", port: 1, pid: 4242 }));
    const other = await bench.commands().resume({ runDir }, OPTIONS(bench.subjects, { engine: "plain" }));
    assert.equal(other.ending === "paused" && other.pause.url, null);
  });
});

test("SR53 (AC-SR8.6): an Author pause's result holds the pause's stage, kind and id and its form's address, and nothing of the ask's text", async () => {
  await withCommands(async (bench) => {
    const runDir = bench.copy("ios-06-ask-open");
    bench.author = async () => ({ stage: "author", outcome: "paused", pause: { kind: "ask", id: "ask-1" } });
    const bare = await bench.commands().resume({ runDir }, OPTIONS(bench.subjects, { engine: "plain" }));
    assert.deepEqual(bare, { ending: "paused", run_id: "ios-06-ask-open", run_dir: runDir, engine: "plain", pause: { stage: "author", kind: "ask", id: "ask-1", url: null } });
    fs.mkdirSync(path.join(runDir, "asks"));
    fs.writeFileSync(path.join(runDir, "asks", "ask-1.json"), JSON.stringify({ proposal: "the ask's own words" }));
    fs.writeFileSync(path.join(runDir, "asks", "ask-1.server.json"), JSON.stringify({ url: "http://127.0.0.1:50111/", port: 50111, pid: 77 }));
    const served = await bench.commands().resume({ runDir }, OPTIONS(bench.subjects, { engine: "plain" }));
    assert.equal(served.ending === "paused" && served.pause.url, "http://127.0.0.1:50111/");
    assert.equal(JSON.stringify(served).includes("own words"), false);

    const review = bench.copy("ios-06-review-open");
    bench.author = async () => ({ stage: "author", outcome: "paused", pause: { kind: "review", id: "review" } });
    fs.writeFileSync(path.join(review, "review-server.json"), JSON.stringify({ url: "http://127.0.0.1:50222/", port: 50222, pid: 78 }));
    const reviewed = await bench.commands().resume({ runDir: review }, OPTIONS(bench.subjects, { engine: "plain" }));
    assert.equal(reviewed.ending === "paused" && reviewed.pause.url, "http://127.0.0.1:50222/");
  });
});

// ---- the exit code and the engine's name ----

test("SR53 (AC-SR8.5, DR-AP2): the exit code of a result: 0 done, 1 a runner error, 2 refused or blocked, 3 a stage finished failed, 4 an infra stop, 5 paused", () => {
  const base = { run_id: "r", run_dir: "/r", engine: "plain" as const };
  const failed = (reason: Extract<RunResult, { ending: "failed" }>["reason"]): RunResult => ({ ending: "failed", ...base, stage: "replay", reason, class: "infra", checks: [], stopped: false });
  assert.equal(exitCodeOf({ ending: "done", ...base }), 0);
  assert.equal(exitCodeOf({ ending: "paused", ...base, pause: { stage: "intake", kind: "approval", id: "glance", url: null } }), 5);
  assert.equal(exitCodeOf({ ending: "blocked", ...base, why: "intake_not_approved" }), 2);
  for (const why of ["lock_held", "bad_input", "pause_mismatch"] as const) assert.equal(exitCodeOf({ ending: "refused", why, detail: "d" }), 2, why);
  assert.equal(exitCodeOf(failed("runner_error")), 1);
  assert.equal(exitCodeOf(failed("entry_check_failed")), 2);
  for (const reason of ["run_stopped", "exit_check_failed", "max_turns"] as const) assert.equal(exitCodeOf(failed(reason)), 3, reason);
  for (const reason of ["helper_unavailable", "provision_failed", "check_unavailable", "api_auth"] as const) assert.equal(exitCodeOf(failed(reason)), 4, reason);
});

test("SR53 (AC-SR12.1, AC-SR12.3): an engine's name is one of the closed list, and none means the first", () => {
  assert.equal(engineNamed(undefined), "langgraph");
  assert.equal(engineNamed("langgraph"), "langgraph");
  assert.equal(engineNamed("plain"), "plain");
  for (const other of ["", "other", "Plain", "langgraph ", "toString"]) assert.equal(engineNamed(other), null, other);
});

test("SR53: the route the bench hands the commands is the real one", () => {
  assert.equal(typeof ROUTING.routeOf, "function");
});
