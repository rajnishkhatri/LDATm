import fs from "node:fs";
import path from "node:path";

/** Set status and failure_reason only. Leave an authored run, and an existing no_progress reason, untouched. */
export function writeFailure(runDir: string, reason: string): void {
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
  if (typeof current.failure_reason === "string" && current.failure_reason.startsWith("no_progress:")) return;
  const next: Record<string, unknown> = {
    ...current,
    status: "attempted_and_failed",
    failure_reason: reason,
  };
  fs.writeFileSync(file, `${JSON.stringify(next)}\n`);
}
