import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { PARITY_FILE } from "../src/wire/limits.js";

// The parity file itself (plan ldatm-author-claude-adapter §2.2, AC-CA1.3). Each test file's own process compares
// its runs and fails on a key it didn't make (test/support/claude-run.ts). This file checks what no one test file
// can: that the parity file parses, that every test file it names exists and still goes through claude-run.ts, and
// that no key is duplicated or skipped. It doesn't import claude-run.ts, so it neither records nor compares.

const APP_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const TEST_DIR = path.join(APP_DIR, "test");
const PARITY = path.join(APP_DIR, PARITY_FILE);
const ENTRY = /from "\.\/support\/claude-run\.js"/;

/** What is wrong with a parity file's contents, read against the test files in `testDir`. Empty when nothing is. */
function parityProblems(parsed: unknown, testDir: string): string[] {
  const runs = (parsed as { runs?: unknown } | null)?.runs;
  if (!Array.isArray(runs)) return ["no runs list"];
  const problems: string[] = [];
  const keys = new Set<string>();
  const orders = new Map<string, number[]>();
  for (const run of runs as Array<{ key?: unknown; file?: unknown; order?: unknown }>) {
    const { key, file, order } = run;
    if (typeof key !== "string" || typeof file !== "string" || typeof order !== "number") {
      problems.push(`a run without key, file and order: ${JSON.stringify({ key, file, order })}`);
      continue;
    }
    if (key !== `${file}#${order}`) problems.push(`${key} doesn't match its file and order`);
    if (keys.has(key)) problems.push(`${key} is duplicated`);
    keys.add(key);
    orders.set(file, [...(orders.get(file) ?? []), order]);
  }
  for (const [file, seen] of orders) {
    const source = path.join(testDir, file);
    if (path.basename(file) !== file || !fs.existsSync(source)) {
      problems.push(`${file} is not a test file`);
      continue;
    }
    if (!ENTRY.test(fs.readFileSync(source, "utf8"))) problems.push(`${file} no longer imports ./support/claude-run.js, so its runs are never compared`);
    const sorted = [...seen].sort((a, b) => a - b);
    if (sorted.some((order, at) => order !== at + 1)) problems.push(`${file}'s runs are not numbered 1 to ${sorted.length}`);
  }
  return problems;
}

test("AC-CA1.3: the parity file parses, names only test files that go through claude-run.ts, and no key is duplicated", () => {
  const parsed = JSON.parse(fs.readFileSync(PARITY, "utf8")) as unknown;
  assert.deepEqual(parityProblems(parsed, TEST_DIR), []);
});

test("AC-CA1.3: the parity file's check finds a missing test file, a duplicated key, a gap and a file off claude-run.ts", () => {
  const run = (file: string, order: number) => ({ key: `${file}#${order}`, file, order });
  assert.deepEqual(parityProblems({ runs: [run("gone.test.ts", 1)] }, TEST_DIR), ["gone.test.ts is not a test file"]);
  assert.deepEqual(parityProblems({ runs: [run("runner.test.ts", 1), run("runner.test.ts", 1)] }, TEST_DIR), ["runner.test.ts#1 is duplicated", "runner.test.ts's runs are not numbered 1 to 2"]);
  assert.deepEqual(parityProblems({ runs: [run("runner.test.ts", 2)] }, TEST_DIR), ["runner.test.ts's runs are not numbered 1 to 1"]);
  assert.deepEqual(parityProblems({ runs: [run("read.test.ts", 1)] }, TEST_DIR), ["read.test.ts no longer imports ./support/claude-run.js, so its runs are never compared"]);
  assert.deepEqual(parityProblems({ runs: [{ key: "runner.test.ts#3", file: "runner.test.ts", order: 1 }] }, TEST_DIR), ["runner.test.ts#3 doesn't match its file and order"]);
  assert.deepEqual(parityProblems({}, TEST_DIR), ["no runs list"]);
});
