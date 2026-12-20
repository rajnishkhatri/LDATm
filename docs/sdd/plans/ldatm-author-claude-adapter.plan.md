---
type: plan
title: 'Plan: track A, step 1 — the Claude loop behind the port, in seven waves'
description: >-
  Architecture and file-level plan for the spec ldatm-author-claude-adapter
  (SPEC-OK 2026-12-20). A parity recorder is laid down against today's code
  first; then the port's draft changes; then the Claude adapter beside the
  runner; then one driver, with runner.ts deleted; then the files move into
  the adapter folder; then the run viewer reads the events file; then the
  close. It lists each new, changed, moved and deleted file, the shapes the
  spec leaves to the plan, the governance table, and the owner's seams.
  PLAN-OK 2026-12-20.
tags: [sdd, plan, mobile-test-automation, ldatm, author, agent-sdk, ports-and-adapters, track-a]
---

# Plan: track A, step 1 — the Claude loop behind the port

**Status:** **PLAN-OK — 2026-12-20, by the owner.** Asked "Do you accept the plan, including the two extra draft port changes?", the owner answered "Accept the plan". The two changes are `askState` and `ToolResult.helper` (§3.2), which bring the port's draft changes to six. Agent-drafted the same day from [the spec](../specs/ldatm-author-claude-adapter.spec.md), SPEC-OK 2026-12-20, and from the code on `main` at `0ed93bc`. [The task list](ldatm-author-claude-adapter.tasks.md) follows it.

**Sizes are estimates.** No line count here was measured, apart from the ones marked **[verified]**.

## 1. Design choices (least machinery that satisfies the criteria)

| Choice | What it buys | The simpler or other thing, and why not |
|---|---|---|
| **The tests change their entry point once, first.** Wave 1 adds `test/support/claude-run.ts` with `runAuthor`'s and `runAuthorEnded`'s signatures, over today's runner, and the test files call it. Wave 4 points it at the new composition | AC-CA1.2 is met by construction: no test file is edited again when the driver changes | Edit every test when the runner goes. The same edit, made at the riskiest moment |
| **Parity is recorded, not hand-written.** Wave 1 adds a recorder inside `claude-run.ts`. With `LDATM_PARITY=record` it writes, for each run a test makes, the files of AC-CA1.3, the helper calls in order, and the text each tool call handed the model, times removed, to `test/fixtures/claude-parity.json`. Without it, it compares | Every scenario of AC-CA1.1 is checked for files, not only the ones a test asserts. About 150 runs, at no hand cost | A hand-written expected file per scenario. Weeks of work, and it would copy today's output by hand anyway |
| **The record is keyed by the test file and the run's order in it**, and the files in §2.4 are append-only for new tests until the step closes | No test needs to pass its title, so no test changes beyond its entry point | Key by title, which `node:test` gives only to the test's own callback: every test would change |
| **The adapter is built beside the runner (wave 3), and the runner goes in wave 4** | Wave 3 proves the adapter through the conformance suite while today's path still runs. The parity check then compares two working paths | Build the adapter and delete the runner in one wave. A failure would have two causes |
| **The SDK-speaking parts of `runner.ts` are copied into the adapter in wave 3 and leave `runner.ts` with it in wave 4** | `runner.ts` never imports from `src/adapters/`, so FF-28.3 holds in every wave | Have `runner.ts` import from the adapter for one wave. FF-28.3 would need a transitional exception |
| **The files move last (wave 5)**, after nothing in `src/` but `cli.ts` and the adapter imports them | A move is then only a path change, and the eval binding's two lines change in one commit | Move first. Every later wave would work across the import rules |
| **The ask gate stays a `PreToolUse` hook in the adapter, and reads the ask's state through the dispatcher** (§3.2) | The SDK's own defer and resume, which today's pause relies on, are unchanged. `askDeferGate`'s signature and its tests are unchanged (AC-CA6.1). The helper is called as often as today | Decide the gate in the driver and let the tool handler pause. The SDK would never see a `defer`, so a resume couldn't skip the paused call |
| **The text a model reads from a tool stays built in `tools-sdk.ts`**, from the helper's raw result, which the dispatcher now hands back beside its own `text` (§3.2) | The model reads exactly today's words, refusal advice included, and the eval binding's prompt file still holds them | Build the text in the dispatcher for every loop. The words would leave `tools-sdk.ts`, the binding would need a new path, and the Claude model's input would change |
| **Model rows come from the SDK's assistant messages**, read where `loopEvents` reads them today | One place reads the stream | A second pass over the SDK's transcript after the segment. Late, and a file the adapter doesn't own |
| **The viewer reads the events file first, the transcript second**, and joins by call id and by part and turn (DR-CA4) | A run without a transcript shows today; a Claude run shows what it shows today | Widen the events rows to carry results and tokens. That reverses DR-AP5 and ADR 0027's choice to keep results out |

**New abstractions, and what each buys.** One seam type (the intake agent's), one dispatcher member (`askState`) and one field on the dispatcher's result (`helper`), all in `src/ports/`, while the port is a draft. The spec's §7 names the first. The other two are found by this plan (§3.2): the spec's §7 expected four draft changes, and this plan makes six. Nothing else is new: the adapter is the code that exists, moved.

## 2. Components and files

Paths are relative to `tooling/ldatm-app/` unless they start with `docs/`, `.sdd/` or `~`. **New** files don't exist today. **Moved** files keep their contents apart from import paths, unless the line says more.

### 2.1 `src/`

| File | Wave | What happens |
|---|---|---|
| `src/ports/author-loop.ts` | 2 | Changed: `usage.usdMissing?: true`; `logRef?: string` on `SegmentOutcome`; `open.callId?` and `open.callName?` on `ResumeToken` (§3.1). Wave 7: the DRAFT mark goes |
| `src/ports/tool-dispatcher.ts` | 2 | Changed: `askState(input, callId)`, the `AskReading` type, and `ToolResult.helper` with the `HelperResult` type (§3.2). Wave 7: the DRAFT mark goes |
| `src/ports/trace-sink.ts` | 7 | The DRAFT mark goes |
| `src/ports/intake-agent.ts` | 2 | **New.** The intake seam's type (§3.3) |
| `src/wire/limits.ts` | 2, 5 | Wave 2: `VENDOR_WORDS` (DR-CA2) and `PARITY_FILE`. Wave 5: `VENDOR_IMPORT_EXCEPTIONS` becomes `[]` |
| `src/stages/dispatcher.ts` | 2 | Changed: `askState`, which reads the ask once per call id and lets `call` reuse it (§3.2) |
| `src/stages/drive.ts` | 4 | Changed: takes in what the runner does and the driver doesn't (§3.4). About 250 lines more **[estimate]** |
| `src/stages/author.ts` | 4 | Changed only if the merged driver's `LoopRun` needs it. Expected: no change |
| `src/args.ts` | 4 | **New.** `parseAuthorArgs` and `AuthorArgs`, out of `runner.ts` |
| `src/exec.ts` | 4 | **New.** `defaultExecFile`, out of `runner.ts` |
| `src/prompts.ts` | 4 | **New.** `promptPath`, `userPrompt`'s caller and the prompt files' paths that the driver needs. The recall and read prompts go to the adapter |
| `src/cli.ts` | 4 | Changed: builds the Claude adapter, the intake seam and `drive()`. `legacyRun` goes |
| `src/runner.ts` | 4 | **Deleted** (1,134 lines **[verified]**) |
| `src/adapters/claude-sdk/legacy-run.ts` | 4 | **Deleted.** `claudeCard` moves to `card.ts` |
| `src/adapters/claude-sdk/loop.ts` | 3 | **New.** `claudeLoop(deps)`: `AuthorLoop` over `query()`, the three starts, DR-CA1, the time cap, the abort, model rows |
| `src/adapters/claude-sdk/stream.ts` | 3 | **New.** `liveQuery`, `loopEvents`, `sdkResult`, `LoopEvent`, `QueryFn`, `QueryInput`, `TimerFn`, copied from `runner.ts` in wave 3; `runner.ts`'s copies go in wave 4 |
| `src/adapters/claude-sdk/resume.ts` | 3 | **New.** `recallPrompt`, `fillRecall`, `readPrompt`, `fillRead`, the token's opaque part, and DR-CA3's reading of a bare id |
| `src/adapters/claude-sdk/intake.ts` | 4 | **New.** The intake seam over `runIntake`; returns the report instead of writing it (AC-CA7.3) |
| `src/adapters/claude-sdk/card.ts` | 4 | **New.** `claudeCard`, `CLAUDE_LOOP_LABEL`, `CLAUDE_LOOP_NAME`, from `legacy-run.ts` |
| `src/options.ts` → `src/adapters/claude-sdk/options.ts` | 5 | Moved |
| `src/tools-sdk.ts` → `src/adapters/claude-sdk/tools-sdk.ts` | 5 | Moved. The tool handlers call the dispatcher instead of `callTool` from wave 3 (§3.2); the ask gate's reader comes from `askState` |
| `src/intake-agent.ts` → `src/adapters/claude-sdk/intake-agent.ts` | 5 | Moved. Its file write moves to the driver in wave 4 |
| `src/defer-probe.ts`, `src/guard-probe.ts`, `src/intake-cli.ts`, `src/transcript-spend.ts` | 5 | Moved into `src/adapters/claude-sdk/` |
| `src/tools.ts`, `src/plan-schema.ts`, `prompts/` | – | **Unchanged** (AC-CA2.4) |

### 2.2 `test/`

| File | Wave | What happens |
|---|---|---|
| `test/support/claude-run.ts` | 1, 4 | **New.** `runClaude` and `runClaudeEnded`, with the runner's signatures. Wave 1 over `runner.ts`, wave 4 over `cli.ts`'s composition. Holds the parity recorder |
| `test/fixtures/claude-parity.json` | 1 | **New.** Recorded once in wave 1 from faked runs in temporary folders. Not from a run folder |
| `test/claude-parity.test.ts` | 1 | **New.** Fails when a key of the parity file was never compared in a full test run, so a dropped scenario is seen |
| `test/claude-loop.test.ts` | 3 | **New.** DR-CA1 row by row (FF-28.13), the abort, an unreadable token, the time cap, model rows (AC-CA5) |
| `test/conformance.test.ts` | 3 | Changed: the suite and the three broken adapters run over the Claude adapter too (FF-28.12, AC-CA4.1) |
| `test/support/claude-scenarios.ts` | 3 | **New.** A faked `query()` for each conformance scenario |
| `test/import-rules.test.ts` | 2, 4, 5 | Changed: FF-28.11 (wave 2), FF-28.10 (wave 4), FF-28.1 over an empty list (wave 5) |
| `test/ports.test.ts` | 2 | **New.** `AskReading` and `AskState`, and `HelperResult` and `tools.ts`'s `ToolResult`, are the same types, checked by the compiler |
| `test/drive.test.ts` | 4 | Changed: the intake seam, a bare `session_id` (DR-CA3), `logRef`, `usdMissing` |
| The test files of §2.4 | 1, 5 | Their entry point (wave 1) and import paths (waves 4, 5) only |

### 2.3 Outside the app

| File | Wave | Whose | What happens |
|---|---|---|---|
| `viewer/build_viewer.py`, `viewer/viewer.src.html`, `viewer/test_build_viewer.py` | 6 | This step | The events reader and the join (§3.5) |
| `.claude/skills/ldatm-view/SKILL.md` and `.cursor/skills/ldatm-view/SKILL.md` | 6 | This step | One paragraph on a run read from the events file alone. `skill_sync.py check` stays at exit 0 |
| `README.md` (the app's) | 5, 7 | This step | The three commands' new paths; the one driver |
| `docs/architecture/adrs/…/0028-…md` | 7 | **The owner** | The dated note of the spec's §4.1 |
| `~/Documents/LDATm-subjects/.eval/binding.toml`, lines 15 and 16 | 5 | **The owner** | `tooling/ldatm-app/src/tools-sdk.ts` becomes `tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts` in `prompt_files` and `version_files` |
| `docs/sdd/plans/ldatm-author-agent.permission-policy.md`, `ldatm-author-intent-binding.permission-policy.md` | 5 | **The owner** | The `guard-probe` command's new path |
| `.sdd/binding.toml`, `test_gate` | 6 | **The owner** | Optional: chain `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` (`CQ-CA8`) |

### 2.4 The test files whose entry point changes

`test/runner.test.ts`, `ask.test.ts`, `intake.test.ts`, `prompt.test.ts`, `meta.test.ts`, `helper-trace.test.ts`, `stage-author.test.ts`, `tools.test.ts`, `cli-loop.test.ts`, `drive.test.ts`, `defer-probe.test.ts`, and `test/support/world.ts` **[verified 2026-12-20: these eleven test files and `world.ts` import `../src/runner.js`]**. Each such import goes to `claude-run.ts`, `args.ts`, `exec.ts`, or the adapter's `stream.ts` and `resume.ts`. `read.test.ts`, which the spec's AC-CA1.1 names, reaches the runner through `world.ts`, so it changes only if a name it imports moves.

## 3. Data shapes the spec leaves to the plan

### 3.1 The port's draft changes

```ts
type SegmentOutcome = {
  usage: { turns: number; usd: number; ms: number; usdMissing?: true };   // AC-CA3.3
  logRef?: string;                     // AC-CA1.4: recorded as agent-session.json's session_id, never read
} & ( /* the four kinds, unchanged */ );

type ResumeToken = {
  adapter: string;
  open: { kind: "ask" | "review"; id: string; stepIndex?: number; callId?: string; callName?: string };   // AC-CA3.8
  opaque: string;                      // the Claude adapter: the SDK's session id, nothing else
};
```

The driver writes `logRef ?? "<label>:<opaque>"` as the record's `session_id`, so the scripted loop's record doesn't change.

### 3.2 The ask gate through the dispatcher

```ts
// src/ports/tool-dispatcher.ts. AskReading is the same type as tools.ts's AskState; test/ports.test.ts checks it.
type AskReading =
  | { status: "answered" | "stopped" | "pending" | "unasked" | "to_read"; stdout?: string }
  | { refused: string; field?: string; decision?: number | null; detail?: string; next?: string; sentence?: string };

interface ToolDispatcher {
  readonly allowed: readonly string[];
  call(name: string, input: unknown, callId: string): Promise<ToolResult>;
  /** What the helper says about this ask input. Read once per call id: a later `call` with that id reuses it. */
  askState(input: Record<string, unknown>, callId: string): Promise<AskReading>;
}
```

- The Claude adapter registers today's `askDeferGate((input) => tools.askState(input, toolUseID))`. Its decisions and their texts don't change.
- The driver's handler reads the ask state before an `ask` call only when `askState` wasn't read for that call id. The scripted loop never reads it, so its path is as today.
- **The helper's raw result.** `ToolResult` gains `helper?: HelperResult`, a structural copy of `tools.ts`'s `ToolResult` (`exit_code`, `stdout`, `error`, `record`, `text`, `fixtureAct`, `fixturePlan`). The dispatcher fills it for every handled call. `tools-sdk.ts`'s `run` builds today's text from it, refusal advice included, through a `ToolHost.call` member that takes the place of `callTool(name, args, host.ctx)` when the host has no `ctx`. A call made after the segment's end still goes through the dispatcher, so `agent-session.json`'s `tool_calls` lists it as today (exit 2), and the adapter returns today's "was not run" text.
- **Why `askState` is needed.** Today's gate is a `PreToolUse` hook that returns `defer`, which makes the SDK end the turn with `stop_reason: "tool_deferred"` and the call in `deferred_tool_use` (mirror: `hooks.md`, line 254; `typescript.md`, line 2005). The hook needs the ask's state before the call runs, and today it gets it from `readAskState(input, ctx)`, where `ctx` is the runner's. Behind the port the adapter has no `ctx`. The spec's §7 didn't foresee this; it is a fifth draft change, allowed by ADR 0028 rule 2.

### 3.3 The intake seam

```ts
// src/ports/intake-agent.ts
export type IntakeAgent = (input: {
  runDir: string; prose: string; testPath: string; platform: string | null; appId: string | null;
  modelId: string; caps: { usd: number; ms: number }; trace: TraceSink; signal: AbortSignal;
}) => Promise<{
  report: unknown;                     // the driver writes it to INTAKE_REPORT_FILE
  usage: { usd: number; ms: number };
  fault?: { class: "usage_limit" | "auth"; line: string };
  outcome: string; reason?: string;    // for the log line the runner writes today
}>;
```

The driver calls it on a first start only, when the composition root hands one (AC-CA7.3), and takes its usage off the caps as `intakeUsage` does today (AC-26.7).

### 3.4 What `drive.ts` takes in from `runner.ts`

Read from the two files side by side. Each line is checked by the parity record.

| Today in `runner.ts` | In `drive.ts` after wave 4 |
|---|---|
| The intake agent before the first segment, its fault (exit 4) and its budget check (`runner.ts:227-281`) | The intake seam, same three endings |
| `userPrompt(intake, prose, earlier)` as the first message | The same, as `start.message` |
| The system prompt read from `prompts/` | The same, as `systemPrompt` |
| `fixture_acts` and `fixture_plans` in `agent-session.json` | Collected from the dispatcher's results |
| `spend_missing` after an abort | From `usage.usdMissing` |
| `writeEndingMeta` with its reasons | `failureReason`, widened where the parity record shows a difference |
| A record write that fails turns the exit into 1 | Kept. Both drivers already end a failed pause write `runner_error`, class `record_write`, since fix round 1 |
| A resume of a bare `session_id` | DR-CA3, in `prepareResume` |
| The paused call's name from `deferred_tool_use.name` | From `token.open.callName` |

### 3.5 The viewer's join

- A run is listed when it has `agent-session.json`, a transcript of its own, or `run-events.jsonl`.
- The events file gives the timeline's rows of DR-CA4. Each `tool_call` row is joined to the transcript's `tool_use` of the same id; each `model_turn` and `thinking` row to the transcript's assistant message of the same part and turn within the segment.
- A row with no partner is shown from the source it came from, and counted under a new figure, `unmatched`, beside today's `without_transcript` and `screenshots_failed`.
- A run whose events file has no model rows takes today's path entirely (AC-CA10.3).

## 4. The design, in one picture

```
cli.ts ──builds──► claudeLoop (adapters/claude-sdk) ──query()──► SDK
   │                 ▲ askDeferGate ─askState─┐
   │                 │ tool handlers ──call───┤
   ├──builds──► intake seam (adapters/claude-sdk)│
   └──runs───► author stage (stages/author.ts)  │
                 └─► drive.ts ── dispatcher ◄────┘── helpers (tools.ts, spawned, no shell)
                       └─► events writer · pause helper · agent-session.json · author-meta.json
```

## 5. Waves

Each wave ends green on the gate before the next starts.

| Wave | What lands | Owner's seam in the wave |
|---|---|---|
| 0 | PLAN-OK; TASKS-OK | Both |
| 1 | Baseline on `main`; `claude-run.ts` over today's runner; the test files' entry points; the parity file recorded; `claude-parity.test.ts`. The viewer's tests run once as a baseline | The parity file is reviewed before wave 2 starts |
| 2 | The port's draft changes (§3.1 to §3.3); the dispatcher's `askState`; `VENDOR_WORDS` and FF-28.11; the scripted adapter and the suite stay green | No |
| 3 | The Claude adapter beside the runner: `loop.ts`, `stream.ts`, `resume.ts`; the tool handlers call a dispatcher; DR-CA1 (FF-28.13); model rows; the suite over the Claude adapter (FF-28.12, AC-CA4.1) | No |
| 4 | One driver: §3.4; the intake seam; `cli.ts`; `args.ts`, `exec.ts`, `prompts.ts`, `card.ts`; `runner.ts` and `legacy-run.ts` deleted; FF-28.10; `claude-run.ts` over the new composition; the parity record compares green | No |
| 5 | The seven files move; FF-28.1 over an empty list; the README's commands | **The eval binding's two lines, in the same change.** The two permission policies' command |
| 6 | The viewer reads the events file; the join; `--serve`; the skill's paragraph | Optional: the viewer's tests in `test_gate` |
| 7 | The DRAFT marks go; the governance table reconciled; the README; the architecture log; the Author board | **ADR 0028's dated note.** One eval version |

## 6. The governance table

| Id | What it checks | Kind | Wave | Blocks |
|---|---|---|---|---|
| FF-28.1 | No SDK import outside `src/adapters/`, over an empty exception list | Reads source | 5 | Yes |
| FF-28.3 | Only `cli.ts` imports an adapter; a stage imports no vendor | Reads source | every wave | Yes |
| FF-28.4 | The suite fails for the three broken adapters, now over both adapters | Fixture | 3 | Yes |
| FF-28.7 | A usage-limit or auth fault stops the run, the intake agent's included | Fixture | 4 (through the seam) | Yes |
| FF-28.8 | `finalize` gets the label; the Claude label is `ldatm-app` | Fixture | 4 | Yes |
| **FF-28.10** | One driver: no file but `drive.ts` calls an `AuthorLoop`'s `run`; `runner.ts` and `legacy-run.ts` don't exist | Reads source | 4 | Yes |
| **FF-28.11** | No word of `VENDOR_WORDS` in `src/stages/` or `src/ports/` outside a comment, apart from the one listed reader in `drive.ts` | Reads source | 2 | Yes |
| **FF-28.12** | The conformance suite passes for the Claude adapter with faked `query()` | Fixture | 3 | Yes |
| **FF-28.13** | DR-CA1, row by row, through the adapter and `fromOutcome` | Fixture | 3, 4 | Yes |
| Parity | Every recorded run's files and helper calls equal the parity file (AC-CA1.3) | Fixture | 1 to 7 | Yes |
| FF-27.x | The events file's rules, over the new model rows | Fixture | 3 | Yes |
| Viewer | `test_build_viewer.py`, with the new events cases | Fixture | 6 | At the wave's gate; in `test_gate` only on the owner's yes |
| cas checks | `cas_ap_check` and `cas_guard_check` over the app | Reads source | every wave | Findings in new code block |

**Manual:** the owner reviews the parity file once (wave 1) and edits the eval binding (wave 5). A live run of the Claude adapter is the owner's to start, after wave 4; no task starts one.

## 7. Ask-first seams

| Seam | Why it needs the owner | Task |
|---|---|---|
| The eval binding's two lines | The subjects workspace's file, and the evals' version | Wave 5 |
| One eval version | `version_files` changes | Wave 7 |
| ADR 0028's dated note | Only the owner accepts an ADR's text | Wave 7 |
| The two permission policies' command path | The owner's policy documents | Wave 5 |
| The viewer's tests in `test_gate` | `.sdd/binding.toml` is the owner's | Wave 6 |
| Re-recording the parity file after wave 1 | It is the definition of "today" | Any wave, only on the owner's yes |
| A live run | Paid | Not in this plan |

## 8. Risks

- **The parity record misses what no test runs.** It records only the runs the tests make. Before wave 4, the task list lists the runner's branches that no recorded run reaches, read from the code, and the owner decides which get a test.
- **Order keys shift.** A test inserted before others in a §2.4 file shifts the keys after it. The files are append-only until the step closes, and `claude-parity.test.ts` reports a key that was never compared.
- **The ask state is read once more or once less than today.** The parity record compares helper calls in order, so a change in count fails it.
- **The model reads different words.** The parity record holds the text of every tool result handed to the model, so a change in a refusal's advice fails it.
- **The SDK's shapes differ from the fakes.** The fakes are typed with the SDK's exported types.
- **The viewer joins wrongly.** Unmatched rows are shown and counted, and a fixture run with both sources is in its tests.

## 9. Constitution check

- **Single responsibility:** the adapter speaks the SDK; the driver admits, caps and records; the dispatcher runs and gates tools; the viewer reads. No one of them writes another's file.
- **Dependency direction:** ports and wire depend on nothing in the app. Stages depend on ports, wire and the neutral modules (`tools.ts`, `args.ts`, `exec.ts`, `prompts.ts`). The adapter depends on ports, wire and the neutral modules. Only `cli.ts` knows the adapter.
- **Open/closed:** step 2 is a new folder, one line in `LOOP_NAMES` and one in `cli.ts`, and needs no change to `drive.ts`.
- **Liskov:** both adapters pass one suite.
- **Testability:** everything runs with no key, no device and no network. The parity file is a fixture, not a run.
- **Security:** the permission policy is unchanged (AC-CA6). The viewer stays on this Mac. No secret reaches a row.
- **Maintainability:** `runner.ts`, the largest file in `src/`, is deleted. No package is added.

No CRITICAL finding is known at drafting. The Stage-4 record will be in the task list.
