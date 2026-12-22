import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import ts from "typescript";

import type { Route } from "../src/ports/engine.js";
import { authorFilesOf, openPause, routeFacts, routeOf, routing } from "../src/runner/route.js";
import { STAGE_NAMES } from "../src/wire/events.js";
import { HELPERS_DIR } from "./support/contract.js";
import { ROUTING_ROWS, RUN_FIXTURES, RUN_FIXTURES_DIR, copyFixture, fixtureDir } from "./support/run-fixtures.js";

// ADR 0031 FF-31.3 (spec ldatm-stage-runner, AC-SR1 and DR-SR1; tasks SR15 and SR16): the routing table over the
// hand-written folders, each routed twice, and its agreement with `stage_tally.py`. The routing function is a pure
// reading of the run folder, so every case here is a folder and an answer.

const TABLE = path.join(HELPERS_DIR, "schemas", "stage-contract.json");
const AUTHOR_FILES = new Set(authorFilesOf(TABLE));
const ROUTING = routing(AUTHOR_FILES);
const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src");

/** A temporary folder for copies of fixtures; removed when `use` ends. */
function inTemp<T>(use: (dir: string) => T): T {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "sr-route-"));
  try {
    return use(dir);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

/** Every file under a folder with its size and its modification time, so a write of any kind shows. */
function listing(dir: string): string[] {
  const out: string[] = [];
  const walk = (at: string): void => {
    for (const entry of fs.readdirSync(at, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(at, entry.name);
      const stat = fs.statSync(full);
      out.push(`${path.relative(dir, full)} ${entry.isDirectory() ? "dir" : stat.size} ${stat.mtimeMs}`);
      if (entry.isDirectory()) walk(full);
    }
  };
  walk(dir);
  return out;
}

test("ADR 0031 FF-31.3 (AC-SR1.4, AC-SR1.6): every row of DR-SR1 gets the answer the table names, for iOS and Android alike, and a folder routed twice gets it twice", () => {
  for (const item of RUN_FIXTURES) {
    const dir = fixtureDir(item.name);
    const before = listing(dir);
    const first = ROUTING.routeOf(dir);
    const second = ROUTING.routeOf(dir);
    assert.deepEqual(first, item.route, `${item.name} (row ${item.row})`);
    assert.equal(routeFacts(dir, AUTHOR_FILES).row, item.row, `${item.name}: the row that matched`);
    assert.deepEqual(second, first, `${item.name}, routed twice`);
    // AC-SR1.3: routing changed nothing in the folder.
    assert.deepEqual(listing(dir), before, `${item.name}: the folder after routing`);
  }
  // Every row of the table is among the answers, for each platform, and the two platforms get the same answers.
  for (const platform of ["ios", "android"] as const) {
    const own = RUN_FIXTURES.filter((item) => item.platform === platform && !item.skillPath);
    assert.deepEqual([...new Set(own.map((item) => item.row))].sort(), [...ROUTING_ROWS].sort(), platform);
  }
  const answers = (platform: string): Array<[string, Route]> => RUN_FIXTURES.filter((item) => item.platform === platform && !item.skillPath).map((item) => [item.name.slice(platform.length), ROUTING.routeOf(fixtureDir(item.name))]);
  assert.deepEqual(answers("android"), answers("ios"));
});

test("SR15 (AC-SR1.1, AC-SR1.8, AC-SR1.9): the three blocked reasons, and a walkthrough's trace file lifts its block; the route never answers resolve", () => {
  const why = (name: string): string | undefined => ROUTING.routeOf(fixtureDir(name)).why;
  for (const platform of ["ios", "android"]) {
    assert.equal(why(`${platform}-03-not-approved`), "intake_not_approved");
    assert.equal(why(`${platform}-04-walkthrough-wanted`), "walkthrough_needed");
    assert.equal(why(`${platform}-07-author-interrupted`), "author_interrupted");
  }
  inTemp((dir) => {
    // AC-SR1.9: the same folder, before and after the skill path leaves the trace file.
    const run = copyFixture("ios-04-walkthrough-wanted", dir);
    assert.deepEqual(ROUTING.routeOf(run), { next: "blocked", why: "walkthrough_needed" });
    fs.copyFileSync(path.join(fixtureDir("ios-04-walkthrough-done"), "navigation-trace.json"), path.join(run, "navigation-trace.json"));
    assert.deepEqual(ROUTING.routeOf(run), { next: "author", mode: "start" });
    // AC-SR1.8: an intake with no approval file blocks whatever else the folder holds.
    const later = copyFixture("ios-10-reported", dir);
    fs.rmSync(path.join(later, "intake-approved.sha256"));
    assert.deepEqual(ROUTING.routeOf(later), { next: "blocked", why: "intake_not_approved" });
    // AC-SR1.1: Author output with no meta file at all is an interrupted Author stage too.
    const bare = copyFixture("ios-05-intake-ready", dir);
    fs.writeFileSync(path.join(bare, "author-plan.json"), "{}\n");
    assert.deepEqual(ROUTING.routeOf(bare), { next: "blocked", why: "author_interrupted" });
  });
  const stages = new Set<string>(STAGE_NAMES.filter((name) => name !== "resolve"));
  for (const item of RUN_FIXTURES) {
    const next = ROUTING.routeOf(fixtureDir(item.name)).next;
    assert.ok(next === "done" || next === "blocked" || stages.has(next), `${item.name}: ${next}`);
  }
});

test("SR15 (DR-SR1, rows 9 and 10): one verdict file is not a report; the run is done only with both", () => {
  inTemp((dir) => {
    for (const [at, gone] of ["verdict.html", "verdict.json"].entries()) {
      const base = path.join(dir, `half-${at}`);
      fs.mkdirSync(base);
      const reported = copyFixture("ios-10-reported", base);
      const failed = copyFixture("android-10-failed-reported", base);
      assert.deepEqual(ROUTING.routeOf(reported), { next: "done" });
      assert.deepEqual(ROUTING.routeOf(failed), { next: "done" });
      fs.rmSync(path.join(reported, gone));
      fs.rmSync(path.join(failed, gone));
      assert.deepEqual(ROUTING.routeOf(reported), { next: "report", mode: "start" }, `a replayed run without ${gone}`);
      assert.deepEqual(ROUTING.routeOf(failed), { next: "report", mode: "start" }, `a failed Author run without ${gone}`);
    }
  });
});

test("SR15 (DR-SR1): the Author's files are the contract table's list, the events file and helper-calls.jsonl left out", () => {
  assert.ok(AUTHOR_FILES.has("author-meta.json") && AUTHOR_FILES.has("run-events.jsonl") && AUTHOR_FILES.has("helper-calls.jsonl"), "the table's list, as it is");
  inTemp((dir) => {
    // The runner writes the intake's rows before the Author stage starts, and they are not Author output.
    const run = copyFixture("android-05-intake-ready", dir);
    fs.writeFileSync(path.join(run, "run-events.jsonl"), "");
    fs.writeFileSync(path.join(run, "helper-calls.jsonl"), "");
    assert.deepEqual(ROUTING.routeOf(run), { next: "author", mode: "start" });
    // The list decides: with a made-up list that names another file, the same folder holds Author output.
    assert.deepEqual(routeOf(run, new Set(["preflight.json"])), { next: "blocked", why: "author_interrupted" });
    // And with an empty list, a folder with a pause state still resumes: the pause state is read by its own name.
    assert.deepEqual(routeOf(fixtureDir("ios-06-ask-open"), new Set()), { next: "author", mode: "resume" });
  });
  // A table that can't be read, or holds no list, is said so by the file's name, before any run is routed.
  inTemp((dir) => {
    const bad = path.join(dir, "stage-contract.json");
    assert.throws(() => authorFilesOf(bad), /stage-contract\.json/);
    fs.writeFileSync(bad, '{"stages":{"author":{"files":"author-meta.json"}}}');
    assert.throws(() => authorFilesOf(bad), /stage-contract\.json/);
    fs.writeFileSync(bad, "not json");
    assert.throws(() => authorFilesOf(bad), /stage-contract\.json/);
  });
});

test("SR15 (AC-SR1.2): a file the route reads that is not JSON, or lacks its field, blocks with a reason that names the file, and nothing throws", () => {
  inTemp((dir) => {
    let n = 0;
    const variant = (from: string, change: (run: string) => void): Route => {
      const base = path.join(dir, `v${(n += 1)}`);
      fs.mkdirSync(base);
      const run = copyFixture(from, base);
      change(run);
      return ROUTING.routeOf(run);
    };
    const rewrite = (file: string, edit: (held: Record<string, unknown>) => unknown) => (run: string): void => {
      const full = path.join(run, file);
      fs.writeFileSync(full, JSON.stringify(edit(JSON.parse(fs.readFileSync(full, "utf8")) as Record<string, unknown>)));
    };
    const intakeBlocked: Route = { next: "blocked", why: "file_unreadable: intake.json" };
    const metaBlocked: Route = { next: "blocked", why: "file_unreadable: author-meta.json" };
    assert.deepEqual(variant("ios-05-intake-ready", (run) => fs.writeFileSync(path.join(run, "intake.json"), "{ not json")), intakeBlocked);
    assert.deepEqual(variant("ios-05-intake-ready", rewrite("intake.json", () => ["a list"])), intakeBlocked);
    assert.deepEqual(variant("ios-05-intake-ready", rewrite("intake.json", ({ provision: _gone, ...rest }) => rest)), intakeBlocked);
    assert.deepEqual(variant("android-05-intake-ready", rewrite("intake.json", (held) => ({ ...held, provision: { status: 7 } }))), intakeBlocked);
    assert.deepEqual(variant("ios-04-walkthrough-wanted", rewrite("intake.json", (held) => ({ ...held, want_resolve_walkthrough: "yes" }))), intakeBlocked);
    // The intake's schema doesn't require the walkthrough field; without it no walkthrough is wanted.
    assert.deepEqual(variant("ios-04-walkthrough-wanted", rewrite("intake.json", ({ want_resolve_walkthrough: _gone, ...rest }) => rest)), { next: "author", mode: "start" });
    assert.deepEqual(variant("ios-08-authored", (run) => fs.writeFileSync(path.join(run, "author-meta.json"), "")), metaBlocked);
    assert.deepEqual(variant("android-08-authored", rewrite("author-meta.json", ({ status: _gone, ...rest }) => rest)), metaBlocked);
    assert.deepEqual(variant("ios-08-authored", rewrite("author-meta.json", (held) => ({ ...held, status: null }))), metaBlocked);
    // A status the route doesn't know is a stage that didn't finish, not an unreadable file.
    assert.deepEqual(variant("ios-08-authored", rewrite("author-meta.json", (held) => ({ ...held, status: "made_up" }))), { next: "blocked", why: "author_interrupted" });
    // First row that matches wins: a pause state routes to the Author stage before the meta file is read.
    assert.deepEqual(variant("ios-06-ask-open", (run) => fs.writeFileSync(path.join(run, "author-meta.json"), "{ not json")), { next: "author", mode: "resume" });
    // A file where the folder should be, and no folder at all.
    const file = path.join(dir, "a-file");
    fs.writeFileSync(file, "");
    assert.deepEqual(ROUTING.routeOf(file), { next: "blocked", why: "file_unreadable: ." });
    assert.deepEqual(ROUTING.routeOf(path.join(dir, "not-there")), { next: "blocked", why: "file_unreadable: ." });
    assert.equal(openPause(path.join(dir, "not-there")), null);
  });
});

test("SR15 (AC-SR1.5): nextStage returns the next of the routing function and nothing else", () => {
  for (const item of RUN_FIXTURES) {
    const next = ROUTING.nextStage(fixtureDir(item.name));
    assert.equal(next, item.route.next, item.name);
    assert.equal(typeof next, "string");
  }
});

/**
 * AC-SR1.3, read from a source file: what in it could start a process, write a file or read a clock. The file may
 * import Node's `fs` and `path` and files under `ports/` and `wire/`, and may call only the listed reads of `fs`. Pure.
 */
export function impureUses(fileName: string, text: string): string[] {
  const READS = new Set(["readFileSync", "readdirSync"]);
  const CLOCKS_AND_PROCESSES = new Set(["Date", "performance", "process", "setTimeout", "setInterval", "setImmediate", "queueMicrotask", "fetch", "require", "eval", "Function", "globalThis"]);
  const sf = ts.createSourceFile(fileName, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
  const out: string[] = [];
  const fsNames = new Set<string>();
  const say = (node: ts.Node, what: string): void => void out.push(`${fileName}:${sf.getLineAndCharacterOfPosition(node.getStart()).line + 1}: ${what}`);
  const visit = (node: ts.Node): void => {
    if (ts.isImportDeclaration(node) && ts.isStringLiteral(node.moduleSpecifier)) {
      const spec = node.moduleSpecifier.text;
      const to = spec.startsWith(".") ? path.posix.normalize(path.posix.join("runner", spec)) : null;
      if (spec === "node:fs") {
        const clause = node.importClause;
        if (clause?.name !== undefined) fsNames.add(clause.name.text);
        if (clause?.namedBindings !== undefined && ts.isNamespaceImport(clause.namedBindings)) fsNames.add(clause.namedBindings.name.text);
        if (clause?.namedBindings !== undefined && ts.isNamedImports(clause.namedBindings)) {
          for (const item of clause.namedBindings.elements) if (!READS.has((item.propertyName ?? item.name).text)) say(item, `imports ${(item.propertyName ?? item.name).text} from node:fs`);
        }
      } else if (spec !== "node:path" && !(to !== null && (to.startsWith("ports/") || to.startsWith("wire/")))) say(node, `imports ${spec}`);
    } else if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword) say(node, "a dynamic import");
    else if (ts.isImportTypeNode(node)) say(node, "an import type");
    else if (ts.isPropertyAccessExpression(node) && ts.isIdentifier(node.expression) && fsNames.has(node.expression.text)) {
      if (!READS.has(node.name.text)) say(node, `calls fs.${node.name.text}`);
    } else if (ts.isElementAccessExpression(node) && ts.isIdentifier(node.expression) && fsNames.has(node.expression.text)) say(node, "reaches into fs by a computed name");
    else if (ts.isIdentifier(node) && fsNames.has(node.text) && !ts.isPropertyAccessExpression(node.parent) && !ts.isElementAccessExpression(node.parent) && !ts.isImportClause(node.parent) && !ts.isNamespaceImport(node.parent)) say(node, "hands fs on as a value");
    else if (ts.isIdentifier(node) && CLOCKS_AND_PROCESSES.has(node.text) && !(ts.isPropertyAccessExpression(node.parent) && node.parent.name === node) && !ts.isPropertyAssignment(node.parent)) say(node, `uses ${node.text}`);
    ts.forEachChild(node, visit);
  };
  visit(sf);
  return out;
}

test("SR15 (AC-SR1.3): route.ts reads files only: no process, no write and no clock in its source", () => {
  const text = fs.readFileSync(path.join(SRC, "runner", "route.ts"), "utf8");
  assert.deepEqual(impureUses("runner/route.ts", text), []);
  assert.ok(text.includes("readFileSync") && text.includes("readdirSync"), "the file reads the run folder");
  // Bad examples: each thing the rule exists to find.
  const bad = [
    'import { execFile } from "node:child_process";',
    'import fs from "node:fs";',
    'import { writeFileSync, readFileSync } from "node:fs";',
    'import { decide } from "../gate.js";',
    'import type { Route } from "../ports/engine.js";',
    "export function f(dir: string): number {",
    '  fs.writeFileSync(dir + "/x", "");',
    '  fs["rmSync"](dir);',
    "  const other = fs;",
    "  const at = Date.now() + new Date().getTime();",
    "  return process.pid + at + fs.readdirSync(dir).length;",
    "}",
  ].join("\n");
  assert.deepEqual(impureUses("runner/made-up.ts", bad), [
    "runner/made-up.ts:1: imports node:child_process",
    "runner/made-up.ts:3: imports writeFileSync from node:fs",
    "runner/made-up.ts:4: imports ../gate.js",
    "runner/made-up.ts:7: calls fs.writeFileSync",
    "runner/made-up.ts:8: reaches into fs by a computed name",
    "runner/made-up.ts:9: hands fs on as a value",
    "runner/made-up.ts:10: uses Date",
    "runner/made-up.ts:10: uses Date",
    "runner/made-up.ts:11: uses process",
  ]);
});

// --- SR16: the open pause, and the agreement with the stage tally. ---

test("SR16 (AC-SR3.1, DR-SR2): each fixture's open pause is the one DR-SR2 names, and a folder is paused exactly when rows 2 or 6 route it", () => {
  for (const item of RUN_FIXTURES) {
    const dir = fixtureDir(item.name);
    assert.deepEqual(openPause(dir), item.pause, item.name);
    assert.deepEqual(openPause(dir), openPause(dir), `${item.name}, read twice`);
    assert.equal(item.pause !== null, item.row === "2" || item.row === "6", `${item.name}: a pause goes with rows 2 and 6`);
    // The route's stage and the pause's stage are the same stage, and a paused stage is resumed.
    if (item.pause !== null) assert.deepEqual(ROUTING.routeOf(dir), { next: item.pause.stage, mode: "resume" }, item.name);
  }
  inTemp((dir) => {
    // DR-SR2, row 1: the approval pause closes when intake.json is there, whatever the form's state file says.
    const served = copyFixture("android-02-form-served", dir);
    assert.deepEqual(openPause(served), { stage: "intake", kind: "approval", id: "glance" });
    fs.copyFileSync(path.join(fixtureDir("android-03-not-approved"), "intake.json"), path.join(served, "intake.json"));
    assert.equal(openPause(served), null);
    // As today (the Author stage's own reading): a pause state that names no id is an ask named by its kind.
    const ask = copyFixture("ios-06-ask-open", dir);
    fs.writeFileSync(path.join(ask, "pause-state.json"), "{ not json");
    assert.deepEqual(openPause(ask), { stage: "author", kind: "ask", id: "ask" });
    fs.writeFileSync(path.join(ask, "pause-state.json"), JSON.stringify({ open: { kind: "made_up", id: "ask-9" } }));
    assert.deepEqual(openPause(ask), { stage: "author", kind: "ask", id: "ask-9" });
    // A pause state wins over a meta that awaits review: one open pause, the first row's.
    const both = copyFixture("ios-06-review-open", dir);
    fs.copyFileSync(path.join(fixtureDir("ios-06-ask-open"), "pause-state.json"), path.join(both, "pause-state.json"));
    assert.deepEqual(openPause(both), { stage: "author", kind: "ask", id: "ask-1" });
  });
});

test("ADR 0031 FF-31.3 (AC-SR1.7): for every fixture folder, the stage the routing function calls reached is stage_tally.py's furthest_stage, the tally's resolve read as intake", () => {
  // The real tally, which reads files only and prints to standard output.
  const out = execFileSync("python3", ["-B", path.join(HELPERS_DIR, "stage_tally.py"), "--runs-root", RUN_FIXTURES_DIR, "--json"], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
  const tally = new Map((JSON.parse(out) as { runs: Array<{ name: string; stage: string }> }).runs.map((run) => [run.name, run.stage]));
  assert.equal(tally.size, RUN_FIXTURES.length);
  const read = (stage: string | undefined): string | undefined => (stage === "resolve" ? "intake" : stage);
  for (const item of RUN_FIXTURES) {
    const mine = routeFacts(fixtureDir(item.name), AUTHOR_FILES).reached;
    assert.equal(mine, item.reached, `${item.name}: the stage the route calls reached`);
    assert.equal(mine, read(tally.get(item.name)), `${item.name}: the route against the tally`);
  }
  // The tally's own name for the one folder with only a trace file past its intake, so the reading above is used.
  assert.equal(tally.get("ios-04-walkthrough-done"), "resolve");
  assert.equal(tally.get("android-04-walkthrough-done"), "resolve");
});
