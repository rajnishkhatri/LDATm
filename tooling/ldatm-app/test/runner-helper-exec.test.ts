import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { helperExec } from "../src/adapters/helper-exec/runner.js";
import type { HelperRunner } from "../src/ports/helper-runner.js";
import { alive, endAll, gone, PROCESS_TEST_MS, standInProcess } from "./support/stand-in-helpers.js";

// Spec ldatm-stage-runner, AC-SR5.1 and AC-SR5.10 (task SR30): the helper runner that starts a helper as a process.
// Every helper here is a stand-in: a small script this test writes into a temporary folder and runs with this
// process's own interpreter. No Python helper, no device and no model is started.

const SRC = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../src");

function inTemp<T>(use: (dir: string) => Promise<T>): Promise<T> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "sr-helpers-"));
  return use(dir).finally(() => fs.rmSync(dir, { recursive: true, force: true }));
}

/** The runner over a folder of stand-in scripts, each run by this process's own interpreter. */
function runnerOver(dir: string): HelperRunner {
  return helperExec({ python: [process.execPath], scriptPython: [process.execPath, "--no-warnings"], helpersDir: dir });
}

/**
 * A stand-in that waits as a helper stuck on a person does. It starts a child of its own, writes both process ids to
 * the file its first argument names, and never ends. The child holds the stand-in's output pipes.
 */
const WAITS = `
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const child = spawn(process.execPath, ["-e", "setInterval(() => {}, 1000)"], { stdio: "inherit" });
fs.writeFileSync(process.argv[2], JSON.stringify({ pid: process.pid, child: child.pid }));
process.stdout.write("waiting\\n");
setInterval(() => {}, 1000);
`;

/** The stand-in's process ids, if it got as far as writing them. For a test's clean-up after a failure. */
function leftIn(file: string): number[] {
  try {
    const held = JSON.parse(fs.readFileSync(file, "utf8")) as { pid: number; child: number };
    return [held.pid, held.child];
  } catch {
    // No file, or half of one: the stand-in is not on record, so there is nothing to end by its id.
    return [];
  }
}

/** Waits for the stand-in's process ids to be on record. */
async function pidsIn(file: string): Promise<number[]> {
  for (let tries = 0; tries < 200; tries += 1) {
    if (fs.existsSync(file)) {
      try {
        const held = JSON.parse(fs.readFileSync(file, "utf8")) as { pid: number; child: number };
        return [held.pid, held.child];
      } catch {
        // Half written: read again.
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 25));
  }
  throw new Error("the stand-in never wrote its process ids");
}

const NEVER = new AbortController().signal;

test("SR30 (AC-SR5.1): a helper past its cap is ended with its whole process group, and the fault says timeout", { timeout: PROCESS_TEST_MS }, async (t) => {
  await inTemp(async (dir) => {
    standInProcess(dir, "waits.py", WAITS);
    const pidFile = path.join(dir, "pids.json");
    // If the runner ever fails to end the helper, the time limit fails this test and the stand-in is ended here.
    t.after(() => endAll(leftIn(pidFile)));
    const started = Date.now();
    const ran = await runnerOver(dir)({ helper: "waits.py", args: [pidFile], capMs: 400 }, NEVER);
    assert.deepEqual({ exit: ran.exit, fault: ran.fault }, { exit: null, fault: "timeout" });
    assert.ok(Date.now() - started < 5_000, "the runner came back at the cap, not when the helper chose to end");
    const pids = await pidsIn(pidFile);
    assert.equal(pids.length, 2);
    // Red first: with only the helper's own process ended, the child it started is still running here.
    assert.deepEqual(await gone(pids), [], "the helper and the child it started are both gone");
    assert.match(ran.stdout, /waiting/, "what the helper printed before the cap is kept");
  });
});

test("SR30 (AC-SR5.1, AC-SR7.3): an aborted signal ends the helper's process group with the fault aborted, and a signal aborted beforehand starts no process", { timeout: PROCESS_TEST_MS }, async (t) => {
  await inTemp(async (dir) => {
    standInProcess(dir, "waits.py", WAITS);
    const pidFile = path.join(dir, "pids.json");
    t.after(() => endAll(leftIn(pidFile)));
    const stop = new AbortController();
    const running = runnerOver(dir)({ helper: "waits.py", args: [pidFile], capMs: 60_000 }, stop.signal);
    const pids = await pidsIn(pidFile);
    assert.deepEqual(pids.filter(alive), pids, "the helper is running until it is stopped");
    stop.abort();
    const ran = await running;
    assert.deepEqual({ exit: ran.exit, fault: ran.fault }, { exit: null, fault: "aborted" });
    assert.deepEqual(await gone(pids), []);

    // Aborted before the call: nothing is started.
    const marker = path.join(dir, "started");
    standInProcess(dir, "marks.py", `require("node:fs").writeFileSync(process.argv[2], "ran");\n`);
    const never = await runnerOver(dir)({ helper: "marks.py", args: [marker], capMs: 60_000 }, stop.signal);
    assert.deepEqual({ exit: never.exit, fault: never.fault }, { exit: null, fault: "aborted" });
    assert.equal(fs.existsSync(marker), false);
  });
});

test("SR30 (AC-SR5.1, AC-SR5.3): a helper that can't be started gives the fault spawn, and one that ends by itself gives its own exit code and no fault", async () => {
  await inTemp(async (dir) => {
    standInProcess(dir, "exits.py", `process.stdout.write("out\\n"); process.stderr.write("err\\n"); process.exit(Number(process.argv[2]));\n`);
    const run = runnerOver(dir);
    assert.deepEqual(await run({ helper: "exits.py", args: ["0"], capMs: 10_000 }, NEVER), { exit: 0, stdout: "out\n", stderr: "err\n" });
    assert.deepEqual(await run({ helper: "exits.py", args: ["3"], capMs: 10_000 }, NEVER), { exit: 3, stdout: "out\n", stderr: "err\n" });
    // No such interpreter.
    const none = helperExec({ python: [path.join(dir, "no-such-interpreter")], scriptPython: [process.execPath], helpersDir: dir });
    const ran = await none({ helper: "exits.py", args: ["0"], capMs: 10_000 }, NEVER);
    assert.deepEqual({ exit: ran.exit, fault: ran.fault, stdout: ran.stdout }, { exit: null, fault: "spawn", stdout: "" });
    // No interpreter at all.
    const empty = await helperExec({ python: [], scriptPython: [], helpersDir: dir })({ helper: "exits.py", args: ["0"], capMs: 10_000 }, NEVER);
    assert.deepEqual({ exit: empty.exit, fault: empty.fault }, { exit: null, fault: "spawn" });
  });
});

test("SR30 (AC-SR5.10): a helper is run with an argument list and no shell, by its base name from the helpers' folder or as a script by its absolute path, with the runner's own environment", async (t) => {
  await inTemp(async (dir) => {
    const echo = `process.stdout.write(JSON.stringify({ args: process.argv.slice(2), flags: process.execArgv, seen: process.env.SR30_STAND_IN ?? null }));\n`;
    standInProcess(dir, "echo.py", echo);
    const run = runnerOver(dir);
    // What a shell would split, expand or run arrives as it was written, one argument each.
    const marker = path.join(dir, "made-by-a-shell");
    const args = ["a b", `; touch ${marker}`, `$(touch ${marker})`, `\`touch ${marker}\``, "*", "&&", "--flag=$HOME", ""];
    process.env.SR30_STAND_IN = "the runner's own";
    t.after(() => { delete process.env.SR30_STAND_IN; });
    const ran = await run({ helper: "echo.py", args, capMs: 10_000 }, NEVER);
    assert.equal(ran.exit, 0, ran.stderr);
    assert.deepEqual(JSON.parse(ran.stdout), { args, flags: [], seen: "the runner's own" });
    assert.equal(fs.existsSync(marker), false, "no argument was run by a shell");

    // A script named by its absolute path is run by the script interpreter, with that interpreter's own arguments.
    const script = standInProcess(fs.mkdtempSync(path.join(dir, "run-")), "flow.py", echo);
    const asScript = await run({ helper: script, args: ["--runs", "1"], capMs: 10_000 }, NEVER);
    assert.deepEqual(JSON.parse(asScript.stdout), { args: ["--runs", "1"], flags: ["--no-warnings"], seen: "the runner's own" });

    // Any other name is not started: a path that leaves the helpers' folder, a folder inside it, an empty name.
    for (const helper of ["../echo.py", "sub/echo.py", `.${path.sep}echo.py`, "", ".", ".."]) {
      const refused = await run({ helper, args: [], capMs: 10_000 }, NEVER);
      assert.deepEqual({ exit: refused.exit, fault: refused.fault, stdout: refused.stdout }, { exit: null, fault: "spawn", stdout: "" }, JSON.stringify(helper));
    }
  });
});

/** What in a source text would run a helper through a shell or hand it an environment of the caller's making. Pure. */
export function shellUses(file: string, text: string): string[] {
  const code = text.replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
  const out: string[] = [];
  if (/shell:\s*(?!\s|false\b)/.test(code)) out.push(`${file}: a shell option that is not false`);
  if (/\b(exec|execSync|spawnSync|execFileSync)\s*\(/.test(code)) out.push(`${file}: a call that runs a command line or blocks`);
  if (/\benv\s*:/.test(code)) out.push(`${file}: an environment handed to the helper`);
  if (/\breadFile(Sync)?\b|from "node:fs"/.test(code)) out.push(`${file}: reads a file`);
  return out;
}

test("SR30 (AC-SR5.10): the helper runner's source starts a process with no shell, hands it no environment of its own and reads no file", () => {
  for (const file of ["adapters/helper-exec/runner.ts", "exec.ts"]) {
    assert.deepEqual(shellUses(file, fs.readFileSync(path.join(SRC, file), "utf8")), [], file);
  }
  // Bad examples.
  assert.deepEqual(shellUses("x.ts", "spawn(file, args, { shell: true });\n"), ["x.ts: a shell option that is not false"]);
  assert.deepEqual(shellUses("x.ts", "const out = execSync(line);\n"), ["x.ts: a call that runs a command line or blocks"]);
  assert.deepEqual(shellUses("x.ts", "spawn(file, args, { shell: false, env: { ...process.env, KEY: fromFile } });\n"), ["x.ts: an environment handed to the helper"]);
  assert.deepEqual(shellUses("x.ts", 'const secrets = fs.readFileSync(".env", "utf8");\n'), ["x.ts: reads a file"]);
  // In a comment the same words pass, and so does `shell: false`.
  assert.deepEqual(shellUses("x.ts", "// no exec( and no env: here\nspawn(file, args, { shell: false });\n"), []);
});
