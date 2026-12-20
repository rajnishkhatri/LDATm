import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { EventsWriter } from "../../src/adapters/events-file/writer.js";
import { SCRIPTED_LABEL, SCRIPTED_MODEL, parseScript, scriptedLoop, type Script } from "../../src/adapters/scripted/loop.js";
import type { StageOutcome } from "../../src/ports/stage.js";
import { runAuthorStage } from "../../src/stages/author.js";
import type { ContractCheck } from "../../src/stages/contract.js";
import { drive, portCard } from "../../src/stages/drive.js";
import { HELPERS_DIR, example } from "./contract.js";
import { askOpens, askStatus, fakeHelpers, pausesAgain, resumes, type FakeCall, type FakeReply, type FakeScript } from "./fake-helpers.js";
import type { World } from "./world.js";

/**
 * One scripted segment, wired as the composition root wires `--loop scripted`: the stage function, the driver over the
 * port, the scripted adapter, the dispatcher and the events writer. The helpers are fakes and the model is a script, so
 * no device and no model is reached. Tests may resume here, which the command line refuses.
 */

/** The app's folder, from `dist/test/support/`. */
export const APP_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");

/** A script from `test/fixtures/`, written by hand. */
export function fixtureScript(name: string): Script {
  const parsed = parseScript(JSON.parse(fs.readFileSync(path.join(APP_DIR, "test", "fixtures", name), "utf8")));
  if ("error" in parsed) throw new Error(`${name}: ${parsed.error}`);
  return parsed;
}

export const CAPS = { turns: 150, readTurns: 6, spendCap: (usd: number) => usd };

export async function scriptedSegment(
  box: World,
  script: Script,
  options: { mode: "start" | "resume"; helpers: ReturnType<typeof fakeHelpers>; check: ContractCheck; ledger?: string; signal?: AbortSignal },
): Promise<{ outcome: StageOutcome; exit: number }> {
  const args = { runDir: box.run, subjectsRoot: box.subjects, model: SCRIPTED_MODEL, ...(options.mode === "resume" ? { resume: true } : {}) };
  let writer: EventsWriter | undefined;
  return runAuthorStage({ runId: path.basename(box.run), runDir: box.run }, options.signal ?? new AbortController().signal, {
    openEvents: (run) => (writer = new EventsWriter({ runDir: run.runDir, runId: run.runId, stage: "author" })),
    card: () => portCard({ runDir: box.run, fixture: false, label: SCRIPTED_LABEL, loopName: "scripted", model: SCRIPTED_MODEL, appDir: APP_DIR, caps: CAPS }),
    run: drive({
      args,
      loop: scriptedLoop(script),
      loopName: "scripted",
      helpers: { execFile: options.helpers.execFile, allowlistPath: box.allowlist, pythonCmd: "python3", appiumPython: "python3", helpersDir: HELPERS_DIR },
      caps: CAPS,
      rows: (row) => writer?.write(row),
    }),
    mode: options.mode,
    check: options.check,
    ...(options.ledger !== undefined ? { ledger: options.ledger } : {}),
  });
}

/** The seal ledger of the world's subjects root, where the driver's finalize and the exit check both look. */
export function ledgerOf(box: World): string {
  return path.join(box.subjects, "ledger", "authored.jsonl");
}

/**
 * A fake `finalize` that lays down the checker's own `authored` example (plan §3.2): it is written in a folder of the
 * same name under the world's root, sealed onto the world's ledger, and copied into the run folder. The prose stays
 * where the example's intake names it. `leaveOut` names files the copy leaves out, for a bad example.
 */
export function finalizesAuthored(box: World, leaveOut: readonly string[] = []): (call: FakeCall) => FakeReply {
  return () => {
    const made = path.join(box.root, "authored", path.basename(box.run));
    fs.mkdirSync(path.dirname(ledgerOf(box)), { recursive: true });
    example("authored", made, ledgerOf(box));
    for (const name of fs.readdirSync(made)) {
      if (name === "test.md" || leaveOut.includes(name)) continue;
      fs.copyFileSync(path.join(made, name), path.join(box.run, name));
    }
    return { code: 0, stdout: JSON.stringify({ result: "authored" }) };
  };
}

/** The helpers of the story: a deferred ask the first time, a bound answer on the resume, and a finalize that authors. */
export function storyHelpers(box: World, more: FakeScript = {}): ReturnType<typeof fakeHelpers> {
  return fakeHelpers({
    "start-record": { code: 0, stdout: JSON.stringify({ result: "ok" }) },
    observe: { code: 0, stdout: JSON.stringify({ result: "ok", candidates: 3 }) },
    "ask-status": askStatus("unasked", "answered"),
    "ask-open": askOpens(),
    pause: pausesAgain(),
    resume: resumes(),
    stamp: { code: 0, stdout: JSON.stringify({ result: "ok" }) },
    finalize: finalizesAuthored(box),
    ...more,
  });
}
