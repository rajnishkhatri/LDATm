import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { APP_LABEL } from "../../meta.js";

/**
 * What a Claude segment that starts from a pause needs (spec ldatm-author-claude-adapter, AC-CA3.4, AC-CA3.5, AC-CA3.9,
 * DR-CA3; plan §2.1): the recall and read prompts, copied from `runner.ts` in wave 3 (task CA31), the token's opaque part,
 * and how a pause's `session_id` is read. `runner.ts`'s copies go in wave 4 (CA45).
 */

/** A tool_use id as the API writes it, e.g. `toolu_01AbC…`: letters, digits, `_` and `-` only. */
export const TOOL_USE_ID = /^[A-Za-z0-9_-]{1,128}$/;

const RECALL_SLOT = "{{tool_use_id}}";

/**
 * An SDK session id as the opaque part holds it. The SDK's are UUIDs; the tests' are `sess-1`. Letters, digits, `_` and
 * `-`, starting with a letter or a digit, as `transcript-spend.ts` accepts one for a file name.
 */
const SESSION_ID = /^[A-Za-z0-9][A-Za-z0-9_-]{0,255}$/;

/** The token's opaque part (plan §3.1): the SDK's session id, nothing else. */
export function writeOpaque(sessionId: string): string {
  return sessionId;
}

/** The session id in a token's opaque part, or null when the adapter can't read it (AC-CA3.4): no query is then made. */
export function readOpaque(opaque: string): string | null {
  return SESSION_ID.test(opaque) ? opaque : null;
}

/**
 * DR-CA3: a pause's `session_id` that starts with `<label>:`, for a label the composition root can build, is that loop's,
 * and the rest is its opaque part. One that starts with none of them is the Claude loop's, written before this step, and
 * its whole value is the opaque part. Null for an empty value. Pure: no pause file is read or rewritten.
 */
export function readPauseSession(value: string, labels: readonly string[]): { label: string; opaque: string } | null {
  if (value === "") return null;
  // The longest label first, so a label that begins another can't take its pauses.
  const known = [...labels].sort((a, b) => b.length - a.length).find((label) => value.startsWith(`${label}:`));
  return known === undefined ? { label: APP_LABEL, opaque: value } : { label: known, opaque: value.slice(known.length + 1) };
}

/**
 * The arm C resume prompt (owner-approved policy, 2026-12-09). The paused call was skipped, not replayed
 * (`SKIP_DEFERRED_ON_RESUME`), so this asks for it again by id without quoting its input: the gate allows the
 * new call only when its input matches the bound answer, and a changed input defers again and re-pauses.
 * The IB35 skip-switch PoC passed 5 of 5 live runs with this text. The text is model-facing, so it lives in
 * `prompts/resume-recall.md`, which the eval binding's version files hash (owner, 2026-12-09).
 */
export function recallPrompt(toolUseId: string): string {
  return fillRecall(fs.readFileSync(promptFile("resume-recall.md"), "utf8"), toolUseId);
}

/** The template with its one slot filled. The id goes in literally (no replacement patterns). */
export function fillRecall(template: string, toolUseId: string): string {
  return fillSlot(template, toolUseId, "resume-recall.md");
}

/**
 * The read segment's prompt (free-text spec AC-FA5.3, AC-FA8.3; owner-approved policy row "Paused exit and
 * --resume", 2026-12-12). It is a fixed file with one slot, the paused call's id. It tells the agent to call
 * `ask` again with the same input and then `read_answer`, and it holds the reading rules. It never holds an
 * answer text: that reaches the agent as the `ask` tool's result (plan section 1, choice 5). The text is
 * model-facing, so it lives in `prompts/resume-read.md`, beside the recall prompt.
 */
export function readPrompt(toolUseId: string): string {
  return fillRead(fs.readFileSync(promptFile("resume-read.md"), "utf8"), toolUseId);
}

/** The read template with its one slot filled, as `fillRecall` fills the recall template. */
export function fillRead(template: string, toolUseId: string): string {
  return fillSlot(template, toolUseId, "resume-read.md");
}

function fillSlot(template: string, toolUseId: string, file: string): string {
  const parts = template.trimEnd().split(RECALL_SLOT);
  if (parts.length !== 2) throw new Error(`prompts/${file} must hold ${RECALL_SLOT} exactly once`);
  return parts.join(toolUseId);
}

/** The app's `prompts/` folder, from `dist/src/adapters/claude-sdk/` or `src/adapters/claude-sdk/`. */
function promptFile(name: string): string {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../../prompts", name);
}
