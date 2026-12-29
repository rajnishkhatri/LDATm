---
type: plan
title: 'Tasks: one replay row, a row for every run, and a fault table that checks both'
description: >-
  Task list for the ldatm-replay-row-and-fault-table plan. TASKS-OK 2026-12-25. Twenty tasks in seven waves, each with one pass/fail
  check mapped to the spec's criteria, and the Stage-4 record.
tags: [sdd, tasks, mobile-test-automation, ldatm, replay, report, fault-injection]
---

# Tasks: one replay row, a row for every run, and a fault table that checks both

**Status:** **TASKS-OK, 2026-12-25, by the owner.** Asked "Do you approve the plan and the task list?", the owner answered "Approve both". Law: [the spec](../specs/ldatm-replay-row-and-fault-table.spec.md). Plan: [the plan](ldatm-replay-row-and-fault-table.plan.md).

**Rules for every task.** Red first: write the check, see it fail, paste the failure, then make it pass. No simulator, model or API key. Python helpers use the standard library only. Commit on the branch only when the owner asks. `[P]` marks a task that may run beside the others of its wave.

**Paths.** `_ldatm/` is `tooling/ldatm-skills-bundle/_ldatm/`. `checks/` is `tooling/ldatm-replay-checks/`.

**What approving this list also approves:** one more command in the test gate (`.sdd/binding.toml`) and in CI (RR60).

## Wave 0: baseline

| Id | Task | Depends | Criteria | Pass/fail |
|---|---|---|---|---|
| RR00 | Cut a branch from `origin/main`. Run both gates | — | AC-RR0.1, AC-RR0.2 | Both exit 0. The hash of `replay_runtime.py` is noted |

## Wave 1: the table, red

| Id | Task | Depends | Criteria | Pass/fail |
|---|---|---|---|---|
| RR10 | `checks/device.py`: made-up screens, its own clock, a gesture count per step, stand-ins for the driver and `urllib3` errors. The alert screen marks the rows under it not visible; a second one keeps them visible | RR00 | AC-RR6.5, AC-RR6.6, AC-RR6.8 | A healthy run of a stamped script reaches the last screen with one gesture per step |
| RR11 | `checks/fault_table.py`: the cases for four shapes and every line of the spec's §3, expected values typed by hand, through the real `main` and `build_verdict` | RR10 | AC-RR6.1, AC-RR6.2 | **Run against today's helpers it is red**, and shows at least: a pass reported FAIL, a cause counted as `app`, and a run with no row. The line count at this first result is recorded, and is under 400 |

## Wave 2: the row and its readers

| Id | Task | Depends | Criteria | Pass/fail |
|---|---|---|---|---|
| RR20 | `_ldatm/replay_row.py`: `ROW_KEYS`, `replay_row`, `step_record`, `read_row`, `OLD_ROW_KEYS`, with a selftest listed in `run_selftests.py` | RR11 | AC-RR3.1, AC-RR3.2, AC-RR3.5, AC-RR4.2, AC-RR4.3, AC-RR4.4 | An unknown key is refused; a new row has all 20 keys. `read_row` handles: old cause, no cause, login definitions, an old pass with an empty gap list, and one with none (stays FAIL) |
| RR21 | `_ldatm/author_stamp.py`: copy the writer half into the template. Every row goes through it, a refusal included. Login records and test records are split; each step record has its name and time; both signals, the completion claim and the clocks are written. Move the pinned script hash | RR20 | AC-RR3.1, AC-RR3.3, AC-RR3.5, AC-RR1.5 | A stamped script's rows hold exactly the 20 keys in all four shapes. No row holds a typed text or a credential planted in the case. `lint` accepts the script |
| RR22 `[P]` | `_ldatm/report_build.py`: read through `read_row`; honour "no in-progress query declared" | RR21 | AC-RR4.1, AC-RR4.5 | The healthy cases of the table read PASS in all four shapes; a failed row's own cause is the one counted |
| RR23 `[P]` | `_ldatm/stage_contract.py` and `_ldatm/stage_tally.py`: the cause check reads through `read_row` | RR20 | AC-RR4.2 | Old and new failed rows both satisfy the check; a cause outside the seven still fails it |
| RR24 `[P]` | `console/project.py`: list `setup_steps` records, then `steps`; read `cause_class`, else `cause`; skip login definitions of old rows | RR20 | AC-RR4.6 | A new row with login steps shows every step and the failed one's cause; the existing console tests stay green |

## Wave 3: the guard and the causes

| Id | Task | Depends | Criteria | Pass/fail |
|---|---|---|---|---|
| RR30 | The guard in `main`, and `state` in `replay_once`: finished steps, `error`, `where`. Saving the failure page has its own guard | RR21 | AC-RR1.1, AC-RR1.2, AC-RR1.3, AC-RR1.4, AC-RR1.6, AC-RR0.4 | With `--runs 3` and an error in run 1, the log holds 3 rows. A mid-flow error keeps the steps before it. An error while saving the page changes nothing else. A keyboard interrupt still ends the script. No gesture is repeated |
| RR31 | `fault_cause` in `replay_row.py`, and the narrowed dead-session rule in the template | RR30 | AC-RR2.1, AC-RR2.2, AC-RR2.3 | Each error kind gets its cause from the spec's §3. An unclear error causes one page read and no gesture. A missing file is never `session_crash` |
| RR32 | `error_alert` and `settle_outcome`; a failed server check recorded as evidence | RR31 | AC-RR2.4, AC-RR2.5, AC-RR2.6 | Both alert screens give `fail` and `app`, with the same number of device calls as without the alert. A dead tap on the last step gives `test`. An alert without a listed phrase doesn't count. A stopped database gives `infra` |

## Wave 4: the table green, the samples and the doubles

| Id | Task | Depends | Criteria | Pass/fail |
|---|---|---|---|---|
| RR40 | Finish the table: outcomes reached and not reached, marked known gaps, the five put-back defects, and the check on keys no script writes | RR22, RR23, RR32 | AC-RR6.3, AC-RR6.4, AC-RR6.7, AC-RR3.4 | Every case is green. Each put-back defect turns it red. Renaming a key in a copy turns the key check red. Device and table together are at most 400 lines |
| RR41 | `_ldatm/schemas/replay-rows.sample.json`, written by the table's own command, and the drift check | RR40 | AC-RR5.1, AC-RR5.2 | It holds one row each for `pass`, the five causes and a refusal. A changed value in a copy turns the check red |
| RR42 | Replace invented rows by sample rows: `stand-in-helpers.ts`, the five app fixture logs, and the selftests of the report, the stage contract and the tally. Old rows are named as old | RR41 | AC-RR5.3 | A search finds no hand-written new-style row. The app's suite and the helpers' selftests are green |

## Wave 5: the skills

| Id | Task | Depends | Criteria | Pass/fail |
|---|---|---|---|---|
| RR50 `[P]` | `ldatm-replay/SKILL.md`: the outcomes that can occur, the keys and the causes. Remove the timings no script writes. `skill_sync fix` | RR40 | AC-RR7.1 | The skill's key list equals `ROW_KEYS`, checked by the table's command. `skill_sync check` exits 0 |
| RR51 `[P]` | One line each in `sdd-spec` and `sdd-implement`. `skill_sync fix` | RR00 | AC-RR7.2 | Both lines are in all three copies. `skill_sync check` exits 0 |

## Wave 6: gates and proof

| Id | Task | Depends | Criteria | Pass/fail |
|---|---|---|---|---|
| RR60 | Add `python3 -B tooling/ldatm-replay-checks/fault_table.py` to the test gate and to CI. Run both gates | RR42, RR50, RR51, RR24 | AC-RR0.1, AC-RR0.2, AC-RR6.8 | Both exit 0. The runtime's hash equals RR00's. The table has touched no network, Docker, reset script or run folder |
| RR61 `[P]` | Compare verdicts over copies of all 41 recorded logs, before and after | RR60 | AC-RR4.7, AC-RR0.3 | Exactly the five named runs change, as the spec says. No file in the runs folder has changed |
| RR62 `[P]` | Run `fault_cause` once against the real pinned Appium client and a loopback server that drops, hangs and refuses. Build the eval reading page's step table from a new row | RR60 | AC-RR2.2, AC-RR8.4 | All three give `session_crash`. The page shows each step's name and time, with no `eval-*` file changed |
| RR63 | Close: the log entry, and this list's record. Prepare one pull request. After the merge, draft the eval version's entry for the owner to name and confirm | RR61, RR62 | AC-RR8.1, AC-RR8.2, AC-RR8.3 | One pull request holds every change. The failure list, sets, notes and eval binding are unchanged. The push, the pull request and the merge each wait for the owner |

## Stage-4 record

Read-only check of the spec, plan, tasks and code, 2026-12-25, at `61f71b4`. No critical finding.

| Check | Result |
|---|---|
| Coverage | All 45 criteria are named by at least one task, and no task names a criterion the spec lacks (checked by script) |
| Grounding | Every existing file the plan names exists. The new ones, `replay_row.py`, the sample file and `checks/`, do not exist yet |
| Order | Every task depends only on earlier ones |
| Other branches | None unmerged changes the stamp, the report, the stage contract, the tally, the replay skill, `project.py` or the stand-in helpers |
| New packages, services, stages | None |
| Runtime's phrases | `_gap_cause` answers `app` for a listed phrase and `test` for any other text, so the phrases need no copy (run) |

| Baseline | Result |
|---|---|
| `check_gate` | Exit 0: 12 families, 0 drifted |
| Helpers' selftests | Exit 0: 16 helpers |
| The app's tests | Exit 0: 766 tests, 765 passed, 0 failed, 1 marked to do |
| The viewer's tests | Exit 0: 41 tests |
| The console's tests | Exit 0: 250 Python tests and 173 page tests |

**Changed while checking:** RR22 now waits for RR21, since its check needs rows from the new script; AC-RR0.2 gained a task; the plan's rollback note was wrong and is corrected.

**One departure from the spec's order.** The spec's §8 starts with the readers; this list starts with the table (the plan's §5 says why).
