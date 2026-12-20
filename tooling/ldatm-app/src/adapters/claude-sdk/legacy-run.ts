import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { APP_LABEL } from "../../meta.js";
import { TURN_CAP, allowedToolNames, spendCap } from "../../options.js";
import type { AdmittedRun } from "../../ports/stage.js";
import { runAuthorEnded, type AuthorArgs, type RunPorts } from "../../runner.js";
import type { RunCard } from "../../wire/events.js";

/**
 * The shim of plan §2.1, the only file the foundation adds under `claude-sdk/` (AC-AP8.2): it hands the author stage
 * today's runner, and the run card of the Claude path. The runner stays this path's driver until track A.
 */

/** ADR 0028, rule 10: the Claude loop's label is exactly `ldatm-app`, so arm C's group is unbroken. */
export const CLAUDE_LOOP_LABEL = APP_LABEL;
export const CLAUDE_LOOP_NAME = "claude-sdk";

export function legacyRun(args: AuthorArgs, ports: RunPorts = {}): { run: AdmittedRun; card: () => RunCard } {
  return {
    run: (admit) => runAuthorEnded(args, ports, admit),
    card: () => claudeCard(args, ports.appDir ?? appDirFromHere()),
  };
}

/** The run card (ADR 0027, rule 9; spec §6.1): what was asked for, not what was served. */
export function claudeCard(args: AuthorArgs, appDir: string): RunCard {
  const intake = readObject(path.join(args.runDir, "intake.json")) ?? {};
  const target = asObject(intake.target);
  const policies = asObject(intake.policies);
  const skill = asObject(asObject(intake.provision).skill_tree);
  const manifest = readObject(path.join(appDir, "package.json")) ?? {};
  const deps = asObject(manifest.dependencies);
  const packages: Record<string, string> = {};
  for (const [name, version] of Object.entries(deps)) if (typeof version === "string") packages[name] = version;
  packages.node = process.versions.node;
  const usd = policies.stop_loss_usd;
  const minutes = policies.stop_loss_minutes;
  return {
    type: "run_card",
    agent: CLAUDE_LOOP_LABEL,
    loop: CLAUDE_LOOP_NAME,
    model_requested: args.model,
    platform: typeof target.platform === "string" ? target.platform : "unknown",
    fixture: args.fixtureSource !== undefined,
    skill_tree: { head: typeof skill.head === "string" ? skill.head : null, dirty: typeof skill.dirty === "boolean" ? skill.dirty : null },
    packages,
    tools_allowed: allowedToolNames(),
    caps: { turns: TURN_CAP, usd: typeof usd === "number" && usd > 0 ? spendCap(usd) : 0, minutes: typeof minutes === "number" ? minutes : 0 },
    intake: {
      approved_sha256: approvedHash(args.runDir),
      run_profile: typeof intake.run_profile === "string" ? intake.run_profile : null,
      policies,
    },
  };
}

/** The hash the intake helper wrote at approval, or null when there is none. */
function approvedHash(runDir: string): string | null {
  try {
    const text = fs.readFileSync(path.join(runDir, "intake-approved.sha256"), "utf8").trim();
    return /^[0-9a-f]{64}$/.test(text) ? text : null;
  } catch {
    // Not every run has the file: the card says null.
    return null;
  }
}

function readObject(file: string): Record<string, unknown> | null {
  try {
    const parsed = JSON.parse(fs.readFileSync(file, "utf8")) as unknown;
    return typeof parsed === "object" && parsed !== null && !Array.isArray(parsed) ? (parsed as Record<string, unknown>) : null;
  } catch {
    // Missing or not JSON: the card fills what it can.
    return null;
  }
}

function asObject(value: unknown): Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

function appDirFromHere(): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
}
