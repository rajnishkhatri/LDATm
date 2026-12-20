import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import ts from "typescript";

import type { AuthorArgs } from "../src/args.js";
import type { CheckpointFiles, CheckpointPointers } from "../src/ports/checkpoint.js";
import type { EngineEnding, EngineInput, Route, StageEngine } from "../src/ports/engine.js";
import type { HelperRunner } from "../src/ports/helper-runner.js";
import type { AuthorFlags, EngineName, PauseKind, RunCommands, RunOptions, RunResult, RunStatus, RunnerStage, StartInput } from "../src/ports/run-commands.js";
import type { StageFn, StageOutcome } from "../src/ports/stage.js";
import { PAUSE_KINDS, STAGE_NAMES } from "../src/wire/events.js";

// The stage runner's four port files (spec ldatm-stage-runner §8 and DR-SR8; task SR13). They hold types only, so
// what a test can show is: a value of each shape compiles, the shapes that must not compile don't, and the source of
// each file holds nothing that runs and imports only `ports/` and `wire/`.

const PORTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src/ports");
const RUNNER_PORTS = ["checkpoint.ts", "engine.ts", "helper-runner.ts", "run-commands.ts"] as const;

/** Compiles only when `T` is `never`. */
type None<T extends never> = T;

/** What in a source file is not a type: a statement that leaves code in the compiled file, or an import that isn't type-only. Pure. */
export function notTypesOnly(fileName: string, text: string): string[] {
  const sf = ts.createSourceFile(fileName, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
  const out: string[] = [];
  for (const statement of sf.statements) {
    const line = sf.getLineAndCharacterOfPosition(statement.getStart()).line + 1;
    if (ts.isInterfaceDeclaration(statement) || ts.isTypeAliasDeclaration(statement)) continue;
    if (ts.isImportDeclaration(statement)) {
      if (statement.importClause?.isTypeOnly !== true) out.push(`${fileName}:${line}: an import that is not type-only`);
      continue;
    }
    if (ts.isExportDeclaration(statement)) {
      if (!statement.isTypeOnly) out.push(`${fileName}:${line}: an export that is not type-only`);
      continue;
    }
    out.push(`${fileName}:${line}: a statement that is not a type`);
  }
  return out;
}

/** The modules a source file names that are not under `ports/` or `wire/`, read from `ports/`. Pure. */
export function outsidePortsAndWire(fileName: string, text: string): string[] {
  const sf = ts.createSourceFile(fileName, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
  const out: string[] = [];
  const visit = (node: ts.Node): void => {
    let spec: string | undefined;
    if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier !== undefined && ts.isStringLiteral(node.moduleSpecifier)) spec = node.moduleSpecifier.text;
    else if (ts.isImportTypeNode(node) && ts.isLiteralTypeNode(node.argument) && ts.isStringLiteral(node.argument.literal)) spec = node.argument.literal.text;
    else if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword) spec = "<dynamic>";
    if (spec !== undefined) {
      const to = spec.startsWith(".") ? path.posix.normalize(path.posix.join("ports", spec)) : null;
      if (to === null || !(to.startsWith("ports/") || to.startsWith("wire/"))) out.push(`${fileName} imports ${spec}`);
    }
    ts.forEachChild(node, visit);
  };
  visit(sf);
  return out;
}

test("SR13 (AC-SR8.4; spec §8, DR-SR8): the four port files hold types only and import only ports and wire", () => {
  for (const file of RUNNER_PORTS) {
    const text = fs.readFileSync(path.join(PORTS, file), "utf8");
    assert.deepEqual(notTypesOnly(file, text), [], file);
    assert.deepEqual(outsidePortsAndWire(file, text), [], file);
  }
  // Bad examples: a made-up port file with a value in it, and one that reaches outside the two folders.
  assert.deepEqual(notTypesOnly("made-up.ts", 'import type { StageName } from "../wire/events.js";\nexport const ENGINES = ["a"];\nexport function run(): void {}\nimport { x } from "./y.js";\n'), [
    "made-up.ts:2: a statement that is not a type",
    "made-up.ts:3: a statement that is not a type",
    "made-up.ts:4: an import that is not type-only",
  ]);
  assert.deepEqual(outsidePortsAndWire("made-up.ts", 'import type { AuthorArgs } from "../args.js";\nimport type { A } from "../adapters/plain-loop/engine.js";\nimport type { B } from "node:fs";\nexport type C = import("../runner/route.js").D;\nimport type { E } from "./stage.js";\nimport type { F } from "../wire/events.js";\n'), [
    "made-up.ts imports ../args.js",
    "made-up.ts imports ../adapters/plain-loop/engine.js",
    "made-up.ts imports node:fs",
    "made-up.ts imports ../runner/route.js",
  ]);
});

test("SR13 (DR-SR8): a runner's stage is one of four and never resolve; a pause kind is one of DR-SR2's four; an engine is one of two", () => {
  const stages: RunnerStage[] = ["intake", "author", "replay", "report"];
  assert.deepEqual(stages, STAGE_NAMES.filter((name) => name !== "resolve"));
  // @ts-expect-error The runner never runs resolve (the owner's answer E3; AC-SR1.9).
  const never: RunnerStage = "resolve";
  assert.equal(never, "resolve");
  const kinds: PauseKind[] = ["approval", "ask", "review", "unavailable"];
  assert.deepEqual(kinds, [...PAUSE_KINDS]);
  // @ts-expect-error The first draft's fifth kind went with the resolve stage (DR-SR2).
  const gone: PauseKind = "walkthrough";
  assert.equal(gone, "walkthrough");
  const engines: EngineName[] = ["langgraph", "plain"];
  assert.equal(engines.length, 2);
  // @ts-expect-error A closed list of two (AC-SR12.1).
  const other: EngineName = "other";
  assert.equal(other, "other");
});

test("SR13 (DR-SR8, CQ-SR8): the Author flags of the seam are the Author command's own, less the run folder, the subjects root and --resume", () => {
  // Each line compiles only while the two lists of names stay equal.
  type Added = None<Exclude<keyof AuthorFlags, keyof AuthorArgs>>;
  type Lost = None<Exclude<keyof AuthorArgs, keyof AuthorFlags | "runDir" | "subjectsRoot" | "resume">>;
  const added: Added[] = [];
  const lost: Lost[] = [];
  assert.deepEqual([added, lost], [[], []]);
  const args: AuthorArgs = { runDir: "/runs/r1", subjectsRoot: "/subjects", model: "model-x", loop: "scripted", fixtureSource: "/subjects/f.xml", script: "/subjects/s.json", intake: false };
  const { runDir: _runDir, subjectsRoot, resume: _resume, ...flags } = args;
  const author: AuthorFlags = flags;
  const options: RunOptions = { subjectsRoot, author };
  assert.deepEqual(options, { subjectsRoot: "/subjects", author: { model: "model-x", loop: "scripted", fixtureSource: "/subjects/f.xml", script: "/subjects/s.json", intake: false } });
  const start: StartInput = { test: "sample-flow", platform: "android", options: { ...options, engine: "plain", waitSeconds: 30 } };
  assert.equal(start.options.engine, "plain");
  // @ts-expect-error The seam's platforms are the intake helper's two.
  const bad: StartInput = { test: "t", platform: "web", options };
  assert.equal(bad.platform, "web");
});

test("SR13 (DR-SR8, AC-SR12.8): every ending of a result but refused names the engine; a failed one carries the stage, the reason, its class and the checks", () => {
  const results: RunResult[] = [
    { ending: "done", run_id: "r1", run_dir: "/runs/r1", engine: "langgraph" },
    { ending: "paused", run_id: "r1", run_dir: "/runs/r1", engine: "plain", pause: { stage: "intake", kind: "approval", id: "glance", url: "http://127.0.0.1:4000/" } },
    { ending: "paused", run_id: "r1", run_dir: "/runs/r1", engine: "plain", pause: { stage: "author", kind: "ask", id: "ask-1", url: null } },
    { ending: "failed", run_id: "r1", run_dir: "/runs/r1", engine: "langgraph", stage: "intake", reason: "helper_unavailable", class: "infra", checks: [], stopped: false },
    { ending: "blocked", run_id: "r1", run_dir: "/runs/r1", engine: "plain", why: "walkthrough_needed" },
    { ending: "refused", why: "lock_held", detail: "another runner is live" },
  ];
  assert.deepEqual(results.map((result) => [result.ending, "engine" in result]), [["done", true], ["paused", true], ["paused", true], ["failed", true], ["blocked", true], ["refused", false]]);
  // @ts-expect-error A paused result's stage is a runner's stage.
  const wrong: RunResult = { ending: "paused", run_id: "r1", run_dir: "/runs/r1", engine: "plain", pause: { stage: "resolve", kind: "ask", id: "a", url: null } };
  assert.equal(wrong.ending, "paused");
  const status: RunStatus = { run_id: "r1", run_dir: "/runs/r1", next: "blocked", why: "intake_not_approved", pause: null, live: { lock_id: "l1", pid: 1, since: "2026-12-20T00:00:00Z" }, stop_requested: false };
  assert.equal(status.next, "blocked");
  const commands: RunCommands = {
    start: async () => results[0] as RunResult,
    resume: async () => results[1] as RunResult,
    stop: async () => ({ stop: "not_running" }),
    status: async () => status,
  };
  assert.deepEqual(Object.keys(commands), ["start", "resume", "stop", "status"]);
});

test("SR13 (spec §8): an engine is handed the stages, the route, the open pause, a checkpoint store, a signal and a step bound, and ends in one of five ways", async () => {
  const kept = new Map<string, unknown>();
  const checkpoints: CheckpointFiles = {
    read: (name) => kept.get(name),
    write: (name, value) => void kept.set(name, value),
    names: () => [...kept.keys()],
    discard: () => kept.clear(),
  };
  const pointer: CheckpointPointers = { run_id: "r1", stage: "intake", segment: 1, pause: { kind: "approval", id: "glance" } };
  checkpoints.write("cp-1.json", pointer);
  assert.deepEqual(checkpoints.read("cp-1.json"), pointer);
  assert.equal(checkpoints.read("cp-2.json"), undefined);
  checkpoints.discard();
  assert.deepEqual(checkpoints.names(), []);

  const done: StageFn = async () => ({ stage: "report", outcome: "done" });
  const failed: Extract<StageOutcome, { outcome: "failed" }> = { stage: "intake", outcome: "failed", reason: "provision_failed", class: "infra", checks: [] };
  const routes: Route[] = [{ next: "intake", mode: "start" }, { next: "author", mode: "resume" }, { next: "done" }, { next: "blocked", why: "author_interrupted" }];
  // @ts-expect-error The route never answers resolve (AC-SR1.9).
  const resolve: Route = { next: "resolve" };
  assert.equal(resolve.next, "resolve");
  const endings: EngineEnding[] = [{ kind: "done" }, { kind: "paused", pointer }, { kind: "failed", outcome: failed }, { kind: "blocked", why: "walkthrough_needed" }, { kind: "refused", why: "pause_mismatch" }];
  const input: EngineInput = {
    run: { runId: "r1", runDir: "/runs/r1" },
    stages: { intake: done, author: done, replay: done, report: done },
    route: () => routes[2] as Route,
    openPause: () => ({ stage: "author", kind: "review", id: "review" }),
    checkpoints,
    signal: new AbortController().signal,
    maxSteps: 12,
  };
  // A stand-in engine that does the first of the three steps every engine follows: ask the route.
  const engine: StageEngine = { advance: async (given) => (given.route(given.run.runDir).next === "done" ? (endings[0] as EngineEnding) : (endings[3] as EngineEnding)) };
  assert.deepEqual(await engine.advance(input), { kind: "done" });
  assert.deepEqual(endings.map((ending) => ending.kind), ["done", "paused", "failed", "blocked", "refused"]);

  const helper: HelperRunner = async (call, signal) => (signal.aborted ? { exit: null, stdout: "", stderr: "", fault: "aborted" } : { exit: 0, stdout: call.args.join(" "), stderr: "" });
  assert.deepEqual(await helper({ helper: "intake_form.py", args: ["start", "--run-dir", "/runs/r1"], capMs: 10_000 }, input.signal), { exit: 0, stdout: "start --run-dir /runs/r1", stderr: "" });
});
