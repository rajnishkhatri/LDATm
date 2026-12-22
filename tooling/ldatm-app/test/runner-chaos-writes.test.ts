import test, { after } from "node:test";

import { chaosRuns } from "./support/chaos.js";
import { STAGE_ENDINGS, chaosCase, endingName } from "./support/chaos-cases.js";

// Spec ldatm-stage-runner, AC-SR7.7 and DR-SR7, points 4 and 5; ADR 0031 FF-31.6 and FF-31.11 (task SR61). Both are
// points of an engine that keeps a checkpoint, so of the LangGraph engine only. The other points and what a case
// holds are said in `runner-chaos.test.ts` and `test/support/chaos-cases.ts`.
//
// Point 4: a stage's `paused` row is written, and the wait node's interrupt is not yet in the checkpoint store.
// Point 5: a write of the store is cut in its middle. Two ways: the store's temporary file is left with half of the
// text and no target, as a process killed inside the store's own write leaves it; or the target itself holds half of
// the text, as a file system that lost the rest leaves it. And two files: a checkpoint (`cp-`), or the pending
// writes that go with one (`w-`).

const runs = chaosRuns();
after(() => runs.dispose());

for (const ending of STAGE_ENDINGS.filter((one) => one.outcome === "paused")) {
  test(`SR61 (AC-SR7.7, DR-SR7 point 4): engine langgraph, killed after the paused row and before the interrupt's checkpoint write, ${endingName(ending)}: each device effect once`, () => {
    chaosCase(runs.of("langgraph"), ending, { at: "before-interrupt" });
  });
}

for (const ending of STAGE_ENDINGS) {
  test(`SR61 (AC-SR7.7, DR-SR7 point 5): engine langgraph, killed mid write with the temporary file of the pending writes left, ${endingName(ending)}: each device effect once`, () => {
    chaosCase(runs.of("langgraph"), ending, { at: "mid-write", variant: "temporary", file: "w" });
  });
  test(`SR61 (AC-SR7.7, DR-SR7 point 5): engine langgraph, killed mid write with the checkpoint's file cut short, ${endingName(ending)}: each device effect once`, () => {
    chaosCase(runs.of("langgraph"), ending, { at: "mid-write", variant: "cut", file: "cp" });
  });
}

// The other two pairings, where a cut costs most: after the replay, and at the Author's ask.
for (const ending of STAGE_ENDINGS.filter((one) => one.after === "replay" || (one.after === "author" && one.outcome === "paused"))) {
  test(`SR61 (AC-SR7.7, DR-SR7 point 5): engine langgraph, killed mid write with the pending writes' file cut short, ${endingName(ending)}: each device effect once`, () => {
    chaosCase(runs.of("langgraph"), ending, { at: "mid-write", variant: "cut", file: "w" });
  });
  test(`SR61 (AC-SR7.7, DR-SR7 point 5): engine langgraph, killed mid write with the temporary file of the checkpoint left, ${endingName(ending)}: each device effect once`, () => {
    chaosCase(runs.of("langgraph"), ending, { at: "mid-write", variant: "temporary", file: "cp" });
  });
}
