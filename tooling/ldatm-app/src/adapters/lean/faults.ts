import type { FaultClass } from "../../ports/author-loop.js";
import { LEAN_RETRY_AFTER_MAX_MS } from "../../wire/limits.js";

/**
 * DR-LL1 (spec ldatm-author-lean-loop, AC-LL2.1 to AC-LL2.8, AC-LL2.11): from an endpoint's answer to a fault class,
 * whether the call is tried again, and the reason line. The reason holds fixed words, the HTTP status and a short
 * error code, and never the endpoint's message, a body, a header or an address.
 */

export type Fault = { class: FaultClass; reason: string };

/** A JSON object, not a list and not null. The folder's one copy. */
export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** What one reply says it used. */
export type Tokens = { input: number; output: number };

/**
 * What one attempt at a model call came to, when it gave no reply the loop may use. A refusal and a cut reply are
 * replies that came (AC-LL4.10): `reply` holds the token counts, when they are usable, so the loop counts the turn.
 */
export type Answer =
  | { kind: "status"; status: number; code?: string; retryAfter?: string | null }
  | { kind: "refusal" | "output_cut"; reply?: { usage?: Tokens } }
  | { kind: "network" | "timeout" | "bad_response" | "replay_exhausted" };

/** The error codes that mean "no credit left" in the OpenAI error shape. Data: it can grow when a provider is named. */
export const QUOTA_CODES: readonly string[] = ["insufficient_quota", "billing_hard_limit_reached", "billing_not_active"];

/** AC-LL2.11: the only shape of error code a reason line may hold. A reply's finish reason is held to it too (AC-LL7.2). */
export const CODE = /^[A-Za-z0-9_.-]{1,64}$/;

/** The shortest run of the key's characters that counts as the key. A key no longer than this counts only whole. */
const KEY_PIECE = 8;

/**
 * AC-LL3.1: whether anything an endpoint sent holds the key, whole or as a run of `KEY_PIECE` of its characters. The
 * endpoint was sent the key, so its answer is searched before any of it is handed on. Every text and number in the
 * value is searched, a field's name too, and what a text holds when it is itself JSON, as a tool call's arguments are.
 * The search keeps its own list, so a body nested deeply can't end it with a stack overflow.
 */
export function holdsKey(value: unknown, key: string | undefined): boolean {
  if (key === undefined || key === "") return false;
  const pieces = Array.from({ length: Math.max(1, key.length - KEY_PIECE + 1) }, (_, at) => key.slice(at, at + KEY_PIECE));
  const left: unknown[] = [value];
  while (left.length > 0) {
    const item = left.pop();
    if (Array.isArray(item)) for (const inner of item) left.push(inner);
    else if (isRecord(item)) for (const [name, inner] of Object.entries(item)) left.push(name, inner);
    if (typeof item !== "string" && typeof item !== "number") continue;
    const text = String(item);
    if (pieces.some((piece) => text.includes(piece))) return true;
    try {
      const inner: unknown = JSON.parse(text);
      // Only a list or an object is searched again: each is shorter than the text it came from, so this ends.
      if (typeof inner === "object" && inner !== null) left.push(inner);
    } catch {
      // Not JSON: the text was searched as it is.
    }
  }
  return false;
}

/** The table's status rows; the first that matches decides. On a row that retries, `class` is the fault when the attempts run out. */
const STATUS_ROWS: ReadonlyArray<{ when: (status: number, code?: string) => boolean; class: FaultClass; retry: boolean }> = [
  { when: (status) => status === 401 || status === 403, class: "auth", retry: false },
  { when: (status) => status === 402, class: "usage_limit", retry: false },
  { when: (status, code) => status === 429 && code !== undefined && QUOTA_CODES.includes(code), class: "usage_limit", retry: false },
  { when: (status) => status === 429, class: "usage_limit", retry: true },
  { when: (status) => status === 408 || status >= 500, class: "retries_exhausted", retry: true },
];

/** The rows with no status. Each one's reason line is its own name. */
const FIXED_ROWS: Record<Exclude<Answer["kind"], "status">, { class: FaultClass; retry: boolean }> = {
  network: { class: "retries_exhausted", retry: true },
  timeout: { class: "retries_exhausted", retry: true },
  bad_response: { class: "other", retry: false },
  refusal: { class: "refusal", retry: false },
  output_cut: { class: "other", retry: false },
  // AC-LL9.1. Not a row of DR-LL1: only the replay stand-in gives it.
  replay_exhausted: { class: "other", retry: false },
};

/** The fault an answer is, and whether the client tries the call again. Any other 4xx, and a status no row names, is `other`. */
export function classify(answer: Answer): Fault & { retry: boolean } {
  if (answer.kind !== "status") return { ...FIXED_ROWS[answer.kind], reason: answer.kind };
  // AC-LL2.8: a redirect is not followed. Its line is one fixed word: no status, and nothing of where it points.
  if (answer.status >= 300 && answer.status < 400) return { class: "other", retry: false, reason: "redirect" };
  const code = answer.code !== undefined && CODE.test(answer.code) ? answer.code : undefined;
  const row = STATUS_ROWS.find((item) => item.when(answer.status, code)) ?? { class: "other" as const, retry: false };
  return { class: row.class, retry: row.retry, reason: `http_${answer.status}${code !== undefined ? ` ${code}` : ""}` };
}

/** The error code of a parsed error body (DR-LL3): `error.code`, or `error.type`, whichever first has the shape a reason line may hold. */
export function errorCode(body: unknown): string | undefined {
  const error = isRecord(body) ? body.error : undefined;
  if (!isRecord(error)) return undefined;
  return [error.code, error.type].find((value): value is string => typeof value === "string" && CODE.test(value));
}

/**
 * AC-LL2.3: how long a `Retry-After` header asks the client to wait, in milliseconds: seconds, or a date. Never longer
 * than `LEAN_RETRY_AFTER_MAX_MS`, and 0 when there is no header or it can't be read. The segment's deadline is the client's to apply.
 */
export function retryWaitMs(header: string | null | undefined, now: number): number {
  const text = (header ?? "").trim();
  const asked = /^\d+(\.\d+)?$/.test(text) ? Number(text) * 1000 : Date.parse(text) - now;
  return Number.isFinite(asked) && asked > 0 ? Math.min(asked, LEAN_RETRY_AFTER_MAX_MS) : 0;
}

/** AC-LL9.1: what a stand-in for `fetch` throws when it has no reply left. The client ends the call there, with no retry. */
export class ReplayExhausted extends Error {
  override readonly name = "ReplayExhausted";
}
