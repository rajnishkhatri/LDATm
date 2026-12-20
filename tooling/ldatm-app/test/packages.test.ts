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

test("ADR 0028 FF-28.6: package.json lists exactly ADR 0021's two runtime packages, each an exact version, and the lock file is present", () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(APP, "package.json"), "utf8")) as { dependencies?: Record<string, string> };
  const lock = fs.existsSync(path.join(APP, "package-lock.json"));
  assert.deepEqual(packageRule(manifest, lock, RUNTIME_PACKAGES), []);
  assert.equal(RUNTIME_PACKAGES.length, 2);

  // Bad examples: a made-up manifest with a third package; one with a ^ range; no lock file.
  const two = { "@anthropic-ai/claude-agent-sdk": "0.3.337", zod: "4.6.7" };
  assert.deepEqual(packageRule({ dependencies: { ...two, langgraph: "1.0.0" } }, true, RUNTIME_PACKAGES), [
    "dependencies are @anthropic-ai/claude-agent-sdk, langgraph, zod, not @anthropic-ai/claude-agent-sdk, zod",
  ]);
  assert.deepEqual(packageRule({ dependencies: { ...two, zod: "^4.6.7" } }, true, RUNTIME_PACKAGES), ["zod is ^4.6.7, not an exact version"]);
  assert.deepEqual(packageRule({ dependencies: two }, false, RUNTIME_PACKAGES), ["package-lock.json is missing"]);
});
