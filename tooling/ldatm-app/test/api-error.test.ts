import assert from "node:assert/strict";
import test from "node:test";

import { API_ERROR_TEXT_CHARS, apiErrorLine, apiErrorText } from "../src/api-error.js";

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
