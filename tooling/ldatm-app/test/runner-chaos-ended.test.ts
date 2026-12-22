import test, { after } from "node:test";

import { chaosRuns } from "./support/chaos.js";
import { STAGE_ENDINGS, chaosCase, endingName } from "./support/chaos-cases.js";

// Spec ldatm-stage-runner, AC-SR7.7 and DR-SR7, points 2 and 3; ADR 0031 FF-31.6 and FF-31.11 (task SR61). The other
// points and what a case holds are said in `runner-chaos.test.ts` and `test/support/chaos-cases.ts`.
//
// Point 2: `stage_ended` is written and the engine's checkpoint is not. Point 3: the checkpoint is written and the
// next stage's entry check has not been asked for. The plain loop keeps no checkpoint, so for it the two are one
// point: the wrapped stage function has returned and nothing else has happened.

const runs = chaosRuns();
after(() => runs.dispose());

for (const ending of STAGE_ENDINGS) {
  test(`SR61 (AC-SR7.7, DR-SR7 points 2 and 3): engine plain, killed after stage_ended, ${endingName(ending)}: each device effect once`, () => {
    chaosCase(runs.of("plain"), ending, { at: "ended" });
  });
  test(`SR61 (AC-SR7.7, DR-SR7 point 2): engine langgraph, killed after stage_ended and before the checkpoint write, ${endingName(ending)}: each device effect once`, () => {
    chaosCase(runs.of("langgraph"), ending, { at: "before-write" });
  });
}

// Point 3 applies where a stage ended done: the checkpoint after its node is written, and the next thing is the
// route to the stage that follows. After a stage that paused, the write that follows the checkpoint is the
// interrupt's, which is point 4. After the report no stage follows, and the case holds that the kept checkpoint
// changes nothing of a run that is done.
for (const ending of STAGE_ENDINGS.filter((one) => one.outcome === "done")) {
  test(`SR61 (AC-SR7.7, DR-SR7 point 3): engine langgraph, killed after the checkpoint write and before the next stage's entry check, ${endingName(ending)}: each device effect once`, () => {
    chaosCase(runs.of("langgraph"), ending, { at: "after-checkpoint" });
  });
}
