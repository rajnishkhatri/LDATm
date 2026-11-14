---
type: architecture
title: ADR 0018 — Gate the proposed reset on a measured spike; retire nothing unless it is accepted
description: 'Revision 2 of the proposed architectural reset. Records the direction (a model authors a test once, a runner with no model replays it), compares five options including adopting an existing runner and staying on Perfecto real devices, and defers the choice of programme shape to a time-boxed spike of eight experiments with thresholds and a stop-loss. States the conditions that bind whichever shape is built and keeps every Accepted ADR and signed-off spec in force until this ADR is accepted.'
tags: [architecture, mobile-test-automation, adr, arch-decide, spike-charter]
---

# ADR 0018. Gate the proposed reset on a measured spike; retire nothing unless it is accepted

## Status

**Proposed — revision 2 (2026-11-13). Not in force.**

- **Nothing is retired, superseded or withdrawn by this document.** ADRs 0001–0010 and 0012–0015 remain Accepted. ADRs 0011, 0016 and 0017 remain Proposed. The spine spec and both approved plans keep their recorded status.
- **Two owner decisions, recorded separately.**
  - **Gate 1, spike go-ahead.** The owner approves this charter: experiments, thresholds, stop-loss, data and model rules. Approval authorises section 1 of the Decision only. It is recorded in Notes with a date. It does not change this Status and retires nothing.
  - **Gate 2, acceptance.** After the results file exists, the owner chooses a shape. This ADR is then revised to state that shape as its decision (revision 3) and is accepted or rejected. A decision is requested within ten working days of the completed results.
- **If accepted at gate 2,** each earlier ADR is superseded or carried forward as set out in the Consequences table. Supersession links are written on both sides at that point, not before.
- **If rejected, or on lapse,** this ADR stays Proposed and carries a dated "not pursued" note. The draft Python spec is closed as not pursued. The pointer notes and the root `AGENTS.md` paragraph added on 2026-11-13 are removed. The status of record on 2026-11-12 governs, and the holes the [earlier review](../../../../research/mobile-test-automation-critical-review.md) found in that design stand. **Lapse** means day 0 of the spike (defined in section 1) has not been recorded by 2026-12-11.
- **Revision history.** Revision 1 (same day) proposed retiring the Java era on acceptance, with no measurement gate. It proposed a vision-augmented pipeline with a model at authoring and on failure, none on a passing run, and model triage ahead of alerts. An [adversarial review](../../../../research/mobile-test-automation-adr-0018-review.md) found the direction sound and the decision record not ready to accept. Revision 1 is kept as a [replaced draft](../../../../research/mobile-test-automation-adr-0018-rev1-draft.md). The review's citations of ADR lines resolve against that draft. Its citations of the ledger, `AGENTS.md`, the log and spec lines 6, 17, 18, 133 and 156–157 refer to text this revision replaced.

Tags used below. **[verified]**: checked against this repository on 2026-11-13. **[review]**: taken from the adversarial review, which reports fetching the primary source that day; not re-checked here. **[assumption]**: unmeasured. **[estimate]**: a reviewer's judgement, not a measurement.

## Context

### Forces

1. **The design has never run.** [verified] The workspace holds 17 ADRs and 88 planned task ids (`T01`–`T43`, `A01`–`A45`). It holds no pipeline code, and no real manual test has been converted.
2. **The design of record did not start.** [verified] Implementation was deferred on a small local toolchain gap (critical review, lines 82–85) and stayed deferred for three months. As specified, an o7 run on Perfecto cannot produce a verdict, because the required "AI features off" attestation has nothing to attest (critical review, hole B11).
3. **The core idea is sound and mainstream.** A model authors a test once against a live session. A runner with no model replays it. The earlier review rated this level with current practice.
4. **A measurement may be possible within days.** [assumption] If the app runs on a local simulator (H1), a first measurement needs only a build and a test account.
5. **Revision 1 changed the problem as well as the solution.** It dropped the six constraints of record listed below. The only recorded authority was the phrase "and owner direction" in the first-draft log entry. What that direction covered is owner input Q8.
6. **Every number that carries the case for a simulator-first shape is unmeasured.** That includes revision 1. The earlier review's second recommendation, a two-week spike on 20 real tests against a live Perfecto session, has not been run.

### Constraints of record that the proposal would change

| Constraint | Source [verified] | Proposed change | Changed by / date | Owner input |
|---|---|---|---|---|
| Tests run on Perfecto real devices | `docs/research/mobile-test-automation-brainstorm.md:16,22`; ADR 0016 matrix row "Drives Perfecto (bank-fixed)" | Simulators first | Not recorded | Q1, Q8 |
| Java / Spring Boot stack | brainstorm:32 | Python for any new code | Not recorded | Q7, Q8 |
| Copilot in phase 1, internal LLM gateway in phase 2 | brainstorm:33-34, 52 | Other coding agents and external models | Not recorded | Q4, Q8 |
| Model providers hosted inside the bank; prompts never leave | `docs/architecture/risk/mobile-test-automation/risk-report.md:776-777` (E3, E4) | Screenshots and UI trees sent to a model | Not recorded | Q4, Q8 |
| On-premises data residency | ADR 0006 status line | Not addressed | Not recorded | Q4, Q8 |
| Audit controls: screening, lineage, evidence store, named certifier | ADRs 0009, 0011, 0012; spine spec CF9 | Reduced to what audit asks for | Not recorded | Q5, Q8 |

These constraints stay binding until the owner waives them. With all six in force, only options C and E below are admissible.

### Assumption register

Each row is an unmeasured claim with no source in the repository. H1, H2, H4, H7, H10 and H11 underlie every simulator-first shape. H3, H5, H6 and H8 are specific to the staged parts of shape D. H9 applies to any custom runner. Each is replaced by a measurement before acceptance, or the capability that relies on it stays out of scope (Decision, section 3).

| ID | Assumption [assumption] | Tested by |
|---|---|---|
| H1 | The app installs, launches and logs in on an iOS Simulator and an Android Emulator | E1 |
| H2 | Enough of the manual suite can run on simulators to be worth automating there | E2 |
| H3 | The UI tree fails on about 15–35% of screens and cannot locate about 10–15% of the controls tests touch (revision 1 draft, lines 22, 31, 66), so pixel-based locators are needed | E3 |
| H4 | A replay with no model passes about 99% of runs | E4, same build only |
| H5 | A vision model picks the right on-screen target reliably, including where the tree is blind | E5 |
| H6 | On a pinned display profile, text recognition and image matching locate the same target every time with no false match | E6 |
| H7 | A converted test fails when the app is wrong | E7 |
| H8 | A model can sort failures into drift, infrastructure and real defect well enough to hold back alerts | E8 |
| H9 | A custom interpreter is small (about 600 lines) and a first test takes days | Not measured by the spike. Replaced by the dated build list required by condition 4 |
| H10 | Authoring cost is covered by existing seats | Token and time record from E4 |
| H11 | Most simulator-eligible manual tests can be authored into a replayable test | E4 funnel |
| H12 | The app team supplies binaries only and will not add identifiers to a counted list of controls | Q2, and the request priced under E3 |

Outside evidence on H4. [review] One published replay study reports 70.7% to 79.8% of actions reused without a model on real devices. The earlier review quotes 82% to 88% for the same paper in another setting, with one to four points of task success lost when a model handles the remainder ([arXiv 2610.31712](https://arxiv.org/abs/2610.31712)). Action reuse is not a run pass rate. The result bears on H4 and on the value of a model fallback on failure. Separately, the repository's planning assumption is that 20–30% of tests touch some drift per monthly release (`docs/research/mobile-test-automation-poc-brainstorm.md:499`). That implies a burst of failures on each new build, not a steady 1%.

### Alternatives considered

- **A. Adopt an existing runner and build only an authoring skill.** [review] Maestro flows are YAML in Git, and its tool server gives a coding agent screen inspection and replay. The repository rejected it earlier for three reasons: simulator-only on iOS, unable to drive Perfecto, and a second vocabulary beside the old test format. Simulators-first removes the first. The second stands for any real-device tier. The third falls only if the old format is dropped. It has no text-recognition or image locators and no physical-iPhone support.
- **B. Thin Python interpreter.** Structural locators, relative offsets inside a located element, and exact text only. Human triage, with an agent drafting a repair on request. It speaks standard Appium, so a real-device hub stays reachable. Python because no code exists in either language, so switching cost is zero, and the Appium Java client's October 2026 release broke its API (critical review, lines 451–455).
- **C. Stay on Appium and Perfecto real devices.** Add model-assisted authoring through Copilot and the Appium tool server. Closest to the constraints of record. [review] Perfecto also hosts iOS simulators and Android emulators behind the same hub.
- **D. Revision 1 in full.** Shape B plus three further parts: locators based on text recognition and image matching; model triage that runs before any alert and routes each failure to a repair pull request for human merge, one retry, or a defect report; and a later agent runtime with memory stores. Described by the [draft spec](../../../../sdd/specs/o7-python-vision-pipeline.spec.md), now on hold.
- **E. The design of record.** Java spine and the o7 interpreter fork (ADRs 0001–0017).
- **Rejected outright: a vision model on every run.** It pays for a model on every step of every run and gives run-to-run variance. No option above uses it.

### Trade-off matrix (provisional)

Scale: `++` strong advantage, `+` advantage, `0` neutral, `−` weakness, `−−` strong weakness. No mark is a veto. `?(En)` means experiment En decides the cell. Scores are [estimate]. Weights are proposed and are the owner's to change. The first three rows are the gated top-3 characteristics from `docs/architecture/worksheets/mobile-test-automation/characteristics-worksheet.md` section 7.

Scoring basis: A to D are scored with the conditions of Decision section 4 applied, because those bind whichever shape is built. Where an option as drafted would score lower, the cell says so. E is scored as specified, with the earlier review's holes deducted where they bear on the row.

| Factor (weight) | A. Adopt runner | B. Thin interpreter | C. Stay on Perfecto | D. B plus staged parts | E. Design of record |
|---|---|---|---|---|---|
| Reproducibility: stable replay with no model (5) | `+` `?(E4)` | `+` `?(E4)` | `0` device-cloud variance; measured only by the optional hub arm of E4 | `0` `?(E4,E6)` pixel locators add host sensitivity | `+` as specified; never run |
| Security and privacy: data leaving, agent authority (5) | `0` `?(Q4)` screens reach the authoring agent; third-party tool server | `0` `?(Q4)` same; own capture path can screen | `+` Copilot only, incumbent vendor | `0` `?(Q4)` same as B at authoring; as drafted `−` for unscreened failure-path data (review S9) | `+` as specified; unbuilt |
| Verifiability: faithful to the manual test, evidence a sign-off accepts (5) | `0` `?(E7)` relies on condition 17 | `0` `?(E7)` relies on condition 17 | `0` human reviews generated code | `0` `?(E7,E8)`; as drafted `−` for automatic READY | `0` certifier and fidelity grading as specified; cannot issue a verdict on Perfecto (critical review B11) |
| Real-device coverage (4) | `−−` no physical iPhone | `+` standard Appium hub | `++` | `0` pixel steps are simulator-only (condition 2) | `++` as specified |
| Reaches controls the UI tree cannot see (3) | `−` | `−` | `0` vendor features, unmeasured | `+` `?(E3,E5,E6)` | `−` |
| Build and maintenance cost (4) | `++` a skill and CI wiring | `0` own a runner | `+` conventions and a skill | `−` largest of the new shapes; thresholds to calibrate and maintain | `−−` 88 planned task ids, none started |
| Time to first measured evidence (4) | `++` | `+` | `+` if device access exists | `0` a thin slice in weeks; the full shape in months | `−` first test planned at week 3 of the spine; not started in three months |
| Fit with constraints of record (3) | `−` | `−` | `++` | `−` | `++` |
| Failure handling per release: triage and repair of drifted tests (4) | `−` human triage, no drafted repair | `0` agent drafts a repair on request | `−` generated-code upkeep | `+` `?(E8)` advisory triage and drafted patch (condition 12) | `−` no repair path; a person edits each test |

**Provisional totals** at the proposed weights, with `++` = 2 down to `−−` = −2 and a maximum of 74: **A +3, B +7, C +23, D 0, E +5.** [estimate]

How to read them:

- They are not a result. Eleven cells wait on an experiment or on Q4. A one-step change in a weight-5 cell moves a total by five points.
- As scored today C leads. It keeps every constraint of record, and its neutral cells are unmeasured.
- C's lead rests on three rows the owner can re-weight: real-device coverage (Q1), security and privacy (Q4), and fit with constraints of record (Q8). If the owner waives those constraints, A and B close most of the gap.
- B, C and D carry no `−−`. A and E each carry one.
- The rules in Decision section 2 choose the shape. The filled matrix must agree at gate 2, or the disagreement is recorded in Notes and the owner decides.

## Decision

**We will run a time-boxed spike of eight experiments and choose the programme shape from its measurements using the rules below. We will retire nothing unless this ADR is accepted, and we will not settle the reset on argument.**

**Why.** The agent workflow's own rule is to record a deferred decision with the specific information that would unlock it when deciding is premature (`arch-decide` step 2). Deciding is premature here: twelve assumptions are unmeasured and six constraints of record are unconfirmed.

- **Technical.** The spike replaces the assumptions it tests with numbers and leaves the rest out of scope. E1 to E3 take about three days [estimate] and show whether simulators are viable and whether pixel-based locators are needed at all.
- **Business: cost and time to market.** Deferral costs three to five working weeks [estimate]. Committing to shape D first risks months of build on capabilities the app may not need [estimate]. Committing to shape A first risks a second migration if the blind-control share or a real-device requirement rules it out [estimate]. The spike also produces the first converted real tests, which no earlier phase did.

### 1. The spike

- **Process.** It runs as a throwaway spike, which the SDD lifecycle exempts from spec, plan and task gates (`.cursor/skills/sdd-lifecycle/SKILL.md:53`). The workspace's check gates and hooks stay on. Spike code is disposable and is not the start of a product.
- **Roles.** Spike lead: [owner to name]. App-team contact: [owner to name]. The person who labels E3 and E5 and seeds the defects for E7 and E8 is not the person who authors the E4 tests.
- **Start inputs.** The app and test environment by name. The manual-test export for that app. At least two synthetic test accounts per platform and a way to reset them. One Mac with Xcode and the Android toolchain that can reach the test environment. A simulator build and an emulator build (Q2). Approval to install the candidate runner on that host. An agreed way to produce ten known-bad states for E7.
- **Time box.** Day 0 is the day the owner records gate 1 and the start inputs in Notes and the build request is sent. E2 starts on day 0. E1 fails for a platform if no installable build has arrived by working day 5. Fifteen working days, counted from the day E1 passes, cover E1 to E4 and E7. If E5, E6 or E8 is triggered, the owner records a second box of at most ten working days before it starts.
- **Data and models.** Synthetic test accounts only. No screenshot, UI tree or log of the app goes to any model or coding agent until Q4 is answered in Notes with a named approver and a date. E1, E2 and E3 send nothing to a model and may run before that. E4 to E8 wait for it.
- **Where it lives.** Spike code, app builds, screenshots, UI-tree dumps and credentials never enter this repository. They stay in a location the owner names (default: a local directory with no Git remote) and are deleted when this ADR is accepted, rejected or lapses. Credentials are typed by a person or read from the OS keychain. They are never pasted into a prompt or a file.
- **Test selection.** E2 sorts a random sample of 50 tests from the export, or all of them if fewer. E3 uses the first 20 simulator-eligible tests in sample order. E4 uses the first 10 of those 20. The three lists are written into the results file before E3 starts. No test is swapped out. A test that cannot be authored is recorded as attempted and failed, with the reason.
- **Results.** One file, `docs/research/mobile-test-automation-spike-results.md`. Per experiment: date, who ran it, tool versions, the sample list, measured value, threshold, outcome, and any deviation from this charter.
- **Interim hold.** From gate 1 until the spike reports or this ADR lapses, no task of the design of record (`T01`–`T43`, `A01`–`A45`) and no plan or task list for the draft spec is started. The hold changes no status.

Thresholds are per platform. All thresholds are [estimate] and are the owner's to change at gate 1.

| # | Experiment | Effort [estimate] | Threshold |
|---|---|---|---|
| E1 | **Launch check.** Obtain a simulator `.app` and an emulator-compatible `.apk` from the app team. Install and log in by hand with a test account. Record which protections were switched off and whether a new build variant had to be created. | Half a day | No installable build by working day 5, or login fails on the build supplied under Q2: simulators cannot be the first target on that platform. |
| E2 | **Suite triage.** Count the suite from the export. Sort the 50 sampled tests into simulator-eligible, needs a real device, retire, using written criteria recorded in the results file. Eligible share is eligible divided by (50 minus retire). | Half a day | Under 50% eligible: simulators cannot be the only target, and a real-device tier is planned from the start. Fifty tests give about plus or minus 14 points, so a share between 36% and 64% is reported as near half and the owner decides. |
| E3 | **Blind-spot census.** On the screens the 20 selected tests visit, dump the UI tree on both platforms. Hand-label every control those steps touch. Report the blind share per control, per screen and per test. | 1–2 days | 95% or more of controls reachable by id, text or relative position: pixel locators are not built. 5–15% blind: price a request to the app team for identifiers on that list. Over 15% blind and the request refused: pixel locators are justified for that list. |
| E4 | **Replay stability and authoring funnel.** Author the 10 selected tests in listed order with one existing runner at a pinned version, through its tool server (candidate: Maestro; the owner names it). Replay each 20 times per platform. Every replay starts from a fresh install and a reset test account. Class every failure as runner, test, data, environment or app. Record attempted, authored, three consecutive green replays, human minutes and tokens per test. **Optional hub arm:** if device-hub access exists in the time box, author three of the ten with Appium and replay each 20 times on the incumbent hub. | 3–5 days | Per platform, 200 runs. 200 clean runs only bound the same-build failure rate below about 1.5% (95% confidence, treating runs as independent). They cannot confirm H4. More than 6 runner or test failures falsifies it. 97% or better with no custom code removes the case for a custom interpreter. Failures after an app update are not measured unless a new build arrives in the time box. |
| E5 | **Grounding accuracy.** At least 50 labelled cases per group (tree-covered, blind) of screen, instruction and target box, labelled by a person, run through the model named in the Q4 answer. If fewer than 50 distinct blind cases exist, report the count and treat the result as indicative. | 1–2 days | Pass: 95% on covered and 85% on blind. Anything less on blind, or a pass on one group only: not passed. Fifty cases give about plus or minus ten points. |
| E6 | **Pixel-locator stability.** A throwaway locator script; the engine, algorithm and versions are named in the results file. Calibrate the match threshold on 15 targets on one host. Evaluate on 15 other targets, on a second host and on a second simulator runtime, 50 times each, plus 30 look-alikes, disabled states and dark mode. | 3–4 days | At the calibrated threshold every held-out target is found in every environment and no look-alike is matched. Results are counted per target, not per attempt. |
| E7 | **Seeded defects.** A person who did not author the tests names 10 defects, each a violation of one manual test's expected result, and states how it is produced (app-team build, test data, or a response stub). Each is run against the test that should catch it. Caught means the test fails at the step that checks the violated result. | 2–3 days | At least 9 of 10 caught. 8 or fewer: not usable as release evidence. Ten cases are a screen, not a rate. |
| E8 | **Triage confusion matrix.** At least 60 seeded failures in total: at least 20 real defects (the 10 from E7 plus 10 more) and at least 10 each of drift, infrastructure and mixed cases. Three trials each, with a throwaway triage prompt. | 4–5 days | No real defect labelled drift or flake in any trial, and no real defect whose drafted repair then passes replay. Otherwise triage is advisory only. A clean result on 20 defects bounds the miss rate only below about 14%. Holding back alerts needs the separate ADR of section 3 and a larger sample: 60 defects with no miss bound it below about 5%. |

E5 and E6 run only if E3 finds more than 5% of controls blind on either platform and the identifier request is refused or unanswered. E8 runs only if the owner asks for a triage measurement.

**Stop-loss.** Authoring stops if, averaged over tests 6 to 10, a test takes more than 60 human minutes to reach three consecutive green replays on both platforms, or costs more than 25 US dollars of tokens by the agent's own usage log. E7 still runs on the tests already authored. The whole spike stops when its time box is spent. In either case the results file is completed with what was measured, and section 2 says what follows.

### 2. How the measurements choose the shape

Owner answers come first. Rows are then read top to bottom, and an earlier row limits later ones. The worse platform decides. An experiment that was not run or ended inconclusive selects nothing: the owner decides, and the reason goes in the results file.

| Outcome | Consequence |
|---|---|
| Q1 says release sign-off needs real devices, or E2 is under 50% | Shape A cannot be the only runner. The choice is B or C. |
| Q4 allows only Copilot or in-bank models | Only authoring through those endpoints is allowed, in any shape. |
| E1 fails on both platforms | Shape C on real devices. This ADR is rewritten or rejected. |
| E1 passes on one platform only | The spike continues there. The other platform starts on a device hub (shape B or C). |
| E4 below 97% for causes no runner fixes (test data, environment, app instability) | No shape is chosen. Report, fix the cause, repeat E4. |
| E3 at 95% or more reachable, and E4 at 97% or more on the existing runner | Shape A, unless the first row excluded it. |
| E3 at 95% or more reachable, and E4 below 97% for reasons a custom runner would fix | Shape B. |
| E3 at 5–15% blind, or over 15% blind, and identifiers granted | Shape per the E4 rows, with the identifier list as a dependency. No pixel locators. |
| E3 at 5–15% blind and identifiers refused | Shape per the E4 rows. Tests that touch blind controls stay manual and are counted. The owner may open the pixel-locator ADR for the counted list. |
| E3 over 15% blind, identifiers refused, E5 and E6 pass | Shape B plus pixel locators for the counted list only, under the separate ADR of section 3. |
| E3 over 15% blind, identifiers refused, E5 or E6 not passed or not run | Tests that touch blind controls stay manual. If that takes eligible coverage under 50%, the first row applies. |
| E7 at 8 of 10 or fewer | No shape is release evidence until authoring fidelity is fixed (condition 17) and E7 is repeated. |
| E8 not passed or not run | Model triage is advisory only. No alert is held back. |
| The cost stop-loss fires | The measured cost is recorded. The owner decides whether authoring is viable in any shape. |

**Shape C is measured only by the optional hub arm of E4.** If that arm does not run and the rules or the matrix point to C, three of the E4 tests are authored with Appium and replayed 20 times each on the incumbent hub before C is chosen.

**Shape D as one up-front commitment is not an outcome of this spike.** Its parts are reached one at a time on shape B: pixel locators through E3, E5 and E6; alert-holding triage through E8; the agent runtime by a later ADR.

### 3. Out of scope for this ADR

Each needs its own ADR and its own evidence:

- pixel-based locators (text recognition and image matching);
- model triage that holds back or redirects alerts;
- the later agent runtime, its memory stores, and any new cloud vendor.

### 4. Conditions that bind whichever shape is built

Numbering follows section 6.3 of the adversarial review. Conditions 1 to 5 concern this record. Conditions 2 and 12–19 bind every shape. Conditions 6–8, 10 and 11 bind a custom runner (shape B). The draft spec is not signed off until it carries the conditions that apply to it.

Status of the record-level conditions: 1 and 4 are met by this revision. 3 is met with provisional totals. 5 is met in part: each changed constraint is listed, but who changed it and when, and the named approver for data leaving, are open (Q4, Q8).

**Scope**

1. Decisions are split. This ADR covers the spike, replay with no model, and simulators first. Section 3 lists what is excluded.
2. Simulators first, not simulators only. The trigger for adding a real-device tier is E2 under 50% or a yes to Q1. For a custom runner, every test is runnable on structural locators alone against a device hub, except steps on the counted list of blind controls, which are flagged simulator-only. Shape A has no physical-iPhone path: choosing it means a triggered real-device tier needs a second runner, and the owner accepts that in Notes.
3. The matrix includes adopting a runner and staying on Perfecto, scores the top-3 characteristics, gives every option its weaknesses, and shows totals.
4. Every unmeasured number is tagged and tied to an experiment or to an owner input. A stop-loss is stated. Before any build, a dated build list with an estimate per item replaces H9.
5. Each changed constraint is listed with who changed it, when, and the owner input that would confirm it.

**Replay (custom runner)**

6. A match on a lower-priority locator than the one authored is reported amber, not pass. The runner is described as "stops on first unresolved step", not "always fails closed".
7. A tap at an offset first checks what is under it.
8. "Absent" means every committed locator returns nothing and a positive anchor for the expected screen is present.
10. A complete environment pin list: Xcode and OS runtime, system image, graphics mode, locale, font scale. Operations for install, reset, back, pickers, conditionals, one-time passcodes and biometrics. A declared setup and teardown contract per flow.
11. READY is per platform, after k consecutive passes, decided by a CI job that has no model access. k is set from E4.

**Triage, repair and authoring (every shape)**

12. Model triage starts advisory. It annotates a red build and may draft a patch. It holds back nothing until E8 passes and a separate ADR says so.
13. The failure classes include test data or state, intended product change, test-authoring defect, and unknown. Unknown always reaches a human.
14. A repair patch may change only an allowed list of fields, never an assertion's expected value. CI enforces the list. A repair lands only as a pull request that a human merges.
15. Every flow declares whether it has irreversible side effects. Nothing retries or re-walks automatically past the first irreversible step.
16. A suite-level circuit breaker, a spend cap, a defined behaviour when the model is unreachable, and a ledger that counts every pass-on-retry.
17. A named human approves each authored test against the manual test. The test carries the manual-test id, the intent of each step, a schema version and a runner version.
18. The spec states where a shared locator lives and shows that one changed element is one repair.
19. Each security principle carried from an earlier ADR is restated as a numbered requirement with its own check. This includes screening of untrusted input, an allowlist for deep links, no raw secret held by an agent, and a network block on the replay job.

**Inputs to the later pixel-locator ADR (not binding here)**

- Any region search is relative to a located element and must be unique in the whole viewport (review amendment 7, second half).
- Image matching is limited to non-text icons unless E6 shows no false match on text-bearing look-alikes. It is never used to assert text or amounts (amendment 9).
- One pinned text-recognition engine (amendment 10, first clause).

### 5. Owner inputs

Numbering follows section 7 of the adversarial review. Q3 is answered by E1, Q9 by alternative A, and Q10 by the Status section.

Needed before the spike starts (gate 1):

- **Q2.** Who supplies a simulator `.app` and an emulator `.apk` each release, and with which protections switched off? Would that team add identifiers to a counted list of controls? Who can produce ten known-bad builds or backend states for E7?
- **Q7, spike part.** Who runs the spike, and on which Mac?

Needed before E4:

- **Q4.** Which model endpoints and coding agents may receive screenshots, UI trees and logs of this app? Is test-environment data synthetic? Who approves? Does the on-premises residency answer still hold?

Needed before acceptance (gate 2):

- **Q1.** Does release sign-off require real-device execution? Who accepted simulator evidence, and where is that written?
- **Q5.** Which of the earlier audit controls does internal audit require, including where run reports and defect reports are stored and for how long?
- **Q6.** Who is accountable when a real defect is labelled drift or flake, and what miss rate is acceptable?
- **Q7, build part.** Who builds and maintains the chosen shape, on which CI hosts, and how large is the manual suite?
- **Q8.** What was the owner direction behind revision 1? Which of the six constraints can the owner waive alone, and which need another approver (security, audit, the release authority)?

## Consequences

**Costs of deferring (not yet signed off)**

- Three to five working weeks of effort [estimate] pass before a programme shape is chosen. Calendar time depends on the app team (E1, E7) and on the Q4 approver.
- The workspace carries two designs for that period: the design of record, under the interim hold, and a draft spec on hold.
- This spike runs on simulators. It measures shape C only through the optional hub arm.

**What each option not taken today would have given**

- Accepting revision 1 would have given one committed direction, a specified replay contract (per-platform locators, a wider step vocabulary, bounded waits and a settle check) and a path to controls the UI tree cannot see. We passed because it would have superseded fourteen accepted decisions on unmeasured numbers.
- Adopting shape A today would have reached a first replay within days [estimate]. We passed because it has no physical-iPhone path and its fit with the app is unmeasured.
- Choosing shape C today would have kept every constraint of record and leads the provisional totals. We passed because nothing about it has been measured either, and device access has not been shown.
- Staying with the design of record would have kept every constraint of record. It has not produced a running test in fifteen weeks.

**If accepted, by shape.** A gives up a physical-iPhone path. B means owning and maintaining a runner. A, B and D send app screens to a model at authoring, which needs Q4. C keeps device-cloud dependence and generated-code upkeep.

**If accepted: disposition of earlier ADRs**

Decided per ADR at gate 2. Nothing in this table is in force.

| ADR | Decision of record | Proposed disposition | Depends on |
|---|---|---|---|
| 0001 | Every model call through one seam | Principle carried: a named list of approved model endpoints; model and prompt version recorded per authored test | Q4 |
| 0002 | Model version in the response-cache key | Superseded if no response cache exists; version recording carried under 0001 | — |
| 0003 | Central orchestration of conversion | Superseded under shapes A, B and D; decided at the gate under C | Shape |
| 0004 | Fidelity grades inside certification | Principle carried as condition 17 | — |
| 0005 | One deployable modular monolith | Superseded under shapes A to D | — |
| 0006 | Data partitioned by lifecycle; on-premises residency | Storage design superseded; the residency answer is an input, not ours to supersede | Q4 |
| 0007 | Queues and a transactional outbox | Superseded under shapes A to D | — |
| 0008 | Review queue, CLIs and an auditor export | Auditor export depends on audit; rest superseded | Q5 |
| 0009 | Screen untrusted content at three trust boundaries | Principle carried as condition 19, including screening at ingest | — |
| 0010 | Security review as a parallel track | Stands. Acceptance of this ADR goes through it | — |
| 0011 | Evidence store behind an S3 port. Proposed, never accepted | Follows 0012: stays Proposed and open if audit requires tamper-evident lineage; otherwise marked not pursued | Q5 |
| 0012 | Tamper-evident lineage | Depends on audit. Default if audit does not ask for it: Git history and CI run records are the evidence | Q5 |
| 0013 | Keep generated-code execution away from credentials | Principle carried as condition 19 | — |
| 0014 | The model proposes; a deterministic process decides | Principle carried as conditions 11, 12 and 14. The two-process capture topology and the append-only screen graph are superseded under shapes A to D | — |
| 0015 | The LLM normalizer | Superseded if intake is done by a coding agent under human review | Shape |
| 0016, 0017 | Proposed, never accepted | Remain Proposed. Each is amended with a "not pursued, see ADR 0018" note at the gate. The ADR rules have no Withdrawn status | — |

**Follow-on work not done here**

- The characteristics worksheet, component design, style decision and risk report are revisited after the shape is chosen, not before.
- The draft spec stays on hold. If shape B is chosen, its in-scope parts are revised against the conditions that apply. Otherwise it is closed as not pursued.
- **Naming.** In this ADR "o7" means the Java interpreter fork of ADR 0016. The Python draft is called shape D. Renaming the draft spec, its CLI and its package so that "o7" does not name two systems waits for the spec revision.
- **File names.** This file and the ledger were renamed on 2026-11-13, before any commit, from `0018-retire-o1-to-o6-and-adopt-python-o7-vision-augmented-pipeline.md` and `docs/sdd/RETIRED-O1-JAVA-ERA.md`. The adversarial review lists them under those first-draft names.

## Compliance

**For this ADR, now (manual review at each commit, by the owner):**

- **G1.** No file states the Java era, the spine, ASH-Capture, Perfecto or any of ADRs 0001–0017 as retired, withdrawn, killed, replaced or superseded by this ADR while this Status is Proposed. The archived first draft and the two reviews, which describe it, are the only exceptions. Check: a search for those words across `docs/`, `AGENTS.md`, `.cursor`, `.claude` and `tooling` at each commit.
- **G2.** Gate 1 is recorded in Notes before any experiment runs.
- **G3.** No spike code, app build, screenshot, UI-tree dump or credential is committed to this repository.

**Before acceptance:**

- **G4.** The results file exists and has a measured value against every threshold that was run.
- **G5.** Owner answers Q1, Q2 and Q4–Q8 are recorded in Notes with a name and a date.
- **G6.** Matrix totals are recomputed from the filled cells and compared with the outcome of the section 2 rules.

**Fitness functions that would bind a custom runner (shape B). None exists today.**

- **F1.** Import check: no module on the replay path imports a model client. Network block on the replay job, because an import check cannot see raw HTTP calls.
- **F2.** Binary gate: the binary matches the target declared for the run. A simulator build for simulator runs, a device build for hub runs.
- **F3.** Bundle gate: schema, no literal secrets, schema and runner version, manual-test id (condition 17).
- **F4.** Authoring gate: every committed locator is unique on the live screen, at every priority level.
- **F5.** Repair gate: allowed-fields check on the patch (condition 14) and a replay with no model run by CI, not by the authoring agent.
- **F6.** Amber on lower-priority match (condition 6), counted per suite.
- **F7.** READY decided by a CI job with no model access after k passes per platform (condition 11).
- **F8.** Pass-on-retry ledger with a quarantine threshold (condition 16).

## Notes

- **Author:** drafted by a coding agent using the `arch-decide` workflow. Revision 1 on 2026-11-13; revision 2 on 2026-11-13 after the adversarial review.
- **Gate 1, spike authorised by / date:** pending.
- **Gate 2, approved by / date:** pending. The owner is the approval authority for gate 1. Whether gate 2 needs further approvers is owner input Q8. The security review of ADR 0010 applies.
- **Day 0 and start inputs:** not recorded.
- **Owner answers (Q1, Q2, Q4–Q8):** none recorded yet.
- **Matrix totals:** provisional, A +3, B +7, C +23, D 0, E +5. Recomputed at gate 2.
- **Evidence:** [adversarial review of revision 1](../../../../research/mobile-test-automation-adr-0018-review.md); [review of the earlier design](../../../../research/mobile-test-automation-critical-review.md); [revision 1 draft](../../../../research/mobile-test-automation-adr-0018-rev1-draft.md).
