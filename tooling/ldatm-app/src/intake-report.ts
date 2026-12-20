import fs from "node:fs";
import path from "node:path";
import { z } from "zod";

import type { EarlierRun } from "./intake-runs.js";

/** The file the intake stage writes in the run folder (ADR 0026, Decision 5). */
export const INTAKE_REPORT_FILE = "intake-report.json";

/** A prose step: its number, or `E` for the test's expected result. */
const step = z.string().regex(/^(\d+|E)$/).describe('The prose step: its number, such as "2", or "E" for the expected result');

/** The input shape of `submit_list`: the agent's whole list, checked by code before it is kept. */
export const listShape = {
  intent: z.string().min(1).describe("What the test is for and what must be true at the end for it to pass, in one to three plain sentences"),
  candidates: z
    .array(
      z
        .object({
          step,
          action: z.enum(["tap", "type", "check", "no_tap"]).describe("What the earlier run did for this step; no_tap when it found the app already in place"),
          locator: z.string().min(1).nullable().describe("The locator or label exactly as written in that run's files, or null"),
          from_run: z.string().nullable().describe("The run label, such as run-1, or null when no earlier run covers the step"),
          try_first: z.boolean().describe("True for the one candidate of this step the author should try first"),
          note: z.string().describe("One short line"),
        })
        .strict(),
    )
    .describe("Candidates for each prose step, in step order"),
  earlier_answers: z
    .array(
      z
        .object({
          step,
          from_run: z.string().describe("The run label whose asks.json holds the answer"),
          ask_id: z.string().describe("The ask_id in that asks.json"),
          reading: z
            .string()
            .describe("One line: what this answer bears on for the step. Say only what the person chose; code adds what the answer did"),
        })
        .strict(),
    )
    .describe("A person's earlier answer that bears on a step"),
  open_questions: z.array(z.string()).describe("What neither the test nor the earlier runs settle; an empty list is fine"),
};
export const IntakeList = z.object(listShape).strict();
export type IntakeList = z.infer<typeof IntakeList>;

export interface KeptCandidate {
  step: string;
  action: IntakeList["candidates"][number]["action"];
  locator: string | null;
  from_run: string | null;
  run_id: string | null;
  /** Set by code from the run's verdict, never taken from the model. */
  run_passed: boolean | null;
  try_first: boolean;
  note: string;
}

export interface DroppedCandidate extends KeptCandidate {
  reason: "unknown_run" | "locator_not_in_files" | "locator_without_run";
}

export interface KeptAnswer {
  step: string;
  from_run: string;
  run_id: string;
  ask_id: string;
  /** Copied by code from the run's digest. */
  question: string;
  /** The answer and what it did, written by code from the run's digest. */
  answer: string;
  /** The intake agent's own reading, labelled as such wherever it is shown. */
  reading: string;
}

export interface CheckedList {
  candidates: KeptCandidate[];
  dropped: DroppedCandidate[];
  earlier_answers: KeptAnswer[];
  dropped_answers: Array<{ step: string; from_run: string; ask_id: string; reason: "unknown_ask" }>;
}

/**
 * ADR 0026, Decision 5 (AC-26.4): keep a candidate only when its locator appears word for word in the files of
 * the run it names, and never mark a failed run's candidate as the one to try first. `\uXXXX` escapes in a script are read both as written and as the character, so a label a
 * script spells with an escape still matches. An earlier answer is kept only when its ask is in the run's digest,
 * and its question and answer are copied from there.
 */
export function checkList(list: IntakeList, runs: readonly EarlierRun[]): CheckedList {
  const byLabel = new Map(runs.map((run) => [run.label, run]));
  const out: CheckedList = { candidates: [], dropped: [], earlier_answers: [], dropped_answers: [] };
  for (const item of list.candidates) {
    const run = item.from_run === null ? undefined : byLabel.get(item.from_run);
    const base: KeptCandidate = {
      step: item.step,
      action: item.action,
      locator: item.locator,
      from_run: item.from_run,
      run_id: run?.runId ?? null,
      run_passed: run === undefined ? null : run.passed,
      // Tier 1 (2026-12-15): a failed run's item is never the one to try first, whatever the agent marked.
      try_first: item.try_first && run?.passed !== false,
      note: item.note,
    };
    if (item.from_run !== null && run === undefined) {
      out.dropped.push({ ...base, reason: "unknown_run" });
    } else if (item.locator !== null && run === undefined) {
      out.dropped.push({ ...base, reason: "locator_without_run" });
    } else if (item.locator !== null && run !== undefined && !inFiles(item.locator, run)) {
      out.dropped.push({ ...base, reason: "locator_not_in_files" });
    } else {
      out.candidates.push(base);
    }
  }
  for (const item of list.earlier_answers) {
    const run = byLabel.get(item.from_run);
    const digest = run === undefined ? [] : readDigest(run);
    const entry = digest.find((ask) => ask.ask_id === item.ask_id && (ask.prose_step === null || ask.prose_step === item.step));
    if (run === undefined || entry === undefined) {
      out.dropped_answers.push({ step: item.step, from_run: item.from_run, ask_id: item.ask_id, reason: "unknown_ask" });
      continue;
    }
    out.earlier_answers.push({
      step: item.step,
      from_run: item.from_run,
      run_id: run.runId,
      ask_id: item.ask_id,
      question: entry.question,
      answer: entry.answer,
      reading: item.reading,
    });
  }
  return out;
}

/** The locators of a checked list that were not found, for the tool's reply to the agent. */
export function notFound(checked: CheckedList): string[] {
  return checked.dropped.map((item) => `step ${item.step}, ${item.from_run ?? "no run"}: ${JSON.stringify(item.locator)} (${item.reason})`);
}

function inFiles(locator: string, run: EarlierRun): boolean {
  const wanted = [locator, unescape(locator)];
  return run.files.some((file) => {
    const texts = [file.text, unescape(file.text)];
    return texts.some((text) => wanted.some((value) => value !== "" && text.includes(value)));
  });
}

function unescape(text: string): string {
  return text.replace(/\\u([0-9a-fA-F]{4})/g, (_match, hex: string) => String.fromCharCode(Number.parseInt(hex, 16)));
}

function readDigest(run: EarlierRun): Array<{ ask_id: string; prose_step: string | null; question: string; answer: string }> {
  const file = run.files.find((item) => item.name === `${run.label}/asks.json`);
  if (file === undefined || file.cut) return [];
  try {
    const parsed: unknown = JSON.parse(file.text);
    return Array.isArray(parsed) ? (parsed as Array<{ ask_id: string; prose_step: string | null; question: string; answer: string }>) : [];
  } catch {
    return [];
  }
}

/** Why the stage kept no list. `ready` means it did. */
export type IntakeOutcome =
  | "ready"
  | "no_earlier_runs"
  | "no_readable_files"
  | "runs_folder_unreadable"
  | "no_list_submitted"
  | "max_turns"
  | "max_budget"
  | "during_execution"
  | "structured_output_retries"
  | "refusal"
  | "api_error"
  | "time_limit"
  | "runner_error";

export interface IntakeReport {
  schema_version: 1;
  written_at: string;
  outcome: IntakeOutcome;
  /** One line on why; null when the outcome is ready. */
  reason: string | null;
  /** The run's model; null when no model call was made. */
  model: string | null;
  session_id: string | null;
  /** The intake agent's spend. When the run gave no figure, its cap, so the stop-loss never counts too little. */
  cost_usd: number;
  turns: number;
  duration_ms: number;
  hide_same_test: boolean;
  runs: Array<{ label: string; run_id: string; test: string; same_test: boolean; passed: boolean; author_app: boolean; files: string[] }>;
  intent: string | null;
  candidates: KeptCandidate[];
  dropped: DroppedCandidate[];
  earlier_answers: KeptAnswer[];
  dropped_answers: CheckedList["dropped_answers"];
  open_questions: string[];
}

export function runsManifest(runs: readonly EarlierRun[]): IntakeReport["runs"] {
  return runs.map((run) => ({
    label: run.label,
    run_id: run.runId,
    test: run.testSlug,
    same_test: run.sameTest,
    passed: run.passed,
    author_app: run.authorApp,
    files: run.files.map((file) => file.name),
  }));
}

/** Write the report whole: a temporary file, then a rename, so a reader never sees half of it. */
export function writeReport(file: string, report: IntakeReport): void {
  const tmp = `${file}.tmp-${process.pid}`;
  fs.writeFileSync(tmp, `${JSON.stringify(report, null, 2)}\n`, { encoding: "utf8", mode: 0o600 });
  fs.renameSync(tmp, file);
}

export function readReport(runDir: string): IntakeReport | null {
  try {
    const parsed = JSON.parse(fs.readFileSync(path.join(runDir, INTAKE_REPORT_FILE), "utf8")) as IntakeReport;
    return typeof parsed === "object" && parsed !== null && parsed.schema_version === 1 ? parsed : null;
  } catch {
    return null;
  }
}

/** AC-26.7: what the intake stage used of the run's stop-loss. Nothing when it never ran. */
export function intakeUsage(runDir: string): { spentUsd: number; activeMs: number } {
  const report = readReport(runDir);
  if (report === null) return { spentUsd: 0, activeMs: 0 };
  const spent = typeof report.cost_usd === "number" && report.cost_usd >= 0 ? report.cost_usd : 0;
  const active = typeof report.duration_ms === "number" && report.duration_ms >= 0 ? report.duration_ms : 0;
  return { spentUsd: spent, activeMs: active };
}
