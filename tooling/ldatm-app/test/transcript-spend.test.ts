import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { transcriptSpend } from "../src/adapters/claude-sdk/transcript-spend.js";

// R2: the running total Claude Code keeps in the session transcript, read when an aborted query gave no result.

function config(lines: string[], projects = ["-run-1"]): string {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "spend-"));
  for (const name of projects) {
    fs.mkdirSync(path.join(dir, "projects", name), { recursive: true });
    fs.writeFileSync(path.join(dir, "projects", name, "sess-1.jsonl"), lines.join("\n") + "\n");
  }
  return dir;
}
const cost = (usd: unknown, sessionId = "sess-1") => JSON.stringify({ type: "cost-state", sessionId, totalCostUSD: usd });

test("the last total above the floor is read, past lines that are not JSON", async () => {
  assert.equal(await transcriptSpend("sess-1", 0.9, { configDir: config([cost(0.9), "not json", cost(2.5), "{}"]), waitMs: 0 }), 2.5);
});

test("a total no higher than the floor is the segment before's, so nothing is read", async () => {
  assert.equal(await transcriptSpend("sess-1", 0.9, { configDir: config([cost(0.9)]), waitMs: 0 }), null);
});

test("a total written shortly after the abort is waited for", async () => {
  const dir = config([cost(0.9)]);
  setTimeout(() => fs.appendFileSync(path.join(dir, "projects", "-run-1", "sess-1.jsonl"), cost(1.4) + "\n"), 60);
  assert.equal(await transcriptSpend("sess-1", 0.9, { configDir: dir, waitMs: 3000 }), 1.4);
});

test("no transcript, two transcripts, another session's total, a bad number or a bad id read nothing", async () => {
  const none = fs.mkdtempSync(path.join(os.tmpdir(), "spend-"));
  assert.equal(await transcriptSpend("sess-1", 0, { configDir: none, waitMs: 0 }), null);
  assert.equal(await transcriptSpend("sess-1", 0, { configDir: config([cost(1)], ["-a", "-b"]), waitMs: 0 }), null);
  assert.equal(await transcriptSpend("sess-1", 0, { configDir: config([cost(1, "sess-2")]), waitMs: 0 }), null);
  assert.equal(await transcriptSpend("sess-1", 0, { configDir: config([cost("1")]), waitMs: 0 }), null);
  assert.equal(await transcriptSpend("../sess-1", 0, { configDir: config([cost(1)]), waitMs: 0 }), null);
});
