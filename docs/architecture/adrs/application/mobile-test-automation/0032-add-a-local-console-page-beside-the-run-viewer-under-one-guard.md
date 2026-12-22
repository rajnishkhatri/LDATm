---
type: architecture
title: ADR 0032 — Add a local console page beside the run viewer, under one guard, with the run folder still the record
description: 'Accepted 2026-12-20, by the owner. The owner accepted the first draft ("Accept ADR 0032"); the documents it rests on were revised, and the owner confirmed the revisions the same day ("Confirm all"). Built for its first two steps now. One local page where a person watches an LDATm run and answers it, with a server of its own beside the run viewer. It is LDATm MVP tooling on open-source subjects and sits outside ADR 0008, which keeps the review queue as the only Phase 1 web UI of the product. Its access rule: this Mac only, one guard before every route, a session token on commands, a content policy that loads nothing from off this Mac, one person, no sign-in. The console keeps no record of its own; an answer is written only by the form helper that owns the check; a run starts only through the stage runner''s command seam. No package and no build step. It amends ADR 0021 on its hold, for steps C0 and C1.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, console, frontend, hitl, local-first, fitness-functions]
---

# ADR 0032. Add a local console page beside the run viewer, under one guard, with the run folder still the record

## Status

**Accepted — 2026-12-20, by the owner.** Agent-drafted for [the console's spec](../../../../sdd/specs/ldatm-console.spec.md) and filed Proposed the same day.

**How it was accepted.** Asked whether they accept this ADR (item S4 of [the approval sheet](../../../../sdd/plans/ldatm-console.approval-sheet.md)), the owner answered "Accept ADR 0032". That answer was to the first draft (commit `570e742`). This text differs from it in the Status section and the Notes only: no rule of the Decision changed. The documents it rests on were revised, so the revisions went back to the owner once. Asked "Do you confirm the rest of the console's revisions: R1 to R10, the seven new defaults N1 to N7, and points P3 (rows 8 to 14 of the access rule are approved but not in force until their step is built) and P4 (the retry page's Host check goes with wave 10)?", the owner answered "Confirm all".

**The owner's answers the rules rest on,** each of 2026-12-20, in the owner's words:

- Rule 1, outside ADR 0008: "Add the scope note" (A2).
- Rule 2 and the access rule: "Approve the rule" (S5). The device's ports beside it: "I'll turn the firewall on" (G0-1) and "Accept" (G0-2).
- Rule 4: "Accept, with C2" (A3, A4) and "Accept, with C3" (A5, A6).
- Rule 8: "Confirm all", to the revisions in which the console passes no engine name.
- Rule 9: "Confirm: none" (L1).
- Rule 12, which steps are built: "C0 and C1 now (Recommended)" (H1), and "Keep it in wave 1" for the one helper change in C0 (P1).
- The hold of ADR 0021: "Add the note" (A1), in the wording "Name C0 and C1 (Recommended)" (P2).
- Model text on the page: "Whole turns (Recommended)" (W1) and "Not in this unit (Recommended)" (W2).

- **Built for two steps now.** By the owner's answer H1 ("C0 and C1 now"), rule 12's first two steps are approved for building. The other three wait: answers and the forms for the owner's decision after a live run, start and stop for the stage runner's build.

- It carries the owner's gate picks of 2026-12-20 on [the console brainstorm](../../../../research/mobile-test-automation-ldatm-console-frontend-brainstorm.md): G0-b then a, G1-a, G2-a, G3-c then a, G5-a, G6-a with b, G7-a, G8-b. G9, whether to build now, was not picked there; the owner answered it on the approval sheet (H1). G4-a, word by word, is not met by this decision; the Notes say why. On the approval sheet the owner then chose whole turns (W1) and left true word-by-word text out of this unit (W2).
- **It amends [ADR 0021](0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md) on one point:** the hold ("before any further LDATm app work (UI, batch runner)") is lifted for steps C0 and C1 of the console. Steps C2 to C4 stay under the hold until the owner says so. ADR 0021 carries the dated note of 2026-12-20, in the wording the owner chose ([the approval sheet](../../../../sdd/plans/ldatm-console.approval-sheet.md), items A1 and P2).
- **It sits beside [ADR 0008](0008-review-ui-clis-auditor-export-no-bff.md) and does not change it.** ADR 0008 keeps the review queue as the only Phase 1 web UI of the product. The console is local LDATm MVP tooling on open-source subjects, as ADR 0021 placed the Author app outside ADR 0001's scope. ADR 0008 carries the dated scope note of 2026-12-20 (the approval sheet, item A2: "Add the scope note").
- It builds on [ADR 0027](0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md) (the run folder is the record), [ADR 0022](0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) and [ADR 0024](0024-let-the-runs-agent-read-a-free-text-answer-and-bind-it-through-code-checks.md) (a person's answer is bound by code checks), and, for its last step, on [ADR 0031](0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md), Accepted 2026-12-20. Its runner has two engines, and by rule 8 the console names neither.
- It names no provider and no model, and it is the same for iOS and Android.

## Context

A person meets an LDATm run on six local pages: the intake form, the ask form, the end review, the resolve studio, the "subject unreachable" choice and the run viewer. Each has a server and a guard of its own. No page shows the run as a whole, and a paused run waits in silence. Across 35 timed pauses the median wait for a person was 3.6 minutes and the longest 11.5 hours.

Six forces:

- **A page that can answer and start is a target.** An answer binds a test's intent, and a start spends money. A web page in another tab must not be able to do either.
- **The run folder is the record** (ADR 0027). A page must not become a second one.
- **A person's answer has one check.** ADR 0022 and ADR 0024 put it in the form helper. A second page must not grow a second check.
- **What a run prints is untrusted.** Model text, screen text and test prose reach the page that holds the answer button.
- **No agent or model is pinned,** and a run made by the skill path must be served as well as one made by the app.
- **Both platforms.** Android starts soon, and nothing Android is installed to test against.

**The alternatives.**

| | Option | For | Against |
|---|---|---|---|
| a | Keep the six pages | Nothing to build | No view of a run; silent waits; six guards, three of them without a Host check |
| b | Grow the run viewer into the console | One page fewer; its readers are there | The viewer takes no command, and its tests hold that. Commands need a guard it doesn't have |
| c | **A console with its own server beside the viewer, reusing the viewer's readers** | The viewer stays as it is; one guard from the first line; the forms' checks are a function call away | A second local server in the same folder family |
| d | The console inside the TypeScript app, with an agent-UI kit | One runtime with the runner; less hand-written page code | Packages and a build step before anything is shown; the forms' checks are Python; the kit's hooks are the kind of lock-in the owner's ports rule guards against |
| e | The old forms shown inside the console in frames | No form is written twice | The frames' pages need inline script, which the console's content policy forbids; three origins stay |

## Decision

**We add one local console page with its own server (option c), under these twelve rules.**

1. **One console, beside the viewer.** Its code is under `tooling/ldatm-app/console/`: a server on Python's standard library that imports the viewer's readers, and a page of plain modules. It is LDATm MVP tooling for open-source subjects and is not the product's review UI of ADR 0008.
2. **The access rule: this Mac, one person, one guard.** The server listens on `127.0.0.1` only. Every request passes one guard before any route: the Host name, the origin, and for a command a session token in a header and a JSON content type. There is no sign-in and no cross-origin access. Access from another device is out until encryption and a sign-in exist, and that would be a new decision.
3. **The run folder stays the record.** The console's own code writes nothing in a run folder and keeps no state on disk. What it shows is worked out from the run's files each time. It moves, renames and deletes no run folder.
4. **A person's answer is written only by the helper that owns its check.** The console's server calls one function of the form helper, and the helper's own page calls the same one. The first answer wins, whichever page sent it.
5. **Text from a run is untrusted.** The page shows it as text and can't set markup from it. The page loads every script, style and picture from the console's own server, and a content policy enforces that.
6. **The console never carries a secret's value.** It has no secret-value field. A person sets a secret on the intake form's own page.
7. **The device is watched, never touched.** The device panel is view only. A device-view port on the server decides what can be shown, with one adapter for each kind of device, and the page holds no platform's name.
8. **A run starts and stops only through the stage runner's command seam.** The console runs the app's own `run` commands with an argument list. It names no engine, reads no checkpoint, and starts nothing until that step is built.
9. **No package and no build step.** Adding a library to the page is a dated note on this ADR with the exact name and version.
10. **Any run is served.** A run made by the skill path is listed, drawn and answered like one the app made. The console picks no agent, loop or model.
11. **The older pages stay.** The run viewer stays the place to read a finished run. Each form helper keeps its own page for the skill path. The resolve studio stays apart, because it takes taps.
12. **Five steps, each useful alone:** the guard; the read-only console; answering an ask and a review; the forms moving in one at a time; start and stop.

## Consequences

**Good**

- A person sees where a run is, what it is doing and what it wants, on one page, and hears when it waits.
- Every new page is behind one guard that is tested by refusal. The three form helpers that lack a Host check are not made worse, and each form that moves in leaves one unguarded page fewer in everyday use.
- The check on a person's answer stays in one place.
- Nothing is installed, and the page works before the stage runner exists.
- A new kind of device, a new kind of wait or a new runner is one adapter.

**Bad**

- A second local server sits beside the viewer's, and a person has two pages for runs: the console for a run in progress, the viewer for a finished one.
- The page is written by hand. More forms mean more hand-written update code, held down by one rule: a form is drawn once and the stream never redraws it.
- Two form helpers change so that the console can share their checks. Each change starts an eval version.
- The guard doesn't stop a program running as the same person on this Mac. Such a program can already read the run folder.
- The device's screen port still answers on the network unless the macOS firewall is on. The console can say so and can't close it.

**Unproven**

- The Android panel. Its adapters are designed and not built.
- The page in Cursor's own browser.
- That a sound or a notification shortens the wait.
- That watching the live stream doesn't slow a run.
- Every part of the console on a live run. The build shows it on hand-written run folders.

## Compliance

Fitness functions, each a test with a bad example, all with no key, no device and no browser a person drives. They are specified in [the spec's §10](../../../../sdd/specs/ldatm-console.spec.md) and placed in waves by [the plan's §7](../../../../sdd/plans/ldatm-console.plan.md). None exists yet.

| Id | Rule it holds | Check |
|---|---|---|
| FF-32.1 | 2 | Every route answers 403 to a foreign Host name; the console's code opens one listening socket, on `127.0.0.1` |
| FF-32.2 | 2 | One test for each refusal of the guard; a refused command changes no file |
| FF-32.3 | 2, 5 | Every reply carries the content policy and the other headers; none carries a cross-origin header |
| FF-32.4 | 3 | After every route has been called, the run folder's names, sizes, hashes and change times are what they were |
| FF-32.5 | 3, 4 | The console's code holds no write under the runs root; the helpers' accept functions are the only writers |
| FF-32.6 | 5, 6, 9 | No static file names an outside address; no inline script or style; no password box |
| FF-32.7 | 5 | Markup in run text comes out as text; no page code sets HTML |
| FF-32.8 | 7, 8, 10 | No platform word, engine word, provider or model name in the console's files |
| FF-32.9 | 3, 10 | The rows of each fixture folder equal a golden file, for an app run, a skill-path run, an iOS and an Android folder |
| FF-32.10 | 3 | Folding rows in any order, and twice, gives one view |
| FF-32.11 to FF-32.13 | — | The look's contrast, its tokens and the page's structure. They hold the spec's accessibility criteria, not a rule of this ADR |
| FF-32.14 | 4 | Two answers to one form in either order: the first stands |
| FF-32.15 | 4 | The form the console draws holds every text the helper's own page shows |
| FF-32.16 | 3, 7 | The live pass-through writes nothing and closes its connection when the last viewer leaves |
| FF-32.17 | — | The console's numbers are in one place |
| FF-32.18 | 8 | One start for a repeated command; an argument list and no shell; the run outlives the server |

Rules 11 and 12 are held by the task list's gates: the viewer's and the helpers' own tests stay green at every wave.

**By review, not by test:** the look against the design's boards, by the owner. A library added to the page, by a note here. That the three form helpers don't check the Host name is ungoverned, and said so.

## Notes

Author: agent-drafted (sdd-spec plan pass, 2026-12-20).
Approved by / date: the owner / 2026-12-20 ("Accept ADR 0032" to the first draft; "Confirm all" after the documents it rests on were revised).
Superseded date: —
Last modified / by / what: 2026-12-20 / agent, at the owner's acceptance / status Accepted, with the owner's words and the answers the rules rest on; the dated notes added to ADR 0021 and ADR 0008 and named here. No rule, consequence or compliance row changed.
Prior modification: 2026-12-20 / agent, after the owner's sitting / the owner's answer to S4 and to H1 recorded in Status; ADR 0031's status; the owner's answers W1, W2 and G0-1 noted. No rule, consequence or compliance row changed. The status stayed Proposed (commit `6f81349`).
Prior modification: 2026-12-20 / agent / filed Proposed.

**Word by word.** The owner picked G4-a: the page shows the model's text as it is written. No Author loop gives partial text today, and none can without changing ADR 0028's trace sink and either ADR 0027's closed list of row types or a new unsaved carrier, with a clash against the rule that keeps typed text out of the events file. This ADR decides nothing about that. The spec's §3.2 holds the finding. The owner's answers: "Whole turns" (W1) and "Not in this unit" (W2).

**The device's ports.** The installed iOS driver has a setting that keeps the control port on this Mac (`appium:wdaBindingIP`) and none for the screen port. The spec's §3.1 holds the evidence. Turning the macOS firewall on is the owner's own action; the owner answered "I'll turn the firewall on" (G0-1) and accepted the capability change (G0-2).

**What would reopen this decision.** A second person or a second device needing the page (rule 2). The page's update code outgrowing the draw-once rule (rule 9). The skill path opening the console instead of each helper's own page (rule 11), which would let the helpers' own servers go.
