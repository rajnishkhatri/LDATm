---
type: plan
title: 'Plan: one replay row, a row for every run, and a fault table that checks both'
description: >-
  Architecture and file-level plan for the SPEC-OK spec
  ldatm-replay-row-and-fault-table. PLAN-OK 2026-12-25. One
  new helper module holds the row; the stamped script carries its writer half
  and the readers import its reader half. A small simulated device and a fault
  table sit outside the skills bundle. No ADR, package, service or model.
tags: [sdd, plan, mobile-test-automation, ldatm, replay, report, fault-injection]
---

# Plan: one replay row, a row for every run, and a fault table that checks both

**Status:** **PLAN-OK, 2026-12-25, by the owner.** Asked "Do you approve the plan and the task list?", the owner answered "Approve both". Law: [the spec](../specs/ldatm-replay-row-and-fault-table.spec.md) (SPEC-OK 2026-12-25). Tasks: [the task list](ldatm-replay-row-and-fault-table.tasks.md).

**Read at:** `origin/main`, `61f71b4`. No unmerged branch, local or on `origin`, changes the stamp, the report, the stage contract, the tally, the replay skill, the console's `project.py` or the app's stand-in helpers.

## 1. Design choices

| Choice | What it buys | Simpler option rejected, and what it loses |
|---|---|---|
| **One new helper module, `_ldatm/replay_row.py`.** It holds the row's keys, the writer, the reader and the cause rules. `stamp` copies the writer half's source into each script, as it already does for the scroll code; the readers import the reader half | One definition for both sides, testable as ordinary code | *Put it in `replay_runtime.py`:* changes the hash every login profile holds (AC-RR0.2). *Put it in `author_stamp.py`:* the report would import 5,000 lines of the author's code to read a row |
| **The guard wraps `replay_once` in `main`.** `replay_once` fills a `state` as it goes: finished records, evidence, and where it is | An error at any point keeps the finished steps, and about ten selftests that call `replay_once(1)` stay valid | *A try block around each driver call:* a missed one loses runs again, which is today's defect |
| **`except Exception`, never `BaseException`** | A stop signal still ends the script (AC-RR1.6) | — |
| **Transport errors are recognised by class and module name** (`urllib3`), as the script already does for driver errors | The script gains no import, and tests need no package | *Match the message text:* forbidden by AC-RR2.1, and it changes between versions |
| **The alert's phrases come from the runtime** by asking its `_gap_cause` with the alert's text: it answers `app` only for a listed phrase | One list, and the runtime's bytes don't change | *Copy the phrases:* two lists that can drift |
| **`test` as the default is set after `outcome_of`** | The runtime stays as it is; one line decides | *Mark every unexplained failure as a locator miss:* gets the same cause by recording something that isn't true |
| **The table lives in `tooling/ldatm-replay-checks/`** | A new case never starts a new eval version (AC-RR6.8) | *Inside the bundle:* each case splits the runs being counted |
| **The sample rows live in `_ldatm/schemas/`** | The bundle's selftests need nothing outside it. The file changes only when the script does, and that is a new version anyway | *Beside the table:* the bundle's selftests would break when it is installed elsewhere |
| **The console reads both cause names in its own line** | It stays independent of the helpers, as today | *Import the reader:* a new dependency for one field |

**The new module (G1).** `replay_row.py` is the only new abstraction. It replaces four private readings of the same row. No ADR: the seven causes, the seal and the stage contract's table don't change.

## 2. Files

| File | Change |
|---|---|
| `_ldatm/replay_row.py` (new) | Writer half, copied into scripts: `ROW_KEYS`, `replay_row`, `step_record`, `error_alert`, `fault_cause`, `settle_outcome`. Reader half: `read_row`, `OLD_ROW_KEYS`. A selftest |
| `_ldatm/run_selftests.py` | One more helper in the list |
| `_ldatm/author_stamp.py` | The template: the guard, the state, step records, the server check's failure as evidence, every row through the writer. The pinned script hash moves once, on purpose |
| `_ldatm/report_build.py` | Reads rows through `read_row`; the completion-claim rule; its selftest uses the sample rows |
| `_ldatm/stage_contract.py`, `_ldatm/stage_tally.py` | The cause check reads through `read_row`; examples and selftests use the sample rows |
| `_ldatm/schemas/replay-rows.sample.json` (new) | One row per outcome that can occur, and one refusal |
| `ldatm-replay/SKILL.md` | The outcomes that can occur, the keys, the causes (AC-RR7.1) |
| `tooling/ldatm-replay-checks/device.py`, `fault_table.py` (new) | The simulated device and the table, at most 400 lines together |
| `tooling/ldatm-app/console/project.py` | Lists login steps and test steps; reads either cause name |
| `tooling/ldatm-app/test/support/stand-in-helpers.ts`, and five `replay-log.jsonl` fixtures | Rows from the sample file |
| `tooling/sdd-skills-bundle/sdd-spec/SKILL.md`, `sdd-implement/SKILL.md` | One line each (AC-RR7.2) |
| `.sdd/binding.toml`, `.github/workflows/ldatm-selftests.yml` | One more command: the fault table |
| `docs/architecture/log.md` | The record of what landed |

**Not changed:** `replay_runtime.py`, `tooling/ldatm-authoring-skill/`, the `eval-*` skills, the eval binding and files, the stage contract's table, and every recorded run.

## 3. One replay run, after the change

```text
main
 └─ for each run:  clock → guard( replay_once(index, state) ) → settle_outcome → replay_row → log line
                                  │ any Exception
                                  └─ fault_cause(error, where, read one page if unclear) → fail
```

- **`where`** moves through `script`, `reset`, `session_start`, `step` and `server_check`. An error in `server_check` is `infra`, and one in `reset` is `runner`, whatever its type.
- **`fault_cause`**, for the rest: a dead-session name or a `urllib3` error is `session_crash`; a plain `WebDriverException` reads one page and decides; any other driver error is `test`; a connection or time-out error is `session_crash`; anything else is `runner`. The script's own dead-session rule narrows the same way, so a missing file no longer looks like a dead session.
- **`settle_outcome`**: a crash or a runner fault stands. Else an error alert on the last page read makes the run `fail` with `app`. Else a failure left at the runtime's default `app` becomes `test`.
- **The failure page** is saved inside its own guard and can't change the outcome.
- **A step's `latency_s`** runs from its first lookup to the end of its waits.

## 4. The table

- **The device** holds a short list of made-up screens and a clock of its own, so no case waits. It counts gestures per step.
- **A case** is a shape, a fault and the expected result and cause, typed by hand from the spec's §3.
- **One case** stamps a script in a temporary folder, runs its real `main`, and gives the log to the real `build_verdict`.
- **Checks over the whole table:** every outcome that can occur was reached and no other was; each of five put-back defects turns it red; the sample rows match a fresh run, clocks aside; no reader asks for a key nobody writes.
- **The put-back defects** are text changes on a temporary copy of the helpers, never on the repository.

## 5. Order, and one change from the spec

The spec's §8 puts the readers first. **The plan builds the small device and table first**, because they are the failing test the fixes need: run against today's code they must show the known defects. It also answers the kill criterion early, which asks for a first result within 400 lines. Nothing reaches `main` in parts either way (AC-RR8.1), so the live defect closes at the same moment.

Waves: baseline → table, red → row and readers → guard and causes → table green, samples, doubles → skills → gates and proof.

## 6. Risks

| Risk | Guard |
|---|---|
| The table's expected values drift towards the code | They are typed from §3, and the put-back defects must turn it red |
| The real client raises something the stand-ins don't | One run against the real pinned client and a loopback server (task RR62); live runs after that |
| The stamped script's hash moves by accident later | The existing pinned hash check, moved once |
| Old verdicts change | A comparison over copies of all 41 recorded logs: exactly five may change (task RR61) |
| Rollback | One merge, so one revert. Scripts stamped in between keep writing new rows. The old report reads those correctly, except that it fails a passing completion claim with no in-progress query; the old console shows no cause for them |

## 7. Principles check

- **Single responsibility:** the row's shape and rules leave the stamp and the report for one module.
- **Dependency direction:** the report, contract and tally depend on `replay_row.py`; it depends on nothing but the runtime passed to it. The stamped script still imports only `replay_runtime`.
- **Open/closed:** old rows are read, never rewritten.
- **Security:** no error message, typed text or page text in a row. No model, network, Docker or real reset script in any test.
- **Ask-first items:** no package, service or stage. The one new module is argued in §1, and the gate's new command is listed for the owner in the task list.
