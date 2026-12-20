---
type: analysis
title: 'SDD Stage 1 — Brainstorm: one console for an LDATm run (the frontend design)'
description: >-
  Stage-1 brainstorm for the LDATm frontend. The owner wants one page that
  shows the live simulator or emulator and the exchange between the person and
  the pipeline, and approved a throwaway prototype's layout on 2026-12-19. The
  premise audit finds that a frontend already exists in pieces: six pages,
  each served and guarded on its own. So the problem is
  bringing those pieces to one page with one stream and one way to answer,
  without losing the checks the forms carry. The lead direction is a console
  page of its own that reads the run's files and sends answers through the
  same check as today's forms, with the run viewer kept for history. Section 11
  records the whole of the session's frontend research and discussion.
tags: [mobile-test-automation, sdd-brainstorm, ldatm, frontend, console, hitl, ports-and-adapters, streaming, ios, android]
date: 2026-12-19
status: Stage-1 gate open. The owner approved the prototype's layout (2026-12-19), and said the same day that the picks in §9 and the spec come later.
---

# SDD Stage 1 — Brainstorm: one console for an LDATm run (the frontend design)

**Stage:** SDD Stage 1 (brainstorm)
**Target:** `mobile-test-automation` · the pages a person uses during an LDATm run
**Binding:** `.sdd/binding.toml`: constitution `.cursor/rules/architecture-principles.mdc`; `check_gate = python3 tooling/skill-sync/skill_sync.py check`; `test_gate = <none>`
**Inputs:** the session of 2026-12-19, whose frontend research and discussion is recorded in full in §11; the [model-neutral orchestrator brainstorm](mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md), where the question started; the throwaway prototype in `tooling/ldatm-app/prototype/console/`; the form helpers and the run viewer; ADRs 0008, 0020, 0021, 0022, 0024 and 0026.

> Honesty tags: **[verified]** checked in this repository today; **[probed 2026-12-19]** a read-only command today; **[owner]** the owner's own words or decision; **[estimate]** a judgement, not a measurement; **[needs-probe]** cannot be settled without a trial or the owner's answer.

---

## 1. The problem as posed, and the corrected framing

**As posed [owner, 2026-12-19].** "We have not built the front end UI." "We want to have a single UI where we are seeing the live simulator emulator and the interaction going between HITL and like our pipeline." After the prototype: "I actually like this layout. This looks good to me. Let's create a separate brainstorm … for the front end design. Plus this layout and everything."

**Corrected framing.** A frontend exists already, in pieces. There are six pages, and seven places in four files that start a local server (§3). Each page opens alone, carries its own guard, and knows nothing of the others. No page shows the run as a whole. One page, the resolve studio, mirrors the device's screen with a fresh picture after each tap; none shows the screen moving while a run goes.

So the problem is not "build a UI". It is: **bring the pieces to one page, with one stream of what is happening and one way to answer, without losing the checks that today's forms carry.**

**What the console is not.** It is not a new record: the run folder stays the record. It is not a chat with an assistant. It is not a product for many people: it serves one person on one Mac.

## 2. Premise audit

| # | Premise | Status | Evidence |
|---|---|---|---|
| P1 | No frontend is built | **Refuted in part** | Six pages exist (§3). What is missing is one page for a run in flight |
| P2 | The owner approved the prototype's layout | **Verified [owner]** | The owner's words above, after playing the prototype |
| P3 | The live device screen can be shown in a page | **Verified for iOS**; Android unverifiable today | An open Appium session's stream showed in the page at 1178 by 2556. This Mac has no Android tools |
| P4 | There is one stream of run events to draw from | **Refuted as built** | No stage runner and no run events file exist yet. Today the sources are each stage's own files and the SDK's transcript, which the viewer reads (`build_viewer.py:8-25`) |
| P5 | Today's forms can sit inside the console as they are | **Refuted as stated** | The forms send `X-Frame-Options: SAMEORIGIN` (`author_forms.py:1415`, `intake_form.py:734`) and each has its own port, so a page on another port cannot frame them |
| P6 | A pushed stream works in the browsers in use | **Verified for the Claude app**; Cursor's browser untested **[needs-probe]** | The stream probe and the prototype, both in the Claude app's browser |
| P7 | The owner's choice to extend `/ldatm-view` stands | **Verified [owner, 2026-12-14]** | So this brainstorm has to say how the console and the viewer relate (§9, G1) |
| P8 | An accepted decision already speaks about web UIs | **Verified** | ADR 0008 (Accepted): the review queue is "the only Phase 1 UI", engineers use the CLIs and the IDE, and no BFF is built. It is about the programme's Phase 1, not the MVP on one Mac, but the console needs a line saying where it stands (§8) |
| P9 | The device's ports are closed to the network | **Refuted [verified 2026-12-19]** | The simulator's screen port and control port answered on the Mac's network address, with the firewall off. A present risk: FE-0 (§11.13) |
| P10 | A pause costs little clock time | **Refuted [probed 2026-12-19]** | 35 timed pauses in 14 runs: the median wait for a person is 3.6 minutes, nine in ten are under 42 minutes, the longest is 11.5 hours, and they add up to 16.8 hours. From `paused_at` and `resumed_at` only; it includes pauses left overnight and the time to start the run again |
| P11 | The design may assume iOS | **Refuted [owner, 2026-12-19]** | "Any system which we are designing now has to support both iOS and Android simulator emulators" |
| P12 | The console can be built now | **Gated [verified]** | ADR 0021's compliance section: the owner "reviews the arm-C pilot against DR-AA1 before any further LDATm app work (UI, batch runner)". The owner can lift this, but has to say so (G9) |

## 3. What exists today

| Piece | Where | How it is served | Its guard | What a person does there |
|---|---|---|---|---|
| The intake form | `intake_form.py` (2,602 lines) | Its own servers (`:764`, `:1403`, `:1897`), opened through the preview entry `ldatm-hitl` | A token per form (`:709`, `:1344`) | Reads the test and the device, and approves |
| The author's forms: decision, ask, review | `author_forms.py` (2,875 lines) | A server per form (`:1469`): `GET /` and `POST /submit` | A token kept as a hash (`:129`, `:149`) | Picks a row, answers in words, reviews the result |
| The resolve studio | `resolve_studio.py` (953 lines) | Its own servers (`:680`, `:886`) | A token (`:565`) | Walks a route by hand. The page mirrors the device's screen, and a click on the picture becomes a tap on the device (`:470`, `:417`) |
| The run viewer | `build_viewer.py` (760 lines), `viewer.src.html` (444 lines) | One server (`build_viewer.py:709`); the page asks for changes every 2 seconds | The Host name is checked (`build_viewer.py:686`) | Reads a run: turns, thinking, tool calls, screens. Author runs only, read only |
| The verdict page | `report_build.py` writes `verdict.html` (`report_build.py:488`) | A file in the run folder; no server | None needed | Reads the result |

**[verified]** Seven places start a local server, and all listen on this Mac only. Two of the seven are small helpers beside a form: a status page and a key sink. Only the viewer checks the Host name; the three form helpers don't. The first brainstorm counted the same pages as six.

**What the forms carry that the console must keep:**

- **Only a person sends an answer.** No agent click and no made-up request (`ldatm-lifecycle/SKILL.md:62`, AC-0.3).
- **The answer is bound to the request.** A token is made for each form and only its hash is stored (`author_forms.py:129`, `:149`).
- **The answer is written once, whole.** `write_answer` writes to a temporary file and renames it (`author_forms.py:142`, `:153`).
- **An approval names a person.** The review needs a reviewer's name (`author_forms.py:226`, citing AC-IB6.2 and AC-IB6.3).
- **Free text is read under code checks.** ADR 0024.
- **The run waits outside the model.** The app ends with exit code 5 and is started again with the answer (`runner.ts:36`, `:364`, `:505`).

## 4. The layout the owner approved

The prototype (`tooling/ldatm-app/prototype/console/`, a page of about 530 lines and a server of about 380, no library; §11.15) plays a scripted run. The owner approved this layout on 2026-12-19.

```
┌ Top bar: run name · connection · stop · start ───────────────────────────────┐
├ Stage strip: Intake │ Resolve │ Author │ Replay │ Report ────────────────────┤
├ Running now: one line. Amber when the run waits for a person ────────────────┤
│ Device              │ Run timeline                  │ Needs you              │
│ iOS / Android       │ model turns, device steps,    │ the one form that is   │
│ Live / What the     │ pauses, your answers,         │ waiting, or "nothing   │
│ agent saw           │ replay steps, the verdict     │ needs you"             │
└──────────────────────────────────────────────────────────────────────────────┘
```

| Region | What it shows | How it behaves |
|---|---|---|
| Stage strip | Five stages: waiting, running, needs you, done, skipped | A finished stage shows one fact, such as "6 of 6 steps passed" |
| Running now | What the run is doing in one line | Turns amber and names the step when it waits for a person, with a button to the form |
| Device | The device, in two modes | **Live** is the real screen, view only. **What the agent saw** is the saved screen with the element it used. The frame takes its shape from the picture |
| Timeline | The run as a conversation | The model on the left with its thinking folded, the person on the right. A click on a step shows its screen. It follows the run, stops when the person scrolls up, and offers "Jump to latest" |
| Needs you | The one human step that is waiting | The send button stays in view. Below it, the person's earlier steps in this run. The tab's title marks a waiting step |

| Window | Arrangement |
|---|---|
| Wide, 1280 or more | Three columns: device, timeline, needs you |
| Medium, 760 to 1279 | The device on the left; the form above the timeline on the right |
| Narrow, under 760 | One column: the form first, then the device, then the timeline |

**Questions the owner asked about the layout [on the call, 2026-12-19]:**

- **Is "What the agent saw" just the screenshots captured during the earlier steps?** Yes. It is the saved screenshot of a step, with the element the agent acted on marked, and a click on any step in the timeline brings up that step's screen. Those screenshots are the record of the run; Live is only for watching. In the prototype they are boxes drawn from the script, not real captures.
- **Does the layout show the live Android emulator yet?** No. The iOS and Android switch is there, but the Android side has no live picture, because nothing Android is installed on this Mac (§11.14).

**Settled by the prototype [verified 2026-12-19]:** a reload in the middle of a run rebuilds the same view from the events; a stream picked up again gets only the rows it missed; a second answer to the same step is refused.

**Left open by the prototype:**

- Whether the model's text appears word by word or as whole turns (G4).
- More than one run: a list of runs and a way to pick one.
- The real screenshot with markers placed by percentage, in place of drawn boxes.
- What a refusal, a stop-loss or a crashed stage looks like.
- Keyboard use and screen readers.
- Cost is left out on purpose: the owner declined a cost graph on 2026-12-14.

## 5. Directions

### FE-0. Guard the device's ports (do it regardless; a present risk)

The simulator's screen and control ports answer on the network today (P9). A console that shows the live screen makes the screen more visible, not less, so this comes first. The guard is the owner's choice: the macOS firewall is the simple one. Whether WebDriverAgent can be told to listen on this Mac only is unchecked **[needs-probe]**. It must be closed before any gate-1 subject runs.

### FE-1. Grow the run viewer into the console (high probability)

**Follows:** `build_viewer.py` and `viewer.src.html`, and the owner's 2026-12-14 choice.

- **Gets:** the viewer's readers and its 334 lines of tests, and one page fewer.
- **Costs:** the viewer is read only and lists author runs only. Giving it forms and commands changes what it is: a page that can approve a result and start a paid run needs a stronger guard than a page that only reads.
- **Breaks if chosen:** the simple rule "the viewer changes no run", which its skill states.
- **Stresses:** single responsibility. Reading history and steering a live run change for different reasons.

### FE-2. A console page of its own, beside the viewer (high probability)

**Follows:** the prototype, and the helpers' pattern of a small local server per job.

- **Gets:** the approved layout as it is. The viewer stays the place to read a finished run; the console is the place to be during one. Each keeps its own guard.
- **Costs:** one more page and server, and two places that draw a timeline until they share code.
- **Breaks if chosen:** nothing existing. The risk is drift between the two timelines.
- **Stresses:** duplication, which a shared event shape keeps in check.

### FE-3. One origin and one guard for every page (high probability, and the class-level fix)

**Follows:** today's forms, kept as they are at first (Strangler Fig).

The fault is a class, not an instance: every page brings its own server, port and guard. Seven servers, a token scheme of its own in each of the three form helpers, one Host check. The fix is one local page server with one guard, and a test that fails when a helper opens a server of its own.

- **Gets:** today's forms can be shown inside the console, because one origin removes the framing block (P5). Each form keeps its token and its answer file. They are then replaced one at a time.
- **Costs:** the three form helpers change how they are served, and their tests with them.
- **Breaks if chosen:** the skill path's instructions, which open each form by its own preview entry (`ldatm-intake` step 2).
- **Stresses:** the run's safety checks, if the move is done carelessly. Each form's own check stays in the helper.

### FE-4. The console reads and writes files only (exploratory: a different integration)

The console's server knows nothing about the runner. It reads the run folder and serves what changed; an answer is written into the run folder through the same function the forms use. Nothing passes between the console and the pipeline except files.

- **Gets:** the console works today, before a stage runner exists. It works for the skill path and the app path alike, which matters because no agent is pinned. A recorded run folder plays in the console, so a demo and a test need no pipeline.
- **Costs:** starting and stopping a run from the page can't be done with files alone; that waits for a launcher or the stage runner.
- **Breaks if chosen:** nothing. It narrows what the console can do at first.
- **Stresses:** the one-writer-per-file rule (§11.8): the console writes answers only, through one function.

### FE-5. Attention first (exploratory: the demand side)

The costly thing in a paused run is a person who isn't looking (P10). This direction spends on the person's attention before it spends on the page.

- **Gets:** a pause announces itself: the tab's title, a sound, a system notification, and the "waiting for you" clock. Fewer pauses in the first place: an ask is skipped when an earlier run already proved the answer (ADR 0026).
- **Costs:** little. A notification needs the person's permission in the browser.
- **Breaks if chosen:** nothing.
- **Under-used signal:** the pause and resume times are already in each run's step file and nothing shows them. `gated-on-data: 35 timed pauses`.
- **Unknown:** whether a notification shortens the wait **[needs-probe]**. There is no notified run to compare with.

### FE-6. Conversation first (exploratory: a different surface)

The intake and the asks become a chat with the pipeline: the person describes a test in words, and a form appears as a card inside the conversation. A chat component (Deep Chat) sits behind the view-kit port.

- **Gets:** the free-form intake the owner raised, and one surface for everything.
- **Costs:** the forms carry checked fields today; a chat invites answers that code can't check. ADR 0024 allows free text only under code checks, and ADR 0022 binds intent through a person.
- **Breaks if chosen:** the one-click approval, if a chat replaces it.
- **Stresses:** the rule that the reading of a person's words is checked by code.

## 6. Lead direction and hypotheses

**Lead: FE-2 on FE-4's contract.** A console page of its own that reads the run's files and sends answers through the forms' own check. FE-3 is the path for moving the forms in, and FE-5's cheap parts ride along. The viewer stays as it is.

| # | Hypothesis | Status | Evidence |
|---|---|---|---|
| H1 | The console can show a run in flight before a stage runner exists, **because** the viewer already turns a run's files into a view that updates | **Partly verified** | The viewer's `Live` class and its `changes?since=` exist. They cover the author stage only; the other stages would be read from their exit files (`ldatm-lifecycle/SKILL.md:36`) |
| H2 | A person can answer from the console without weakening the forms' checks, **because** the answer goes through `write_answer` | **Verified that the function exists; needs-probe for the token** | `author_forms.py:142`. The token is made per form (`:129`), so the console has to be handed it |
| H3 | One panel shows the device on both platforms, **because** Appium has the same kind of stream on each | **Verified for iOS; needs-probe for Android** | The prototype's Live panel. Nothing Android is installed. A fallback is already in the repository: the resolve studio shows a fresh screenshot through the Appium session (`resolve_studio.py:389`), a call both platforms' drivers answer (§11.13) |
| H4 | A pushed stream with numbered rows gives reload, resume and joining a run in the middle | **Verified** | The prototype: 40 of 40 events after a reload; only rows 39 and 40 after row 38 |
| H5 | The first step needs no library | **Verified for the prototype; an estimate for the real page** | A page of about 530 lines drew the whole approved layout by hand |
| H6 | View only is safe during a run, **because** the page sends nothing to the device | **Verified in the prototype** | The Live panel is an image |
| H7 | A notification shortens the wait for a person | **Needs-probe** | Only the baseline is known: a median of 3.6 minutes |
| H8 | One origin removes the framing block | **Follows from the header; needs-probe in practice** | `X-Frame-Options: SAMEORIGIN` on both form servers |

**Rejected:**

- "Today's forms can be framed in the console as they are." The header and the separate ports forbid it (P5).
- "The console needs the stage runner first." Reading doesn't; only starting and stopping a run does.
- "The prototype's events are the event schema." They were written for the demo. The schema is specified from §11.8.

## 7. Dependencies and order

| Step | What | Needs |
|---|---|---|
| Regardless | FE-0. One guard for any new page: this Mac only, the Host check, a token, and a header on commands | Nothing |
| 1 | A read-only console: the stage strip, the timeline, the device panel, the pause shown with a link to today's form | Nothing new. Cursor's browser to be probed |
| 2 | Answer a pause from the console | H2: the token handed to the console |
| 3 | The forms move in, one at a time | FE-3: one origin |
| 4 | Start and stop a run from the console | The stage runner (T3 in the first brainstorm), or a launcher |

**Before any of it is built:** ADR 0021 holds further app work, the UI included, until the owner has reviewed the arm-C pilot (P12). The owner can lift that hold (G9).

**Independent of these:** notifications (FE-5), which fit in step 1; the Android panel, which waits on the toolchain; a chat for intake (FE-6), which waits on the owner wanting it.

**Two different goals share this ground.** Watching a run is a new capability. Answering faster is an operational gain, and it is the one the pause data argues for. Which comes first is the owner's pick.

**The load-bearing wait is calendar time.** Step 4 waits on the stage runner, and the stage runner's start waits on the owner's timing against the arm-C pilot review.

## 8. Risks to carry into the spec

- **A page that can approve is a bigger target than a page that reads.** The console gets the full guard from the start, and a test for each refusal.
- **Two ways to answer one pause.** While the old form and the console both exist, the first answer wins and the second is refused. `write_answer`'s whole-file write is the base for that.
- **Screens in the page.** The live stream is never saved. No code from outside is loaded. Nothing is sent off this Mac.
- **ADR 0008.** It names the review queue as the only Phase 1 web UI. The console is a local tool for the MVP, shown in the IDE's own browser. The spec needs one ADR that says so, or that revisits 0008.
- **Who approved.** The review form asks for a typed name. The console keeps that field. A real sign-in is parked with access from other devices.
- **Two hosts.** The console must serve a run made by the skill path as well as by the app, since no agent is pinned.
- **Both platforms.** Nothing in the page branches on iOS or Android; the device panel takes whatever the device-view port gives.
- **Drift from the prototype.** The prototype is thrown away; the spec, not the prototype, is what the build follows.

## 9. The gate: the owner picks

| Id | Question | Options | Recommended |
|---|---|---|---|
| G0 | Guard the device's ports (do regardless) | **a** turn the macOS firewall on · **b** first look for a listen-on-this-Mac-only setting · **c** leave it until gate 1 | b, then a |
| G1 | What the console is, next to the viewer | **a** a page of its own beside the viewer · **b** the viewer grown into it · **c** one page that replaces both later | a |
| G2 | Where its data comes from first | **a** today's files, so it works now · **b** wait for the run events file from the stage runner | a |
| G3 | How a person answers | **a** the console sends through the forms' own check · **b** the console hosts today's forms on one origin first · **c** the forms stay apart and the console links to them | c for step 1, then a |
| G4 | The model's text | **a** word by word · **b** whole turns | The owner's eye, from the prototype's switch |
| G5 | Attention | **a** tab title, sound and a system notification from step 1 · **b** not yet | a |
| G6 | The Live panel | **a** view only, from Appium's stream · **b** view only, from fresh screenshots through the Appium session, as the resolve studio does: slower, and the same on both platforms · **c** either of those, plus touch while a run is paused, the way the resolve studio takes taps | a, with b where a platform has no stream |
| G7 | Drawing | **a** by hand first, a small library when the forms move in · **b** a small library from the start | a |
| G8 | Where the console's server lives | **a** in the TypeScript app from the start, as §11.1 records for the shell and the event stream · **b** beside the viewer in Python for the read-only step, and in the TypeScript app when commands arrive · **c** in Python throughout | b: the read-only step reuses the viewer's readers, and commands end at the TypeScript runner |
| G9 | When the build starts | **a** after the arm-C pilot review, as ADR 0021 says · **b** the owner lifts the hold now, for the read-only step | The owner's call |

**Deferred, with what brings each back:** a chat for intake (the owner asks for it); access from another device (parked in the backlog); the Android panel (an emulator is installed); starting a run from the page (the stage runner exists).

A bare "yes" does not pick. Name the ids, for example "G1-a, G2-a". On a pick, the next stage is `sdd-spec`, with one ADR for the console's place beside ADR 0008 and its access rule.

## 10. Decisions that already bind this design

| Decision [owner] | Date | Where |
|---|---|---|
| Extend `/ldatm-view`; no cost graph | 2026-12-14 | The run viewer |
| No hosted tracing platform; traces stay in the run folder | 2026-12-19 | First brainstorm §10.5 |
| LangGraph is the stage runner, in TypeScript, with a file checkpointer behind a port | 2026-12-19 | First brainstorm §10.8 to §10.10 |
| Anything pulled in sits behind a port, as one adapter | 2026-12-19 | §11.9, §11.10 |
| Streaming first, then lean, then open source and free | 2026-12-19 | §11.9, §11.11 |
| The layout suits desktop, tablet and phone; access from another device is parked | 2026-12-19 | §11.9 |
| Both iOS simulators and Android emulators | 2026-12-19 | §11.14 |
| The prototype's layout is approved | 2026-12-19 | §4, §11.15 |
| The fit is judged for mobile testing: emulators, simulators, real devices and Appium, in the backend and the frontend | 2026-12-19 | §11.2 |
| Any library's own telemetry and tracing is switched off | 2026-12-19 | §11.8 |
| Tracing takes the lightweight approach: one event file per run, with a run card and stage rows | 2026-12-19 | First brainstorm §10.17 |
| The picks in §9 and the spec come later | 2026-12-19 | §9 |
| Grow today's pages into one local web app | 2026-12-07 | The port brainstorm's gate (U1) |
| No further app work, the UI included, before the arm-C pilot review | ADR 0021 | P12, G9 |

## 11. The record: this session's research and discussion

Everything about the frontend from the session of 2026-12-19 is here, in the order it came up. §11.1 is copied from the first brainstorm, where it stays as that brainstorm's direction D7. §11.2 to §11.9 were said in the session and are written down here for the first time. §11.10 to §11.15 were moved here from the first brainstorm. Ids such as D7, T6 and H10 in these sections are the first brainstorm's; F1 to F3 are §11.10's own three ways to build the console. §11.16 maps the rest of the session, which was not about the frontend, to where it is recorded.

### 11.1 Where the question started: a UI as one more driving adapter

**Frame.** In ports and adapters, a UI is one more **driving adapter**, beside the CLI and the coding agent's skills. It calls the application's use cases, never a vendor SDK or a helper directly.

- **Commands:** start a run (test, subject, loop, model), approve intake, answer an ask, decide a review, resume, stop.
- **Queries:** list runs, a run's timeline, a run's verdict, live events since a cursor.

The CLI and the skills keep calling the same helpers, so arms A and B keep working. Every page must still run on its own from the skill path.

**Rules any UI keeps** (from today's code and specs):

- Only a person submits a form: no agent click, CDP click or synthetic POST (lifecycle rule 4, AC-0.3).
- Every submit carries the token minted when its page was served, checked in constant time (`resolve_studio.py:619`).
- The server binds to 127.0.0.1 and checks the Host header, so a web page can't reach it by pointing a name at the loopback address (`build_viewer.py:685-686`). A command endpoint that can start a paid run needs the same token and Host check as a form.
- An answer binds only through code checks (ADR 0024), and the helpers stay the only writers of the run folder (ADR 0014; ADR 0021, Helpers).
- The pages hold screens and prompts, so nothing served leaves this Mac or enters Git.

**Integration patterns, with trade-offs** (general literature, applied here):

| Concern | Options | Recommendation and its cost |
|---|---|---|
| Reads and writes | **CQRS**: queries come from projections over the run folder's append-only files, and commands go through narrow endpoints that call the runner and helpers. Or a CRUD API over a database. | CQRS over the files. `report_build.py` is already "a pure read-model projection" (`ldatm-report` SKILL.md), and the viewer is another. A database would be a second source of truth beside the run folder (first brainstorm §9). Cost: a projection lags a write by one refresh. |
| Live updates | Short polling (today), **Server-Sent Events**, WebSocket | SSE for a run's event stream, resuming from the cursor the viewer already uses for `changes?since=`, so a reconnect picks up where it left off. Commands stay plain POSTs: they are rare and discrete, so a two-way WebSocket buys nothing. Polling stays as the fallback. **[verified for the Claude app's browser, §11.6]** |
| Event vocabulary | Our own schema, or **AG-UI** | One run-event schema: the `TraceSink` of the first brainstorm's §5, shared by the viewer, the UI and every adapter. Shape it to map onto AG-UI: `RUN_STARTED`, `RUN_FINISHED` and `RUN_ERROR`; `STEP_STARTED` and `STEP_FINISHED` for stages; `TOOL_CALL_*`; `STATE_SNAPSHOT` and `STATE_DELTA`; and a `RUN_FINISHED` with an interrupt outcome for a pause **[docs]**. Device screens, helper calls and verdicts become custom events. Adopting AG-UI outright buys ready clients (CopilotKit, which the owner's other workspace uses), but it is chat-centred and young. A mappable schema keeps that door open. |
| The person's forms | (a) Keep the five one-shot servers and link to them from a shell. (b) **Strangler Fig** (Fowler): one local origin that routes to the existing renderers and checks, moving pages under it one at a time. (c) Rebuild the forms in the new frontend, posting to the helpers' checks. | (b). (a) can't embed the forms: the Glance form sends `X-Frame-Options: SAMEORIGIN` (`intake_form.py:734`), and a server on another port is another origin. (c) would copy detailed form specs (AC-AS7, AC-IB3.5, AC-FA9.2) for no gain now. **[needs-probe: H8 here]** |
| Rendering | Server-rendered HTML with small scripts, as today, or a single-page app (React, Next.js) | Server-rendered first, grown from `/ldatm-view`, as the owner picked on 2026-12-14. Move to a single-page app when the interaction outgrows it; that is a new dependency and an ADR. |
| Backend-for-frontend | A separate BFF service, or the app server's own query side | No separate BFF: one person, one UI. The app server's query side does the job. |
| Host and language | The Python pages, or the TypeScript app | The TypeScript app hosts the shell and the event stream (settled 2026-12-07). The Python helpers keep rendering and checking the forms behind it. Two runtimes, which is already the case. |

**Steps, and what each needs:**

- **UI-0, the event contract:** design `TraceSink` as the UI's event schema. It needs only the first brainstorm's T1-a or T2, and builds nothing extra.
- **UI-1, live read side:** SSE in `/ldatm-view`, over UI-0's events.
- **UI-2, one origin for the forms:** Strangler step 1. Independent of the port.
- **UI-3, commands:** start, resume and stop runs from the page. Needs the stage runner (the first brainstorm's T3), because "start a run" chains stages.

### 11.2 The whole system, with the console in it

The owner asked how the system looks with the frontend, the stage runner, tracing and evals all built. It is one local record, the run folder, and every other part either writes to it or reads from it.

| Part | What it does | Today | To build |
|---|---|---|---|
| Console | Shows a run and takes the person's steps | The run viewer, read only, and separate form pages | One page: the device, the timeline and the human steps |
| Local server | Carries events out to the page and commands back | One small server per page | One server for events and commands |
| Stage runner | Moves a run from intake to author to replay to report | The lifecycle skill routes by the files present | LangGraph in TypeScript, with a file checkpointer **[owner]** |
| Author | The only stage with a model | The Claude SDK loop | One port, several loops, the same tools for each |
| Devices | How the phone is driven | An iOS simulator through Appium | Android, then real devices, behind the device ports |
| Tracing | What happened, in files | The step log, helper calls, replay log and verdict | One run events file. An export adapter only if a platform is ever named |
| Evals | Where runs fail, and why | The `eval-*` skills read finished run folders | A new loop or model is a new group. The events file lets a non-Claude loop's turns be read |

**What the console has to respect:**

- **The true state is on the phone.** No framework can save it, so a resumed run checks the screen again.
- **A stop has a named reason.** A usage limit, a sign-in error or a refusal shows as what it is, never as "unknown".
- **Screens go only to the model provider the chosen loop calls.** The console sends them nowhere.
- **The person picks the agent and the model at run time.** Results are grouped by agent and model and never pooled.
- **If the console's server stops, the run carries on**, and the record is still complete.

**Fit for a mobile-testing pipeline [owner, 2026-12-19].** The owner's rule: the best fit is judged for this pipeline, which tests mobile apps and has to take emulators, simulators, real devices and Appium, in the backend and in the frontend. For the frontend, the person needs to see the phone, so the console is device-first. The parts exist: the resolve studio mirrors the screen and takes taps, the ask forms draw the screen with numbered markers, and the viewer shows the screen behind each call. This is where LDATm differs from `agenticframework`, whose frontend is chat-first.

| For a console that knows about the device | What we get | What we pay |
|---|---|---|
| Device events from the start: the target, session opened and closed, screen observed, act performed, settle | The viewer and the console show the device with no rework. AG-UI has no words for a device, so these are our own events | A few more event types |
| Pictures travel by reference | A small, fast stream; screens stay on this Mac | One more endpoint, with the same guard |
| Nothing outside the device ports names a device or a platform, with a test | Android, real devices and a hub arrive without touching the console | One more import rule |

**What changed during the session.** The first position was one saved screenshot per step, with live video left for later. After the owner asked about wrapping the live simulator, a view-only Live mode was added (§11.13). The saved screenshots stay the record.

**What carries over from `agenticframework` for the console** (first brainstorm §4.5):

- The design of its SSE transport: replay after `Last-Event-ID`, a 15-second heartbeat, a bounded queue.
- Its frontend port: a `streamRun`, and a `cancel` that is safe to repeat.
- Its pause: ending the stream leaves the checkpoint, and a new stream resumes.
- Its rule that a stream always ends with a named ending, completed or error.

Those modules are asyncio and LDATm's viewer server is threaded, so they are a design to follow, not code to copy. Its screens don't carry over.

### 11.3 What the console shows for a mobile test run

The console is built around the phone: the screen the run is on, with the steps beside it.

| It shows | Detail |
|---|---|
| The device | The live screen, and for any step the saved screen with the element that was used marked on it |
| The step timeline | Each observe, act, ask, pause and resume in order, with an act's reason and confidence and how long the screen took to settle |
| The model's turns | What the model said, its thinking, the tool call it made, and the Python helper call behind it |
| The human step | When the run pauses: the question, the screen with numbered markers, and the answer given in place |
| The stage strip | Where the run is across the five stages, and how each stage ended |
| The outcome | The replay results and the verdict, and a named reason when a run stops on a limit or a fault |
| The target | The test and the device, when a run is started |

| Piece | Today | In the console |
|---|---|---|
| Timeline, turns, thinking, tool and helper calls, screens | In the run viewer, live while a run goes | The same, read from the run events file for every loop |
| Ask forms | A separate page per ask | The "Needs you" panel |
| Intake approval and the choice of target | The separate intake form | Part of the console |
| Commands: start, answer, stop | None; the viewer is read only | Sent through the local server |
| Cost | A figure per run in the viewer | The same. No cost graph |

Two limits carry over. A non-Claude loop's turns appear only once the run events file exists, because today they come from the Claude SDK's own transcript. And the saved screens are one per step; only the Live mode shows what happens between steps.

### 11.4 The local server between the console and the pipeline

It is a small web server on this Mac that carries run events out to the page and commands back in. It holds no run state of its own: everything is read from the run folder.

- **It streams events to the page.** It follows the run's files and pushes each new row as it lands. A page that reconnects catches up from the last row it saw.
- **It serves the reads.** The list of runs, one run's timeline and the screenshots. A picture travels by reference: the event names a file, and the server serves it.
- **It takes the commands.** Start a run, answer a pause, stop a run. Each is safe to repeat, so a double click can't start two device runs. It hands the command on and does none of the work.
- **It passes the live screen through** (§11.13), so the page has one origin.
- **It hosts the forms on one address**, moved behind it one at a time.
- **It guards the door.** This Mac only, a token for each run, the Host name checked on every request, and a header on commands.

**What it never does:** call a model, touch the phone, or decide what a stage does next.

### 11.5 One server for a console session, not one per page

The owner asked why each page has a server of its own.

**Why it ended up that way:**

- Each form came with its stage, as a small script that starts a server, shows one page and exits.
- Blocking was the point. The intake form's server holds the run until the person clicks, with no model call while it waits.
- A short-lived server tied to one run and one token was a simple way to keep a page safe.
- No orchestrator existed, so nothing long-lived could own a server.

**What that costs now:** several ports, so one page can't embed another; nowhere to send a command such as stop, because no server outlives its page; and a viewer that has to ask for changes, because nothing long-lived can push them.

**Proposed: one server per session of the console**, serving every run on this Mac. It starts when the console opens and stops when it closes. Runs are addressed inside it by run id, each with its own token, and a run never depends on it. One server per run was considered and set aside: the console would have to find a new address for each run, and comparing two runs would take two servers.

### 11.6 Streaming in today's run viewer, and showing the running stage

The owner asked whether the run viewer can stream, so that the page shows which stage is running and the person can focus on it.

**What the viewer does today [verified].** It is already live: the page asks for changes every 2 seconds (`viewer.src.html:428`) and redraws only the runs that changed. It has a "Running now" line. It lists only runs that have an author session, so a run at the intake form, in replay or in report shows nothing.

**The stream probe [probed 2026-12-19].** A throwaway local server pushed an event every 0.7 seconds into the Claude app's browser. Each arrived as it was sent, at 50, 735 and 1,440 ms. When the server closed the stream, the page reconnected by itself and resumed from the next event. Cursor's browser and the system browser are untested.

**What showing the running stage takes:**

1. Work out the stage from the files a run has: `intake.json`, `author-meta.json`, `replay-log.jsonl`, `verdict.json`. The lifecycle skill uses the same rule.
2. List every run, not only authored ones.
3. Add a stage strip, with the running stage marked and the page opening on it.
4. Replace asking for changes with a pushed stream. The server already tracks "what changed since version N", which is what a stream needs. Asking stays as the fallback.

Steps 1 to 3 give the focus the owner asked for and work with today's 2-second refresh. Step 4 brings an update in well under a second.

One limit: replay and report are helper scripts with no model. The page can show that replay is running and how many steps are done, but nothing finer inside one step.

### 11.7 Human steps as one kind of pause

The owner asked how checkpointers and interrupts would streamline the ask form and the other places where a person and the model meet, in the long run.

**How an ask works today, in the Claude SDK path** (`runner.ts:364`, `:404`, `:505`):

1. The model calls the `ask` tool. A hook defers the call, and the SDK ends the run.
2. The app writes the call's input to a file. A helper serves the form and records the pause.
3. The process exits with the paused exit code, and the Appium session is closed.
4. After the answer, the run is started again. The model makes the call again, and the gate allows it only when the input matches the answer.

The intake approval, the review and the resolve studio each pause in a way of their own.

**With the LangGraph runner, every human step is one thing, an interrupt:**

| Human step | Today | In the console |
|---|---|---|
| Intake approval | A form server blocks until the click | A pause of the kind "intake approval" |
| An ask from the author | The four steps above, Claude SDK only | A pause of the kind "ask", the same for every loop |
| The end review | A flag in `author-meta.json` | A pause of the kind "review" |
| A policy stop: a subject out of reach, a step not found | Lifecycle rules | A pause of its own kind |
| A new human step later | New pause code each time | One more kind, and one more form |

**What that gives the console.** The "Needs you" panel draws one form per kind of pause. A list of everything waiting on a person, across runs and devices, is one query. Rules about waiting, such as a reminder, an expiry or who may answer, live in one place.

**What stays.** The helper still owns each form's check. Only a person may answer. The phone's state is in no checkpoint, so every resume checks the screen. The detail is in the first brainstorm's §10.7.

### 11.8 The events the console draws

One event file per run, written at two levels, is what the console reads.

| Level | Who writes | Events |
|---|---|---|
| The stages | The stage runner, around every stage | Stage started; stage ended, with outcome, reason and duration; paused for a person, with kind and id; resumed; run ended |
| The model | The loop adapter | Model turn, thinking, tool call, tool result or refusal |
| The device | The helpers, as today | Unchanged: `author-steps.jsonl`, `helper-calls.jsonl`, `replay-log.jsonl`. The event file points to them |

| Key on every row | What it is |
|---|---|
| `run_id` | The run folder's name |
| `stage` | Intake, resolve, author, replay or report |
| `segment` | Which stretch of a stage, counting pauses |
| `step_index` | The device step, where there is one |
| `seq`, `at`, `schema` | Order, time and schema version |

**What the console leans on.** `seq` is what makes reload, resume and joining a run in the middle work (H4). Every row stands alone, and a picture is named by reference. Each file has one writer. The names stay mappable to AG-UI's, so a kit can be plugged in later. Until this file exists, the console reads today's files (G2). The detail is in the first brainstorm's §10.8.

**What records a run today.** The owner asked whether a sidecar already captures everything into a JSONL file. Partly **[verified]**:

| Inside the author stage | Recorded by | Limit |
|---|---|---|
| Each helper process | `helper-calls.jsonl`, from a wrapper in the app (`helper-trace.ts:8`) | None |
| Each observe, act, ask, pause and resume | `author-steps.jsonl`, from the helpers | None |
| Model turns, thinking, tool calls | The Claude SDK's own transcript | An undocumented format, outside the run folder, and only for the Claude loop (`build_viewer.py:10`, `:25`) |

So the device side is in the run folder already. The model's turns are the gap the event file closes.

**Tracing, as it bears on the console [owner, 2026-12-19].** The owner asked whether to use the black box, the phase logger and the rest of the governance triangle from `agenticframework`.

| From the triangle | Taken? |
|---|---|
| The black box's shape: one append-only event file per run, a fixed list of event types, a schema version on every row | Yes, as the shape of the event file |
| The local file as the record, a platform as an optional sink behind a port | Yes, as a rule; no adapter is built |
| Phase boundaries with outcome and duration | Yes, as stage events in the same file |
| A separate decisions log | No: an act row already carries its confidence and reason |
| The hash chain | Not now |
| Signed agent identity; the relay to a platform | No |
| A gate that checks every stage left its records | Later |

**The owner's decisions:** no LangSmith or Langfuse for now. Traces stay on this Mac, in the run folder, and `/ldatm-view` is the tool for reading them; the console reads the same files. A platform, if one is ever named, is one export adapter that reads the event file. Any library's own telemetry is switched off, with a test. The detail is in the first brainstorm's §10.5, and a closer check for the evals is in its §10.17.

### 11.9 The owner's criteria for the frontend

| Criterion or rule | The owner's words, 2026-12-19 |
|---|---|
| Lean | "we are looking for leaner options" |
| Open source and free first | "open sources free if possible", and paying only where it makes sense |
| Every form factor | "a UI which support like all kind of form. It could be desktop, it could be mobile, iPad" |
| Streaming, above the rest | "most importantly, it should provide intuitive streaming support" |
| Behind a port | "any solution we are pulling in, it is port and adapter so that we can adapt it to the future requirements" |
| Both platforms | "we do need Android as well" |
| See it before specifying it | "it's a throwaway code. I want to see the experience" |

**Parked by the owner:** opening the console from another device over the network. It ends the this-Mac-only rule, so it needs encryption and a real sign-in first. The layout still adapts to narrow and touch screens, which is styling only.

The console's ports are named in §11.10 (the run client, the view kit and access) and §11.13 (the device view).

### 11.10 The frontend: CopilotKit, as `agenticframework` has it

The owner, 2026-12-19: LDATm has no frontend UI yet, `agenticframework` already has a frontend framework ("Copilot UI SDK"), so look it up and check how the pipeline would work with it as the frontend.

**Premise check: what `agenticframework`'s frontend really runs on [verified there, 2026-12-19].**

| Claim | Status | Evidence |
|---|---|---|
| The frontend uses CopilotKit | **Refuted as built; true as planned** | `frontend/package.json` lists `@copilotkit/react-core`, `react-ui` and `runtime` (^1.56.3), and the style guide names CopilotKit v2 as the chat UI runtime "wrapped behind `UIRuntime` port" (`STYLE_GUIDE_FRONTEND.md:160`). But no production file imports it: the only `from "@copilotkit/…"` text is a fixture inside two architecture tests, the provider isn't mounted in `app/layout.tsx`, and `copilotkit_ui_runtime.ts` is a headless class that names the package only in comments |
| There is a working frontend to learn from | **Verified** | The chat is the project's own code on its own ring: a run-client port (`lib/ports/agent_runtime_client.ts`: `streamRun` gives a stream of events, plus `cancel`), an SSE client over `fetch`, a pure reducer that folds events into the view, and its own components, an approval card among them. Those seven files are about 1,350 lines |
| It can be lifted into LDATm | **Partly** | It is a Next.js 15 and React 19 product with sign-in, a database, and phone and desktop shells, about 200,000 lines with its seed data. The ring is reusable; the product isn't |

So `agenticframework` doesn't show CopilotKit working. It shows something more useful for LDATm: a frontend where the UI kit is an adapter that was never needed.

**What CopilotKit is today [web, 2026-12-19; its docs mix two versions, so check the installed one]:**

- A React library with a server part, the runtime. It talks to agents over AG-UI, and it has a documentation track for LangGraph in TypeScript.
- **Pauses:** a hook renders your own component when the graph interrupts, and the person's answer resumes the graph. The hook is `useLangGraphInterrupt` in version 1, which the docs mark as deprecated, and `useInterrupt` in version 2. One of its own pages says the TypeScript LangGraph track doesn't support interrupts, and others document it. **[needs-probe]**
- **State:** a hook (`useAgent`) reads the graph's state as it changes.
- **Headless mode:** you can use the hooks with none of its chat components.
- **Telemetry:** the runtime sends anonymous telemetry unless `COPILOTKIT_TELEMETRY_DISABLED=true` or its code flag is set.

**How the pipeline would work with it:**

| Step | What happens |
|---|---|
| 1. The page | A React page mounts CopilotKit's provider and points it at the local server |
| 2. The server | The local server (TypeScript) hosts CopilotKit's runtime and registers the LangGraph runner as an agent |
| 3. Start | The page starts a run; the thread id is the run id |
| 4. Stage strip | The graph's state (stage, status) streams to the page, and a state hook draws the strip |
| 5. Human steps | A node calls `interrupt()`. The interrupt hook draws LDATm's own card: the intake approval, an ask with the screen and its markers, the review. The answer resumes the graph |
| 6. Model turns | **Not covered.** CopilotKit shows the messages and tool calls of a LangChain model inside the graph. LDATm's author loop is its own code behind `AuthorLoop`, so its turns reach the page only through LDATm's own events (first brainstorm §10.8) |
| 7. Device pane | LDATm's own React component, fed by those events, with screens fetched by reference |

**Where it fits and where it doesn't:**

| Question | Reading |
|---|---|
| Chat | CopilotKit is built around a chat with an assistant. LDATm has no chat: the person picks a test, watches a phone, and answers a form. So only headless mode applies, and what is left of CopilotKit is the AG-UI connection, the interrupt hook and the state hook |
| The human-step rules | They hold only if the resumed node still sends the answer through the helper's check (ADR 0024), and nothing but a person's click can resolve an interrupt. No model sits in CopilotKit's runtime in this design **[to verify: that the runtime runs with no model of its own]** |
| Data | Telemetry has to be switched off, with a test, as for LangSmith (first brainstorm §10.9). Nothing here needs CopilotKit's cloud |
| Weight | Today's viewer is one HTML file with no build step and a 760-line Python server. This adds React, a bundler, CopilotKit's three packages and the AG-UI packages they bring |
| An earlier choice | On 2026-12-14 the owner chose to grow `/ldatm-view`, server-rendered. This would replace that choice, which is the owner's to change |
| Version churn | The docs already show hooks renamed between versions |

**Form factors (the owner, 2026-12-19).** The console should suit a desktop, an iPad and a phone. Two things hide in that. A layout that adapts is styling and comes with any of the options below, so it is designed in from the start. Opening the console from another device is a security change, and the owner has parked it in the backlog (first brainstorm §11.1, the waits table).

**The owner's rule for the frontend, 2026-12-19: "any solution we are pulling in, it is port and adapter", so it can adapt to later requirements.** Applied here:

| Port (ours) | What it promises the console's components | Adapter now | Adapters it leaves room for |
|---|---|---|---|
| Run client | Stream a run's events, send a command, resolve a pause | A small client of our own over the local server's stream | A UI kit's connection (CopilotKit or another), an AG-UI client |
| View kit | Nothing: the components are ours and take plain data | Our own components | A kit's chat panel, for a free-form intake chat, beside ours |
| Access | Who may open the console and from where | This Mac only: the token and the Host check | A sign-in and encryption, on the day other devices come out of the backlog |

Two habits make the rule real, as in `agenticframework`'s frontend: a library's types never appear in the components or in the event schema, and an import rule keeps each library inside its adapter folder, checked by a test.

**Three ways to build the console, with what each gets and costs:**

| | F1: grow today's viewer | F2: a React page on our own ring | F3: CopilotKit, headless |
|---|---|---|---|
| What it is | Plain HTML, plus a pushed stream, a stage strip and commands | `agenticframework`'s pattern: a run-client port, an SSE client, a reducer, our components | F2's components, with CopilotKit's hooks for the connection, pauses and state |
| We get | The stage strip soonest; no build step, no new dependency | Typed events shared with the runner; components that scale to a real console; code to copy, since the ring is TypeScript | The pause-and-resume wiring and state sync written by someone else; a standard protocol |
| We pay | Hand-written DOM code that gets harder as the page grows | React and a bundler; an ADR | All of F2's cost, plus CopilotKit's packages, its telemetry switch, its version churn, and an unproven fit for TypeScript interrupts |

**Proposed.** Keep the first brainstorm's T6-a: the event schema stays mappable to AG-UI, which costs nothing and keeps every door open. When a React console is wanted, build F2 and put the UI kit behind a port, as `agenticframework`'s own style guide prescribes. CopilotKit is then one adapter to plug in, on the day a probe shows its interrupt hook works with the TypeScript runner. This is the owner's ports-and-adapters rule applied to the frontend.

**The probe that would settle it:** a toy two-node LangGraph graph in TypeScript that interrupts once, behind CopilotKit's runtime, with one headless page that draws a card and resumes it. It answers three questions: does the interrupt hook work for TypeScript, does the runtime run with no model, and is telemetry off when the flag is set.

### 11.11 Libraries comparable to CopilotKit, judged for this console

The owner, 2026-12-19, asked for research on other libraries like CopilotKit, with these criteria in the owner's order: intuitive streaming first; lean; open source and free where possible, paid only where it earns it; desktop, iPad and phone; and everything behind a port. A research agent did the survey from public docs and registries **[agent report, 2026-12-19]**. I checked its version and licence figures against the npm registry and they match **[verified]**. Its other claims are carried here as reported.

**The survey, shortened:**

| Option | Streaming | What it needs | Pauses with our own form | Licence and cost | Behind a port? |
|---|---|---|---|---|---|
| **A client of our own** over server-sent events, in the page we have | Everything we emit, raw. Rendering, reconnect and resume are ours to write | No library, no build step | Yes, any form | Free | Clean: we own both ends |
| **`@langchain/react` `useStream`** (2.1.1, MIT) | The best fit for LangGraph: tokens, tool calls, state, interrupts, custom events, and a stop that cancels. It reconnects and rejoins a run only through LangChain's Agent Server | React and a bundler, and that server beside ours | Yes | Free hook. A self-hosted production Agent Server needs a licence key; hosted is paid per seat | Partial: its hook and message types reach the components |
| **`@ag-ui/client`** (1.0.5, MIT) | Typed events for text, thinking, tool calls, state, steps and custom. No reconnect documented | Framework-free, nine packages, a bundler. Its LangGraph adapter expects a LangGraph server | In the protocol; off by default in the adapter | Free | Clean: one class |
| **assistant-ui** (0.15.43, MIT) | The best chat feel: streaming markdown, auto-scroll, cancel, thinking and tool views | React, a bundler | Yes, the first interrupt only | Free. Its paid cloud stores chat history off the machine | Partial; clean with its external-store mode |
| **AI SDK UI `useChat`** (Apache-2.0) | Text, thinking, tool input and output, steps, data parts. Resume needs Redis | React, a bundler | Not documented for `interrupt()`; a bug report exists | Free | Partial |
| **Deep Chat** (2.5.1, MIT) | Text and markdown. Enough for a short chat | One web component, no framework | Not its job: it is a chat box | Free | Clean: one handler function |

Dropped by the survey: NLUX (no release since 2024), two LangChain and LlamaIndex chat starters (archived in November 2026), OpenAI's ChatKit (loads from the vendor's servers and needs a key), and the kits where the model generates the UI, since LDATm's forms are fixed. No paid option earned its cost for a tool on one Mac, and the hosted ones move data off it.

**Reading, for this pipeline.**

- **The libraries' best streaming is built for something LDATm doesn't have.** Their token-by-token rendering assumes a LangChain chat model inside the graph, and their reconnect and rejoin assume LangChain's Agent Server. LDATm's author loop is its own code, and the console's stream is the run's event file (first brainstorm §10.8).
- **The event file already gives the hard part.** Rows have an order number, so resuming after a dropped connection and opening the page in the middle of a run are both "send the rows after number N". The viewer already does this with `changes?since=`, and the probe showed the Claude app's browser reconnecting and resuming by itself (H10).
- **So the page streams from the event file through the local server, not from the graph.** That keeps the run folder as the one record. One claim in the survey, that LangGraph can encode its own stream as server-sent events from a plain handler, I could not confirm in a search, and this design doesn't depend on it.

**Proposed, by the owner's criteria:**

| Need | Pick | Why | What we write | Swap cost |
|---|---|---|---|---|
| The stage strip, the pause forms, the timeline, the phone panel | A client of our own, behind the run-client port | Leanest and free; it streams exactly our events; clean behind a port | About 200 to 300 lines for the client, plus about 130 for reconnect, heartbeat and pending pauses **[the agent's estimates]** | None in the page; one mapper on the server |
| The event vocabulary | AG-UI's event names, as types only (`@ag-ui/core` has no runtime dependencies) | An open vocabulary, so a kit can be plugged in later | One mapping file | One mapping file |
| A free-form intake chat, later | Deep Chat, behind the view-kit port | One file, no build step, MIT | One handler function | That function |
| If React is adopted later | assistant-ui in its external-store mode, for chat only | The best chat feel, with our state staying ours | One adapter | One adapter and its component tree |

**What "intuitive streaming" then means we build:** a clear line saying what is running now (the viewer has one), scrolling that follows the run and yields when the person scrolls up (the viewer's redraw already does this), a stop button that cancels the run (new: it needs the command endpoint), and a heartbeat on the stream.

**Still open:**

- **Whole turns or word by word.** Today the viewer shows a model turn when it is complete. Showing the model's text as it is written means the loop adapter emits partial-text events. It is a choice of feel against event volume, for the owner.
- **Phones.** The survey found reports that iOS drops a server-sent stream about 20 seconds after the page goes to the background. That matters on the day other devices leave the backlog, and the heartbeat is the first defence.

### 11.12 Build the console ourselves, or lean on a library: the trade-off

The owner, 2026-12-19: weigh building the frontend ourselves against using one of the lightweight open-source libraries, or another solution.

**The choice is made layer by layer.** A console has four layers, and the answer differs for each:

| Layer | What it does | Does a library fit? |
|---|---|---|
| Stream and commands | Gets events to the page, reconnects, sends start, answer and stop | No. The stream is our own event file, and the survey found no library that serves it better than a small client (§11.11) |
| Drawing | Turns events into what is on screen, and keeps the person's place when it updates | **Yes, a small one.** This is where hand-written code hurts most |
| Chat | A free-form conversation, wanted only for a later intake chat | Yes: one web component (Deep Chat) |
| Look and layout | Forms, spacing, narrow and touch screens | Mostly our own CSS |

**Evidence from the page we have [verified 2026-12-19].** The viewer is one 444-line page. It builds every element through its own helper, 74 times, and it has a `redraw` routine that puts the selection, the scroll position and the open panel back by hand after each update (`viewer.src.html:409`). That routine is the price of drawing by hand, and it grows with every panel that holds state: the pause forms and the phone panel would each add to it.

**Three whole options:**

| | A. All by hand | B. Our own console, small parts where they pay | C. A React kit as the foundation |
|---|---|---|---|
| What it is | Grow the viewer in plain HTML and script | Our ports and our components; one small no-build library for drawing; Deep Chat if a chat is wanted | assistant-ui, LangChain's hook or CopilotKit, with React and a bundler |
| Streaming | Ours, exactly our events | Ours, exactly our events | Polished for chat; our events still need our own wiring |
| Lean | No dependency, no build | One or two local files, no build | React, a bundler, and from two to ten or more packages |
| Cost | Free | Free | Free; the paid parts move data off the Mac |
| Time to a stage strip | Shortest | Short | Longest: a new stack first |
| As the console grows | The hand-written update code becomes the main cost | Stays flat: the library does the updating | Stays flat |
| Polish we own | All of it: touch, keyboard, screen readers, browser quirks | The same, less the update code | Much less, for the chat parts only |
| Risk from outside | None | Small: tiny, stable libraries | Real: in the survey three projects were archived or stale within a year, and three live ones had breaking renames |
| Sensitive screens | No outside code in the page | One or two audited files, served from this Mac | Many packages in the page; telemetry flags to switch off |
| Behind a port | Yes | Yes | Partial: the kits want to own state |
| Moving off it later | Nothing to move off | Rewrite the drawing of each component | Rewrite the components and their state |

**The small drawing libraries [npm registry, 2026-12-19; that each runs with no build step is my understanding, to confirm when one is chosen]:** Preact (11.3.0, MIT, no dependencies) with `htm` (3.1.1, Apache-2.0, no dependencies, unchanged since 2022); Lit (3.3.3, BSD-3-Clause); Alpine (3.17.6, MIT). For scale, React's browser package alone is about 7.9 MB unpacked, before a bundler.

**Proposed: B, in steps, each with its trigger.**

| Step | What | Trigger |
|---|---|---|
| 1 | Grow the viewer by hand: the stage strip, the pushed stream, the heartbeat | Now possible; no new dependency |
| 2 | Bring in one small drawing library, as a local file with a pinned version and hash | The pause forms or the phone panel move into the console, which is when the hand-written update code would otherwise double |
| 3 | Add Deep Chat behind the view-kit port | The owner wants a free-form intake chat |
| 4 | Reconsider a React kit | The console becomes a product for several people, with sign-in and many screens |

**What building it ourselves leaves us owning, and how to keep that small:**

- **Tests.** The events fold into the view through one pure function, so most of the console is tested in Node with no browser, as `agenticframework` does (`run_view_reducer`).
- **Touch and narrow screens.** Larger hit targets, one-column forms, and markers placed by percentage over the screenshot.
- **Outside code.** Any library is a local file, never loaded from a network address, because the pages hold screens and are served to this Mac only.

**What would change this reading:** a library that streamed our own events with reconnect and no server of its own, or a decision to make the console a hosted, multi-user product.

### 11.13 Showing the live simulator in the console

The owner, 2026-12-19: is there a library that can wrap the live simulator into the console's layout?

**No library is needed for a view-only panel: Appium already serves the live screen [verified 2026-12-19].** WebDriverAgent, the part of Appium that runs inside the simulator, broadcasts the screen as a stream of JPEG pictures on port 9100 whenever it runs. Probed with one simulator booted and no screen content kept or shown to a model:

| Check | Result |
|---|---|
| The stream exists | `Server: WDA MJPEG Server`, about 6.7 pictures a second, about 780 kB a second at the default settings |
| A page can show it | Opened in the Claude app's browser, it rendered as an image, 1178 by 2556 pixels, and kept updating. An `<img>` tag is all a page needs |
| Defaults in the installed WebDriverAgent (16.12.8) | Port 9100, 10 pictures a second, quality 25, full size. All can be turned down |
| The installed driver (12.12.4) | Has the `mjpegServerPort` capability, for when two sessions need two ports |

**The options:**

| Option | What it gives | What it needs | Licence | Fit |
|---|---|---|---|---|
| **A. Appium's own stream** | A live view of the screen. No touch from the page | Nothing new | Already installed | Best for now. It lives only while a session is open, and that is when there is something to watch |
| **B. `serve-sim`** (0.1.50; also published as `@expo/serve-sim`) | A live view plus touch, keys and buttons from the browser, and its own page | Node 20 or later, an Apple Silicon Mac, a Swift helper. iOS simulators only | Apache-2.0 | For the day a person should drive the phone from the console. Its README doesn't say whether it runs beside Appium, or how to embed it in another page **[needs-probe]**. It has a `--tunnel` option that shares the simulator over the internet, which must never be used here |
| **C. Android: `android-emulator-webrtc`** (2.0.1) | A React component showing a live emulator | The emulator's gRPC endpoint and an Envoy proxy | Apache-2.0 | A fuller live emulator, if one is ever wanted. For a view-only panel Appium's Android driver has the same kind of stream as A (§11.14) |
| **D. Self-hosted dashboards** (`tapflow`, `simpod`, `ios-bridge`, `SimStream`) | A whole web app around the simulator | Their own agents and servers | Not checked | Found in a search only, not read. More than a panel needs |
| **E. Cloud device services** | A hosted simulator in an iframe | Uploading the app to a vendor | Paid | Ruled out: the app and its screens would leave the Mac |

**Proposed: A, view-only, behind a port.**

- **The panel has two modes.** "What the agent saw" is the screenshot with the marked element, from the run's events; it is the record, and it exists today. "Live" is the stream. The record stays the screenshots: the live stream is not saved.
- **View-only is right during a run.** A person's tap in the middle of an authoring or replay run would change the screen under the agent and spoil the result. The Simulator window is still there for hands-on use between runs.
- **A device-view port.** It promises the console one thing: an address to show for a run's device, or none. The adapter now reads WebDriverAgent's stream; a later one can be `serve-sim` or an Android stream.
- **Through the local server.** The page gets the stream from the console's own server, so the token and the Host check cover it, and the page has one origin.
- **Turned down for the panel.** Fewer pictures a second and a smaller size cost less while a run goes. Whether the stream slows a run has not been measured **[needs-probe]**.

**Finding: the simulator's ports are open to the network [verified 2026-12-19].** WebDriverAgent listens on every network interface, not on this Mac only: both port 9100 (the screen) and port 8100 (control of the device) answered on the Mac's own network address, and the macOS firewall is off. I connected from this Mac, not from a second device, so "another device on the same network can watch and drive the simulator" is an inference. It is how Appium behaves with a simulator and is not new, and the subjects so far are open-source apps. It does conflict with the rule that screens stay on this Mac, so it should be closed before any gate-1 subject runs. Turning the macOS firewall on is the simple guard; I haven't checked whether WebDriverAgent can be told to listen on this Mac only. The choice is the owner's.

**An option found while writing this brainstorm: the resolve studio's mirror [verified 2026-12-19].** One page in the repository already shows the device and takes touch. The resolve studio fetches a fresh screenshot through the Appium session (`resolve_studio.py:389`), shows it in the page (`:470`), and turns a click on the picture into a tap on the device (`:417`).

| | Appium's stream (option A) | Fresh screenshots, as the resolve studio does |
|---|---|---|
| Motion | About 7 pictures a second, measured | One picture per request; slower **[estimate]** |
| Platforms | iOS verified; Android unverified | The WebDriver screenshot call, which Appium's drivers for both platforms answer **[docs]**; untried on Android here |
| Ports | The stream's own port, which answers on the network today | Only the Appium server, which listens on this Mac only **[probed 2026-12-19]** |
| Cost to a run | A separate stream; whether it slows a run is unprobed | Each picture is a call on the session the run is using **[needs-probe]** |
| Touch | None | The studio's tap. Safe only while a run is paused or in the resolve stage, or a person's tap would cross the agent's |

It fits the device-view port as a second adapter, and as the fallback where a platform has no stream (G6). It doesn't close the open-ports finding: those ports are open whether or not the console uses the stream.

### 11.14 Both platforms: iOS simulators and Android emulators

**The owner's rule, 2026-12-19: Android starts in the near future, so "any system which we are designing now has to support both iOS and Android simulator emulators."**

**Where the pipeline stands today [verified 2026-12-19]:**

| Part | Today |
|---|---|
| The decision | ADR 0020 already keeps Appium, with XCUITest on iOS and UiAutomator2 on Android, behind a narrow device-driver port. It is still "Proposed" |
| The toolchain on this Mac | Only the XCUITest driver is installed. There is no Android SDK, `adb` or emulator |
| Intake | Knows Android and stops there: "Phase 1 has no UiAutomator2 session" (`intake_form.py:1510-1512`) |
| The helpers | iOS words run through them: 82 lines in `author_observe_act.py`, 70 in `author_stamp.py`, 30 in `ladder_index.py`, 14 in `replay_runtime.py`. This is where Android's real work is |
| The app, the stage runner, the console | Almost nothing tied to a platform: three lines in the TypeScript app |

**So the design in this brainstorm is close to platform-neutral already. Five rules keep it that way:**

1. **Platform lives behind the device ports only.** The stage runner, the author loop's port, the event file and the console never branch on iOS or Android. A test fails if they do, the same way the first brainstorm's import rule (its fitness function F1) does for a vendor's SDK.
2. **The run says its platform once.** The run's first event names the platform, the device and the OS version; rows after it don't repeat them.
3. **One device-view port, one adapter per platform.** It gives the console an address to show, or none. The panel is the same picture on both platforms.
4. **Nothing in the panel assumes a phone's shape.** Markers are placed by percentage, and the frame takes its proportions from the picture.
5. **Results stay apart.** A result is grouped by platform as it is by agent and model, and never pooled across them.

**The live screen on Android:**

| Option | What it gives | Standing |
|---|---|---|
| **Appium's UiAutomator2 stream** | The same kind of picture stream as on iOS, on a port of the Mac that `adb` forwards to the emulator. The frame rate is a setting, 10 a second by default. It seems to be switched on by a capability, not always on as on iOS | **[search summary of the driver's docs; the page itself would not load, and nothing is installed to probe]** |
| `ws-scrcpy` (MIT) | A view plus touch and keys in the browser, as video over a WebSocket | Its README calls it a prototype and warns of no encryption, no sign-in, and listening on every network interface. A whole web app, not a part |
| `android-emulator-webrtc` (Apache-2.0, 2.0.1) | React components for a live emulator | Needs the emulator's gRPC endpoint and a proxy. A search summary says Google's set-up for it is Linux only **[not read]** |

**Proposed:** the device-view port from §11.13, with Appium's stream as the adapter on both platforms. One mechanism then covers both, the local server passes it to the page, and the page doesn't know which platform it is showing.

**What Android needs that this brainstorm doesn't cover.** Android support in the helpers is its own track, outside the console and the stage runner: an Android toolchain on this Mac (the SDK, an emulator image and the UiAutomator2 driver, which are downloads the owner approves), ADR 0020's version pin, and the helpers' iOS-only parts.

**Needs a probe, once an emulator is installed:** that the Android stream shows in the page as the iOS one does; whether it is on by default; and which network address it listens on. A forward made by `adb` normally listens on this Mac only, which would be safer than iOS's open ports, but that is my understanding and is unchecked.

### 11.15 A throwaway prototype of the console

The owner, 2026-12-19: build throwaway code to see the experience, with the live simulator and the exchange between the person and the pipeline on one page.

**Where it is.** `tooling/ldatm-app/prototype/console/`: one page (`console.html`, no library, no build step) and one small local server (`console_prototype.py`, Python's standard library only). It starts from the preview entry `ldatm-console-prototype` in `.claude/launch.json`. None of it is committed, and the folder and the entry are deleted when the look is settled.

**What it shows.** A scripted run of a made-up app plays through the five stages. Nothing real is called: no model, no pipeline, no device.

| On the page | What it stands for |
|---|---|
| The stage strip and the "running now" line | The stage runner's events (first brainstorm §10.8) |
| The device panel, with Live and "What the agent saw" | The device-view port (§11.13). Live is the real stream from an open Appium session, passed through the page's own server |
| The timeline: model turns, device steps, pauses, the person's answers | One run events file, read as a conversation |
| "Needs you": approve the intake, answer a question, review the result | One pause for every human step (first brainstorm §10.7). The run really waits, for as long as it takes |
| The iOS and Android switch | One panel for both platforms (§11.14). Android shows "not connected" |
| The "word by word" switch | The open question in §11.11, to be judged by eye |

**Checked in the Claude app's browser [verified 2026-12-19]:**

- The whole run plays to a PASS through all three human steps, with no error in the page's console.
- A free-text answer is read by code, and an answer it can't read is asked again.
- Reloading the page in the middle of a run rebuilds the same state from the events (40 of 40).
- A stream picked up again gets only the rows after the last one it saw.
- The live simulator shows in the panel at its own shape, 1178 by 2556.
- At 1024 pixels wide the form sits above the timeline; at 375 it is one column with the form first.
- The server refuses a foreign Host name, a command without the page's header, and a second answer to the same step.

**What it is not.** It has no tests and no spec. Its events are close to §11.8's but were written for the demo. The app's screens are drawn boxes, where the real console shows the saved screenshot. The scripted run doesn't drive the simulator, so the Live panel and the timeline are not in step.

### 11.16 The rest of the session, and where it is recorded

The session was about more than the frontend. These topics stay in the first brainstorm. The table says what each means for the console.

| Topic the owner raised | Outcome | What it means for the console | First brainstorm |
|---|---|---|---|
| A LangGraph orchestrator over the stages, and a model-neutral Author | The Author goes behind a port; LangGraph is the stage runner **[owner]** | The console is one more driving adapter. It calls use cases and never a vendor's SDK | Its §1 to §9 |
| The `arch-*` worksheets and the `sdp-*` resilience cards: "take what is applicable" | Taken where they apply to the current scope | A command is safe to repeat; one device at a time; one deadline over a run | Its §3 and §4 |
| What to reuse from `agenticframework` | Patterns, not code | The SSE transport's design and the frontend port (§11.2, §11.10) | Its §4.4, §4.5 and §10.1 to §10.3 |
| Fit for a mobile-testing pipeline | The device side stays behind Appium and the helpers | A device-first console (§11.2) | Its §10.4 |
| Tracing: the black box, the phase logger, the governance triangle | One local event file; no platform now **[owner]** | The console reads local files and sends nothing out (§11.8). The run card and the stage rows give the console its header and its stage strip | Its §10.5 and §10.17 |
| LangGraph or plain code as the stage runner | LangGraph **[owner]** | The stage strip follows the graph's nodes, and start and stop end at the runner. LangGraph's Studio is a developer's view of the graph and doesn't show the phone, so it isn't the console **[not checked this session]** | Its §10.6 |
| Checkpointers and interrupts for the human steps | One kind of pause for every human step | §11.7 | Its §10.7 |
| End-to-end capture: the stages outside, the model's turns inside | One event file per run, written at two levels | §11.8 | Its §10.8 |
| The runner's language; why teams move to TypeScript; whether Rust is a trend | TypeScript **[owner]**; Rust is not a fit now | Event types can be shared between the runner and the page. Where the console's server lives is G8 | Its §10.9 |
| The checkpointer | Files in the run folder, behind a port **[owner]** | The checkpoint holds pointers only. The console never reads it; the run folder is the record | Its §10.10 |
| The stop on the account's usage limit | Do regardless | The console shows the named reason | Its D0 |

## Sources

- The first brainstorm and its sources: [model-neutral orchestrator brainstorm](mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md).
- This repository, read today: `tooling/ldatm-skills-bundle/_ldatm/intake_form.py`, `author_forms.py`, `resolve_studio.py`, `report_build.py`; `tooling/ldatm-app/viewer/build_viewer.py`, `viewer.src.html`; `tooling/ldatm-app/src/runner.ts`, `helper-trace.ts`; `.claude/launch.json`; `.claude/skills/ldatm-intake/SKILL.md`, `ldatm-lifecycle/SKILL.md`; ADR 0008.
- The run folders in the subjects workspace: pause and resume times only.
- The prototype's checks in the Claude app's browser, 2026-12-19.
- Web sources for §11.10 to §11.14:
  - CopilotKit: LangGraph TypeScript human-in-the-loop <https://docs.copilotkit.ai/langgraph-typescript/human-in-the-loop>, the interrupt hook <https://docs.copilotkit.ai/reference/v1/hooks/useLangGraphInterrupt>, telemetry <https://docs.copilotkit.ai/telemetry>, the project <https://github.com/CopilotKit/CopilotKit> (read 2026-12-19 through a web search)
  - Libraries comparable to CopilotKit (research agent's survey, 2026-12-19): <https://docs.langchain.com/oss/javascript/langgraph/streaming>, <https://docs.langchain.com/oss/javascript/migrate/react-v2>, <https://docs.ag-ui.com/concepts/events>, <https://www.assistant-ui.com/docs/runtimes/langgraph/interrupts>, <https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol>, <https://deepchat.dev/docs/connect>; versions and licences from the npm registry
  - Showing a live simulator (2026-12-19): <https://appium.github.io/appium-xcuitest-driver/10.28/guides/mjpeg>, <https://github.com/EvanBacon/serve-sim>, <https://www.npmjs.com/package/android-emulator-webrtc>, <https://raw.githubusercontent.com/appium/appium-uiautomator2-driver/HEAD/docs/mjpeg.md>; local probes of ports 9100 and 8100 and the installed driver's source
  - Android live screen (2026-12-19): <https://github.com/NetrisTV/ws-scrcpy>, <https://discuss.appium.io/t/does-appium-uiautomator2-mjpeg-server-always-start-on-port-7810/33317>, <https://raw.githubusercontent.com/appium/appium-uiautomator2-driver/master/README.md>, <https://source.android.com/docs/devices/cuttlefish/webrtc>
