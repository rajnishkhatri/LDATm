---
type: plan
title: 'Plan: unit C — the console'
description: >-
  PLAN-OK 2026-12-20, by the owner: accepted as first drafted, revised, and
  the revisions confirmed the same day. Built for C0 and C1 only, by the
  owner's answer. The plan for the spec ldatm-console: the design choices
  and what each rejected, the files, the data shapes the spec leaves open, the
  plain words for each reason code, how a page is checked with no person
  watching, twelve build waves in five groups (C0 to C4) for an unattended
  build, the governance table of fitness functions FF-32.1 to FF-32.18, and
  the seams that need the owner. The console is one new folder beside the run
  viewer: a Python server on the standard library and a page of plain modules
  with no build step and no package. Two form helpers gain functions in C2 and
  C3. Nothing changes in the app's TypeScript source.
tags: [sdd, plan, mobile-test-automation, ldatm, console, frontend, hitl, ports-and-adapters]
---

# Plan: unit C — the console

**Status:** **PLAN-OK — 2026-12-20, by the owner.** Asked whether they accept the plan (item S2 of [the approval sheet](ldatm-console.approval-sheet.md)), the owner answered "Accept the plan". That answer was to the first draft (commit `570e742`). The text was then revised with [the spec](../specs/ldatm-console.spec.md), SPEC-OK 2026-12-20, so the revisions went back to the owner once (commit `6f81349`). Asked "Do you confirm the rest of the console's revisions: R1 to R10, the seven new defaults N1 to N7, and points P3 (rows 8 to 14 of the access rule are approved but not in force until their step is built) and P4 (the retry page's Host check goes with wave 10)?", the owner answered "Confirm all". Two points were asked apart: on `CN17`, which changes two helpers in wave 1, the owner answered "Keep it in wave 1" (P1); on the wording of the note for ADR 0021, "Name C0 and C1 (Recommended)" (P2). The sheet's last section holds the list, the three questions and the answers. No task has been started.

**What is approved for building.** Steps C0 and C1: waves 1 to 6, then one review session and one fix session. The unattended run stops there (the owner's answer H1). Waves 7 to 10 wait for the owner's decision after a live run. Waves 11 and 12 wait for the stage runner's build and the owner's word.

**With it:** [the task list](ldatm-console.tasks.md), [ADR 0032, Accepted 2026-12-20](../../architecture/adrs/application/mobile-test-automation/0032-add-a-local-console-page-beside-the-run-viewer-under-one-guard.md) and [the access rule, approved 2026-12-20](ldatm-console.access-rule.md).

## 1. Design choices

Each names what it buys and the simpler thing it was chosen over.

1. **The run folder is read again each time; the server keeps no state on disk.** A page's cursor is a count into rows the server worked out in memory since it started. A restart gives a new start mark, and every page gets the rows again. *Rejected:* a saved index of rows. It would be a second record, and it could disagree with the folder.
2. **One projection, on the server, in Python.** The page gets rows that are ready to draw. *Rejected:* sending the raw files to the page and working the rows out there. The page would then hold the files' shapes, the platform's words and the join rules, and none of it could be tested without a browser.
3. **The console is its own server, beside the viewer's.** It imports the viewer's readers and changes none of them. *Rejected:* growing `build_viewer.py`. The viewer takes no command and has 33 tests around that fact; a server that takes commands needs a guard the viewer doesn't.
4. **The page is plain modules with no build step.** Each view is a pure function from state to a small tree of plain objects, and one thin file turns a tree into elements with `textContent`. This is the one new abstraction on the page (the G1 case). It buys two things: every view is tested by `node --test` with no browser, and no text from a run can become markup, because the only code that touches the page has no way to set HTML. *Rejected:* writing to the page directly in each view, which is shorter and can't be tested without a browser; and a drawing library (spec F18).
5. **A form is drawn once.** The form's region is keyed by the form token. The stream updates everything around it and never the form. *Rejected:* redrawing the panel on each row and restoring what was typed, which is where a hand-written page loses a person's text.
6. **The answer's check stays in the helper.** The console's server imports the helper and calls one function. *Rejected:* running the helper as a child for each answer (slower, and the token would cross a command line), and copying the check (spec F20).
7. **The device view is a port on the server.** The page asks the console server for a stream and never learns a port. *Rejected:* the page connecting to the device's port itself, as the prototype does through its own pass-through. The content security policy forbids it, and the page would hold a platform's port number.
8. **The run commands are an argument list to the app's own command line.** *Rejected:* importing the runner. The console's server is Python and the runner is TypeScript; the command line is the seam unit B wrote for exactly this.
9. **One command runs the console's tests.** `run_tests.py` runs the Python tests and then `node --test` over the page's modules. *Rejected:* putting the page's tests under the app's `test/` folder. They would be compiled by the app's TypeScript build and would tie the console to it.
10. **The fixture run folders are the console's own.** They are written by hand from the helpers' schemas. *Rejected:* using unit B's fixture folders, which may not exist when C1 is built. `CN125` compares the two once both exist.

## 2. Files

**New, all under `tooling/ldatm-app/console/`**

| File | What it holds | Step |
|---|---|---|
| `limits.py`, `static/limits.mjs` | The numbers of DR-CN13 | C0 |
| `guard.py` | `admit(request) -> Refusal or None`, the headers | C0 |
| `server.py` | `make_server`, the route table, `main`. The one listening socket | C0 |
| `ports_notice.py` | How ports 8100 and 9100 listen; the firewall's state | C0 |
| `project.py` | The projection: a run folder to console rows | C1 |
| `stage_state.py` | DR-CN3: a stage's state from rows or files | C1 |
| `words.py` | DR-CN5 and §4 below: ending kinds and sentences | C1 |
| `publish.py` | The rows in memory, the cursor, the file poll, the stream | C1 |
| `run_list.py` | The run list and the pick of the run to open | C1 |
| `screens.py` | A saved screen by name, confined; marker boxes in percent | C1 |
| `device_view.py` | The port, the iOS stream adapter, the "none" adapter, the pass-through | C1 |
| `forms.py` | The forms port over the two helpers | C2, C3 |
| `run_commands.py` | The run-commands port over the app's command line | C4 |
| `static/index.html` | The page: landmarks, regions, live regions. No inline script or style | C1 |
| `static/tokens.css`, `layout.css`, `parts.css` | DR-CN9; the grid and the two width rules; the components | C1 |
| `static/dom.mjs` | A tree to elements. The only file that touches the page | C1 |
| `static/state.mjs` | `reduce(state, row)`, pure | C1 |
| `static/client.mjs` | The stream client, the fallback, the connection's state | C1 |
| `static/view-strip.mjs`, `view-now.mjs`, `view-timeline.mjs`, `view-device.mjs`, `view-needs.mjs`, `view-runs.mjs`, `view-ending.mjs` | One pure view each | C1 |
| `static/follow.mjs`, `announce.mjs`, `attention.mjs`, `keys.mjs` | The follow rule, the announcement queue, the attention decision, the key map. Pure | C1 |
| `static/main.mjs` | Wires the above to the page, the timers and the browser's interfaces | C1 |
| `static/view-form-ask.mjs`, `view-form-review.mjs`, `form-host.mjs`, `send.mjs` | The forms, the draw-once host, the send state machine | C2 |
| `static/view-form-approval.mjs` | The intake approval | C3 |
| `static/view-start.mjs`, `view-stop.mjs` | Start, resume, stop | C4 |
| `selfcheck.py` | Finds a headless Chrome, opens the page, reads what it reports | C1 |
| `run_tests.py` | Runs every test of the console | C0 |
| `tests/test_*.py`, `tests/*.test.mjs` | The tests the task list names | Each |
| `fixtures/runs/*`, `fixtures/golden/*.json`, `fixtures/samples/*` | Hand-written run folders, their golden rows, sample command outputs | C1 |
| `fixtures/stand_in_runner.py` | A stand-in for the app's `run` command, for tests | C4 |

**Changed**

| File | Change | Note |
|---|---|---|
| `tooling/ldatm-skills-bundle/_ldatm/author_forms.py` | `open_form`, `form_model`, `accept_submit`; the handler calls `accept_submit`; the server ends when its form is answered elsewhere | C2 and C3. The eval binding names this folder (sheet C1) |
| `tooling/ldatm-skills-bundle/_ldatm/intake_form.py` | `glance_model`, `accept_approval` with the first-answer-wins rule; the handler calls it; the server ends when approved elsewhere | C3 (sheet C1) |
| `tooling/ldatm-skills-bundle/_ldatm/schemas/intake.schema.json` | The approval's `channel` list gains `console_post`. The list is closed today: `http_post`, `chat_json_paste`, `resume` | C3 (sheet A6). `CN100` reads it first |
| `intake_form.py`, `author_observe_act.py` | `wdaBindingIP` in the session capabilities | C0, task `CN17`. The owner accepted G0-2 |
| `tooling/ldatm-app/README.md` | A section for the console | C1, C4 |

**The owner's files,** changed only to the text on the approval sheet, which the owner accepted (D1 to D3): `.sdd/binding.toml` (one more command in `test_gate`) and the CI workflow (one step), both by wave 1's gate task; `.claude/launch.json` (an entry for the console), by wave 6's gate task (`CQ-CN24`).

**Not touched:** everything under `tooling/ldatm-app/src/`, `test/` and `prompts/`; `package.json` and the lock file; `viewer/`; `prototype/`; `resolve_studio.py`; the skills' own text.

## 3. Data shapes the spec leaves open

**The cursor.** `<start mark>.<count>`, where the start mark is eight random hex characters made when the server starts and the count is the number of rows published for that run. A page that sends a cursor with another start mark gets `reset`.

**The stream.** Server-sent events.

```text
id: 3fa9c210.41
event: row
data: {"key":"step:4","order":[1766224801.2,3,12],"kind":"step", …}

event: reset
data: {}

: keep-alive
```

A row that replaces an earlier one has the same `key` and a later id. The page folds by key.

**The rows in memory.** For each open run: the list of published rows, a map from key to the row's last content, and the files' sizes and change times at the last read. A poll reads only the files that changed, works the projection out again, and publishes each row whose content differs from the map. A run nobody watches is dropped from memory after five minutes.

**The page's state.**

```text
{ run, rows: Map<key,row>, order: key[], stages: [5], now: {state, sentence, since},
  wait: row | null, picked: key | null, following: bool, newCount: int,
  connection: "live" | "reconnecting" | "none", form: {token, model} | null, send: {...} }
```

**A view's tree.** `{ tag, attrs, text, children, key }`. `attrs` holds only names from a fixed list in `dom.mjs` (class, role, the `aria-` names, `href` checked against the loopback pattern, `src` checked against the console's own paths, `type`, `value`, `tabindex`, `hidden`, `disabled`, `style` for a marker's four percentages only). A name outside the list is dropped and counted, and a test fails on a count above zero.

**The import path.** The server adds three folders to its import path itself, by their place relative to its own file: its own, the viewer's, and from C2 the helpers'. So it runs in Python's isolated mode (`-I`), as the viewer does.

**The console's own folder.** `<subjects root>/.ldatm-console/commands/<command id>.out`, owner-only, made at C4. It is outside every run folder. Nothing in it is read back but the first JSON line.

**What the browser's local store holds.** Whether the sound is on; whether notifications were asked for; the ids of waits already signalled (the newest 200); from C4, the last loop, model and caps a person entered. No run text, no token.

**Fixture run folders.** Each holds only the files the projection reads, written by hand.

| Folder | Shape |
|---|---|
| `app-author-running` | An app run in the Author stage: a run card, model rows, tool rows, four device steps with screens |
| `app-ask-open` | The same, paused on an ask with two decisions, markers and a served form's state file |
| `app-ask-answered` | The ask answered by free text, asked again, then confirmed |
| `app-review-open` | Paused for a review with three items |
| `app-pass` | All five stages done, a replay of six steps, a pass verdict |
| `app-failed-cap` | Ended in the Author stage on a turn cap |
| `app-infra` | Ended on a lost device |
| `app-crashed` | Ended on a runner error |
| `app-refused` | Refused at the Author stage's entry check |
| `app-replay-failed` | A replay with step 3 failed and its cause |
| `skill-path-authored` | No events file. Authored and replayed, with `author-steps.jsonl` |
| `skill-path-ask-open` | No events file. Paused on an ask |
| `android-author-running` | As the first, with the platform, device and locators an Android run's files hold |
| `intake-waiting` | No `intake.json`; a Glance form's state file |
| `damaged` | A cut last line, an unknown row type, a schema number of 2, a missing screen |
| `runner-made` | A run with the stage runner's rows for intake, author, replay and report, its one new pause kind (`approval`), the run card after the intake's rows, and no resolve row, from the foundation spec's §6.1 and the runner spec's AC-SR9 |
| `walkthrough-needed` | The intake approved and ready, a walkthrough wanted, no `navigation-trace.json`, and the resolve studio's state file |
| `retry-waiting` | The intake approved, provisioning not ready, and `unreachable-choice.json`. The test points its address at a stand-in listener |

Pictures in a fixture are one-colour PNG files of a phone's and a tablet's proportions, a few hundred bytes each, made by a script in the test's setup. No screen from a real run is in the repository.

## 4. The words for each reason

The ending's sentence is "[Word] in [stage]: [these words]." (DR-CN5).

| Reason code | Plain words |
|---|---|
| `gate_refused` | the intake isn't approved |
| `entry_check_failed` | the run folder isn't ready for this stage (with the rule's id) |
| `exit_check_failed` | the stage finished but its files don't pass the check (with the rule's id) |
| `check_unavailable` | the stage check couldn't be run |
| `max_turns` | the model reached its limit of turns |
| `stop_loss_usd` | the run reached its cost limit |
| `stop_loss_minutes` | the run reached its time limit |
| `no_progress` | the agent stopped making progress |
| `ended_without_finalize` | the agent stopped before it finished the script |
| `resolve_studio` | the walkthrough wasn't completed |
| `review_rejected` | the reviewer rejected the result |
| `review_returned` | the reviewer sent the result back |
| `prose_changed` | the test's words changed after approval |
| `login_profile_miss` | the login details for this test weren't found |
| `ask_stopped` | you stopped the run at a question |
| `api_usage_limit` | the model provider's usage limit was reached |
| `api_auth` | the model provider refused the key |
| `device_lost` | the device stopped answering |
| `start_record_unavailable` | the run's start couldn't be recorded |
| `provision_failed` | the device couldn't be made ready |
| `helper_unavailable` | a pipeline helper couldn't be run |
| `runner_error` | the runner stopped on an error |
| `model_refusal` | the model refused to continue |
| `unmapped` | the stage ended with a reason the pipeline doesn't know |
| `run_stopped` | (the sentence of the `stopped` kind is used) |
| `authored`, `stage_done` | Not endings. A finished stage's fact |
| `ask_open`, `awaiting_review`, `ask_unavailable`, `awaiting_approval` | Not endings. A wait. For `ask_unavailable` the wait says the form couldn't be shown |

**The runner's `blocked` reasons** (the spec's AC-CN4.2). The page says "The run can't go on: [these words]."

| Reason | Plain words |
|---|---|
| `intake_not_approved` | the intake isn't approved |
| `walkthrough_needed` | a walkthrough is needed first. It is done by the skill path, not here |
| `author_interrupted` | the Author stage stopped part-way, and the runner can't pick it up |
| The name of a file | this file of the run can't be read |

**The two waits read from the files** (the spec's DR-CN4). `walkthrough_needed`: "A walkthrough is needed before the Author stage. It is done by the skill path." `retry_choice`: "The device couldn't be reached. Choose retry or stop on the intake's page."

`CN25` reads the reasons list as it stands in `src/wire/reasons.ts` and the contract table. A code there that this table lacks gets the fallback sentence of DR-CN5 and a line in the wave's hand-over.

## 5. How a page is checked with no person watching

Four layers. The first three are in the gate.

1. **The server, in Python.** Every route is called on a server started on a free port, against the fixture folders. Refusals, headers, rows, the stream's ids, the confinement of screens, and the files' hashes before and after.
2. **The page's logic, in Node.** Every view, the reducer, the follow rule, the send state machine, the attention decision and the announcement queue are pure functions. `node --test` calls them with rows from the golden files and compares the trees. A stand-in for the browser's `EventSource`, timers, `Notification` and sound is handed in.
3. **The page's files, read as text.** The served HTML is parsed for its landmarks, names, order and live regions. The stylesheets are read for literal values and for the two width rules. Every static file is searched for an outside address, an inline script, a password box, a platform word and an engine word. The contrast of each token pair is worked out by arithmetic.
4. **The page in a real browser engine, outside the gate.** `selfcheck.py` looks for a Chrome on the machine. If it finds one, it starts the console on a fixture folder, runs Chrome headless with `--dump-dom` at 1440, 1024 and 375 px wide on `/?selfcheck=1`, and reads a block the page wrote: the three regions' rectangles, the order they appear in, whether Send is inside the window, and the count of script errors. It checks the layout rules of AC-CN5.4 to AC-CN5.6. If no Chrome is found it prints "no Chrome found" and exits 0. A wave's gate task records which.

**What none of these can check,** and so stays the owner's: that the page looks like the boards; a real screen reader's speech; the page in Cursor's own browser; a real notification and a real sound.

## 6. Waves

One wave per session, at most about eight tasks, a gate task last. Every check runs with no key, no device and no browser a person drives.

| Group | Wave | What it builds | Changes a helper | Ends with |
|---|---|---|---|---|
| C0 | 1 | Re-grounding; the limits; the guard; the server's shell; the ports notice; the capability | **Yes,** `CN17` | Every refusal tested |
| C1 | 2 | The fixture folders; the projection; stage states; endings; the golden rows | No | FF-32.9 green |
| C1 | 3 | The rows route, the stream, screens, the run list; the write-nothing check | No | FF-32.4 green |
| C1 | 4 | The page's shell: structure, tokens, layout; the reducer; the stream client; the strip and "Running now" | No | FF-32.10 to FF-32.13 green |
| C1 | 5 | The timeline; the follow rule; the device panel with saved screens; endings | No | The views' tree tests green |
| C1 | 6 | The device-view port and Live; a wait with its link; the run list's page; attention; the self-check | No | C1 usable, read-only |
| C2 | 7 | The forms seam in `author_forms.py`; the form and answer routes | **Yes** | FF-32.14 and FF-32.15 green |
| C2 | 8 | The ask form and the review form on the page; the send state machine | No | An ask answered on fixtures |
| C3 | 9 | The whole review, item by item | **Yes,** the form model | The review's link gone |
| C3 | 10 | The intake approval: the helper's seam, first answer wins, the form with no secret box | **Yes** | The approval answered on fixtures |
| C4 | 11 | Re-grounding on the runner as built; the run-commands port; the command routes | No | FF-32.18 green |
| C4 | 12 | Start, stop and resume on the page; a whole run on stand-ins; the close | No | Every gate green |

**Order and parking.**

- **Approved now: waves 1 to 6** (the owner's answer H1). They need the owner's confirmation of the revisions and nothing else. The unattended run stops after wave 6's gate.
- **Waves 7 to 10 wait for the owner's decision** after watching one live run in the read-only page. By the owner's answer X2, a replan of waves 7 and 10 then adds the Host check to `author_forms.py` and `intake_form.py`, one task in each.
- **Waves 11 and 12 wait for the stage runner's build and the owner's word** (`CQ-CN22`). `CN110` looks for the `run` command in the app. If it isn't there, both waves are parked with one line.
- A group can be the unit's last. Each group's last gate leaves a console that works.
- **The eval version is cut twice,** by the owner (the answer C1): once after waves 1 to 6 are built and before the live run, for `CN17`'s change; once more after wave 10, if C2 and C3 are built.

**Sessions.** For the part approved now: six build sessions, one code review session and one fix session, eight in all. If the rest is built: four build sessions and a review and a fix session for C2 and C3, and two build sessions and a review and a fix session for C4 (`CQ-CN23`). That is eighteen at most, where the first draft had fourteen with one review at the end. The tracks plan estimated about twelve for this unit.

## 7. The governance table

| Id | What it checks | Kind | Wave | Test file | Blocks |
|---|---|---|---|---|---|
| FF-32.1 | Every route behind the guard; one listening socket on `127.0.0.1` | Fixture, source | 1 | `tests/test_guard.py`, `test_source_rules.py` | Yes |
| FF-32.2 | One test for each refusal of DR-CN2; a refused command changes no file | Fixture | 1, 7, 11 | `tests/test_guard.py` | Yes |
| FF-32.3 | The headers on every reply; no `Access-Control-` header | Fixture | 1 | `tests/test_guard.py` | Yes |
| FF-32.4 | The run folder unchanged after every route | Fixture | 3, 6, 8 | `tests/test_writes_nothing.py` | Yes |
| FF-32.5 | No write call under the runs root; the helpers' accept functions the only writers | Source | 3, 7 | `tests/test_source_rules.py` | Yes |
| FF-32.6 | No outside address, inline script, inline style or password box in the static files | Source | 4, 10 | `tests/test_static_rules.py` | Yes |
| FF-32.7 | Markup in run text comes out as text; no page code sets HTML | Fixture, source | 4 | `tests/dom.test.mjs`, `test_static_rules.py` | Yes |
| FF-32.8 | No platform word, engine word, provider or model name | Source | 4, 12 | `tests/test_static_rules.py` | Yes |
| FF-32.9 | The golden rows of every fixture folder | Fixture | 2 | `tests/test_project.py` | Yes |
| FF-32.10 | Folding rows in any order, and twice, gives one view | Fixture | 4 | `tests/state.test.mjs` | Yes |
| FF-32.11 | The contrast of every token pair, both themes | Arithmetic | 4 | `tests/test_tokens.py` | Yes |
| FF-32.12 | No literal colour, size or time outside the tokens; the two width rules | Source | 4 | `tests/test_tokens.py` | Yes |
| FF-32.13 | The served page's structure | Parses the page | 4, 6 | `tests/test_page_structure.py` | Yes |
| FF-32.14 | Two answers to one form: the first stands | Fixture | 7, 9, 10 | `tests/test_forms.py` | Yes |
| FF-32.15 | The form model holds every text the old page shows | Fixture | 7, 9, 10 | `tests/test_forms.py` | Yes |
| FF-32.16 | The live pass-through writes nothing and closes | Fixture | 6 | `tests/test_device_view.py` | Yes |
| FF-32.17 | The numbers equal in both limits files, and nowhere else | Source | 1, 4 | `tests/test_limits.py` | Yes |
| FF-32.18 | One start for a repeated command id; no shell; the run outlives the server | Fixture | 11 | `tests/test_run_commands.py` | Yes |
| — | The page self-check | A headless Chrome | 6, 8, 12 | `selfcheck.py` | No. Recorded |

**Manual, by the owner:** the look against the boards; the first live run watched in the console; the first answer sent from it on a live run; the page in Cursor's browser; the first Android run.

**Ungoverned, and said so:** that the three form helpers don't check the Host name (sheet X2); that a program running as the same person can read the session token; that the projection's file facts follow the runner's routing table only by `CN125`, once.

## 8. Seams that need the owner first

| Seam | Why | Sheet |
|---|---|---|
| Building at all | ADR 0021's hold; the gate's G9 | H1 |
| A second local page that takes commands | ADR 0008's words; ADR 0032 | A1, A2, S4 |
| The console's server writing an answer through a helper | The foundation spec's §8.3 | A3 |
| The form helpers change | The eval binding's `version_files` | C1, A4, A5 |
| The session capabilities change | The same, and unproven live | G0-2 |
| What each page and command may do | The access rule | S5 |
| The look | The design folder is outside Git | K1 to K4 |
| The owner's files | `.claude/launch.json`, `.sdd/binding.toml`, the CI workflow | D1 to D3 |
| Start and stop | Unit B's H1 and H2 | H2, E1 |
| Word by word | The gate's G4-a | W1, W2 |

A wave that reaches one of these without the owner's answer stops and parks the task.

## 9. Risks to the build

| Risk | What the plan does |
|---|---|
| A file's shape differs from what this plan read | `CN10` re-grounds every file of the spec's §3.4 against the helpers' schemas and selftests before code. Fixtures are written from those, not from memory |
| Track A, step 2 or unit B lands first and changes rows or reasons | `CN10`, `CN70`, `CN100` and `CN110` each read what is there. The projection skips what it doesn't know |
| Extracting `accept_submit` changes what the old form does | `CN70` first writes tests that pin the old handler's replies on fixture forms. `CN71` must leave them green, and the helper's own selftest too |
| The hand-written page grows past what one session holds | Wave 4 to 6 split the page by region. Each view is one file with one test file |
| The stream test is slow or flaky | The publisher takes its clock and its poll as arguments. Tests step it by hand and read a bounded number of bytes |
| No Chrome on the build machine | The self-check is outside the gate and says so |
| A wave's gate fails on the helpers' selftests for a reason outside this unit | Three strikes, then parked with the output (tracks plan, R7) |

## 10. Constitution check

- **Single responsibility:** the guard admits; the projection reads; the publisher streams; a view draws one region; a helper checks an answer; the commands adapter starts a process.
- **Dependency direction:** the server's modules depend on the ports of the spec's §8. The page's views depend on the state's shape and on nothing of the browser. Only `server.py` and `main.mjs` compose.
- **Open/closed:** a new kind of device is a new device-view adapter. A new kind of wait is a new form view and a new form model. A new runner is a new commands adapter.
- **Liskov:** every device-view adapter answers with the one shape of DR-CN6; every form goes through the one pair of functions.
- **Testability:** every check in the gate runs with no key, no device and no browser. Time, the process spawn, the device's stream and the browser's interfaces are handed in.
- **Security:** one guard, tested by refusal; the page can't set HTML; an answer is checked by the helper that owns it; a start runs one fixed command with an argument list; the access rule states what each route may do.
- **Maintainability:** no package; one limits module; one words module; the viewer's readers reused.
- **Simplicity (A1):** no database, no build step, no library, no chat, no saved index, no device control. The one new abstraction, the view tree, is argued in §1, choice 4.

No CRITICAL finding is known at drafting. The Stage-4 record is in [the task list](ldatm-console.tasks.md).
