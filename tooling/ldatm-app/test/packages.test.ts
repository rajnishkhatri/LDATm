import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { RUNTIME_PACKAGES } from "../src/wire/limits.js";

const APP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");

/** FF-28.6: `dependencies` is exactly the expected packages, each an exact version, and the lock file is there. */
function packageRule(manifest: { dependencies?: Record<string, string> }, lockExists: boolean, expected: readonly string[]): string[] {
  const out: string[] = [];
  const deps = manifest.dependencies ?? {};
  const names = Object.keys(deps).sort();
  if (JSON.stringify(names) !== JSON.stringify([...expected].sort())) out.push(`dependencies are ${names.join(", ") || "none"}, not ${[...expected].sort().join(", ")}`);
  for (const [name, version] of Object.entries(deps)) {
    if (!/^\d+\.\d+\.\d+$/.test(version)) out.push(`${name} is ${version}, not an exact version`);
  }
  if (!lockExists) out.push("package-lock.json is missing");
  return out;
}

test("ADR 0028 FF-28.6, ADR 0031 FF-31.10: package.json lists exactly the five runtime packages of DR-SR9, each an exact version, and the lock file is present", () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(APP, "package.json"), "utf8")) as { dependencies?: Record<string, string> };
  const lock = fs.existsSync(path.join(APP, "package-lock.json"));
  assert.deepEqual(packageRule(manifest, lock, RUNTIME_PACKAGES), []);
  assert.equal(RUNTIME_PACKAGES.length, 5);
  // The list and the versions, as the owner accepted them (the approval sheet's D1; spec ldatm-stage-runner, DR-SR9).
  const five = { "@anthropic-ai/claude-agent-sdk": "0.3.337", "@langchain/core": "1.5.6", "@langchain/langgraph": "1.8.1", "@langchain/langgraph-checkpoint": "1.2.3", zod: "4.6.7" };
  assert.deepEqual(manifest.dependencies, five);

  // Bad examples: a made-up manifest with a sixth package; one with a ^ range; no lock file.
  assert.deepEqual(packageRule({ dependencies: { ...five, langsmith: "1.0.0" } }, true, RUNTIME_PACKAGES), [
    "dependencies are @anthropic-ai/claude-agent-sdk, @langchain/core, @langchain/langgraph, @langchain/langgraph-checkpoint, langsmith, zod, not @anthropic-ai/claude-agent-sdk, @langchain/core, @langchain/langgraph, @langchain/langgraph-checkpoint, zod",
  ]);
  assert.deepEqual(packageRule({ dependencies: { ...five, zod: "^4.6.7" } }, true, RUNTIME_PACKAGES), ["zod is ^4.6.7, not an exact version"]);
  assert.deepEqual(packageRule({ dependencies: five }, false, RUNTIME_PACKAGES), ["package-lock.json is missing"]);
});
