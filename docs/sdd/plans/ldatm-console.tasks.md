---
type: plan
title: 'Tasks: unit C — the console, in twelve waves'
description: >-
  TASKS-OK 2026-12-20, by the owner: accepted as first drafted, revised, and
  the revisions confirmed the same day. Waves 1 to 6 are approved for building;
  the rest wait. Atomic tasks for the plan ldatm-console, shaped for an
  unattended build: a wave group for each step C0 to C4, one wave per session,
  at most about eight tasks a wave, a gate task at the end of each, and every
  check runnable with no API key, no device and no browser a person must
  drive, seen failing first. Owner gates first. Then twelve waves: the guard;
  five for the read-only console; two for answering an ask and a review; two
  for the forms that move in; two for start and stop. After each part that
  is built comes one code review session and then one fix session. Includes the
  Stage-4 analyze record with the baseline gates and their counts.
tags: [sdd, plan, tasks, mobile-test-automation, ldatm, console, frontend, hitl, ports-and-adapters]
---

# Tasks: unit C — the console, in twelve waves

**Status:** **TASKS-OK — 2026-12-20, by the owner.** Asked whether they accept the task list (item S3 of [the approval sheet](ldatm-console.approval-sheet.md)), the owner answered "Accept the tasks". That answer was to the first draft (commit `570e742`). The list was then revised with [the plan](ldatm-console.plan.md), PLAN-OK 2026-12-20, and [the spec](../specs/ldatm-console.spec.md), SPEC-OK 2026-12-20, so the revisions went back to the owner once (commit `6f81349`). Asked "Do you confirm the rest of the console's revisions: R1 to R10, the seven new defaults N1 to N7, and points P3 (rows 8 to 14 of the access rule are approved but not in force until their step is built) and P4 (the retry page's Host check goes with wave 10)?", the owner answered "Confirm all". Two points were asked apart: on `CN17`, which changes two helpers in wave 1, the owner answered "Keep it in wave 1" (P1); on the wording of the note for ADR 0021, "Name C0 and C1 (Recommended)" (P2). The sheet's last section holds the list, the three questions and the answers. No task has been started, and no build starts now: by the order the owner accepted, the console is built after the stage runner.

**What is approved for building.** Waves 1 to 6 (C0 and C1), then one review session and one fix session. The unattended run stops there. No task id changed in the revision: none was added and none dropped. Twelve rows were reworded, and the sheet lists them.

**How to read a row.** `Depends` names the tasks that must be done first. `Lane` is `S` for a task that must run alone and `P` for one that can run beside another `P` task of the same wave. `Pass/fail` is the check, and "Red first" is what is seen failing before the code is written. File names are under `tooling/ldatm-app/console/` unless a row says otherwise.

## Hard limits

- **No live run.** No task calls a network address but `127.0.0.1`, reads a key, or starts a model, a simulator, an emulator, Appium or the launcher. The device's stream in a test is a stand-in server on this Mac. The runner's command in a test is a stand-in script.
- **No provider and no model is named** in any file a task writes.
- **No package.** `tooling/ldatm-app/package.json` and the lock file have an empty diff at every gate. No file is fetched from outside, and nothing is vendored.
- **The app's source doesn't change.** `tooling/ldatm-app/src/`, `test/` and `prompts/` have an empty diff at every gate. So does `viewer/`.
- **The helpers' folder changes by named tasks only:** `CN17`, `CN70` to `CN73`, `CN91`, `CN100` to `CN103`. At every other gate its diff is empty. `resolve_studio.py` and the skills' own text never change.
- **The console's own code writes nothing under the runs root.** Tests work on copies of the fixture folders in temporary folders.
- **Nothing from a run enters this repository.** Fixture folders, golden rows, sample command outputs and pictures are written by hand or made by a script.
- **No task moves, renames or deletes a run folder.**
- **No `.env` file is read through a shell,** and no task prints a secret. No task writes a secret's value into a fixture.
- **The owner's files** change only to the exact text accepted on the approval sheet. `.sdd/binding.toml` and the CI workflow change in `CN19`, and `.claude/launch.json` in `CN69`, each to the text of items D2, D3 and D1. The subjects workspace's `.eval/binding.toml`, the access rule and ADR text don't change in the build.
- **The build stops after wave 6.** Waves 7 to 12 are not started by the unattended run.
- **Not touched:** `tooling/ldatm-app/prototype/`, the design folder and the design hand-off.
- **Three strikes.** A task that fails three times is parked with a note, and the wave goes on with what doesn't depend on it (tracks plan, R7).
- **One commit per session, on the unit's branch.** Nothing is pushed or merged by the build.

---

## Checklist (criteria are measurable)

| Criterion | Measurable? | How |
|---|---|---|
| AC-CN0.1 to 0.13, 0.16 | Yes | A request for each refusal against a server on a free port; the replies' headers; a source rule for sockets and log lines |
| AC-CN0.14 | Yes | Sample outputs of the two commands, hand-written; a handed-in command runner |
| AC-CN0.15 | Yes, offline | The capabilities the helper builds, read in its selftest. Whether the port then closes is the owner's probe |
| AC-CN1.1 to 1.7 | Yes | The golden rows; the damaged folder; a file listing with hashes before and after |
| AC-CN1.8 to 1.15 | Yes | A stepped publisher and a stand-in `EventSource`; AC-CN1.13 with a handed-in clock and one real-time test with a two-second cap |
| AC-CN1.16 to 1.26 | Yes | The stage table test; the views' trees; the follow rule as a pure function |
| AC-CN1.27 to 1.36 | Yes | The device view's tree; a stand-in stream; a count of open connections |
| AC-CN1.37 to 1.47 | Yes | Rows and trees from the fixture folders; a stand-in listener on a free port |
| AC-CN1.48 to 1.53 | Yes | The attention decision as a pure function with stand-ins for the browser's interfaces |
| AC-CN2.1 to 2.18 | Yes | The helper's functions on fixture forms; two posts in each order; the send state machine |
| AC-CN3.1 to 3.12 | Yes | The same, for the approval; a body with a field the model didn't offer; a source rule for password boxes |
| AC-CN4.1 to 4.15 | Yes | A stand-in for the runner's command; argument lists recorded; a child that outlives the server |
| AC-CN5.1 to 5.2 | Yes | Markup in a fixture's text; a source rule |
| AC-CN5.3 to 5.8 | In part | The source order and the stylesheet's rules are in the gate. The laid-out positions are the self-check's, outside the gate |
| AC-CN5.9 to 5.12 | Yes | The endings' sentences in four places, compared |
| AC-CN5.13 to 5.18 | Yes | Arithmetic over the tokens; a literal-value rule; a rule that every animation is inside a motion query |
| AC-CN5.19 to 5.25 | In part | Order, names, keys and the announcement queue are in the gate. What a screen reader says is the owner's |
| AC-CN5.26 to 5.29 | Yes | Word rules; the skill-path fixtures through the same routes |
| AC-CN5.30, 5.31, 5.33 | Yes | The timeline's tree. AC-CN5.32 is withdrawn |
| AC-CN5.34 to 5.36 | Yes | A test over the tests' titles; an import rule |

**Three groups are measurable only in part,** and the table says which part. The rest is on the approval sheet as the owner's own check (items K1, U2 and U4).

## Owner gates (no code)

The gates are numbered `OG1` to `OG14`, so they aren't read as the brainstorm's gate picks `G0` to `G9`. The last column is where each stands after the owner's sitting of 2026-12-20 and the owner's confirmation of the revisions the same day. `OG12` to `OG14` are new since the sitting.

| Gate | Needs | Blocks | Where it stands |
|---|---|---|---|
| OG1 | H1: the console is built now | Everything | Answered: "C0 and C1 now". Open for waves 1 to 6 only |
| OG2 | S1 to S3: spec, plan, tasks accepted | Everything | Closed: SPEC-OK, PLAN-OK and TASKS-OK, 2026-12-20 |
| OG3 | S4, A1 to A3: ADR 0032 accepted; the notes on ADR 0021 and ADR 0008; the amendment to the foundation spec's §8.3 | Wave 1 | Closed: ADR 0032 Accepted 2026-12-20; both notes written that day. The §8.3 amendment (A3) takes effect with C2 |
| OG4 | S5: the access rule approved | Wave 1 | Closed: "Approve the rule", then "Confirm all". Approved 2026-12-20 |
| OG5 | K1 to K3: the look signed off | Wave 4 | Answered: "Sign off", "Commit them for me", "Accept" |
| OG6 | W1: whole turns, or the reveal | `CN52` | Answered: "Whole turns". `CN52` no longer waits on it |
| OG7 | C1, A4: the eval version the forms' change starts | Wave 7 | Answered: two cuts; "Accept, with C2". Wave 7 waits on `OG12` |
| OG8 | A5, A6: the intake's first-answer-wins rule and its channel | Wave 10 | Answered: "Accept, with C3". Wave 10 waits on `OG12` |
| OG9 | The stage runner is built, and its `run` command is in the app | Wave 11 | Unit B's documents are accepted. Its code is not built |
| OG10 | G0-2: the capability change | `CN17` only | Answered: "Accept". `CN17` is built |
| OG11 | D1 to D3: the owner's files | Nothing | Answered: the text is accepted. `CN19` and `CN69` apply it |
| OG12 | The owner's decision on C2 and C3, after watching one live run in the read-only page | Waves 7 to 10 | Open |
| OG13 | The owner's word for C4, once the stage runner is built (`CQ-CN22`) | Waves 11 and 12 | Open |
| OG14 | The owner's confirmation of the revisions after the sitting | Everything | Closed 2026-12-20: "Confirm all", with "Keep it in wave 1" (P1) and "Name C0 and C1 (Recommended)" (P2) |

---

## C0 — the guard

### Wave 1 — re-grounding, the limits, the guard, the server's shell

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN10 | Re-ground (tracks plan, R9). Run the baseline gates and record the counts. Read what the earlier units left: the rows in `src/wire/events.ts`, the reasons list, whether `run` is in `cli.ts`. Check each file of the spec's §3.4 against the helpers' schemas and selftests. Write what differs into the wave's hand-over | OG1 to OG4 | S | | The counts are recorded; every difference is listed or "none" **Done 2026-12-20:** the baseline was run on the merge commit `c9ac4cb`, with no key, and its counts are in [wave 1's record](#wave-1s-record-2026-12-20). Fifteen differences are listed there. None needed a change to the plan or to a task row; four are things later waves must know, and two are facts for the owner |
| CN11 | `limits.py` and `static/limits.mjs` with DR-CN13's numbers; `run_tests.py`; `tests/test_limits.py` | CN10 | S | AC-CN5.35 | Red first: the parity test fails with one number changed. Then equal (FF-32.17) **Done 2026-12-20:** red first, with `QUIET_S` set to 121 in the page's file the parity test named it. Both files hold the same 25 names and numbers: DR-CN13's eighteen and seven the criteria name. `run_tests.py` runs the Python tests and then `node --test`. Five Python tests and two page tests |
| CN12 | `guard.py`: `admit` with DR-CN2's ten rows in order, and the headers | CN11 | S | AC-CN0.1 to 0.6, 0.8, 0.11 | Red first: one test for each row fails on an `admit` that admits all. Then each sees its status and `error` (FF-32.2) **Done 2026-12-20:** red first, all ten row tests and the order test failed on an `admit` that returned nothing. That `admit` is kept as a bad example, and each row's check is run on it at every gate and must fail. 24 tests in `tests/test_guard.py` |
| CN13 | `server.py`: `make_server` on `127.0.0.1`, the route table of DR-CN1 with C0's routes, every route through `admit`; `GET /api/health` | CN12 | S | AC-CN0.9, 0.10 | Red first: a route added without the guard makes the every-route test fail. Then FF-32.1 and FF-32.3 pass **Done 2026-12-20:** red first with no server. The every-route check fails on the committed bad example, a handler that answers `/api/health` by a method of its own. Every method, known or not, and every request the standard library can't parse goes through one function and gets the headers |
| CN14 | The session token; `GET /` with the token in a `meta` tag; `GET /static/<name>` from a list made at start | CN13 | S | AC-CN0.3, 0.12, 0.13 | Red first: a POST with a wrong token gets 200 on a stand-in route. Then 403; the token is in the page and in no file or log line; a static name outside the list gets 404 **Done 2026-12-20:** red first, seen another way: on the server of `CN13`, which made no token and served no page, the tests of the token, the page and the static list failed. The guard had row 8 since `CN12`, so a wrong token never got 200. Then all pass. 21 tests in `tests/test_server.py`, with `CN13`'s. The page file is a shell until wave 4; see [wave 1's record](#wave-1s-record-2026-12-20) |
| CN15 | `tests/test_source_rules.py`: one listening socket, no outbound address but loopback, imports from the standard library and the viewer only; every fitness function's test title names its id and ADR 0032 | CN13 | P | AC-CN0.16, AC-CN5.34, 5.36 | Each rule fails on its committed bad example and passes on the code **Done 2026-12-20:** seven rules, each a function that lists problems: the one listening socket, the guard before every route, no outbound address, the imports of the server and its tests, the imports of the page, the log lines, and the tests' titles. Each is empty on the code and not on its bad example. 15 tests. Eight faults put into `server.py` on purpose each failed a test |
| CN16 | `ports_notice.py`: the two readings through a handed-in command runner, with sample outputs under `fixtures/samples/`; the line in `/api/health` | CN13 | P | AC-CN0.14 | Red first on a sample where both ports listen on every interface. Then the line is given; a failed reading gives "not known"; the commands' arguments are fixed lists **Done 2026-12-20:** red first, on a reader that never gave the line. Twelve hand-written sample outputs. Two commands, each a fixed list, through a runner that is handed in; the server reads once at start. 8 tests. The page's half of AC-CN0.14 is owed by waves 4 and 6; see [wave 1's record](#wave-1s-record-2026-12-20) |
| CN17 | `wdaBindingIP` with `127.0.0.1` in the capabilities `intake_form.py` and `author_observe_act.py` build; one case in each helper's selftest. The owner accepted G0-2 | CN10 | P | AC-CN0.15 | Red first: the selftest case fails. Then it passes and `run_selftests.py` passes **Done 2026-12-20:** red first, both new cases failed. The capability reaches a session through three lines, not two: one in the set and one in each of the two boot scripts. The replay script opens its own session and does not carry it; see [wave 1's record](#wave-1s-record-2026-12-20) |
| CN19 | **Gate.** The baseline `test_gate` and `check_gate`, `run_tests.py`, the typecheck, the docs lint. Then line 9 of `.sdd/binding.toml` and the CI workflow's new step are set to the exact text of sheet items D2 and D3, and `test_gate` is run once more as changed | All | S | | All green, counts recorded; the hard limits' empty diffs hold; the two files differ from before by the sheet's text and nothing else **Done 2026-12-20:** all exit 0 with no key: `test_gate` as it was, and once more as changed. 16 helpers; app tests 743, 741 pass, 0 fail, 2 todo as before; viewer 41; the console's own 73 Python tests and 2 page tests; `check_gate`; the typecheck; the docs lint. Both files were as items D2 and D3 assumed, so both halves were applied, and each differs by the sheet's text only. Every empty diff of the hard limits holds. Nothing is parked. See [wave 1's record](#wave-1s-record-2026-12-20) |

---

## C1 — the read-only console

### Wave 2 — the fixture folders and the projection

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN20 | The eighteen fixture run folders of the plan's §3 under `fixtures/runs/`, and the script that makes their pictures | CN19 | S | AC-CN5.28 | `schema_check.py` accepts each fixture's intake, meta and verdict files; `validateRow`'s rules, read from `src/wire/events.ts`, hold for every events row but the damaged folder's **Done 2026-12-20:** the eighteen folders are under `fixtures/runs/`: 109 files, written by hand, each named in `fixtures/README.md`. Red first: the picture test failed with no `pictures` module. `schema_check.py` accepts each intake, meta, verdict and trace file. The rules of `validateRow`, which the test reads from `src/wire/events.ts`, hold for every events row of the twelve folders with a whole events file, and the damaged folder's three faults are each checked. No picture is committed: `tests/pictures.py` makes them in a test's copy. Nine tests in `tests/test_fixtures.py` |
| CN21 | `project.py`: the readers (the viewer's `read_events` and `read_lines`), the `run` row, the `note` rows, the order key | CN20 | S | AC-CN1.1 to 1.3, 1.5 to 1.7 | Red first: the damaged folder raises. Then it gives rows and one note with counts; the same folder projected twice gives equal rows **Done 2026-12-20:** red first: a reader that parsed every line raised `JSONDecodeError` on the damaged folder. Then the folder gives its rows and one note with counts; the same folder projected twice, and a second copy of it, give equal rows; a missing file leaves rows out. Seven tests, the class `Readers` of `tests/test_project.py` |
| CN22 | `stage_state.py`: DR-CN3 from rows, and from files where a stage has no row; the one fact | CN21 | S | AC-CN1.16, 1.19, 1.20 | Red first: a table test over all eighteen folders fails on an empty function. Then every row passes, the skill-path folders included **Done 2026-12-20:** red first: the table failed on a function that returned nothing. Then all eighteen folders pass, the two skill-path folders included. `deferred_android` counts as provisioned, and the replay log's lines are counted against the profile. **One row of DR-CN3 was parked** with its exact difference, see [wave 2's record](#wave-2s-record-2026-12-20); settled 2026-12-21 by the owner's decided text for DR-CN3's `needs_you` row (Phase 8). Eight tests in `tests/test_stage_state.py` |
| CN23 | The `turn`, `thinking`, `step`, `refusal` and `file` rows; a step joined to its tool rows by call id | CN21 | P | AC-CN1.22, AC-CN5.30 | Red first on `app-author-running`. Then its rows match; a refused call shows field names and no value **Done 2026-12-20:** red first on `app-author-running`. Then its rows match. A step is joined to its call by the result row's reference to the step file's line, else by the call's time. A refused call shows field names and no value. A screen that isn't in the folder is said in its row and counted in the note. The target's box stays empty until `CN33` reads the page source. Eight tests, the class `Rows` |
| CN24 | The `wait` and `answer` rows from the pause files and the forms' files, and the two waits read from the files alone (`walkthrough_needed`, `retry_choice`); a page's address checked against the loopback pattern | CN21 | P | AC-CN1.26, 1.37, AC-CN5.12 | Red first on `app-ask-answered`. Then one wait, the answer marked "asked again", the next form's wait; an address on another host gives no link; `walkthrough-needed` gives one wait and `retry-waiting` gives one only while its page answers **Done 2026-12-20:** red first on `app-ask-answered`. Then one wait for each turn of the ask's form, the answer marked asked again, and the next form's wait. An address that is not this Mac's own with a port and one slash is left out of the row and is never asked. `walkthrough-needed` gives one wait; `retry-waiting` gives one only while its page answers. A test with an audit hook shows that no token file, nothing under `runner-checkpoint/`, no `.env` file and nothing under a `secrets` folder is opened. Eight tests, the class `Waits` |
| CN25 | `words.py`: DR-CN5's map and the plan's §4; the `replay` and `ending` rows | CN22 | P | AC-CN1.18, AC-CN5.9 to 5.11 | Red first: a code outside the map gives "unknown". Then it gives the code; each ending fixture gives its kind and sentence **Done 2026-12-20:** red first: a code outside the map gave "unknown". Then it gives the code, and each of the seven fixtures that ended gives its kind and sentence. Every one of the 25 failed codes of `src/wire/reasons.ts` and of the contract table has its words in the plan's §4, so none got the fallback. **Parked in part:** a replay row has no words of the step and no screen, see [wave 2's record](#wave-2s-record-2026-12-20). Four tests in `tests/test_words.py` and five in the class `Endings` |
| CN26 | The golden rows under `fixtures/golden/`, one file for each folder; the rule for what a row never holds | CN23 to CN25 | S | AC-CN1.7 | FF-32.9 passes; a row with a `token` key or a value over 64 KB fails the rule on its bad example **Done 2026-12-20:** the eighteen golden files hold 205 rows, typed by hand from the fixture folders and the spec. The first comparison found two differences, both the code's fault by the spec, and both were fixed in the code; see [wave 2's record](#wave-2s-record-2026-12-20). FF-32.9 passes, and fails on its bad example. A row with a `token` key or a value over 64 KB fails the row rule on its bad example. Four tests in `tests/test_golden.py`, and one in the class `Damage` that feeds the projection files of other shapes |
| CN29 | **Gate.** As `CN19` | All | S | | All green, counts recorded **Done 2026-12-20:** all green with no key. The counts are in [wave 2's record](#wave-2s-record-2026-12-20) |

### Wave 3 — serving rows

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN30 | `publish.py`: the rows in memory, the cursor, `GET …/rows` with `reset` | CN29 | S | AC-CN1.8, 1.10, 1.12 | Red first: a cursor from another start mark gets a partial list. Then it gets `reset` and every row; a second page's rows equal the first's **Done 2026-12-20, but for its row in the served table (parked 1 of [wave 3's record](#wave-3s-record-2026-12-21)):** red first: a publisher that didn't read the start mark gave a cursor from another start a partial list. Then such a cursor gets `reset` and every row, and so does a cursor that can't be read; a second page's rows equal the first's, and 4,501 rows come as 2,000, 2,000 and 501 |
| CN31 | The poll with a handed-in clock: changed files only; a changed row published again under its key | CN30 | S | AC-CN1.11, 1.13 | Red first: a line appended to a fixture's copy isn't published. Then it is within one step; an unchanged folder publishes nothing **Done 2026-12-20:** red first: with a poll that never saw a change, a line appended to a fixture's copy was not published. Then it is, within one step of the handed-in clock. An unchanged folder is not read again and publishes nothing; a changed row goes out again under its key; a vanished row goes out as `gone` (wave 2's points 2 and 3) |
| CN32 | `GET …/stream`: ids, `Last-Event-ID`, the comment line, the cap on streams | CN31 | S | AC-CN0.8, 1.10, 1.14 | Red first: a reconnect with an id gets every row. Then only the later ones; the ninth stream gets 429 **Done 2026-12-20, but for its row in the served table (parked 1 of [wave 3's record](#wave-3s-record-2026-12-21)):** red first, three times: a stream that ignored the id sent `reset` and every row; a server that took no place held 0 streams with 8 open; a place taken without the check let two requests both take the last one. Then a reconnect gets only the later rows, the ninth stream gets 429, a place is given back however a stream ends, and of two requests at once for the last place one gets 429 |
| CN33 | `screens.py` and `GET …/screen/<name>`: only a file a row names, inside the run folder, links followed; marker boxes in percent from the page source | CN30 | P | AC-CN0.7, 1.30 | Red first: a link inside the folder to a file outside it is served. Then 404 with `file_refused`; a box's four percentages match a hand-worked case **Done 2026-12-21, but for its row in the served table (parked 1 of [wave 3's record](#wave-3s-record-2026-12-21)):** red first: a route that opened the name it was given served a link's file from outside the folder with 200. Then that link gets 404 with `file_refused` and the file is not opened. Thirty names that try a way around are each refused; the list is in the record. A box's four percentages match the hand-worked case: 79.487, 90.047, 15.385 and 5.213 |
| CN34 | `run_list.py` and `GET /api/runs`: the order, the 100 and every run that needs a person, an unreadable folder, the run to open | CN30 | P | AC-CN0.6, 1.42, 1.44 to 1.46 | Red first on a runs root with 120 stand-in folders. Then 100 and the two that wait; the pick is the longest-waiting run **Done 2026-12-21, but for its row in the served table (parked 1 of [wave 3's record](#wave-3s-record-2026-12-21)):** red first on 120 folders: a list of the newest 100 left out the two older runs that wait. Then it holds 102, those two first, and the run to open is the one that waits the longest. A folder that can't be read is listed as such and the list goes on. `runner.lock`, a link and a folder of another name are not runs, and nothing under `runner-checkpoint`, no `runner-stop.json` and no token file is opened |
| CN35 | The "Running now" state as one pure function of the rows and the time; quiet | CN30 | P | AC-CN1.17, 1.21 | Red first: an open stage with a record 121 seconds old reads "running". Then "quiet" with the time **Done 2026-12-21:** red first: with no quiet state, a running stage whose newest record was 121 seconds old read "running". Then it reads "quiet" with since when, from 120 seconds on and not before. The function is `runningNow(rows, nowMs)` in `static/now.mjs` |
| CN36 | `tests/test_writes_nothing.py` and the write rule in `test_source_rules.py` | CN32 to CN34 | S | AC-CN1.4, AC-CN5.29 | FF-32.4: names, sizes, hashes and change times equal after every route. FF-32.5 fails on its bad example **Done 2026-12-21:** after every route was called on a copy of all eighteen folders, 365 requests, each name, size, hash, change time, status time and mode under the runs root is what it was, and no file there was opened for writing. FF-32.4 fails on its bad example, four routes that write; FF-32.5 passes on the server's modules and fails on its bad example with 19 lines |
| CN39 | **Gate.** As `CN19` | All | S | | All green, counts recorded **Done 2026-12-21:** all green with no key. The counts are in [wave 3's record](#wave-3s-record-2026-12-21) |

### Wave 4 — the page's shell

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN40 | `static/index.html`: the skip link, the landmarks, the three regions in source order, the two live regions. `tests/test_page_structure.py` | CN39, OG5 | S | AC-CN5.3, 5.7, 5.21 | Red first: the structure test fails on an empty page. Then FF-32.13 passes **Done 2026-12-21:** red first: on wave 1's page the structure test listed nine problems, the first "no skip link". Then FF-32.13 passes, and so do its two bad examples |
| CN41 | `static/tokens.css`: DR-CN9 in both themes, the scales, the motion query. `tests/test_tokens.py` | CN40 | P | AC-CN5.13 to 5.15, 5.17, 5.18 | Red first: one pair set to 4.4 to 1 fails. Then FF-32.11 passes for every pair in both themes **Done 2026-12-21:** red first: with `--muted` at `#6a707b` the test said "light: muted on sunken is 4.36 to 1, under 4.5 to 1"; the committed bad example holds the pair at 4.40 to 1. Then all 31 pairs pass in both themes |
| CN42 | `static/layout.css` and `parts.css`: the grid areas, the two width rules, the column widths, the 44 px rule, the fixed footer | CN41 | S | AC-CN5.4 to 5.6, 5.8 | FF-32.12: no literal colour, size or time; both width rules are present with the spec's numbers **Done 2026-12-21:** FF-32.12 passes: no literal colour, size or time in either file, and the two width rules are there with the spec's numbers, taken from the limits. Each of its three bad examples fails |
| CN43 | `static/state.mjs`: `reduce`, by key and by order. `tests/state.test.mjs` | CN39 | P | AC-CN1.11, 1.12, 1.25 | Red first: a row folded twice shows twice. Then FF-32.10 passes over every golden file, shuffled **Done 2026-12-21:** red first: on a reducer that appends, every golden file's view had twice its rows. Then FF-32.10 passes over all eighteen golden files, shuffled and folded twice |
| CN44 | `static/client.mjs`: the stream client, the fallback, the connection's three states, with handed-in timers and a stand-in `EventSource` | CN43 | P | AC-CN1.9, 1.15 | Red first: a dropped stream stays "live". Then "reconnecting" at 2 s, "none" at 15 s, requests every 2 s, and "live" again **Done 2026-12-21:** red first: on a client that never notices a drop, eight of nine tests failed, the first because the state stayed "live". Then "reconnecting" at 2 s, "none" at 15 s, a request every 2 s, and "live" again |
| CN45 | `static/dom.mjs`, `view-strip.mjs`, `view-now.mjs`, and `main.mjs` wiring them | CN43 | S | AC-CN1.19 to 1.21, AC-CN5.1, 5.16 | Red first: a fixture's text with a script tag comes out as an element. Then as text (FF-32.7); each stage's chip has an icon and a word **Done 2026-12-21:** red first: page code that sets HTML made a `script` element from a fixture's text (the bad example `sets_html.mjs`). Then the text comes out as text (FF-32.7), each chip has an icon and a word, and the page shows the ports line. `tree.mjs` was added: see choice 9 of [wave 4's record](#wave-4s-record-2026-12-21) |
| CN46 | `tests/test_static_rules.py`: no outside address, no inline script or style, no password box, no platform word, no engine word, no provider or model name | CN45 | P | AC-CN5.2, 5.26, 5.27 | FF-32.6 and FF-32.8 each fail on a committed bad example and pass on the files **Done 2026-12-21:** red first: with empty rules the five bad-example tests failed. Then FF-32.6, FF-32.7's source half and FF-32.8 pass on the files and fail on seven committed bad examples |
| CN49 | **Gate.** As `CN19` | All | S | | All green, counts recorded **Done 2026-12-21:** all green with no key; the counts are in [wave 4's record](#wave-4s-record-2026-12-21) |

### Wave 5 — the timeline and the device panel

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN50 | `static/view-timeline.mjs`: a tree for each row kind of DR-CN4 | CN49 | S | AC-CN1.22, 1.23, 1.26, AC-CN5.30, 5.33 | Red first: the tree test fails on `app-ask-answered`. Then each kind's tree matches; no tree says the model is writing **Done 2026-12-21:** red first: on a view that drew nothing, the tree test failed on `app-ask-answered`, every expected row against none. Then every row kind of DR-CN4 has a tree in every golden file, a refused call shows its field names and no value, and no tree says the model is writing |
| CN51 | `static/follow.mjs`: following, the 48 px rule, the count, the jump | CN50 | P | AC-CN1.24, 1.25 | Red first: a row arriving while scrolled up moves the position. Then it doesn't, and the count is one **Done 2026-12-21:** red first: on a module that always follows, all five tests failed, one because a row that landed while scrolled up asked the page to go to the end. Then it asks for no move and the count is one; on the page, with the stand-in's scroll sizes, the position stays and the pill reads "Jump to latest · 1 new" |
| CN52 | Thinking folded with its sentence count; "The model is working". No reveal: the owner chose whole turns (W1) | CN50 | P | AC-CN5.31 | Red first on a folder whose newest row is a device step. Then the line shows, and goes when a turn lands **Done 2026-12-21:** red first on `app-author-running`, whose newest row is device step 4: no line, and no way to unfold the thinking. Then the line is the last line, goes when a turn or its thinking lands, and is not shown while the stage waits for a person. Thinking is folded with its sentence count and unfolded only by a person |
| CN53 | `static/view-device.mjs`: the saved screen, Before and After, the caption, the empty boxes, the markers | CN50 | S | AC-CN1.27, 1.29 to 1.32 | Red first: a missing screen shows the last one. Then the empty box; an observe step has no After; the frame's ratio is the picture's **Done 2026-12-21:** red first: a view that always shows the newest step's first picture showed one on `damaged`, where the screen is missing. Then the empty box, and no picture from another step; an observe step has no After; no tree and no rule gives the frame a ratio or a height; a picture's address is built only by `screenOf` from the row's name |
| CN54 | Picking a step: the row, the header, "Follow newest", Escape, Live | CN53 | P | AC-CN1.36 | Red first: a new row replaces the picked screen. Then the pick holds until cleared **Done 2026-12-21:** red first: on the same stub a newer step replaced the picked step's screen. Then the pick holds through new rows; "Follow newest", Escape in the timeline and Live clear it; the header says which step the device shows. Live is the mode's button and the box "No live screen": the stream is wave 6's |
| CN55 | `static/keys.mjs` and the labels of DR-CN12 for chips, rows, markers and controls | CN54 | P | AC-CN5.20, 5.22, 5.25 | Red first: `End` in a text box jumps the timeline. Then it doesn't; each label matches DR-CN12 on a fixture **Done 2026-12-21:** red first: a key map that ignores where the focus is gave "latest" for `End` in a text box. Then no key acts in a text box, each key acts only in its own place, and the page has no other key. The chip, the step row, the marker, the saved screen, the two segmented controls and Live have DR-CN12's labels, each matched on a fixture |
| CN56 | `static/view-ending.mjs`: the final block; the same sentence in the chip, "Running now" and the block; a failed replay step | CN50 | P | AC-CN5.9 to 5.11 | Red first: two places differ on `app-infra`. Then the three are equal for every ending fixture **Done 2026-12-21, one part parked:** red first: a block that built its own sentence differed from the chip. Then the block takes the row's `sentence` unchanged. The three are equal for the four folders whose stage holds the ending (`app-crashed`, `app-failed-cap`, `app-infra`, `app-refused`). For the three whose stage is `done` (`app-pass`, `runner-made`, `app-replay-failed`) the line and the block are equal and the chip keeps DR-CN3's one fact: parked, see [wave 5's record](#wave-5s-record-2026-12-21). A failed replay step shows its number, "fail" and the cause **The parked part is settled 2026-12-21 by the owner's decision** (AC-CN5.9's new text, Phase 7's item 3): a finished stage's chip gives its one fact, and the line, the block and the run list give the sentence; the test of equal sentences covers those three places on all seven ended folders, see [Phase 8](#phase-8--fixes-after-the-review-of-c0-and-c1-2026-12-21) |
| CN59 | **Gate.** As `CN19` | All | S | | All green, counts recorded **Done 2026-12-21:** all green with no key; the counts are in [wave 5's record](#wave-5s-record-2026-12-21) |

### Wave 6 — Live, waits, the run list, attention

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN60 | `device_view.py`: the port, the adapter for the iOS stream, the "none" adapter; `GET …/device` | CN59 | S | AC-CN1.28, AC-CN5.26 | Red first: nothing listening gives an error. Then `none` with a reason; the reply holds no host and no port **Done 2026-12-21:** red first: with nothing on the port, the probe raised `OSError: [Errno 49] Can't assign requested address`. Then `none` with one of five reasons, and the reply is `{mode, reason}` only. A run whose platform has no adapter, an Android run among them, gets `none` with its reason; no page file names a platform. See [wave 6's record](#wave-6s-record-2026-12-21) |
| CN61 | `GET …/live`: the pass-through from a stand-in stream on this Mac; two viewers; the close | CN60 | S | AC-CN1.33 to 1.35 | Red first: the stand-in still has a connection after the last viewer leaves. Then none; a third viewer is refused; FF-32.16 **Done 2026-12-21:** red first on the bad example `tests/bad_examples/leaky_pass.py`, whose last viewer leaves the stand-in's connection open and which writes each picture to a file. Then the server keeps one connection for two viewers and ends it when the last leaves; a third gets 429 `too_many_streams`; FF-32.16 is in `BUILT`. The page closes the picture when Live is left or the tab is hidden |
| CN62 | `static/view-needs.mjs`: the wait with "Open the form"; the check that the form is served; the empty state. The page sends no command | CN59 | P | AC-CN1.37 to 1.41 | Red first: a form whose listener is gone shows a link. Then it says the form isn't served; a source rule finds no `POST` in C1's page code **Done 2026-12-21:** red first: a wait whose form isn't served drew the link. Then it reads "The form isn't being served, so there is no link to it.", and a link's address is checked against the loopback pattern before it is drawn. `test_the_page_sends_no_command` and its bad example `tests/bad_examples/sends_command.mjs` (AC-CN1.41) |
| CN63 | `static/view-runs.mjs`: the list, the filter, its keys, the count in the top bar | CN59 | P | AC-CN1.43 to 1.47 | Red first on a list with two waiting runs. Then they are first, and the count is one beside the open run **Done 2026-12-21:** red first: the count was 2 with two waiting runs, one of them open. Then they are first and the count reads "1 other needs you". The list's keys (Escape, Up, Down, Return) are in `keys.mjs`. See [wave 6's record](#wave-6s-record-2026-12-21) |
| CN64 | `static/attention.mjs`: the title, the tone, the notification, once for each wait | CN62 | P | AC-CN1.48 to 1.53 | Red first: a reload signals again. Then once; a notification's text holds no question; no permission is asked without a click **Done 2026-12-21:** red first: a module that kept no ids signalled the same waits again from the same store. Then once, with the newest 200 ids kept in the page's own store; a notification is "A run needs you" with "[run]: [kind of wait]"; the permission is asked only from the switch's click; the tone is made in the page |
| CN65 | `static/announce.mjs`: the queue, the rate, the focus rule when a wait opens | CN62 | P | AC-CN5.19, 5.23, 5.24 | Red first: three waits in a second make three announcements. Then one; the focus stays in a text box **Done 2026-12-21:** red first: a queue that said each item as it came gave three. Then one, the newest, after a second's gathering; at most one each two seconds after that; the focus moves to the form's title only from nothing |
| CN66 | `selfcheck.py` and the page's `?selfcheck=1` block | CN62, CN63 | S | AC-CN5.4 to 5.6 | With a Chrome: the three widths pass, and a stylesheet with the wide rule removed fails. Without: "no Chrome found", exit 0 **Done 2026-12-21:** red first: a judge that found nothing passed a page laid out without the wide rule. Run once with the installed Chrome: 1440, 1024 and 375 px pass, the copy without the wide rule fails at 1440 px, exit 0. Without a Chrome (a test): "no Chrome found", exit 0. It drives Chrome over its debugging pipe, not `--dump-dom`: see [wave 6's record](#wave-6s-record-2026-12-21) |
| CN67 | The console's section in `tooling/ldatm-app/README.md`; the hand-over of C0 and C1 for the review session, with what was parked | All above | S | | The docs lint passes; the hand-over lists what the self-check did and names every parked task or "none" **Done 2026-12-21:** the README's section "The console"; [wave 6's record](#wave-6s-record-2026-12-21); the hand-over `track-c-wave6-handover.md` in the shared notes folder |
| CN69 | **Gate.** The gates of `CN19`, and the self-check's result. Then the console's entry is added to `.claude/launch.json`, to the exact text of sheet item D1. **The unattended run stops here** | All | S | | All green, counts recorded; FF-32.4 and FF-32.13 pass again; the launch file differs from before by the sheet's entry and nothing else **Done 2026-12-21:** all green with no key, and the self-check passed; the counts are in [wave 6's record](#wave-6s-record-2026-12-21). The launch file's diff is the entry `ldatm-console` and the comma before it, and it parses |

---

## C2 — answering an ask and a review

**Not approved for building yet.** C2 and C3 wait for the owner's decision after a live run (`OG12`). By the owner's answer X2 ("In waves 7 and 10"), a replan of wave 7 then adds one task: the Host name check in `author_forms.py`. It is not a task yet.

### Wave 7 — the forms seam and its routes

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN70 | Re-ground `author_forms.py` as it stands. Write tests that pin the old handler's reply to each kind of submit on fixture forms, before any change | CN69, OG7 | S | | The pinning tests pass on the unchanged helper |
| CN71 | `accept_submit` in `author_forms.py`; the handler calls it | CN70 | S | AC-CN2.7, 2.8 | Red first: a test that calls `accept_submit` fails to import. Then the pinning tests and the helper's own selftest pass unchanged |
| CN72 | `open_form` and `form_model` | CN71 | S | AC-CN2.10 | Red first on a fixture ask. Then FF-32.15: every text the old page shows from the request is in the model, and nothing else |
| CN73 | The form's server ends when its answer exists | CN71 | P | AC-CN2.15 | Red first: the server is still up five seconds after an answer written by `accept_submit`. Then it is down; the selftest passes |
| CN74 | `forms.py`; `GET …/form` and `POST …/answer`; the statuses of AC-CN2.1 to 2.5 | CN72 | S | AC-CN2.1 to 2.3, 2.5, 2.7 | Red first for each of the four refusals. Then each status; a refused submit leaves the form's token unused |
| CN75 | Two answers in each order between the console and the old form; the write rule with the helper as the only writer | CN74 | S | AC-CN2.2, AC-CN5.28 | FF-32.14 passes for an ask on an app fixture and on a skill-path fixture; FF-32.5 passes |
| CN79 | **Gate.** As `CN19`. Records the helpers' diff for the eval version | All | S | | All green, counts recorded |

### Wave 8 — the forms on the page

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN80 | `static/view-form-ask.mjs`: free text, each decision's direct answers, the confirm form; one kind per submit | CN79 | S | AC-CN2.11, 2.12 | Red first: a tree with a button the model didn't offer. Then exactly the model's; each marker has its number and its text equal |
| CN81 | `static/view-form-review.mjs`: the three decisions, the required fields, the items read-only with the link | CN79 | P | AC-CN2.13 | Red first: a decision with its required text empty builds a submit. Then it doesn't, and the fields are marked |
| CN82 | `static/form-host.mjs`: drawn once for each token; rows don't redraw it | CN80 | S | AC-CN2.9, AC-CN5.19 | Red first: a row arriving clears the typed text. Then the text and the focus hold across a hundred rows |
| CN83 | `static/send.mjs`: ready, sending, not sent, refused, saved, already answered, moved on; Send off with no signal | CN82 | S | AC-CN2.1 to 2.4, 2.6, 2.14, 2.18 | Red first for each state's transition. Then each; nothing is sent without a click or a key on Send. `CN62`'s rule narrows to: only `send.mjs` holds a `POST` |
| CN84 | A later form of the same ask; the exchange so far; the old form's link kept | CN83 | P | AC-CN2.16, 2.17 | Red first on `app-ask-answered` at its second form. Then the form is the second, with the first exchange above |
| CN85 | The self-check on `app-ask-open`: Send inside the window at each width | CN83 | P | AC-CN5.8 | As `CN66` |
| CN89 | **Gate.** As `CN69` | All | S | | All green, counts recorded |

---

## C3 — the forms move in

**Not approved for building yet** (`OG12`). By the owner's answer X2, a replan of wave 10 then adds one task: the Host name check in `intake_form.py`. It is not a task yet.

### Wave 9 — the whole review

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN90 | Re-ground the review's item fields in `author_forms.py`; pin the old handler's replies for item choices | CN89 | S | | The pinning tests pass on the helper as wave 7 left it |
| CN91 | The form model gains each item's choices, picture name and reason | CN90 | S | AC-CN3.8 | Red first: FF-32.15 fails for a review with items. Then it passes |
| CN92 | `view-form-review.mjs`: a choice for each item; the link of AC-CN2.13 goes | CN91 | S | AC-CN3.8, 3.9 | Red first: the submit holds the default for an item the person changed. Then the choice |
| CN93 | Two answers in each order for a review; the two waits read from the files (`walkthrough_needed`, `retry_choice`) keep their links | CN92 | P | AC-CN3.10 | FF-32.14 for the review; the tree for `walkthrough-needed` has a link and no form |
| CN99 | **Gate.** As `CN69` | All | S | | All green, counts recorded |

### Wave 10 — the intake approval

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN100 | Re-ground `intake_form.py`'s handler and `schemas/intake.schema.json`'s channel list; pin the old handler's replies | CN99, OG8 | S | | The pinning tests pass on the unchanged helper |
| CN101 | `accept_approval` with `already_approved`; the handler calls it; the channel value of sheet A6 | CN100 | S | AC-CN3.1, 3.2, 3.6 | Red first: a second approval replaces `intake.json`. Then it is refused and both files are unchanged; the pinning tests and the selftest pass |
| CN102 | `glance_model`, with credential key names and no value | CN101 | S | AC-CN3.5 | Red first: a model built from a fixture holds a stand-in value. Then names only; FF-32.15 for the texts |
| CN103 | The Glance form's server ends when the run is approved elsewhere | CN101 | P | AC-CN3.7 | As `CN73` |
| CN104 | `forms.py` and the routes take the approval; `field_refused` | CN102 | S | AC-CN3.3, 3.4 | Red first: a body with `env_updates` reaches the helper. Then 400 before the call; no reply or log line holds the value |
| CN105 | `static/view-form-approval.mjs`; the link for secret values | CN104 | S | AC-CN3.5 | The tree has no password box (FF-32.6); the test's words are editable; the link's words match |
| CN106 | Two approvals in each order; each helper's `serve` and `start` as before; no package | CN104 | P | AC-CN3.11, 3.12 | FF-32.14 for the approval; `run_selftests.py` passes; `package.json` has an empty diff |
| CN109 | **Gate.** As `CN69`. Records the helpers' diff for the eval version | All | S | | All green, counts recorded |

---

## C4 — start and stop

**Not approved for building yet.** C4 waits for the stage runner's build (`OG9`) and the owner's word (`OG13`).

### Wave 11 — the run commands on the server

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN110 | Re-ground on the runner as built: its argument names, its JSON lines, its exit codes. **If `run` isn't in the app, park waves 11 and 12 with one line and go to the close (`CN126`)** | CN109, OG9 | S | AC-CN4.1 | The differences from DR-CN8 are listed or "none" |
| CN111 | `fixtures/stand_in_runner.py`: prints the runner's JSON lines and writes a fixture folder's files step by step | CN110 | S | | It gives each result kind on request and exits with the runner's codes |
| CN112 | `run_commands.py`: the port and the adapter, with a handed-in spawn; argument lists; no engine argument; a process group | CN111 | S | AC-CN4.6, 4.7, 4.16 | Red first: a test's recorded call holds a shell string. Then a list with no `--engine`; a result's `engine` field changes nothing; the child is alive after the server stops (FF-32.18) |
| CN113 | The four routes; the input check; the command id; `runner_absent` | CN112 | S | AC-CN4.1 to 4.3, 4.5 | Red first: two posts with one id start two children. Then one; a start with no model named gets 400 and starts nothing |
| CN114 | A command's output in the console's own folder, owner-only | CN112 | P | AC-CN4.13 | The file's mode is owner-only and its path is outside every run folder; FF-32.4 still passes |
| CN115 | "Stopped by you" in the projection; `run status` in the "Running now" state | CN113 | P | AC-CN4.4, 4.12 | Red first: a fixture with a stop request and a runner error reads "Crashed". Then "Stopped by you" |
| CN119 | **Gate.** As `CN69` | All | S | | All green, counts recorded |

### Wave 12 — the page, a whole run, the close

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN120 | `static/view-start.mjs`: the start's fields, none with a default; what the local store keeps | CN119 | S | AC-CN4.5, 4.15, AC-CN5.27 | Red first: the tree has a model filled in. Then empty until the person's last entry exists in the store |
| CN121 | `static/view-stop.mjs`: two steps, "Stopping", "nothing to stop", no Stop for a run the runner never ran | CN119 | P | AC-CN4.4, 4.10, 4.11 | Red first: one click sends a stop. Then two within five seconds |
| CN122 | Resume when the wait time has passed; the words for `refused` and for each `blocked` reason of the plan's §4 | CN120 | P | AC-CN4.2, 4.8 | Red first: a `lock_held` result shows nothing. Then the reason in plain words; a `walkthrough_needed` block shows its words and no Resume |
| CN123 | The engine-word rule and the no-checkpoint rule over every console file | CN120 | P | AC-CN4.14 | FF-32.8 fails on a committed bad example and passes |
| CN124 | A whole run on the stand-in: a start, a wait, an answer through the console, the run's end, folded by the page's reducer | CN121, CN122 | S | AC-CN4.9 | The reducer's last state is the pass ending; the page read nothing but rows, one JSON line and `run status` |
| CN125 | DR-CN3 against the runner's routing: each of the runner's fixture folders gives the same next stage, wait or block from both, with the runner's `walkthrough_needed` block read as the console's wait of that name | CN119 | P | AC-CN1.19 | Agreement on every folder, or each difference listed in the hand-over |
| CN126 | The close: the README, the unit's hand-over for the review session, what was parked | All above | S | | The hand-over names every parked task or "none"; the docs lint passes |
| CN129 | **Gate.** As `CN69` | All | S | | All green, counts recorded against the baseline below |

## After each part that is built

1. **After wave 6, the part approved now:** one code review session on the whole diff of waves 1 to 6, which changes no code and records its findings, most severe first; then one fix session. Then the owner cuts an eval version (the answer C1, first cut), watches one live run in the read-only page, and decides C2 and C3 (`OG12`).
2. **After wave 10, if C2 and C3 are built:** one review session and one fix session for waves 7 to 10. Then the owner cuts the second eval version.
3. **After wave 12, if C4 is built:** one review session and one fix session for waves 11 and 12.
4. The owner's own steps, none of them the build's: the look against the boards, the first live run watched in the console, the first answer sent from it, the page in Cursor's browser, the probe of the control port with `wdaBindingIP`, and the first Android run.

---

## Stage-4 analyze (2026-12-20)

Read-only. Run on the branch `claude/spec-c-console-6cd0ed` at `322621b`, with no key and no device.

### Baseline

| Gate | Command | Result |
|---|---|---|
| `check_gate` | `python3 tooling/skill-sync/skill_sync.py check` | Exit 0. 12 families, 0 drifted, 0 shadow |
| `test_gate`, part 1 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | PASS, 16 helpers |
| `test_gate`, part 2 | `npm --prefix tooling/ldatm-app test`, with both key variables unset and an empty config folder | 335 tests, 335 pass, 0 fail, 0 skipped, 0 cancelled, 0 todo |
| `test_gate`, part 3 | `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` | 33 tests, OK |
| Typecheck | `npm --prefix tooling/ldatm-app run typecheck` | Exit 0 |
| Docs lint, before writing | `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` | 2 bundles, 0 warnings, 0 failures |
| Docs lint and `check_gate`, after writing | The same two commands | 2 bundles, 0 warnings, 0 failures; exit 0, 0 drifted |

The worktree has no `node_modules`. The app's gates were run through a temporary link to the main checkout's folder, whose `package.json` and lock file are byte-equal. The link was removed afterwards and is not in the commit.

The two `cas` checkers were not run. This unit writes no Agent SDK code and changes no file under `tooling/ldatm-app/src/`.

### Grounding

| The plan says | Probed | Found |
|---|---|---|
| The events file has ten row types with the fields of §6.1 | `src/wire/events.ts` | Yes: `ROW_TYPES`, `ROW_FIELDS`, `validateRow`, schema 1 |
| The viewer has readers to reuse | `viewer/build_viewer.py` | `read_events` (`:170`), `read_lines` (`:209`), `read_json` (`:95`), `Images` (`:717`), `quiet_for` (`:754`). 984 lines, standard library only |
| The viewer binds this Mac and checks the Host name | `build_viewer.py:903` to `:934` | Yes. It takes no command |
| The ask and review forms bind an answer by token and exclusive create | `author_forms.py:142` to `:165` | Yes: `write_answer` returns `token_mismatch`, `already_answered` or nothing |
| The forms' handler is one sequence that can become one function | `author_forms.py:1393` to `:1469` | Yes: the token check, `submit_reason` or `review_answer_reason`, `write_answer`. **`open_form`, `form_model` and `accept_submit` are in no file.** `CN71` and `CN72` write them |
| The intake form writes its approval by replace | `intake_form.py:759` | Yes. **Nothing in the file refuses a second approval.** `CN101` adds it |
| The intake form takes secret values | `intake_form.py:369`, `:612`, `:688` | Yes: `env_updates`, written to the subject's `.env` |
| The approval's channel is a closed list | `schemas/intake.schema.json:105` | Yes: `http_post`, `chat_json_paste`, `resume`. A console value is a schema change (sheet A6) |
| The three form helpers don't check the Host name | `author_forms.py`, `intake_form.py`, `resolve_studio.py` | Yes, none does (sheet X2) |
| The session capabilities hold no binding address | `intake_form.py:1414` | Yes, none |
| `wdaBindingIP` binds the control port, and nothing binds the screen port | The installed driver's source, read only | As the spec's §3.1 states. Not proven live |
| No loop writes partial model text | `src/adapters/claude-sdk/stream.ts`, `src/adapters/scripted/loop.ts`, the lean loop's spec | As the spec's §3.2 states |
| The SDK can give partial text | The docs mirror, `streaming-output.md`, retrieved 2026-12-09 | Yes: `includePartialMessages`, `stream_event` with `text_delta`. Not set in the app |
| The trace sink has two calls | `src/ports/trace-sink.ts` | Yes: `modelTurn`, `thinking` |
| The reasons are a closed list | `src/wire/reasons.ts` | 26 codes: 4 that aren't endings and 22 failures. DR-CN5 and the plan's §4 name all 22, and the six the runner's draft adds |
| The runner's seam is a command line with one JSON line | Unit B's draft, DR-SR8 | Yes, as a draft. **Nothing of it is in the code:** `cli.ts` has no `run` argument. `CN110` reads it as built |
| `tooling/ldatm-app/console/` is a free name | Listed | It doesn't exist. `viewer/` and `prototype/` do, in the main checkout |
| The page's modules can be tested by Node with no build | `package.json`: `"type": "module"`, Node 22.14 or later | Yes. The app's TypeScript build includes only `src/` and `test/`, so the console's files aren't compiled by it |
| `test_gate` and CI don't run a console test | `.sdd/binding.toml:9`, the CI workflow | Yes. The viewer's tests aren't in CI either. Sheet D2 and D3 |
| The launch file has three entries | `.claude/launch.json` | Yes, on ports 54710 to 54712. The main checkout has a fourth for the prototype on 54713. Sheet D1 proposes 54714 |
| The eval binding names the helpers' folder and not the console's | The subjects workspace's `.eval/binding.toml` | Yes: `tooling/ldatm-skills-bundle/*` is named; nothing under `tooling/ldatm-app/console/` would be |
| The design's tokens | The design folder's `gen/kit.py`, in the main checkout | As DR-CN9 lists them. The folder is not in Git |
| ADR 0032 is the next free number | The ADR folder | 0031 is the newest |
| No new package | — | None. Preact 11.3.0 and htm 3.1.1 were looked up on the registry on 2026-12-20 for sheet L1 only; nothing was installed |

### Cross-check

- **Spec to tasks.** Every criterion of the spec's §6 is named by at least one task's `EARS` column, apart from AC-CN5.34, which every fitness function's own task meets and `CN15` checks by a test over the tests' titles.
- **Spec to plan.** Every file the criteria imply is in the plan's §2. Every fitness function of the spec's §10 is in the governance table with a wave and a test file.
- **Plan to constitution.** The plan's §10. The one new abstraction, the view tree, is argued in §1, choice 4.
- **New dependencies.** None.
- **Other units' documents.** None is edited. Six accepted texts are amended by reference, each as a sheet item (the spec's §5).

### Re-check after the sitting (2026-12-20)

Read-only. The branch now holds the stage runner's accepted documents, merged from `claude/spec-b-stage-runner-ebbf07` at `6e3cb2b` (merge commit `71dbc1e`).

- **The merge changed documents only:** nine files under `docs/`. No code, test, helper or package file differs from `322621b`, so the baseline counts above still stand and the app's tests were not run again.
- **Gates after the revision:** the docs lint, 2 bundles, 0 warnings, 0 failures; `check_gate`, exit 0, 12 families, 0 drifted.
- **Grounding rows that changed.** The reasons list: the runner adds five codes, not six, so 31 in all, and DR-CN5 names every failure among them. The runner's seam: accepted and not built; `cli.ts` still has no `run` argument. The seam now has `--engine` and an `engine` field, and the console passes and uses neither (AC-CN4.16). The pause kinds are four; the console's waits are six, two of them read from files (DR-CN4).
- **Cross-check, run again by script:** every live criterion has a task. AC-CN4.16 is new and is `CN112`'s. AC-CN5.32 is withdrawn and has none. 151 criterion ids, 150 live. 92 tasks, as before.
- **A finding closed:** "C4 is specified against a draft" is now "against accepted documents whose code is not built". `CN110` still reads the code first.
- **A finding added, MEDIUM:** the owner's answer H1 was given to words that said C0 and C1 change no helper. With G0-2 accepted, `CN17` changes two helpers in wave 1. It went to the owner as point P1 of the sheet's revisions list, and the owner answered "Keep it in wave 1".

### Findings

| Level | Finding | Where it goes |
|---|---|---|
| CRITICAL | None | |
| HIGH | The owner's pick G4-a, word by word, can't be met for any loop without changing ADR 0028, ADR 0027 or a new carrier, and the accepted spec of track A, step 2 | Sheet W1, W2; the spec's §3.2 |
| HIGH | The screen port (9100) has no listen-on-this-Mac-only setting in the installed driver. Only the firewall closes it | Sheet G0-1; the spec's §3.1 |
| HIGH | C2 and C3 change two form helpers, so each starts an eval version | Sheet C1; gates OG7, OG8 |
| HIGH | The foundation spec's §8.3 says the console writes nothing into a run folder. C2 writes an answer through the helper | Sheet A3 |
| MEDIUM | The intake approval has no first-answer-wins rule today, and its channel list is closed | `CN101`; sheet A5, A6 |
| MEDIUM | The three form helpers don't check the Host name | Sheet X2. Not fixed by this unit |
| MEDIUM | C4 is specified against a draft. The runner's argument names may change | `CN110`; parked if unit B isn't built |
| MEDIUM | The design's boards are outside Git, so the build can't see them | The spec's DR-CN9 to DR-CN12 carry what the build needs. Sheet K2 |
| MEDIUM | The laid-out page is checked only where a Chrome is installed | The plan's §5; sheet U4 |
| LOW | Fourteen sessions against the tracks plan's estimate of about twelve | The plan's §6 |

---

## Wave 1's record (2026-12-20)

Written by the build session of wave 1. Tasks `CN10` to `CN19` are done; nothing is parked. Step C0, the guard, is built: a server that listens on this Mac only, with one guard in front of every route, and no page to look at yet. No live run was made, no package was added, and no question was put to the owner.

### Where the work is

- **Branch:** `claude/track-c-wave1-41902c`, cut from `claude/track-b-fixes-2f335e` at `cdd7af2`, the end of the stage runner's build (pull request 19, not merged).
- **Two commits:** the merge of `claude/spec-c-console-6cd0ed` at `9cd221c`, which brought in this unit's accepted documents (`c9ac4cb`); then one commit for the wave. Nothing is pushed.
- **The merge's one conflict** was in `docs/architecture/log.md`, where both sides had added entries at the top. Every entry of both sides is kept, the console's two newest first. No other file conflicted. The stage runner's and the lean loop's documents are byte for byte what they were at `cdd7af2`.

### The gates

All were run with no key, on this Mac. "Before" is the merge commit, before any task. "After" is the wave's commit.

| Check | Before, at `c9ac4cb` | After |
|---|---|---|
| The helpers' selftests | PASS, 16 helpers | PASS, 16 helpers |
| `npm test` | 743 tests: 741 pass, 0 fail, 2 todo | The same: 743, 741 pass, 0 fail, 2 todo |
| The viewer's tests | 41, `OK` | 41, `OK` |
| The console's tests, `run_tests.py` | No such file | PASS: 73 Python tests and 2 page tests in one file |
| `check_gate` | Exit 0: 12 families, 0 drifted | The same |
| `npm run typecheck` | Exit 0 | Exit 0 |
| The docs lint | 2 bundles, 0 warnings, 0 failures | The same |

`test_gate` was run twice at the end: once as line 9 stood, and once more after `CN19` changed it, when its fourth command is the console's tests. Both exit 0. `npm ci --ignore-scripts` left `package.json` and the lock file unchanged. The two `todo` tests are the earlier units' two and were not touched. The page self-check is wave 6's and was not run.

### What re-grounding found (`CN10`)

Read against the code as it stands at `c9ac4cb`. Each line says what differs from what this unit's spec, plan or Stage-4 record assumed. No difference needed a change to the plan or to a task row, so nothing was replanned.

1. **The stage runner is built.** `run start`, `resume`, `stop` and `status` are in `src/cli.ts` and `src/args.ts`; the result shapes are in `src/ports/run-commands.ts`. Gate `OG9` and the Stage-4 record say its code is not built. This is a fact for the owner. Waves 11 and 12 stay closed behind `OG13`, and nothing about them was changed.
2. **Runner-made runs now have stage rows for intake, replay and report,** written by `src/runner/with-contract.ts`. The spec's §3.4 expected this once the runner was built. The `runner-made` fixture of wave 2 is the folder for it.
3. **The lean loop is built.** The spec's §3.2 calls it accepted and not built. What it writes is as that section says: one `model_turn` row for each whole reply.
4. **The reasons list has 31 codes:** 2 for a finished stage, 4 for a wait, 25 failures. The plan's §4 names all 25. The contract table holds the same list. No difference.
5. **The events file is as assumed:** schema 1, ten row types, four pause kinds.
6. **The viewer grew:** 1,023 lines and 41 tests, where the Stage-4 record has 984 and 33. `read_json`, `read_events`, `read_lines`, `Images` and `quiet_for` keep their names; their lines moved (now 97, 172, 211, 756 and 793). The server is at 942 and its Host check at 949.
7. **The runner leaves three things the spec doesn't name.** `runner-checkpoint/` inside a run folder, which AC-CN1.6 already tells the projection not to read. `runner-stop.json` inside a run folder, which no criterion of C1 reads. `runner.lock` in the runs folder, with at times a `runner.lock.<hex>.stale` or `.tmp` beside it: all are files, so the guard's row 5 and the run list never take one for a run.
8. **The files of the spec's §3.4 all exist under the names the spec uses.** What wave 2 needs and the spec leaves unnamed:
   - The forms' state files: `server-state.json` for the Glance form; `asks/<stem>.server.json` and `review-server.json` for an ask and a review; `resolve-server-state.json` for the resolve studio. Each holds `url`, `port` and `pid`.
   - The request and answer files: `asks/<stem>.json` and `asks/<stem>.answer.json`; `review-request.json` and `review-decision.json`.
   - The token files `glance-csrf.token`, `asks/<stem>.token` and `review.token`. The projection must never read them: a row holds no form token (DR-CN4).
   - "Both verdict files" are `verdict.json` and `verdict.html`. `verdict.md` is a third.
   - `replay-log.jsonl` has one line for each replay run, with a `steps` list in it. DR-CN4's `replay` row, one for each step, comes from that list. DR-CN3's count against the profile counts lines.
   - `unreachable-choice.json` holds `url` and nothing else, and no helper removes it.
   - `author-meta.json`'s `failure_code` is written by the app only. A skill-path run has `failure_reason` alone, as DR-CN3 allows for.
9. **`provision.status` has four values:** `pending`, `ready`, `deferred_android` and `failed`. The runner's route counts `deferred_android` as provisioned (`src/runner/route.ts`). DR-CN3 says "its provision is not ready". `CN22` should follow the runner here, since DR-CN3 names the runner's table as its source.
10. **The stage runner's fixture run folders exist,** under `tooling/ldatm-app/test/support/fixtures/runs/`. The plan's choice 10 expected they might not. The choice stands: the console's fixtures are its own, and `CN125` compares the two.
11. **A session's capabilities are not sent as one set.** `intake_form.py` builds the set, and two generated boot scripts each copy named keys from it: the provision probe in `intake_form.py` and the authoring boot in `author_observe_act.py`. So `CN17` needed three lines, not two. See "The helper change" below.
12. **A third place opens a session:** the replay script that `author_stamp.py` stamps (`build_driver`, in its script template). It builds its own options and does not read the set. `CN17` names two files, so this one was not changed. It is a fact for the owner; see "For the owner".
13. **The spec's line references into the helpers still hold.** The lines it points at in `intake_form.py` (369, 704, 921, 1414) are where it says. `CN17` added lines to that file from line 1433 on, below every line the spec points at.
14. **`package.json` has three more packages,** the stage runner's. This unit adds none and changes neither file.
15. **The two owner's files are as sheet items D2 and D3 assumed.** Line 9 of `.sdd/binding.toml` was the sheet's text without its last command, and "Run the Author app's tests" was the workflow's last step.

### What was built

All under `tooling/ldatm-app/console/`.

| File | What it holds |
|---|---|
| `limits.py`, `static/limits.mjs` | One name and one number a line. DR-CN13's eighteen, and seven the criteria name |
| `guard.py` | `admit`, with DR-CN2's ten rows in order; the six headers; `Route`, `Rules`, `Request` |
| `server.py` | `make_server` on `127.0.0.1`; the route table with C0's three routes; the session token; the page; the static list; `main` |
| `ports_notice.py` | The two readings, through a runner that is handed in |
| `static/index.html` | A shell: a head with the token's tag, and an empty body |
| `run_tests.py` | The Python tests, then `node --test` over `tests/*.test.mjs` |
| `tests/` | `bench.py` (shared), five Python test files, one page test file, and twelve bad examples under `bad_examples/` |
| `fixtures/samples/` | Twelve hand-written command outputs, and a note on what they are |

### Which test covers each fitness function

| Id | Test file | On the code | On a bad example |
|---|---|---|---|
| FF-32.1 | `tests/test_server.py`, `tests/test_source_rules.py` | Every route answers 403 to a foreign Host name; one server is made, in `server.py`, on `127.0.0.1`; one function asks the guard and then calls the route | `bypass_server.py`, `second_socket.py` |
| FF-32.2 | `tests/test_guard.py`, `tests/test_server.py` | Each row of DR-CN2, by `admit` and again over the wire, 24 and 21 tests in the two files; the order of the rows; a refused command changes no file | `admit_all.py` |
| FF-32.3 | `tests/test_server.py` | DR-CN2's headers on fourteen kinds of reply and on four requests that are not HTTP; no `Access-Control-` header | `reply_headers.json` |
| FF-32.17 | `tests/test_limits.py`, `tests/limits.test.mjs` | The two files equal, DR-CN13's rows all there; no limit repeated as a literal | `limits_changed.mjs`, `limit_literal.py`, `limit_literal.mjs` |

The rules that are not fitness functions have a bad example too: `outbound.py` (AC-CN0.16), `outside_import.py` and `outside_import.mjs` (AC-CN5.36), `chatty.py` (AC-CN0.13) and `titles.json` (AC-CN5.34). A test fails if a file under `bad_examples/` is named by no test.

### On-purpose breaks

Each was put into `server.py`, seen to fail a test, and taken out again.

| Break | Tests that failed |
|---|---|
| The server bound to every interface | The source rule (2), and the listening test (1) |
| `/api/health` answered before `admit` | 2 |
| The guard's headers not sent | 3 |
| The request's path in the log line | 2 |
| The token in `/api/health` | 1 |
| A static name read from the folder and not from the list | 1 |
| The standard library's own error page left in | 2 |
| A `print` of the path in the handler | 1 |

The first break, run through the listening test, bound a free port of this Mac on every interface for under a second. It was this session's own trial and no test does it.

### Choices made in this wave

Each is where the documents left a choice open. The spec's wording is given where it decided.

1. **The page file in wave 1 is a shell.** `CN14` needs a page for the token, and `CN40` of wave 4 builds the page and starts from "an empty page". So `static/index.html` holds a head and an empty body. The token goes into `<meta name="ldatm-console-token" content="">`. A page file without that tag, exactly once, stops the server at its start.
2. **`index.html` is not in the static list,** so `/static/index.html` answers 404 and the page is served at `/` only. The list is the plain files directly in `static/` with one of five endings (`.css`, `.mjs`, `.svg`, `.png`, `.json`). A link, a folder and a hidden file are left out. The list is made at start; a file's bytes are read when it is asked for.
3. **"The server's own" origin** (row 2) is `http://127.0.0.1:<port>` or `http://localhost:<port>`, with the port the server listens on. Row 1 checks the Host's name and not its port, as DR-CN2 words it.
4. **"A folder directly under the runs root"** (row 5) is an entry of the folder's own listing with exactly that name, which is a folder and not a link. So `..`, a link to a folder, and the same name in other capitals are `run_unknown`.
5. **The ninth stream is refused** (row 10). AC-CN0.8 says "more than eight"; DR-CN13 says 8 and `CN32` says the ninth gets 429. The guard reads a count the server keeps, `open_streams`. Nothing counts yet: wave 3 does.
6. **A command's body.** Its declared length is checked before a byte is read. A length that is missing, a word or below zero is read as no body, which is `invalid_json`. JSON nested too deep for the parser is `invalid_json`.
7. **Every method goes through the guard,** one the server never heard of included: it answers 405, not the standard library's 501. A request the standard library can't parse answers `{"error": "bad_request"}` with the headers. A route that raises answers 500 with `server_error`. Those two words are not in DR-CN2, which lists the guard's refusals only.
8. **A refused command's body is read and dropped after the reply,** up to 64 KB, so the reply isn't lost when the connection closes on unread bytes.
9. **A log line** is `<time in UTC> <route name> <status>`. Where no route was reached, every refusal among them, the name is `-`. A connection that breaks logs `- dropped`.
10. **Seven numbers beside DR-CN13's eighteen,** by AC-CN5.35 ("every number a check uses"): a run id's 200 characters, the token's 32 bytes, the start mark's 4 bytes, ports 8100 and 9100, the console's port 54714 of sheet item D1, and one that is new: 3 seconds as the longest a port-reading command may take.
11. **FF-32.17's second half is narrower than its words.** "No other file of the console holds one of them as a literal" is checked over the server's and the page's modules, not over the tests. A limit of two digits or more is caught anywhere, in each unit a file might write it in. A single digit (2, 3, 5, 8) can't be told from a count, so it is caught only as the value of a constant or of an argument named like a time or a cap. The review session should judge this.
12. **The ports notice.**
    - Two commands, as the access rule's row 2 says: one `lsof` for both ports, in its field form, and the firewall tool's `--getglobalstate`.
    - A port "answers on the network" when it listens on any address that is not this Mac's own. That covers every interface, and one network address too.
    - AC-CN0.14 gives no words for "not known". The line is "Whether the device's ports answer on the network is not known."
    - Either reading failing gives "not known", even when the other one alone would say closed. That is AC-CN0.14, word for word.
    - A firewall state of 1 or 2 is on.
    - The sample outputs were written by hand from what the two tools are known to print. They were not checked against the real tools on this Mac, by the hard limit. If a real output differs, the page says "not known".
13. **The server reads the ports once, when it starts,** and keeps the result in memory. `ConsoleServer.read_ports()` reads again; wave 6 calls it when Live is turned on.
14. **`--serve` is required.** Without it the command prints one line and exits 2. `--port` defaults to `PORT`, then 54714. With `--serve` it prints `{"serving": "http://localhost:<port>/"}`.
15. **`make_server` has no default for the command runner.** Only `main` hands in the one that starts real commands, and a test fails if a test file names it.
16. **A test's title is the first line of its docstring** (Python) or its name (Node). A test that holds a fitness function starts with its id and "(ADR 0032)". Other tests start with their criterion.
17. **The viewer's folder is on the server's import path from wave 1,** as the plan's §3 says, though nothing imports the viewer until wave 2.

### The helper change (`CN17`)

- `intake_form.py`: the capability set gains `"wda_binding_ip": "127.0.0.1"`, and the provision probe's script gains `opts.set_capability("appium:wdaBindingIP", …)`. The set's other keys are in the same snake case.
- `author_observe_act.py`: the authoring boot's script gains the same line.
- One selftest case in each. Each runs the helper's own boot script against stand-ins for the Appium client and reads what the session is sent. The stand-ins are one function, `_selftest_sent_capabilities`, in `intake_form.py`, which both cases use.
- `set_capability` and its `appium:` prefix were read in the installed client's source (version 6.1.6), read-only. Nothing was run against it.
- The two files changed by 110 added lines and no removed line. No other file of the helpers' folder changed.

### The owner's two files (`CN19`)

`.sdd/binding.toml`, line 9, is now the text of sheet item D2:

```toml
test_gate          = "python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py && env -u ANTHROPIC_API_KEY -u CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CONFIG_DIR=\"$(mktemp -d)\" npm --prefix tooling/ldatm-app test && python3 -B tooling/ldatm-app/viewer/test_build_viewer.py && python3 -B tooling/ldatm-app/console/run_tests.py"
```

`.github/workflows/ldatm-selftests.yml` has the step of sheet item D3 after "Run the Author app's tests":

```yaml
      # The console's tests (spec ldatm-console). No key, no device, no browser.
      - name: Run the console's tests
        run: python3 -B tooling/ldatm-app/console/run_tests.py
```

Each file differs from before by that text and nothing else. Line 3 of `.sdd/binding.toml`, a comment that lists what `test_gate` chains, does not name the console's tests; it is not in the sheet's text, so it was left.

### The hard limits at this commit

- `tooling/ldatm-app/package.json` and the lock file: empty diff.
- `tooling/ldatm-app/src/`, `test/`, `prompts/` and `viewer/`: empty diff.
- The helpers' folder: `intake_form.py` and `author_observe_act.py` only, for `CN17`.
- `.claude/launch.json`, the access rule, the spec, the plan and every ADR: empty diff. This task list changed by the tasks' marks and this record; `OG9`'s row is as it was.
- No file names a provider or a model. No fixture holds a secret's value. No test reads the subjects workspace or a run folder, and none starts a real port-reading command.

### Parked

None.

### For the owner

1. **`OG9` is out of date.** The stage runner's code is built, on the branch this unit is stacked on. `OG13` still needs your word before C4.
2. **The replay script's session does not carry the capability.** `CN17` covers the two helpers the accepted task names. The script `author_stamp.py` stamps opens its own session with its own options. If a replay's session is the one that starts WebDriverAgent, the control port is bound as before. Adding the line there changes a third helper file and every script stamped after it.
3. **`CN17` changed three lines, not two,** for the reason in finding 11.
4. **The eval version is yours to cut.** Wave 1 changed two helpers. Sheet item C1 has the first cut after C0 and C1 are built, before the live run. No file of the subjects workspace was touched.
5. **Whether the capability closes the port is still your probe** (`lsof` on port 8100, sheet item G0-2), and whether the two real commands print what the samples assume shows at the console's first start.

### What wave 2 must know

1. **Run the console's tests by `python3 -B tooling/ldatm-app/console/run_tests.py`.** They are in `test_gate` now.
2. **A route is a row of `ROUTES` in `server.py`:** a name, a method, a path with `<run>` or `<name>`, and a handler `(server, request, names) -> Reply`. `test_the_route_table_is_c0s` holds the list of rows; add each new row there. Stand-in routes for later steps are in `tests/test_server.py`.
3. **Only `_send` writes a reply,** and a source rule holds that. The stream of wave 3 needs its own writer; extend the rule with it, and keep the guard's headers on it.
4. **Wave 3 counts streams.** `server.open_streams` is a plain number the guard reads. Taking a place and checking the cap must be one step, or two streams can pass the check together.
5. **A new number goes into both limits files.** In the server's and the page's modules, write 200 and 500 as `http.HTTPStatus` names, and a percentage's 100 as a name in the limits files: the literal rule refuses each.
6. **A new fitness function's id goes into `BUILT`** in `tests/test_source_rules.py`, with a test on a bad example under `tests/bad_examples/`.
7. **The page's half of AC-CN0.14 has no task row.** `GET /api/health` gives `ports.line`. Wave 4's page should show it when it is not null, and wave 6 should call `read_ports()` when Live is turned on.
8. **No request has a time limit.** A client that declares a body and never sends it holds one thread until it closes. Only a page that already holds the token can do that to a command.
9. **`tests/bench.py`** has `Served`: a server on a free port with a temporary subjects root, its log lines kept, and `ask` and `command`.
10. **The findings 8 and 9 above** are what the fixture folders of `CN20` and the stage table of `CN22` are written from.


## Wave 2's record (2026-12-20)

Written by the build session of wave 2. Tasks `CN20` to `CN26` and the gate `CN29` are done. Two things are parked, both because the real files can't give what the spec's wording asks; neither stopped a task. This wave starts step C1: eighteen fixture run folders, and the projection from a run folder to console rows. There is still no page to look at and no route that serves a row. No live run was made, no package was added, and no question was put to the owner.

### Where the work is

- **Branch:** `claude/track-c-wave2-d97a4e`, cut from wave 1's commit `645c809`.
- **One commit** for the wave. Nothing is pushed.

### The gates

All were run with no key, on this Mac. "Before" is `645c809`, before any task. "After" is the wave's commit.

| Check | Before, at `645c809` | After |
|---|---|---|
| The helpers' selftests | PASS, 16 helpers | PASS, 16 helpers |
| `npm test` | 743 tests: 741 pass, 0 fail, 2 todo | The same: 743, 741 pass, 0 fail, 2 todo |
| The viewer's tests | 41, `OK` | 41, `OK` |
| The console's tests, `run_tests.py` | PASS: 73 Python tests and 2 page tests in one file | PASS: 127 Python tests and the same 2 page tests |
| `check_gate` | Exit 0: 12 families, 0 drifted | The same |
| `npm run typecheck` | Exit 0 | Exit 0 |
| The docs lint | 2 bundles, 0 warnings, 0 failures | The same |

`npm ci --ignore-scripts` left `package.json` and the lock file unchanged. The 54 new Python tests: 9 for the fixtures, 29 for the projection, 8 for the stage table, 4 for the words, 4 for the golden rows. The console's tests now take about 14 seconds; about 6 of them are one test that feeds the projection some 7,000 files of other shapes.

### What was built

All under `tooling/ldatm-app/console/`.

| File | What it holds |
|---|---|
| `fixtures/runs/` | The eighteen run folders of the plan's §3: 109 files, written by hand. `fixtures/README.md` says what each is |
| `fixtures/golden/` | One file of rows for each folder: 205 rows, written by hand |
| `tests/pictures.py` | The script that makes each folder's screens, one colour each, in a test's copy. No picture is committed |
| `project.py` | `read`, one read of a run folder; `project(run_dir, answers)`, the rows in order; `page_answers`, the real probe; `loopback`, the address check |
| `stage_state.py` | `stages(facts, retry_open)`: five stages, each in one state of DR-CN3, from rows or from files |
| `words.py` | DR-CN5's map, the plan's §4, the sentences, and what each wait asks |
| `limits.py`, `static/limits.mjs` | Two more numbers: `ROW_VALUE_BYTES` (65,536) and `PAGE_PROBE_TIMEOUT_MS` (250) |
| `tests/bench.py` | `RUNS`, `GOLDEN`, `FOLDERS`, `copy_of` and `Copies`: a temporary runs root with every fixture copied and its pictures made |
| `tests/test_fixtures.py`, `test_project.py`, `test_stage_state.py`, `test_words.py`, `test_golden.py` | The wave's 54 tests |
| `tests/bad_examples/golden_drift.json`, `row_holds.json` | The bad examples of FF-32.9 and of the row rule |

**FF-32.9** is in `BUILT`. Its test is `test_the_golden_rows` and its bad-example test is `test_the_golden_rows_bad_example`, both in `tests/test_golden.py`.

### The eighteen folders

| Folder | What it is for |
|---|---|
| `app-author-running` | An app run in the Author stage: thinking, three turns, a refused call, four device steps. The folder most row kinds are first checked on |
| `app-ask-open` | A wait that is open: one ask, its form's address, the page answering or not |
| `app-ask-answered` | An ask answered over three turns: free text, asked again, confirmed; then the run went on |
| `app-review-open` | A review wait of three items, and a stamped script |
| `app-pass` | The `pass` ending; a step joined to its call by the result's reference |
| `app-failed-cap` | The `failed` ending: the limit of turns |
| `app-infra` | The `infra` ending: the device stopped answering |
| `app-crashed` | The `crashed` ending: the runner stopped on an error |
| `app-refused` | The `refused` ending: the entry check named a rule and no model call was made |
| `app-replay-failed` | A verdict of fail: step 3 of 6 missed, with the log's cause |
| `skill-path-authored` | A skill-path run with no events file: every row from the files, a walkthrough that was done |
| `skill-path-ask-open` | A skill-path run stopped at a signed question, with no meta file |
| `android-author-running` | An Android run. Its intake's provisioning is `deferred_android` |
| `intake-waiting` | Only the Glance form's state file and its token: the approval wait read from the files |
| `damaged` | A row of an unknown type, a row of an unknown schema, a cut last line, and a step whose screen isn't there |
| `runner-made` | A run the stage runner made: intake rows before the run card, and rows for replay and report. It also holds `runner-checkpoint/` and `runner-stop.json`, which the projection must not open |
| `walkthrough-needed` | The first wait read from the files alone |
| `retry-waiting` | The second: a wait only while the retry page answers |

Every value in them is made up: the agents are `ldatm-app/example`, `coding-agent` and `ldatm-app/runner`; the models are `model-x`, `model-y` and `none`; the app is `/subjects/apps/Notes.app` or `notes.apk`; a token file holds `made-up-…-not-a-secret`. `intake-approved.sha256` is the hash of the folder's own `intake.json`, a stand-in and not the helper's own hash. A test holds that no file names this Mac's home folder, a `/Users/` path or a secret-like value.

### How the golden rows were written

By hand, in two steps, and never from the code's output.

1. The rows of each folder were typed from the fixture folder itself, DR-CN3, DR-CN4, DR-CN5 and the plan's §4: every key, time, order key, state, fact, word and sentence. A short script outside the repository held the typed values and wrote them as JSON, one row a line. It imports nothing of the console.
2. `test_the_golden_rows` then compared the projection with them. It found **two differences, and both times the code was wrong:**
   - **A row with no time sorted before the row that led to it.** A waiting stage's row took the time of the newest row before it and then won the tie by its rank. By DR-CN4 rows are shown by `order`, so a waiting Replay chip sat above the last device step. Fixed in the code: a row with no time of its own now sorts after every timed row of that time (choice 4).
   - **A files-only Author stage with no meta file had no start,** so its row came after its own steps. Fixed in the code: its start is the first time in the step file.

   After the two fixes the eighteen files matched with no change to a golden value.

The test that feeds the projection files of other shapes then found two places where a value of an unexpected shape raised an error, and one case where the run's row was not first. Reading the code for the same fault found seven more places. All were fixed in the code, and the golden rows still match.

### The two differences wave 1 found

- **`deferred_android`.** It counts as provisioned, so an Android intake reads `done`. DR-CN3's words are "approved and provisioned", and it names the stage runner's DR-SR1 as its source; the runner's route counts `ready` and `deferred_android` (`src/runner/route.ts`), and the intake helper writes `deferred_android` when it defers. `pending`, `failed` and any other word are "not ready": the intake reads `running`, or `needs_you` while the retry page answers. No spec text was changed and nothing is parked.
- **The replay log's shape.** The log has one line for each replay run, each with a `steps` list. DR-CN3's "fewer rows than the profile asks" counts **lines**, as the helpers' own contract check does: `single` is 1 and `rehearsal` is 20, and a line marked `replay: false` is not counted. Those two numbers are in `stage_contract.py` and not in the contract table, so `stage_state.py` holds a copy and a test compares it with the helper's text. DR-CN4's `replay` row is one row for each entry of a line's `steps`. **One part can't hold and is parked:** the words and the screen of a replay step (below).

### Choices made in this wave

Each is where the spec, the plan or the task list left room.

1. **The probe is handed in.** `project(run_dir, answers)` takes a function that says whether a page answers at an address. The rows are a pure function of the files and of what it says. The server's own probe is `page_answers`: it connects to `127.0.0.1` at the address's port, waits at most 250 ms, and asks nothing for an address that is not this Mac's. The golden rows are for a probe that says yes.
2. **Keys.** `run`; `stage:<name>`; `turn:<seq>`, `thinking:<seq>` and `refusal:<seq>` by the events row's sequence number; `step:<line>` by the line of the step file; `wait:<kind>:<id>:<turn>` and `answer:<kind>:<id>:<turn>`; `file`; `replay:<run>:<n>` by the line of the log and the step's place; `ending`; `note:unread` and `note:no_events`.
3. **Fields beyond the common six.**

   | Kind | Fields |
   |---|---|
   | `run` | `run_id` (the folder's name), `app` (the file name of the app's path), `platform`, `device`, `version`, `agent`, `loop`, `model`, `fixture`, `started_at` |
   | `stage` | `state`, `fact`, `reason`, `class`, `rules`, `ms`, `ended_at`. `at` is the stage's start |
   | `turn` | `part`, `turn`, `segment`, `text`, `cut`, `stop_reason` |
   | `thinking` | `part`, `turn`, `segment`, `text`, `cut`, `sentences` |
   | `refusal` | `part`, `turn`, `segment`, `tool`, `refusal`, `fields` |
   | `step` | `n`, `verb`, `detail`, `result`, `settle_s`, `before`, `after`, `missing`, `target` (`id`, `text`), `box`, `call_id`, `turn` |
   | `wait` | `wait` (the kind), `id`, `turn`, `form`, `opened_at`, `asked`, `address`, `served`, `state`, `answered_at` |
   | `answer` | `wait`, `id`, `turn`, `answer`, `words`, `asked_again` |
   | `file` | `name`, `steps` |
   | `replay` | `run`, `n`, `of`, `words`, `result`, `cause`, `screen` |
   | `ending` | `ending` (the kind), `word`, `reason`, `class`, `rules`, `words`, `sentence`. `stage` is the stage it ended in |
   | `note` | `what`, `counts`, `text` |

4. **The order key** is `[seconds since 1970, a rank, a line]`. The ranks: run 0, stage 1, the events file's rows 2, step 3, wait 4, answer 5, file 6, replay 7, note 8, ending 9. A row with no time of its own (a waiting stage, a replay step, a note) takes the newest time among the rows of its stage and of the stages before it, and its rank becomes 10 for each stage's place plus 10 plus its kind's rank, so it sorts after what led to it and a later stage's row sorts after an earlier stage's. The run's row is always first. The ending's time lends itself to no other row.
5. **A time that can't be read** leaves `at` empty; the row is then placed as a row with no time.
6. **A stage's state from rows** reads only the four stage rows: `stage_started`, `stage_ended`, `paused`, `resumed`. `check_unavailable` is "on entry", so a refusal, only for the Author stage and only when its segment holds no row between its start and its end; otherwise it is an infrastructure stop.
7. **An intake with no approval mark is `waiting`,** as DR-SR1's row 3 reads `intake-approved.sha256`.
8. **Replay is `done`** when the log is complete, or when a log is there with both verdict files. After a failed Author stage, Replay is `skipped` ("the Author stage failed") once a verdict is there, and `not_reached` before. That is how DR-CN3's `skipped` row and AC-CN1.16 both hold.
9. **The Author stage's fact** is "N model turns, N device steps, N questions". Model turns are the sum of `usage.turns` over the stage's end rows; device steps are the observe and act lines of the step file; questions are the distinct ask ids. A skill-path run has no count of model turns, so its fact has the other two.
10. **A step is joined to its call** by the result row's `ref` (the step file and a line) where it has one. No row of today's app code writes `ref`, so the fallback does the work: the call of the same tool whose time, from its call row to its result row, holds the line's time. A line with neither has no call.
11. **A step's words.** Observe: "N elements seen". Act: the gesture and the target's words on the screen seen before it, as `tap "New note"`. A typed value is never read: the detail says `type [typed] into "Title"`. An act's screen before is the last screen seen before it; its screen after is the next one seen before the next act. A screen's name is kept only when it is a picture directly in the run's `sources` folder.
12. **A wait's state has two values,** as DR-CN4 says: `open`, and `answered` for any wait that is no longer open. `answered_at` is empty where no file or row says when. An ask gives one wait for each turn of its form. The address is in the row only while the wait is open and only when it passes AC-CN1.37; it stays in the row when the page doesn't answer, with `served` false.
13. **The approval has no answer row.** DR-CN4 reads an answer from a form's answer file, and the Glance form has none; the Intake chip's fact says "approved by a person". Read from the files alone, the approval is a wait only while it is open.
14. **A needed walkthrough stays as an answered wait** once the trace is there. **The retry wait is a row only while its page answers,** as DR-CN4 says; the helper never removes `unreachable-choice.json`, so the file alone can't say the page is open.
15. **A review's answer row holds the decision and the reason,** and not the reviewer's name.
16. **The ending** is the first stage that ended, else the report's verdict. `PASS_WITH_DEVIATION` is a pass under its own word. `AMBER`, or any other verdict that is not a pass, is shown as failed in Replay with the verdict's word, so nothing that is not a pass is drawn as one. DR-CN5 names only pass and fail. See "For the owner".
17. **A files-only failure's class** comes from the contract table, with its code.
18. **No row holds a text longer than 16,384 characters.** A longer one is cut and ends with ` […]`. Four bytes a character at most, so no value passes 64 KB.
19. **A replay line marked `replay: false` is left out,** as the report leaves it out.
20. **The rule for what a row never holds** (`row_problems` in `tests/test_golden.py`): no key named like a token, a secret, a password, a credential, a cookie or a call's input; no bytes; no value over 64 KB; no value that starts like a picture or a page source.

### A test of wave 1 that changed

`test_titles_bad_example` in `tests/test_source_rules.py` checked its bad example against `BUILT`. Adding FF-32.9 to `BUILT`, which this wave owes, made it expect one more line. It now checks the bad example against the four ids wave 1 built, written out. One line changed and one comment was added; no other earlier test changed.

### Parked

1. **DR-CN3's `needs_you` from rows: "The last row of the stage is `paused`."** The app writes a `paused` row and then a `stage_ended` row with outcome `paused` (`src/runner/with-contract.ts`, `src/stages/author.ts`), so the last row of a paused stage is the end row, and no row of DR-CN3's table names that outcome. Built as: the last stage row is `paused`, or is the `stage_ended` row with outcome `paused` that follows it. The spec's text was not changed. The words need the owner's correction.
2. **AC-CN5.11 and DR-CN4's `replay` row: "the words of the step" and "that step's screen".** A line of `replay-log.jsonl` holds, for each step, `authored_rung`, `resolving_rung`, `amber` and `missed`. It holds no words, no result of its own, no cause of its own and no screen; a failed line names one page source, which a row must not hold. So `words` and `screen` are empty in every replay row, a step's result is read from `missed` and `amber`, and the cause is the line's. Showing the words needs either the helpers to write them or a rule that joins a replay step to an authored step. Neither is this unit's to decide.

### The hard limits at this commit

No live run. `package.json` and the lock file: empty diff. `src/`, `test/`, `prompts/`, `viewer/` and the helpers' folder: empty diff. `.sdd/binding.toml`, the CI workflow, `.claude/launch.json`, the access rule, the spec, the plan and every ADR: empty diff. Nothing from a run folder or the subjects workspace is in the repository, and no test reads either. The console's code writes nothing under a runs root. No provider and no model is named in any file of this wave.

### For the owner

1. **DR-CN3's `needs_you` wording** (parked 1) doesn't match the order the app writes its rows in.
2. **A replay step has no words and no screen in the log** (parked 2), so AC-CN5.11 can be met only in part today.
3. **A verdict of `AMBER` or `PASS_WITH_DEVIATION`** has no row in DR-CN5 (choice 16).
4. **The folder is trusted.** The projection opens files by the names the helpers use, inside the run folder. It does not check that such a name is a plain file and not a link to somewhere else. `CN33` checks links for screens; nothing checks them for the JSON files.

### What wave 3 must know

1. **Call `project.project(run_dir, project.page_answers)`.** One call reads every file of the folder again; nothing is kept between calls. `project.read` gives the `Facts` if a caller wants them without rows.
2. **A row can vanish between two calls.** The retry wait is there only while its page answers; the two notes come and go with what the reader finds; a wait's `served` and the Intake chip's `needs_you` for a retry depend on the probe and not on a file. The publisher must take a key away, not only add and replace, and must project a run with an open wait again even when no file changed.
3. **A row with no time moves.** A waiting stage's row and a replay step's row take the time of the newest row before them, so their `order` changes as the run goes on. Publish them again under their keys.
4. **A rows-based stage stays `needs_you` after its answer file lands,** until the `resumed` row is written. The wait itself reads `answered` at once.
5. **Show a link only when `address` is not empty and `served` is true** (AC-CN1.37, 1.38).
6. **`box` is empty in every step row.** `CN33` fills it from the page source. `target` has the element's id and its words.
7. **A step's key is its line in the step file as `read_lines` returns it,** which skips a line that can't be parsed. A step file with a damaged line in the middle would shift the keys after it. The viewer's reader gives no line numbers, and the viewer's code is not this unit's to change.
8. **The `ending` row's `sentence` is the one sentence** for the chip, the "Running now" line, the final block and the run list (AC-CN5.9).
9. **The fixtures are copied for every test.** Use `bench.Copies()` for all eighteen or `bench.copy_of(name, into)` for one. A test that needs a served page for a wait can open a listening socket of its own on `127.0.0.1`: the source rule on listening covers the console's own modules, not its tests.
10. **A new server module must keep to the literal rule:** 1000, 65536 and the like are names. `project.py` writes the highest port as `0xFFFF`.
11. **`stage_state.PROFILE_RUNS` is a copy** of the helpers' two numbers, and a test fails if the helper's line changes.

## Wave 3's record (2026-12-21)

Written by the build session of wave 3. Tasks `CN30` to `CN36` and the gate `CN39` are done, with one thing parked: **the four new routes are built and tested, and are not yet in the table the server serves.** Putting them there makes two of wave 1's tests fail, and this session may not change those tests' assertions. The four lines that switch the routes on are under [Parked](#parked-2). This wave serves the rows: the publisher, the poll, the stream, the screens, the run list, the "Running now" state, and the proof that the console writes nothing. There is still no page to look at. No live run was made, no package was added, and no question was put to the owner.

### Where the work is

- **Branch:** `claude/track-c-wave3-b42459`, cut from wave 2's commit `de462ff`.
- **One commit** for the wave. Nothing is pushed.

### The gates

All were run with no key, on this Mac. "Before" is `de462ff`, before any task. "After" is the wave's commit.

| Check | Before, at `de462ff` | After |
|---|---|---|
| The helpers' selftests | PASS, 16 helpers | PASS, 16 helpers |
| `npm test` | 743 tests: 741 pass, 0 fail, 2 todo | The same: 743, 741 pass, 0 fail, 2 todo |
| The viewer's tests | 41, `OK` | 41, `OK` |
| The console's tests, `run_tests.py` | PASS: 127 Python tests and 2 page tests in one file | PASS: 182 Python tests and 12 page tests in two files |
| `check_gate` | Exit 0: 12 families, 0 drifted | The same |
| `npm run typecheck` | Exit 0 | Exit 0 |
| The docs lint | 2 bundles, 0 warnings, 0 failures | The same |

`npm ci --ignore-scripts` left `package.json` and the lock file unchanged. The 55 new Python tests: 16 for the publisher and the rows route, 13 for the stream, 10 for the screens and the boxes, 11 for the run list, 2 for the write-nothing check, and 3 in the source rules. The 10 new page tests are the "Running now" state's. The console's tests now take about 25 seconds. About 7 of them are the write-nothing check, which makes 365 requests; no test waits on a real clock but the one named below.

**The one real-time test** is `test_a_row_reaches_an_open_stream_within_a_second` in `tests/test_stream.py` (AC-CN1.13). It has a cap of two seconds. Every other test hands in its clock and steps it by hand.

### What was built

All under `tooling/ldatm-app/console/`.

| File | What it holds |
|---|---|
| `publish.py` | `Publisher`: for each run that is asked about, the rows as last read and the list of what was published. `stamp`, `read` and `changed` say whether a folder must be read again. `frames` is a stream's frames |
| `screens.py` | `picture`, the bytes of a saved screen a row names, or nothing; `screen_box`, a screen's size from a page source; `percent`, a marker's box |
| `run_list.py` | `RunList.listing()`: the run folders, each run's line, the order, and the run to open |
| `static/now.mjs` | `runningNow(rows, nowMs)`: the "Running now" state. `span(ms)`: a time as `m:ss` |
| `server.py` | The four handlers and `C1_ROUTES`; a reply that is a stream; `take_stream` and `give_stream`; a clock, a probe and a pause that a test can hand in |
| `project.py` | A step row's `box`, which wave 2 left empty |
| `limits.py`, `static/limits.mjs` | Three more numbers: `UNWATCHED_RUN_S` (300), `PERCENT` (100) and `PERCENT_PLACES` (3) |
| `tests/pictures.py` | Two hand-written page sources, a phone's and a tablet's, that a test can put into its copy. No fixture folder gets one unasked, so the golden rows are as they were |
| `tests/test_publish.py`, `test_stream.py`, `test_screens.py`, `test_run_list.py`, `test_writes_nothing.py`, `now.test.mjs` | The wave's tests |
| `tests/bad_examples/own_stream.py`, `writing_route.py`, `writes.py` | The bad examples of the stream writer's rule, of FF-32.4 and of FF-32.5 |

**FF-32.4 and FF-32.5** are in `BUILT`. FF-32.4's tests are `test_every_route_leaves_the_runs_root_as_it_was` and `test_a_route_that_writes_bad_example` in `tests/test_writes_nothing.py`. FF-32.5's are `test_no_write_call` and `test_no_write_call_bad_example` in `tests/test_source_rules.py`.

### The routes

`server.C1_ROUTES` holds the four. Every one is a `GET` behind the guard, so each also refuses what DR-CN2 refuses: a foreign Host name or origin with 403, another method with 405, and a `<run>` that is not a folder directly under the runs root with 404 `run_unknown`. A test serves them with `routes=srv.C0_ROUTES + srv.C1_ROUTES`.

| Route | What it serves | What it refuses |
|---|---|---|
| `GET /api/runs` | `{"runs": [line, …], "open": run id or null, "total": N}`. `total` counts every run folder; `runs` holds the newest 100 and every run that needs a person. A line is under [the run list](#the-run-list) | Nothing of its own. A runs root that is not there gives an empty list |
| `GET /api/runs/<run>/rows` and `?after=<cursor>` | `{"start": start mark, "cursor": "<start mark>.<count>", "more": true or false, "events": […]}`. An event is `{"event": "reset", "data": {}}`, or `{"id": cursor after it, "event": "row", "data": the row}`, or `{"id": …, "event": "gone", "data": {"key": …}}`. At most 2,000 rows and removals in one reply; `more` says to ask again with `cursor` | Nothing of its own. A cursor it can't use is answered with `reset` and every row, not with an error |
| `GET /api/runs/<run>/stream` | 200 as `text/event-stream`, with no length. The same events as frames: `id:` (not for `reset`), `event:`, `data:` on one line. `: keep-alive` when nothing else was sent for 15 seconds. The cursor is the `Last-Event-ID` header, else `?after=` | The ninth stream: 429 `too_many_streams` |
| `GET /api/runs/<run>/screen/<name>` | 200 as `image/png`: the bytes of `sources/<name>` | Everything else: 404 `file_refused` |

**A page folds the events in order.** `reset` means "drop what you hold for this run". `row` replaces the row with that key, or adds it. `gone` takes the key away. A page that was away sends the last id it saw and gets only what came after. `reset` comes first in a reply whenever the reply starts at the run's first row: with no cursor, with a cursor of another start, with one that can't be read, and with one from before the run left the server's memory.

### The ways around the screen route

Each was tried against a served copy of a fixture, and each is held by a test in `tests/test_screens.py`. An audit hook shows that no refused file was opened.

| Tried | Result |
|---|---|
| `..` in the name: `..`, `%2e%2e`, `..%2F..%2Fintake.json`, `..%2Fsources%2Fobserve-0001.png`, `%2E%2E%2Fintake.json`, `..%5Cintake.json` | 404 `file_refused` |
| An absolute name: `%2Fetc%2Fhosts`, a real file's whole path encoded, `%2F%2Fetc%2Fhosts` | 404 `file_refused` |
| An encoded separator or an odd end: `sources%2Fobserve-0001.png`, the same encoded twice, a trailing `%2F`, a `%00` at the end and in the middle | 404 `file_refused` |
| The right name written another way: `%6fbserve-0001.png`, `observe-0001%2Epng`, a trailing space, `;x`, a trailing dot, `:Zone` | 404 `file_refused`. The name is taken as written and never decoded |
| A name that differs only by case: `OBSERVE-0001.PNG`, `Observe-0001.png`, `observe-0001.PNG` | 404 `file_refused`, on a disk that would have opened the file under any of the three |
| A file no row names: another picture in `sources`, the page source, `intake.json`, the step file, a missing number, `.png`, `a.png` | 404 `file_refused` |
| A real separator: `../../intake.json`, `/etc/hosts`, `sources/observe-0001.png`, `a/../observe-0001.png`, an empty name | 404 `not_found` from the guard: the path is no row of the table |
| Another run's screen by this run's name; a run that isn't there; `..` as the run | 404 `file_refused`; 404 `run_unknown`; 404 `run_unknown` |
| A named screen that is a link to: a file outside the runs root, another run's screen, a file of the run that is not a screen, a picture of the run outside `sources`, a token file, nothing, itself | 404 `file_refused` each, and the file it leads to is not opened |
| A link to a link that leads outside; a link by a relative name that leads outside | 404 `file_refused` |
| A second hard name for a file outside, which is no link and can't be followed | 404 `file_refused`, by its count of names |
| The whole `sources` folder as a link to a folder outside | 404 `file_refused` |
| A named screen that is missing, is a folder, or does not start as a picture | 404 `file_refused` |
| A link inside `sources` to another screen inside `sources` | Served. It stays inside the folder |

The red: a route that opened the name it was given answered 200 with the bytes of the file outside.

### The run list

A line of `GET /api/runs` always holds the same fifteen names:

`run_id`, `app`, `platform`, `device`, `version`, `started_at`, `stage`, `state`, `group`, `needs_you`, `waits`, `waiting_since`, `ending`, `sentence`, `unreadable`.

- `group` is `needs_you`, `going`, `ended` or `unreadable`, and the list is in that order, the newest first inside each. A run is placed by `started_at`; a run with no start time in any file is placed by when a file of it last changed.
- `stage` and `state` say where the run is: where it ended, with the ending's kind as the state; else the stage that waits for a person; else the stage that is running; else the next stage to run, with the state `waiting`.
- `waits` is the open waits, each `{"key", "kind", "since"}`. `waiting_since` is the oldest `since` that is a time.
- `ending` is the ending's kind and `sentence` its one sentence, the same as the `ending` row's (AC-CN5.9).
- A folder that can't be listed, or whose files the projection can't take, has `unreadable: true`, the state `unreadable`, and nothing else but its id.
- `open` is the run that needs a person the longest; else the newest run that is going; else the newest run. A wait with no known opening time counts as shorter than any wait with one.

The runs root is listed again at most every five seconds. A run whose files and form pages are as they were is not projected again.

### Choices made in this wave

Each is where the spec, the plan or the task list left room.

1. **One list of events for the rows route and the stream.** Both are made by `Publisher.after`. The cap of 2,000 counts rows and removals; the `reset` marker is not counted.
2. **A removal is an event of its own, `gone`,** with the row's key. Wave 2's point 2 asked for it; DR-CN1 names only rows.
3. **"Changed files only" is decided for the folder, not for each file.** A run is read again only when a name, a size or a change time in its folder, its `asks` folder or its `sources` folder differs, or a form's page answers differently. Then the projection reads the folder whole, as wave 2 built it. Nothing under `runner-checkpoint` is looked at.
4. **Every stream of a run looks at the same moments.** A reply says how long until the folder is looked at next, so a row reaches each open stream within one step of the poll.
5. **A run nobody asked about for five minutes leaves the server's memory** (the plan's §3). Its count stays, so its ids go on, and a page that comes back gets `reset` and every row.
6. **The stream takes `?after=` as well as `Last-Event-ID`.** The header wins. A page's first stream can then start from a cursor the rows route gave it.
7. **The guard's row 10 still only reads the count.** The check and the taking of a place are one step in `ConsoleServer.take_stream`, under a lock, called in `_serve` before the route. It answers the same 429. `give_stream` is in a `finally`.
8. **One writer of the status and the headers.** `_send` writes them for both kinds of reply and then calls `_stream` for the frames. The source rule now fails on any other write to the connection, and has a bad example.
9. **`<name>` of the screen route is the picture's file name alone.** A row names `sources/observe-0001.png`; the page asks for `observe-0001.png`.
10. **More is checked for a screen than the spec names.** The resolved file must be a plain file directly in the run's own resolved `sources` folder, must have one name on the disk, and must start as a picture. Every refusal of the route is 404 `file_refused`, so a caller can't tell a missing file from a refused one.
11. **A box is `{"left", "top", "width", "height"}`,** each a percentage to three places. The element's box is the step file's, in the observe line the act refers to. The screen's size is the box of the first element of that screen's page source that has one. Where either is missing, or the element is not wholly on the screen, `box` is empty: no size is assumed.
12. **The page source is read by the standard library's parser, up to the first element with a box,** and a source with a document type declaration is not read at all.
13. **The "Running now" state is a module of the page, `static/now.mjs`,** and not a field of a row. A run turns quiet with no new row, so the page must work the state out again as its own clock moves; the projection is pure of the time. The plan's `view-now.mjs` draws what it returns.
14. **What `runningNow` returns:** `{state, stage, since, ms, sentence}`. `since` is the moment the shown time counts from, as the rows write it, and `ms` is that time. Running: since the stage started. Needs you: since the oldest open wait opened. Quiet: since the newest record. Finished: `since` is the ending's time and `ms` is how long the run took. Idle: both empty.
15. **The order of the five states:** an ending gives finished; else an open wait or a stage that needs a person gives needs you, however long it has waited; else a running stage gives running, or quiet when the newest time in any row is 120 seconds old or more; else idle. A run between two stages is idle, with "Nothing is running. Report is next."
16. **The quiet sentence is said as a guess:** "Quiet in Author: no new record for 2:01. The run may be slow, or it may have stopped." The moment is in `since`, for the view to write as a time of day.
17. **"No new record" is read from the rows' times,** not from the files' change times, which a row does not hold (the spec's line on quiet names the files).
18. **FF-32.5 is wider than its wording.** It reads names, so it can't know where a path leads. It allows no call that makes, changes, moves or deletes a file anywhere in the server's modules, no file opened in a mode other than reading, and no import of `shutil` or `tempfile`. The only writes it lets through are to the connection and to the log's line.
19. **FF-32.4 compares more than its wording names:** each entry's kind, size, hash, change time, status time and mode, and the folders too. An audit hook also shows that nothing under the runs root was opened for writing, and that no token file, `runner.lock`, `runner-stop.json` or file under `runner-checkpoint` was opened at all.

### Parked

1. **The four routes are not in the served table.** `server.ROUTES` is still `C0_ROUTES`, so `server.py --serve` serves the page shell, the static files and the health route, as after wave 1. Two tests of wave 1 in `tests/test_server.py` forbid more, and the brief lets this session change only the expected list of `test_the_route_table_is_c0s`:
   - `test_a_path_outside_the_table_is_not_found` asserts that `/api/runs`, `/api/runs/run-a/rows` and `/api/runs/run-a/stream` answer 404 `not_found` on the default table. With the routes on it fails: `(200, {'runs': [], 'open': None, 'total': 0}) != (404, {'error': 'not_found'})`.
   - `test_each_refusal_over_the_wire` serves `srv.ROUTES + STAND_INS`. With the routes on, the real stream route comes before the stand-in for the same path, the test reads a stream that never ends, and it stops with `TimeoutError: timed out`.

   Both failures were seen, with the routes switched on for one run and then put back. **The four lines that switch the routes on:**
   1. `server.py`: `ROUTES: tuple[guard.Route, ...] = C0_ROUTES + C1_ROUTES`.
   2. `test_the_route_table_is_c0s`: the expected list grows by `("GET", "/api/runs")`, `("GET", "/api/runs/<run>/rows")`, `("GET", "/api/runs/<run>/stream")` and `("GET", "/api/runs/<run>/screen/<name>")`.
   3. `test_a_path_outside_the_table_is_not_found`: take the first three paths out of its list. This is a change to an assertion of wave 1.
   4. `with_stand_ins()`: `return served(routes=STAND_INS + srv.ROUTES)`, so a stand-in is found first. This is a change to a helper of wave 1's tests.

   Lines 3 and 4 need the driver's or the owner's word. Until then every test of the new routes hands in the table itself.
2. **Wave 2's two parked items stand** as they were: DR-CN3's `needs_you` wording, and a replay step's words and screen.

### The hard limits at this commit

No live run. `package.json` and the lock file: empty diff. `src/`, `test/`, `prompts/`, `viewer/` and the helpers' folder: empty diff. `.sdd/binding.toml`, the CI workflow, `.claude/launch.json`, the access rule, the spec, the plan and every ADR: empty diff. `prototype/`, the design folder, the screens folder and the design hand-off: not touched. The golden rows: empty diff. No assertion of a test of waves 1 and 2 changed; `tests/test_source_rules.py` gained three tests, two ids in `BUILT`, and two more checks in the guard-first rule, and `tests/pictures.py` gained the page sources. Nothing from a run folder or the subjects workspace is in the repository, and no test reads either. The console's code writes nothing under a runs root and opens no token file. No provider and no model is named in any file of this wave.

### For the owner

1. **The routes wait for a word on two of wave 1's tests** (parked 1).
2. **"Quiet" is worked from the rows' times** (choice 17). A run whose files change with no new row would still read quiet.
3. **Screens are served as pictures only when they start as a PNG.** The observe helper writes PNG today. Another format would be refused until the check learns it.
4. **Hard links.** A screen with a second name on the disk is refused (choice 10), because a hard link to a file outside can't be told from the file. A tool that copies a run folder with hard links would make every screen of the copy refused.

### What wave 4 must know

1. **Hand in the table.** Until parked 1 is settled, a test or a preview that needs the new routes makes its server with `routes=srv.C0_ROUTES + srv.C1_ROUTES`. `make_server` also takes `clock`, `answers` and `pause`.
2. **The reducer's input is the event list** of [the routes](#the-routes): `reset`, `row`, `gone`. Fold `row` by key and sort by `order`; FF-32.10's "any order, and twice" holds for `row` events, and a `gone` must be folded after the `row` it removes, so keep each event's place by its id.
3. **An event's id is a cursor.** The count in it goes up by one for each row or removal, with no gaps inside one start. Ask the rows route with `?after=<cursor>` until `more` is false, then open the stream with that cursor.
4. **A new start mark means `reset`.** The page need not compare marks itself: any cursor of another start is answered with `reset` first. `start` is in every rows reply and in `GET /api/health`.
5. **The stream's comment is `: keep-alive`.** AC-CN1.15's two timers count from the last event or comment.
6. **Call `runningNow(rows, Date.now())` on a timer** as well as when a row lands. It takes the rows in any order and changes none.
7. **A marker's box is ready to be a style:** `left`, `top`, `width` and `height` in percent. It is empty for an observe step, for a step whose screen has no page source in the folder, and in every fixture as committed. `pictures.page_source("phone", run_dir)` gives a test's copy one.
8. **Ask for a screen by its file name alone,** the part of the row's `before`, `after` or `screen` after `sources/`.
9. **A page module must keep to the literal rule:** `static/now.mjs` writes 1000 and 60 because neither is one of the limits' numbers, and takes 120 from `limits.mjs`.
10. **A new module of the server must keep to the write rule** (choice 18): no `write` call but on the connection and the log's line. From C2 the rule needs an entry for the helpers' accept functions.
11. **The run list keeps one line for each run in memory,** and the publisher keeps the rows of each run that was asked about in the last five minutes. Nothing else is kept.


## Wave 4's record (2026-12-21)

Written by the build session of wave 4. Tasks `CN40` to `CN46` and the gate `CN49` are done, and nothing new is parked. Before them, wave 3's four routes were switched on in the served table, by the driver's ruling. This wave builds the page's shell: the page, its tokens and layout, the reducer, the stream client, the file that draws, and the first two views. The page now opens a run, draws its stage strip and its "Running now" line, and follows the run. The three regions are there and are empty. No live run was made, no package was added, and no question was put to the owner.

### Where the work is

- **Branch:** `claude/track-c-wave4-6aa756`, cut from wave 3's commit `b0ef706`.
- **Two commits.** `13e7795` switches the routes on and stands alone with the suite green. One more commit holds the wave. Nothing is pushed.

### The driver's ruling on wave 3's routes

Wave 3 parked its four routes outside the served table, because two of wave 1's tests forbade them and it could not change those tests. The driver ruled that they go in, and that the two tests follow what is built. Commit `13e7795` makes the four changes wave 3 listed, with one difference in the third:

1. `server.py`: `ROUTES` is `C0_ROUTES + C1_ROUTES`.
2. `test_the_route_table_is_c0s`: its expected list grew by the four rows.
3. `test_a_path_outside_the_table_is_not_found`: it still asks nine paths. The three that are now rows were replaced, so the test did not shrink: `/api/runs/run-a/form` (a row a later step builds), `/api/runs/` (a slash too many) and `/api/runs/run-a/ROWS` (another case).
4. `with_stand_ins()`: the stand-ins come before the real routes, so a stand-in answers for a path a real route has too.

After the four changes the console's suite passed as it was: 182 Python tests and 12 page tests. No other test needed a change. A test or a preview no longer has to hand in the table.

### The gates

All were run with no key, on this Mac. "Before" is `b0ef706`, before any change. "After" is the wave's commit.

| Check | Before, at `b0ef706` | After |
|---|---|---|
| The helpers' selftests | PASS, 16 helpers | PASS, 16 helpers |
| `npm test` | 743 tests: 741 pass, 0 fail, 2 todo | The same: 743, 741 pass, 0 fail, 2 todo |
| The viewer's tests | 41, `OK` | 41, `OK` |
| The console's tests, `run_tests.py` | PASS: 182 Python tests and 12 page tests in two files | PASS: 210 Python tests and 67 page tests in eight files |
| `check_gate` | Exit 0: 12 families, 0 drifted | The same |
| `npm run typecheck` | Exit 0 | Exit 0 |
| The docs lint | 2 bundles, 0 warnings, 0 failures | The same |

`npm ci --ignore-scripts` left `package.json` and the lock file unchanged. The 28 new Python tests: 4 for the page's structure, 12 for the tokens and the stylesheets, and 12 for the static rules. The 55 new page tests: 12 for the reducer, 9 for the client, 9 for the file that draws, 8 for the strip, 8 for the "Running now" line, and 9 for the wiring. No page test waits on a real clock, opens a socket or starts a browser.

### What was built

| File | What it is | What it exports |
|---|---|---|
| `static/index.html` | The page: the skip link, the top bar, the strip, the "Running now" line, the three regions in source order (Needs you, Device, Run timeline), the two live regions, and the icons as `<symbol>`s | |
| `static/tokens.css` | DR-CN9's roles in both themes, the scales, the layout's sizes, and the reduced-motion rule | |
| `static/layout.css` | The grid areas, the two width rules, the 44 px rule, the focus ring, the fixed footer | |
| `static/parts.css` | The look of each part: the chips, the line, the pills, the band, the panels | |
| `static/state.mjs` | The reducer | `STAGES`, `initial(id)`, `reduce(state, event)`, `fold(state, events)`, `view(state)` |
| `static/client.mjs` | The stream client and its fallback | `CONNECTION`, `watch(run, parts)` giving `{connection(), stop()}` |
| `static/tree.mjs` | What a view returns | `h(tag, attrs, ...children)`, `icon(name)` |
| `static/dom.mjs` | The only file that touches the page | `patch(doc, host, trees)`, `shown(host, on)`, `dropped()` |
| `static/view-strip.mjs` | The five chips | `STATES`, `strip(view)` |
| `static/view-now.mjs` | The "Running now" line, the connection, the run's name | `now(view, nowMs)`, `pill(connection)`, `band(connection)`, `runName(view)` |
| `static/main.mjs` | The wiring | `PLACES`, `runIn(search)`, `boot(env)` |

Wave 3's `static/now.mjs` and `static/limits.mjs` are used as they were, but for the nine new limits of choice 1.

**`view(state)`** gives `{id, run, stages, waits, ending, rows}`: the run's row or null, the five stage rows in order with null where there is none yet, the waits that are open, the ending's row or null, and every row in the order it is shown. Every view takes this one shape.

**A tree** is `{tag, attrs, children, key}`. A child is a tree or a string, and a string is always drawn as text. `attrs.key` names a node among its siblings; `patch` keeps the element of a key it has seen, so a row that is drawn again is the same element, with its focus and its scroll position.

**`patch` takes tags and attributes from fixed lists.** The tags are the 33 in `dom.mjs`'s `TAGS`. The attributes are `class`, `role`, `type`, `value`, `tabindex`, `hidden`, `disabled`, any `aria-*`, and three that are checked: `href` (a name inside the page, or this Mac's own address with a port and one slash, on an `a`), `src` (on an `img`, one of the console's own screen or live paths), and `style` (an object of `left`, `top`, `width` and `height` as numbers from 0 to 100, set as percentages). Anything else is dropped and counted in `dropped()`. A test that draws a fixture asserts the count is zero.

**The tests' stand-ins** are hand-written and are not page code: `tests/stand_in_page.mjs` (a document: `page(ids)`, `elements(node)`, `written(node)`) and `tests/stand_in_world.mjs` (a clock with its timers, `EventSource` and `fetch`: `world()`, `settle()`). `tests/css.py` reads a stylesheet into rules for the Python tests.

### Which test covers each fitness function

All seven are in `BUILT`.

| Id | Its test | Its bad example |
|---|---|---|
| FF-32.6 | `test_no_outside_address` and `test_nothing_inline` in `tests/test_static_rules.py` | `page_outside.html`, `outside.css`, `outside_call.mjs` |
| FF-32.7 | The first two tests of `tests/dom.test.mjs` (every golden file, with markup put into every text) and `test_no_page_code_sets_html` | `sets_html.mjs`, `draws_itself.mjs` |
| FF-32.8 | `test_no_platform_or_engine_word` and `test_no_provider_or_model_name` | `names_platform.mjs`, `names_provider.py` |
| FF-32.10 | `tests/state.test.mjs` | `fold_appends.mjs` |
| FF-32.11 | `test_the_contrast_of_every_pair` in `tests/test_tokens.py` | `tokens_low_contrast.css` |
| FF-32.12 | `test_no_literal_value` and `test_the_layout` in `tests/test_tokens.py` | `literal_values.css`, `layout_one_rule.css`, `moves.css` |
| FF-32.13 | `test_the_served_pages_structure` in `tests/test_page_structure.py` | `page_empty.html`, `page_wrong_order.html` |

### On-purpose breaks

Each was made by hand, seen to fail a test, and put back. Fourteen breaks, fourteen caught.

| The break | The test that failed |
|---|---|
| `dom.mjs` takes any path after the loopback port | `dom.test.mjs` |
| `dom.mjs` takes any address that starts with `http` | `dom.test.mjs` |
| `dom.mjs` gains a function that sets `innerHTML` | `test_static_rules.py` |
| `state.mjs` no longer keeps the count of the newest event | `state.test.mjs` |
| `client.mjs` never shows "none" | `client.test.mjs`, `main.test.mjs` |
| `view-strip.mjs` draws no icon | `view-strip.test.mjs` |
| `view-now.mjs` drops the word "waiting" | `view-now.test.mjs`, `main.test.mjs` |
| `main.mjs` has no one-second timer | `main.test.mjs` |
| `main.mjs` holds a platform word in a comment | `test_static_rules.py` |
| `layout.css` puts Needs you first at the wide width | `test_tokens.py` |
| `parts.css` holds a literal colour | `test_tokens.py` |
| `tokens.css` has a lighter `--muted` | `test_tokens.py` |
| `index.html` has no skip link | `test_page_structure.py` |
| `index.html` has a `style` attribute | `test_static_rules.py` |

A fifteenth change passed every test and was no break: a third prefix, `http`, in `dom.mjs`'s list of this Mac's own addresses. The port check that follows still refused every outside address.

**A look at the real page.** The tests start no browser. Once, by hand, the server was run on a free port of `127.0.0.1` over copies of the fixture folders, with the tests' own stand-in for the ports reading, and the page was opened in the desktop app's browser pane. It loaded with no console error. At 1440 px the columns were Device 320 px, Run timeline, Needs you 400 px. At about 1200 px Device was on the left with Needs you above Run timeline. At 375 px the regions were stacked with Needs you first, both links were 44 px high, and nothing scrolled sideways. With the server stopped the page read "Reconnecting" and then "No signal" with its band. This look is no gate and is not `CN66`'s self-check.

### Each difference between a board and the spec

The design record is not in this branch. It was read, and not changed or copied, from the branch `docs-console-design`. Where a board and the spec differ, the spec was built.

1. **An ended run's line.** The boards label it by its kind: FAILED, STOPPED, CRASHED, NOT STARTED. DR-CN11 gives one label, "FINISHED". Built: "FINISHED", with the kind's icon and colour.
2. **A running chip's second line.** The board shows "turn 2 · 5 device steps". DR-CN3 gives a fact only to a finished stage. Built: a running chip has no second line.
3. **The idle label.** DR-CN11 names four labels and none for a page with no run. Built: the board's "NOTHING RUNNING".
4. **"Reconnecting".** The board's pill ends in an ellipsis. The spec's word has none. Built: the spec's word.
5. **The empty state's sentence.** The board reads "No run is open. Pick one from the run menu, or press Start." Wave 3's `runningNow` gives "No run is open." Built: wave 3's, since there is no run menu and no Start yet. Waves 6 and 12 may want the longer one.
6. **A platform switch.** The Device panel's board has a switch between the two platforms. The spec makes it a label (`CQ-CN6`). Nothing is built yet; wave 5 builds the label.

### Choices made in this wave

1. **Nine new limits,** in both limits files, so FF-32.17 holds them to one place: `WIDE_MIN_PX` 1280, `MEDIUM_MIN_PX` 760, `DEVICE_COLUMN_MIN_PX` 260, `DEVICE_COLUMN_MAX_PX` 320, `NEEDS_COLUMN_MIN_PX` 320, `NEEDS_COLUMN_MAX_PX` 400, `CONTROL_MIN_PX` 44, `CONTRAST_TEXT` 4.5, `CONTRAST_PART` 3. The token test checks the stylesheet's numbers against them. Because 400 became a limit, `guard.py` now writes its "bad request" status by name, `http.HTTPStatus.BAD_REQUEST`. The number it sends is the same.
2. **Tokens beyond DR-CN9** are only the layout's sizes, two line widths, and sizes worked out from other tokens with `calc`. The test lists each one; a custom property outside the lists fails.
3. **The stylesheet starts narrow** and has exactly two width rules, at 760 and 1280 px. `layout.css` holds the layout and `parts.css` the look. A third width rule fails the test.
4. **The 44 px rule is one custom property,** `--control-min`. Every link, button and form control takes it as its least height. It is 44 px on a narrow window and the design's 40 px from 760 px.
5. **Motion is opt-in.** Every animation and transition is inside `prefers-reduced-motion: no-preference`, and the three durations are zero under `reduce`. The test checks both.
6. **The icons are `<symbol>`s in the page,** drawn by hand from the design's paths, and used by reference. The brand mark is this wave's own. No icon file, font or library is loaded.
7. **The reducer keeps, for each key, the count of the newest event it took,** and keeps it after a `gone`. So any order, and any event twice, gives the same view for `gone` events too, not only for `row` events as wave 3's note expected.
8. **The client reads "Live" until it sees a drop.** A browser's `EventSource` doesn't show the server's comment lines, so the page can't count silence on a stream that is still open; it counts from the stream's error. An answered plain request counts as hearing the server: with the fallback working the page reads "Reconnecting" and not "No signal". The stream is tried again in each two-second round.
9. **`static/tree.mjs` is a file the plan didn't list.** It holds `h` and `icon`, about twenty lines. Views import it and not `dom.mjs`, so a view can't reach the page.
10. **`dom.mjs` names no namespace.** A static file may name no address with a scheme, and the drawing namespace is written as one. The file reads it from the page's own icon element.
11. **A marker's box is the only style.** The reply's policy blocks a `style` attribute, so `patch` sets the four sides through the element's style object, and takes only numbers from 0 to 100.
12. **"Go to the form" is a link to the Needs you heading,** as the skip link is. It sends nothing.
13. **The run's name in the top bar is drawn by `view-now.mjs`** until the run list's view is built (`CN63`). It is the run's id, app, device and system, joined as the run's own files name them. The platform word on the page comes from the row.
14. **A page with no run asks `GET /api/runs` every five seconds** (`RUN_LIST_POLL_S`) until the server names one. A page whose address has `?run=` opens that run and doesn't ask.
15. **The page redraws once a second,** so the time running moves and a run turns quiet with no new row. Each redraw is a `patch`, which changes only what differs.
16. **A chip's fact and a narrow window's run name wrap.** Neither is cut with an ellipsis, so no text from a run is hidden. The top bar's run name is cut at 760 px and wider, where the bar is one line.
17. **A state the page doesn't know** is shown as the row wrote it, as text, with a warning icon. A stage that ended with no ending row yet shows `reason code <code>` (AC-CN1.18).
18. **The engine word rule bans the word "engine" itself** in the page's code, with the runner's package name. One of the runner's two engine names is an everyday English word; without the word "engine" beside it, it can name nothing.
19. **The provider and model rule holds its names as digests.** The test file may name no provider and no model, so it keeps the first sixteen hex digits of each name's SHA-256, and hashes each word of each console file. Its bad example holds a stand-in name. The list has 23 names; a name outside it passes.
20. **The password rule is a word rule for modules:** no page module may hold the word, so no view can ask `patch` for such a box.

### Tests of earlier waves that changed

1. **`tests/test_server.py`,** wave 1's: the three changes of [the driver's ruling](#the-drivers-ruling-on-wave-3s-routes).
2. **`BUILT` in `tests/test_source_rules.py`** grew by seven ids, as every wave owes.
3. **`test_no_write_call`,** wave 3's, held the count of the server's modules against `len(BUILT)`: ten modules, seven ids. With fourteen ids the line failed with `10 not greater than 14`, though no module had changed. The line now holds the count against wave 3's ten modules by name, and asserts each is still read. This is the same kind of change wave 2 made to `test_titles_bad_example`.

No other assertion of an earlier wave changed.

### Parked

Nothing new. Wave 2's two parked items stand as they were: DR-CN3's `needs_you` wording, and a failed replay step's words and screen. The golden rows have an empty diff.

### The hard limits at this commit

No live run: no model, simulator, emulator, Appium server or launcher was started, and no address was called but `127.0.0.1`, apart from `npm ci`. `package.json` and the lock file: empty diff. `src/`, `test/`, `prompts/`, `viewer/` and the helpers' folder: empty diff. `.sdd/binding.toml`, the CI workflow, `.claude/launch.json`, the access rule, the spec, the plan and every ADR: empty diff. `prototype/`, the design folder, the screens folder and the design hand-off: not touched, and no file was copied out of the prototype. The golden rows and the fixture folders: empty diff. Nothing was fetched or vendored: no font, icon set, stylesheet or script. The page names no outside address, has no inline script or style, and sends nothing but `GET` requests to its own server. No provider and no model is named in any file of this wave. Nothing from a run folder or the subjects workspace is in the repository, and no test reads either.

### For the owner

1. **The page can be looked at now,** with `server.py --serve --subjects-root <the subjects workspace>`. It shows the top bar, the strip and the "Running now" line of the run the server picks, and three empty panels. The launch entry is `CN69`'s.
2. **Six places where a board and the spec differ** are listed above. Each was built to the spec. The first two change what a person sees most: an ended run reads "FINISHED" and not its kind, and a running chip has no "turn 2 · 5 device steps".
3. **"No signal" is rare while the server is up** (choice 8). It shows when the server doesn't answer at all for 15 seconds.

### What wave 5 must know

1. **A view is a pure function from `view(state)` to trees.** Import `h` and `icon` from `tree.mjs`, never `dom.mjs`. Give every row its row key as `attrs.key`: that is what keeps a row's element, its focus and the scroll position when a row lands (AC-CN1.25).
2. **Wire a new view in `main.mjs`:** add its place to `PLACES` and one `patch` call to `draw`. `test_the_page_names_its_own_files_only` and `main.test.mjs` check each place is an id of the page. The places waiting are `#needs-body`, `#needs-foot`, `#device-body` and `#timeline-rows`.
3. **A tag or an attribute outside `dom.mjs`'s lists is dropped,** and `dropped()` then fails the tests that draw fixtures. A view that needs a new one (`alt` on a picture, `open` on a folded row, `for` on a label, `title`) adds it to the list with a test of what it may hold. `alt` is not in the list yet and `CN53` needs it.
4. **`draw` runs once a second and on every event.** Keep a view cheap, and keep what a person set (a picked step, an open fold, the scroll position) in a state object beside the reducer's, not in the page. `patch` removes only the attributes it set itself, so an attribute the browser sets on a kept element stays.
5. **Text from a run is always a string child or an attribute of the lists.** FF-32.7's first two tests draw every golden file with markup in every text; add each new view to the `drawn` function of `tests/dom.test.mjs` so it is under that test.
6. **No number of the limits in a page module,** and none of two digits or more that the limits hold: 44, 48, 100, 120, 260, 320, 400, 760, 1280 and the rest. Use the name from `limits.mjs` (`PERCENT` for 100). 1000 and 60 are free.
7. **No platform word, no "engine", no "password" in a page file,** in code or in a comment. A test's file may hold them.
8. **A stylesheet holds no literal colour, size or time.** A new size is a token in `tokens.css` and a line in the test's lists; sizes worked out with `calc` from tokens need no line. A new part goes in `parts.css`. Animations go inside the `no-preference` block.
9. **The icons there are:** `mark`, `check`, `check-circle`, `x-circle`, `person`, `dots-circle`, `spin`, `skip`, `square`, `bolt`, `ban`, `plug-off`, `alert`, `clock`, `hand`, `refresh`, `signal-off`, `arrow-down`, `dot`. A new one is a `<symbol id="i-…">` in `index.html`.
10. **The stand-in document is small.** It has what `dom.mjs` uses today. A view's test needs only trees; a test of `follow.mjs` or `keys.mjs` will need scroll sizes, focus and key events added to `tests/stand_in_page.mjs`.
11. **`CN55` owes the chips their labels.** A chip today reads as its number, name, state word and fact in a row; DR-CN12's `aria-label` is not set.
12. **`CN56`'s three equal sentences:** the chip and the "Running now" line already show the ending row's `sentence` unchanged. The final block must take the same field.
13. **The live regions `#say-polite` and `#say-now` are in the page and nothing writes to them** until `CN65`.
14. **A bad example made for a page test** is named in `RUN_BY_PAGE_TESTS` in `tests/test_static_rules.py`, because wave 1's check that every bad example is used reads only the Python tests.

## Wave 5's record (2026-12-21)

Written by the build session of wave 5. Tasks `CN50` to `CN55` and the gate `CN59` are done. `CN56` is done with one part parked: the chip of a finished stage that holds the run's ending. This wave builds the Run timeline and the Device panel: every row kind of DR-CN4 as a row of the timeline, following and "Jump to latest", thinking folded, "The model is working", the saved screen with Before and After and its marker, picking a step, the page's keys, DR-CN12's labels, and the final block. The live device stream, the forms, the run list and the announcements are wave 6's.

### Where the work is

- **Branch:** `claude/track-c-wave5-86ffb2`, cut from wave 4's commit `0a85ec4`.
- **One commit** holds the wave. Nothing is pushed.

### The gates

All were run with no key, on this Mac. "Before" is `0a85ec4`, before any change. "After" is the wave's commit.

| Check | Before, at `0a85ec4` | After |
|---|---|---|
| The helpers' selftests | PASS, 16 helpers | PASS, 16 helpers |
| `npm test` | 743 tests: 741 pass, 0 fail, 2 todo | The same: 743, 741 pass, 0 fail, 2 todo |
| The viewer's tests | 41, `OK` | 41, `OK` |
| The console's tests, `run_tests.py` | PASS: 210 Python tests and 67 page tests in eight files | PASS: 213 Python tests and 128 page tests in 14 files |
| `check_gate` | Exit 0: 12 families, 0 drifted | The same |
| `npm run typecheck` | Exit 0 | Exit 0 |
| The docs lint | 2 bundles, 0 warnings, 0 failures | The same |

`npm ci --ignore-scripts` left `package.json` and the lock file unchanged. The 3 new Python tests are in `test_tokens.py`: the frame's shape, that rule's bad example, and the marker's halo. The 61 new page tests: 16 for the timeline, 14 for the device panel, 5 for the final block, 5 for following, 4 for the keys, 4 for what a person set, 10 for the wiring, 2 for the file that draws, and 1 for the chips' labels. No page test waits on a real clock, opens a socket or starts a browser.

### What was built

| File | What it is | What it exports |
|---|---|---|
| `static/view-timeline.mjs` | The timeline's rows, its header and the pill | `timeline(view, ui, nowMs)`, `header(view, ui, follow)`, `jump(follow)`, `blocks(view)`, `drawn(view)`, `working(view)`, `stepName(row)`, `WORKING` |
| `static/follow.mjs` | Following the newest row. Pure | `start()`, `gap(sizes)`, `scrolled(state, gapPx)`, `landed(state, keys)`, `latest(state)`, `toEnd(before, after)` |
| `static/view-device.mjs` | The device panel and the header's label | `device(view, ui, answer)`, `label(view)`, `shownRow(view, ui)`, `screenOf(run, name)` |
| `static/pick.mjs` | What a person set. Pure. **Not in the plan:** see choice 1 | `start()`, `pick(ui, key)`, `clear(ui)`, `side(ui, key, to)`, `sideOf(ui, key)`, `mode(ui, to)`, `fold(ui, key)`, `unread(ui, address)`, `MODES` |
| `static/keys.mjs` | DR-CN12's keys. Pure | `act(event, where)`, `KEYS` |
| `static/view-ending.mjs` | The final block | `final(row, view)`, `KINDS` |
| `tests/read_tree.mjs` | How a view's test reads a tree. Not page code | `all`, `words`, `has`, `classed`, `one`, `icons` |

**Earlier files that changed.** `static/dom.mjs`: three more attributes and the helpers the wiring reads the page with (choice 14). `static/main.mjs`: six more places, the two new states, the clicks, the keys, the scroll and the picture's error. `static/index.html`: a head in the Device and the timeline panels with `#device-label` and `#timeline-head`, `#timeline-jump` beside the log, and seven icons (`x`, `chevron`, `eye`, `file`, `camera`, `live`, `model`). `static/state.mjs`: it exports `NAMES`, the stages' names. `static/view-strip.mjs`: each chip has DR-CN12's `aria-label`. `static/tokens.css`: one property made of others, `--marker-halo`. `static/layout.css` and `static/parts.css`: the new parts. `tests/stand_in_page.mjs`: events, the focus and scroll sizes.

**The shapes.**

- `ui`, from `pick.mjs`: `{picked, side, mode, open, unread}`. `picked` is a step's row key or null. `side` is `{key, to}` or null: Before or After, and the step it was chosen for. `mode` is `"saved"` or `"live"`. `open` holds the keys of the thinking rows a person unfolded. `unread` holds the addresses of pictures the browser couldn't load.
- `follow`, from `follow.mjs`: `{following, fresh, added, keys}`. `fresh` is the count the pill shows. `added` is how many keys were new at the last drawing.
- `where`, for `keys.act`: `{text, timeline, row, segmented}`, each true or false: the focus is in a text box, in the timeline (its log, its header or the pill), on a row of the log, on a button of a segmented control.
- **A control's intent.** A control a person presses has `data-do`, and `data-key` where it is about a row. The intents today: `pick` and `fold` (with a row's key), `clear`, `latest`, `mode` (`saved` or `live`) and `side` (`before` or `after`). `main.mjs`'s `does(what)` is the one place that acts on them.

**How the page is wired.** `draw` patches the device's label and body, then the rows, then asks `follow.landed` with the rows' keys and goes to the end only if `follow.toEnd` says so, then patches the header and the pill. A click on a control goes through `dom.intent` to `does`. A `keydown` on the document goes through `keys.act`; a key the page takes has its default stopped, and every other key is left alone. A `scroll` of the log sets whether the timeline follows. A picture's `error`, taken on its way down because it doesn't rise, puts the picture's address in `ui.unread`. Opening a run starts `ui` and `follow` again.

### On-purpose breaks

Each task's check was seen failing before the code was written.

| Task | What was broken | What failed |
|---|---|---|
| `CN50` | A view that draws nothing | The tree test on `app-ask-answered`: every expected row against none |
| `CN51` | A module that always follows | All five tests; a row that landed while scrolled up asked for the end |
| `CN52` | No fold state and no line | The fold and the line's tests on `app-author-running`, whose newest row is device step 4: no fold to open, and no line |
| `CN53` | A panel that always shows the newest step's first picture | 15 of the 17 tests of `CN53` and `CN54` together; on `damaged` a picture was shown for a missing screen |
| `CN54` | The same stub, and transitions that change nothing | A newer step replaced the picked screen; the header said "Following" |
| `CN55` | A key map that ignores where the focus is | All four tests; `End` in a text box gave "latest". The label tests failed with no label set |
| `CN56` | A block that builds its own sentence | "CRASHED in author: the runner stopped on an error." against the chip's sentence |
| The wiring | The page as wave 4 left it | Ten new wiring tests |
| The frame's shape | An empty rule | Its bad example, `frame_fixed_shape.css`, was let through |

### Each difference between a board and the spec

The design record on `docs-console-design` was read with `git show`. Each was built to the spec.

1. **A switch between the two kinds of device in the Device header.** The spec: a label with the device's own words. Built: a label.
2. **A "writing…" badge, placeholder bars and a caret in a model bubble, and "the model is writing".** AC-CN5.31 and 5.33: one line, "The model is working", and never a turn shown as being written. Built: the line; no badge, bar or caret.
3. **"31 events" in the timeline's header.** DR-CN11: the row count. Built: "12 rows".
4. **"The choice sticks for the next step you click"** for Before and After. AC-CN1.31: an act opens on Before. Built: the choice holds for the step it was made for.
5. **A model bubble headed "Model · turn N".** AC-CN5.30 wants the part too. Built: the part as a tag, and "segment N" from the second segment on.
6. **A final block with bullets and a "See the log" button, headed by the ending's kind.** DR-CN11: an icon, the ending's word, the sentence, and what to do next; C1 has no command. Built: those four, and no button.
7. **A failed replay row with the step's words, a sentence for the cause, and its screen.** The log holds none of the three (wave 2's parked item). Built: the number, "fail", the cause as the log gives it, and the empty box.
8. **Labels that name the kind of device, as in "Live … screen".** DR-CN12: "Live device screen, view only." Built: DR-CN12's words.

### Choices made in this wave

1. **`pick.mjs` is a module the plan doesn't name.** What a person set (the picked step, Before or After, the mode, the open folds, the pictures that didn't load) needs one pure place beside the reducer's state, as wave 4's note 4 asked. It has its own tests.
2. **A turn is one bubble.** A thinking row and a text row of the same stage, part, turn and segment that stand together are drawn as one bubble, keyed by the first of the two. The header counts what is drawn, so `app-author-running` reads "12 rows" for its 13 rows of DR-CN4. The line "The model is working" is not counted.
3. **The thinking's text is in the page only while a person has it unfolded.** The fold is a button with `aria-expanded`; its state is the person's, in `pick.mjs`, so a row that lands doesn't close it.
4. **"The model is working"** shows while the Author stage's row is `running` and the newest row of that stage is neither a turn nor its thinking. It is not shown while the stage waits for a person. It is shown while the "Running now" line reads "Quiet": the spec's rule has no clock in it.
5. **Rows and the focus.** Every row has `tabindex="-1"`, so the log is one stop and Up and Down move between rows. A step's row and a replay step's row are buttons with `aria-pressed`. From the log itself, Up or Down goes to the newest row. Return on a model's row folds or unfolds its thinking: DR-CN12 gives Return to "show a row's screen", and a model's row has no screen.
6. **Where a key acts.** "The timeline" is the log, its header and the pill. A `select` and an element with `contenteditable` count as text boxes beside `input` and `textarea`. A key held with Control, Command or Option, or pressed while an input method composes, is left alone.
7. **Following is set by the log's scroll events,** and the page goes to the end only when a row was added while it follows, or on "Jump to latest" and `End`. So a person 30 px up is not pulled down each second.
8. **"Following" in the header is about the timeline.** While a step is picked the header shows "Device shows step N" and "Follow newest" in its place, whether or not the timeline follows.
9. **"Follow newest" clears the pick and scrolls nothing.** AC-CN1.36 asks no more.
10. **A control that goes when it is pressed** (the pill, "Follow newest") leaves the focus on the log, not on nothing.
11. **The newest step** is the newest `step` row, or the newest `replay` row that names a screen. No replay row names one today, so during Replay the panel stays on Author's last step.
12. **The empty boxes.** "Nothing seen yet": no step, or an act's After that no row names. "This step's screen can't be read": the row marks the side missing, names no screen, names something that is no picture of the run's folder, or the browser couldn't load it.
13. **A saved screen's words** are "What the agent saw at step 4, before the tap." The gesture is the first word of the row's `detail`; "act" when it has none. An observe step: "What the agent saw at step 1." A replay step: "The screen at replay step 3 of 6."
14. **`dom.mjs` takes three more attributes:** `alt` on an `img`, `data-do` when it is one lower-case word, and `data-key` as text. Its new helpers (`intent`, `control`, `beside`, `rows`, `rowOf`, `inside`, `onPage`, `writtenIn`, `pictureOf`, `place`, `scrollTo`, `focus`) read only what the file drew itself: an element from elsewhere with the same attributes is not read.
15. **The device's label** is the run row's `platform` as the row writes it, in a tag, then the device and the version. It is not written out in full, because a page file holds no platform word.
16. **A marker** is drawn on Before of an act when the row's `box` is four numbers from 0 to 100, and is said as "Marker 1: [the target's text]". It is an outline with no numbered disc: DR-CN11 gives the disc to an ask, which is wave 6's. Its light halo is `--marker-halo`, a property made of two roles so it is white in both themes; DR-CN9 has no role that is.
17. **The picture's size.** Its width and height are its own; it is no wider than its box and no higher than half the window (`50dvh`), and the box wraps it so a marker's percentages are the picture's. `test_tokens.py` holds that no rule gives the frame, the box or the picture a ratio or a height.
18. **Live, as far as this wave goes:** the mode's button, the frame with DR-CN12's label, the badge "LIVE · View only", and the box "No live screen" with "This page doesn't open the device's live view yet." The page asks the server nothing for it. `device(view, ui, answer)` takes the device view's answer, and shows its reason as text. The heavy bezel is not drawn yet.
19. **The final block's "Next:" lines are this wave's words;** DR-CN11 names the part and gives none. Pass: "Next: nothing. The verdict is in the report." Refused: "Next: fix what the sentence names, then start the run again." Failed: "Next: look at the last rows above to see where it failed." Infrastructure: "Next: fix the device or its connection before any other run." Crashed: "Next: read the runner's log for the error." Stopped: "Next: start a new run when you are ready." A kind the page doesn't know shows the row's word and sentence and no such line.
20. **The timeline's other words are this wave's too:** the separators ("Author started", "Intake done · [the fact]", "Resolve skipped · [the reason]", "Author failed", "Resolve waits for you"), "Run started · agent … · loop … · model …", a wait's kind ("Approval", "Question", "Review", "Walkthrough", "Retry or stop"), "Yes, do this" for a confirming answer with no words, "Asked again", "Script", and "A row of a kind this page doesn't know".
21. **A chip's label** is "Stage 3, Author: needs you. [the second line]", with the state's word in lower case.
22. **Under 760 px the log is at most `70dvh` high,** so the timeline scrolls by itself at every width, as AC-CN1.24 needs.
23. **`NAMES` is exported from `state.mjs`.** `view-strip.mjs` and `now.mjs` keep their own copies; they were not changed for it.

### Tests of earlier waves that changed

1. **`tests/dom.test.mjs`, the `drawn` function.** It now draws every view of this wave too, each in a place of its own, for every setting a person can make: each step picked on Before and on After, every fold open, and Live. So FF-32.7's two tests cover them.
2. **`tests/dom.test.mjs`, `withMarkup`'s kept fields** grew by `verb`, `result`, `before`, `after`, `screen` and `missing`. They are the projection's own words, and the views branch on them, as they do on `state`.
3. **`tests/dom.test.mjs`, FF-32.7's second test.** Its list of tags grew by `button`, `figure`, `figcaption` and `img`; its list of attributes by `aria-label`, `aria-pressed`, `aria-expanded`, `role`, `type`, `tabindex`, `data-do`, `data-key`, `src` and `alt`. The check that a value holds none of `< > " '` stays for every attribute but three that hold a run's own words as an attribute's text: `aria-label`, `alt` and `data-key`. Two checks were added: a `src` is the console's own screen route, and an `href` is a name inside the page.
4. **`tests/main.test.mjs`:** no earlier test changed. `served()` builds its page from `PLACES`, which grew.
5. **`tests/view-strip.test.mjs` and `tests/test_tokens.py`:** tests were added, none changed.
6. **`tests/stand_in_page.mjs`,** a helper: it gained `addEventListener` and `send`, `focus` and `activeElement`, `contains`, and scroll sizes made up from a row's height.
7. **Not changed:** `BUILT` (this wave's rows name no new fitness function), `RUN_BY_PAGE_TESTS` (no new bad example for a page test), `test_static_rules.py`, `test_source_rules.py`, `test_page_structure.py`, `test_limits.py`.

### Parked

1. **The chip of a finished stage that holds the run's ending** (`CN56`, AC-CN5.9). DR-CN5 says the ending's sentence is used in the chip's fact. DR-CN3 gives a finished stage's chip one fact, and AC-CN1.20's test holds it: `tests/view-strip.test.mjs`, `assert.deepEqual(pass.map((chip) => chip[4]), rows.map((row) => row.fact));`. That assertion is wave 4's and stays, so the chip was not changed. The rows: in `app-pass` and `runner-made`, `stage:report` is `done` with the fact "PASS" and the ending's sentence is "Run finished: PASS."; in `app-replay-failed`, `stage:replay` is `done` with "5 of 6 steps passed" and the sentence is "Failed in Replay: step 3 of 6 failed." There the chip also reads "Done" for the stage the run failed in. The "Running now" line and the final block say the sentence in all seven folders that ended. It needs the owner's word on which rule a finished stage's chip follows, or a stage state in the rows for a replay that failed.
2. **Wave 2's two parked items stand.** A replay step's words and screen are empty at the source, so AC-CN5.11 is met in part: the row, the final block and the panel show the number, "fail" and the cause. The views show the words and the screen where a row has them, and a test holds that. DR-CN3's `needs_you` wording is as it was.

The golden rows and the fixture folders have an empty diff. No committed folder has a step with a `box`, so the marker is tested with a box the test puts in the row.

### The hard limits at this commit

No live run: no model, simulator, emulator, Appium server or launcher was started, and no address was called but `127.0.0.1`, apart from `npm ci`. `package.json` and the lock file: empty diff. `src/`, `test/`, `prompts/`, `viewer/` and the helpers' folder: empty diff. `.sdd/binding.toml`, the CI workflow, `.claude/launch.json`, the access rule, the spec, the plan and every ADR: empty diff. `prototype/`, the design folder, the screens folder and the design hand-off: not touched, and no file was copied out of the prototype. The golden rows and the fixture folders: empty diff. Nothing was fetched or vendored; the seven new icons are drawn in `index.html`. The page names no outside address, has no inline script or style, and sends only `GET` requests to its own server. No provider and no model is named in a file of this wave. Nothing is pushed.

### A look at the real page

No test starts a browser. Once, by hand, the server was run on a free port of `127.0.0.1` over copies of the fixture folders in a temporary folder, one of them with a hand-written page source so step 2 had a box, and opened in the desktop app's browser pane. No console message. The timeline was at its end and read "Following"; picking step 2 showed its screen with the marker where the box says, and the header said so; Up, Return, Home, Escape, End and N did what DR-CN12 says; a picture kept its own ratio; at 375 px the log scrolled by itself and each control was 44 px high; `app-replay-failed` showed its final block and, for the picked failed step, the empty box. The server was stopped and the copies removed. This is no gate and is not `CN66`'s self-check.

### For the owner

1. **One thing to settle** (parked 1): for a stage that finished and holds the run's ending, does the chip show the stage's one fact, as now, or the ending's sentence? Today a run that failed in Replay has a Replay chip that reads "Done · 5 of 6 steps passed".
2. **Eight places where a board and the spec differ** are listed above. Each was built to the spec.
3. **Some of the page's words are this wave's,** where DR-CN11 names a part and gives no words: the "Next:" lines and the timeline's small words (choices 19 and 20).
4. **Live reads "No live screen"** until wave 6 builds the stream.
5. **A marker has not been seen on a real screen.** No committed folder has a step with a box.

### What wave 6 must know

1. **Live.** Build it inside `view-device.mjs`'s `live(answer)`: `main.mjs` passes the device view's answer as `device`'s third argument, and nothing passes one today. `dom.mjs` already lets an `img` have `src="/api/runs/<run>/live"`. Give the stream's picture the classes `shot` and `shot-picture`, so the shape rule of `test_tokens.py` covers it. The mode changes in `does()` in `main.mjs`: open and close the stream there, and when the tab is hidden (AC-CN1.35). The heavy bezel is `--bezel`.
2. **An ask's markers.** A marker is `span.marker` with `role="img"`, an `aria-label` and `style` as four percentages, inside `div.shot` beside the picture. The numbered disc in the frame's gutter is not built. `--marker-halo` and `--bezel` are the two halos; any rule that uses a `--marker…` property needs "marker" in every part of its selector.
3. **A new control** gets `data-do` with one lower-case word, and `data-key` if it is about a row; add its intent to `does()`. `dom.intent` reads only elements `dom.mjs` drew.
4. **A new key or a new place for a key** goes in `keys.mjs`, with a new field of `where` (the run list will need one) that `main.mjs`'s `keyed` fills. `keys.test.mjs` holds that the page has no other key, so its lists grow with it.
5. **What a person sets** goes in `pick.mjs`, or in a module like it. `open(run)` in `main.mjs` starts it again.
6. **`N` moves the focus to `#needs-title`** already (`PLACES.needsTitle`). The places still empty are `#needs-body` and `#needs-foot`. `#say-polite` and `#say-now` are still unwritten: `CN65`.
7. **A form's text boxes** are safe from the page's keys: `dom.writtenIn` knows `input`, `textarea`, `select` and `contenteditable`.
8. **Every new view joins `drawn` in `tests/dom.test.mjs`,** and every new setting joins `settings` there. A field of a row that a view branches on, and that is the projection's own word, joins `withMarkup`'s kept list; a new tag or attribute joins the two lists of FF-32.7's second test.
9. **The stand-in document now has** `send(kind, fields)` on an element (down to the target and up, with `preventDefault`), `focus()` and `document.activeElement`, `contains`, `document.addEventListener`, and a made-up layout: each element is `document.rowHeight` high (40), a place is as high as its children unless a test sets its `viewHeight`, and setting `scrollTop` sends `scroll`. It has no `closest`, no `querySelector` and no real layout.
10. **`tests/read_tree.mjs`** reads a tree in a view's test: `words`, `one`, `classed`, `icons`, `has`, `all`.
11. **The icons there are now:** wave 4's nineteen and `x`, `chevron`, `eye`, `file`, `camera`, `live`, `model`. `view-device.test.mjs` fails if a view of this wave uses an icon the page doesn't draw; a new view should join that test.
12. **`follow.landed` is given the rows' keys without `WORKING`,** so the line that comes and goes is never counted as a new row.
13. **`button` has a least height** from `layout.css` (44 px under 760 px, 40 px from there), and so have the step rows and the fold. `.panel-head` is as high as a control and its padding, so it doesn't grow when a button comes into it.
14. **The run list's sentence.** AC-CN5.9 names the run list as the fourth place of an ending's sentence. Take the ending row's `sentence` unchanged, as `view-ending.mjs` does.

## Wave 6's record (2026-12-21)

Written by the build session of wave 6, the last build wave of C0 and C1. Tasks `CN60` to `CN67` and the gate `CN69` are done; nothing of this wave is parked. This wave builds Live (the device view's port, its route and the live pass-through), the Needs you panel with its link, the run list with its filter, keys and count, the attention signals, the announcements and the page's self-check. Waves 7 to 12 are closed behind `OG12` and `OG13`: nothing of them was built, and the page sends no command.

### Where the work is

- **Branch:** `claude/track-c-wave6-5a74f4`, cut from wave 5's commit `76af041`.
- **Commits:** one for the wave, then one for the console's entry in `.claude/launch.json`. Nothing is pushed.

### The gates

All were run with no key, on this Mac. "Before" is `76af041`, before any change. "After" is the wave's commit.

| Check | Before, at `76af041` | After |
|---|---|---|
| The helpers' selftests | PASS, 16 helpers | PASS, 16 helpers |
| `npm test` | 743 tests: 741 pass, 0 fail, 2 todo | The same: 743, 741 pass, 0 fail, 2 todo |
| The viewer's tests | 41, `OK` | 41, `OK` |
| The console's tests, `run_tests.py` | PASS: 213 Python tests and 128 page tests in 14 files | PASS: 247 Python tests and 170 page tests in 19 files |
| `check_gate` | Exit 0: 12 families, 0 drifted | The same |
| `npm run typecheck` | Exit 0 | Exit 0 |
| The docs lint | 2 bundles, 0 warnings, 0 failures | The same |
| The self-check, `selfcheck.py` | Not built | Exit 0: 1440, 1024 and 375 px pass; the copy without the wide rule fails at 1440 px |

`npm ci --ignore-scripts` left `package.json` and the lock file unchanged. The 34 new Python tests: 25 in `test_device_view.py`, 7 in `test_selfcheck.py`, and 2 in `test_static_rules.py` (AC-CN1.41 and its bad example). The 42 new page tests: 7 for the needs panel, 7 for the run list, 6 for attention, 5 for the announcements, 2 for the self-check's block, 2 more for the device view, 2 for `dom.mjs`, 1 for the keys and 10 for the wiring. No page test waits on a real clock, opens a socket or starts a browser. FF-32.4 (`test_writes_nothing.py`, now with every route of the table, the device view and Live among them, asked over a stand-in stream) and FF-32.13 (`test_page_structure.py`) pass again.

### What was built

| File | What it is | What it exports or serves |
|---|---|---|
| `device_view.py` | DR-CN6's port: which adapter a run's device gets, the iOS stream's adapter, the "none" adapter, and the live pass-through | `device_view(facts, port, wait_s)`, `for_page(view)`, `Live`, `Feed`, `frames(feed, check_s, pause)`, the five reasons |
| `selfcheck.py` | The page's self-check. A tool a person runs: not a test, not in `test_gate` | `find_chrome()`, `judge(width, block)`, `block_in(markup)`, `without_wide_rule(css)`, `main()` |
| `static/view-needs.mjs` | The Needs you panel: each open wait, newest first, with "Open the form" or the note that the form isn't served; the empty state | `needs(view, nowMs)`, `need(wait, nowMs)`, `formLink(address)` |
| `static/view-runs.mjs` | The run's name as the list's button, the count, and the list: the box, the control, the groups. What a person set on the list, pure | `runButton`, `runList`, `othersWaiting`, `closed`, `toggle`, `close`, `filtered`, `showing`, `SHOWS` |
| `static/attention.mjs` | The title, the tone, the notification and the two switches; what the page keeps in its own store. Pure but for the tone | `read`, `write`, `waitsOf`, `fresh`, `title`, `notice`, `ready`, `tone`, `controls`, `STORE` |
| `static/announce.mjs` | The announcements' queue, its rate, DR-CN12's words and the focus rule. Pure | `quiet`, `add`, `dueAt`, `next`, `waitOpened`, `ended`, `NO_SIGNAL`, `LIVE_AGAIN`, `movesFocus` |
| `static/selfcheck.mjs` | What the page measures of itself under `?selfcheck=1` | `asked(search)`, `measure(document, window, errors)` |
| `tests/stand_in_stream.py` | A stand-in for the device's screen stream on `127.0.0.1`, in the tests' own files | `Stream`, `picture`, `part` |
| `tests/stand_in_browser.mjs` | Stand-ins for the page's local store, the notification interface and the sound interface | `store`, `notices`, `sounds` |
| `tests/bad_examples/leaky_pass.py` | A pass-through that writes each picture to a file and never ends its connection | for FF-32.16 |
| `tests/bad_examples/sends_command.mjs` | Page code that sends a command four ways | for AC-CN1.41 |

**Earlier files that changed.** `server.py`: the two routes, the refusal `no_live_screen`, a reply's `done` (run when a streamed reply ends, before its place is given back), the ports read again, and the server's `live`, `device_port`, `device_wait_s` and `live_check_s`. `limits.py` and `static/limits.mjs`: five limits (`DEVICE_PROBE_TIMEOUT_S = 2`, `LIVE_HEAD_BYTES = 4096`, `LIVE_FRAME_BYTES = 8388608`, `PORTS_READ_EVERY_S = 5`, `SIGNALLED_KEPT = 200`). `static/dom.mjs`: `letGo` takes a removed picture's `src` away; `target` and `rel` on a link, with their one value each; `placeholder` on an input; four readers (`controls`, `field`, `typed`, `title`). `static/main.mjs`: the device view and Live, the needs panel, the run list, attention, the announcements and the self-check's block. `static/index.html`: `#run-list` under the run's name and `#selfcheck`, hidden, at the end. `static/keys.mjs`: the run list's keys. `static/view-device.mjs`: Live's picture, "Looking for the device's screen" and the reason; `segmented` is exported. `static/view-timeline.mjs`: `WAITS` is exported. `static/parts.css`: the needs panel, the run list, the switches, Live's bezel.

### The routes

| Route | Serves | Refuses |
|---|---|---|
| `GET /api/runs/<run>/device` | `{"mode": "stream", "reason": null}` when the run's device is on this Mac and its screen stream answers as the device's stream; else `{"mode": "none", "reason": "..."}` with one of five reasons: nothing sends the screen on this Mac; the program on the port is not the stream; the console has no live view for this kind of device yet (an Android run gets this one); the run's files don't put its device on this Mac; the run's files don't name its device yet. Never a host or a port | A run name the guard refuses, or a run that isn't there: 404 `not_found`. Every other method: the guard's 405 |
| `GET /api/runs/<run>/live` | `multipart/x-mixed-replace` with the boundary `frame`: each part a JPEG picture and nothing else, as the device's stream sends it, at most `LIVE_FRAME_BYTES` a picture. Two viewers share one connection to `127.0.0.1:9100`, which ends when the last leaves. No byte is written to disk | A third viewer: 429 `too_many_streams`. No live screen: 404 `no_live_screen`. A bad run: 404 `not_found`. The streams' cap of the server: as before. A device whose run file names another host: no connection is made at all. Nothing a viewer sends reaches the device |

### Each difference between a board and the spec

The design record on `docs-console-design` was read with `git show`: `runs-wide`, `runs-narrow`, `live-wide` and `empty-wide`. Each was built to the spec.

1. **"Stop run" and "Start" in the top bar** (`runs-wide`, `live-wide`). They are C4's. Not built.
2. **A run list row holds the wait's question** (`runs-wide`: "Author · Which "Save" button?"). AC-CN1.44 and DR-CN11's row hold no question. Built without it.
3. **The list's foot is a line of keys** ("↑ ↓ move · Return open · Esc close"). DR-CN11 puts the two attention switches there. Built: the switches.
4. **The list has a visible title, "Runs".** DR-CN11 names none. Built: the dialog is named "Runs" for a screen reader, with no visible title.
5. **A caption under Live:** "The real screen, now. Taps here do nothing: the agent is using it." DR-CN11 gives Live the bezel and the "LIVE · View only" badge, and the caption to a saved step. Built: the badge, the bezel and no caption.
6. **The empty Needs you panel reads "Nothing yet. A run asks here when it needs a person."** (`empty-wide`). AC-CN1.40: "Nothing needs you right now." Built to the spec, with DR-CN11's second line.
7. **The Device header's switch between two kinds of device,** as wave 5 found. Built: the label.

Where the spec gives no words and a board does, the board's were taken: the count, "1 other needs you" and "2 others need you", and the box's hint, "Find a run by id, app or device".

### Choices made in this wave

1. **Which port is the device's screen.** No run file names the stream's port. A run's device counts as on this Mac when its intake's `target.appium_url` names `127.0.0.1` or `localhost`; the port is then the spec's 9100 (`DEVICE_SCREEN_PORT`). A run whose file names another host gets `none` and no connection is made. The brief said "the port the run's own files name"; they name none.
2. **What counts as the device's stream.** The program on the port must answer a `GET /` with status 200, a `multipart/x-mixed-replace` type with a boundary, and the server name the device's stream gives. Anything else is "not the device's screen stream". The probe waits `DEVICE_PROBE_TIMEOUT_S`.
3. **One connection for two viewers.** The first viewer opens it; a second joins it; the newest picture is the one each viewer gets next. There is no time-out for a quiet stream: a still screen sends nothing. The server checks every `RUN_POLL_MS` whether a viewer is gone.
4. **Each part is checked before it is passed on:** a boundary line, a `Content-Type: image/jpeg`, a `Content-Length` from 1 to `LIVE_FRAME_BYTES`, and a body that starts as a JPEG does. Anything else ends the feed.
5. **The ports are read again** when a person turns Live on: the page asks `GET /api/health?ports=read`, and the server reads them at most once in `PORTS_READ_EVERY_S`. The access rule's row for the health route covers it; no route was added for it.
6. **The page asks `/device` again every `RUN_LIST_POLL_S`** while Live is on and the tab is seen. A picture that breaks reads "The live screen stopped." until the device view says something else, or Live is turned on again. A removed picture lets go of its `src`, so the browser closes the stream (AC-CN1.35).
7. **"Open the form" opens a new tab with `rel="noopener noreferrer"`.** A wait whose form isn't served, or whose address isn't a loopback one, shows one note and no link: "The form isn't being served, so there is no link to it."
8. **The run list is asked every `RUN_LIST_POLL_S` for as long as the page is open,** not only until a run opens: the count and the signals need it. The tests of AC-CN1.46 and AC-CN1.21 grew by it (below).
9. **The list's keys.** Escape closes it from a run or a control of it; Up and Down move between its runs; Return opens one. In its filter box no key of the page acts (AC-CN5.22), Escape included. Opening the list puts the focus in the box; closing it puts the focus back on the run's name. A run that is open already only closes the list.
10. **A Close button in the list's head,** with an icon and the word. Under 760 px the list is the whole page and hides the run's name, and a phone has no Escape key. It is 44 px high there.
11. **The list's height is capped to the window** at 760 px and up, so its foot can be reached.
12. **When a run started** reads "started 2026-12-20 09:00 UTC": runs can be days apart.
13. **The signals.** The title is "● Needs you · LDATm console" while any listed run, or the open run's rows, has a wait open. Each wait is signalled once: its id (`<run> <wait key>`) is kept in the page's local store, `ldatm-console-attention`, with the newest `SIGNALLED_KEPT`. A store that can't be read holds nothing; a browser with no store keeps the settings for the page's life. The store is read again before each signal, so a second tab doesn't signal a wait the first did.
14. **Both switches start off.** Turning the sound on makes the page's sound interface on that click; the tone is one note made in the page, 880 Hz for 0.18 s. After a reload the browser may hold the sound until the person clicks the page: that is the browser's rule, and the title and the notification don't wait for it. Turning notifications on asks the browser's permission on that click, never on load. With no notification interface, or the permission refused, the switch is disabled and a note says which (AC-CN1.48).
15. **A notification** is titled "A run needs you", with "[run id]: [kind of wait]" as its body and the wait's id as its tag, so a second one for the same wait replaces the first.
16. **The announcements.** After a quiet spell an announcement waits one second to gather what comes with it; after that, at most one every `ANNOUNCE_EVERY_S`. Of several waiting, the newest of each kind (a wait, an ending, the signal) is said, in the order they came. A wait is said assertively, the rest politely. "No signal. Trying to reconnect." is said when the band shows; "Live again." only after it. A run's end is said only when the page saw the run going. A page that loads with a wait open says it once: DR-CN12's "once per wait" is kept per page.
17. **The focus rule.** When a wait of the open run opens and the focus is on nothing (the page's body), it moves to the Needs you title. Otherwise it stays, in a text box or anywhere else (AC-CN5.19).
18. **"Your earlier steps in this run"** under the panel is not built: it is about the answers a person sent, which C2 brings. `#needs-foot` stays empty and hidden.
19. **The self-check talks to Chrome over its debugging pipe,** not with `--dump-dom` as the plan has it: a headless Chrome's window is never under 500 px wide, so 375 px can't be had from `--window-size`. Over the pipe (two file descriptors, no network port) it sets the page's width, loads `/?run=app-ask-open&selfcheck=1`, and reads the page's whole markup once the page has written its block. It also maps every host name but `127.0.0.1` to nothing. The page writes its block `RUN_LIST_POLL_S / 2` after the first list answer. A control less than 2 px across (the skip link while it waits) is not counted for AC-CN5.6. C1 has no Send button, so the block says `"send": null`.

### Tests of earlier waves that changed

Each change is tied to what this wave built.

1. **`tests/test_server.py`, `test_the_route_table_is_c0s`:** the expected list grew by the device and live routes.
2. **`tests/test_source_rules.py`, `BUILT`:** grew by `FF-32.16`.
3. **`tests/bench.py`:** a served console's `device_port` is 0, so no test asks the port a real device's stream uses; `TOOLS` grew by `selfcheck.py`.
4. **`tests/test_writes_nothing.py` (FF-32.4):** `call_every_route` asks the two new routes for each run and for bad names, with a stand-in stream for Live.
5. **`tests/dom.test.mjs`:** `drawn` draws the needs panel, the device's two answers, the run's button and the list in three settings with the switches; `withMarkup`'s kept fields grew by `address` and `served`; FF-32.7's lists grew by the tags `h3`, `ul`, `input` and the attributes `aria-haspopup`, `aria-current`, `aria-checked`, `disabled`, `target`, `rel`, `value`, `placeholder`; a `src` may be a run's live route.
6. **`tests/view-device.test.mjs`:** wave 5's Live test read "This page doesn't open the device's live view yet." with an answer `{state: "none"}`. It now reads "Looking for the device's screen" while the page asks, and the answer is the route's `{mode, reason}`.
7. **`tests/main.test.mjs`:** AC-CN1.46's list of what the page asked grew by `/api/runs`; AC-CN1.21's last line asserted that the page stopped asking for the list once a run opened (`asked() === 4`). It now asserts that the list is asked on (8 times in that time) and that no second run is opened. AC-CN1.36's list grew by `/api/health` and the device view. `served()`'s `boot` takes the browser's stand-ins.
8. **`tests/keys.test.mjs`:** its places and keys grew by the run list's.
9. **Not changed:** `RUN_BY_PAGE_TESTS`, `test_page_structure.py`, `test_limits.py`, `test_tokens.py`, `stand_in_page.mjs`, `stand_in_world.mjs`.

### Parked

Nothing of this wave. The five items the brief listed stand as built, with the owner's word of 2026-12-21 as the driver relayed it:

1. **DR-CN3's "the last row of the stage is `paused`"** (wave 2): decided 2026-12-21, for the fix session.
2. **A failed replay step's words and screen** are empty at the source (waves 2 and 5): backlogged until after the first live run.
3. **The chip of a finished stage that holds the run's ending** (wave 5): decided 2026-12-21, for the fix session.
4. **A third place opens a device session without `wdaBindingIP`:** the replay script `author_stamp.py` stamps (wave 1): decided 2026-12-21, for the fix session.
5. **The ports notice's sample outputs are hand-written and unproven against the real tools (wave 1); no committed folder has a step with a marker box (wave 5):** open. The driver's word named no decision for it.

The driver's message named the failed replay step "point 3", and its brief listed it second; the items above are matched by what they say. The golden rows and the fixture folders have an empty diff.

### The hard limits at this commit

No live run: no model, simulator, emulator, Appium server, WebDriverAgent or launcher was started, and no address was called but `127.0.0.1`, apart from `npm ci`. The self-check started the installed Chrome headless, with a temporary profile folder it removed, pointed at the console's own server on a free port of `127.0.0.1` over copies of the fixture folders. No test starts a browser. The console was not pointed at the subjects workspace. `package.json` and the lock file: empty diff. `src/`, `test/`, `prompts/`, `viewer/` and the helpers' folder: empty diff. `.sdd/binding.toml`, the CI workflow, the access rule, the spec, the plan and every ADR: empty diff. `.claude/launch.json` differs by sheet item D1's entry and the comma before it. `prototype/`, the design folder, the screens folder and the design hand-off: not touched. The golden rows and the fixture folders: empty diff. Nothing was fetched or vendored: no sound, font or icon file; the tone is made in the page. The page names no outside address, has no inline script or style, and sends only `GET` requests to its own server. No provider and no model is named in a file of this wave. Nothing is pushed.

### A look at the real page

Once, by hand, the server was run on a free port of `127.0.0.1` over copies of the fixture folders and opened in the desktop app's browser pane. The title read "● Needs you · LDATm console", the run's name had "4 more need you" beside it (now "4 others need you"), and Needs you showed `app-ask-open`'s question with the note that its form isn't served. The run list opened under the name, its groups in order, `app-ask-open` marked "Open now"; its foot held the two switches, and the second said the browser blocks notifications. Two flaws were found and fixed then: a segment's words wrapped, and the list's foot was below the window at 1440 px. At 375 px the list was the whole page, which hid the run's name; the Close button was added, 44 px high, and it closes the list and puts the focus back on the name. No console message; nothing scrolled sideways. The server was stopped by its process id and the copies removed. This is no gate.

### For the review session

1. **Look first at `device_view.py`'s `Live` and `Feed`:** the lock around joining and leaving, the end of the device's connection when the last viewer leaves, and what happens when a viewer leaves while a picture is half sent. `test_device_view.py`'s `LiveRoute` holds the behaviour; FF-32.16 and its bad example hold the limits.
2. **Then `main.mjs`,** which grew most: the run list's polling, the signals and the announcements are three loops on one page, with the device view's re-asking a fourth. `tests/main.test.mjs` drives them on a stepped clock.
3. **`selfcheck.py`'s pipe to Chrome:** the descriptors, the end of Chrome when the check ends, and the name rule.
4. **The choices above,** 1, 8, 13, 14 and 16 most: each is a reading of the spec where it leaves something open.

---

## Phase 7 — Review of C0 and C1 (2026-12-21)

The one code review session of the owner's track shape (build, review, fix), over the diff `cdd7af2..88f608d`: waves 1 to 6 and the launch entry. Worktree `.claude/worktrees/track-c-review-0fc453`, branch `claude/track-c-review-0fc453`, cut from `88f608d`. No code, test, fixture, spec, plan, ADR or owner's file was changed; this section and the hand-over note `track-c-review-handover.md` in the shared notes folder are the only writes. Findings are classed by `sdd-converge` (`partial`: built, criterion unmet; `contradicts`: the spec's own text gives the wrong result, so it is the owner's).

### Where it stands

- `git log -1` showed `88f608d`, and the worktree was clean.
- `npm ci --ignore-scripts` in `tooling/ldatm-app/` left `package.json` and the lock file unchanged.
- `python3 -B tooling/ldatm-app/console/run_tests.py`, with no key: **PASS**, 247 Python tests and 19 page test files (170 page tests, 0 fail).
- The review ran `code-review` at the `high` level, two passes over the whole range, then `sdd-converge` for the classes below. No model, simulator, emulator, Appium server or launcher was started. The only address called was `127.0.0.1`, apart from `npm ci`. `selfcheck.py`'s Chrome was not run.
- Read-only looks outside the repository, nothing copied in: the installed driver's `FBMjpegServer.m` (`appium-webdriveragent` 16.12.8) and the real runs root (counts only, below). `ports_notice`'s two commands were run once through its own runner: `lsof` exit 1 with no output, and `socketfilterfw` "Firewall is disabled. (State = 0)". Both match the hand-written samples for "nothing listens", and the line reads `closed`. The "a port listens" samples are still unproven.

### Findings

| Id | Severity | Where | What fails, and how it was shown | Fix | Class | Goes to |
|---|---|---|---|---|---|---|
| CNR1 | High | `static/main.mjs:404` (`open`), with `static/client.mjs:20` (`watch` returns `stop`) | Opening a second run from the run list never stops the first run's watcher. `open()` drops what `watch()` returns, so the first stream stays open and its `onEvents`/`onConnection` still write the page's one `state` and `connection`. **Shown** by a scratch test on the stand-in world (not committed, in this session's scratchpad). Boot on `app-ask-open`, then open `app-pass` from the list: both `EventSource`s stay open (`closed: false`). A `reset` sent on the first stream turned `app-pass`'s five chips from Done/PASS to Waiting. Each switch also keeps one of the server's eight stream places, so after eight switches every new stream gets 429. AC-CN1.11, 1.12, 1.43 and AC-CN0.8's cap are broken in use. `main.test.mjs`'s AC-CN1.43 test switches runs but never looks at the first stream | Keep the handle `watch()` returns and call `stop()` in `open()` before the new `watch`. Ignore callbacks from a handle that is not the newest (a generation number). Add a page test: switch runs, assert the first stream is closed, send `reset` and a row on it, and assert the view is unchanged | `partial` | Fix session |
| CNR2 | Medium | `static/view-runs.mjs:69` (`runRow`) | The run list never shows an ended run's sentence. A row reads "Stage · WORD" (e.g. "Author · STOPPED"); `view-runs.mjs` never reads the `sentence` field `run_list.entry` gives (`grep sentence static/view-runs.mjs` finds nothing). AC-CN5.9 names the run list as a place of the sentence, in the current text and in the owner's decided text (decided item 3). Wave 5's hand-over asked wave 6 for it (its item 14) | Draw `line.sentence` unchanged under an ended line, and add the run list to the AC-CN5.9 test that compares the places (`tests/view-ending.test.mjs`) | `partial` | Fix session |
| CNR3 | Medium | `device_view.py:109` (`on_this_mac`), `server.py:379` (`view_of`) | Live shows whatever device stream is on port 9100 for any run whose intake names this Mac, ended runs included. `on_this_mac` checks only the platform and that the Appium address is loopback. `view_of` answers "stream" for any run while any feed is watched, without a probe, and `live` joins that same feed. So an ended run's Live shows another run's phone under "LIVE · View only". **Shown** by reading both functions: no line reads the run's stages or ending. DR-CN6 doesn't say what a run that isn't running gets | **Recommendation:** the device view answers `none` with the reason "This run isn't running, so there is no live screen." when the run has an `ending` row, or no stage is `running` or `needs_you`. It is one check in `on_this_mac` and one line of DR-CN6. Worth settling before the owner watches the first live run (`OG12`), not before the pull request | `contradicts` (DR-CN6 is silent) | Owner |
| CNR4 | Medium | `stage_state.py:182`, with `project.py:326` and `static/now.mjs:54` | An ask that was answered and never resumed shows two answers at once. DR-CN3's files rule makes the Author chip `needs_you` while `pause-state.json` is there, and the Running now line reads "Author waits for you.". But the ask's wait is `answered`, since its answer file exists, so the Needs you panel reads "Nothing needs you right now.". That breaks AC-CN1.39's "turn together" and AC-CN1.40. **Shown** on the real runs root, read only, counts only: 3 of the 6 runs that read `needs_you` are this case | **Recommendation:** keep the chip's `needs_you`, since a person must resume the run. Give the panel a state for it: "Your answer is saved. The run goes on when whatever started it resumes it." (`CQ-CN8`'s words), with no link. That is a line in DR-CN11's Needs you panel. The other way, DR-CN3's Author files rule becomes "`pause-state.json` whose open wait has no answer", but then a stopped run reads idle or quiet, which hides that it needs a person | `contradicts` (DR-CN3 against AC-CN1.39/1.40) | Owner |
| CNR5 | Medium | `run_list.py:97` (`to_open`) | With no run named, the page opens the run that has waited longest (AC-CN1.46 as written). On real data that is an abandoned pause, not the run going now. **Shown** on the real runs root, read only, counts only: of 351 run folders, 6 read `needs_you`, all started 2026-12-12 or 12-13. The page would open one waiting since 2026-12-12T00:27Z, and the top bar would read "5 others need you" before any new run pauses. The title would read "● Needs you" all the time | **Recommendation:** AC-CN1.46 becomes "the run whose wait opened most recently, else the newest run that is going, else the newest run". It is one `min` turned to `max` in `to_open`, and one word of the criterion. Separately, the owner may close the stale pauses by hand; the console writes nothing. Before the live run, not before the pull request | `contradicts` (AC-CN1.46 on real data) | Owner |

**By severity:** 1 High, 4 Medium. **By who:** 2 for the fix session (CNR1, CNR2), 3 for the owner (CNR3, CNR4, CNR5).

### What was looked at and holds

- **The guard.** DR-CN2's ten rows run in order before any route. Every method goes through `_serve` by `__getattr__`. A request the standard library can't parse is answered by `send_error` with the guard's headers and no route. Absolute-form targets, `//api/...`, `..`, encoded run ids and HTTP/0.9 all end at rows 1, 3 or 5. The token is 32 random bytes, compared by hash in constant time, and is in the page only. `_send` and the stream's writer write only the guard's headers and the route's body. No route was reached without the guard.
- **What the server reads and connects to.** The screen route takes the name as written, needs a row to name it, follows links with `realpath(strict)`, needs a plain file with one link directly in the run's real `sources/`, and opens it with `O_NOFOLLOW`. The page source is read by expat, which stops at a document type. The live pass-through connects to `127.0.0.1` only, on 9100 (DR-CN6; no run file names a port, wave 6's choice 1). It sends one fixed request and passes on only JPEG parts. The part format matches the installed driver's `FBMjpegServer.m` (`Content-type: image/jpeg`, `Server: WDA MJPEG Server`). Nothing a viewer sends reaches the device. No token file, `.env`, `secrets` folder or `runner-checkpoint/` is opened (wave 2's audit-hook test). Nothing is written under a runs root (FF-32.4, FF-32.5).
- **Places and caps.** A stream place is taken under one lock with the check (`take_stream`) and given back in a `finally` however the request ends, refused Live answers included. A Live place and its feed are taken in one step under `Live.state`, and given back by `Reply.done` in the same `finally`. The last viewer's leave ends the device connection. A feed that ends by itself is replaced on the next join. CNR1 is the only way found to keep a place for as long as the page lives.
- **`selfcheck.py`.** It drives the installed Chrome over `--remote-debugging-pipe` (descriptors 3 and 4, no port), with a `TemporaryDirectory` profile, `--disable-background-networking` and `--host-resolver-rules` mapping every name but `127.0.0.1` to nothing. It opens no person's profile and points Chrome at the console's own server only. `close()` asks `Browser.close`, waits for the process, and kills it after 30 s. The profile folder is removed only after Chrome has exited. The resolver rule stops names, not numeric addresses; the page's content policy stops the page itself from reaching any other host.
- **The page.** No inline script or style, no `innerHTML` or other HTML setter, and no `POST` or other method in `static/`. `dom.mjs` takes tags and attributes from fixed lists. A link is an in-page name or a loopback address with a port, with `target="_blank"` and `rel="noopener noreferrer"`. A picture is the console's own screen or live route. Every run text is a text node. Attention and announcements behave as wave 6's choices 13 to 17 say.
- **`CN17` and the owner's files.** `wdaBindingIP` `127.0.0.1` is in `xcuitest_session_capabilities`, in the provision probe's script and in the authoring boot script. Each has a selftest case that runs the script against stand-ins and reads what is sent. The capabilities are always built fresh, so no older record lacks the key. `.sdd/binding.toml` line 9, the CI step and the launch entry equal sheet items D2, D3 and D1 word for word.

### The changes to earlier waves' tests

| Commit | Change | Verdict |
|---|---|---|
| `13e7795` | `test_a_path_outside_the_table_is_not_found` lost `/api/runs`, `/api/runs/run-a/rows` and `/api/runs/run-a/stream` (now routes) and gained `/api/runs/run-a/form` (C2's), `/api/runs/` and `/api/runs/run-a/ROWS` (near-misses). `with_stand_ins()` puts the stand-ins first | **Holds.** It still has nine paths outside the table, one of them a later step's row. The new routes' own refusals are tested in their files. Stand-ins first only decides which route answers a path both share, on the stand-in server that tests the command rows. `test_every_route_is_behind_the_guard` still walks `srv.ROUTES` itself |
| `0a85ec4` | `test_no_write_call` compared the number of server modules with the length of `BUILT`; it now asserts the ten modules of wave 3 are among those read | **Holds, and is stronger.** The old comparison was between two unrelated counts. The new one names each module as a floor. `bench.server_code()` is still every console module but the two tools, so wave 6's `device_view.py` is read by the write rule |
| `7a5b712` | AC-CN1.21's last line asserted the page stops asking for the run list once a run opens (`asked() === 4`); it now asserts the list is asked on (8) and that one stream is open. Wave 5's Live test read "This page doesn't open the device's live view yet." | **Holds.** AC-CN1.47 and the signals need the list asked for as long as the page is open (wave 6's choice 8), so the old line asserted something the accepted spec doesn't want. "No second run opens" is kept by the stream count. The Live test now reads "Looking for the device's screen" while the page asks. The check that the adapter's reason is shown as text, markup and all, moved to a new AC-CN1.28 test with the route's real answer shape `{mode, reason}`; the old one passed `{state}`, a key the route never sends. Neither test can see CNR1, which needs its own test |

### Decided by the owner, 2026-12-21

1. **Decided 2026-12-21, for the fix session.** Add `wdaBindingIP` `127.0.0.1` to the device session of the replay script that `author_stamp.py` stamps, with a selftest case. Where it is: `build_driver` in the stamped script's text, `tooling/ldatm-skills-bundle/_ldatm/author_stamp.py:1271` to `1279`. It needs one line, `options.set_capability("appium:wdaBindingIP", "127.0.0.1")`, before `webdriver.Remote`. The selftest case can run the stamped `build_driver` against stand-ins, as `intake_form._selftest_sent_capabilities` does. This changes the helpers' folder outside the tasks the hard limits name (`CN17`, …), on the owner's word. It joins the first eval cut (sheet item C1), and only scripts stamped after it carry the line.
2. **Decided 2026-12-21, for the fix session.** DR-CN3's `needs_you` row, first cell, becomes exactly: "The last row of the stage is `paused`, or `stage_ended` with outcome `paused`". The build already does this (`stage_state.py:121`), so only the spec's text changes, with a dated row in its table of changes.
3. **Decided 2026-12-21, for the fix session.** AC-CN5.9 becomes exactly: "Every ending shall be shown as one of the six kinds of DR-CN5, in the stage chip, the "Running now" line, a final block in the timeline and the run list. The "Running now" line, the final block and the run list shall give the same sentence; a finished stage's chip shall give its one fact, as AC-CN1.20 says." The chip needs no change. The run list's half is CNR2, which this text still requires. Any other line of the spec that lists where the sentence is shown is brought into step in the same edit.
4. **Backlogged** until after the first live run: a failed replay step's words and screen, empty at the source.

### Before a pull request

CNR1 and CNR2, and decided items 1 to 3. CNR3, CNR4 and CNR5 wait for the owner's answers. None blocks the pull request, but the review recommends settling all three before the owner watches the first live run (`OG12`): each changes what that run's page shows.

## Phase 8 — Fixes after the review of C0 and C1 (2026-12-21)

The one fix session of the owner's track shape (build, review, fix). Worktree `.claude/worktrees/track-c-fixes-0d364c`, branch `claude/track-c-fixes-0d364c`, cut from `894ed9c` (Phase 7). It fixes `CNR1` and `CNR2` and applies the owner's decided items 1 to 3 of Phase 7. While it worked, the driver sent the owner's decisions on `CNR3`, `CNR4` and `CNR5`, made on screen on 2026-12-21, each the review's recommendation, with exact text; they are applied too. No live run was made, no package was added, and no question was put to the owner. Outcomes are classed by `sdd-converge`.

### Where it stands

- `git log -1` showed `894ed9c`, and the worktree was clean. `npm ci --ignore-scripts` left `package.json` and the lock file unchanged.
- **Baseline at `894ed9c`, no key:** `test_gate` exit 0: 16 helper selftests pass; app tests 743, 741 pass, 0 fail, 2 todo; viewer 41; the console's 247 Python tests and 19 page test files (170 page tests). `check_gate` exit 0 (12 families, 0 drifted). The typecheck exit 0. The docs lint: 2 bundles, 0 warnings, 0 failures. The console's count was taken on a clean copy of `894ed9c` in the scratchpad, since the first run overlapped this session's edits.
- **After `CNR1`, `CNR2` and items 1 to 3, no key:** `test_gate` exit 0: 16 helper selftests pass, `author_stamp.py` with its new case; app tests 743, 741 pass, 0 fail, 2 todo, as before; viewer 41; the console's 248 Python tests (one new) and 19 page test files with 172 page tests (two new), 0 fail. `check_gate`, the typecheck and the docs lint as before.
- **After `CNR3` to `CNR5` as well, no key:** `test_gate` exit 0: 16 helper selftests; app tests 743, 741 pass, 0 fail, 2 todo; viewer 41; the console's **250** Python tests and 19 page test files with **173** page tests, 0 fail. `check_gate` exit 0. The typecheck exit 0. The docs lint: 2 bundles, 0 warnings, 0 failures, with this section written.

### Outcomes

| Id | Class | Outcome | What changed | The test that shows it, red first |
|---|---|---|---|---|
| CNR1 | `partial` | **fixed** | `static/main.mjs`: `open()` keeps the handle `watch()` returns and calls its `stop()` before the next `watch`. `stop()` closes the stream, clears the client's timers, and makes every later callback of that watcher a no-op (the client's own `source !== mine` and `stopped` checks), so no generation number was needed | `tests/main.test.mjs`, "a run opened from the list closes the stream of the run open before, and that stream's events change nothing". Boot on `app-ask-open`, open `app-pass` from the list: the first stream is closed, one stream is open; a `reset`, a row and a drop on the first stream change no chip, the "Running now" line or the connection pill; after eight more switches one stream is open. **Red** on `894ed9c`: "the stream of the run open before is closed", `false !== true` |
| CNR2 | `partial` | **fixed** | `static/view-runs.mjs`: an ended run's row draws the line's `sentence` unchanged, as a text, in a `run-sentence` span after the row's other parts; a line that is not ended, or can't be read, draws none. `static/parts.css`: `.run-sentence` takes the row's whole width, so the sentence sits under the line | `tests/view-runs.test.mjs`, "an ended run's row shows its sentence unchanged…" (**red**: no `run-sentence` node). `tests/view-ending.test.mjs`, AC-CN5.9's test of equal sentences now compares the "Running now" line, the final block and the run list on all seven ended folders (**red**: the run list gave `""`). `tests/test_run_list.py`, `test_an_ended_runs_sentence`: the server's line for each ended fixture folder carries the golden ending row's kind, stage and sentence unchanged; it guards the line the page test draws and passed from the start, since the server already did this |
| CNR3 | `contradicts` | **decided 2026-12-21, applied** | DR-CN6 gains the decided bullet. `device_view.py`: `on_this_mac` first asks `running(facts)`, which reads the stages from the run's files (the retry page is not asked; an intake that waits on it reads `running`, which counts the same) and its ending; a run with an ending, or no stage `running` or `needs_you`, gets `none` with "This run isn't running, so there is no live screen.". The device route answers that, and the live route gives such a run 404 `no_live_screen` and takes no place, as it does for every `none` | `tests/test_device_view.py`: `Port.test_a_run_that_isnt_running`, over all eighteen folders with a stream listening: the eight that ended or have nothing going get the reason and are never asked (**red**: an ended run got `stream`). `DeviceRoute.test_a_run_that_isnt_running`: while a running run is watched, `app-pass` and `skill-path-authored` get the reason from `…/device` and 404 from `…/live` (**red**: `…/live` streamed to the ended run) |
| CNR4 | `contradicts` | **decided 2026-12-21, applied** | AC-CN1.40's decided text. `static/view-needs.mjs`: with no wait open, a stage that is `needs_you` whose newest wait is `answered` gives the panel "Your answer is saved. The run goes on when whatever started it resumes it.", with the empty state's look, no link and no needs-you header. The chip and the "Running now" line are as built | `tests/view-needs.test.mjs`, "while a stage needs a person and its newest wait is answered…": `app-ask-answered` with its Author stage `needs_you` reads the sentence, no link; the chip and the line stay needs-you; an open newest wait still shows the header; a `needs_you` stage with no wait, and an answered wait in a running stage, read "Nothing needs you right now." (**red**: the panel read "Nothing needs you right now.") |
| CNR5 | `contradicts` | **decided 2026-12-21, applied** | AC-CN1.46's decided text. `run_list.py`: `to_open` takes the `max` of the waiting runs, not the `min`: the wait that opened most recently; a wait with no known time only when no wait's time is known; of equal times, the newer run. `tooling/ldatm-app/README.md`'s sentence on the run a page opens says the same | `tests/test_run_list.py`: `test_the_run_to_open` and `test_one_hundred_and_every_run_that_waits`, their two picks changed to the decided rule (below), and a new case: with only a wait of unknown time left, that run opens. **Red**: `'waits-since-0900-20' != 'waits-since-0901-19'` and `'old-ask' != 'old-review'` |
| D1 (`CNF1`) | decided | **applied** | `tooling/ldatm-skills-bundle/_ldatm/author_stamp.py`: the stamped script's `build_driver` sets `options.set_capability("appium:wdaBindingIP", "127.0.0.1")` before `webdriver.Remote`. Only scripts stamped from now on carry the line. The owner cuts the eval version; this session cut none | `_selftest_build_driver`: stamps a fixture run, runs the stamped `build_driver` against stand-in Appium options and reads what it sends: `appium:wdaBindingIP` `127.0.0.1`, and its other capabilities as before. **Red**: "the stamped script must send appium:wdaBindingIP 127.0.0.1, got {…}" |
| D2 | decided | **applied** | The spec's DR-CN3 `needs_you` row, first cell, exactly as decided. No code change: `stage_state.py` already reads `stage_ended` with outcome `paused` as `needs_you`. It settles wave 2's parked 1 (DR-CN3's `needs_you` wording) | The text only; `tests/test_stage_state.py` already covers the behaviour |
| D3 | decided | **applied** | AC-CN5.9's whole text, exactly as decided. No change to the chip's code. `CN56`'s parked part is settled by this decision; its row says so | `tests/view-ending.test.mjs`, AC-CN5.9's test: the line, the block and the run list equal on every ended folder; the chip of a finished stage gives its fact (`app-pass`, `runner-made`, `app-replay-failed`), and the chip of the four others gives the sentence |

`git diff` on the spec shows five changes and nothing else, in a commit of their own: decided items 2 and 3, AC-CN1.40, AC-CN1.46, and the new bullet of DR-CN6.

### Changes to earlier tests

- `tooling/ldatm-skills-bundle/_ldatm/author_stamp.py`, `_selftest_locks`: the pinned hash of the plain stamped script, `_PLAIN_SCRIPT_SHA`, moved from `c082bea7…` to `683088cb…`. The owner's line changes the script. Stamped by the old and the new code, the two scripts differ by that one line and nothing else; the old code still gives the old hash. The assertion is as strict as before.
- `tests/view-ending.test.mjs`, AC-CN5.9's test of equal sentences: its title and its comment now follow the decided text, and its list of places grew from the line and the block to the line, the block and the run list; the last check of `app-infra` grew from three places to four. The chip's assertions are as they were.
- `tests/test_device_view.py`, `test_a_third_viewer_is_refused`: its second run was `app-pass`, an ended run, which may no longer have a live screen (CNR3). It is now `app-ask-open`, a run a person is asked about. Every assertion is as it was.
- `tests/view-needs.test.mjs`, AC-CN1.40's empty-state test: its `intake-waiting` case, an approval marked answered while the Intake stage stays `needs_you`, is the case the decided text names. It now asserts the saved sentence, no link and no header, in place of "Nothing needs you right now."; the other three folders are asserted as before.
- `tests/test_run_list.py`: `test_one_hundred_and_every_run_that_waits` now expects `old-review` (the wait ten seconds newer) in place of `old-ask`, and `test_the_run_to_open` expects `waits-since-0901-19` in place of `waits-since-0900-20`, as the decided AC-CN1.46 says. Its docstring and message follow the text; it gained one case.
- New tests only, nothing else changed: one in `tests/main.test.mjs`, one in `tests/view-runs.test.mjs`, one in `tests/test_run_list.py`, two in `tests/test_device_view.py`, one in `tests/view-needs.test.mjs`, one selftest case in `author_stamp.py`.

### New, for the owner

1. **DR-CN5's last line still says the chip gives the same sentence.** Spec line 543: "The same sentence is used in the chip's fact, the "Running now" line, the final block and the run list." The decided AC-CN5.9 says a finished stage's chip gives its one fact. Phase 7's item 3 asked to bring such a line into step in the same edit, and to add a dated row to the spec's table of changes for item 2. This session's brief allowed the two decided lines only and gave no text for either, so both are left for the owner. A text that fits: "The same sentence is used in the "Running now" line, the final block and the run list, and in the chip of a stage that didn't finish."
2. **`CN22`'s row** still reads "One row of DR-CN3 is parked". Decided item 2 settles it; the row was left as it is, since only `CN56` was named to be marked.
3. **Which wait of a run counts for AC-CN1.46.** A run's line keeps the time of its *oldest* open wait (`since`, and `waiting_since` on the page). `to_open` now compares those times across runs and takes the newest, as the review's "one `min` turned to `max`" says. A run with two open waits is ranked by its older one, not by the wait that opened most recently. No fixture has two open waits; a word from the owner settles it if it matters.
4. **The commits.** The brief asked for the code as one commit and the spec as a second. The decisions on `CNR3` to `CNR5` came after both were made. The spec commit was amended to hold all five spec changes. The code for `CNR3` to `CNR5` and this section's update are a third commit on top, since folding them into the first would need a reset, which the brief rules out.

### The owner's sitting on the new points (2026-12-21)

On screen, each the recommended choice:

1. **DR-CN5's last line** ("Accept the line"): replaced, exactly, by "The same sentence is used in the "Running now" line, the final block and the run list, and in the chip of a stage that didn't finish." Text only; the code already does this.
2. **`CN22`'s row:** its note now says the row of DR-CN3 was parked and is settled by the decided `needs_you` text. No decision was needed.
3. **Two open waits** ("Keep as built"): no code change. A run's waiting time is the opening time of its oldest open wait, for its line and for AC-CN1.46's pick. Revisit only if a live run shows two open waits at once.

### The hard limits at this commit

`package.json` and the lock file, `src/`, `test/`, `prompts/`, `viewer/`, the fixtures and golden rows, `.sdd/binding.toml`, the CI workflow, `.claude/launch.json`, the plan, every ADR, `prototype/`, the design folder, the screens folder and the design hand-off: empty diffs. In the helpers' folder only `author_stamp.py` changed. The spec changed by the five decided texts. `tooling/ldatm-app/README.md` changed by one sentence, the run a page opens. No model, simulator, emulator, Appium server or launcher was started, the only address called was `127.0.0.1` apart from `npm ci`, and `selfcheck.py`'s Chrome was not run.
