import assert from "node:assert/strict";
import test from "node:test";

import { terminalReason } from "../src/terminal.js";

test("the three terminal shapes", () => {
  assert.equal(terminalReason("observe", 4, "resolve_studio: blind control\n", null), "resolve_studio:");
  assert.equal(terminalReason("act", 3, "", "no_progress: breaker opened"), "no_progress:");
  assert.equal(
    terminalReason("stamp", 2, `${JSON.stringify({ reason: "login_profile_miss: steps", result: "refused" })}\n`, null),
    "login_profile_miss:",
  );
});

test("prose_changed and start_record_unavailable end the run (AC-AS12.1, AC-AS12.2)", () => {
  assert.equal(
    terminalReason("finalize", 2, `${JSON.stringify({ reason: "prose_changed", result: "refused" })}\n`, null),
    "prose_changed:",
  );
  assert.equal(
    terminalReason("observe", 2, `${JSON.stringify({ failure_reason: "start_record_unavailable" })}\n`, null),
    "start_record_unavailable:",
  );
});

test("four non-terminal results return null", () => {
  assert.equal(
    terminalReason("stamp", 2, JSON.stringify({ reason: "plan step without a committed act", result: "refused" }), null),
    null,
  );
  assert.equal(terminalReason("finalize", 0, "", null), null);
  assert.equal(terminalReason("observe", 4, "other stdout", null), null);
  assert.equal(terminalReason("act", 3, "", null), null);
});
