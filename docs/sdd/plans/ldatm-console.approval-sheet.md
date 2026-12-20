---
type: plan
title: 'Approval sheet: unit C — the console'
description: >-
  One page for the owner's sitting on unit C, the console, steps C0 to C4.
  51 items, each with an id, a recommendation and its trade-off: whether the
  console is built now, the five documents, the amendments by reference with
  the dated notes proposed for ADR 0021 and ADR 0008, what was found on the
  device's ports and on word-by-word text, the look by board and token, the
  library question, the eval version the form helpers' changes start, the
  owner's files with their exact proposed text, every clarify default taken,
  what depends on unit B, and what stays unproven. Nothing on it is approved.
tags: [sdd, plan, approval, mobile-test-automation, ldatm, console, frontend, hitl]
---

# Approval sheet: unit C — the console

**Nothing here is approved.** 51 items. Each has a recommendation; the owner's answer is the only thing that settles it. A "no" changes the documents before the build starts.

**In one paragraph.** The unit adds one local page where a person watches a run and answers it: a Python server on the standard library beside the run viewer, and a hand-written page with no package and no build step. It is built in five steps. C0 is one guard for every new page. C1 is the read-only console. C2 answers an ask and a review through the form helper's own check. C3 moves the whole review and the intake approval in. C4 starts and stops a run through the stage runner's commands. The build proves it on hand-written run folders only, with no key, no device and no browser a person drives.

**Two findings to read first.** The owner picked word-by-word model text (G4-a); no loop gives it, and none can without changing accepted documents (items W1, W2). The device's screen port has no listen-on-this-Mac-only setting; only the firewall closes it (items G0-1, G0-2).

## H. The two decisions that come first

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| H1 | **Is the console built now?** ADR 0021 holds further app work until the owner says so, and the gate's G9 is not picked | Build C0 and C1 now. Decide C2 and C3 after watching one live run in C1. C4 after unit B | C0 and C1 are six sessions, change no helper and need no other unit. They give the view of a run and the signal that it waits. Against: the viewer already shows finished runs, and the console is unproven on a live run until the owner watches one |
| H2 | **What depends on unit B.** C4 (start, stop, resume) needs unit B's H1: the runner built. It is written against unit B's command line and holds for either engine of unit B's H2 | Confirm. If unit B's H1 is "no", C4 is parked and the unit closes at C3 | C0 to C3 need nothing of unit B. C4's argument names are a draft's; `CN110` reads them as built before any code |

## S. The documents

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| S1 | [The spec](../specs/ldatm-console.spec.md) | Accept | Six criteria groups, failure paths first. It amends six accepted texts by reference (section A) and edits none |
| S2 | [The plan](ldatm-console.plan.md) | Accept | One new folder. Nothing changes under the app's `src/`. One new idea on the page, the view tree, argued in its §1 |
| S3 | [The task list](ldatm-console.tasks.md) | Accept | Twelve waves, 92 tasks, then one review session and one fix session: fourteen sessions against an estimate of about twelve |
| S4 | [ADR 0032](../../architecture/adrs/application/mobile-test-automation/0032-add-a-local-console-page-beside-the-run-viewer-under-one-guard.md), Proposed | Accept | A second local server beside the viewer's, and a hand-written page. In return: one guard, no package, the answer's check in one place |
| S5 | [The access rule](ldatm-console.access-rule.md), not approved | Approve | From C2 a browser page on this Mac can bind a test's intent; from C3 it can approve an intake; from C4 it can start a paid run. The guard stops another site, not a program running as you |

## A. Amendments by reference, and the notes proposed for two ADRs

No accepted text is edited by this unit. Each row takes effect only by the owner's answer.

| Id | Accepted text | What changes | Recommendation | Trade-off |
|---|---|---|---|---|
| A1 | ADR 0021, Compliance: the hold on further app work | Lifted for the console's steps the owner approves in H1. Note below | Accept with H1 | Without it the build can't start |
| A2 | ADR 0008: the review queue is the only Phase 1 web UI | A scope note: the console is local MVP tooling, outside ADR 0008. Note below | Accept | ADR 0008 stays whole for the product. The other way is a superseding ADR, which would say the product's UI rule changed when it didn't |
| A3 | The foundation spec's §8.3: the console "writes nothing into a run folder" | From C2 an answer is written by the form helper's own function, called by the console's server. The console's own code still writes nothing | Accept with C2 | One check for both pages. The other way, the console copying the check, was rejected (the spec's F20) |
| A4 | AC-IB3.4 as built: a form's server stops after its own accepted submit | It also stops when its form was answered through the console | Accept with C2 | No listener left behind. A helper change |
| A5 | The intake form as built: `intake.json` is written by replace | A second approval is refused once the run has an approved intake | Accept with C3 | First answer wins for the approval too. It changes what a second click on today's page does: refused, where today the server is already gone |
| A6 | `intake.schema.json`: the approval's `channel` is one of three values | A fourth, `console_post` | Accept with C3 | The record says which page approved. The other way: reuse `http_post`, with no schema change and no way to tell the pages apart |

**A1, the note proposed for ADR 0021's Notes** (the date is the day of acceptance):

```text
Amendment note: <date> / agent, at ADR 0032's acceptance by the owner / the hold in Compliance ("before any further LDATm app work (UI, batch runner)") is lifted for the console of ADR 0032, for the steps the owner approved on that day; decision otherwise unchanged.
```

**A2, the note proposed for ADR 0008's Notes:**

```text
Scope note: <date> / agent, at ADR 0032's acceptance by the owner / "the only Phase 1 UI" and the rule against a second web client govern the product. The LDATm console of ADR 0032 is local MVP tooling on allowlisted open-source subjects, served on one Mac to one person, and is outside this ADR's scope, as ADR 0021 placed the Author app outside ADR 0001's. Decision unchanged.
```

## G. The device's ports (G0-b, then a)

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| G0-1 | **The finding, and the firewall.** The control port (8100) has a setting, `appium:wdaBindingIP`. The screen port (9100) has none in the installed driver. Turning the macOS firewall on is the owner's own action | Turn it on. Until then the console's page says the ports answer on the network | The firewall closes both ports to other machines. Whether a run is unaffected with it on is not proven here; one run after turning it on shows it |
| G0-2 | Set `wdaBindingIP` to `127.0.0.1` in the session capabilities (`intake_form.py`, `author_observe_act.py`), task `CN17` | Accept, and probe it yourself on the first session: `lsof` on port 8100 | Closes the control port whatever the firewall does. Cost: two helpers change, so an eval version starts (C1), and it is unproven until a live session. If "no", `CN17` is skipped |

## W. The model's text (G4-a)

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| W1 | **What C1 shows.** The events file gives each turn whole, when the model has finished it. Two ways to draw that: whole turns as they land, with "The model is working" between them; or the same with a short word-by-word reveal of text that is already complete, which is what the prototype you judged did | Whole turns | True to what the file gives, and nothing to build. The reveal is about 30 lines, shows text up to 1.2 seconds later than it could, and can be read as live when it isn't. With no answer, whole turns are built (`CQ-CN18`) |
| W2 | **True word-by-word text.** It needs partial text from each adapter, a third call on the trace sink (amends ADR 0028), and either an eleventh row type (amends ADR 0027) or an unsaved carrier. It clashes with the rule that keeps typed text out of the events file, so it would work only for runs the console started. It also changes the accepted spec of track A, step 2 (its L18) | Not in this unit. Decide after live runs in C1 show whether waiting for a whole turn is a problem | A unit of its own of two or three waves [estimate]. The spec's §3.2 holds the full finding |

## K. The look

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| K1 | **Sign-off on the look.** The spec adopts the design's tokens (its DR-CN9: 30 colour roles in light and dark, and the type, space, radius and time scales) and takes the look from these boards (its DR-CN10): `Main`, `ask-*`, `empty-*`, `running-*`, `live-wide`, `intake-*`, `review-*`, `pass-*`, the five `end-*`, `small-states`, `device-view`, `device-narrow`, `runs-*`, `model-text`, the seven `sheet-*`, `notes-interaction` | Sign off, by eye, on the boards | The build can check structure, contrast and layout rules. It can't check that the page looks like a board; that stays yours |
| K2 | The design folder and the design hand-off are in the main checkout and not in Git | Commit them yourself: the hand-off, the folder's README, its `gen/` sources and its boards | The spec carries what the build needs in text, so the build doesn't depend on this. Without the commit the boards exist on one Mac. Whether the docs lint accepts the folder as it stands was not checked |
| K3 | The layout's "iOS / Android" control becomes a label with the device's own words (`CQ-CN6`) | Accept | A run has one device, so there is nothing to switch, and the page then holds no platform's name |
| K4 | The design's four proposals. P1, one cost figure in the page: **no.** P2, Start switched off after an infrastructure stop: **no.** P3, a pinned "Needs you" bar on narrow screens: **no.** P4, the source order Needs you, Device, Timeline: **yes** | As marked | P1 is close to the cost graph you declined; the cost limit is in the ending's words. P2 needs a rule for switching it back on, and a start then fails at once and spends nothing. P3 changes what stays put, which the layout's approval didn't cover. P4 puts the form first for a keyboard and a screen reader |

## L. Packages and libraries

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| L1 | New packages and outside files: **none, in any step.** The gate's G7-a expected a small library when the forms move in | Confirm none | The draw-once rule for forms keeps the hand-written update code small. If you want the library anyway, it is `preact` 11.3.0 (MIT) and `htm` 3.1.1 (Apache-2.0), as two files kept in the console's folder at C3, with a note on ADR 0032 and a replan of waves 9 and 10 |

## E. The server's home (G8-b)

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| E1 | G8-b says the server moves into the TypeScript app when commands arrive. Read here as: the server stays in Python throughout, and at C4 it runs the TypeScript app's own `run` commands (`CQ-CN1`) | Accept the reading | The commands still end at the TypeScript runner, which was the gate's reason. Nothing is rewritten, and the forms' checks stay a function call away. The other way is a rewrite of the server and its tests at C4 for no new behaviour |

## C. Files the eval binding names, and the eval version

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| C1 | The helpers' folder is named by the eval binding, so these start an eval version: `author_forms.py` in waves 7 and 9; `intake_form.py` and `intake.schema.json` in wave 10; and, with G0-2, `intake_form.py` and `author_observe_act.py` in wave 1. No prompt, tool text or skill text changes. The console's own folder is not named by the binding | **One eval version, cut by you after wave 10.** If you make live runs between two of these waves, cut one then too | One version instead of four. Until it is cut, runs made on the changed helpers have no version of their own. Nothing a model reads changes, so the version marks a change in the forms a person sees |

## D. The owner's files, with the exact proposed text

| Id | File | Recommendation | Exact text, and trade-off |
|---|---|---|---|
| D1 | `.claude/launch.json` | Add one entry, after wave 6 | Below. Port 54714, because the main checkout's entry for the prototype holds 54713 |
| D2 | `.sdd/binding.toml`, line 9 | Add one command to `test_gate`, after wave 1 | Below. Until then each gate task runs the console's tests by their own command |
| D3 | The CI workflow | Add one step, after wave 1 | Below. Python and Node are already set up in that job. The viewer's tests still aren't in CI; that was offered on another sheet and not taken |
| D4 | The subjects workspace's `.eval/binding.toml` | No change | The console's files are read by no model |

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

| Id | Default taken | Recommendation | Trade-off |
|---|---|---|---|
| CQ-CN2 | The console's code lives in `tooling/ldatm-app/console/` | Accept | Beside the viewer, and outside the folder the eval binding names |
| CQ-CN3 | The console imports the viewer's readers and changes none | Accept | One reader of the events file. A change to the viewer's readers then reaches the console |
| CQ-CN4 | The run list holds the newest 100 runs and every run that needs a person | Accept | 351 run folders exist. An older ended run is found in the viewer |
| CQ-CN5 | A system notification names the run and the kind of wait, and holds no question text | Accept | Nothing from a run lands in the system's notification history. You open the page to read the question |
| CQ-CN7 | In C1 the console starts no form. It links to one that is already served and says so when it isn't | Accept | The console starts no process before C4. A form whose server is gone must be started the way it is today |
| CQ-CN8 | Before C4 the console doesn't resume a run after an answer. It says the answer is saved | Accept | Whatever started the run resumes it, as today. From C4 the runner's wait does it |
| CQ-CN9 | In C2 a review is sent with its three decisions and every item at the old form's default. Item-by-item choices arrive in C3 | Accept | C2 stays one wave for the page. Until C3 an item-by-item review is done on the old form, one click away |
| CQ-CN10 | The console has no secret-value box. It links to the intake form's own page for that | Accept | The console never carries a secret. Setting a secret stays a second page |
| CQ-CN11 | "You stopped it" is its own ending, not a failure. A review sent back is a failure | Accept | The run list's count of failures then means the test or the pipeline failed |
| CQ-CN12 | Start asks for no second click. Stop takes two | Accept | Nothing is spent before the intake approval that follows a start. A stop ends a paid stage |
| CQ-CN13 | The loop, model and caps last typed are kept in the browser's own store, and nowhere else | Accept | No file pins an agent or a model. Another browser starts empty |
| CQ-CN16 | A run's start is shown as a clock time | Accept | The design's own choice. "12 minutes ago" would need the page to redraw it |
| CQ-CN17 | A saved screenshot is never recoloured in dark mode | Accept | It is the record of what the agent saw |

## X. Beside this unit

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| X1 | The prototype under `tooling/ldatm-app/prototype/` and its launch entry | Keep until you have watched a live run in C1. Then removing it is yours | The build doesn't touch it. Two demo pages meanwhile |
| X2 | **Today's gap, found by reading:** the ask and review form, the intake form and the resolve studio don't check the Host name. A site that points its own name at this Mac could read a form page and its token | Add the check to `author_forms.py` in wave 7 and to `intake_form.py` in wave 10, as one more task each, by a replan. The resolve studio as a follow-up | About ten lines a helper, in files those waves already change, inside the same eval version. Not in the task list as drafted, because it is outside what this unit was asked for |
| X3 | Against the other units' drafts: no conflict found. Two points meet. Unit B's draft writes a runner error for a stop during the Author stage; the console shows "Stopped by you" from the stop request's time (AC-CN4.12), and still would if unit B later writes its own stop reason. Track A, step 2's L18 leaves streaming to this thread; W2 answers it | Confirm | No other unit's document is edited |

## U. What stays unproven

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| U1 | The Android device panel. Its adapters are designed and not built; nothing Android is installed | Build it when an emulator is on this Mac | The page itself holds no platform word, so only the server's adapter is missing |
| U2 | The page in Cursor's own browser | Open it there once after wave 6 | If its stream fails, the page falls back to plain requests every two seconds |
| U3 | Whether a sound or a notification shortens the wait | Compare the pause times of the first ten runs watched in the console with the 3.6-minute median | The signal is cheap to build. Its effect is a guess until then |
| U4 | The laid-out page. The gate checks structure, contrast and the stylesheet's rules. Positions at the three widths are checked only where a Chrome is installed, outside the gate. A screen reader's speech isn't checked at all | Look at the page at the three widths after wave 6, and try the keys | A browser-driving test package would close part of this and was rejected as a new package (the spec's F32) |
| U5 | Whether watching Live slows a run | Watch one run with Live on and one with it off | Live is off until picked and closes when the tab is hidden |
| U6 | `wdaBindingIP` and the firewall on a live session | Your probe of G0-2, and one run with the firewall on | Read from the driver's source only |
| U7 | Every part of the console on a live run | The first live run watched in C1 is the proof | The build shows the console on sixteen hand-written run folders |
