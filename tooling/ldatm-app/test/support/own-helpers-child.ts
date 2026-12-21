import { main } from "../../src/cli.js";
import { passAll } from "./advance-bench.js";

/**
 * One command of the stage runner in a process of its own, with the helper runner, the process and the signals the
 * composition root builds itself (review finding SRR1 of the stage runner): what a person's shell starts, so a signal
 * sent to this process is a signal sent to the runner.
 *
 *   node own-helpers-child.js <app folder> run <command> …
 *
 * The app folder is a test's `BoundApp`: its binding names stand-in interpreters, so every helper this process starts
 * is a stand-in. The contract check passes everything, since these tests are about the stop and not the contract. The
 * Author stage is one that throws: no test that starts this file reaches it.
 */

const [appDir, ...argv] = process.argv.slice(2);
if (appDir === undefined) {
  console.error("usage: own-helpers-child.js <app folder> run <command> …");
  process.exit(64);
}

process.exitCode = await main(
  argv,
  { appDir },
  {
    check: passAll,
    authorStage: () => async () => {
      throw new Error("the Author stage was not expected to run");
    },
  },
);
