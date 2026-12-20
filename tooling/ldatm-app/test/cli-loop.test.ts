import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { main } from "../src/cli.js";
import { parseAuthorArgs } from "../src/runner.js";
import type { ExecFileFn } from "../src/tools.js";

// The composition root's selector (ADR 0028, rule 6). No model is called and no key is needed.

function counting(): { execFile: ExecFileFn; spawned: () => number } {
  let spawned = 0;
  const execFile: ExecFileFn = async () => {
    spawned += 1;
    return { code: 0, stdout: "", stderr: "" };
  };
  return { execFile, spawned: () => spawned };
}

const BASE = ["--run-dir", "/nowhere/run", "--subjects-root", "/nowhere", "--model", "model-m"];

test("AP45 (AC-AP4.3): --loop naming a loop the composition root doesn't know is refused with exit 2 before any process is spawned", async () => {
  const helper = counting();
  const logs: string[] = [];
  const code = await main([...BASE, "--loop", "nothing"], { execFile: helper.execFile, log: (line) => logs.push(line) });
  assert.equal(code, 2);
  assert.equal(helper.spawned(), 0);
  assert.match(logs.join("\n"), /--loop nothing: no such loop; the loops are claude-sdk/);
});

test("AP45 (AC-AP4.5): --loop claude-sdk is accepted, and with no --loop the loop is claude-sdk", async () => {
  assert.equal(parseAuthorArgs([...BASE, "--loop", "claude-sdk"]).loop, "claude-sdk");
  assert.equal(parseAuthorArgs(BASE).loop, undefined, "the default is the composition root's, so parsed arguments are unchanged");
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "aa-loop-"));
  try {
    for (const argv of [[...BASE, "--loop", "claude-sdk"], BASE]) {
      const logs: string[] = [];
      const code = await main(argv, { execFile: counting().execFile, allowlistPath: path.join(dir, "none.txt"), log: (line) => logs.push(line) });
      // The loop was accepted: the run reached the gate, which refuses on the missing allowlist before any spawn.
      assert.equal(code, 2);
      assert.match(logs.join("\n"), /^refused before any model call: allowlist missing/m, argv.join(" "));
    }
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

// --- Wave 7: the scripted loop's rules on the command line (ADR 0028, rule 12). ---

/** A subjects root with a fixture page and a script under it, and no allowlist, so an accepted run stops at the gate. */
function scriptedBox(): { dir: string; argv: (...more: string[]) => string[] } {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "aa-scripted-cli-"));
  const run = path.join(dir, "runs", "run-1");
  fs.mkdirSync(run, { recursive: true });
  fs.writeFileSync(path.join(dir, "runs", "page.xml"), "<hierarchy/>\n");
  fs.writeFileSync(path.join(dir, "story.json"), JSON.stringify({ schema: 1, segments: [{ start: "first", steps: [{ finalize: true }] }] }));
  return { dir, argv: (...more) => ["--run-dir", run, "--subjects-root", dir, "--loop", "scripted", ...more] };
}

test("ADR 0028 FF-28.5: --loop scripted is refused without --fixture-source, with --resume, or with a model other than scripted; each exits 2 with zero spawns", async () => {
  const box = scriptedBox();
  try {
    const fixture = path.join(box.dir, "runs", "page.xml");
    const script = path.join(box.dir, "story.json");
    const cases: Array<{ argv: string[]; says: RegExp }> = [
      { argv: box.argv("--model", "scripted", "--script", script), says: /--loop scripted needs --fixture-source/ },
      { argv: box.argv("--model", "scripted", "--script", script, "--resume"), says: /--loop scripted does not take --resume/ },
      { argv: box.argv("--model", "model-m", "--script", script, "--fixture-source", fixture), says: /--loop scripted takes --model scripted, not model-m/ },
    ];
    for (const item of cases) {
      const helper = counting();
      const logs: string[] = [];
      const code = await main(item.argv, { execFile: helper.execFile, allowlistPath: path.join(box.dir, "none.txt"), log: (line) => logs.push(line) });
      assert.equal(code, 2, item.argv.join(" "));
      assert.equal(helper.spawned(), 0, item.argv.join(" "));
      assert.match(logs.join("\n"), item.says);
    }
  } finally {
    fs.rmSync(box.dir, { recursive: true, force: true });
  }
});

test("AP85: a missing --script is a usage error, a script outside the subjects root or not a script is refused, and a good command line reaches the gate", async () => {
  const box = scriptedBox();
  const outside = fs.mkdtempSync(path.join(os.tmpdir(), "aa-outside-"));
  try {
    const fixture = path.join(box.dir, "runs", "page.xml");
    fs.writeFileSync(path.join(outside, "story.json"), JSON.stringify({ schema: 1, segments: [{ start: "first", steps: [{ finalize: true }] }] }));
    fs.writeFileSync(path.join(box.dir, "bad.json"), JSON.stringify({ schema: 1, segments: [{ start: "first", steps: [{ shell: "ls" }] }] }));
    const cases: Array<{ argv: string[]; says: RegExp }> = [
      { argv: box.argv("--model", "scripted", "--fixture-source", fixture), says: /--loop scripted needs --script <file>/ },
      { argv: box.argv("--model", "scripted", "--fixture-source", fixture, "--script", path.join(outside, "story.json")), says: /--script: the file is outside the subjects root/ },
      { argv: box.argv("--model", "scripted", "--fixture-source", fixture, "--script", path.join(box.dir, "bad.json")), says: /--script: segment 1, step 1: not a step: shell/ },
      { argv: box.argv("--model", "scripted", "--fixture-source", fixture, "--script", path.join(box.dir, "story.json")), says: /^refused before any loop call: allowlist missing/m },
    ];
    for (const item of cases) {
      const helper = counting();
      const logs: string[] = [];
      const code = await main(item.argv, { execFile: helper.execFile, allowlistPath: path.join(box.dir, "none.txt"), log: (line) => logs.push(line) });
      assert.equal(code, 2, item.argv.join(" "));
      assert.equal(helper.spawned(), 0, item.argv.join(" "));
      assert.match(logs.join("\n"), item.says);
    }
    assert.equal(parseAuthorArgs(box.argv("--model", "scripted", "--script", "s.json")).script, "s.json");
  } finally {
    fs.rmSync(box.dir, { recursive: true, force: true });
    fs.rmSync(outside, { recursive: true, force: true });
  }
});
