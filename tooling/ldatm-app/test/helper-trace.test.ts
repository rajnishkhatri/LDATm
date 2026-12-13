import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import { HELPER_TRACE_FILE, traceHelpers, type HelperCall } from "../src/helper-trace.js";
import { defaultExecFile } from "../src/runner.js";
import type { ExecFileFn } from "../src/tools.js";

const runDir = (): string => fs.mkdtempSync(path.join(os.tmpdir(), "helper-trace-"));
const lines = (run: string): HelperCall[] =>
  fs.readFileSync(path.join(run, HELPER_TRACE_FILE), "utf8").trimEnd().split("\n").map((line) => JSON.parse(line) as HelperCall);
const replies = (code: number, stdout: string, stderr = ""): ExecFileFn => async () => ({ code, stdout, stderr });

test("each helper call is one line, and the caller gets the helper's own answer", async () => {
  const run = runDir();
  const exec = traceHelpers(replies(0, '{"a":1}'), run);
  const ran = await exec("/venv/python", ["-B", "/helpers/author_observe_act.py", "observe", "--run-dir", run, "--step-index", "0"], { shell: false });
  assert.deepEqual(ran, { code: 0, stdout: '{"a":1}', stderr: "" });
  const [line, ...more] = lines(run);
  assert.equal(more.length, 0);
  assert.equal(line?.script, "author_observe_act.py");
  assert.equal(line?.command, "observe");
  assert.deepEqual(line?.args, ["--run-dir", "<run>", "--step-index", "0"]);
  assert.equal(line?.exit_code, 0);
  assert.equal(line?.stdout_bytes, 7);
  assert.ok(line && line.duration_s >= 0 && !Number.isNaN(Date.parse(line.started_at)));
});

test("typed text, stdin, output and an exception's message never reach the trace", async () => {
  const run = runDir();
  const exec = traceHelpers(replies(1, "PLANTED out", "Traceback (most recent call last):\n  PLANTED line\nsubprocess.CalledProcessError: PLANTED message\n"), run);
  await exec("python3", ["-B", "/h/author_observe_act.py", "act", "--run-dir", run, "--text=PLANTED typed"], { shell: false, input: "PLANTED words" });
  assert.ok(!fs.readFileSync(path.join(run, HELPER_TRACE_FILE), "utf8").includes("PLANTED"));
  assert.equal(lines(run)[0]?.error, "subprocess.CalledProcessError");
});

test("a command line argparse refuses gives its reason", async () => {
  const run = runDir();
  const script = path.join(run, "tiny.py");
  fs.writeFileSync(script, "import argparse\np = argparse.ArgumentParser()\ns = p.add_subparsers(required=True)\ns.add_parser('act').add_argument('--rung', choices=['id'])\np.parse_args()\n");
  const ran = await traceHelpers(defaultExecFile, run)("python3", ["-I", "-B", script, "act", "--rung", "xpath"], { shell: false });
  assert.equal(ran.code, 2);
  assert.match(lines(run)[0]?.error ?? "", /^argument --rung: invalid choice/);
});

test("a helper stopped with the run is logged with no exit code, and still rejects", async () => {
  const run = runDir();
  const abort = new AbortController();
  const going = traceHelpers(defaultExecFile, run)("python3", ["-I", "-c", "import time; time.sleep(30)", "slow.py", "observe"], { shell: false, signal: abort.signal });
  abort.abort();
  await assert.rejects(going);
  assert.equal(lines(run)[0]?.exit_code, null);
  assert.equal(lines(run)[0]?.error, "stopped: the run ended");
});

test("a trace that can't be written changes nothing for the run", async () => {
  const gone = path.join(runDir(), "missing");
  assert.equal((await traceHelpers(replies(0, "ok"), gone)("python3", ["/h/a.py", "lint"], { shell: false })).stdout, "ok");
});
