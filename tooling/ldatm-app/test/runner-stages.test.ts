import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { fileURLToPath } from "node:url";
import ts from "typescript";

import { EventsWriter } from "../src/adapters/events-file/writer.js";
import { helperExec } from "../src/adapters/helper-exec/runner.js";
import type { Route } from "../src/ports/engine.js";
import type { StageFn, StageOutcome } from "../src/ports/stage.js";
import { authorFilesOf, openPause, routing } from "../src/runner/route.js";
import { intakeStage } from "../src/runner/stages/intake.js";
import { replayStage } from "../src/runner/stages/replay.js";
import { reportStage } from "../src/runner/stages/report.js";
import { contracting, isContracted } from "../src/runner/with-contract.js";
import { EVENTS_FILE, type StageName } from "../src/wire/events.js";
import { DEVICE_WORDS, HELPER_CAPS_MS, LOOP_NAMES, VENDOR_PACKAGES } from "../src/wire/limits.js";
import { HELPERS_DIR, realCheck } from "./support/contract.js";
import { copyFixture } from "./support/run-fixtures.js";
import { builds, endAll, gone, PROCESS_TEST_MS, provisions, replays, standInHelpers, standInProcess, type HelperCall } from "./support/stand-in-helpers.js";

// Spec ldatm-stage-runner, AC-SR5 and AC-SR3.8 (tasks SR31, SR34, SR35 and SR36): the three stage functions that run
// Python helpers. Each is called here directly, with no engine: a run folder, a signal and a helper runner
// (AC-SR5.4, FF-31.2's first half). The helper runner is a stand-in that starts no process and writes what the real
// helper leaves, apart from one test of the 600-second cap, which starts a stand-in script through the real runner
// with a cap the test sets. No Python helper, no device and no model is started.

const ROOT = "/subjects";
const SIGNAL = new AbortController().signal;
/** Every form a fixture serves is taken as live here, as before task SR73; the tests of SR73 say which one is gone. */
const FORM_LIVE = (): boolean => true;
const PLATFORMS = ["ios", "android"] as const;

function inTemp<T>(use: (dir: string) => Promise<T>): Promise<T> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "sr-stages-"));
  return use(dir).finally(() => fs.rmSync(dir, { recursive: true, force: true }));
}

/** A copy of a fixture folder as a run: its folder name is its run id. */
function runOf(name: string, into: string): { runId: string; runDir: string } {
  return { runId: name, runDir: copyFixture(name, into) };
}

const failed = (stage: "intake" | "replay" | "report", reason: "helper_unavailable" | "provision_failed", cls: "infra" = "infra"): StageOutcome => ({ stage, outcome: "failed", reason, class: cls, checks: [] });
const PAUSED: StageOutcome = { stage: "intake", outcome: "paused", pause: { kind: "approval", id: "glance" } };

/** A recorded call, as one line: the helper, its arguments and its cap. */
const line = (call: HelperCall): string => `${call.helper} ${call.args.join(" ")} [${call.capMs}]`;

function setJson(file: string, change: (held: Record<string, unknown>) => void): void {
  const held = JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, unknown>;
  change(held);
  fs.writeFileSync(file, `${JSON.stringify(held, null, 2)}\n`);
}

// ---- intake (SR31) ----

test("SR31 (AC-SR5.5, AC-SR3.2): with no intake.json and no form served, the intake stage serves the form by the helper's start command and reports a pause of kind approval; with the form served and unanswered it calls no helper and reports the pause again", async () => {
  await inTemp(async (dir) => {
    for (const platform of PLATFORMS) {
      const helpers = standInHelpers();
      const stage = intakeStage({ helpers: helpers.run, subjectsRoot: ROOT, alive: FORM_LIVE });
      const run = runOf(`${platform}-01-fresh`, dir);
      assert.deepEqual(await stage(run, SIGNAL), PAUSED, platform);
      assert.deepEqual(helpers.calls.map(line), [`intake_form.py start --run-dir ${run.runDir} --subjects-root ${ROOT} [10000]`], platform);
      // A resume with the form unanswered: the pause stays open, and the form's own server and token are left alone.
      assert.deepEqual(await stage(run, SIGNAL), PAUSED, platform);
      assert.equal(helpers.calls.length, 1, "no second start");
      // A folder another process served the form in.
      const served = standInHelpers();
      assert.deepEqual(await intakeStage({ helpers: served.run, subjectsRoot: ROOT, alive: FORM_LIVE })(runOf(`${platform}-02-form-served`, dir), SIGNAL), PAUSED, platform);
      assert.deepEqual(served.calls, []);
    }
  });
});

test("SR31 (AC-SR5.6, AC-SR3.8): an approved intake with no ready provision runs the helper's provision command, with no flag about asking and under the 600-second cap; a provisioned intake runs nothing and is done", async () => {
  await inTemp(async (dir) => {
    assert.equal(HELPER_CAPS_MS.provision, 600_000, "AC-SR3.8's cap is 600 seconds");
    for (const platform of PLATFORMS) {
      for (const state of ["03a-provision-pending", "03a-provision-failed"]) {
        const helpers = standInHelpers();
        const run = runOf(`${platform}-${state}`, dir);
        assert.deepEqual(await intakeStage({ helpers: helpers.run, subjectsRoot: ROOT, alive: FORM_LIVE })(run, SIGNAL), { stage: "intake", outcome: "done" }, `${platform} ${state}`);
        // The whole argument list: the command, the run folder, the subjects root, and nothing about asking.
        assert.deepEqual(helpers.calls.map(line), [`intake_form.py provision --run-dir ${run.runDir} --subjects-root ${ROOT} [600000]`], `${platform} ${state}`);
        assert.deepEqual(helpers.effects(), ["provision"]);
      }
      const ready = standInHelpers();
      assert.deepEqual(await intakeStage({ helpers: ready.run, subjectsRoot: ROOT, alive: FORM_LIVE })(runOf(`${platform}-05-intake-ready`, dir), SIGNAL), { stage: "intake", outcome: "done" }, platform);
      assert.deepEqual(ready.calls, [], `${platform}: a provisioned intake is not provisioned again`);
    }
  });
});

test("SR31 (AC-SR5.2, AC-SR5.3): provisioning that leaves the status failed ends the intake stage failed with provision_failed, a later call tries provisioning again, and the helper's exit code alone decides nothing", async () => {
  await inTemp(async (dir) => {
    for (const platform of PLATFORMS) {
      let fails = true;
      const helpers = standInHelpers({
        provision: (call) => {
          provisions(call.runDir, fails ? "failed" : "ok");
          return { exit: fails ? 2 : 0 };
        },
      });
      const stage = intakeStage({ helpers: helpers.run, subjectsRoot: ROOT, alive: FORM_LIVE });
      const run = runOf(`${platform}-03a-provision-pending`, dir);
      assert.deepEqual(await stage(run, SIGNAL), failed("intake", "provision_failed"), platform);
      fails = false;
      assert.deepEqual(await stage(run, SIGNAL), { stage: "intake", outcome: "done" }, platform);
      assert.deepEqual(helpers.names(), ["provision", "provision"], "the second call ran provisioning again");
    }
    // Exit 0 and the status left as it was: not provisioned, whatever the helper's exit said.
    const idle = standInHelpers({ provision: () => ({ exit: 0 }) });
    assert.deepEqual(await intakeStage({ helpers: idle.run, subjectsRoot: ROOT, alive: FORM_LIVE })(runOf("ios-03a-provision-pending", fs.mkdtempSync(path.join(dir, "a-"))), SIGNAL), failed("intake", "provision_failed"));
    // A non-zero exit and a ready status: the files show a provisioned intake, and the exit check decides the rest.
    const loud = standInHelpers({ provision: (call) => { provisions(call.runDir); return { exit: 2 }; } });
    assert.deepEqual(await intakeStage({ helpers: loud.run, subjectsRoot: ROOT, alive: FORM_LIVE })(runOf("ios-03a-provision-pending", fs.mkdtempSync(path.join(dir, "b-"))), SIGNAL), { stage: "intake", outcome: "done" });
  });
});

test("SR73 (AC-SR5.5; review finding SRR7): a form whose process is gone is served again by start; a live one, or a state file that names no process, is left alone", async () => {
  await inTemp(async (dir) => {
    for (const platform of PLATFORMS) {
      const asked: number[] = [];
      const gone = standInHelpers();
      const run = runOf(`${platform}-02-form-served`, fs.mkdtempSync(path.join(dir, "g-")));
      const stage = intakeStage({ helpers: gone.run, subjectsRoot: ROOT, alive: (pid) => (asked.push(pid), false) });
      assert.deepEqual(await stage(run, SIGNAL), PAUSED, platform);
      assert.deepEqual(gone.calls.map(line), [`intake_form.py start --run-dir ${run.runDir} --subjects-root ${ROOT} [10000]`], platform);
      assert.deepEqual(asked, [4242], "the state file's own process id is asked about, once");
      // No process id on record: the stage can't say the form is gone, and leaves it alone.
      const bare = runOf(`${platform}-02-form-served`, fs.mkdtempSync(path.join(dir, "b-")));
      fs.writeFileSync(path.join(bare.runDir, "server-state.json"), JSON.stringify({ url: "http://127.0.0.1:49200/", port: 49200 }));
      const none = standInHelpers();
      assert.deepEqual(await intakeStage({ helpers: none.run, subjectsRoot: ROOT, alive: () => false })(bare, SIGNAL), PAUSED, platform);
      assert.deepEqual(none.calls, [], platform);
      // An approved intake is not served again, whatever its form's process is.
      const approved = standInHelpers();
      await intakeStage({ helpers: approved.run, subjectsRoot: ROOT, alive: () => false })(runOf(`${platform}-05-intake-ready`, fs.mkdtempSync(path.join(dir, "a-"))), SIGNAL);
      assert.deepEqual(approved.names(), [], platform);
    }
  });
});

test("SR31 (AC-SR5.1): an intake helper that can't be started or passes its cap ends the stage failed with helper_unavailable, and so does a start command that left no form", async () => {
  await inTemp(async (dir) => {
    for (const fault of ["spawn", "timeout"] as const) {
      const noStart = standInHelpers({ start: () => ({ fault }) });
      assert.deepEqual(await intakeStage({ helpers: noStart.run, subjectsRoot: ROOT, alive: FORM_LIVE })(runOf("ios-01-fresh", fs.mkdtempSync(path.join(dir, "s-"))), SIGNAL), failed("intake", "helper_unavailable"), `start ${fault}`);
      const noProvision = standInHelpers({ provision: () => ({ fault }) });
      assert.deepEqual(await intakeStage({ helpers: noProvision.run, subjectsRoot: ROOT, alive: FORM_LIVE })(runOf("android-03a-provision-pending", fs.mkdtempSync(path.join(dir, "p-"))), SIGNAL), failed("intake", "helper_unavailable"), `provision ${fault}`);
    }
    // The start command ended by itself and no form is on record: there is no pause to report.
    const silent = standInHelpers({ start: () => ({ exit: 1, stderr: "timed out starting the form's server" }) });
    assert.deepEqual(await intakeStage({ helpers: silent.run, subjectsRoot: ROOT, alive: FORM_LIVE })(runOf("ios-01-fresh", fs.mkdtempSync(path.join(dir, "n-"))), SIGNAL), failed("intake", "helper_unavailable"));
    // A helper ended because the stage's signal was aborted is a stopped run (DR-SR4), not a helper that is missing.
    const stopped = standInHelpers({ provision: () => ({ fault: "aborted" }) });
    assert.deepEqual(await intakeStage({ helpers: stopped.run, subjectsRoot: ROOT, alive: FORM_LIVE })(runOf("ios-03a-provision-pending", fs.mkdtempSync(path.join(dir, "x-"))), SIGNAL), { stage: "intake", outcome: "failed", reason: "run_stopped", class: "person", checks: [] });
  });
});

/**
 * A stand-in for the intake helper whose provisioning waits as the retry-or-stop page does: it records the failure,
 * writes the page's address, and then waits on a person who never answers. Each call adds a line to a file beside the
 * run folder.
 */
const RETRY_PAGE_WAITS = `
const fs = require("node:fs");
const path = require("node:path");
const args = process.argv.slice(2);
const runDir = args[args.indexOf("--run-dir") + 1];
fs.appendFileSync(path.join(path.dirname(runDir), "calls.txt"), args.join(" ") + "\\n");
fs.writeFileSync(path.join(path.dirname(runDir), "pid.txt"), String(process.pid));
const file = path.join(runDir, "intake.json");
const intake = JSON.parse(fs.readFileSync(file, "utf8"));
intake.provision.status = "failed";
fs.writeFileSync(file, JSON.stringify(intake, null, 2) + "\\n");
fs.writeFileSync(path.join(runDir, "unreachable-choice.json"), JSON.stringify({ url: "http://127.0.0.1:49201/" }) + "\\n");
setInterval(() => {}, 1000);
`;

test("SR31 (AC-SR3.8): a provisioning that waits as the retry page does is ended at its cap with its process, the intake stage ends failed with helper_unavailable, and the next call runs provisioning again", { timeout: PROCESS_TEST_MS }, async (t) => {
  await inTemp(async (dir) => {
    // If the runner ever fails to end a helper, the time limit fails this test and the stand-in is ended here.
    t.after(() => endAll(fs.existsSync(path.join(dir, "pid.txt")) ? [Number(fs.readFileSync(path.join(dir, "pid.txt"), "utf8"))] : []));
    const helpersDir = fs.mkdtempSync(path.join(dir, "helpers-"));
    standInProcess(helpersDir, "intake_form.py", RETRY_PAGE_WAITS);
    const helpers = helperExec({ python: [process.execPath], scriptPython: [process.execPath], helpersDir });
    // The cap is a value the test sets: the same code path as the 600 seconds, in a third of a second.
    const stage = intakeStage({ helpers, subjectsRoot: ROOT, alive: FORM_LIVE, caps: { provisionMs: 350 } });
    const run = runOf("ios-03a-provision-pending", dir);
    const pids: number[] = [];
    for (const call of [1, 2]) {
      const started = Date.now();
      assert.deepEqual(await stage(run, SIGNAL), failed("intake", "helper_unavailable"), `call ${call}`);
      assert.ok(Date.now() - started < 5_000, "the stage came back at the cap");
      pids.push(Number(fs.readFileSync(path.join(dir, "pid.txt"), "utf8")));
    }
    assert.deepEqual(await gone(pids), [], "no waiting helper is left");
    // The page's address is in the run folder for whoever looks (DR-SR8); the runner made no pause of it.
    assert.equal(fs.existsSync(path.join(run.runDir, "unreachable-choice.json")), true);
    const provision = `provision --run-dir ${run.runDir} --subjects-root ${ROOT}`;
    assert.deepEqual(fs.readFileSync(path.join(dir, "calls.txt"), "utf8").trim().split("\n"), [provision, provision], "the next call ran provisioning again");
  });
});

// ---- replay (SR34) ----

test("SR34 (AC-SR5.12): the replay stage runs only a file inside the run folder: the base name of the meta's script_path, never the path as written", async () => {
  await inTemp(async (dir) => {
    const helpers = standInHelpers();
    const stage = replayStage({ helpers: helpers.run, subjectsRoot: ROOT });
    // Red first: a script outside the run folder, named by a path that climbs out of it. It is not run.
    const out = runOf("ios-08-authored", dir);
    fs.writeFileSync(path.join(dir, "x.py"), "raise SystemExit(0)\n");
    setJson(path.join(out.runDir, "author-meta.json"), (meta) => { meta.script_path = "../x.py"; });
    assert.deepEqual(await stage(out, SIGNAL), failed("replay", "helper_unavailable"));
    assert.deepEqual(helpers.calls, [], "the file outside the run folder was not run");

    // A path that names another folder and ends in the name of a file the run folder holds: the run folder's own file runs.
    for (const written of ["../flow.py", "/somewhere/else/flow.py", "sub/dir/flow.py"]) {
      const inner = standInHelpers();
      const run = runOf("android-08-authored", fs.mkdtempSync(path.join(dir, "r-")));
      setJson(path.join(run.runDir, "author-meta.json"), (meta) => { meta.script_path = written; });
      assert.deepEqual(await replayStage({ helpers: inner.run, subjectsRoot: ROOT })(run, SIGNAL), { stage: "replay", outcome: "done" }, written);
      assert.deepEqual(inner.calls.map((call) => call.helper), [path.join(run.runDir, "flow.py")], written);
    }

    // Not a file of the run folder: a link that leads out of it, a folder, a missing name, a name that is no string.
    const cases: Array<[string, (runDir: string) => unknown]> = [
      ["a link out of the folder", (runDir) => { fs.symlinkSync(path.join(dir, "x.py"), path.join(runDir, "linked.py")); return "linked.py"; }],
      ["a folder", (runDir) => { fs.mkdirSync(path.join(runDir, "folder.py")); return "folder.py"; }],
      ["the folder above", () => ".."],
      ["no such file", () => "missing.py"],
      ["an empty name", () => ""],
      ["not a string", () => 7],
      ["no script_path", () => undefined],
    ];
    for (const [what, prepare] of cases) {
      const none = standInHelpers();
      const run = runOf("ios-08-authored", fs.mkdtempSync(path.join(dir, "n-")));
      const value = prepare(run.runDir);
      setJson(path.join(run.runDir, "author-meta.json"), (meta) => { if (value === undefined) delete meta.script_path; else meta.script_path = value; });
      assert.deepEqual(await replayStage({ helpers: none.run, subjectsRoot: ROOT })(run, SIGNAL), failed("replay", "helper_unavailable"), what);
      assert.deepEqual(none.calls, [], what);
    }
  });
});

test("SR34 (AC-SR5.8): the replay stage runs the authored script once, with the run count the intake's profile names, the replay flag and the binding's ledger", async () => {
  await inTemp(async (dir) => {
    const ledger = path.join(ROOT, "ledger", "authored.jsonl");
    for (const platform of PLATFORMS) {
      const helpers = standInHelpers();
      const run = runOf(`${platform}-08-authored`, dir);
      assert.deepEqual(await replayStage({ helpers: helpers.run, subjectsRoot: ROOT })(run, SIGNAL), { stage: "replay", outcome: "done" }, platform);
      assert.deepEqual(helpers.calls.map(line), [`${path.join(run.runDir, "flow.py")} --runs 1 --replay --ledger ${ledger} [900000]`], platform);
      assert.deepEqual(helpers.effects(), ["replay"]);
      assert.equal(fs.readFileSync(path.join(run.runDir, "replay-log.jsonl"), "utf8").trim().split("\n").length, 1);
    }
    // A rehearsal is 20 runs, and the cap is for each run.
    const helpers = standInHelpers();
    const run = runOf("skill-ios-authored", dir);
    setJson(path.join(run.runDir, "intake.json"), (intake) => { intake.run_profile = "rehearsal"; });
    assert.deepEqual(await replayStage({ helpers: helpers.run, subjectsRoot: ROOT })(run, SIGNAL), { stage: "replay", outcome: "done" });
    assert.deepEqual(helpers.calls.map(line), [`${path.join(run.runDir, "flow.py")} --runs 20 --replay --ledger ${ledger} [18000000]`]);
    // A profile that names no run count: nothing is run on a guessed number.
    for (const profile of ["weekly", "constructor", 3, undefined]) {
      const none = standInHelpers();
      const odd = runOf("ios-08-authored", fs.mkdtempSync(path.join(dir, "o-")));
      setJson(path.join(odd.runDir, "intake.json"), (intake) => { if (profile === undefined) delete intake.run_profile; else intake.run_profile = profile; });
      assert.deepEqual(await replayStage({ helpers: none.run, subjectsRoot: ROOT })(odd, SIGNAL), failed("replay", "helper_unavailable"), String(profile));
      assert.deepEqual(none.calls, [], String(profile));
    }
  });
});

test("SR34 (AC-SR5.1, AC-SR5.3): a replay that exits non-zero reports what the files show, and a script that can't be started or passes its cap ends the stage failed with helper_unavailable", async () => {
  await inTemp(async (dir) => {
    const once = async (standIn: (call: HelperCall) => { exit?: number | null; fault?: "spawn" | "timeout" | "aborted" } | void): Promise<StageOutcome> => {
      const helpers = standInHelpers({ replay: standIn });
      return replayStage({ helpers: helpers.run, subjectsRoot: ROOT })(runOf("ios-08-authored", fs.mkdtempSync(path.join(dir, "e-"))), SIGNAL);
    };
    // A failed test exits non-zero and leaves a full log: the replay is done, and its rows say how it went.
    assert.deepEqual(await once((call) => { replays(call.runDir, 1, "fail"); return { exit: 1 }; }), { stage: "replay", outcome: "done" });
    // Exit 0 and no log: the files show no replay, whatever the exit code said.
    assert.deepEqual(await once(() => ({ exit: 0 })), failed("replay", "helper_unavailable"));
    assert.deepEqual(await once(() => ({ exit: 1 })), failed("replay", "helper_unavailable"));
    // AC-SR5.1: a fault, with or without rows left behind.
    assert.deepEqual(await once(() => ({ fault: "spawn" })), failed("replay", "helper_unavailable"));
    assert.deepEqual(await once((call) => { replays(call.runDir, 1); return { fault: "timeout" }; }), failed("replay", "helper_unavailable"));
    assert.deepEqual(await once(() => ({ fault: "aborted" })), { stage: "replay", outcome: "failed", reason: "run_stopped", class: "person", checks: [] });
  });
});

// ---- report (SR35) ----

test("SR35 (AC-SR5.9): the report stage runs the report builder and then the verdict's schema check, in that order and once each", async () => {
  await inTemp(async (dir) => {
    for (const platform of PLATFORMS) {
      for (const state of ["09-replayed", "09-author-failed"]) {
        const helpers = standInHelpers();
        const run = runOf(`${platform}-${state}`, dir);
        assert.deepEqual(await reportStage({ helpers: helpers.run, subjectsRoot: ROOT })(run, SIGNAL), { stage: "report", outcome: "done" }, `${platform} ${state}`);
        assert.deepEqual(helpers.calls.map(line), [
          `report_build.py build --run-dir ${run.runDir} --subjects-root ${ROOT} [120000]`,
          `schema_check.py check verdict ${path.join(run.runDir, "verdict.json")} [120000]`,
        ], `${platform} ${state}`);
        assert.deepEqual(helpers.effects(), [], "the report does nothing to a device");
      }
    }
  });
});

test("SR35 (AC-SR5.1, AC-SR5.3): a report helper that exits non-zero leaves the files to say what happened, and one that can't be started or passes its cap ends the stage failed with helper_unavailable", async () => {
  await inTemp(async (dir) => {
    const run = (): { runId: string; runDir: string } => runOf("ios-09-replayed", fs.mkdtempSync(path.join(dir, "r-")));
    // The builder refused and left no verdict: both commands still ran once, and the files show no report.
    const refused = standInHelpers({ build: () => ({ exit: 2 }), schema_check: () => ({ exit: 1 }) });
    assert.deepEqual(await reportStage({ helpers: refused.run, subjectsRoot: ROOT })(run(), SIGNAL), failed("report", "helper_unavailable"));
    assert.deepEqual(refused.names(), ["build", "schema_check"]);
    // The verdict pair is there and the schema check exits non-zero: the stage reports the files, and the exit check decides.
    const invalid = standInHelpers({ schema_check: () => ({ exit: 1 }) });
    assert.deepEqual(await reportStage({ helpers: invalid.run, subjectsRoot: ROOT })(run(), SIGNAL), { stage: "report", outcome: "done" });
    // Half a pair is no report: a verdict with no page, and a page with no verdict.
    for (const lost of ["verdict.html", "verdict.json"]) {
      const half = standInHelpers({ build: (call) => { builds(call.runDir); fs.rmSync(path.join(call.runDir, lost)); } });
      assert.deepEqual(await reportStage({ helpers: half.run, subjectsRoot: ROOT })(run(), SIGNAL), failed("report", "helper_unavailable"), `no ${lost}`);
    }
    // A builder that exits non-zero after writing the pair is still a report.
    const loud = standInHelpers({ build: (call) => { builds(call.runDir); return { exit: 3 }; } });
    assert.deepEqual(await reportStage({ helpers: loud.run, subjectsRoot: ROOT })(run(), SIGNAL), { stage: "report", outcome: "done" });
    // AC-SR5.1: the builder can't be started or passes its cap. The schema check is not run after it.
    for (const fault of ["spawn", "timeout"] as const) {
      const noBuild = standInHelpers({ build: () => ({ fault }) });
      assert.deepEqual(await reportStage({ helpers: noBuild.run, subjectsRoot: ROOT })(run(), SIGNAL), failed("report", "helper_unavailable"), `build ${fault}`);
      assert.deepEqual(noBuild.names(), ["build"]);
      const noCheck = standInHelpers({ schema_check: () => ({ fault }) });
      assert.deepEqual(await reportStage({ helpers: noCheck.run, subjectsRoot: ROOT })(run(), SIGNAL), failed("report", "helper_unavailable"), `schema check ${fault}`);
      assert.deepEqual(noCheck.names(), ["build", "schema_check"]);
    }
    const stopped = standInHelpers({ build: () => ({ fault: "aborted" }) });
    assert.deepEqual(await reportStage({ helpers: stopped.run, subjectsRoot: ROOT })(run(), SIGNAL), { stage: "report", outcome: "failed", reason: "run_stopped", class: "person", checks: [] });
  });
});

// ---- the three stage functions, wrapped (SR36) ----

const ROUTING = routing(authorFilesOf(path.join(HELPERS_DIR, "schemas", "stage-contract.json")));

/**
 * The wrapper as the composition root will build it, over the real checker: the mode is the route's, the rows go
 * through the one events writer, and the open pause is read from the files. No ledger is named, so the seal is not
 * checked: no fixture folder is sealed.
 */
function wrapped(stage: StageName, fn: StageFn): StageFn {
  return contracting({
    check: realCheck(),
    mode: (runDir) => ROUTING.routeOf(runDir).mode ?? "start",
    openEvents: (run, name) => new EventsWriter({ runDir: run.runDir, runId: run.runId, stage: name }),
    openPause,
  }).withContract(stage, fn);
}

/** The stage rows of a run folder, one line each. */
function rowsOf(runDir: string): string[] {
  return fs.readFileSync(path.join(runDir, EVENTS_FILE), "utf8").split("\n").filter((text) => text !== "").map((text) => {
    const row = JSON.parse(text) as Record<string, unknown>;
    const exit = (row.exit as { blocked?: string[] } | undefined)?.blocked ?? [];
    return [row.stage, row.type, row.mode, row.kind, row.outcome, row.reason, row.class, ...exit].filter((part) => part !== undefined).join(" ");
  });
}

test("SR36 (AC-SR5.4, FF-31.2, AC-SR5.11): each of the three stage functions, wrapped and checked in and out by the real checker, takes a fixture run of either platform one stage on, and the route then names the next", async () => {
  await inTemp(async (dir) => {
    for (const platform of PLATFORMS) {
      const helpers = standInHelpers();
      const intake = wrapped("intake", intakeStage({ helpers: helpers.run, subjectsRoot: ROOT, alive: FORM_LIVE }));
      const replay = wrapped("replay", replayStage({ helpers: helpers.run, subjectsRoot: ROOT }));
      const report = wrapped("report", reportStage({ helpers: helpers.run, subjectsRoot: ROOT }));
      for (const fn of [intake, replay, report]) assert.equal(isContracted(fn), true);
      const next = (runDir: string): Route => ROUTING.routeOf(runDir);

      // Intake, from a fresh folder: the form is served and the stage pauses.
      const fresh = runOf(`${platform}-01-fresh`, dir);
      assert.deepEqual(await intake(fresh, SIGNAL), PAUSED, platform);
      assert.deepEqual(rowsOf(fresh.runDir), ["intake stage_started start", "intake paused approval", "intake stage_ended paused awaiting_approval"], platform);
      assert.deepEqual(next(fresh.runDir), { next: "intake", mode: "resume" });
      assert.deepEqual(openPause(fresh.runDir), { stage: "intake", kind: "approval", id: "glance" });

      // Intake, approved: provisioning runs, and the exit rules find a valid, approved, provisioned intake.
      const approved = runOf(`${platform}-03a-provision-pending`, dir);
      assert.deepEqual(await intake(approved, SIGNAL), { stage: "intake", outcome: "done" }, platform);
      assert.deepEqual(rowsOf(approved.runDir), ["intake stage_started resume", "intake stage_ended done stage_done"], platform);
      assert.deepEqual(next(approved.runDir), { next: "author", mode: "start" });

      // Replay, from an authored run.
      const authored = runOf(`${platform}-08-authored`, dir);
      assert.deepEqual(await replay(authored, SIGNAL), { stage: "replay", outcome: "done" }, platform);
      assert.deepEqual(rowsOf(authored.runDir), ["replay stage_started start", "replay stage_ended done stage_done"], platform);
      assert.deepEqual(next(authored.runDir), { next: "report", mode: "start" });

      // Report, on that same folder, and on one whose Author stage failed.
      assert.deepEqual(await report(authored, SIGNAL), { stage: "report", outcome: "done" }, platform);
      assert.deepEqual(rowsOf(authored.runDir).slice(2), ["report stage_started start", "report stage_ended done stage_done"], platform);
      assert.deepEqual(next(authored.runDir), { next: "done" });
      const authorFailed = runOf(`${platform}-09-author-failed`, dir);
      assert.deepEqual(await report(authorFailed, SIGNAL), { stage: "report", outcome: "done" }, platform);
      assert.deepEqual(next(authorFailed.runDir), { next: "done" });

      // Both platforms got the same calls: the stage functions have no branch for one.
      assert.deepEqual(helpers.names(), ["start", "provision", "replay", "build", "schema_check", "build", "schema_check"], platform);
      assert.deepEqual(helpers.effects(), ["provision", "replay"], platform);
    }
  });
});

test("SR36 (AC-SR5.3, AC-SR2.3): a helper that exits non-zero and leaves less than the profile asks for is reported as the files show, and the exit check decides", async () => {
  await inTemp(async (dir) => {
    // A rehearsal asks for 20 rows; the script left one and exited non-zero. The stage says a replay ran, and the rule says it is short.
    const short = standInHelpers({ replay: (call) => { replays(call.runDir, 1); return { exit: 1 }; } });
    const run = runOf("ios-08-authored", dir);
    setJson(path.join(run.runDir, "intake.json"), (intake) => { intake.run_profile = "rehearsal"; });
    assert.deepEqual(await wrapped("replay", replayStage({ helpers: short.run, subjectsRoot: ROOT }))(run, SIGNAL), { stage: "replay", outcome: "failed", reason: "exit_check_failed", class: "contract", checks: ["replay.exit.rows_for_profile"] });
    assert.deepEqual(rowsOf(run.runDir).at(-1), "replay stage_ended failed exit_check_failed contract replay.exit.rows_for_profile");
    // A builder that exits 0, and a log that gained a row after the verdict counted it.
    const miscounted = standInHelpers({ build: (call) => { builds(call.runDir); replays(call.runDir, 1); } });
    const replayed = runOf("android-09-replayed", dir);
    assert.deepEqual(await wrapped("report", reportStage({ helpers: miscounted.run, subjectsRoot: ROOT }))(replayed, SIGNAL), { stage: "report", outcome: "failed", reason: "exit_check_failed", class: "contract", checks: ["report.exit.log_unchanged"] });
  });
});

test("SR36 (AC-SR5.1, AC-SR5.2): wrapped, an intake helper that can't be started or passes its cap still ends the stage helper_unavailable, and a failed provisioning still ends it provision_failed", async () => {
  await inTemp(async (dir) => {
    for (const platform of PLATFORMS) {
      const down = standInHelpers({ provision: () => ({ fault: "timeout" }), start: () => ({ fault: "spawn" }) });
      const intake = wrapped("intake", intakeStage({ helpers: down.run, subjectsRoot: ROOT, alive: FORM_LIVE }));
      const fresh = runOf(`${platform}-01-fresh`, fs.mkdtempSync(path.join(dir, "f-")));
      assert.deepEqual(await intake(fresh, SIGNAL), failed("intake", "helper_unavailable"), platform);
      assert.deepEqual(rowsOf(fresh.runDir), ["intake stage_started start", "intake stage_ended failed helper_unavailable infra"], platform);
      const approved = runOf(`${platform}-03a-provision-pending`, fs.mkdtempSync(path.join(dir, "a-")));
      assert.deepEqual(await intake(approved, SIGNAL), failed("intake", "helper_unavailable"), platform);
      assert.deepEqual(rowsOf(approved.runDir).at(-1), "intake stage_ended failed helper_unavailable infra", platform);
      // The route names intake again, so a later resume tries provisioning again (AC-SR3.8).
      assert.deepEqual(ROUTING.routeOf(approved.runDir), { next: "intake", mode: "resume" });

      const failing = standInHelpers({ provision: (call) => { provisions(call.runDir, "failed"); return { exit: 2 }; } });
      const again = runOf(`${platform}-03a-provision-pending`, fs.mkdtempSync(path.join(dir, "p-")));
      assert.deepEqual(await wrapped("intake", intakeStage({ helpers: failing.run, subjectsRoot: ROOT, alive: FORM_LIVE }))(again, SIGNAL), failed("intake", "provision_failed"), platform);
      assert.deepEqual(rowsOf(again.runDir).at(-1), "intake stage_ended failed provision_failed infra", platform);
    }
  });
});

// The two tests below state what AC-SR5.1 asks of a wrapped replay and a wrapped report. They were `todo` from wave 3
// until the owner accepted the sixth change to DR-SR3 on 2026-12-20: the table's exit rules of replay and report are
// checked for a claimed `done` only, so a stage that claims `failed` and left no full log or no verdict keeps the
// helper's reason. Their assertions are as wave 3 wrote them.
test("SR36 (AC-SR5.1): wrapped, a replay script that can't be started or passes its cap ends the stage failed with helper_unavailable", async () => {
  await inTemp(async (dir) => {
    for (const platform of PLATFORMS) {
      for (const fault of ["spawn", "timeout"] as const) {
        const down = standInHelpers({ replay: () => ({ fault }) });
        const run = runOf(`${platform}-08-authored`, fs.mkdtempSync(path.join(dir, "r-")));
        assert.deepEqual(await wrapped("replay", replayStage({ helpers: down.run, subjectsRoot: ROOT }))(run, SIGNAL), failed("replay", "helper_unavailable"), `${platform} ${fault}`);
        assert.deepEqual(rowsOf(run.runDir).at(-1), "replay stage_ended failed helper_unavailable infra", `${platform} ${fault}`);
      }
    }
  });
});

test("SR36 (AC-SR5.1): wrapped, a report helper that can't be started or passes its cap ends the stage failed with helper_unavailable", async () => {
  await inTemp(async (dir) => {
    for (const platform of PLATFORMS) {
      for (const fault of ["spawn", "timeout"] as const) {
        const down = standInHelpers({ build: () => ({ fault }) });
        const run = runOf(`${platform}-09-replayed`, fs.mkdtempSync(path.join(dir, "r-")));
        assert.deepEqual(await wrapped("report", reportStage({ helpers: down.run, subjectsRoot: ROOT }))(run, SIGNAL), failed("report", "helper_unavailable"), `${platform} ${fault}`);
        assert.deepEqual(rowsOf(run.runDir).at(-1), "report stage_ended failed helper_unavailable infra", `${platform} ${fault}`);
      }
    }
  });
});

// ---- the word rule (SR36) ----

const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src");

/** The folders the rule reads: the runner, and the two adapters this wave adds. */
const RULED = ["runner", "adapters/helper-exec", "adapters/plain-loop"] as const;

/**
 * DR-SR1, row 3a: the one status of the intake helper that the routing table itself names, and the one file that may
 * hold it. It is the helper's word for a provisioning it defers, not a branch for a platform.
 */
const HELPER_STATUS = { file: "runner/route.ts", text: '"deferred_android"' };

/**
 * A vendor's and a loop's names, from the lists the app already has (`VENDOR_PACKAGES`, `LOOP_NAMES`), less the words
 * that name no one. This file writes no provider's name itself.
 */
const COMMON_WORDS = new Set(["ai", "agent", "sdk", "scripted", "lean"]);
const VENDOR_NAMES: readonly string[] = [...new Set([...VENDOR_PACKAGES, ...LOOP_NAMES].flatMap((name) => name.toLowerCase().match(/[a-z]+/g) ?? []))].filter((word) => !COMMON_WORDS.has(word));

/** A text that has the shape of a model's id: lower-case words joined by hyphens, one of them starting with a digit. */
const MODEL_ID = /^[a-z][a-z0-9.]*(-[a-z0-9.]+)*-\d[a-z0-9.]*(-[a-z0-9.]+)*$/;

/** The words in a piece of code: each run of letters, and each part of a name written in camel case. */
function wordsIn(text: string): Set<string> {
  const out = new Set<string>();
  for (const run of text.match(/[A-Za-z]+/g) ?? []) {
    out.add(run.toLowerCase());
    for (const part of run.match(/[A-Z]?[a-z]+|[A-Z]+(?![a-z])/g) ?? []) out.add(part.toLowerCase());
  }
  return out;
}

/** Every token of a source file that is not a comment. */
function codeTokens(sf: ts.SourceFile): ts.Node[] {
  const out: ts.Node[] = [];
  const visit = (node: ts.Node): void => {
    if (node.kind >= ts.SyntaxKind.FirstJSDocNode && node.kind <= ts.SyntaxKind.LastJSDocNode) return;
    const kids = node.getChildren(sf);
    if (kids.length === 0) out.push(node);
    else kids.forEach(visit);
  };
  visit(sf);
  return out;
}

/**
 * AC-SR5.11 and AC-SR11.1: what a source file names outside a comment that it may not: a platform, a device or a
 * device driver (`DEVICE_WORDS`), a vendor, or a text shaped like a model's id. Pure.
 */
export function namesIn(file: string, text: string, vendors: readonly string[] = VENDOR_NAMES): string[] {
  const sf = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
  const out = new Set<string>();
  for (const token of codeTokens(sf)) {
    const written = token.getText(sf);
    if (file === HELPER_STATUS.file && written === HELPER_STATUS.text) continue;
    const held = wordsIn(written);
    for (const word of DEVICE_WORDS) if (held.has(word)) out.add(`${file} names ${word}`);
    for (const word of vendors) if (held.has(word)) out.add(`${file} names the vendor word ${word}`);
    if (ts.isStringLiteralLike(token) && MODEL_ID.test(token.text)) out.add(`${file} holds a text shaped like a model's id: ${token.text}`);
  }
  return [...out];
}

function sourcesUnder(folder: string): Array<{ file: string; text: string }> {
  const out: Array<{ file: string; text: string }> = [];
  const walk = (dir: string): void => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.name.endsWith(".ts")) out.push({ file: path.relative(SRC, full).split(path.sep).join("/"), text: fs.readFileSync(full, "utf8") });
    }
  };
  if (fs.existsSync(path.join(SRC, folder))) walk(path.join(SRC, folder));
  return out;
}

test("SR36 (AC-SR5.11, AC-SR11.1): no file under src/runner/, the helper runner's adapter or the plain loop's names a platform, a device, a vendor or a model outside a comment", () => {
  const sources = RULED.flatMap(sourcesUnder);
  for (const wanted of ["runner/route.ts", "runner/with-contract.ts", "runner/stages/intake.ts", "runner/stages/replay.ts", "runner/stages/report.ts", "runner/stages/outcome.ts", "adapters/helper-exec/runner.ts", "adapters/plain-loop/engine.ts"]) {
    assert.ok(sources.some((source) => source.file === wanted), `${wanted} is read`);
  }
  assert.deepEqual(sources.flatMap((source) => namesIn(source.file, source.text)), []);
  // The vendor words come from the app's own lists, and the common words are not among them.
  assert.ok(VENDOR_NAMES.length >= 2, VENDOR_NAMES.join(" "));
  assert.equal(VENDOR_NAMES.some((word) => COMMON_WORDS.has(word)), false);

  const one = (text: string, file = "runner/stages/made-up.ts"): string[] => namesIn(file, text, ["vendorx"]);
  // Bad examples: a made-up stage file with a branch for a platform, a device's name, and the helper's deferring status.
  assert.deepEqual(one('if (intake.target.platform === "android") return DONE;\n'), ["runner/stages/made-up.ts names android"]);
  assert.deepEqual(one("const onSimulator = isIos(target);\n"), ["runner/stages/made-up.ts names simulator", "runner/stages/made-up.ts names ios"]);
  assert.deepEqual(one('const ok = status === "deferred_android";\n'), ["runner/stages/made-up.ts names android"]);
  assert.deepEqual(one("const emulatorPort = 5554;\n"), ["runner/stages/made-up.ts names emulator"]);
  // A vendor's name, and a text shaped like a model's id.
  assert.deepEqual(one("const client = new VendorxClient();\n"), ["runner/stages/made-up.ts names the vendor word vendorx"]);
  assert.deepEqual(one('const model = "made-up-4-large";\n'), ["runner/stages/made-up.ts holds a text shaped like a model's id: made-up-4-large"]);
  assert.deepEqual(one('const model = "tiny-3.5";\n'), ["runner/stages/made-up.ts holds a text shaped like a model's id: tiny-3.5"]);
  // The routing file may hold the helper's status as the table writes it, and nothing more of a platform.
  assert.deepEqual(one('return status === "ready" || status === "deferred_android";\n', "runner/route.ts"), []);
  assert.deepEqual(one('const platform = "android";\n', "runner/route.ts"), ["runner/route.ts names android"]);
  // Comments pass, and so do words that only hold one of the list's, and the names the runner's own rows carry.
  assert.deepEqual(one('// ios and android, on a simulator; vendorx\n/** made-up-4-large */\nconst scenarios = studios;\nconst names = { agent: "ldatm-app/runner", loop: "none", model_requested: "none" };\nconst file = "replay-log.jsonl";\n'), []);
});
