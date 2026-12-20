import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { SCRIPTED_LABEL, scriptedLoop, type Script } from "../src/adapters/scripted/loop.js";
import type { AuthorLoop, SegmentInput } from "../src/ports/author-loop.js";
import type { LoopRun } from "../src/ports/stage.js";
import { parseAuthorArgs, runAuthorEnded } from "../src/runner.js";
import { drive, type DriveInput } from "../src/stages/drive.js";
import { HELPERS_DIR } from "./support/contract.js";
import { askOpens, askStatus, fakeHelpers, flag, pausesAgain, resumes, type FakeScript } from "./support/fake-helpers.js";
import { argv, handTimer, inWorld, result, scripted, type World } from "./support/world.js";

// The driver over the port (ADR 0028, rules 8 and 9; spec ldatm-author-port, AC-AP7.3, AC-AP7.11). Fake helpers stand
// in for the Python ones, so no device is reached, and the loop is scripted, so no model is called.

/** The input the deferred ask carries on both paths: the same proposal, so the two pause files can be compared. */
const ASK_INPUT = { step_index: 1, trigger: "T1", prose_step: "E", proposal: "The site title row shows the My Site screen.", reason: "No row says My Site.", rows: ["site-title-button"], observe_path: "sources/observe-0002.xml" };

function driveInput(box: World, loop: AuthorLoop, helpers: ReturnType<typeof fakeHelpers>, more: string[] = []): DriveInput {
  return {
    args: parseAuthorArgs(argv(box, ...more)),
    loop,
    loopName: "scripted",
    helpers: { execFile: helpers.execFile, allowlistPath: box.allowlist, pythonCmd: "python3", appiumPython: "python3", helpersDir: HELPERS_DIR },
    caps: { turns: 150, readTurns: 6, spendCap: (usd) => usd },
    rows: () => {},
  };
}

async function driven(input: DriveInput): Promise<LoopRun> {
  return drive(input)(async () => true, new AbortController().signal);
}

/** A loop that counts its segments and plays nothing. */
function counting(): { loop: AuthorLoop; segments: SegmentInput[] } {
  const segments: SegmentInput[] = [];
  return {
    segments,
    loop: {
      label: SCRIPTED_LABEL,
      capabilities: () => ({ pause: true, read: true, thinking: false, spend: "none" }),
      run: async (segment) => {
        segments.push(segment);
        return { usage: { turns: 0, usd: 0, ms: 0 }, kind: "stopped", reason: "ended_without_finalize" };
      },
      cancel: async () => {},
    },
  };
}

const PAUSE_HELPERS: FakeScript = { "ask-open": askOpens(), "ask-status": askStatus("unasked"), pause: pausesAgain(), resume: resumes() };

test("AP84 (AC-AP7.11): a pause through the port writes what the runner's pause writes, through the same helper", async () => {
  let claude: { exit: number; askOpen: string[]; proposal: string } | undefined;
  await inWorld(async (box) => {
    const helpers = fakeHelpers(PAUSE_HELPERS);
    const query = scripted(async function* () {
      yield { type: "session", session_id: "sess-1" };
      yield result("success", { stop_reason: "tool_deferred", deferred_tool_use: { id: "toolu_01", name: "mcp__ldatm__ask", input: ASK_INPUT } });
    }).query;
    const ran = await runAuthorEnded(parseAuthorArgs(argv(box)), { execFile: helpers.execFile, query, timer: handTimer().timer, allowlistPath: box.allowlist, log: () => {} });
    const opened = helpers.calls.find((call) => call.sub === "ask-open");
    assert.ok(opened);
    claude = { exit: ran.exit, askOpen: opened.args.map((arg) => arg.split(box.run).join("<run>")), proposal: fs.readFileSync(path.join(box.run, "deferred-tool-use.json"), "utf8") };
  });
  await inWorld(async (box) => {
    const helpers = fakeHelpers(PAUSE_HELPERS);
    const script: Script = { schema: 1, segments: [{ start: "first", steps: [{ say: "I ask." }, { pause: "ask", input: ASK_INPUT }] }] };
    const ran = await driven(driveInput(box, scriptedLoop(script), helpers));
    assert.equal(ran.exit, 5);
    assert.deepEqual(ran.ending, { kind: "deferred" });
    assert.equal(ran.exit, claude?.exit);
    const opened = helpers.calls.find((call) => call.sub === "ask-open");
    assert.ok(opened, "the pause went through the helper's ask-open");
    const ours = opened.args.map((arg) => arg.split(box.run).join("<run>"));
    // The same flags in the same order. The values that name the loop's own words differ: the session id holds the
    // token (plan §3.4), the call id is the script's, and the tool name is the port's.
    const names = (args: readonly string[]) => args.filter((arg) => arg.startsWith("--"));
    assert.deepEqual(names(ours), names(claude?.askOpen ?? []));
    for (const same of ["--run-dir", "--step-index", "--proposal", "--arm"]) assert.equal(flag(ours, same), flag(claude?.askOpen ?? [], same), same);
    assert.equal(flag(ours, "--session-id"), `${SCRIPTED_LABEL}:1`);
    assert.equal(fs.readFileSync(path.join(box.run, "deferred-tool-use.json"), "utf8"), claude?.proposal);
    const state = JSON.parse(fs.readFileSync(path.join(box.run, "pause-state.json"), "utf8")) as { open: unknown; session_id: string };
    assert.deepEqual(state.open, { kind: "ask", id: "ask-0001" });
    assert.ok(!fs.existsSync(path.join(box.run, "resume-token.json")), "no new pause file");
  });
});

test("AP84 (AC-AP7.3): a resume whose pause another loop wrote is refused with exit 2, and the loop is called zero times", async () => {
  for (const session of ["sess-1", "ldatm-app:sess-1", "ldatm-app/other:1", ""]) {
    await inWorld(async (box) => {
      fs.writeFileSync(path.join(box.run, "pause-state.json"), JSON.stringify({ open: { kind: "ask", id: "ask-0001" }, arm: "C", session_id: session, spend_usd: 0.5, turns: 3 }));
      const helpers = fakeHelpers(PAUSE_HELPERS);
      const spy = counting();
      const ran = await driven(driveInput(box, spy.loop, helpers, ["--resume"]));
      assert.equal(ran.exit, 2, session);
      assert.deepEqual(ran.ending, { kind: "gate_refused" });
      assert.equal(spy.segments.length, 0, `${session}: the loop was called`);
      assert.deepEqual(helpers.subs().filter((sub) => sub !== "schema_check"), [], `${session}: a helper ran after the refusal`);
    });
  }
});

test("AP84: a read start gets ask and read_answer only, as on the Claude path; then the resume gets the eight tools and what is left of the caps", async () => {
  await inWorld(async (box) => {
    fs.writeFileSync(path.join(box.run, "pause-state.json"), JSON.stringify({ open: { kind: "ask", id: "ask-0001" }, arm: "C", session_id: `${SCRIPTED_LABEL}:1`, spend_usd: 0.5, turns: 3 }));
    let byId = 0;
    const helpers = fakeHelpers({ ...PAUSE_HELPERS, "ask-status": (call) => ({ code: 0, stdout: JSON.stringify({ status: call.args.includes("--ask-id") ? (byId++ === 0 ? "to_read" : "answered") : "to_read" }) }) });
    const seen: Array<{ kind: string; allowed: readonly string[]; turns: number }> = [];
    const inner = scriptedLoop({
      schema: 1,
      segments: [
        { start: "first", steps: [{ pause: "ask", input: ASK_INPUT }] },
        { start: "read", steps: [{ call: "ask", input: ASK_INPUT }, { call: "act", input: { candidate_id: "row-1" } }] },
        { start: "resume", steps: [{ finalize: true }] },
      ],
    });
    const loop: AuthorLoop = { ...inner, label: inner.label, run: (segment) => { seen.push({ kind: segment.start.kind, allowed: segment.tools.allowed, turns: segment.caps.turns }); return inner.run(segment); } };
    const ran = await driven(driveInput(box, loop, helpers, ["--resume"]));
    assert.deepEqual(seen.map((item) => item.kind), ["read", "resume"]);
    assert.deepEqual(seen[0]?.allowed, ["ask", "read_answer"]);
    assert.equal(seen[0]?.turns, 6, "a read start gets the read segment's cap");
    assert.deepEqual([...(seen[1]?.allowed ?? [])].sort(), ["act", "ask", "finalize", "lint", "observe", "read_answer", "stamp", "write_plan"]);
    assert.ok((seen[1]?.turns ?? 0) < 150, "the resume gets what is left of the turn cap");
    assert.equal(helpers.subs().includes("act"), false, "the read start reached no device tool");
    assert.ok(helpers.subs().includes("pause"), "the read segment's use was recorded through the pause helper");
    assert.equal(ran.exit, 0);
    assert.deepEqual(ran.ending, { kind: "authored" });
  });
});
