import assert from "node:assert/strict";
import test, { after } from "node:test";

import { chaosRuns } from "./support/chaos.js";
import { PAUSES, checkpointCases } from "./support/chaos-checkpoint-cases.js";

// Spec ldatm-stage-runner, AC-SR4.2, AC-SR4.3 and AC-SR4.8; ADR 0031 FF-31.6 (task SR62): the checkpoint deleted,
// damaged and stale at the Author's ask. The intake's approval, and what a case holds, are in
// `runner-chaos-checkpoint.test.ts` and `test/support/chaos-checkpoint-cases.ts`.

const runs = chaosRuns();
after(() => runs.dispose());

const ASK = PAUSES[1];
assert.ok(ASK !== undefined && ASK.at === "asked");
checkpointCases(() => runs.of("langgraph"), ASK, test);
