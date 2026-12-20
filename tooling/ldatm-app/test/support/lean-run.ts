import fs from "node:fs";
import path from "node:path";

import { EventsWriter } from "../../src/adapters/events-file/writer.js";
import type { ReplayReply } from "../../src/adapters/lean/replay.js";
import { leanRun, type LeanStart } from "../../src/cli.js";
import type { StageOutcome } from "../../src/ports/stage.js";
import { runAuthorStage } from "../../src/stages/author.js";
import type { ContractCheck } from "../../src/stages/contract.js";
import type { ExecFileFn } from "../../src/tools.js";
import { HELPERS_DIR } from "./contract.js";
import { ledgerOf } from "./scripted-run.js";
import type { World } from "./world.js";

/**
 * A lean run through the author stage, for the tests of wave 5 (spec ldatm-author-lean-loop, AC-LL9; tasks LL53, LL54
 * and LL56). The run is built by the composition root's own `leanRun`, so the client, the state store, the caps and
 * the pause rules are the ones `--loop lean` gets. The endpoint is a list of written answers and the helpers are
 * fakes: no model is called, no address is reached, no key is read and no device is started.
 */

/** Token counts as an endpoint reports them. */
export type Tokens = { prompt_tokens: number; completion_tokens: number };

/** A tool call as an endpoint sends one. `id` is the endpoint's own. */
export function toolCall(id: string, name: string, args: Record<string, unknown> = {}): unknown {
  return { id, type: "function", function: { name, arguments: JSON.stringify(args) } };
}

/** A 200 answer: the model's words, or null when it only calls tools, its tool calls, and what it says it used. */
export function reply(content: string | null, calls: unknown[] = [], usage: Tokens = { prompt_tokens: 100, completion_tokens: 10 }): ReplayReply {
  const message = { role: "assistant", content, ...(calls.length > 0 ? { tool_calls: calls } : {}) };
  return { status: 200, headers: {}, body: { choices: [{ index: 0, message, finish_reason: calls.length > 0 ? "tool_calls" : "stop" }], usage } };
}

/** An error answer in the endpoint's error shape. */
export function failure(status: number, code: string, message: string, headers: Record<string, string> = {}): ReplayReply {
  return { status, headers, body: { error: { code, type: code, message } } };
}

export type Sent = { url: string; headers: Record<string, string>; body: { model?: unknown; messages: Array<{ role: string; content: string | null }> } };

/**
 * A fake endpoint: a `fetch` that answers from a list, or from a function of how many requests came before, and keeps
 * each request as it was sent. A request past the list's end is a connection failure.
 */
export function endpoint(answers: readonly ReplayReply[] | ((before: number) => ReplayReply)): { fetch: typeof fetch; sent: Sent[] } {
  const sent: Sent[] = [];
  const fake = async (url: unknown, init: RequestInit = {}): Promise<Response> => {
    const answer = typeof answers === "function" ? answers(sent.length) : answers[sent.length];
    sent.push({ url: String(url), headers: { ...(init.headers as Record<string, string>) }, body: JSON.parse(String(init.body)) as Sent["body"] });
    if (answer === undefined) throw new Error("the fake endpoint has no answer left");
    return new Response(JSON.stringify(answer.body), { status: answer.status, headers: answer.headers });
  };
  return { fetch: fake as typeof fetch, sent };
}

/**
 * One call of the author stage on the lean loop. `mode: "resume"` is a resume in a new call: a new adapter object and
 * a new file store, from what the first call left in the run folder. The command line refuses `--resume` on a fixture
 * run, so a test resumes here, as the scripted loop's tests do (`scriptedSegment`).
 */
export async function leanSegment(
  box: World,
  start: LeanStart,
  options: { mode: "start" | "resume"; execFile: ExecFileFn; check: ContractCheck; env?: Readonly<Record<string, string | undefined>>; log?: (line: string) => void },
): Promise<{ outcome: StageOutcome; exit: number }> {
  const args = { runDir: box.run, subjectsRoot: box.subjects, model: start.profile.name, ...(options.mode === "resume" ? { resume: true } : {}) };
  let writer: EventsWriter | undefined;
  const built = leanRun(args, start, { execFile: options.execFile, allowlistPath: box.allowlist, env: options.env ?? {}, log: options.log ?? (() => {}) }, (row) => writer?.write(row));
  return runAuthorStage({ runId: path.basename(box.run), runDir: box.run }, new AbortController().signal, {
    openEvents: (run) => (writer = new EventsWriter({ runDir: run.runDir, runId: run.runId, stage: "author" })),
    card: built.card,
    run: built.run,
    mode: options.mode,
    check: options.check,
    ledger: ledgerOf(box),
  });
}

/**
 * The names the stage contract table lists for a run folder, as `e2e-scripted.test.ts` reads them for FF-28.9: the
 * author's files, every file a rule of any stage reads, the script the meta names and the runtime beside it.
 */
export function listed(run: string): Set<string> {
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

/** Every file under a folder, with its text, by its path from the folder. */
export function filesUnder(dir: string): Array<{ file: string; text: string }> {
  const out: Array<{ file: string; text: string }> = [];
  const walk = (at: string): void => {
    for (const entry of fs.readdirSync(at, { withFileTypes: true })) {
      const full = path.join(at, entry.name);
      if (entry.isDirectory()) walk(full);
      else out.push({ file: path.relative(dir, full), text: fs.readFileSync(full, "utf8") });
    }
  };
  walk(dir);
  return out.sort((a, b) => a.file.localeCompare(b.file));
}
