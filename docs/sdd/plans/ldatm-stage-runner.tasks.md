---
type: plan
title: 'Tasks: unit B — the stage runner, in six waves'
description: >-
  DRAFT, not accepted. Atomic tasks for the plan ldatm-stage-runner, shaped
  for an unattended build: one wave per session, at most eight tasks a wave,
  a gate task at the end of each, and every check runnable with no API key
  and no device, seen failing first. Owner gates first. Then six waves:
  routing, the contract for four stages, the stage functions, the engine and
  its checkpoint, the commands with a whole run over processes, and the chaos
  fixtures with the close. After the last wave the unit gets one code review
  session and then one fix session. Includes the Stage-4 analyze record with
  the baseline gates and their counts.
tags: [sdd, plan, tasks, mobile-test-automation, ldatm, stage-runner, langgraph, ports-and-adapters]
---

# Tasks: unit B — the stage runner, in six waves

**Status:** **DRAFT — not accepted.** Agent-drafted on 2026-12-20 from [the plan](ldatm-stage-runner.plan.md) and [the spec](../specs/ldatm-stage-runner.spec.md), both drafts. No task has been started. The owner's answers are collected on [the approval sheet](ldatm-stage-runner.approval-sheet.md).

**How to read a row.** `Depends` names the tasks that must be done first. `Lane` is `S` for a task that must run alone and `P` for one that can run beside another `P` task of the same wave. `Pass/fail` is the check, and "Red first" is what is seen failing before the code is written.

## Hard limits

- **No live run.** No task calls a network address, reads a key, or starts a model, a simulator, an emulator, Appium or the launcher. Every helper in a test is a stand-in, apart from `stage_contract.py` and `stage_tally.py`, which read files only.
- **No provider and no model is named** in any file a task writes.
- **Packages:** `package.json` and the lock file have an empty diff at every gate of waves 1 to 3. They change in `SR40` only, and only to the text the owner accepted (sheet D1).
- **The driver and the Author stage don't change.** `src/stages/drive.ts`, `author.ts` and `dispatcher.ts` have an empty diff at every gate. A task that seems to need a change there stops and is parked.
- **What the eval binding names by file:** `src/tools.ts`, `src/plan-schema.ts`, `prompts/*`, `adapters/claude-sdk/tools-sdk.ts` and the skills' own text have an empty diff at every gate. The helpers' folder changes by `SR11`, `SR20`, `SR21` and `SR32` only.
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
| AC-SR1.1 to 1.8 | Yes | A table test over hand-written folders; a source rule for "reads files only" |
| AC-SR2.1 to 2.9 | Yes | A recording checker and a recording stage function: calls and rows in order |
| AC-SR3.1 to 3.8 | Yes | Counting stand-ins across a pause; the resume value read from the checkpoint files |
| AC-SR4.1 to 4.8 | Yes | Files read back after writes; a deleted folder; a size and key rule |
| AC-SR5.1 to 5.12 | Yes | A recording helper runner: argument lists, order, caps; a word rule over the stage files |
| AC-SR6.1 to 6.5 | Yes | Skill-path-shaped folders; a file listing before and after |
| AC-SR7.1 to 7.9 | Yes | Two processes; a stop file; a signal; the child-process harness; a fake clock for `--wait` |
| AC-SR8.1 to 8.7 | Yes | The JSON line and the exit code of each command; the existing command tests unchanged |
| AC-SR9.1 to 9.6 | Yes | The golden file; an unwritable events file; the viewer's and the tally's own tests on a runner-made file |
| AC-SR10.1 to 10.6 | Yes | Source rules; a handler list; a counted `fetch` |
| AC-SR11.1 to 11.3 | Yes | A word rule; an Android fixture folder |

**One criterion is measurable only in part.** AC-SR2.6 ("before the runner's process ends") is checked for every ending the runner handles. A process killed outright leaves a start row without an end row, and the chaos fixtures show what the next advance does about it (DR-SR7, point 1).

## Owner gates (no code)

| Gate | Needs | Blocks |
|---|---|---|
| G1 | H1: unit B is built now | Everything |
| G2 | S1 to S3: spec, plan, tasks accepted | Everything |
| G3 | S4, A1 to A6: ADR 0031 accepted, the note on ADR 0021, the amendments by reference | Wave 1 |
| G4 | H2, P1 to P3, D1: the engine choice, the packages, the `package.json` text | Wave 4 |
| G5 | C1: the eval version the helpers' change starts | Wave 2 |
| G6 | S5: the permission policy approved | Wave 5 |

---

## Wave 1 — re-grounding, the lists, the ports, routing

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR10 | Re-ground (tracks plan, R9). Run the baseline gates and record the counts. Read what track A, step 2 left in `cli.ts`, `limits.ts` and the contract table. Check each helper command of the plan's §3 against the helper's own `--help`. Write what differs into the wave's hand-over | G1 to G3 | S | | The counts are recorded; every difference is listed or "none" |
| SR11 | Six reason codes in `src/wire/reasons.ts` and in `schemas/stage-contract.json`, with their exit codes (DR-SR4) | SR10 | S | AC-SR5.1, 5.2, 7.3 | Red first: the parity test (FF-29.5) fails with one list changed. Then both lists equal; `exitCodeFor` gives 4, 4 and 3 |
| SR12 | Pause kinds `approval` and `walkthrough` in `src/ports/stage.ts` and `src/wire/events.ts` | SR10 | P | AC-SR3.7 | Red first: a test that writes a `paused` row of kind `approval` doesn't compile. Then it does, and the events schema test still passes with schema 1 |
| SR13 | The four port files, types only: `checkpoint.ts`, `helper-runner.ts`, `engine.ts`, `run-commands.ts` | SR12 | P | AC-SR8.4 | The typecheck passes; the files import only ports and wire |
| SR14 | Fixture run folders under `test/support/fixtures/runs/`: one for each row of DR-SR1, for iOS and for Android, in the shape the helpers' schemas give; three in the shape the skill path leaves | SR10 | P | AC-SR1.4, 6.2 | `schema_check.py` accepts each fixture's intake, meta and verdict files |
| SR15 | `src/runner/route.ts`: `routeOf`, `nextStage`, and the table test, each folder routed twice | SR13, SR14 | S | AC-SR1.1 to 1.6, 1.8 | Red first: the table test fails on an empty function. Then every row passes; a source rule finds no `child_process`, no write and no `Date` in the file |
| SR16 | `openPause(runDir)` in the same file, and the agreement test with `stage_tally.py`'s `furthest_stage` | SR15 | S | AC-SR1.7, 3.1 | Red first on one folder. Then each fixture's open pause is as DR-SR2 says, and both functions agree on every folder |
| SR19 | **Gate.** The baseline `test_gate` and `check_gate`, the typecheck, the docs lint | All | S | | All green, counts recorded; the hard limits' empty diffs hold |

## Wave 2 — the contract for four stages

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR20 | The eleven check functions in `stage_contract.py` (DR-SR3), each with a passing and a failing selftest case | G5, SR19 | S | AC-SR2.1, 2.3 | Red first: the selftest fails on a rule that names a missing check. Then the selftest passes with 22 more cases |
| SR21 | The table: four stages' rules applied, with the six changes of DR-SR3: the mode, the claimed-outcome filter, the Android pass, the rule group, the fresh-folder check | SR20 | S | AC-SR2.1, 2.3, 11.3 | Red first: a paused intake fixture is refused at exit. Then every fixture of `SR14` gets the answer its row expects, both platforms |
| SR22 | `src/stages/contract.ts`: the stage's name becomes a parameter | SR19 | P | AC-SR2.9 | Red first: a test asks for a `replay` check and gets the Author's. Then the argument list names the stage; the Author's tests pass unchanged |
| SR23 | `src/runner/with-contract.ts`: the wrapper and the marker | SR22 | S | AC-SR2.1 to 2.8 | Red first: a blocked entry still calls the stage function. Then a recording checker and stage function show the order of AC-SR2.5, and each failure path ends as its criterion says |
| SR24 | The wrapper's rows through the events writer: a writer for the stage, the order number carried on, the zero usage, the `resumed` row's three names | SR23 | S | AC-SR3.4, 3.5, 6.4, 9.1 to 9.4 | Red first: a second stage's rows restart the order number. Then a file with another writer's rows gets the next number; an unwritable file changes no outcome and the drops are counted |
| SR25 | Record in the wave's hand-over that the helpers' folder changed, so the owner starts the eval version of sheet C1. No binding file is edited | SR21 | P | | The note is there; `git diff` shows no binding file |
| SR29 | **Gate.** As `SR19`, plus the helpers' selftests | All | S | | All green, counts recorded |

## Wave 3 — the helper runner and the four stage functions

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR30 | `src/adapters/helper-exec/runner.ts` over `src/exec.ts`, and `test/support/stand-in-helpers.ts` | SR29 | S | AC-SR5.1, 5.10 | Red first: a helper past its cap is still running after the test. Then its process group is gone, the fault says `timeout`, and no call goes through a shell |
| SR31 | `src/runner/stages/intake.ts` | SR30 | P | AC-SR5.2, 5.5, 5.6 | Red first on "no intake.json serves the form". Then the three folder states give `start`, `provision` and done, and a failed provision gives `provision_failed` |
| SR32 | `intake_form.py provision --no-ask`, with one selftest case, and the intake stage passing it | SR31 | S | AC-SR3.8 | Red first: with the policy `ask`, the stand-in for provision is called without the flag. Then the flag is passed, and the helper's selftest shows it records the failure and exits 2 without serving a page |
| SR33 | `src/runner/stages/resolve.ts` | SR30 | P | AC-SR5.7 | Red first. Then: no trace file, `paused` with `walkthrough`; trace file, `done`; no helper is called |
| SR34 | `src/runner/stages/replay.ts` | SR30 | P | AC-SR5.3, 5.8, 5.12 | Red first: a meta whose `script_path` is `../x.py` is run. Then only a base name inside the run folder is run; the argument list has the script, 1 or 20 runs by profile, and the ledger path; a non-zero exit reports what the files show |
| SR35 | `src/runner/stages/report.ts` | SR30 | P | AC-SR5.9 | Red first. Then the builder and the schema check run in that order, once each |
| SR36 | `test/runner-stages.test.ts`: each stage function called directly, wrapped, on both platforms' fixtures; the word rule over `src/runner/` | SR31 to SR35 | S | AC-SR5.4, 5.11, 11.1 | FF-31.2's first half passes. The word rule finds no platform, provider or model name |
| SR39 | **Gate.** As `SR29` | All | S | | All green, counts recorded |

## Wave 4 — the packages, the checkpoint, the engine

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR40 | `package.json` and the lock file to the accepted text; `RUNTIME_PACKAGES`; the list and count in `test/packages.test.ts` | G4, SR39 | S | AC-SR10.4 | Red first: FF-28.6 fails with the list at two. Then it passes at five; `npm ci --ignore-scripts` installs 22 more packages than before and no install script runs |
| SR41 | `src/adapters/langgraph/tracing-off.ts`, imported first by the engine, and `test/runner-tracing.test.ts` | SR40 | P | AC-SR10.1, 10.2 | Red first: with `LANGSMITH_TRACING=true` the handler list has a tracer. Then it is empty, and a counted `fetch`, `http.request` and socket connect show 0 |
| SR42 | `src/adapters/checkpoint-file/files.ts` | SR39 | P | AC-SR4.1, 4.2, 4.4, 4.5, 4.7 | Red first: a value with a `prose` key is written. Then it is refused; a cut file reads as absent; a temporary file left behind changes no read; `discard` leaves a sibling file alone |
| SR43 | `src/adapters/langgraph/saver.ts`: `BaseCheckpointSaver` over `CheckpointFiles`, typed | SR40, SR42 | S | AC-SR4.6 | Red first: the typecheck fails on an empty class. Then `getTuple`, `list`, `put`, `putWrites` and `deleteThread` pass a put-then-get test and a pending-writes test |
| SR44 | `graph.ts` and `engine.ts`: stage nodes that ask the route first, the one wait node, edges that call the route, the step bound | SR43 | S | AC-SR3.3, 3.6, 7.8, 10.6 | Red first: a two-pause fixture run calls a stage twice. Then each stage runs once per segment; a thirteenth step ends `runner_error`; no node has a retry policy (FF-31.9) |
| SR45 | The resume: compare the waiting interrupt with the open pause, resume by id or discard | SR44 | S | AC-SR3.1, 4.3, 4.8 | Red first: a stale checkpoint resumes the wrong pause. Then it is discarded and the files route; a resume naming another pause ends `pause_mismatch` |
| SR46 | The import rules in `test/import-rules.test.ts`, and `test/runner-checkpoint.test.ts` over a run with two pauses | SR45 | P | AC-SR10.3, 10.5, 4.6 | FF-31.1 and FF-31.4 pass; each fails on its made-up bad example |
| SR49 | **Gate.** As `SR29`, plus the two `cas` checkers | All | S | | All green, counts recorded; the lock file's package count is stated |

## Wave 5 — the advance, the lock, the stop, the commands

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR50 | `src/runner/advance.ts`: lock, route, wrapped stages, engine, result | G6, SR49 | S | AC-SR2.8, 6.1, 6.3 | Red first: an unwrapped stage function is accepted. Then it is refused; a blocked folder ends `blocked` and the folder's listing is unchanged |
| SR51 | `src/runner/lock.ts` and `test/runner-lock.test.ts` | SR50 | P | AC-SR7.1, 7.2, 7.6 | Red first: two advances run at once. Then the second ends `lock_held`; a lock with a dead process id is taken over; no lock is left after done, paused, failed or a throw |
| SR52 | `src/runner/stop.ts`, the signals, and `run_stopped` | SR50 | P | AC-SR7.3 to 7.5 | Red first: a stop file is ignored. Then a slow stand-in is aborted, its end row says `run_stopped`, no further stage runs; a stop naming another lock id does nothing |
| SR53 | `src/runner/commands.ts`: `RunCommands`, with `status` | SR51, SR52 | S | AC-SR8.1 to 8.3, 8.6 | Red first on `status`. Then a status call leaves the folder's listing and times unchanged; `stop` with no runner writes nothing |
| SR54 | `src/cli.ts` and `src/args.ts`: the first argument `run` and its four subcommands | SR53 | S | AC-SR8.4, 8.5, 8.7, 11.2 | Red first: `run status` is an unknown flag. Then each command prints one JSON line with the exit code of DR-AP2; every existing command test passes unchanged |
| SR55 | `--wait` | SR54 | P | AC-SR7.9 | Red first. Then with a fake clock: a pause that closes is resumed once; a pause that doesn't ends `paused` at the cap |
| SR56 | `test/runner-e2e.test.ts`: one whole run on stand-ins and the scripted Author loop, over separate processes, with two pauses; the counting stand-in; the golden file | SR54 | S | AC-SR3.2, 9.5, FF-31.5 | Red first: the golden file differs. Then the rows match, every device effect is counted once, and a resume with nothing answered changes no count |
| SR59 | **Gate.** As `SR49` | All | S | | All green, counts recorded |

## Wave 6 — chaos, adopted runs, the readers, the close

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| SR60 | `test/support/runner-child.ts`: runs an advance in a child process with a stage or a checkpoint store that ends the process at a named point. The hook is in the test's own composition, not in `src/` | SR59 | S | AC-SR7.7 | A source rule finds no test hook under `src/`; the harness ends a child at point 1 and reports its exit |
| SR61 | The chaos fixtures at DR-SR7's five points, after each stage where the point applies | SR60 | S | AC-SR7.7, 2.6 | Red first, with the node's route check removed in a test double: replay's device effect is counted twice. Then every case counts each device effect once |
| SR62 | The checkpoint deleted, damaged and stale at each pause; the events file unwritable for a whole run | SR60 | P | AC-SR4.2, 4.3, 4.8, 9.1 | FF-31.6 passes; the unwritable run ends as the writable one does |
| SR63 | Adopted runs: the three skill-path folders of `SR14` resumed to their ends; a run started by the runner, taken on by the Author command, and resumed by the runner | SR60 | P | AC-SR6.1 to 6.5 | Each ends as its fixture expects; no file but the events file and the checkpoint folder is new |
| SR64 | The viewer's and the tally's tests on the runner-made events file of `SR56` | SR56 | P | AC-SR9.6 | One new case in each Python test passes with no change to `build_viewer.py` or `stage_tally.py` |
| SR65 | The policy's offline probe: a test that the card's tool list is the loop's own, that the Author stage isn't started without the approval file, and that the runner's own code holds no SDK option | SR56 | P | AC-SR11.2 | Each of the three fails on its bad example and passes on the code |
| SR66 | The close: the app's README section for `run`, the unit's hand-over for the review session, what was parked | All above | S | | The hand-over names every parked task or "none"; the docs lint passes |
| SR69 | **Gate.** The full `test_gate`, `check_gate`, the typecheck, both `cas` checkers, the docs lint | All | S | | All green, counts recorded against the baseline below |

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
| Eleven named checks are missing | `stage_contract.py` | Yes. The checker has 12 functions; none of the eleven |
| `RUNTIME_PACKAGES` is two names | `src/wire/limits.ts:13` | Yes |
| The app has a helper spawn to reuse | `src/exec.ts` | Yes, 31 lines, `defaultExecFile` |
| `appium_python` comes from the binding | `src/binding.ts`, `.ldatm/binding.toml` | Yes. Its value is a command with one argument, so it is split as the Author's tools split it |
| `intake_form.py` has `preflight`, `start`, `provision` | Its argument parser | Yes. `provision` has `--skip-boot` and no flag about asking (`SR32`) |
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

### Findings

| Level | Finding | Where it goes |
|---|---|---|
| CRITICAL | None | |
| HIGH | The probe shows the checkpoint adds no durability. The owner decided on LangGraph before that was known | Sheet H2, with the plain loop as the other answer |
| HIGH | Applying four stages' rules changes the helpers' folder, which the eval binding names, so an eval version starts | Sheet C1; gate G5 |
| MEDIUM | `provision` waits on a person when the intake's policy says `ask`. One helper flag is needed | `SR32`; sheet C1 |
| MEDIUM | A stop during the Author stage writes `runner_error` | CQ-SR6; deferred in the spec's §12 |
| MEDIUM | The first-cut rules had six faults found by reading (DR-SR3). Real folders may show more | `SR14`, `SR21` |
| LOW | The helper time caps of the plan's §3 are proposals | `SR10` |
| LOW | The skill path takes no lock | The spec's §11; ungoverned, and said so |
