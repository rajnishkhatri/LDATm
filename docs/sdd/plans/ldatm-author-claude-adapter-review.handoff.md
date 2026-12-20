---
type: plan
title: 'Review hand-over: track A, step 1 (Stage 7), findings for the fix session'
description: >-
  Stage-7 code review of track A, step 1 (the Claude loop behind the Author
  port, one driver), commit c90ab87 on main at 0ed93bc, at level high. Fourteen
  findings, most severe first: five bugs this change adds, one that predates
  it, and eight nits. Each names its file and line, what is wrong, a failing
  scenario, its severity, and whether the fix touches signed text or an
  existing test's assertion. Read with the task list; no code was changed.
tags: [sdd, review, mobile-test-automation, ldatm, author, agent-sdk, ports-and-adapters, track-a]
---

# Review hand-over: track A, step 1

**Date:** 2026-12-20. **Range:** `0ed93bc..c90ab87` (one commit, `c90ab87`), branch `spec-track-a-claude-loop`, worktree `.claude/worktrees/track-a-claude-loop-spec`. **Level:** `code-review` at `high`. No code, test or signed text was changed by this review.

**Read with:** [the task list](ldatm-author-claude-adapter.tasks.md) (its "Wave 7" section holds the twelve open readings, which are not repeated here), [the spec](../specs/ldatm-author-claude-adapter.spec.md) and [the plan](ldatm-author-claude-adapter.plan.md). Paths below are under `tooling/ldatm-app/` unless they start with `docs/`. Line numbers are at `c90ab87`.

**Counts:** 5 bugs this change adds, 1 bug that predates it, 8 nits, 14 in all. Findings 1 to 5 are the ones to fix before the pull request. Findings 5, 6 and 14 came from a second pass over the hunks no first-pass finding touched. Readings 1 and 10 of the task list (the doubled tool calls in the viewer, and FF-27 over the Claude adapter's model rows) are the owner's next piece of work and are not reported.

## Findings

### 1. A tool call made after the adapter stopped itself runs its helper (bug this change adds)

- **Where:** `src/adapters/claude-sdk/loop.ts:181-185` (the host's `stopped` and `onRefused`), `src/stages/drive.ts:256-258` (the handler's late check).
- **What is wrong:** the adapter's host calls a tool "stopped" when the adapter's own abort controller has fired. That happens on the time cap (`loop.ts:213-216`) and on `cancel(runId)` (`loop.ts:359-364`). It hands such a late call to the dispatcher with no signal (`onRefused`, `loop.ts:184`). The driver's handler counts a call as late only when the driver itself has ended the segment: `seen.ended` is set, or the driver's own `stop` signal has aborted (`drive.ts:258`). The adapter's time cap touches neither, so the handler runs `callTool` and the helper spawns. Meanwhile the model is told "`<name>` was not run: the run already ended" (`tools-sdk.ts:357-362`). The runner refused such a call without a spawn and listed it with exit 2.
- **A second effect of the same gap:** after the time cap fires, a call already in flight that completes normally still reaches `onResult` (`drive.ts:280-300`). A `terminal` or `paused_review` result then sets `seen.ended`, and `seen.ended` beats the adapter's `stop_loss_minutes` (`drive.ts:394`). In the runner the first ending won, so the run ended `stop_loss_minutes`.
- **Failing scenario:** the time cap fires while the SDK runs two tool calls from one assistant message. The second handler starts after the abort (the SDK can still call it; `runner.test.ts`'s "resolve_studio … refuses the next call" plays the same case for a driver halt). If it is `act`, the device is tapped after the stop-loss. If it is `finalize` and it exits 0, `seen.finalized` makes the run `authored`, exit 0, where today's run ends `stop_loss_minutes`, exit 3. `agent-session.json`'s `tool_calls` shows the helper's real exit code instead of 2. No test plays a call after `clock.fire()`: the three wall-clock tests in `runner.test.ts:492-570` make none, and CA32 (`claude-loop.test.ts:135`) checks only the host's side.
- **Fix:** make the driver see the loop's stop. For example, the adapter's `onRefused` passes `stop.signal` (already aborted) as the dispatcher's `signal`, and the handler returns `late` when `loopStop?.aborted` is true, as it does for its own stop. Then add a parity-style test: the time cap fires, then the fake calls `act` and `finalize`; expect no spawn, `tool_calls` exit 2 for both, and `stop_loss_minutes`. For the second effect, decide whether a result that lands after the loop's stop may still end the run; today's rule is that the first ending wins.
- **Signed text or an existing assertion:** neither. `ToolDispatcher.call` already takes a `signal` (the owner's accepted port field). New tests only.

### 2. After a read segment ends on a deferred ask, the device segment recalls the wrong call (bug this change adds)

- **Where:** `src/stages/drive.ts:551` (`next`), `drive.ts:485` (`({ before, token } = segmentRead)`), and from there `loop.ts:136-139` and `loop.ts:210` (the recall prompt's id), and `drive.ts:630` (`repause`'s `--tool-use-id`).
- **What is wrong:** when a read segment ends `paused`, kind `ask` (the model called `ask` with a changed input and the gate deferred it), `readSegment` returns the read's own token. That token's `open.callId` is the read segment's newly deferred call, and its `open.id` is `""` (`loop.ts:313-320`). `prepareResume` keeps that token for the device segment. The runner kept `prior.deferredId`, the first paused call from `pause-state.json` (`runner.ts` at `0ed93bc`, `readSegment` spreads `...paused`, and `prepareResume` keeps `deferredId`). The FA44 test says the same in its message: "the first paused call is still the one to recall".
- **Failing scenario:** a run paused on `toolu_01`. `--resume` finds `to_read`. In the read segment the model calls `ask` with a changed input, so the gate defers `toolu_09`, and the segment ends `success`, `tool_deferred`. Today that counts as sent, so `ask-status` is read again and says `answered`. The device segment's recall prompt now says `toolu_09`; today it says `toolu_01`. If the device segment then ends `tool_deferred_unavailable`, `repause` passes `--tool-use-id toolu_09` with the proposal file that still holds `toolu_01`'s input, so the next `--resume` recalls a call whose input isn't the proposal. FA44 (`runner.test.ts:1502`) stops at `to_read` after the read, so it never reaches the device segment. The parity record doesn't hold the query's prompt (finding 12), so the prompt's id isn't compared either.
- **Fix:** after a read segment, take only the session (the opaque part) from the read's token and keep the paused token's `open` (`id`, `callId`, `callName`). A test: FA44's play with `answered` after the read, asserting the device prompt is `recallPrompt("toolu_01")`, and with a `tool_deferred_unavailable` device result, asserting `repause`'s `--tool-use-id toolu_01`.
- **Signed text or an existing assertion:** neither. AC-CA3.9 ("today's recall prompt for `open.callId`") holds once the token keeps the paused call.

### 3. On the Claude path, tool rows carry the wrong turn (bug this change adds)

- **Where:** `src/stages/drive.ts:244-254` (the driver's `turn` moves only when the sink gets a model row) and `drive.ts:313` (`turn: () => turn` for the tool rows); `src/adapters/claude-sdk/loop.ts:220-246` (model rows held until the next step).
- **What is wrong:** the traced dispatcher stamps each `tool_call`, `tool_result` and `tool_refused` row with the driver's `turn`. That value changes only when the sink receives a `model_turn` or `thinking` row. The adapter holds a turn's words until the next `step` (CA35), and the SDK runs the turn's tools before that. So every tool row carries the previous turn that had words: `0` in the first turn, and the same stale number across turns that have no text or thinking blocks.
- **Failing scenario:** turn 1's message is text plus `observe`. Its `tool_call` and `tool_result` rows say `turn: 0`, and its `model_turn` row, written later, says `turn: 1`. On a run whose turns are mostly tool-only, almost every tool row carries the same stale turn. A reader that joins tool rows to model rows by part and turn (an eval, or a later events-only page) puts each call in the wrong turn. Task-list reading 3 records the order of the rows, not their turn numbers. No test checks a tool row's turn on the Claude path.
- **Fix:** two ways, for the fix session to weigh. (a) In the adapter, flush the held rows before a turn's first tool call reaches the dispatcher. The typed text is already known by then: `words.typed` comes with the message, and `host.call` adds `args.text`. This also changes reading 3's order. A turn with no words still doesn't move the driver's count. (b) Give the driver the turn some other way, which is a port change.
- **Signed text or an existing assertion:** (a) needs neither, though CA35's assertions should be re-read if the flush moves. (b) changes the port, which is out of draft, so it is an amendment to ADR 0028 and the owner's.

### 4. The intake agent writes no model rows, though AC-CA5.2 names its part (bug this change adds)

- **Where:** `src/stages/drive.ts:347` (the driver hands the intake seam a sink that drops every row) and `src/adapters/claude-sdk/intake.ts:31-51` (the seam doesn't read `input.trace`).
- **What is wrong:** AC-CA5.2 says: "For each assistant message the SDK yields, the adapter MUST hand the sink one `model_turn` row per text block and one `thinking` row per thinking block, with the part (`author`, `read` or `intake_agent`)". The intake agent is a Claude query in the adapter's folder, and none of its words reach the events file. Even a seam that wrote rows would lose them, since the driver passes a no-op sink. The task list records this only in `CA41`'s done note ("writes no model rows"). It is not among the twelve open readings, and no owner answer covers it.
- **Failing scenario:** any first start with an earlier run on file. The intake agent runs a model turn, and `run-events.jsonl` holds no `intake_agent` row. An events-only page or an eval can't see what the intake agent said.
- **Fix:** pass the driver's segment sink (`input.rows`, part `intake_agent`) to the seam, and have `runIntake`'s loop emit rows as `loopEvents`' `words` events do in `loop.ts`. Or ask the owner to defer AC-CA5.2's `intake_agent` part.
- **Signed text or an existing assertion:** the code fix needs neither. Deferring the part changes AC-CA5.2, so it goes through `sdd-replan` and is the owner's.

### 5. Typed-text redaction garbles the model rows when a typed value is short (bug this change adds)

- **Where:** `src/adapters/claude-sdk/loop.ts:111` (`redact`), fed by `loop.ts:166` and `loop.ts:242`.
- **What is wrong:** `redact` replaces every typed value as a plain substring, anywhere in a later model row's text, longest value first. A short value matches inside ordinary words. Once a value is replaced, a later, shorter value is also replaced inside the `[typed]` marker it left.
- **Failing scenario:** the agent types `e` into a search field. A later row, "I will tap the result", becomes "I will tap th[typed] r[typed]sult". If `hello` was typed too, the marker `[typed]` itself becomes `[typ[typed]d]`. The model's words, which A3 puts in the events file for the evals and the viewer, can't be read. A quantity of `1` or a one-letter query is a plausible input in a mobile test.
- **Fix:** redact whole occurrences only (on word boundaries, or the value in quotes), never inside a marker already placed, or skip values below a minimum length and say so. Add a test with the values `e` and `hello`.
- **Signed text or an existing assertion:** neither. CA35's two tests use long values and should still pass.

### 6. The intake agent's spend is lost from the caps when its report can't be written (bug that predates this change)

- **Where:** `src/stages/drive.ts:352-367`.
- **What is wrong:** after the intake seam returns, the driver writes `intake-report.json`, logs a failed write, and then reads the spend back from that same file (`intakeUsage(runDir)`). It ignores `ran.usage`, which the seam returned for exactly this purpose (the port's comment: "Taken off the run's caps, as today (AC-26.7)"). The runner did the same, so the behaviour predates this change.
- **Failing scenario:** the run folder refuses the write, for example a full disk or a changed permission. The intake agent spends $0.70, `intakeUsage` finds no report, and the author segment gets the full spend cap. The run can then pass its `stop_loss_usd` by the intake's spend.
- **Fix:** when the write fails, take `ran.usage` off `cap` and `limitMs` directly.
- **Signed text or an existing assertion:** neither.


### 7. A read segment's `tool_deferred` result with no deferred call now leaves the run paused (nit)

- **Where:** `src/adapters/claude-sdk/loop.ts:69-71` and `src/stages/drive.ts:683-690`.
- **What is wrong:** the runner's `classifyRead` counted any `success` without `is_error` or `refusal` as sent, including `tool_deferred` with no `deferred_tool_use`, and it did not check the API-error class. The adapter maps both through DR-CA1 to `fault`, so `readSent` returns not sent.
- **Failing scenario:** a read segment's result is `success`, `stop_reason: "tool_deferred"`, with no `deferred_tool_use`. Today `ask-status` is read again, and a bound answer goes on to the device. Now the run stays paused with exit 5. The same holds for a `success` result, not `is_error`, whose `api_error` classifies as a usage limit. The SDK's documented shapes make both unlikely, hence a nit.
- **Fix:** either map a read start's results as `classifyRead` did, or record the difference as a reading for the owner.
- **Signed text or an existing assertion:** neither.

### 8. The adapter checks a resume token after the helper's `resume` has consumed the pause (nit)

- **Where:** `src/stages/drive.ts:526` (the helper's `resume` runs) and then `src/adapters/claude-sdk/loop.ts:133-137` (`readOpaque`, `TOOL_USE_ID`).
- **What is wrong:** `readOpaque` accepts only `[A-Za-z0-9][A-Za-z0-9_-]{0,255}`. A token it refuses (AC-CA3.4) ends the segment as a `fault`, so the run ends `runner_error`. The helper's `resume` has already removed `pause-state.json` by then, so the run can't be resumed. The runner had no such check and resumed the session.
- **Failing scenario:** a pre-move pause (DR-CA3) whose `session_id` doesn't fit that pattern, for example one that starts with `_` or is longer than 256 characters, passes `prepareResume`'s checks. The run ends `runner_error` with no pause left. SDK session ids are UUIDs, so this is unlikely today.
- **Fix:** check the token's shape in `prepareResume` before `ask-status` and `resume`. For example, a loop capability or a check function the composition root hands in, with exit 2 as for any other refused pause. Or accept the order and say so.
- **Signed text or an existing assertion:** neither.

### 9. FF-28.10 checks for the type's name, not for a call of `run` (nit)

- **Where:** `test/import-rules.test.ts:274-284` (`oneDriverRule`).
- **What is wrong:** AC-CA2.2 says "IF any file under `src/` other than the one driver calls an `AuthorLoop`'s `run`, THEN FF-28.10 MUST fail". The rule looks only for the word `AuthorLoop` outside `adapters/`, `ports/` and `stages/drive.ts`.
- **Failing scenario:** `src/cli.ts` gains `await claudeLoop(sdk).run(segment)`, or `scriptedLoop(script).run(…)`, without naming the type. FF-28.10 passes, and there are two drivers again. A file under `adapters/` that drives another loop isn't looked at either.
- **Fix:** find property-access calls of `.run(` on a value whose type is `AuthorLoop` (the test already has the TypeScript compiler), or on any value built by `claudeLoop(` or `scriptedLoop(`. Add those two bad examples.
- **Signed text or an existing assertion:** the rule and its bad examples change, but no existing expected value does.

### 10. FA42 no longer reads the code that took over from the runner (nit)

- **Where:** `test/ask.test.ts:560`.
- **What is wrong:** FA42 says the app reads no `note` or `typed` field from an answered result. Its file list swapped `runner.ts` for `stages/drive.ts`. The runner's tool-result handling now lives in `src/adapters/claude-sdk/loop.ts` and `src/stages/dispatcher.ts`, and neither is scanned. `loop.ts` couldn't pass the check as written, because it reads `event.typed` from the SDK stream, which is a different field. This is the same kind of weakening as CA31 (task-list reading 6).
- **Failing scenario:** a later change in `loop.ts` that reads `got.helper.stdout`'s `.note` passes FA42.
- **Fix:** scan `loop.ts` and `stages/dispatcher.ts` too, with the regex narrowed to an answered result's fields, or record the reduced scope.
- **Signed text or an existing assertion:** the file list is part of the assertion. AC-CA1.2 allows only entry points, import paths and moved names, so this is the owner's call.

### 11. `stop_loss_minutes`'s minute count is read at the loop's return, not when the cap fired (nit)

- **Where:** `src/stages/drive.ts:668` (`Math.floor(used.activeMs / 60_000)`), with `ms` from `loop.ts:125` and `loop.ts:288`.
- **What is wrong:** the runner wrote the minutes at the moment the timer fired. The driver uses the segment's `usage.ms`, which `loop.ts:288` takes after the abort has settled and after `await transcriptSpend(…)`.
- **Failing scenario:** a cap at 62 minutes, and a transcript read plus abort that take more than the second left in that minute. `failure_reason` says `stop_loss_minutes: 63`, where today it says `62`. The parity tests use a hand clock that doesn't move after the fire, so they can't see this.
- **Fix:** have the adapter record when its cap fired, for example by taking `ms` before the transcript read, or accept the difference and record it.
- **Signed text or an existing assertion:** neither.

### 12. The parity recorder doesn't hold the query's prompt, its options or the events file (nit)

- **Where:** `test/support/claude-run.ts:83` and `:99-116`.
- **What is wrong:** the recorder compares what its header claims: the ending, the five files, every helper spawn with argv and stdin, each tool result's text, and each PreToolUse decision. It doesn't hold the prompt each `query()` got, the options (`maxTurns`, `maxBudgetUsd`, `resume`, `env`), or `run-events.jsonl`, because `claudeRun` is called with no `rows`. So a drift in the recall prompt's id (finding 2), in a segment's caps, or in the Claude path's events rows (AC-CA1.5) passes parity. The plan's §8 ("The model reads different words") is held only for tool results.
- **Failing scenario:** finding 2's run passes parity.
- **Fix:** record `input.prompt` (normalized) and the numeric options in `tracedQuery`. Recording means a re-record of the parity file, which is the owner's (plan §7). Or say in the plan's §8 what parity doesn't cover.
- **Signed text or an existing assertion:** re-recording `test/fixtures/claude-parity.json` needs the owner's yes.

### 13. The driver keeps its own exit-code table beside `exitCodeFor` (nit)

- **Where:** `src/stages/drive.ts:741-748` (`exitCode`); `src/stages/author.ts:84` (`exit = loop.exit`).
- **What is wrong:** before this change the scripted path's exit came from `exitCodeFor(codeForEnding(ending), "loop")` in `src/wire/reasons.ts`. That is the table AP95 checked the README against. The merged driver uses the runner's own table, so there are again two tables to keep in step, which is the drift risk R3 that this step set out to end. They agree today, except for a `terminal` ending whose stored reason derives to `runner_error`, `model_refusal`, `check_unavailable` or an `api_*` code. For those, the stage's end row names that code, but the exit is 3.
- **Failing scenario:** a helper leaves `author-meta.json` with `failure_reason: "no_progress: runner_error …"`, and a tool's `no_progress:` stop copies it (`copiedReason`). The end row says `runner_error`, and the exit is 3, not 1.
- **Fix:** compute the exit with `exitCodeFor(codeForEnding(ending), "loop")` in the driver, then check that the parity file's exits don't change. Or add a test that the two tables agree on every `Ending`.
- **Signed text or an existing assertion:** neither, provided the parity exits stay as they are.

### 14. Typed text named in an earlier turn stays unredacted in that turn's row (nit)

- **Where:** `src/adapters/claude-sdk/loop.ts:221-226` (`flush` at each step).
- **What is wrong:** a turn's rows are flushed at the next step. A value joins `typed` only when an `act` types it. So text the model names in one turn and types in a later turn stays in clear in the earlier turn's row, short of AC-CA5.1's rule. Task-list reading 9 covers a new process, not this case.
- **Failing scenario:** turn 2's text says "Next I'll type demo_user into the username field", and turn 3's `act` types `demo_user`. Turn 2's `model_turn` row holds `demo_user`.
- **Fix:** hold a segment's rows until the segment ends (which trades away live rows), or record that the rule covers the typing turn and later ones only.
- **Signed text or an existing assertion:** a narrower reading of AC-CA5.1 would be the owner's. The code fix needs neither.


## What was checked and found sound

- **Endings, exit codes and reason codes against `runner.ts` at `0ed93bc`** (AC-CA1, DR-CA1). Checked row by row: `classify` against `classifyResult`; `fromOutcome`, `failureReason`, `endedBy` and `exitCode` against `writeEndingMeta`, `endedBy` and `exitCode`; the intake's three endings; `start_record_unavailable`; a record write that turns the exit into 1; `openAsk`'s checks and its `ask-open` argv. Only findings 1, 7, 11 and 13 differ.
- **The driver's resume, read, pause and caps.** These match the runner, apart from findings 2 and 8: `prepareResume`'s order (`ask-status`, read segment, `ask-status`, caps, `resume`); `capsSpent`; the read segment's turn and spend (one turn and an unknown cost with no result); `pauseAgain` before the session record; `repause`'s argv; and spend as `max(reported, earlier)`.
- **The gate, `defer` and resume** (AC-CA3.8, AC-CA3.9, AC-CA6). The `askDeferGate` decisions and texts are unchanged. `ask-status` is spawned twice for an allowed ask, as today: once through `askState` (cached by call id), once by `callTool`. `SKIP_DEFERRED_ON_RESUME` is set on both resume and read starts. The options keep `dontAsk`, the allow rules, the closed-set and read-set guards with `onFailure: "block"`, and `maxTurns`/`maxBudgetUsd` equal to today's `remaining()` (mirror: `permissions.md#dont-ask-mode-dontask`, `hooks.md#block-the-action-when-a-callback-fails`).
- **The parity recorder.** Its "a key never compared" check runs in a top-level `after()`. A failing top-level `after()` hook fails `node --test` on Node 22.14.0, as a scratch check showed (exit 1). Keys are per test file, and node runs each file in its own process, so `process.argv[1]` names the file.
- **The viewer's join** (`build_viewer.py`). Turn numbering agrees with the adapter, since `step` is yielded before `words`. `read_events` skips and counts unknown types, unknown schemas and torn lines. A run with no model rows keeps today's page. No new defect was found beyond the recorded readings 1 to 5.
- **No test besides CA31 (reading 6) and FA42 (finding 10) was found that checks nothing.** FF-28.11, FF-28.12, FF-28.13 and the AC-CA6.1 options test each compare against something independent of the code under test.
