---
type: research
title: 'Quick spike: intent-based screen sync, assist steps and human review for the Author agent (S1 to S6)'
description: >-
  Notes-only spike after AA60's two live attempts. For each of six decisions
  (wait for the target screen with the in-progress query optional; intent
  judgment and a mid-run ask with a proposal; conditional assist steps that
  replay deterministically; a deviation review gate; a false-pass guard;
  measurement) it gives two or three options, trade-offs and a recommendation,
  checked against the code, the specs, the AA60 recorded screens and a census of
  every recorded screen. Then the spec and ADR impact, the owner's open
  questions and a route into sdd-spec. Indicative OSS evidence only. The
  owner's direction of 2026-12-09 is recorded in section 11.
tags: [research, spike, mobile-test-automation, ldatm, author, synchronization, human-in-the-loop]
---

# Quick spike: intent-based screen sync, assist steps and human review for the Author agent

**Date:** 2026-12-09. **Indicative OSS evidence only — never ADR 0018 gate-2 evidence.** Notes only: no code, spec or task changed, no simulator, Appium, launcher or model run. The owner chooses; this note recommends.

**Inputs.** The handoff [`../sdd/plans/ldatm-author-intent-sync-spike.handoff.md`](../sdd/plans/ldatm-author-intent-sync-spike.handoff.md) (the owner's four changes and the confirmed answers). The external research [`mobile-test-automation-ldatm-intent-sync-external-research.md`](mobile-test-automation-ldatm-intent-sync-external-research.md), cited below as "research §n". The two AA60 run folders and a census of every recorded screen, all outside Git under `~/Documents/LDATm-subjects/runs/`, read with two throwaway probes in the session scratchpad. Method: `sdd-brainstorm` (premises audited first, every hypothesis checked against files), with `cas-guard` for arm C's human channel and the SDK docs mirror at `docs/reference/claude-agent-sdk/` (retrieved 2026-12-08; installed SDK 0.3.337, bundled Claude Code 2.1.337).

## 1. Bottom line

> **The owner's direction, 2026-12-09, is in [§11](#11-the-owners-direction-2026-12-09).** It changes S1, S2, S3 and S4 and adds a provenance seal. The table below is the recommendation as first written.

| # | Decision | Recommendation | Why, in one line | Seam |
|---|---|---|---|---|
| S1 | Wait for the target screen | **S1-A: an arrival anchor on every navigating step**, named by the agent after it sees the screen, checked by `stamp` on the recorded screens and waited for at replay. The in-progress query becomes optional: checked only when declared. | Condition waits are the best-evidenced fix for the largest flake class (research §3, §8). All 31 recorded navigating taps had a deterministic anchor. | ⚠️ stamped template and replay evidence |
| S2 | Intent judgment and the mid-run ask | **S2-A: one helper-served ask form, token-bound, the same on all three arms**, opened only when the answer changes what the agent does next. Everything else is a flagged judgment for S4. | One recorded evidence shape on every arm; arm C needs a seventh tool, not a mode change. | ⚠️ helper beyond AC-AA0.2; arm C policy |
| S3 | Assist steps | **S3-C now (prevent, don't assist) and S3-A specified but built behind a data gate**: authored, guarded dismiss or skip steps only where one was observed while authoring. "Wait" folds into S1. No retry kind. | 0 alerts, 0 spinners, 0 nags in 390 recorded screens. A conditional step reverses signed AC-SA1.5. | ⚠️ AC-SA1.5, IR opcode, ADR 0016 |
| S4 | Deviation review | **S4-A: an authoring-time review form on the served-form token**, only when the authored steps differ from the prose. Approve → `authored`; reject → `attempted_and_failed`, `review_rejected: <reason>`. | It is the "interactive review loop" the hardening spec deferred to a follow-up spec and ADR. | ⚠️ new spec + ADR |
| S5 | False-pass guard | **S5-A: deterministic guards plus a final human call.** No model judges anything at replay. F02 and F05 become must-fail fixtures. | Of the runs the best published mobile judges call successful, about 4–14% are failures (research §6). F05's run already passed on a blank screen. | rides S1 and S4 |
| S6 | Measurement | **Offline first**: anchor coverage, must-fail fixtures, deviation census, interruption census, replay arrival race. **Live later**: pass^k over N ≥ 20 replays, asks and human minutes per run. | Ten clean replays still allow a 26% per-run failure rate (research §8). | none offline |

**The one surprise worth leading with.** The owner's item 3 ("if this alert appears, dismiss it" at replay) is a conditional branch. Signed criterion AC-SA1.5 in [`../sdd/specs/ldatm-author-seam-a-carry-forward.spec.md`](../sdd/specs/ldatm-author-seam-a-carry-forward.spec.md) says a guard "MUST NOT skip the step or take an else branch". Assists at replay need that criterion reversed on purpose, with the reason recorded. Nothing in the recorded screens yet shows the surprise they would handle.

## 2. Premise audit

| # | Premise (from the ask and the handoff) | Status | Evidence |
|---|---|---|---|
| P1 | The in-progress query tripped both rule versions. | **partly** | Attempt 1: yes. The rule before `CQ-AA16` wanted both queries on the pre-tap screen, and the model's in-progress `Posts` is a row of the signed-in screen. Attempt 2 failed on the login profile, an unrelated setup slip. |
| P2 | Today's settle does not wait for the next screen. | **verified** | `run_act` ([`author_observe_act.py`](../../tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py) line 414) polls only the tapped control: `present` (still unique on 2 polls) or `departed` (absent on 2 visible polls). It never looks at what arrived. |
| P3 | Spinners, alerts, nags and onboarding screens occur in this pipeline. | **spinner verified; the rest unverifiable now** | F02 ("Image upload never finishes") is a human-coded endless spinner. But 0 of 390 recorded page sources show a visible alert, activity or progress indicator, or nag button (§3.2). Observes are taken after settle, so a short spinner is invisible by construction. Latent cause: sessions run with `no_reset` true and "No auto-accept and no extra permission capability" ([`intake_form.py`](../../tooling/ldatm-skills-bundle/_ldatm/intake_form.py) line 1393). |
| P4 | A fixed text match can't name the target screen. | **verified** | Seed 8 expects "the My Site screen". The string "My Site" is in none of the 14 AA60 captures, and no tab bar node is listed. The signed-in screen is recognisable only by `site-title-button`, the `Blog Details Table` and the like. |
| P5 | A deviation verdict with a token-bound review already exists. | **verified** | `review_ok` and `outcome_of` in [`replay_runtime.py`](../../tooling/ldatm-skills-bundle/_ldatm/replay_runtime.py) (lines 240–303): amber becomes `pass_with_deviation` only with a reviewed flag, a non-empty justification and a token the run's gate verifies (AC-H3.3). |
| P6 | An interactive review loop exists to reuse. | **refuted** | [`../sdd/specs/ldatm-pipeline-hardening.spec.md`](../sdd/specs/ldatm-pipeline-hardening.spec.md) line 82 defers "the interactive post-run deviation-review UI/loop" to a follow-up spec and ADR. Only the verdict support and the token-bound flag were built. S4 is that follow-up. |
| P7 | Arm C has no human channel during a run. | **verified** | `permissionMode: "dontAsk"`, a closed-set `PreToolUse` guard with `onFailure: "block"`, six tools ([`../../tooling/ldatm-app/src/options.ts`](../../tooling/ldatm-app/src/options.ts)). The AA43 policy row "Human approval: none" ([`../sdd/plans/ldatm-author-agent.permission-policy.md`](../sdd/plans/ldatm-author-agent.permission-policy.md)). |
| P8 | Arms A and B can already ask the human. | **verified, with a gap** | They run in a host chat. The answer is not bound to a token and not recorded in the run folder, so an agent can write "the user approved" with nothing to check. |
| P9 | Making the in-progress query optional is a helper-only change. | **refuted** | Replay's AC-OA6.4 adds the gap `no_in_progress_negation` to any completion claim without a true negation (`_in_progress_gap`, `replay_runtime.py` line 109), which turns a pass into a fail. Optional needs a replay-runtime change, an ⚠️ Ask-first seam. |
| P10 | A screen-judgment false pass has already happened. | **verified** | `run-20261118-121627-10-view-site-from-my-site` is an example of F05 ("View Site shows a blank screen") and of F04 ("Pipeline verdict disagrees with the run", now fixed). Its `verdict.json` says `PASS`. |
| P11 | Replay waits for the finished query after the tap. | **refuted** | The emitted script waits for the step's own control before the gesture (`_poll_unique`, [`author_stamp.py`](../../tooling/ldatm-skills-bundle/_ldatm/author_stamp.py) line 504). After `perform_step` (line 713) it reads the page once (line 721) and checks the finished query on that one read (`note_evidence`, line 627). Arrival at replay rests on WebDriverAgent's own idle wait. |

P11 is a finding the handoff did not ask for. A single read right after a tap is the async-wait shape that research §3 and §8 name as the largest flake class. S1-A closes it.

## 3. What the recorded screens show

### 3.1 AA60, attempts 1 and 2

Both attempts captured the same seven screens (`sources/observe-0001.xml` to `observe-0014.xml`):

| Observe | Screen | Rows that identify it | Note |
|---|---|---|---|
| step 0 | prologue | `Prologue Self Hosted Button` ("Enter your existing site address") | |
| steps 1–2 | site address | `TextField` "Site address", `Site Address Next Button` | Typing adds "Clear text", which shifts candidate ids (`c29` → `c30`). |
| steps 3–5 | credentials | `TextField` "Username", `SecureTextField` "Password", `Continue Button` | Shares the navigation bar "Log In" with the site-address screen. |
| step 6 | signed in ("My Site") | `site-title-button` ("LDATm Localhost Test Site"), `Blog Details Table`, `floatingCreateButton` | No "My Site" text, no tab bar node. |

- Every act committed in 2 polls, with settle waits of 1.2–4.2 s and no deadline hit. Navigating taps settled `departed`; typing settled `present`.
- Page-source reads took 0.96–1.45 s each after the first (5.1–5.2 s), so polling is already coarse.
- In both attempts the first act on step 2 was refused in 0.0003 s: the model acted before observing step 2. The observe-before-act rule held.

**The arrival-anchor probe.** A row qualifies as an arrival anchor when it is visible, not a keyboard key, unique on the screen after the tap, and absent from the step's own screen.

| Step | Gesture | Settle | Arrival anchors | Rejected (also on the step's own screen) |
|---|---|---|---:|---|
| 0 | tap | departed | 15 (e.g. "Site address") | `WordPress` (the app node) |
| 2 | tap | departed | 14 (e.g. "Username", "Enter your account information …") | navigation bar "Log In", `Continue Button`, "Log In" button |
| 5 | tap | departed | 49 (e.g. `site-title-button`, `Blog Details Table`) | `WordPress` |
| 1, 3, 4 | type | present | only side effects ("Clear text", keyboard "continue") | — |

Two things follow:
- The "absent on the step's own screen" rule throws out the shared "Log In" bar by itself. A non-distinguishing anchor can't pass.
- `departed` is already a deterministic "this step navigated" signal. No per-step navigation flag is needed, which is the answer `CQ-NS1` gave in [`../sdd/specs/ldatm-author-navigation-settle.spec.md`](../sdd/specs/ldatm-author-navigation-settle.spec.md).

### 3.2 Every recorded screen

| Probe | Result |
|---|---|
| Page sources | 390 files from 271 run folders (334 run folders exist; older runs kept no page source) |
| Visible `XCUIElementTypeAlert` | 0 |
| Visible activity or progress indicator | 0 |
| Visible `XCUIElementTypeSheet` | 9, all the test's own "Choose audio" sheet |
| "Not now", "Allow", "Skip", "Got it", "Maybe later", "What's New", "Welcome", "Get started" | 0 |
| Committed acts across every `author-steps.jsonl` | 50: 31 `departed`, 9 `present`, 10 with no outcome (runs before AC-NS1) |
| Departed taps with an arrival anchor | **31 of 31**, all on the `id` rung |

**Limits.**
- The 31 taps come from 6 runs, and most of them are login flows on one app.
- The census sees only post-settle screens from runs that reached observe.
- Treat both as "no recorded demand", not "no demand".

## 4. The six decisions

### S1 — Wait for the target screen (item 1)

**What to settle:**
- how the expected next screen is stated, and who checks it;
- the timeout;
- the in-progress query made optional;
- what happens to SC-9, AC-OA6.1/6.5 (`CQ-AA16`) and AC-NS1.

| Option | How it works | For | Against |
|---|---|---|---|
| **S1-A Post-hoc arrival anchor** | Settle stays as today (AC-NS1). The agent observes the screen the tap led to, judges it against the prose, and names an `arrival_query` in the plan: one row unique there and absent from the step's own screen. That is the finished half of today's pair, now on every `departed` step. `stamp` checks it on the recorded observes. Replay waits for it after the gesture, bounded by the step's deadline, and fails at the bound. The in-progress query is optional: checked only when declared. | The model names rows it has already seen, so nothing is guessed. Arrival is decided by code, as ADR 0014 wants. It can be checked offline (31/31). Closes the P11 race. Condition waits are the best-evidenced sync fix: in Luo et al., `waitFor` removed flakiness in 23 of 42 fixes and sleeps in 0 of 20 (research §3). | One more plan field per navigating step. A distinguishing anchor can still be chrome rather than content (F05), so S5 and S4 need to catch that. Changes the stamped template and replay evidence (⚠️). |
| **S1-B Pre-declared target** | Before acting, the agent writes the screen it expects and predicted anchor rows. Settle waits for them, and asks on a miss. | Literally "wait until the intended screen appears", at authoring time. | It predicts rows nobody has seen. On AA60 a predicted "My Site" row would time out every time and force an ask. More model turns. Changes the helper's settle loop, beyond AC-AA0.2. |
| **S1-C Screen signature** | The helper hashes the set of ids on the screen after the tap; replay compares hashes. | No model choice. | The best near-duplicate detector reaches F1 0.60 on the web, and thresholds don't carry across apps (research §6). The prior study's double bind: text-free signatures merge distinct screens, and text-full ones split on data. On iOS `name` equals the label when no id is set. |

**Recommendation: S1-A.** Making the in-progress query optional is also what the evidence favours. A "spinner gone" check passes on any outcome once the spinner stops, including an error screen, while a target-state check fails closed on the wrong screen (research §3).

Also record a one-line intent note per navigating step, of the form "This is the X screen because rows Y and Z appeared". It is not a gate; it feeds S2 and S4.

**Timeout and back-off:**
- Keep `min_polls` 2 and the 15 s default deadline. Each poll already costs about 1 s, so exponential back-off adds nothing.
- A step may declare a longer deadline for a known slow operation, such as an upload, up to a stated cap. The reviewer sees it.
- Never shorten a timeout by the time since the last interaction; [`o7-agents-md-external-research.md`](o7-agents-md-external-research.md) §6 names Maestro's version of that as an anti-pattern.
- Never pass silently at the bound. Maestro's `waitForAnimationToEnd` does that (research §5).
- Replay uses the authored deadline.

**What changes:**

| Rule | Change under S1-A |
|---|---|
| Brief SC-9 | The finished query (the arrival anchor of the terminal step) names a row shown only after the operation finishes. The in-progress query is named only when an observe actually shows a progress row. |
| AC-OA6.1 and AC-AA7.2 (`CQ-AA16`) | The pair becomes "arrival required, in-progress when declared". The screen rules for each half stay as amended on 2026-12-08. |
| AC-OA6.4 (replay) | `no_in_progress_negation` applies only when an in-progress query was declared. ⚠️ replay runtime. |
| AC-OA6.5 and AC-AA4.4 | The prose and prompt restate the above. |
| AC-NS1 and AC-NS2 | Unchanged. `departed` still commits, and `stamp` still recovers the selector from the screen before the tap. |
| New | `arrival_query` on every `departed` step: plan schema (AC-AA4.3), the `stamp` check, and the replay wait after the gesture. |

AA60 under S1-A: steps 0, 2 and 5 each have anchors (§3.1). Step 5's `site-title-button` holds without any in-progress query, so attempt 1's failure class disappears whichever in-progress row the model picks.

### S2 — Intent judgment and the mid-run ask (item 2)

**What counts as ambiguous.** Use triggers code can see, not the model's stated confidence. Research §7: models misjudge when to ask. One never asked; another asked needlessly 95% of the time. KnowNo-style calibrated asking needs calibration data this project doesn't have.

| Trigger | Mid-run ask, or a flagged judgment for S4? |
|---|---|
| T1 No distinguishing row after the tap, or the settle deadline hit | ask |
| T2 A new alert or sheet node the plan didn't name | ask |
| T3 The agent would add an assist, or skip or reorder a prose step, for the first time in the run | ask |
| T4 The agent itself is unsure | ask (always allowed) |
| T5 The prose's target name matches no row (AA60's "My Site") | **flagged judgment**: the run carries on with the agent's anchors and reason, and S4 reviews it |

The rule behind the split: ask mid-run only when the answer changes what the agent does next. That keeps asks rare. Approval prompts on routine calls get approved unread, a workspace method that `cas-guard` applies. In research §7, Magentic-UI asked in about 10% of tasks.

**What the person sees** (a proposal, KnowNo-style, with a "none of these"):
- the prose step;
- the agent's sentence and reason ("I think this is the signed-in My Site screen, because `site-title-button` and the `Blog Details Table` appeared after Continue");
- the distinguishing rows, highlighted;
- optionally a screenshot (about 0.08 s each in the MVP replays);
- four choices:
  - **A** accept the proposal;
  - **B** right screen, but use another anchor (pick a row);
  - **C** wrong screen: stop, `attempted_and_failed`;
  - **D** free text, which is recorded verbatim.

| Option | Mechanism per arm | For | Against |
|---|---|---|---|
| **S2-A One helper-served form** | A helper subcommand serves a local form with the `intake_form.py` serve/wait machinery and a one-time token (AC-H4.1). It blocks until answered or timed out, and appends an `ask` record (proposal, choice, token, latency) to `author-steps.jsonl`. Arms A and B call it through the skill. Arm C gets a seventh tool, `ask`, that spawns it. | The same recorded, token-bound evidence on every arm, with no pinned agent. Arm C stays in `dontAsk`: a pre-approved MCP tool runs, and its handler waits on the form. The same form serves S4. | A helper change beyond AC-AA0.2 (⚠️). The Appium session idles while the person answers, so the session's idle timeout (`newCommandTimeout`) must outlast the ask (check before building), and the stop-loss clock keeps running. A same-host agent could still answer its own form: `CQ-H3` accepted this as raising the bar, not a cryptographic guarantee. |
| **S2-B Each arm's native channel** | A and B ask in the host chat. Arm C uses `canUseTool` with `AskUserQuestion`. | No helper change. `AskUserQuestion` is built for multiple choice (1–4 questions, 2–4 options each; mirror `user-input.md`). | `dontAsk` denies `AskUserQuestion` and never calls `canUseTool` (mirror `permissions.md`, steps 3 and 6), so arm C must move to `default` mode with allow rules: every row of the AA43 policy approved on 2026-12-08 changes. Three different evidence shapes. Chat answers aren't bound or recorded. |
| **S2-C Arm C defer and resume** | A `PreToolUse` hook returns `defer` on the ask. The result ends with `stop_reason` `tool_deferred` and a `deferred_tool_use`; the runner persists `session_id` and resumes later (mirror `hooks.md`, `typescript.md`). Works in `dontAsk`. | The process can exit while a person takes hours. | The device and app state can't be persisted: the screen must be observed again on resume, and the Appium session may be gone. Code before the pause runs again on resume (research §7). Arm C only. |

**Recommendation: S2-A.**
- Ask timeout: a fixed default, for example 10 minutes. When nobody answers, fail closed as `attempted_and_failed`, `ask_unanswered`, and never assume yes.
- Cost per ask: one extra model turn plus the person's time. Human latency dominates and is unmeasured (S6).

**Arm C policy change under S2-A:**
- a new row: `mcp__ldatm__ask`, allow;
- the "Human approval" row becomes "helper-served form, token-bound";
- the closed-set guard grows to seven names;
- the probe gains one allowed and one altered input.

That change goes through `cas-guard`'s seven steps and a newly approved table. This spike edits nothing.

### S3 — Assist steps (item 3, including replay)

**Kinds:**
- **Wait**: already S1's bounded arrival wait, which fails at its bound. That is safe: an endless F02 spinner still fails.
- **Dismiss**: tap an exactly labelled button on an exactly identified alert or sheet.
- **Skip screen**: tap an exact "Not now"-type control on an identified interstitial.
- **Bounded retry**: excluded. It is rerun-to-pass. At Microsoft, a longer timeout was not the real fix in 4 of 5 cases. In Chromium, tests that had flaked triggered more than a third of real regression faults (research §8).

**How an assist would be written.** A guarded step in the plan and IR:
- `kind: assist`, with `assist` set to `dismiss` or `skip`;
- an exact `trigger` (element type and row);
- an exact tap target;
- a position ("before step N");
- `max_firings: 1`;
- the observe it was seen on;
- the agent's reason.

Only an assist actually observed while authoring may be written; no speculative assists. At replay, with no model: read the page before step N. If the trigger is present, tap the exact target and log `assist_fired`; otherwise log `assist_skipped`. This is a branch, so it reverses AC-SA1.5 and adds an opcode to ADR 0016's closed set (its conformance corpus covers "sync/timeout behaviours").

| Option | For | Against |
|---|---|---|
| **S3-A Authored guarded assists at fixed positions** (seen while authoring, approved in S4) | What replays is what was reviewed. Exact triggers. Counted. | Reverses AC-SA1.5. New opcode. Doesn't cover a surprise first seen at replay. |
| **S3-B Global allow-listed interruption handlers**, checked before every step (like Appium's `autoClickAlertSelector`, but with exact labels) | Covers surprises not seen while authoring. | They fire anywhere, so they hide most. Appium's auto-accept has been reported pressing the wrong button, and a selector that matches nothing silently falls back to a default button (research §4). The defect-hiding rate is unmeasured. |
| **S3-C Prevent instead** | Provision pre-grants permissions (`xcrun simctl privacy`, or `appium:permissions` on the simulator), seeds state and fixes the reset policy. Any surprise at replay fails with evidence for triage. Strongest repeatability, no branch, no reversed criterion. This was the earlier brainstorm's choice (#13). | Doesn't meet the owner's "assist at replay". A server-driven nag that can't be prevented fails the run. |

**Recommendation: S3-C now; S3-A specified and gated.**
- **Now:** pre-granting permissions at provision is cheap. Write S3-A's schema and limits into the spec.
- **Build S3-A when:** the first real interstitial is measured, and the owner has reversed AC-SA1.5.
- **A candidate live case for later:** reset a permission the app asks for (`xcrun simctl privacy … reset`) before a test that uses it. Whether this app then prompts must be checked first.

**Limits for S3-A:**
- dismiss or skip only;
- exact element type and label for the trigger, and an exact tap target;
- no typing;
- no destructive or data-changing label (delete, publish, purchase);
- a permission prompt gets the choice the test's intent needs, recorded as such;
- at most one firing per assist and three assists per test;
- never triggered by error text: the reviewer confirms in S4 that the trigger is not a product error;
- the bound never exceeds the step's deadline.

**Logging and verdict:**
- assists appear in `author-steps.jsonl` and in the IR;
- replay logs record fired or skipped;
- the verdict counts firings, and an approved assist that never fires in k replays is reported.

Owner question Q5 asks whether an approved assist that fires counts as **pass with a count** (recommended, to avoid reviewing every run) or as **amber**.

### S4 — Deviation review (item 4)

**How authored steps are compared with the prose:**
- Each plan step gains `prose_ref`, the prose step numbers it implements, or an empty list for an assist. The agent proposes it; `finalize` checks it by code.
- A prose step that no `prose_ref` names counts as skipped.
- An authored step with an empty list counts as added.
- A `prose_ref` that goes backwards counts as reordered.
- Flagged judgments are added to the list too:
  - T5 intent calls;
  - asks and their answers;
  - weaker rungs;
  - login-profile substitution.

On AA60 attempt 2 the list would have read "prose steps 4–6 replaced by the login profile's setup", which is the slip a reviewer should catch.

**What the reviewer sees.** Every authored step beside its prose step, with deviations highlighted. Unchanged steps are shown too, because reviewers shown only flagged items look only there (research §7). For each deviation:
- the prose step;
- the authored step;
- the distinguishing rows before and after;
- the arrival anchor;
- the agent's reason;
- any ask and answer.

A run with no deviations skips the review entirely.

**Outcomes:**
- **Approve:** `finalize` writes `authored` with a `review` object (reviewer, token, a decision per deviation, justification).
- **Reject:** `attempted_and_failed`, `failure_reason` `review_rejected: <the reviewer's reason>`. The reason must be non-empty.
- **No answer:** `review_unanswered`.

| Option | For | Against |
|---|---|---|
| **S4-A Authoring-time review form** on the served-form token (AC-H4.1), with AC-H3.3's non-empty-justification rule | Approval is what makes the test `authored`, as the owner asked. Reuses the binding the Glance already has. It realizes the review loop the hardening spec deferred. Shares S2-A's form. | A new spec plus an ADR (the deferral says so). A new helper path in `finalize`. |
| **S4-B Reuse `pass_with_deviation` at replay** | Already built. | The test becomes `authored` before anyone approves it. Approval binds to each run's gate token, so review repeats per run. Amber noise. |
| **S4-C Review in chat or a pull-request diff** of `author-plan.json` | No build. | Not bound, varies by arm, not in the run folder. The agent relays the approval, which is close to approving on the human's behalf. |

**Recommendation: S4-A**, only when deviations exist. A candidate addition, deferred: BrowserStack's practice of one model-free replay after approval, where a step that needs help again shows the authoring was wrong (research §7). LDATm's replay stage already plays that role, after `authored`.

The evidence for keeping review small and pointed (research §7):
- Reviewers given an AI review only looked where it pointed and found no more serious issues.
- Katalon lets a heal run but changes the stored locator only on Approve, and keeps Verify and Wait steps out of healing because healing them "may lead to false positives".

Confirm with the owner that "commit" means `status: authored`, as `finalize` writes today, not a git commit (Q1).

### S5 — False-pass guard (the owner's answer 3)

| Guard | Mechanism | Catches |
|---|---|---|
| G1 | The arrival anchor must be unique on the screen after the tap and absent from the step's own screen (code) | Non-informative anchors such as AA60's shared "Log In" bar |
| G2 | The terminal anchor must prove content, not chrome. Prefer a row whose text is test data from the prose (site title, post title). Flag a chrome-only terminal anchor (navigation bar, page title, a button that a blank page also has), and the reviewer confirms. | F05: a View Site screen whose frame appears while the content is blank |
| G3 | Waits fail at their bound, never pass silently. No retry kind. | F02: an endless spinner |
| G4 | Assists are exact, observed while authoring, approved, counted, and never triggered by error text | A dismissed "upload failed" alert |
| G5 | Every judgment, assist and ask is a flagged deviation with its evidence. The human's call is final. Nothing self-promotes (AC-H3.3 precedent). | The agent overruling the prose |
| G6 | No model at replay. While authoring, the model proposes and code decides arrival (ADR 0014; ADR 0016). | Judge error. Of the runs the best published mobile judges call successful, about 4–14% are failures, and agents' own "done" claims were premature up to 0.49 of the time in SPA-Bench (research §6). |
| G7 | Must-fail fixtures, offline: an F02-like page where the in-progress row never leaves, an F05-like page where only chrome remains, AA60 with the anchor removed | Regressions in G1–G3 |
| G8 | Triage each failure on its own, never per test as "flaky" | In Chromium, labelling a test flaky would wave through about 76% of fault-triggering failures; judging each failure cut that to 20.3% (research §8) |

| Option | For | Against |
|---|---|---|
| **S5-A Deterministic guards plus the human** | Matches ADRs 0014 and 0016. No added model cost. | G2's content-versus-chrome call is partly human. |
| **S5-B Add a second-opinion model judge while authoring** | Might catch a bad anchor before a person sees it. | One extra model call per step. Judges wrongly accept 4–14%. Errors correlate when both calls use the same model family. It adds nothing at replay. |
| **S5-C A model or vision judge at replay** | Could check pixels. | Breaks ADR 0016's model-free replay. Rejected. |

**Recommendation: S5-A.** Revisit S5-B only if S6 shows asks or review load too high.

### S6 — Measurement

| What | When | Metric | Status |
|---|---|---|---|
| M1 arrival-anchor coverage over recorded observes | offline, now | share of `departed` steps with a distinguishing anchor (no anchor forces an ask) | **31/31 measured here** (6 runs; login-heavy) |
| M2 must-fail fixtures (G7) through `stamp` and the replay evidence functions | offline | false passes caught: must be k of k | proposed |
| M3 deviation census: prose against existing plans | offline | deviations per test, which is the review load | proposed |
| M4 interruption census | offline, again after any reset or permission change | alert, spinner and nag share of screens | **0 of 390 measured here** |
| M5 replay arrival race: tests whose terminal finished query was absent on the single read, from `replay-log.jsonl` and `failure-sources/` | offline | how often P11 bites today | proposed |
| L1 repeatability | live, owner-approved | pass^k over N replays per test, with and without the arrival wait; flake rate as pass/fail flips on an unchanged build | later |
| L2 human cost | live | asks per run, minutes per ask, minutes per review | later |
| L3 seeded defects | live | F02-style seeded failures caught | later |
| L4 silent alert handling | live, one probe | whether XCTest's built-in interruption handler dismisses alerts during WebDriverAgent taps; nobody documents this (research §4). If it does, some alerts vanish in every run with no record. | later |

**How N bounds the per-run failure rate.** Zero failures in N replays bounds it, at 95%, to about 25.9% at N = 10, 13.9% at N = 20, 9.5% at N = 30 and 3.0% at N = 100. Research §8 adds that catching a 1% flake needs about 300 runs. N = 20 matches the MVP rehearsal precedent ([`mobile-test-automation-mvp-results.md`](mobile-test-automation-mvp-results.md)). Report pass^k (every one of k trials passes), not pass@k.

## 5. How the pieces fit

| Track | Contents | Depends on | Seam |
|---|---|---|---|
| **Do regardless** | M1–M5 offline. Confirm Q1. Record the AC-SA1.5 conflict. | — | none |
| **Slice 1: arrival** | S1-A, S5 G1–G3 and G7, in-progress optional | — | ⚠️ stamped template and replay evidence |
| **Slice 2: human channel** | S4-A review form and S2-A ask form, sharing one served-form mechanism; arm C's seventh tool and policy | Slice 1's anchors and `prose_ref` feed the deviation list | ⚠️ new spec and ADR; ADR 0021 amendment; AA43 policy through `cas-guard` |
| **Slice 3: assists** | S3-A guarded dismiss and skip steps | Slice 2 (assists must be reviewed), a measured interstitial, the AC-SA1.5 reversal | ⚠️ ADR 0016 opcode note |

Slice 1 stands alone and fixes AA60's failure class and the P11 race. Slice 2 is the capability the owner described in items 2 and 4. Slice 3 waits on data, and calendar time, not engineering, is its main cost.

## 6. Spec and ADR impact

| Where | Criterion or decision | Change | Seam |
|---|---|---|---|
| [`../sdd/specs/ldatm-author-agent.brief.md`](../sdd/specs/ldatm-author-agent.brief.md) | SC-9 | The in-progress row is named only when observed | spec |
| [`../sdd/specs/ldatm-author-observe-act.spec.md`](../sdd/specs/ldatm-author-observe-act.spec.md) | AC-OA6.1, AC-OA6.4, AC-OA6.5 | Pair → arrival required, in-progress when declared; the replay gap applies only when declared | ⚠️ replay runtime |
| [`../sdd/specs/ldatm-author-agent.spec.md`](../sdd/specs/ldatm-author-agent.spec.md) | AC-AA0.2, AC-AA4.3, AC-AA4.4, AC-AA7.2; the tool table | `arrival_query` and `prose_ref` in the plan; the helper list grows (arrival check, ask, review); arm C's seventh tool | ⚠️ helper beyond AC-AA0.2 |
| [`../sdd/specs/ldatm-author-seam-a-carry-forward.spec.md`](../sdd/specs/ldatm-author-seam-a-carry-forward.spec.md) | AC-SA1.3, **AC-SA1.5** | `stamp` checks the arrival anchor; AC-SA1.5 is reversed for `kind: assist` only (slice 3) | ⚠️ signed criterion |
| [`../sdd/specs/ldatm-author-navigation-settle.spec.md`](../sdd/specs/ldatm-author-navigation-settle.spec.md) | AC-NS1, AC-NS2 | unchanged | — |
| [`../sdd/specs/ldatm-pipeline-hardening.spec.md`](../sdd/specs/ldatm-pipeline-hardening.spec.md) | §4 deferral, AC-H3.3, AC-H4.1 | The deferred review loop becomes slice 2's spec; AC-H3.3 stays as the replay-time path | new spec |
| [`../sdd/plans/ldatm-author-agent.permission-policy.md`](../sdd/plans/ldatm-author-agent.permission-policy.md) | the "Human approval" row; the closed set | The `ask` tool row, approved again by the owner | `cas-guard` |
| ADR 0014 | the LLM proposes; arrival is deterministic | Respected as written | — |
| ADR 0016 | non-adaptive interpreter; closed opcode set; "never a heal, never a retry-with-search" | Slice 1 adds a bounded wait (a sync behaviour); slice 3 adds a guarded step (an opcode) | ⚠️ note or amendment |
| ADR 0021 | Author app beside the skill path | A human channel in arm C | ⚠️ amendment |
| `tooling/ldatm-authoring-skill/` | byte-frozen | untouched | — |

## 7. AA60 attempt 3

Slice 1 keeps the half of the pair that AA46–AA49 changed: the finished query is read on the screen after the tap. It only relaxes the in-progress half. So attempt 3 under the Wave 4c rule, with in-progress `Continue Button` and finished `site-title-button`, tests exactly the part slice 1 keeps. Running it now gives a live signal on AA46–AA49 that slice 1 will not invalidate. Waiting costs nothing but time. The owner decides (Q7). **Decided 2026-12-09: run now** (§11.5).

## 8. Open questions for the owner

Answered 2026-12-09; see §11. The four questions still open are in §11.7.

| Id | Question | Options (recommended first) |
|---|---|---|
| Q1 | Does "commit" in item 4 mean `status: authored`, not a git commit? | yes / no |
| Q2 | How is the target screen stated? | S1-A post-hoc arrival anchor / S1-B pre-declared / S1-C signature |
| Q3 | The in-progress query: | optional when declared / dropped entirely |
| Q4 | The mid-run ask mechanism, and what happens when nobody answers | S2-A served form on all arms, fail closed / S2-B native per arm / S2-C defer; the timeout value |
| Q5 | Assist steps | S3-C now with S3-A gated on data / S3-A now. Is reversing AC-SA1.5 for `kind: assist` accepted? Does an approved assist that fires mean pass with a count, or amber? |
| Q6 | When is a review required? | only when deviations exist / every authored test |
| Q7 | AA60 attempt 3 | run now under the Wave 4c rule / wait for slice 1 |
| Q8 | Order and packaging | slice 1 → 2 → 3, one spec each / one combined spec |

## 9. Route into `sdd-spec`

Once the owner picks:
1. Record the choice in [`../architecture/log.md`](../architecture/log.md) (2–4 lines).
2. Slice 1 → `sdd-spec` as a new spec, for example `ldatm-author-arrival.spec.md`. It amends AC-OA6.1/6.4/6.5, AC-AA4.3/4.4/7.2, AC-SA1.3 and SC-9 by reference. Carry the validated hypotheses: H1 "works because `departed` already marks navigation and 31/31 recorded navigations had an anchor"; H2 "safe because arrival stays a code decision and waits fail at their bound".
3. Slice 2 → `sdd-spec` with an ADR (template at `.cursor/skills/arch-decide/references/adr-template.md`) for the human channel. Run `cas-guard` for the arm C policy table before any code.
4. Slice 3 → stays parked in the slice 2 spec's "deferred" section, with its data gate and the AC-SA1.5 question, until M4 or a live run records an interstitial.

## 10. Evidence and limits

- Every pipeline number here comes from one OSS app on one iOS simulator. The arrival sweep covers 31 taps in 6 runs, mostly logins. It is indicative.
- The census sees only screens captured after settle, so a short spinner cannot appear in it.
- External evidence is mostly Android and web; research §10 lists what could not be found, including any iOS screen-identity false-accept rate and any study of defects hidden by auto-dismiss.
- Code lines cited were read on branch `author-wave4c-completion-pair-script-name` at `ab90c98`.
- The probes were read-only scripts in the session scratchpad. They printed element names only, never typed values.

## 11. The owner's direction, 2026-12-09

The owner answered Q1–Q8 the same day. This section records the direction for `sdd-spec`. No spec has changed yet. Where an answer leaves a detail open, it is listed in §11.7.

| Id | The owner's answer, in short | Effect on the recommendation |
|---|---|---|
| Q1 | Yes, `authored`. The artifacts replay needs "should not change after authoring", and that must be provable later. | Approval sets `status: authored`. New: a provenance seal (§11.1). |
| Q2 | The prose's "My Site" is the screen that shows "LDATm Localhost Test Site". The Posts screen's back button says "My Site". Authoring resolves such ambiguities with a person and turns them into concrete steps that replay runs deterministically. | S1-A stays for the deterministic part. T5 (a prose name that matches no row) becomes an ask with a proposal, not a flagged judgment. The answer is written into the IR as concrete anchors (§11.2). |
| Q3 | As proposed. | The in-progress query is optional, checked only when declared. |
| Q4 | Pause until answered. Save the state and resume from the current point. | No timeout and no `ask_unanswered` failure. Defer-and-resume (S2-C) becomes the state mechanism behind the one served form (§11.3). |
| Q5 | Never skip a step autonomously. While authoring, dismiss an alert but record it. A person approves it, or picks an alternative, before replay. | AC-SA1.5 is reversed only for an assist a person approved at review. An authoring-time dismissal is a recorded helper step. |
| Q6 | Review when steps deviate, helper steps were needed, there was ambiguity, and so on. | The review triggers widen (§11.4). |
| Q7 | Run now, with Q1 in mind. | Attempt 3 is released (§11.5). |
| Q8 | A hybrid: move fast when certain, ask and review when ambiguous or unsure. | Slices 1 and 2 become one spec with a routing rule (§11.6). The replay half of slice 3 stays gated. |

### 11.1 Provenance seal (Q1)

What the code records today:
- `stamp` writes `script_sha256`, `ir_sha256` and `login_profile_sha256` into `author-meta.json` ([`author_stamp.py`](../../tooling/ldatm-skills-bundle/_ldatm/author_stamp.py) line 1061), and `lint` refuses when the bytes differ (line 905).
- `finalize` records `script_produced_by: stamp` only when the files match those hashes ([`author_observe_act.py`](../../tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py) line 1024).
- The report records the script hash it finds when it runs. It compares only `replay_runtime.py` with the author's copy, as `runtime_matches_author` ([`report_build.py`](../../tooling/ldatm-skills-bundle/_ldatm/report_build.py) line 60).

The gaps:
- **The hashes sit beside the files they describe.** Both live in the writable run folder, and a re-stamp rewrites both. They prove the files agree with each other, not that nothing changed after approval.
- **Replay never checks.** Neither replay nor the verdict compares the script that ran with the stamped hash.
- **The intake is not sealed.** The tasks board says so. Attempts 1 and 2 changed `intake.json` after approval, at the owner's request, to clear `target.login_profile`.

The direction:
- **Seal at the moment a test becomes `authored`**: at `finalize` when no review is needed, at the review's approve otherwise.
- **The manifest** holds the sha256 of every file replay reads (the script, `author-ir.json`, `replay_runtime.py`), of what the test was authored from (the approved `intake.json`, the prose file, the login profile if any), and the review decision with its token.
- **Keep the record outside the run folder.** Append the manifest's hash to an append-only, hash-chained ledger in the subjects workspace. `~/Documents/LDATm-subjects` is not a Git work tree, so a Git commit can't be the record.
- **Replay checks before its first gesture.** It recomputes the hashes and refuses on any mismatch, with a reason such as `provenance_mismatch`. The verdict carries the manifest hash.
- **Signing waits** for production hardening. This is the exploration phase.

### 11.2 Binding the prose to the screen (Q2)

The recorded screens bear the owner out:
- **The dashboard.** AA60's last capture in both attempts (`observe-0014.xml`) has no "My Site" text. It shows "LDATm Localhost Test Site" 4 times, plus `site-title-button` and the `Blog Details` table.
- **The Posts screen**, one tap further, has the navigation bar `my-site-navigation-bar`, with a visible back button "My Site" and the title "Posts". That button is visible 13 times across 6 earlier runs, for example `run-20261206-115546`.
- **What this means.** The prose names the screen by the label other screens use for it, not by text on the screen itself. No locator can match it. A person can.

The direction:
- **When the prose names a target that matches no row** (T5), or matches more than one, the agent stops and proposes a binding with its evidence. For example: "'My Site' is the screen with `site-title-button` 'LDATm Localhost Test Site' and the `Blog Details` table". The person confirms it or corrects it.
- **The answer goes into the IR as concrete anchors**, plus a binding record: the prose phrase, the rows, who confirmed it and when. Replay uses only the anchors. No judgment runs at replay.
- **Open: probe steps.** Should the agent gather evidence such as the back-button label by tapping Posts and then going back? That is a helper step the prose didn't ask for (Q10).
- **Open: reuse.** A confirmed binding could be reused by later tests on the same app build, so the person isn't asked twice (Q11).

### 11.3 Pause and resume (Q4)

**What has to survive a pause:**
- **The agent's conversation.** On arm C, a `PreToolUse` hook on the ask tool returns `defer`. The run then stops with `stop_reason: "tool_deferred"` and a `deferred_tool_use` naming the call. The launcher records the `session_id` and the question in the run folder. Once the answer is in, it resumes the same session, and the hook returns the answer. This is from the SDK docs mirror; `cas-guard`'s live run must prove the `defer` path under `dontAsk` before it is relied on.
- **Arms A and B.** These are IDE chat sessions, and the served form records the answer. How their agent waits without hitting a tool-call timeout is a spec question.
- **The helper's state** is already in files: `author-steps.jsonl`, the plan and the observes.
- **The device.** An open-ended pause outlives Appium's idle timeout, `newCommandTimeout`, which the intake does not set. So:
  1. On pause, close the Appium session. Leave the simulator booted and untouched.
  2. On resume, open a new session with `noReset`, which is already set (`intake_form.py` line 1393). Observe, and check that the screen still shows the last observe's anchors.
  3. If it doesn't, rebuild the state by replaying the steps committed so far. They are already concrete.
  4. If that fails, stay paused and tell the person.

**Consequences:**
- **No model calls while paused**, so a pause costs nothing but time. The prompt cache will have expired by the resume, so the first turn after it costs more.
- **A paused run holds its simulator.** In a batch, the next test is blocked, unless the paused test is parked, which releases the device, and is rebuilt later (Q9).

### 11.4 When review is required (Q6)

Review is required when any of these hold:
- **R1 deviation:** a prose step was skipped, added or reordered, judged by `prose_ref` (S4);
- **R2 helper step:** an alert was dismissed, an unplanned screen was handled, an extra wait was needed, or a probe step ran;
- **R3 ambiguity resolved:** an ask was answered, or a prose name was bound to rows (§11.2);
- **R4 the agent unsure:** it flagged low confidence on a step, or used a weaker locator rung;
- **R5 setup substitution:** a login profile or other setup replaced prose steps, AA60 attempt 2's slip.

This list is a reading of the owner's "etc.", to be confirmed in the spec's clarify pass. A test with none of R1–R5 becomes `authored` with no review. A sampled audit of clean tests was not chosen.

For each helper step, the reviewer chooses one of:
- keep it as an approved assist that fires at replay on its exact trigger;
- prevent it in setup, for example by granting the permission before the run;
- make it a regular step;
- reject the test.

On alerts (Q5), one split needs the spec's clarify pass:
- An alert with a single dismiss action, such as OK, Close or "Not now", is dismissed and recorded.
- A choice that changes the app's state, such as Allow versus Don't Allow, is an ambiguity, so it asks.

### 11.5 AA60 attempt 3 (Q7)

Attempt 3 is released. The tasks board lists what it needs:
- a fresh run folder;
- `target.login_profile` cleared after provision, at the owner's request;
- the app signed out and the simulator booted;
- the owner's own Glance approval.

**It meets the "My Site" ambiguity alone.** Today's code has no ask channel, so whatever the agent binds the screen to is recorded. That is the baseline the merged spec should improve on.

**Provenance with today's code (Q1):**
- What exists: stamp's hashes in `author-meta.json`, and finalize's `script_produced_by`.
- Until the seal exists, right after finalize, record the sha256 of the script, `author-ir.json`, `replay_runtime.py`, `intake.json` and the prose file in a file outside the run folder, for example under `~/Documents/LDATm-subjects/measurers/`. A later replay can then be compared with it by hand.
- One change can't be sealed today: the intake edit after approval. Record it as attempts 1 and 2 did.

**Who launches it.** This spike session's brief rules out runs. So the launch goes to the session that owns Wave 5, unless the owner says otherwise.

### 11.6 One spec, routed by certainty (Q8)

**The routing rule.** Code decides what counts as certain; the agent can only escalate. A step takes the fast path only when all three hold:
- **C1:** its arrival anchor passes stamp's check: unique after the tap and absent before (S1-A);
- **C2:** every target the prose step names matches exactly one visible row, or a binding a person has already confirmed;
- **C3:** no helper step was needed, and T1–T3 did not fire.

Otherwise the agent asks with a proposal, pauses (§11.3), and the test goes to review (§11.4). The agent may always ask (T4). It can't call a step certain when code found an ambiguity, because research §7 shows models misjudge when to ask.

**The package.** One spec, a working name being `ldatm-author-intent-binding.spec.md`, covering:
- S1-A with the in-progress query optional;
- the binding and ask (S2 as amended here);
- the review (S4 as amended here);
- the provenance seal;
- S5's guards.

Plus one ADR, for the human channel: pause and resume, the review gate, the seal, and the scoped reversal of AC-SA1.5.

**The build order.** The tasks can still land in waves:
1. deterministic arrival and the seal, which need no human channel;
2. the ask and the review.

**Slice 3.** Its replay-time assist kind is specified in the same spec, but built only behind its data gate. The authoring-time "dismiss and record" needs no new kind: an added step with an empty `prose_ref` already triggers R1 and R2.

### 11.7 Still open, for the spec's clarify pass

| Id | Question | Options (leaning first) |
|---|---|---|
| Q5c | When an approved assist fires at replay, is the verdict pass or amber? | pass with a count / amber |
| Q9 | In a batch, while one test is paused | park it and release the device / hold the device and block the batch |
| Q10 | May the agent take probe steps to gather evidence for a proposal, such as the back-button label? | yes, recorded as helper steps and kept out of the replay script / no |
| Q11 | Is a binding a person confirmed reused by later tests on the same app build? | yes, keyed by the build's `tree_sha256` / no, ask per test |
