import fs from "node:fs";

import { isRecord } from "./faults.js";

/**
 * The profile table (spec ldatm-author-lean-loop, DR-LL2, AC-LL1.2, AC-LL3.3): what `--model` selects on the lean
 * loop, and where and how that model is called. The owner fills it; the repository ships it with no row. One bad row
 * refuses the whole table, and a refusal names the row and the field and never repeats a value.
 *
 * Checked here: what a row may hold. Checked by the composition root, for the one row a run selects: that its key
 * variable is set (AC-LL1.3), that it may run without a fixture (AC-LL1.4), and that a row for a host off this
 * machine carries the date its data terms were accepted (AC-LL1.5).
 */

/** From the repository's root. */
export const PROFILES_FILE = ".ldatm/model-profiles.json";

/** One row, with the table's own field names. */
export interface Profile {
  name: string; model: string; base_url: string; key_env?: string;
  usd_per_mtok_in: number; usd_per_mtok_out: number; max_output_tokens?: number;
  one_call_per_reply?: boolean; data_terms_accepted?: string; device_runs?: boolean;
}

export type ProfilesRead = { ok: true; profiles: Profile[] } | { ok: false; row?: number; field?: string; problem: string };

const LOOPBACK: readonly string[] = ["localhost", "127.0.0.1", "[::1]"];
/** Names a row may not take: the replayed run's model (`CQ-LL11`) and the scripted loop's. */
const RESERVED: readonly string[] = ["replay", "scripted"];
const KEY_ENV = /^[A-Z][A-Z0-9_]*$/;

type Row = Record<string, unknown>;

/** A host name as `URL` gives it, so the third one keeps its brackets. */
export function isLoopbackHost(host: string): boolean {
  return LOOPBACK.includes(host);
}

/** AC-LL3.3, or null when the address passes. */
function addressProblem(value: unknown): string | null {
  if (typeof value !== "string" || !URL.canParse(value)) return "an address is https, or http to a loopback host";
  // `URL` drops these at the ends before it reads the text, and the client builds the request's path from the text as written.
  if (/^[\s\u0000-\u001f]|[\s\u0000-\u001f]$/.test(value)) return "an address has no space, line break or control character before or after it";
  const url = new URL(value);
  if (url.protocol !== "https:" && !(url.protocol === "http:" && isLoopbackHost(url.hostname))) return "an address is https, or http to a loopback host";
  if (url.username !== "" || url.password !== "" || /[?#]/.test(value)) return "an address holds no user name, password, query or fragment";
  return null;
}

const onLoopback = (row: Row): boolean => typeof row.base_url === "string" && URL.canParse(row.base_url) && isLoopbackHost(new URL(row.base_url).hostname);
const price = (value: unknown): string | null => (typeof value === "number" && Number.isFinite(value) && value >= 0 ? null : "a number, 0 or more: US dollars per million tokens");
const flag = (value: unknown): string | null => (value === undefined || typeof value === "boolean" ? null : "true or false");

function isDay(value: unknown): boolean {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const at = Date.parse(`${value}T00:00:00Z`);
  return !Number.isNaN(at) && new Date(at).toISOString().startsWith(value);
}

/** DR-LL2, one check per field, in the order a refusal looks: what is wrong with the value, or null. A key outside this list refuses the row. */
const FIELDS: Record<string, (value: unknown, row: Row) => string | null> = {
  name: (value) => (typeof value === "string" && value !== "" && !RESERVED.includes(value) ? null : "a name that is not empty, replay or scripted"),
  model: (value) => (typeof value === "string" && value !== "" ? null : "the id sent to the endpoint"),
  base_url: addressProblem,
  key_env: (value, row) => {
    if (value === undefined) return onLoopback(row) ? null : "needed unless the host is a loopback host";
    return typeof value === "string" && KEY_ENV.test(value) ? null : "the name of an environment variable: capital letters, digits and _";
  },
  usd_per_mtok_in: price,
  usd_per_mtok_out: price,
  max_output_tokens: (value) => (value === undefined || (Number.isInteger(value) && (value as number) > 0) ? null : "a whole number above 0"),
  one_call_per_reply: flag,
  data_terms_accepted: (value) => (value === undefined || isDay(value) ? null : "an ISO date, year-month-day"),
  device_runs: flag,
};

const refuse = (field: string, problem: string, row?: number): ProfilesRead =>
  row === undefined ? { ok: false, field, problem: `${field}: ${problem}` } : { ok: false, row, field, problem: `profiles[${row}].${field}: ${problem}` };

/** The table's rows, or the first thing wrong with it. */
export function parseProfiles(text: string): ProfilesRead {
  let table: unknown;
  try {
    table = JSON.parse(text);
  } catch {
    return { ok: false, problem: "the table is not JSON" };
  }
  if (!isRecord(table)) return { ok: false, problem: "the table is a JSON object with schema 1 and a profiles list" };
  if (table.schema !== 1) return refuse("schema", "the table is schema 1");
  if (!Array.isArray(table.profiles)) return refuse("profiles", "the table holds a profiles list");
  const extra = Object.keys(table).find((key) => key !== "schema" && key !== "profiles");
  if (extra !== undefined) return refuse(extra, "the table has no such field");
  const names = new Set<string>();
  const profiles: Profile[] = [];
  for (const [at, row] of (table.profiles as unknown[]).entries()) {
    if (!isRecord(row)) return { ok: false, row: at, problem: `profiles[${at}]: a row is a JSON object` };
    const unknown = Object.keys(row).find((key) => !Object.hasOwn(FIELDS, key));
    if (unknown !== undefined) return refuse(unknown, "a row has no such field", at);
    for (const [field, check] of Object.entries(FIELDS)) {
      const problem = check(row[field], row);
      if (problem !== null) return refuse(field, problem, at);
    }
    if (names.has(row.name as string)) return refuse("name", "a name is in the table once", at);
    names.add(row.name as string);
    profiles.push(row as unknown as Profile);
  }
  return { ok: true, profiles };
}

/** Reads the table from a file. A file that can't be read refuses as a bad table does (AC-LL1.2). */
export function loadProfiles(file: string): ProfilesRead {
  let text: string;
  try {
    text = fs.readFileSync(file, "utf8");
  } catch {
    return { ok: false, problem: "the table can't be read" };
  }
  return parseProfiles(text);
}
