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
 * ADR 0028, rule 14: the files under `src/` that import a vendor package outside `src/adapters/`, dated
 * 2026-12-19, each with the track A step that ends it (spec §8.1). A file that stops importing one leaves this list.
 */
export const VENDOR_IMPORT_EXCEPTIONS: ReadonlyArray<{ file: string; since: string; endsWith: string }> = [
  { file: "runner.ts", since: "2026-12-19", endsWith: "track A: the driver of runner.ts merges into the driver over the port (spec §8.1, second step)" },
  { file: "options.ts", since: "2026-12-19", endsWith: "track A: the Claude SDK loop moves under src/adapters/claude-sdk/ and takes in options.ts (spec §8.1, first step)" },
  { file: "tools-sdk.ts", since: "2026-12-19", endsWith: "track A: the same move takes in tools-sdk.ts, with the eval binding updated in the same change (spec §8.1, fifth step)" },
  { file: "intake-agent.ts", since: "2026-12-19", endsWith: "track A: the same move takes in intake-agent.ts (spec §8.1, first step)" },
  { file: "defer-probe.ts", since: "2026-12-19", endsWith: "track A: the same move takes in defer-probe.ts (spec §8.1, first step)" },
];

/** The loops the composition root can build (ADR 0028, rule 6). The first is the default. */
export const LOOP_NAMES: readonly string[] = ["claude-sdk", "scripted"];

/** AC-AP5.9: a text in an events row longer than this is cut and marked as cut. */
export const ROW_TEXT_CHARS = 16_000;

/**
 * ADR 0029 FF-29.7: how long the stage waits for the contract checker. One check took 52 ms as its own process
 * (brainstorm §10.18); the limit is far above that, so only a hung checker meets it.
 */
export const CHECK_TIMEOUT_MS = 15_000;
