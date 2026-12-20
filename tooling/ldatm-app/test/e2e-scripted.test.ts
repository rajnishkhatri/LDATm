import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import { HELPERS_DIR, realCheck } from "./support/contract.js";
import { finalizesAuthored, fixtureScript, ledgerOf, scriptedSegment, storyHelpers } from "./support/scripted-run.js";
import { eventRows, inWorld, type World } from "./support/world.js";

// One scripted run end to end (ADR 0028 FF-28.9; spec ldatm-author-port, AC-AP7.12): the stage function, the port, the
// dispatcher, the events writer and the real contract checker. The helpers are fakes; no key, no device, no model.

/**
 * The names the contract table lists for a run folder: the author's files, and every file a rule of any stage reads.
 * The script the meta names and the runtime beside it are the files `author.exit.authored_has_script` and
 * `author.exit.authored_sealed` read, so they are listed too.
 */
function listed(run: string): Set<string> {
  const table = JSON.parse(fs.readFileSync(path.join(HELPERS_DIR, "schemas", "stage-contract.json"), "utf8")) as {
    stages: Record<string, { files?: string[]; entry?: Array<{ file: string }>; exit?: Array<{ file: string }> }>;
  };
  const names = new Set<string>();
  for (const stage of Object.values(table.stages)) {
    for (const name of stage.files ?? []) names.add(name);
    for (const rule of [...(stage.entry ?? []), ...(stage.exit ?? [])]) if (rule.file !== ".") names.add(rule.file);
  }
  const meta = JSON.parse(fs.readFileSync(path.join(run, "author-meta.json"), "utf8")) as { script_path?: unknown };
  if (typeof meta.script_path === "string") names.add(meta.script_path);
  names.add("replay_runtime.py");
  return names;
}

async function story(box: World, finalize = finalizesAuthored(box)) {
  const helpers = storyHelpers(box, { finalize });
  const script = fixtureScript("scripted-story.json");
  const first = await scriptedSegment(box, script, { mode: "start", helpers, check: realCheck(), ledger: ledgerOf(box) });
  const second = await scriptedSegment(box, script, { mode: "resume", helpers, check: realCheck(), ledger: ledgerOf(box) });
  return { first, second, helpers };
}

test("ADR 0028 FF-28.9: one scripted run goes end to end through the stage function, the port, the dispatcher, the events writer and the real checker: a pause, a resume in a new call, a finish, and the outcome done", async () => {
  await inWorld(async (box) => {
    const { first, second, helpers } = await story(box);
    assert.deepEqual(first.outcome, { stage: "author", outcome: "paused", pause: { kind: "ask", id: "ask-0001" } });
    assert.equal(first.exit, 5);
    assert.deepEqual(second.outcome, { stage: "author", outcome: "done" });
    assert.equal(second.exit, 0);
    assert.deepEqual(helpers.subs().filter((sub) => sub !== "schema_check"), ["start-record", "observe", "ask-status", "ask-open", "ask-status", "resume", "start-record", "stamp", "finalize"]);
    const rows = eventRows(box.run) ?? [];
    const ends = rows.filter((row) => row.type === "stage_ended");
    assert.deepEqual(ends.map((row) => [row.segment, row.outcome, row.reason]), [[1, "paused", "ask_open"], [2, "done", "authored"]]);
    for (const end of ends) assert.deepEqual(end.exit, { blocked: [], warned: (end.exit as { warned: string[] }).warned });
    const allowed = listed(box.run);
    const stray = (): string[] => fs.readdirSync(box.run).filter((name) => !allowed.has(name));
    assert.deepEqual(stray(), [], "the run folder holds a file the contract table doesn't list");
    // The folder check can fail: a file the table doesn't list is found.
    fs.writeFileSync(path.join(box.run, "notes.txt"), "made up\n");
    assert.deepEqual(stray(), ["notes.txt"]);
  });
});

test("ADR 0028 FF-28.9: the same story with the script left out by the fake finalize ends failed with exit_check_failed", async () => {
  await inWorld(async (box) => {
    const { second } = await story(box, finalizesAuthored(box, ["flow.py"]));
    assert.equal(second.outcome.outcome, "failed");
    assert.equal(second.outcome.outcome === "failed" && second.outcome.reason, "exit_check_failed");
    assert.ok(second.outcome.outcome === "failed" && second.outcome.checks.includes("author.exit.authored_has_script"));
    assert.equal(second.exit, 3);
  });
});

// --- ADR 0027 FF-27.6: the golden file. ---

import { APP_DIR } from "./support/scripted-run.js";

/**
 * The rows with what varies between two runs set aside: the times (`at`, and a stage row's `ms`) and the card's Node
 * version, which is the machine's and not the app's. Every other field must equal the golden file. Pure.
 */
function settled(rows: ReadonlyArray<Record<string, unknown>>): Array<Record<string, unknown>> {
  return rows.map((row) => {
    const out: Record<string, unknown> = { ...row, at: "<at>" };
    if (row.type === "stage_ended") out.ms = 0;
    if (row.type === "run_card") out.packages = { ...(row.packages as Record<string, string>), node: "<node>" };
    return out;
  });
}

function golden(): Array<Record<string, unknown>> {
  return fs.readFileSync(path.join(APP_DIR, "test", "fixtures", "events-golden.jsonl"), "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as Record<string, unknown>);
}

test("ADR 0027 FF-27.6: the story of FF-28.9 gives the rows of test/fixtures/events-golden.jsonl, apart from the times", async () => {
  await inWorld(async (box) => {
    await story(box);
    const rows = settled(eventRows(box.run) ?? []);
    assert.deepEqual(rows, golden());
    // Bad example: one field of one row type renamed. It fails until the golden file is updated on purpose.
    const renamed = rows.map((row) => {
      if (row.type !== "tool_result") return row;
      const { bytes, ...rest } = row;
      return { ...rest, size: bytes };
    });
    assert.notDeepEqual(renamed, golden());
  });
});
