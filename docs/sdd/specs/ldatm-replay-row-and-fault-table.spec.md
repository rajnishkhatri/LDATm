---
type: specification
title: 'Spec: one replay row, a row for every run, and a fault table that checks both'
description: >-
  SPEC-OK 2026-12-25. EARS spec for BUNDLE-A of
  the generated-testing brainstorm. The stamped replay script and its readers
  disagree on the row's field names, so a pass is reported as FAIL and a
  failure is blamed on the app; many driver errors leave no row at all. This
  spec fixes the row's one shape, gives every run a row, states which cause
  each fault gets, and checks all of it with a table of listed faults run
  through the real script and the real report on a simulated device. No
  model, key, simulator, package or new service. Nothing here is built.
tags: [sdd, specification, mobile-test-automation, ldatm, replay, report, fault-injection]
---

# Spec: one replay row, a row for every run, and a fault table that checks both

**Status:** **SPEC-OK, 2026-12-25, by the owner (by voice).** Asked "Do you accept the revised spec with its five recommended answers?", the owner answered "Yes, I accept all." That settles CQ-RR1 to CQ-RR5 as recommended, the kill criteria and their date included. No code exists. Before the acceptance the draft was revised once, at the owner's request, after a check against the `eval-*` skills (AC-RR8, AC-RR3.5, AC-RR6.8 and AC-RR0.3).

**Built on:** [the brainstorm](../../research/mobile-test-automation-ldatm-generated-testing-brainstorm.md) (§4 the defects, §6 the head-to-head, §9 the pick), and the signed specs [pipeline hardening](ldatm-pipeline-hardening.spec.md), [measurement baseline](ldatm-measurement-baseline.spec.md), [observe/act](ldatm-author-observe-act.spec.md) and [intent binding](ldatm-author-intent-binding.spec.md).

**Read at:** `origin/main`, `61f71b4`.

**Ids.** Criteria `AC-RR`, clarify questions `CQ-RR`.

## 1. Problem, bet and goal

**The problem.** The stamped script writes the replay row; the report, the stage contract and the console read it. They don't agree:

| Defect | Today | Signed text it breaks |
|---|---|---|
| Cause name | The script writes `cause`. The report reads `cause_class`, else `app`. **The console reads only `cause`** (`console/project.py:559`), so a rename alone would break it | AC-H2, the replay skill |
| Signal fields | The script writes neither; the report turns the pass into FAIL | AC-MB1.4 |
| Completion claim | The report's gap check ignores whether an in-progress query was declared | AC-IB1.6 |
| Login steps | The script logs their definitions, and the report grades them as results | The replay skill |
| Lost runs | An unguarded error ends the script: no row, and later runs never start | The replay skill's "every fail run" |

**The bet.** One function writes the row, one rule reads it, and one guard turns any error into a row. A table of faults with known origins then shows whether the result *and the cause* are right.

**Its rival, and what split them.** The shared row and guard alone (BUNDLE-B). On a scratch patch they cut lost runs from 290 to 0 over 383 cases, but four kinds of wrong result still passed their own checks. The table is what sees those.

**The goal.** A verdict on a stamped script can be trusted: a pass reads PASS, every run asked for has a row, and a failure names the cause §3 gives it.

## 2. Definitions

| Term | Meaning |
|---|---|
| Row | One JSON line of `replay-log.jsonl`: one replay run, or one refusal to replay |
| Stamped script | The `<slug>.py` that `author_stamp.py stamp` writes |
| Old row | A row a script stamped before this change writes. A sealed script keeps its old code, so it goes on writing them |
| Error alert | A visible `XCUIElementTypeAlert` whose text holds one of the error phrases `replay_runtime.py` already lists |
| Dead session | The driver can't be reached, or the session is gone or never opened |
| Unclear driver error | A driver error of the plain `WebDriverException` type, which names no reason |
| Fault table | The listed cases of AC-RR6, run on a simulated device |
| Eval version | The id the `eval-*` skills compute over the files their binding lists. All of `tooling/ldatm-skills-bundle/` is on that list. Runs are compared before and after a change only between versions |

## 3. Which cause each fault gets

This table is the contract. The fault table's expected values are copied from here by hand, never computed by the code under test. The seven cause names don't change, so no ADR is needed.

| What happened | Result | Cause |
|---|---|---|
| The session can't open, is gone, or the connection drops, hangs or is refused | fail | `session_crash` |
| An unclear driver error, and one page read after it also fails | fail | `session_crash` |
| An unclear driver error, and that page read works | fail | `test` |
| The driver says the element is stale or can't be tapped (CQ-RR3) | fail | `test` |
| An error alert is on the last page the run read (CQ-RR1) | fail | `app` |
| The server check can't start, or its command returns an error | fail | `infra` |
| The reset script can't start; the credentials file or key is missing; any other error in the script itself | fail | `runner` |
| A step's row is missing, a tap does nothing, the wrong screen shows, or the finished row never appears, and nothing above applies (Q2-test) | fail | `test` |

**Order.** The first row that applies wins, except that an error alert outranks a step failure, as AC-H2.2 already says.

**What can occur (Q3-shrink).** A stamped script can log `pass`, and `fail` with `session_crash`, `infra`, `runner`, `test` or `app`. It can't log amber, `pass_with_deviation`, `data` or `environment`, because nothing gathers their evidence. The names stay, for older rows and later work.

**Why `app` needs CQ-RR1.** Today `app` appears only as the fall-through when nothing else fits. Q2-test removes that fall-through, and the script gathers no other evidence against the app. Without the alert rule, no stamped replay could ever blame the app.

## 4. Acceptance criteria (EARS, failure paths first)

### AC-RR0 — No regression

- **AC-RR0.1 (Ubiquitous).** The workspace's `check_gate` and `test_gate` MUST exit 0 after every task. No run artifact, recorded page or `.env` enters the repository.
- **AC-RR0.2 (Ubiquitous, the login profile stands).** The bytes of `replay_runtime.py` MUST NOT change. A login profile holds that file's hash, and a change would refuse every pinned login until it is pinned again on a device.
- **AC-RR0.3 (Ubiquitous, sealed runs stand).** No file of a recorded run folder may be changed by this work. A verdict is rebuilt only on a copy, unless the owner asks for a rebuild. The approved eval set `set-03` holds the verdict tags of the three runs named in the brainstorm's §4, and one of them is counted in a clean version group, so rebuilding in place would change evidence already sampled.
- **AC-RR0.4 (Ubiquitous).** Replay MUST make no model call, and MUST NOT send a gesture twice, whatever error follows it.

### AC-RR1 — Every run leaves a row

- **AC-RR1.1 (IF-THEN).** IF any error is raised in a replay run, from the reset to the last check, THEN the script MUST write exactly one row for that run, with result `fail` and the cause §3 gives.
- **AC-RR1.2 (IF-THEN).** IF one run of `--runs N` fails in any way §3 lists, THEN the script MUST still start the runs after it, and the log MUST hold N rows.
- **AC-RR1.3 (IF-THEN, what was done is kept).** IF an error ends a run part way, THEN the row MUST hold the records of the steps finished before it, and `error` with the error's type name and where it was raised: `reset`, `session_start`, `step` with its index, `server_check`, or `script` for anything else.
- **AC-RR1.4 (IF-THEN, saving evidence never changes the outcome).** IF saving the failure page fails, THEN the row MUST keep its result and cause, with `failure_source_path` null.
- **AC-RR1.5 (Ubiquitous, no leak).** A row MUST NOT hold an error's message, the text a step types, a credential or page text. A step's own prose is allowed: the sealed script already holds it.
- **AC-RR1.6 (Ubiquitous, a kill is not an error).** A stop signal or a kill MUST still end the script. The stage contract's short-log check stays the guard for that.

### AC-RR2 — The cause comes from evidence

- **AC-RR2.1 (IF-THEN, unclear errors).** IF an unclear driver error is raised, THEN the script MUST read the page once, and make no gesture, to choose between `session_crash` and `test`. It MUST NOT decide from the error's message.
- **AC-RR2.2 (IF-THEN, transport errors).** IF the Appium client raises a dropped-connection, read-timeout or refused-connection error of its HTTP library, THEN the cause MUST be `session_crash`.
- **AC-RR2.3 (IF-THEN, host errors).** IF a file or program on the host is missing, THEN the cause MUST NOT be `session_crash`.
- **AC-RR2.4 (IF-THEN, alert).** IF the last page the run read holds an error alert, THEN the result MUST be `fail` with cause `app`, even when the finished row is still found.
- **AC-RR2.5 (Ubiquitous).** The alert check MUST use only pages the script already reads. It adds no device call.
- **AC-RR2.6 (IF-THEN, nothing shows why).** IF a run fails and no evidence in §3 names another cause, THEN the cause MUST be `test`. It MUST NOT fall through to `app`.

### AC-RR3 — One row shape

- **AC-RR3.1 (Ubiquitous, one writer).** Every row, a refusal included, MUST be built by one function that is stamped into the script. It MUST refuse an unknown key, and every row MUST carry every key.
- **AC-RR3.2 (Ubiquitous, the keys).** The keys are: `run`, `replay`, `started_at`, `finished_at`, `duration_s`, `result`, `cause_class`, `setup_steps`, `steps`, `terminal_signal_defined`, `success_signal_observed`, `completion_claim`, `in_progress_declared`, `in_progress_negation`, `evidence_gaps`, `assists`, `failure_source_path`, `error`, `refused`, `provenance`. A value that wasn't checked is `null`.
- **AC-RR3.3 (Ubiquitous, login steps).** `setup_steps` MUST hold the login steps' result records and `steps` the test's own. Neither holds a step definition.
- **AC-RR3.4 (Ubiquitous, no orphan key).** A check MUST fail when a reader asks a row for a key that no script writes, unless the key is on a short list of keys kept for old rows.
- **AC-RR3.5 (Ubiquitous, a step can be read).** Each step record MUST hold `step_index`, `name` (the step's prose, or "login step N" when it has none), `authored_rung`, `resolving_rung`, `amber`, `missed` and `latency_s`, the time from the first lookup to the end of its waits.

### AC-RR4 — Readers agree, and old rows stay readable

- **AC-RR4.1 (WHEN).** WHEN a new row says `pass` and carries no gap, the report MUST count it as a pass. WHEN it says `fail`, the report MUST count the row's own cause.
- **AC-RR4.2 (IF-THEN, old cause).** IF a row has no `cause_class`, THEN every reader MUST use its `cause`. IF it has neither, a failed row counts as `test`.
- **AC-RR4.3 (IF-THEN, old login steps).** IF an entry of `setup_steps` is a definition and not a result, THEN the report MUST NOT grade it. Its result is already among `steps` in an old row.
- **AC-RR4.4 (IF-THEN, old pass; CQ-RR2).** IF an old row says `pass`, lacks both signal fields and holds `evidence_gaps` as an empty list, THEN the report MUST read both signals as true. IF `evidence_gaps` is absent, the pass stays FAIL.
- **AC-RR4.5 (IF-THEN, completion claim).** IF a row says no in-progress query was declared, THEN the report MUST NOT add `no_in_progress_negation`.
- **AC-RR4.6 (Ubiquitous, console).** The console MUST show the login steps' records and the test's own as steps, and MUST show the cause of a new row and of an old one.
- **AC-RR4.7 (Ubiquitous, recorded runs).** On copies of the recorded logs, `run-20261212-004558-aa60-seed8-attempt6` MUST read PASS, the three runs named in the brainstorm's §4 and `run-20261213-135409-aa60-seed8-attempt8-freetext` MUST count `test`, and every other recorded run MUST keep its verdict and causes. A scratch trial of these reading rules on 2026-12-25 gave exactly that: 41 runs, 5 changed, 36 the same.

### AC-RR5 — Doubles can't invent a row

- **AC-RR5.1 (Ubiquitous).** The repository MUST hold one file of sample rows made by running a real stamped script on the simulated device, one for each outcome §3 says can occur, and one refusal. It holds made-up screens only.
- **AC-RR5.2 (IF-THEN, drift).** IF running the script again gives a row that differs from the sample, clocks aside, THEN the test gate MUST fail.
- **AC-RR5.3 (Ubiquitous).** Each hand-written new-style row in a test MUST come from that file: the app's stand-in helpers, and the selftests of `report_build.py`, `stage_contract.py` and `stage_tally.py`. A test of an old row says so in its name.

### AC-RR6 — The fault table

- **AC-RR6.1 (Ubiquitous, real both ends).** Each case MUST run a script that `stamp` wrote, on a simulated device, and pass its log to the real report. It compares the row's result and cause, and the verdict's, with §3.
- **AC-RR6.2 (Ubiquitous, coverage).** The table MUST hold one case for each script shape and each fault that can happen to it. Shapes: plain, with login steps, with a server check, with typed text. Faults: every line of §3, plus a healthy run.
- **AC-RR6.3 (IF-THEN, never reached means failed).** IF an outcome §3 says can occur is reached by no case, or one it says can't occur is reached, THEN the table MUST fail.
- **AC-RR6.4 (Ubiquitous, planted faults).** The table MUST be run against copies with one defect put back in each: the old cause name, no signal fields, an unguarded tap, login definitions in place of results, and the fall-through to `app`. Each MUST turn it red.
- **AC-RR6.5 (Ubiquitous, gestures).** Each case MUST show that no step's gesture was sent twice.
- **AC-RR6.6 (Ubiquitous, honest screens).** The alert case MUST follow the one recorded error alert: the rows under it are marked not visible. A second case keeps them visible, to test AC-RR2.4's harder half.
- **AC-RR6.7 (IF-THEN, a known gap is marked).** IF a case is known to give the wrong answer, THEN it MUST be marked with the answer it gives today. The table fails when that answer changes, so a fix removes the mark.
- **AC-RR6.8 (Ubiquitous, size).** The table and its device MUST use the standard library only, stay within 400 lines, and touch no network, Docker, reset script or real run folder. They MUST live outside `tooling/ldatm-skills-bundle/`, and run as one more command of the test gate and of CI. Inside it, each case added after a live run would start a new eval version and split the runs being counted.

### AC-RR7 — The skills say what is true

- **AC-RR7.1 (Ubiquitous).** The replay skill MUST list the outcomes that can occur now, the row's keys as AC-RR3.2 has them, and the causes as §3 has them. It MUST NOT promise a timing field the script doesn't write. All copies change through `skill_sync`.
- **AC-RR7.2 (Ubiquitous, Q6-yes).** `sdd-spec` MUST say that a criterion on a boundary or a state rule is also written as "for any …". `sdd-implement` MUST say that a new check is broken once on purpose and seen to fail.

### AC-RR8 — The eval pipeline can count on it

- **AC-RR8.1 (Ubiquitous, one version).** Every change this spec makes inside `tooling/ldatm-skills-bundle/` MUST reach `main` in one merge, before the first live run that counts. Merged in parts, each part would be its own eval version, with too few runs in each to compare.
- **AC-RR8.2 (WHEN, the version is named).** WHEN that merge lands, the new version's entry in the eval version list MUST be drafted for the owner, who names and confirms it.
- **AC-RR8.3 (Ubiquitous, no eval file changes).** This work MUST NOT change the failure list, a set, a note or the eval binding. A failure's state is the owner's to change, through `eval-improve`.
- **AC-RR8.4 (Ubiquitous, the reading page).** For a new row, the eval reading page MUST show each step's name and time, without a change to the `eval-*` skills. Today it shows `null` for both.

**The failure this touches.** `F04`, "Pipeline verdict disagrees with the run", covers "FAIL although the app behaved as the query expects", which is what the signal-field defect does to a passing stamped run. `F04` is marked fixed. No recorded trace shows it coming back: the one passing run it would hit, `run-20261212-004558-aa60-seed8-attempt6`, has no recorded verdict. If a reader marks it on a later trace, the owner decides whether to reopen it.

**Cause counts don't compare across this change.** Unexplained failures move from `app` to `test`, so fewer `app` failures after it is not an improvement in the app or the agent.

## 5. What this changes in signed specs

| Signed text | Change |
|---|---|
| AC-MB1.5: a pass without the signal fields is always FAIL | One exception, for old rows, by AC-RR4.4 |
| AC-H1.1 and AC-H2: cause from evidence | Kept. The default when there is no evidence becomes `test` |
| AC-H2.1: `data` must be reachable | Still true of the runtime's rules. Not reached by a stamped script, and the skill will say so |
| The replay skill's row: `reset_s`, `install_s`, `session_start_s`, `stall_count`, and each step's `page_source_s`, `screenshot_s` and `skipped` | Not written by a stamped script, and the skill will say so. `started_at`, `finished_at`, `duration_s` and each step's `name` and `latency_s` are new, so replay time in the verdict is no longer 0 |

## 6. Out of scope

- **Command sequences for the stage runner (Q4-later).** After a live run has gone through the runner.
- **Grading each authored script (Q5-report).** It reuses this table's device and changes the Author stage and the review page, so it gets its own short spec after the table's first result (CQ-RR4).
- **Evidence for amber, `data` and `environment`** (Q3-shrink), and log evidence from the device or server.
- **A hang** in the reset script or the server check. It raises no error, so no guard sees it; the stage runner's time cap ends the run and the short log shows it.
- **A reset script that runs and returns an error.** It is ignored today and stays so.
- **Random generation.** 64 listed cases found every kind that 383 did.

**Limits.**

- The alert rule rests on one recorded page, in English, with the phrases of today's app. Another wording gives `test`.
- A bad query and a stopped database look the same to the server check: both give `infra`.
- Only iOS scripts are stamped today. The row and the readers name no platform; the alert's element name is iOS's, and Android's needs a live check.
- How often each driver error happens live is unknown. The first ten live replays will show it.

## 7. Clarify: five questions, all answered as recommended on 2026-12-25

| Id | Question | Recommended, and followed in this draft | The other choice |
|---|---|---|---|
| **CQ-RR1** | Q2-test leaves `app` with no way to occur. Should the script read error alerts from pages it already has? | **Yes.** A few lines and no device call; it keeps the one cause that points at the app | No: every app fault says `test` until evidence is collected |
| **CQ-RR2** | Should an old passing row with an empty gap list count as a pass? | **Yes.** The script writes that empty list only when it saw the signal. It affects one recorded run, which is sealed and will go on writing old rows | No: that sealed test reads FAIL until it is authored again |
| **CQ-RR3** | A stale or untappable element: which cause? | **`test`.** The session is alive and the step couldn't be done | `runner`, as an unhandled error |
| **CQ-RR4** | Does grading authored scripts go in this spec? | **No: its own spec, after the table's first result.** If the table is ended, the grading loses its base | Yes: one larger spec now |
| **CQ-RR5** | The kill criteria | **As below** | The owner's own |

**Kill criteria (CQ-RR5), decided by 2027-01-22.** End the fault table if, after ten live replays with the shared row in place, live runs have shown two kinds of failure it lacks and it has caught none first; or if it passes 400 lines before its first result. The shared row stays either way. With fewer than ten live replays by then, the decision rests on those there are, and says so.

## 8. Order of work

1. The readers (AC-RR4) and the row's shape (AC-RR3), red test first. This closes the live defect.
2. The guard and the causes (AC-RR1, AC-RR2).
3. The table (AC-RR6) and the sample rows (AC-RR5).
4. The skills (AC-RR7).

Steps 1, 2 and the replay skill's part of step 4 reach `main` together (AC-RR8.1).

None of it needs a model, an API key or a simulator.
