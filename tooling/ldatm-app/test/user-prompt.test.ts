import assert from "node:assert/strict";
import test from "node:test";

import { userPrompt } from "../src/user-prompt.js";

test("the prompt names the run and holds the prose inside the test tags", () => {
  const text = userPrompt({ run_id: "run-1", credentials: { keys_present: [] } }, "Open the editor.\n\n");
  assert.ok(text.includes("Author the test for run-1."));
  assert.ok(text.includes("<test>\nOpen the editor.\n</test>\n"));
  assert.ok(text.includes("No login profile is set."));
  assert.ok(text.includes("No key names are listed, so do not use text_env."));
});

test("a set login profile and listed keys are named, but never the profile path", () => {
  const text = userPrompt(
    {
      run_id: "run-2",
      target: { login_profile: "/subjects/profiles/wp-admin.json" },
      credentials: { keys_present: ["WP_ADMIN_USER", "WP_ADMIN_PASS", 7, ""] },
    },
    "Sign in.",
  );
  assert.ok(text.includes("A login profile is set."));
  assert.ok(text.includes("Key names you may pass in text_env: WP_ADMIN_USER, WP_ADMIN_PASS."));
  assert.equal(text.includes("/subjects/profiles"), false);
});

test("a missing run id falls back to plain words", () => {
  assert.ok(userPrompt({}, "x").startsWith("Author the test for this run."));
});
