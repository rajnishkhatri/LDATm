import assert from "node:assert/strict";
import test from "node:test";

import { API_ERROR_TEXT_CHARS, apiErrorLine, apiErrorText, classifyApiError } from "../src/api-error.js";

test("2026-12-15: the API's error text is the message's text blocks on one line, cut short", () => {
  assert.equal(apiErrorText([{ type: "text", text: "API Error: 400\n  limit" }, { type: "tool_use", id: "x" }, { type: "text", text: "reached" }]), "API Error: 400 limit reached");
  assert.equal(apiErrorText([]), undefined);
  assert.equal(apiErrorText(undefined), undefined);
  assert.equal(apiErrorText("API Error"), undefined, "content that is not a list of blocks gives nothing");
  const long = apiErrorText([{ type: "text", text: "x".repeat(1000) }]);
  assert.equal(long?.length, API_ERROR_TEXT_CHARS);
  assert.ok(long?.endsWith("…"));
});

test("2026-12-15: the line is the code, then the text when there is one", () => {
  assert.equal(apiErrorLine({ api_error: "unknown", api_error_text: "API Error: 400 usage limits" }), "unknown: API Error: 400 usage limits");
  assert.equal(apiErrorLine({ api_error: "billing_error" }), "billing_error");
  assert.equal(apiErrorLine({ api_error_text: "orphan text" }), undefined, "no code, no line");
});

// AP20, DR-AP1: one case for each row of the table. The SDK's code decides; the text is read only under `unknown`.
test("DR-AP1: the four account codes are auth", () => {
  for (const code of ["authentication_failed", "oauth_org_not_allowed", "account_on_hold", "cloud_credential_error"]) {
    assert.equal(classifyApiError(code, undefined), "auth", code);
    assert.equal(classifyApiError(code, "You have reached your specified API usage limits."), "auth", `${code}: the code wins over the text`);
  }
});

test("DR-AP1: billing_error and rate_limit are a usage limit", () => {
  assert.equal(classifyApiError("billing_error", undefined), "usage_limit");
  assert.equal(classifyApiError("rate_limit", "API Error: 429"), "usage_limit");
});

test("DR-AP1: unknown with the one phrase is a usage limit", () => {
  assert.equal(classifyApiError("unknown", "API Error: 400 You have reached your specified API usage limits. You will regain access on 2027-01-01."), "usage_limit");
});

test("DR-AP1: every other code, and unknown with any other text, is other", () => {
  for (const code of ["invalid_request", "model_not_found", "server_error", "max_output_tokens", "overloaded", "verification_required", "a_code_not_yet_named"]) {
    assert.equal(classifyApiError(code, "You have reached your specified API usage limits."), "other", code);
  }
  assert.equal(classifyApiError("unknown", undefined), "other");
  assert.equal(classifyApiError("unknown", "API Error: 500 Internal server error"), "other");
  assert.equal(classifyApiError(undefined, "You have reached your specified API usage limits."), "other", "no code, no class");
});
