/**
 * The API's own error text, next to the SDK's error code.
 *
 * An assistant message carries `error`, one of a fixed set of codes (mirror:typescript.md, `SDKAssistantMessage`).
 * A code can say little: on 2026-12-15 a 400 for a reached usage limit came as `unknown`. Claude Code wrote the
 * API's message as the text of that same assistant message ("API Error: 400 You have reached your specified API
 * usage limits. …"). The mirror does not document that text, so it is kept as a hint beside the code, never in
 * place of it.
 */

export const API_ERROR_TEXT_CHARS = 300;

/** The text blocks of an assistant message's content, on one line and cut short; undefined when there are none. */
export function apiErrorText(content: unknown): string | undefined {
  if (!Array.isArray(content)) return undefined;
  const text = content
    .map((block) => (block !== null && typeof block === "object" && (block as { type?: unknown }).type === "text" ? (block as { text?: unknown }).text : undefined))
    .filter((part): part is string => typeof part === "string")
    .join(" ")
    .replace(/\s+/g, " ")
    .trim();
  if (text === "") return undefined;
  return text.length > API_ERROR_TEXT_CHARS ? `${text.slice(0, API_ERROR_TEXT_CHARS - 1)}…` : text;
}

/** "code: text", or the code alone; undefined when the result named no API error. */
export function apiErrorLine(event: { api_error?: string; api_error_text?: string }): string | undefined {
  if (event.api_error === undefined) return undefined;
  return event.api_error_text === undefined ? event.api_error : `${event.api_error}: ${event.api_error_text}`;
}

/**
 * What crosses the port when a model call fails (spec §2): the vendor's code stays in the adapter. `refusal` is a
 * stop reason, not an API error, and `retries_exhausted` belongs to an adapter that retries; neither comes from here.
 */
export type ApiFaultClass = "usage_limit" | "auth" | "other";

/** The SDK's documented codes (mirror:typescript.md, `SDKAssistantMessageError`, retrieved 2026-12-09), by class. */
const AUTH_CODES: ReadonlySet<string> = new Set(["authentication_failed", "oauth_org_not_allowed", "account_on_hold", "cloud_credential_error"]);
const USAGE_LIMIT_CODES: ReadonlySet<string> = new Set(["billing_error", "rate_limit"]);

/** The one text seen on 2026-12-15 under the code `unknown`. The mirror doesn't document it, so it is matched whole. */
export const USAGE_LIMIT_PHRASE = "reached your specified API usage limits";

/**
 * DR-AP1 (AC-AP2.3): a pure function of the SDK's error code and the API's text. The code decides first; the text is
 * read only when the code is `unknown`, and only for the one phrase. Everything else is `other` and ends as today.
 */
export function classifyApiError(code: string | undefined, text: string | undefined): ApiFaultClass {
  if (code === undefined) return "other";
  if (AUTH_CODES.has(code)) return "auth";
  if (USAGE_LIMIT_CODES.has(code)) return "usage_limit";
  if (code === "unknown" && text !== undefined && text.includes(USAGE_LIMIT_PHRASE)) return "usage_limit";
  return "other";
}
