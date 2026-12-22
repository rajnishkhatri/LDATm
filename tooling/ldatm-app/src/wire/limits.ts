/**
 * Every number and list a check uses, in one place (spec ldatm-author-port, AC-AP9.3). The contract table in the
 * helpers' folder holds the rest. This module imports nothing (ADR 0028, rule 5).
 */

/**
 * A model vendor's SDK or a provider's client (spec §2). Imported only under `src/adapters/` (ADR 0028, rule 4).
 * `zod` is a schema library and is not one.
 */
export const VENDOR_PACKAGES: readonly string[] = ["@anthropic-ai/claude-agent-sdk"];

/**
 * The app's five runtime packages, each pinned to an exact version (ADR 0028, rule 15; FF-28.6): ADR 0021's two, and
 * the three ADR 0031's rule 6 adds for the stage runner's default engine (spec ldatm-stage-runner, DR-SR9; FF-31.10).
 * The owner accepted the three and their versions on 2026-12-20 (the approval sheet's P1 to P3 and D1).
 */
export const RUNTIME_PACKAGES: readonly string[] = ["@anthropic-ai/claude-agent-sdk", "@langchain/core", "@langchain/langgraph", "@langchain/langgraph-checkpoint", "zod"];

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
export const LOOP_NAMES: readonly string[] = ["claude-sdk", "scripted", "lean"];

/** AC-AP5.9: a text in an events row longer than this is cut and marked as cut. */
export const ROW_TEXT_CHARS = 16_000;

/**
 * ADR 0029 FF-29.7: how long the stage waits for the contract checker. One check took 52 ms as its own process
 * (brainstorm §10.18); the limit is far above that, so only a hung checker meets it.
 */
export const CHECK_TIMEOUT_MS = 15_000;

/**
 * DR-LL7 (spec ldatm-author-lean-loop): the lean loop's numbers. First guesses, which the owner accepted on 2026-12-20
 * (`CQ-LL10`). The lean adapter reads them from here and holds no copy.
 */
/** Attempts for one model call (AC-LL2.3). */
export const LEAN_ATTEMPTS = 3;
/** One attempt ends after this long, or at the segment's deadline if that is sooner (AC-LL2.10). */
export const LEAN_ATTEMPT_TIMEOUT_MS = 120_000;
/** The longest wait an endpoint can ask for with `Retry-After` (AC-LL2.3). */
export const LEAN_RETRY_AFTER_MAX_MS = 60_000;
/** One reply's body. A larger one is a `bad_response` (AC-LL2.5). */
export const LEAN_MAX_RESPONSE_BYTES = 4_194_304;
/** One reply's output-token limit, when the profile row gives no number (AC-LL4.12). */
export const LEAN_MAX_OUTPUT_TOKENS = 4_096;
/**
 * The lean adapter's source, all files under `src/adapters/lean/` together (AC-LL11.4, FF-30.7). A tripwire, not a
 * target. 700 was accepted first (`CQ-LL10`); the owner raised it on 2026-12-20: "Raise it to 900 (Recommended)".
 */
export const LEAN_ADAPTER_MAX_LINES = 900;

/**
 * AC-LL11.1: the words FF-30.6 looks for under `src/adapters/lean/` outside a comment: the two platforms, their
 * devices and their device drivers, in lower case. `device` itself is not one: a profile row's `device_runs` field is
 * the spec's own name (DR-LL2).
 */
export const DEVICE_WORDS: readonly string[] = ["ios", "android", "iphone", "ipad", "simulator", "emulator", "appium", "xcuitest", "xcuielement", "uiautomator", "espresso", "webdriver", "simctl", "adb"];

/**
 * Spec ldatm-stage-runner, plan §3: how long the stage runner waits for one helper command, in milliseconds. A helper
 * past its cap is ended with its process group and the stage ends `helper_unavailable` (AC-SR5.1). The numbers are the
 * plan's proposals, checked against the helpers' own waits by task SR10. `provision` is AC-SR3.8's 600 seconds, which
 * the wait of the helper's own retry page counts against. `replayRun` is for each run of the authored script.
 * `reviewStatus` is the Author helper's `review-status` (AC-SR5.13), which may stamp, seal and write the views; it is
 * given the report's cap, since it does as much work on files and touches no device.
 */
export const HELPER_CAPS_MS = { preflight: 60_000, start: 10_000, provision: 600_000, reviewStatus: 120_000, replayRun: 900_000, report: 120_000 } as const;

/** AC-SR7.8: the most engine steps one advance may take. A step is one stage run. */
export const ENGINE_MAX_STEPS = 12;

/**
 * Spec ldatm-stage-runner, DR-SR5: the checkpoint's files, which only an engine that keeps a checkpoint writes
 * (AC-SR4). The folder inside the run folder; the most bytes one file may hold (AC-SR4.1); the state channels, a
 * closed list; and how the name of any other channel must start, which marks it as the engine's own bookkeeping.
 */
export const CHECKPOINT_FOLDER = "runner-checkpoint";
export const CHECKPOINT_FILE_BYTES = 16_384;
export const CHECKPOINT_STATE_CHANNELS: readonly string[] = ["run_id", "stage", "segment", "pause"];
export const CHECKPOINT_BOOKKEEPING_PREFIXES: readonly string[] = ["__", "branch:"];
/** DR-SR5: a run id a checkpoint may name. It is the checkpoint's thread (AC-SR4.7). */
export const RUN_ID_PATTERN = "^[A-Za-z0-9._-]{1,200}$";

/**
 * Spec ldatm-stage-runner, AC-SR12.1 and AC-SR12.3; plan §3: the engines `--engine` can name. The first is the one
 * that runs when the command names none (the owner's answers H2 and N1).
 */
export const ENGINE_NAMES = ["langgraph", "plain"] as const;

/**
 * Spec ldatm-stage-runner, DR-SR6. The runner lock, one file in the folder that holds the run folders, and the stop
 * request, one file in a run folder. The runner reads the stop request once in `STOP_POLL_MS` while a stage runs.
 */
export const RUNNER_LOCK_FILE = "runner.lock";
export const RUNNER_STOP_FILE = "runner-stop.json";
/** DR-SR6, AC-SR7.10: beside the lock while a helper the runner started runs, naming the helper's process group. */
export const RUNNER_HELPER_FILE = "runner-helper.json";
export const STOP_POLL_MS = 1_000;

/** AC-SR7.9: how often `--wait` reads the status of an open pause. */
export const WAIT_POLL_MS = 1_000;
