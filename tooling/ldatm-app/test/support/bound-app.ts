import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { HELPERS_DIR } from "./contract.js";
import { copyFixture } from "./run-fixtures.js";

/**
 * A made-up repository root in a temporary place, for the tests that let the composition root build its own helper
 * runner (review findings SRR1 and SRR11 of the stage runner). The root reads the helpers' binding from
 * `<app folder>/../../.ldatm/binding.toml`, so this folder has one, and its two interpreter commands are stand-ins:
 * the same small script under two labels, run by this process's own interpreter. The script writes down which label
 * it was started under, the file it was handed and the arguments, and ends; with `waits()` it never ends by itself,
 * as a helper stuck on a device does. With `waits(true, { child: true })` it also starts a child in its own process
 * group that never ends by itself either, as a helper's driver process does, and writes that child's id down. The helpers' folder holds a copy of the contract table and nothing else: no
 * Python helper is there to be run. No device, no model and no real helper is started.
 */

export interface InterpreterCall {
  /** `python` for the binding's helper interpreter, `appium` for the one that runs an authored script. */
  label: string;
  /** The file the interpreter was handed first. */
  file: string;
  args: string[];
  pid: number;
  /** The child it started in its group, when it was asked to start one. */
  child?: number;
}

const STAND_IN = `
const fs = require("node:fs");
const path = require("node:path");
const [label, file, ...args] = process.argv.slice(2);
const notes = path.join(__dirname, "notes");
let child;
if (fs.existsSync(path.join(notes, "child"))) child = require("node:child_process").spawn(process.execPath, ["-e", "setInterval(() => {}, 1000)"], { stdio: "ignore" }).pid;
fs.appendFileSync(path.join(notes, "calls.jsonl"), JSON.stringify({ label, file, args, pid: process.pid, child }) + "\\n");
if (fs.existsSync(path.join(notes, "wait"))) setInterval(() => {}, 1000);
`;

export class BoundApp {
  readonly root = fs.mkdtempSync(path.join(os.tmpdir(), "sr-bound-"));
  /** What a test hands the composition root as its app folder. */
  readonly appDir = path.join(this.root, "tooling", "ldatm-app");
  readonly helpersDir = path.join(this.root, "helpers");
  readonly subjects = path.join(this.root, "subjects");
  readonly runsDir = path.join(this.subjects, "runs");
  private readonly notes = path.join(this.root, "notes");

  constructor() {
    for (const dir of [this.appDir, path.join(this.helpersDir, "schemas"), this.runsDir, this.notes, path.join(this.root, ".ldatm")]) fs.mkdirSync(dir, { recursive: true });
    fs.copyFileSync(path.join(HELPERS_DIR, "schemas", "stage-contract.json"), path.join(this.helpersDir, "schemas", "stage-contract.json"));
    // A binding's interpreter command is split at its spaces, so the interpreter is reached by a link with none.
    const node = path.join(this.root, "node");
    fs.symlinkSync(process.execPath, node);
    const standIn = path.join(this.root, "interpreter.js");
    fs.writeFileSync(standIn, STAND_IN);
    fs.writeFileSync(path.join(this.root, ".ldatm", "binding.toml"), ["[binding]", `python_cmd = "${node} ${standIn} python"`, `appium_python = "${node} ${standIn} appium"`, 'helpers_dir = "helpers"', ""].join("\n"));
  }

  dispose(): void {
    fs.rmSync(this.root, { recursive: true, force: true });
  }

  /** A copy of a fixture folder in the runs folder. */
  copy(name: string): string {
    return copyFixture(name, this.runsDir);
  }

  /** From now on a stand-in that is started never ends by itself; `false` takes that back. */
  waits(on = true, more: { child?: boolean } = {}): void {
    for (const [name, wanted] of [["wait", on], ["child", on && more.child === true]] as const) {
      const marker = path.join(this.notes, name);
      if (wanted) fs.writeFileSync(marker, "");
      else fs.rmSync(marker, { force: true });
    }
  }

  /** What the stand-in interpreters were started with, in order. */
  calls(): InterpreterCall[] {
    const file = path.join(this.notes, "calls.jsonl");
    if (!fs.existsSync(file)) return [];
    return fs.readFileSync(file, "utf8").split("\n").filter((line) => line !== "").map((line) => JSON.parse(line) as InterpreterCall);
  }

  /** Waits until `count` stand-ins have been started, and answers with their calls. */
  async started(count: number, ms = 20_000): Promise<InterpreterCall[]> {
    const until = Date.now() + ms;
    for (;;) {
      const calls = this.calls();
      if (calls.length >= count) return calls;
      if (Date.now() > until) throw new Error(`only ${calls.length} of ${count} stand-in helpers were started`);
      await new Promise((resolve) => setTimeout(resolve, 25));
    }
  }
}
