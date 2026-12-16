import fs from "node:fs";
import path from "node:path";

/**
 * ADR 0026, Decision 1 and 2: code, not the model, picks the earlier runs the intake agent may read, and the
 * files of each. A run is a sibling folder of the current run. No screen, transcript, log or `.env` file is
 * ever picked: only the run's script, its `author-plan.json` and a digest of its questions and answers.
 */

/** Up to this many runs of the same test, and this many passing runs of other tests. */
export const SAME_TEST_RUNS = 4;
export const OTHER_TEST_RUNS = 2;
/** Of the same test's runs, at most this many passing runs come before the app runs that asked questions. */
const SAME_TEST_PASSING_FIRST = 2;
/** A file is cut at this many bytes, and the files of all runs together at the second number. */
export const FILE_BYTES = 64 * 1024;
export const TOTAL_BYTES = 512 * 1024;
const NOTE_CHARS = 300;

export interface PickedFile {
  /** The name the agent reads it by: `<run label>/<file>`. */
  name: string;
  text: string;
  /** True when the file was longer than FILE_BYTES and was cut. */
  cut: boolean;
}

export interface EarlierRun {
  /** `run-1`, `run-2`, … in pick order. */
  label: string;
  runId: string;
  testSlug: string;
  sameTest: boolean;
  /** The replay verdict was PASS. */
  passed: boolean;
  /** The Author app wrote it: it holds `author-plan.json`. */
  authorApp: boolean;
  files: PickedFile[];
}

export interface PickInput {
  /** The current run's folder; its siblings are the earlier runs. */
  runDir: string;
  /** The test file of the current run. Its name without the extension is the test's slug. */
  testPath: string;
  prose: string;
  platform?: string | null;
  appId?: string | null;
  /** Validation: leave the same test's runs out, so only other tests' runs are picked. */
  hideSameTest?: boolean;
}

export interface Picked {
  runs: EarlierRun[];
  /** Why no run was picked; null when at least one was. */
  reason: string | null;
}

interface Found {
  runId: string;
  testSlug: string;
  testPath: string | null;
  sameTest: boolean;
  passed: boolean;
  authorApp: boolean;
  hasAsks: boolean;
  dir: string;
}

export function testSlug(testPath: string): string {
  return path.basename(testPath).replace(/\.[^.]+$/, "");
}

export function pickEarlierRuns(input: PickInput): Picked {
  const runsDir = path.dirname(path.resolve(input.runDir));
  const own = path.basename(path.resolve(input.runDir));
  const slug = testSlug(input.testPath);
  let names: string[];
  try {
    names = fs.readdirSync(runsDir);
  } catch {
    return { runs: [], reason: "runs_folder_unreadable" };
  }
  const found: Found[] = [];
  for (const name of names.sort().reverse()) {
    if (!name.startsWith("run-") || name === own) continue;
    const dir = path.join(runsDir, name);
    const run = readRun(dir, name, slug, input);
    if (run !== null) found.push(run);
  }
  const same = input.hideSameTest === true ? [] : pickSameTest(found.filter((run) => run.sameTest));
  const other = pickOtherTests(found.filter((run) => !run.sameTest && run.passed), input.prose);
  const runs: EarlierRun[] = [];
  let budget = TOTAL_BYTES;
  for (const run of [...same, ...other]) {
    const label = `run-${runs.length + 1}`;
    const files = runFiles(run, label).filter((file) => {
      const size = Buffer.byteLength(file.text, "utf8");
      if (size > budget) return false;
      budget -= size;
      return true;
    });
    if (files.length > 0) {
      runs.push({ label, runId: run.runId, testSlug: run.testSlug, sameTest: run.sameTest, passed: run.passed, authorApp: run.authorApp, files });
    }
  }
  if (runs.length > 0) return { runs, reason: null };
  return { runs, reason: found.length === 0 ? "no_earlier_runs" : "no_readable_files" };
}

function readRun(dir: string, runId: string, slug: string, input: PickInput): Found | null {
  const intake = readJson(path.join(dir, "intake.json"));
  if (intake === null) return null;
  const target = asObject(intake.target);
  const platform = typeof target?.platform === "string" ? target.platform : null;
  if (typeof input.platform === "string" && input.platform !== "" && platform !== input.platform) return null;
  const appId = asObject(target?.build)?.bundle_id;
  // Old runs record no app id; a run is left out only when both ids are known and differ.
  if (typeof input.appId === "string" && input.appId !== "" && typeof appId === "string" && appId !== "" && appId !== input.appId) return null;
  const source = asObject(intake.test_source)?.path;
  const testPath = typeof source === "string" && source !== "" ? source : null;
  const runSlug = testPath !== null ? testSlug(testPath) : null;
  if (runSlug === null) return null;
  const verdict = readJson(path.join(dir, "verdict.json"));
  return {
    runId,
    testSlug: runSlug,
    testPath,
    sameTest: runSlug === slug,
    passed: verdict?.verdict === "PASS",
    authorApp: fs.existsSync(path.join(dir, "author-plan.json")),
    hasAsks: askFiles(dir).length > 0,
    dir,
  };
}

/** Passing runs first, then the app runs that asked questions, then the rest; newest first in each group. */
function pickSameTest(runs: Found[]): Found[] {
  const chosen: Found[] = [];
  const add = (run: Found | undefined): void => {
    if (run !== undefined && !chosen.includes(run) && chosen.length < SAME_TEST_RUNS) chosen.push(run);
  };
  runs.filter((run) => run.passed).slice(0, SAME_TEST_PASSING_FIRST).forEach(add);
  runs.filter((run) => run.authorApp && run.hasAsks).forEach(add);
  runs.filter((run) => run.passed).forEach(add);
  runs.forEach(add);
  return chosen;
}

/** The newest passing run of each of the OTHER_TEST_RUNS other tests whose wording is closest to this test. */
function pickOtherTests(runs: Found[], prose: string): Found[] {
  const mine = words(prose);
  const newest = new Map<string, Found>();
  for (const run of runs) if (!newest.has(run.testSlug)) newest.set(run.testSlug, run);
  return [...newest.values()]
    .map((run) => ({ run, score: overlap(mine, words(readText(run.testPath) ?? run.testSlug.replace(/-/g, " "))) }))
    .filter((entry) => entry.score > 0)
    .sort((a, b) => b.score - a.score || a.run.testSlug.localeCompare(b.run.testSlug))
    .slice(0, OTHER_TEST_RUNS)
    .map((entry) => entry.run);
}

function runFiles(run: Found, label: string): PickedFile[] {
  const files: PickedFile[] = [];
  for (const name of [`${run.testSlug}.py`, "author-plan.json"]) {
    const text = readText(path.join(run.dir, name));
    if (text !== null) files.push(capped(`${label}/${name}`, text));
  }
  const digest = askDigest(run.dir);
  if (digest.length > 0) files.push(capped(`${label}/asks.json`, `${JSON.stringify(digest, null, 1)}\n`));
  return files;
}

function capped(name: string, text: string): PickedFile {
  const bytes = Buffer.from(text, "utf8");
  if (bytes.length <= FILE_BYTES) return { name, text, cut: false };
  return { name, text: `${bytes.subarray(0, FILE_BYTES).toString("utf8")}\n[cut at ${FILE_BYTES} bytes]\n`, cut: true };
}

export interface AskDigest {
  ask_id: string;
  form: "decision" | "signed";
  prose_step: string | null;
  question: string;
  answer: string;
}

// What each answer did, written by code from the specs, so no model's reading of it reaches the author as the
// person's (Tier 1, 2026-12-15). The signed form's choices are AC-IB3.5's; the decision form's are Table R5's.
const CHOICE_MEANING: Record<string, string> = {
  A: "accepted the agent's proposal",
  B: "picked another row on the screen",
  C: "said it was the wrong screen and stopped the run",
  D: "wrote a free-text answer, which binds nothing (its text is not copied)",
};
const DECISION_MEANING: Record<string, string> = {
  pick: "picked a row on the screen as the item",
  typed: "typed the item's screen text",
  note: "wrote a note, which binds nothing (its text is not copied)",
  go_on: "let the run go on; this settled nothing about the word",
  wrong_tap: "said the agent's tap was wrong",
  back: "sent the device back",
  stop: "stopped the run",
};

/**
 * One entry per answered ask: what was asked and what the person answered. A follow-up form (`ask-0003.t2.json`)
 * is left out: its first form holds the question. Only the answer's choice is copied, never free text.
 */
export function askDigest(runDir: string): AskDigest[] {
  const out: AskDigest[] = [];
  for (const file of askFiles(runDir)) {
    const ask = readJson(path.join(runDir, "asks", file));
    const answer = readJson(path.join(runDir, "asks", file.replace(/\.json$/, ".answer.json")));
    if (ask === null || answer === null) continue;
    const askId = typeof ask.ask_id === "string" ? ask.ask_id : file.replace(/\.json$/, "");
    const decisions = Array.isArray(ask.decisions) ? ask.decisions.map(asObject).filter((item) => item !== null) : [];
    if (decisions.length > 0) {
      const answers = answerList(answer.answers);
      decisions.forEach((decision, index) => {
        out.push({
          ask_id: askId,
          form: "decision",
          prose_step: decision.prose_ref === undefined || decision.prose_ref === null ? null : String(decision.prose_ref),
          question: note(`"${String(decision.phrase ?? "")}" (${String(decision.cause ?? "")}): ${String(decision.reasoning ?? decision.prose_text ?? "")}`),
          answer: meaningOf(answers[index], DECISION_MEANING),
        });
      });
      continue;
    }
    const choice = typeof answer.choice === "string" ? answer.choice : "";
    out.push({
      ask_id: askId,
      form: "signed",
      prose_step: ask.prose_step === undefined || ask.prose_step === null ? null : String(ask.prose_step),
      question: note(`${String(ask.trigger ?? "")}: ${String(ask.proposal ?? "")} Reason: ${String(ask.reason ?? "")}`),
      answer: meaningOf(choice, CHOICE_MEANING),
    });
  }
  return out;
}

function meaningOf(answer: string | undefined, meanings: Record<string, string>): string {
  if (answer === undefined || answer === "" || answer === "no answer") return "no answer";
  return `${answer}: ${meanings[answer] ?? "an answer this digest has no meaning for"}`;
}

function answerList(value: unknown): string[] {
  let list: unknown = value;
  if (typeof value === "string") {
    try {
      list = JSON.parse(value.replace(/'/g, '"'));
    } catch {
      return [];
    }
  }
  if (!Array.isArray(list)) return [];
  // An answer names the decision it answers by `position`; without one, the list order stands.
  const out: string[] = [];
  list.forEach((item, index) => {
    const entry = asObject(item);
    const at = typeof entry?.position === "number" && Number.isInteger(entry.position) && entry.position >= 0 ? entry.position : index;
    out[at] = typeof entry?.answer === "string" ? entry.answer : "no answer";
  });
  return out;
}

function askFiles(runDir: string): string[] {
  try {
    return fs.readdirSync(path.join(runDir, "asks")).filter((name) => /^ask-\d{4}\.json$/.test(name)).sort();
  } catch {
    return [];
  }
}

function note(text: string): string {
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length > NOTE_CHARS ? `${flat.slice(0, NOTE_CHARS)}…` : flat;
}

function words(text: string): Set<string> {
  return new Set((text.toLowerCase().match(/[a-z]{3,}/g) ?? []).filter((word) => !STOP_WORDS.has(word)));
}

const STOP_WORDS = new Set(["the", "and", "tap", "that", "this", "with", "for", "from", "then", "are", "into", "test", "step", "steps", "expected", "result", "app", "screen", "button"]);

function overlap(a: Set<string>, b: Set<string>): number {
  let shared = 0;
  for (const word of a) if (b.has(word)) shared += 1;
  const union = a.size + b.size - shared;
  return union === 0 ? 0 : shared / union;
}

function readText(file: string | null): string | null {
  if (file === null) return null;
  try {
    return fs.readFileSync(file, "utf8");
  } catch {
    return null;
  }
}

function readJson(file: string): Record<string, unknown> | null {
  const text = readText(file);
  if (text === null) return null;
  try {
    return asObject(JSON.parse(text));
  } catch {
    return null;
  }
}

function asObject(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Record<string, unknown>) : null;
}
