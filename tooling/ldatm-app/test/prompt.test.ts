import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

test("the author system prompt states the contract and no handler flags", () => {
  const prompt = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../prompts/author-system.md");
  const text = fs.readFileSync(prompt, "utf8");
  for (const phrase of ["strongest_unique", "not_checked", "no_progress:", "resolve_studio:", "login_profile_miss:"]) {
    assert.equal(text.includes(phrase), true, phrase);
  }
  const rule = text.split("\n\n").find((part) => part.includes("login profile") && part.includes("credential screen"));
  assert.ok(rule, "a set login profile rule must name the credential screen");
  assert.match(rule, /set/);
  assert.match(rule, /do not|must not/i);
  for (const flag of ["--profile", "--agent", "--model", "--run-dir"]) {
    assert.equal(text.includes(flag), false, flag);
  }
});
