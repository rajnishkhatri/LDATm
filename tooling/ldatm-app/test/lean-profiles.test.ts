import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { PROFILES_FILE, isLoopbackHost, loadProfiles, parseProfiles, type Profile } from "../src/adapters/lean/profiles.js";
import {
  DEVICE_WORDS,
  LEAN_ADAPTER_MAX_LINES,
  LEAN_ATTEMPT_TIMEOUT_MS,
  LEAN_ATTEMPTS,
  LEAN_MAX_OUTPUT_TOKENS,
  LEAN_MAX_RESPONSE_BYTES,
  LEAN_RETRY_AFTER_MAX_MS,
  LOOP_NAMES,
} from "../src/wire/limits.js";

// LL23 (spec ldatm-author-lean-loop, AC-LL1.2, AC-LL3.3, DR-LL2, DR-LL7). Every row here is made up: the hosts end in
// `.invalid`, which no network resolves, and no address is called. The table the repository ships holds no row.

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");

/** A made-up row for a host off this machine that passes every rule. */
const REMOTE = {
  name: "made-up-remote",
  model: "made-up-wire-id",
  base_url: "https://endpoint.invalid/v1",
  key_env: "MADE_UP_KEY",
  usd_per_mtok_in: 1.5,
  usd_per_mtok_out: 6,
  max_output_tokens: 2048,
  one_call_per_reply: true,
  data_terms_accepted: "2026-12-20",
  device_runs: false,
};
/** A made-up row for a loopback host: it needs no key variable and no date. */
const LOCAL = { name: "made-up-local", model: "made-up-local-id", base_url: "http://localhost:8080/v1", usd_per_mtok_in: 0, usd_per_mtok_out: 0 };

const table = (...rows: unknown[]): string => JSON.stringify({ schema: 1, profiles: rows });
const without = (row: Record<string, unknown>, key: string): Record<string, unknown> => Object.fromEntries(Object.entries(row).filter(([name]) => name !== key));

/** The refusal of a table that holds `REMOTE` first and then one bad row. */
function refusal(bad: unknown): { row?: number; field?: string; problem: string } {
  const out = parseProfiles(table(REMOTE, bad));
  assert.equal(out.ok, false, JSON.stringify(bad));
  assert.ok(!out.ok);
  return out;
}

test("LL23 DR-LL7: the lean loop's numbers are the ones the owner accepted, and the list of loops has not changed yet", () => {
  assert.equal(LEAN_ATTEMPTS, 3);
  assert.equal(LEAN_ATTEMPT_TIMEOUT_MS, 120_000);
  assert.equal(LEAN_RETRY_AFTER_MAX_MS, 60_000);
  assert.equal(LEAN_MAX_RESPONSE_BYTES, 4_194_304);
  assert.equal(LEAN_MAX_OUTPUT_TOKENS, 4_096);
  // 700 was accepted first. The owner raised it on 2026-12-20: "Raise it to 900 (Recommended)".
  assert.equal(LEAN_ADAPTER_MAX_LINES, 900);
  // The words FF-30.6 looks for: both platforms, their devices and their drivers, each once, in lower case.
  for (const word of ["ios", "android", "simulator", "emulator", "appium"]) assert.ok(DEVICE_WORDS.includes(word), word);
  assert.equal(new Set(DEVICE_WORDS).size, DEVICE_WORDS.length);
  assert.ok(DEVICE_WORDS.every((word) => /^[a-z0-9]+$/.test(word)));
  // `device` itself is not a word of the list: a profile row's `device_runs` field is the spec's own name.
  assert.equal(DEVICE_WORDS.includes("device"), false);
  // LL51 added `lean` to the list of loops, in wave 5, with the composition root's branch. The first is still the default.
  assert.deepEqual(LOOP_NAMES, ["claude-sdk", "scripted", "lean"]);
});

test("LL23 DR-LL2: the table the repository ships is the accepted text, character for character, and reads as zero rows", () => {
  const file = path.join(REPO, PROFILES_FILE);
  assert.equal(PROFILES_FILE, ".ldatm/model-profiles.json");
  assert.equal(fs.readFileSync(file, "utf8"), '{"schema": 1, "profiles": []}\n');
  assert.deepEqual(loadProfiles(file), { ok: true, profiles: [] });
});

test("LL23 DR-LL2: a full row for a host off this machine and a short row for a loopback host both read, as written", () => {
  const out = parseProfiles(table(REMOTE, LOCAL));
  assert.deepEqual(out, { ok: true, profiles: [REMOTE, LOCAL] });
  assert.ok(out.ok);
  const first: Profile | undefined = out.profiles[0];
  assert.equal(first?.key_env, "MADE_UP_KEY");
  // The three loopback hosts, with http and with no key variable.
  for (const host of ["localhost", "127.0.0.1", "[::1]"]) {
    assert.equal(parseProfiles(table({ ...LOCAL, base_url: `http://${host}:1234/v1` })).ok, true, host);
    assert.equal(isLoopbackHost(host), true, host);
  }
  for (const host of ["endpoint.invalid", "localhost.invalid", "127.0.0.2", "0.0.0.0", ""]) assert.equal(isLoopbackHost(host), false, host);
});

test("LL23 AC-LL1.2: a bad example of each rule of DR-LL2 is refused with its row and its field named, and one bad row refuses the whole table", () => {
  const cases: Array<[string, unknown, string]> = [
    // A missing field, one for each field a row must have.
    ["no name", without(REMOTE, "name"), "name"],
    ["no model", without(REMOTE, "model"), "model"],
    ["no base_url", without(REMOTE, "base_url"), "base_url"],
    ["no input price", without(REMOTE, "usd_per_mtok_in"), "usd_per_mtok_in"],
    ["no output price", without(REMOTE, "usd_per_mtok_out"), "usd_per_mtok_out"],
    // A field too many.
    ["a field outside the list", { ...REMOTE, name: "other", temperature: 0 }, "temperature"],
    // The address (AC-LL3.3).
    ["http to a host that isn't loopback", { ...REMOTE, name: "other", base_url: "http://endpoint.invalid/v1" }, "base_url"],
    ["a query in the address", { ...REMOTE, name: "other", base_url: "https://endpoint.invalid/v1?version=2" }, "base_url"],
    ["an empty query in the address", { ...REMOTE, name: "other", base_url: "https://endpoint.invalid/v1?" }, "base_url"],
    ["a fragment in the address", { ...REMOTE, name: "other", base_url: "https://endpoint.invalid/v1#top" }, "base_url"],
    ["a user name in the address", { ...REMOTE, name: "other", base_url: "https://someone@endpoint.invalid/v1" }, "base_url"],
    ["a password in the address", { ...REMOTE, name: "other", base_url: "https://someone:word@endpoint.invalid/v1" }, "base_url"],
    ["another scheme", { ...REMOTE, name: "other", base_url: "file:///tmp/endpoint" }, "base_url"],
    ["not an address", { ...REMOTE, name: "other", base_url: "endpoint.invalid/v1" }, "base_url"],
    // The name.
    ["a duplicate name", { ...LOCAL, name: REMOTE.name }, "name"],
    ["the name replay", { ...LOCAL, name: "replay" }, "name"],
    ["the name scripted", { ...LOCAL, name: "scripted" }, "name"],
    ["an empty name", { ...LOCAL, name: "" }, "name"],
    // The prices.
    ["a negative price", { ...REMOTE, name: "other", usd_per_mtok_in: -1 }, "usd_per_mtok_in"],
    ["a negative output price", { ...REMOTE, name: "other", usd_per_mtok_out: -0.01 }, "usd_per_mtok_out"],
    ["a price as text", { ...REMOTE, name: "other", usd_per_mtok_out: "6" }, "usd_per_mtok_out"],
    // The key variable.
    ["a non-loopback row with no key variable", without({ ...REMOTE, name: "other" }, "key_env"), "key_env"],
    ["a key variable in lower case", { ...REMOTE, name: "other", key_env: "made_up_key" }, "key_env"],
    ["a key variable that holds a value's shape", { ...REMOTE, name: "other", key_env: "MADE-UP KEY" }, "key_env"],
    // The optional fields, when present.
    ["an output limit of zero", { ...REMOTE, name: "other", max_output_tokens: 0 }, "max_output_tokens"],
    ["an output limit that isn't whole", { ...REMOTE, name: "other", max_output_tokens: 10.5 }, "max_output_tokens"],
    ["a one-call flag that isn't true or false", { ...REMOTE, name: "other", one_call_per_reply: "yes" }, "one_call_per_reply"],
    ["a date that isn't an ISO date", { ...REMOTE, name: "other", data_terms_accepted: "20 December 2026" }, "data_terms_accepted"],
    ["a date that isn't a day", { ...REMOTE, name: "other", data_terms_accepted: "2026-02-30" }, "data_terms_accepted"],
    ["a device flag that isn't true or false", { ...REMOTE, name: "other", device_runs: 1 }, "device_runs"],
  ];
  for (const [label, bad, field] of cases) {
    const out = refusal(bad);
    assert.equal(out.row, 1, label);
    assert.equal(out.field, field, label);
    assert.ok(out.problem.startsWith(`profiles[1].${field}: `), `${label}: ${out.problem}`);
  }
  // A row that isn't an object is named by its place.
  assert.deepEqual(refusal("made-up-remote"), { ok: false, row: 1, problem: "profiles[1]: a row is a JSON object" });
  // The first bad row is the one named, also when it is the first of the table.
  const first = parseProfiles(table({ ...REMOTE, usd_per_mtok_in: -1 }, LOCAL));
  assert.ok(!first.ok);
  assert.equal(first.row, 0);
});

test("LLR16 AC-LL3.3: an address with a space, a line break or a control character at either end is refused, since the request's path is built from the text as written", () => {
  // The review's case: `URL` drops such characters at the ends before it reads the text, so the address passed, and the
  // client then joined the text as written with `/chat/completions`: the request went to `/v1%20/chat/completions`.
  for (const bad of ["https://endpoint.invalid/v1 ", " https://endpoint.invalid/v1", "https://endpoint.invalid/v1\n", "\thttps://endpoint.invalid/v1", "https://endpoint.invalid/v1/ ", "https://endpoint.invalid/v1\u0001", "http://localhost:8080/v1 "]) {
    assert.equal(URL.canParse(bad), true, "the address parses, which is all the check asked before");
    const row = bad.includes("localhost") ? { ...LOCAL, base_url: bad } : { ...REMOTE, name: "other", base_url: bad };
    assert.deepEqual(refusal(row), { ok: false, row: 1, field: "base_url", problem: "profiles[1].base_url: an address has no space, line break or control character before or after it" }, JSON.stringify(bad));
  }
  // The same addresses with nothing around them read, a closing slash included.
  for (const good of ["https://endpoint.invalid/v1", "https://endpoint.invalid/v1/", "http://localhost:8080/v1"]) {
    const row = good.includes("localhost") ? { ...LOCAL, base_url: good } : { ...REMOTE, base_url: good };
    assert.equal(parseProfiles(table(row)).ok, true, good);
  }
});

test("LL23 AC-LL1.2: a table that can't be read, isn't JSON, or isn't schema 1 is refused", () => {
  assert.deepEqual(parseProfiles("{"), { ok: false, problem: "the table is not JSON" });
  assert.deepEqual(parseProfiles("[]"), { ok: false, problem: "the table is a JSON object with schema 1 and a profiles list" });
  assert.deepEqual(parseProfiles(JSON.stringify({ schema: 2, profiles: [] })), { ok: false, field: "schema", problem: "schema: the table is schema 1" });
  assert.deepEqual(parseProfiles(JSON.stringify({ profiles: [] })), { ok: false, field: "schema", problem: "schema: the table is schema 1" });
  assert.deepEqual(parseProfiles(JSON.stringify({ schema: 1 })), { ok: false, field: "profiles", problem: "profiles: the table holds a profiles list" });
  assert.deepEqual(parseProfiles(JSON.stringify({ schema: 1, profiles: {} })), { ok: false, field: "profiles", problem: "profiles: the table holds a profiles list" });
  assert.deepEqual(parseProfiles(JSON.stringify({ schema: 1, profiles: [], default: "x" })), { ok: false, field: "default", problem: "default: the table has no such field" });

  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ldatm-profiles-"));
  try {
    const missing = loadProfiles(path.join(dir, "none.json"));
    assert.ok(!missing.ok);
    assert.equal(missing.problem, "the table can't be read");
    const file = path.join(dir, "model-profiles.json");
    fs.writeFileSync(file, table(LOCAL));
    assert.deepEqual(loadProfiles(file), { ok: true, profiles: [LOCAL] });
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("LL23 AC-LL2.11: a refusal names the row and the field and never holds a value of the row", () => {
  const marker = "MARKER-not-a-real-value-7f3a";
  for (const bad of [
    { ...REMOTE, name: "other", base_url: `https://someone:${marker}@endpoint.invalid/v1` },
    { ...REMOTE, name: "other", base_url: `https://endpoint.invalid/v1?key=${marker}` },
    { ...REMOTE, name: "other", key_env: marker },
    { ...REMOTE, name: "other", [marker]: 1 },
  ]) {
    const out = refusal(bad);
    // A field's own name is the one thing of the row a refusal repeats, so a made-up field is named and nothing else is.
    assert.equal(out.problem.replace(`profiles[1].${marker}: `, "").includes(marker), false, out.problem);
  }
});
