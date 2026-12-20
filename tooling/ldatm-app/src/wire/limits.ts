/**
 * Every number and list a check uses, in one place (spec ldatm-author-port, AC-AP9.3). The contract table in the
 * helpers' folder holds the rest. This module imports nothing (ADR 0028, rule 5).
 */

/**
 * A model vendor's SDK or a provider's client (spec §2). Imported only under `src/adapters/` (ADR 0028, rule 4).
 * `zod` is a schema library and is not one.
 */
export const VENDOR_PACKAGES: readonly string[] = ["@anthropic-ai/claude-agent-sdk"];

/** ADR 0021's two runtime packages, each pinned to an exact version (ADR 0028, rule 15; FF-28.6). */
export const RUNTIME_PACKAGES: readonly string[] = ["@anthropic-ai/claude-agent-sdk", "zod"];

/**
 * ADR 0028, rule 14: the files under `src/` that import a vendor package outside `src/adapters/`. The five dated
 * 2026-12-19 exceptions ended with track A, step 1 (spec ldatm-author-claude-adapter, AC-CA2.1): `runner.ts` was
 * deleted (CA45) and the other four moved into `src/adapters/claude-sdk/` (CA50). The list stays empty.
 */
export const VENDOR_IMPORT_EXCEPTIONS: ReadonlyArray<{ file: string; since: string; endsWith: string }> = [];

/**
 * DR-CA2 (spec ldatm-author-claude-adapter): words that belong to a model vendor's SDK, which FF-28.11 looks for in
 * `src/stages/` and `src/ports/` outside comments. A word ending in `(` is a call of that name. `session_id` counts
 * when it is read or declared, not when it is the key of a record the app writes itself (`agent-session.json`).
 */
export const VENDOR_WORDS: readonly string[] = ["query(", "SDKMessage", "SDKResultMessage", "session_id", "tool_use_id", "deferred_tool_use", "mcp__", "CLAUDE_", "total_cost_usd"];

/**
 * DR-CA2: the one function that reads a helper's file whose fields carry vendor words (`pause-state.json`'s
 * `session_id` and `deferred_tool_use`) and hands them on under names of the driver's own.
 */
export const VENDOR_WORD_READERS: ReadonlyArray<{ file: string; fn: string }> = [{ file: "stages/drive.ts", fn: "prepareResume" }];

/** AC-CA1.3: the parity record, from the app's folder. Written only with LDATM_PARITY=record, on the owner's yes. */
export const PARITY_FILE = "test/fixtures/claude-parity.json";

/** The loops the composition root can build (ADR 0028, rule 6). The first is the default. */
export const LOOP_NAMES: readonly string[] = ["claude-sdk", "scripted"];

/** AC-AP5.9: a text in an events row longer than this is cut and marked as cut. */
export const ROW_TEXT_CHARS = 16_000;

/**
 * ADR 0029 FF-29.7: how long the stage waits for the contract checker. One check took 52 ms as its own process
 * (brainstorm §10.18); the limit is far above that, so only a hung checker meets it.
 */
export const CHECK_TIMEOUT_MS = 15_000;
