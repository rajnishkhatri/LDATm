import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { argvPrefix, readBinding } from "./binding.js";

export type ExecFileFn = (
  file: string,
  args: readonly string[],
  options: { shell: false },
) => Promise<{ code: number; stdout: string; stderr: string }>;

export interface GateInput {
  runDir: string;
  subjectsRoot: string;
  allowlistPath: string;
  pythonCmd: string;
  helpersDir: string;
  execFile: ExecFileFn;
  /** Operator path for AC-AA11. Absent on a live run. */
  fixtureSource?: string;
  /**
   * The stage contract table (ADR 0029, AC-AP6.12). The runner passes its binding's; absent, it is the one in the
   * helpers' folder the app's own binding names.
   */
  contractPath?: string;
}

export type GateDecision =
  | { decision: "allow"; reason: ""; fixtureSource?: string; fixtureSha256?: string }
  | { decision: "refuse"; reason: string };

/** AC-AA1. Refuse before any model call. This function does not call a tool handler. */
export async function decide(input: GateInput): Promise<GateDecision> {
  const listed = readAllowlist(input.allowlistPath);
  if ("error" in listed) return { decision: "refuse", reason: listed.error };

  let prefix: string[];
  try {
    prefix = argvPrefix(input.pythonCmd);
  } catch (err) {
    return {
      decision: "refuse",
      reason: err instanceof Error ? err.message : "python_cmd was refused before schema_check",
    };
  }

  const intakePath = path.join(input.runDir, "intake.json");
  const script = path.join(input.helpersDir, "schema_check.py");
  let checked: { code: number; stdout: string; stderr: string };
  try {
    checked = await input.execFile(prefix[0], [...prefix.slice(1), script, "check", "intake", intakePath], {
      shell: false,
    });
  } catch (err) {
    return {
      decision: "refuse",
      reason: `schema_check failed to start: ${err instanceof Error ? err.message : "spawn failed"}`,
    };
  }
  if (checked.code !== 0) {
    return { decision: "refuse", reason: `schema_check refused intake (exit ${checked.code})` };
  }

  let intake: unknown;
  try {
    intake = JSON.parse(fs.readFileSync(intakePath, "utf8"));
  } catch (err) {
    return {
      decision: "refuse",
      reason: `intake.json could not be read: ${err instanceof Error ? err.message : "read failed"}`,
    };
  }
  const contract = readContract(input.contractPath);
  if ("error" in contract) return { decision: "refuse", reason: contract.error };
  const fields = fieldRefusal(intake, contract.platforms);
  if (fields !== null) return { decision: "refuse", reason: fields };

  const subjects = resolved(input.subjectsRoot);
  if ("error" in subjects) return { decision: "refuse", reason: `subjects root: ${subjects.error}` };
  const run = resolved(input.runDir);
  if ("error" in run) return { decision: "refuse", reason: `run folder: ${run.error}` };
  if (!isInside(subjects.path, run.path)) {
    return { decision: "refuse", reason: "run folder is outside the subjects root" };
  }

  const body = intake as {
    target: { app_path: string };
    test_source: { path: string };
  };
  const prose = resolved(body.test_source.path);
  if ("error" in prose) return { decision: "refuse", reason: `test_source.path: ${prose.error}` };
  if (!isInside(subjects.path, prose.path)) {
    return { decision: "refuse", reason: "test_source.path is outside the subjects root" };
  }
  const app = resolved(body.target.app_path);
  if ("error" in app) return { decision: "refuse", reason: `app_path: ${app.error}` };
  if (!isInside(subjects.path, app.path)) {
    return { decision: "refuse", reason: "app_path is outside the subjects root" };
  }

  let underPrefix = false;
  for (const entry of listed.entries) {
    if (path.isAbsolute(entry) || entry.split(/[\\/]/).includes("..")) {
      return { decision: "refuse", reason: `allowlist entry is not a subjects-root-relative prefix: ${entry}` };
    }
    const joined = resolved(path.resolve(input.subjectsRoot, entry));
    if ("error" in joined) return { decision: "refuse", reason: `allowlist prefix ${entry}: ${joined.error}` };
    if (!isInside(subjects.path, joined.path)) {
      return { decision: "refuse", reason: `allowlist prefix ${entry} resolves outside the subjects root` };
    }
    if (isInside(joined.path, app.path)) underPrefix = true;
  }
  if (!underPrefix) return { decision: "refuse", reason: "app_path is outside the allowlist" };
  if (input.fixtureSource === undefined) return { decision: "allow", reason: "" };
  const fixture = fixtureFile(subjects.path, input.fixtureSource);
  if ("error" in fixture) return { decision: "refuse", reason: fixture.error };
  const stale = staleRunFolder(run.path, contract.authorFiles);
  if (stale !== null) return { decision: "refuse", reason: stale };
  return { decision: "allow", reason: "", fixtureSource: fixture.path, fixtureSha256: fixture.sha256 };
}

interface Contract {
  /** Files the Author stage writes. The launcher's own files and intake.json are not among them. */
  authorFiles: ReadonlySet<string>;
  /** Platforms with a device adapter. */
  platforms: readonly string[];
}

/** The two lists the gate takes from the stage contract table (AC-AP6.12). A table that can't be read refuses. */
function readContract(contractPath: string | undefined): Contract | { error: string } {
  try {
    const file = contractPath ?? path.join(readBinding().helpers_dir, "schemas", "stage-contract.json");
    const table = JSON.parse(fs.readFileSync(file, "utf8")) as { device_adapters?: unknown; stages?: { author?: { files?: unknown } } };
    const files = table.stages?.author?.files;
    const platforms = table.device_adapters;
    const strings = (value: unknown): value is string[] => Array.isArray(value) && value.length > 0 && value.every((item) => typeof item === "string");
    if (!strings(files) || !strings(platforms)) return { error: "the stage contract table can't be read: it lacks the author's files or the platforms" };
    return { authorFiles: new Set(files), platforms };
  } catch (err) {
    return { error: `the stage contract table can't be read: ${err instanceof Error ? err.message : "read failed"}` };
  }
}

/**
 * AC-AA11.4: a fixture run can't end authored and leaves no author-session.json only in a new folder, so a
 * folder that already holds Author output, or any script, is refused. Returns the refusal, or null.
 */
export function staleRunFolder(runReal: string, authorFiles: ReadonlySet<string>): string | null {
  let names: string[];
  try {
    names = fs.readdirSync(runReal).sort();
  } catch (err) {
    return `fixture run folder can't be listed (${(err as NodeJS.ErrnoException).code ?? "readdir failed"})`;
  }
  const held = names.find((name) => authorFiles.has(name) || name.endsWith(".py"));
  return held === undefined ? null : `fixture run folder is not fresh: it already holds ${held}`;
}

function readAllowlist(filePath: string): { entries: string[] } | { error: string } {
  let text: string;
  try {
    text = fs.readFileSync(filePath, "utf8");
  } catch (err) {
    const code = (err as NodeJS.ErrnoException).code;
    if (code === "ENOENT") return { error: `allowlist missing: ${filePath}` };
    return { error: `allowlist unreadable: ${filePath} (${code ?? "read failed"})` };
  }
  const entries = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line !== "" && !line.startsWith("#"));
  if (entries.length === 0) return { error: "allowlist has no entries" };
  return { entries };
}

function fieldRefusal(intake: unknown, platforms: readonly string[]): string | null {
  if (!isRecord(intake)) return "intake.json is not an object";
  const approval = isRecord(intake.approval) ? intake.approval : {};
  if (approval.approved_by !== "hitl") return "approval.approved_by is not hitl";
  const provision = isRecord(intake.provision) ? intake.provision : {};
  if (provision.status !== "ready") return "provision.status is not ready";
  const target = isRecord(intake.target) ? intake.target : {};
  if (typeof target.platform !== "string" || !platforms.includes(target.platform)) return `target.platform is not ${platforms.join(" or ")}`;
  const policies = isRecord(intake.policies) ? intake.policies : {};
  if (typeof policies.stop_loss_usd !== "number" || !(policies.stop_loss_usd > 0)) {
    return "policies.stop_loss_usd is not above 0";
  }
  if (typeof target.app_path !== "string" || target.app_path === "") return "target.app_path is missing";
  const source = isRecord(intake.test_source) ? intake.test_source : {};
  if (typeof source.path !== "string" || source.path === "") return "test_source.path is missing";
  return null;
}

/**
 * AC-AA11.1. The resolved path must be a readable file under `<subjects root>/runs/`. A symlink is followed.
 * The bytes read here are hashed, so each observe can check it still sees them.
 */
function fixtureFile(subjectsReal: string, fixtureSource: string): { path: string; sha256: string } | { error: string } {
  let real: string;
  try {
    real = fs.realpathSync(fixtureSource);
  } catch (err) {
    const code = (err as NodeJS.ErrnoException).code;
    if (code === "ENOENT") return { error: "fixture source is missing" };
    return { error: `fixture source: ${err instanceof Error ? err.message : "realpath failed"}` };
  }
  let stat: fs.Stats;
  try {
    stat = fs.statSync(real);
  } catch (err) {
    return { error: `fixture source: ${err instanceof Error ? err.message : "stat failed"}` };
  }
  if (!stat.isFile()) return { error: "fixture source is not a file" };
  const rel = path.relative(subjectsReal, real);
  if (rel === ".." || rel.startsWith(`..${path.sep}`) || path.isAbsolute(rel) || !rel.startsWith(`runs${path.sep}`)) {
    return { error: "fixture source is not a file inside the subjects root runs directory" };
  }
  let bytes: Buffer;
  try {
    bytes = fs.readFileSync(real);
  } catch (err) {
    return { error: `fixture source can't be read (${(err as NodeJS.ErrnoException).code ?? "read failed"})` };
  }
  return { path: real, sha256: createHash("sha256").update(bytes).digest("hex") };
}

function resolved(filePath: string): { path: string } | { error: string } {
  try {
    return { path: fs.realpathSync(filePath) };
  } catch (err) {
    return { error: err instanceof Error ? err.message : "realpath failed" };
  }
}

function isInside(parent: string, child: string): boolean {
  const rel = path.relative(parent, child);
  return rel === "" || (rel !== ".." && !rel.startsWith(`..${path.sep}`) && !path.isAbsolute(rel));
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
