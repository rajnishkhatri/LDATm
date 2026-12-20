---
type: plan
title: 'Tasks: track A, step 2 — the lean loop, in six waves'
description: >-
  Atomic tasks for the plan ldatm-author-lean-loop (PLAN-OK 2026-12-20), shaped
  for an unattended build: one wave per session, at most eight tasks a wave,
  a gate task at the end of each, and every check runnable with no API key
  and no device, seen failing first. Owner gates first. Then six waves:
  readings 1 and 10 of step 1, the shared tool modules and the model client,
  the loop, pause and resume with the conformance suite, the composition root
  with the fixture-mode probe and the fitness functions, and the close. After
  the last wave the track gets one code review session and then one fix
  session. Includes the Stage-4 analyze record with the baseline gates and
  their counts. TASKS-OK 2026-12-20. All six waves (LL10 to LL69) are done,
  2026-12-20, with one case of LL34 parked and no live run. The hand-over
  for the review session is the last section. Review and fixes are next.
  The owner raised the lean folder's line limit from 700 to 900 on 2026-12-20.
tags: [sdd, plan, tasks, mobile-test-automation, ldatm, author, ports-and-adapters, model-neutral]
---

# Tasks: track A, step 2 — the lean loop, in six waves

**Status:** **TASKS-OK — 2026-12-20, by the owner.** Asked whether they accept the task list (item S3 of [the approval sheet](ldatm-author-lean-loop.approval-sheet.md)), the owner first answered "Walk me through it". After a walk-through of the six waves, the limits and what is left to the owner, asked again, the owner answered "Accept the tasks". Agent-drafted the same day from [the plan](ldatm-author-lean-loop.plan.md), PLAN-OK 2026-12-20, and [the spec](../specs/ldatm-author-lean-loop.spec.md), SPEC-OK 2026-12-20. Owner gates `LL01` to `LL09` are answered. The owner then said "Start A2's build now". **Wave 1 (`LL10` to `LL19`) is done, 2026-12-20:** its record is under "Wave 1 (2026-12-20)" at the end of this file. **Wave 2 (`LL20` to `LL29`) is done, 2026-12-20:** its record is under "Wave 2 (2026-12-20)". **Wave 3 (`LL30` to `LL39`) is done, 2026-12-20, with one case of `LL34` parked:** its record is under "Wave 3 (2026-12-20)". **Wave 4 (`LL40` to `LL49`) is done, 2026-12-20, with nothing parked:** its record is under "Wave 4 (2026-12-20)". **The owner raised the lean folder's line limit from 700 to 900 on 2026-12-20, during wave 4:** the question and the answer are in that record. **Wave 5 (`LL50` to `LL59`) is done, 2026-12-20, with nothing parked:** its record is under "Wave 5 (2026-12-20)". **Wave 6 (`LL60` to `LL69`) is done, 2026-12-20, with nothing parked:** its record and the unit's hand-over are under "Wave 6 (2026-12-20)", the last section. The build is finished; no live run was made. One code review session and one fix session follow.

**How to read a row.** `Depends` names the tasks that must be done first. `Lane` is `S` for a task that must run alone and `P` for one that can run beside another `P` task of the same wave. `Pass/fail` is the check, and "Red first" is what is seen failing before the code is written.

## Hard limits

- **No live run.** No task calls a network address, reads a key, or starts a model, a simulator, an emulator, Appium or the launcher. Every `fetch` in a test is a fake.
- **No provider and no model is named** in any file a task writes. The profile table ships with no row.
- **No new package.** `package.json` and the lock file have an empty diff at every gate.
- **The port doesn't change.** `src/ports/` has an empty diff at every gate. A task that seems to need a change there stops and is parked.
- **The driver doesn't change.** `src/stages/` has an empty diff at every gate. The same rule applies.
- **What the eval binding names:** `src/tools.ts`, `src/plan-schema.ts` and `prompts/*` have an empty diff at every gate. `adapters/claude-sdk/tools-sdk.ts` changes only by `LL20` and `LL21`, and the text a model reads from a tool on the Claude path doesn't change: step 1's parity record holds it.
- **The Python helpers' code doesn't change.** One data file beside them gains one name, by `LL52` only.
- **No assertion changes in an existing test,** apart from the two in the viewer test that `LL13` names. A test may change an import path that moved.
- **Nothing from a run enters this repository.** Fixtures, replay files and golden files are written by hand.
- **No `.env` file is read through a shell,** and no task prints a secret or puts one on a command line. Tests use a made-up marker string for the key.
- **The owner's files** change only to the exact text the owner accepted on the approval sheet: `.ldatm/model-profiles.json`, the subjects workspace's `.eval/binding.toml`, `.sdd/binding.toml`, the CI workflow, the permission policies and ADR text.
- **Not touched:** `tooling/ldatm-app/prototype/` and `.claude/launch.json`.
- **Three strikes.** A task that fails three times is parked with a note, and the wave goes on with what doesn't depend on it (tracks plan, R7).
- **One commit per session, on the track's branch.** Nothing is pushed or merged by the build.

---

## Checklist (criteria are measurable)

| Criterion | Measurable? | How |
|---|---|---|
| AC-LL1.1 to AC-LL1.9 | Yes | `cli-loop.test.ts`: each refusal's exit code, a spawn count of zero and a `fetch` count of zero; the card read back |
| AC-LL2.1 to AC-LL2.11 | Yes | `lean-faults.test.ts` over DR-LL1 row by row; `lean-client.test.ts` with a fake `fetch`, a fake clock and a fake sleep |
| AC-LL3.1 to AC-LL3.5 | Yes | `lean-secrets.test.ts` with a marker string; `lean-profiles.test.ts` for the address rules; the request body read back in `lean-client.test.ts` |
| AC-LL4.1 to AC-LL4.12 | Yes | `lean-loop.test.ts` with a scripted model client; the conformance suite |
| AC-LL5.1 to AC-LL5.8 | Yes | `lean-loop.test.ts`: the dispatcher's call list, the conversation read back; `lean-tool-defs.test.ts` against the golden file |
| AC-LL6.1 to AC-LL6.9 | Yes | `lean-pause.test.ts` with a memory store and a file store in a temporary folder |
| AC-LL7.1 to AC-LL7.6 | Yes | The sink's rows read back in `lean-loop.test.ts`; the events file read back in `e2e-lean.test.ts` |
| AC-LL8.1 to AC-LL8.4 | Yes | `conformance.test.ts`; `git diff --stat` on `src/ports/`; `import-rules.test.ts` |
| AC-LL9.1 to AC-LL9.6 | Yes | `e2e-lean.test.ts` |
| AC-LL10.1 to AC-LL10.3 | Yes | `viewer/test_build_viewer.py` |
| AC-LL10.4 | Yes | `stage-claude-model-rows.test.ts` |
| AC-LL11.1, AC-LL11.3, AC-LL11.4 | Yes | `import-rules.test.ts`; `packages.test.ts` |
| AC-LL11.2 | By reading | No word list can name every provider. The gate tasks read the diff for one |
| AC-LL11.5 | By reading, and by the gate | The gate runs with no key and a fresh config folder; a test that reached the network would fail there |

---

## Owner gates (no code)

**All nine were answered by the owner on 2026-12-20,** on the approval sheet. The last column holds the option the owner chose, word for word. No answer was a "no", and no default changed, so no task changed. The build never picks the other branch of a choice by itself.

| Id | Gate | Approval sheet | Owner's answer, 2026-12-20 |
|---|---|---|---|
| LL01 | The spec is accepted | `S1` | "Accept the spec" |
| LL02 | The plan is accepted | `S2` | "Accept the plan" |
| LL03 | This task list is accepted | `S3` | First "Walk me through it"; after the walk-through of the six waves, the limits and what is left to the owner, asked again: "Accept the tasks" |
| LL04 | ADR 0030 is accepted | `S4` | "Accept ADR 0030" |
| LL05 | The permission policy is approved | `S5` | "Approve the policy" |
| LL06 | `tools-sdk.ts` may change, and the eval binding's two lines take the proposed text | `E1`, `F2` | E1: "Accept the move". F2: "Accept, in the last wave" |
| LL07 | The stage contract table gains one name | `E2` | "Accept the new name" |
| LL08 | `.ldatm/model-profiles.json` is created with the proposed text | `F1` | "Create it as written" |
| LL09 | The clarify defaults stand, or the owner's changes are written into the spec | `C1` to `C12` | Every default stands. C1: "Keep 'lean'"; C2: "In this repository"; C3: "One file in the run folder"; C4: "End the run"; C5: "Fixtures only by default"; C8: "In the viewer"; C9: "No recorder now"; C10: "Accept the numbers"; C11: "Yes, always 'replay'"; C12: "Yes, require the date". C6 is E1 and C7 is E2 |

---

## Wave 1 — re-grounding, and readings 1 and 10 of step 1

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| LL10 | **Re-ground and baseline** (tracks plan, R9). On the build's branch: run `test_gate` with no key, `check_gate`, the typecheck, both `cas` checkers and the OKF lint. Probe every path and export of the Stage-4 record's grounding table. Read how the driver sets the turn its tool rows carry, and how the pause helper stores `--tool-name`. Append a dated note with the counts and anything that differs | LL01–LL09 | S | AC-LL11.5 | All exit 0. The note names the commit, the counts, and each difference from the Stage-4 record. A difference that breaks a later task is parked with that task named **Done 2026-12-20:** on `6c44436`, which is `1e56cb8` with `origin/main` (`6810412`) merged in. All exit 0, and the counts equal the Stage-4 record's: 16 helpers, 335 app tests, 33 viewer tests. Every path and export of the grounding table is as recorded. One difference reaches a later task: the driver moves its turn only when a model row is written, so one case of `LL34` can't pass with the port as it is. The wave's note names it for wave 3 |
| LL11 | **The viewer's pairing cases.** `viewer/test_build_viewer.py`: (a) a lone events call and a lone transcript call, same segment, part, name and input, show as one call and `unmatched` drops by two; (b) the inputs differ, so both show; (c) two same-name pairs are made in order; (d) the transcript's `act` input holds typed text and the events row holds `[typed]`, and they pair; (e) the calls are in different segments, so both show; (f) a call joined by id is as today | LL10 | S | AC-LL10.1, AC-LL10.2 | **Red first:** (a), (c) and (d) fail on today's code; (b), (e) and (f) pass on it **Done 2026-12-20:** six tests, `test_ll11_a_…` to `test_ll11_f_…`. Red on today's code: (a), (c) and (d) failed, 3 of 39; (b), (e), (f) and the 33 existing tests passed |
| LL12 | **The second pass.** `viewer/build_viewer.py`, `join_events`: plan §3.7. Update the file's header comment where it describes `unmatched` | LL11 | S | AC-LL10.1, AC-LL10.2 | The six cases pass **Done 2026-12-20:** `pair_lone_calls` and `as_recorded` in `build_viewer.py`, called from `join_events` before its rows are placed. 39 of 39 pass. The header comment names the second pass |
| LL13 | **The one test that recorded today's double showing.** `test_ca61_with_both_sources_…`: its `act` pair now shows once, and its count and its note's number change with it. No other assertion in the file changes. If the `ldatm-view` skill's text states the old count rule, change that sentence in the bundle and sync the copies | LL12 | S | AC-LL10.3 | The viewer's tests all pass. `git diff` on the test file shows the new cases and those assertions only. `skill_sync.py check` exits 0 **Done 2026-12-20:** three assertion lines of that test changed: the pair, the count (3 to 1) and the note's number. The diff also holds one change this task didn't name, to the fixture method `both()`: the wave's note, choice 1. The `ldatm-view` skill's sentence still holds, so the skill isn't changed. 39 of 39 pass; `skill_sync.py check` exits 0 |
| LL14 | **Reading 10.** New `test/stage-claude-model-rows.test.ts`: plan §3.8. A faked `query()` sends text, thinking and a tool use; the run goes through the author stage and the real events writer; the `model_turn` and `thinking` rows are checked against FF-27.2, FF-27.3 and FF-27.5, with their part and turn, and with typed text shown as `[typed]` | LL10 | P | AC-LL10.4 | **Red first:** each check is run against a bad example and fails on it: a row with a field too many, a segment with no end row, a row that holds the typed text. Then the test passes on the real rows. If it fails on the real rows, that is a finding: the assertion stays, marked `todo` with its reason, and the wave's note reports it **Done 2026-12-20:** red first: the check for a field too many was handed its bad example and failed the test (`row 4: model_turn has no field extra`). The test keeps a bad example of each rule, and each check finds its fault there. It passes on the real rows, so there is no finding and no `todo` |
| LL19 | **Gate.** `test_gate` with no key, `check_gate`, the typecheck, both `cas` checkers. `git diff --stat` is empty for `src/`, `package.json` and the lock file. Commit | LL11–LL14 | S | AC-LL1.9 | All exit 0. The note records the counts: app tests 335 plus the new ones, viewer 33 plus the new ones **Done 2026-12-20:** all exit 0. App tests 336 (335 and 1), viewer 39 (33 and 6), 16 helpers. `git diff` is empty for `src/`, `package.json` and the lock file. Committed |

## Wave 2 — the shared tool modules and the model client

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| LL20 | **Move the tool shapes.** New `src/tool-shapes.ts` holds the zod shapes and strict schemas of `adapters/claude-sdk/tools-sdk.ts`, which now imports them. New `test/tool-shapes.test.ts` | LL19, LL06 | S | AC-LL5.2, AC-LL1.9 | **Red first:** the new test imports a module that doesn't exist. Then: it passes; `claude-parity.test.ts`, `tools-sdk.test.ts` and `options.test.ts` pass with import changes only; the new file imports zod and nothing from an adapter **Done 2026-12-20:** red first: `tool-shapes.test.ts` didn't compile, for the missing module. `src/tool-shapes.ts` holds the shapes, the strict schemas and `askSchemaFor`, and imports zod only. `tools-sdk.ts`, `defer-probe.ts`, `read.test.ts` and `tools-sdk.test.ts` each changed one import; `claude-parity.test.ts` and `options.test.ts` needed no change. 340 app tests pass (336 and 4). Choices 1 to 3 of the wave's note |
| LL21 | **Move the result wording.** New `src/tool-text.ts` holds the function that words a helper result for a model, with the refusal advice, and three fixed wordings the lean loop needs: a paused call, a call not run, a refused input. `tools-sdk.ts` imports the function | LL20 | S | AC-LL5.6 | **Red first:** a test of the three new wordings fails. Then: `claude-parity.test.ts` passes unchanged, which holds every tool-result text the Claude path hands a model **Done 2026-12-20:** red first: `tool-text.test.ts` didn't compile, for the missing module. `src/tool-text.ts` holds `toolResultText` and the three wordings. `claude-parity.test.ts` and the parity file have an empty diff, and every test file's own parity comparison passes. 345 pass. Choices 4 and 5 |
| LL22 | **Move the typed-text redaction.** New `src/typed-redaction.ts`; `adapters/claude-sdk/loop.ts` imports it | LL19 | P | AC-LL7.3 | The Claude loop's redaction tests pass with an import change only **Done 2026-12-20:** red first: a new `typed-redaction.test.ts` didn't compile, for the missing module. `redactTyped` is in `src/typed-redaction.ts` and `loop.ts` imports it. `claude-loop.test.ts` and `review-fixes.test.ts` reach it through the adapter, so they needed no change at all. 348 pass |
| LL23 | **The numbers and the profile table.** `src/wire/limits.ts`: DR-LL7's numbers and `DEVICE_WORDS`. New `src/adapters/lean/profiles.ts` and `test/lean-profiles.test.ts`. New `.ldatm/model-profiles.json` with the accepted text | LL19, LL08 | P | AC-LL1.2, AC-LL3.3, DR-LL2 | **Red first:** a bad example of each rule of DR-LL2 is refused with its row and field named: a missing field, a field too many, `http` to a host that isn't loopback, a query in the address, a duplicate name, the name `replay`, a negative price, a non-loopback row with no key variable. The shipped table reads as zero rows **Done 2026-12-20:** red first: `lean-profiles.test.ts` didn't compile, for the missing module and the missing numbers. Thirty bad rows are each refused with the row and field named, the eight of this row among them. `.ldatm/model-profiles.json` is the accepted text, 30 bytes with its newline, and reads as zero rows. `LOOP_NAMES` is not changed: that is `LL51`. 354 pass. Choices 6 to 10 |
| LL24 | **The fault table.** New `src/adapters/lean/faults.ts` and `test/lean-faults.test.ts`: DR-LL1 as data, the retry decision, and the reason line | LL19 | P | AC-LL2.1–AC-LL2.8, AC-LL2.11 | **Red first:** one case per row of DR-LL1. A reason line built from a body that holds a marker string doesn't hold the marker. A code with a space or 65 characters is left out **Done 2026-12-20:** red first: `lean-faults.test.ts` didn't compile, for the missing module. One case or more for each row of DR-LL1; a marker in an error body is in no reason line; a code with a space, a line break or 65 characters is left out. 358 pass. Choices 11 to 13 |
| LL25 | **The HTTP client.** New `src/adapters/lean/client.ts` and `test/lean-client.test.ts`, with a fake `fetch`, clock, sleep and environment | LL23, LL24 | S | AC-LL2.3, AC-LL2.9, AC-LL2.10, AC-LL3.1, AC-LL3.4, AC-LL4.12 | **Red first:** the body holds exactly DR-LL3's fields; the key is in one header and nowhere else; a 503 then a 200 gives one reply after two attempts; three 503s give `retries_exhausted` after exactly three; `Retry-After: 600` waits 60 s, and less when the deadline is nearer; an attempt that never answers ends at the timeout; a redirect isn't followed; a body over the size cap is `bad_response`; `chat` never throws **Done 2026-12-20:** red first: `lean-client.test.ts` didn't compile, for the missing module. Fifteen tests, each case of this row among them. Then the compiled client was broken on purpose in sixteen ways: fifteen failed a test, and the sixteenth showed a redirect check written twice, which was cut to one. 377 pass with `LL26`. Choices 14 to 20 |
| LL26 | **The replay stand-in.** New `src/adapters/lean/replay.ts`; cases in `test/lean-client.test.ts` | LL25 | S | AC-LL9.1, DR-LL5 | **Red first:** replies come back in order through the real client; a file that isn't schema 1 is refused; a call past the last reply gives a fault with reason `replay_exhausted` **Done 2026-12-20:** red first: the same file didn't compile, for the missing `replay.js`. Four tests: replies in order through the real client, a 503 in the file retried by it, `replay_exhausted` after one attempt, and fifteen bad files refused. 377 pass. Choices 21 and 22 |
| LL29 | **Gate.** As `LL19`, and: `git diff --stat` is empty for `src/ports/`, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `package.json` and the lock file. Commit | LL20–LL26 | S | AC-LL8.3, AC-LL11.3 | All exit 0 **Done 2026-12-20:** all exit 0, the OKF lint too. 16 helpers, 377 app tests (336 and 41), 39 viewer tests, 101 files for both `cas` checkers. `git diff --stat 527eea6` is empty for the seven paths of this row. Committed |

## Wave 3 — the loop

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| LL30 | **The tool definitions.** New `src/adapters/lean/tool-defs.ts`, `test/lean-tool-defs.test.ts` and `test/fixtures/lean-tool-defs.golden.json` | LL29 | P | AC-LL5.4 | **Red first:** for the eight tools the output equals the golden file; for a read segment's two names it holds two definitions; each description is the one in `TOOL_DESCRIPTIONS`. A changed shape fails the golden comparison **Done 2026-12-20:** red first: `lean-tool-defs.test.ts` didn't compile, for the missing module. `toolDefs(allowed)` in `tool-defs.ts`, 20 lines. Five tests: the eight definitions against the golden file, a read segment's two, five changed sets of definitions that each fail the comparison, each schema closed over its shape's own fields, and a name with no shape. The golden file was written by hand from `src/tool-shapes.ts` before the code ran; its first comparison failed in two places, both a misreading of what the schema library writes (choice 3). 382 app tests pass (377 and 5) |
| LL31 | **The loop: a start, a finish, and the ways a segment ends by itself.** New `src/adapters/lean/loop.ts` and `test/lean-loop.test.ts` with a scripted model client | LL29 | S | AC-LL4.7–AC-LL4.10, AC-LL8.2 | **Red first:** a reply that calls `finalize` ends `finalized` with one model call; a reply with no tool call ends `ended_without_finalize`; a client that throws gives a fault, and `run` doesn't throw; `capabilities()` is as AC-LL8.2 says **Done 2026-12-20:** red first: `lean-loop.test.ts` didn't compile, for the missing module. Then five tests passed on the smallest loop that could pass them: a start, one model call after another, an end on a reply with no tool call, a finish on `finalize`, and one `try` around it all. The four cases of this row are among them, with: later calls of the reply that finalized don't run, and a dispatcher that throws is a fault with the turn that ran |
| LL32 | **Tool calls.** `loop.ts` | LL31, LL30 | S | AC-LL5.1–AC-LL5.3, AC-LL5.5–AC-LL5.8 | **Red first:** arguments that aren't JSON, and an extra field, are answered without a dispatcher call; a name outside the allowed set reaches the dispatcher once; two calls in one reply run in order; the model's next request holds one result per call, in the shared wording; each call id matches the pattern and no two are equal across two segments; a result with `fault` ends the segment **Done 2026-12-20:** red first: five tests added, and four failed on `LL31`'s loop. The fifth, a name outside the allowed set, passed on it, since that loop dispatched everything; it was seen failing later, when the compiled loop was made to check a known name's schema before the allowed set. Then all five passed. Choices 5 to 8 |
| LL33 | **Caps and cancel.** `loop.ts`, with a fake clock | LL31 | S | AC-LL4.1–AC-LL4.6, AC-LL4.11 | **Red first:** `usd: 0` makes no model call; a turn cap of 2 makes exactly two; a spend cap passed by the second reply stops the third; a deadline passed during a tool call dispatches no later call; cancel twice ends `cancelled` once; a reply with no token counts is a fault with `usdMissing`; the spend equals tokens times prices for a made-up row **Done 2026-12-20:** red first: eight tests added, and none passed on `LL32`'s loop: six failed, and two waited for a stop that loop didn't have. Then all passed. Each case of this row is among them, with: the time cap's timer aborts a request in flight, the segment's own signal cancels, a `finalize` that came back after the deadline ends nothing, and zero prices never meet the cap. The clock and the timer are fakes. Choices 9 to 12 |
| LL34 | **Model rows.** `loop.ts` | LL32, LL22 | S | AC-LL7.1–AC-LL7.5 | **Red first:** a reply with text writes one `model_turn` with its part, turn and finish reason; a reply with none writes none, and its tool rows still carry its turn; typed text shows as `[typed]`; a sink that throws on the second row gives a fault with one turn or more; no `thinking` row is written when the reply holds reasoning text **Done 2026-12-20, with one case parked:** red first: six tests added; five failed on `LL33`'s loop, which wrote no row, and then passed. **Parked: "a reply with none writes none, and its tool rows still carry its turn",** the second half of AC-LL7.4. A reply with no text writes no row (AC-LL7.2) and the loop may write no `thinking` row (AC-LL7.5), and the driver moves the turn its tool rows carry only when the sink gets one of those two rows. So the case needs a change under `src/ports/` or `src/stages/`, which the hard limits rule out. The sixth test holds it, marked `todo` with this reason: it fails today, with the tool row carrying the turn before. "A reply with none writes none" is built and tested. A reply that holds text writes its row before its first call is dispatched, so its tool rows carry its turn. Choices 13 to 15 |
| LL35 | **Faults from the client.** `loop.ts` | LL31 | P | AC-LL2.1, AC-LL2.2, AC-LL2.6 | **Red first:** each class the client can return ends the segment with that class and reason, with the turns that ran, and no tool call after it **Done 2026-12-20:** red first: one test added, over sixteen class and reason pairs the client can return; it failed on `LL33`'s loop, which made every client fault a `loop_error`. Then it passed: the class and the reason come back as the client gave them, with the turn and the spend of the reply before, no tool call after, and no second request |
| LL39 | **Gate.** As `LL29`. Commit | LL30–LL35 | S | AC-LL8.3 | All exit 0 **Done 2026-12-20:** all exit 0, the OKF lint too. 16 helpers, 407 app tests (377 and 30): 406 pass and 1 is the `todo` of `LL34`'s parked case; 39 viewer tests; 105 files for both `cas` checkers. `git diff --stat d379a16` is empty for the seven paths of `LL29`'s row. Committed |

## Wave 4 — pause, resume, read, and the conformance suite

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| LL40 | **The state store.** New `src/adapters/lean/state.ts`: the store type, a memory store, a file store, the saved shape and its hash. Cases in new `test/lean-pause.test.ts` | LL39 | S | AC-LL6.7, DR-LL4 | **Red first:** the file store leaves exactly one file, mode `0600`, and no temporary file; a save that fails leaves the earlier file whole; a text that isn't schema 1 doesn't load **Done 2026-12-20:** red first: `lean-pause.test.ts` didn't compile, for the missing module. `state.ts` holds the store type, `memoryStore()`, `fileStore(runDir)`, the saved shape, `opaqueOf(text)` and `loadSaved(store, opaque, label)`. Six tests: one file of mode `0600` with no temporary file, replaced by a rename; a temporary file left behind with a wider mode; a save that fails; the memory store; the opaque part; and twenty stores that don't load, a schema 2 text among them. `leanLoop` now takes the store, so the loop test's world moved to `test/support/lean-world.ts` with no assertion changed. Choices 1 to 4 of the wave's note |
| LL41 | **Pause.** `loop.ts` | LL40 | S | AC-LL6.3, AC-LL6.4, AC-LL6.9 | **Red first:** a `paused` result saves once and returns the kind and a token whose `opaque` is the name and the hash; a later call of the same reply isn't dispatched and is answered not run; a store that throws gives a fault with reason `state_write`, not a pause; the token holds no conversation text **Done 2026-12-20:** red first: six tests added; four failed on wave 3's stand-in, which answered every pause with a `state_write` fault. The other two, a store that throws and a pause that came back after the deadline, passed on it; each was seen failing later, when the compiled loop was broken on purpose. Then all six passed. A finalize that awaits review pauses the same way. Choices 5 to 7 |
| LL42 | **Resume.** `loop.ts` and new `src/adapters/lean/prompts.ts` | LL41 | S | AC-LL6.1, AC-LL6.2, AC-LL6.5, AC-LL6.8 | **Red first:** a new adapter object with the same store resumes, and its first request ends with the recall prompt holding the paused call's id; a token from another label, a missing conversation and a changed conversation each give a fault with no model call **Done 2026-12-20:** red first: six tests added, which didn't compile, for the missing `prompts.js`. With `prompts.ts` written, its own test passed and the five resume tests failed on the stand-in. Then they passed, apart from the read half of the faults test, which waited for `LL43`. The faults test holds eight bad starts, each one change to a good one, for a resume and for a read. A pause in a file store is resumed by a new adapter object over a new store object. Choices 8 to 12 |
| LL43 | **Read.** `loop.ts` | LL42 | S | AC-LL6.6 | **Red first:** a read start's request ends with the read prompt and offers only the dispatcher's allowed names; a read that ends without a pause leaves the saved text as it was; one that ends paused returns a new `opaque`; its model rows carry the part `read` **Done 2026-12-20:** red first: three tests added; two failed on a read start that still gave a fault, with the read half of `LL42`'s faults test. The third, a resume after a read that didn't pause, passed on it and was seen failing when the compiled loop was broken on purpose. Then all passed. Choices 13 and 14 |
| LL44 | **The conformance suite.** New `test/support/lean-scenarios.ts` (plan §3.6); `test/conformance.test.ts` gains FF-30.1 | LL43, LL35 | S | AC-LL8.1 | **Red first:** the suite is run over the lean adapter wrapped by each of the three broken wrappers and fails for each. Then it passes for the lean adapter in all eight scenarios **Done 2026-12-20:** red first: `conformance.test.ts` didn't compile, for the missing `lean-scenarios.js`. One test, whose title holds `FF-30.1`: the suite over each of the three broken wrappers names that wrapper's fault; a factory whose read scenario never pauses is found; then the suite returns no problem for the lean adapter, two adapter objects were made for `pause_resume`, and the real `fetch` was never called. It passed on its first full run, so the compiled factory and loop were then broken on purpose in fifteen ways: twelve failed this test, and the other three are each caught by the loop's own tests (choice 17). Choices 15 to 17 |
| LL49 | **Gate.** As `LL29`. Commit | LL40–LL44 | S | AC-LL8.3 | All exit 0 **Done 2026-12-20:** all exit 0, the OKF lint too. 16 helpers, 429 app tests (407 and 22): 428 pass and 1 is the `todo` of `LL34`'s parked case; 39 viewer tests; 110 files for both `cas` checkers. `git diff --stat 0ed024a` is empty for the seven paths of `LL29`'s row. Committed as `4fc8c49`. A second commit of the same session holds the owner's change to the line limit, with the same gate run again: all exit 0, the same counts |

## Wave 5 — the composition root, the fixture-mode probe, and the fitness functions

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| LL50 | **`--replay`.** `src/args.ts` and its test | LL49 | S | AC-LL1.6 | **Red first:** the flag is read; a missing value is a usage error **Done 2026-12-20:** red first: `cli-loop.test.ts` didn't compile, for the missing `replay` of `AuthorArgs`. `args.ts` reads `--replay <file>` and the usage line names it. One test: the path is read, the field is left out when the flag is, and the flag with no value is a usage error that exits 2 with zero spawns |
| LL51 | **The `lean` branch.** `src/cli.ts`: plan §3.5. `src/wire/limits.ts`: `LOOP_NAMES` gains `lean`. Cases in `test/cli-loop.test.ts` | LL50 | S | AC-LL1.1–AC-LL1.9, DR-LL6, FF-30.8 | **Red first:** each refusal of AC-LL1.1 to AC-LL1.6 exits 2 with zero spawns, zero `fetch` calls and no events file; a good `--replay` line reaches the gate; with no `--loop` the loop is `claude-sdk`; the card holds the lean label **Done 2026-12-20:** red first: four new tests failed at run time, the first lines being `--loop lean: no such loop; the loops are claude-sdk, scripted`. `cli.ts` has the `lean` branch of plan §3.5 and `LOOP_NAMES` holds `lean`. Twenty refused starts, each with exit 2, zero spawns, zero `fetch` calls, no events file and no key value in a log line (the title holds `FF-30.8`); a good `--replay` line and three good live-mode lines reach the gate; the card. The one existing assertion that names the list, in `lean-profiles.test.ts`, changed with it. Choices 1 to 8 of the wave's note |
| LL52 | **The contract table.** `tooling/ldatm-skills-bundle/_ldatm/schemas/stage-contract.json`: the author stage's `files` gains `lean-conversation.json`. Run the helpers' self-tests | LL49, LL07 | P | AC-LL9.4 | `run_selftests.py` passes with the same sixteen helpers. `skill_sync.py check` exits 0. The diff under the helpers bundle is that one line **Done 2026-12-20:** red first: the probe's folder check failed on `lean-conversation.json`, a file the table didn't list. One line was added to the author stage's `files`, after `deferred-tool-use.json`. `run_selftests.py` passes with the same sixteen helpers, `skill_sync.py check` exits 0, and `git diff --stat` for the helpers bundle is 1 file, 1 insertion |
| LL53 | **The fixture-mode probe.** New `test/e2e-lean.test.ts` and `test/fixtures/lean-probe.replay.json`, on the fixture that FF-28.9 uses | LL51, LL52 | S | AC-LL9.1–AC-LL9.5, AC-LL7.6, FF-30.2 | **Red first:** the story without its finalize reply ends `failed` with `exit_check_failed`. Then the full story: a pause, a resume in a new call, a finish, the outcome `done`; the events file passes FF-27.2, FF-27.3 and FF-27.5; the run folder holds no file the table doesn't list; the `fetch` count on the real network is zero **Done 2026-12-20:** three tests in `e2e-lean.test.ts`; the first's title holds `FF-30.2`. **The red of this row is not as the row words it:** the story without its finalize reply ends `failed` with `runner_error`, not `exit_check_failed`, and the story whose finalize leaves the script out ends with `exit_check_failed`. Both are tests; choice 11 of the wave's note says why. The full story: exit 5 at the ask, a resume in a new call, exit 0 and `done`; FF-27.2, FF-27.3 and FF-27.5 pass and each fails on a bad example; the run folder holds nothing the table doesn't list, and a planted `notes.txt` is found; no variable of the environment is read; the real `fetch` is called zero times. Choices 9 to 13 |
| LL54 | **The caps through the stage.** `test/e2e-lean.test.ts`, with a made-up profile row and a fake `fetch` | LL53 | S | AC-LL9.6 | **Red first:** a run of two segments ends on the spend cap only when the two segments' spends are added; a run ends on the turn cap; both leave an end row with the usage **Done 2026-12-20:** red first: both new tests failed, on the class name the test expected (`budget`; the reason table's class is `cap`). Two tests: a run whose two segments spend 10 and 15 dollars under a cap of 24 ends `stop_loss_usd` before its fourth call of the second segment, and the same second segment after a first one of 2 dollars ends `done`; a run on an endpoint that never stops ends `max_turns` after exactly `TURN_CAP` model calls. Each end row holds the usage. Choices 14 and 15 |
| LL55 | **The source-reading rules.** `test/import-rules.test.ts` | LL51 | P | AC-LL2.9, AC-LL8.4, AC-LL11.1, AC-LL11.4, FF-30.3, FF-30.4, FF-30.6, FF-30.7 | **Red first, each with a made-up bad file:** a second file that calls `fetch`; a lean file that imports the vendor SDK or another adapter; a lean file with a word of `DEVICE_WORDS` outside a comment (the same word in a comment passes); a folder one line over the limit **Done 2026-12-20:** red first: four new tests over rules that found nothing failed, each on its first bad example. Four rules and four tests in `import-rules.test.ts`, one title each for `FF-30.3`, `FF-30.4`, `FF-30.6` and `FF-30.7`. No line was added under `src/adapters/lean/`. Choices 16 to 19 |
| LL56 | **The key never reaches the record.** New `test/lean-secrets.test.ts` | LL53 | P | AC-LL3.1, AC-LL3.5, FF-30.5 | **Red first:** a check that finds the marker when it is planted in a row. Then, across a finish, a pause and each fault class, with the marker as the key's value and inside each error body: the marker is in no file of the run folder and no captured log line **Done 2026-12-20:** one test in `lean-secrets.test.ts`; its title holds `FF-30.5`. The check finds the marker planted in an events row, in a file of a sub-folder and in a log line. Then twelve runs from the command line: a finish, a pause, and ten faults over the five classes. In each, every request carried the marker as the key, to the row's host only, and no file, no log line and no helper argument held it. With the client's guard against an echoed key taken out of the compiled code, the test fails. Choices 20 to 22 |
| LL59 | **Gate.** As `LL29`, with `src/stages/` and `src/ports/` still empty in the diff. Commit | LL50–LL56 | S | AC-LL8.3, AC-LL11.3 | All exit 0 **Done 2026-12-20:** all exit 0, the OKF lint too. 16 helpers, 444 app tests (429 and 15): 443 pass and 1 is the `todo` of `LL34`'s parked case; 39 viewer tests; 113 files for both `cas` checkers. `git diff --stat 1a572e7` is empty for the seven paths of `LL29`'s row. Committed on the branch `claude/track-a2-wave5-f968e9`; the commit's id is in the hand-over note, since a commit can't hold its own |

## Wave 6 — close

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| LL60 | **The README.** `tooling/ldatm-app/README.md`: what the lean loop is, the `--loop lean` and `--replay` lines, how a profile row is filled, and what the loop doesn't do | LL59 | P | AC-LL1 | By reading: each command line in it is one a test runs **Done 2026-12-20:** `tooling/ldatm-app/README.md` has a new section, "The lean loop": what it is, a replayed run, a run against an endpoint with the profile row's fields, the refusals, how a lean run ends, and what it doesn't do. Red first: a check outside the repository ran the built app's `main` for eighteen refused starts and compared each logged line with the README's messages; it failed on a README with one message reworded, one refusal row taken out and one made-up flag, and passes on the real one. The three lean command lines are the ones `e2e-lean.test.ts`, `lean-secrets.test.ts` and `cli-loop.test.ts` run through `main`. Choices 1 and 2 of the wave's note |
| LL61 | **The governance table reconciled.** Search the test titles for each of FF-30.1 to FF-30.8. Fill ADR 0030's Compliance section with the test's file and title for each, as a dated note. The ADR's status is not changed by the build | LL59 | P | AC-LL8.1 | Each id is found in exactly one test title **Done 2026-12-20:** red first: the search reported `FF-30.9` in 0 titles and `FF-28.12` in 2, and all eight ids of ADR 0030 against the ADR as it stood. Each of `FF-30.1` to `FF-30.8` is in exactly one test title. ADR 0030's Compliance section has a dated note with each id's test file and title, and four places where a test differs from the section's table. The ADR's status, its rules and every line outside that note are unchanged. Choices 3 and 4 |
| LL62 | **The eval binding's two lines.** The subjects workspace's `.eval/binding.toml`, lines 15 and 16, to the text the owner accepted. No version is cut | LL59, LL06 | S | AC-LL5.6 | The two lines equal the accepted text, character for character. Nothing else in the file changes. If the gate was answered "no" or "later", the task is skipped and the hand-over says so **Done 2026-12-20:** the gate was answered "Accept, in the last wave". Before the edit, each line was read and held exactly the accepted list less its last three paths. Red first: the comparison with the accepted text failed on both lines. Then lines 15 and 16 were set to the approval sheet's text, taken from the sheet by script, and the comparison passes. A diff against a copy taken before shows lines 15 and 16 and no other. The file still parses. No version was cut and no ledger command was run. The lines before and after are in the wave's note, with choice 5 |
| LL63 | **The live-probe runbook, for the owner.** A short section in the README: add a row, accept the provider's data terms, export the key, run one test with `--fixture-source`, read the events file. No step of it is run | LL60 | S | AC-LL11.5 | By reading. It names no provider **Done 2026-12-20:** the README's last lean section, "A first live probe: the owner's runbook", seven steps: the endpoint and its data terms, the row, the key, one test with `--fixture-source`, the exit code and the events file, what a refused first request may mean, and the estimate against the bill. No step was run. It names no provider and no model. Choice 2 |
| LL64 | **The policy table's record.** In the permission policy, the section "What has and hasn't been verified" gets what the build ran: the checkers, the tests behind each row. The approval line is not changed | LL59 | P | — | By reading **Done 2026-12-20:** the section gained "What the build ran, 2026-12-20": the tests behind each of the fourteen rows, four gaps the build found in a row's own words, the record in the guard skill's form, and what a live run would add. Its status reads provisional, since no request went to a real endpoint. The approval line, the table and every earlier line are unchanged. Choice 6 |
| LL65 | **The architecture log and index.** One dated entry each | LL61 | P | — | The OKF lint reports 0 warnings and 0 failures **Done 2026-12-20:** red first: with one link of the new log entry pointed at a file that doesn't exist, the lint reported 1 warning. One dated entry at the top of `docs/architecture/log.md`, and one dated sentence on ADR 0030's line of `docs/architecture/index.md`. The lint reports 2 bundles, 0 warnings, 0 failures. Choice 7 |
| LL66 | **The hand-over.** A dated note at the end of this file: what was built, parked tasks, choices made in each wave, the open readings carried (spec §11), and what stays unproven | LL60–LL65 | S | — | By reading **Done 2026-12-20:** "Wave 6 (2026-12-20)" below, and under it "The hand-over" |
| LL69 | **The final gate.** As `LL29`, plus the OKF lint. Commit | LL60–LL66 | S | AC-LL1.9 | All exit 0 **Done 2026-12-20:** all exit 0. 16 helpers; 444 app tests, of which 443 pass and 1 is the `todo` of `LL34`'s parked case; 39 viewer tests; 113 files for both `cas` checkers; the OKF lint 0 warnings and 0 failures. `git diff --stat 8f5461f` is empty for `tooling/ldatm-app/src/`, `tooling/ldatm-app/test/`, `prompts/`, the helpers bundle, `package.json` and the lock file: the wave changed six documents and no code. Committed on the branch `claude/track-a2-wave6-768a45`; the commit's id is in the hand-over note, since a commit can't hold its own |

## After wave 6

**One code review session, then one fix session** (tracks plan, R8). The review reads the whole track's diff once, at the level the owner set for the run, and records its findings in this file. The fix session works through them as append-only tasks under a heading "Phase 7 — Convergence", each seen failing first, and ends with the same gate.

**Not in any wave:** a profile row, a key, a call to an endpoint, a device run, cutting the eval version. Each is the owner's, after the run.

---

## Stage-4 analyze (2026-12-20)

Read-only. Run on the branch `claude/spec-a2-lean-loop-a4a3d0`, which is `spec-track-a-claude-loop` at `127996e` with no change.

### Baseline

All run with no key and a fresh config folder. The worktree had no installed packages, so the sibling worktree's `node_modules` was linked in for the run and the link removed after it. The two lock files are equal.

| Gate | Result |
|---|---|
| `test_gate`, part 1: `run_selftests.py` | exit 0. `selftests: PASS`, 16 helpers |
| `test_gate`, part 2: `npm --prefix tooling/ldatm-app test` with both key variables unset | exit 0. 335 of 335 pass; 0 fail, 0 cancelled, 0 skipped, 0 todo |
| `test_gate`, part 3: `viewer/test_build_viewer.py` | exit 0. 33 tests, OK |
| `check_gate`: `python3 tooling/skill-sync/skill_sync.py check` | exit 0. 12 families, 0 drifted, 0 shadow |
| Typecheck: `npm --prefix tooling/ldatm-app run typecheck` | exit 0 |
| `cas_ap_check.mjs --mirror docs/reference/claude-agent-sdk tooling/ldatm-app` | 0 findings, 3 info (`loop.ts:250`, `stream.ts:67`, `claude-run.ts:134`), 0 stale rules, 86 files |
| `cas_guard_check.mjs` on the same folder | 86 files, 0 errors, 0 warnings |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures |

The counts equal the last recorded ones: 16 helpers, 335 app tests, 33 viewer tests.

### Grounding

Every path and export the plan names was probed on the branch.

| Probed | Found |
|---|---|
| The 27 existing files of the plan's §2 (ports, driver, dispatcher, root, `args.ts`, `tools.ts`, `prompts.ts`, `limits.ts`, the Claude and scripted adapters, the conformance suite and its broken wrappers, `world.ts`, the parity test and file, the viewer and its tests, the two resume prompts, the README) | All present |
| The files the plan creates (`src/tool-shapes.ts`, `src/tool-text.ts`, `src/typed-redaction.ts`, `src/adapters/lean/`, `test/e2e-lean.test.ts`, `.ldatm/model-profiles.json`) | None exists, so no name collides |
| `AuthorLoop`, `SegmentInput`, `SegmentOutcome`, `ResumeToken` in `src/ports/author-loop.ts` | Present. `capabilities().spend` takes `estimated`. `usage.usdMissing` exists. `paused` takes `ask`, `review` and `unavailable` |
| `ToolResult.helper`, `.paused`, `.fault` in `src/ports/tool-dispatcher.ts` | Present |
| The driver adds spend for a loop that isn't `reported`; defers an `ask` for a loop with no gate; takes `pauses.recall` | Read in `src/stages/drive.ts` |
| `LOOP_NAMES` in `limits.ts` (line 39); `LOOP_LABELS`, `portCard` and `callsModel` in `cli.ts` | Present |
| `TOOL_DESCRIPTIONS` and `REGISTERED_TOOL_NAMES` exported by `src/tools.ts` | Present |
| `toolShapes` and `authorSchemas` exported by `tools-sdk.ts`; `redactTyped` in the Claude adapter's `loop.ts` (not exported today) | Present |
| zod 4.6.7 exports `toJSONSchema` | Present in the installed package |
| The conformance suite's eight scenarios, and its check that the run folder stays empty | Read in `test/support/conformance.ts` |
| `QueryFn` and the scripted fake in `test/support/world.ts` | Present |
| The two resume prompts hold no vendor's name and no `mcp__` name | Read. The slot is `{{tool_use_id}}` |
| The pause helper stores `--tool-use-id`, `--tool-name` and `--session-id` as given | Read in `author_observe_act.py`. No helper change is needed for a lean pause |
| The contract table's author `files` list; one copy of the file in the repository | Read. No entry for a conversation file |
| The eval binding's lines 15 and 16 | Read only. They name `tools-sdk.ts` under `adapters/claude-sdk/` |
| No `fetch` call and no Node network module under `src/` today | Searched. FF-30.3 starts from zero |
| No new package | None is proposed. FF-28.6 stays as it is |
| Ids `AC-LL`, `DR-LL`, `CQ-LL`, `FF-30.` | Not used anywhere in `docs/` before this package |
| ADR numbers | The highest is 0029. 0030 is free |

### Cross-check

**Spec to tasks.** Every criterion group has at least one task: AC-LL1 `LL50`–`LL51`; AC-LL2 `LL24`–`LL25`, `LL35`; AC-LL3 `LL23`, `LL25`, `LL56`; AC-LL4 `LL31`, `LL33`; AC-LL5 `LL30`, `LL32`; AC-LL6 `LL40`–`LL43`; AC-LL7 `LL34`, `LL53`; AC-LL8 `LL44`, `LL55`; AC-LL9 `LL53`–`LL54`; AC-LL10 `LL11`–`LL14`; AC-LL11 `LL55`, the gates. AC-LL11.2 is checked by reading only.

**Plan to tasks.** Each file of the plan's §2 is created or changed by a named task. Each wave has eight tasks or fewer and ends with a gate.

**Constitution.** No invariant is broken at drafting. The one new abstraction, the model client, is argued in the plan's §1.

**Findings.** None is CRITICAL.

| # | Finding | What was done |
|---|---|---|
| 1 | The package was drafted against a branch that isn't merged. The build will start from `main` after step 1 lands there | `LL10` re-grounds. Stated in the plan |
| 2 | One existing viewer test asserts today's double showing, so reading 1 can't be fixed with every existing assertion kept | AC-LL10.3 names the test, and `LL13` changes only those assertions |
| 3 | `--resume` refuses `--fixture-source`, so a fixture run can't be resumed from the command line | The probe resumes through the stage function, as FF-28.9 does for the scripted loop. No flag rule changes |
| 4 | The spec's AC-LL7.4 needs the turn on tool rows, which the driver's sink sets. How step 1's fix `CAF3` does it was not read line by line | `LL10` reads it, and `LL34` does the same. If it can't be done without a port change, the task is parked |
| 5 | The eval binding's version id may change when a path is added to `version_files`, even before any listed file changes | Stated on the approval sheet. The owner cuts the version once, after the run |
| 6 | `src/tool-text.ts` gains three wordings only the lean loop uses, in a file the Claude arm's version counts | Accepted as the cost of keeping every model-facing word in a named file. Stated on the approval sheet |

---

## The owner's sitting (2026-12-20)

The owner answered all 26 items of [the approval sheet](ldatm-author-lean-loop.approval-sheet.md), one by one, each as its own choice question. The sheet holds every answer in the owner's words. The answers that aren't an owner gate above:

- **P1, new packages:** "Confirm: none".
- **E3, the eval version:** "One version, after the run". The owner cuts it; no task does.
- **F3, `.sdd/binding.toml`:** "Confirm: no change".
- **F4, the CI workflow:** "Confirm: no change". The other option, adding the viewer's tests to CI, was not taken.
- **U1, U2 and U3, what stays unproven:** "Acknowledged", each.

**What changed in these documents with the answers:** the status lines, and the answers themselves. No default changed, so no criterion, task, number or file list changed.

**Not started.** No wave has run. Whether and when the build starts is decided with the other two units.

---

## Wave 1 (2026-12-20)

Built in one unattended session on the branch `claude/track-a2-lean-loop-3c7632`. The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started, and no key was read.

### Where the build started

The plan expected a branch cut from `main` once step 1 was merged there. This branch was cut from `1e56cb8`, the commit that holds the owner's answers, on top of step 1's `127996e`. Step 1 was merged to `main` as pull request #17 the same day. Its merge added one commit this branch didn't have, `d3cb2b2`, which changes one test-support file (`test/support/claude-run.ts`). `origin/main` at `6810412` was merged in as `6c44436` with no conflict, and the baseline was run there.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0, before and after.

| Gate | Before, on `6c44436` | After |
|---|---|---|
| `run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 335 of 335; 0 fail, 0 skipped, 0 todo | 336 of 336; 0 fail, 0 skipped, 0 todo |
| `viewer/test_build_viewer.py` | 33 tests, OK | 39 tests, OK |
| `python3 tooling/skill-sync/skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `npm --prefix tooling/ldatm-app run typecheck` | exit 0 | exit 0 |
| `node tooling/cas-skills-bundle/cas-build/scripts/cas_ap_check.mjs --mirror docs/reference/claude-agent-sdk tooling/ldatm-app` | 0 findings, 3 info, 0 stale rules, 86 files | 0 findings, the same 3 info, 0 stale rules, 88 files |
| `node tooling/cas-skills-bundle/cas-guard/scripts/cas_guard_check.mjs --mirror docs/reference/claude-agent-sdk tooling/ldatm-app` | 86 files, 0 errors, 0 warnings | 88 files, 0 errors, 0 warnings |
| `python3 .claude/skills/okf-curator/scripts/okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

`git diff` against `6c44436` is empty for `tooling/ldatm-app/src/`, `package.json` and the lock file. `npm ci` was run once to install from the lock file; it changed neither file.

**What changed:** `viewer/build_viewer.py`, `viewer/test_build_viewer.py`, one sentence of `tooling/ldatm-app/README.md`, new `test/stage-claude-model-rows.test.ts`, new `test/support/events-rules.ts`, and this file.

### What the re-grounding found (`LL10`)

Every path and export of the Stage-4 grounding table was probed again and is as recorded. `src/` holds no `fetch` call and no Node network module. zod is 4.6.7 and exports `toJSONSchema`. The SDK is 0.3.337. Three things the Stage-4 record left to this task:

1. **How the driver sets the turn on tool rows** (Stage-4 finding 4). The driver keeps one number per segment. It is set only inside the sink's two calls, `modelTurn` and `thinking` (`drive.ts`, `modelRows`), and the traced dispatcher reads it when a call starts (`dispatcher.ts`, `tracedDispatcher`). Step 1's fix `CAF3` did part (a) only: the Claude adapter hands a turn's words to the sink before that turn's first call. Part (b), a turn with no words, was left to the owner, and such a turn's tool rows carry the turn before it.
   - **For wave 3, `LL34`:** a lean reply that holds text can do as `CAF3` does: write its `model_turn` row, then dispatch its calls. A reply with no text can't. AC-LL7.2 gives it no row, and the port has no other way to tell the driver the turn. So the case "a reply with none writes none, and its tool rows still carry its turn", which is the second half of AC-LL7.4, can't pass without a change under `src/ports/` or `src/stages/`, which the hard limits rule out. By Stage-4 finding 4 that one case is parked, and the rest of `LL34` goes on. It is the same open reading as step 1's `CAF3` part (b), and it is the owner's.
2. **How the pause helper stores `--tool-name`.** As given, with `--tool-use-id` and `--session-id`, into the deferred call it writes. No helper change is needed for a lean pause, as recorded.
3. **What the driver means by `callsModel`** (plan §3.5). It chooses the words of two log lines, such as "refused before any model call" or "refused before any loop call". It decides nothing else. So wave 5 sets it `true` for a live-mode lean run and `false` for a replayed one, as the plan says.

**One thing the Stage-4 record missed.** Its finding 2 says one viewer test asserts today's double showing. Two do. `test_ca64_a_build_writes_nothing_into_a_run_folder` builds the same fixture and asserts that the printed count is 3. Choice 1 below is what was done about it.

### Choices made in this wave

1. **`test_ca64_…` keeps its assertion, and the fixture gained a switch.** With the second pass, the fixture `both()` gives a count of 1, so `test_ca64_…`'s `3` would fail. AC-LL10.3 and the hard limits allow assertion changes in `test_ca61_…` only. So `both()` takes `same_act`, off by default. Off, the events row's `act` names another rung than the transcript's, the two calls stay apart, and the count is 3. On, the two inputs are equal, as they were before. `test_ca61_…` now calls `both(same_act=True)` and its three assertion lines changed. `test_ca64_…` isn't edited. **The other way,** for the review or the owner: leave `both()` as it was and change the `3` in `test_ca64_…` to `1`. That is a smaller diff, and it changes an assertion AC-LL10.3 doesn't name.
2. **"Pairs are made in order" is read as: each events row, in file order, takes the first transcript call still free in its group whose input is equal.** The other reading pairs by position only, so one call missing from either source would leave every later call of that name unpaired.
3. **A `tool_refused` row is never paired.** It holds the input's field names and no values, so the rule of AC-LL10.1 has nothing to compare. A call the dispatcher refused on a Claude run may still show twice. This is a reading for the review, not a fix.
4. **The `ldatm-view` skill is not changed.** Its sentence, "A turn or call found in only one source is still shown and counted", still holds. One sentence of `tooling/ldatm-app/README.md` did state the old behaviour ("most tool calls don't match yet") and was changed, though no task names that file in this wave.
5. **The three FF-27 checks are copied, not moved.** `test/stage-author.test.ts` holds them as private functions, and AC-LL1.9 keeps the Claude path's tests unchanged. The new `test/support/events-rules.ts` holds the same three for the new test, and wave 5's `e2e-lean.test.ts` can import them for AC-LL7.6. Two copies are a nit for the review.
6. **The faked `query()` sends SDK-shaped messages through the adapter's own `loopEvents`,** so the stream reader is under the test too. The fields it reads are typed with the SDK's block types; the rest of each message is cast, as `claude-loop.test.ts` does. The run goes through `main` with the contract's exit check set aside, as `AP52` does, because the faked helpers write no author files.
7. **`LL14` holds four bad examples, one more than the task lists:** a `thinking` row with a field too few.
8. **The OKF lint was run at the gate,** though `LL19`'s row doesn't list it.

### Parked

Nothing in this wave. One case of `LL34` is named above for wave 3.

### What stays unproven

The second pass is proven on hand-written fixtures only. The subjects workspace on this machine holds no run with both an events file with model rows and an SDK transcript, so the old and the new page could not be compared on a recorded run. The first live Claude run after this is the first real check of reading 1.

### What wave 2 must know

- The worktree has `node_modules` from `npm ci`. It is not committed.
- The counts to start from: 16 helpers, 336 app tests, 39 viewer tests, 88 files for both `cas` checkers.
- `redactTyped` is at `src/adapters/claude-sdk/loop.ts`, not exported. `toolShapes` and `authorSchemas` are exported by `tools-sdk.ts`. Both are as the Stage-4 record says.
- `test/support/events-rules.ts` exists: `fileProblems`, `unended`, `redactionProblems`.
- The checkers' full commands are in the gate table above.

---

## Wave 2 (2026-12-20)

Built in one unattended session on the branch `claude/track-a2-lean-loop-3c7632`, on top of wave 1's commit `527eea6`. The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started. No network address was called and no key was read: every `fetch` in a test is a fake, the key's value is a made-up marker, and every made-up host ends in `.invalid`.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0, before and after. The commands are in wave 1's gate table.

| Gate | Before, on `527eea6` | After |
|---|---|---|
| `run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 336 of 336; 0 fail, 0 skipped, 0 todo | 377 of 377; 0 fail, 0 skipped, 0 todo |
| `viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `npm --prefix tooling/ldatm-app run typecheck` | exit 0 | exit 0 |
| `cas_ap_check.mjs` | 0 findings, 3 info, 0 stale rules, 88 files | 0 findings, the same 3 info, 0 stale rules, 101 files |
| `cas_guard_check.mjs` | 88 files, 0 errors, 0 warnings | 101 files, 0 errors, 0 warnings |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

The 41 new app tests: 4 in `tool-shapes.test.ts`, 5 in `tool-text.test.ts`, 3 in `typed-redaction.test.ts`, 6 in `lean-profiles.test.ts`, 4 in `lean-faults.test.ts`, 19 in `lean-client.test.ts`. One of the three info lines moved with its code, from `loop.ts:250` to `loop.ts:227`.

`git diff --stat 527eea6` is empty for `src/ports/`, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `package.json` and the lock file. `test/claude-parity.test.ts` and `test/fixtures/claude-parity.json` are unchanged too. No existing test changed an assertion: `read.test.ts` and `tools-sdk.test.ts` each changed one import.

**What changed.** New under `src/`: `tool-shapes.ts`, `tool-text.ts`, `typed-redaction.ts`, and `adapters/lean/` with `profiles.ts`, `faults.ts`, `client.ts` and `replay.ts`. Changed under `src/`: `adapters/claude-sdk/tools-sdk.ts`, `adapters/claude-sdk/loop.ts`, one import in `adapters/claude-sdk/defer-probe.ts`, and `wire/limits.ts`. New tests: the six files above. New owner's file: `.ldatm/model-profiles.json`, with the accepted text. And this file.

### Choices made in this wave

**The shared tool modules (`LL20` to `LL22`)**

1. **`src/tool-shapes.ts` imports zod and nothing else,** as the plan's file list says. The table of shapes was checked against `RegisteredToolName`, a type of `tools.ts`; in the new file it is checked as a table of shapes only. That there is one shape per registered tool is still checked: `tools-sdk.ts` indexes the table by each registered name, which doesn't compile if one is missing, and `tool-shapes.test.ts` compares the keys with `REGISTERED_TOOL_NAMES`. **The other way:** a type-only import of `tools.ts` in the new file, which keeps the old check and breaks "imports zod only".
2. **`askSchemaFor` moved with the shapes, and is exported.** No task names it. It picks which of the two ask forms an input is read against, so a refusal names that form's field. The lean loop needs it for AC-LL5.2; left in `tools-sdk.ts` it would have needed a second copy.
3. **`tools-sdk.ts` doesn't hand the shapes on.** The three files that took them from it now import `src/tool-shapes.ts`: `read.test.ts`, `tools-sdk.test.ts`, and `src/adapters/claude-sdk/defer-probe.ts`, a source file the plan's file list doesn't name. **The other way:** `tools-sdk.ts` exports them again, and no importer changes.
4. **`toolResultText(name, result)` gives the text and whether the call failed,** so the rule for "failed" has one copy too. The two other fixed texts of the Claude path's tool server ("was not run: the run already ended" and "failed: … the helper could not run") stay in `tools-sdk.ts`: only the Claude path sends them, and the eval binding still names that file.
5. **The three wordings,** which a test holds word for word:
   - a paused call: `<name> has no result yet: the run paused at this call (tool_use_id <call id>) to wait for a person.`
   - a call not run: `<name> was not run: the run paused at an earlier call of the same reply. Nothing was done for this call.`
   - a refused input: `<name> was not run: its input was refused at <field>: <detail>. Fix the input and call <name> again.`

   The first names the id under the label `tool_use_id`, because the two resume prompts, used unchanged, cite the id under that label. The second is worded for the pause only (AC-LL6.4): AC-LL4.9's calls after `finalize` need no words, as the segment ends with no further model call. The third takes a field and a detail as text, so the file imports no schema library.

**The numbers and the profile table (`LL23`)**

6. **A row for a host off this machine with no `data_terms_accepted` is not a bad table.** DR-LL2 says the date is "required unless the host is a loopback host (AC-LL1.5)", and AC-LL1.5 refuses "the selected row" at the root. If the table check refused such a row, AC-LL1.2 would always fire first and AC-LL1.5 could never be reached. So `profiles.ts` checks the date's form when it is there, and `LL51` checks that the selected row has one. A row off this machine with no `key_env` **is** a bad table, as `LL23`'s row lists it.
7. **A field of the table outside `schema` and `profiles` refuses the table.** DR-LL2 says so for a row only. This is the strict reading, for a file that decides where run content is sent.
8. **A profile keeps the table's own field names** (`base_url`, `key_env`, `usd_per_mtok_in`, …) in code. No second set of names and no mapping.
9. **`DEVICE_WORDS`** is fourteen words in lower case: `ios`, `android`, `iphone`, `ipad`, `simulator`, `emulator`, `appium`, `xcuitest`, `xcuielement`, `uiautomator`, `espresso`, `webdriver`, `simctl`, `adb`. `device` is not one, because DR-LL2 names a field `device_runs`. **For `LL55`:** `ios` and `adb` are short; a search by part of a word would find `ios` in `scenarios`. The rule must match whole words.
10. **A table refusal names the row and the field and repeats no value of the row,** by AC-LL2.11's rule for fault reasons. A field's own name is the one thing it repeats.

**The fault table (`LL24`)**

11. **The quota list is three codes:** `insufficient_quota`, `billing_hard_limit_reached`, `billing_not_active`. A code on it changes only a 429.
12. **The error code is `error.code`, or `error.type`,** whichever first has the shape AC-LL2.11 allows. DR-LL3 says "`error.code` or `error.type`" and no more.
13. **Any 3xx is the redirect row, and its reason is the one word `redirect`,** with no status. **One row is outside DR-LL1:** `replay_exhausted` (AC-LL9.1). The error class `ReplayExhausted` that carries it lives in `faults.ts`, so the client doesn't import the stand-in.

**The HTTP client (`LL25`)**

14. **With no `Retry-After`, the client tries again at once.** AC-LL2.3 says it waits "when the endpoint sends one", and DR-LL7 has no number for a wait of the client's own. **For the review or the owner:** three attempts with no pause between them at an endpoint that is failing. A backoff needs a number the owner hasn't seen.
15. **At the deadline the client stops with attempts left.** A wait is cut to what is left before the deadline, no attempt starts at or after it, and the fault is the last answer's. A call made at or after the deadline makes no request and is `retries_exhausted`, reason `timeout`. The loop's own rule then stands (plan §3.2, step 3): it ends the segment on the time cap whatever the client returned.
16. **Three reasons outside DR-LL1,** each a fixed word: `key_unset` (class `auth`: the row names a variable that is unset or empty, and no request leaves; the root refuses such a start first, AC-LL1.3), `cancelled` (class `other`: the segment's signal aborted; no retry), and `client_error` (class `other`: a handed-in clock or sleep threw).
17. **An assistant turn with no text is sent with `content: null`,** as the endpoint itself sends a reply that holds only tool calls.
18. **A tool call with no id, no name, or arguments that aren't text is a `bad_response`.** Arguments that are text but not JSON are passed on as text, for the loop to answer (AC-LL5.2). **The client decides what "usable token counts" are** (AC-LL4.6): `usage` is on a reply only when both counts are whole numbers, 0 or more. The loop ends the segment when it is missing.
19. **An error code that holds the key's value is left out of the reason,** though it has the allowed shape. Added for AC-LL3.1: an endpoint that echoes the key as its code can't put it in a fault.
20. **An attempt's timeout runs on the handed-in sleep,** raced with the request, so the plan's five things (row, `fetch`, environment, clock, sleep) are all the client takes. The test's fake tells a timeout from a wait by order: the client starts the request and then asks for one sleep. **No real sleep is in the lean folder.** `LL51` builds one in `cli.ts`: it must end early when its signal aborts.

**The replay stand-in (`LL26`)**

21. **When its replies run out, the stand-in throws `ReplayExhausted`,** and the client ends the call there with no retry: class `other`, reason `replay_exhausted`, word for word as AC-LL9.1 says. **The other way:** the stand-in answers with an HTTP error status. The reason would then read `http_<status> replay_exhausted`, and the client would need no line for it.
22. **`REPLAY_PROFILE` is in `replay.ts`:** name and model `replay`, zero prices, no key variable, and the address `http://localhost/replay`, which is never called. **A replay file is read strictly:** schema 1, no field outside `schema` and `replies`, each reply exactly `status`, `headers` and `body`, a status from 200 to 599, headers as texts.

**The wave as a whole**

23. **The lean folder was cut from 455 lines to 401,** after the four files passed: one copy of a small helper, shorter type declarations, and no real sleep. See the line count below.
24. **The OKF lint was run at the gate,** though `LL29`'s row doesn't list it.

### Parked

Nothing in this wave.

### For the review session

- Choices 3, 6, 14 and 21 each have another way that a reader may prefer.
- `pausedCallText` holds the label `tool_use_id`, a vendor's word, in a text the lean loop sends. It is there to match the resume prompts as they stand (plan §1, choice 8).
- `lean-client.test.ts`'s fake depends on the order in which the client starts a request and asks for a sleep (choice 20).
- `tool-shapes.ts` kept its comments as they were, so two of them still speak of the SDK.

### What wave 3 must know

- **The line count.** `src/adapters/lean/` holds 401 lines of `LEAN_ADAPTER_MAX_LINES`' 700, counting every line; 288 of them are code. `client.ts` 156, `profiles.ts` 117, `faults.ts` 78, `replay.ts` 50. That leaves 299 for `loop.ts`, `tool-defs.ts`, `state.ts` and `prompts.ts`. The spec's L1 guessed about 400 for the loop alone. If the four don't fit, the number is the owner's (`CQ-LL10`): park the task that passes it; don't change the number.
- **The client's types** are exported by `client.ts`, as the plan's §3.1 writes them: `ChatMessage`, `ToolCall`, `ToolDef`, `ChatReply`, `ChatInput`, `ModelClient`, and `httpClient(profile, { fetch, env, now, sleep })`. `deadline` is a time on the clock handed in as `now`, not a length. `ToolCall.id` is the endpoint's id.
- **A reply with no `usage` field is AC-LL4.6's case.** A fault's class and reason come back on the reply: `{ ok: false, class, reason }`.
- **For AC-LL5.2:** `authorSchemas[name].safeParse(input)`, and for `ask`, `askSchemaFor(input).safeParse(input)`, both from `src/tool-shapes.ts`. The first issue's path, joined with `.`, or `input` when it is empty, is the field for `refusedInputText`.
- **For AC-LL5.6:** `toolResultText(name, result.helper)` takes the dispatcher's `helper`; `test/ports.test.ts` holds that type equal to the one the function takes.
- **For AC-LL7.3:** `redactTyped(text, typedSet)` from `src/typed-redaction.ts`. The loop keeps the set of texts its segments typed through `act`, as the Claude adapter does.
- **`isRecord`** is exported by `faults.ts`, for the folder.
- **A loop test needs no HTTP:** a `ModelClient` is one function, `chat`.
- Wave 1's note for `LL34` still stands: one case can't pass with the port as it is.

---

## Wave 3 (2026-12-20)

Built in one unattended session on the branch `claude/track-a2-lean-loop-3c7632`, on top of wave 2's commit `d379a16`. The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started. No network address was called and no key was read: the loop's tests use a scripted model client, a fake clock and a fake timer, and no test of this wave holds a `fetch`.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0, before and after. The commands are in wave 1's gate table.

| Gate | Before, on `d379a16` | After |
|---|---|---|
| `run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 377 of 377; 0 fail, 0 skipped, 0 todo | 407 tests: 406 pass, 0 fail, 0 skipped, 1 todo |
| `viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `npm --prefix tooling/ldatm-app run typecheck` | exit 0 | exit 0 |
| `cas_ap_check.mjs` | 0 findings, 3 info, 0 stale rules, 101 files | 0 findings, the same 3 info, 0 stale rules, 105 files |
| `cas_guard_check.mjs` | 101 files, 0 errors, 0 warnings | 105 files, 0 errors, 0 warnings |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

The 30 new app tests: 5 in `lean-tool-defs.test.ts` and 25 in `lean-loop.test.ts`. The one `todo` is `LL34`'s parked case: the test runner runs it, reports that it fails, and doesn't count it as a failure.

`git diff --stat d379a16` is empty for `src/ports/`, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `package.json` and the lock file. No existing file under `tooling/` changed at all: the wave adds five files and edits this one.

**What changed.** New under `src/adapters/lean/`: `tool-defs.ts` and `loop.ts`. New tests: `test/lean-tool-defs.test.ts`, `test/lean-loop.test.ts`, and the golden file `test/fixtures/lean-tool-defs.golden.json`. And this file.

**After the tests passed, the compiled loop was broken on purpose in 42 ways,** one at a time: a cap not checked, a fault's class lost, the endpoint's id handed to the dispatcher, a row written for a reply with no text, and so on. Each one failed a test. One of them first passed: the spend check at the start of a segment, which the check before each model call also covers. A case was added that tells the two apart (choice 9).

### The line count

`src/adapters/lean/` holds **576 lines of `LEAN_ADAPTER_MAX_LINES`' 700,** counting every line: `client.ts` 156, `loop.ts` 155, `profiles.ts` 117, `faults.ts` 78, `replay.ts` 50, `tool-defs.ts` 20. **124 are left** for wave 4: `state.ts`, `prompts.ts`, and pause, resume and read in `loop.ts`. Of `loop.ts`'s 155 lines, 41 are comments. The wave's first complete loop was 162 lines; it was cut to 155 by one-line types and by telling the time cap from a cancel by the stop signal's reason, with no second flag.

### Choices made in this wave

**The tool definitions (`LL30`)**

1. **A definition is built from the registered shape, `toolShapes`, and closed:** a field outside the shape is `additionalProperties: false`, since the loop refuses one (AC-LL5.2). For seven tools that is the strict schema's own text. For `ask` it is the one shape that holds both forms, as the Claude path registers it; which fields go together is checked by the strict schema when the call comes. **The other way:** build `ask` from `authorSchemas.ask`, a union. Its JSON Schema has `anyOf` at the top, where an endpoint expects an object.
2. **The schema is what the schema library writes, unchanged.** No keyword is taken out. **For the review, and for risk R1 of the spec,** these are the constructs a real endpoint may refuse; the golden file shows each: the `$schema` line; whole-number bounds of 9007199254740991; a type list, `["string", "null"]` (`ask`, `decisions[].pick`); `anyOf` with `null` (two fields); and a closed tuple, `prefixItems` with `items: false` (`act`, `probe_for`).
3. **The golden file holds the eight schemas and no description.** The test takes each description from `TOOL_DESCRIPTIONS` and compares whole definitions, so a changed description fails it too, and a description is held in one place. **How it was written:** by hand from `src/tool-shapes.ts`, before `tool-defs.ts` existed. Its first comparison failed in two places, and both were mine: a tuple is a closed list of exactly its items (`minItems`, `maxItems`, `items: false`), and a plain text that may be null is written as a type list. Both were corrected by hand. Six of the eight schemas matched as first written.
4. **A name with no shared shape throws.** In the loop that is a fault, `loop_error Error`. The root builds the dispatcher from registered names only, so it can't happen in a run.

**Tool calls (`LL32`)**

5. **The order of the two input rules.** Arguments that aren't a JSON object are never dispatched, whatever the name (AC-LL5.2). After that, a name outside the segment's allowed set goes to the dispatcher (AC-LL5.1), and only a name the segment allows is checked against its strict schema. The plan's step 6 says "a known name is checked"; it is read as "a name the segment allows". **The other way:** check every registered name's schema first. A device tool called with a bad input in a read segment would then be answered by the loop and leave no refusal row.
6. **The field a refusal names** is the first issue's path joined with `.`, or `input` when the path is empty, as the Claude path's ask gate does. For a field outside the shape the path is empty, so the text reads `refused at input: Unrecognized key: "extra"`: the field is named in the detail. **The other way:** put the key in the field's place.
7. **A call the dispatcher refused is answered in the dispatcher's own words** (`ToolResult.text`), since it carries no helper result for the shared function. **For the review:** on the Claude path the same refusal is worded as a failed helper result, so the two models read different words for a name outside the allowed set.
8. **The call id is `lean-<eight hex digits>-<n>`.** The digits come from `crypto.randomUUID()`, new for each segment; `n` counts the calls that reach the dispatcher.

**Caps and cancel (`LL33`)**

9. **The spend is read first when a segment starts** (AC-LL4.1), as the other two loops read it: with no budget the ending is `stop_loss_usd` even when the turn cap and the time cap are spent too. Before each model call the order is the plan's: the signal, the deadline, the turn cap, the spend cap.
10. **A reply that came is counted, whatever ends the segment next:** its turn, and its tokens when it has counts. So a reply that arrived as the deadline passed, and a reply with no token counts, are each one turn. The plan's step 3 reads "otherwise count the turn", which leaves both out. The spec decided: "one reply from the model is one turn" (AC-LL4.10), and the spend is the sum "over its replies" (AC-LL4.11). **The other way:** count neither. The spend the driver adds up would then miss tokens that were used.
11. **The time cap is held two ways.** A timer aborts the loop's stop signal with a reason, which ends a request in flight and, through the dispatcher, a tool call's helper. And the clock is compared with the deadline before a model call, after it, and after each tool call. **A result that comes back after the stop or the deadline ends nothing,** a `finalize` that worked among them: the time cap was first, as on the Claude path.
12. **`leanLoop({ client, prices, now, timer })`.** `prices` is a row's two price fields, so a `Profile` fits. `now` must be the clock the model client was built with, since `deadline` is a time on it. The real timer is `setTimeout`, capped at the largest wait it takes.

**Model rows and faults (`LL34`, `LL35`)**

13. **The text of every `act` call in a reply is taken as typed before that reply's row is written,** whether or not the call is then dispatched, as the Claude adapter's stream reader does. The loop keeps the set for the life of the adapter object.
14. **The loop's own fault reasons are fixed words:** `usage_missing` (AC-LL4.6), `tool_fault <tool name>` (AC-LL5.3) and `loop_error <the error's class name>` (AC-LL4.7). None holds an error's message, which could hold anything. **The other way:** the message, as the scripted loop gives it; it reads better in a log.
15. **The parked case is a `todo` test,** not a note only: `LL34 AC-LL7.4: the tool rows of a reply with no text still carry that reply's turn`. It wires the sink and the traced dispatcher as `drive.ts` does. When the port or the driver gains a way to tell the turn, the test passes and its `todo` comes off.

**The wave as a whole**

16. **Two lines stand in for wave 4,** each failing closed, and neither has a test: a `resume` or `read` start returns a fault, `no_saved_conversation`, with no model call; and a tool result that says `paused` returns a fault, `state_write`. `LL41` to `LL43` replace both.
17. **A model row's part is `author`.** `read` comes with `LL43`.
18. **The OKF lint was run at the gate,** though `LL39`'s row doesn't list it.

### Parked

**One case of `LL34`:** "a reply with none writes none, and its tool rows still carry its turn", the second half of AC-LL7.4. The reason is in `LL34`'s row and in the `todo` test. It is the same open reading as step 1's `CAF3`, part (b), and it is the owner's: the port's sink has two calls, and a loop that may write neither can't tell the driver its turn. Until then, the tool rows of a lean reply with no text carry the turn of the last reply that had text, or 0 when none had.

### For the review session

- Choices 1, 5, 6, 7, 10 and 14 each have another way that a reader may prefer.
- `tool-defs.ts` is the first lean file that imports `src/tools.ts`, for `TOOL_DESCRIPTIONS`. `tools.ts` holds the helper spawning too, so the lean folder now reaches that module, by one constant.
- Choice 16's two lines have no test.
- The call-id test can't show that two segments never share their eight digits; it shows nine ids of three segments differ.

### What wave 4 must know

- **124 lines are left.** If `state.ts`, `prompts.ts` and the pause code don't fit, the number is the owner's (`CQ-LL10`): park the task that passes it.
- **Where the pause goes in `loop.ts`.** Two lines are marked with `LL41` and `LL42`: the `paused` result inside the tool loop, and the start that isn't `first`. At the pause, the conversation list `messages` already holds the assistant turn; the paused call's result and the "not run" answers are added, then it is saved. `inputs[at]` is the parsed input of each call, and `` `${idStem}-${calls}` `` is the id the paused call was dispatched with.
- **`part` is the literal `author`** in the one `modelTurn` call. `LL43` makes it `read` on a read start.
- **The typed-text set starts empty in a new process** (choice 13). A saved conversation holds every `act` call the model made, so a resume can fill the set again from it when it loads. AC-LL7.3 says "text the run typed", which reaches across a pause; nothing in wave 3 does this.
- **The conformance scenarios** (`LL44`): the loop ends `stop_loss_minutes` when its timer fires, so the `stall` scenario needs either the real timer (the default) with the suite's 20 ms cap, or a model client that honours `deadline`. With the HTTP client on a `fetch` that never answers and a real sleep, both hold. A cancel aborts the signal the client is handed.
- **A loop test's world** is in `test/lean-loop.test.ts`: `world(steps, { allowed, tools, prices })` gives the loop, a segment maker, the requests as sent, the dispatched calls, the rows and the timers. It isn't exported; `lean-pause.test.ts` can copy what it needs or move it to `test/support/`.
- `leanLoop` takes no store yet. `LL40` adds one to its dependencies.

---

## Wave 4 (2026-12-20)

Built in one unattended session on the branch `claude/track-a2-lean-loop-3c7632`, on top of wave 3's commit `0ed024a`. The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started. No network address was called and no key was read: every `fetch` in a test is a fake, the one made-up host ends in `.invalid`, the key's value is a made-up marker, and the file store's tests write to a temporary folder outside this repository.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0, before and after. The commands are in wave 1's gate table.

| Gate | Before, on `0ed024a` | After |
|---|---|---|
| `run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 407 tests: 406 pass, 0 fail, 0 skipped, 1 todo | 429 tests: 428 pass, 0 fail, 0 skipped, 1 todo |
| `viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `npm --prefix tooling/ldatm-app run typecheck` | exit 0 | exit 0 |
| `cas_ap_check.mjs` | 0 findings, 3 info, 0 stale rules, 105 files | 0 findings, the same 3 info, 0 stale rules, 110 files |
| `cas_guard_check.mjs` | 105 files, 0 errors, 0 warnings | 110 files, 0 errors, 0 warnings |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

The baseline equals what wave 3 left, so R9 had nothing to fix. The 22 new app tests: 21 in `lean-pause.test.ts` (6 for `LL40`, 6 for `LL41`, 6 for `LL42`, 3 for `LL43`) and 1 in `conformance.test.ts`. The one `todo` is still `LL34`'s parked case.

`git diff --stat 0ed024a` is empty for `src/ports/`, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `package.json` and the lock file. `src/adapters/claude-sdk/` and `src/adapters/scripted/` are unchanged too. No existing test changed an assertion: `lean-loop.test.ts` lost the helper block that moved to `test/support/lean-world.ts` and changed its imports; `conformance.test.ts` gained one import and one test.

**What changed.** New under `src/adapters/lean/`: `state.ts` and `prompts.ts`. Changed: `src/adapters/lean/loop.ts`. New tests: `test/lean-pause.test.ts`, `test/support/lean-scenarios.ts`, `test/support/lean-world.ts`. Changed tests: `test/lean-loop.test.ts`, `test/conformance.test.ts`. And this file.

**After the tests passed, the compiled code was broken on purpose,** one change at a time. Of 49 changes to `state.js`, `prompts.js` and the pause, resume and read code of `loop.js`, 47 failed a test of `lean-pause.test.ts` or `lean-loop.test.ts` at once. Two first passed: a file store that writes in place with no temporary file, and a start prompt that names the token's call id where it should name the saved one. A case was added for each (the file's inode changes at a save; a token whose `open` names an id the loop never gave), and then all 49 failed. `LL44`'s fifteen are in choice 17.

### The owner's change to the line limit

**`LEAN_ADAPTER_MAX_LINES` is 900. It was 700 when the owner accepted the numbers (`CQ-LL10`), and the owner raised it on 2026-12-20, while this wave ran.** The session that drives the unattended build put the question to the owner on screen: "The lean loop's folder is at 576 of its 700 lines, and wave 4 (the state store, the prompts loader, pause, resume and read) is likely to need 200 to 260 more. What should the limit be?" The owner's answer, word for word: "Raise it to 900 (Recommended)". The option read: "Wave 4 can finish pause, resume and read, with some room left for waves 5 and 6. The limit stays a tripwire at a number that fits the whole folder. The cost: 'lean' now means under 900 lines for the folder, against a first guess of 700."

The answer reached this session as a message from the driving session, after the wave's first commit (`4fc8c49`). Before anything was changed, the question and the answer were found in the driving session's own record, as the owner gave them.

What changed for it, and nothing more:

- `src/wire/limits.ts`: the constant is 900, and its comment says what it was and who raised it.
- `test/lean-profiles.test.ts`: the one assertion that names the number, changed first and seen failing (`700 !== 900`). This is an assertion changed in an existing test, by the owner's decision; no other assertion changed.
- The spec: DR-LL7's row, the sentence under the table, the line above it, and `CQ-LL10`. Each keeps 700 as what was accepted first and gives the owner's answer beside the new number.
- The approval sheet: row `C10`, the same way.
- The plan and ADR 0030 name the constant and never the number, so neither changed.
- Waves 2 and 3's records in this file say "700", which was the limit when they were written; they are left as they are.

Every other number of DR-LL7 and every other hard limit stands.

### The line count

`src/adapters/lean/` holds **710 lines of `LEAN_ADAPTER_MAX_LINES`' 900,** counting every line: `loop.ts` 198, `client.ts` 156, `profiles.ts` 117, `faults.ts` 78, `state.ts` 68, `replay.ts` 50, `prompts.ts` 23, `tool-defs.ts` 20. **190 are left.** Before `state.ts` was written the folder held 576.

**The folder's lines average 58.9 characters;** the rest of `src/` averages 46.7, and `src/stages/` 52.8. File by file: `loop.ts` 65.4, `client.ts` 61.6, `faults.ts` 59.7, `replay.ts` 59.7, `prompts.ts` 56.0, `tool-defs.ts` 55.8, `profiles.ts` 52.3, `state.ts` 45.4.

**How the count got here.** Under the limit of 700 the wave's first complete code was 696 lines, and it was packed to 686 for the first commit: a one-line store type, a one-line hash function, comments merged into long lines, and the typed-text helper on one line. With the owner's answer that packing was undone and the wave's own longest lines were written at the length of the app's other files: 710 lines, the same behaviour, the same tests. Waves 2 and 3's code was not reshaped, which is why `loop.ts` and `client.ts` are still the densest files. The limit is a tripwire: nothing was loosened to use the room. No task of wave 5 or wave 6 adds a line to this folder.

### Choices made in this wave

**The state store (`LL40`)**

1. **`loadSaved` gives one answer, "nothing to resume", for every case of AC-LL6.2.** It checks, in order: the store gave a text; the text's hash is the one in the token; it is JSON; it is schema 1 under this loop's label, with a model that is text, messages that are a list, and a paused call with an id and a name. A store that throws on load is read as missing. **The messages are not checked one by one:** the hash already says the text is the one this loop wrote. **The other way:** check each message's shape. A text that passed the hash and failed that check could only be one the loop itself wrote wrong.
2. **The file store's temporary file has one fixed name, `lean-conversation.json.tmp`.** It is removed before each save, so it is always made new with mode `0600`, whatever was left there. A save that breaks off may leave it behind: the pause is then a fault (`state_write`), and the next save removes it. **The other way:** a name per process and a clean-up when a save fails, for about four more lines.
3. **The file store reads "no file" as nothing saved.** Any other read failure throws, and `loadSaved` turns that into "nothing to resume" (AC-LL6.2, "can't be read").
4. **The store is a required dependency: `leanLoop({ client, prices, store, now, timer })`.** A loop with no store could only fail at its first pause. The loop test's `world` was not exported, so it moved to `test/support/lean-world.ts`, takes a `store` (a memory store when none is given) and hands it back; `lean-loop.test.ts` and `lean-pause.test.ts` share it.

**Pause (`LL41`)**

5. **The token's `open` is `{ kind, id: "", callId, callName }`:** the loop's own id for the paused call and the tool's name, as the Claude adapter fills it, and nothing else. It carries no `input`: the driver already has an ask's input from its own dispatcher, and AC-LL6.9 keeps conversation text out of a token. `id` is empty, as the other two loops leave it.
6. **A finalize that awaits review is saved like an ask,** with `paused_call.name` `finalize`. AC-LL6.4 speaks of any result that carries `paused`. DR-LL4 shows `"name": "ask"`; it is read as an example.
7. **`model` in the saved text is `segment.modelId`,** the profile's name (spec §7). On load it is only checked to be text. AC-LL6.2 lists four reasons to refuse a saved conversation, and another model isn't one. **For the review or the owner:** a resume started with another `--model` goes on with the saved conversation under the new profile.

**Resume (`LL42`)**

8. **The order when a segment starts:** the budget first (AC-LL4.1, as wave 3's choice 9), then the token's label, then the saved conversation. The two fault reasons are fixed words: `token_label` and `no_saved_conversation`. Neither repeats the token's label or anything of the file.
9. **The id in a start prompt is the saved conversation's `paused_call.id`, not the token's `open.callId`.** From a token the loop reads its label and its opaque part and nothing else. The saved id is covered by the hash, and AC-LL6.8 asks for a resume "from the token and the store alone". **The other way:** the token's `open.callId`, which the driver reads back from the pause file, as the Claude adapter does. With the driver as it is the two are the same id.
10. **A resumed conversation keeps the system prompt it was saved with.** The `systemPrompt` a resume or read segment is handed is not sent again, and `start.answer` and `start.prompt` are not read: the person's answer reaches the model as the `ask` tool's result (AC-LL6.5).
11. **`prompts.ts` reads the two prompt files itself,** from the app's `prompts/` folder, as the Claude adapter's `resume.ts` does: `startPrompt(kind, callId)`. "The adapter saves and loads only through the store" (AC-LL6.7) is read as: no file of a run. A prompt file that doesn't hold its slot exactly once throws, which the loop reports as a fault, `loop_error Error`, with no model call. **The other way:** the root reads the two files and hands the templates in. That adds to `cli.ts` and to the loop's dependencies for nothing a test needs: a test hands `startPrompt` a reader. **For `LL55`:** two lean files now import `node:fs`, `state.ts` and `prompts.ts`.
12. **AC-LL7.3 across a pause: the typed-text set is filled again from the saved conversation when it loads.** Benefit: text typed before a pause still shows as `[typed]` in a model row written after a resume in a new process, which is what "text the run typed" says. Cost: one line at the load, and the three-line helper both places share. Verdict: added. The saved conversation itself holds the typed text in clear, as DR-LL4 says it does.

**Read (`LL43`)**

13. **A read segment that pauses keeps the `paused_call` of the conversation it loaded.** The driver does the same with its token (`drive.ts`, `readSegment`): an ask deferred in a read segment opens no form, so the call a resume recalls stays the one the run paused on. The saved text then holds the read's turns, a new hash, and the first pause's call. **The other way:** DR-LL4 read to the letter, with `paused_call` the call that paused last. The resume's prompt would then name the read segment's ask, whose input isn't the open ask's, and the model would be told to make that call again.
14. **The token a read's pause returns names the read's own call in `open`.** The driver takes only that token's opaque part.

**The conformance suite (`LL44`)**

15. **The fake `fetch` keeps no place of its own.** It reads which start is playing from the last prompt in the request, and how far the segment has come from the replies after that prompt, and answers from the scenario's list for that start. So a new adapter object, a resume in another one, and the wrapper that plays a segment twice each get the right answers with no state shared. It tells a recall prompt from a read prompt with the lean folder's own `startPrompt`. **The other way:** a queue of answers per adapter object, with something beside it to say which start is playing.
16. **`leanFactory()` returns the factory and a count of the adapter objects it made for each scenario.** Each call makes a new adapter object over a new HTTP client; the objects of one scenario share one memory store. The clock, the time-cap timer and the sleep are real: the sleep ends early when its signal aborts and clears its timer, or the test process would wait out every attempt's timeout. Each scenario's tool inputs pass the tools' strict schemas, since the loop answers a refused input itself and the suite would never see the call. `many_turns` gives each of its three sayings an `observe`, because a lean reply with no tool call ends the segment.
17. **One test title holds `FF-30.1`,** since `LL61` looks for each id in exactly one title. **Of the fifteen on-purpose breaks, three passed this test** and each is caught elsewhere: no budget check when a segment starts (the check before each model call gives the same ending; `lean-loop.test.ts`), a time-cap timer that aborts nothing (the client's own attempt timeout ends at the deadline and the loop's clock check ends the segment; `lean-loop.test.ts`), and a missing conversation that throws (the suite plays none, and `run` makes any throw a fault; `lean-pause.test.ts`).

**The wave as a whole**

18. **The OKF lint was run at the gate,** though `LL49`'s row doesn't list it.
19. **Two commits in one session.** The task list's limit is one commit per session. The owner's change to the line limit came after the wave's commit, so it is a second commit on top of it, with the gate run again; the first was not rewritten.

### Parked

Nothing in this wave. `LL34`'s one case stays parked, as wave 3 left it, and its `todo` test is unchanged.

### For the review session

- Choices 2, 7, 9, 11 and 13 each have another way that a reader may prefer. Choice 13 departs from DR-LL4's letter for one case, a read segment that pauses.
- A saved conversation's messages are not shape-checked on load (choice 1). A message of the wrong shape would end the segment as a fault, `loop_error`, when the loop or the client reads it.
- `lean-scenarios.ts` finds a start prompt's id by the label `(tool_use_id …)`, the prompts' own wording.
- A prompt file with no slot has a test at `startPrompt`, and none through the loop.
- 190 lines are left of the folder's 900. `loop.ts` and `client.ts` still hold the long lines waves 2 and 3 wrote under the limit of 700.

### What wave 5 must know

- **Counts to start from,** no key, fresh config folder: 16 helpers; 429 app tests, of which 428 pass and 1 is a `todo`; 39 viewer tests; 110 files for both `cas` checkers.
- **`leanLoop({ client, prices, store, now, timer })`.** The root builds the store with `fileStore(runDir)` from `state.ts`, which exports `STATE_FILE` (`lean-conversation.json`), the name `LL52` adds to the contract table. `memoryStore()` is for tests.
- **The root supplies the sleep** for `httpClient` (wave 2, choice 20). `test/support/lean-scenarios.ts` holds one that does what is needed: it ends at its time, or early when its signal aborts, and clears its timer. `src/` can't import a test file, so `cli.ts` needs its own.
- **What a lean pause hands the driver.** The token is `{ adapter: "ldatm-app/lean", open: { kind, id: "", callId: "lean-<8 hex>-<n>", callName: "ask" }, opaque: "lean-conversation.json#<64 hex>" }`. With `recall: "ask"` the driver's ask name is `ask`, and its `CALL_ID` pattern takes the call id. The session id it writes is `ldatm-app/lean:lean-conversation.json#<64 hex>`, 102 characters, with a `/`, a `.` and a `#`; it goes to the pause helper as `--session-id`. No test has put that through the real driver and helper yet: `LL53` is the first.
- **A resume in a new call starts the replay stand-in at its first reply.** `replayFetch` counts from 0 in each process, and it doesn't read the request. `LL53`'s story has a pause and a resume in a new call, so the resume's call needs a replay whose first reply is the resume's: a second file, or whatever `LL53` chooses within DR-LL5.
- **The resume and read prompts are read from the app's `prompts/` folder** by a path four levels above the module, which holds from `src/adapters/lean/` and from `dist/src/adapters/lean/`.
- **For `LL55`:** the lean folder imports `node:crypto`, `node:fs`, `node:path` and `node:url`, zod through `src/tool-shapes.ts`, and no vendor package or other adapter. A whole-word search for the fourteen `DEVICE_WORDS` finds nothing in the folder, comments included. The folder is 710 lines, counting every line, and `LEAN_ADAPTER_MAX_LINES` is 900: the made-up folder of FF-30.7's bad example should be one line over the constant, not over a number written in the test.
- **For `LL56`:** `lean-conversation.json` is a file of the run folder that holds the conversation in clear. The key is never in a message, so the marker must not be in it; the test should read that file too.
- **A model row's part** is `read` on a read start and `author` otherwise. `LL34`'s parked case is unchanged.
- The loop test's world is `test/support/lean-world.ts`: `world(steps, { allowed, tools, prices, store })`, with `call`, `say`, `worked` and the constants.

## Wave 5 (2026-12-20)

Built in one unattended session on the branch `claude/track-a2-wave5-f968e9`, cut from wave 4's tip `1a572e7`. The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started. The one network call was `npm ci` in `tooling/ldatm-app/`, since the new worktree had no installed packages; it left `package.json` and the lock file unchanged. No key was read: every `fetch` in a test is a fake, the one made-up host ends in `.invalid`, each key value is a made-up marker, and each test mocks Node's own `fetch` and counts zero calls of it.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0, before and after. The commands are in wave 1's gate table.

| Gate | Before, on `1a572e7` | After |
|---|---|---|
| `run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 429 tests: 428 pass, 0 fail, 0 skipped, 1 todo | 444 tests: 443 pass, 0 fail, 0 skipped, 1 todo |
| `viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `npm --prefix tooling/ldatm-app run typecheck` | exit 0 | exit 0 |
| `cas_ap_check.mjs` | 0 findings, 3 info, 0 stale rules, 110 files | 0 findings, the same 3 info, 0 stale rules, 113 files |
| `cas_guard_check.mjs` | 110 files, 0 errors, 0 warnings | 113 files, 0 errors, 0 warnings |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

The baseline equals what wave 4 left, so R9 had nothing to fix. The 15 new app tests: 5 in `cli-loop.test.ts` (1 for `LL50`, 4 for `LL51`), 5 in `e2e-lean.test.ts` (3 for `LL53`, 2 for `LL54`), 4 in `import-rules.test.ts` (`LL55`) and 1 in `lean-secrets.test.ts` (`LL56`). The one `todo` is still `LL34`'s parked case.

`git diff --stat 1a572e7` is empty for `src/ports/`, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `package.json` and the lock file. It is empty too for `src/adapters/`, all three folders. **One assertion changed in an existing test,** the one `LL51` names: `lean-profiles.test.ts` expected the list of loops to be `claude-sdk` and `scripted`, and now expects `lean` after them. `cli-loop.test.ts` and `import-rules.test.ts` gained tests and imports, and no assertion of theirs changed.

**What changed.** In `src/`: `args.ts` (5 lines added), `wire/limits.ts` (one line) and `cli.ts` (174 lines added and 9 removed; it holds 406). In the helpers bundle: one line of `schemas/stage-contract.json`. New tests: `test/e2e-lean.test.ts`, `test/lean-secrets.test.ts`, `test/support/lean-run.ts` and the replay file `test/fixtures/lean-probe.replay.json`. Changed tests: `test/cli-loop.test.ts`, `test/import-rules.test.ts`, `test/lean-profiles.test.ts`. And this file.

**After the tests passed, the compiled code was broken on purpose,** one change at a time, and the matching test file run. All eight failed a test at once: the `--script` refusal dropped, the key check of AC-LL1.3 dropped, the fixtures-only check of AC-LL1.4 dropped, the data-terms check of AC-LL1.5 dropped, `--replay` let through with another loop (these five fail the test of `FF-30.8`), `callsModel` always true (the gate-line test), the lean branch's turn cap one higher (`LL54`'s turn-cap test), and the client keeping an echoed key as its error code (the test of `FF-30.5`). The four rules of `LL55` carry their own bad examples.

### The line count

`src/adapters/lean/` holds **710 lines of `LEAN_ADAPTER_MAX_LINES`' 900,** as wave 4 left it: this wave changed no file of the folder. **190 are left.** The composition root, `src/cli.ts`, is outside the folder and went from 241 lines to 406.

### Choices made in this wave

**The command line and the composition root (`LL50`, `LL51`)**

1. **The root exports `leanRun` and the type `LeanStart`, as it exports `claudeRun`.** `leanRun(args, start, ports, rows)` builds the HTTP client, the file store, the adapter and the call of `drive`, and returns the run and its card. A test of the stage can then use the root's own composition with its own `fetch`. The refusal checks are in a private `leanStart`, which builds no client, so a refused start can't reach `fetch` (FF-30.8). **The other way:** keep both private and reach them only through `main`. The probe's resume could not then run (choice 9).
2. **`RunPorts` gained three optional fields for tests:** `fetch`, `env` and `profilesPath`. With none given the root hands the client Node's own `fetch` and `process.env`, and reads `.ldatm/model-profiles.json` at the repository's root. The root names `fetch` and never calls it; FF-30.3's rule tells the two apart. The owner's table file is only read.
3. **The order of the refusals.** `--script` first. With `--replay`: `--resume`, then no `--fixture-source`, then a `--model` other than `replay`, then the file (outside the subjects root, missing, unreadable, not a replay file). Without `--replay`: the table is read and checked whole (AC-LL1.2), then the row is looked up (AC-LL1.1), then the key variable (AC-LL1.3), then fixtures-only (AC-LL1.4), then the data terms (AC-LL1.5). The table comes before the row because a table that doesn't parse has no rows to look in. Each message names the flag, the row or the variable, and never a value.
4. **`--replay` with any other loop is refused in `main`,** before the loops branch: `--replay goes with --loop lean, not --loop <name>`. Without this the Claude and scripted branches would take the flag and ignore it.
5. **`callsModel` is true for a live-mode start and false for a replayed one** (plan §3.5). So the gate's refusal line reads "before any model call" for a live-mode run and "before any loop call" for a replayed one.
6. **The sleep the root hands the client is `abortableSleep`, in `cli.ts`, exported for one direct test.** It ends at its time, or at once when its signal aborts, and clears its timer. Benefit: the wait that ends early and leaves no timer behind is tested where it lives, and a finished run doesn't wait out an attempt's timeout of two minutes. Cost: one export. Verdict: added.
7. **`readScript` and the replay reader share a new `underRoot`,** which resolves a path and checks it is under the subjects root. `readScript`'s messages are word for word what they were, and its tests are unchanged.
8. **The lean branch starts no intake agent** and passes `unlabelled: false` and `recall: "ask"`, as plan §3.5 says. The card's model is the profile row's name, `replay` for a replayed run, never the wire id.

**The probe (`LL53`)**

9. **The first call goes through `main` on the real command line; the resume goes through the stage function with the root's `leanRun`.** The command line can't resume this run: `--resume` refuses `--fixture-source`, and `--replay` refuses `--resume` (Stage-4 finding 3). So the resume is a new call of `runAuthorStage` over a new adapter object and a new file store, built by `leanRun`, in `test/support/lean-run.ts` (`leanSegment`), as the scripted loop's tests resume. **One replay file holds the whole story in order.** The test hands the first call a copy under the subjects root and hands the resume the replies after the first two. **The other way:** two replay files. One file reads as one story.
10. **The story holds three things FF-28.9's doesn't:** a tool name outside the allowed set (`open_shell`), so there is a refusal row; the same `ask` made again after the resume; and an `act` that types `made-up title 4417`, so FF-27.5 has a typed text to look for. Six replies in all.
11. **AC-LL9.3, and the red this task's row asks for.** The row says: "the story without its finalize reply ends `failed` with `exit_check_failed`". Run that way, the story ends `failed` with `runner_error` and exit 1 (`no_progress: runner_error replay_exhausted`): the replay runs out, the loop never claims the run was authored, and the exit check has no claim to refuse. `exit_check_failed` needs a claim the files don't back. So the criterion's own wording, "the probe can fail", is met the way FF-28.9 meets it: the fake finalize leaves the script out, and the real checker refuses the run with `author.exit.authored_has_script` and exit 3. **Both are kept as tests.** Nothing in the spec was changed.
12. **The replay file's story was written by hand and laid out as JSON by a few lines of script.** It holds no text of any run, no provider's name and no model's name; its token counts are round made-up numbers.
13. **"A replayed run reads no key" (AC-LL9.5) is checked on the whole environment:** the first call is handed an environment that records every read, and the list stays empty. The saved conversation's mode is `0600`. The pause file's session id is `ldatm-app/lean:lean-conversation.json#` and the SHA-256 of the saved file.

**The caps through the stage (`LL54`)**

14. **The spend-cap test's numbers.** The world's intake sets a stop-loss of 25 dollars, so the cap is 24 (`spendCap`). A made-up row prices a million tokens at 1000 dollars, so 5000 tokens are 5 dollars and every sum is whole. The first segment spends 10 and pauses. The second spends 15 in three calls and is stopped before its fourth: neither is over 24 alone, and together they are 25. The same second segment after a first one of 2 dollars makes its fourth call and ends `done`. The record's `spend_usd` is the sum, 25.
15. **The turn-cap test makes exactly `TURN_CAP` model calls,** 150, each with one `observe`, through the real driver and the fake helpers. It takes about a second.

**The source-reading rules (`LL55`)**

16. **FF-30.3 reads calls from the syntax tree, and also refuses an import of a Node network module.** A call is found as `fetch(…)`, `x.fetch(…)`, `x["fetch"](…)` or any of these with `?.`. A file that only hands the name on, as `cli.ts` does, is not a caller. **The import part goes past the rule's letter.** Benefit: "one file reaches the network" doesn't hold if another file can open a socket through `node:https`, and the rule now says so. Cost: one list of six module names and one line. Verdict: added. **What it doesn't find:** a call through another name, such as `const f = fetch; f(url)`.
17. **FF-30.4 refuses two things in a lean file:** an import of a package in `VENDOR_PACKAGES`, in any of the five forms the compiler reads, and an import that resolves under `src/adapters/` outside `src/adapters/lean/`.
18. **FF-30.6 looks for whole words in code, in any letter case, and splits a name at capitals, digits and underscores.** So `iosDevice`, `IOS_ONLY` and `"android"` in a text are found, and `scenarios`, which only holds `ios`, is not. Texts and templates count as code; comments don't.
19. **FF-30.7 counts every line, as `wc -l` does,** and its bad example is built from the constant: a made-up file that takes the folder to `LEAN_ADAPTER_MAX_LINES` plus one fails, and one line fewer passes.

**The key (`LL56`)**

20. **Every run goes through `main` in live mode on a page fixture,** with a made-up table, a made-up key variable and a fake `fetch`. Twelve runs: a finish, a pause, and ten faults: `auth` (401, and 403 on the first call), `usage_limit` (402, and 429 with a quota code), `retries_exhausted` (500, 500, 503, and a connection error whose text holds the key), `other` (400, a redirect to an address that holds the key, a 200 that is no chat reply) and `refusal`. The marker is in the error body's `code`, `type`, `message` and `param` and in a field beside `error`.
21. **What is read for the marker:** every file under the test's subjects root, which is the run folder with its sub-folders, the ledger and the made-up table; every captured log line; and every argument handed to a helper. The test first checks that each request did carry the marker as its `Authorization` header, to the row's address, so a run that never used the key can't pass.
22. **The marker has the shape an error code may have** (AC-LL2.11). So what keeps it out of a reason line is the client's own check, written in wave 2, that drops a code holding the key. The test fails when that check is removed.

**The wave as a whole**

23. **The OKF lint was run at the gate,** though `LL59`'s row doesn't list it.

### Parked

Nothing in this wave. `LL34`'s one case stays parked, as wave 3 left it, and its `todo` test is unchanged.

### For the review session

- **Choice 11:** `LL53`'s row and the code disagree on which story ends `exit_check_failed`. The tests hold what the code does.
- **A replayed run that pauses can't be resumed from the command line** (choice 9). The probe's resume is proven through the stage function and the root's `leanRun`, not through `main`. A live-mode run on a device row can be resumed with `--resume`; that line is tested only as far as the gate.
- **The spend-cap reason line** of a run that ends in its second segment reads `stop_loss_usd: 15 of 24`: the last segment's own spend against the run's cap. The wording is the driver's, in `src/stages/`, which this track doesn't change. The record's `spend_usd` holds the sum.
- **FF-30.3 doesn't find a call through another name** (choice 16).
- **The session id of a lean pause has gone through the real driver and a fake pause helper.** The real Python helper has not been run with it. By reading, its `--session-id` argument takes any text, and no schema limits it.
- **What a model itself says is not searched for the key,** since no request body holds the key. A model row and the saved conversation hold the model's words in clear, as the spec says.
- Wave 4's notes for the review stand.

### What stays unproven

No request has gone to a real endpoint: live mode has run only against a fake `fetch`. The first live run is the owner's, by the runbook `LL63` writes.

### What wave 6 must know

- **Counts to start from,** no key, fresh config folder: 16 helpers; 444 app tests, of which 443 pass and 1 is a `todo`; 39 viewer tests; 113 files for both `cas` checkers. The lean folder holds 710 lines of 900.
- **For `LL61`:** each of `FF-30.1` to `FF-30.8` is in exactly one test title today. `FF-30.1` is in `conformance.test.ts`, `FF-30.2` in `e2e-lean.test.ts`, `FF-30.3`, `FF-30.4`, `FF-30.6` and `FF-30.7` in `import-rules.test.ts`, `FF-30.5` in `lean-secrets.test.ts` and `FF-30.8` in `cli-loop.test.ts`. A new test title must not repeat one.
- **For `LL60` and `LL63`, the command lines a test runs through `main`:**
  - `--run-dir <run> --subjects-root <root> --loop lean --model replay --replay <file> --fixture-source <file>`: the probe's first call, to a pause with exit 5.
  - `--run-dir <run> --subjects-root <root> --loop lean --model <row name> --fixture-source <file>`: live mode on a fixture, to a finish, a pause and each fault (`lean-secrets.test.ts`).
  - `--loop lean --model <row name>` for a row with `device_runs: true`, alone and with `--resume`: only as far as the gate (`cli-loop.test.ts`).
- **What the lean loop doesn't do, for the README:** it starts no intake agent; a replayed run can't be resumed from the command line; `--replay` needs `--fixture-source` and `--model replay`, and the replay file must be under the subjects root; `--script` is refused; a row runs on fixtures only unless it says `device_runs: true`; a row whose host is off this machine needs a `data_terms_accepted` date.
- **The refusal messages,** for the README's wording: they are in `leanStart` in `src/cli.ts`, and `cli-loop.test.ts` lists one case for each.
- **Exit codes of a lean run,** as this wave's tests see them: 0 done, 5 paused, 4 for an `auth` or `usage_limit` fault, 1 for the other faults, 3 for a cap or a failed exit check, 2 for a refused start.
- **The saved conversation is written only at a pause.** A run that finishes or faults with no pause leaves no `lean-conversation.json`.
- **The table file `.ldatm/model-profiles.json` holds no row,** as the owner left it. No task of this wave wrote to it.
- **`test/support/lean-run.ts`** has what a later test of the stage needs: `endpoint(answers)`, `reply`, `toolCall`, `failure`, `leanSegment(box, start, options)`, `listed(run)` and `filesUnder(dir)`.
- `LL34`'s parked case is unchanged.

---

## Wave 6 (2026-12-20)

Built in one unattended session on the branch `claude/track-a2-wave6-768a45`, cut from wave 5's tip `8f5461f`. The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started. The one network call was `npm ci` in `tooling/ldatm-app/`, since the new worktree had no installed packages; it left `package.json` and the lock file unchanged. No key was read. The runbook was written, and no step of it was run.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0, before and after. The commands are in wave 1's gate table.

| Gate | Before, on `8f5461f` | After |
|---|---|---|
| `run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 444 tests: 443 pass, 0 fail, 0 skipped, 1 todo | The same |
| `viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `npm --prefix tooling/ldatm-app run typecheck` | exit 0 | exit 0 |
| `cas_ap_check.mjs` | 0 findings, 3 info, 0 stale rules, 113 files | The same |
| `cas_guard_check.mjs` | 113 files, 0 errors, 0 warnings | The same |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

The baseline equals what wave 5 left and what the driving session saw. The wave added no test and changed no code, so the counts can't move: `git diff --stat 8f5461f` is empty for `tooling/ldatm-app/src/`, `tooling/ldatm-app/test/`, `prompts/`, the helpers bundle, `package.json` and the lock file.

**What changed, in this repository:** `tooling/ldatm-app/README.md`, ADR 0030 (a dated note in its Compliance section), the permission policy (a dated record at the end of its last section), `docs/architecture/log.md`, `docs/architecture/index.md`, and this file. **Outside this repository:** lines 15 and 16 of the subjects workspace's `.eval/binding.toml`, by `LL62`.

### The eval binding's two lines (`LL62`)

The file is `~/Documents/LDATm-subjects/.eval/binding.toml`. That workspace is not a Git repository, so this record is the only one of the change.

**Before:**

```toml
prompt_files       = ["tooling/ldatm-skills-bundle/ldatm-*/*", "AGENTS.md", ".cursor/rules/architecture-principles.mdc", "tooling/ldatm-app/prompts/*", "tooling/ldatm-app/src/tools.ts", "tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts", "tooling/ldatm-app/src/plan-schema.ts"]
version_files      = ["tooling/ldatm-skills-bundle/*", "AGENTS.md", ".cursor/rules/architecture-principles.mdc", ".ldatm/binding.toml", "tooling/ldatm-app/prompts/*", "tooling/ldatm-app/src/tools.ts", "tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts", "tooling/ldatm-app/src/plan-schema.ts"]
```

**After,** which is the approval sheet's text for item F2, character for character:

```toml
prompt_files = ["tooling/ldatm-skills-bundle/ldatm-*/*", "AGENTS.md", ".cursor/rules/architecture-principles.mdc", "tooling/ldatm-app/prompts/*", "tooling/ldatm-app/src/tools.ts", "tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts", "tooling/ldatm-app/src/plan-schema.ts", "tooling/ldatm-app/src/tool-shapes.ts", "tooling/ldatm-app/src/tool-text.ts", "tooling/ldatm-app/src/adapters/lean/tool-defs.ts"]
version_files = ["tooling/ldatm-skills-bundle/*", "AGENTS.md", ".cursor/rules/architecture-principles.mdc", ".ldatm/binding.toml", "tooling/ldatm-app/prompts/*", "tooling/ldatm-app/src/tools.ts", "tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts", "tooling/ldatm-app/src/plan-schema.ts", "tooling/ldatm-app/src/tool-shapes.ts", "tooling/ldatm-app/src/tool-text.ts", "tooling/ldatm-app/src/adapters/lean/tool-defs.ts"]
```

Three paths are added to the end of each list, and nothing in either list moved or left. The file went from 4 976 bytes to 5 225, with 68 lines before and after, and a diff shows lines 15 and 16 only. No eval version was cut, no ledger command was run, and nothing else in that workspace was touched.

### Choices made in this wave

1. **The README states only what a test runs, and says where a test stops short.** Its three lean command lines are the ones the tests run through `main`. It says the two device lines are tested as far as the gate only, and that the time cap, an output cut and a reply with no token counts are tested at the loop and the client, not through the command line. Its line and file counts for the lean folder, "eight files and 710 lines", will go stale when the folder next changes. Three older sentences were widened from two loops to three ("Every loop runs through one driver"), and the usage line gained `--script` and `--replay`, which the parser's own usage line already had.
2. **The runbook's key step is `read -rs <KEY_VARIABLE> && export <KEY_VARIABLE>`,** a prompt that doesn't echo, so the key reaches neither the screen nor the shell's history. It is a shell line, not the app's, and it was not run. **The other way:** say only "export the variable" and leave the how to the owner.
3. **The ADR's note is a third-level heading at the end of its Compliance section,** dated, and it says the status and the rules are unchanged. The section's own sentence "None exists yet" is left as the owner accepted it; the note says it was true then. **Two lines outside the section are now behind and were not touched,** because the limit allows the note and nothing else: the Notes section's "Last modified" line, and the front matter's `description`, which is still right.
4. **No test was added to hold the ADR's note to the test titles.** Benefit: a title that changes would fail a test, not go stale in the ADR. Cost: a ninth fitness function nobody specified, and a test that reads an ADR. Verdict: not added. The search was run as a script outside the repository.
5. **`LL62`: the two lines are the accepted text character for character, so each lost the spaces that lined its `=` up with the file's other keys.** The approval sheet writes `prompt_files = [` and `version_files = [` with one space, and the task's check is "character for character". The values and their order are what the owner accepted. **The other way:** keep the alignment and add only the three paths, which is not the accepted text to the letter. Either way the file parses to the same lists.
6. **The policy's record is a new heading at the end of its last section.** The lines above it, "Nothing in the table has been run, because none of its code exists", are left as they were on the day of approval, and the new heading says so. **Two other sentences are now behind and were not touched:** the approval paragraph's "No code for it exists yet, so nothing here has been run", which the task says not to change, and the front matter's "No code for it exists". They are the owner's to bring up to date. The record's status is **provisional**, not complete, by the guard skill's rule: no live run.
7. **The index got a dated sentence on ADR 0030's own line, not a new line.** The index holds one line for each document, and the ADR is the document.
8. **The wave's three checks live outside the repository** and are not committed: the built app's refusal lines against the README, the id search against the test titles and the ADR, and the comparison of the two binding lines with the approval sheet. Each was seen failing on a bad example first.

### Parked

Nothing in this wave. `LL34`'s one case stays parked, as wave 3 left it, and its `todo` test is unchanged.

---

## The hand-over (`LL66`, 2026-12-20)

For the code review session, the fix session and the owner. It is a digest: each wave's own record above holds the detail, and a choice is cited as "wave N, choice M".

### What was built

**A third Author loop, `lean`, behind the unchanged port,** in six waves and seven commits on stacked branches (wave 4 has a second commit for the owner's change to the line limit):

| Wave | Commit | What it added |
|---|---|---|
| 1 | `527eea6` | Readings 1 and 10 of step 1: the viewer pairs a call the two sources hold under two ids, and a test holds the Claude adapter's model rows to ADR 0027's rules |
| 2 | `d379a16` | The shared tool shapes, result wording and typed-text redaction (`src/tool-shapes.ts`, `src/tool-text.ts`, `src/typed-redaction.ts`); the profile table, the fault table, the HTTP client and the replay stand-in; `.ldatm/model-profiles.json` with no row |
| 3 | `0ed024a` | The tool definitions with their golden file, and the loop: turns, caps, cancel, tool calls, model rows, faults |
| 4 | `4fc8c49`, `1a572e7` | The state store, pause, resume and read, and the conformance suite over the lean adapter; then the line limit raised to 900 by the owner |
| 5 | `8f5461f` | `--replay`, the `lean` branch of the composition root, one name in the contract table, the fixture-mode probe, the caps through the stage, the four source-reading rules and the key test |
| 6 | this commit | The README with the runbook, ADR 0030's dated note, the eval binding's two lines, the policy's record, the log and index entries, and this hand-over |

**In numbers.** Against `6c44436`, where the build started: 17 files under `tooling/ldatm-app/src/` changed or new, and 23 under `test/`. The lean folder is eight files and 710 lines of a limit of 900. The app's tests went from 335 to 444, the viewer's from 33 to 39. `src/ports/`, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/*`, `package.json` and the lock file have an empty diff over the whole unit. The helpers bundle's diff is one line of one data file.

**No live run.** No request has gone to a real endpoint, no key was read, and no provider or model is named in any file. The profile table holds no row.

### Parked

**One case, from wave 3: the second half of AC-LL7.4.** "Every tool row of a reply MUST carry that reply's turn, whether or not the reply held text." For a reply with no text it doesn't hold: such a reply writes no `model_turn` row (AC-LL7.2), the loop may write no `thinking` row (AC-LL7.5), and the driver moves the turn its tool rows carry only when one of those two rows is written. So those tool rows carry the turn of the last reply that had text, or 0 when none had. The fix needs a change under `src/ports/` or `src/stages/`, which this unit may not make. It is the same open reading as step 1's `CAF3`, part (b). The test is `LL34 AC-LL7.4: the tool rows of a reply with no text still carry that reply's turn` in `test/lean-loop.test.ts`, marked `todo`; when the port or the driver can be told the turn, it passes and the mark comes off. **It is the owner's to decide.**

### Choices a reviewer may question

Each has another way written beside it in its wave's record.

- **Where the spec's or a task's words and the code differ.** Wave 5, choice 11: the story without its finalize reply ends `runner_error`, not `exit_check_failed` as AC-LL9.3 and `LL53`'s row say; the story whose finalize leaves the script out ends `exit_check_failed`. Both are tests, and no spec text was changed. Wave 4, choice 13: a read segment that pauses keeps the first pause's `paused_call`, which departs from DR-LL4's letter. Wave 3, choice 10: a reply that came is counted as a turn whatever ends the segment next, where the plan's step 3 leaves two cases out.
- **Assertions changed in existing tests.** Three places, each named by a task or the owner: `test_ca61_…` in the viewer's tests (wave 1, three lines, by AC-LL10.3), and `lean-profiles.test.ts` twice (the line limit, 700 to 900, by the owner's answer; the list of loops, by `LL51`). Wave 1, choice 1 also added a switch to the viewer fixture `both()` so that `test_ca64_…` keeps its assertion.
- **The model client.** Wave 2, choice 14: with no `Retry-After`, three attempts follow one another with no wait. Choice 16: three fault reasons outside DR-LL1. Choice 19: an error code that holds the key's value is dropped. Choice 20: an attempt's timeout runs on the handed-in sleep, and the client test's fake depends on the order of a request and a sleep. Choice 21: the replay stand-in throws its own error class when it runs out.
- **The profile table.** Wave 2, choice 6: a row off this machine with no data-terms date is a good table and a refused start, so AC-LL1.5 can be reached. Choice 7: a field outside `schema` and `profiles` refuses the table.
- **The loop.** Wave 3, choice 5: a name outside the allowed set goes to the dispatcher before any schema check. Choice 7: a dispatcher refusal is worded in the dispatcher's words, so the two model loops read different words for it. Choice 14: the loop's own fault reasons are fixed words with no error message. Wave 4, choice 7: a resume under another `--model` goes on with the saved conversation. Choice 9: a start prompt names the saved call id, not the token's. Choice 11: `prompts.ts` reads the two prompt files itself. Choice 1: a saved conversation's messages are checked by hash, not one by one.
- **The tool definitions.** Wave 3, choices 1 and 2: `ask` is built from the one shape that holds both forms, and the schemas are what the schema library writes, with no keyword taken out. The golden file shows the constructs a real endpoint may refuse.
- **The shared modules.** Wave 2, choices 1 to 5: what moved out of `tools-sdk.ts`, that `defer-probe.ts` changed one import though the plan doesn't name it, and the three wordings. `pausedCallText` holds the label `tool_use_id`, a vendor's word, to match the resume prompts as they stand.
- **The composition root.** Wave 5, choice 1: `leanRun` and `LeanStart` are exported so a test of the stage can use the root's own composition. Choice 2: `RunPorts` gained `fetch`, `env` and `profilesPath` for tests. Choice 3: the order of the refusals. Choice 9: the probe's resume goes through the stage function, since the command line can't resume a fixture run.
- **The source-reading rules.** Wave 5, choice 16: FF-30.3 also refuses an import of a Node network module, and doesn't find a call of `fetch` through another name.
- **The viewer.** Wave 1, choices 2 and 3: pairs are made in file order by equal input, and a `tool_refused` row is never paired.
- **Session shape.** Wave 4, choice 19: two commits in one session, the second for the owner's change.
- **This wave.** Choices 3, 5 and 6 above: what was left behind in the ADR and the policy, and the lost alignment in the eval binding.

### Open readings carried (spec §11)

None was closed by this unit, apart from readings 1 and 10 of step 1, which wave 1 fixed.

| Item | Where it stands |
|---|---|
| A run against a named provider, on a fixture and then on a device | The owner's. The runbook is in the app's README |
| H9: a matched set of runs across models | After a provider is named. Never pooled with the Claude arm |
| A recorder for replay files (L17) | Not built (`CQ-LL9`) |
| Streaming (L18), conversation trimming (L19), an intake agent on a non-Claude model (L20) | Not built. Streaming needs a trace sink change, so an amendment to ADR 0028 |
| A provider outage ends `runner_error`, exit 1, where `infra` would read better | Carried. `lean-secrets.test.ts` holds today's ending |
| A tool call refused for its input shape leaves no events row, on either model loop | Carried |
| The helpers the app starts inherit the app's environment, a model key included | Carried. The README's runbook says so |
| Step 1's open readings 2 to 9, 11 and 12, and its fix round's leftovers (3(b), 6, nits 7 to 14) | Carried as they stand in step 1's task list. 3(b) is the parked case above |
| The device-word check for the folders outside `src/adapters/lean/` | Carried |
| Prompt caching, pictures, a proxy in front of several providers, a shared tool server (T5-b) | Not asked for |

**Readings the build added,** each in its wave's notes for the review: a `tool_refused` row is never paired by the viewer; two copies of the three FF-27 checks (`stage-author.test.ts` and `test/support/events-rules.ts`); the spend-cap reason line of a run stopped in its second segment names that segment's own spend against the run's cap (`stop_loss_usd: 15 of 24`), which is the driver's wording; `tool-defs.ts` imports `src/tools.ts` for one constant, so the lean folder reaches the module that also spawns helpers.

### What stays unproven

- **That a non-Claude model can author a test (H9).** The owner acknowledged it (U1).
- **That a real endpoint accepts the request** (U2): the generated tool schemas, the output-limit field's name, the one-call-per-reply flag.
- **That the spend estimate is close to a bill, and that a model follows the resume prompt written for Claude** (U3).
- **The fault table against a real provider's errors.** DR-LL1 and the quota list were written from the OpenAI error shape, not from an answer any endpoint gave.
- **The lean pause's session id through the real pause helper.** `ldatm-app/lean:lean-conversation.json#<64 hex>` has gone through the real driver and a fake helper. By reading, the helper's `--session-id` takes any text.
- **A live-mode run on a device row, and its `--resume`.** Tested as far as the gate.
- **The viewer's second pass on a recorded run.** It is proven on hand-written fixtures only.
- **The page a lean run gives in the viewer.** No lean run folder exists outside a test's temporary folder.

### What stays the owner's

1. **The one eval version** (E3: "One version, after the run"). It starts from E1, E2 and F2 together. The eval binding now names three more paths in `version_files`, so the id the ledger computes may already differ from the pinned one; no ledger command was run to see.
2. **The live probe:** a profile row, the provider's data terms, a key, and the first run, by the runbook.
3. **The parked case** of AC-LL7.4: whether the port or the driver gains a way to tell the turn.
4. **The merge.** Three stacked branches (`claude/track-a2-lean-loop-3c7632` for waves 1 to 4, `claude/track-a2-wave5-f968e9`, `claude/track-a2-wave6-768a45`) end at wave 6's. Nothing is pushed and no pull request is open.
5. **Sentences now behind in the owner's documents,** left as accepted: the policy's "No code for it exists yet" (approval paragraph and front matter), and ADR 0030's "Last modified" line.

### For the review session: where to look hardest

1. **`src/adapters/lean/loop.ts`,** 198 dense lines: the order of the cap checks, what counts as a turn, and pause, resume and read. Waves 3 and 4 broke the compiled loop, store and prompt code on purpose in 91 ways, and a test caught each once two cases were added, but the file was first written under a limit of 700 lines and still has the long lines of that.
2. **`src/adapters/lean/client.ts`:** retries with no wait of their own, the timeout raced on a handed-in sleep, and what keeps the key out of a fault reason.
3. **`src/cli.ts`, `leanStart` and `leanRun`:** the refusal order, the three test-only fields of `RunPorts` in a production path, and a device row's `--resume`, which no test takes past the gate.
4. **The move out of `adapters/claude-sdk/tools-sdk.ts`:** that nothing the Claude path hands a model changed. `claude-parity.test.ts` and its file have an empty diff.
5. **`viewer/build_viewer.py`, `pair_lone_calls`:** whether two calls that aren't the same call can be paired (the spec's risk R9).
6. **The fakes:** `test/support/lean-scenarios.ts` reads which start is playing from the prompt's own wording, and `lean-client.test.ts` tells a timeout from a wait by call order.
7. **AC-LL11.2, by reading:** the diff for a provider's or a model's name. The quota list's three codes and the label `tool_use_id` are the two places a vendor's word appears on purpose.
8. **This wave's documents against the code:** the README's refusal table and exit codes, and the policy record's test for each row.

## Phase 8 — Review findings (2026-12-20)

**Source:** the code review session, on its own branch `claude/track-a2-review-166c2f`, at `412e481` (wave 6's commit), level `high`. The reviewer wrote none of the code. In scope: everything the six waves change against `origin/main` under `tooling/` and `.ldatm/model-profiles.json`, read against [the spec](../specs/ldatm-author-lean-loop.spec.md), the plan, ADR 0030, [the permission policy](ldatm-author-lean-loop.permission-policy.md), the port in `src/ports/` and ADR 0028.

**Nothing was fixed.** No code, test, helper, binding, CI file, ADR, spec or plan text was changed: this section is the only edit. No live run was made: no model, device, Appium server or network address. The fix session works from the table below.

**A finding is in the table only when it was shown:** by a scratch script that printed the wrong thing, or by a `file:line` traced with the inputs named. The scripts are outside the repository, in the sessions' shared notes folder under `track-a2-review-scripts/`. Each runs the built app (`dist/`) with a fake `fetch` and fake helpers, with no key. What could not be shown is under "Not confirmed" and is not counted.

**Several findings were already written down by the builders as choices** (the hand-over's "Choices a reviewer may question"). They are in the table when the review confirmed them and judged that they still need a fix or a decision. The row says so. The parked case of AC-LL7.4 is not a finding: it stands as the hand-over has it.

### The gates, re-run before reading

Run at `412e481` with `ANTHROPIC_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN` unset and `CLAUDE_CONFIG_DIR` a fresh temporary folder.

- `npm ci` in `tooling/ldatm-app/`: `package.json` and the lock file unchanged.
- `npm test`: exit 0. 444 tests, 443 pass, 0 fail, 1 todo (the parked case). The build's `tsc` run is the typecheck; it was not run by itself.
- `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py`: 39 tests, `OK`.
- `python3 -B tooling/skill-sync/skill_sync.py check`: exit 0, 12 families, 0 drifted.
- `cas_ap_check` with `--mirror docs/reference/claude-agent-sdk tooling/ldatm-app`: exit 0, 0 findings, the same 3 info lines, 113 files. `cas_guard_check`: exit 0, 113 files, 0 errors, 0 warnings.
- `okf_lint.py`: exit 0, 2 bundles, 0 warnings, 0 failures, before and after this section.
- **Not run:** the helpers' selftests in `test_gate`. Outside the app, the branch changes one line of `stage-contract.json` and no helper.

### The findings

**Severity** is one of: bug (a wrong result or lost data), gap (the code and the spec differ), weak test, minor. **Class** is one of: fix in this unit, the owner's, leave. Paths are under `tooling/ldatm-app/`.

| Id | Severity | Where | What triggers it, and what goes wrong | How it was confirmed | Class |
|----|----------|-------|----------------------------------------|----------------------|-------|
| LLR1 | gap (AC-LL3.1, FF-30.5; policy row 3) | `src/adapters/lean/client.ts:110`; then `src/adapters/lean/loop.ts:126` and `:132` | **A 2xx reply that holds the key's value puts the key in the run folder.** The endpoint sees the key in the `Authorization` header. When its reply's text, or the arguments of a tool call, hold that value, nothing searches the reply: only an error's code is checked (`client.ts:113`). The value is then written to `run-events.jsonl` (the `model_turn` row), to `lean-conversation.json` and `pause-state.json` at a pause, to `deferred-tool-use.json`, and it is passed to a helper as an argument. AC-LL3.1 says the key never appears in an events row, the saved conversation or a helper's arguments. The policy names the endpoint itself as an untrusted channel. Wave 2 recorded that a model's own words are not searched, "since no request body holds the key"; the header does | Scratch `e1.mjs`: `main` with a made-up row, a made-up key and a fake `fetch` whose `200` reply repeats the key in its text and in an `ask` argument. Exit 5. The key's value was found in all four files and in the helper's arguments. It was in no log line | **Fix in this unit.** It stays inside the spec: a 2xx body that holds the key's value can end as `bad_response`, with no row written |
| LLR2 | gap (AC-LL3.1, AC-LL2.11) | `src/adapters/lean/client.ts:113`; `src/adapters/lean/faults.ts:62` | **An error code that is a piece of the key reaches the fault reason.** The check is `code.includes(key)`: it drops a code only when the code holds the whole key. A code is at most 64 characters, so with a longer key the endpoint can echo the key's first 64 characters as `error.code`. They then appear in the reason line, so in `author-meta.json`, the events file and the log | Scratch `e10.mjs`: a made-up key of 89 characters and a `400` reply whose `error.code` is the key's first 64. The reason line read `http_400` followed by those 64 characters | **Fix in this unit.** Drop a code when the key holds it or it holds the key, above a short length |
| LLR3 | weak test (FF-30.5) | `test/lean-secrets.test.ts:60` | **The test that holds the key out of the record can't fail on LLR1 or LLR2.** Its twelve runs put the key's value in every error body, and in no 2xx reply and in no shortened form. Policy row 3 cites this test as its proof | By reading the twelve cases, and by `e1.mjs` and `e10.mjs` giving the wrong result while this test passes | **Fix in this unit,** red first, with LLR1 and LLR2 |
| LLR4 | bug (a wrong record) | `src/adapters/lean/state.ts:54-67`; `src/cli.ts:260-299` | **A run paused under one profile row resumes under another.** The saved conversation holds its `model`, and `loadSaved` checks only that the field is text. A `--resume` with another `--model` sends the first model's conversation to the second row's host, prices the rest with the second row's prices, and records the whole run under the second row's name. The run then counts as one model's work in an arm it only half belongs to, and the first row's conversation goes to a host whose data terms were accepted for other content. Wave 4 recorded this as choice 7. AC-LL6.2 doesn't list it | Scratch `e8.mjs`: paused under `model-a`, resumed with a table row `model-b`. Outcome `done`, exit 0, three requests to the second row's address. `agent-session.json` said `model-b`; the first segment's run card said `model-a` | **The owner's:** a decision, and a line of signed spec text (AC-LL6.2) if the answer is to refuse. The review's view: refuse, as a fault with no model call |
| LLR5 | gap (AC-LL4.10, AC-LL4.11) | `src/adapters/lean/client.ts:65-67`; `src/adapters/lean/loop.ts:117-118` | **A reply that was cut at its output limit, or that the model refused, is not counted.** `readReply` returns the fault before it reads the token counts, and the loop counts a turn and its spend only for a good reply. The run ends on that reply, so no cap is passed, but the run's record is short by one turn and by that reply's tokens. A cut reply is the most expensive kind: it used its whole output limit | Scratch `e2.mjs`: a second reply of 5 000 tokens at 1 000 USD a million, ending `length`, then one with a refusal, then `content_filter`. Each time the usage was 1 turn and 5 USD, the first reply's alone | **Fix in this unit.** The change is inside the adapter: the two faults carry the reply's token counts |
| LLR6 | weak test (FF-30.3; policy row 1) | `test/import-rules.test.ts:305-321` | **The rule that one file calls `fetch` misses seven ways of calling an address.** It finds a call written as `fetch(` after a name or a property. It returns nothing for `const go = fetch; go(url)`, `const { fetch: go } = deps; go(url)`, `fetch.call(…)`, `Reflect.apply(fetch, …)`, `.then(fetch)`, `new WebSocket(…)` (a global in this Node), and `createRequire(import.meta.url)("node:https")`. Wave 5 recorded the first of these as choice 16 | Scratch `e7b.mjs`: the suite's own exported `networkRule` over one made-up file for each form. Seven empty results. A dynamic `import("node:https")` was caught | **Fix in this unit,** if the fix round has room: the benefit is modest, since the rule guards against a careless change and not against an attacker, and the cost is small. One way: outside `client.ts` and `cli.ts`, no use of the name `fetch` as a value, and no `WebSocket`, `EventSource` or `createRequire` |
| LLR7 | minor | `src/stages/drive.ts` (`prepareResume`); `src/adapters/lean/loop.ts:93` | **A resume against a changed or missing saved conversation uses up the pause.** The helper's `resume` removes `pause-state.json` before the loop checks the file's hash. The run then ends `failed` with `runner_error no_saved_conversation`, as AC-LL6.2 says, and can't be resumed again, though no model call was made. It is the lean form of step 1's carried finding 8 | Scratch `e8.mjs`, twice: one space added to `lean-conversation.json`, and the file removed. Exit 1, no request, `pause-state.json` gone | **The owner's:** the order is the driver's, under `src/stages/`, and already carried from step 1 |
| LLR8 | minor | `src/stages/drive.ts:424` and `:558-563`; `viewer/build_viewer.py:546` | **After a free-text answer, the end row's `usage` leaves out the read segment.** The driver takes the read segment's turns and spend into what came before, so the resume's `stage_ended` row holds the device segment's only. `agent-session.json` holds the whole. The viewer adds up the end rows for a run with no transcript, which is every lean run, so its cost for such a run is low. The driver's code is step 1's and unchanged; the lean loop is the first whose page has no other source of cost | Scratch `s2.mjs`: a pause, a read segment of three replies, a device segment of three, each reply 1 USD. The two end rows held 2 and 3 USD; the record held 8 turns and 8 USD. The viewer's line was read, not run | **The owner's:** a change under `src/stages/` or in the viewer |
| LLR9 | minor | `src/stages/drive.ts:690` and `:740`; `test/e2e-lean.test.ts:247` | **The spend-cap line of a run stopped in a later segment names that segment's spend against the run's cap.** A run that spent 25 of a cap of 24 reads `stop_loss_usd: 15 of 24`. The builders recorded it as the driver's wording, and a test holds it | By reading, and by the test's own assertion | **The owner's:** a change under `src/stages/` |
| LLR10 | minor | the spec, AC-LL9.3; `test/e2e-lean.test.ts:164` and `:177` | **AC-LL9.3's words and the code differ.** The story with its finalize reply left out ends `runner_error` (`replay_exhausted`), not `exit_check_failed`. The ending the spec names comes from a finalize that leaves the script out. Both are tests. Wave 5 recorded it as choice 11 | By reading the two tests and the spec's line | **The owner's:** signed spec text |
| LLR11 | minor | `src/cli.ts:246`; the README's refusal table | **A refusal that gives advice the next refusal rejects.** `--resume` on a row without `device_runs: true` is refused with "give --fixture-source", and `--resume` with `--fixture-source` is a usage error. The spec fixes the exit code, not these words | Scratch `e11.mjs`: both command lines, exit 2 and the two messages | **Fix in this unit:** the words for the resume case, and the README's row |
| LLR12 | minor | `src/adapters/lean/client.ts:88-119` (the header is built inside the `try`) | **A key value that can't be a header reads as an outage.** A key with a line break inside it, or with a character outside Latin-1 such as a pasted curly quote, makes the request fail before it is sent. The client makes three attempts and returns `retries_exhausted network`, exit 1. No request leaves and nothing is spent, but the reason points at the network, and a batch goes on to the next run | Scratch `e2.mjs`, case E3: two such keys, three attempts each, zero requests sent | **Leave.** Rare, nothing is lost or sent, and the right ending (a refusal at the start, beside "unset or empty") adds a rule to AC-LL1.3 |
| LLR13 | minor | `src/stages/dispatcher.ts:99-102`; `src/adapters/lean/loop.ts:55-61` | **A made-up tool name, or a made-up field name, is written to the events file as it came.** The loop redacts typed text in the model's words, then hands a name outside the allowed set to the dispatcher, whose `tool_refused` row writes the name and the input's field names. A reply that puts earlier typed text in a tool's name gets it into the row. The name's length is not limited either: a name of 200 000 characters gave one row of 400 000 | Scratch `e11.mjs`: an `act` that types a made-up value, then a call named `tool_` plus that value with the value as a field name. The value was in the `tool_refused` row | **Leave.** It needs a model that hides typed text in a tool's name; the row is the dispatcher's, the same on both model loops, and a reply is limited to 4 MiB |
| LLR14 | minor (AC-LL7.3) | `src/adapters/lean/loop.ts:132`; `src/adapters/lean/client.ts:64` | **A reply's finish reason is written to the events file as it came.** The loop redacts typed text in a reply's words, and hands `finish_reason`, which is any text the endpoint sends, to the `model_turn` row's `stop_reason` with no redaction and no length limit. A reply that repeats earlier typed text there gets it into the row, and it is one more place the key of LLR1 can land | Scratch `e12.mjs`: an `act` that types a made-up value, then a `200` reply with text and that value as its finish reason. The row's `stop_reason` held the value. A finish reason of 300 000 characters gave one row of 300 000 | **Fix in this unit:** record a finish reason only when it has a short fixed shape, as an error code must. LLR1's search should cover this field too |
| LLR15 | minor | the README, the exit-code table (line 123) | **The README says a 429 exits 4 only with a no-credit code.** By AC-LL2.3 and the fault table, any 429 that is still the answer after three attempts ends `usage_limit`, exit 4. With no `Retry-After` the three attempts follow at once, so a short rate limit ends the run as `api_usage_limit` and a batch stops | By reading `faults.ts` and the client's loop, and by the assertion at `test/lean-client.test.ts:241` | **Fix in this unit:** one clause in the README's row |
| LLR16 | minor | `src/adapters/lean/profiles.ts:41`; `src/adapters/lean/client.ts:85` | **A `base_url` that ends in a space passes the table's check, and then every request goes to a wrong path.** The check parses the address, which trims it. The client joins the text as written with `/chat/completions` | Scratch `p1.mjs` and `p2.mjs`: the row is accepted, the request goes to `/v1%20/chat/completions`, and the fault is `http_404` | **Fix in this unit,** if the round has room: refuse an address that differs from its trimmed form |
| LLR17 | minor | `src/adapters/lean/prompts.ts:13` | **A comment says the prompts folder is found from `src/adapters/lean/` too.** Four levels up from there is the folder above the app. Only the built path works, as for `src/prompts.ts`, whose own comment is right for its depth | By reading the two paths | **Fix in this unit:** the comment |
| LLR18 | minor | `src/adapters/lean/replay.ts:47` | **A replay file with a header name that can't be a header is accepted and plays out of step.** `parseReplay` checks that header values are text. The stand-in counts the reply as used, then fails to build it; the client reads a network fault and takes the next reply | Scratch `p1.mjs`: the file parsed, the first call threw, and the second call got the second reply | **Leave.** Replay files are written by hand for tests, and such a name is a slip a reader sees |

**LLR14 to LLR18 are from a second look** at the same commit, hunk by hunk, starting with the files no earlier finding touched.

### Not confirmed

Three items could not be shown without a live address or a helper run on real data. None is counted above.

1. **An empty arguments text for a tool with no input.** The loop refuses `""` as "not a JSON object" for `stamp`, `lint` and `finalize`, which is AC-LL5.2 as written (shown by `e2.mjs`, case E4). Whether a real endpoint sends `""` for such a call is not known. If one does, every `finalize` is refused. **What settles it:** the first reply of the owner's live probe that calls `stamp`.
2. **That Node's own `fetch` hands a redirect back and doesn't follow it** under `redirect: "manual"`. Every test uses a fake `fetch`. **What settles it:** one test against a server on the loopback address, which the review's limits ruled out.
3. **The lean pause's session id through the real `pause` and `ask-open` helper.** By reading `author_observe_act.py`, `--session-id` takes any text. It was not run. The hand-over lists the same item as unproven.

### The count

| | Fix in this unit | The owner's | Leave | All |
|---|---|---|---|---|
| Bug | 0 | 1 (LLR4) | 0 | 1 |
| Gap | 3 (LLR1, LLR2, LLR5) | 0 | 0 | 3 |
| Weak test | 2 (LLR3, LLR6) | 0 | 0 | 2 |
| Minor | 5 (LLR11, LLR14 to LLR17) | 4 (LLR7 to LLR10) | 3 (LLR12, LLR13, LLR18) | 12 |
| All | 10 | 5 | 3 | 18 |

**Before a pull request is opened, the review's judgment:** LLR1, LLR2 and LLR3 must be fixed, since they are the one place the build's main safety claim does not hold. LLR14 goes with them: it is the same search, over one more field. LLR5, LLR6, LLR11 and LLR15 to LLR17 are small and belong in the same round. LLR4 needs the owner's answer before a second profile row exists; the table ships with none, so it doesn't hold up the pull request.

### Looked at and found sound

So that silence isn't read as coverage, this is what was read or run and gave no finding.

- **The move of the shared tool modules (wave 2).** `src/tool-shapes.ts`, `src/tool-text.ts` and `src/typed-redaction.ts` against what `tools-sdk.ts` and `loop.ts` held before: the text is the same, apart from one type annotation and one export. `claude-parity.json` and its test have an empty diff.
- **The loop's caps.** The order of the cap checks, the turn and spend caps within a segment and added across segments by the driver, the time cap, and a stop that came while a call was out. Wave 3's choice to count every reply that came agrees with AC-LL4.10.
- **Pause, resume and read through the command line and the stage.** `e10.mjs` took a `device_runs: true` row through `main` to a pause, a `--resume` and a second `--resume`: exits 5, 0 and 2. `s2.mjs` took a free-text answer through a read segment: the read segment was offered `ask` and `read_answer` only, left the saved file unchanged, and its turns were not in the device segment's request.
- **The saved conversation.** The hash check, the file's mode `0600`, the write by a temporary file and a rename, and that it is written only at a pause.
- **The HTTP client apart from LLR1, LLR2 and LLR12.** Three attempts, the capped wait, never past the deadline, the response size limit, the request body's fields, and the fault table against DR-LL1. With no `Retry-After` the attempts follow at once, as the builders recorded.
- **The composition root.** Each refusal of AC-LL1.1 to AC-LL1.6 exits 2 with no process and no `fetch` call; the order of the refusals; the profile table's address rules (loopback hosts, a user name, a query).
- **The tests.** The conformance suite fails on each of its three broken wrappers; the reading-10 test has bad examples; the fakes in `lean-scenarios.ts` and `lean-client.test.ts` read what the hand-over says they read. Two copies of the three FF-27 checks exist, as the builders recorded; it is a risk of drift and no defect today.
- **The viewer's second pass.** Its 39 tests pass. The only mismatch the review could build (`v1.py`) needed a call whose input has a field set to null in one source and absent in the other.
- **AC-LL11.2, by reading.** The added files name no provider and no model. "OpenAI" appears as the wire shape's name only.
- **The documents against the code.** The README's line count (eight files, 710 lines), exit-code table and refusal table (apart from LLR11), and the policy record's test for each row (apart from LLR3).
- **Odd values, in the second look.** Scratch `p1.mjs` ran the profile table, the `Retry-After` reader and the replay reader on odd inputs. The loopback rule held for each address tried (upper case, a short form of 127.0.0.1, a backslash before an at sign, `localhost` with a dot after it), and no `Retry-After` text gave a wait above the limit. A resume under another loop's label is refused by the driver before the pause is touched. The contract table's new line puts the saved conversation among the author stage's files, and no other list of run-folder files exists beside that one.
- **Line density.** The lean folder's lines average 45 to 65 characters, in line with `src/stages/drive.ts`. The raised limit of 900 was not met by packing.

## Phase 9 — Review fixes (2026-12-20)

**Source:** the fix session, on its own branch `claude/track-a2-fixes-15db06`, cut from `427411b` (the review's second commit). It worked from Phase 8's table. There is one fix session (tracks plan, R8): what is not fixed here is listed for the owner and is not handed to another round.

**What changed:** six source files under `tooling/ldatm-app/src/` (five in `adapters/lean/`, and `cli.ts`), seven test files, the app's README, and this section. Nothing under `src/ports/` or `src/stages/`, no package, no helper, no binding, no ADR, no spec or plan text, and no line of the permission policy. No live run was made: no model, device, Appium server or network address, apart from `npm ci`.

**How each fix was done:** a test for the finding's inputs first, run and seen to fail on the code as the review left it; then the fix; then the test passing. After that each fix was broken on purpose, one change at a time, and its test was seen to fail (the list is under "On-purpose breaks"). The review's scratch scripts were not used: each test here is written from the finding's row.

### The gate, before and after

Run with `ANTHROPIC_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN` unset and `CLAUDE_CONFIG_DIR` a fresh temporary folder.

| Check | Before, at `427411b` | After |
|---|---|---|
| `npm ci` in `tooling/ldatm-app/` | `package.json` and the lock file unchanged | The same; neither file is in the diff |
| The helpers' selftests | 16 pass | 16 pass |
| `npm test` | 444 tests, 443 pass, 0 fail, 1 todo | 454 tests, 453 pass, 0 fail, 1 todo (the parked case of AC-LL7.4, as before) |
| `viewer/test_build_viewer.py` | 39 tests, `OK` | The same |
| `npm run typecheck` | exit 0 | exit 0 |
| `skill_sync.py check` | 12 families, 0 drifted | The same |
| `cas_ap_check.mjs` | 0 findings, 3 info, 113 files | The same |
| `cas_guard_check.mjs` | 113 files, 0 errors, 0 warnings | The same |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |
| The lean folder | 710 lines of 900 | 764 lines of 900 |

The ten new tests: four in `lean-client.test.ts`, two in `lean-loop.test.ts`, and one each in `lean-secrets.test.ts`, `lean-faults.test.ts`, `lean-profiles.test.ts` and `cli-loop.test.ts`. `import-rules.test.ts` gained cases inside its FF-30.3 test and no new test.

### What happened to each finding

Paths are under `tooling/ldatm-app/`. "Fixed" names the test that failed first.

| Id | Class in Phase 8 | Outcome | The fix, and its test |
|----|------------------|---------|-----------------------|
| LLR1 | Fix | **Fixed** | Every 2xx reply that would be handed to the loop is searched for the key before any of it is kept (`faults.ts`, `holdsKey`; `client.ts`, `send`). A reply that holds the key, whole or as eight of its characters in a row, in any field ends the call as `bad_response`, with no retry, no row, no saved file and no helper call. Tests: `test/lean-secrets.test.ts`, "ADR 0030 FF-30.5 (review findings LLR1 to LLR3, LLR14): the key's value, whole or as a piece of it, in a 2xx reply or in an error code, is in no file of the run folder, no log line and no helper's arguments"; `test/lean-client.test.ts`, "LLR1 AC-LL3.1: a 2xx reply that holds the key, whole or as a piece, in any field is a bad_response with no retry, and a row with no key is not searched"; `test/lean-faults.test.ts`, "LLR1, LLR2 AC-LL3.1: the search finds the key whole or as a run of eight of its characters, in a text, a number, a field's name and a text that is itself JSON, and finds no shorter piece" |
| LLR2 | Fix | **Fixed** | An error code goes through the same search, so a code that is a piece of the key, or holds one, is left out of the reason line. The review's own way (drop a code the key holds, or that holds the key) would have passed a code that only overlaps the key, such as `invalid_` and the key's last 20 characters; the search for a run of eight catches it. Tests: `test/lean-client.test.ts`, "LLR2 AC-LL2.11, AC-LL3.1: an error code that is a piece of the key, or holds one, is left out of the reason line", with the review's key of 89 characters and its first 64 as the code; and the FF-30.5 test above |
| LLR3 | Fix | **Fixed** | The FF-30.5 file now holds two tests. The first is the twelve runs as they were, and it now looks for every run of eight of the marker's characters and not only the whole marker. The second is new: thirteen runs that put the marker in a reply's text, in a piece of it, in an `ask` and an `act` argument, in arguments written with JSON escapes, in a field's name, a tool's name, a call's id, the finish reason and a field the client doesn't read, and in two error codes and one error type that are pieces. It failed on every run before the fixes (the run went on, a pause was written, and the marker was in `run-events.jsonl`, `lean-conversation.json`, `pause-state.json`, `deferred-tool-use.json`, `agent-session.json`, `author-meta.json` or the helper's arguments) |
| LLR4 | The owner's | **Left for the owner** | The owner decides whether a run paused under one profile row may be resumed under another; a refusal needs a line in AC-LL6.2 |
| LLR5 | Fix | **Fixed** | A reply cut at its output limit, and a reply the model refused, come back from the client as the same faults as before, now with the reply's token counts. The loop counts such a reply as a turn and adds its tokens to the spend. When its counts are not usable the turn is still counted, and the usage says `usdMissing`. Tests: `test/lean-client.test.ts`, "LLR5 AC-LL4.10, AC-LL4.11: a reply cut at its output limit, and a reply the model refused, come back as faults that carry the reply's token counts"; `test/lean-loop.test.ts`, "LLR5 AC-LL4.10, AC-LL4.11: a reply that came and was not handed on, cut at its output limit or refused, is a turn, and its tokens are in the spend", with the review's numbers (2 turns and 10 USD, where the code gave 1 and 5) |
| LLR6 | Fix | **Fixed** | `networkRule` now finds any use of the name `fetch` as a value that isn't a call and isn't handing it on under its own name (`{ fetch: … }`), the names `WebSocket`, `EventSource`, `createRequire` and `getBuiltinModule` outside a type, and an import whose module is computed. No file is exempt: the client and the composition root pass the stronger rule as they are. Test: `test/import-rules.test.ts`, "ADR 0030 FF-30.3: exactly one source file under src/ calls fetch, …", with twenty new bad examples (the review's seven first), each seen to give an empty result on the old rule, and four new examples that pass. The examples that passed before still pass |
| LLR7 | The owner's | **Left for the owner** | The owner decides whether the driver should check the saved conversation before the helper removes the pause file, so that a resume that fails this way can be tried again; the order is under `src/stages/` |
| LLR8 | The owner's | **Left for the owner** | The owner decides whether the end row of a resumed run should hold the read segment's turns and spend, or the viewer should add them, so that the page's cost for a lean run is not low |
| LLR9 | The owner's | **Left for the owner** | The owner decides whether the spend-cap line should name the run's spend and not the last segment's; the words are the driver's, and a test holds them |
| LLR10 | The owner's | **Left for the owner** | The owner decides whether AC-LL9.3's words change to the ending the code gives (`runner_error`, `replay_exhausted`), or the code changes to the words |
| LLR11 | Fix | **Fixed** | With `--resume`, the refusal for a row that doesn't say `device_runs: true` now reads "…, and --resume continues a device run: a fixture run is not resumed from the command line". A start keeps "give --fixture-source". The README's refusal table has the new row. Test: `test/cli-loop.test.ts`, "LLR11 (AC-LL1.4): --resume on a row that doesn't say device_runs: true is refused without the advice to give --fixture-source, which --resume doesn't take" |
| LLR12 | Leave | **Left** | The review's reason stands: rare, nothing is lost or sent, and the right ending adds a rule to AC-LL1.3 |
| LLR13 | Leave | **Left** | The review's reason stands: it needs a model that hides typed text in a tool's name, and the row is the dispatcher's. One part of it is now closed by LLR1's search: a made-up tool name or field name that holds the key no longer reaches the row |
| LLR14 | Fix | **Fixed** | The client hands on a finish reason only when it has the shape an error code must have (64 characters at most, letters, digits, `_`, `.` and `-`); any other is dropped, and the row then has no finish reason. The loop writes it through the typed-text rule, so typed text there shows as `[typed]`. The key there is caught by LLR1's search. Tests: `test/lean-client.test.ts`, "LLR14 AC-LL7.2: a finish reason is handed on only when it has the shape of a code; any other text is dropped"; `test/lean-loop.test.ts`, "LLR14 AC-LL7.3: typed text in a reply's finish reason shows as [typed] in the model row" |
| LLR15 | Fix | **Fixed** (document) | The README's row for exit 4 now says any 429 that is still the answer after three attempts ends the run there, and that with no `Retry-After` the attempts follow at once. Checked against `faults.ts` (the two 429 rows) and two tests that run it: `test/lean-client.test.ts`, "LL25 AC-LL2.3: three passing faults give retries_exhausted after exactly three attempts, and usage_limit when the last answer was a 429" and "LL25 AC-LL2.3, AC-LL2.10: a 503 and then a 200 give one reply after two attempts, with no wait the endpoint didn't ask for" |
| LLR16 | Fix | **Fixed** | The table's check refuses an address with a space, a line break or a control character at either end. Test: `test/lean-profiles.test.ts`, "LLR16 AC-LL3.3: an address with a space, a line break or a control character at either end is refused, since the request's path is built from the text as written" |
| LLR17 | Fix | **Fixed** (comment) | The comment in `prompts.ts` now says the path is right from the built file only. Checked by resolving both: from `dist/src/adapters/lean/` four levels up is the app's `prompts/`, and from `src/adapters/lean/` it is `prompts/` beside the app. The resume tests read the two prompt files through the built path |
| LLR18 | Leave | **Left** | The review's reason stands: replay files are written by hand for tests |

**The count:** ten fixed, five left for the owner, three left. None was parked, and no fix needed a second try at its design apart from LLR1 (below, item 1).

### Every path checked for the key

The key enters a request in one place, the `Authorization` header (`client.ts`, `send`). What comes back enters the app in the same function. Each path from there to the run folder, a helper or a log line:

1. **A 2xx body, read as a reply:** its text, each tool call's id, name and arguments, and the finish reason. All of it is searched, with every other field of the body, before the reply is handed to the loop. Arguments are searched as text and again as what they parse to.
2. **A 2xx body's token counts:** numbers, used only to work out the spend.
3. **A 2xx body that is a refusal or was cut short:** the fault holds fixed words and the token counts. None of the body's text is kept, so it is not searched, and a refusal whose text holds the key still ends as `refusal` (the twelve-run test holds this).
4. **A 2xx body that is too large, not JSON, or no chat reply:** the fixed word `bad_response`.
5. **An error body:** only `error.code`, or `error.type`, and only in the code's shape. It is now searched too.
6. **The status:** a number in the reason line. A redirect is the fixed word `redirect`; the `Location` header is never read.
7. **Headers:** only `Retry-After` is read, and it becomes a wait in milliseconds.
8. **A `fetch` that fails, or a body that breaks off:** the fixed word `network`; the error's own text is dropped. A clock or sleep that throws is `client_error`.

From a reply the loop was handed, each of these is now behind the search in path 1:

9. **The text:** the `model_turn` row in `run-events.jsonl`; the conversation, so `lean-conversation.json` at a pause and every later request to the same host.
10. **The finish reason:** the row's `stop_reason`.
11. **A tool call's name and input:** the dispatcher, so the `tool_call` and `tool_refused` rows, `agent-session.json`'s list of calls, a helper's arguments and standard input, and what the helpers write from them (`pause-state.json`, `deferred-tool-use.json`).
12. **A tool call's id, and the words for a refused input:** the conversation only.
13. **The loop's own fault reasons:** fixed words, the name of one of the segment's allowed tools (`tool_fault <name>`; the dispatcher gives a fault only for an allowed name), or the class name of an error (`loop_error <class>`).

And onward from a reason line:

14. **`author-meta.json`'s `failure_reason`, the end row, and the log line,** all built by the driver from the reason of paths 3 to 8 and 13.

Checked and not changed: the composition root's refusals name the key's variable and never its value (an existing test); a replayed run has no key; the resume token holds a hash and no text; and the helpers inherit the process environment, which is the permission policy's stated gap for row 3.

### On-purpose breaks

Each line is one change made to the fixed code, the tests then run, and the change undone. Every one made at least one test fail.

- LLR1: a 2xx reply is not searched; a text that is JSON is not searched again; a field's name is not searched; a piece is 16 characters and not 8.
- LLR2: a code is dropped only when it holds the whole key.
- LLR14: any finish reason is handed on; the finish reason is not redacted.
- LLR5: the loop counts only a reply it was handed; the loop doesn't say the spend is missing; a cut reply carries no counts; the client drops the counts on the way out.
- LLR6: a value use of `fetch` is not reported; handing on under any name counts; `WebSocket` is not on the list; a class's `extends` is read as a type; a computed import is not reported.
- LLR11: a resume gets the start's advice.
- LLR16: no check at the ends; a check for a space only.

One break was missed the first time: "a text that is JSON is not searched again". The test's escape hid only the key's first letter, so the rest was still found as a piece. The cases now escape every character, and the break is caught by three tests.

### Found while fixing, and not in the review

1. **A refusal whose text holds the key must stay a `refusal`.** The first form of LLR1's fix searched every 2xx body, and the existing twelve-run test failed: its refusal case expects `refusal`, and got `bad_response`. The search now applies only to a reply that would be handed on. A fault keeps none of the body's text, so nothing is lost.
2. **A JSON escape hides the key from a search of the text.** A tool call's arguments are text that the loop parses. Arguments that write the key's characters as `\u` escapes hold no piece of the key as text, and the object they parse to holds all of it; that object is what a helper is handed. The search parses any text that is JSON and searches the result.
3. **A computed import was a way round the rule that no rule found.** `import(name)` with a name that isn't a text was read as `<dynamic>` and reported by nothing. FF-30.3's rule now reports it, with `process.getBuiltinModule`, `EventSource` and `Reflect.get(globalThis, "fetch")`.
4. **Two more replies that came are still not counted.** A 2xx reply whose tool calls are malformed, and one that holds the key, end as `bad_response` with no turn and no spend counted, though tokens were spent. It is LLR5's kind. It was left because the finding names two faults and the fix was kept to them. Whether to count them is the owner's.
5. **A short placeholder key can end a run.** A key of eight characters or fewer is searched for whole, as AC-LL3.1 has no lower limit. A row whose key is a common word (a placeholder for a server on this machine) ends as `bad_response` when a reply uses that word. The README now says to leave `key_env` out of such a row.
6. **What the search does not find:** the key in another encoding (base64, a URL escape, reversed), a piece shorter than eight characters, and a key split over several fields or several replies. The first two are not the key's value as AC-LL3.1 names it; the third needs an endpoint that sets out to do it.
7. **The search's cost.** For a key of 160 characters it is about 5 ms on a reply of 100 KB. The worst case measured is 1.7 s, for a key of 2 000 characters on a reply at the 4 MiB limit.
8. **A row's `stop_reason` can now read `[typed]`,** when a run typed a text equal to the finish reason. It is the text rule applied to one more field.
9. **An address with a space before it was harmless,** since `fetch` drops it; only a space after it broke the path. Both are refused, so the rule is one sentence.
10. **The permission policy's proof line for row 3 says "twelve runs".** That is still true of the first FF-30.5 test. The second test, which is where LLR1 to LLR3 are held, is not named there. The policy is the owner's file and was not edited.
11. **The README's line count** for the lean folder was 710 and is now 764. The README also gained two sentences on the search, under "How a lean run ends".

### What stays the owner's

1. **LLR4:** whether a run paused under one profile row may be resumed under another.
2. **LLR7:** whether a resume that fails on the saved conversation should leave the pause in place, so it can be tried again.
3. **LLR8:** where a read segment's turns and spend go, so the viewer's cost for a lean run is whole.
4. **LLR9:** whether the spend-cap line names the run's spend or the segment's.
5. **LLR10:** whether AC-LL9.3's words or the code change.
6. **Item 4 above:** whether a reply that ends as `bad_response` after it came is counted as a turn.
7. **Item 10 above:** whether the policy's proof line for row 3 names the second FF-30.5 test.
8. **Carried, unchanged:** the parked case of AC-LL7.4, and Phase 8's three items under "Not confirmed".
