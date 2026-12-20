import fs from "node:fs";
import os from "node:os";
import path from "node:path";

/** A session id is used as a file name, so only an id's own characters are accepted. */
const SESSION_ID = /^[A-Za-z0-9][A-Za-z0-9_-]*$/;
const POLL_MS = 100;

/**
 * The session's running cost, from the transcript Claude Code saves. An aborted query gives no result event,
 * so this is the only record of what its calls cost. The SDK's types say a resumed session "continues from the
 * total its transcript saved" (sdk.d.ts, total_cost_usd), but the line's shape (`cost-state`, `totalCostUSD`)
 * is not documented: it was read from three recorded runs on 2026-12-13. So every miss returns null, and the
 * caller records that the spend is missing.
 *
 * Claude Code writes the line as it exits, up to about 0.25 s after the query rejects, so a total that is not
 * above `floor` (what the earlier segments spent) is waited for, up to `waitMs`.
 */
export async function transcriptSpend(
  sessionId: string,
  floor: number,
  at: { configDir?: string; waitMs?: number } = {},
): Promise<number | null> {
  if (!SESSION_ID.test(sessionId)) return null;
  const configDir = at.configDir ?? process.env.CLAUDE_CONFIG_DIR ?? path.join(os.homedir(), ".claude");
  const deadline = Date.now() + (at.waitMs ?? 3000);
  for (;;) {
    const file = onlyTranscript(configDir, sessionId);
    if (file === null) return null;
    const total = lastTotal(file, sessionId);
    if (total !== null && total > floor) return total;
    if (Date.now() >= deadline) return null;
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  }
}

function onlyTranscript(configDir: string, sessionId: string): string | null {
  try {
    const projects = path.join(configDir, "projects");
    const found = fs.readdirSync(projects).map((name) => path.join(projects, name, `${sessionId}.jsonl`)).filter((file) => fs.existsSync(file));
    return found.length === 1 ? (found[0] ?? null) : null;
  } catch {
    return null;
  }
}

function lastTotal(file: string, sessionId: string): number | null {
  let lines: string[];
  try {
    lines = fs.readFileSync(file, "utf8").split("\n");
  } catch {
    return null;
  }
  for (const line of lines.reverse()) {
    if (!line.includes('"cost-state"')) continue;
    try {
      const row = JSON.parse(line) as { type?: unknown; sessionId?: unknown; totalCostUSD?: unknown };
      if (row.type === "cost-state" && row.sessionId === sessionId && typeof row.totalCostUSD === "number" && Number.isFinite(row.totalCostUSD)) {
        return row.totalCostUSD;
      }
    } catch {
      // A line still being written: an earlier whole line, or the next poll, has the total.
    }
  }
  return null;
}
