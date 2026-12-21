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
| CN10 | Re-ground (tracks plan, R9). Run the baseline gates and record the counts. Read what the earlier units left: the rows in `src/wire/events.ts`, the reasons list, whether `run` is in `cli.ts`. Check each file of the spec's §3.4 against the helpers' schemas and selftests. Write what differs into the wave's hand-over | OG1 to OG4 | S | | The counts are recorded; every difference is listed or "none" |
| CN11 | `limits.py` and `static/limits.mjs` with DR-CN13's numbers; `run_tests.py`; `tests/test_limits.py` | CN10 | S | AC-CN5.35 | Red first: the parity test fails with one number changed. Then equal (FF-32.17) |
| CN12 | `guard.py`: `admit` with DR-CN2's ten rows in order, and the headers | CN11 | S | AC-CN0.1 to 0.6, 0.8, 0.11 | Red first: one test for each row fails on an `admit` that admits all. Then each sees its status and `error` (FF-32.2) |
| CN13 | `server.py`: `make_server` on `127.0.0.1`, the route table of DR-CN1 with C0's routes, every route through `admit`; `GET /api/health` | CN12 | S | AC-CN0.9, 0.10 | Red first: a route added without the guard makes the every-route test fail. Then FF-32.1 and FF-32.3 pass |
| CN14 | The session token; `GET /` with the token in a `meta` tag; `GET /static/<name>` from a list made at start | CN13 | S | AC-CN0.3, 0.12, 0.13 | Red first: a POST with a wrong token gets 200 on a stand-in route. Then 403; the token is in the page and in no file or log line; a static name outside the list gets 404 |
| CN15 | `tests/test_source_rules.py`: one listening socket, no outbound address but loopback, imports from the standard library and the viewer only; every fitness function's test title names its id and ADR 0032 | CN13 | P | AC-CN0.16, AC-CN5.34, 5.36 | Each rule fails on its committed bad example and passes on the code |
| CN16 | `ports_notice.py`: the two readings through a handed-in command runner, with sample outputs under `fixtures/samples/`; the line in `/api/health` | CN13 | P | AC-CN0.14 | Red first on a sample where both ports listen on every interface. Then the line is given; a failed reading gives "not known"; the commands' arguments are fixed lists |
| CN17 | `wdaBindingIP` with `127.0.0.1` in the capabilities `intake_form.py` and `author_observe_act.py` build; one case in each helper's selftest. The owner accepted G0-2 | CN10 | P | AC-CN0.15 | Red first: the selftest case fails. Then it passes and `run_selftests.py` passes |
| CN19 | **Gate.** The baseline `test_gate` and `check_gate`, `run_tests.py`, the typecheck, the docs lint. Then line 9 of `.sdd/binding.toml` and the CI workflow's new step are set to the exact text of sheet items D2 and D3, and `test_gate` is run once more as changed | All | S | | All green, counts recorded; the hard limits' empty diffs hold; the two files differ from before by the sheet's text and nothing else |

---

## C1 — the read-only console

### Wave 2 — the fixture folders and the projection

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN20 | The eighteen fixture run folders of the plan's §3 under `fixtures/runs/`, and the script that makes their pictures | CN19 | S | AC-CN5.28 | `schema_check.py` accepts each fixture's intake, meta and verdict files; `validateRow`'s rules, read from `src/wire/events.ts`, hold for every events row but the damaged folder's |
| CN21 | `project.py`: the readers (the viewer's `read_events` and `read_lines`), the `run` row, the `note` rows, the order key | CN20 | S | AC-CN1.1 to 1.3, 1.5 to 1.7 | Red first: the damaged folder raises. Then it gives rows and one note with counts; the same folder projected twice gives equal rows |
| CN22 | `stage_state.py`: DR-CN3 from rows, and from files where a stage has no row; the one fact | CN21 | S | AC-CN1.16, 1.19, 1.20 | Red first: a table test over all eighteen folders fails on an empty function. Then every row passes, the skill-path folders included |
| CN23 | The `turn`, `thinking`, `step`, `refusal` and `file` rows; a step joined to its tool rows by call id | CN21 | P | AC-CN1.22, AC-CN5.30 | Red first on `app-author-running`. Then its rows match; a refused call shows field names and no value |
| CN24 | The `wait` and `answer` rows from the pause files and the forms' files, and the two waits read from the files alone (`walkthrough_needed`, `retry_choice`); a page's address checked against the loopback pattern | CN21 | P | AC-CN1.26, 1.37, AC-CN5.12 | Red first on `app-ask-answered`. Then one wait, the answer marked "asked again", the next form's wait; an address on another host gives no link; `walkthrough-needed` gives one wait and `retry-waiting` gives one only while its page answers |
| CN25 | `words.py`: DR-CN5's map and the plan's §4; the `replay` and `ending` rows | CN22 | P | AC-CN1.18, AC-CN5.9 to 5.11 | Red first: a code outside the map gives "unknown". Then it gives the code; each ending fixture gives its kind and sentence |
| CN26 | The golden rows under `fixtures/golden/`, one file for each folder; the rule for what a row never holds | CN23 to CN25 | S | AC-CN1.7 | FF-32.9 passes; a row with a `token` key or a value over 64 KB fails the rule on its bad example |
| CN29 | **Gate.** As `CN19` | All | S | | All green, counts recorded |

### Wave 3 — serving rows

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN30 | `publish.py`: the rows in memory, the cursor, `GET …/rows` with `reset` | CN29 | S | AC-CN1.8, 1.10, 1.12 | Red first: a cursor from another start mark gets a partial list. Then it gets `reset` and every row; a second page's rows equal the first's |
| CN31 | The poll with a handed-in clock: changed files only; a changed row published again under its key | CN30 | S | AC-CN1.11, 1.13 | Red first: a line appended to a fixture's copy isn't published. Then it is within one step; an unchanged folder publishes nothing |
| CN32 | `GET …/stream`: ids, `Last-Event-ID`, the comment line, the cap on streams | CN31 | S | AC-CN0.8, 1.10, 1.14 | Red first: a reconnect with an id gets every row. Then only the later ones; the ninth stream gets 429 |
| CN33 | `screens.py` and `GET …/screen/<name>`: only a file a row names, inside the run folder, links followed; marker boxes in percent from the page source | CN30 | P | AC-CN0.7, 1.30 | Red first: a link inside the folder to a file outside it is served. Then 404 with `file_refused`; a box's four percentages match a hand-worked case |
| CN34 | `run_list.py` and `GET /api/runs`: the order, the 100 and every run that needs a person, an unreadable folder, the run to open | CN30 | P | AC-CN0.6, 1.42, 1.44 to 1.46 | Red first on a runs root with 120 stand-in folders. Then 100 and the two that wait; the pick is the longest-waiting run |
| CN35 | The "Running now" state as one pure function of the rows and the time; quiet | CN30 | P | AC-CN1.17, 1.21 | Red first: an open stage with a record 121 seconds old reads "running". Then "quiet" with the time |
| CN36 | `tests/test_writes_nothing.py` and the write rule in `test_source_rules.py` | CN32 to CN34 | S | AC-CN1.4, AC-CN5.29 | FF-32.4: names, sizes, hashes and change times equal after every route. FF-32.5 fails on its bad example |
| CN39 | **Gate.** As `CN19` | All | S | | All green, counts recorded |

### Wave 4 — the page's shell

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN40 | `static/index.html`: the skip link, the landmarks, the three regions in source order, the two live regions. `tests/test_page_structure.py` | CN39, OG5 | S | AC-CN5.3, 5.7, 5.21 | Red first: the structure test fails on an empty page. Then FF-32.13 passes |
| CN41 | `static/tokens.css`: DR-CN9 in both themes, the scales, the motion query. `tests/test_tokens.py` | CN40 | P | AC-CN5.13 to 5.15, 5.17, 5.18 | Red first: one pair set to 4.4 to 1 fails. Then FF-32.11 passes for every pair in both themes |
| CN42 | `static/layout.css` and `parts.css`: the grid areas, the two width rules, the column widths, the 44 px rule, the fixed footer | CN41 | S | AC-CN5.4 to 5.6, 5.8 | FF-32.12: no literal colour, size or time; both width rules are present with the spec's numbers |
| CN43 | `static/state.mjs`: `reduce`, by key and by order. `tests/state.test.mjs` | CN39 | P | AC-CN1.11, 1.12, 1.25 | Red first: a row folded twice shows twice. Then FF-32.10 passes over every golden file, shuffled |
| CN44 | `static/client.mjs`: the stream client, the fallback, the connection's three states, with handed-in timers and a stand-in `EventSource` | CN43 | P | AC-CN1.9, 1.15 | Red first: a dropped stream stays "live". Then "reconnecting" at 2 s, "none" at 15 s, requests every 2 s, and "live" again |
| CN45 | `static/dom.mjs`, `view-strip.mjs`, `view-now.mjs`, and `main.mjs` wiring them | CN43 | S | AC-CN1.19 to 1.21, AC-CN5.1, 5.16 | Red first: a fixture's text with a script tag comes out as an element. Then as text (FF-32.7); each stage's chip has an icon and a word |
| CN46 | `tests/test_static_rules.py`: no outside address, no inline script or style, no password box, no platform word, no engine word, no provider or model name | CN45 | P | AC-CN5.2, 5.26, 5.27 | FF-32.6 and FF-32.8 each fail on a committed bad example and pass on the files |
| CN49 | **Gate.** As `CN19` | All | S | | All green, counts recorded |

### Wave 5 — the timeline and the device panel

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN50 | `static/view-timeline.mjs`: a tree for each row kind of DR-CN4 | CN49 | S | AC-CN1.22, 1.23, 1.26, AC-CN5.30, 5.33 | Red first: the tree test fails on `app-ask-answered`. Then each kind's tree matches; no tree says the model is writing |
| CN51 | `static/follow.mjs`: following, the 48 px rule, the count, the jump | CN50 | P | AC-CN1.24, 1.25 | Red first: a row arriving while scrolled up moves the position. Then it doesn't, and the count is one |
| CN52 | Thinking folded with its sentence count; "The model is working". No reveal: the owner chose whole turns (W1) | CN50 | P | AC-CN5.31 | Red first on a folder whose newest row is a device step. Then the line shows, and goes when a turn lands |
| CN53 | `static/view-device.mjs`: the saved screen, Before and After, the caption, the empty boxes, the markers | CN50 | S | AC-CN1.27, 1.29 to 1.32 | Red first: a missing screen shows the last one. Then the empty box; an observe step has no After; the frame's ratio is the picture's |
| CN54 | Picking a step: the row, the header, "Follow newest", Escape, Live | CN53 | P | AC-CN1.36 | Red first: a new row replaces the picked screen. Then the pick holds until cleared |
| CN55 | `static/keys.mjs` and the labels of DR-CN12 for chips, rows, markers and controls | CN54 | P | AC-CN5.20, 5.22, 5.25 | Red first: `End` in a text box jumps the timeline. Then it doesn't; each label matches DR-CN12 on a fixture |
| CN56 | `static/view-ending.mjs`: the final block; the same sentence in the chip, "Running now" and the block; a failed replay step | CN50 | P | AC-CN5.9 to 5.11 | Red first: two places differ on `app-infra`. Then the three are equal for every ending fixture |
| CN59 | **Gate.** As `CN19` | All | S | | All green, counts recorded |

### Wave 6 — Live, waits, the run list, attention

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|---|---|---|---|---|---|
| CN60 | `device_view.py`: the port, the adapter for the iOS stream, the "none" adapter; `GET …/device` | CN59 | S | AC-CN1.28, AC-CN5.26 | Red first: nothing listening gives an error. Then `none` with a reason; the reply holds no host and no port |
| CN61 | `GET …/live`: the pass-through from a stand-in stream on this Mac; two viewers; the close | CN60 | S | AC-CN1.33 to 1.35 | Red first: the stand-in still has a connection after the last viewer leaves. Then none; a third viewer is refused; FF-32.16 |
| CN62 | `static/view-needs.mjs`: the wait with "Open the form"; the check that the form is served; the empty state. The page sends no command | CN59 | P | AC-CN1.37 to 1.41 | Red first: a form whose listener is gone shows a link. Then it says the form isn't served; a source rule finds no `POST` in C1's page code |
| CN63 | `static/view-runs.mjs`: the list, the filter, its keys, the count in the top bar | CN59 | P | AC-CN1.43 to 1.47 | Red first on a list with two waiting runs. Then they are first, and the count is one beside the open run |
| CN64 | `static/attention.mjs`: the title, the tone, the notification, once for each wait | CN62 | P | AC-CN1.48 to 1.53 | Red first: a reload signals again. Then once; a notification's text holds no question; no permission is asked without a click |
| CN65 | `static/announce.mjs`: the queue, the rate, the focus rule when a wait opens | CN62 | P | AC-CN5.19, 5.23, 5.24 | Red first: three waits in a second make three announcements. Then one; the focus stays in a text box |
| CN66 | `selfcheck.py` and the page's `?selfcheck=1` block | CN62, CN63 | S | AC-CN5.4 to 5.6 | With a Chrome: the three widths pass, and a stylesheet with the wide rule removed fails. Without: "no Chrome found", exit 0 |
| CN67 | The console's section in `tooling/ldatm-app/README.md`; the hand-over of C0 and C1 for the review session, with what was parked | All above | S | | The docs lint passes; the hand-over lists what the self-check did and names every parked task or "none" |
| CN69 | **Gate.** The gates of `CN19`, and the self-check's result. Then the console's entry is added to `.claude/launch.json`, to the exact text of sheet item D1. **The unattended run stops here** | All | S | | All green, counts recorded; FF-32.4 and FF-32.13 pass again; the launch file differs from before by the sheet's entry and nothing else |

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
