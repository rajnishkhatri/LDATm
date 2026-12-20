import assert from "node:assert/strict";
import test from "node:test";

import { QUOTA_CODES, ReplayExhausted, classify, errorCode, retryWaitMs, type Answer } from "../src/adapters/lean/faults.js";
import { LEAN_RETRY_AFTER_MAX_MS } from "../src/wire/limits.js";

// LL24 (spec ldatm-author-lean-loop, AC-LL2.1 to AC-LL2.8, AC-LL2.11, DR-LL1): from an endpoint's answer to a fault
// class, whether the call is tried again, and the reason line. Pure functions: no request is made here.

const MARKER = "MARKER-not-a-real-value-7f3a";
const status = (code: number, error?: string): Answer => ({ kind: "status", status: code, ...(error !== undefined ? { code: error } : {}) });

test("LL24 DR-LL1: each row of the table gives its class, its retry decision and its reason line", () => {
  const quota = QUOTA_CODES[0];
  assert.ok(quota !== undefined);
  const rows: Array<[string, Answer, { class: string; retry: boolean; reason: string }]> = [
    // AC-LL2.1: a sign-in fault, never retried.
    ["401", status(401, "invalid_api_key"), { class: "auth", retry: false, reason: "http_401 invalid_api_key" }],
    ["403", status(403), { class: "auth", retry: false, reason: "http_403" }],
    // AC-LL2.2: out of quota, never retried.
    ["402", status(402, "payment_required"), { class: "usage_limit", retry: false, reason: "http_402 payment_required" }],
    ["429 with a code on the quota list", status(429, quota), { class: "usage_limit", retry: false, reason: `http_429 ${quota}` }],
    // AC-LL2.3: a passing fault is tried again. The class is what the fault is when the attempts run out.
    ["429, any other", status(429, "rate_limit_exceeded"), { class: "usage_limit", retry: true, reason: "http_429 rate_limit_exceeded" }],
    ["429 with no code", status(429), { class: "usage_limit", retry: true, reason: "http_429" }],
    ["408", status(408), { class: "retries_exhausted", retry: true, reason: "http_408" }],
    ["500", status(500, "server_error"), { class: "retries_exhausted", retry: true, reason: "http_500 server_error" }],
    ["503", status(503), { class: "retries_exhausted", retry: true, reason: "http_503" }],
    ["599", status(599), { class: "retries_exhausted", retry: true, reason: "http_599" }],
    ["a connection failure", { kind: "network" }, { class: "retries_exhausted", retry: true, reason: "network" }],
    ["an attempt's timeout", { kind: "timeout" }, { class: "retries_exhausted", retry: true, reason: "timeout" }],
    // AC-LL2.8: a redirect is not followed.
    ["a redirect", status(302, "moved"), { class: "other", retry: false, reason: "redirect" }],
    ["a 307", status(307), { class: "other", retry: false, reason: "redirect" }],
    // AC-LL2.4: any other 4xx.
    ["400", status(400, "context_length_exceeded"), { class: "other", retry: false, reason: "http_400 context_length_exceeded" }],
    ["404", status(404), { class: "other", retry: false, reason: "http_404" }],
    ["422", status(422, "invalid_request_error"), { class: "other", retry: false, reason: "http_422 invalid_request_error" }],
    // AC-LL2.5 to AC-LL2.7: a 2xx the client can't use.
    ["a bad reply", { kind: "bad_response" }, { class: "other", retry: false, reason: "bad_response" }],
    ["a refusal", { kind: "refusal" }, { class: "refusal", retry: false, reason: "refusal" }],
    ["an output cut", { kind: "output_cut" }, { class: "other", retry: false, reason: "output_cut" }],
    // AC-LL9.1: the replay stand-in has no reply left.
    ["a replay with no reply left", { kind: "replay_exhausted" }, { class: "other", retry: false, reason: "replay_exhausted" }],
  ];
  for (const [label, answer, expected] of rows) assert.deepEqual(classify(answer), expected, label);
  // A status no row names is never retried.
  assert.deepEqual(classify(status(199)), { class: "other", retry: false, reason: "http_199" });
  // A code on the quota list changes only a 429.
  assert.deepEqual(classify(status(500, quota)), { class: "retries_exhausted", retry: true, reason: `http_500 ${quota}` });
  assert.ok(QUOTA_CODES.includes("insufficient_quota"));
});

test("LL24 AC-LL2.11: a reason line holds fixed words, the status and a short code, and never the endpoint's message", () => {
  const body = {
    error: { message: `Incorrect key provided: ${MARKER}. Find yours at https://endpoint.invalid/keys?k=${MARKER}`, type: "invalid_request_error", param: MARKER, code: "invalid_api_key" },
    [MARKER]: MARKER,
  };
  const code = errorCode(body);
  assert.equal(code, "invalid_api_key");
  const reason = classify({ kind: "status", status: 401, ...(code !== undefined ? { code } : {}) }).reason;
  assert.equal(reason, "http_401 invalid_api_key");
  assert.equal(reason.includes(MARKER), false);

  // A code with a space, with 65 characters, or with any sign outside the pattern is left out; the type is read then.
  assert.equal(errorCode({ error: { code: "has space" } }), undefined);
  assert.equal(errorCode({ error: { code: "x".repeat(65) } }), undefined);
  assert.equal(errorCode({ error: { code: "x".repeat(64) } }), "x".repeat(64));
  assert.equal(errorCode({ error: { code: "" } }), undefined);
  assert.equal(errorCode({ error: { code: "line\nbreak" } }), undefined);
  assert.equal(errorCode({ error: { code: `see https://endpoint.invalid/?k=${MARKER}` } }), undefined);
  assert.equal(errorCode({ error: { code: `bad code ${MARKER}`, type: "invalid_request_error" } }), "invalid_request_error");
  assert.equal(errorCode({ error: { code: null, type: "server_error" } }), "server_error");
  assert.equal(errorCode({ error: { code: 429, type: "rate.limit-exceeded_v2" } }), "rate.limit-exceeded_v2");
  // A body that isn't the OpenAI error shape gives no code.
  for (const other of [undefined, null, "text", 7, [], {}, { error: "a message, not an object" }, { error: null }, { error: { message: "only a message" } }, { detail: MARKER }]) {
    assert.equal(errorCode(other), undefined, JSON.stringify(other));
  }
  // classify leaves out a code that fails the pattern, whoever hands it in.
  assert.equal(classify(status(400, `bad code ${MARKER}`)).reason, "http_400");
  assert.equal(classify(status(400, "x".repeat(65))).reason, "http_400");
  assert.equal(classify(status(429, "insufficient_quota and more")).retry, true, "a longer text is not a quota code");
});

test("LL24 AC-LL2.3: the wait an endpoint asks for is read as seconds or as a date, and is never longer than the cap", () => {
  const now = Date.parse("2026-12-20T10:00:00Z");
  assert.equal(retryWaitMs(null, now), 0);
  assert.equal(retryWaitMs(undefined, now), 0);
  assert.equal(retryWaitMs("2", now), 2_000);
  assert.equal(retryWaitMs("0", now), 0);
  assert.equal(retryWaitMs(" 15 ", now), 15_000);
  assert.equal(retryWaitMs("600", now), LEAN_RETRY_AFTER_MAX_MS);
  assert.equal(retryWaitMs("999999999999", now), LEAN_RETRY_AFTER_MAX_MS);
  assert.equal(retryWaitMs("Sun, 20 Dec 2026 10:00:30 GMT", now), 30_000);
  assert.equal(retryWaitMs("Sun, 20 Dec 2026 12:00:00 GMT", now), LEAN_RETRY_AFTER_MAX_MS);
  assert.equal(retryWaitMs("Sun, 20 Dec 2026 09:00:00 GMT", now), 0, "a date already past");
  for (const bad of ["", "soon", "-5", "1e9x", "NaN", "Infinity"]) assert.equal(retryWaitMs(bad, now), 0, bad);
});

test("LL24 AC-LL9.1: the error a stand-in for fetch throws when its replies run out is its own class", () => {
  const err = new ReplayExhausted();
  assert.ok(err instanceof Error);
  assert.equal(err.name, "ReplayExhausted");
  assert.equal(new Error("x") instanceof ReplayExhausted, false);
});
