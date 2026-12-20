---
type: specification
title: 'Spec: track A, step 1 — the Claude loop behind the Author port, and one driver'
description: >-
  EARS spec for the first step of track A, which the owner picked as the
  first track after the foundation (O-2a, 2026-12-19) and asked to be written
  on 2026-12-20 ("Yes, write it"). The Claude Agent SDK code moves under
  src/adapters/claude-sdk/ as an adapter that implements the AuthorLoop port.
  The Claude runner's driver merges into the driver over the port, so one
  driver is left. The adapter writes model rows through the trace sink. The
  conformance suite runs against the Claude adapter with a faked query(), and
  when it passes the port stops being a draft. The run viewer reads the
  events file, and the SDK transcript only for what that file doesn't hold.
  Every record a Claude run leaves stays as it is today. No second model, no helper change, no live
  run. SPEC-OK 2026-12-20. OSS subjects, pre-gate-1, indicative only.
tags: [sdd, specification, mobile-test-automation, ldatm, author, agent-sdk, ports-and-adapters, track-a]
---

# Spec: track A, step 1 — the Claude loop behind the Author port

**Status:** **SPEC-OK — 2026-12-20, by the owner.** Asked "Do you accept the spec, with drafting decisions CQ-CA4 to CQ-CA8 as drafted?", the owner answered "Accept the spec", after a walk-through of the five. Agent-drafted the same day from [the foundation spec's §8.1](ldatm-author-port.spec.md) and the code on `main` at `0ed93bc`. The owner picked this track as O-2a in [the brainstorm's §11.3](../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md). The three clarify questions of §13.1 were answered on 2026-12-20, and the drafting decisions of §13.2 stand as drafted. No code exists yet. The text is signed now, so a later change comes by reference, from a replan or a new spec, and not by an edit here.

| Date | Change |
|---|---|
| 2026-12-20 | Drafted. |
| 2026-12-20 | `CQ-CA1` answered by the owner: "Keep them resumable". No criterion changes. |
| 2026-12-20 | `CQ-CA2` answered by the owner: "Move it now". A6 is in; AC-CA10, DR-CA4 and `CQ-CA8` are added; the viewer row leaves §10. |
| 2026-12-20 | `CQ-CA3` answered by the owner: "Own seam". No criterion changes. All three questions are answered; the spec waits for acceptance. |
| 2026-12-20 | **SPEC-OK.** The owner answered "Accept the spec". The criteria are unchanged; only this status, the description and §13.2's heading record the acceptance. |

**With it:** [ADR 0028](../../architecture/adrs/application/mobile-test-automation/0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md) (Accepted), whose rules 2 and 14 this step was written to end; [ADR 0027](../../architecture/adrs/application/mobile-test-automation/0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md) and [ADR 0029](../../architecture/adrs/application/mobile-test-automation/0029-check-each-stage-in-and-out-from-one-contract-table.md), relied on unchanged. No new ADR is proposed. §4.1 lists the dated note ADR 0028 would carry. [The plan](../plans/ldatm-author-claude-adapter.plan.md), PLAN-OK, and [the task list](../plans/ldatm-author-claude-adapter.tasks.md), TASKS-OK, both 2026-12-20.

**Ids:** `AC-CA` criteria, `DR-CA` decision rules and `CQ-CA` clarify items. `FF-28.x` are ADR 0028's fitness functions; `FF-28.10` to `FF-28.13` are proposed here (§11). Task ids (`CA..`) will be in the task list.

## 1. Problem and goal

**Problem.** The foundation left two drivers for the author stage. The Claude path still runs through `runner.ts` (1,134 lines), which calls the SDK's `query()` itself. The port's driver, `src/stages/drive.ts`, runs only the scripted loop. That costs three things today:

- **The same story is told twice.** Admission, caps, the pause, the read segment and the endings are written once in each driver. The foundation's risk R3 (score 6) is that they drift. The owner declined a shared test over both on 2026-12-19, because this step ends the second driver.
- **The port is unproven against a real loop.** Its shapes are marked draft (ADR 0028, rule 2) until the Claude adapter passes the conformance suite. A second model built on a draft port may have to be rebuilt.
- **The Claude path writes no model rows.** The events file has a run card, stage rows and tool rows for a Claude run, but the model's words are only in the SDK's own transcript.

Five files import the SDK outside `src/adapters/`, each a dated exception of ADR 0028, rule 14: `runner.ts`, `options.ts`, `tools-sdk.ts`, `intake-agent.ts` and `defer-probe.ts`.

**Goal.** The Claude loop sits behind the port as an adapter under `src/adapters/claude-sdk/`. One driver runs every loop. A Claude run leaves the same files, with the same contents, as it does today, and also writes model rows. The five exceptions end. The conformance suite passes for the Claude adapter, so the port stops being a draft, and the second model (step 2) is built on a fixed port. The run viewer reads the events file first, so a run with no SDK transcript can already be seen when step 2 brings one.

**Not the goal.** A second model, a change to what the Claude agent may do, or any change a person running the app would notice, apart from the model rows and the new paths of three commands (§6.3).

## 2. Definitions

The foundation spec's §2 holds the terms. This spec adds:

| Term | Meaning |
|---|---|
| Claude adapter | The code under `src/adapters/claude-sdk/` that implements `AuthorLoop` over the SDK's `query()` |
| The one driver | `src/stages/drive.ts` after this step: the only code that admits a segment, calls a loop's `run`, and records a pause or an end |
| Today's Claude path | `runAuthorEnded` in `runner.ts` on `main` at `0ed93bc`, which is the behaviour this step keeps |
| A faked `query()` | A function of the `QueryFn` shape that yields scripted SDK events and calls no model (`test/support/world.ts`, `scripted`) |
| A pre-move pause | A `pause-state.json` written by today's Claude path: its `session_id` is the SDK's bare session id. Six runs in the subjects workspace hold one today **[verified 2026-12-20, read only]** |
| Intake agent | The model call before the author's first segment that lists candidates and earlier answers (ADR 0026). Today only Claude runs it |

## 3. What is in, and why: benefit, cost and verdict

Sizes are estimates. None was measured.

| # | Item | What it buys | What it costs | Verdict |
|---|---|---|---|---|
| A1 | A Claude adapter over `query()`: the author, read and intake segments | The second model sits beside it, not inside the runner. Vendor words stay in one folder | About two days. Most of the code exists and moves; the new code is the mapping from SDK events to the port's outcome | In |
| A2 | One driver: the runner's driver merges into `drive.ts`, and `runner.ts` and `legacy-run.ts` go | Ends R3. A fix to admission, caps or a pause is made once | The riskiest part. Today's 65 runner tests and the tests of the ask, read, intake, prompt and meta paths must keep passing through the new entry | In, held by AC-CA1 |
| A3 | Model rows on the Claude path, through the trace sink | Every run's words are in one file the evals and a later console can read, whichever loop ran | A second copy of the model's words in the run folder, which ADR 0027 already accepted | In |
| A4 | The conformance suite against the Claude adapter, then the port out of draft | Step 2 builds on fixed shapes. A later change to the port is an amendment | Scenario fakes for the SDK, about half a day | In |
| A5 | The files move: `options.ts`, `tools-sdk.ts`, `intake-agent.ts`, `defer-probe.ts`, plus `guard-probe.ts`, `intake-cli.ts` and `transcript-spend.ts` (§6.3) | ADR 0028's rules hold with no exception. FF-28.1 runs with an empty list | `tools-sdk.ts` is named by path in the eval binding, so the owner edits two lines there and a new eval version follows. Three documented commands change path | In. The binding edit was decided on 2026-12-19 (T9-b, foundation spec §8.1) |
| A6 | The run viewer (`tooling/ldatm-app/viewer/build_viewer.py`) reads the events file, and the SDK transcript only for what that file doesn't hold | One reader for every loop, proven on Claude runs before a run without a transcript exists. The viewer isn't in the eval binding's `version_files`, so no eval version follows | A change to a 760-line script and its 26 tests. The events file doesn't hold a tool's result, the tokens of a turn, the model the API served, the cost of a turn or the prompt sent (DR-AP5 and ADR 0027 keep it so), so the viewer reads two sources for a Claude run (DR-CA4) | **In**, by the owner's answer to `CQ-CA2` on 2026-12-20: "Move it now" |
| A7 | The run card on the skill path, and its copy into `verdict.json` (foundation §8.4) | One way for the card to reach the evals | A helper change, so a new eval version | Out. Offered beside this step on 2026-12-20 and not chosen |

## 4. Amendments by reference

This spec edits no signed text.

### 4.1 Signed text this spec changes

| Signed text | What changes | Why |
|---|---|---|
| ADR 0028, rule 2: "The interface is a draft until the Claude SDK adapter passes the conformance suite in track A" | The condition is met (AC-CA4.3). The port's files lose the draft mark. A later change to the port is an amendment to ADR 0028 | A4. A dated note on ADR 0028 records it, at acceptance of this step's last task |
| ADR 0028, rule 14: five dated exceptions | The list is empty (AC-CA2.1). FF-28.1 keeps checking that a listed exception is not stale, over an empty list | A5. Same dated note |
| ADR 0028, rule 1: one port, with `ToolDispatcher`, `TraceSink` and `ResumeToken` beside it | One seam type is added beside them for the intake agent (§7, change 4) | A1. Same dated note. The port is still a draft when the type is added, so rule 2 allows it |
| The foundation spec's AC-AP7.7: "An adapter MUST write no file" | Read, for the Claude adapter, as "no file in the run folder and none in this repository". The SDK's own session transcript under the config folder is the vendor's file, written as today | A1. Stated here so the reading is the owner's to confirm (`CQ-CA4`) |
| The intake agent's report file, written today by `intake-agent.ts` | It is written by the driver from what the intake seam returns, not by the adapter (§7, change 4) | AC-AP7.7 |

### 4.2 Signed text relied on, unchanged

| Signed text | How this spec relies on it |
|---|---|
| [The author-agent permission policy](../plans/ldatm-author-agent.permission-policy.md) and ADR 0021's tool rules | The options the adapter builds are equal to today's (AC-CA6.1). The policy table doesn't change |
| ADR 0022 to ADR 0025: the ask, the review, the seal, the free-text reading | The pause keeps its three kinds and the helpers that record it. `SKIP_DEFERRED_ON_RESUME` and the recall prompt stay as they are |
| ADR 0026: the intake agent before the author, its spend off the run's stop-loss (AC-26.7) | The one driver runs it before the first segment and takes its usage off the caps |
| The foundation's DR-AP1 to DR-AP6 and the exit codes | Unchanged. AC-CA1 holds every Claude ending to them |
| ADR 0027, rule 9, and AC-AA9.2: what the run card and `agent-session.json` hold | Unchanged in shape. The Claude record's `session_id` stays the SDK's id (AC-CA1.4) |
| ADR 0028, rule 10: the Claude loop's label is exactly `ldatm-app` | Unchanged |
| The foundation's DR-AP5: nothing of a tool's result is kept in the events file | Unchanged. The viewer takes a result's text from the transcript, where there is one (DR-CA4) |
| ADR 0027: a reader skips a row type it doesn't know | The viewer follows it (AC-CA10.4) |

## 5. Acceptance criteria (EARS, failure paths first)

### AC-CA1 — A Claude run leaves what it leaves today

The parity criteria are the core of this step. "Today" is `main` at `0ed93bc`.

- **AC-CA1.1 (IF-THEN, an ending today's path reaches).** IF a faked `query()` plays any scenario that today's Claude-path tests play, THEN the one driver with the Claude adapter MUST end the run with the same exit code, the same `RunEnding` and the same reason code as today's path does for that scenario. The scenarios are those of `test/runner.test.ts`, `ask.test.ts`, `read.test.ts`, `intake.test.ts`, `prompt.test.ts`, `meta.test.ts`, `helper-trace.test.ts` and `stage-author.test.ts`.
- **AC-CA1.2 (IF-THEN, a test that changes).** IF one of those tests has to change, THEN the change MUST be limited to the entry point it calls, an import path, or a name that moved, and the task list MUST name the test and the reason. An assertion about an exit code, an ending, a file's contents or a helper call MUST NOT change.
- **AC-CA1.3 (Ubiquitous, files).** For each scenario of AC-CA1.1, `author-meta.json`, `agent-session.json`, `pause-state.json`, `deferred-tool-use.json`, `helper-calls.jsonl` and the helper calls made, in order with their arguments, MUST equal today's, apart from times and durations. The comparison is a characterization test written against today's code before any code moves (AC-CA9.2).
- **AC-CA1.4 (Ubiquitous, the session id).** On the Claude path `agent-session.json`'s `session_id` MUST be the SDK's session id, as today, so the run viewer and the evals find the transcript without a change.
- **AC-CA1.5 (Ubiquitous, events rows).** A Claude run's events file MUST hold today's run card, stage rows and tool rows, unchanged in content, plus the model rows of AC-CA5.

### AC-CA2 — The move, and the import rules with no exception

- **AC-CA2.1 (IF-THEN, an SDK import outside the adapter).** IF any file under `src/` outside `src/adapters/` imports `@anthropic-ai/claude-agent-sdk`, THEN FF-28.1 MUST fail. `VENDOR_IMPORT_EXCEPTIONS` MUST be empty.
- **AC-CA2.2 (IF-THEN, a second driver).** IF any file under `src/` other than the one driver calls an `AuthorLoop`'s `run`, THEN a new check, FF-28.10, MUST fail. `runner.ts` and `src/adapters/claude-sdk/legacy-run.ts` MUST NOT exist.
- **AC-CA2.3 (IF-THEN, a stage that knows the vendor).** IF a file under `src/stages/` or `src/ports/` holds a vendor word of DR-CA2 outside a comment, THEN a new check, FF-28.11, MUST fail.
- **AC-CA2.4 (Ubiquitous, what doesn't move).** `src/tools.ts`, `src/plan-schema.ts` and `prompts/` MUST NOT move or change, because the eval binding names them by path.
- **AC-CA2.5 (Ubiquitous, the binding).** The change that moves `tools-sdk.ts` MUST say, in its description and in the task list, the two lines of the subjects workspace's `.eval/binding.toml` (`prompt_files` and `version_files`) that the owner updates in the same change. The app's tests MUST NOT read or write that file.

### AC-CA3 — The Claude adapter

Failure paths first.

- **AC-CA3.1 (IF-THEN, `query()` throws).** IF the SDK's iteration throws or rejects before a result, and the driver's signal hasn't aborted, THEN the adapter MUST return a fault of class `other` with the error's class name as its reason, and MUST NOT throw. The run ends `runner_error` with that class name, as today.
- **AC-CA3.2 (IF-THEN, usage limit or auth).** IF the SDK's result carries an API error that DR-AP1 classes as `usage_limit` or `auth`, THEN the adapter MUST return that fault, MUST NOT retry it, and the driver MUST start no further segment in the run, a read segment included.
- **AC-CA3.3 (IF-THEN, the driver aborts).** WHEN the driver's signal aborts, the adapter MUST abort its `query()`, MUST return within the time today's runner takes, and MUST report the segment's turns and spend. IF the spend can't be read from the SDK's result or its transcript, THEN the outcome MUST say the spend is missing, and the driver MUST record `spend_missing: true`, as today.
- **AC-CA3.4 (IF-THEN, an unreadable token).** IF a resume's token has an opaque part the adapter can't read, THEN the adapter MUST return a fault of class `other` and MUST NOT call `query()`.
- **AC-CA3.5 (IF-THEN, a pre-move pause).** IF `--resume` names a run whose `pause-state.json` has a `session_id` that starts with no known loop label, THEN the one driver MUST read it as the Claude loop's pause, with that id as the opaque part (DR-CA3). WHERE the loop is not the Claude loop, the driver MUST refuse it with exit code 2, as AC-AP7.3 says.
- **AC-CA3.6 (Ubiquitous, results to outcomes).** The adapter MUST map every SDK result to an outcome by DR-CA1, and the driver's `fromOutcome` MUST turn each outcome into today's ending for that result.
- **AC-CA3.7 (Ubiquitous, caps).** The adapter MUST pass the segment's turn cap as `maxTurns` and its spend cap as `maxBudgetUsd`, and MUST stop the segment at its time cap as `stop_loss_minutes`. The caps it is given MUST be what is left after the intake agent and the earlier segments, as today's runner computes them.
- **AC-CA3.8 (Ubiquitous, a pause).** WHEN the ask gate defers a call, the adapter MUST end its segment `paused` with kind `ask`, the call's id and the SDK's name for the tool in the token's `open` (§7, change 3), and the SDK's session id as the opaque part. The driver records the pause through `ask-open` with `--tool-use-id` and `--tool-name` taken from the token, so the values equal today's (`runner.ts:591`) and the driver never spells the SDK's tool name.
- **AC-CA3.9 (Ubiquitous, a resume and a read).** On a `resume` start the adapter MUST resume the SDK session named by the opaque part, with `SKIP_DEFERRED_ON_RESUME` set and today's recall prompt for `open.callId`. On a `read` start it MUST use today's read options, read prompt and read turn cap, with only the read tools allowed.
- **AC-CA3.10 (Ubiquitous, label and capabilities).** The adapter's label MUST be `ldatm-app`. Its capabilities MUST be `{ pause: true, read: true, thinking: true, spend: "reported" }`.

### AC-CA4 — The conformance suite, and the port out of draft

- **AC-CA4.1 (IF-THEN, a broken Claude adapter).** IF the Claude adapter is wrapped by each of the three broken adapters of FF-28.4, THEN the conformance suite MUST fail for each, as it does for the scripted adapter.
- **AC-CA4.2 (Ubiquitous, the suite passes).** The conformance suite of `test/support/conformance.ts` MUST pass for the Claude adapter, with a faked `query()` for each of its scenarios and no key, as FF-28.12.
- **AC-CA4.3 (Ubiquitous, out of draft).** When AC-CA4.2 holds, the files under `src/ports/` MUST no longer say the port is a draft, and ADR 0028 MUST carry the dated note of §4.1.

### AC-CA5 — Model rows on the Claude path

- **AC-CA5.1 (IF-THEN, typed text).** IF a model turn's text holds text the agent typed into a field, THEN the row MUST hold it as `[typed]`, by AC-AA10.1's rule.
- **AC-CA5.2 (Ubiquitous, rows).** For each assistant message the SDK yields, the adapter MUST hand the sink one `model_turn` row per text block and one `thinking` row per thinking block, with the part (`author`, `read` or `intake_agent`), the turn number, and the stop reason when the message has one.
- **AC-CA5.3 (Ubiquitous, no tool input).** A model row MUST NOT hold a tool call's input. Tool calls stay in the tool rows the dispatcher writes.

### AC-CA6 — What the Claude agent may do doesn't change

- **AC-CA6.1 (Ubiquitous, options).** For the same inputs, the options the adapter passes to `query()` for an author, a read and an intake segment MUST deep-equal the options today's `authorOptions`, `readOptions` and intake code build, functions compared by identity of the hook they register. The tests in `options.test.ts` and `tools-sdk.test.ts` MUST pass with only their import paths changed.
- **AC-CA6.2 (Ubiquitous, two tool rules).** The SDK's own tool rules (`allowedTools`, `disallowedTools`, `permissionMode: "dontAsk"`, the closed-set and read-set guards) MUST stay beside the dispatcher's allowed set, as ADR 0028 rule 11 says. One MUST NOT replace the other.

### AC-CA7 — The intake agent through its seam

- **AC-CA7.1 (IF-THEN, an intake fault).** IF the intake agent ends on a usage-limit or auth fault, THEN the driver MUST start no author segment and MUST end the run as today (AC-AP2.2): `api_stop`, exit 4.
- **AC-CA7.2 (IF-THEN, no budget left).** IF the intake agent's spend or time leaves no budget, THEN the driver MUST end the run `stop_loss_usd` before an author segment, as today.
- **AC-CA7.3 (Ubiquitous, who runs it).** The driver MUST run the intake agent only on a first start, only when the composition root hands it one, and MUST write its report file from what the seam returns. The scripted loop gets none, as today.

### AC-CA8 — Three commands that move

- **AC-CA8.1 (Ubiquitous).** `guard-probe`, `defer-probe` and the intake-only command MUST keep their arguments and their exit codes. Their new paths MUST be written in the app's README, and the two permission policies that give the old command (`ldatm-author-agent.permission-policy.md` and `ldatm-author-intent-binding.permission-policy.md`) MUST be named in the task list for the owner's edit, not edited by the implementing session. Dated task lists and handoffs that name the old path stay as they are.

### AC-CA9 — The checks themselves

- **AC-CA9.1 (Ubiquitous, titles).** Every new fitness function's test title MUST name ADR 0028 and its `FF-` id.
- **AC-CA9.2 (Ubiquitous, red first).** The characterization tests of AC-CA1.3 MUST be written and green against today's code before the first file moves. Each later task MUST keep them green.
- **AC-CA9.3 (Ubiquitous, the gate).** The binding's `test_gate` MUST pass with no key, no device and no network at every wave's end. No package MUST be added, and `package.json`'s dependencies MUST NOT change.
- **AC-CA9.4 (Ubiquitous, no live run).** No task MUST start a model, a simulator, an Appium server or a launcher.

### AC-CA10 — The run viewer reads the events file

Failure paths first. "Today's page" is the page `build_viewer.py` builds on `main` at `0ed93bc`.

- **AC-CA10.1 (IF-THEN, no transcript).** IF a run has `run-events.jsonl` and no SDK transcript, THEN the page MUST list the run and MUST show its stages, model turns, thinking, tool calls, refusals, pauses and resumes from the events file, and MUST say, once for the run, which fields it can't show (DR-CA4) instead of leaving them blank.
- **AC-CA10.2 (IF-THEN, both sources).** IF a run has both, THEN each model turn, thinking block and tool call MUST appear once. A row of one source that matches no row of the other MUST still appear, and the page MUST show how many didn't match.
- **AC-CA10.3 (IF-THEN, transcript only).** IF a run has a transcript and no events file, or an events file with no model rows (every run before this step), THEN the page MUST be today's page for that run. The viewer's existing tests MUST pass unchanged.
- **AC-CA10.4 (IF-THEN, a row it doesn't know or a torn line).** IF the events file holds a row type the viewer doesn't know, a schema it doesn't know, or a last line that doesn't parse, THEN the viewer MUST skip it, count it, and show the count, as it does for transcript rows today.
- **AC-CA10.5 (Ubiquitous, live).** With `--serve`, an open page MUST follow a run's events file while the run writes it, as it follows the transcript today.
- **AC-CA10.6 (Ubiquitous, unchanged guarantees).** The viewer MUST stay standard-library only, call no model, write nothing into a run folder, listen on this Mac only, keep its Host check, and copy no transcript row that today's `read_rows` leaves out.
- **AC-CA10.7 (Ubiquitous, the skill).** The `ldatm-view` skill's text MUST say what the page shows for a run read from the events file alone, and `skill_sync.py check` MUST exit 0.

## 6. Contracts

### 6.1 `DR-CA1` — An SDK result to an outcome

Each row keeps today's ending, from `classifyResult` (`runner.ts:444`). The last column is what `fromOutcome` (`drive.ts:346`) must give.

| SDK result | The adapter's outcome | The run's ending, as today |
|---|---|---|
| `stop_reason` or `terminal_reason` is `tool_deferred_unavailable` | `paused`, kind `unavailable` | `paused_unavailable` |
| An API error DR-AP1 classes as `usage_limit` or `auth`, any subtype | `fault`, that class | `api_stop` |
| `success` with `is_error` | `fault` `other`, reason `SDKResult` and the API line | `runner_error` |
| `success`, `tool_deferred`, with `deferred_tool_use` | `paused`, kind `ask` | `deferred`, then `ask-open` |
| `success`, `tool_deferred`, without `deferred_tool_use` | `fault` `other`, reason `tool_deferred` | `runner_error` |
| `success`, `stop_reason` `refusal` | `fault` `refusal` | `runner_error`, class `refusal` |
| `success`, any other | `stopped`, `ended_without_finalize` | `ended_without_finalize`, or `authored` when `finalize` exited 0 |
| `error_max_turns` | `stopped`, `max_turns` | `max_turns` |
| `error_max_budget_usd` | `stopped`, `stop_loss_usd` | `stop_loss_usd` |
| `error_during_execution` | `fault` `other`, reason `error_during_execution` | `runner_error` |
| `error_max_structured_output_retries` | `stopped`, `ended_without_finalize` | `ended_without_finalize` |
| No result, the time cap fired | `stopped`, `stop_loss_minutes` | `stop_loss_minutes` |
| No result, the driver aborted | `stopped`, `cancelled` | The driver's own ending: the first one it saw wins, as today |

A reason the runner writes into `failure_reason` today (for example `runner_error: SDKResult (…)`) MUST read the same afterwards. Where `fromOutcome` can't give today's text from the outcome alone, the plan widens the outcome's `reason` field, and this table holds.

### 6.2 `DR-CA2` — Vendor words

These are the words FF-28.11 looks for in `src/stages/` and `src/ports/`, outside comments: `query(`, `SDKMessage`, `SDKResultMessage`, `session_id` used as an SDK field, `tool_use_id`, `deferred_tool_use`, `mcp__`, `CLAUDE_`, `total_cost_usd`. The list lives in `src/wire/limits.ts`. A field of a helper's file that carries one of these names (for example `pause-state.json`'s `deferred_tool_use`) is read by the driver through a name of its own, in one function in `drive.ts` that the check lists by name.

### 6.3 What moves where

| From `src/` | To `src/adapters/claude-sdk/` | Why it moves |
|---|---|---|
| `options.ts` | `options.ts` | Imports the SDK |
| `tools-sdk.ts` | `tools-sdk.ts` | Imports the SDK. The eval binding's two lines change (AC-CA2.5) |
| `intake-agent.ts` | `intake-agent.ts` | Imports the SDK. Writes no file after the move (AC-CA7.3) |
| `defer-probe.ts` | `defer-probe.ts` | Imports the SDK. A command |
| `guard-probe.ts` | `guard-probe.ts` | Imports `tools-sdk.ts`, so it would import an adapter from outside one. A command |
| `intake-cli.ts` | `intake-cli.ts` | Imports `intake-agent.ts`, the same reason. A command |
| `transcript-spend.ts` | `transcript-spend.ts` | Reads the SDK's transcript files, a vendor's format |
| `runner.ts`: `liveQuery`, `loopEvents`, `sdkResult`, the recall and read prompts, `classifyResult` | `loop.ts`, the adapter | The parts that speak the SDK |
| `runner.ts`: the rest | merged into `src/stages/drive.ts`, or removed where `drive.ts` already does it | One driver |
| `adapters/claude-sdk/legacy-run.ts` | removed; `claudeCard` moves to `cli.ts` or the adapter | The shim's job ends |

A file that is only renamed keeps its contents and its tests, apart from import paths. The `src/` files not in this table don't move.

### 6.4 `DR-CA3` — A pre-move pause

A `pause-state.json` `session_id` that starts with `<label>:`, for the label of a loop the composition root can build, is that loop's. One that starts with none of them is the Claude loop's, written before this step, and its whole value is the opaque part. The call id and name come from `pause-state.json`'s `deferred_tool_use`, as today's `prepareResume` reads them (`runner.ts:836`). No pause file is rewritten. The six open pauses of §2 stay resumable.

### 6.5 `DR-CA4` — Which source the viewer takes each field from

| Field on the page | From the events file | From the SDK transcript |
|---|---|---|
| The run's stages, its start and end, its reason code | Yes | No |
| Order of turns, a turn's text, thinking, stop reason, part | Yes, when the run has model rows | Only for a run without them (AC-CA10.3) |
| A tool call's name and input (`[typed]` and `[key]` already applied) | Yes | Only for a run without tool rows |
| A refusal by the dispatcher, a pause, a resume | Yes | As today, for a run without those rows |
| A tool's result text, the screen it names | No (DR-AP5) | Yes |
| Tokens of a turn, the model the API served, the cost of a turn, the prompt sent, reminders | No | Yes |

A tool call is matched across the two by its call id. A model turn is matched by its part and turn number within a segment. The plan settles the matching, and AC-CA10.2 holds it.

## 7. The port: changes while it is still a draft

The port may change without a new ADR until AC-CA4.2 holds (ADR 0028, rule 2). The plan settles each shape. These are the changes this step expects, each because today's Claude path needs it:

1. **The spend can be missing.** `SegmentOutcome.usage` gains a flag that says the spend couldn't be read (today's `spend_missing`, AC-CA3.3).
2. **A log reference.** `SegmentOutcome` gains an optional string the driver records as `agent-session.json`'s `session_id` and never reads (AC-CA1.4). For the Claude adapter it is the SDK's session id; the scripted adapter's record stays as it is.
3. **The call that paused.** `ResumeToken.open` gains `callId`, the dispatcher's own call id, and `callName`, the name the loop called the tool by. The driver passes both to `ask-open`, and the adapter names the id in the recall prompt (AC-CA3.8). The scripted loop's name stays `ask`.
4. **An intake seam.** One function type in `src/ports/`: it takes the run's prose, platform, app id, model and caps, and returns the intake report, its usage, and a fault class when it failed (AC-CA7). The composition root hands the Claude adapter's implementation to the driver.

## 8. Permission policy

Unchanged. [The author-agent permission policy](../plans/ldatm-author-agent.permission-policy.md) governs the Claude path. AC-CA6 holds the options to it. The scripted loop's policy (approved 2026-12-19) is unchanged. `cas-guard`'s checker runs at each wave's gate.

## 9. Risks

| Risk | Score **[estimate]** | What holds it |
|---|---|---|
| The merge changes an ending that no test covers | 6: likely 2, impact 3 | The characterization tests are written first (AC-CA9.2); AC-CA1.2 forbids changing an assertion. A path no test covers is listed in the plan before the merge, and the owner decides whether it gets a test |
| A pre-move pause can't be resumed | 3: unlikely 1, impact 3 | DR-CA3, and one test per form of `session_id` |
| The SDK's message shapes differ from the fakes | 4: possible 2, impact 2 | The fakes are typed with the SDK's exported types, so an SDK upgrade that changes a shape fails the typecheck (cas-eval). A live run checks it, and is the owner's to start |
| The eval binding isn't updated with the move, and the evals miss `tools-sdk.ts` | 4: possible 2, impact 2 | AC-CA2.5 names the two lines in the change. The owner edits them |
| The viewer matches a Claude run's two sources wrongly and shows a turn twice or not at all | 4: possible 2, impact 2 | AC-CA10.2: unmatched rows are shown and counted, never dropped. A fixture run with both sources is in the viewer's tests |
| R1 of the foundation: the evals' version id doesn't cover the app's behaviour code | 6, carried | Unchanged. The run card's commit pins it. The move does change `version_files`, so a new version follows anyway |

## 10. Deferred, with what brings each back

| Item | Comes back when |
|---|---|
| A non-Claude loop, and a provider receiving run files | Track A, step 2. The owner names the provider and accepts its data terms |
| The pause helper storing an adapter's token as its own field | Not planned. The token rides in `session_id`, as the foundation built it |
| The run card on the skill path | The next change to the helpers (foundation §8.4) |
| A live run of the Claude adapter | The owner starts it. The usage limit was raised on 2026-12-19 (AP07) |

## 11. Traceability

| Item | Criteria | ADR rule | Fitness functions |
|---|---|---|---|
| A1 | AC-CA3, AC-CA6, AC-CA7 | 0028: 1, 7, 8, 9, 10, 11 | FF-28.7, FF-28.8 (existing), FF-28.13 (proposed: DR-CA1, row by row, against a faked `query()`) |
| A2 | AC-CA1, AC-CA2.2 | 0028: 9; 0027: 9 | FF-28.10 (proposed: one driver) |
| A3 | AC-CA5 | 0027: 5 | FF-27.x (existing, over the new rows) |
| A4 | AC-CA4 | 0028: 2, 13 | FF-28.4 (existing), FF-28.12 (proposed: the suite passes for the Claude adapter) |
| A5 | AC-CA2.1, AC-CA2.3 to AC-CA2.5, AC-CA8 | 0028: 4, 5, 6, 14 | FF-28.1 (existing, empty list), FF-28.3 (existing), FF-28.11 (proposed: vendor words) |
| A6 | AC-CA10 | 0027: the reader rule | The viewer's tests, `viewer/test_build_viewer.py` (`CQ-CA8`) |
| The checks | AC-CA9 | – | The gate |

## 12. Non-goals

- No second model, and no new provider receives anything.
- No change to what the Claude agent may do: no tool, rule, guard, prompt or cap changes.
- No change to any helper under `tooling/ldatm-skills-bundle/`, so no new eval version from the helpers. The move of `tools-sdk.ts` does start one (A5).
- No change to `tools.ts`, `plan-schema.ts` or `prompts/`.
- No stage runner, no checkpointer, no console.
- No live run, no device, no simulator.

## 13. Clarify

### 13.1 Questions for the owner

Asked one at a time, each with a recommended answer.

- **`CQ-CA1` — A pre-move pause. Answered 2026-12-20: "Keep them resumable".** Six runs hold a pause written before this step. The options were to keep them resumable by reading a bare `session_id` as the Claude loop's (DR-CA3), which was recommended, or to refuse them after the move and say so in the log. DR-CA3 and AC-CA3.5 stand as drafted.
- **`CQ-CA2` — The run viewer. Answered 2026-12-20: "Move it now".** The options were to leave it reading the SDK transcript until step 2, which was recommended, or to move it now. A6 is in, with AC-CA10 and DR-CA4. The viewer reads two sources for a Claude run, because the events file keeps no tool result, tokens or cost.
- **`CQ-CA3` — The intake agent. Answered 2026-12-20: "Own seam".** The options were a seam type the driver calls (§7, change 4), which was recommended, or the Claude adapter's first segment, which would hide its spend from the driver. AC-CA7 and §7, change 4, stand as drafted.

### 13.2 Drafting decisions, confirmed by the owner at SPEC-OK, 2026-12-20

- **`CQ-CA4`.** AC-AP7.7 ("an adapter writes no file") is read as "no file in the run folder or this repository". The SDK's transcript under the config folder is written as today.
- **`CQ-CA5`.** `guard-probe.ts`, `intake-cli.ts` and `transcript-spend.ts` move with the five named files, though the foundation named only five. Each would otherwise import an adapter from outside one, or read a vendor's format outside the adapter.
- **`CQ-CA6`.** No new ADR. ADR 0028 carries a dated note when the port leaves draft (§4.1). The intake seam is added while the port is a draft, so rule 2 allows it.
- **`CQ-CA8`.** The viewer's tests are outside `test_gate` and CI today (found at the foundation's `AP96`). Each wave that changes the viewer runs them at its gate. Chaining them into `test_gate` is the owner's change to `.sdd/binding.toml`, and the task list offers it with the exact text, as `AP12` did.
- **`CQ-CA7`.** The characterization tests of AC-CA1.3 are a new test file, committed before the move, and kept after it. They are the parity check, so they are not deleted when the move is done.
