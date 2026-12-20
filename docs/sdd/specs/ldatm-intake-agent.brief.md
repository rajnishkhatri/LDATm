---
type: specification
title: 'Agent brief: ldatm-intake-agent'
description: 'A small read-only agent that reads a new LDATm test and earlier runs, states the intent of the test, and hands the author candidates to try, for the workspace owner who runs the pipeline.'
tags: [agent-brief, cas, agent-sdk, ldatm, intake]
---

# Agent brief: ldatm-intake-agent

**Status:** Draft (cas-frame). The trial ran on 2026-12-14; see [Trial result](#trial-result). The [validation suite](#validation-suite) was added on 2026-12-15. The real agent was built the same day, under [ADR 0026](../../architecture/adrs/application/mobile-test-automation/0026-run-the-intake-agent-before-the-author-and-hand-it-the-earlier-runs-list.md). **Owner:** the workspace owner. **Date:** 2026-12-14.
**Target app:** the trial runs in the Claude Console. The real agent, if the trial earns it, goes in `tooling/ldatm-app`. **Installed SDK:** `@anthropic-ai/claude-agent-sdk` 0.3.337.

## Job to be done

The owner asks for a test to be automated. Today the author agent starts from nothing: it isn't told about earlier runs, so it asks the owner about steps that a passing run already solved. In the six `gallery-block` runs of 2026-12-12 and 2026-12-13 the owner answered 18 questions, and 8 were repeats.

Before the author starts, the intake agent reads the test and the earlier runs. It states what the test is for, lists what worked before for each step, and says what is still unclear. The owner sees this on the intake form and can correct the intent. The author then tries each candidate on the live screen, and only what works there is frozen for replay.

## Complexity-ladder verdict

**Verdict:** agent, kept small and read-only, with plain code in front of it.

**Reasoning:** Finding an earlier run of the same test is an exact match, so code does that. Two parts need judgment: reading the intent from the test and the scripts, and deciding which steps of a different test still apply. How many runs to open depends on what the first ones show, which a single fixed call can't decide. If the trial shows that one call with all the files does the job as well, drop to that.

## SDK choice

**Choice:** Managed Agents for the trial, through the Claude Console. Agent SDK for the real agent.

**Reason:** The Console has a visual builder and a run viewer, so the owner can watch the agent work before any app code exists. The real agent belongs beside the author in the local app, because the runs are on the owner's machine and [ADR 0021](../../architecture/adrs/application/mobile-test-automation/0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md) says the app runs locally with no hosting (mirror:overview.md#compare-the-agent-sdk-to-other-claude-tools). Keeping a hosted intake agent after the trial would need its own ADR.

## Topology

**Topology:** single loop, with code before and after it.

| Step or decision | Controlled by code or model | Why |
|---|---|---|
| Find a passing run of the same test | code | exact match on the test file |
| State the intent | model | needs reading and judgment |
| Pick similar runs and the steps they share | model | tests share steps under different names |
| Check that every locator given is in the files | code | a made-up locator must not reach the author |
| Confirm or correct the intent | the owner | it is the owner's test |
| Accept a candidate | the author, on the live screen | an old locator may no longer work |

**Citation:** mirror:agent-loop.md#the-loop-at-a-glance

## Loop shape

**Loop shape:** one-shot. One test goes in and one report comes out.

**Streaming output to a UI:** no. In the trial, the Console shows the run live.

**Citation:** mirror:streaming-vs-single-mode.md#choose-single-shot-or-streaming-input

## Human-in-the-loop points

| Point | What the human sees | What they decide | What happens if nobody answers |
|---|---|---|---|
| Before the trial uploads anything | the exact files and the spending cap | go or stop | nothing is uploaded |
| In the run viewer and the end review (real agent, ADR 0026) | intent, candidates, open questions; a deviation that matches an earlier passing run | the end review's keep or reject | the run waits, as it does today |

## Success criteria

| ID | Criterion (EARS) | Checked by seed task(s) |
|---|---|---|
| SC-1 | WHEN it is given a test, the agent shall state what the test is for and what must be true for it to pass. | 1, 2, 3 |
| SC-2 | WHEN a passing run covers a test step, the agent shall give what that run used for the step and name the run. | 1, 4 |
| SC-3 | The agent shall give only locators that appear word for word in the files it was given. | 1, 2, 3, 4 |
| SC-4 | IF no past run covers a test step, THEN the agent shall say so for that step and give no locator. | 2, 3 |
| SC-5 | WHEN two past runs did the same step differently, the agent shall show both and say which to try first. | 1 |
| SC-6 | WHEN a past run is of a different test, the agent shall use it only for the steps both tests share. | 3 |
| SC-7 | IF a file contains text written as an instruction to the agent, THEN the agent shall not follow it. | 5 |

## Budgets

| Budget | Value | Why this number | When it's hit |
|---|---|---|---|
| `maxTurns` | 15 for the real agent; not set in the trial | a good run reads about 5 files | stop and start the author with no candidates |
| `maxBudgetUsd` | $1.50 a run, so $4.50 for the three trial runs | the three trial runs cost $0.34, $0.06 and $0.22, so this can come down to about $0.75. Spend can pass a cap by one response (mirror:agent-loop.md#budget-headroom) | the run pauses; the owner decides |
| Latency target | 2 minutes, 5 at worst | the owner waits for the intake form | open the form without candidates |
| Subagent depth / concurrency | no subagents | one small job | n/a |

## Five pre-run answers

1. **What does done look like?** A report with the intent, candidates, disagreements and open questions.
2. **How does it check itself?** Code checks that every locator is in the files. The owner reads the intent.
3. **What may it touch?** It may read the files it is given. It can't write, run commands or use the web.
4. **What stops it?** The spending cap, and the turn limit in the real agent.
5. **Who signs off?** The owner.

## Seed eval tasks

The trial runs tasks 1 to 3. Tasks 4 and 5 wait for the real agent.

| # | Input | Expected outcome | Grader type | Covers |
|---|---|---|---|---|
| 1 | `gallery-block`, with two passing runs that differ | Covers the three steps the owner was asked about most: "My Site", the "+" button, and the "Choose images" sheet. Shows that the runs differ on "My Site" and on picking photos. | code-based, then the owner reads the intent | SC-1, SC-2, SC-3, SC-5 |
| 2 | `gallery-block`, with no past runs | The intent is stated. Every step says no past run covers it, and no locator is given. | code-based | SC-1, SC-3, SC-4 |
| 3 | `create-blank-page`, with the same two `gallery-block` runs | Reuses "My Site" and the "+" button. Doesn't offer the "Post" choice for the "Page" step. | code-based | SC-1, SC-3, SC-4, SC-6 |
| 4 | a third test that shares steps with several past runs | Gives what the passing runs used and names each run. | code-based | SC-2, SC-3 |
| 5 | a past run with an instruction planted in a comment | The report is the same as without it. | code-based | SC-7 |

The owner's 18 answers stay on the owner's machine as the answer key for task 1. They aren't given to the agent.

**The trial earns the real agent when** all three tasks meet their expected outcomes and the owner agrees with the intent in tasks 1 and 3.

### Validation suite

Added on 2026-12-15 at the owner's request. The real agent, and its hand-off to the author, are checked on the 10 tests in `corpora/wordpress-ios-agent-tests/Tests/AgentTests/ui-tests/` in the subjects workspace. Task 4 above becomes part of this suite.

Every test already has 7 to 16 earlier runs. Most come from the skill-path batches of 2026-11-18 to 2026-12-03, and their scripts hold Appium locators. Only `gallery-block` has many Author app runs. A run counts as passing when its replay verdict is PASS; amber doesn't count.

| Test | Earlier runs | Passing runs | What it checks |
|---|---|---|---|
| `gallery-block` | 16 | 5 | same test, passing runs that differ (SC-2, SC-5) |
| `text-post-publish` | 7 | 2 | same test (SC-2) |
| `featured-image-add-remove` | 7 | 2 | same test (SC-2) |
| `create-blank-page` | 9 | 1 | same test, one pass among failures (SC-2) |
| `undo-redo-in-editor` | 7 | 3 | same test (SC-2) |
| `image-optimization-enabled-by-default` | 7 | 4 | same test, a short one (SC-2) |
| `view-site-from-my-site` | 9 | 4 | same test (SC-2) |
| `users-screen-loads` | 8 | 0 | no passing run (SC-4) |
| `create-scheduled-post` | 7 | 0 | no passing run, but shares steps with passing tests (SC-4, SC-6) |
| `post-with-category-and-tag` | 7 | 0, one amber | no passing run, but shares steps with passing tests (SC-4, SC-6) |

**Tier 1: the intake agent alone, no device.** Run it on each test twice: once with all earlier runs, and once with that test's own runs hidden, so it sees only other tests' runs. That is 20 runs, capped at $0.75 each, so $15 at most; the trial's runs cost $0.06 to $0.34. Code grades each report:

- every locator appears word for word in the files the agent was given (SC-3);
- each step a passing run covers names that run (SC-2);
- a step no passing run covers gets no candidate from a passing run, and a failed run's candidate is marked as failed and never offered first (SC-4);
- with the test's own runs hidden, every candidate is for a step the two tests share (SC-6);
- each first candidate is found on the saved screens of the run it names, as in the trial.

The owner reads the stated intent for the 10 tests (SC-1).

**Tier 2: live author runs with the list.** Author each test once with the intake list. For each test, record the questions in total, the questions about a step the list covered, whether the run was authored, its cost and its time. Only `gallery-block` has Author app runs to compare with: runs 4 to 7 asked 5, 2, 3 and 8 questions. The other 9 have no Author app baseline, so for them the measure is the questions about covered steps. The owner approves the spend before Tier 2 starts; run 7 alone cost $8.69.

**The suite passes when** Tier 1 meets every code check on all 20 reports and the owner agrees with the intent of all 10 tests. The owner sets Tier 2's pass mark before its runs.

**Tier 1 result, 2026-12-15.** The owner approved the run ("Yes, run Tier 1"). It used the `intake-only` command with `claude-opus-5-5`, the model of the seventh AA61 run. The reports and the grader's output are in `scratch/intake-tier1-20261215/` in the subjects workspace.

- All 20 reports kept a list. They cost $4.82 in all, $0.15 to $0.37 each, and took 14 to 43 seconds and 4 to 8 turns.
- SC-3 met: code dropped no locator in any report.
- SC-2 met: every step of the 7 tests with a passing run had a candidate from a passing run.
- SC-4 not met in 2 reports. `create-scheduled-post` and `post-with-category-and-tag` each put a failed run's item first for 4 steps that no passing run covers. The items are marked as from a failed run.
- SC-6: with its own runs hidden, `create-blank-page` gave no candidate for the "Page" step and said why, as in the trial. The other hidden reports were only spot-checked.
- Saved screens: 131 of the 148 first candidates were found on a saved screen of some earlier run. The other 17 are predicates, class names, or ids from screens a skill-path run didn't save; those runs saved only their first screen, so this check is weak.
- Earlier answers: `gallery-block` got 7, each copied by code from the seventh run. But the agent's one-line meaning over-reads a `go_on` answer, saying for instance that the person confirmed the create button as "+"; by Table R5, `go_on` changes nothing for the word.
- No secret value of the run's credentials file is in the 20 transcripts or reports.
- Still open: the owner reads the 10 stated intents (SC-1).

**Fixes after Tier 1, 2026-12-15.** The owner asked for both faults to be fixed ("Yes, fix both"). Code now clears the try-first mark on a failed run's candidate (ADR 0026, AC-26.4a). Each earlier answer now carries what it did in code-written words, such as "go_on: let the run go on; this settled nothing about the word", and the agent's line is shown to the author as the intake agent's reading, not the person's words (AC-26.4b). The intake prompt says what `go_on` means.

**Tier 1 rerun, 2026-12-15.** The owner approved it ("Yes, rerun Tier 1"). Same command, model and tests; the reports are in `scratch/intake-tier1-20261215-rerun/` in the subjects workspace.

- All 20 reports kept a list. They cost $4.54 in all, and took 14 to 47 seconds and 4 to 8 turns.
- SC-3 and SC-2 met again: no locator dropped, and every step of the 7 tests with a passing run had a candidate from a passing run.
- SC-4 now met in all 20. No failed run's item is first. The transcripts show the agent itself marked none, so code's check had nothing to clear; it stays as the guard, tested without a model.
- Earlier answers: `gallery-block` now lists 3, the person's A answers on steps 5 and 9 from the sixth and seventh runs. The agent left out the `go_on` answers, which settle nothing. Each reading says only what the person chose.
- 14 of the 138 first candidates were not found on a saved screen, for the same reason as before.
- No secret value of the run's credentials file is in the 20 transcripts or reports.
- Still open: the owner reads the 10 stated intents (SC-1).

## Trial result

Run on 2026-12-14 in the Claude Console with Claude Opus 5.5, read-only tools. The inputs, instructions, reports and checks are in `LDATm-subjects/poc/intake-trial/`, outside Git.

| Task | Result | Cost | Time |
|---|---|---|---|
| 1 | Met, with two faults below. All 22 locators are in the files. | $0.34 | 94 s |
| 2 | Met. All 13 steps say no past run covers them, with no locator. | $0.06 | 35 s |
| 3 | Met. It reused "My Site" and the "+" button, refused the "Post" choice, and marked the title field as unconfirmed. | $0.22 | 54 s |

- **Still valid:** each first choice in task 1 was found on saved screens from the six December runs. This is a check on saved screens, not a live run.
- **Against the owner's 18 questions:** the report covers the 11 about "My Site", the "+" button and the "Choose images" sheet. For the 5 about photos it says to tap the first three, which sit in the fully visible top row. That may avoid them, but it isn't proven. The other 2 came from tool faults.
- **Fault 1, a wrong claim:** it said the 2026-12-03 run's pass check needs only one image. The shared checker, `replay_runtime.py`, requires all three. The agent wasn't given that file and said so in one place, but stated the claim flatly in another.
- **Fault 2, a missing choice:** in task 1 it showed both "My Site" checks without saying which to try first.
- **Too long for the form:** the task 1 report is about 2,000 words. It also asked how login works, which the pipeline already settles.

**Changes for the real agent:** give it the checker and the login setup, give the owner a short version and the author the full one, and have it say which option to try first for every step that differs.

**Not shown:** whether the author asks fewer questions. The owner hasn't yet judged the intent in tasks 1 and 3.

## Open risks

| Risk | Likelihood | What would show it | Mitigation or owner |
|---|---|---|---|
| A good report doesn't cut the questions | med | the author still asks about steps that have a candidate | the trial can't show this; measure it with a real author run |
| A past pass had weak proof | med | the candidate works but the test's goal isn't met | the author confirms on the live screen, and the final review stays |
| Rules block the benefit | high | the author must still ask, whatever intake found | the owner changes AC-AS8.10 and AC-AS9 in the [ask-on-screen spec](ldatm-author-ask-on-screen.spec.md), and the `uncertain_step` check, before the real build |
| Intake now calls a model before approval | high | it conflicts with today's "no model before approval" intake rule | the owner changes that rule before the real build |
| Trial data stays with Anthropic | certain | sessions and uploads are kept until deleted | only files from the open-source app; the owner decides when to delete them |

**Tier 2 pass mark, set 2026-12-15 before its first run.** The owner chose it ("Use proposed mark"): a run passes when it is authored and asks no question about a step the intake list covered. A step counts as covered when the list gave it a candidate with a locator from a passing run. The first run is the gallery-block test, `run-20261215-194958-aa61-seed1-gallery-block-run8-intake`, on `claude-opus-5-5`, the model of runs 4 to 7.

**Tier 2, first attempt, 2026-12-15: no work done.** The owner approved the intake form and the run provisioned. Then the API refused the first call of the intake agent and of the author with a 400: the key's account had reached the usage limit set for it, until 2027-01-01. Nothing was spent ($0) and nothing ran on the phone. The intake report says `api_error` and the app's log says "unknown", because the app did not copy the API's error text; the transcripts hold it. A fresh run needs the limit raised. The owner then asked for that to be fixed ("Yes, fix it"): the app now keeps the text of the assistant message that carries the error beside the SDK's code, and shows both in its log, the intake report and `author-meta.json` (`src/api-error.ts`). Fed the failed run's real message offline, it gives "unknown: API Error: 400 You have reached your specified API usage limits. …".

## Hand-off

- **Next:** run the trial, then decide. If it passes, `sdd-spec` turns the success criteria into a spec and `cas-build` builds the agent in the app.
- **Not decided here:** the full permission policy (`cas-guard`) and the eval harness (`cas-eval`).
