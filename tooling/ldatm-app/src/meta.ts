import fs from "node:fs";
import path from "node:path";

import { deriveCode } from "./wire/reasons.js";

/** The agent this app records for its own runs. */
export const APP_LABEL = "ldatm-app";

/** Who wrote a failure: the agent and the model the run asked for (AC-AP6.11). */
export interface FailureAuthor {
  agent: string;
  model: string;
}

/**
 * Set status and failure_reason, with the code the stored reason derives, and the agent and model (AC-AP6.11). Leave an
 * authored run untouched. An existing no_progress reason is kept, and the code follows it. An agent and a model another
 * writer recorded are kept.
 */
export function writeFailure(runDir: string, reason: string, by: FailureAuthor): void {
  const file = path.join(runDir, "author-meta.json");
  let current: Record<string, unknown> = {};
  if (fs.existsSync(file)) {
    const raw = fs.readFileSync(file, "utf8");
    let parsed: unknown;
    try {
      parsed = JSON.parse(raw);
    } catch (err) {
      throw new Error(
        `author-meta.json is not JSON (${err instanceof Error ? err.message : "parse failed"}); it was not rewritten`,
      );
    }
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      throw new Error("author-meta.json is not an object; it was not rewritten");
    }
    current = parsed as Record<string, unknown>;
  }
  if (current.status === "authored") return;
  const kept = typeof current.failure_reason === "string" && current.failure_reason.startsWith("no_progress:");
  const stored = kept ? (current.failure_reason as string) : reason;
  const named = (value: unknown): value is string => typeof value === "string" && value !== "";
  const next: Record<string, unknown> = {
    ...current,
    status: kept ? current.status : "attempted_and_failed",
    failure_reason: stored,
    failure_code: deriveCode(stored),
    agent: named(current.agent) ? current.agent : by.agent,
    model: named(current.model) ? current.model : by.model,
  };
  fs.writeFileSync(file, `${JSON.stringify(next)}\n`);
}
