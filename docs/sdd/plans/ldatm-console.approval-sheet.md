---
type: plan
title: 'Approval sheet: unit C — the console'
description: >-
  All 51 items are answered and the revisions are confirmed, by the owner on
  2026-12-20; each answer is in the last column, in the owner's words. The
  last section lists every revision made after the sitting, with the three
  questions the owner then answered. The documents are marked accepted; the
  build is approved for C0 and C1 only. The sheet for the owner's sitting on unit C, the console,
  steps C0 to C4.
  51 items, each with an id, a recommendation and its trade-off: whether the
  console is built now, the five documents, the amendments by reference with
  the dated notes proposed for ADR 0021 and ADR 0008, what was found on the
  device's ports and on word-by-word text, the look by board and token, the
  library question, the eval version the form helpers' changes start, the
  owner's files with their exact proposed text, every clarify default taken,
  what depends on unit B, and what stays unproven.
tags: [sdd, plan, approval, mobile-test-automation, ldatm, console, frontend, hitl]
---

# Approval sheet: unit C — the console

**The owner answered all 51 items on 2026-12-20, each on screen.** The answers reached this thread from the driver session, quoted from its question dialogs; three were checked against that session's transcript word for word (C1, X2, G0-1).

**The owner then confirmed the revisions, the same day, by three answers on screen.** The owner accepted the spec, the plan, the task list and ADR 0032, and approved the access rule, as first drafted (commit `570e742`). The stage runner's accepted documents and four of the owner's own answers then changed this unit's text (commit `6f81349`), so the revisions went back to the owner once. The answers: "Keep it in wave 1" (P1), "Name C0 and C1 (Recommended)" (P2) and "Confirm all" (the rest). The last section, "Revisions after the sitting", holds the list, the three questions and the answers. These too reached this thread from the driver session, and each was checked against that session's transcript word for word.

**What is marked.** The spec is SPEC-OK, the plan PLAN-OK and the task list TASKS-OK. ADR 0032 is Accepted. The access rule is approved. ADR 0021 and ADR 0008 each carry a dated note, written out in section A. All of 2026-12-20, by the owner.

**What is approved for building.** Waves 1 to 6 (C0 and C1), as the owner's answer H1 set it. Waves 7 to 12 wait for the owner.

**What it doesn't start.** The build. By the order the owner accepted, the console is built after the stage runner.

**How to read the tables.** The first columns are the items as the owner saw them. They are not changed, so that each answer stands beside the text it answered. So an item may still say "Proposed", "not approved" or "the note proposed": that is how it stood when the owner was asked, and the last column says how it stands now. Where an answer or the stage runner's accepted text changed something an item says, the last column or the revisions list says so.

**In one paragraph.** The unit adds one local page where a person watches a run and answers it: a Python server on the standard library beside the run viewer, and a hand-written page with no package and no build step. It is built in five steps. C0 is one guard for every new page. C1 is the read-only console. C2 answers an ask and a review through the form helper's own check. C3 moves the whole review and the intake approval in. C4 starts and stops a run through the stage runner's commands. The build proves it on hand-written run folders only, with no key, no device and no browser a person drives.

**Two findings to read first.** The owner picked word-by-word model text (G4-a); no loop gives it, and none can without changing accepted documents (items W1, W2). The device's screen port has no listen-on-this-Mac-only setting; only the firewall closes it (items G0-1, G0-2).

## H. The two decisions that come first

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| H1 | **Is the console built now?** ADR 0021 holds further app work until the owner says so, and the gate's G9 is not picked | Build C0 and C1 now. Decide C2 and C3 after watching one live run in C1. C4 after unit B | C0 and C1 are six sessions, change no helper and need no other unit. They give the view of a run and the signal that it waits. Against: the viewer already shows finished runs, and the console is unproven on a live run until the owner watches one | "C0 and C1 now (Recommended)". The build is approved for C0 and C1 only; the unattended run stops after C1 (revisions, R5). On the wrong words "no helper changes": "Keep it in wave 1" (P1) |
| H2 | **What depends on unit B.** C4 (start, stop, resume) needs unit B's H1: the runner built. It is written against unit B's command line and holds for either engine of unit B's H2 | Confirm. If unit B's H1 is "no", C4 is parked and the unit closes at C3 | C0 to C3 need nothing of unit B. C4's argument names are a draft's; `CN110` reads them as built before any code | "Confirm" |

## S. The documents

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| S1 | [The spec](../specs/ldatm-console.spec.md) | Accept | Six criteria groups, failure paths first. It amends six accepted texts by reference (section A) and edits none | "Accept the spec", to the first draft. Then "Confirm all" to the revisions. SPEC-OK, 2026-12-20 |
| S2 | [The plan](ldatm-console.plan.md) | Accept | One new folder. Nothing changes under the app's `src/`. One new idea on the page, the view tree, argued in its §1 | "Accept the plan", to the first draft. Then "Confirm all" to the revisions. PLAN-OK, 2026-12-20 |
| S3 | [The task list](ldatm-console.tasks.md) | Accept | Twelve waves, 92 tasks, then one review session and one fix session: fourteen sessions against an estimate of about twelve | "Accept the tasks", to the first draft. Then "Confirm all" to the revisions. TASKS-OK, 2026-12-20 |
| S4 | [ADR 0032](../../architecture/adrs/application/mobile-test-automation/0032-add-a-local-console-page-beside-the-run-viewer-under-one-guard.md), Proposed | Accept | A second local server beside the viewer's, and a hand-written page. In return: one guard, no package, the answer's check in one place | "Accept ADR 0032", to the first draft. Then "Confirm all" to the revisions. Accepted, 2026-12-20 |
| S5 | [The access rule](ldatm-console.access-rule.md), not approved | Approve | From C2 a browser page on this Mac can bind a test's intent; from C3 it can approve an intake; from C4 it can start a paid run. The guard stops another site, not a program running as you | "Approve the rule". The whole rule; "Approve for C0 and C1 only" was not chosen. Then "Confirm all", P3 with it. Approved, 2026-12-20; rows 8 to 14 are not in force until their step is built |

## A. Amendments by reference, and the notes proposed for two ADRs

No accepted text is edited by this unit. Each row takes effect only by the owner's answer.

| Id | Accepted text | What changes | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|---|
| A1 | ADR 0021, Compliance: the hold on further app work | Lifted for the console's steps the owner approves in H1. Note below | Accept with H1 | Without it the build can't start | "Add the note". Its wording: "Name C0 and C1 (Recommended)" (P2). Written into ADR 0021, dated 2026-12-20; the text is below |
| A2 | ADR 0008: the review queue is the only Phase 1 web UI | A scope note: the console is local MVP tooling, outside ADR 0008. Note below | Accept | ADR 0008 stays whole for the product. The other way is a superseding ADR, which would say the product's UI rule changed when it didn't | "Add the scope note". Written into ADR 0008 as proposed, dated 2026-12-20 |
| A3 | The foundation spec's §8.3: the console "writes nothing into a run folder" | From C2 an answer is written by the form helper's own function, called by the console's server. The console's own code still writes nothing | Accept with C2 | One check for both pages. The other way, the console copying the check, was rejected (the spec's F20) | "Accept, with C2" |
| A4 | AC-IB3.4 as built: a form's server stops after its own accepted submit | It also stops when its form was answered through the console | Accept with C2 | No listener left behind. A helper change | "Accept, with C2" |
| A5 | The intake form as built: `intake.json` is written by replace | A second approval is refused once the run has an approved intake | Accept with C3 | First answer wins for the approval too. It changes what a second click on today's page does: refused, where today the server is already gone | "Accept, with C3" |
| A6 | `intake.schema.json`: the approval's `channel` is one of three values | A fourth, `console_post` | Accept with C3 | The record says which page approved. The other way: reuse `http_post`, with no schema change and no way to tell the pages apart | "Accept, with C3" |

**A1, the note proposed for ADR 0021's Notes** (the date is the day of acceptance):

```text
Amendment note: <date> / agent, at ADR 0032's acceptance by the owner / the hold in Compliance ("before any further LDATm app work (UI, batch runner)") is lifted for the console of ADR 0032, for the steps the owner approved on that day; decision otherwise unchanged.
```

**A1, the note as written into ADR 0021's Notes on 2026-12-20,** in the wording the owner chose at P2 ("Name C0 and C1 (Recommended)"), after the stage runner's own note of the same day:

```text
Amendment note: 2026-12-20 / agent, at ADR 0032's acceptance by the owner / the hold in Compliance ("before any further LDATm app work (UI, batch runner)") is lifted for steps C0 and C1 of the console of ADR 0032; steps C2 to C4 stay under the hold until the owner says so; decision otherwise unchanged.
```

**A2, the note proposed for ADR 0008's Notes:**

```text
Scope note: <date> / agent, at ADR 0032's acceptance by the owner / "the only Phase 1 UI" and the rule against a second web client govern the product. The LDATm console of ADR 0032 is local MVP tooling on allowlisted open-source subjects, served on one Mac to one person, and is outside this ADR's scope, as ADR 0021 placed the Author app outside ADR 0001's. Decision unchanged.
```

**A2, the note as written into ADR 0008's Notes on 2026-12-20:** the text above, with that date.

## G. The device's ports (G0-b, then a)

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| G0-1 | **The finding, and the firewall.** The control port (8100) has a setting, `appium:wdaBindingIP`. The screen port (9100) has none in the installed driver. Turning the macOS firewall on is the owner's own action | Turn it on. Until then the console's page says the ports answer on the network | The firewall closes both ports to other machines. Whether a run is unaffected with it on is not proven here; one run after turning it on shows it | "I'll turn the firewall on" |
| G0-2 | Set `wdaBindingIP` to `127.0.0.1` in the session capabilities (`intake_form.py`, `author_observe_act.py`), task `CN17` | Accept, and probe it yourself on the first session: `lsof` on port 8100 | Closes the control port whatever the firewall does. Cost: two helpers change, so an eval version starts (C1), and it is unproven until a live session. If "no", `CN17` is skipped | "Accept". `CN17` is built in wave 1 (revisions, R8) |

## W. The model's text (G4-a)

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| W1 | **What C1 shows.** The events file gives each turn whole, when the model has finished it. Two ways to draw that: whole turns as they land, with "The model is working" between them; or the same with a short word-by-word reveal of text that is already complete, which is what the prototype you judged did | Whole turns | True to what the file gives, and nothing to build. The reveal is about 30 lines, shows text up to 1.2 seconds later than it could, and can be read as live when it isn't. With no answer, whole turns are built (`CQ-CN18`) | "Whole turns (Recommended)". The reveal is not built (revisions, R7) |
| W2 | **True word-by-word text.** It needs partial text from each adapter, a third call on the trace sink (amends ADR 0028), and either an eleventh row type (amends ADR 0027) or an unsaved carrier. It clashes with the rule that keeps typed text out of the events file, so it would work only for runs the console started. It also changes the accepted spec of track A, step 2 (its L18) | Not in this unit. Decide after live runs in C1 show whether waiting for a whole turn is a problem | A unit of its own of two or three waves [estimate]. The spec's §3.2 holds the full finding | "Not in this unit (Recommended)" |

## K. The look

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| K1 | **Sign-off on the look.** The spec adopts the design's tokens (its DR-CN9: 30 colour roles in light and dark, and the type, space, radius and time scales) and takes the look from these boards (its DR-CN10): `Main`, `ask-*`, `empty-*`, `running-*`, `live-wide`, `intake-*`, `review-*`, `pass-*`, the five `end-*`, `small-states`, `device-view`, `device-narrow`, `runs-*`, `model-text`, the seven `sheet-*`, `notes-interaction` | Sign off, by eye, on the boards | The build can check structure, contrast and layout rules. It can't check that the page looks like a board; that stays yours | "Sign off" |
| K2 | The design folder and the design hand-off are in the main checkout and not in Git | Commit them yourself: the hand-off, the folder's README, its `gen/` sources and its boards | The spec carries what the build needs in text, so the build doesn't depend on this. Without the commit the boards exist on one Mac. Whether the docs lint accepts the folder as it stands was not checked | "Commit them for me". The driver session makes that commit, not this branch |
| K3 | The layout's "iOS / Android" control becomes a label with the device's own words (`CQ-CN6`) | Accept | A run has one device, so there is nothing to switch, and the page then holds no platform's name | "Accept" |
| K4 | The design's four proposals. P1, one cost figure in the page: **no.** P2, Start switched off after an infrastructure stop: **no.** P3, a pinned "Needs you" bar on narrow screens: **no.** P4, the source order Needs you, Device, Timeline: **yes** | As marked | P1 is close to the cost graph you declined; the cost limit is in the ending's words. P2 needs a rule for switching it back on, and a start then fails at once and spends nothing. P3 changes what stays put, which the layout's approval didn't cover. P4 puts the form first for a keyboard and a screen reader | "Accept as marked" |

## L. Packages and libraries

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| L1 | New packages and outside files: **none, in any step.** The gate's G7-a expected a small library when the forms move in | Confirm none | The draw-once rule for forms keeps the hand-written update code small. If you want the library anyway, it is `preact` 11.3.0 (MIT) and `htm` 3.1.1 (Apache-2.0), as two files kept in the console's folder at C3, with a note on ADR 0032 and a replan of waves 9 and 10 | "Confirm: none" |

## E. The server's home (G8-b)

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| E1 | G8-b says the server moves into the TypeScript app when commands arrive. Read here as: the server stays in Python throughout, and at C4 it runs the TypeScript app's own `run` commands (`CQ-CN1`) | Accept the reading | The commands still end at the TypeScript runner, which was the gate's reason. Nothing is rewritten, and the forms' checks stay a function call away. The other way is a rewrite of the server and its tests at C4 for no new behaviour | "Accept the reading" |

## C. Files the eval binding names, and the eval version

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| C1 | The helpers' folder is named by the eval binding, so these start an eval version: `author_forms.py` in waves 7 and 9; `intake_form.py` and `intake.schema.json` in wave 10; and, with G0-2, `intake_form.py` and `author_observe_act.py` in wave 1. No prompt, tool text or skill text changes. The console's own folder is not named by the binding | **One eval version, cut by you after wave 10.** If you make live runs between two of these waves, cut one then too | One version instead of four. Until it is cut, runs made on the changed helpers have no version of their own. Nothing a model reads changes, so the version marks a change in the forms a person sees | "Two cuts (Recommended)": one after C0 and C1 are built, before the live run; one more after wave 10, if C2 and C3 are built. The item proposed one cut (revisions, R6) |

## D. The owner's files, with the exact proposed text

| Id | File | Recommendation | Exact text, and trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| D1 | `.claude/launch.json` | Add one entry, after wave 6 | Below. Port 54714, because the main checkout's entry for the prototype holds 54713 | "Add the entry". Applied by `CN69` (revisions, R9) |
| D2 | `.sdd/binding.toml`, line 9 | Add one command to `test_gate`, after wave 1 | Below. Until then each gate task runs the console's tests by their own command | "Accept that text". Applied by `CN19` |
| D3 | The CI workflow | Add one step, after wave 1 | Below. Python and Node are already set up in that job. The viewer's tests still aren't in CI; that was offered on another sheet and not taken | "Add the step". Applied by `CN19` |
| D4 | The subjects workspace's `.eval/binding.toml` | No change | The console's files are read by no model | "Confirm: no change" |

**D1, the entry to add to `configurations`:**

```json
{
  "name": "ldatm-console",
  "runtimeExecutable": "python3",
  "runtimeArgs": ["-I", "-B", "tooling/ldatm-app/console/server.py", "--subjects-root", "../LDATm-subjects", "--serve"],
  "port": 54714,
  "autoPort": true,
  "autoVerify": false
}
```

**D2, line 9 as proposed:**

```toml
test_gate          = "python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py && env -u ANTHROPIC_API_KEY -u CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CONFIG_DIR=\"$(mktemp -d)\" npm --prefix tooling/ldatm-app test && python3 -B tooling/ldatm-app/viewer/test_build_viewer.py && python3 -B tooling/ldatm-app/console/run_tests.py"
```

**D3, the step to add after "Run the Author app's tests":**

```yaml
      # The console's tests (spec ldatm-console). No key, no device, no browser.
      - name: Run the console's tests
        run: python3 -B tooling/ldatm-app/console/run_tests.py
```

## Q. Clarify defaults taken

Each had a safe default, so none was asked. Five more are items of their own above: `CQ-CN1` (E1), `CQ-CN6` (K3), `CQ-CN14` and `CQ-CN15` (K4), `CQ-CN18` (W1).

| Id | Default taken | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| CQ-CN2 | The console's code lives in `tooling/ldatm-app/console/` | Accept | Beside the viewer, and outside the folder the eval binding names | "Accept" |
| CQ-CN3 | The console imports the viewer's readers and changes none | Accept | One reader of the events file. A change to the viewer's readers then reaches the console | "Accept" |
| CQ-CN4 | The run list holds the newest 100 runs and every run that needs a person | Accept | 351 run folders exist. An older ended run is found in the viewer | "Accept" |
| CQ-CN5 | A system notification names the run and the kind of wait, and holds no question text | Accept | Nothing from a run lands in the system's notification history. You open the page to read the question | "Accept" |
| CQ-CN7 | In C1 the console starts no form. It links to one that is already served and says so when it isn't | Accept | The console starts no process before C4. A form whose server is gone must be started the way it is today | "Accept" |
| CQ-CN8 | Before C4 the console doesn't resume a run after an answer. It says the answer is saved | Accept | Whatever started the run resumes it, as today. From C4 the runner's wait does it | "Accept" |
| CQ-CN9 | In C2 a review is sent with its three decisions and every item at the old form's default. Item-by-item choices arrive in C3 | Accept | C2 stays one wave for the page. Until C3 an item-by-item review is done on the old form, one click away | "Accept" |
| CQ-CN10 | The console has no secret-value box. It links to the intake form's own page for that | Accept | The console never carries a secret. Setting a secret stays a second page | "Accept" |
| CQ-CN11 | "You stopped it" is its own ending, not a failure. A review sent back is a failure | Accept | The run list's count of failures then means the test or the pipeline failed | "Accept" |
| CQ-CN12 | Start asks for no second click. Stop takes two | Accept | Nothing is spent before the intake approval that follows a start. A stop ends a paid stage | "Accept" |
| CQ-CN13 | The loop, model and caps last typed are kept in the browser's own store, and nowhere else | Accept | No file pins an agent or a model. Another browser starts empty | "Accept" |
| CQ-CN16 | A run's start is shown as a clock time | Accept | The design's own choice. "12 minutes ago" would need the page to redraw it | "Accept" |
| CQ-CN17 | A saved screenshot is never recoloured in dark mode | Accept | It is the record of what the agent saw | "Accept" |

## X. Beside this unit

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| X1 | The prototype under `tooling/ldatm-app/prototype/` and its launch entry | Keep until you have watched a live run in C1. Then removing it is yours | The build doesn't touch it. Two demo pages meanwhile | "Keep it for now" |
| X2 | **Today's gap, found by reading:** the ask and review form, the intake form and the resolve studio don't check the Host name. A site that points its own name at this Mac could read a form page and its token | Add the check to `author_forms.py` in wave 7 and to `intake_form.py` in wave 10, as one more task each, by a replan. The resolve studio as a follow-up | About ten lines a helper, in files those waves already change, inside the same eval version. Not in the task list as drafted, because it is outside what this unit was asked for | "In waves 7 and 10". The fix in wave 1 was offered and not chosen. A replan of those waves adds it |
| X3 | Against the other units' drafts: no conflict found. Two points meet. Unit B's draft writes a runner error for a stop during the Author stage; the console shows "Stopped by you" from the stop request's time (AC-CN4.12), and still would if unit B later writes its own stop reason. Track A, step 2's L18 leaves streaming to this thread; W2 answers it | Confirm | No other unit's document is edited | "Confirm" |

## U. What stays unproven

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| U1 | The Android device panel. Its adapters are designed and not built; nothing Android is installed | Build it when an emulator is on this Mac | The page itself holds no platform word, so only the server's adapter is missing | "Acknowledged" |
| U2 | The page in Cursor's own browser | Open it there once after wave 6 | If its stream fails, the page falls back to plain requests every two seconds | "Acknowledged" |
| U3 | Whether a sound or a notification shortens the wait | Compare the pause times of the first ten runs watched in the console with the 3.6-minute median | The signal is cheap to build. Its effect is a guess until then | "Acknowledged" |
| U4 | The laid-out page. The gate checks structure, contrast and the stylesheet's rules. Positions at the three widths are checked only where a Chrome is installed, outside the gate. A screen reader's speech isn't checked at all | Look at the page at the three widths after wave 6, and try the keys | A browser-driving test package would close part of this and was rejected as a new package (the spec's F32) | "Acknowledged" |
| U5 | Whether watching Live slows a run | Watch one run with Live on and one with it off | Live is off until picked and closes when the tab is hidden | "Acknowledged" |
| U6 | `wdaBindingIP` and the firewall on a live session | Your probe of G0-2, and one run with the firewall on | Read from the driver's source only | "Acknowledged" |
| U7 | Every part of the console on a live run | The first live run watched in C1 is the proof | The build shows the console on sixteen hand-written run folders | "Acknowledged" |

## Revisions after the sitting

**Confirmed by the owner on 2026-12-20.** This section lists everything that differs between the text the owner first answered (commit `570e742`) and the revised text (commit `6f81349`). The owner was asked to confirm it: the ten groups of revisions (R1 to R10), the seven new defaults (N1 to N7) and the four points (P1 to P4). Nothing in R1 to R10 or N1 to N7 was changed by the confirmation.

**The three questions and the owner's answers,** each on screen, 2026-12-20:

| Covers | The question, as shown | The owner's answer |
|---|---|---|
| P1 | "P1. When you answered H1, the option wrongly said C0 and C1 make 'no helper changes'. Wave 1's task CN17 sets the control port in intake_form.py and author_observe_act.py. Where should CN17 go?" | "Keep it in wave 1" |
| P2 | "P2. Which wording should the note on ADR 0021 use for lifting its hold?" | "Name C0 and C1 (Recommended)". That option read: "The note says the hold is lifted for steps C0 and C1 of the console, and that steps C2 to C4 stay under the hold until you say so." |
| R1 to R10, N1 to N7, P3, P4 | "Do you confirm the rest of the console's revisions: R1 to R10, the seven new defaults N1 to N7, and points P3 (rows 8 to 14 of the access rule are approved but not in force until their step is built) and P4 (the retry page's Host check goes with wave 10)?" | "Confirm all" |

**What the owner saw with them:** the correction that H1's option wrongly said "no helper changes"; a table of what changed; the totals; the seven new defaults, one line each; and a link to this section.

**Where the changes come from.** R1 to R4 come from the stage runner's documents, which the owner revised and accepted on 2026-12-20 after this unit's drafts were written (merged here from `6e3cb2b`). R5 to R10 come from the owner's answers on this sheet.

**The totals.**

| What | Was | Is now |
|---|---|---|
| Criteria | 150 | 151 ids, 150 in force. One new (AC-CN4.16), one withdrawn with its id kept (AC-CN5.32), four reworded (AC-CN0.15, 1.6, 3.10, 4.2), and the lead-in of the AC-CN4 group reworded |
| Contracts | DR-CN1 to DR-CN13 | The same thirteen. DR-CN3, DR-CN4 and DR-CN8 gained text; DR-CN13 lost one number |
| Fitness functions | FF-32.1 to FF-32.18 | Unchanged |
| Tasks | 92 | 92. No id added or dropped. Twelve rows reworded: `CN17`, `CN19`, `CN20`, `CN22`, `CN24`, `CN52`, `CN67`, `CN69`, `CN93`, `CN112`, `CN122`, `CN125` |
| Waves | Twelve | Twelve. Six are approved for building |
| Fixture run folders | Sixteen | Eighteen |
| Owner gates in the task list | `OG1` to `OG11` | `OG1` to `OG14` |
| Clarify defaults | `CQ-CN1` to `CQ-CN18` | `CQ-CN1` to `CQ-CN25` |
| Sessions | Fourteen: twelve build sessions, then one review and one fix | Eight for the part approved now. Eighteen at most if everything is built |
| ADR 0032's rules | Twelve | The same twelve, word for word. Only its Status and Notes changed |
| The access rule's rows | Fourteen, and ten mechanisms | The same, word for word. Only its header changed |

### R1. From the stage runner: resolve is not one of its stages

The owner's words, on the stage runner's sheet: "lets not work on resolve stage. current resolve is not intuitive. we will fix in future. keep resolve in backlog for now".

| What | Was | Is now |
|---|---|---|
| What a wait is (the spec's §2) | "An approval, a walkthrough, an ask, a review, or an ask whose form couldn't be shown (the stage runner's five pause kinds)" | Six kinds. Four are the runner's pause kinds: `approval`, `ask`, `review`, `unavailable`. Two are read from the run's files and are not pauses of the runner: `walkthrough_needed` and `retry_choice` |
| DR-CN4, the `wait` row | "One of the five pause kinds" | "One of the six", with a table that says where each is read from and while it is open |
| A needed walkthrough | Shown from the runner's `paused` row of kind `walkthrough` | Shown from the files: the approved intake wants a walkthrough and `navigation-trace.json` is not there. The look, the attention signals and the link to the resolve studio are as before (N2) |
| DR-CN3, the Resolve chip | Could come from rows or from files | Always from the files. The runner writes no row for resolve |
| AC-CN1.6 | "The stage runner's two pause kinds and six reason codes" | "One new pause kind (`approval`) and five new reason codes". It also names `navigation-trace.json` and `unreachable-choice.json` among the files read |
| AC-CN3.10 | "A walkthrough wait and the intake's 'subject unreachable' choice shall keep a link to their own pages and shall get no form" | The same rule, said of "the two waits read from the run's files" |
| AC-CN4.2 | "The runner's own reason (`lock_held`, `bad_input`, `pause_mismatch`, or the block's reason)" | Names the block's reasons: `intake_not_approved`, `walkthrough_needed`, `author_interrupted`, or a file that can't be read |
| DR-CN8, what `run status` gives the page | Whether a runner is live; whether a wait is answered | Also, when the next step is `blocked`, why |
| The plan's §4, the words | A row for `awaiting_walkthrough` | That code is gone. New: plain words for the three `blocked` reasons and for the two waits read from files |
| The plan's fixture folders | Sixteen. `runner-made` had rows for five stages and two pause kinds | Eighteen. `runner-made` has rows for four stages, one new pause kind and no resolve row. `walkthrough-needed` and `retry-waiting` are new (N7) |
| Tasks `CN20`, `CN22` | "Sixteen" folders | "Eighteen" |
| Task `CN24` | The wait rows from the pause files and the forms' files | Also the two waits read from the files alone |
| Tasks `CN93`, `CN122`, `CN125` | Named a walkthrough wait, the words for `blocked`, and "the same next stage and wait" | Name the two file-read waits, each `blocked` reason, and "the same next stage, wait or block" |
| The spec's deferred list | No line on resolve | "Anything for the resolve stage beyond its chip, its wait and a link", brought back by the owner taking resolve out of the backlog |

### R2. From the stage runner: two engines

| What | Was | Is now |
|---|---|---|
| AC-CN4.16 | Did not exist | New: the server passes no engine argument to a start or a resume, and doesn't act on a result's `engine` field (N1) |
| DR-CN8, the start and resume rows | The runner's fields and a wait of 3600 seconds | The same, "and no `--engine`". A new paragraph says a run resumed from the console may change engine, which the runner allows |
| The lead-in of the AC-CN4 group | "Whichever engine is behind its port. Built only if the owner approves unit B" | "Either of its two engines." Built only after the runner is built and the owner says so |
| The spec's F24 and F33 | "Either engine" | "Both engines", and the console names neither |
| Task `CN112` | Argument lists; a process group | Also: no engine argument, and a result's `engine` changes nothing |
| The spec's deferred list | No line on the engine | "Choosing the runner's engine from the console", brought back by the owner asking for it |
| AC-CN4.14 (no console file names an engine) | — | Unchanged. It is why the console passes none |

### R3. From the stage runner: a wait that is not a pause

| What | Was | Is now |
|---|---|---|
| Provisioning's retry-or-stop page | Named once, in AC-CN3.10, with nothing on how it is found | A wait of kind `retry_choice`, read from `unreachable-choice.json`, shown only while its page answers, with a link and no form (N3) |
| DR-CN3, when the Intake chip needs you | A Glance form is served and there is no `intake.json` | That, or the retry page's file is there and its page answers |
| DR-CN8 | No line | "A live runner with no pause": the page shows the `retry_choice` wait and no Resume |
| The spec's risks | No line | One new row: the two waits are not pauses of the runner, and the retry page's file can be left behind |

### R4. From the stage runner: where it stands, and the run card

| What | Was | Is now |
|---|---|---|
| How the documents name unit B | "A draft"; ADR 0031 "itself Proposed"; the policy "draft" | Accepted on 2026-12-20, and not built. ADR 0031 Accepted. The policy approved |
| DR-CN4, the `run` row | Read from "the run card" | "The run card, found by its type wherever it is in the file", because in a runner-made run the intake's rows come before it |
| The spec's §3.4 | "The other four stages' rows: none until unit B is built" | For intake, replay and report, none until the runner is built. For resolve, never |
| The task list's Stage-4 record | One record, of the day of drafting | The same record, and a re-check after the sitting: the merge, the gates, the grounding rows that changed, the cross-check run again |

### R5. From H1: "C0 and C1 now"

| What | Was | Is now |
|---|---|---|
| What is approved for building | Asked on this sheet | C0 and C1: waves 1 to 6. Said at the top of the spec, the plan, the task list and ADR 0032 |
| Where the unattended run stops | After wave 12 | After wave 6's gate (`CN69`). A new hard limit says waves 7 to 12 are not started by it |
| The review and fix sessions | Once, after wave 12 | After each part that is built: after wave 6, after wave 10, after wave 12 (N5) |
| Sessions | Fourteen | Eight now. Eighteen at most |
| Waves 7 to 10 (C2, C3) | Blocked by the eval-version answer | Wait for the owner's decision after a live run: new gate `OG12` |
| Waves 11 and 12 (C4) | Blocked by unit B being built | That, and the owner's word: new gate `OG13` (N4) |
| The owner gates table | Three columns, eleven gates | A fourth column says where each gate stood after the sitting. `OG14` is new: the confirmation of this list |
| Task `CN67` | "The hand-over of C1" | The hand-over of C0 and C1 for the review session, with what was parked |
| Task `CN69` | The gate of wave 6 | The same gate; it also adds the launch entry (R9), and the run stops there |
| Headings of C2, C3 and C4 in the task list | No note | Each says "Not approved for building yet" and names its gate |

### R6. From C1: "Two cuts"

| What | Was | Is now |
|---|---|---|
| When the eval version is cut | Once, after wave 10 (this sheet's recommendation) | Twice, by the owner: after C0 and C1 are built and before the live run; once more after wave 10, if C2 and C3 are built. In the spec's risks, the plan's §6 and the task list's last section |
| What the first cut covers | — | `CN17`'s change to `intake_form.py` and `author_observe_act.py` (see P1) |

### R7. From W1 and W2: whole turns, no streaming unit

| What | Was | Is now |
|---|---|---|
| AC-CN5.32 | "WHERE the owner's answer to W1 is the reveal, a turn's text shall be revealed word by word in at most 1.2 seconds…" | Withdrawn. The id is kept and the old words are quoted |
| DR-CN13 | A row "The reveal: at most 1.2 s" | The row is gone |
| The spec's F35 and F36 | "Owner's call"; "Not in this unit (sheet W2)" | "No. The owner chose whole turns"; "Not in this unit. The owner confirmed" |
| Task `CN52` | Built the reveal if W1 said so; waited on gate `OG6`; named AC-CN5.32 | No reveal; no gate; AC-CN5.31 only |
| The spec's deferred list | "True word-by-word text: the owner's answer to W2" | Brought back by live runs in C1 showing that waiting for a whole turn is a problem. A line for the reveal: brought back by the owner asking |
| `CQ-CN18` (no answer means whole turns) | A default | Settled by the answer |

### R8. From G0-2: "Accept"

| What | Was | Is now |
|---|---|---|
| AC-CN0.15 | "WHERE the owner accepts item G0-2, the session capabilities … shall hold `wdaBindingIP`…" | The same rule with the condition gone |
| Task `CN17` | "Only if `OG10`"; skipped on a "no" | Built in wave 1. It depends on `CN10` only |
| The plan's wave table and files table, wave 1 | Changes a helper "only if G0-2 is accepted" | "Yes, `CN17`" |
| The spec's F4 | "Add if the owner says so" | "Add" |

### R9. From D1, D2 and D3: the owner's files

| What | Was | Is now |
|---|---|---|
| Who changes the three files, and when | Not said. Gate `OG11` blocked nothing | The build, to the exact text of this sheet: `CN19` sets line 9 of `.sdd/binding.toml` and adds the CI step, then runs `test_gate` once more as changed; `CN69` adds the launch entry (N6) |
| The hard limit on the owner's files | Listed five files as changing "only to the exact text accepted" | Names the two tasks and the three files. The eval binding, the access rule and ADR text don't change in the build |

None of the three files is changed by this revision. They are as they were.

### R10. From K2, X2, and the standing of the documents

The rows on the status line, on ADR 0032's Status and on the access rule's header show the standing at the revision (commit `6f81349`). "After the confirmation", at the end of this section, shows it now.

| What | Was | Is now |
|---|---|---|
| The design folder (K2) | "In the main checkout and not committed" | The owner asked for the commit; the driver session makes it, not this branch. The spec still carries the tokens and the states in text |
| The Host check for the form helpers (X2) | An offer on this sheet | A note under C2 and under C3 in the task list: a replan of wave 7 and of wave 10 adds one task each. No task was added now |
| The status line of the spec, the plan and the task list | "DRAFT — not accepted" | "Accepted as drafted on 2026-12-20; revised; awaiting the owner's confirmation of the revisions", with the owner's words |
| ADR 0032's Status | "Proposed. Not accepted" | Still Proposed, with the owner's answer and why it is not yet set to Accepted |
| The access rule's header | "NOT approved" | Approved as drafted; not marked approved until this list is confirmed. It also says rows 1 to 7 are what the approved build may do |
| The spec's §5 and §15 lead-ins | "Each is an item on the approval sheet" | Say the owner answered each, and that `CQ-CN19` to `CQ-CN25` are new |

### The seven new defaults

Each had a safe default, so none was asked before it was taken. The owner confirmed all seven in one answer.

| Id | In the spec | Question | Default taken | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|---|
| N1 | `CQ-CN19` | The runner now takes `--engine`. Does the console pass one? | No. The runner's default applies | The console names no engine, as AC-CN4.14 says. To use the other engine, a person uses the command line. A run started there with the plain loop and resumed from the console changes engine, which the runner allows | "Confirm all" |
| N2 | `CQ-CN20` | The runner has no `walkthrough` pause. How is a needed walkthrough shown? | As a wait read from the files, with the "needs you" look and the attention signals, a link to the resolve studio if it is served, and the words that it is done by the skill path | What the first draft showed, from another source. Nothing is built for resolve. The other way: show it as a plain note with no signal, and a person may not notice the run is stuck | "Confirm all" |
| N3 | `CQ-CN21` | Is provisioning's retry page shown? | Yes, as a wait read from `unreachable-choice.json`, only while its page answers, with a link and no form | Without it a person sees a live run doing nothing for up to ten minutes. Cost: one more file read and one more check that a page answers | "Confirm all" |
| N4 | `CQ-CN22` | H1 says C4 comes after the stage runner. Does C4 then start by itself? | No. It needs the owner's word once the runner is built | C4 lets a page start a paid run. The cost is one more question to the owner | "Confirm all" |
| N5 | `CQ-CN23` | The build stops after C1. When are the review and the fix sessions? | After each part that is built | Each part is reviewed before the owner relies on it. Up to four more sessions than one review at the end | "Confirm all" |
| N6 | `CQ-CN24` | Who applies the accepted text to the owner's three files? | The build: `CN19` for D2 and D3, `CN69` for D1 | The text is the owner's, word for word, and each change waits until the file it names exists. The other way: the owner edits the three files by hand | "Confirm all" |
| N7 | `CQ-CN25` | Which fixtures show a needed walkthrough and the retry page? | Two more folders, `walkthrough-needed` and `retry-waiting` | The first draft named none for either, so `CN93` had nothing to run on | "Confirm all" |

### Four points for the owner

| Id | Point | What was proposed | The owner's answer, 2026-12-20 |
|---|---|---|---|
| P1 | **H1 was answered to words that said "no helper changes".** This sheet's H1 said C0 and C1 "change no helper", and the option shown on screen said the same. That was wrong once G0-2 is accepted: `CN17`, in wave 1, changes `intake_form.py` and `author_observe_act.py`. The owner's own answers to G0-2 ("Accept") and C1 (a first cut after C0 and C1) fit a helper change in C0 | Confirm that C0 includes `CN17`. The other way: move `CN17` out of wave 1 and build it with C2, so C0 and C1 change no helper and the first eval cut has nothing to cover | "Keep it in wave 1". `CN17` stays in wave 1, and C0 changes two helpers |
| P2 | **The wording of the note for ADR 0021 (A1).** As proposed it says the hold is lifted "for the steps the owner approved on that day". The question on screen named them: "for the steps you approved today (C0 and C1)". The note is not written yet, and its wording was not adapted | Choose one. As proposed above, in section A. Or naming the steps: `Amendment note: 2026-12-20 / agent, at ADR 0032's acceptance by the owner / the hold in Compliance ("before any further LDATm app work (UI, batch runner)") is lifted for steps C0 and C1 of the console of ADR 0032; steps C2 to C4 stay under the hold until the owner says so; decision otherwise unchanged.` | "Name C0 and C1 (Recommended)". The note is written in the wording that names the steps |
| P3 | **The whole access rule was approved, and two steps are built.** Rows 8 to 14 of the rule describe C2, C3 and C4, which are not approved for building. The rule's header now says so | Confirm. Nothing in rows 8 to 14 is in force until its step is built | "Confirm all" |
| P4 | **The retry page has no Host check either.** It is served by `intake_form.py`, by a handler of its own. The owner's answer X2 puts the Host check for that file in wave 10 | When wave 10 is replanned, the one task covers both handlers of `intake_form.py`. Until then C1 only links to that page | "Confirm all" |

### After the confirmation

Marked on 2026-12-20, by the owner's three answers above. No criterion, task, number or file list changed in this step.

| What | At the revision | Now |
|---|---|---|
| The spec | Accepted as drafted; revised; awaiting confirmation | SPEC-OK, 2026-12-20 |
| The plan | The same | PLAN-OK, 2026-12-20 |
| The task list | The same | TASKS-OK, 2026-12-20. Owner gates `OG2`, `OG3`, `OG4` and `OG14` are closed |
| ADR 0032 | Proposed | Accepted, 2026-12-20, by the owner |
| The access rule | Not marked approved | Approved, 2026-12-20. Rows 8 to 14 are not in force until their step is built (P3) |
| ADR 0021 | Not touched by this unit | One note added to its Notes, after the stage runner's: the wording of P2 that names C0 and C1 |
| ADR 0008 | Not touched | One scope note added at the end of its Notes, as item A2 proposed it |
| `CN17` | In wave 1, with point P1 open | In wave 1, by the owner's answer |
| What is approved for building | Waves 1 to 6 | The same. The confirmation approved no further wave |

**Still open, and the owner's:** `OG12` (C2 and C3, after a live run in the read-only page) and `OG13` (C4, once the stage runner is built). No build starts now: the console is built after the stage runner.
