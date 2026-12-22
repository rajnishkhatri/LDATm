---
type: plan
title: 'Tasks: unit B — the stage runner, in six waves'
description: >-
  TASKS-OK 2026-12-20. The owner accepted it as drafted; it was revised for
  the owner's answers E3, E7 and E10, and the owner confirmed the revisions
  the same day. Waves 1 to 6 (SR10 to SR69) are done, 2026-12-20: the build is
  finished. The unit's code review session is done too, 2026-12-20: Phase 8,
  at the end, has 19 findings. The unit's fix session is done too, 2026-12-20:
  Phase 9, after it, says what happened to each of the 19, and lists what stays
  the owner's. Two
  tasks are dropped (the resolve stage, the helper's no-ask flag) and one is
  added (the plain loop with the shared engine suite). Atomic tasks for the plan ldatm-stage-runner, shaped
  for an unattended build: one wave per session, at most eight tasks a wave,
  a gate task at the end of each, and every check runnable with no API key
  and no device, seen failing first. Owner gates first. Then six waves:
  routing, the contract for three stages, the stage functions with the plain
  loop, the LangGraph engine and its checkpoint, the commands with a whole run over processes, and the chaos
  fixtures with the close. After the last wave the unit gets one code review
  session and then one fix session. Includes the Stage-4 analyze record with
  the baseline gates and their counts.
tags: [sdd, plan, tasks, mobile-test-automation, ldatm, stage-runner, langgraph, ports-and-adapters]
---

# Tasks: unit B — the stage runner, in six waves

**Status:** **TASKS-OK — 2026-12-20, by the owner.** Asked whether they accept the task list (item S3 of [the approval sheet](ldatm-stage-runner.approval-sheet.md)), the owner answered "Accept the tasks". Three other answers of the same sitting changed the list (E3, E7 and E10), so the revisions went back to the owner once. Asked "Do you confirm the stage runner's revisions and its seven new defaults?", the owner answered "Confirm all". From [the plan](ldatm-stage-runner.plan.md), PLAN-OK, and [the spec](../specs/ldatm-stage-runner.spec.md), SPEC-OK, both 2026-12-20 by the same two answers. The list is as it was when the owner confirmed it (commit `c6a25bf`). No task has been started: by the owner's answer X1 ("Yes, that order") the build comes after the build, review and fixes of track A, step 2. The sheet holds every answer in the owner's words and lists what the revisions changed.

**Build so far:** the status above is as it stood at the owner's confirmation. Since then wave 1 (`SR10` to `SR19`), wave 2 (`SR20` to `SR29`), wave 3 (`SR30` to `SR39`), wave 4 (`SR40` to `SR49`), wave 5 (`SR50` to `SR59`) and wave 6 (`SR60` to `SR69`) were built on 2026-12-20. Their records are at the end of this file: [wave 1](#wave-1-2026-12-20), [wave 2](#wave-2-2026-12-20), [wave 3](#wave-3-2026-12-20), [wave 4](#wave-4-2026-12-20), [wave 5](#wave-5-2026-12-20) and [wave 6](#wave-6-2026-12-20). One point of wave 4 is the owner's to confirm: [one row of the golden events file](#for-the-owner-to-confirm-one-row-of-the-golden-events-file-follows-d1s-packages). The build added a dated "Done" note to each finished row and those records. No task's own text was changed. The build is finished: [after wave 6](#after-wave-6) come one code review session and one fix session. After wave 6's commit, the owner's [sixth change to DR-SR3](#after-wave-6-the-sixth-change-to-dr-sr3-2026-12-20) was applied in a commit of its own, and the four `todo` tests that waited on it pass.

**Task ids are stable.** A dropped task keeps its row and its id, with the reason. 46 tasks are live: the 47 of the first draft, less `SR32` and `SR33`, plus `SR37`.

**How to read a row.** `Depends` names the tasks that must be done first. `Lane` is `S` for a task that must run alone and `P` for one that can run beside another `P` task of the same wave. `Pass/fail` is the check, and "Red first" is what is seen failing before the code is written.

## Hard limits

- **No live run.** No task calls a network address, reads a key, or starts a model, a simulator, an emulator, Appium or the launcher. Every helper in a test is a stand-in, apart from `stage_contract.py` and `stage_tally.py`, which read files only.
- **No provider and no model is named** in any file a task writes.
- **Packages:** `package.json` and the lock file have an empty diff at every gate of waves 1 to 3. They change in `SR40` only, and only to the text the owner accepted (sheet D1).
- **The driver and the Author stage don't change.** `src/stages/drive.ts`, `author.ts` and `dispatcher.ts` have an empty diff at every gate. A task that seems to need a change there stops and is parked.
- **What the eval binding names by file:** `src/tools.ts`, `src/plan-schema.ts`, `prompts/*`, `adapters/claude-sdk/tools-sdk.ts` and the skills' own text have an empty diff at every gate. The helpers' folder changes by `SR11`, `SR20` and `SR21` only, and only in `stage_contract.py` and `schemas/stage-contract.json`. `intake_form.py` and `resolve_studio.py` have an empty diff at every gate.
- **One assertion changes in an existing test:** the expected package list and its count in `test/packages.test.ts`, by `SR40`. No other.
- **Nothing from a run enters this repository.** Fixture folders and the golden file are written by hand, from the helpers' schemas.
- **No task moves, renames or deletes a run folder.** Tests work in temporary folders.
- **No `.env` file is read through a shell,** and no task prints a secret.
- **The owner's files** change only to the exact text accepted on the approval sheet: `package.json`, the subjects workspace's `.eval/binding.toml`, `.sdd/binding.toml`, the CI workflow, the permission policies and ADR text.
- **Not touched:** `tooling/ldatm-app/prototype/` and `.claude/launch.json`.
- **Three strikes.** A task that fails three times is parked with a note, and the wave goes on with what doesn't depend on it (tracks plan, R7).
- **One commit per session, on the unit's branch.** Nothing is pushed or merged by the build.

---

## Checklist (criteria are measurable)

| Criterion | Measurable? | How |
|---|---|---|
| AC-SR1.1 to 1.9 | Yes | A table test over hand-written folders; a source rule for "reads files only" |
| AC-SR2.1 to 2.9 | Yes | A recording checker and a recording stage function: calls and rows in order |
| AC-SR3.1 to 3.8 | Yes | Counting stand-ins across a pause; the resume value read from the checkpoint files; for 3.8, a stand-in that waits past the cap |
| AC-SR4.1 to 4.8 | Yes | Files read back after writes; a deleted folder; a size and key rule |
| AC-SR5.1 to 5.12, 5.7 dropped | Yes | A recording helper runner: argument lists, order, caps; a word rule over the stage files |
| AC-SR6.1 to 6.5 | Yes | Skill-path-shaped folders; a file listing before and after |
| AC-SR7.1 to 7.9 | Yes | Two processes; a stop file; a signal; the child-process harness; a fake clock for `--wait` |
| AC-SR8.1 to 8.7 | Yes | The JSON line and the exit code of each command; the existing command tests unchanged |
| AC-SR9.1 to 9.6 | Yes | The golden file; an unwritable events file; the viewer's and the tally's own tests on a runner-made file |
| AC-SR10.1 to 10.6 | Yes | Source rules; a handler list; a counted `fetch` |
| AC-SR11.1 to 11.3 | Yes | A word rule; an Android fixture folder |
| AC-SR12.1 to 12.8 | Yes | The shared engine suite run for each engine; a run resumed under the other engine; a source rule on the root's import; the result line |

**AC-SR3.8 is measured on a stand-in.** The real retry page is served by the intake helper on a device failure, which no test here makes.

**One criterion is measurable only in part.** AC-SR2.6 ("before the runner's process ends") is checked for every ending the runner handles. A process killed outright leaves a start row without an end row, and the chaos fixtures show what the next advance does about it (DR-SR7, point 1).

## Owner gates (no code)

**All seven were answered by the owner on 2026-12-20.** The last column holds the option the owner chose, word for word. G1 to G6 were answered on the first draft. Three answers of that sitting changed the drafts, and G0 is the owner's answer to the revised text. No gate is open. The build never picks the other branch of a choice by itself.

| Gate | Needs | Blocks | The owner's answer, 2026-12-20 |
|---|---|---|---|
| G0 | **The owner's confirmation of the revisions** listed on the approval sheet, and of the seven new defaults (N1 to N7) | Everything | Asked "Do you confirm the stage runner's revisions and its seven new defaults?": "Confirm all" |
| G1 | H1: unit B is built now | Everything | "Yes, build it now (Recommended)" |
| G2 | S1 to S3: spec, plan, tasks accepted | Everything | S1: "Accept the spec". S2: "Accept the plan". S3: "Accept the tasks" |
| G3 | S4, A1 to A6: ADR 0031 accepted, the note on ADR 0021, the amendments by reference | Wave 1 | S4: first "walk me through proposed nodes, conditional nodes, full graph of langgraph stage runner"; after the walk-through, "Accept ADR 0031". A1: "Add the note". A2: "Accept the change". A3: "Accept". A4: "Accept the two kinds". A5: "Accept the six codes". A6: "Apply them". A4 to A6 were changed by the owner's answer E3 to one kind, five codes and three stages, and confirmed so by G0 |
| G4 | H2, P1 to P3, D1: the engine choice, the packages, the `package.json` text | Wave 4 | H2: "LangGraph 1.8.1". P1: "Accept 1.8.1". P2: "Accept 1.5.6". P3: "Accept 1.2.3". D1: "Accept that text". With E10, "Build both" |
| G5 | C1: the eval version the helpers' change starts | Wave 2 | "Accept, one version after wave 3" |
| G6 | S5: the permission policy approved | Wave 5 | "Approve the policy", and G0 for the revised rows |

**After the build, 2026-12-20: the sixth change to DR-SR3.** The owner accepted the sixth change to DR-SR3 on screen on 2026-12-20 ("Accept the change"), asked by the session that drives the waves, after waves 2, 3 and 5 found the point: replay's and report's exit rules are checked for a claimed `done` only. It was applied to the letter in a commit of its own after wave 6. [The record](#after-wave-6-the-sixth-change-to-dr-sr3-2026-12-20).

**When the build starts.** Not now. By the owner's answer X1 ("Yes, that order") it comes after the build, review and fixes of track A, step 2.

---

## Wave 1 — re-grounding, the lists, the ports, routing

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR10 | Re-ground (tracks plan, R9). Run the baseline gates and record the counts. Read what track A, step 2 left in `cli.ts`, `limits.ts` and the contract table. Check each helper command of the plan's §3 against the helper's own `--help`. Write what differs into the wave's hand-over | G1 to G3 | S | | The counts are recorded; every difference is listed or "none" **Done 2026-12-20:** the baseline was run on the merge commit `32298ce` and its counts are in [the wave's record](#wave-1-2026-12-20). Ten differences are listed there; none needed a change to the plan or to a task |
| SR11 | Five reason codes in `src/wire/reasons.ts` and in `schemas/stage-contract.json`, with their exit codes (DR-SR4). *(Six in the first draft; `awaiting_walkthrough` went with E3)* | SR10 | S | AC-SR5.1, 5.2, 7.3 | Red first: the parity test (FF-29.5) fails with one list changed. Then both lists equal; `exitCodeFor` gives 4, 4 and 3 **Done 2026-12-20:** red first, FF-29.5 named each of the five codes as "only in the app". Then both lists hold 31 codes, the five with no stored-reason prefix, and `exitCodeFor` gives 0, 5, 4, 4 and 3 on the three loops. With the new exit-code line taken out, the new test fails. `test/runner-wire.test.ts` |
| SR12 | Pause kind `approval` in `src/ports/stage.ts` and `src/wire/events.ts`. *(Two kinds in the first draft; `walkthrough` went with E3)* | SR10 | P | AC-SR3.7 | Red first: a test that writes a `paused` row of kind `approval` doesn't compile. Then it does, and the events schema test still passes with schema 1 **Done 2026-12-20:** red first, three lines with `approval` failed to compile (`TS2322`). `PAUSE_KINDS` and `PauseKind` are in `src/wire/events.ts`; the `paused` and `resumed` rows and `StageOutcome` use them. The schema is still 1, with ten row types and the same row fields |
| SR13 | The four port files, types only: `checkpoint.ts`, `helper-runner.ts`, `engine.ts`, `run-commands.ts`, with `RunnerStage` and `EngineName` | SR12 | P | AC-SR8.4 | The typecheck passes; the files import only ports and wire **Done 2026-12-20:** red first, the four modules were not found. Five tests in `test/runner-ports.test.ts`: the files hold types only, they import only ports and wire, and the closed lists refuse a fifth value at compile time. `CheckpointPointers` is in `checkpoint.ts` |
| SR14 | Fixture run folders under `test/support/fixtures/runs/`: one for each row of DR-SR1, for iOS and for Android, in the shape the helpers' schemas give, the walkthrough-wanted folder with and without its trace file among them; three in the shape the skill path leaves | SR10 | P | AC-SR1.4, 1.9, 6.2 | `schema_check.py` accepts each fixture's intake, meta and verdict files **Done 2026-12-20:** 35 folders and a README: 16 states for each platform and 3 in the skill path's shape. `schema_check.py check` accepted all 31 intake, 18 meta, 4 verdict and 2 trace files, run by hand. Two tests in `test/runner-fixtures.test.ts` hold the set and put each folder with an intake through the real `stage_contract.py` |
| SR15 | `src/runner/route.ts`: `routeOf`, `nextStage`, and the table test, each folder routed twice | SR13, SR14 | S | AC-SR1.1 to 1.6, 1.8, 1.9 | Red first: the table test fails on an empty function. Then every row passes; a source rule finds no `child_process`, no write and no `Date` in the file **Done 2026-12-20:** red first, every routing test failed on an empty function. `routeOf`, `nextStage` and `routeFacts` are in `route.ts`, 181 lines. Seven tests; the table test routes each of the 35 folders twice and checks the row it matched. Eight faults put into the function on purpose each fail a test |
| SR16 | `openPause(runDir)` in the same file, and the agreement test with `stage_tally.py`'s `furthest_stage` | SR15 | S | AC-SR1.7, 3.1 | Red first on one folder. Then each fixture's open pause is as DR-SR2 says, and both functions agree on every folder **Done 2026-12-20:** red first with the rest of the file. `openPause` gives `approval` with id `glance`, the open ask, or `review`, and nothing for the other rows. On each of the 35 folders the stage the route reached is the stage the real `stage_tally.py` prints. Two tests. Where the two differ outside the set is in the wave's record |
| SR19 | **Gate.** The baseline `test_gate` and `check_gate`, the typecheck, the docs lint | All | S | | All green, counts recorded; the hard limits' empty diffs hold **Done 2026-12-20:** all exit 0 with no key. 16 helpers; app tests 472 (454 and 18), 471 pass, 0 fail, 1 todo as before; viewer 39; typecheck; both `cas` checkers over 123 files; skill sync; the docs lint. Every empty diff of the hard limits holds |

## Wave 2 — the contract for three stages

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR20 | The ten check functions in `stage_contract.py` (DR-SR3), each with a passing and a failing selftest case. *(Eleven in the first draft; resolve's `run_id_is_intakes` is not written)* | G5, SR19 | S | AC-SR2.1, 2.3 | Red first: the selftest fails on a rule that names a missing check. Then the selftest passes with 20 more cases **Done 2026-12-20:** red first, the selftest named the eleven missing checks and failed all 20 cases (21 failures). The ten functions are in `stage_contract.py`; `missing_checks` now finds resolve's `run_id_is_intakes` and no other. Each check has a good and a bad case, called as a rule function (`CHECK_CASES`). Two example states were added for them, `replayed` and `reported` |
| SR21 | The table: the rules of intake, replay and report applied, with the five changes of DR-SR3: the mode, the claimed-outcome filter, the Android pass, the rule group, the fresh-folder check. Resolve's three rules are left `applied: false` | SR20 | S | AC-SR2.1, 2.3, 11.3 | Red first: a paused intake fixture is refused at exit. Then every fixture of `SR14` gets the answer its row expects, both platforms **Done 2026-12-20:** red first, with the 15 rules applied as first written the selftest failed on each of the five faults, the paused intake refused at exit among them. Then the five changes, as fields of the rules: `mode`, `claimed`, `passes`, `any_of`, `except`. All 15 rules have a good and a bad example (FF-29.1). The real checker gives each of the 35 folders the answer its state expects, 89 answers in all (`test/runner-contract.test.ts`). The table's list of Author files is not changed; [why](#the-author-file-list-and-the-fresh-folder-check) |
| SR22 | `src/stages/contract.ts`: the stage's name becomes a parameter | SR19 | P | AC-SR2.9 | Red first: a test asks for a `replay` check and gets the Author's. Then the argument list names the stage; the Author's tests pass unchanged **Done 2026-12-20:** red first, a `replay` request was sent as `check author`. `CheckRequest` gained an optional `stage`; a request that names none asks about the Author stage, and an answer about another stage is read as no answer. `test/contract.test.ts` and `test/stage-author.test.ts` pass with an empty diff |
| SR23 | `src/runner/with-contract.ts`: the wrapper and the marker | SR22 | S | AC-SR2.1 to 2.8 | Red first: a blocked entry still calls the stage function. Then a recording checker and stage function show the order of AC-SR2.5, and each failure path ends as its criterion says **Done 2026-12-20:** red first, all ten tests failed on a wrapper that only called the stage function. `contracting(input).withContract(stage, fn)`, `isContracted` and `selfContracted` are in `src/runner/with-contract.ts`. Ten tests in `test/runner-with-contract.test.ts`, on a recording checker, stage function and recorder |
| SR24 | The wrapper's rows through the events writer: a writer for the stage, the order number carried on, the zero usage, the `resumed` row's three names | SR23 | S | AC-SR3.4, 3.5, 6.4, 9.1 to 9.4 | Red first: a second stage's rows restart the order number. Then a file with another writer's rows gets the next number; an unwritable file changes no outcome and the drops are counted **Done 2026-12-20:** red first on the `resumed` row and on the count of dropped rows, neither of which was written. The order number never restarted, because the wrapper opens a writer for each segment; that test was seen failing with a wrapper changed to keep one writer. Five tests in `test/runner-rows.test.ts`, on real files. The events writer gained `pending()` |
| SR25 | Record in the wave's hand-over that the helpers' folder changed, so the owner starts the eval version of sheet C1. No binding file is edited | SR21 | P | | The note is there; `git diff` shows no binding file **Done 2026-12-20:** the note is in [the wave's record](#the-helpers-folder-changed-sr25) and in the hand-over. No binding file is in the diff, and no version was cut |
| SR29 | **Gate.** As `SR19`, plus the helpers' selftests | All | S | | All green, counts recorded **Done 2026-12-20:** all exit 0 with no key. 16 helpers; app tests 492 (472 and 20), 491 pass, 0 fail, 1 todo as before; viewer 39; typecheck; both `cas` checkers over 127 files; skill sync; the docs lint. Every empty diff of the hard limits holds |

## Wave 3 — the helper runner, the three stage functions, and the plain loop

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR30 | `src/adapters/helper-exec/runner.ts` over `src/exec.ts`, and `test/support/stand-in-helpers.ts` | SR29 | S | AC-SR5.1, 5.10 | Red first: a helper past its cap is still running after the test. Then its process group is gone, the fault says `timeout`, and no call goes through a shell **Done 2026-12-20:** red first, over the spawn the app already had, the helper's own process ended and the child it had started was still running. `execInGroup` in `src/exec.ts` starts a helper as the leader of its own process group and ends the group; `helperExec` in `src/adapters/helper-exec/runner.ts` adds the cap and the faults. Five tests in `test/runner-helper-exec.test.ts`, on stand-in scripts run by the test's own interpreter. `test/support/stand-in-helpers.ts` holds a helper runner that starts no process and writes what the real helpers leave |
| SR31 | `src/runner/stages/intake.ts` | SR30 | P | AC-SR3.8, 5.2, 5.5, 5.6 | Red first on "no intake.json serves the form". Then the three folder states give `start`, `provision` and done; a failed provision gives `provision_failed`; `provision` is called with no flag about asking; a stand-in for provision that waits as the retry page does is ended at its cap with `helper_unavailable`, and the next call runs provision again **Done 2026-12-20:** red first, all five intake tests failed on a function that never served the form. `intakeStage` is in `src/runner/stages/intake.ts`. On both platforms' folders the three states give `start`, `provision` and done, and `provision`'s argument list is the command, the run folder and the subjects root, under a cap of 600,000 ms. The retry page's wait is a stand-in script through the real helper runner with the cap set to 350 ms: it is ended with its process, twice, and the second call ran provisioning again |
| SR32 | **Dropped on 2026-12-20** by the owner's answer E7, "Let helpers ask". It added `provision --no-ask` to `intake_form.py`. The helper is not changed; `SR31` covers the cap | | | | |
| SR33 | **Dropped on 2026-12-20** by the owner's answer E3, "Leave resolve out". It wrote a resolve stage function. `SR15` routes a missing walkthrough to `blocked` instead | | | | |
| SR34 | `src/runner/stages/replay.ts` | SR30 | P | AC-SR5.3, 5.8, 5.12 | Red first: a meta whose `script_path` is `../x.py` is run. Then only a base name inside the run folder is run; the argument list has the script, 1 or 20 runs by profile, and the ledger path; a non-zero exit reports what the files show **Done 2026-12-20:** red first, a function that ran the path as written ran `../x.py`. `replayStage` is in `src/runner/stages/replay.ts`. It runs the base name only, and only when that is a plain file of the run folder: a link out of the folder, a folder and a missing name are not run. Three tests |
| SR35 | `src/runner/stages/report.ts` | SR30 | P | AC-SR5.9 | Red first. Then the builder and the schema check run in that order, once each **Done 2026-12-20:** red first on a function that ran nothing. `reportStage` is in `src/runner/stages/report.ts`. Two tests |
| SR36 | `test/runner-stages.test.ts`: each of the three stage functions called directly, wrapped, on both platforms' fixtures; the word rule over `src/runner/` | SR31, SR34, SR35 | S | AC-SR5.4, 5.11, 11.1 | FF-31.2's first half passes. The word rule finds no platform, provider or model name **Done 2026-12-20:** 16 tests in `test/runner-stages.test.ts`, the ten of `SR31`, `SR34` and `SR35` among them. Each stage function is called directly and wrapped, over the real checker, on both platforms' folders, and both platforms get the same helper calls. The word rule reads `src/runner/` and the two new adapter folders. **Two tests are `todo`,** the owner's: [the helper fault in a wrapped replay or report](#two-todo-tests-the-owners) |
| SR37 | **New on 2026-12-20,** for the owner's answer E10. `test/support/engine-suite.ts`, the shared engine suite, written against the `StageEngine` port; then `src/adapters/plain-loop/engine.ts`; `test/runner-engines.test.ts` runs the suite for the plain loop | SR36 | S | AC-SR3.3, 7.8, 12.2, 12.4, 12.5 | Red first: the suite fails for a test engine that runs a named stage twice, and for one that goes past its step bound. Then the plain loop passes every case: a run with two pauses, a failed intake that ends the advance, a failed Author stage that goes on to report, a blocked folder, a bound of two steps on a three-stage run. It writes no file **Done 2026-12-20:** red first, the suite failed for an empty engine in every case, and it fails for an engine that runs a named stage twice and for one that goes past its step bound, each in its own cases only. `engineSuite` is in `test/support/engine-suite.ts`: six cases, each for both platforms. `plainLoop` is in `src/adapters/plain-loop/engine.ts`, 39 lines, and passes all of them. Five tests in `test/runner-engines.test.ts`. [How wave 4 runs the suite](#the-engine-suite-for-wave-4) |
| SR39 | **Gate.** As `SR29` | All | S | | All green, counts recorded **Done 2026-12-20:** all exit 0 with no key. 16 helpers; app tests 518 (492 and 26), 515 pass, 0 fail, 3 todo (the one from before and the two of `SR36`); viewer 39; typecheck; both `cas` checkers over 138 files; skill sync; the docs lint. Every empty diff of the hard limits holds |

## Wave 4 — the packages, the checkpoint, the LangGraph engine

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR40 | `package.json` and the lock file to the accepted text; `RUNTIME_PACKAGES`; the list and count in `test/packages.test.ts` | G4, SR39 | S | AC-SR10.4 | Red first: FF-28.6 fails with the list at two. Then it passes at five; `npm ci --ignore-scripts` installs 22 more packages than before and no install script runs **Done 2026-12-20:** red first, FF-28.6 failed with "expected 5, actual 2". `package.json` has D1's text; the lock file was made by the sheet's own command, `npm install --package-lock-only --ignore-scripts`, and went from 115 package entries to 136. The 21 new ones are the sheet's D2 list, name for name and version for version, all from the npm registry, none marked as having an install script. `npm ci --ignore-scripts` then added 129 packages where it added 108 before, and changed neither file. No install script ran. This row says 22 more; the sheet's D2 says 21 new entries, and 21 is what came ([choice 2](#choices-made-in-this-wave-3)) |
| SR41 | `src/adapters/langgraph/tracing-off.ts`, imported first by the engine, and `test/runner-tracing.test.ts` | SR40 | P | AC-SR10.1, 10.2 | Red first: with `LANGSMITH_TRACING=true` the handler list has a tracer. Then it is empty, and a counted `fetch`, `http.request` and socket connect show 0 **Done 2026-12-20:** red first, with any one of the four variables `"true"` the handler list was `["langchain_tracer"]`, and with an empty switch module it stayed so. `tracing-off.ts` sets the four to `"false"` and imports nothing; it is the first import of `engine.ts`, `graph.ts` and `saver.ts`, and a source rule holds that. One test in `test/runner-tracing.test.ts`, its own process: the shell asks with all four, the engine is loaded, the list is empty, and a start and a resume through the engine count 0 for `fetch`, `http.request`, `https.request` and a socket's connect |
| SR42 | `src/adapters/checkpoint-file/files.ts` | SR39 | P | AC-SR4.1, 4.2, 4.4, 4.5, 4.7 | Red first: a value with a `prose` key is written. Then it is refused; a cut file reads as absent; a temporary file left behind changes no read; `discard` leaves a sibling file alone **Done 2026-12-20:** red first, a store that wrote what it was handed kept a value with a `prose` channel, and all seven tests failed. `checkpointFiles({ runDir, runId })` checks a closed shape on every write and again on every read, where every text is an id. Seven tests in `test/runner-checkpoint-files.test.ts`: refused values with nothing written, another run's thread, the 16 KB bound, a failed rename that leaves no temporary file, damaged and temporary files read as absent, `discard` beside sibling files, and a checkpoint folder that is a link |
| SR43 | `src/adapters/langgraph/saver.ts`: `BaseCheckpointSaver` over `CheckpointFiles`, typed | SR40, SR42 | S | AC-SR4.6 | Red first: the typecheck fails on an empty class. Then `getTuple`, `list`, `put`, `putWrites` and `deleteThread` pass a put-then-get test and a pending-writes test **Done 2026-12-20:** red first, the typecheck failed on the empty class: `TS2654`, missing `getTuple`, `list`, `put`, `putWrites`, `deleteThread`. `FileSaver` in `saver.ts` is typed against `BaseCheckpointSaver` of the installed 1.2.3 and keeps nothing in memory. Five tests in `test/runner-saver.test.ts`, each call held against the package's own `MemorySaver` as the reference: put-then-get, pending writes, `deleteThread` and another thread, refused values, damaged files. Three faults put in on purpose each failed a test |
| SR44 | `graph.ts` and `engine.ts`: four stage nodes that ask the route first, the one wait node, edges that call the route, the step bound | SR43, SR37 | S | AC-SR3.3, 3.6, 7.8, 10.6, 12.2, 12.4 | Red first: the shared suite of `SR37` fails for an empty LangGraph engine. Then it passes every case the plain loop passes; no node has a retry policy (FF-31.9) **Done 2026-12-20:** red first, the suite gave 66 findings for an engine that ends every advance `done`. `langGraphEngine()` now passes every case the plain loop passes, six cases on both platforms, and `git diff` of the suite's file is empty. All seven points are met; none is parked. Six more tests in `test/runner-graph.test.ts`, over the real checkpoint files: no node has a retry policy and a graph with one is found (FF-31.9); a resume hands over `{ id }` and nothing else; the bound and the recursion backstop; a refused write; a throw; a done or blocked run touches no store. The step bound is the engine's own count, not LangGraph's recursion limit ([choice 14](#choices-made-in-this-wave-3)) |
| SR45 | The resume: compare the waiting interrupt with the open pause, resume by id or discard | SR44 | S | AC-SR3.1, 4.3, 4.8 | Red first: a stale checkpoint resumes the wrong pause. Then it is discarded and the files route; a resume naming another pause ends `pause_mismatch` **Done 2026-12-20:** the comparison was written with `SR44`, so the red was seen by taking it out: an engine that trusts the checkpoint handed `ask-2` to the wait node that held `ask-1`, and ended `pause_mismatch` where the files should have routed. With the comparison, the stale checkpoint is thrown away and the files route, in both directions. A resume that names another pause than the wait node holds ends `refused` with `pause_mismatch`, runs no stage and leaves no checkpoint. Six tests in `test/runner-resume.test.ts`; the last runs the whole shared suite with the checkpoint folder deleted before every advance (AC-SR4.8). Seven faults put into the engine each failed a test |
| SR46 | The import rules in `test/import-rules.test.ts`, and `test/runner-checkpoint.test.ts` over a run with two pauses | SR45 | P | AC-SR10.3, 10.5, 4.6 | FF-31.1 and FF-31.4 pass; each fails on its made-up bad example **Done 2026-12-20:** three rules added to `test/import-rules.test.ts`, each with made-up bad files: `@langchain/*` only under `src/adapters/langgraph/`; no adapter imported under `src/runner/` or `src/ports/`; the tracing switch first. No assertion that was there changed. `test/runner-checkpoint.test.ts`, three tests: the shared suite run over real checkpoint files in each run folder, every file left after every advance held to DR-SR5 by a checker written apart from the store's; that checker on 15 bad files; and `discard` beside look-alike files. FF-31.1's third part, the root's import inside its branch, is `SR54`'s |
| SR49 | **Gate.** As `SR29`, plus the two `cas` checkers | All | S | | All green, counts recorded; the lock file's package count is stated **Done 2026-12-20:** all exit 0 with no key. 16 helpers; app tests 550 (518 and 32), 547 pass, 0 fail, 3 todo, at the wave's second commit; viewer 39; typecheck; both `cas` checkers over 150 files; skill sync; the docs lint. The lock file has 136 package entries, 115 before. Every empty diff of the hard limits holds. [The record](#wave-4-2026-12-20) |

## Wave 5 — the advance, the lock, the stop, the commands

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR50 | `src/runner/advance.ts`: lock, route, wrapped stages, engine, result | G6, SR49 | S | AC-SR2.8, 6.1, 6.3 | Red first: an unwrapped stage function is accepted. Then it is refused; a blocked folder ends `blocked` and the folder's listing is unchanged **Done 2026-12-20:** red seen (an unwrapped stage function was accepted: "Missing expected rejection"). `advance.ts` takes the lock, watches for a stop, routes, hands the engine the wrapped stages and maps the ending to a `RunResult`. An unwrapped stage function is a throw before the lock, the engine and any row. A blocked folder ends `blocked` with its listing and times unchanged. 10 tests in `test/runner-advance.test.ts`. [The record](#wave-5-2026-12-20) |
| SR51 | `src/runner/lock.ts` and `test/runner-lock.test.ts` | SR50 | P | AC-SR7.1, 7.2, 7.6 | Red first: two advances run at once. Then the second ends `lock_held`; a lock with a dead process id is taken over; no lock is left after done, paused, failed or a throw **Done 2026-12-20:** red seen (a second advance ran beside the first). Then the second ends `lock_held` and writes nothing; a lock that names a dead process, or can't be read, is taken over and said on the error stream; no lock is left after done, paused, failed, blocked, refused or a throw. 8 tests in `test/runner-lock.test.ts`. [The record](#wave-5-2026-12-20) |
| SR52 | `src/runner/stop.ts`, the signals, and `run_stopped` | SR50 | P | AC-SR7.3 to 7.5 | Red first: a stop file is ignored. Then a slow stand-in is aborted, its end row says `run_stopped`, no further stage runs; a stop naming another lock id does nothing **Done 2026-12-20:** red seen (a stop file was ignored: no poll). Then a stop request that names the running lock, `SIGINT` and `SIGTERM` each abort the stage's signal once, the end row says `run_stopped` for intake, no further stage runs, and a request naming another lock id does nothing. 13 tests in `test/runner-stop.test.ts`, 2 of them `todo`, the owner's: DR-SR3 (a stopped replay and a stopped report, through the advance and the real checker). [The record](#wave-5-2026-12-20) |
| SR53 | `src/runner/commands.ts`: `RunCommands`, with `status` | SR51, SR52 | S | AC-SR8.1 to 8.3, 8.6 | Red first on `status`. Then a status call leaves the folder's listing and times unchanged; `stop` with no runner writes nothing **Done 2026-12-20:** red seen on `status` and the three others ("not built"). Then `status` reads files only, through no engine and no helper, and leaves the folder's listing and times unchanged; `stop` with no live runner of this run answers `not_running` and writes nothing; `start` and `resume` refuse bad input with nothing written. AC-SR8.2 is met for intake as worded; nothing is parked. 18 tests in `test/runner-commands.test.ts`. [The record](#wave-5-2026-12-20) |
| SR54 | `src/cli.ts` and `src/args.ts`: the first argument `run`, its four subcommands, `--engine` and `ENGINE_NAMES` | SR53 | S | AC-SR8.4, 8.5, 8.7, 11.2, 12.1, 12.3, 12.7, 12.8 | Red first: `run status` is an unknown flag. Then each command prints one JSON line with the exit code of DR-AP2; no `--engine` runs `langgraph` and the result says so; `--engine other` ends `bad_input`; a source rule finds the LangGraph adapter imported only inside its branch; every existing command test passes unchanged **Done 2026-12-20:** red seen (`run status` exited 2, a usage error). Then each command prints one JSON line with DR-AP2's code; no `--engine` runs `langgraph` and the result says so; `--engine other` ends `bad_input`; FF-31.1's third source rule holds on `cli.ts` and fails on twelve made-up bad examples; every existing command test passes with an empty diff. 11 tests in `test/runner-cli.test.ts` and 1 more in `test/import-rules.test.ts`. [The record](#wave-5-2026-12-20) |
| SR55 | `--wait` | SR54 | P | AC-SR7.9 | Red first. Then with a fake clock: a pause that closes is resumed once; a pause that doesn't ends `paused` at the cap **Done 2026-12-20:** red seen (nothing waited: no status read). Then, on a made-up clock: a pause that closes is resumed once and the run goes on; a pause that doesn't ends `paused` when the cap passes, with one advance, a status read each second, no helper and no lock held while waiting. 7 tests in `test/runner-wait.test.ts`. [The record](#wave-5-2026-12-20) |
| SR56 | `test/runner-e2e.test.ts`: one whole run on stand-ins and the scripted Author loop, over separate processes, with two pauses, once for each engine; the counting stand-in; the golden file, the same for both | SR54 | S | AC-SR3.2, 9.5, 12.4, FF-31.5 | Red first: the golden file differs. Then the rows match, every device effect is counted once, and a resume with nothing answered changes no count **Done 2026-12-20:** red seen twice (no golden file; then one changed row of it, which showed as a difference). Then, for each engine, one whole run over ten processes (six that advance and four status reads) with two pauses: the stage rows equal `test/fixtures/runner-golden.jsonl`, written by hand before the first run and the same file for both; provisioning and the replay are each counted once; a resume with nothing approved or nothing answered changes no count. 7 tests in `test/runner-e2e.test.ts`. `test/fixtures/events-golden.jsonl` has an empty diff. [The record](#wave-5-2026-12-20) |
| SR59 | **Gate.** As `SR49` | All | S | | All green, counts recorded **Done 2026-12-20:** all exit 0 with no key. 16 helpers; app tests 625 (550 and 75), 620 pass, 0 fail, 5 todo; viewer 39; typecheck; both `cas` checkers over 165 files; skill sync; the docs lint. Every empty diff of the hard limits holds. [The record](#wave-5-2026-12-20) |

## Wave 6 — chaos, adopted runs, the readers, the close

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR60 | `test/support/runner-child.ts`: runs an advance in a child process with a stage or a checkpoint store that ends the process at a named point. The hook is in the test's own composition, not in `src/` | SR59 | S | AC-SR7.7 | A source rule finds no test hook under `src/`; the harness ends a child at point 1 and reports its exit **Done 2026-12-20:** red seen: with a line put into `src/runner/advance.ts` that ends the process when a variable is set, the rule fails with three findings; the file was put back. The rule reads every file of `src/` and is shown 13 bad examples. `test/support/runner-child.ts` composes at `runCommands(parts)` from the root's own parts and ends its own process with `SIGKILL` at one of six named places; the harness ends a child at point 1 after replay and reports the signal, the lock it left and the open start row. With no point named, a whole run through it gives the golden rows and the app's helper calls, for both engines. 5 tests. [The record](#wave-6-2026-12-20) |
| SR61 | The chaos fixtures at DR-SR7's five points, after each stage where the point applies: points 1 to 3 for both engines, points 4 and 5 for LangGraph | SR60 | S | AC-SR7.7, 2.6 | Red first, with the node's route check removed in a test double: replay's device effect is counted twice. Then every case counts each device effect once **Done 2026-12-20:** red seen: an engine double that trusts its checkpoint and whose node asks no route runs replay twice after a death at point 2 (`provision` 1, `replay` 2). With the node's check back in the double, and with the app's engine, once. Then 46 cases, each one death, a resume by the app's own command, and on to the run's end: point 1, 12 (six stage endings, both engines); points 2 and 3 under the plain loop, where they are one point, 6; point 2 under LangGraph, 6; point 3, 4; point 4, 2; point 5, 16. In every case `provision` and `replay` are counted once, so are the Author's ask, resume and finalize, and the rows have no gap but point 1's open start row. 49 tests in three files. [The record](#wave-6-2026-12-20) |
| SR62 | The checkpoint deleted, damaged and stale at each pause; the events file unwritable for a whole run | SR60 | P | AC-SR4.2, 4.3, 4.8, 9.1 | FF-31.6 passes; the unwritable run ends as the writable one does **Done 2026-12-20:** red seen with on-purpose breaks in a copy of the app: an engine that resumes a waiting checkpoint without comparing it with the open pause fails both stale-pause cases, and a store that throws on a file it can't read fails every case under LangGraph. At each of the two pauses, seven changes to the checkpoint: deleted, the newest file cut short, the newest file missing, every file not JSON, every file empty, one that waits on the other pause, and the checkpoint of the finished run. After each the run ends as the untouched one does, with each device effect once. A whole run whose events file can't be written (a folder is at its path) has the same endings, the same helper calls and the same files as the writable one, for both engines. 17 tests in two files. [The record](#wave-6-2026-12-20) |
| SR63 | Adopted runs: the three skill-path folders of `SR14` resumed to their ends; a run started by the runner, taken on by the Author command, and resumed by the runner; a run paused under one engine and resumed under the other, both ways; the walkthrough-wanted folder, blocked, then resumed once its trace file is there | SR60 | P | AC-SR1.9, 6.1 to 6.5, 12.6 | Each ends as its fixture expects; no file but the events file and the checkpoint folder is new; the engine change counts each device effect once (FF-31.13) **Done 2026-12-20:** the three skill-path folders: the intake-ready one is resumed to its end through one ask; the authored one ends `failed` at replay's entry, because no fixture is sealed (wave 1's choice 13), and a sealed folder of the same shape, made at test time, is replayed and reported; the replayed one is reported. A run the runner started is taken on at its ask by the Author stage outside the runner, and the runner's resume then replays and reports, with the order numbers carried on. A run paused under one engine and resumed under the other, at either pause, both ways and back again, has the helper calls and the rows of a run under one engine. A walkthrough-wanted folder is blocked and, with its trace file there, goes on. New in a folder are only the stages' own files, the events file and the checkpoint folder. 28 tests in two files, one of them `todo` (AC-SR11.3, [below](#six-todo-tests)). [The record](#wave-6-2026-12-20) |
| SR64 | The viewer's and the tally's tests on the runner-made events file of `SR56` | SR56 | P | AC-SR9.6 | One new case in each Python test passes with no change to `build_viewer.py` or `stage_tally.py` **Done 2026-12-20:** two cases in `viewer/test_build_viewer.py`, on a run made at test time in a temporary folder by `test/support/runner-made-run.ts`. The viewer reads all 28 rows of the runner-made events file and skips none; the tally finds one card, no start without an end, no dropped row, no torn line and no unknown type. Neither reader changed, and nothing is parked. The tally's case lives in the viewer's test file, since the tally's only test is the self-test inside `stage_tally.py`. Red seen with an on-purpose break: a pause written as a row type no reader knows fails both cases. [The record](#wave-6-2026-12-20) |
| SR65 | The policy's offline probe: a test that the card's tool list is the loop's own, that the Author stage isn't started without the approval file, and that the runner's own code holds no SDK option | SR56 | P | AC-SR11.2 | Each of the three fails on its bad example and passes on the code **Done 2026-12-20:** `test/runner-policy-probe.test.ts`, 4 tests, no model and no key. (1) The card of a run the runner drives is, field for field, the card the Author stage writes with no runner, its tool list the loop's own, and no row of the runner's holds a tool list; five bad examples. (2) With no approval file the Author stage is not started, for the two folders written without it and the nine whose next stage is the Author with the file taken away, under both engines; the bad example is a route that skips row 3, which starts it. (3) No file of the runner's own code imports the SDK or holds the name of one of the 70 members of the installed SDK's `Options` type, read from its type file at test time; ten bad examples. The package and its adapter's folder are named through the app's own lists, so the test file names no vendor. Red seen on the code too: the first run found `resume` in three files not yet listed. [The record](#wave-6-2026-12-20) |
| SR66 | The close: the app's README section for `run`, the unit's hand-over for the review session, what was parked | All above | S | | The hand-over names every parked task or "none"; the docs lint passes **Done 2026-12-20:** the README's section for `run`, with the test file that holds each statement; the map from FF-31.1 to FF-31.13 to their tests, in the record; `track-b-handover.md` in the shared notes folder. Parked: none. The docs lint passes. [The record](#wave-6-2026-12-20) |
| SR69 | **Gate.** The full `test_gate`, `check_gate`, the typecheck, both `cas` checkers, the docs lint | All | S | | All green, counts recorded against the baseline below **Done 2026-12-20:** all exit 0 with no key. 16 helpers (16 at the Stage-4 baseline); app tests 728 (335 at the baseline, 625 before this wave, 103 new), 722 pass, 0 fail, 6 todo; viewer 41 (33 at the baseline, 39 before); typecheck; both `cas` checkers over 183 files (86 at the baseline); skill sync, 12 families; the docs lint, 2 bundles. Every empty diff of the hard limits holds, and `src/` has an empty diff. [The record](#wave-6-2026-12-20) |

## After wave 6

1. **One code review session** on the unit's whole diff. It changes no code and records its findings, most severe first.
2. **One fix session** for those findings.
3. The owner's own steps, none of them the build's: the first live run through the runner, and the first on Android.

---

## Stage-4 analyze (2026-12-20)

Read-only. Run on the branch `claude/spec-b-stage-runner-ebbf07` at `793f23f`, with no key and no device.

### Baseline

| Gate | Command | Result |
|---|---|---|
| `check_gate` | `python3 tooling/skill-sync/skill_sync.py check` | Exit 0. 12 families, 0 drifted, 0 shadow |
| `test_gate`, part 1 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | PASS, 16 helpers |
| `test_gate`, part 2 | `npm --prefix tooling/ldatm-app test`, with both key variables unset and an empty config folder | 335 tests, 335 pass, 0 fail, 0 skipped |
| `test_gate`, part 3 | `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` | 33 tests, OK |
| Typecheck | `npm --prefix tooling/ldatm-app run typecheck` | Exit 0 |
| Anti-pattern checker | `cas_ap_check.mjs` over `tooling/ldatm-app` | Exit 0. 0 findings, 3 info, 86 files |
| Guard checker | `cas_guard_check.mjs` over `tooling/ldatm-app` | Exit 0. 0 errors, 0 warnings, 86 files |
| Docs lint | `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` | 2 bundles, 0 warnings, 0 failures |

The worktree has no `node_modules`. The app's gates were run through a temporary link to the main checkout's folder, whose lock file is byte-equal. The link was removed afterwards and is not in the commit.

### Grounding

| The plan says | Probed | Found |
|---|---|---|
| The seams `StageFn`, `StageOutcome`, `CheckpointPointers` are in `src/ports/stage.ts` | Read | `StageFn` and `StageOutcome` are there. **`CheckpointPointers`, `nextStage` and `withContract` are named in the foundation spec's §8.2 and are in no source file.** `SR13`, `SR15` and `SR23` write them |
| The Author stage wraps itself | `src/stages/author.ts` | Yes: entry check in `admit`, the exit check, both rows |
| `contract.ts` names the Author stage | `src/stages/contract.ts` | Yes, in the argument list and in `readAnswer`. `SR22` makes it a parameter |
| The Author stage's signal is never aborted today | `src/cli.ts:110`, `:153` | Yes: a new `AbortController().signal`. The runner hands its own |
| A cancel maps to `runner_error` | `src/stages/drive.ts:688` | Yes (DR-SR4's gap) |
| The reasons are a closed list in two places | `src/wire/reasons.ts`, `stage-contract.json` | Yes, 26 codes each |
| Rules for four stages exist, unapplied | `stage-contract.json` | Yes: 5, 3, 5 and 5 rules, all `applied: false` |
| Eleven named checks are missing | `stage_contract.py` | Yes. The checker has 12 functions; none of the eleven. After E3 this unit writes ten; resolve's `run_id_is_intakes` stays unwritten |
| `RUNTIME_PACKAGES` is two names | `src/wire/limits.ts:13` | Yes |
| The app has a helper spawn to reuse | `src/exec.ts` | Yes, 31 lines, `defaultExecFile` |
| `appium_python` comes from the binding | `src/binding.ts`, `.ldatm/binding.toml` | Yes. Its value is a command with one argument, so it is split as the Author's tools split it |
| `intake_form.py` has `preflight`, `start`, `provision` | Its argument parser | Yes. `provision` has `--skip-boot` and no flag about asking. By the owner's answer E7 it is left so |
| The retry page leaves its address in a file | `intake_form.py:1405` | Yes: `unreachable-choice.json` in the run folder, `{ "url": … }` |
| `report_build.py build`, `schema_check.py check` | Their parsers | Yes |
| `stage_tally.py` has `furthest_stage` | `stage_tally.py:103` | Yes |
| The new folders and port files are free names | Listed | `src/runner/`, three adapter folders and four port files don't exist |
| No LangChain package is in the app | `package.json`, the lock file | None |
| The packages and versions of DR-SR9 | The registry, on 2026-12-20, and the probe's lock file | As the spec's §3.1 states |
| ADR 0031 is the next free number | The ADR folder | 0030 is the newest |

### Cross-check

- **Spec to tasks.** Every criterion of §6 is named by at least one task's `EARS` column. AC-SR2.6 is covered in part, as the checklist says.
- **Spec to plan.** Every file the criteria imply is in the plan's §2. Every fitness function of the spec's §10 is in the governance table with a wave and a test file.
- **Plan to constitution.** The plan's §9. The one new abstraction, the engine port, is argued in §1, choice 3.
- **New dependencies.** Three, each an ADR trigger and each an item on the approval sheet (P1 to P3). None is added before gate G4.

### After the sitting (2026-12-20)

The owner answered all 37 items. Three answers changed the drafts (E3, E7, E10), and the cross-check was run again on the revised text.

- **Spec to tasks.** 89 live criteria, each named by at least one live task's `EARS` column. AC-SR5.7 is dropped and no task names it.
- **Tasks.** 46 live, 2 dropped with their rows kept. Wave sizes: 8, 7, 7, 8, 8, 8.
- **Gates run again on the revised documents:** the docs lint, 0 warnings and 0 failures; `skill_sync.py check`, exit 0. No code changed, so `test_gate` was not run again: the baseline above stands.
- **The owner's confirmation, 2026-12-20:** "Confirm all", to the revisions and the seven new defaults. Nothing in the documents changed with it but their status lines, so the cross-check above stands.
- **Grounded for the revisions:** `furthest_stage` answers `resolve` when only the trace file is there (`stage_tally.py:103`), so AC-SR1.7 reads it as `intake`. The retry page is served inside `provision` and writes `unreachable-choice.json` (`intake_form.py:1342`, `:1405`).

### Findings

| Level | Finding | Where it goes |
|---|---|---|
| CRITICAL | None | |
| HIGH | The probe shows the checkpoint adds no durability. The owner decided on LangGraph before that was known | Sheet H2. **Answered:** "LangGraph 1.8.1", and E10 "Build both" |
| HIGH | Applying three stages' rules changes the helpers' folder, which the eval binding names, so an eval version starts | Sheet C1; gate G5. **Answered:** "Accept, one version after wave 3" |
| MEDIUM | `provision` waits on a person when the intake's policy says `ask` | **Answered by E7:** "Let helpers ask", with the 600-second cap kept. `SR32` is dropped; AC-SR3.8 states the exception |
| MEDIUM | New after the sitting: with two engines, what a failed stage does when the route names it again had to be one stated rule | AC-SR12.2; CQ-SR14, confirmed by the owner on 2026-12-20 ("Confirm all") |
| MEDIUM | New after the sitting: a made-up `navigation-trace.json` lifts the walkthrough block, since resolve's rules are not applied | The policy's injection table; stated as a gap |
| MEDIUM | A stop during the Author stage writes `runner_error` | CQ-SR6; deferred in the spec's §12 |
| MEDIUM | The first-cut rules of the three stages had five faults found by reading (DR-SR3). Real folders may show more | `SR14`, `SR21` |
| LOW | The helper time caps of the plan's §3 are proposals | `SR10` |
| LOW | The skill path takes no lock | The spec's §11; ungoverned, and said so |

---

## Wave 1 (2026-12-20)

Built in one unattended session on the branch `claude/track-b-wave1-5868c1`. The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started, no key was read, and no network address was called apart from one `npm ci`.

### Where the build started

The branch was at `e1b11f3`, the last commit of track A, step 2, with a clean worktree. The accepted documents of this unit were on `claude/spec-b-stage-runner-ebbf07` at `6e3cb2b`. That branch was merged in as `32298ce`, an ordinary merge commit. Two files conflicted, as expected, and no other:

- **`docs/architecture/index.md`.** Both sides are kept: this branch's line for ADR 0030 (Accepted, built) and the spec branch's new line for ADR 0031. The spec branch's own line for ADR 0030 was the older text, unchanged since the two branches parted, so nothing of that branch was dropped.
- **`docs/architecture/log.md`.** All five entries are kept, newest first by the time of their commits: track A, step 2 built; the owner confirms this unit's revisions; the owner answers the 37 items; this unit's drafts; the owner accepts the lean loop's documents.

The lean loop's spec, plan, task list, permission policy, approval sheet and ADR 0030 are byte-for-byte as at `e1b11f3`. `npm ci` was then run once in `tooling/ldatm-app/`; it changed neither `package.json` nor the lock file.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0, before and after.

| Gate | Before, on `32298ce` | After |
|---|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 454 tests: 453 pass, 0 fail, 0 skipped, 1 todo | 472 tests: 471 pass, 0 fail, 0 skipped, 1 todo |
| `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `python3 tooling/skill-sync/skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `npm --prefix tooling/ldatm-app run typecheck` | exit 0 | exit 0 |
| `node .claude/skills/cas-build/scripts/cas_ap_check.mjs tooling/ldatm-app` | 0 findings, 3 info, 0 stale rules, 113 files | 0 findings, the same 3 info, 0 stale rules, 123 files |
| `node .claude/skills/cas-guard/scripts/cas_guard_check.mjs tooling/ldatm-app` | 113 files, 0 errors, 0 warnings | 123 files, 0 errors, 0 warnings |
| `python3 .cursor/skills/okf-curator/scripts/okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

The one todo test is the parked case of track A, step 2. It was left alone.

**The 18 new tests:** 2 in `test/runner-wire.test.ts`, 5 in `test/runner-ports.test.ts`, 2 in `test/runner-fixtures.test.ts`, 9 in `test/runner-route.test.ts`.

**What changed.** Four files that existed: `src/wire/reasons.ts`, `src/wire/events.ts`, `src/ports/stage.ts` and `schemas/stage-contract.json`, 59 lines added and 6 removed. New: four port files (`checkpoint.ts`, `helper-runner.ts`, `engine.ts`, `run-commands.ts`), `src/runner/route.ts`, the four test files above, `test/support/run-fixtures.ts`, and 35 fixture folders with a README under `test/support/fixtures/runs/`. And this file.

**The empty diffs of the hard limits hold.** `git diff` against `32298ce` is empty for `package.json`, the lock file, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `src/adapters/`, `src/cli.ts`, `src/args.ts`, the viewer, `prototype/`, both binding files, the CI workflow, every ADR and every test file that existed. Under the helpers' folder only `schemas/stage-contract.json` changed.

### What the re-grounding found (`SR10`)

The Stage-4 grounding table was probed again on `32298ce`. It holds, with these differences. None needed a change to the plan or to a task's text, so `sdd-replan` was not used.

1. **Line numbers moved with track A, step 2.** `src/cli.ts` is 410 lines and has three loop branches. The Author stage is called with a new `AbortController().signal` at lines 124, 167 and 311, where the table says 110 and 153. `drive.ts:688`, `limits.ts:13`, `stage_tally.py:103` and `intake_form.py:1405` are as recorded. The lists are as recorded: 26 reasons before this wave, 12 check functions with none of the eleven, two runtime packages, no LangChain package.
2. **The helper commands of the plan's §3 match the helpers' own parsers.** `intake_form.py preflight` takes `--subjects-root --test --platform --app --env --profile`, and also `--runs-dir --run-dir --run-id --appium-url`. `start` takes `--run-dir --subjects-root --open-os-browser`. `provision` takes `--skip-boot` and nothing else. `report_build.py build` and `schema_check.py check <kind> <path>` are as the plan says.
3. **`intake_form.py` has no `status` command.** AC-SR8.2 lets `status` run "the helpers' read-only status commands". For intake there is none to run. The helper does have `wait`, with a default timeout of 900 seconds, and `serve`. Wave 5's `status` reads the files instead (`SR53`).
4. **The helpers' own waits fit inside the plan's caps.** `start` waits 5 seconds for its server, against a cap of 10. Provisioning's boot probe has a 240 second timeout and its readiness checks have their own, against a cap of 600. The caps stay proposals.
5. **`preflight` deletes an `intake.json` and a `glance-csrf.token` already in the run folder.** A second preflight on a run folder wipes an approval. Wave 5's `start` must not call it on a folder that holds an intake (`SR53`).
6. **"A form was served" is the file `server-state.json`.** `start` deletes and rewrites it, and it stays after the approval. Provisioning refuses an intake that is not bound to `glance-csrf.token`.
7. **The tally and the route differ outside the fixture set, in three known ways.**
   - `run-events.jsonl` and `helper-calls.jsonl` are in the contract table's Author file list. So `furthest_stage` calls a folder that holds only the runner's own intake rows `author`, and the route calls it `intake`. The route leaves those two names out by DR-SR1. No fixture folder is of that kind, since the runner writes no events before wave 3.
   - A folder with `verdict.json` and no `verdict.html`: the tally says `report`, the route says the report is still to build (row 9).
   - An intake with no approval file and later files beside it: the tally reads the later files, the route stops at row 3.

   AC-SR1.7 is held on the fixture set, as its text says. The tally is not changed in this unit. `SR21`'s fresh-folder change makes the rule `no_author_output` leave the events file and `helper-calls.jsonl` out, and that is the place to decide whether the table's list changes with it.
8. **Row 3 blocks most older runs.** Of 338 run folders in the subjects workspace, 17 hold `intake-approved.sha256`. An older skill-path run routes to `blocked: intake_not_approved`, as the accepted table says. This matters to `SR63`, the adopted runs.
9. **The contract table is not mirrored by skill sync,** so `check_gate` doesn't see `SR11`'s change. The eval binding names the helpers' folder, so the folder's content changed in this wave. No binding file was edited, and the plan's "one eval version after wave 3" stands.
10. **`CheckpointPointers`, `nextStage` and `withContract` were in no source file,** as the Stage-4 record says. The first two exist now. `withContract` is `SR23`'s.

### Choices made in this wave

1. **The route takes the Author file list as an argument.** The foundation's AC-AP6.12 says the list lives in the contract table only and the app keeps no copy. So `route.ts` has `authorFilesOf(tablePath)`, which reads the list from the table and throws naming the file when it can't, and `routing(list)`, which returns `routeOf(runDir)` and `nextStage(runDir)` with the port's types. The other reading, a constant in `src/wire/`, would be the copy AC-AP6.12 removed.
2. **`pause-state.json` and `author-meta.json` count as Author output by name,** whatever the list says, because rows 6 to 9 read them. `run-events.jsonl` and `helper-calls.jsonl` never count, by DR-SR1.
3. **`routeFacts` returns two things the `Route` type doesn't carry:** the row that matched and the stage the run reached. The table test checks the row, and AC-SR1.7 is tested on the stage reached. `routeOf` returns the port's `Route` and nothing more.
4. **A file the route can't read blocks with `file_unreadable: <file name>`,** and `file_unreadable: .` when the run folder itself can't be listed (AC-SR1.2). The spec fixes the reason's first word only.
5. **A field is checked only when its row is reached.** A missing `want_resolve_walkthrough` means no walkthrough is wanted, since the intake schema doesn't require the field; a value that is not true or false is unreadable. A pause state routes before the meta file is read. A meta status the table doesn't name is `author_interrupted`.
6. **The row order is DR-SR1's, so one verdict file is not a report.** The run is done only with both `verdict.json` and `verdict.html`.
7. **`openPause` reads the kind from the pause state** when it is `ask`, `review` or `unavailable`, and says `ask` otherwise, with the id `ask` when the file can't be read. A review with no pause state has the id `review`, the name the Author stage uses today. The files alone can't tell `unavailable` from `ask` unless the pause state says so.
8. **`PauseKind` is defined once,** as `PAUSE_KINDS` in `src/wire/events.ts`. `ports/stage.ts` and `ports/run-commands.ts` re-export it. The header of `ports/stage.ts` gained a dated note for amendment A4.
9. **`AuthorFlags` is written out in the port,** since a port can't import `src/args.ts`. A compile-time test keeps it equal to `AuthorArgs` less `runDir`, `subjectsRoot` and `resume`. It has no caps field, because the `author` command takes none today.
10. **The new reason codes have no stored-reason prefix,** and their exit codes are set by name. They can't be set by class: `device_lost` is of class `infra` and exits 3.
11. **`ENGINE_NAMES` and the two new runtime packages are left to `SR54` and `SR40`,** as their rows say. This wave adds the `EngineName` type only.
12. **The fixtures are flat, and a folder's name is its run id.** 16 states for each platform: rows 3a, 6, 9 and 10 have two each, and row 4 has a second folder with its trace file. Three more are in the skill path's shape. Every value is made up from the helpers' own good examples. Nothing came from a run folder.
13. **No authored fixture is sealed.** A seal binds the prose file by its absolute path and a copy of `replay_runtime.py`, so it can't be a file in a repository.
14. **`schema_check.py` was run by hand over the fixtures, not from a test.** The hard limits name the two helpers a test may run for real: `stage_contract.py` and `stage_tally.py`. So the lasting check is `stage_contract.py check author entry` on each folder with an intake. If a later change to a fixture breaks a schema, only `SR21`'s rules or a hand run will show it.
15. **Port comments avoid two phrases** that an existing test (AC-CA4.3) scans the ports for.

### Parked

Nothing.

### For the review session

1. Choice 1 gives `routeOf` a second shape, `routing(list).routeOf(runDir)`, beside the two-argument function. The spec's §8 writes `routeOf(runDir)`.
2. Choice 14: `SR14`'s pass/fail line is met by a hand run, and no test repeats it.
3. Finding 7: three kinds of folder where the tally and the route differ. AC-SR1.7's words cover the fixture set only.
4. The fixtures were written by a script that is not in the repository. A changed fixture is edited by hand, and an approved intake then needs its hash file rewritten.
5. `route.ts` reads `intake.json` and `author-meta.json` whole on every call. No test measures its time.

### What wave 2 must know

- The worktree has `node_modules` from `npm ci`. It is not committed.
- The counts to start from: 16 helpers, 472 app tests with 1 todo, 39 viewer tests, 123 files for both `cas` checkers.
- **The fixtures.** `test/support/run-fixtures.ts` exports `RUN_FIXTURES` (name, platform, row, route, pause, stage reached, skill path or not), `ROUTING_ROWS`, `fixtureDir`, `runFixture` and `copyFixture(name, into)`. A test that changes a folder copies it into a temporary folder first. `runner-fixtures.test.ts` fails when a folder is added without a line in that list.
- **A sealed run** is built in a temporary folder with `stage_contract.py example authored --run-dir <empty folder>`. The fixtures' README says why none is in the repository. `SR21`'s replay rules that need a seal use that.
- **What the real checker says about the fixtures today.** On Android folders `author.entry.platform_supported` blocks. On the two `03-not-approved` folders `author.entry.intake_approved` warns. `author.entry.intake_valid` passes on all 31 folders with an intake. `SR21`'s new rules are held against these.
- **`SR22`, `SR23` and the route.** `route.ts` doesn't call the checker and doesn't know `contract.ts`. `authorFilesOf` reads the table's file directly, by a path its caller gives; `src/gate.ts` already finds that path from the binding.
- **`SR21`'s fresh-folder change.** Finding 7 above. If the table's Author list loses the two files, `route.ts` needs no change, and the route test "the Author's files are the contract table's list" still holds.
- **The exit codes.** `exitCodeFor` has one new line for `provision_failed` and `helper_unavailable`. The other three new codes take the path that was already there.
- **`SR25`** records that the helpers' folder changed. It already changed in this wave, by `SR11`'s five reasons in the table (finding 9).
- **Findings 3, 5 and 8** are for waves 5 and 6: no intake `status` command, `preflight` wipes an approval, and most older runs have no approval file.

---

## Wave 2 (2026-12-20)

Built in one unattended session on the branch `claude/track-b-wave2-e3563d`, cut from wave 1's commit `0f6269e`. The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started, no key was read, and no network address was called apart from one `npm ci`, which changed neither `package.json` nor the lock file.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0.

| Gate | Before, on `0f6269e` | After |
|---|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| The checks inside `stage_contract.py selftest` | 94 | 226 |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 472 tests: 471 pass, 0 fail, 0 skipped, 1 todo | 492 tests: 491 pass, 0 fail, 0 skipped, 1 todo |
| `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `python3 tooling/skill-sync/skill_sync.py check` | Not run by this session; wave 1's gate has it at 12 families, 0 drifted | 12 families, 0 drifted, 0 shadow |
| `npm --prefix tooling/ldatm-app run typecheck` | The same: wave 1's gate, exit 0 | exit 0 |
| `node .claude/skills/cas-build/scripts/cas_ap_check.mjs tooling/ldatm-app` | The same: 0 findings, 3 info, 123 files | 0 findings, the same 3 info, 0 stale rules, 127 files |
| `node .claude/skills/cas-guard/scripts/cas_guard_check.mjs tooling/ldatm-app` | The same: 123 files, 0 errors | 127 files, 0 errors, 0 warnings |
| `python3 .cursor/skills/okf-curator/scripts/okf_lint.py` | The same: 0 warnings, 0 failures | 2 bundles, 0 warnings, 0 failures |

The one todo test is the parked case of track A, step 2. It was left alone.

**The 20 new app tests:** 5 in `test/runner-contract.test.ts`, 10 in `test/runner-with-contract.test.ts`, 5 in `test/runner-rows.test.ts`.

**The 132 new checks in the checker's selftest:** 22 for `SR20` (the list of missing checks, the list of cases, and a good and a bad case for each of the ten functions, which are the task's 20), 30 for the good and the bad example of each of the 15 rules now applied, 19 for the five changes and for resolve staying unapplied, and 61 that say an example folder was laid without a refusal.

**What changed.** Five files that existed: `stage_contract.py` (326 lines added, 14 removed), `schemas/stage-contract.json` (34 and 19), `src/stages/contract.ts` (12 and 7), `src/adapters/events-file/writer.ts` (25 and 6) and `test/support/contract.ts` (one line: the type of `example`'s first argument takes the two new states). New: `src/runner/with-contract.ts`, 162 lines, and the three test files above. And this file.

**The empty diffs of the hard limits hold.** `git status` shows nothing for `package.json`, the lock file, `src/stages/drive.ts`, `author.ts`, `dispatcher.ts`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `src/adapters/claude-sdk/tools-sdk.ts`, `src/cli.ts`, `intake_form.py`, `resolve_studio.py`, the viewer, `prototype/`, `.claude/`, both binding files, the CI workflow or any file under `docs/architecture/`. Under the helpers' folder only `stage_contract.py` and `schemas/stage-contract.json` changed. No test file that existed changed.

### The Author file list and the fresh-folder check

Wave 1's finding 7 left one thing for `SR21`: the contract table's list of Author files holds `run-events.jsonl` and `helper-calls.jsonl`, and the runner writes its intake rows into the events file before the Author stage starts.

**Decided: the list is not changed.** The rule `author.entry.fresh` gained a field, `except`, that names the two files, and its check `no_author_output` leaves them out. A folder that holds only those two files no longer warns on a fresh start. Any other file of the list still does, and so does any script.

Why, in the order the reasons weighed:

1. **DR-SR3 changes the rule and its check, and says nothing of the list.** Its row reads "`author.entry.fresh` and its check `no_author_output`: the events file and `helper-calls.jsonl` are not Author output". DR-SR1 words the route the same way: "any of the Author's own files in the table's `files` list … the events file and `helper-calls.jsonl` left out". Both leave two names out of a list that holds them.
2. **Sheet C1 says the same of the Author stage:** "No rule of the Author stage changes, apart from the fresh-folder warning no longer counting the events file."
3. **The list has three other readers, and each would answer differently with the two names gone.** `src/gate.ts` refuses a fixture run in a folder that holds any file of the list. `stage_tally.py` calls a folder `author` when it holds one, and an Author run refused at its entry check leaves only the events file. `test/e2e-scripted.test.ts` and `test/support/lean-run.ts` take the list as what the Author stage may write, and it writes both files. None of the three is this wave's to change.

**What stays as wave 1 found it.** A folder that holds an intake and only the runner's rows: `stage_tally.py` calls it `author`, and the route calls it `intake`. AC-SR1.7 holds on the fixture set, as its text says, and no fixture folder is of that kind. The two file names are now written in two places: `route.ts`'s own constant and the table's rule.

### The helpers' folder changed (SR25)

`tooling/ldatm-skills-bundle/_ldatm/stage_contract.py` and `schemas/stage-contract.json` changed in this wave. Wave 1 changed the table too. The eval binding's `version_files` names the helpers' folder, so runs on this code have no eval version of their own until one is cut.

**The owner cuts it, once, after wave 3** (sheet C1: "Accept, one version after wave 3"; N7: the cut point stays there though the last helper change is in wave 2). Wave 3 changes no helper file. This wave edited no binding file and cut no version.

### Choices made in this wave

**The checker and the table**

1. **The five changes are five fields a rule may carry.** `mode` was there already. New: `claimed` (the outcome the rule speaks of), `passes` (the provision statuses `provision_ready` lets pass), `any_of` (a group in which one rule passing is enough) and `except` (above). The checker's header lists them. The table's `about` line says which stages are applied.
2. **A rule with `claimed` and a call that names no claim: the rule is "not checked".** With another claim it doesn't apply and is not listed. This is how the Author's `outcome_matches` already answers a call with no claim.
3. **When no rule of an `any_of` group passes, each one that failed is named.** A report entry on a folder with no replay log and no failed Author state blocks with both ids.
4. **`approved_by_person` reads the approval's binding.** It passes when `approval.approved_by` is `hitl` and `approval.gate_token_sha256` is the hash of the token in `glance-csrf.token`. The intake helper refuses provisioning on the same binding (AC-H4.1), so an intake that claims done always has it. The schema alone already requires `hitl`.
5. **Replay rows are read as `report_build.py` reads them:** one JSON object a line, a row marked `replay: false` left out. A line that is not a JSON object makes every rule on the log fail. `rows_for_profile` wants 1 row for `single` and 20 for `rehearsal`. `rows_have_outcome` wants at least one row, each with a `result` of `pass`, `pass_with_deviation`, `amber` or `fail`.
6. **`failures_have_cause` takes the cause under either key, `cause_class` or `cause`.** The authored script writes `cause` (`author_stamp.py`), and the replay skill's record and `report_build.py` name it `cause_class`. The value must be one of the seven of `replay_runtime.CAUSE_CLASSES`.
7. **`log_unchanged` compares counts.** A check reads only, so it can't hold the log against a copy from before the report. It passes when the verdict's `runs_executed` is the number of replay rows the log holds now, and 0 when there is no log. The report builder itself compares the log's hash before and after (AC-5.1).
8. **Two example states were added to `stage_contract.py example`:** `replayed` (the authored example and one replay row) and `reported` (that and the verdict pair). Both need `--ledger`. The four states that existed are byte-for-byte as before.
9. **One line of the selftest that existed names another stage.** It asked for `replay`'s entry and expected exit 3, "a stage with no applied rule". `SR21` applies replay's rules, so the line asks for `resolve` now. What it expects is unchanged. The loop over the examples takes the stage from the rule's id, where it had `author` written in.

**The contract check in the app**

10. **The stage's name is an optional field of the request,** not an argument of `contractCheck`. One check then serves every stage, and the wrapper names its own in each request. The Author's calls name none and are unchanged.
11. **An answer about another stage is "unavailable".** `readAnswer` takes the stage as a fourth argument, `author` when absent.

**The wrapper**

12. **`withContract(stage, fn)` keeps the foundation's two arguments.** What it needs comes through `contracting(input)`, called once for an advance: the check, the mode, how to open the events file, the open pause, the ledger. This is the shape wave 1 gave the route, `routing(list).routeOf(runDir)`.
13. **The mode is asked of a function the wrapper is handed,** `mode(runDir)`, since `StageFn` carries none. The composition root gives it the route's.
14. **The Author stage is marked by `selfContracted(fn)`.** The marker's key is private to the file, so something exported has to set it for a stage that wraps itself. It checks nothing. `SR50` calls it where the Author stage is built.
15. **`with-contract.ts` imports types from `src/stages/contract.ts`.** The imports are type-only, and the file runs code of `wire/` only; a test holds that. The plan's §9 says `runner/` depends on ports and wire. The other way was a second copy of the check's types.
16. **The `paused` row is written after the exit check, before `stage_ended`.** A claimed pause whose exit check blocks is a failed stage, so it gets no `paused` row.
17. **The `resumed` row comes from the rows and the files together.** It is written when the mode is `resume`, the entry check passed, the stage's last `paused` row has no `resumed` row after it, and the files no longer show that pause open. So a resume with the form unanswered writes none, a second resume after a failed provisioning writes none, and a run the runner never paused writes none.
18. **The events writer gained `pending()`:** the stage's last `paused` row that no `resumed` row has followed. It already read every row on opening. The stage port's `StageRecorder` is unchanged; the wrapper's own type, `StageRows`, adds the one method.
19. **Dropped rows are carried from one writer to the next.** A writer is opened for each segment, so a segment whose every row was dropped would take its count with it. `contracting` keeps the count until an end row is written, and that row holds it once.
20. **A stage with no model ends `stage_done`; a pause's code follows its kind.** `approval` gives `awaiting_approval`. The duration runs from before the entry check, as the Author stage's does.
21. **A stage function that reports `failed` gets the exit check like any other claim** (AC-SR2.5). See the first point for the review session.

### Parked

Nothing.

### For the review session

1. **A helper fault in replay or report can lose its reason.** AC-SR2.3 turns any outcome into `exit_check_failed` when the exit check blocks for it. DR-SR3 filters only intake's exit rules to a claimed `done`. So a replay that ends `failed` with `helper_unavailable` and leaves no full log is recorded `exit_check_failed`, class `contract`, exit 3, where AC-SR5.1 says `helper_unavailable`, class `infra`, exit 4. For intake both criteria hold. The fix is one field, `claimed: done`, on replay's three exit rules and report's three. It would be a sixth change to DR-SR3 and a change in the helpers' folder, so it is the owner's, and it is cheapest before the eval version is cut. No task of wave 3 tests that path.
2. **The cause's key.** Choice 6. `report_build.py` reads `cause_class` and the authored script writes `cause`, so the report counts a failed replay row's cause as `app` whatever the script wrote. This is outside the unit; the checker takes both keys.
3. **`log_unchanged` is weaker than its name** (choice 7).
4. **The selftest line that names another stage** (choice 9), and the type-only import (choice 15).
5. **The two file names in two places,** and the tally's reading of a folder with only the runner's rows (the section above).
6. **`selfContracted` marks whatever it is handed.** AC-SR2.8 is then only as strong as the composition root's one call of it.

### What wave 3 must know

- The worktree has `node_modules` from `npm ci`. It is not committed.
- The counts to start from: 16 helpers, 226 checks in the checker's selftest, 492 app tests with 1 todo, 39 viewer tests, 127 files for both `cas` checkers.
- **Building the wrapper.** `contracting({ check, mode, openEvents, openPause, ledger?, now? }).withContract(stage, fn)`. `check` is `contractCheck({ python, helpersDir })`, one for all stages. `mode` is `(runDir) => routeOf(runDir).mode ?? "start"`. `openEvents` is `(run, stage) => new EventsWriter({ runDir: run.runDir, runId: run.runId, stage })`, built by the composition root, since `src/runner/` imports no adapter. `openPause` is `route.ts`'s. `test/runner-rows.test.ts` has this composition as `compose()`.
- **Each call of a wrapped function opens its own writer.** Don't keep one across calls: the order number and the segment are read from the file each time.
- **What a stage function must leave for its exit check to pass a claimed `done`.** Intake: a valid `intake.json`, its approval bound to `glance-csrf.token`, a provision status of `ready` or `deferred_android`, and the approval hash. Replay: a replay log with 1 row for `single` or 20 for `rehearsal`, each with a result, each failed one with a cause. Report: a valid `verdict.json`, `verdict.html`, and a `runs_executed` equal to the log's rows. A stand-in helper has to write these. `stage_contract.py example replayed|reported --run-dir <empty> --ledger <path>` lays a folder that passes, and the fixture folders pass for their own rows.
- **An intake that claims `paused` or `failed` is not held to its exit rules.** A replay or a report that claims `failed` is (the first point for the review session).
- **The seal.** `replay.entry.sealed` needs the ledger. With none named it is "not checked" and the entry passes. No fixture folder is sealed, so with a ledger named `ios-08-authored` is refused at replay's entry. A test that wraps replay over a fixture names no ledger, or builds a sealed run with `example authored`.
- **The Author's entry on Android still blocks** with `author.entry.platform_supported` (AC-SR11.3). Intake's, replay's and report's rules pass on the Android folders as on the iOS ones.
- **Not built here, by their own tasks:** `run_stopped` when the signal is aborted (`SR52`); the Author stage's marking and the refusal of an unwrapped stage (`SR50`); the wiring in `cli.ts` (`SR54`).
- **Wave 3 changes no helper file.** If `SR34` or `SR35` seems to need a rule changed, park it: the table is not that wave's.
- **The cause's key.** A stand-in replay row may use either `cause` or `cause_class`.

---

## Wave 3 (2026-12-20)

Built in one unattended session on the branch `claude/track-b-wave3-ebf359`, cut from wave 2's commit `6aa90e6`. The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started, no key was read, and no network address was called apart from one `npm ci`, which changed neither `package.json` nor the lock file. Every helper a test ran was a stand-in, apart from `stage_contract.py`, which reads files only.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0.

| Gate | Before, on `6aa90e6` | After |
|---|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 492 tests: 491 pass, 0 fail, 0 skipped, 1 todo | 518 tests: 515 pass, 0 fail, 0 skipped, 3 todo |
| `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `python3 tooling/skill-sync/skill_sync.py check` | Not run by this session; wave 2's gate has it at 12 families, 0 drifted | 12 families, 0 drifted, 0 shadow |
| `npm --prefix tooling/ldatm-app run typecheck` | The same: wave 2's gate, exit 0 | exit 0 |
| `node .claude/skills/cas-build/scripts/cas_ap_check.mjs tooling/ldatm-app` | The same: 0 findings, 3 info, 127 files | 0 findings, the same 3 info, 0 stale rules, 138 files |
| `node .claude/skills/cas-guard/scripts/cas_guard_check.mjs tooling/ldatm-app` | The same: 127 files, 0 errors | 138 files, 0 errors, 0 warnings |
| `python3 .cursor/skills/okf-curator/scripts/okf_lint.py` | The same: 0 warnings, 0 failures | 2 bundles, 0 warnings, 0 failures |

**The 26 new app tests:** 5 in `test/runner-helper-exec.test.ts`, 16 in `test/runner-stages.test.ts`, 5 in `test/runner-engines.test.ts`. Three tests are `todo`: the parked case of track A, step 2, which was left alone, and the two below.

**What changed.** Three files that existed: `src/exec.ts` (68 lines added, 1 removed: `execInGroup`, beside `defaultExecFile`, which is as it was), `src/runner/route.ts` (17 and 2: three exports, below) and `src/wire/limits.ts` (11 added: `HELPER_CAPS_MS` and `ENGINE_MAX_STEPS`). New: `src/adapters/helper-exec/runner.ts` (68 lines), `src/adapters/plain-loop/engine.ts` (39), `src/runner/stages/intake.ts` (72), `replay.ts` (61), `report.ts` (41) and `outcome.ts` (27); the three test files above; `test/support/stand-in-helpers.ts` and `test/support/engine-suite.ts`. And this file.

**The empty diffs of the hard limits hold.** `git status` shows nothing for `package.json`, the lock file, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `src/adapters/claude-sdk/`, `src/cli.ts`, `src/args.ts`, the whole helpers' folder, the viewer, `prototype/`, `.claude/`, both binding files, the CI workflow, the spec, the plan, the approval sheet or any file under `docs/architecture/`. No test file that existed changed.

### Two todo tests, the owner's

AC-SR5.1 says a stage whose helper can't be started or passes its cap ends `failed` with `helper_unavailable`. Called directly, all three stage functions do, and four tests hold that. Wrapped, the intake stage does too, since its exit rules are checked for a claimed `done` only.

**Wrapped, replay and report don't, today.** The contract table checks their exit rules for every claimed outcome. A replay that claims `failed` and left no full log is blocked at exit, so the wrapper records `exit_check_failed`, class `contract`, with the three rule ids (AC-SR2.3), and the helper's reason is lost. Wave 2's record named this as the first point for the review session.

The two tests state what AC-SR5.1 asks and are marked `todo`, with the reason in the mark: `SR36 (AC-SR5.1): wrapped, a replay script that can't be started or passes its cap …` and the same for a report helper. They run on both platforms' folders, for both faults. Each fails today, on `exit_check_failed` where it wants `helper_unavailable`. No test asserts `exit_check_failed` there as the wanted result, and no rule was changed.

**The change that makes them pass is the owner's:** `claimed: done` on replay's three exit rules and report's three. It is a sixth change to the signed DR-SR3 and a change in the helpers' folder. No message came during this session saying the owner accepted it, so no helper file and no spec text was touched. When it is accepted: apply the exact text, see the two tests fail first, take the two `todo` marks off, and commit it by itself.

**The same holds for a stopped stage.** A replay or a report ended by an aborted signal claims `failed` with `run_stopped`, and today's table turns that into `exit_check_failed` in the same way. `SR52` will meet it.

### The engine suite, for wave 4

`test/support/engine-suite.ts` exports `engineSuite(engine)`, which returns what is wrong as a list of lines and an empty list when nothing is, as the conformance suite of track A does. Wave 4 adds one call to `test/runner-engines.test.ts` and changes nothing in the suite's file:

```ts
assert.deepEqual(await engineSuite({ make: () => langGraphEngine(/* … */), keepsCheckpoint: true }), []);
```

- **`make` is called once for every advance,** so an engine never carries anything from one advance to the next in memory, as with a new process.
- **`keepsCheckpoint`.** With `false`, the suite fails an engine that writes to the store it is handed (AC-SR12.5). With `true` it doesn't look at the writes: what a checkpoint holds is `SR42`'s and `SR46`'s to test.
- **The store is `MemoryCheckpoints`,** exported from the suite's file: the `CheckpointFiles` port in memory, one for each run, handed to every advance of that run. Values go through JSON on the way in and out, as files would.
- **Six cases, each for both platforms' folders:** a run with two pauses over six advances; a failed intake; a failed Author stage; a blocked folder, three kinds; a bound of two steps; a done stage named again. `ENGINE_CASES` lists them.
- **What is real.** The routing function over the contract table's own list, the wrapper, the events writer, and the intake, replay and report stage functions. The helpers are stand-ins that start no process. The Author stage is a stand-in that writes the Author's files and goes through `withContract` like the others, so its rows are the wrapper's. The contract check passes everything.
- **What is compared.** For each advance: the ending, and the stages called, in order. For each case: the helper calls, the device effects, and the stage rows of the events file.

**What the suite fixes that the spec left open,** each of which the LangGraph engine has to meet:

1. **A step is one stage run.** Under a bound of two, exactly two stages run, the third is not started, and the advance ends `failed` with `runner_error`. A wait node, or any node that is not a stage, must not use up the bound. The plan sets LangGraph's recursion limit to the same number; if a node that is no stage counts against that limit, the engine has to count stage runs itself.
2. **The failed outcome of a bound names the stage that was not started,** the one the route named, with class `runner` and no checks.
3. **A pointer's `segment` is the engine's own count.** The suite checks only that it is a whole number from 1 up. The plain loop counts the stages it ran in this advance. A pointer's `run_id`, `stage` and `pause` are compared exactly.
4. **A stage function is handed the engine's own input:** a run with the same id and folder, and the very signal object of `EngineInput`. The suite fails an engine that hands a stage another signal.
5. **A resume with the pause still open calls the stage once and no helper.** The intake stage is called again and reports the pause again; it serves no second form.
6. **A resume after the pause closed goes by the files.** In the two-pause run the third advance finds the approval given: the expected calls are intake, then author.
7. **A blocked route writes nothing into the run folder,** for either engine. The suite compares every file of the folder before and after.

A runaway engine is stopped by the suite: a stage call throws after 40 calls in one advance, and the route after 200.

### Choices made in this wave

**The helper runner (`SR30`)**

1. **A call names its helper in one of two ways.** A base name is the file of that name in the helpers' folder, run by the binding's `python_cmd`. An absolute path is a script, run by the binding's `appium_python`, which the adapter takes as `scriptPython`. Anything else is not started and gives the fault `spawn`: a relative path, a name with a folder in it, an empty name. The port has one `helper` field and the replay script is not in the helpers' folder, so the adapter has to tell the two apart.
2. **`execInGroup` is a second function in `src/exec.ts`.** `defaultExecFile` is unchanged and still serves the Author's tools. Node's `execFile` can't start a process as a group leader, so the new function uses `spawn` with `detached`, no shell, an empty stdin and no `env` option, so the helper gets this process's own environment.
3. **The group is ended with `SIGKILL`,** with no earlier signal and no wait. A replay script ended at its cap gets no chance to close its device session.
4. **A process that left the group is not ended.** The intake helper's `start` runs its form server in a session of its own, which is what lets the form outlive the runner's process.
5. **POSIX only.** A negative process id names a group there. The pipeline's devices are on such machines today.
6. **Each output stream keeps its last 1,048,576 characters.** No stage function reads a helper's output.
7. **A helper ended by the runner has `exit: null`,** whatever code the process left.
8. **Tests that start a process have a 30-second limit and end what they started.** Without it, a runner that fails to end a helper would hang the test run. Seen once here, with a fault put in on purpose.

**The stage functions (`SR31`, `SR34`, `SR35`)**

9. **Each is a factory that takes the helper runner and the subjects root:** `intakeStage({ helpers, subjectsRoot, caps? })`, `replayStage({ helpers, subjectsRoot, capPerRunMs? })`, `reportStage({ helpers, subjectsRoot, capMs? })`. The caps default to `HELPER_CAPS_MS` in `src/wire/limits.ts`, the plan's numbers. A test sets a cap; no test waits 600 seconds.
10. **A helper's fault gives the stage's reason.** `spawn` and `timeout` give `helper_unavailable` (AC-SR5.1). `aborted` gives `run_stopped`, which DR-SR4 words as "a stop request or a signal ended the stage". `SR52` still owns the stop file, the signals and the test over the wrapper.
11. **With a form served and no intake, the intake stage calls no helper and reports the pause again.** AC-SR5.5 says the stage serves the form "with no `intake.json`", and AC-SR3.2 says a resume with nothing answered leaves the pause open. A second `start` writes a new `glance-csrf.token`, so an approval through the form already open would no longer be bound to the folder's token, and provisioning would refuse it. The served form is `server-state.json`, as in the routing table's row 2.
12. **A `start` that ends by itself and leaves no `server-state.json` is `helper_unavailable`.** There is no pause to report.
13. **After `provision`, any status that is not `ready` or the deferred one is `provision_failed`,** not only `failed`. A helper that refused and left the status `pending` has not provisioned.
14. **The intake stage doesn't look for the approval file.** The route blocks an intake without it (row 3), and the helper refuses an approval not bound to the folder's token before it does anything.
15. **`route.ts` gained three exports:** `objectIn`, which it had, and `isProvisioned` and `provisionStatus`, taken out of row 3a. The status the helper leaves for the platform it defers is written once under `src/runner/`, there.
16. **The replay stage runs a plain file of the run folder or nothing.** The base name of `script_path`, read with `lstat`, so a link is not followed. With no such file, or a `run_profile` that is not `single` or `rehearsal`, nothing is run and the stage ends `helper_unavailable`.
17. **The replay's cap is the run count times 900 seconds:** 15 minutes for `single`, 5 hours for `rehearsal`.
18. **A replay is `done` when the log is there after the script ended by itself.** A failed test exits non-zero and leaves its rows. The exit rules count them. No log is `helper_unavailable`.
19. **The report stage runs both commands unless the builder faulted.** It is `done` when both verdict files are there, and `helper_unavailable` when either is missing. The schema check's exit code decides nothing in the stage (AC-SR5.3): the exit rule `report.exit.verdict_valid` checks the same schema.
20. **`ENGINE_MAX_STEPS` is 12, in `limits.ts`.** `ENGINE_NAMES` is still `SR54`'s.

**The word rule (`SR36`)**

21. **It reads `src/runner/` and the two new adapter folders,** every token that is not a comment. The words are `DEVICE_WORDS`, the list the lean loop's rule already uses.
22. **One exception:** the text `"deferred_android"` in `runner/route.ts`. It is the helper's status, which DR-SR1's row 3a writes out. In any stage file the same text fails the rule.
23. **Vendor words come from the app's own lists,** `VENDOR_PACKAGES` and `LOOP_NAMES`, less five words that name no one. So the test file names no provider. A model is found by shape: lower-case words joined by hyphens, one starting with a digit.

**The engines (`SR37`)**

24. **The suite's seven points above.**
25. **The plain loop ends `blocked` with the word `blocked`** when a route gives no reason. The routing function always gives one.

### Parked

Nothing. Two tests are `todo`, above.

### For the review session

1. **The helper fault in a wrapped replay or report,** above. The owner's.
2. **A form whose server is gone is not served again.** Choice 11. After a restart of the machine, `server-state.json` is still there and the form is not. The run stays paused until that file is removed. `SR53`'s `status` could say whether the server answers; the intake helper has no such command (wave 1, finding 3).
3. **A helper outlives a runner that is killed outright.** Helpers now run in their own process group, so a signal sent to the runner's group doesn't reach them. The runner ends them when its stage's signal is aborted, which is `SR52`'s to wire for `SIGINT` and `SIGTERM` (AC-SR7.5). A runner ended with `SIGKILL` leaves its helper running, and the next advance may start a second one. The chaos fixtures (`SR61`) end the process at points where no helper is running.
4. **`SIGKILL` with no grace** (choice 3), and POSIX only (choice 5).
5. **What a stage says when a helper ran and left nothing** (choices 12, 18 and 19): `helper_unavailable`, class `infra`. The other reading of AC-SR5.3 is to claim `done` and let the exit check block.
6. **The suite's contract check passes everything.** The real checker over the stage functions is in `runner-stages.test.ts`, and over a whole run it is `SR56`'s.
7. **`route.ts` changed** (choice 15), with no change to what it routes: the routing tests pass unchanged.
8. **The model-shape pattern** of the word rule is a guess at what an id looks like, not a list.

### What wave 4 must know

- The worktree has `node_modules` from `npm ci`. It is not committed.
- The counts to start from: 16 helpers, 518 app tests with 3 todo, 39 viewer tests, 138 files for both `cas` checkers.
- **The engine suite:** the section above. Start `SR44` by adding the call for the LangGraph engine and seeing it fail.
- **No package was added.** `SR40` is the first task that may change `package.json`.
- **Composing a run.** `helperExec({ python: argvPrefix(binding.python_cmd), scriptPython: argvPrefix(binding.appium_python), helpersDir: binding.helpers_dir })` gives the helper runner. The three stage factories take it with the subjects root. Each goes through `withContract`, as wave 2's record says. `SR50` does this in `advance.ts`'s caller; nothing in `src/runner/` imports an adapter.
- **`plainLoop()` takes no argument** and is the whole of `--engine plain`.
- **The stand-ins.** `standInHelpers(over)` in `test/support/stand-in-helpers.ts` gives `{ run, calls, names(), effects() }`. `effects()` lists the device effects, provisioning and the replay, which is what `SR56`'s counting stand-in and the chaos fixtures count. `approves(runDir, platform)` writes what a person's approval leaves. `serves`, `provisions`, `replays` and `builds` write what each helper command leaves.
- **A stopped stage reports `run_stopped` already** when its helper was ended by the signal (choice 10). `SR52` adds the stop file, the signals and the end row's test.
- **The eval version.** Sheet C1 and N7 put the owner's one cut "after wave 3". This wave changed no helper file. If the owner accepts the `claimed: done` change, the helpers' folder changes once more, and that is cheapest before the cut.

---

## Wave 4 (2026-12-20)

Built in one unattended session on the branch `claude/track-b-wave4-15ed0f`, cut from wave 3's commit `c20de3b`, in two commits: the wave, and then [one row of a fixture by itself](#for-the-owner-to-confirm-one-row-of-the-golden-events-file-follows-d1s-packages). The owner was asked nothing. No model, simulator, emulator, Appium server or launcher was started and no key was read. The only network use was the npm registry: one `npm ci` before the first task, then the lock file's regeneration and one more `npm ci` in `SR40`. No test calls a network address: the one test about outbound calls replaces `fetch`, `http.request`, `https.request` and a socket's connect with counters that refuse. No LangGraph code was written from memory: each class, method and option was read in the installed packages first, and [the list is below](#the-langgraph-api-this-wave-relies-on).

### The gate, before and after

Each was run with no key and a fresh config folder.

| Gate | Before, on `c20de3b` | After |
|---|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 518 tests: 515 pass, 0 fail, 0 skipped, 3 todo | 550 tests: 547 pass, 0 fail, 0 skipped, 3 todo, at the wave's second commit. At its first, 546 pass and 1 fails: [FF-27.6, below](#for-the-owner-to-confirm-one-row-of-the-golden-events-file-follows-d1s-packages) |
| `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `python3 tooling/skill-sync/skill_sync.py check` | 12 families, 0 drifted, 0 shadow | 12 families, 0 drifted, 0 shadow |
| `npm --prefix tooling/ldatm-app run typecheck` | Not run by this session; wave 3's gate has it at exit 0 | exit 0 |
| `node .claude/skills/cas-build/scripts/cas_ap_check.mjs tooling/ldatm-app` | The same: 0 findings, 3 info, 138 files | 0 findings, the same 3 info, 0 stale rules, 150 files |
| `node .claude/skills/cas-guard/scripts/cas_guard_check.mjs tooling/ldatm-app` | The same: 138 files, 0 errors | 150 files, 0 errors, 0 warnings |
| `python3 .cursor/skills/okf-curator/scripts/okf_lint.py` | The same: 0 warnings, 0 failures | 2 bundles, 0 warnings, 0 failures |

**The 32 new app tests:** 7 in `test/runner-checkpoint-files.test.ts`, 5 in `test/runner-saver.test.ts`, 1 in `test/runner-tracing.test.ts`, 6 in `test/runner-graph.test.ts`, 6 in `test/runner-resume.test.ts`, 3 in `test/runner-checkpoint.test.ts`, 1 more in `test/runner-engines.test.ts` and 3 more in `test/import-rules.test.ts`. The three `todo` tests are the same three as before, untouched.

**What changed.** Seven files that existed: `package.json` (3 lines added), `package-lock.json` (280 added, none removed), `src/wire/limits.ts` (18 added, 2 removed: `RUNTIME_PACKAGES` and five constants of the checkpoint), `src/ports/checkpoint.ts` (38 added: three types), `test/packages.test.ts` (10 and 8, [choice 3](#choices-made-in-this-wave-3)), `test/runner-engines.test.ts` (5 added: the suite's call for the LangGraph engine) and `test/import-rules.test.ts` (106 added: three rules and their tests, nothing removed). An eighth, in a commit of its own: one row of `test/fixtures/events-golden.jsonl` ([below](#for-the-owner-to-confirm-one-row-of-the-golden-events-file-follows-d1s-packages)). New: `src/adapters/checkpoint-file/files.ts` (251 lines), `src/adapters/langgraph/tracing-off.ts` (13), `saver.ts` (168), `graph.ts` (84) and `engine.ts` (159); the six new test files above; `test/support/engine-world.ts`. And this file.

**The empty diffs of the hard limits hold.** `git status` shows nothing for `test/support/engine-suite.ts`, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `src/adapters/claude-sdk/`, `src/cli.ts`, `src/args.ts`, `src/runner/`, the whole helpers' folder, the viewer, `prototype/`, `.claude/`, both binding files, the CI workflow, the spec, the plan, the approval sheet or any ADR. No provider and no model is named in a file this wave wrote. Of the tests that existed, `test/packages.test.ts` changed as the limit allows, and the golden fixture changed by the driver's ruling; no other expected value of an existing test changed.

### The packages (`SR40`)

- **`package.json`** has the sheet's D1 text: `@langchain/core` 1.5.6, `@langchain/langgraph` 1.8.1 and `@langchain/langgraph-checkpoint` 1.2.3, each an exact version, between the two that were there. Nothing else in the file changed, and no script was added.
- **The lock file** was made by the sheet's D2 command, `npm install --package-lock-only --ignore-scripts --no-audit --no-fund`. **115 package entries before, 136 after: 21 added, none removed, none changed.**
- **The 21, checked against the sheet's D2 list and found the same, name for name and version for version:** `@cfworker/json-schema` 4.1.9, `@langchain/core` 1.5.6, `@langchain/langgraph` 1.8.1, `@langchain/langgraph-checkpoint` 1.2.3, `@langchain/langgraph-sdk` 1.18.3 with its own `eventemitter3` 5.0.4, `p-queue` 9.3.5 and `p-timeout` 7.0.2, `@langchain/protocol` 0.0.21, `@standard-schema/spec` 1.1.0, `@types/json-schema` 7.0.15, `base64-js` 1.5.1, `eventemitter3` 4.0.7, `is-network-error` 1.3.2, `js-tiktoken` 1.0.21, `langsmith` 0.16.1, `mustache` 4.2.0, `p-finally` 1.0.0, `p-queue` 6.6.2, `p-retry` 7.1.1 and `p-timeout` 3.2.0. All resolve from `registry.npmjs.org`, and all are MIT.
- **No install script ran.** No entry of the lock file is marked `hasInstallScript`, before or after. None of the 21 declares `preinstall`, `install` or `postinstall`. `@cfworker/json-schema` declares a `prepare` script, which npm doesn't run for a package installed from the registry; and both installs were given `--ignore-scripts`.
- **`npm ci --ignore-scripts`** added 129 packages where it added 108 before the change, and left `package.json` and the lock file byte for byte as they were.

### For the owner to confirm: one row of the golden events file follows D1's packages

**What happened.** With `package.json` at D1's text, one test that existed failed: `ADR 0027 FF-27.6` in `test/e2e-scripted.test.ts`, which holds a scripted run's rows against the hand-written `test/fixtures/events-golden.jsonl`. The run card's `packages` field is filled by `src/stages/drive.ts` (lines 842 to 844) from every entry of `package.json`'s `dependencies`. So the card of every run now lists five packages and Node, and the golden file's `run_card` row listed two and Node.

**Why it was not simply changed.** The hard limit on existing tests names one place where an expected value may change, the list in `test/packages.test.ts`, and says "No other". The golden file is a second place where the app's package list is written down as an expected value, and neither the spec, the plan, the sheet nor this list's Stage-4 analyze names it. `drive.ts` may not change either. So the build stopped with everything else green and asked the session that drives the waves. The owner was not asked.

**The driver's ruling, 2026-12-20:** change the one row, in a commit of its own, marked for the owner to confirm. Its reasons: with D1 accepted and `drive.ts` fixed, the row has one possible value, so this is a consequence of D1 and not a choice; and the test's own comment says the golden file is "updated on purpose" when rows change. It is still a change the accepted documents did not name, so the owner confirms or overturns it.

**The change, whole.** In the `run_card` row, the first of the file's 18, `packages` gains `"@langchain/core":"1.5.6"`, `"@langchain/langgraph":"1.8.1"` and `"@langchain/langgraph-checkpoint":"1.2.3"`, between the two entries that were there, as `package.json` orders them. No other field, no other row, and `test/e2e-scripted.test.ts` has an empty diff. One line of the file differs.

**How to undo it.** It is the wave's second commit and holds that one file. `git revert` of that commit puts the row back, and FF-27.6 then fails again until `package.json` or `drive.ts` changes.

**What it says about the run card.** Every run's card now names the three LangGraph packages, whichever engine ran it and whichever command made it, the Author command included. That is what "every dependency of `package.json`" has meant since the card was built; the owner may want the card to say less, which would be a change to `drive.ts` and to ADR 0027's rule for the card.

### The LangGraph API this wave relies on

Versions as installed: `@langchain/langgraph` 1.8.1, `@langchain/langgraph-checkpoint` 1.2.3, `@langchain/core` 1.5.6. Paths are under `tooling/ldatm-app/node_modules/`.

| What | Used in | Where it was read |
|---|---|---|
| `BaseCheckpointSaver`: the abstract `getTuple`, `list`, `put`, `putWrites`, `deleteThread`; `get` built on `getTuple` | `saver.ts` | `@langchain/langgraph-checkpoint/dist/base.d.ts` and `base.js` |
| `Checkpoint`, `CheckpointMetadata`, `CheckpointTuple`, `CheckpointPendingWrite`, `PendingWrite`, `CheckpointListOptions` | `saver.ts` | The same package's `dist/base.d.ts` and `dist/types.d.ts` |
| `WRITES_IDX_MAP`: the index below zero of a marked channel (`__error__`, `__interrupt__`, `__resume__`), which replaces what was kept under it | `saver.ts` | `dist/base.js`, and how `dist/memory.js` uses it in `putWrites` |
| `copyCheckpoint`, `getCheckpointId`, `compareWritesSortKeys`, `writesSortKey`: the copy before a write, the id asked for, and the order of pending writes (path, task, index) | `saver.ts` | `dist/base.js`, `dist/memory.js` |
| `MemorySaver`, as the reference each saver call is held against in the test | `test/runner-saver.test.ts` | `dist/memory.js` |
| `StateGraph`, `addNode` (the chained form, which keeps the node names in the type), `addConditionalEdges(source, path, pathMap)`, `compile({ checkpointer })` | `graph.ts` | `@langchain/langgraph/dist/graph/state.d.ts`, `dist/graph/graph.d.ts` |
| `Annotation.Root` and `Annotation<T>()`: a last-value channel for each of the four state fields | `graph.ts` | `dist/graph/annotation.d.ts` |
| `interrupt(value)`: throws to pause on the first run of its node; on a resume returns what the `Command` carried | `graph.ts` | `dist/interrupt.d.ts`, and seen in the probe |
| `START`, `END`, `Command({ resume })`, `isInterrupted(result)` | `graph.ts`, `engine.ts` | `dist/constants.d.ts` |
| `invoke(input or Command, config)` with `configurable.thread_id`, `recursionLimit` and `durability: "sync"` (each checkpoint written before the next step) | `engine.ts` | `dist/pregel/index.d.ts`, `dist/pregel/types.d.ts` (`Durability`, line 20; the option, line 223), `dist/pregel/loop.js` |
| `getState(config)`: `tasks[].interrupts[].value` is what the checkpoint waits on | `engine.ts` | `dist/pregel/types.d.ts` (`StateSnapshot`, `PregelTaskDescription`) |
| `GraphRecursionError` | `engine.ts` | `dist/errors.d.ts` |
| A node's `retryPolicy`, on the compiled graph's `nodes`, on `builder.nodes`, and `builder._nodeDefaults`; `setNodeDefaults` for the bad example | `test/runner-graph.test.ts` | `dist/graph/state.d.ts`, `dist/pregel/read.d.ts` |
| The four tracing variables and `CallbackManager.configure()`, whose handler list has `langchain_tracer` when one of them is `"true"` | `tracing-off.ts`, `test/runner-tracing.test.ts` | `@langchain/core/dist/utils/callbacks.js`, `dist/callbacks/manager.js` |

**Seen by running it, with a recording saver and no network (the probe stays in the scratch folder):**

1. **What a start writes.** `getTuple({ thread_id })`; then `put` with a checkpoint `{ v: 4, id, ts, channel_values, channel_versions, versions_seen }` and metadata of exactly `{ source, step, parents: {} }`; then `putWrites(config with the checkpoint's id, [[channel, value], …], task id, task path)`, the path like `~__pregel_pull, intake`. `channel_values` held `__start__` (the input), `__pregel_tasks`, the four state channels, and `branch:to:<node>` with a node's name.
2. **The interrupt** is the write `["__interrupt__", [{ id, value: <the pointer> }]]`. **A resume** is two writes: `["__resume__", { id }]` under the task id of all zeros with an empty path, and `["__resume__", [{ id }]]` under the wait node's task. So what a resume carries is on disk twice, which is why it carries an id only.
3. **A node that throws** is written as `["__error__", { message, name }]`. The store refuses a message, so the engine lets nothing throw inside the graph (choice 15).
4. **The recursion limit is not the step bound.** With a limit of 2, a run of exactly two stage nodes and then `END` threw `GraphRecursionError`; and the wait node uses a step of its own.
5. **A refused resume poisons the checkpoint.** After a resume with the wrong id, that id stays in the checkpoint's pending writes, and a later resume with the right id is handed the wrong one again. So a mismatch ends with the checkpoint thrown away (choice 25).
6. **No node has a retry policy unless one is given:** `nodes[name].retryPolicy`, `builder.nodes[name].retryPolicy` and the graph's own are undefined, and `builder._nodeDefaults` is empty.
7. **Tracing.** With `LANGSMITH_TRACING=true` and no switch, the handler list was `["langchain_tracer"]` and two `fetch` attempts were counted and refused by the stub. With the four variables `"false"`, the list was empty and nothing was attempted. The variables are read when a run starts, not when the module loads.

### Choices made in this wave

**The packages (`SR40`)**

1. **The lock file was regenerated, not edited,** by the sheet's own command, and then checked against the sheet's list.
2. **21 new packages, where the task's row says 22.** The spec's install of §3.1 counted 22 with `zod`, which the app already had. The sheet's D2 says "21 new entries", and that is what the registry gave.
3. **`test/packages.test.ts`: the one test's list is in more than one line.** The hard limit allows one assertion there to change, "the expected package list and its count". That test states the list four times: its count, the list with its versions (new, since D1 names versions), and three bad examples whose expected messages spell the list out. All of them were changed to the five, and the title names FF-31.10 beside FF-28.6. No other test in the file changed.

**The checkpoint's files (`SR42`)**

4. **The shape of a file is three types in the port,** `CheckpointFile`, `CheckpointWrite` and `CheckpointWritesFile` in `src/ports/checkpoint.ts`. The store and the saver are two adapters, and an adapter may not import another's folder (FF-28.3), so what they share lives where both may look.
5. **Every text in a checkpoint is an id:** letters, digits, `.`, `_`, `:` and `-`, at most 200. That is how AC-SR4.6 is held without a list of forbidden things: a sentence, a screen, an answer or a path doesn't fit. Two texts have their own shape, the time `ts` and a task's path. **So a pause's id must be an id too.** A stage that reports a pause whose id has a space in it ends the advance `failed` with `runner_error`, and a test holds that.
6. **A pending write's value is wider than DR-SR5's sentence** ("a pause pointer or `{ id }`"), because LangGraph also writes each state field by itself, a node's name, and the interrupt and the resume in their own wrappers (the list above, 1 and 2). The store allows a closed set of keys, `run_id`, `stage`, `segment`, `pause`, `kind`, `id` and `value`, each held to its own kind.
7. **Five constants in `src/wire/limits.ts`:** `CHECKPOINT_FOLDER`, `CHECKPOINT_FILE_BYTES`, `CHECKPOINT_STATE_CHANNELS`, `CHECKPOINT_BOOKKEEPING_PREFIXES` and `RUN_ID_PATTERN`. DR-SR5's numbers, once.
8. **A checkpoint folder that is a link is never used.** It is not written, read or emptied, so nothing outside the run folder can be reached through it.
9. **`discard` removes the store's own files, its temporary files, and the folder when that leaves it empty.** A file of another name in the folder stays, and then the folder stays.
10. **A file that fails the check reads as absent,** as a cut or a missing one does. The same check runs on a write and on a read.

**The saver (`SR43`)**

11. **No serializer.** The state is four pointer fields, so a file is plain JSON a person can read. A value is taken through JSON before the store sees it, so what is checked is what is written.
12. **The newest checkpoint that can be read is the checkpoint.** One namespace, the root: the graph has no subgraph. `deleteThread` for another thread does nothing. A write the store refuses is thrown on, and the saver marks it (`refused`), which is how the engine tells a refusal from any other throw without importing the store's folder.
13. **The reference is the package's own `MemorySaver`,** since the validation package is not installed (sheet P5). Each call is made on both and the answers compared.

**The engine (`SR44`)**

14. **The step bound is the engine's own count of stage runs,** as in the plain loop, and not LangGraph's recursion limit. The plan set the limit "to the same number"; run, that fails a two-stage run under a bound of two and counts the wait node (the list above, 4), which the suite's point 1 foresaw. The limit is set to twice the bound plus two, as the backstop for a route that names one stage to an edge and another to the node. That ends `failed` with `runner_error` too, with no stage run.
15. **Nothing throws inside the graph.** A throw of a stage function or of the route is kept, the graph is walked to its end, and the throw leaves `advance` as the same object, as it leaves the plain loop. Otherwise LangGraph would write the error's message into the checkpoint.
16. **The route is asked before the store is touched.** A run that is done or blocked ends there: nothing is written, and a checkpoint that is there is neither resumed nor thrown away. That is the suite's point 7 with the checkpoint in the run folder.
17. **What the wait node hands out is the pause pointer of the spec's §2 table,** `{ run_id, stage, segment, pause: { kind, id } }`. The probe's lines in §3.4 had the kind and the id beside the stage.
18. **`segment` counts the stage runs the checkpoint has seen,** over its resumes, and starts again at 1 after a checkpoint is thrown away. The plain loop counts within one advance. The suite takes either.
19. **`durability: "sync"`,** so each checkpoint is on disk before the next step. The abort signal is not handed to LangGraph; each stage function gets the very signal object of the input.
20. **A runner's error names the stage the advance was at:** the one the route last named, or the one that ran.
21. **After a refused write or the recursion limit, the checkpoint is thrown away.** It may say less than the run folder, and the files route the next advance.
22. **`langGraphEngine()` takes no argument.** The store comes with each advance, in `EngineInput.checkpoints`. The graph is built for each advance.
23. **A checkpoint is never pruned.** It stays after a run ends, and grows by a few files with each resume that agrees. The largest file of the two-pause fixture run was under 2 KB.

**The resume (`SR45`)**

24. **The checkpoint and the files agree when exactly one interrupt waits and its run, stage and pause id are the open pause's.** The kind is not compared, as in the spec's §3.4: the routing function works the kind out, and a stage reports its own.
25. **`pause_mismatch` is the wait node's finding.** The engine port carries no resume id: the engine resumes with the open pause's id, after the comparison. So the two can differ only when the checkpoint's state holds another pause than the one its interrupt names, which a test makes by changing a file. The advance then runs no stage, ends `refused`, and throws the checkpoint away (the list above, 5).
26. **With no checkpoint file, the graph's state is not read** and nothing is thrown away: the graph starts.

**The tests**

27. **Tests import `@langchain/*` directly:** the reference saver, and the graphs made up as bad examples. AC-SR10.3 and its rule are about `src/`.
28. **`test/support/engine-world.ts` is new:** a route and stages of a few lines each over the real checkpoint files in a temporary folder, for what the shared suite doesn't set up. The suite's file is unchanged.
29. **The shared suite is also run over real checkpoint files,** by an engine under test that swaps the suite's store for `checkpointFiles(input.run)`: once as it is, with every file read after every advance, and once with the checkpoint folder deleted before every advance (AC-SR4.8).
30. **A third source rule, beyond FF-31.1's two:** every file of the adapter that imports a LangChain module imports the tracing switch first, and the switch imports nothing. AC-SR10.2 by reading the source, so the order in which the adapter's files are loaded doesn't matter.
31. **`SR45`'s red was seen by taking the comparison out,** since the engine was written with it. `SR46`'s rules were green when first run; each was shown its bad examples.

### Parked

Nothing. One point went to the driver and was ruled: [the golden file's row](#for-the-owner-to-confirm-one-row-of-the-golden-events-file-follows-d1s-packages). The three `todo` tests are as they were.

### For the review session

1. **The golden file's row,** above: the owner's to confirm. And the Stage-4 analyze missed that a second file holds the package list.
2. **A pause's id must fit the id's shape** (choice 5). `glance` and `ask-1` do. An id the Author's loop makes up with any other character would end every advance of that run `runner_error` under the LangGraph engine, and not under the plain loop.
3. **`runner_error` with no text.** A refused write and the recursion limit both end as the port's `failed` outcome, which has no place for a message (choices 14 and 21). What was refused is in the saver's `refused` mark and goes no further.
4. **After an approval, the checkpoint is always thrown away.** The open pause of an intake closes when the approval is written, so the files show no pause and the comparison fails. Only a resume with nothing answered, and an answered ask of the Author stage, resume the graph. The stages called are the same either way (AC-SR4.8).
5. **The kind is not compared** (choice 24).
6. **The checkpoint is never pruned** (choice 23). The spec's §3.6 left pruning unshown.
7. **A process that dies inside an advance** leaves a checkpoint that waits on nothing, which the next advance throws away. Tested for a checkpoint that ran to its end and for damaged files; a death at a named point is `SR60`'s.
8. **Loading the engine changes the process's environment:** the four tracing variables become `"false"`, and a helper the runner starts afterwards inherits them.
9. **The engine doesn't look at the abort signal,** as the plain loop doesn't. `SR52`.

### What wave 5 must know

- The worktree has `node_modules` from `npm ci --ignore-scripts`. It is not committed.
- The counts to start from: 16 helpers, 550 app tests with 3 todo, 39 viewer tests, 150 files for both `cas` checkers, 136 package entries in the lock file.
- **The engine.** `langGraphEngine()` in `src/adapters/langgraph/engine.ts` is the whole of `--engine langgraph`. Import it only inside the `langgraph` branch of `cli.ts`, with `await import(…)`, so that `--engine plain` loads no file of the folder (AC-SR12.7). FF-31.1's third part, the source rule for that, is still to be written, in `test/import-rules.test.ts` beside the two of this wave.
- **The store.** `checkpointFiles({ runDir, runId })` in `src/adapters/checkpoint-file/files.ts` is what goes into `EngineInput.checkpoints`, for either engine; the plain loop ignores it. It refuses every write for a run id that doesn't match `RUN_ID_PATTERN`, so `advance.ts` should refuse such an id itself, as bad input, before a stage.
- **The endings.** `refused` with `pause_mismatch` is new in this wave's engine. A throw of a stage or of the route leaves `advance` as a throw, with both engines. `failed` with `runner_error` and no checks is the bound, the recursion limit or a refused checkpoint write.
- **`status` must not go through an engine.** An advance that finds its checkpoint stale throws it away, which is a write. The route and `openPause` say what `status` needs.
- **The checkpoint folder is in the run folder,** a directory named `runner-checkpoint`. The routing function and the three stage functions ran with it there. Anything that lists a run folder and reads each name as a file has to skip it; the shared suite's own `listing()` does not, and is only called where no checkpoint is.
- **A stop.** Neither engine looks at the signal; a stage that was stopped reports `run_stopped`, and the route then names the next stage. "No further stage runs" is `SR52`'s to add.
- **`test/support/engine-world.ts`** gives a scripted run over real checkpoint files in a few lines: `new World(["author", "replay"])`, `world.asks`, `world.answer()`, `world.advance(engine)`.
- **The two `todo` tests of DR-SR3 and the parked one of track A are as they were.** No message with accepted text for DR-SR3 came during this session, and no helper file or spec text was touched.

## Wave 5 (2026-12-20)

Built in one unattended session on the branch `claude/track-b-wave5-7f5c3b`, cut from wave 4's second commit `99a5c82`, in one commit. The owner was asked nothing, and no message was sent to the driver session. No model, simulator, emulator, Appium server or launcher was started and no key was read. The only network use was one `npm ci --ignore-scripts` before the first task, which left `git status` empty. No test calls a network address. Every helper in a test is a stand-in, apart from `stage_contract.py`, which reads files only. The Author stage in a test is the scripted loop or a stand-in stage function. No test waits on a real clock for a cap: the stop's poll and `--wait` run on a made-up clock. No LangGraph code was written in this wave: `cli.ts` calls wave 4's `langGraphEngine()` and nothing else of the packages.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0.

| Gate | Before, on `99a5c82` | After |
|---|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 550 tests: 547 pass, 0 fail, 0 skipped, 3 todo | 625 tests: 620 pass, 0 fail, 0 skipped, 5 todo |
| `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` | 39 tests, OK | 39 tests, OK |
| `python3 tooling/skill-sync/skill_sync.py check` | 12 families, 0 drifted, 0 shadow | 12 families, 0 drifted, 0 shadow |
| `npm --prefix tooling/ldatm-app run typecheck` | exit 0 | exit 0 |
| `node .claude/skills/cas-build/scripts/cas_ap_check.mjs tooling/ldatm-app` | 0 findings, 3 info, 150 files | 0 findings, the same 3 info, 0 stale rules, 165 files |
| `node .claude/skills/cas-guard/scripts/cas_guard_check.mjs tooling/ldatm-app` | 150 files, 0 errors | 165 files, 0 errors, 0 warnings |
| `python3 .cursor/skills/okf-curator/scripts/okf_lint.py` | 2 bundles, 0 failures | 2 bundles, 0 warnings, 0 failures |

**The 75 new app tests:** 10 in `test/runner-advance.test.ts`, 8 in `test/runner-lock.test.ts`, 13 in `test/runner-stop.test.ts` (2 of them `todo`), 18 in `test/runner-commands.test.ts`, 11 in `test/runner-cli.test.ts`, 7 in `test/runner-wait.test.ts`, 7 in `test/runner-e2e.test.ts` and 1 more in `test/import-rules.test.ts`. The suite now takes about 40 seconds, 24 before: the whole-run test starts 37 processes and takes about 20 of them.

**What changed.** Five files that existed: `src/cli.ts` (284 lines added, 81 removed), `src/args.ts` (88 added: `parseRunArgs` and its types), `src/wire/limits.ts` (17 added: `ENGINE_NAMES`, the lock's and the stop request's file names, the two poll intervals), `src/runner/with-contract.ts` (14 added: `observed`, [choice 4](#choices-made-in-this-wave-4)) and `test/import-rules.test.ts` (90 added: one rule and its test, nothing removed). New: `src/runner/lock.ts` (124 lines), `stop.ts` (110), `advance.ts` (168) and `commands.ts` (282); the seven new test files above; `test/support/advance-bench.ts`, `commands-bench.ts`, `whole-run.ts` and `whole-run-child.ts`; and `test/fixtures/runner-golden.jsonl` (21 rows, by hand).

**The 81 lines `cli.ts` lost** are the three places that ran the Author stage, one for each loop. Each now builds the stage and returns it, and `main` runs what was built: the same refusals in the same order with the same words, the same stage call. That is what lets the run command call the Author stage the flags name (AC-SR11.2). Every existing command test passes with an empty diff: `test/cli-loop.test.ts`, `test/e2e-scripted.test.ts`, `test/e2e-lean.test.ts` and the rest.

**The empty diffs of the hard limits hold.** `git status` shows nothing for `package.json`, the lock file, `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `src/adapters/`, the whole helpers' folder (`intake_form.py` with it), `test/support/engine-suite.ts`, `test/fixtures/events-golden.jsonl`, the viewer, `prototype/`, `.claude/`, both binding files, the CI workflow, the spec, the plan, the permission policy or any ADR. Of the tests that existed, only `test/import-rules.test.ts` changed, and by added lines only. No provider and no model is named in a file this wave wrote. No test moves, renames or deletes a real run folder or reads the subjects workspace: every test works under a temporary folder.

### Intake's `status` and `preflight`

**`status` (AC-SR8.2).** The criterion says `status` "may run the helpers' read-only status commands". It doesn't say it must. So `status` runs no helper at all and reads files: the route, the open pause, the runner lock and the stop request. That is the reading the wording supports, and AC-SR8.2 is met for intake as worded with `intake_form.py` unchanged; nothing is parked. Whether an open pause was answered is read from the form's own answer file:

| The open pause | `answered` |
|---|---|
| The intake form (`approval`) | `false`. The approval closes the pause, so an open one is not answered |
| The Author's review | `true` when `review-decision.json` is there |
| The Author's ask | `true` when the newest form's `asks/<id>.answer.json` is there (`asks/<id>.t<n>.answer.json` from the second turn on) |
| A pause the Author could not serve (`unavailable`), or an id that is no ask's id | `null`: the files don't say |

The Author's `ask-status` command is not run either. It is not one of the five helper commands the permission policy lets the runner start, and it is not read only when an answer text waits to be read.

**`preflight`.** The helper's `preflight` deletes an `intake.json` and a token it finds in the folder it is given, and makes the folder if there is none. So the runner never gives it a folder that is there. `start` picks the run id itself, in the helper's own form (`run-YYYYMMDD-HHMMSS`, UTC), takes the lock, refuses with `bad_input` if a folder of that name exists, and only then runs `preflight` with `--run-id`. `resume` never runs `preflight`. No approval can be deleted by either command. `--run-id` is one argument more than the plan's §3 lists for `preflight`; the helper has it, and nothing of the helper changed.

### Five `todo` tests

Three as they were: the parked case of track A (`LL34`), and wave 3's two (`SR36 (AC-SR5.1): wrapped, …`). Two new, in `test/runner-stop.test.ts`, the owner's for the same reason as wave 3's:

| Test | What it asserts | What happens today |
|---|---|---|
| `SR52 (AC-SR7.3): through the advance and the real checker, a stopped replay ends failed with run_stopped, in the row and in the result` | The stage's end row and the result say `run_stopped` | Both say `exit_check_failed`, class `contract`, with `replay.exit.rows_for_profile` among the checks, and `stopped: true` |
| The same for a stopped report | The same | The same, with the report's exit rules |

The contract table checks replay's and report's exit rules for every claimed outcome, a claimed `failed` too. A stopped stage has not left its files, so the rules block and the wrapper records `exit_check_failed` (AC-SR2.3), where AC-SR7.3 says `run_stopped`. That is DR-SR3's open point. No message with accepted text for it came during this session, so no helper file and no spec text was touched, and no test asserts `exit_check_failed` as the wanted result. For intake the table checks exit rules only for a claimed `done`, so a stopped intake does say `run_stopped`, and that is tested as passing, through the advance and the real checker. On the stage function itself a stopped replay and a stopped report report `run_stopped` too, tested as passing for both platforms; it is the wrapper's exit check that turns the reason. And whatever the reason, a stopped replay or report is marked `stopped` in the result, has its end row, and is the last stage run: tested as passing.

### Choices made in this wave

1. **Whether a lock's process is alive** is asked with signal 0, which sends nothing. The gap: a process id the system gave to another program makes a dead runner's lock read as held, until a person removes the file.
2. **A lock file that can't be read names no process,** so it is stale: taken over and said. A stale lock is taken over by a whole temporary file renamed over it and read back. Two runners that take over the same stale lock in the same instant is a narrow gap that stays.
3. **A refused lock writes nothing:** the live lock is read before any write. The runner makes no folder for its lock; a runs folder that isn't there is `bad_input`.
4. **An unwrapped stage function is a throw,** not a result: it is the composition root's mistake. `observed` in `with-contract.ts` is how the advance checks the mark and sees each stage's outcome; it adds no row and no check.
5. **A stop.** Once the signal is aborted, the route the engine is handed answers `blocked`, so no further stage runs and no exception is used for control flow. The result is `failed` with the stopped stage's own recorded outcome and `stopped: true`, so the row and the result agree. A stage that ended `done` as the stop came gives `failed` with `run_stopped`. A stop as a stage pauses, or with the run done, changes nothing. For the Author stage the code is the Author's own, as DR-SR4's stated gap says.
6. **A throw that leaves the engine** after a stage was named becomes `failed` with `runner_error` for that stage, and its message goes to the error stream only. Before any stage is named it stays a throw: the command prints no JSON line for it and exits 1, because DR-SR8's results have no shape for a failure with no stage.
7. **The exit code of a result with `check_unavailable`** is 4: a result does not say which side the check was on, and both sides map to 4.
8. **The form's address is shown only when it is `http://127.0.0.1:<port>/`.** Anything else a file holds is left out of the result.
9. **Platform and profile are checked in `args.ts`,** not in `src/runner/`: wave 3's word rule lets no platform's name into the runner.
10. **The Author's flags are tried before the lock** where the Author stage is still ahead: a start, or a folder whose next stage is intake or the Author. A refusal is the loop's own line, as `bad_input`. A folder past the Author stage needs none of them. If the flags fit the mode the folder showed and are refused for the mode it shows at the stage call, the stage ends `failed` with `gate_refused` and no row, as the Author command writes none for a refusal.
11. **The run command never resumes the scripted loop,** as the Author command never does (ADR 0028, rule 12): the same refusal, tested.
12. **The seal ledger** the wrapper and the Author stage are handed is `<subjects root>/ledger/authored.jsonl`, where the Author command already looks.
13. **An engine's name is checked twice:** in `cli.ts` before the command seam is asked for anything, and in the seam, for a caller that is not the command line.
14. **`--wait`.** The cap is counted from the first pause, over every pause the run comes to. The status is read once a second. A pause is closed when the files no longer show it or show its answer. After the one resume, a different pause is watched for what is left of the cap. **The same pause found open again ends the command `paused`:** resuming it once more would start the stage again for nothing, and for the Author stage that is a segment that spends. A resume the wait makes that is refused is the result.
15. **FF-31.1's third rule.** Outside `adapters/langgraph/`, a file may name a module of that folder only in an `import(…)` call inside the `then` part of an `if` whose condition compares with the text `langgraph` by `===`, with no function boundary between. A static import, a type import, a re-export, a load in the `else` part or under another name, and an `import(…)` in `cli.ts` whose target can't be read from the source are findings. It holds on the real `cli.ts`, and fails when the branch's name is changed or a static import is added.
16. **`StagePorts.authorStage`.** The composition root takes a builder of the Author stage in place of its own, beside the contract check, the helper runner, the process, the stop watch and the wait, which it already took or takes now. The whole-run test needs it: from the command line the scripted loop can't resume, and a fixture run is refused in a folder that has an events file. The test's process, its stand-ins and its clock are in `test/support/`, not in `src/`.
17. **The golden file.** The stage rows are the four row types of AC-SR9.2, for all four stages. Set aside: `at`, a stage's `ms`, and `seq`. Everything else is compared, the run's id too, which is the same every time because the test's processes are handed the clock. Order numbers are checked beside it: they run on by one over all six processes and both writers. The file was written by hand from the spec's row rules before the first run, and matched at the first run, for both engines.
18. **The whole run's finalize stand-in** lays down the checker's own `authored` example, its intake with it, as `test/e2e-scripted.test.ts` does. So the intake the person approved is what intake's exit and the Author's gate read, and the example's is what the seal, the replay and the report read.
19. **A process of the whole run inherits five variables** and no other: `PATH`, `HOME`, `TMPDIR`, `LANG`, `LC_ALL`. So no key and no tracing variable reaches it, and the four tracing variables say which adapter it loaded: all `"false"` after an advance under `langgraph`, all unset after an advance under `plain` and after every `status`.

### Parked

Nothing. The two `todo` tests above are DR-SR3's, which is the owner's and open.

### For the review session

1. **The lock's two gaps** (choices 1 and 2): a reused process id, and two takers of one stale lock.
2. **A runner's own error with no stage prints no JSON line** (choice 6). AC-SR8.4 says each command prints one. DR-SR8 would need a result for it.
3. **`--wait` and the same pause** (choice 14): the spec says "resume when the pause closes" and does not say what a second closing is.
4. **`--run-id` to `preflight`** (above): one argument beyond the plan's list.
5. **`StagePorts.authorStage`** (choice 16) against `SR60`'s rule that no test hook is under `src/`. It is a port the root takes, like `RunPorts.query` and `StagePorts.check`; it ends no process and is not named for a test. The rule will have to say which of these it means.
6. **`status` and a review:** `answered` is whether `review-decision.json` is there. A decision the helper has not applied yet reads as answered.
7. **The Author stage refused at the stage call** (choice 10) writes no row, so that advance leaves nothing in the events file.
8. **Loading the default engine sets the four tracing variables,** and a helper the runner starts afterwards inherits them (wave 4's point 8). Under `plain` they are untouched; the whole-run test shows both.
9. **The whole-run test's time:** about 20 seconds, most of it process starts and the checker.

### What wave 6 must know

- The worktree has `node_modules` from `npm ci --ignore-scripts`. It is not committed.
- The counts to start from: 16 helpers, 625 app tests with 5 todo, 39 viewer tests, 165 files for both `cas` checkers, 136 package entries in the lock file (unchanged).
- **The command line.** `run start --test <file> --platform ios|android [--app] [--env] [--profile single|rehearsal]`, `run resume --run-dir`, both with `--subjects-root`, `--model` and the Author's other flags, `[--engine langgraph|plain]` and `[--wait <seconds>]`; `run stop --run-dir`; `run status --run-dir`. One JSON line each. `parseRunArgs` in `src/args.ts`, `runCommand` and `runnerParts` in `src/cli.ts`.
- **The seam.** `runCommands(parts)` in `src/runner/commands.ts` takes `RunnerParts`: the route, `openPause`, the engine by name, the stages, the checkpoint store, the helper runner, the process, the stop watch and the wait. A test that needs its own checkpoint store or its own stage (`SR60`) can compose at this level, as `test/support/commands-bench.ts` does; `StagePorts` of `main` takes no checkpoint store.
- **A whole run in a few lines:** `withWholeRun(engine, (run) => { run.start(); run.personApproves(); run.resume(); run.personAnswers(); run.resume(); })` from `test/support/whole-run.ts`. `run.command([...])` takes any argument list, so a run can be resumed under the other engine (`SR63`). `run.calls()` is the counting stand-in; `run.rows()` and `stageRows()` are the events file. `test/support/whole-run-child.ts` is the process; `SR60`'s `runner-child.ts` can start from it.
- **The child must not import a module that imports the LangGraph adapter.** `test/support/commands-bench.ts` imports both engines; a child that imports it sets the tracing variables itself and the AC-SR12.7 check fails. It did, once, in this wave.
- **`SR64`.** The runner-made events file exists only in a test's temporary folder. Nothing from a run folder enters the repository, so the viewer's and the tally's cases need the file made at test time, or written by hand as the golden file is.
- **Where the files are.** The lock is `runner.lock` in the runs folder, beside the run folders. The stop request is `runner-stop.json` in the run folder. A stop request that names a lock no longer held is left where it is and stops nothing.
- **A stop** ends an advance through the route, not through the engine: neither engine looks at the signal.
- **The two `todo` tests of this wave, wave 3's two and the parked one of track A are as they are.** No message with accepted text for DR-SR3 came during this session, and no helper file or spec text was touched.

## Wave 6 (2026-12-20)

Built in one unattended session on the branch `claude/track-b-wave6-1b0bb3`, cut from wave 5's commit `249dc5c`, in one commit. This is the last build wave. The owner was asked nothing, and no message was sent to the driver session. No model, simulator, emulator, Appium server or launcher was started and no key was read. The only network use was one `npm ci --ignore-scripts` before the first task, which left `git status` empty. No test calls a network address. Every helper in a test is a stand-in, apart from `stage_contract.py` and `stage_tally.py`, which read files only. The Author stage in a test is the scripted loop, or a stand-in stage function where a test only counts its starts.

**This wave wrote tests and documents only.** `src/` has an empty diff: no file of the runner's code changed, and none of any earlier wave's code. No LangGraph code went into `src/`. The one test double that calls LangGraph (`test/support/trusting-engine.ts`) is built on the adapter's own `stageGraph` and `FileSaver`, and its two calls, `invoke(new Command({ resume }))` and `invoke(null, config)`, were read in the installed package's own type file (`node_modules/@langchain/langgraph/dist/pregel/index.d.ts`), not written from memory.

### The gate, before and after

Each was run with no key and a fresh config folder. All exit 0. The first column is the [Stage-4 baseline](#baseline), from before the unit's first wave.

| Gate | Stage-4 baseline | Before, on `249dc5c` | After |
|---|---|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | PASS, 16 helpers | PASS, 16 helpers | PASS, 16 helpers |
| `npm --prefix tooling/ldatm-app test`, both key variables unset | 335 tests, all pass | 625 tests: 620 pass, 0 fail, 0 skipped, 5 todo | 728 tests: 722 pass, 0 fail, 0 skipped, 6 todo |
| `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` | 33 tests, OK | 39 tests, OK | 41 tests, OK |
| `python3 tooling/skill-sync/skill_sync.py check` | 12 families, exit 0 | 12 families, 0 drifted, 0 shadow | 12 families, 0 drifted, 0 shadow |
| `npm --prefix tooling/ldatm-app run typecheck` | exit 0 | exit 0 (wave 5's record; not run again before the first task) | exit 0 |
| `node .claude/skills/cas-build/scripts/cas_ap_check.mjs tooling/ldatm-app` | 0 findings, 3 info, 86 files | 0 findings, 3 info, 165 files (wave 5's record) | 0 findings, the same 3 info, 0 stale rules, 183 files |
| `node .claude/skills/cas-guard/scripts/cas_guard_check.mjs tooling/ldatm-app` | 0 errors, 86 files | 0 errors, 165 files (wave 5's record) | 183 files, 0 errors, 0 warnings |
| `python3 .cursor/skills/okf-curator/scripts/okf_lint.py` | 2 bundles, 0 warnings, 0 failures | 2 bundles, 0 failures (wave 5's record) | 2 bundles, 0 warnings, 0 failures |

Over the unit's six waves the app's tests went from 335 to 728 and the viewer's from 33 to 41, with 16 helpers throughout.

**The 103 new app tests:** 5 in `test/runner-child.test.ts`, 15 in `test/runner-chaos.test.ts`, 16 in `test/runner-chaos-ended.test.ts`, 18 in `test/runner-chaos-writes.test.ts`, 10 in `test/runner-chaos-checkpoint.test.ts`, 7 in `test/runner-chaos-checkpoint-ask.test.ts`, 21 in `test/runner-adopted.test.ts` (one of them `todo`), 7 in `test/runner-engine-change.test.ts` and 4 in `test/runner-policy-probe.test.ts`. The two new Python cases are in `viewer/test_build_viewer.py`. The app's suite now takes about two minutes (117 seconds at the gate, the compile with it), about 40 seconds before: the new cases start several hundred short processes, and each chaos case runs a whole run to its end after its one death.

**What changed.** Three files that existed: `tooling/ldatm-app/README.md` (67 lines added: the section for `run` and one line that points at it), `test/support/whole-run-child.ts` (wave 5's support file: its stand-ins moved, unchanged, to `test/support/child-stand-ins.ts`, so the chaos child and the Author child use the same ones; 8 lines added, 91 removed, no assertion in it or in any test changed, and `test/runner-e2e.test.ts` passes with an empty diff) and `viewer/test_build_viewer.py` (98 lines added: one class with two cases, nothing removed). New: the nine test files above and nine files under `test/support/`: `runner-child.ts`, `chaos.ts`, `chaos-cases.ts`, `chaos-checkpoint-cases.ts`, `trusting-engine.ts`, `adopted.ts`, `author-child.ts`, `child-stand-ins.ts` and `runner-made-run.ts`. 2,295 lines in the eighteen.

**The empty diffs of the hard limits hold.** `git status` shows nothing for `package.json`, the lock file, all of `src/` (so `src/stages/`, `src/tools.ts`, `src/plan-schema.ts` and `src/adapters/claude-sdk/tools-sdk.ts`), `prompts/`, the whole helpers' folder (so `stage_tally.py`; no message with accepted text for DR-SR3 came), `viewer/build_viewer.py`, `test/support/engine-suite.ts`, `test/fixtures/events-golden.jsonl`, `test/fixtures/runner-golden.jsonl`, every test file that existed, `prototype/`, `.claude/`, both binding files, the CI workflow, the spec, the plan, the permission policy or any ADR. No provider and no model is named in a file this wave wrote. No test moves, renames or deletes a real run folder or reads the subjects workspace: every test works under a temporary folder, and the adopted runs are copies of wave 1's hand-written fixture folders.

### The chaos cases, by point and engine

`test/support/runner-child.ts` is the app's `run start` and `run resume` in a process of its own, composed at `runCommands(parts)` from the same parts the composition root uses: the real route, the real wrapper and checker, the real stage functions, the real checkpoint files and both real engines. A test names one place for it to end its own process with `SIGKILL`. Each case is one death and then the app's own `run resume` (through `test/support/whole-run-child.ts`, with no chaos in it), on to the run's end with the person's two acts. A "stage ending" is one of six: intake paused, intake done, the Author paused, the Author done, replay done, report done.

| DR-SR7's point | Plain loop | LangGraph | Result |
|---|---|---|---|
| 1. After a stage function returned, before `stage_ended` | 6 endings | 6 endings | 12 pass |
| 2. After `stage_ended`, before the checkpoint write | 6 endings. The plain loop keeps no checkpoint, so points 2 and 3 are one point there | 6 endings | 12 pass |
| 3. After the checkpoint write, before the next stage's entry check | with point 2 | 4, the endings that are `done`. After a pause the next write is point 4's | 4 pass |
| 4. After a `paused` row, before the interrupt's checkpoint write | does not apply | 2, the endings that are pauses | 2 pass |
| 5. In the middle of a checkpoint write | does not apply | 16: a temporary file left beside the writes file, at 6 endings; a checkpoint file cut short, at 6; and the other two pairings after replay and after the Author's pause | 16 pass |

46 cases. In each: the child died by the signal at the place named; its lock was left and names the dead process; the resume says it took over a stale lock; `provision` and `replay` are each counted once over the whole run, and so are `preflight`, `start`, `build`, `schema_check` and the Author's ask, resume and finalize; and the rows have continuous order numbers, one start row at the head of each segment, one end row at its tail, no failed end and no stage done twice. The one gap allowed is point 1's own: the segment that died has a start row and no end row, and the stage is then seen done by the files.

**The red (three more tests).** With the app's engine no death makes a device effect run twice, so the red needs a double. `test/support/trusting-engine.ts` trusts its checkpoint: it goes on from whatever the checkpoint says without asking the files. With the node's route check removed, a death at point 2 after replay runs replay again: `provision` 1, `replay` 2. With the node's check back in the same double, once. With the app's engine in the same composition, once.

### On-purpose breaks

Eleven breaks of the runner's code, each made in a copy of the app outside the repository (so the working tree's `src/` never changed), compiled, and run against the new tests. A first, coarser round was made in the working tree and put back; `git status` showed nothing under `src/` after it.

| Break | Run against | Result |
|---|---|---|
| The engine goes on from a checkpoint that waits on nothing, and the node asks no route | the 49 chaos tests | 8 fail, among them `replay` counted twice after point 2 |
| The same, with the node still asking the route | the same | 0 fail. Either guard alone holds for these deaths |
| A stale lock is not taken over | the same | 49 fail: the resume exits 2 |
| The store throws on a file that is there and not JSON | the same | 7 fail, the cut-file cases of point 5 |
| The events writer starts its order numbers at 1 in every process | the 45 tests of `SR62` and `SR63` | 30 fail |
| A wanted walkthrough blocks even with its trace file there | the same | 4 fail, the walkthrough cases |
| The engine resumes a waiting checkpoint without comparing it with the open pause | the same | 3 fail: both stale-pause cases and one engine change |
| The store throws on any file it can't read, a missing one too | the same | 30 fail, every case that runs under LangGraph |
| The route does not ask for the approval file | the policy probe and the adopted runs, 25 tests | 6 fail: two of the probe, four not-approved folders |
| The wrapper writes a pause as a row type no reader knows | the viewer's 41 tests | 2 fail, the two new cases: the tally counts one unknown type |
| The runner's advance holds a permission mode and a tool list | the policy probe | 1 fails, the source rule |

### The adopted runs

Each is a copy of a fixture folder in a temporary runs folder, resumed by the app's own `run resume`, under each engine unless said.

| Case | Result |
|---|---|
| The skill path's intake-ready folder | Pass. Resumed to its end through one ask. New in the folder: the Author's, the replay's and the report's own files, the events file, and the checkpoint folder under LangGraph |
| The skill path's authored folder | Pass. It ends `failed` at replay's entry with `entry_check_failed` and `replay.entry.sealed`, exit 2, and no helper is called: no fixture is sealed (wave 1's choice 13) |
| A sealed folder of the skill path's shape, made at test time from the checker's own example | Pass. Replayed and reported; a second resume writes nothing |
| The skill path's replayed folder (Android) | Pass. Reported. New: the two verdict files and the runner's own |
| The two not-approved folders and the Author-interrupted one | Pass. `blocked`, exit 2, and the folder holds the same files with the same text as before |
| The walkthrough-wanted folder | Pass. `blocked` with `walkthrough_needed` and nothing written; with `navigation-trace.json` there, the Author stage starts and the run goes to its end |
| The Android walkthrough-wanted folder | Pass, as far as the route: blocked, then on to the Author stage, which does not start there. What that ending should say is the `todo` below |
| A run the runner started, taken on at its ask by the Author stage outside the runner, then resumed by the runner | Pass. Replay and report run, each device effect once over the whole run, the order numbers carry on from the other writer's (AC-SR6.4), and the checkpoint, now stale, is thrown away |
| A run paused under one engine and resumed under the other: at the approval and at the ask, both ways, and there and back again (7 tests) | Pass. The same endings, helper calls and stage rows as a run under one engine; `provision` and `replay` once |

### The viewer and the tally on the runner's rows (`SR64`)

`test/support/runner-made-run.ts` makes a whole run in a temporary folder at test time: start, the person's approval, resume, the person's answer, resume. Its events file has 28 rows: 6 `stage_started`, 6 `stage_ended`, 2 `paused`, 2 `resumed`, 1 `run_card`, 2 `model_turn`, 4 `tool_call`, 4 `tool_result` and 1 `thinking`.

- **The viewer** lists the run and reads all 28 rows: it skips none for an unknown type, a schema or a parse fault. It shows six segments, with a stage line, a pause line and a resume line for each stage that has them.
- **The tally** names the stage `report`, finished, and counts one card, no start without an end, no dropped row, no torn line and no unknown type.

Neither reader needed a change, so nothing is parked. The cases fail, and do not skip, when the app has not been built.

### The policy's offline probe (`SR65`)

Loaded `cas-guard` and `cas-eval` first. No policy text changed; the probe is three checks of the [permission policy](ldatm-stage-runner.permission-policy.md)'s rows 1 and 3, in `test/runner-policy-probe.test.ts`. The installed SDK is 0.3.337; its `Options` type has 70 members, read from the package's own type file by the test.

```
Seams: the runner passes no function to the SDK: no tool handler, no hook, no canUseTool, no options, no result handler. That absence is what the third check holds.
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0 (tests included: yes)
Tier: env -u ANTHROPIC_API_KEY -u CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CONFIG_DIR="$(mktemp -d)" npm --prefix tooling/ldatm-app test → exit 0; 722 pass, 6 todo, 0 fail
Anti-patterns: exit 0; in this wave's files: none; pre-existing: none (3 info)
Guard checker: exit 0; in this wave's files: none; pre-existing: none
Probe: node --test dist/test/runner-policy-probe.test.js → exit 0; 4 pass
Live run: not run: this unit makes no live run
Status: provisional: the policy's live run is the owner's first run through the runner
```

Five words are both an SDK option's name and a name of the runner's own: `model` (the Author command's flag, handed on unread), `resume` (the command, a stage's mode, and LangGraph's field), `env` (the intake's env file and the tracing switch), `stderr` and `agent` (the label in a `resumed` row). The test lists each with the files that may hold it; a use in another file is a finding, and so is a listed file that no longer holds the word.

### Six `todo` tests

**Since this wave's second commit, two.** The four of DR-SR3 pass as written, after the owner's [sixth change](#after-wave-6-the-sixth-change-to-dr-sr3-2026-12-20). What follows is the state at the wave's first commit, `df292bf`.

Five as they were, untouched: the parked case of track A (`LL34 AC-LL7.4`), wave 3's two (`SR36 (AC-SR5.1): wrapped, …`) and wave 5's two (`SR52 (AC-SR7.3): through the advance and the real checker, …`). The four of this unit are the owner's: DR-SR3. No message with accepted text for it came during this session.

**DR-SR3 in this wave's cases.** No chaos case and no adopted case has a wanted ending the table overrides today: none stops a replay or a report, and none makes a helper unavailable. So none had to be marked for it. The red of `SR61` does meet the point: the second replay of the double ends `failed`, because the real checker blocks the doubled log. That test asserts the count of device effects and that a second replay segment was started, and does not assert `exit_check_failed`.

One new, in `test/runner-adopted.test.ts`:

| Test | What it asserts | What happens today |
|---|---|---|
| `SR63 (AC-SR11.3): an Android run whose next stage is the Author ends failed with entry_check_failed and the check author.entry.platform_supported: …` | The spec's ending | The run ends `failed` with `gate_refused`, exit 2, and no row. The Author's gate (`decide` in `src/gate.ts`, called from `src/stages/drive.ts` before the entry check) refuses first: the fixture's provision status is the deferred one, and the gate would refuse the platform too |

The fix is in `src/gate.ts` or `src/stages/drive.ts`, which are not this unit's files; `drive.ts` has an empty diff by the hard limits. So the test is left `todo` for the review and fix sessions, as the session's rules say. The exit code is the same either way.

### Which test covers each fitness function

| | What it says | Test files |
|---|---|---|
| FF-31.1 | Only the LangGraph adapter imports `@langchain/*`; the runner and the ports import no adapter; the root imports it only inside its branch | `import-rules.test.ts` |
| FF-31.2 | Each stage function runs with no engine; every stage the engine gets is wrapped | `runner-stages.test.ts`, `runner-advance.test.ts` |
| FF-31.3 | The routing table, every row twice, and agreement with `stage_tally.py` | `runner-route.test.ts` |
| FF-31.4 | A checkpoint holds only DR-SR5's keys, under 16 KB; a write is whole or absent; `discard` touches only its folder | `runner-checkpoint.test.ts` |
| FF-31.5 | Each device effect once across every pause and resume; a resume for another run or pause is refused | `runner-e2e.test.ts` |
| FF-31.6 | With the checkpoint deleted, damaged or stale, the same stages run | `runner-chaos-checkpoint.test.ts`, `runner-chaos-checkpoint-ask.test.ts`; also `runner-resume.test.ts` and the three chaos files |
| FF-31.7 | With tracing asked for by the shell, no tracer and no outbound call | `runner-tracing.test.ts`, `import-rules.test.ts` |
| FF-31.8 | A second runner is refused while one is live; a paused run holds no lock | `runner-lock.test.ts` |
| FF-31.9 | No node of the compiled graph has a retry policy | `runner-graph.test.ts` |
| FF-31.10 | `dependencies` is exactly DR-SR9's list | `packages.test.ts` |
| FF-31.11 | The chaos fixtures of DR-SR7 | `runner-chaos.test.ts`, `runner-chaos-ended.test.ts`, `runner-chaos-writes.test.ts`, with the harness in `runner-child.test.ts` |
| FF-31.12 | The golden file of stage rows | `runner-e2e.test.ts` |
| FF-31.13 | Both engines pass the shared suite; a run that changes engine at a pause has the same effects | `runner-engines.test.ts`, `runner-engine-change.test.ts` |

### What the tests found in earlier waves' code

No bug was fixed: `src/` has an empty diff.

1. **AC-SR11.3: the Author's gate answers before the entry check** on a platform with no device adapter. The `todo` above.
2. **Dropped rows are not counted across processes (AC-SR9.1).** The count of rows that could not be written is kept in memory for one advance. In the unwritable whole run, each process drops its rows and ends; when the file is writable again, the next process's first row says `dropped_rows: 0` and its order numbers start at 1. The spec's wording covers one writer and leaves the case over processes open, so no test asserts either way. For the review session.
3. **A change from LangGraph to the plain loop leaves the checkpoint folder where it is.** The plain loop reads and deletes no checkpoint. Going back to LangGraph, the stale checkpoint is thrown away and the files decide; that is tested.
4. **The node's route check and the engine's comparison each hold alone** for the deaths of DR-SR7 (the second break above). The spec asks for both; the red of `SR61` therefore needs a double that drops both.

### Choices made in this wave

1. **What a test hook under `src/` is.** Code that ends its own process at a point, or that does something else when a test asks for it by a variable, an argument or a name. The source rule of `SR60` reads every file of `src/`, comments left out, for four things: an end of the process outside the three command entry files; a signal sent anywhere but the helper runner's group kill and the lock's signal 0, or sent to the process itself; in the runner's own files, a use of the process outside a closed list (the lock's process id, signal 0 and error stream, the stop's two handlers and process id, the process id in a temporary file's name, and the tracing switch's assignments); and a name a test hook is known by (`chaos`, `die at`, `fault inject`, `for test`, and the like). A port the composition root is handed, such as `StagePorts.authorStage`, is a seam and not a hook: every caller uses it, the app's own part is its default, and it is a parameter, not a question the code asks about where it runs. That answers wave 5's point 5 for the review session.
2. **The chaos child composes at `runCommands(parts)`,** below the composition root, because the root's ports take no checkpoint store. The parts are the root's own, so what dies is the app's code. A whole run through the child with no point named gives the golden rows, which is how the test knows the composition is the app's.
3. **How the child dies:** it writes one line to a notes file and sends itself `SIGKILL`, so no handler, no `finally` and no lock release runs.
4. **Where the points are hooked,** all in the child's own composition. Point 1: a wrapper around the stage function, inside the contract wrapper; for the Author stage, which wraps itself, the exit check it asks for once its loop has returned. Points 2 and 3 under the plain loop: a wrapper outside the contract wrapper, so `stage_ended` is written and nothing else has happened. Point 2 under LangGraph: the engine's next write to the store, asked for and not done. Point 3: the checkpoint that follows the stage's node is on disk. Point 4: the interrupt is handed to the store and not written. Point 5: inside the store's write, leaving half of it in the store's temporary file with no target, or half of it as the target.
5. **Each case goes on to the run's end,** more than "one death, one resume": a device effect run twice would otherwise show only if it fell in the first resume.
6. **Point 3 is tried after the four `done` endings, point 4 after the two pauses** (the table above). Point 5 is tried on both kinds of file and both ways a write can be left.
7. **The chaos cases are in three files and the checkpoint cases in two,** so the test runner runs them side by side.
8. **`whole-run-child.ts` shares its stand-ins** with the two new children through `child-stand-ins.ts`. Wave 5's file lost lines and no behavior: `runner-e2e.test.ts` and the golden file are unchanged and pass.
9. **"Damaged" is four changes** (the newest file cut short, the newest file missing, every file not JSON, every file empty) **and "stale" is two** (a checkpoint that waits on the run's other pause, and the checkpoint of the finished run).
10. **The unwritable whole run begins with `run resume`** on a folder made as `preflight` leaves it, with a folder at the events file's path, because `run start` refuses a run folder that is already there. "Ends as the writable one does" is: the same three endings, the same helper calls and the same files, the events file aside.
11. **"Resumed to their ends" for the authored skill-path folder** is its failed ending at replay's entry, since it can't be sealed in a repository, with a sealed folder of the same shape made at test time beside it.
12. **"Taken on by the Author command" is the Author stage in a process of its own,** with the runner nowhere in it (`test/support/author-child.ts`). The command line itself refuses to resume the scripted loop (ADR 0028, rule 12), and the hard limits allow no other loop in a test.
13. **An adopted copy changes two paths of its intake** to point into the temporary subjects root, and writes the approval hash again for the changed file. Nothing else of a fixture is changed, and the fixture folders themselves have an empty diff.
14. **"No file but the events file and the checkpoint folder is new" is read as the runner's own writing.** The stages' helpers leave their own files, as they do on the skill path. The test names every new file and lets the runner have only those two.
15. **The engine-change cases are a new file,** `runner-engine-change.test.ts`; `runner-engines.test.ts` is unchanged.
16. **The tally's case lives in the viewer's Python test file.** The tally's only test is the self-test inside `stage_tally.py`, which must keep an empty diff, and a new file in the helpers' folder was not needed. The run is made at test time by a script of the app's tests; nothing from a run folder is in the repository.
17. **The policy probe's "runner's own code"** is `src/runner/`, the runner's five port files and its four adapters. `src/wire/` and the Author loop's ports are shared with the Author stage, which names its own tools and prompt there.
18. **The README says what is not yet run** (no live run) and names the two endings that differ from the spec.

### Parked

Nothing. Every chaos point was reached from the test's own composition, and neither reader needed a change.

### For the review session

1. **AC-SR11.3** (the `todo`): the gate before the entry check on a platform with no device adapter.
2. **Dropped rows over processes** (finding 2).
3. **The source rule's closed list** (choice 1) names files and uses. A new use of the process in the runner's code will fail the rule until the list says why it is there.
4. **A runner killed while a helper is still running** is not one of DR-SR7's points and has no test. The helper is in its own process group and is not ended by the runner's death.
5. **The suite's time,** about two minutes. Most is process starts and the checker. The chaos and checkpoint files could run fewer endings if the time matters more than the coverage.
6. **`test/support/trusting-engine.ts` calls LangGraph directly,** as wave 4's tests do (its choice 27). It is the only new file that does.
7. Wave 5's nine points stand, less its point 5, which choice 1 answers.

The unit's hand-over for the review session is `track-b-handover.md` in the shared notes folder. It is not in the repository.

## After wave 6: the sixth change to DR-SR3 (2026-12-20)

A second commit of the wave 6 session, on the same branch, after the wave's own commit `df292bf`. It holds this change and nothing else.

**What was accepted.** The owner accepted the sixth change to DR-SR3 on screen on 2026-12-20 ("Accept the change"), asked by the session that drives the waves, after waves 2, 3 and 5 found the point. The driver sent the accepted text to this session, and it was applied to the letter:

1. **The spec,** under "DR-SR3 The three stages' rules, as applied": "with these five changes to the first cut" reads "with these six changes to the first cut", and the table has one more row at its end: `replay.exit.*` and `report.exit.*`, "Checked for a claimed `done` only", "A replay or report that failed on a helper fault, or was stopped, has no full log or verdict, and its own reason must stand". Nothing else in the spec changed.
2. **The table,** `tooling/ldatm-skills-bundle/_ldatm/schemas/stage-contract.json`: `"claimed": "done"` on six rules and no other: `replay.exit.rows_for_profile`, `replay.exit.every_row_has_outcome`, `replay.exit.failures_have_cause`, `report.exit.verdict_valid`, `report.exit.log_unchanged` and `report.exit.page_present`. Each of the six rules gains the one field, and its `"applied": true` line a comma: 12 lines added and 6 removed.
3. **The checker,** `stage_contract.py`: one more selftest case and no other line. No check function and no line of `check` changed: the field is the one intake's exit rules already carry.

**Red first.** The selftest case was written before the table changed and run on the old table: 9 failures. A replay that left no log and claims `failed` was blocked by all three of its exit rules, and so was a report that left no verdict; a call that names no claim checked the rules instead of listing them as not checked; and no rule of the two stages named a claimed outcome. With the table changed, the selftest passes. The case holds, for replay and for report: a claimed `failed` or `paused` on a folder the stage left nothing in is not blocked; a claimed `done` on the same folder is blocked by all three rules; a claimed `done` on the stage's good example passes with nothing left unchecked; with no claim named, the three rules are listed as not checked; and the six exit rules, and no entry rule, name `done`.

**The four `todo` tests pass as written.** The `todo` mark was taken off each, and no assertion changed:

| Test | File |
|---|---|
| `SR36 (AC-SR5.1): wrapped, a replay script that can't be started or passes its cap ends the stage failed with helper_unavailable` | `test/runner-stages.test.ts` |
| `SR36 (AC-SR5.1): wrapped, a report helper that can't be started or passes its cap ends the stage failed with helper_unavailable` | `test/runner-stages.test.ts` |
| `SR52 (AC-SR7.3): through the advance and the real checker, a stopped replay ends failed with run_stopped, in the row and in the result` | `test/runner-stop.test.ts` |
| `SR52 (AC-SR7.3): through the advance and the real checker, a stopped report ends failed with run_stopped, in the row and in the result` | `test/runner-stop.test.ts` |

In the two files, the comment above each pair now says when and why they stopped being `todo`, and the constant that held the `todo` reason is gone.

**No other existing test changed.** The whole suite was run on the changed table before any other test was touched: nothing failed. No test or selftest line of waves 2 to 5 asserted the old behavior for a claimed `failed`. The tests that expect `exit_check_failed` from replay or report all claim `done` (a short log, a miscounted verdict, a missing verdict), and still do. `SR23 (AC-SR2.3)` in `test/runner-with-contract.test.ts` uses a stand-in check, not the table, and is unchanged: the wrapper still asks the exit check for every claim, and it is the table that now lists nothing for a failed replay or report.

**Wave 6's own cases.** None had a wanted ending the table overrode, so none was marked `todo` for it and none changes. The red of `SR61` is a replay that claims `done` on a doubled log, which the table still blocks.

### The gate at this commit

With no key and a fresh config folder. All exit 0.

| Gate | At `df292bf` | At this commit |
|---|---|---|
| Helpers' self-tests | PASS, 16 helpers | PASS, 16 helpers |
| App tests | 728: 722 pass, 0 fail, 6 todo | 728: 726 pass, 0 fail, 0 skipped, 2 todo |
| Viewer tests | 41 OK | 41 OK |
| `skill_sync.py check` | 12 families, 0 drifted | 12 families, 0 drifted, 0 shadow |
| Typecheck | exit 0 | exit 0 |
| `cas_ap_check` | 0 findings, 3 info, 183 files | 0 findings, the same 3 info, 183 files |
| `cas_guard_check` | 0 errors, 183 files | 0 errors, 0 warnings, 183 files |
| OKF lint | 2 bundles, 0 failures | 2 bundles, 0 warnings, 0 failures |

### Two `todo` tests are left, not one

1. `LL34 AC-LL7.4`, track A's parked case, as it was.
2. `SR63 (AC-SR11.3): an Android run whose next stage is the Author ends failed with entry_check_failed and the check author.entry.platform_supported: …`, in `test/runner-adopted.test.ts`. It is not DR-SR3's and this change does not touch it: the Author's gate (`src/gate.ts`, called from `src/stages/drive.ts`) refuses before the entry check is asked, so the run ends with `gate_refused`. `drive.ts` must keep an empty diff in this unit, so it stays `todo` for the review and fix sessions.

### What this commit changed, and what it left

Changed: the spec (two lines), the table, `stage_contract.py` (the selftest case), `test/runner-stages.test.ts` and `test/runner-stop.test.ts` (the `todo` marks and their comments), the app's README (the sentence that named DR-SR3's endings as differing, and one sentence on what a stop records), the approval sheet (R7), and this file. `src/`, `package.json`, the lock file, the golden files, the viewer, the plan, the permission policy and every ADR have an empty diff.

**Left as they are,** because the accepted text says to change nothing else:

- The spec's risk table, which still reads "DR-SR3 lists five changes found by reading".
- This file's row for `SR21` ("the five changes of DR-SR3") and wave 2's choice 1 ("The five changes are five fields a rule may carry"), which record what wave 2 built. The sixth change uses one of those five fields, `claimed`.
- A comment in `stage_contract.py`'s selftest, "the five changes to the first cut, each on a folder", above the five cases of wave 2. The sixth case follows them with its own comment.
- The approval sheet's row A6 and R1, which count the first draft's six and the revision's five.
- The plan and ADR 0029 hold no sentence that counts the changes.

**For the owner.** The helpers' folder changed again in this commit, so the one eval version of sheet C1 is cut after it. One point for the review session: with no claim named, `stage_contract.py check replay exit` and `check report exit` now list their three rules as not checked, where they checked them before. The runner's wrapper always names a claim, and so does every test; a person who runs the checker by hand should pass `--claimed done`.

## Phase 8 — Review findings (2026-12-20)

The unit's one code review session. It read `git diff e1b11f3..f804bd4` whole, with the spec, the plan, ADR 0031, the permission policy, the approval sheet's revisions and the six waves' records, and it changed no code, no test and no other document. No live run was made: no model, simulator, emulator, Appium server or launcher was started, and no script of the review read the subjects workspace or a real run folder. Nothing here is approved on the owner's behalf.

**How a finding was confirmed.** Each finding in the table was shown by something that was run: a scratch script, a command, or a test run against code broken on purpose. The scratch files were in the session's scratch folder, outside the repository, and are listed under [What was run](#what-was-run). They used hand-written inputs and stand-in helpers only. What was believed and not shown is under [Not confirmed](#not-confirmed).

### The gates as re-run

At `f804bd4`, with a clean worktree, no key and a fresh config folder. `npm ci --ignore-scripts` ran first in `tooling/ldatm-app/` and left `package.json` and the lock file unchanged. All exit 0, and every count is the one the build recorded.

| Gate | Result |
|---|---|
| Helpers' self-tests (`run_selftests.py`) | PASS, 16 helpers |
| App tests (`npm test`) | 728: 726 pass, 0 fail, 0 skipped, 0 cancelled, 2 todo |
| Viewer tests | 41 OK |
| `skill_sync.py check` | 12 families, 0 drifted, 0 shadow |
| Typecheck | exit 0 |
| `cas_ap_check` | 0 findings, 3 info, 0 stale rules, 183 files |
| `cas_guard_check` | 0 errors, 0 warnings, 183 files |
| OKF lint | 2 bundles, 0 warnings, 0 failures |

The two `todo` tests: `LL34 AC-LL7.4` prints `not ok … # TODO`, and `SR63 (AC-SR11.3)` prints `ok … # TODO`. The second is finding `SRR8`.

### Findings

Most severe first. A class is one of: **Fix in this unit** (the fix session's), **The owner's** (a decision, with the review's view), **Leave** (with the reason). Paths are under `tooling/ldatm-app/` unless they start with `tooling/` or `docs/`.

| Id | Kind | Where | What happens | How it was confirmed | Class |
|---|---|---|---|---|---|
| SRR1 | Bug | `src/runner/stop.ts:15`, `src/exec.ts:59` | A runner that gets a hang-up signal while a helper runs dies at once: its terminal was closed, or a remote shell dropped. Only `SIGINT` and `SIGTERM` are handled, and a helper is started in a process group of its own, so the helper keeps running and the lock is left. The next `run resume` takes the lock over as stale and, because the helper has not yet left its file, starts the same helper again beside the first. A replay of a rehearsal runs for hours, which is when a terminal is most likely to close. | Scratch run 1: `run resume` on an approved intake, with the app's own command line, lock and helper runner and a stand-in `provision` that sleeps six seconds; `SIGHUP` sent to the runner after 2.5 seconds. The runner was gone, the helper was alive and the lock was left. The second `run resume` printed "took over a stale runner lock" and started a second `provision` 3.5 seconds after the first, while the first still ran. The same run with `SIGTERM` ended the helper and removed the lock, as AC-SR7.5 says. | **Fix in this unit.** Add `SIGHUP` to `STOP_SIGNALS`, with a case beside the two signals' in `test/runner-stop.test.ts`, and name it in the README's paragraph on the stop. The README's "the lock is removed when the command ends, however it ends" is then true of it. This is one signal more than AC-SR7.5 names; it changes no sentence of the spec. |
| SRR2 | Bug | `src/runner/lock.ts:113-119` | Two runners that find the same stale lock can both take it. Each reads the stale lock, then renames its own file over the lock and reads it back. When the first has read its own text back before the second renames, both answer "taken", and two runners advance in one runs folder; AC-SR7.1 and FF-31.8 are passed by both. It needs a lock left by a dead runner and two `run resume` commands close together, which is what a person and a waiting script do after a crash. Wave 5's choice 2 calls it a narrow gap that stays. | Scratch run 2, in two ways. One interleaving made in one process through the `say` port, which `takeLock` calls between reading the stale lock and replacing it: both takers got `taken: true`. Then four real processes started on one stale lock, 40 rounds: in 7 rounds more than one process held the lock. | **Fix in this unit.** Make the takeover exclusive: a taker first moves the stale file away under a name of its own, which only one taker can do, checks that what it moved is the stale lock it read (and puts it back if not), and then makes its lock by the exclusive create it already has. Keep the interleaving through `say` as the test. |
| SRR3 | Bug, outside DR-SR7's five points | `src/exec.ts:59`, `src/runner/lock.ts:113` | A runner that is killed outright while a helper runs leaves the helper running, for the same reason as `SRR1`. The next `run resume` runs the same device effect a second time, beside the first. DR-SR7 lists only points between stages, so AC-SR7.7 is met as written, and the README says the case has no test. With a replay, the second resume finds either no log and starts a second replay on the same device, or a part of a log and reports it (`SRR4`). | Scratch run 1 with `SIGKILL` in place of `SIGHUP`: the same result, two `provision` helpers running at once. Not run for the replay script; it is started by the same helper runner under the same lock. | **The owner's.** Should a resume refuse to go on while a helper that a dead runner started may still be running, which needs the lock, whose fields DR-SR6 fixes, or a file beside it to name the helper's process group? The review's view: yes. The runner writes the group's id while a helper runs, and a stale lock whose group still has a process reads as held, with a line that names the group. |
| SRR4 | Gap against the spec's note under DR-SR1: "a replay log cut short by a crash routes to report by row 9, and the report's entry rule refuses it" | `src/runner/route.ts:133`, `tooling/ldatm-skills-bundle/_ldatm/schemas/stage-contract.json:558` | A rehearsal replay that ended early is reported as a finished run. Row 9 routes any replay log to the report, and the report's entry rule asks only that each row has a result. So after a replay that was stopped, passed its cap, was killed, or failed its own exit rule for too few rows, the next `run resume` builds a verdict over the rows that are there. The runs that were never made are not run, and the verdict does not say so. Only a log with no row, or with a row cut in the middle, is refused. | Scratch run 3: the checker's own `replayed` example, its profile set to `rehearsal` and its log to 3 whole rows of 20. The real checker blocked `replay.exit.rows_for_profile` for a claimed `done`, blocked nothing for a claimed `failed`, and blocked nothing at the report's entry. The route answered `report`. The real report builder wrote a verdict with `runs_executed: 3`, and the report's three exit rules passed. | **The owner's**, since the rule is in the table DR-SR3 signs. Should the report refuse a replay log that holds fewer runs than the run profile names? The review's view: yes. The report's entry asks `rows_for_profile` too when the Author stage ended authored, so a short log ends `entry_check_failed` and names the rule, which is what the spec's note already says happens. |
| SRR5 | Gap in the spec and the build: DR-SR2 lists the `review` pause "as today", and no criterion says what closes one. The README's sentence at `README.md:213` is wrong for it | `src/stages/drive.ts:437`, the permission policy's row 6 | A run that pauses for the Author's end review can never go on through the runner. The person's decision is applied by the helper's `review-status` command, which no code of the app runs and which is not among the five helper commands the policy lets the runner run. After the person answers in the review form, `run status` says `answered: true`, and every `run resume` ends `paused` with the same pause: the Author's resume says "nothing to resume" and calls no helper. `--wait` resumes once and ends `paused`. On the skill path the skill runs `review-status`. No test takes a review pause past its answer. | Scratch run 4: the fixture folder `ios-06-review-open` adopted through the tests' own whole-run harness, a `review-decision.json` written, then `run status` and two `run resume` commands, for each engine. Status said `answered: true`; both resumes ended `paused`, kind `review`, exit 5; no helper of the Author's was called; the meta still said `awaiting_review`. | **The owner's**, since the way out is `drive.ts` or the policy's list. When a person has answered the end review, who applies the decision? The review's view: the Author stage's resume runs `review-status`, as it runs `ask-status` for an ask, and the policy's row 6 gains that command. **Fix in this unit**, until then: the README says a review pause is closed by running `review-status` by hand, after which `run resume` goes on to replay. |
| SRR6 | Gap against AC-SR8.1 | `src/cli.ts:548-559`, `src/gate.ts:156`, `README.md:192` | `run start` takes `--fixture-source` and `--script`, serves the form, a person approves, the device is provisioned, and only then the Author stage ends `failed` with `gate_refused`, on every resume from then on. The Author's gate refuses a fixture run in a folder that already holds `run-events.jsonl`, and the runner's intake rows always put that file there. `--loop scripted` needs `--fixture-source`, so it can never get past the gate under `run` either. The flag check before the lock builds the Author stage and does not ask its gate, so a start that would be refused after provisioning is not refused then. The README lists both flags as ones the runner hands on. | Scratch run 5: the app's own command line with its own Author stage, stand-in runner helpers and the Author's real gate, in a scratch subjects root. `run start … --loop scripted --script … --fixture-source …` ended `paused`, exit 5. After the approval, `run resume` ran `provision` once and ended `failed`, stage `author`, reason `gate_refused`, exit 2, with "fixture run folder is not fresh: it already holds run-events.jsonl" on the error stream. The gate, asked directly about the same folder with the events file taken away, allowed the fixture run. | **Fix in this unit.** Refuse `--fixture-source` under `run` where the flags are tried before the lock, as `bad_input` with nothing written, and take it and `--script` out of the README's list of flags for `run`. The whole-run tests hand in their own Author stage and name no fixture source, so they are not touched. |
| SRR7 | Gap against AC-SR5.5 | `src/runner/stages/intake.ts:56` | A form that was served and whose server is gone is never served again. `server-state.json` outlives the form's process, after a restart of the machine or a killed process. With that file and no `intake.json`, the intake stage runs nothing and reports the pause again, with the dead address, on every resume. The run can't go on until a person deletes `server-state.json` by hand, and nothing says so. Wave 3's choice 11 is why a live form is left alone, and that reason holds; it does not hold for a dead one. | Scratch run 6: a run paused at the form, whose `server-state.json` names a process id that no process has. Two `run resume` commands each ended `paused` with the same address, and the file was as before. | **The owner's**, for the code: should a resume serve the form again when the form's process is no longer there, which means the runner asks whether the id in `server-state.json` names a live process, as it does for the lock? The review's view: yes, by signal 0 only. **Fix in this unit**, until then: one README sentence that says a dead form is served again after `server-state.json` is deleted. |
| SRR8 | Gap against AC-SR11.3, with a test that can't fail | `test/runner-adopted.test.ts:285`, `src/stages/drive.ts:170` | An Android run that reaches the Author stage ends `failed` with `gate_refused`, where the criterion says `entry_check_failed`. The Author's driver asks its gate before its entry check. A gate refusal also writes no stage row, so the result says a stage failed and the events file shows nothing of it; `SRR6`'s ending is the same. The criterion's only test is a `todo` with no body: it prints `ok` and asserts nothing. The test above it holds what both readings share: exit 2, `failed`, the Author stage, no helper run. | The app test run prints `ok 332 … # TODO` for a test with no body. Scratch run 5 showed a gate refusal under `run` with no Author row in the events file. The build's own record says the same of the Android folder. | **The owner's**, since the two ways out are the signed criterion or `drive.ts`. Should AC-SR11.3 name the ending the code gives today? The review's view: yes. Both endings exit 2 and do nothing to a device, and the driver is not this unit's to change. The fix session then gives the `todo` test a body that asserts `gate_refused`. |
| SRR9 | Gap against AC-SR9.1 | `src/runner/with-contract.ts:86` | Rows dropped in one runner process are counted in no row. The count of rows not yet reported is kept in memory for one advance. When a whole advance can't write its rows and the next advance, in a new process, can, the next row written says `dropped_rows: 0`. Within one advance the count is carried, and a test holds that. The build's record names this gap. | Scratch run 7: an approved run whose events file was replaced by a folder for one `run resume`, which ended `failed` with `provision_failed` and wrote none of its three rows. Then the file was put back and `run resume` ran again. The second process's `stage_ended` row has `dropped_rows: 0`, and its segment number is the lost one's. | **The owner's.** Should AC-SR9.1 say "within one advance"? The review's view: yes. A count that outlives a process needs a second file, and the folder that could not take a row may not take that file either. No code changes. |
| SRR10 | Gap against AC-SR8.1 | `src/runner/commands.ts:240` | `run start --test <path>` with a path that names no file is taken: the run folder is made and the form is served. The runner checks only that the value is not empty, and the intake helper's `preflight` does not check it either (by reading; see Not confirmed). A person sees the wrong test first in the form. | Scratch run 8: `run start --test <a path with no file>` through the app's command line with a stand-in `preflight` ended `paused`, exit 5, with a run folder holding three files. | **Fix in this unit.** `start` refuses a `--test` that is not a file, before the lock, with `bad_input` and nothing written, and a test holds it. |
| SRR11 | Weak test | `src/cli.ts:527` | No test runs the helper runner the composition root builds itself. Every test of `run` hands in `StagePorts.helpers`, so the line that gives the binding's two interpreters and the helpers' folder to `helperExec` is never run. A mistake there would first show on a live run: a replay script started by the wrong interpreter, or a helper looked for in the wrong folder. | Break M37 in the scratch copy: the two interpreters swapped on that line. `runner-cli`, `runner-commands`, `runner-policy-probe` and `runner-e2e` all passed. | **Fix in this unit.** One test in `test/runner-cli.test.ts` that hands in no helper runner and an app folder whose binding names stand-in interpreters, and checks which one ran a helper and which one ran a script. |
| SRR12 | Weak test | `test/runner-checkpoint-files.test.ts:123` | The test named for AC-SR4.4, "a write goes to a temporary file in the same folder and is renamed", checks only what the folder holds afterwards. A store that writes the file in place leaves the same folder, so a reader could see half a file and no test would say so. | Break M31 in the scratch copy: the two lines replaced by one write to the target. `runner-checkpoint-files`, `runner-checkpoint` and `runner-saver` all passed. | **Fix in this unit.** The test makes the target's name a folder, or the rename fail, and asserts that the old file is whole and a temporary file was what was written; or it reads the source for the rename, as the helper runner's test reads its source. |
| SRR13 | Weak test | `test/runner-wait.test.ts:108` | The test that holds "the same pause found open again is not resumed again" can't fail; it can only hang. With that return taken out, the command resumes without end, the test's clock never moves because nothing sleeps, and the test file never ends. The file sets no time limit, so the whole test gate would hang. | Break M16 in the scratch copy: the test ran for 90 seconds with no end and was stopped by hand. | **Fix in this unit.** The test's Author stand-in throws on its third call, or the test gets a time limit as the process tests have. |
| SRR14 | Minor | `src/runner/commands.ts:211-236`, `:275`, `README.md:217` | `run stop` does nothing to a command that waits under `--wait`. Between two advances the command holds no lock, so `run stop` answers `not_running` and writes nothing, and the command resumes the run when the pause is answered. The spec leaves a stop of a paused run out of scope, so this is as built; the README does not say it. | Scratch run 6: with `run resume --wait 8` waiting, `run stop` printed `{"stop":"not_running"}`. The approval was then written, and the waiting command resumed and ran `provision`. | **Fix in this unit**, in words only: the README's paragraph on `--wait` says that `run stop` does not end a waiting command, and that `SIGINT` does. |
| SRR15 | Minor, the build's choice | `src/exec.ts:76` | A helper that is stopped or passes its cap is killed at once with its group, with no earlier signal (wave 3's choice 3). A replay script gets no chance to close its device session. AC-SR5.1 asks only that the group is ended. | Scratch run 1 with `SIGTERM`: the stand-in helper wrote its "started" line and never its "finished" line. What a killed replay leaves on a device was not run. | **The owner's.** Should a helper get a few seconds to end by itself before it is killed? The review's view: yes for the replay script, since a session left open can block the next replay. It is worth deciding before the first live run, not before a pull request. |
| SRR16 | Minor, the build's choice | `src/runner/lock.ts:42-48` | A lock that names a process id which another program now has reads as held, and no command clears it. Every `start` and `resume` in that runs folder ends `refused` with `lock_held` until that program ends or a person deletes `runner.lock`. The file's header states the gap; the README does not. | Scratch run 8: a lock file naming process 1. `run resume` ended `refused`, `lock_held`, exit 2, and `run stop` answered `not_running`. | **Leave.** It needs a process id to be reused while the lock is still there, the refusal names the process, and the way out is one file to delete. |
| SRR17 | Minor, the build's choice | `src/runner/advance.ts:149` | A stop that comes in as a stage ends `done` gives a result that says that stage `failed` with `run_stopped`, while the stage's own row says `done`. The next resume goes on from the right place. AC-SR7.3's words allow it. | `test/runner-stop.test.ts:189` holds this ending, and passes. | **Leave.** The row is the record, and it is right. |
| SRR18 | Minor | `src/adapters/langgraph/tracing-off.ts:13` | Under the LangGraph engine every helper and the Author stage are started with the four tracing variables set to `"false"`, whatever the shell had; under the plain loop they see the shell's values. The policy's row 6 says helpers inherit the runner's environment, and this is the runner's own. No helper reads these variables. | Scratch run 9: a stand-in `start` that writes down one of the four, with `true` in the shell. It saw `true` under `plain` and `false` under `langgraph`. | **Leave.** It is what switching tracing off in the process means. |
| SRR19 | Minor, the build's choice | `src/runner/commands.ts:75` | A run that ends with `check_unavailable` exits 4 whichever side the check was on (wave 5's choice 7). The reason table gives 2 for the entry side, which is what the Author command alone exits with. | A three-line script: `exitCodeOf` gives 4 for the result, and `exitCodeFor` gives 2 for the entry side and 4 for the exit side. | **Leave.** A result does not say the side, and a checker that can't be run is an infrastructure stop. |

### Not confirmed

Believed from reading, and not shown by a run.

1. **A runner's own error with no stage prints no JSON line** (`src/cli.ts:488-492`, wave 5's choice 6), where AC-SR8.4 says each command prints one. The two ways tried to reach it both ended with a JSON line: a runs folder that can't be written ends `refused` with `bad_input`, and a checkpoint folder that is a link or a file ends `failed` with `runner_error` under the LangGraph engine and writes nothing through the link.
2. **The intake helper's `preflight` makes the run folder before it could refuse anything, and does not check `--test`** (`intake_form.py`, `cmd_preflight`, by reading). The helper was not run: it looks over the machine for devices. If it holds, a `start` that the helper refuses still leaves a folder, against AC-SR8.1's "write nothing".
3. **`SRR1` and `SRR3` for the replay script.** Shown for `provision` only.
4. **A short rehearsal log with three passes in a row gets the verdict PASS** (`report_build.py:375` and `:391`, by reading). The hand-written rows of scratch run 3 got FAIL with `runs_executed: 3`. Either way the report was built and passed its exit rules.
5. **A killed replay script leaves its device session open** (`SRR15`). No device was used.
6. **A read between the form's two writes.** The form writes `intake.json` and then `intake-approved.sha256`. A `run resume` or `run status` that reads between the two would answer `blocked` with `intake_not_approved` once. A waiting command is not hurt: it only sees that the pause closed, and its advance reads again.
7. **After `review-status` is run by hand, `run resume` goes on to replay** (`SRR5`'s README sentence). By reading the route's row 8; the helper was not run.

### Counts

19 findings.

| By kind | Count | Ids |
|---|---|---|
| Bug | 3 | SRR1, SRR2, SRR3 |
| Gap against the spec | 7 | SRR4 to SRR10. SRR5 is a gap the spec shares |
| Weak test | 3 | SRR11, SRR12, SRR13 (SRR8 also has one) |
| Minor | 6 | SRR14 to SRR19 |

| By class | Count | Ids |
|---|---|---|
| Fix in this unit | 8 | SRR1, SRR2, SRR6, SRR10, SRR11, SRR12, SRR13, SRR14 |
| The owner's | 7 | SRR3, SRR4, SRR5, SRR7, SRR8, SRR9, SRR15. SRR5 and SRR7 each also leave the fix session one README sentence |
| Leave | 4 | SRR16, SRR17, SRR18, SRR19 |

**To fix before a pull request:** `SRR1`, `SRR2` and `SRR6`. Each can run a device effect that should not run, or runs one and then refuses. The other five of the fix session's are worth doing in the same session and would not hold a pull request back.

**For the owner before a first live run,** more than before a pull request: `SRR3`, `SRR4` and `SRR5`. A live rehearsal is where a killed runner, a short log and an end review will first be met.

### Looked at and found sound

Each of these was looked at for a fault and none was found. A builder's "sound" was taken as a claim to test.

- **The route.** Rows 1 to 10 in DR-SR1's order, read from files only, no throw. The fixtures' tests hold it: with the approval file's row taken out, 18 tests fail; with the walkthrough's row taken out, 3.
- **The wrapper's order** (AC-SR2.5): entry check, `stage_started`, the stage function, the exit check for the claimed outcome, the `paused` row, `stage_ended`. Every ending of a wrapped stage writes `stage_ended`. The Author stage is marked and never wrapped again.
- **After `f804bd4`.** With the real checker, a replay that claims `failed` is held to none of its three exit rules and one that claims `done` is held to all three, and the same for the report. With every claim checked as a claimed `done`, 10 tests fail.
- **The helper runner.** An argument list and no shell, no environment option, one group for each helper, the group ended at the cap and at a stop. The replay runs only a plain file of the run folder, by base name, read with `lstat`. The 600-second cap is held by a test.
- **What is run with which arguments.** Nothing read from a run folder reaches a command line but the base name of `script_path`. The entry rule `replay.entry.sealed` blocks a script that is not the sealed one; with a ledger path that is not there, or an empty ledger, the real checker blocks it.
- **The stop.** A request that names another lock id is ignored. `SIGINT` and `SIGTERM` end the helper and release the lock (scratch run 1 with `SIGTERM`). A stop keeps the next stage from starting.
- **The checkpoint.** The saver follows the package's own in-memory saver, read in `node_modules/@langchain/langgraph-checkpoint/dist/memory.js`. Every text in a file is an id, and the real pause ids (`glance`, `ask-0001` and on, `review`) fit the shape. A checkpoint folder that is a link is not written through (scratch run 10). The engine asks the route before it touches the store. With the checkpoint not written before the next step, 11 tests fail; with a checkpoint that disagrees with the files kept, 2.
- **Tracing.** The four variables are the four `@langchain/core` 1.5.6 reads (`dist/utils/callbacks.js`). The test first shows each one alone attaches the tracer, then that loading the engine switches it off, then counts no outbound call over a start and a resume. With the switch loaded for every engine, the import rule's test and the whole run's fail.
- **`cli.ts` without `run`.** The Author command's path reads as before, and AC-SR8.7's two tests pass.
- **The criteria.** Every live AC-SR is named by at least one test, apart from AC-SR10.4, which `test/packages.test.ts` holds under FF-31.10. Every FF-31.x is named by a test.
- **The tests' strength.** Of 39 on-purpose breaks, 35 made at least one named test fail. Three of the other four are `SRR11`, `SRR12` and `SRR13`. The fourth changed nothing a caller can see: with the first look for a live lock taken out, the exclusive create still refuses.
- **The README's `run` section.** Read sentence by sentence against the code. Four places are wrong or leave something out: the list of Author flags (`SRR6`), "the lock is removed when the command ends, however it ends" (`SRR1`), "after the person has answered in the form, `run resume` goes on" (`SRR5`), and the paragraph on `--wait` (`SRR14`). The rest holds, the sentence "a runner killed while a helper is still running is not covered by a test" among it.

### What was run

All in the session's scratch folder, outside the repository. Each used the built `dist/` of this worktree, hand-written folders and stand-in helpers. Nothing was left running.

1. **A runner ended while a helper runs.** One runner command in a process, through the app's `main`, with the app's helper runner over a stand-in `intake_form.py` whose `provision` writes a line, sleeps and sets the status. A shell script starts a run, writes the approval as the tests' whole run does, starts `run resume`, sends it `SIGHUP`, `SIGKILL` or `SIGTERM`, and resumes again.
2. **Two takers of a stale lock.** `takeLock` from `dist/`, on a hand-written stale lock: one interleaving in one process, then four processes, 40 rounds.
3. **A short rehearsal log.** `stage_contract.py example replayed` in an empty folder, edited to 3 rows of 20, then the real `stage_contract.py check`, the app's route and the real `report_build.py build`, all of which read and write that folder only.
4. **A review pause that was answered.** The tests' `AdoptedRuns` from `dist/test/support/`, on the fixture folder `ios-06-review-open`, for each engine.
5. **The fixture flag under `run`.** As run 1, with the app's own Author stage and gate and a scratch allow list; and the gate's `decide`, called on the folder that left.
6. **A dead form, a stop against a waiting command, and a runs folder that can't be written.** As run 1.
7. **Rows dropped in one process.** As run 1, with a folder at the events file's path for one command.
8. **A test path with no file, and a lock that names process 1.** As run 1.
9. **What a helper sees of the tracing variables.** As run 1, under each engine.
10. **A checkpoint folder that is a link or a file.** As run 1, under the LangGraph engine.
11. **On-purpose breaks.** A copy of `tooling/ldatm-app` and the helpers' folder in the scratch folder. A script makes one change to `src/`, builds, runs the test files that belong to that change, and puts the change back. Unbroken, the copy's 32 stage runner test files pass; the 60 parity tests of `test/runner.test.ts` fail there because of where the copy is, and were left out. The 39 breaks, by what each did: the helper's group not ended; a release that removes any lock; any stop request obeyed; the route without the approval row, and without the walkthrough row; no `resumed` row; a wrapped stage wrapped again; the provision cap ten times longer; the replay following `script_path` as written, always asking for one run, with no ledger, and with one run's cap for a rehearsal; a stop file written with no live runner; the lock not released; a stale lock taken over without a word; the form served again on every resume; the report without its schema check; a step bound of 13; the tracing switch loaded for every engine; `--wait` resuming the same pause again; a stop that lets the next stage start; every claim checked as `done`; the exit check skipped; a start into a folder that is there; `blocked` exiting 3; dropped rows not carried; intake `done` whatever provisioning left; a checkpoint written in place; a helper cap that never fires; a live lock not looked for first; status showing any run's lock; the two interpreters swapped; another ledger path; `SIGTERM` not handled; the Author's flags not tried before the lock; a flag about asking handed to `provision`; checkpoints not written before the next step; a disagreeing checkpoint kept; any folder name taken as a run id.

## Phase 9 — Review fixes (2026-12-20)

**Source:** the unit's one fix session, on its own branch `claude/track-b-fixes-2f335e`, cut from `9be1e56` (the review's commit). It worked from [Phase 8](#phase-8--review-findings-2026-12-20)'s table. There is one fix session (tracks plan, R8), so what is not fixed here is listed for the owner under [What stays the owner's](#what-stays-the-owners). No live run was made: no model, simulator, emulator, Appium server or launcher was started, and no test or script read the subjects workspace or a real run folder. Every helper a test or a scratch script started was a stand-in, apart from `stage_contract.py`, which reads files only. Nothing here is approved on the owner's behalf, and no decision of the owner's reached this session, so none of the owner's seven was touched.

**What changed:** six source files under `tooling/ldatm-app/src/` (`runner/stop.ts`, `runner/lock.ts`, `runner/commands.ts`, `cli.ts`, one word of `gate.ts`, one word of a comment in `runner/advance.ts`), six test files, one new test file, three files under `test/support/` (two of them new), the app's README, and this section. `src/stages/`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `src/adapters/claude-sdk/tools-sdk.ts`, the helpers' folder, `test/support/engine-suite.ts`, both golden files, `package.json` and the lock file have an empty diff. So have the spec, the plan, every ADR, the permission policy, every binding file, the CI workflow, the prototype and `.claude/launch.json`.

**How each fix was done:** a test for the finding's own inputs first, run and seen to fail on the code as the review left it; then the fix; then the test passing. After that each fix was broken on purpose, one change at a time, and its test was seen to fail ([On-purpose breaks](#on-purpose-breaks-of-the-fixes)). For the three weak tests the order was the other way round, as their task is: the test was strengthened, seen to pass, and then seen to fail on the review's own break.

### The gate, before and after

Run with `ANTHROPIC_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN` unset and `CLAUDE_CONFIG_DIR` a fresh temporary folder.

| Check | Before, at `9be1e56` | After |
|---|---|---|
| `npm ci --ignore-scripts` in `tooling/ldatm-app/` | `package.json` and the lock file unchanged | Neither file is in the diff |
| The helpers' selftests | PASS, 16 helpers | PASS, 16 helpers |
| `npm test` | 728 tests: 726 pass, 0 fail, 2 todo | 743 tests: 741 pass, 0 fail, 0 skipped, 0 cancelled, 2 todo |
| `viewer/test_build_viewer.py` | 41 tests, `OK` | 41 tests, `OK` |
| `npm run typecheck` | exit 0 | exit 0 |
| `skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `cas_ap_check.mjs` | 0 findings, 3 info, 0 stale rules, 183 files | 0 findings, the same 3 info, 0 stale rules, 186 files (the three new test files) |
| `cas_guard_check.mjs` | 0 errors, 0 warnings, 183 files | 0 errors, 0 warnings, 186 files |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

The fifteen new tests: seven in `runner-lock.test.ts`, three in `runner-cli.test.ts`, three in the new `runner-hangup.test.ts`, and one each in `runner-stop.test.ts` and `runner-commands.test.ts`. Two tests that were there were strengthened and keep their titles (`SRR12`, `SRR13`). The two `todo` tests are the two of Phase 8: `LL34 AC-LL7.4`, and `SR63 (AC-SR11.3)`, which is finding `SRR8` and the owner's.

### The nineteen findings

| Id | Outcome | The test (file, then title), the decision needed, or the reason |
|---|---|---|
| SRR1 | **Fixed** | `SIGHUP` is the third stop signal (`STOP_SIGNALS` in `src/runner/stop.ts`). `test/runner-stop.test.ts`: "SRR1 (AC-SR7.5; review finding SRR1): a hang-up signal, SIGHUP, does what a stop request does too, so a closed terminal ends the stage that is running and releases the lock". `test/runner-hangup.test.ts`, once for each of `SIGHUP`, `SIGTERM` and `SIGINT`: "SRR1 (AC-SR7.5, AC-SR7.6): a runner process that gets `<signal>` while a helper runs ends the helper, releases the lock and prints a stopped result, for provisioning and for the replay script; the next resume takes over no lock and starts the helper once". The README's stop paragraph names the signal |
| SRR2 | **Fixed**, by another design than the review's, whose own has a gap ([below](#srr2-the-reviews-design-was-not-enough)) | `test/runner-lock.test.ts`, seven tests whose titles start "SRR2". The first: "SRR2 (AC-SR7.1, AC-SR7.2, FF-31.8): two takers that both read the same stale lock do not both take it: the one that replaced it first has it, and the other is refused and leaves that lock in place". The last: "SRR2 (AC-SR7.6, FF-31.8): after a stale lock was taken over, no lock and no file of the takeover is left when the advance ends done, paused or failed, or throws" |
| SRR3 | **The owner's** | Should a resume refuse to go on while a helper that a dead runner started may still be running? |
| SRR4 | **The owner's** | Should the report refuse a replay log that holds fewer runs than the run profile names? |
| SRR5 | **The owner's**; the README sentence is written | When a person has answered the Author's end review, who applies the decision: the Author stage's resume, or a person running `review-status` by hand as today? |
| SRR6 | **Fixed**, narrower than the review's words ([below](#srr6-a-narrow-refusal)) | `test/runner-cli.test.ts`: "SRR6 (AC-SR8.1; review finding SRR6): --fixture-source is refused by run start, and by run resume of a folder the Author's gate would refuse it for, as bad_input before the lock and with nothing written". It asserts the runs folder's listing is unchanged |
| SRR7 | **The owner's**; the README sentence is written | Should a resume serve the intake form again when the form's process is no longer there? |
| SRR8 | **The owner's** | Should AC-SR11.3 name the ending the code gives today, `gate_refused`, in place of `entry_check_failed`? |
| SRR9 | **The owner's** | Should AC-SR9.1 say that dropped rows are counted "within one advance"? |
| SRR10 | **Fixed** | `test/runner-commands.test.ts`: "SRR10 (AC-SR8.1; review finding SRR10): start with a test that names no file ends refused with bad_input before the lock and the preflight: no run folder is made and nothing is written". `test/runner-cli.test.ts`: "SRR10 (AC-SR8.1; review finding SRR10): run start --test with a path that names no file prints refused with bad_input, exits 2 and leaves the runs folder as it was". Both assert the runs folder's listing is unchanged |
| SRR11 | **Fixed** (a test added) | `test/runner-cli.test.ts`: "SRR11 (AC-SR5.10; permission policy, row 6; review finding SRR11): with no helper runner handed in, the composition root builds its own from the app folder's binding: a helper is run by the binding's helper interpreter, from the binding's helpers folder, and the authored script by the binding's script interpreter" |
| SRR12 | **Fixed** (a test strengthened) | `test/runner-checkpoint-files.test.ts`: "SR42 (AC-SR4.4, DR-SR5): a write is whole: it goes to a temporary file in the same folder and is renamed, and what was written is read back". It now makes the rename fail and asserts the old file is whole, that the whole new text was in the temporary file beside its target, and that a file which can't be written to is replaced by a new file |
| SRR13 | **Fixed** (a test strengthened) | `test/runner-wait.test.ts`: "SR55 (AC-SR7.9): a pause that closed and is found open again by the one resume is the caller's: the command ends paused and does not resume it again". Its Author stand-in throws on a third call and the test has the process tests' time limit, so it fails and can't hang |
| SRR14 | **Fixed**, in words only | The README's `--wait` paragraph. Checked by a scratch run ([below](#the-readmes-sentences-and-what-each-was-checked-against)) |
| SRR15 | **The owner's** | Should a helper get a few seconds to end by itself before it is killed? |
| SRR16 | **Left** | The review's reason: it needs a process id to be reused while the lock is still there, the refusal names the process, and the way out is one file to delete |
| SRR17 | **Left** | The review's reason: the row is the record, and it is right |
| SRR18 | **Left** | The review's reason: it is what switching tracing off in the process means |
| SRR19 | **Left** | The review's reason: a result does not say the side, and a checker that can't be run is an infrastructure stop |

Eight fixed, seven the owner's, four left, none parked.

### SRR1: what was shown

- **Red.** With `SIGHUP` in the signal's type and not in the list, `runner-stop` and `runner-hangup` gave 15 pass and 2 fail: the process test's runner was ended by the signal (`actual: 'SIGHUP'`), and the bench test found no `SIGHUP` in `STOP_SIGNALS`. The `SIGTERM` and `SIGINT` process tests passed on the old code. After the fix: 17 pass.
- **The process tests are the composition root's own.** `test/support/own-helpers-child.ts` runs one command through `main` with the helper runner, the process and the signals the root builds itself. `test/support/bound-app.ts` gives it an app folder whose binding names a stand-in for each interpreter. The stand-in writes down how it was started and, when told to, never ends by itself.
- **A closed terminal.** A scratch script destroyed the runner's two output pipes and then sent `SIGHUP`, on the provisioning folder and on the authored one. The runner ended by itself with exit 3, the helper was gone, no lock was left, and the rows were `stage_started` and `stage_ended` with `failed` and `run_stopped`. These were pipes, not a real terminal.
- **One existing assertion's number changed.** In "SR52 (AC-SR7.5): SIGINT and SIGTERM do what a stop request does", `bench.listening()` is now 3 where it was 2. Its message, "one handler for each signal while the advance runs", is as it was: there is one more signal.

### SRR2: the review's design was not enough

The review's fix was: move the stale lock to a name of the taker's own, look at what was moved, and put it back if it was not the stale one. That was built first. It passed its tests and five on-purpose breaks, and then failed a run with real processes.

| What was run | Old code | The review's design | The design that was kept |
|---|---|---|---|
| The two-taker test in `runner-lock.test.ts`, three runs | fails each time: the first taker is told it has the lock, and so is the second | passes | passes |
| The five-taker test | fails each time: 5 holders | passes | passes |
| Four processes on one stale lock, each holding until all have answered | two holders in 26 of 40 rounds | two holders in 1 of 40 rounds | 0 of 100 rounds |
| Eight processes, the same | not run | two holders in 2 of 100 rounds | 0 of 150 rounds |

The gap needs three runners. While a taker holds a moved lock, the lock's name is free, and a runner that comes then makes its lock by the exclusive create. A second taker that read the stale lock earlier moves that live lock away, sees it is not the stale one, and puts it back; in between, the name is free again for a third.

**What was kept.** A taker never moves a lock. It first makes, by an exclusive create, a file named from a hash of the stale lock's text (`runner.lock.<16 hex digits>.stale`); only the holder of that file may remove a lock with that text. The holder reads the lock again, removes it only if it still has the text it read, makes its own lock by an exclusive create, and removes the `.stale` file. A taker that finds the `.stale` file there is refused, unless the process that made it is gone, in which case that file is taken over by the same rule. So the task's check "a taker that moved a lock that was not the stale one puts it back" is met a stronger way: no taker moves or removes a lock it did not read, and a test holds that ("SRR2 (AC-SR7.1): a taker never removes a lock it did not read…").

In no round of either process run was there no holder, and nothing was left in the runs folder afterwards. The line "took over a stale runner lock" is now said only by the taker that got the lock.

The interleaving in the tests is driven from the test: `afterStaleRead` in `runner-lock.test.ts` runs the second taker inside the first one's second read of the lock file, so the order is the same on every run.

### SRR6: a narrow refusal

The review's words were "`run start` and `run resume` refuse `--fixture-source`". An existing test, "SR54 (AC-SR11.2) … whichever loop they name", resumes a fresh adopted folder with `--fixture-source` and expects the run to reach the Author's gate, and its assertion may not change. So the refusal is the gate's own rule, asked before the lock:

- `run start`, and a resume of any folder that has intake next, refuse the flag: the runner's intake rows will put `run-events.jsonl` in the folder before the Author's turn.
- A resume of a folder that has the Author stage next asks the gate's rule about the folder as it is (`staleRunFolder` in `src/gate.ts`, which is now exported; no other change there). A folder that holds an Author file or a `.py` file is refused.
- A resume in the Author's resume mode was refused before, and is.

The review's own input is one of the test's five. With the refusal made wholesale as a break, the `SR54` test fails, which is what holds the narrow form.

### SRR10: the test inputs that had to change

`run start` now refuses a `--test` that is not a file (a missing path, a folder, a link to nothing, a path under a file), by a `stat` that follows links. Three existing tests started with `--test /subjects/tests/sample-flow.md`, which names no file. `test/support/commands-bench.ts` now makes a prose file outside the subjects root (`bench.prose`), and `runner-commands.test.ts`, `runner-wait.test.ts` and `runner-cli.test.ts` start with it. Two expected argument lists name it in place of the old path. No assertion's meaning changed: the helper is still asserted to get the path the command was given.

### On-purpose breaks of the fixes

Seventeen, each one change to `src/`, built, run against the fix's tests, and put back. Every one failed at least one test.

| Fix | The break | What failed |
|---|---|---|
| SRR1 | The real process is not listened to for `SIGHUP` | The `SIGHUP` process test |
| SRR2 | No look at the lock's text before it is removed | 3 tests |
| SRR2 | The `.stale` file is not made exclusively | 1 test |
| SRR2 | The `.stale` file is left behind | 7 tests |
| SRR2 | A dead taker's `.stale` file is never taken over | 1 test |
| SRR2 | The taker's lock is renamed over the name, not made exclusively | 2 tests |
| SRR2 | A refused taker names a holder that is dead | 1 test |
| SRR6 | The flag is taken with intake ahead | The `SRR6` test |
| SRR6 | The gate's rule is not asked with the Author stage next | The `SRR6` test |
| SRR6 | The flag is refused for every run | The `SRR6` test and "SR54 (AC-SR11.2)" |
| SRR10 | A folder is taken as a test | The `SRR10` test of `runner-commands` |
| SRR10 | A link to nothing is taken | The same |
| SRR13 | The review's M16: the same pause is resumed again | The strengthened test, in normal time, with `runner_error` where it had hung |
| SRR11 | The review's M37: the two interpreters swapped | The `SRR11` test, and the three process tests of `runner-hangup` |
| SRR11 | The helpers looked for in the folder above | The `SRR11` test |
| SRR12 | The review's M31: the checkpoint written in place | The strengthened test |
| SRR12 | The temporary file copied over the target, not renamed | The strengthened test |

Five more breaks were run against the first lock design before it was dropped.

### The README's sentences, and what each was checked against

| For | What the README now says | Checked against |
|---|---|---|
| SRR1 | The stop paragraph names `SIGHUP` and says what sends it. The lock paragraph says the lock is removed however the command ends, unless the runner is killed outright | The tests of `SRR1`, and the closed-pipe scratch run |
| SRR2 | Of several commands that find the same stale lock, one takes it | The tests of `SRR2` |
| SRR6 | Where `--fixture-source` is taken and where it is refused; that `--loop scripted`, `--script` and `--replay` need it | The `SRR6` test; `src/cli.ts`, where each of the three is refused without it |
| SRR10 | `run start` refuses a `--test` that names no file | The `SRR10` tests |
| SRR14 | `run stop` does not end a command that waits under `--wait`: it answers `not_running` and writes nothing. `SIGINT`, `SIGTERM` or `SIGHUP` ends it at once, with no result line and no lock left | A scratch run with a stand-in, once for each signal: a `run resume --wait 30` on a folder paused at the form held no lock, `run stop` printed `{"stop":"not_running"}` and wrote no file, the command was still there, and the signal ended it with nothing on standard output and no lock |
| SRR5 | A review pause is not closed by the runner. `run status` says `answered: true` and every resume ends `paused`, until `review-status` is run by hand; when that has sealed the run, `run resume` goes on to replay. Writing `authored` by hand does not do it | See item 7 of [the unconfirmed items](#what-was-learned-on-the-seven-unconfirmed-items) |
| SRR7 | A form whose server is gone is served again after `server-state.json` is deleted | A scratch run on the fixture folder `ios-02-form-served`, whose state file names no live form: two resumes ended `paused` with the old address and started no helper; with the file deleted, the next resume started `intake_form.py start`. By reading, the helper's `start` removes that file itself before it serves |

### What was found that the review did not list

1. **The review's design for `SRR2` leaves a gap with three runners** (above), measured at 1 round in 40 and 2 in 100.
2. **A runner killed in the few milliseconds of taking a lock leaves a small file in the runs folder:** its own `runner.lock.<lock id>.tmp`, or a `.stale` file. A `.stale` file of a dead process is taken over by the next taker (a test holds it). A `.tmp` file is never read and never removed. Neither is a lock, and neither keeps a run from starting.
3. **A command that waits under `--wait` and is ended by a signal prints no result line.** Between two advances it listens for no signal, so the signal ends the process at once. AC-SR8.4 says each command prints one line. The run is left paused and whole. It is the same kind of gap as unconfirmed item 1, and it is the owner's to weigh.
4. **`--fixture-source` under `run` can still be refused by the Author's gate after the lock** for the gate's other reasons (its allow list, the intake's fields), by reading `src/gate.ts`. `SRR6`'s fix asks only the rule the finding named, the one the runner itself breaks.
5. **Break M37 now fails four tests in two files**, since the process tests of `SRR1` use the root's own helper runner too.

### What was learned on the seven unconfirmed items

1. **A runner's own error with no stage prints no JSON line.** Not looked at. Still unconfirmed. Item 3 of the list above is a second case with no line.
2. **`preflight` makes the run folder before it could refuse anything, and does not check `--test`.** Read again in `intake_form.py`, `cmd_preflight`: the folder is made before anything the command could refuse, and `--test` is taken as given. The helper was not run. `SRR10` closes the `--test` half at the runner. The other half is open: a `start` the helper refuses for another reason still leaves a folder.
3. **`SRR1` and `SRR3` for the replay script.** `SRR1` is now shown for the replay script, with a stand-in, for all three signals (the second case of each process test, on the folder `ios-08-authored`). `SRR3`, a runner killed outright, was not run and is the owner's.
4. **A short rehearsal log with three passes in a row.** Not looked at; `SRR4` is the owner's.
5. **A killed replay script leaves its device session open.** Not run; no device was used.
6. **A read between the form's two writes.** Not looked at.
7. **After `review-status` is run by hand, `run resume` goes on to replay.** Shown as far as files and stand-ins can show it. On a copy of the fixture folder `ios-06-review-open`: `run status` says the Author stage is next with an open review; with a `review-decision.json` written, it says `answered: true` and still the Author stage; with `author-meta.json` set to `authored` by hand, it says replay is next and no pause, and `run resume` starts `flow.py` under the script interpreter. The real `stage_contract.py check replay entry`, which reads only, blocks that hand-edited folder with `replay.entry.sealed`, with a real ledger too, and passes the helpers' own sealed example. So the status alone is not enough, and the README says so. `review-status` itself was not run. By reading `author_observe_act.py`, an approval seals the folder, adds the ledger line and then writes `authored`.

### What stays the owner's

1. **`SRR3`.** Should a resume refuse to go on while a helper that a dead runner started may still be running?
2. **`SRR4`.** Should the report refuse a replay log that holds fewer runs than the run profile names?
3. **`SRR5`.** When a person has answered the Author's end review, who applies the decision?
4. **`SRR7`.** Should a resume serve the intake form again when the form's process is no longer there?
5. **`SRR8`.** Should AC-SR11.3 name `gate_refused`, the ending the code gives today? Its `todo` test waits on the answer.
6. **`SRR9`.** Should AC-SR9.1 say that dropped rows are counted within one advance?
7. **`SRR15`.** Should a helper get a few seconds to end by itself before it is killed?
8. **New here.** Should a command that waits under `--wait` print a result line when a signal ends it between two advances?

The review's advice stands: `SRR3`, `SRR4` and `SRR5` are worth deciding before a first live run more than before a pull request.

## Phase 10 — The owner's sitting on the open review items (2026-12-21)

**Source:** one sitting with the owner on 2026-12-21, held by a session on its own branch `claude/track-b-sitting-f560e4`, cut from `cdd7af2` ([Phase 9](#phase-9--review-fixes-2026-12-20)'s commit). The session built nothing: it changed no code, test, fixture, spec, ADR, permission policy or other owner's file, made no live run, and started no model, simulator, emulator, Appium server or launcher. Before the sitting it reread Phase 8, Phase 9, the fix session's hand-over, the spec's lines and the code each item names. Each question went to the owner on screen in two calls of four, the three items the review named for before a first live run (`SRR3`, `SRR4`, `SRR5`) first, with the recommended answer first and a trade-off (benefit, cost, verdict) for each choice. Where a choice changes signed text, the question's preview showed the old and the new text word for word. The owner answered all eight; none is open.

**The accepted text is not applied here.** It is recorded below, word for word as the owner accepted it, for the fix session to apply to the letter. No other sentence of the spec or the permission policy changes.

### The eight answers

| Item | The question as put | The owner's answer, word for word | What follows |
|---|---|---|---|
| SRR3 | When the runner is killed outright (SIGKILL, an out-of-memory kill, Force Quit) while a helper runs, the helper keeps running in its own process group, and the next `run resume` takes the stale lock and starts the same helper again beside it. Should a resume refuse to go on while a helper started by a dead runner is still running? | "Refuse while it runs (Recommended)" | Fix task `SR72`, with the accepted text for DR-SR6, AC-SR7.2 and a new AC-SR7.10 |
| SRR4 | A rehearsal whose replay was stopped, capped or killed after 3 of 20 runs still gets a verdict that does not say 17 are missing. Should the report refuse a replay log with fewer runs than the run profile asks for? | "Refuse at report entry (Recommended)" | Fix task `SR70`, with the accepted text for DR-SR3 |
| SRR5 | After a person answers the Author's end review, the runner can't go on: only the Author helper's `review-status` applies the decision, and the runner may not run it. Who should apply the decision? | "The runner runs review-status (Recommended)" | Fix task `SR71`, with the accepted text for the permission policy and a new AC-SR5.13. `drive.ts` is not touched |
| SRR15 | A stopped or capped helper is killed at once (SIGKILL to its group). The replay script has no SIGTERM handler and never quits its session, so a grace period alone would close nothing today; Appium ends an idle session after its new-command timeout. Should a helper get a few seconds to end by itself before it is killed? | "Keep; revisit after live run (Recommended)" | **Kept as built.** To be looked at again after the first live run, if a session left open there blocks the next replay. No task now |
| SRR7 | A form whose process is gone is never served again: `server-state.json` outlives it, and every resume ends paused with the dead address. AC-SR5.5 already says the form is served when there is no `intake.json`. Should a resume serve the form again when its process is gone? | "Serve it again (Recommended)" | Fix task `SR73`. Code only: no spec text changes |
| SRR8 | AC-SR11.3 says an Android run ends `entry_check_failed`; the code ends it `gate_refused`, because the Author's gate refuses first, and the criterion's test is a `todo` with no body. Should AC-SR11.3 name `gate_refused`? | "Name gate_refused (Recommended)" | Fix task `SR75`, with the accepted text for AC-SR11.3 |
| SRR9 | The dropped-rows count is kept in memory for one advance only, so an advance in a new process writes `dropped_rows: 0` after a whole advance dropped its rows. Should AC-SR9.1 say "within one advance"? | "Say 'within one advance' (Recommended)" | Fix task `SR76`, with the accepted text for AC-SR9.1. No code changes |
| New, from Phase 9 | A command waiting under `--wait` that a signal ends between two advances prints no result line, where AC-SR8.4 says each command prints one. Should the waiting command print a result line when a signal ends it? | "Print a paused line (Recommended)" | Fix task `SR74`. Code only: no spec text changes |

Seven fix tasks, one item kept as built, none open, none a unit of its own.

### The accepted text

**For `SR70` (SRR4): the spec, under "DR-SR3 The three stages' rules, as applied".**

The first sentence. Old:

> The table's rules for intake, replay and report become `applied: true`, with these six changes to the first cut. Resolve's three rules stay `applied: false`, as they are today.

New:

> The table's rules for intake, replay and report become `applied: true`, with these seven changes to the first cut. Resolve's three rules stay `applied: false`, as they are today.

A new last row of the table:

```
| `report.entry.replay_ended` | Its check is `replay_complete`: every row has a result, and the log holds as many rows as the run profile names | A replay that was stopped, passed its cap or was killed leaves a short log, and a verdict over it would not say that runs are missing |
```

The sentence under the table. Old:

> The ten checks these rules name and the checker doesn't have yet (resolve's `run_id_is_intakes` is the eleventh, and is not written): `file_absent`, `file_present`, `approved_by_person`, `provision_ready`, `author_state_is_authored`, `author_state_is_failed`, `rows_for_profile`, `rows_have_outcome`, `failures_have_cause`, `log_unchanged`.

New:

> The eleven checks these rules name and the checker doesn't have yet (resolve's `run_id_is_intakes` is the twelfth, and is not written): `file_absent`, `file_present`, `approved_by_person`, `provision_ready`, `author_state_is_authored`, `author_state_is_failed`, `rows_for_profile`, `rows_have_outcome`, `failures_have_cause`, `log_unchanged`, `replay_complete`.

**For `SR71` (SRR5): the permission policy and the spec.**

The permission policy, the summary paragraph under its heading. Old:

> It runs five helper commands and no other.

New:

> It runs six helper commands and no other.

The permission policy, row 6. Old:

```
| 6 | Running helper commands | allow, five commands | A closed list in code: `preflight`, `start` and `provision` of the intake helper, the replay script, the report builder with its schema check. Argument lists, never a shell (AC-SR5.10). `provision` is given no flag about asking; the resolve helper is not on the list | No other program is started by the runner's own code | The helpers inherit the runner's environment, as they inherit the Author command's today |
```

New:

```
| 6 | Running helper commands | allow, six commands | A closed list in code: `preflight`, `start` and `provision` of the intake helper, `review-status` of the Author's helper, the replay script, the report builder with its schema check. Argument lists, never a shell (AC-SR5.10). `provision` is given no flag about asking; the resolve helper is not on the list | No other program is started by the runner's own code | The helpers inherit the runner's environment, as they inherit the Author command's today |
```

The spec, a new criterion after AC-SR5.12:

> - **AC-SR5.13** WHEN the route names the Author stage in mode `resume` and the Author's status is `awaiting_review`, the runner shall run the Author helper's `review-status` command with the ledger the binding names, and route the folder again by what it left, before it calls the Author stage.

**For `SR72` (SRR3): the spec.**

DR-SR6, the second bullet. Old:

> - Stale when no process has that pid. A stale lock is replaced, whole.

New, two bullets in its place:

> - Stale when no process has that pid and no process is left in the helper's group that `runner-helper.json` names for the same lock id. A stale lock is replaced, whole.
> - `runner-helper.json`, beside the lock: `{ "schema": 1, "lock_id": "<the lock's>", "pgid": <n>, "since": "<time>" }`. Written whole when a helper is started, removed when it has ended.

AC-SR7.2. Old:

> - **AC-SR7.2** IF the runner lock names a process that is no longer there, THEN the runner shall take the lock over and say so on its error stream.

New:

> - **AC-SR7.2** IF the runner lock names a process that is no longer there and no helper it started is still running, THEN the runner shall take the lock over and say so on its error stream.

A new criterion after AC-SR7.9:

> - **AC-SR7.10** IF the runner lock names a process that is no longer there and a helper it started is still running, THEN `start` and `resume` shall end `refused` with `lock_held`, before any check or stage, and name the helper's process group on the error stream.

**For `SR75` (SRR8): the spec, AC-SR11.3.** Old:

> - **AC-SR11.3** WHEN the intake names a platform the table's `device_adapters` lacks, the Author stage's entry check shall block as it does today, and the runner shall end `failed` with `entry_check_failed`.

New:

> - **AC-SR11.3** WHEN the intake names a platform the table's `device_adapters` lacks, the Author stage's gate shall refuse it as it does today, and the runner shall end `failed` with `gate_refused`.

**For `SR76` (SRR9): the spec, AC-SR9.1.** Old:

> - **AC-SR9.1** IF the events file can't be written, THEN the run shall end the same way, and the dropped rows shall be counted in the next row that is written.

New:

> - **AC-SR9.1** IF the events file can't be written, THEN the run shall end the same way, and the dropped rows shall be counted in the next row that the same advance writes. Rows dropped by an advance that writes no row after them are not counted.

### The fix tasks, in the order to do them

The first three are the ones to do before the owner's first live run through the runner. Each task applies its accepted text first, as its own step, and writes a test for the finding's own inputs that is seen to fail on the code as Phase 9 left it before the fix. Paths are under `tooling/ldatm-app/` unless they start with `tooling/` or `docs/`. Sizes are this session's estimate from reading, not a measure.

| Id | Task | Depends | Size | Criteria | Pass when |
|---|---|---|---|---|---|
| SR70 | SRR4. Apply the accepted DR-SR3 text. In `tooling/ldatm-skills-bundle/_ldatm/schemas/stage-contract.json`, `report.entry.replay_ended` asks the new check `replay_complete` in place of `rows_have_outcome`; the rule keeps its `any_of` group. `stage_contract.py` gains the check (every row has a result, and as many rows as `PROFILE_RUNS` names for the intake's `run_profile`) and a selftest case. The README's `run` section says that a short replay log ends the run `entry_check_failed` at the report, and that deleting `replay-log.jsonl` lets the next `run resume` replay again | — | S | DR-SR3, DR-SR1's note on a log cut short | Phase 8's scratch run 3 as a test: a rehearsal log of 3 whole rows of 20, through the route and the real checker, ends `failed`, stage `report`, `entry_check_failed`, naming `report.entry.replay_ended`, and no verdict is written. A whole log of 20 and a `single` log of 1 still pass the report's entry, and a failed Author stage with no log still does (the `any_of` group). The helpers' selftests pass |
| SR71 | SRR5. Apply the accepted permission-policy and AC-SR5.13 text. Before the Author stage is called on a route of row 6 whose Author status is `awaiting_review`, the runner runs `author_observe_act.py review-status --run-dir <dir> --ledger <the binding's>` through its helper runner, as an argument list, and routes again. `src/stages/drive.ts` and the Author's own policy keep an empty diff. The policy probe's closed list gains the one command. The README's sentence that a review pause is closed by running `review-status` by hand is replaced | — | M | AC-SR5.13, policy row 6, AC-SR5.10 | Phase 8's scratch run 4 as a test, for each engine: `ios-06-review-open` with an approving `review-decision.json` and a stand-in `review-status` that seals the folder goes on to replay in one `run resume`; a rejecting one goes on to the report; with no decision the resume ends `paused`, kind `review`, and `review-status` was asked once. No other program is started (the policy probe) |
| SR72 | SRR3. Apply the accepted DR-SR6, AC-SR7.2 and AC-SR7.10 text. The helper runner writes `runner-helper.json` beside the lock, whole, when it starts a helper, naming the group (the helper's pid, which leads its group), and removes it when the helper has ended. Taking a lock reads a stale lock as held while that file names the same lock id and a process is left in the group (`kill(-pgid, 0)`), and the refusal names the group. The README's lock paragraph says so | — | M | DR-SR6, AC-SR7.2, AC-SR7.10, AC-SR7.6 | Phase 8's scratch run 1 with `SIGKILL` as a process test in `test/runner-hangup.test.ts`: the second `run resume` ends `refused`, `lock_held`, names the group, and starts no second helper; once the helper has ended, the next resume takes the lock over and runs it once. No `runner-helper.json` is left when an advance ends done, paused, failed or throws. The SRR2 lock tests still pass |
| SR73 | SRR7. In `src/runner/stages/intake.ts`, a `server-state.json` whose `pid` names no live process (signal 0 only) is taken as no form served, and the helper's `start` is run again; a live form is left alone, as wave 3's choice 11 says. The README's sentence on deleting `server-state.json` by hand goes | — | S | AC-SR5.5 | Phase 8's scratch run 6 as a test, on `ios-02-form-served`: with a state file naming a dead process, `run resume` runs `intake_form.py start` once and ends `paused` with the new address; with one naming a live process, it runs nothing, as before **Done 2026-12-21** ([Phase 12](#phase-12--the-last-four-fix-tasks-of-the-sitting-sr73-sr74-sr75-sr76-2026-12-21)): `runner-dead-form.test.ts`, its two `SR73` tests; `runner-stages.test.ts`, the `SR73` test |
| SR74 | The new item. In `src/runner/commands.ts`, a command waiting under `--wait` listens for `SIGINT`, `SIGTERM` and `SIGHUP` between two advances and, when one comes, prints the `paused` result it holds and exits 5, holding no lock. The README's `--wait` paragraph says so in place of "prints no result" | — | S | AC-SR8.4, AC-SR7.9 | A process test: `run resume --wait 30` on a folder paused at the form, then each of the three signals: one JSON line, ending `paused`, exit 5, no lock, the run still paused **Done 2026-12-21** ([Phase 12](#phase-12--the-last-four-fix-tasks-of-the-sitting-sr73-sr74-sr75-sr76-2026-12-21)): `runner-wait-signal.test.ts`, one `SR74` test for each signal; `runner-wait.test.ts`, the `SR74` test |
| SR75 | SRR8. Apply the accepted AC-SR11.3 text. The `todo` test `SR63 (AC-SR11.3)` in `test/runner-adopted.test.ts` gets a body, and its title and the comment above it name `gate_refused` | — | XS | AC-SR11.3 | The test asserts exit 2, `failed`, stage `author`, reason `gate_refused`, and no helper run, on the Android fixture folder. `npm test` shows one `todo` (`LL34 AC-LL7.4`), not two **Done 2026-12-21** ([Phase 12](#phase-12--the-last-four-fix-tasks-of-the-sitting-sr73-sr74-sr75-sr76-2026-12-21)): `runner-adopted.test.ts`, "SR63 (AC-SR11.3): an Android run whose next stage is the Author ends failed at the Author stage with gate_refused, and no helper runs" |
| SR76 | SRR9. Apply the accepted AC-SR9.1 text. The comment at `src/runner/with-contract.ts` that cites AC-SR9.1 is checked against the new words; no code changes | — | XS | AC-SR9.1 | The spec reads as accepted; the test that holds the count within one advance still passes **Done 2026-12-21** ([Phase 12](#phase-12--the-last-four-fix-tasks-of-the-sitting-sr73-sr74-sr75-sr76-2026-12-21)): `runner-rows.test.ts`, "SR24 (AC-SR9.1): an events file that can't be written changes no outcome, and the dropped rows are counted in the next end row that is written", passes unchanged |

**Kept as built:** `SRR15`. The owner chose to look at it again after the first live run. What was found while preparing the question, for that later look: the replay script installs no `SIGTERM` handler and calls no `quit()` on its session (no helper under `tooling/ldatm-skills-bundle/` but `intake_form.py` does), so a grace period in `src/exec.ts` alone would close no session; a stop that closes the session needs the replay runtime to change too, which is the helpers' file and not this unit's.

**Not changed by this sitting:** `SRR16` to `SRR19` stay as Phase 9 left them. The rest of the spec, ADR 0031 and the permission policy are as they were. Nothing is pushed.

## Phase 11 — The first three fix tasks of the sitting: SR70, SR71, SR72 (2026-12-21)

**Source:** one fix session on its own branch `claude/track-b-sr70-72-f2b40b`, cut from `2fbb663` ([Phase 10](#phase-10--the-owners-sitting-on-the-open-review-items-2026-12-21)'s commit). It built the three tasks Phase 10 names for before the owner's first live run through the runner, in Phase 10's order, and touched none of `SR73` to `SR76`. No live run was made: no model, simulator, emulator, Appium server or launcher was started, and no test or script read the subjects workspace or a real run folder. Every helper a test started was a stand-in, apart from `stage_contract.py`, which reads files only. Nothing is pushed.

**How each task was done:** its accepted text first, to the letter, as its own step. Then a test for the finding's own inputs, run and seen to fail on the code as it stood. Then the fix, and the test passing. Then each fix broken on purpose, one change at a time, and a test seen to fail.

**Commits:** `9fb4645` (SR70), `1a6516f` (one test of an earlier wave that SR70 changed, [below](#sr70-a-chaos-red-case-now-ends-at-the-report)), `6f0982a` (SR71), `ecd6d33` (SR72), and this section's.

### The gate, before and after

Run with `ANTHROPIC_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN` unset and `CLAUDE_CONFIG_DIR` a fresh temporary folder, the commands of Phase 9.

| Check | Before, at `2fbb663` | After, at `ecd6d33` |
|---|---|---|
| `npm ci --ignore-scripts` in `tooling/ldatm-app/` | `package.json` and the lock file unchanged | Neither file is in the diff |
| The helpers' selftests | PASS, 16 helpers | PASS, 16 helpers |
| `npm test` | 743 tests: 741 pass, 0 fail, 0 skipped, 0 cancelled, 2 todo | 759 tests: 757 pass, 0 fail, 0 skipped, 0 cancelled, 2 todo |
| `viewer/test_build_viewer.py` | 41 tests, `OK` | 41 tests, `OK` |
| `npm run typecheck` | exit 0 | exit 0 |
| `skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `cas_ap_check.mjs` | 0 findings, 3 info, 0 stale rules, 186 files | 0 findings, the same 3 info, 0 stale rules, 188 files (the two new test files) |
| `cas_guard_check.mjs` | 0 errors, 0 warnings, 186 files | 0 errors, 0 warnings, 188 files |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

The sixteen new tests: three in the new `runner-short-log.test.ts`, six in the new `runner-review.test.ts`, one in `runner-policy-probe.test.ts`, one in `runner-hangup.test.ts` and five in `runner-lock.test.ts`. The two `todo` tests are Phase 8's two: `LL34 AC-LL7.4`, and `SR63 (AC-SR11.3)`, which is `SR75`'s.

### The three tasks

| Task | Outcome | What changed | The tests that hold it (file, then title) |
|---|---|---|---|
| SR70 (SRR4) | **Done.** Meets its pass criterion | The spec's DR-SR3: the seventh change, its new table row, and "eleven checks". `report.entry.replay_ended` in `stage-contract.json` asks `replay_complete`, in its `any_of` group. `stage_contract.py` gains `_replay_complete` (every row has a result, and the row count is `PROFILE_RUNS[run_profile]`), its check case, and a seventh selftest block. The README: a paragraph on a replay log cut short, and a row of the table of tests | `runner-short-log.test.ts`: "SR70 (DR-SR3; review finding SRR4): a rehearsal log of 3 whole rows of 20 ends failed at the report's entry with entry_check_failed, naming report.entry.replay_ended, and no verdict is written"; "SR70 (DR-SR3): a whole rehearsal log of 20 and a single log of 1 still pass the report's entry, and the report is built"; "SR70 (DR-SR3, the any_of group): a run whose Author stage failed, with no replay log, still passes the report's entry". `stage_contract.py selftest`: `replay_complete`'s check case, and logs of 3, 19, 20 and 21 rows of a rehearsal and a single row with no result at the report's entry |
| SR71 (SRR5) | **Done.** Meets its pass criterion | The permission policy's summary sentence and row 6, and the spec's AC-SR5.13, as accepted. `src/runner/commands.ts`: under the lock and before the engine, when the route names the Author stage in mode `resume` and `author-meta.json` says `awaiting_review`, the runner runs `author_observe_act.py review-status --run-dir <dir> --ledger <subjects-root>/ledger/authored.jsonl` through its own helper runner as an argument list; the engine then routes the folder by what the helper left. `HELPER_CAPS_MS.reviewStatus` is 120 seconds. One comment of `src/cli.ts` says six commands. `src/stages/drive.ts` and the Author's own policy have an empty diff. The README's run-it-by-hand sentence is replaced | `runner-review.test.ts`, for each engine: "SR71 (AC-SR5.13; review finding SRR5): with no decision a resume asks review-status once and ends paused at the review; once the person approves, one resume applies it and goes on to replay and report"; "SR71 (AC-SR5.13): a rejecting decision is applied by one resume, which goes on to the report". Once: "SR71 (AC-SR5.13): review-status is asked only for a run awaiting review …" and "SR71 (AC-SR5.13, AC-SR5.1): a review-status that can't be started or passes its cap ends the run failed at the Author stage with helper_unavailable …". `runner-policy-probe.test.ts`: "SR71 (policy row 6, AC-SR5.13): every helper call a run makes is one of the six commands of the closed list, review-status among them, for both engines; and the runner's own code names no other helper" |
| SR72 (SRR3) | **Done.** Meets its pass criterion | The spec's DR-SR6 (the second bullet becomes two), AC-SR7.2 and the new AC-SR7.10, as accepted. `src/runner/lock.ts`: `runner-helper.json` (`RUNNER_HELPER_FILE`), `readHelper`, `helperMarks`, `groupAlive` on the runner's process (`kill(-pgid, 0)`), and `takeLock` reading a stale lock as held while that file names its lock id and the group has a process; a takeover removes the dead runner's helper file. `src/runner/advance.ts` tells the marks which lock it holds and lets go in its `finally`, and names the group in the refusal and on the error stream. `src/exec.ts` says the spawned helper's id (`onSpawn`); `src/adapters/helper-exec/runner.ts` marks it (`onGroup`) and unmarks it once the helper has ended; `src/cli.ts` wires the two. The README's lock and stop paragraphs | `runner-hangup.test.ts`: "SR72 (DR-SR6, AC-SR7.10; review finding SRR3): a runner killed outright while a helper runs leaves the helper running; the next resume ends refused with lock_held, names the helper's group and starts no second helper; once the helper has ended, the next resume takes the lock over and runs it once", and the three `SRR1` signal tests now also assert no helper file is left. `runner-lock.test.ts`, five tests whose titles start "SR72": the file while a helper runs and its removal; no file left when an advance ends done, paused or failed, or throws; the refusal while the group runs, then the takeover once it has ended; a file that names another lock id, can't be read or names a group with no process does not hold the lock; a live runner's lock is refused as before. The SRR2 lock tests pass unchanged |

### Red first

| Task | The test, on the code as it stood | What it showed |
|---|---|---|
| SR70 | The short-log test | `run resume` on a rehearsal log of 3 rows of 20 ended `done`, exit 0, with a verdict: Phase 8's scratch run 3. The whole-log and the failed-Author tests passed before and after, as the criterion asks. The selftest's seventh block, added before the check: 4 failures (19 and 21 rows taken, and the rule naming no `replay_complete`; 3 rows was the fourth) |
| SR71 | The review tests | Both engines: the resume with no decision never asked `review-status`, and the rejected review ended `paused`, kind `review`, exit 5, as in Phase 8's scratch run 4 |
| SR72 | The SIGKILL process test | It failed first at the helper file, which was not there. A scratch copy of the compiled test without the helper-file lines then showed the finding itself: the second resume took the stale lock over and went on (`failed`, not `refused`), as in Phase 8's scratch run 1 with `SIGKILL` |

### On-purpose breaks

Eighteen, each one change, built, run against the task's tests, and put back. Seventeen failed at least one test; the eighteenth was caught once a test was added for it.

| Task | The break | What failed |
|---|---|---|
| SR70 | The table's rule back to `rows_have_outcome` | The short-log test; the selftest stops with an error (no rule names `replay_complete`) |
| SR70 | `replay_complete` without the row count | The short-log test; 5 selftest failures |
| SR70 | `replay_complete` without the results | 2 selftest failures (the app tests' rows all have results) |
| SR70 | The rule out of its `any_of` group | The whole-log and the failed-Author tests; 5 selftest failures |
| SR71 | The review never closed | Both engines' review tests, the fault test, the policy probe's closed list (`review-status` never seen) |
| SR71 | No `--ledger` handed on | Both engines' first review test, the policy probe |
| SR71 | The Author's status not asked | The test that an ask and a fresh Author stage are not asked |
| SR71 | A helper fault taken as a pending review | The fault test |
| SR71 | The review closed for `start` only, not for `resume` or `--wait` | Both engines' review tests, the fault test, the policy probe |
| SR71 | Another subcommand (`review-open`) | Both engines' review tests, the fault test, the policy probe |
| SR72 | A dead runner's lock taken over whatever its helper | The SIGKILL process test; the lock test of the refusal |
| SR72 | The group's leader asked, not the group (`kill(pgid, 0)`) | The SIGKILL process test, at its step where the leader is gone and its child is left in the group |
| SR72 | The helper file never removed | The three `SRR1` signal tests, the SIGKILL test, two lock tests |
| SR72 | A takeover leaves the dead runner's helper file | The lock test of the refusal and the takeover |
| SR72 | The advance never says which lock it holds | The SIGKILL test; the lock test of the file while a helper runs |
| SR72 | The refusal not said on the error stream | The SIGKILL test; the lock test of the refusal |
| SR72 | Any helper file holds the lock, whatever lock id it names | The lock test of the files that do not hold it |
| SR72 | The file written in place, not to a temporary file renamed over it | Nothing at first. The lock test of the file while a helper runs now watches the renames, and fails on it |

### What was found that the task list did not say

1. **SR70 changed the ending of a chaos red case.** "SR61 red (AC-SR7.7, spec §3.3 S4)" in `test/runner-chaos.test.ts` drives a test double that trusts its checkpoint, and so replays twice. Its two rows in a `single` run's log are now refused at the report's entry, so the run ends `failed` at the report with `entry_check_failed`, exit 2, and builds no verdict, where the test asserted `done` and exit 0 ("a fault a person would not see"). Its subject, the device driven twice, is asserted as before. The assertion was changed, in its own commit (`1a6516f`), and the comment says why. A doubled replay is now seen at the report; it is still not prevented.
2. **The policy probe had no closed list of helper commands.** `SR71`'s criterion says the probe's list "gains" `review-status`; `runner-policy-probe.test.ts` had three cases and none of them listed row 6's commands. So the list was written here, with six commands (the report builder and its schema check as one, as row 6 counts them). It is checked two ways: every runner call of a whole run and of an approved review, under both engines, is on the list and every command of the list is seen; and the `.py` names in the runner's own source are exactly the list's helpers. The accepted text is unchanged.
3. **What `review-status` does when it can't help.** AC-SR5.13 says nothing of a fault. Built: a helper that can't be started or passes its cap ends the run `failed` at the Author stage with `helper_unavailable` (exit 4), and one the stop ends is `run_stopped`, as `preflight` under `start` ends today. A helper that refuses (a non-zero exit, such as `ledger_missing`) leaves the review open: its words go to the error stream, cut short, and the Author stage is called as before and ends at the review.
4. **The runner writes no row for `review-status`.** The run's rows show the Author stage's pause, then the replay's or the report's segment. The helper's own call record (`helper-calls.jsonl`) is the helper's business; the stand-in writes none.
5. **Where the helper file is not written.** A helper started with no lock held, which only a test does, is not marked. A helper file that can't be written is said on the error stream and the helper runs unmarked: the mark guards a resume after a crash, and a stage is not failed for it.
6. **The runner never signals the group.** AC-SR7.10's refusal names it; a person ends it. Permission policy row 13 stands: signal 0 only, to the group as to a process.
7. **Two stand-in processes of an earlier session were left on this machine,** `node -e setInterval(…)` children with no parent, started on 2026-12-20, before this session. They were taken for this session's and ended with `kill -9` before their start time was read. They were idle stand-ins of a test, not a device, a server or a person's program. This session's own tests left none: after each run of the process tests, none was there.

### What stays

`SR73` to `SR76` are as Phase 10 left them, for a later session. `SRR15` is kept as built, to be looked at after the first live run. Nothing is pushed, no pull request is open, and nothing is merged.

## Phase 12 — The last four fix tasks of the sitting: SR73, SR74, SR75, SR76 (2026-12-21)

**Source:** the same fix session and branch as [Phase 11](#phase-11--the-first-three-fix-tasks-of-the-sitting-sr70-sr71-sr72-2026-12-21), asked by the session that drives the sitting to build the rest of Phase 10's tasks after `SR70` to `SR72`, on the owner's words "Start the fix session". The four were built in Phase 10's order, on top of `13d4d5a`. No live run was made: no model, simulator, emulator, Appium server or launcher was started, and no test or script read the subjects workspace or a real run folder. Every helper a test started was a stand-in, apart from `stage_contract.py`, which reads files only. Nothing is pushed.

**How each task was done:** as in Phase 11. The accepted text of `SR75` and `SR76` to the letter; `SR73` and `SR74` change code only. A test for the task's own inputs, seen to fail on the code as it stood wherever the row names one; the fix; then each fix broken on purpose, one change at a time.

**Commit:** one, this section's, holding all four tasks and this record.

### The gate, before and after

Run as in Phase 11: `ANTHROPIC_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN` unset, `CLAUDE_CONFIG_DIR` a fresh temporary folder.

| Check | Before, at `13d4d5a` (Phase 11's after) | After, at this commit |
|---|---|---|
| `npm ci --ignore-scripts` in `tooling/ldatm-app/` | `package.json` and the lock file unchanged | Neither file is in the diff |
| The helpers' selftests | PASS, 16 helpers | PASS, 16 helpers |
| `npm test` | 759 tests: 757 pass, 0 fail, 0 skipped, 0 cancelled, 2 todo | 766 tests: 765 pass, 0 fail, 0 skipped, 0 cancelled, 1 todo |
| `viewer/test_build_viewer.py` | 41 tests, `OK` | 41 tests, `OK` |
| `npm run typecheck` | exit 0 | exit 0 |
| `skill_sync.py check` | 12 families, 0 drifted, 0 shadow | The same |
| `cas_ap_check.mjs` | 0 findings, 3 info, 0 stale rules, 188 files | 0 findings, the same 3 info, 0 stale rules, 190 files (the two new test files) |
| `cas_guard_check.mjs` | 0 errors, 0 warnings, 188 files | 0 errors, 0 warnings, 190 files |
| `okf_lint.py` | 2 bundles, 0 warnings, 0 failures | The same |

The new tests: two in the new `runner-dead-form.test.ts`, one in `runner-stages.test.ts`, three in the new `runner-wait-signal.test.ts` (one for each signal), one in `runner-wait.test.ts`, and `SR63 (AC-SR11.3)` in `runner-adopted.test.ts`, which was a `todo` and now has a body. The one `todo` left is `LL34 AC-LL7.4`.

### The four tasks

| Task | Outcome | What changed | The tests that hold it (file, then title) |
|---|---|---|---|
| SR73 (SRR7) | **Done.** Meets its pass criterion | `src/runner/stages/intake.ts`: with no `intake.json`, a `server-state.json` whose `pid` names no live process is taken as no form served, and the helper's `start` is run again; a live form, and a state file that names no process id, are left alone. The stage is handed `alive` (signal 0 only), which `src/cli.ts` gives from the runner's own process, as the lock has it. The README's sentence on deleting `server-state.json` by hand is gone; a paragraph says a dead form is served again | `runner-dead-form.test.ts`: "SR73 (AC-SR5.5; review finding SRR7): a state file whose process is gone is no form served: run resume runs intake_form.py start once and ends paused with the new form's address"; "SR73 (AC-SR5.5, AC-SR3.2): a state file whose process is live is a form served: run resume runs nothing and ends paused with its address, as before". `runner-stages.test.ts`: "SR73 (AC-SR5.5; review finding SRR7): a form whose process is gone is served again by start; a live one, or a state file that names no process, is left alone" |
| SR74 | **Done.** Meets its pass criterion | `src/runner/commands.ts`: between two advances, the `--wait` loop listens for `SIGINT`, `SIGTERM` and `SIGHUP` through the runner's stop watch; one of them ends the wait with the `paused` result it holds, which the command prints and exits 5 on, and the handlers are taken away before the next advance and at the end. The README's `--wait` paragraph says so in place of "prints no result" | `runner-wait-signal.test.ts`, for each of the three signals: "SR74 (AC-SR8.4, AC-SR7.9): a command waiting under --wait that gets &lt;signal&gt; prints the paused result it holds, one JSON line, and exits 5, holding no lock; the run is still paused". `runner-wait.test.ts`: "SR74 (AC-SR8.4): a signal between two status reads ends the wait at once with the paused result it holds: no further sleep, no advance, no lock, and the wait listens no more" |
| SR75 (SRR8) | **Done.** Meets its pass criterion | The spec's AC-SR11.3, as accepted. The `todo` test gets a body, and its title and the comment above it name `gate_refused`. No code changed. The README's sentence that an Android ending differs from the spec is replaced by one that says the ending | `runner-adopted.test.ts`: "SR63 (AC-SR11.3): an Android run whose next stage is the Author ends failed at the Author stage with gate_refused, and no helper runs", for both engines, on `android-05-intake-ready`: exit 2, `failed`, stage `author`, reason `gate_refused`, no helper of the runner's or the Author's, no file changed and no row written |
| SR76 (SRR9) | **Done.** Meets its pass criterion | The spec's AC-SR9.1, as accepted. The comment in `src/runner/with-contract.ts` that cites it was read against the new words and agrees: the count lives in `contracting`, which is built once for each advance. One sentence was added to it saying so. No code changed | `runner-rows.test.ts`: "SR24 (AC-SR9.1): an events file that can't be written changes no outcome, and the dropped rows are counted in the next end row that is written", unchanged and passing; `runner-chaos-checkpoint.test.ts`'s `SR62 (AC-SR9.1)` tests pass too |

### Red first

| Task | The test, on the code as it stood | What it showed |
|---|---|---|
| SR73 | The dead-form test | `run resume` on `ios-02-form-served` whose state file names a process that has ended: exit 5, `paused`, with the old address and no helper run, as in Phase 8's scratch run 6. The live-form test passed before and after, as the criterion asks |
| SR74 | The three process tests | Each signal ended the waiting command at once: the process was ended by the signal, with no exit code and no JSON line |
| SR75 | The `todo`'s body | The body asserting the old wording's ending (`entry_check_failed`, naming `author.entry.platform_supported`) fails on the code; the body asserting the accepted wording's passes. The code was already as the new text says |
| SR76 | None named | The row names a test that already passes; it passed before and after |

### On-purpose breaks

Eleven, each one change, built, run against the task's tests, and put back. Ten failed at least one test; the eleventh showed a line that did nothing, and the line was taken out of the code.

| Task | The break | What failed |
|---|---|---|
| SR73 | No liveness check: a state file is always a form served | The dead-form test, the stages test |
| SR73 | A dead form taken as live, and a live one as dead | Both dead-form tests, the stages test, and an earlier test of a served form |
| SR73 | A state file that names no process id served again | The stages test |
| SR73 | The composition root hands a stand-in that says every form is live | The dead-form test |
| SR73 | An approved intake's form asked about and served again | The stages test |
| SR74 | No handlers between two advances | The three process tests and the in-process test |
| SR74 | The handlers never taken away | The in-process test |
| SR74 | A signal ends the waiting command with no result (`process.exit(130)`) | The three process tests and the in-process test |
| SR74 | Only `SIGINT` listened for | The `SIGTERM` and `SIGHUP` process tests and the in-process test |
| SR74 | The second check of a signal, after each sleep, taken out | Nothing: the next status read breaks on the signal anyway. The line was redundant and was taken out of the code |
| SR75 | The Author's gate lets an Android intake through, whether provisioned or not, and whatever its platform | The `SR63 (AC-SR11.3)` test |

A twelfth break, aimed at the composition root's own `gate_refused` (the refusal of the Author flags for the folder's mode), caught nothing and is not counted: that line is not on this run's path. The run's `gate_refused` comes from the Author's gate in `src/stages/drive.ts`.

### What was found that the task list did not say

1. **The intake stage had no way to ask whether a process is there.** `IntakeStageInput` gains `alive`, required, so every place that builds the stage says which it gives: the composition root gives the runner's own (signal 0 only, as the lock's, policy row 13); the chaos tests' advance child gives the real one too; the in-process tests take the fixtures' forms as live, and the commands bench answers from its made-up set of live ids, which holds 4242.
2. **The stand-in `start` in a process of its own now names a live process.** It wrote the made-up id 4242, which a real signal 0 finds gone, so every later resume in the whole-run and chaos tests served the form again: the two `SR61` chaos cases killed after the intake ended paused failed on it. `serves()` takes the id, and the stand-in in a child process names its parent, the test's own process, which outlives it as the form's server would.
3. **One test of an earlier wave changed.** "SR53 (AC-SR3.2): a resume with the form unanswered runs no helper and ends paused again, with the form's address read from the helper's own state file", in `runner-commands.test.ts`, wrote a state file naming process 1 to show that an address not on this machine is not shown. The bench's made-up process set does not hold 1, so the form was served again and the stand-in's own address shown. The file now names 4242, the bench's live id; the assertion is unchanged.
4. **A state file with no process id is left alone,** as before: the stage can't say the form is gone. The real helper's `start` writes the id. An approved intake's form is never asked about.
5. **What a signal to a waiting command leaves.** One line on the error stream names the signal. The sleep that was running may keep the process up to one poll, a second, after the result is printed. While an advance runs, its own stop watch has the signals, as before; in the moment between the wait's handlers being taken away and the advance's watch starting, a signal still ends the process with no result, as it did everywhere before this task.
6. **On the Android fixture the gate refuses for provisioning first.** `android-05-intake-ready`'s provision status is `deferred_android`, so the gate's refusal is `provision.status is not ready`, before it reads the platform. Both are the gate's, and the ending is the one the accepted AC-SR11.3 names. The on-purpose break had to let both through.
7. **Two tests of earlier waves still cite AC-SR11.3 for the Author's entry check.** `runner-contract.test.ts` ("SR21 (DR-SR3, AC-SR11.3): …") and `runner-fixtures.test.ts` ("SR14 (AC-SR11.3; ADR 0029): …") assert that the table's entry rule `author.entry.platform_supported` blocks an Android intake. That still holds, but the criterion's new words speak of the gate. No task names them, so their titles and comments are as they were.
8. **The README.** The list headed "One pause the runner does not close by itself", which held only the dead form, became a paragraph saying the form is served again. The sentence that an Android ending differs from the spec became one that says the ending. The table of tests has a row for the dead form, and the `--wait` row names the signal test.

### What stays

All seven fix tasks of Phase 10 are built. `SRR15` is kept as built, to be looked at after the first live run, and `SRR16` to `SRR19` stay as Phase 9 left them. Nothing is pushed, no pull request is open, and nothing is merged.
