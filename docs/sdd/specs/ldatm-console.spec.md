---
type: specification
title: 'Spec: unit C — the console, one local page to watch a run and answer it'
description: >-
  SPEC-OK 2026-12-20, by the owner: accepted as first drafted, revised, and
  the revisions confirmed the same day. Built for C0 and C1 only, by the
  owner's answer. EARS spec for unit C of the tracks plan, steps C0 to
  C4: one guard for every new page; a read-only console with the stage strip,
  the run timeline, the device panel, a pause shown with a link to today's
  form, the run list and attention; answering a pause through the forms' own
  check; the forms moving onto one origin, one at a time; and starting and
  stopping a run on the stage runner's command seam. It records first what
  was found: the device's control port has a listen-on-this-Mac-only setting
  and its screen port has none; no loop gives the model's text word by word
  today, and none can without changing an accepted document; the intake form
  takes secret values. Every feature and check has a benefit, a cost and a
  verdict. The look comes from the owner's approved layout and the design
  tokens the spec lists. Nothing here is built, and no agent or model is named.
tags: [sdd, specification, mobile-test-automation, ldatm, console, frontend, hitl, streaming, ports-and-adapters, ios, android]
---

# Spec: unit C — the console, one local page to watch a run and answer it

**Status:** **SPEC-OK — 2026-12-20, by the owner.** Asked whether they accept the spec (item S1 of [the approval sheet](../plans/ldatm-console.approval-sheet.md)), the owner answered "Accept the spec". That answer was to the first draft (commit `570e742`). The text was then revised, for the stage runner's accepted documents and for the owner's answers H1, C1, W1, G0-2 and D1 to D3, so the revisions went back to the owner once (commit `6f81349`). Asked "Do you confirm the rest of the console's revisions: R1 to R10, the seven new defaults N1 to N7, and points P3 (rows 8 to 14 of the access rule are approved but not in force until their step is built) and P4 (the retry page's Host check goes with wave 10)?", the owner answered "Confirm all". Two points were asked apart: on `CN17`, which changes two helpers in wave 1, the owner answered "Keep it in wave 1" (P1); on the wording of the note for ADR 0021, "Name C0 and C1 (Recommended)" (P2). The sheet's last section holds the list, the three questions and the answers. No code for it exists.

**What is approved for building.** By the owner's answer H1 ("C0 and C1 now"), the build is approved for steps C0 and C1 only. The unattended run stops after C1's last wave. C2 and C3 wait for the owner's decision after watching one live run in the read-only page. C4 comes after the stage runner is built. This spec still covers all five steps.

| Date | Change |
|---|---|
| 2026-12-20 | First draft, from the code on the branch `claude/spec-c-console-6cd0ed` at `322621b` (the drafts of unit B on top of the drafts of track A, step 2). Commit `570e742`. |
| 2026-12-20 | Revised after the owner's sitting, on top of the stage runner's accepted documents (`6e3cb2b`, merged). **From the stage runner:** resolve is not one of its stages, so a needed walkthrough is no pause; there are two engines; provisioning's retry page is a wait that is not a pause; five new reason codes, not six. **From the answers:** H1 (C0 and C1 are built now), C1 (two eval cuts), W1 (whole turns, no reveal), G0-2 (the capability is set), D1 to D3 (the owner's files change at two gates). One criterion is new (AC-CN4.16) and one is withdrawn (AC-CN5.32). Commit `6f81349`. |
| 2026-12-20 | The owner confirmed the revisions ("Confirm all"), kept `CN17` in wave 1 ("Keep it in wave 1") and chose the wording of the note for ADR 0021 ("Name C0 and C1 (Recommended)"). Marked SPEC-OK. No criterion, contract row or number changed. |

**With it:** [the plan](../plans/ldatm-console.plan.md), [the task list](../plans/ldatm-console.tasks.md), [ADR 0032, Accepted 2026-12-20](../../architecture/adrs/application/mobile-test-automation/0032-add-a-local-console-page-beside-the-run-viewer-under-one-guard.md), [the access rule, approved 2026-12-20](../plans/ldatm-console.access-rule.md) and [the approval sheet](../plans/ldatm-console.approval-sheet.md).

**Built on:** [the foundation spec](ldatm-author-port.spec.md), §6.1 (the rows of the events file) and §8.3 (what the console reads); [the stage runner's spec](ldatm-stage-runner.spec.md), SPEC-OK 2026-12-20 and not built, DR-SR8 (the command seam) and AC-SR9 (the rows the runner adds); [track A, step 2](ldatm-author-lean-loop.spec.md), item L18; [the console brainstorm](../../research/mobile-test-automation-ldatm-console-frontend-brainstorm.md) with the owner's gate picks of 2026-12-20 under its §9; ADRs [0008](../../architecture/adrs/application/mobile-test-automation/0008-review-ui-clis-auditor-export-no-bff.md), [0021](../../architecture/adrs/application/mobile-test-automation/0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md), [0022](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md), [0024](../../architecture/adrs/application/mobile-test-automation/0024-let-the-runs-agent-read-a-free-text-answer-and-bind-it-through-code-checks.md), [0027](../../architecture/adrs/application/mobile-test-automation/0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md) and [0028](../../architecture/adrs/application/mobile-test-automation/0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md).

**The design.** The owner approved the layout on 2026-12-19. A design agent answered the design hand-off on 2026-12-20 with 39 boards and a token list. Those files were in the main checkout and not committed when this was drafted: `docs/sdd/plans/ldatm-console-design.handoff.md` and the folder `docs/sdd/plans/ldatm-console-design/`. The owner asked for them to be committed (item K2, "Commit them for me"); that commit is made by the driver session, not on this branch. This spec copies in what the build needs from them (§7, DR-CN9 to DR-CN12), so the build doesn't depend on them. The owner signed the look off on the approval sheet, by board name (item K1, "Sign off").

**Ids.** Criteria `AC-CN`, contracts `DR-CN`, clarify defaults `CQ-CN`, fitness functions `FF-32.n` (ADR 0032), tasks `CN10` to `CN99` and `CN100` on.

## 1. Problem and goal

**The problem.** A person meets an LDATm run on six separate pages, each with a server and a guard of its own. No page shows the run as a whole. A paused run waits in silence: across 35 timed pauses the median wait for a person was 3.6 minutes and the longest 11.5 hours (the brainstorm, P10). The device's ports answer on the Mac's network address (P9).

**The goal.** One local page where a person watches a run and answers it. It is built in five steps, and each step is useful by itself:

| Step | What a person gets | Needs |
|---|---|---|
| C0 | Nothing to see. Every new page is behind one guard, and the page says when the device's ports are open to the network | Nothing |
| C1 | The run, live, on one page: where it is, what it is doing, the phone's screen, and a loud mark when it waits. The form itself is still today's page, one click away | C0 |
| C2 | An ask and a review answered in the console | C1, and one change to the form helper |
| C3 | The intake approval in the console too, and the whole review | C2 |
| C4 | Start and stop a run from the page | C3, and the stage runner (unit B) |

**What the console is not.** It is not a new record: the run folder stays the record (ADR 0027). It is not an agent, and it calls no model. It is not a chat. It serves one person on one Mac.

**What stays unproven.** The Android panel, the page in Cursor's own browser, whether a notification shortens the wait, whether the live stream slows a run, and every part of the console on a live run. The build shows the console on hand-written run folders only.

## 2. Definitions

The foundation spec's §2 and the stage runner spec's §2 hold the shared terms. This spec adds:

| Term | Meaning |
|---|---|
| Console | The page, its server and its static files under `tooling/ldatm-app/console/` |
| Console server | One Python process, standard library only, that serves the page on this Mac. It holds no run state on disk |
| Runs root | `<subjects root>/runs/`: the folder that holds the run folders |
| Guard | The one function every request passes before any route runs (DR-CN2) |
| Session token | A random value the console server makes when it starts. The page carries it in a header on every command |
| Form token | The token a form helper makes for one form. It is posted back with the answer, and the helper checks it |
| Command | A request that changes something: an answer, an approval, a start, a resume, a stop. Always a POST |
| Console row | One thing the page draws: a stage's state, a model turn, a device step, a wait, an answer, a replay step, an ending (DR-CN4) |
| Projection | The pure function that turns a run folder's files into console rows. It writes nothing |
| Key | A console row's identity. Folding the same key twice leaves one row |
| Cursor | Where a page is in a run's published rows: the server's start mark and a count |
| App run | A run whose Author stage ran in the app. It has `run-events.jsonl` |
| Skill-path run | A run a coding agent drove through the skills. It may have no events file |
| Wait | A run stopped for a person. Six kinds. Four are the stage runner's pause kinds (DR-SR8): an approval, an ask, a review, and an ask whose form couldn't be shown. Two are read from the run's files and are not pauses of the runner: a needed walkthrough, and provisioning's retry-or-stop page (DR-CN4) |
| Old form | The page a form helper serves today on its own port |
| Form model | What a form shows, as data, made by the form helper (DR-CN7) |
| Device view | What the Device panel may show for a run's device now: a stream, or nothing with a reason (DR-CN6) |
| Saved screen | A screenshot a helper saved for a step. The record of what the agent saw |
| Ending kind | How a run ended, as the page shows it: pass, failed, refused, stopped by infrastructure, crashed, stopped by you (DR-CN5) |
| Quiet | A run with an open stage and no new record for two minutes |

## 3. What was found before any criterion was written

### 3.1 G0-b: a listen-on-this-Mac-only setting for the device's ports

The owner's pick was "b, then a": first look for a setting, then turn the macOS firewall on. The look was done by reading the installed driver's source in the subjects workspace. No session, simulator or Appium server was started.

| Port | What listens | Is there a setting? | Evidence |
|---|---|---|---|
| 8100, control: taps, typing, the page source, screenshots on request | WebDriverAgent's web server | **Yes.** The capability `appium:wdaBindingIP`. The driver hands it to WebDriverAgent as the variable `USE_IP`, and the web server binds to that address | XCUITest driver 12.12.4, `build/lib/desired-caps.js:103`; `appium-webdriveragent` 16.12.8, `build/lib/xcodebuild.js:388`, `WebDriverAgentLib/Routing/FBWebServer.m:94`, `Utilities/FBConfiguration.m:137` |
| 9100, the screen as a stream of pictures | WebDriverAgent's picture broadcaster | **No.** The socket class can bind to one address, but the code that starts the broadcaster never sets it, so it listens on every interface whatever `USE_IP` says | `WebDriverAgentLib/Routing/FBWebServer.m:130-145`, `FBTCPSocket.m` (`interface` is nil) |
| 4723, the Appium server | Appium | Already this Mac only | `intake_form.py:921` starts it with `--address 127.0.0.1` |

**What this means.**

- The control port can be closed by one capability in the session the helpers open. That is a change to `intake_form.py` and `author_observe_act.py`, so it starts an eval version, and it can't be proven without a live session. It was item G0-2 of the approval sheet. The owner answered "Accept", so task `CN17` is built in wave 1.
- The screen port can't be closed by a setting in this version. The macOS firewall is still needed for it, and that is the owner's own action (G0-a).
- The helpers send no capability for either port today (`intake_form.py:1414`).
- Android was not looked at: nothing Android is installed.

**What C0 does about it without touching a helper.** The console server reads how the two ports listen and whether the firewall is on, and the page says so in one line (AC-CN0.14). It changes nothing.

### 3.2 G4-a: the model's text, word by word

The owner's pick was G4-a: "The console shows the model's text as it is written". This is what the events file gives today, loop by loop.

| Loop | What the adapter gets from the model | What reaches `run-events.jsonl` | When |
|---|---|---|---|
| The Claude loop (`src/adapters/claude-sdk/`) | Whole assistant messages. The SDK sends partial text only when `includePartialMessages` is set (docs mirror, `streaming-output.md`, retrieved 2026-12-09). The adapter doesn't set it | One `model_turn` row for each text block and one `thinking` row for each thinking block, through the trace sink | After the message is complete |
| The scripted loop (`src/adapters/scripted/`) | A `say` step's whole text. There is no model | One `model_turn` row | At the step |
| The lean loop (track A, step 2: accepted, not built) | One whole reply. Its request body is fixed with `stream: false` | One `model_turn` row for each reply | After the reply |
| A skill-path run | Nothing the pipeline can read: the turns are in the coding agent's own transcript | No model row. Often no events file | — |

**So no loop gives word-by-word text today.** A page that reads the events file shows each turn when the model has finished it.

**What word by word needs that isn't there.**

1. **Partial text from each model.** The Claude adapter would set one SDK option and read `stream_event` text deltas. The lean loop would send `stream: true` and get a second response parser. The scripted loop would split its text.
2. **A way out of the adapter.** The trace sink has two calls, `modelTurn` and `thinking`, both for finished text. It left draft in track A, step 1, so a third call is an amendment to ADR 0028, rule 2.
3. **A carrier to the console's server, which is another process.** The events file is the only thing between them. A partial row there is an eleventh row type, and ADR 0027 and AC-AP5.3 close the list at ten.
4. **A way to keep typed text out.** A model row stores typed text as `[typed]` (AC-AP5.8, AC-CA5.1). The adapter can do that only for a finished message, because the `act` call that names the typed value comes after the text. A partial row would be written before the value is known. So partial text must not be saved, and an unsaved carrier needs the run's process to be a child of the console's server, which is true only for a run the console started (C4).

**What it would cost [estimate].** A unit of its own of two or three waves: an amendment to ADR 0028 and to either ADR 0027 or a new unsaved carrier, a change to the accepted spec of track A, step 2 (its item L18 names this thread for the question), new conformance cases for every adapter, and many times the model rows by count. It would work only for runs the console started, never for a skill-path run.

**The finding.** G4-a can't be met for any loop without changing an accepted document. This spec changes none. What C1 can do inside the accepted documents is one of two things: show whole turns as they land, or show them with a short reveal, word by word, of text that is already complete. The prototype the owner judged by eye did the second: its demo server held each whole turn and sent its words one at a time. The choice was items W1 and W2 of the approval sheet. The owner answered "Whole turns" to W1 and "Not in this unit" to W2. So C1 shows whole turns as they land, the reveal is not built (AC-CN5.32 is withdrawn), and true word-by-word text stays deferred.

### 3.3 How today's pages are guarded

| Page | Listens on | Host name checked | Token | Framing header | A second answer |
|---|---|---|---|---|---|
| The run viewer (`build_viewer.py:903`) | 127.0.0.1 | Yes (`:910`) | None; it takes no command | None; `nosniff` and a same-origin resource rule (`:925`) | — |
| The ask and review forms (`author_forms.py:1393`) | 127.0.0.1 | No | One per form, kept as a file, compared by hash in constant time (`:142`, `:1442`) | `X-Frame-Options: SAMEORIGIN` on every reply (`:1415`) | Refused: the answer file is made by exclusive create (`:160`) |
| The intake form (`intake_form.py:704`) | 127.0.0.1 | No | One per served form, compared in constant time (`:749`) | The same header, on the page only (`:734`) | **Not refused by the file.** `intake.json` is written by replace (`:759`). Only the server's own shutdown stops a second approval |
| The resolve studio (`resolve_studio.py:680`) | 127.0.0.1 | No | One per served page (`:619`) | None | — |

Two things follow. The three form helpers don't check the Host name, so a page on the web that points its own name at this Mac could read a form and its token. That is today's gap, and it is item X2 of the approval sheet, not a change this unit makes to the helpers. And the intake approval has no first-answer-wins rule in its file, which C3 needs (AC-CN3.2).

### 3.4 What records a run today

| What | App run | Skill-path run |
|---|---|---|
| The run card, the Author stage's rows, model rows, tool rows | `run-events.jsonl` | None. The skill path's card is designed in the foundation spec's §8.4 and not built |
| The other stages' rows | For intake, replay and report: none until the stage runner is built. For resolve: never, because the runner doesn't run it | None |
| Device steps, asks, pauses and resumes | `author-steps.jsonl`, `helper-calls.jsonl` | `author-steps.jsonl` |
| The intake, the approval, the Author's state, the replay, the verdict | `intake.json`, `intake-approved.sha256`, `author-meta.json`, `pause-state.json`, `replay-log.jsonl`, `verdict.json` | The same files |

So C1 reads today's files for every stage (the owner's G2-a) and the events file where it exists, and it must draw a run that has no events file at all.

### 3.5 The intake form takes secret values

The Glance form has password boxes. It sends their values as `env_updates`, and the helper writes them into the subject's `.env` file with owner-only access (`intake_form.py:369`, `:612`, `:689`). A console that hosted that form whole would carry secret values through a page that also streams run text. AC-CN3.4 keeps them out: the console's approval has no secret-value field, and it links to the old form for that one job.

## 4. Each feature and check: benefit, cost, verdict

Sizes are estimates. None was measured.

| # | Feature or check | Benefit | Cost | Verdict |
|---|---|---|---|---|
| F1 | One guard function in front of every route: this Mac only, the Host name, the origin, a session token and a JSON content type on commands | The page can approve a result and, later, start a paid run. One place to test every refusal | About 120 lines and one test per refusal | **Add** |
| F2 | A content security policy that allows only the page's own files | Run text is untrusted. With the policy, markup that slipped through can't run a script, and nothing can be fetched from off this Mac | One header. It rules out inline script and style, so the page's files are separate | **Add** |
| F3 | A line that says how the device's ports listen and whether the firewall is on | The owner sees the open-port risk each time, with no helper change | Two read-only commands at start and when Live opens; macOS only | **Add,** small |
| F4 | `appium:wdaBindingIP` set to `127.0.0.1` in the session capabilities | Closes the control port whatever the firewall does | Two helper files change, an eval version starts, and it is unproven until a live session | **Add.** The owner accepted G0-2. Not relied on until the owner's probe |
| F5 | A projection from the run folder to console rows, as one pure function, reusing the viewer's readers | The page works today, before unit B, for app runs and skill-path runs. Tested with no browser | About 400 lines of Python and a set of hand-written run folders | **Add** |
| F6 | A pushed stream (server-sent events) with a cursor, and a plain request as the fallback | An update in under a second. Reload, resume and joining in the middle are the same code | About 150 lines; a heartbeat; a cap on open streams | **Add** |
| F7 | The stage strip for all five stages, from files where there are no rows | The owner's first ask: see where the run is. Works for a skill-path run | A table of file facts to stage states (DR-CN3), kept in step with the runner's routing table by reading | **Add** |
| F8 | The timeline as a conversation, with thinking folded and "Jump to latest" | The approved layout | The fold and the follow logic, both pure functions | **Add** |
| F9 | The saved screen with the element marked, before and after | The evidence. The viewer already finds the screens | Marker boxes worked out on the server from the page source, as the forms do | **Add** |
| F10 | The Live panel from Appium's own stream, passed through the console server, view only | The owner's ask: see the phone moving | A pass-through of about 80 lines. The stream costs the Mac work while it is watched; whether it slows a run is unmeasured | **Add,** off until the person picks Live, and closed when the tab is hidden |
| F11 | A device-view port with one adapter per kind of device | Android, a tablet or a real device arrive with no change to the page | One interface and two adapters (the iOS stream, none) | **Add** |
| F12 | The Android adapters: the driver's stream, and fresh screenshots through the session | The owner's both-platforms rule | Nothing Android is installed, so nothing could be tested | **Designed, not built.** An emulator on this Mac brings it back |
| F13 | A wait shown with a link to the old form (G3-c) | A person sees the wait and reaches the form in one click, with no helper change | Reading three state files; checking that a link points at this Mac | **Add** |
| F14 | The run list, with runs that need a person first | More than one run exists. A waiting run in another folder is found | A scan of the runs root every five seconds | **Add,** the newest 100 and every run that needs a person |
| F15 | The tab title, a sound and a system notification when a wait opens (G5-a) | The costly thing in a pause is a person who isn't looking | About 80 lines. The sound and the notification each need one click first, by the browser's own rule | **Add.** Whether it shortens the wait stays unproven |
| F16 | A reminder while a wait stays open | A second nudge | Nothing shows the first nudge helps yet | **Not now** |
| F17 | The page's own drawing, by hand, with no library (G7-a) | No outside code in a page that holds screens. No build step | Hand-written update code. Kept small by one rule: a form is drawn once and the stream never redraws it (AC-CN2.9) | **Add** |
| F18 | A small drawing library when the forms move in (the second half of G7-a) | Less update code | Outside code in the page, a pinned file to keep current, an ADR line. With the rule of F17 the update code doesn't double | **Not now** (sheet L1). Named there by exact version in case the owner wants it |
| F19 | Answering an ask and a review in the console through one function in the form helper that the old form calls too | One check for both pages, so they can't drift. First answer wins by the answer file | `author_forms.py` changes: two functions and a server that ends when its form is answered elsewhere. An eval version | **Add** (C2) |
| F20 | The console copying the old form's check instead of sharing it | No helper change, no eval version | Two checks for one decision that drift apart, in the one place where a wrong answer binds a test's intent | **No** |
| F21 | The intake approval in the console, with no secret-value field | The last everyday human step on one page. The console never carries a secret | `intake_form.py` changes: a form model, one accept function, and a first-answer-wins write. An eval version | **Add** (C3) |
| F22 | The resolve studio inside the console | One page fewer | It takes taps on the device, and the owner's G6 keeps the console view only | **No.** The console links to it |
| F23 | Showing the old forms inside the console in a frame (the gate's G3-b) | No form is drawn twice | The owner didn't pick it. It needs the old pages' inline scripts, which F2 forbids | **No** |
| F24 | Start, resume and stop through the stage runner's command line | The console's last step. The same seam for both engines, and the console names neither | About 200 lines and stand-in commands for tests. Waits until the stage runner is built | **Add** (C4) |
| F25 | Moving the console's server into the TypeScript app when commands arrive (a strict reading of G8-b) | One runtime for the server and the runner | A rewrite of the Python server and its tests for no new behaviour; the forms' checks are Python and would be spawned | **Not now** (`CQ-CN1`, sheet E1). The commands themselves are the TypeScript app's |
| F26 | A two-step Stop | A mis-click doesn't end a paid stage | One more click | **Add** |
| F27 | One cost figure for a run in the page (the design's proposal P1) | A cost-limit ending makes sense at a glance | The owner declined a cost graph, and a figure is close to it | **Not now** (sheet K4). The reason and the limit are in the ending's words |
| F28 | The colour tokens, scales and motion of the design, copied into one stylesheet | The owner's look, checked for contrast | One file of custom properties | **Add** |
| F29 | A contrast test over the token pairs | WCAG 2.2 AA stays true when a colour changes | Thirty lines of arithmetic | **Add** |
| F30 | A structure test of the served page: landmarks, names, live regions, source order | Keyboard and screen-reader rules are checked with no browser | An HTML parse in the Python tests | **Add** |
| F31 | A page self-check read through a headless Chrome, where one is installed | The only check that the page boots and lays out at the three widths with no person watching | About 100 lines. It needs a Chrome on the machine, so it stays outside `test_gate` and its absence is recorded, not failed | **Add,** outside the gate |
| F32 | A browser-driving test package | Full interaction tests | A new package and its browser download | **No** |
| F33 | A word rule: no platform name and no engine name in the page's code | Android and both engines of unit B cost the page nothing | One source check | **Add** |
| F34 | A golden file of console rows for each fixture run | A changed row shape or order is seen at once | Hand-written files | **Add** |
| F35 | A reveal of a finished turn's text, word by word | The look the owner picked from the prototype | It isn't live text, and the spec says so. About 30 lines and a still version | **No.** The owner chose whole turns (W1) |
| F36 | True word-by-word text from the model | G4-a as picked | §3.2: three accepted documents change | **Not in this unit.** The owner confirmed (W2) |
| F37 | A test that fails when a helper opens a server of its own (the brainstorm's class-level fix) | No new page escapes the guard | The skill path still opens each form by its own server, and that must keep working | **Not now.** FF-32.1 covers the console's own code |

## 5. Amendments by reference

This spec edits no accepted text and no other unit's document. Each line is an item on the approval sheet, and the owner answered each on 2026-12-20; the sheet holds the answers. The owner confirmed the revisions the same day. The notes of A1 and A2 are written into ADR 0021 and ADR 0008, each dated 2026-12-20. A3 to A6 take effect with the step each names.

| Accepted text | What this unit changes | Sheet |
|---|---|---|
| ADR 0021, Compliance: the arm-C pilot is reviewed "before any further LDATm app work (UI, batch runner)" | The hold was lifted for writing this spec. Building the console needs the owner's word | H1, A1 |
| ADR 0008: the review queue is "the only Phase 1 UI"; CI asserts no second web client | The console is local LDATm MVP tooling on open-source subjects, outside ADR 0008's scope, as ADR 0021 placed the app outside ADR 0001's. A dated scope note says so | A2 |
| The foundation spec, §8.3: the console "writes nothing into a run folder. Commands from a page wait for the runner" | From C2 a person's answer is written by the form helper's own function, called by the console's server. The console's own code still writes nothing there. Start and stop still wait for the runner | A3 |
| AC-IB3.4 as built: the form's server stops after its one accepted submit | It also stops when its form was answered through the console | A4 |
| The intake form as built: `intake.json` is written by replace | An approval is refused when the run already has an approved intake, whichever page sent it | A5 |
| The owner's gate pick G4-a: the model's text word by word | Not met by any loop today (§3.2). The owner chooses on the sheet | W1, W2 |
| The owner's gate pick G7-a: a small library when the forms move in | No library is proposed at C3 either (F18) | L1 |
| The owner's gate pick G8-b: the server in the TypeScript app when commands arrive | Read as: the commands are the TypeScript app's own, and the Python server calls them (`CQ-CN1`) | E1 |
| The approved layout: the Device panel has an "iOS / Android" control | It becomes a label. A run has one device (`CQ-CN6`) | K3 |

## 6. Acceptance criteria

Failure paths first in every group. "The server" is the console server. "The page" is the console's page in a browser. One group per step, then one group for what holds across all steps.

### AC-CN0 — Step C0: the guard for every new page

- **AC-CN0.1** IF a request's Host name is not `localhost` or `127.0.0.1`, THEN the server shall answer 403 with `host_refused` before any route runs.
- **AC-CN0.2** IF a request carries an `Origin` that is not the server's own, or a `Sec-Fetch-Site` that is neither `same-origin` nor `none`, THEN the server shall answer 403 with `origin_refused`.
- **AC-CN0.3** IF a command has no `X-LDATm-Console` header, or its value is not the session token, THEN the server shall answer 403 with `token_refused`, compare in constant time, and change nothing.
- **AC-CN0.4** IF a command's content type is not `application/json`, THEN the server shall answer 415. IF its body is over 64 KB, THEN 413. IF its body is not a JSON object, THEN 400 with `invalid_json`.
- **AC-CN0.5** IF a request's method is not the one its route takes, an `OPTIONS` request included, THEN the server shall answer 405, and no reply of the server shall carry an `Access-Control-` header.
- **AC-CN0.6** IF a path names a run id that doesn't match `^[A-Za-z0-9._-]{1,200}$`, or that is not a folder directly under the runs root, THEN the server shall answer 404 with `run_unknown`.
- **AC-CN0.7** IF a screen's name resolves, links followed, to a file outside its run folder, or to a file no console row of that run names, THEN the server shall answer 404 with `file_refused` and read no byte of it.
- **AC-CN0.8** IF more than eight streams are open, THEN the server shall answer the next one 429 with `too_many_streams`.
- **AC-CN0.9** The server shall listen on `127.0.0.1` only.
- **AC-CN0.10** Every route shall be reached through the guard, and a route that is not in DR-CN1's list shall answer 404.
- **AC-CN0.11** Every reply shall carry the headers of DR-CN2: the content security policy, `X-Content-Type-Options: nosniff`, `Cross-Origin-Resource-Policy: same-origin`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY` and `Cache-Control: no-store`.
- **AC-CN0.12** The session token shall be made new at each server start, with at least 32 bytes from the system's random source, and shall appear in the served page and nowhere else: not in a file, a log line or an address.
- **AC-CN0.13** The server shall write no line that holds a request's body, a token, or text from a run. Its log lines hold a time, a route name and a status.
- **AC-CN0.14** WHEN the server starts, and WHEN a person turns Live on, the server shall read how ports 8100 and 9100 listen and whether the macOS firewall is on, by commands with fixed arguments, and the page shall show one line when either port listens on every interface with the firewall off: "The device's ports answer on the network. Turn the macOS firewall on." IF either reading fails, THEN the line shall say the state is not known.
- **AC-CN0.15** The session capabilities the helpers send shall hold `wdaBindingIP` with the value `127.0.0.1`, and the helper's selftest shall check it with no device. *(Revised: the owner accepted item G0-2, so the condition "WHERE the owner accepts" is gone.)*
- **AC-CN0.16** The console's code shall open no listening socket but the server's one, and shall make no outbound connection but to `127.0.0.1`.

### AC-CN1 — Step C1: the read-only console

**Reading and the record.**

- **AC-CN1.1** IF a line of a file can't be parsed, or an events row has a type or a schema number the reader doesn't know, THEN the projection shall skip it, count it, and add one note row that says how many were skipped and why.
- **AC-CN1.2** IF a file the projection reads is missing, THEN the rows that need it shall be left out and no error shall reach the page.
- **AC-CN1.3** IF a run folder holds no events file, THEN the run shall still be listed and drawn from its other files, and one note row shall say that this run's agent wrote no model rows.
- **AC-CN1.4** The server shall write nothing under the runs root: no file is made, changed, moved, renamed or deleted, and no file's times change beyond what reading does.
- **AC-CN1.5** The projection shall be one pure function of a run folder's files: the same files give the same rows, keys and order.
- **AC-CN1.6** The projection shall read the events file as the foundation spec's §6.1 has it, with the stage runner's one new pause kind (`approval`) and five new reason codes where they appear, and the files of §3.4, `navigation-trace.json` and `unreachable-choice.json`. It shall read nothing under `runner-checkpoint/`, no `.env` file and nothing under a `secrets` folder.
- **AC-CN1.7** Every console row shall have the fields of DR-CN4, and its kind shall be one of that list.

**The stream, reload, resume and joining in the middle.**

- **AC-CN1.8** IF a page asks for rows after a cursor whose start mark is not the server's, THEN the server shall send `reset` and then every row.
- **AC-CN1.9** IF the stream can't be opened or drops, THEN the page shall ask for rows by plain requests every two seconds until the stream is back.
- **AC-CN1.10** WHEN a page reconnects with the id of the last event it saw, the server shall send only the rows published after it.
- **AC-CN1.11** WHEN the same row arrives twice, the page shall show it once. WHEN a row arrives with a key the page already has, the page shall replace that row.
- **AC-CN1.12** WHEN a page is reloaded or opened in the middle of a run, the rows it shows shall be the rows a page open from the start shows, in the same order.
- **AC-CN1.13** A row shall reach an open page within one second of landing in its file.
- **AC-CN1.14** The stream shall send a comment line every 15 seconds while it has nothing else to send.
- **AC-CN1.15** WHEN no event or comment has come for 2 seconds after a drop, the page shall show "Reconnecting". WHEN 15 seconds have passed, it shall show "No signal" with the band of DR-CN11, and shall keep the last state it had.

**The stage strip and the "Running now" line.**

- **AC-CN1.16** IF a run ended in a stage, THEN that stage's chip shall keep its ending state, and every later stage shall read "Not reached".
- **AC-CN1.17** IF a run has an open stage and no new record for 120 seconds, THEN the "Running now" line shall say the run is quiet and since when, and shall not say it is running.
- **AC-CN1.18** IF a stage's reason code is not in DR-CN5's map, THEN the page shall show the code itself in the ending's words and never the word "unknown" alone.
- **AC-CN1.19** The strip shall show the five stages in order, each in one of the states of DR-CN3, worked out from stage rows where the run has them and from the files where it doesn't.
- **AC-CN1.20** A finished stage's chip shall show one fact, and a skipped stage's chip its reason, as DR-CN3 gives them.
- **AC-CN1.21** The "Running now" line shall be in one of five states (idle, running, needs you, quiet, finished) and shall say in one line what the run is doing or how it ended, with the time running or waiting.

**The timeline.**

- **AC-CN1.22** IF a tool call was refused, THEN its row shall show the refusal and the names of the input's fields, never their values, and the run's later rows shall follow it.
- **AC-CN1.23** The timeline shall draw each row kind of DR-CN4 as DR-CN11 describes: the model on the left with its thinking folded, a person's answer on the right, and stage separators, device steps, replay steps, waits and the ending between.
- **AC-CN1.24** WHILE the person is within 48 px of the timeline's end, the timeline shall follow the newest row. WHEN the person scrolls further up, it shall stop following and show "Jump to latest" with the count of new rows.
- **AC-CN1.25** WHEN a row lands while the person has scrolled up, the rows they are reading shall not move.
- **AC-CN1.26** WHEN a wait is open, its row shall show what is asked and how long it has waited. WHEN it is answered, the row shall read "answered after" with the time, and the person's answer shall follow as a row of its own.

**The device panel.**

- **AC-CN1.27** IF a step's saved screen is missing or can't be read, THEN the panel shall say so in the empty box and show no picture from another step.
- **AC-CN1.28** IF the device view answers "none", THEN Live shall show "No live screen" and the reason the adapter gave.
- **AC-CN1.29** The panel shall have two modes. "What the agent saw" shall show the saved screen of the picked step, or of the newest step while none is picked. "Live" shall show the device view's stream.
- **AC-CN1.30** A marker shall be placed by percentage of the picture, 4 px outside the element it marks, with its number outside the picture, as DR-CN11 describes.
- **AC-CN1.31** WHERE a step is an act, the panel shall offer Before and After and open on Before with the target marked. An observe step shall have no After.
- **AC-CN1.32** The frame shall take its shape from the picture's own width and height.
- **AC-CN1.33** Live shall be view only: the page shall send nothing to the device, and a click or a key on the picture shall do nothing.
- **AC-CN1.34** The server shall pass the live stream through without writing a byte of it to disk, to at most two viewers, and shall close its connection to the device's port when the last viewer leaves.
- **AC-CN1.35** WHEN the page's tab is hidden, or the person leaves Live, the page shall close the live stream.
- **AC-CN1.36** WHEN a person picks a step, the panel shall stop following and the timeline's header shall say which step the device shows. "Follow newest", the Escape key in the timeline, and switching to Live shall clear the pick.

**A wait, shown with a link (G3-c).**

- **AC-CN1.37** IF a form's address is not `http://127.0.0.1:<port>/` or `http://localhost:<port>/`, THEN the page shall show no link for it.
- **AC-CN1.38** IF nothing answers at the form's address, THEN the page shall say that the form isn't being served and shall show no link.
- **AC-CN1.39** WHEN a wait opens, the stage chip, the "Running now" line and the "Needs you" panel shall turn to the needs-you state together, and the panel shall show what is asked and one link, "Open the form", that opens the old form in a new tab.
- **AC-CN1.40** WHILE no wait is open, the "Needs you" panel shall read "Nothing needs you right now.", except WHILE a stage is `needs_you` and its newest wait is answered, when it shall read "Your answer is saved. The run goes on when whatever started it resumes it." and show no link.
- **AC-CN1.41** In C1 the page shall send no command.

**The run list.**

- **AC-CN1.42** IF a run folder can't be read, THEN the list shall show its id with "can't be read" and go on.
- **AC-CN1.43** The run list shall open from the run's name in the top bar and shall add no column to the layout.
- **AC-CN1.44** The list shall show, for each run: its id, the app, the platform and device as the run's own files name them, the stage and state, when it started, and whether it needs a person.
- **AC-CN1.45** The list shall put runs that need a person first, then runs that are going, then ended runs, newest first inside each group. It shall hold the newest 100 runs and every run that needs a person, and a box shall filter what is listed by id, app or device.
- **AC-CN1.46** WHEN the page opens with no run named, it shall open the run whose wait opened most recently, else the newest run that is going, else the newest run.
- **AC-CN1.47** WHEN another run needs a person, the top bar shall show a count beside the run's name.

**Attention (G5-a).**

- **AC-CN1.48** IF the browser has no notification interface, or the person refused it, THEN the control shall say so and the other two signals shall still work.
- **AC-CN1.49** WHEN a wait opens in any listed run, the tab's title shall start with "● Needs you".
- **AC-CN1.50** WHERE the person has turned the sound on, the page shall play one short tone, made in the page with no sound file, once for each wait.
- **AC-CN1.51** WHERE the person has allowed notifications, the page shall show one system notification for each wait. Its text shall name the run and the kind of wait and shall hold no question text, no test prose and no screen text.
- **AC-CN1.52** The page shall ask for the notification permission only on a click of its own control, never on load.
- **AC-CN1.53** A wait shall be signalled once: not again on a reload, a reconnect, or in a second tab of the same browser.

### AC-CN2 — Step C2: answering an ask and a review from the console

- **AC-CN2.1** IF an answer's form token is not the open form's, THEN the helper's check shall refuse it, the server shall answer 403 with `token_mismatch`, and the page shall say the question has moved on and draw the form again.
- **AC-CN2.2** IF the form was already answered, by the console or by the old form, THEN the server shall answer 409 with `already_answered`, the first answer shall stand unchanged, and the page shall replace the form with "Already answered" and what the first answer was.
- **AC-CN2.3** IF the helper's check refuses a submit (an empty one, a mix of kinds, a button the form doesn't offer, a review with a required field empty), THEN the server shall answer 400 with the helper's reason and its sentence, nothing shall be stored, the token shall stay unused, and the page shall show the sentence above Send with the fields it is about marked.
- **AC-CN2.4** IF the send gets no reply, THEN the page shall keep what the person typed, show "Not sent" with the reason, make Send ready again, and send nothing by itself.
- **AC-CN2.5** IF the run has no open ask or review, THEN `GET …/form` shall answer 404 with `no_open_form` and `POST …/answer` shall answer 409.
- **AC-CN2.6** WHILE the page shows "No signal", Send shall be off and what the person typed shall stay.
- **AC-CN2.7** The server shall write an answer only by calling the form helper's `accept_submit`, once for each accepted POST, with the token the page sent. It shall read no token file itself, shall not retry, and shall have no other code path that writes an answer.
- **AC-CN2.8** The old form's own handler shall call the same `accept_submit`, so one function holds the token check, the submit check and the write.
- **AC-CN2.9** The form shall be drawn once for each form token. A row arriving on the stream shall not redraw it, move the focus out of it, or change what the person typed.
- **AC-CN2.10** The form model shall hold every text the old form's page shows from the form's request, and nothing the old page doesn't show.
- **AC-CN2.11** For an ask, the console's form shall offer exactly what the old form offers: the free-text box, each decision's direct answers as buttons, and "Yes, do this" on a confirm form. A submit shall be one kind and never a mix.
- **AC-CN2.12** The ask's screen shall show its numbered markers, each choice shall repeat its marker's number, and each marker shall have a text equal that names the element.
- **AC-CN2.13** For a review, the console's form shall offer the three decisions the helper knows, with the reviewer's name and the text each decision requires. Every item shall be sent with the choice the old form sends by default. WHERE a review has items a person can decide one by one, the form shall show them read-only and link to the old form for that.
- **AC-CN2.14** WHEN an answer is accepted, the panel shall show that it was saved, when, and what happens next, in the helper's own words, and the focus shall go to that line.
- **AC-CN2.15** WHEN a form is answered through the console, the old form's server shall stop within five seconds.
- **AC-CN2.16** WHEN a later form of the same ask opens (a confirm form or an ask-back form), the console shall draw it as the waiting form, with the exchange so far above it.
- **AC-CN2.17** The link to the old form shall stay beside the console's form for as long as the old form is served.
- **AC-CN2.18** The page shall send an answer only on a person's click or key on Send. No timer and no arriving row shall send one.

### AC-CN3 — Step C3: the forms move in, one at a time, on one origin

- **AC-CN3.1** IF an approval's form token is not the served Glance form's, THEN the helper shall refuse it and nothing shall be written.
- **AC-CN3.2** IF the run already has an approved intake, THEN a second approval shall be refused with `already_approved`, whichever page sent it, and `intake.json` and `intake-approved.sha256` shall be unchanged.
- **AC-CN3.3** IF the Glance form is not being served for the run, THEN the console shall show the wait with no form and say the form isn't being served.
- **AC-CN3.4** IF a command's body holds `env_updates` or any field the form model didn't offer, THEN the server shall answer 400 with `field_refused` before the helper is called. The console's page shall have no password box, and no secret's value shall be in a form model, a console row, a reply or a log line.
- **AC-CN3.5** The console's approval form shall show what the Glance form shows apart from secret values: the test in the person's words, editable; the app, the device and the run's policy; the notes from earlier runs; and the names of the credential keys that are present. It shall link to the old form with the words "To set or change a secret value, open the full intake form."
- **AC-CN3.6** An approval sent from the console shall go through one function of the intake helper that the old form's handler calls too, and shall be recorded with a channel of its own, so the record says which page approved.
- **AC-CN3.7** WHEN an approval is accepted through the console, the old Glance form's server shall stop within five seconds.
- **AC-CN3.8** The review shall move in whole: each item a person can decide shall have its own choice in the console, with the picture and the reason the old form shows, and the link of AC-CN2.13 shall go.
- **AC-CN3.9** The forms shall move one at a time, in this order: the whole review, then the intake approval. Each shall have its own gate, and a form that isn't moved shall keep the link of C1.
- **AC-CN3.10** A needed walkthrough and provisioning's retry-or-stop page, the two waits read from the run's files (DR-CN4), shall keep a link to their own pages where those are served, and shall get no form in the console. *(Revised: the stage runner has no `walkthrough` pause.)*
- **AC-CN3.11** Every form helper shall keep its own `serve` and `start` commands working as they do today, so the skill path needs no change.
- **AC-CN3.12** The console shall add no package and no outside file in this step.

### AC-CN4 — Step C4: start and stop a run

"The runner" is unit B's stage runner, with either of its two engines. Unit B's documents are accepted and its code is not built. This group is built only after the runner is built and the owner says so (item H1, and `CQ-CN22`).

- **AC-CN4.1** IF the runner's command isn't there to call, THEN the page shall show no Start and no Stop, and the server shall answer every run command 503 with `runner_absent`.
- **AC-CN4.2** IF a start or a resume ends `refused` or `blocked`, THEN the page shall show the runner's own reason in plain words and start nothing else. The reasons: `lock_held`, `bad_input`, `pause_mismatch`; and for a block `intake_not_approved`, `walkthrough_needed`, `author_interrupted`, or the name of a file that can't be read.
- **AC-CN4.3** IF a command with the same command id arrives twice, THEN the server shall start one process and give the second request the first one's answer.
- **AC-CN4.4** IF a stop is asked for a run with no live runner, THEN the page shall say there is nothing to stop. For a run the runner never ran, the page shall show no Stop and say where to stop it.
- **AC-CN4.5** IF a start's input lacks the test, the platform, the loop, the model or a cap, THEN the server shall refuse it with 400 before any process is started. The page shall offer no default model and no default loop of its own.
- **AC-CN4.6** The server shall run exactly four commands of the app, `run start`, `run resume`, `run stop` and `run status`, each with an argument list and never through a shell, and shall read each one's single JSON line.
- **AC-CN4.7** The server shall start a run or a resume in a process group of its own, so the run goes on when the console's server stops.
- **AC-CN4.8** A start and a resume shall pass a wait time of 3600 seconds, so the runner carries on by itself when the person answers. WHEN that time passes with the wait still open, the page shall offer Resume.
- **AC-CN4.9** The page shall follow a started run by the events file and the run's own files, as for any run. It shall read nothing from the runner but a command's JSON line and `run status`.
- **AC-CN4.10** Stop shall take two steps: a click on "Stop run", then a click on "Really stop?" within five seconds.
- **AC-CN4.11** WHEN a stop is accepted, the page shall show "Stopping" until the stage's end row lands, and then the ending.
- **AC-CN4.12** WHEN a run's Author stage ended on a runner error and the run folder's stop request is older than that end, the page shall show "Stopped by you" and not a crash.
- **AC-CN4.13** A command's output shall be kept in the console's own folder under the subjects root, outside every run folder, readable by its owner only.
- **AC-CN4.14** No file of the console shall name an engine of the runner, import the runner's code, or read the runner's checkpoint.
- **AC-CN4.16** *(New.)* The server shall pass no engine argument to a start or a resume, so the runner's default applies, and shall not act on the `engine` field of a result.
- **AC-CN4.15** A paused run with no live runner shall show Resume, which asks for the loop, the model and the caps again. The console shall keep them for a run only in the page's own memory and the browser's local store, never in a file of the repository or the run folder.

### AC-CN5 — Across all steps

**Text from a run is untrusted.**

- **AC-CN5.1** IF text from a run holds markup, a link or a script, THEN the page shall show it as text. No text from a run, a form model or a command's result shall be set as HTML or as an address.
- **AC-CN5.2** The page shall load every script, style, font and picture from the console server itself. No file under the console's static folder shall name an address with a scheme, apart from the two loopback names.

**The approved layout.**

- **AC-CN5.3** The page shall have, top to bottom: the top bar, the stage strip, the "Running now" line, and then the three regions Device, Run timeline and Needs you. It shall have no fourth region.
- **AC-CN5.4** WHERE the window is 1280 px wide or more, the three regions shall be three columns in the order Device, Run timeline, Needs you, with the Device column 260 to 320 px wide and the Needs you column 320 to 400 px.
- **AC-CN5.5** WHERE the window is 760 to 1279 px wide, the Device region shall be on the left, and on the right the Needs you region shall be above the Run timeline.
- **AC-CN5.6** WHERE the window is under 760 px wide, the page shall be one column in the order Needs you, Device, Run timeline, and every control shall be at least 44 px high.
- **AC-CN5.7** The page's source order shall be Needs you, then Device, then Run timeline, at every width.
- **AC-CN5.8** The Send button of a form shall stay in view however long the form is.

**Failure states.**

- **AC-CN5.9** Every ending shall be shown as one of the six kinds of DR-CN5, in the stage chip, the "Running now" line, a final block in the timeline and the run list. The "Running now" line, the final block and the run list shall give the same sentence; a finished stage's chip shall give its one fact, as AC-CN1.20 says.
- **AC-CN5.10** An ending's sentence shall say the stage, the reason in plain words, and for an infrastructure stop that it is not the test's fault and that no more runs should start until it is fixed.
- **AC-CN5.11** A failed replay step shall show its step number, the words of the step, "fail", the cause the replay log gives, and that step's screen.
- **AC-CN5.12** A free-text answer that the run's agent couldn't read shall appear as the person's row marked "Asked again", followed by the next form of the ask.

**The look.**

- **AC-CN5.13** The page's colours, sizes, spacing, radii and timings shall be the custom properties of DR-CN9 and no other literal value in the stylesheet.
- **AC-CN5.14** The page shall follow the system's light or dark setting, with the two value sets of DR-CN9.
- **AC-CN5.15** Every text and background pair of DR-CN9's pair list shall have a contrast of 4.5 to 1 or more, and every control border, icon and focus ring 3 to 1 or more, in both themes.
- **AC-CN5.16** No state shall be shown by colour alone: each has an icon and a word.
- **AC-CN5.17** WHERE the system asks for reduced motion, nothing on the page shall animate: no pulse, no fade, no caret blink, no reveal.
- **AC-CN5.18** The marker colour shall be used for markers only.

**Keyboard and screen readers.**

- **AC-CN5.19** IF the focus is in a text box or in another region, THEN an opening wait shall not move it.
- **AC-CN5.20** Every control shall be reachable and usable by keyboard, in the order of DR-CN12, with a visible focus ring that is never removed.
- **AC-CN5.21** The first thing in the page shall be a link, "Skip to Needs you".
- **AC-CN5.22** The page shall have the keys of DR-CN12 and no other, and none shall act while the focus is in a text box.
- **AC-CN5.23** WHEN a wait opens, the page shall announce it once, assertively. WHEN a run ends, once, politely. WHEN the connection is lost for 15 seconds, once, politely, and "Live again" only after that. Timeline rows shall not be announced.
- **AC-CN5.24** The page shall make at most one announcement every two seconds, and of several waiting, only the newest of each kind.
- **AC-CN5.25** Every stage chip, marker, segmented control, step row and icon-only button shall have the label DR-CN12 gives it.

**Both platforms, any agent, either path.**

- **AC-CN5.26** No file of the page's code shall hold the words `ios`, `android`, `simulator` or `emulator`. What names a device comes from the run's own files as text.
- **AC-CN5.27** No file of the console shall name a provider or a model, or pick an agent, a loop or a model for a run.
- **AC-CN5.28** A run made by the skill path shall be listed, drawn, and answered from the console by the same routes and rows as a run made by the app.
- **AC-CN5.29** The console shall move, rename or delete no run folder and no file in one.

**The model's text (G4).**

- **AC-CN5.30** A model turn shall appear when its row lands, with its part and turn number, and its thinking folded with the number of sentences.
- **AC-CN5.31** WHILE the Author stage is open and its newest row is not a model turn of the turn in progress, the timeline shall show one line, "The model is working", and remove it when the next row lands.
- **AC-CN5.32** *(Withdrawn. The owner chose whole turns, item W1. The id is kept. It read: WHERE the owner's answer to W1 is the reveal, a turn's text shall be revealed word by word in at most 1.2 seconds.)*
- **AC-CN5.33** The page shall never show a turn's text as being written by the model at that moment.

**The checks themselves.**

- **AC-CN5.34** Every fitness function's test title shall name its id and ADR 0032, and each shall be committed with a bad example that makes it fail.
- **AC-CN5.35** Every number a check uses shall be in one limits module of the console (DR-CN13).
- **AC-CN5.36** The console's server and tests shall import only Python's standard library, the viewer's module, and from C2 the form helpers. The page's code shall import nothing from outside its own folder.

## 7. Contracts

### DR-CN1 The routes

| Step | Method and path | Gives |
|---|---|---|
| C0 | `GET /` | The page, with the session token in a `meta` tag |
| C0 | `GET /static/<name>` | A file of the console's static folder, from a list made at start |
| C0 | `GET /api/health` | The server's start mark, and the ports line of AC-CN0.14 |
| C1 | `GET /api/runs` | The run list |
| C1 | `GET /api/runs/<run>/rows?after=<cursor>` | Console rows after a cursor, at most 2,000, and the new cursor |
| C1 | `GET /api/runs/<run>/stream` | The same rows as server-sent events. An event's id is the cursor |
| C1 | `GET /api/runs/<run>/screen/<name>` | One saved screen a row names |
| C1 | `GET /api/runs/<run>/device` | The device view: `{ mode, reason }` |
| C1 | `GET /api/runs/<run>/live` | The live stream, passed through |
| C2 | `GET /api/runs/<run>/form` | The form model of the run's open form |
| C2 | `POST /api/runs/<run>/answer` | The helper's answer to a submit |
| C4 | `POST /api/runs` | A start |
| C4 | `POST /api/runs/<run>/resume`, `POST /api/runs/<run>/stop` | A resume, a stop |
| C4 | `GET /api/runs/<run>/status` | `run status`'s JSON line |

### DR-CN2 The guard

Applied in this order, to every request. The first row that matches ends the request.

| # | Condition | Status | `error` |
|---|---|---|---|
| 1 | The Host name is not `localhost` or `127.0.0.1` | 403 | `host_refused` |
| 2 | An `Origin` that is not the server's own; or `Sec-Fetch-Site` present and not `same-origin` or `none` | 403 | `origin_refused` |
| 3 | The path is not in DR-CN1 | 404 | `not_found` |
| 4 | The method is not the route's | 405 | `method_refused` |
| 5 | A run id that doesn't match, or isn't a folder directly under the runs root | 404 | `run_unknown` |
| 6 | A POST whose content type is not `application/json` | 415 | `content_type` |
| 7 | A POST whose body is over 64 KB | 413 | `too_large` |
| 8 | A POST without the session token in `X-LDATm-Console` | 403 | `token_refused` |
| 9 | A POST whose body is not a JSON object | 400 | `invalid_json` |
| 10 | A stream past the cap | 429 | `too_many_streams` |

**Headers on every reply.** `Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`. `X-Content-Type-Options: nosniff`. `Cross-Origin-Resource-Policy: same-origin`. `Referrer-Policy: no-referrer`. `X-Frame-Options: DENY`. `Cache-Control: no-store`.

**What the guard is and isn't.** It stops a page on the web from reading or commanding the console, by a forged name or by a cross-site request. It does not stop a program that runs as the same person on this Mac: such a program can read the run folder directly and can fetch the page to learn the token. That is the same bar the forms have today (`author_forms.py:19`, "a raised bar, not a cryptographic guarantee against a same-host agent").

### DR-CN3 A stage's state

The state comes from the stage's own rows when the run has them, and from the files when it doesn't. A row made from files is marked `src: "files"`.

| State | From rows | From files, when the stage has no row |
|---|---|---|
| `waiting` | No row of the stage, and no later stage has started | As the stage runner's DR-SR1 routes: the stage is next or later |
| `running` | The last row of the stage is `stage_started` or `resumed` | Intake: `intake.json` is approved and its provision is not ready. Author: Author files, a status of `draft`, no open wait. Replay: `replay-log.jsonl` with fewer rows than the profile asks and no verdict |
| `needs_you` | The last row of the stage is `paused`, or `stage_ended` with outcome `paused` | Intake: a Glance form is served and there is no `intake.json`; or `unreachable-choice.json` is there and its page answers. Resolve: a walkthrough is wanted and there is no `navigation-trace.json`. Author: `pause-state.json`, or a status of `awaiting_review` |
| `done` | `stage_ended` with outcome `done` | Intake: approved and provisioned. Resolve: the trace file is there. Author: status `authored`. Replay: the log is complete. Report: both verdict files |
| `skipped` | — | Resolve: the intake doesn't ask for a walkthrough. Replay: the Author stage failed |
| An ending kind of DR-CN5 | `stage_ended` with outcome `failed`, by its reason and class | Author: status `attempted_and_failed`, by its `failure_code`, else by the code the contract table maps its `failure_reason` to |
| `not_reached` | An earlier stage has an ending kind | The same |

**Resolve never has rows.** The stage runner doesn't run resolve, and writes no row for it. The Resolve chip's state always comes from the files. A run the runner made shows the chip as `skipped`, `done` or `needs_you` like any other run.

**The one fact of a finished stage.** Intake: "approved by a person". Resolve: the number of steps in the trace. Author: the counts of model turns, device steps and questions asked. Replay: "N of M steps passed". Report: the verdict.

**Quiet.** A stage that is `running` with no file of the run changed for 120 seconds is still shown as `running` in the strip, and the "Running now" line says "quiet" (AC-CN1.17). The console can't tell an interrupted run from a slow one before unit B. From C4, `run status` says whether a runner is live.

### DR-CN4 Console rows

Every row: `key`, `order` (the time, a source rank, a line number), `kind`, `at`, `stage`, `src` (`events` or `files`).

| Kind | Its fields | Read from | Maps to (AG-UI) |
|---|---|---|---|
| `run` | The run id, the app, the platform and device as text, the agent, the loop, the model asked for, whether it is a fixture run, when it started | The run card, found by its type wherever it is in the file (in a runner-made run the intake's rows come before it); else `intake.json` and `author-meta.json` | `RUN_STARTED` |
| `stage` | The stage, the state of DR-CN3, the fact or the reason code and class, the time taken | Stage rows; else the files | `STEP_STARTED`, `STEP_FINISHED` |
| `turn` | The part, the turn number, the text, whether it was cut, the stop reason | `model_turn` | `TEXT_MESSAGE_*` |
| `thinking` | The part, the turn number, the text, whether it was cut | `thinking` | `THINKING_*` |
| `step` | The step number, the verb, the detail, the result, the settle time, the screens before and after by name, the target's box in percent | `author-steps.jsonl`, joined to `tool_call` and `tool_result` by call id where both exist | `TOOL_CALL_*` and a custom event |
| `refusal` | The tool, the refusal, the names of the input's fields | `tool_refused` | `TOOL_CALL_END` and a custom event |
| `wait` | The kind (one of the six below), the id, the turn, when it opened, what is asked in one line, the page's address, open or answered, when answered | `paused` and `resumed` rows; `pause-state.json`, the form's request and answer files, the helpers' state files, `navigation-trace.json`, `unreachable-choice.json` | `RUN_FINISHED` with an interrupt |
| `answer` | The wait's id, the kind of answer, the person's words or choice, whether it was asked again | The form's answer file | A custom event |
| `file` | The script's name and its number of steps | `author-meta.json` | A custom event |
| `replay` | The step number of how many, the step's words, pass or fail, the cause, the screen by name | `replay-log.jsonl` | A custom event |
| `ending` | The ending kind, the stage, the reason code, the sentence's parts | The last stage row; else `verdict.json` and `author-meta.json` | `RUN_FINISHED`, `RUN_ERROR` |
| `note` | What the reader couldn't show, and counts | The reader itself | A custom event |

**The six kinds of wait.**

| Kind | Read from | Open while | Its page |
|---|---|---|---|
| `approval`, `ask`, `review`, `unavailable` | A `paused` row where the run has one; else the files | The stage runner's DR-SR2 says | The form helper's own page |
| `walkthrough_needed` | The files only. It is not a pause of the runner, which ends `blocked` with this reason | The approved intake wants a walkthrough and `navigation-trace.json` is not there | The resolve studio, if it is served. The console says the walkthrough is done by the skill path |
| `retry_choice` | The files only. The runner shows it as a live runner with no pause | `unreachable-choice.json` is there and its page answers | The intake helper's retry-or-stop page. Under the runner it waits at most 600 seconds |

**What a row never holds.** A screen's bytes or a page source (a screen is named, and fetched by its name). A credential. A typed value (it is `[typed]` in the row it came from). A form token (that is in the form model only).

**Order.** Rows are shown by `order`. A row that lands late with an earlier time is put in its place, and the page keeps the reader's position.

### DR-CN5 Ending kinds and their words

| Kind | Word | Reason codes | The sentence |
|---|---|---|---|
| `pass` | PASS | A verdict of pass | "Run finished: PASS." |
| `refused` | NOT STARTED | `gate_refused`, `entry_check_failed`, and `check_unavailable` on entry | "Not started: [the refusal]. No model call was made. Fix it and start again." |
| `failed` | FAILED | `max_turns`, `stop_loss_usd`, `stop_loss_minutes`, `no_progress`, `ended_without_finalize`, `resolve_studio`, `review_rejected`, `review_returned`, `prose_changed`, `login_profile_miss`, `exit_check_failed`, a verdict of fail, and any code not in this table | "Failed in [stage]: [the reason in plain words]." For a code not in this table: "Failed in [stage]: reason code `[code]`." |
| `infra` | STOPPED | `api_usage_limit`, `api_auth`, `device_lost`, `start_record_unavailable`, `provision_failed`, `helper_unavailable`, `check_unavailable` on exit | "Stopped in [stage]: [the reason]. Not the test's fault. Don't start more runs until it's fixed." |
| `crashed` | CRASHED | `runner_error`, `model_refusal`, `unmapped` | "Crashed in [stage]: [the reason]. See the log." |
| `stopped` | STOPPED BY YOU | `run_stopped`, `ask_stopped`, and `runner_error` with an older stop request (AC-CN4.12) | "You stopped the run in [stage]." |

The plain words for each reason are in the plan's §4. The same sentence is used in the "Running now" line, the final block and the run list, and in the chip of a stage that didn't finish.

### DR-CN6 The device-view port

```python
# console/device_view.py: the port, and one adapter per kind of device.
def device_view(run: RunFacts) -> DeviceView: ...

# DeviceView is one of:
#   {"mode": "stream", "host": "127.0.0.1", "port": int}   # a stream of pictures the server passes through
#   {"mode": "none", "reason": str}                        # plain words for the empty box
```

- The page gets `mode` and `reason` only. It never gets a host or a port: it asks the console server for `…/live`.
- A run that has an `ending` row, or no stage that is `running` or `needs_you`, gets `{"mode": "none", "reason": "This run isn't running, so there is no live screen."}`.
- **Built:** the adapter for Appium's stream on an iOS simulator (port 9100 on this Mac, checked by its `Server` reply header), and the adapter that answers "none".
- **Designed, not built (F12):** an adapter for the Android driver's stream, and one that asks the Appium session for a fresh screenshot (the gate's G6-b). The second calls the session the run is using, so its cost to a run must be measured first.
- An adapter may connect to `127.0.0.1` only.

### DR-CN7 The forms seam

Two helpers gain functions that their own handlers call too. Nothing else in a helper changes.

```python
# author_forms.py (C2)
def open_form(run_dir) -> dict | None: ...
#   {"form": "ask" | "review", "ask_id": str | None, "turn": int}, or None when no form is open.
def form_model(run_dir, form, ask_id=None, turn=1) -> dict: ...
#   What the form's page shows, as data, and the form token.
def accept_submit(run_dir, form, ask_id, turn, sub: dict) -> tuple[int, dict]: ...
#   The sequence the handler runs today: the token check, submit_reason or review_answer_reason, write_answer.
#   Returns the HTTP status and the body the old form returns.

# intake_form.py (C3)
def glance_model(run_dir) -> dict | None: ...
def accept_approval(run_dir, sub: dict, channel: str) -> tuple[int, dict]: ...
#   Refuses with already_approved when the run has an approved intake.
```

**A form model.** `form`, `id`, `turn`, `token`, `title`, the agent's text as labelled blocks, the screens by name with their markers (a number, a box in percent, a text equal), the decisions with the direct answers each offers, whether free text is offered, whether it is a confirm form, the exchange so far, the fields a review or an approval requires, the facts and items of a review, and the old form's address.

**The page posts** the form token and the submit, in the shape the old form posts. The server adds nothing and removes nothing but the token, which it hands to the helper as posted.

### DR-CN8 The run commands (C4)

| The page's action | The command the server runs | What the page shows from its JSON line |
|---|---|---|
| Start | `node dist/src/cli.js run start …` with the fields of the stage runner's `StartInput`, a wait of 3600 seconds, and no `--engine` | `refused` and `blocked` at once, with the reason. Otherwise "Started", and then the run's own rows |
| Resume | `… run resume --run-dir …` with the Author flags, the same wait, and no `--engine` | The same |
| Stop | `… run stop --run-dir …` | `requested`: "Stopping". `not_running`: "Nothing to stop" |
| (each refresh of an open run) | `… run status --run-dir …` | Whether a runner is live; whether a wait is answered; and, when the next step is `blocked`, why |

- The server waits three seconds for a command to end. A command that ended has its answer shown. One that is still running is a started run.
- What a start can choose from (the platforms, the replay profiles) comes to the page as data from the server, with a label for each. The page's code holds none of those words (AC-CN5.26).
- A start carries a command id the page makes. The server keeps the ids it has seen while it runs (AC-CN4.3). The runner's own lock is what stops two runs.
- The argument names are the runner's. Unit B's documents are accepted and its code is not built. The first session of C4 reads the names from the code as built (the tracks plan, R9).
- **The engine.** The runner has two engines and takes `--engine` on a start and a resume. The console passes none, so the runner's default applies, and a run resumed from the console may change engine, which the runner allows. A result's `engine` field is read and not used (AC-CN4.16, `CQ-CN19`).
- **A live runner with no pause.** While provisioning's retry page waits, `run status` shows a live runner and no pause. The page then shows the `retry_choice` wait from the files, and no Resume.

### DR-CN9 The design tokens

Adopted from the design's `gen/kit.py` (`ROLES`, `EXTRA_LIGHT`, `EXTRA_DARK`, `SCALES`) as it stood on 2026-12-20. Light first, dark second.

| Role | Light | Dark | Used for |
|---|---|---|---|
| `bg` | `#f4f5f7` | `#111317` | The page |
| `panel` | `#ffffff` | `#1a1d23` | Panels, inputs, secondary buttons |
| `sunken` | `#eef0f3` | `#242830` | Model bubbles, tags, tracks |
| `ink` | `#16181d` | `#eceef2` | Text |
| `muted` | `#5a606b` | `#a3a9b4` | Secondary text |
| `line` | `#dde1e7` | `#2f343d` | Dividers, panel borders |
| `control` | `#7d8592` | `#7c8492` | Borders of inputs, radios, buttons |
| `primary`, `primary-ink` | `#16181d`, `#ffffff` | `#eceef2`, `#111317` | The one primary button |
| `run`, `run-bg`, `run-ink` | `#1d5bd6`, `#e9f0fe`, `#1747a6` | `#8fb3ff`, `#162442`, `#bcd0ff` | Running, and nothing else |
| `ask`, `ask-ink` | `#f5b400`, `#2b1d00` | `#f5b400`, `#241800` | Needs you: the solid fill and its text |
| `ask-bg`, `ask-text`, `ask-line` | `#fff5d6`, `#7a4e00`, `#a87500` | `#2d2408`, `#ffd060`, `#8a6a12` | Needs you: the soft fill, its text, the border |
| `ok`, `ok-bg` | `#14773f`, `#e4f4ea` | `#6fd49b`, `#11301f` | Done, pass |
| `err`, `err-bg` | `#c1272d`, `#fdeded` | `#ff8f8a`, `#3a1718` | Failed, crashed, errors |
| `infra`, `infra-bg` | `#334155`, `#e7ecf3` | `#c3cfdf`, `#232c3a` | Stopped by infrastructure |
| `sel`, `sel-bg` | `#5a43d6`, `#f0edfe` | `#b6a8ff`, `#252049` | The step shown on the device |
| `marker`, `marker-ink` | `#d6007d`, `#ffffff` | `#ff3fa9`, `#1a0010` | Markers on screenshots, and nothing else |
| `person`, `person-ink` | `#23262d`, `#ffffff` | `#dfe3ea`, `#15171b` | A person's answer bubbles |
| `focus` | `#16181d` | `#ffffff` | The focus ring |

**Further values.** `run-ring` `rgba(29,91,214,.45)` and `rgba(143,179,255,.45)`; `scrim` `rgba(17,19,23,.42)` and `rgba(0,0,0,.6)`; `bezel` `#1d2027` and `#000000`; `primary-hover` `#2e323b` and `#ffffff`; `primary-press` `#000000` and `#c9ced6`; two shadows as the design has them.

**Scales.** Type: 12, 13, 15, 17, 20, 24 and 32 px, with 15 px and a line height of 1.45 as the body; ids and timers in the monospace stack with tabular figures. Fonts: the system stack, and the system's monospace stack. No font file. Space: 4, 8, 12, 16, 20, 24, 32 px. Radius: 4, 8, 12, 16 px and a pill. Time: 120, 200 and 320 ms, with the curve `cubic-bezier(.2,0,0,1)`.

**The pairs AC-CN5.15 checks.** Text: `ink` and `muted` on `bg`, `panel` and `sunken`; `primary-ink` on `primary`; `run-ink` on `run-bg`; `ask-ink` on `ask`; `ask-text` on `ask-bg`; `ok` on `ok-bg`; `err` on `err-bg` and on `panel`; `infra` on `infra-bg`; `sel` on `sel-bg`; `marker-ink` on `marker`; `person-ink` on `person`. At 3 to 1: `control`, `ask-line`, `run`, `ok`, `err`, `sel` and `focus` on `panel` and on `bg`.

### DR-CN10 The design boards the look is taken from

For the owner's sign-off (sheet K1). The PNGs are in `docs/sdd/plans/ldatm-console-design/boards/` in the main checkout.

| What | Boards |
|---|---|
| The seven screen states at three widths and in dark | `Main`, `ask-medium`, `ask-narrow`, `ask-wide-dark`, `empty-wide`, `empty-narrow`, `running-wide`, `running-medium`, `running-narrow`, `running-wide-dark`, `live-wide`, `intake-wide`, `intake-narrow`, `review-wide`, `review-narrow`, `pass-wide`, `pass-wide-dark` |
| Endings and small states | `end-refused`, `end-failed`, `end-infra`, `end-crashed`, `end-stopped`, `small-states` |
| The saved screenshot view | `device-view`, `device-narrow` |
| The run list | `runs-wide`, `runs-medium`, `runs-narrow` |
| The model's text | `model-text` |
| The design sheet | `sheet-colour`, `sheet-css`, `sheet-scales`, `sheet-controls`, `sheet-controls-dark`, `sheet-status`, `sheet-status-dark` |
| Notes | `notes-interaction`, `notes-changes` (the 42 changes from the prototype), `notes-proposals` |

**Where the real console differs from a board,** because a board shows the made-up sample: the forms are drawn from the helpers' real requests, which hold more than the sample's two choices (AC-CN2.11, AC-CN2.13); the platform control is a label (`CQ-CN6`); the run list has no paging beyond the 100 newest (`CQ-CN4`).

### DR-CN11 The components and their states

Each line is what the build draws. The words in quotes are the page's copy.

- **Top bar.** The mark and "LDATm console"; the run's name as a button that opens the run list, with a count when another run needs a person; the connection as a dot and "Live", a dashed pill "Reconnecting", or a red pill "No signal"; from C4, "Stop run" as a red outline with a square icon, and "Start", secondary while a run is going and primary once it ended.
- **Stage chip.** Its number, its name, an icon and a state word, with the fact on a second line. Skipped and "Not reached" have a dashed outline. Under 760 px a chip keeps the icon and the name.
- **"Running now" line.** A label ("RUNNING NOW", "NEEDS YOU", "QUIET", "FINISHED"), an icon, the sentence, and the time on the right. When it needs you: the solid needs-you fill and a dark button, "Go to the form", full width under 760 px.
- **The "No signal" band.** Under "Running now", with a dashed error border: "No signal. The page shows the last state it had and reconnects by itself. Nothing you send can arrive until then."
- **Device panel.** A header with the device's label. A full-width control, "Live" and "What the agent saw", each with an icon. A saved screen has a thin outline and a camera badge with the step. Live has a heavy dark bezel and a "LIVE · View only" badge. For an act, a "Before" and "After" control. A caption under the frame: the step in the selected colour, "Before:" or "After:" and the step's words, then the result and the settle time. Empty boxes, dashed: "Nothing seen yet", "No live screen" with the reason, "This step's screen can't be read".
- **Marker.** A 2 px line in the marker colour, 4 px outside the element, with a white and then a dark halo on both sides. For an ask, a 24 px numbered disc in the frame's gutter, level with its box and joined to it by a line.
- **Timeline.** A header: the row count, and "Following" or "Device shows step N · Follow newest". A separator row for a stage's start, end or skip. A model bubble on the left: "Model · turn N", "Thinking · N sentences" folded, then the text. A device step row: its number, a verb tag, the detail, and the result on the right, or under the detail when space is short. A picked row in the selected colour with an eye icon. A refused row with the refusal in the error colour. A file row. A replay row: "3/6 · [the step] · pass". An open wait row in the needs-you soft fill with a hand icon and the waiting time; a closed one quiet, "answered after 2:31". A person's bubble on the right. A final block: an icon, the ending's word, the sentence, and what to do next. A floating dark pill: "Jump to latest · N new".
- **Needs you panel.** When a wait is open: the solid needs-you header with a hand icon, "Needs you now", and a ring around the panel. The form scrolls; Send sits in a fixed footer. An error shows above Send, and the fields it is about get an error border. Under it, folded, "Your earlier steps in this run" with a count. Empty: an icon, "Nothing needs you right now.", and one line that the panel turns amber when something does.
- **"Already answered".** A check icon, "Already answered", and "This question took [the answer] after [the time]. A second answer isn't sent." It replaces the form.
- **Run list.** A dialog under the run's name; the whole page under 760 px. A filter box, a control for All, Needs you, Going and Ended with counts, then the groups. A row: an icon for its state, the id, the app, the device, the state in words, when it started, and the waiting time when it needs a person. The open run is marked "Open now".
- **Attention controls.** In the run list's foot: "Sound when a run needs you" and "Notify me when a run needs you", each a switch with its state in words.

### DR-CN12 Focus order, keys, labels and announcements

**Focus order.** The skip link; the top bar; "Go to the form" when shown; Needs you: the form's fields, then Send, then the earlier steps; Device: the mode, then Before and After; the timeline as one stop.

| Key | Where | Does |
|---|---|---|
| `N` | Anywhere but a text box | Moves the focus to the Needs you form's title |
| `End` | The timeline | Jumps to the latest row and follows again |
| `Home` | The timeline | Goes to the first row |
| `Escape` | The run list; the timeline | Closes the list; clears the picked step |
| Up, Down, Return | The run list; the timeline | Move between rows; open a run, or show a row's screen |
| Left, Right | A segmented control | Change the pick |

**Labels.** A stage chip: "Stage 3, Author: needs you. [what is asked]". A marker: "Marker 1: [the element's name]", and its choice row says the same. A segmented control: a named group whose buttons say whether they are pressed. A step row: "Step 4, act: [the step]. [the result]. Shows its screen on the device." Live: "Live device screen, view only." A saved screen: "What the agent saw at step 4, before the tap." Every icon-only button has a label.

**Announcements.** A wait opens: "Needs you: [stage] is paused. [what is asked]", assertive, once for each wait. A run ends: the ending's sentence, polite, once. "No signal. Trying to reconnect.", polite, after 15 seconds. "Live again.", polite, only after "No signal" was said. A failed send: the error's text, assertive. The timeline is a log that is not announced.

**When a wait opens.** If the focus is on nothing, it moves to the form's title. Otherwise it stays (AC-CN5.19).

### DR-CN13 The numbers

One module, `console/limits.py`, and for the page `static/limits.mjs`, kept equal by a test.

| What | Value |
|---|---|
| A command's body | 64 KB |
| Open streams | 8 |
| Rows in one reply | 2,000 |
| How often an open run's files are read | Every 500 ms |
| How often the run list is read | Every 5 s |
| The stream's comment line | Every 15 s |
| "Reconnecting", then "No signal" | After 2 s, then 15 s |
| The fallback's request | Every 2 s |
| Quiet | 120 s |
| Runs listed | 100, and every run that needs a person |
| Live viewers | 2 |
| The follow threshold | 48 px |
| Announcements | One every 2 s |
| A command's first answer | 3 s |
| The wait a start and a resume pass | 3600 s |
| "Really stop?" | 5 s |
| The old form's server stops | Within 5 s |

## 8. The ports

The console's code has four seams. Each is one small interface with the adapter built now.

| Port | It promises | Adapter now | Room for |
|---|---|---|---|
| Run source (server) | A run folder's console rows | The projection over today's files and the events file | A reader of the runner's rows alone, once every run has them |
| Device view (server) | A stream to show, or none with a reason (DR-CN6) | The iOS stream; none | The Android stream; fresh screenshots; a real device |
| Forms (server) | A form model, and an answer accepted or refused (DR-CN7) | The two helpers' own functions | A form for a new kind of wait |
| Run commands (server, C4) | Start, resume, stop, status | The app's command line (the stage runner's DR-SR8) | Another runner behind the same seam |
| Run client (page) | Rows as they land, a command sent | The page's own stream client with its fallback | A kit's client, if one is ever chosen |
| Access (server) | Who may open the page and send a command | The guard of DR-CN2 | A sign-in, on the day another device is allowed |

**What crosses the page's seam is plain data.** A console row, a form model and a command's answer hold no type of a library and no name of a platform.

## 9. The access rule

The console is not an agent, so it has no permission policy in the SDK's sense. What each page and each command may read, write or start, and who may call it, is [the access rule](../plans/ldatm-console.access-rule.md), approved by the owner on 2026-12-20. In one line: the console's own code writes nothing in a run folder and starts nothing before C4; an answer is written only by a form helper's own check, on a person's send; a start runs the app's own `run` command and nothing else.

## 10. Fitness functions

All run with no key, no device and no browser a person drives. The plan's governance table names the test file of each.

| Id | Rule | Kind |
|---|---|---|
| FF-32.1 | Every route passes the guard: each route asked with a foreign Host name answers 403. The console's code opens one listening socket, on `127.0.0.1` | Fixture, and reads source |
| FF-32.2 | Each row of DR-CN2 has a test that sees its refusal, and a refused command changes no file | Fixture |
| FF-32.3 | Every reply carries DR-CN2's headers, and none carries an `Access-Control-` header | Fixture |
| FF-32.4 | After every route has been called on a fixture run, the run folder's names, sizes, hashes and change times are what they were | Fixture |
| FF-32.5 | The console's code holds no call that opens a file for writing under the runs root, and from C2 its only writer is the helpers' accept functions | Reads source |
| FF-32.6 | No static file names an address with a scheme but the two loopback names; the page has no inline script, no inline style and no password box | Reads source |
| FF-32.7 | Text from a run that holds markup comes out of the page's row functions as text. No page code sets HTML from a row | Fixture, and reads source |
| FF-32.8 | The page's code holds no platform word and no engine word; no console file names a provider or a model | Reads source |
| FF-32.9 | The golden rows: each fixture run folder's projection equals its hand-written file, for an app run, a skill-path run, an iOS and an Android folder | Fixture |
| FF-32.10 | Folding a run's rows in any order, and twice, gives the same view as folding them once in order | Fixture |
| FF-32.11 | The contrast of every pair of DR-CN9's list, in both themes | Arithmetic |
| FF-32.12 | The stylesheet holds no colour, size or time that isn't a custom property of DR-CN9, and has the two width rules of AC-CN5.4 to AC-CN5.6 | Reads source |
| FF-32.13 | The served page's structure: the skip link first, the source order, the landmarks, a name for every control, the two live regions | Parses the page |
| FF-32.14 | Two answers to one form, in either order between the console and the old form: the first stands, the second is refused, and the answer file is unchanged | Fixture |
| FF-32.15 | The form model holds every text the old form's page shows from a fixture request | Fixture |
| FF-32.16 | The live pass-through writes no file and ends its connection to the device's port when the last viewer leaves | Fixture, with a stand-in stream |
| FF-32.17 | The numbers of DR-CN13 are equal in the two limits files, and no other file of the console holds one of them as a literal | Reads source |
| FF-32.18 | With the runner's command replaced by a stand-in: one start for a repeated command id; an argument list with no shell; a run that outlives the server | Fixture |

**Outside the gate.** The page self-check through a headless Chrome (F31): the page is opened on a fixture run at 1440, 1024 and 375 px wide with `?selfcheck=1`, writes the three regions' positions and its own error count into the page, and the check reads them. A wave's gate task records "ran, passed" or "no Chrome found".

## 11. Risks

| Risk | Reading |
|---|---|
| A page that can approve and start is a bigger target than a page that reads | F1 and F2 from C0, before any command exists. The session token and the origin check are tested by refusal. The same-host limit is stated (DR-CN2) |
| Text from a run reaches a page that can send commands | AC-CN5.1, F2, FF-32.7. A model's text can't become markup, and markup can't run script |
| Two ways to answer one wait | One function for both pages (F19), first answer wins by the file (FF-32.14). The intake needs a new first-wins rule (AC-CN3.2), and that changes how a helper writes `intake.json` |
| The helpers change in C0 (`CN17`), C2 and C3 | Each is an eval version. By the owner's answer C1 there are two cuts: one after C0 and C1 are built, before the live run; one more after wave 10, if C2 and C3 are built |
| The projection's file facts drift from the stage runner's routing table | DR-CN3 names the runner's table as its source. Once unit B is built, a test compares the two on the same fixture folders (task `CN125`) |
| The console is specified before unit B is built | C0 to C3 need nothing of unit B. C4 reads the command line as built (R9) and is parked if the runner isn't there |
| A needed walkthrough and the retry page are not pauses of the runner | The console reads both from the files (DR-CN4), so they show for a skill-path run and a runner-made run alike. The retry page's file can be left behind, so the wait shows only while its page answers |
| "Quiet" is a guess | Said as a guess on the page. `run status` replaces it for runner-made runs at C4 |
| The live stream slows a run | Unmeasured. Live is off until picked and closes when the tab is hidden |
| The design files are outside Git | The spec carries the tokens, the states and the words. The boards are for the owner's eye only |
| A notification shows on a locked screen or lands in the system's history | Its text names the run and the kind of wait only (AC-CN1.51) |
| The page in Cursor's browser | Unproven. The fallback of AC-CN1.9 is there if its stream fails |

## 12. Deferred, with what brings each back

| Item | Brings it back |
|---|---|
| True word-by-word text (F36) | Live runs in C1 showing that waiting for a whole turn is a problem. The owner deferred it (W2). It would be a unit of its own |
| The reveal of a finished turn (F35) | The owner asking for it. The owner chose whole turns (W1) |
| Choosing the runner's engine from the console | The owner asking for it. It needs the engine names to reach the page as data, and a change to AC-CN4.14 |
| Anything for the resolve stage beyond its chip, its wait and a link | The owner taking resolve out of the backlog ("keep resolve in backlog for now") |
| The Android device view (F12) | An emulator installed on this Mac |
| Fresh screenshots as a device view (G6-b) | A platform with no stream, and a measured cost to a run |
| Touch on the device from the console | The owner changing G6 |
| A drawing library (F18) | The page's update code growing past what the draw-once rule holds |
| A reminder for a long wait (F16) | Runs that show the first signal helps |
| One cost figure (F27) | The owner asking for it |
| The server in the TypeScript app (F25) | The owner's answer to E1 |
| Access from another device | The owner taking it out of the backlog; it needs encryption and a sign-in first |
| A chat for intake | The owner asking for it |
| Abandoning a paused run | Unit B adding it to the seam |
| The helpers' own Host check (§3.3) | The owner's answer to X2 |
| The skill path's forms opening in the console | A change to the skills' text, which is its own eval version |
| Retiring each helper's own server (F37) | The skill path opening the console instead |

## 13. Traceability

| Asked for | Criteria | Contract | Check |
|---|---|---|---|
| C0: this Mac only, the Host check, a token, a header on commands, a test for each refusal | AC-CN0.1 to 0.13 | DR-CN1, DR-CN2 | FF-32.1 to FF-32.3 |
| C0: what G0-b found | §3.1, AC-CN0.14, 0.15 | — | Its own tests |
| C1: reads today's files and the events file, writes nothing | AC-CN1.1 to 1.7 | DR-CN4 | FF-32.4, FF-32.5, FF-32.9 |
| C1: the stage strip, "Running now" | AC-CN1.16 to 1.21 | DR-CN3, DR-CN5 | FF-32.9 |
| C1: the timeline | AC-CN1.22 to 1.26 | DR-CN4, DR-CN11 | FF-32.10 |
| C1: the device panel | AC-CN1.27 to 1.36 | DR-CN6 | FF-32.16 |
| C1: a pause with a link | AC-CN1.37 to 1.41 | — | Its own tests |
| C1: the run list | AC-CN1.42 to 1.47 | — | Its own tests |
| C1: attention | AC-CN1.48 to 1.53 | — | Its own tests |
| C2: answering through the forms' own check; first answer wins | AC-CN2 | DR-CN7 | FF-32.14, FF-32.15 |
| C3: the forms move in | AC-CN3 | DR-CN7 | FF-32.14, FF-32.6 |
| C4: start and stop, either engine, parked without the runner | AC-CN4 | DR-CN8 | FF-32.18, FF-32.8 |
| The approved layout and its three widths | AC-CN5.3 to 5.8 | DR-CN11 | FF-32.12, FF-32.13, the self-check |
| Failure states | AC-CN5.9 to 5.12 | DR-CN5 | FF-32.9 |
| WCAG 2.2 AA, keyboard, light and dark, reduced motion | AC-CN5.13 to 5.25 | DR-CN9, DR-CN12 | FF-32.11 to FF-32.13 |
| Both platforms | AC-CN5.26, AC-CN1.32 | DR-CN6 | FF-32.8, FF-32.9 |
| A skill-path run | AC-CN1.3, AC-CN5.28 | DR-CN3 | FF-32.9 |
| Reload, resume, joining in the middle | AC-CN1.8 to 1.15 | DR-CN4 | FF-32.10 |
| Word by word | §3.2, AC-CN5.30 to 5.33 | — | Its own tests |
| Local only | AC-CN0.16, AC-CN5.2 | DR-CN2 | FF-32.3, FF-32.6 |

## 14. Non-goals

- No live run, and no claim about a device, a model or Android.
- No model call, and no agent.
- No new record: no database, no file in a run folder, no copy of a screen.
- No change to the run viewer, which stays the place to read a finished run.
- No change to the Author loops, the dispatcher, the tools, the prompts, the events file's rows or the stage runner.
- No cost graph.
- No touch on the device.
- No access from another device, no sign-in, no encryption.
- No package and no outside file.

## 15. Clarify: the defaults taken

Each had a safe default, so none was asked. `CQ-CN1` to `CQ-CN18` were items on the approval sheet, and the owner accepted each on 2026-12-20. `CQ-CN19` to `CQ-CN25` were taken after the sitting, for the stage runner's accepted text and the owner's answers. The owner confirmed them the same day ("Confirm all").

| Id | Question | Default taken | Why it is safe |
|---|---|---|---|
| CQ-CN1 | G8-b says the server is "in the TypeScript app when commands arrive". Which commands, and what moves? | The server stays in Python through C3, where a command is an answer that ends at a Python helper's check. At C4 the run commands are the TypeScript app's own `run` command line, and the Python server calls it | The reason the gate gave for TypeScript is that commands end at the TypeScript runner. They still do. Nothing is rewritten |
| CQ-CN2 | Where does the console's code live? | `tooling/ldatm-app/console/`, beside `viewer/` | The gate's G8-b. Not under the helpers' folder, so the console's own files start no eval version |
| CQ-CN3 | Does the console share code with the viewer? | It imports the viewer's readers and changes none of them | The viewer's tests stay as they are |
| CQ-CN4 | How many runs does the list hold? | The newest 100, and every run that needs a person | 351 run folders exist on 2026-12-20. A waiting run is never dropped |
| CQ-CN5 | What does a system notification say? | The run and the kind of wait. No question, no test prose, no screen text | Nothing from a run lands in the system's notification history |
| CQ-CN6 | The layout shows an "iOS / Android" control. A run has one device | A label with the device's own words | Nothing to switch. The page then needs no platform word |
| CQ-CN7 | Who starts the old form in C1? | Nobody new. The console links to a form that is already served and says so when it isn't | The console starts no process before C4 |
| CQ-CN8 | Does the console resume a run after an answer, before C4? | No. It says the answer is saved and that the run goes on when whatever started it resumes it | The console starts nothing before C4, and can't know the loop and the model of a run it didn't start |
| CQ-CN9 | Which review can C2 send? | The three decisions with their required text, every item at the old form's default. Item-by-item choices stay in the old form until C3 | No decision the helper would refuse can be built by the page |
| CQ-CN10 | Does the console host the intake form's secret-value boxes? | No. It links to the old form for that | The console never carries a secret |
| CQ-CN11 | Is "you stopped it" a failure? | No: its own kind, "Stopped by you". A review sent back is a failure | The design's own choice, and the reason classes agree |
| CQ-CN12 | Does Start ask "are you sure"? | No. Nothing is spent before the intake approval, which follows a start. Stop takes two steps | The approval is the gate that already exists |
| CQ-CN13 | Are the loop and the model remembered for the next start? | In the browser's local store only, as the person's last entry | No file pins an agent or a model |
| CQ-CN14 | Does an infrastructure stop switch Start off (the design's proposal P2)? | No. The ending says not to start more runs | Start then fails the same way at once and spends nothing; a switched-off button would need a rule for switching it back on |
| CQ-CN15 | A pinned "Needs you" bar on narrow screens (P3)? | No | It changes what stays put, which the layout's approval didn't cover |
| CQ-CN16 | How is a run's start time shown? | As a clock time | The design's own choice |
| CQ-CN17 | The made-up app's screens keep their own colours in dark mode. And a real screenshot? | A screenshot is never recoloured | It is the record |
| CQ-CN18 | Is the reveal built if the owner gives no answer to W1? | No. Whole turns | The reveal is an extra; whole turns are what the events file gives. Settled by the owner's answer W1 |
| CQ-CN19 | The runner now takes `--engine`. Does the console pass one? | No. It passes none, so the runner's default applies | The console then names no engine, as AC-CN4.14 says. A person who wants the other engine uses the command line |
| CQ-CN20 | The runner has no `walkthrough` pause. How does the console show a needed walkthrough? | As a wait read from the files, with the "needs you" look and the attention signals, a link to the resolve studio if it is served, and the words that it is done by the skill path | It is what the first draft showed, read from the files. Nothing is built for resolve itself |
| CQ-CN21 | Provisioning's retry page is a wait that is not a pause. Does the console show it? | Yes, as a wait read from `unreachable-choice.json`, only while its page answers, with a link and no form | A person otherwise sees a live run that does nothing for up to ten minutes |
| CQ-CN22 | H1 says C4 comes after the stage runner. Does C4 then start by itself? | No. C4's build needs the owner's word once the runner is built | The note for ADR 0021 lifts the hold for the steps approved on the day, and C4 was not one of them |
| CQ-CN23 | The build now stops after C1. When are the review and fix sessions? | After each part that is built: one review session and one fix session after wave 6; again after wave 10; again after wave 12 | Each part is reviewed before the owner relies on it. It costs up to four more sessions than one review at the end |
| CQ-CN24 | The owner accepted the text for three of the owner's files. Who applies it? | The build, with the exact text of the sheet: D2 and D3 by wave 1's gate task, D1 by wave 6's | The text is the owner's. Nothing is changed before the file it names exists |
| CQ-CN25 | Which fixture shows a needed walkthrough and the retry page? | Two more folders, `walkthrough-needed` and `retry-waiting`: eighteen in all | The first draft named no fixture for either |
