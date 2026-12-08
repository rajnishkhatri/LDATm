import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { argvPrefix, readBinding } from "../src/binding.js";

const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");

function tempRepo(toml: string, helpers = true): { root: string; appDir: string } {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "aa-binding-"));
  fs.mkdirSync(path.join(root, ".ldatm"), { recursive: true });
  fs.writeFileSync(path.join(root, ".ldatm", "binding.toml"), toml);
  const app = path.join(root, "tooling", "ldatm-app");
  fs.mkdirSync(app, { recursive: true });
  if (helpers) {
    const helpersDir = path.join(root, "tooling", "ldatm-skills-bundle", "_ldatm");
    fs.mkdirSync(helpersDir, { recursive: true });
    fs.writeFileSync(path.join(helpersDir, "author_observe_act.py"), "# fixture\n");
  }
  return { root, appDir: app };
}

const baseToml = [
  "# comment",
  "",
  "[binding]",
  'subjects_root = "/tmp/subjects"',
  'helpers_dir = "tooling/ldatm-skills-bundle/_ldatm"',
  'python_cmd = "python3 -B"',
  'appium_python = "/opt/venv/bin/python -B"',
  "",
].join("\n");

test("real binding returns the three string keys and ignores the header", () => {
  const got = readBinding(appDir);
  assert.deepEqual(Object.keys(got).sort(), ["appium_python", "helpers_dir", "python_cmd"]);
  assert.equal("subjects_root" in got, false);
  const text = fs.readFileSync(path.join(appDir, "../../.ldatm/binding.toml"), "utf8");
  const pythonCmd = /python_cmd\s*=\s*"([^"]*)"/.exec(text)?.[1];
  const appium = /appium_python\s*=\s*"([^"]*)"/.exec(text)?.[1];
  assert.equal(got.python_cmd, pythonCmd);
  assert.equal(got.appium_python, appium);
  assert.equal(path.isAbsolute(got.helpers_dir), true);
  assert.equal(fs.existsSync(path.join(got.helpers_dir, "author_observe_act.py")), true);
});

test("an unknown string key is ignored", () => {
  const repo = tempRepo(`${baseToml}extra = "ignored"\n`);
  try {
    const got = readBinding(repo.appDir);
    assert.equal("extra" in got, false);
    assert.equal(got.python_cmd, "python3 -B");
  } finally {
    fs.rmSync(repo.root, { recursive: true, force: true });
  }
});

test("an array value throws", () => {
  const repo = tempRepo(`${baseToml}python_cmd = ["python3", "-B"]\n`.replace('python_cmd = "python3 -B"\n', ""));
  try {
    assert.throws(() => readBinding(repo.appDir), /python_cmd|string/);
  } finally {
    fs.rmSync(repo.root, { recursive: true, force: true });
  }
});

test("a missing appium_python, python_cmd, or helpers_dir throws", () => {
  for (const key of ["appium_python", "python_cmd", "helpers_dir"]) {
    const toml = baseToml
      .split("\n")
      .filter((line) => !line.startsWith(`${key} =`))
      .join("\n");
    const repo = tempRepo(toml);
    try {
      assert.throws(() => readBinding(repo.appDir), new RegExp(key));
    } finally {
      fs.rmSync(repo.root, { recursive: true, force: true });
    }
  }
});

test("a trailing comment is refused", () => {
  const repo = tempRepo(`${baseToml}python_cmd = "python3 -B" # trailing\n`.replace(
    'python_cmd = "python3 -B"\n',
    "",
  ));
  try {
    assert.throws(() => readBinding(repo.appDir), /trailing comment|not key = "string"/);
  } finally {
    fs.rmSync(repo.root, { recursive: true, force: true });
  }
});

test("argvPrefix splits python3 -B and throws on a semicolon", () => {
  assert.deepEqual(argvPrefix("python3 -B"), ["python3", "-B"]);
  assert.throws(() => argvPrefix("python3 -B; rm -rf /"), /;/);
  for (const value of ["python3 | cat", "python3 $HOME", 'python3 "x"', "python3 'x'"]) {
    assert.throws(() => argvPrefix(value), /shell metacharacter/);
  }
});

test("helpers_dir is absolute and a root without the binding throws", () => {
  const repo = tempRepo(baseToml);
  try {
    const got = readBinding(repo.appDir);
    assert.equal(got.helpers_dir, path.join(repo.root, "tooling", "ldatm-skills-bundle", "_ldatm"));
  } finally {
    fs.rmSync(repo.root, { recursive: true, force: true });
  }
  const bare = fs.mkdtempSync(path.join(os.tmpdir(), "aa-nobinding-"));
  const bareApp = path.join(bare, "tooling", "ldatm-app");
  fs.mkdirSync(bareApp, { recursive: true });
  try {
    assert.throws(() => readBinding(bareApp), /\.ldatm\/binding\.toml/);
  } finally {
    fs.rmSync(bare, { recursive: true, force: true });
  }
});

test("a missing helpers folder throws", () => {
  const repo = tempRepo(baseToml.replace('helpers_dir = "tooling/ldatm-skills-bundle/_ldatm"', 'helpers_dir = "missing/helpers"'), false);
  try {
    assert.throws(() => readBinding(repo.appDir), /helpers_dir/);
  } finally {
    fs.rmSync(repo.root, { recursive: true, force: true });
  }
});
