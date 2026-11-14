---
type: architecture
title: ADR 0018 — Gate the proposed reset on a measured spike; retire nothing unless it is accepted
description: 'Revision 3 of the proposed architectural reset, still a Proposed spike charter sitting before gate 1. Records the direction (a model authors a test once, a runner with no model replays it), compares five programme shapes including adopting an existing runner and staying on the real-device cloud, and defers the choice of shape to a time-boxed spike of eight experiments with thresholds, a programme-stop floor and a stop-loss. E4 now carries a small local Appium arm so the spike measures the shape ADRs 0019 and 0020 describe. Moves the admissibility questions (Q1, Q8) and the data question (Q4) to gate 1. States the conditions that bind whichever shape is built and keeps every Accepted ADR and signed-off spec in force until this ADR is accepted.'
tags: [architecture, mobile-test-automation, adr, arch-decide, spike-charter]
---

# ADR 0018. Gate the proposed reset on a measured spike; retire nothing unless it is accepted

## Status

**Proposed — revision 3 (2026-11-14). Not in force. Pre–gate 1.**

- **Nothing is retired, superseded or withdrawn by this document.** ADRs 0001–0010 and 0012–0015 remain Accepted. ADRs 0011, 0016 and 0017 remain Proposed. ADRs 0019 and 0020 remain Proposed (see the bullet on them below). The spine spec and both approved plans keep their recorded status.
- **Two owner decisions, recorded separately.**
  - **Gate 1, spike go-ahead.** The owner approves this charter: experiments, thresholds, the programme-stop floor, the stop-loss, data and model rules, frozen matrix weights, and the owner answers that gate 1 now requires (Q1, Q4 and Q8 — see section 5). Approval authorises section 1 of the Decision only. It is recorded in Notes with a date. It does not change this Status and retires nothing.
  - **Gate 2, acceptance.** After the results file exists, the owner chooses a shape. This ADR is then revised to state that shape as its decision (revision 4) and is accepted or rejected. A decision is requested within ten working days [estimate] of the completed results.
- **What gate 1 covers.** Gate 1 authorises ADR 0018's spike only. The thresholds and flip triggers that ADRs 0019 and 0020 add are hypotheses to be measured in the spike, not approvals granted at gate 1, unless the owner records otherwise in Notes (register entry 4).
- **ADRs 0019 and 0020 are registered candidates, not evidence.** [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md) is the registered candidate vision stack for experiment E6. [ADR 0020](0020-use-appium-3-behind-a-narrow-device-driver-port.md) is the registered candidate driver layer for the Appium arm of E4 (added in this revision). Both are Proposed, both build nothing, both carry the assumptions added to the register in this revision, and both fall with ADR 0018: if this ADR is rejected or lapses, each is marked "not pursued" alongside it. Neither is a measurement, and neither is admissible as evidence in the gate-2 decision.
- **If accepted at gate 2,** each earlier ADR is superseded or carried forward as set out in the Consequences table. Supersession links are written on both sides at that point, not before.
- **If rejected, or on lapse,** this ADR stays Proposed and carries a dated "not pursued" note. The draft Python spec is closed as not pursued. ADRs 0019 and 0020 are marked "not pursued" with it. The pointer notes and the root `AGENTS.md` paragraph added on 2026-11-13 are removed. The status of record on 2026-11-12 governs, and the holes the [earlier review](../../../../research/mobile-test-automation-critical-review.md) found in that design stand.
- **Lapse rule, split into two dates.** There are two lapse conditions (register entry 10). **Gate 1 lapse:** if gate 1 has not been recorded in Notes by **[OWNER TO DECIDE: gate 1 date]** (the review computes this as 2026-12-11, twenty working days from 2026-11-16, nineteen with US Thanksgiving [review]), this ADR lapses. **Day 0 lapse:** once gate 1 is recorded, if day 0 (defined in section 1) is not reached within **[OWNER TO DECIDE: days from gate 1 to day 0]** working days of gate 1, this ADR lapses. Splitting the date separates the owner's own go-ahead, which the owner controls, from the start inputs that depend on at least four other parties (review finding S9).
- **Raw spike evidence is kept until all three ADRs are decided.** The spike's results, measurements and authored tests are not deleted when ADR 0018 is accepted. ADRs 0019 and 0020 are decided after ADR 0018, on the same evidence (review finding K5), so the evidence is retained until ADR 0018, ADR 0019 and ADR 0020 have each been accepted, rejected or marked not pursued, and only then deleted from the location named in section 1.
- **Revision history.** Revision 1 (2026-11-13) proposed retiring the Java era on acceptance, with no measurement gate. Revision 2 (2026-11-13) added the measurement gate, five compared shapes, and the conditions, after an [adversarial review of revision 1](../../../../research/mobile-test-automation-adr-0018-review.md). Revision 3 (2026-11-14) applies the [three-ADR adversarial review](../../../../research/mobile-test-automation-adr-0018-0019-0020-review.md): it adds a local Appium arm to E4 so the spike measures the shape ADRs 0019 and 0020 describe, moves Q1, Q4 and Q8 to gate 1, makes E1–E8 scorable, fixes the decision table, adds a programme-stop floor, re-scores the matrix with a host-cost row, and registers ADRs 0019 and 0020 as candidates. Revision 1 is kept as a [replaced draft](../../../../research/mobile-test-automation-adr-0018-rev1-draft.md); the revision-1 review's citations of ADR lines resolve against that draft.

Tags used below. **[verified]**: checked against this repository on 2026-11-14. **[review]**: taken from the three-ADR adversarial review, which reports fetching the primary source on 2026-11-14; not re-checked here. **[measured 2026-11-14, one Mac, indicative]**: a local measurement the review ran on one loaded Apple-silicon Mac, an iOS 18.0 simulator, Apple's Settings app and synthetic images; no Android, no Linux, no subject app. **[assumption]**: unmeasured. **[estimate]**: a reviewer's judgement, not a measurement.

## Context

### Forces

1. **The design has never run.** [verified] The workspace holds 17 earlier ADRs and 88 planned task ids (`T01`–`T43`, `A01`–`A45`). It holds no pipeline code, and no real manual test has been converted.
2. **The design of record did not start.** [verified] Implementation was deferred on a small local toolchain gap (critical review, lines 82–85) and stayed deferred for three months. As specified, a run on the real-device cloud cannot produce a verdict, because the required "AI features off" attestation has nothing to attest (critical review, hole B11).
3. **The core idea is sound and mainstream.** A model authors a test once against a live session. A runner with no model replays it. The earlier review rated this level with current practice.
4. **A measurement may be possible within days.** [assumption] If the app runs on a local simulator (H1), a first measurement needs only a build and a test account.
5. **Revision 1 changed the problem as well as the solution.** It dropped the six constraints of record listed below. The only recorded authority was the phrase "and owner direction" in the first-draft log entry. What that direction covered is owner input Q8.
6. **Every number that carries the case for a simulator-first shape is unmeasured.** That includes revision 1. The earlier review's second recommendation, a two-week spike on 20 real tests against a live real-device session, has not been run.
7. **The two candidate ADRs describe a shape the spike did not measure.** ADRs 0019 and 0020 apply only to shape B, a thin custom runner over Appium. As chartered through revision 2, the spike's replay experiment E4 ran one existing runner (candidate: Maestro) and recorded no Appium session, no step latency and no WebDriverAgent behaviour (review finding X1). This revision adds a small Appium arm to E4 so that shape is measured.

### Constraints of record that the proposal would change

Risk-report finding labels are relabelled `RR-E3` and `RR-E4` below so they do not collide with spike experiments E3 and E4 (review finding S16).

| Constraint | Source [verified] | Proposed change | Changed by / date | Owner input |
|---|---|---|---|---|
| Tests run on real-device cloud hardware (Perfecto, the incumbent cloud) | `docs/research/mobile-test-automation-brainstorm.md:16,22`; ADR 0016 matrix row "Drives Perfecto (bank-fixed)" | Simulators first | Not recorded | Q1, Q8 |
| Java / Spring Boot stack | brainstorm:32 | Python for any new code | Not recorded | Q7, Q8 |
| Copilot in phase 1, internal LLM gateway in phase 2 | brainstorm:33-34, 52 | Other coding agents and external models | Not recorded | Q4, Q8 |
| Model providers hosted inside the bank; prompts never leave | `docs/architecture/risk/mobile-test-automation/risk-report.md:776-777` (risk items RR-E3, RR-E4) | Screenshots, UI trees and manual-test text sent to a model | Not recorded | Q4, Q8 |
| On-premises data residency | ADR 0006 status line | Not addressed | Not recorded | Q4, Q8 |
| Audit controls: screening, lineage, evidence store, named certifier | ADRs 0009, 0011, 0012; spine spec CF9 | Reduced to what audit asks for | Not recorded | Q5, Q8 |

These constraints stay binding until the owner waives them. With all six in force, only shapes C and E below are admissible. Which constraints the owner can waive alone, and which need security, audit or the release authority, is owner input Q8, now asked at gate 1.

### Assumption register

Each row is an unmeasured claim with no source in the repository. H1, H2, H4, H7, H10 and H11 underlie every simulator-first shape. H3, H5, H6 and H8 are specific to the staged parts of shape D. H9 applies to any custom runner. H13–H21 are the assumptions the two candidate ADRs add (review finding X7); each is tested by an experiment in this revision or is left explicitly unmeasured. Each assumption is replaced by a measurement before acceptance, or the capability that relies on it stays out of scope (Decision, section 3).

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
| H9 | A custom interpreter is small (about 600 lines) [estimate] and a first test takes days [estimate] | Not measured by the spike. Replaced by the dated build list required by condition 4 |
| H10 | Authoring cost is covered by existing seats. [review] Copilot has been token-metered since 2026-06-01, with 19 US dollars of model usage included per Business seat per month and 39 per Enterprise seat, so ten authored tests at the stop-loss ceiling exceed a seat's monthly allowance and need an approved overage budget | Token and time record from E4 |
| H11 | Most simulator-eligible manual tests can be authored into a replayable test | E4 authoring funnel |
| H12 | The app team supplies binaries only and will not add identifiers to a counted list of controls | Q2, and the request priced under E3 |
| H13 | Pixel settle (a multi-frame screenshot diff) is effective at proving a screen has stopped moving, and adds value over the drivers' own idle and explicit waits | Not measured; see condition 20 and review finding X4. The E6 settle probe (change this revision) gives an indicative number or settle is recorded unmeasured |
| H14 | Text recognition and template matching give the same decision for the same control on a different host class, per platform, including a real Linux x86_64 host for Android | E6 (cross-host arm). [measured 2026-11-14, one Mac, indicative] Output is not bit-identical across CPU architectures; decoded text agreed in most tests and differed on 2 of 360 hard crops; real Linux x86_64 is untested |
| H15 | Local screenshot capture on a simulator is fast enough for a per-step pixel settle | Appium arm of E4 (screenshot cost). [measured 2026-11-14, one Mac, indicative] WebDriver full frame about 80 ms; `simctl` 190–520 ms |
| H16 | WebDriverAgent does not stall often enough to break replay on SwiftUI screens | Appium arm of E4 (WebDriverAgent stall rate and page-source cost) |
| H17 | Text recognition reads amounts and labels exactly from a tight crop | E6 (exact-read stratum). [measured 2026-11-14, one Mac, indicative] Recognition-only on a tight crop read 480 of 480 amounts; the default pipeline split or dropped them |
| H18 | A minimum glyph height exists below which text recognition is unreliable | E6 records glyph height. [measured 2026-11-14, one Mac, indicative] Misread 16% at 17 px or below against 2% at 20 px or above on synthetic crops |
| H19 | Two capture paths give the same frame of the same static screen | Appium arm of E4 and E6. [measured 2026-11-14, one Mac, indicative] WebDriver and `simctl` frames differed on 1.52% of pixels, in the Dynamic Island and home-indicator bands |
| H20 | A fresh Appium session is cheap enough for E4's fresh-install-per-replay budget | Appium arm of E4 (session start time). [measured 2026-11-14, one Mac, indicative] 118 s first session, 15–18 s after |
| H21 | The UiAutomator2 Compose test-tag mapping is available on the real-device cloud hub | Q2 / infrastructure; the hub arm of E4 confirms. [review] The setting exists in the driver since 8.4.0 and is probably absent on the hub |

Outside evidence on H4. [review] One published replay study reports 70.7% to 79.8% of actions reused without a model on real devices. The earlier review quotes 82% to 88% for the same paper in another setting, with one to four points of task success lost when a model handles the remainder ([arXiv 2610.31712](https://arxiv.org/abs/2610.31712)). Action reuse is not a run pass rate. The result bears on H4 and on the value of a model fallback on failure. Separately, the repository's planning assumption is that 20–30% of tests touch some drift per monthly release (`docs/research/mobile-test-automation-poc-brainstorm.md:499`). That implies a burst of failures on each new build, not a steady 1%.

### Alternatives considered

- **A. Adopt an existing runner and build only an authoring skill.** [review] Maestro flows are YAML in Git, and its tool server gives a coding agent screen inspection and replay. The repository rejected it earlier for three reasons: simulator-only on iOS, unable to drive the real-device cloud, and a second vocabulary beside the old test format. Simulators-first removes the first. The second stands for any real-device tier. The third falls only if the old format is dropped. It has no text-recognition or image locators and no physical-iPhone support.
- **B. Thin Python interpreter over Appium.** Structural locators, relative offsets inside a located element, and exact text only. Human triage, with an agent drafting a repair on request. It speaks standard Appium, so a real-device hub stays reachable. This is the shape [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md) and [ADR 0020](0020-use-appium-3-behind-a-narrow-device-driver-port.md) describe. Python because no code exists in either language, so switching cost is zero. The reason given for Python over Java is one-sided and corrected here: the Java Appium client's October 2026 release broke its API (critical review, lines 451–455), but the Python Appium client has itself shipped four major versions since 2023, the latest in August 2026 [review], so Python is not the more stable client; only the local vision stack (ADR 0019) makes Python a hard requirement (review finding K13).
- **C. Stay on Appium and the real-device cloud** (Perfecto, the incumbent cloud named across the repository; "the device cloud" below means this). Add model-assisted authoring through Copilot and the Appium tool server. Closest to the constraints of record, but not a clean keeper of them: model-assisted authoring still sends page source and screenshots to a model, so it does not keep the "prompts never leave / screens never sent to a model" constraint (review finding S2). That is Q4. [review] The incumbent cloud also hosts iOS simulators and Android emulators behind the same hub.
- **D. Revision 1 in full.** Shape B plus three further parts: locators based on text recognition and image matching; model triage that runs before any alert and routes each failure to a repair pull request for human merge, one retry, or a defect report; and a later agent runtime with memory stores. Described by the [draft spec](../../../../sdd/specs/o7-python-vision-pipeline.spec.md), now on hold.
- **E. The design of record.** Java spine and the o7 interpreter fork (ADRs 0001–0017).
- **Rejected outright: a vision model on every run.** It pays for a model on every step of every run and gives run-to-run variance. No option above uses it.

### Trade-off matrix (provisional)

Scale: `++` (+2) strong advantage, `+` (+1) advantage, `0` neutral, `−` (−1) weakness, `−−` (−2) strong weakness. No mark is a veto. `?(En)` means experiment En decides the cell; `?(Q4)` means owner input Q4 decides it. Scores are [estimate]. Weights are proposed and are the owner's to change at gate 1, then frozen (register entry 9). The first three rows are the gated top-3 characteristics from `docs/architecture/worksheets/mobile-test-automation/characteristics-worksheet.md` section 7. The host-cost row is new this revision (review finding K8): higher is cheaper.

Scoring basis: A to D are scored with the conditions of Decision section 4 applied, because those bind whichever shape is built. Where an option as drafted would score lower, the cell says so. E is scored as specified, with the earlier review's holes deducted where they bear on the row.

| Factor (weight) | A. Adopt runner | B. Thin interpreter | C. Stay on device cloud | D. B plus staged parts | E. Design of record |
|---|---|---|---|---|---|
| Reproducibility: stable replay with no model (5) | `+` `?(E4)` | `+` `?(E4)` | `0` `?(E4 hub arm)` device-cloud variance, pending | `0` `?(E4,E6)` pixel locators add host sensitivity | `+` as specified; never run |
| Security and privacy: data leaving, agent authority (5) | `0` `?(Q4)` screens reach the authoring agent; third-party tool server | `0` `?(Q4)` same; own capture path can screen | `0` `?(Q4)` also sends page source and screenshots to a model (S2); pending, corrected down from `+` | `0` `?(Q4)` same as B at authoring; as drafted `−` for unscreened failure-path data (S9) | `+` as specified; unbuilt |
| Verifiability: faithful to the manual test, evidence a sign-off accepts (5) | `0` `?(E7)` relies on condition 17 | `0` `?(E7)` relies on condition 17 | `0` `?(E7)` human reviews generated code; fidelity still rides E7, pending | `0` `?(E7,E8)`; as drafted `−` for automatic READY | `0` certifier and fidelity grading as specified; cannot issue a verdict on the device cloud (critical review B11) |
| Real-device coverage (4) | `−−` no physical iPhone | `+` standard Appium hub | `++` | `0` pixel steps are simulator-only (condition 2) | `++` as specified |
| Reaches controls the UI tree cannot see (3) | `−` | `−` | `0` vendor features, unmeasured | `+` `?(E3,E5,E6)` | `−` |
| Build and maintenance cost (4) | `++` a skill and CI wiring | `0` own a runner | `+` conventions and a skill | `−` largest of the new shapes; thresholds to calibrate and maintain | `−−` 88 planned task ids, none started |
| Time to first measured evidence (4) | `++` | `+` | `+` if device access exists | `0` a thin slice in weeks; the full shape in months | `−` first test planned at week 3 of the spine; not started in three months |
| Fit with constraints of record (3) | `−` | `−` | `++` | `−` | `++` |
| Failure handling per release: triage and repair of drifted tests (4) | `−` human triage, no drafted repair | `0` agent drafts a repair on request | `−` generated-code upkeep | `+` `?(E8)` advisory triage and drafted patch (condition 12) | `−` no repair path; a person edits each test |
| Host and infrastructure cost to run and scale (3, higher = cheaper) | `0` `?(E4)` sim/CI hosts; a device cloud adds the real-device tier | `0` `?(E4)` own runner on sim/CI | `−` `?(E4 hub arm)` ongoing device-cloud minutes | `−` `?(E4,E6)` pinned host class and more | `−` device-cloud minutes; unbuilt |

**Provisional totals** at the proposed weights, with `++` = 2 down to `−−` = −2, weights summing to 40 and a maximum of 80: **A +3, B +7, C +15, D −3, E +2.** [estimate] Worked from the cells: A = 5+0+0−8−3+8+8−3−4+0 = 3; B = 5+0+0+4−3+0+4−3+0+0 = 7; C = 0+0+0+8+0+4+4+6−4−3 = 15; D = 0+0+0+0+3−4+0−3+4−3 = −3; E = 5+5+0+8−3−8−4+6−4−3 = 2.

How to read them:

- They are not a result. **Eighteen of the fifty cells** (ten rows × five shapes) wait on an experiment or on Q4. A one-step change in a weight-5 cell moves a total by five points.
- As scored today C leads, by less than in revision 2. Correcting C's security cell from `+` to a pending `0` (it also sends screens to a model) removed five points, and the new host-cost row removed three; its lead over B fell from sixteen points to eight.
- C's lead rests on three rows the owner can re-weight or that an answer can flip: real-device coverage (Q1), fit with constraints of record (Q8), and security and privacy (Q4, where C is no longer a clean advantage). If the owner waives those constraints, A and B close most of the gap.
- B and C carry no `−−`. A and E each carry one `−−`. D now carries none; its weakest cells are `−`.
- The rules in Decision section 2 choose the shape. The filled matrix must agree at gate 2, or the disagreement is recorded in Notes and the owner decides (compliance G6).

## Decision

**We will run a time-boxed spike of eight experiments, with a small Appium arm added to the replay experiment so the shape ADRs 0019 and 0020 describe is itself measured, and choose the programme shape from the measurements using the rules below. We will retire nothing unless this ADR is accepted, and we will not settle the reset on argument.**

**Why.** The agent workflow's own rule is to record a deferred decision with the specific information that would unlock it when deciding is premature (`arch-decide` step 2). Deciding is premature here: twenty-one assumptions are unmeasured and six constraints of record are unconfirmed.

- **Technical.** The spike replaces the assumptions it tests with numbers and leaves the rest out of scope. E1 to E3 take about three days [estimate] and show whether simulators are viable and whether pixel-based locators are needed at all. The Appium arm of E4 produces the first step-latency, screenshot-cost and WebDriverAgent-stall numbers, without which ADR 0020 has no data to be accepted or flipped on (review finding X1).
- **Business: cost and time to market.** Deferral costs three to five working weeks [estimate]. Committing to shape D first risks months of build on capabilities the app may not need [estimate]. Committing to shape A first risks a second migration if the blind-control share or a real-device requirement rules it out [estimate]. The spike also produces the first converted real tests, which no earlier phase did.

### 1. The spike

- **Process.** It runs as a throwaway spike, which the SDD lifecycle exempts from spec, plan and task gates (`.cursor/skills/sdd-lifecycle/SKILL.md:53`). The workspace's check gates and hooks stay on. Spike code is disposable and is not the start of a product.
- **Roles.** Spike lead: **[OWNER TO DECIDE: spike lead]**. App-team contact: **[OWNER TO DECIDE: app-team contact, by role not name]**. The independent second person who labels E3 and E5, seeds the defects for E7 and E8, and classifies E4 failures is not the person who authors the E4 tests: **[OWNER TO DECIDE: independent second person]**.
- **Start inputs.** The subject app and test environment, referred to in this repository by the aliases in the appendix (APP-1, ENV-TEST); their real names live outside the repository (see "Data classification" below). The manual-test export for that app. At least two synthetic test accounts per platform and a way to reset them. One Mac with Xcode and the Android toolchain that can reach the test environment. A simulator build and an emulator build (Q2). Approval to install the candidate runner, the Appium server and drivers, Node.js and a JVM on that host. An agreed way to produce ten known-bad states per platform for E7.
- **Time box.** Day 0 is the day the owner records gate 1 and the start inputs in Notes and the build request is sent. E2 starts on day 0. E1 is resolved per platform by working day 5 (see E1 below). Fifteen working days [estimate], counted from the day E1 passes, cover E1 to E4 and E7. **The clock pauses while the spike is waiting for the Q4 approver's answer** (review finding S4): E1, E2, E3 and the E6 settle/cross-host work may run during that pause, because they send nothing to a model, but E4, E5 and E8 may not start until Q4 is answered in Notes. If E5, E6 or E8 is triggered, the owner records a second box of at most ten working days [estimate] before it starts.
- **Real elapsed ceiling.** The two boxes allow up to fifteen plus ten working days, plus up to ten working days for the gate-2 decision and the E1 slack, so **up to about forty working days to a decision** [review], before any pause for the Q4 approver. This is stated plainly because the per-experiment effort figures understate it (review finding S15).
- **Data and models.** Synthetic test accounts only. **No manual-test text, screenshot, UI tree, log or authored flow of this app goes to any model or coding agent until Q4 is answered in Notes with a named approver and a date** (shared data rule; review finding K2 widened Q4 from three data classes to five). E1, E2, E3 and the E6 settle and cross-host work send nothing to a model and may run before Q4. E4, E5 and E8 wait for it.
- **Data classification and where real values live.** The results file, Notes and the appendix use aliases only. No bank name, app name, environment name, person's name, or list of which app protections were switched off is written into this repository (review finding K1). The real names, the protections-off list, the owner answers that name people, and the host and directory that hold the builds and screenshots live in **[OWNER TO DECIDE: location outside the repository that security has approved for these facts]**. This repository has a github.com remote whose visibility must be confirmed before any of these facts could be written here; they are not written here.
- **Where it lives.** Spike code, app builds, screenshots, UI-tree dumps, icon templates, expected-text strings and credentials never enter this repository. They stay in the location the owner names above (default: a local directory with no Git remote) and are deleted only after all three ADRs (0018, 0019, 0020) are decided (Status). Credentials are typed by a person or read from the OS keychain; how they reach E4's unattended replays is defined under E4. They are never pasted into a prompt, a file or a log.
- **Test selection.** E2 sorts a random sample of 50 tests [estimate] from the export, or all of them if fewer, drawn from the population and seed agreed with the QA lead (register entry 56); whether the sample is per platform or shared is recorded in the results file before sorting (see E2). E3 uses the first 20 simulator-eligible tests in sample order. E4 uses the first 10 of those 20; its Appium arm uses three of those ten. The lists are written into the results file before E3 starts. No test is swapped out. A test that cannot be authored is recorded as attempted and failed, with the reason.
- **Results.** One file, `docs/research/mobile-test-automation-spike-results.md`, written to the aliases and data rules above. Per experiment: date, who ran it (by role), tool and driver versions, the sample list, measured value, threshold, outcome, and any deviation from this charter.
- **Interim hold.** From gate 1 until the spike reports or this ADR lapses, no task of the design of record (`T01`–`T43`, `A01`–`A45`) and no plan or task list for the draft spec is started. The hold changes no status.
- **Allowlist, not a blanket block.** Replay cannot run with outbound network simply blocked, because a replay must reach the driver server, the test backend, and — for the hub arm — a device cloud (review finding K3). The control is an **allowlist** with a named enforcement point: **[OWNER TO DECIDE: allowlist enforcement point]** permits only the driver server, the test backend and (for the hub arm) the device cloud, and denies all other egress, including any model endpoint, during replay. For a custom runner this becomes fitness function F1 plus the allowlist; for the spike it is a host-level rule the spike lead sets.

Thresholds are per platform unless a row says otherwise. All thresholds are [estimate] and are the owner's to change at gate 1, then frozen (register entry 9).

| # | Experiment | Effort [estimate] | Threshold / scoring |
|---|---|---|---|
| E1 | **Launch check.** Obtain a simulator `.app` and an emulator-compatible `.apk` from the app team. Install and log in by hand with a test account. Record which protections were switched off (outside the repository) and whether a new build variant had to be created. | Half a day | **Outcomes are per platform and split by cause.** (a) *Technical fail:* a build is supplied and login fails — simulators cannot be the first target on that platform; this is evidence. (b) *Not delivered:* no installable build by the app team's own written delivery date — this is a calendar fact, not evidence; it **pauses the clock for that platform and selects nothing** (review finding S1). The owner is told and decides whether to wait or to start that platform on the hub. |
| E2 | **Suite triage.** Count the suite from the export. Sort the 50 sampled tests into simulator-eligible, needs a real device, retire, using the **eligibility criteria agreed with the QA lead and attached to the charter before the export is opened** (register entry 4; review finding S5), with an explicit **"cannot tell until E1"** bucket. Record whether the sample is drawn per platform or shared. Eligible share is eligible divided by (50 minus retire minus cannot-tell). | Half a day | One line, no band contradiction (review finding S5): **eligible share under 50% → a real-device tier is planned from the start.** The 50-test sample gives about ±14 points [estimate], so the owner is shown the interval alongside the point estimate, but the decision line is a single 50%. The "cannot tell until E1" tests are resolved after E1 and the share recomputed. |
| E3 | **Blind-spot census.** On the screens the 20 selected tests visit, dump the UI tree on both platforms with the **tool, driver version and settings named in the protocol appendix** (review finding S7): Appium at the pinned drivers; on Android run the UiAutomator2 **Compose test-tag mapping (`mapTestTagToResourceId`) both on and off** and report both shares (review finding D4); if the E4 runner is Maestro, also dump with `maestro hierarchy` and report both. Hand-label every control those steps touch against the written definition of **blind** in the appendix. | 1–2 days | Report **three shares** per control, per screen and per test (review finding K4): **reachable** (by id, text or structural locator), **reachable only by an offset tap** (needs condition 7's under-tap check; record whether the target has a located tree parent), and **blind** (no committed locator finds it). Per blind control record: text or icon, glyph height in pixels, and whether a located parent smaller than the screen exists. Minimum sample: **[OWNER TO DECIDE: E3 minimum control count]** (at least 50 touched controls per platform [estimate]); report a binomial interval on the blind share. Bands: **≤5% blind** → pixel locators are not built, E5/E6 not run; **>5% and ≤15% blind** → price an identifier request; **>15% blind** → see the decision table. |
| E4 | **Replay stability and authoring funnel.** Author the 10 selected tests in listed order with the existing runner named by the owner at a pinned version, through its tool server. Replay each 20 times per platform. **Each replay starts from a fresh install and a reset test account**, both defined per platform in the appendix. Pin the runner version (register entry 11). **Block the runner's cloud tools and switch its analytics off** (review finding S14): for Maestro, set `MAESTRO_CLI_NO_ANALYTICS` and withhold cloud login/key; for any tool server, disable its cloud and telemetry paths (register entry 73). **Credentials for about 400 unattended logins** (200 replays × two platforms [estimate]) reach the app only by **[OWNER TO DECIDE: credential path for unattended replays]** — e.g. a pre-authored login subflow that reads from the OS keychain at runtime — never entering a file, prompt or log (review finding K10); if a fresh install raises a new-device challenge, record it and the owner decides whether E4 can run unattended (register entry 49). **Appium arm (added this revision; mandatory if Q1 is yes or unanswered at gate 1, otherwise at the owner's choice):** author **three of the ten** tests once into a flat throwaway script against a local simulator using ADR 0020's pinned Appium version, and replay each 20 times. Record per-step latency, page-source cost, screenshot cost, session start time, and failure causes. **Build nothing reusable:** no test format, no port, no locator ladder (review finding X1; recommendation 1). **Optional hub arm:** if device-hub access exists in the time box, author three of the ten with Appium and replay each 20 times on the incumbent hub at its pinned Appium version (3.6.0 is the hub default from 2026-11-15 [review]), with the pass threshold below. **One drift replay:** if a new app build arrives within the time box, replay the authored tests once against it to get a first breakage number (review finding S13). | 3–5 days | **Pass rate** is defined per platform as three consecutive green replays per test (review finding S3). **An unauthored test counts as 20 failures** (the full replay budget), so the authoring funnel cannot be hidden. **Report per test**, not only in aggregate. Say in the results file whether each test was **authored once or once per platform**. **Mixed failure causes** are classified by the independent second person into runner, test, data, environment or app (section 2.0); the 97% line is computed over all 200 runs per platform after classification. **Authoring funnel threshold for H11:** **[OWNER TO DECIDE: minimum share of the ten that reach three green replays]** (at least 7 of 10 [estimate]). 200 clean runs only bound the same-build failure rate below about 1.5% (95% confidence, treating runs as independent) [review]; they cannot confirm H4. More than 6 runner or test failures falsifies it. 97% or better with no custom code removes the case for a custom interpreter. **Appium/hub-arm pass threshold:** at least 2 of the 3 arm tests reach three consecutive green replays per platform [estimate]; the arm's latency and stall numbers are recorded whatever the pass result. |
| E5 | **Grounding accuracy.** At least 50 labelled cases per group (tree-covered, blind) of screen, instruction and target box, labelled by a person, run through the model named in the Q4 answer. **Small-sample rule:** if fewer than 50 distinct blind cases exist, report the count and treat the result as indicative, with the binomial interval stated. **Owner decision (review finding K6):** may a person mark the few blind targets by hand at authoring, so that ADR 0019 depends on E6 only and E5 is not required to unlock it? **[OWNER TO DECIDE: hand-marking of blind targets at authoring — yes/no]** | 1–2 days | Pass: 95% on covered and 85% on blind [estimate]. Anything less on blind, or a pass on one group only: not passed. Fifty cases give about ±10 points [estimate]. |
| E6 | **Pixel-locator stability, bound to the ADR 0019 stack.** Run **exactly the stack ADR 0019 pins** (not the Appium images plugin), on one named capture path (review finding X6, register entry 12). Evaluate on a **different host class**, including a **real Linux x86_64 host for Android** (not a second identical Mac, which proves nothing about laptop-to-CI; review finding X2). Use **separate thresholds for text recognition and for icon matching** (they behave differently; review finding V1). Add an **exact-read stratum for text recognition** on tight crops, and a **small settle probe** that times a two-frame pixel diff on the pinned capture path — **or state that pixel settle is unmeasured** (review finding X4). **Small-sample rule:** the counted list of blind controls may not hold 30 distinct targets; if it holds fewer, report the count and the interval and treat the result as indicative (review finding K12). Calibrate per template on 15 targets on one host; evaluate on 15 other targets on the second host class and a second runtime, 50 fresh captures each, plus 30 look-alikes, disabled states and dark mode. | 3–4 days | Per template, at the calibrated threshold: every held-out target found in every environment and no look-alike matched; counted per target, not per attempt. Text-recognition exact-read stratum: report exact-match rate against the manual test's expected string, with glyph height. State the statistical bound on the sample used. **E6 may run before Q4**, since the stack is local and nothing leaves the host (review finding S11). |
| E7 | **Seeded defects.** The independent second person names **[OWNER TO DECIDE: ten defects total or ten per platform]** defects (the review notes "ten per platform" is the stronger reading; review finding S12), each a violation of one manual test's expected result, and states how it is produced (app-team build, test data, or a response stub) and **which test should catch it**. Each is run against that test. Caught means the test fails at the step that checks the violated result. | 2–3 days | At least 9 of 10 caught [estimate]. 8 or fewer: not usable as release evidence. Ten cases are a screen, not a rate; a suite that truly catches 80% of defects passes "9 of 10" fairly often by luck (review finding S12), so the result is reported with that caveat. |
| E8 | **Triage confusion matrix.** At least 60 seeded failures in total: at least 20 real defects (the E7 defects plus more) and at least 10 each of drift, infrastructure and mixed. Three trials each, with a throwaway triage prompt. | 4–5 days | No real defect labelled drift or flake in any trial, and no real defect whose drafted repair then passes replay. Otherwise triage is advisory only. A clean result on 20 defects bounds the miss rate only below about 14% [review]; holding back alerts needs the separate ADR of section 3 and a larger sample: 60 defects with no miss bound it below about 5% [review]. |

E5 and E6 run only where section 2.3 calls for them: in the >15%-blind refused band, and in the >5–≤15%-blind refused band only if the owner opts in for the counted list. E6 may additionally run as the registered candidate check for ADR 0019 at the owner's choice, and may run before Q4 since its stack is local (review finding S11). E8 runs only if the owner asks for a triage measurement (register entry 25).

**Stop-loss that can fire during authoring** (review finding S8). Authoring stops the moment a **single** test passes **[OWNER TO DECIDE: per-test human-minute ceiling]** human minutes (60 is the current figure [estimate]) without reaching three consecutive green replays on both platforms, or passes **[OWNER TO DECIDE: per-test token/dollar ceiling]** of model spend by the agent's own usage log (25 US dollars is the current figure [estimate], which exceeds a Copilot Business seat's monthly allowance [review], so an overage budget is needed). It no longer waits for an average over tests 6 to 10, which exists only after all ten are authored. E7 still runs on the tests already authored. **Total ceiling** (review finding, recommendation 11): the whole spike also stops if it passes **[OWNER TO DECIDE: total person-day ceiling]** person-days or **[OWNER TO DECIDE: total model-spend ceiling]** of model spend across all experiments and both boxes, held by **[OWNER TO DECIDE: budget holder]**. In any stop case the results file is completed with what was measured, and section 2 says what follows.

### 2. How the measurements choose the shape

The percentage lines in the tables below (the 5% and 15% blind bands, the 50% eligible-share line, the 97% E4 pass line, the 3% WebDriverAgent-failure line) are the [estimate] thresholds defined in section 1 and are frozen at gate 1; they are decision rules, not measurements.

**2.0 Who classifies, and the pre-registered failure-class map.** The independent second person (not the E4 author) classifies every E4 failure into exactly one of **runner, test, data, environment, app**, before the 97% line is applied (review finding S10, X1). The map from a dominant failure class to a shape is pre-registered here so it is not argued after the data is seen:

| Dominant E4 failure class | Points to |
|---|---|
| data or environment or app | No shape; the cause is fixed and E4 repeated. The runner is not implicated. |
| runner, and the Appium arm shows a standard Appium session does **not** hit the same failures | A custom runner (shape B) is the candidate: the existing runner is the limiting factor and Appium does not share the fault. |
| runner, and the Appium arm shows the **same** failures on Appium | No custom runner is indicated by this alone; the owner decides, because the fault is not the existing runner's vocabulary. Note the circularity with ADR 0020's iOS flip trigger, which flips iOS **away** from Appium at a 3% WebDriverAgent-failure line (review finding X1): if the Appium arm itself shows >3% WebDriverAgent failures, that is recorded as input to ADR 0020, not as a shape-B selection. |

**2.1 Admissibility (owner answers and E1, E2).** Read first; an earlier row limits the later sub-tables.

| Outcome | Consequence |
|---|---|
| Q1 says release sign-off needs real devices, or E2 eligible share is under 50% | Shape A cannot be the only runner. The choice narrows to B or C. If Q1 is yes or unanswered at gate 1, the Appium arm and the hub arm of E4 are **mandatory**. |
| Q4 allows only Copilot or in-bank models | Only authoring through those endpoints is allowed, in any shape. |
| E1 technical-fails on both platforms | Shape C on real devices. This ADR is rewritten or rejected. |
| E1 technical-passes on one platform only | The spike continues on the passing platform, and the other platform is planned on a device hub (shape B or C) from the start. The shape is chosen from the **passing platform's** results; this is the one case where the worse platform does not decide, because the other platform was never a simulator candidate (fixes the review's named collision in finding S10). |
| E1 "not delivered" on a platform | The clock pauses for that platform and nothing is selected (see E1). |

**2.2 Runner choice (E4 and the Appium arm), read only after 2.1 leaves a choice.** The blind-control band from E3 does **not** gate this sub-table (it is applied as an overlay in 2.3), which removes the revision-2 collision where the A/B rows were preconditioned on E3 while another row routed other E3 bands to them (review finding S10).

| Outcome | Consequence |
|---|---|
| E4 at 97% or better on the existing runner, failures not dominated by data/environment/app | Shape A, unless 2.1 excluded it, in which case Shape B or C. |
| E4 below 97%, failures dominated by runner, Appium arm clean (per 2.0) | Shape B. |
| E4 below 97%, failures dominated by data/environment/app (per 2.0) | No shape; fix the cause and repeat E4. |
| E4 below 97%, failures dominated by runner, Appium arm shows the same failures (per 2.0) | Owner decides (see 2.0); record the Appium-arm numbers as input to ADR 0020. |

**2.3 Blind-control handling (E3 bands), applied as an overlay on the shape chosen in 2.2.** Bands are half-open so no share falls in two rows (fixes the 5%-boundary collision in finding S10):

| Outcome | Consequence |
|---|---|
| E3 ≤5% blind on both platforms | No pixel locators; E5/E6 not required. |
| E3 >5% and ≤15% blind, identifiers granted | Add the identifier list as a dependency; no pixel locators. |
| E3 >5% and ≤15% blind, identifiers refused | Tests that touch blind controls stay manual and are counted. The owner **may** open ADR 0019 for the counted list only, and if so E5 (unless hand-marking is chosen) and E6 run; a pass unlocks ADR 0019 for that list only (register entry 13; mirrored in ADR 0019 Status). The worse platform decides. |
| E3 >15% blind, identifiers refused, E5 (or hand-marking) and E6 pass | Shape B plus pixel locators for the counted list only, under [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md). |
| E3 >15% blind, identifiers refused, E5 or E6 not passed or not run | Tests that touch blind controls stay manual. If that takes eligible coverage under 50%, the first row of 2.1 applies. |

**2.4 Release-evidence and triage gates.**

| Outcome | Consequence |
|---|---|
| E7 at 8 of 10 or fewer | No shape is release evidence until authoring fidelity is fixed (condition 17) and E7 is repeated. |
| E8 not passed or not run | Model triage is advisory only. No alert is held back. |

**2.5 Programme-stop floor and cost stop-loss.**

| Outcome | Consequence |
|---|---|
| The automatable share of the suite — the product of E2's eligible share, one minus the E3 blind share that stays manual, and E4's authoring-funnel yield — falls below the floor | **[OWNER TO DECIDE: programme-stop floor on the automatable share of the suite]**. Below it, no shape is chosen and the programme is reconsidered (review finding K9). The three shares are multiplied in the results file and compared with the floor. |
| The cost stop-loss or the total ceiling fires | The measured cost is recorded. The owner decides whether authoring is viable in any shape. |

**Shape C is measured only by the optional hub arm of E4.** If that arm does not run and the rules or the matrix point to C, three of the E4 tests are authored with Appium and replayed 20 times each on the incumbent hub, at the hub's pinned Appium version, against the Appium/hub-arm pass threshold, before C is chosen.

**Shape D as one up-front commitment is not an outcome of this spike.** Its parts are reached one at a time on shape B: pixel locators through E3, E5/E6 and ADR 0019; alert-holding triage through E8; the agent runtime by a later ADR.

### 3. Out of scope for this ADR

Each needs its own evidence. ADR 0019 and ADR 0020 are the registered candidate records for the first and third of these, filed before the evidence and admissible only as preferences (Status):

- pixel-based locators (text recognition and image matching) — candidate record [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md), evidence from E3/E5/E6;
- model triage that holds back or redirects alerts — no candidate record yet, evidence from E8;
- the device-driver layer for a custom runner — candidate record [ADR 0020](0020-use-appium-3-behind-a-narrow-device-driver-port.md), evidence from E3 and the Appium arm of E4;
- the later agent runtime, its memory stores, and any new cloud vendor — no candidate record.

### 4. Conditions that bind whichever shape is built

Numbering follows section 6.3 of the revision-1 adversarial review. **There are eighteen conditions. There is no condition 9**: the old condition 9 (a custom interpreter is small and a first test takes days) was folded into assumption H9 and condition 4's dated build list, so the numbers run 1–8 and 10–19 and the count is eighteen, not the nineteen the index stated (review finding S16, now corrected in the index). Conditions 1 to 5 concern this record. Condition 2 and 12–19 bind every shape. Conditions 6–8, 10 and 11 bind a custom runner (shape B). The draft spec is not signed off until it carries the conditions that apply to it.

Status of the record-level conditions: 1 and 4 are met by this revision. 3 is met with provisional totals. 5 is met in part: each changed constraint is listed, but who changed it and when, and the named approver for data leaving, are open (Q4, Q8).

**Scope**

1. Decisions are split. This ADR covers the spike, replay with no model, and simulators first. Section 3 lists what is excluded.
2. Simulators first, not simulators only. The trigger for adding a real-device tier is E2 under 50% or a yes to Q1. For a custom runner, every test is runnable on structural locators alone against a device hub, except steps on the counted list of blind controls, which are flagged simulator-only. Shape A has no physical-iPhone path: choosing it means a triggered real-device tier needs a second runner, and the owner accepts that in Notes.
3. The matrix includes adopting a runner and staying on the device cloud, scores the top-3 characteristics, gives every option its weaknesses, shows totals, and carries a host-cost row.
4. Every unmeasured number is tagged and tied to an experiment or to an owner input. A stop-loss and a total ceiling are stated. Before any build, a dated build list with an estimate per item replaces H9.
5. Each changed constraint is listed with who changed it, when, and the owner input that would confirm it.

**Replay (custom runner)**

6. A match on a lower-priority locator than the one authored is reported amber, not pass (see "Amber" below). The runner is described as "stops on first unresolved step", not "always fails closed".
7. A tap at an offset first checks what is under it. For a target absent from the tree, that check needs pixels, so plain shape B already carries a pixel check (review finding K4); E3 records whether an offset-tap target has a located parent.
8. "Absent" means every committed locator returns nothing and a positive anchor for the expected screen is present.
10. A complete environment pin list: Xcode and OS runtime, system image, graphics mode, locale, font scale. Operations for install, reset, back, pickers, conditionals, one-time passcodes and biometrics. A declared setup and teardown contract per flow.
11. READY is per platform, after k consecutive passes, decided by a CI job that has no model access. k is set from E4.

**Triage, repair and authoring (every shape)**

12. Model triage starts advisory. It annotates a red build and may draft a patch. It holds back nothing until E8 passes and a separate ADR says so.
13. The failure classes include test data or state, intended product change, test-authoring defect, and unknown. Unknown always reaches a human.
14. A repair patch may change only an allowed list of fields, never an assertion's expected value. CI enforces the list. A repair lands only as a pull request that a human merges. Icon templates and match thresholds are versioned artifacts with a review rule and **have a defined place on the allowed list**, changeable only through that human-merged pull request (review finding K11; detailed in [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md) Assets). An **OCR expected string is an assertion's expected value** — it comes from the manual test — and is therefore **never** on the allowed list. A template is a crop of an app screen and carries a screenshot's data rules (it lives outside the repository).
15. Every flow declares whether it has irreversible side effects. Nothing retries or re-walks automatically past the first irreversible step.
16. A suite-level circuit breaker, a spend cap, a defined behaviour when the model is unreachable, and a ledger that counts every pass-on-retry.
17. A named human approves each authored test against the manual test. The test carries the manual-test id, the intent of each step, a schema version and a runner version.
18. The spec states where a shared locator lives and shows that one changed element is one repair.
19. Each security principle carried from an earlier ADR is restated as a numbered requirement with its own check. This includes screening of untrusted input, an allowlist for deep links, no raw secret held by an agent, and the egress allowlist on the replay job (not a blanket block; see section 1).

**Amber.** A match on a lower-priority locator than the one authored, or any step that resolves only by an offset tap whose under-tap check is weaker than the authored locator, is **amber**. An amber step is **not** a pass: it does **not** count toward E4's three consecutive green replays, it does **not** count toward READY, and a run containing an amber step is **not** release sign-off evidence (review finding K7; the draft spec's treatment of amber as a pass is overridden here). Amber is surfaced to the human reviewer and recorded in the pass-on-retry ledger (condition 16).

**Inputs to the later pixel-locator ADR ([ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md))**

- Any region search is relative to a located element and must be unique in the whole viewport (review amendment 7, second half).
- Image matching is limited to non-text icons unless E6 shows no false match on text-bearing look-alikes. It is never used to assert text or amounts (amendment 9).
- One pinned text-recognition engine (amendment 10, first clause).

### 5. Owner inputs

Numbering follows section 7 of the revision-1 adversarial review. Q3 is answered by E1, Q9 by alternative A, and Q10 by the Status section. The minimum decision set M1–M11 in section 8.1 of the three-ADR review maps onto these.

Needed before the spike starts (gate 1):

- **Q1 (moved to gate 1).** Does release sign-off require real-device execution? Who accepted simulator evidence, and where is that written? One answer can remove shape A or make the Appium and hub arms mandatory before any spike work (review finding X3). **[OWNER TO DECIDE: Q1 answer]**
- **Q8 (moved to gate 1).** What was the owner direction behind revision 1? Which of the six constraints can the owner waive alone, and which need another approver (security, audit, the release authority)? **[OWNER TO DECIDE: Q8 answer, marking each constraint row 'mine to waive' or naming the approver]**
- **Q2.** Who supplies a simulator `.app` and an emulator `.apk` each release, and with which protections switched off (recorded outside the repository)? Would that team add identifiers (or expose Compose test tags as resource ids) for a counted list of controls? Who can produce ten known-bad builds or backend states per platform for E7? **[OWNER TO DECIDE: Q2 — app-team answers]**
- **Q7, spike part.** Who runs the spike, and on which Mac? **[OWNER TO DECIDE: Q7 spike host and lead]**
- **Q4 (asked at gate 1; its answer is still required only before E4, E5 and E8).** Which model endpoints and coding agents may receive **manual-test text, screenshots, UI trees, logs and authored flows** of this app (five data classes; review finding K2)? May a **third-party tool server** be connected to the coding agent, and which of its outbound data paths are disabled? Is the **Copilot tool-server policy** enabled (it is disabled by default on business plans [review])? Is test-environment data synthetic? Who is the named approver? Does the on-premises residency answer still hold? Asking at gate 1 lets the approver work in parallel; the clock pauses while waiting (section 1). **[OWNER TO DECIDE: Q4 approver and answer]**

Needed before acceptance (gate 2):

- **Q5.** Which of the earlier audit controls does internal audit require, including where run reports and defect reports are stored and for how long? **[OWNER TO DECIDE: Q5 answer]**
- **Q6.** Who is accountable when a real defect is labelled drift or flake, and what miss rate is acceptable? **[OWNER TO DECIDE: Q6 answer]**
- **Q7, build part.** Who builds and maintains the chosen shape, on which CI hosts, and how large is the manual suite? **[OWNER TO DECIDE: Q7 build answer]**

## Consequences

**Costs of deferring (not yet signed off)**

- Three to five working weeks of effort [estimate] — up to about forty working days of elapsed time [review] — pass before a programme shape is chosen. Calendar time depends on the app team (E1, E7), on the Q4 approver (the clock pauses for that wait), and on device-hub access (the hub arm).
- The workspace carries two designs for that period: the design of record, under the interim hold, and a draft spec on hold.
- This spike runs on simulators. It measures shape C only through the optional hub arm.

**What each option not taken today would have given**

- Accepting revision 1 would have given one committed direction, a specified replay contract (per-platform locators, a wider step vocabulary, bounded waits and a settle check) and a path to controls the UI tree cannot see. We passed because it would have superseded fourteen accepted decisions on unmeasured numbers.
- Adopting shape A today would have reached a first replay within days [estimate]. We passed because it has no physical-iPhone path and its fit with the app is unmeasured.
- Choosing shape C today would have kept most constraints of record and leads the provisional totals. We passed because nothing about it has been measured either, device access has not been shown, and even C sends page source and screenshots to a model at authoring, so it does not keep the "prompts never leave" constraint untouched (review finding S2).
- Staying with the design of record would have kept every constraint of record. It has not produced a running test in fifteen weeks.

**If accepted, by shape.** A gives up a physical-iPhone path. B means owning and maintaining a runner (and, if chosen, binds [ADR 0020](0020-use-appium-3-behind-a-narrow-device-driver-port.md) and, where pixel locators are needed, [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md)). A, B and D send app screens to a model at authoring, which needs Q4; so, at authoring, does C. C keeps device-cloud dependence and generated-code upkeep.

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
| 0019, 0020 | Proposed candidate records (this revision) | Accepted at gate 2 only if the shape and experiments they depend on are selected and pass; otherwise marked not pursued with ADR 0018 | Shape, E3/E5/E6, Appium arm |

**Follow-on work not done here**

- The characteristics worksheet, component design, style decision and risk report are revisited after the shape is chosen, not before.
- The draft spec stays on hold. If shape B is chosen, its in-scope parts are revised against the conditions that apply. Otherwise it is closed as not pursued.
- **Naming.** In this ADR "o7" means the Java interpreter fork of ADR 0016. The Python draft is called shape D. Renaming the draft spec, its CLI and its package so that "o7" does not name two systems waits for the spec revision.
- **File names.** This file and the ledger were renamed on 2026-11-13, before any commit, from `0018-retire-o1-to-o6-and-adopt-python-o7-vision-augmented-pipeline.md` and `docs/sdd/RETIRED-O1-JAVA-ERA.md`. The revision-1 review lists them under those first-draft names.

## Compliance

**For this ADR, now (manual review at each commit, by the owner):**

- **G1.** No file will state the Java era, the spine, ASH-Capture, the device cloud or any of ADRs 0001–0017 as retired, withdrawn, killed, replaced or superseded by this ADR while this Status is Proposed. The archived first draft and the reviews, which describe it, are the only exceptions. Check: a search for those words across `docs/`, `AGENTS.md`, `.cursor`, `.claude` and `tooling` at each commit.
- **G2.** Gate 1 will be recorded in Notes before any experiment runs.
- **G3.** No spike code, app build, screenshot, UI-tree dump, icon template, expected-text string or credential, and no bank name, app name, environment name, person's name or protections-off list, will be committed to this repository (review findings K1, K11).
- **G7 (new).** The results file and Notes will be checked at each commit for bank-identifying facts; a search for the real app and environment names (held outside the repository) finds nothing in `docs/`.

**Before acceptance:**

- **G4.** The results file will exist and will have a measured value against every threshold that was run, including the Appium-arm latency, screenshot, page-source and session-start numbers and the automatable-share product.
- **G5.** Owner answers Q1, Q2, Q4–Q8 will be recorded in Notes with a role and a date (names held outside the repository).
- **G6.** Matrix totals will be recomputed from the filled cells and compared with the outcome of the section 2 rules; a disagreement is recorded in Notes and the owner decides.

**Fitness functions that would bind a custom runner (shape B). None exists today.**

- **F1.** Import check: no module on the replay path imports a model client. The egress allowlist (section 1) on the replay job, because an import check cannot see raw HTTP calls, permits only the driver server, the test backend and the device cloud.
- **F2.** Binary gate: the binary matches the target declared for the run. A simulator build for simulator runs, a device build for hub runs.
- **F3.** Bundle gate: schema, no literal secrets, schema and runner version, manual-test id (condition 17).
- **F4.** Authoring gate: every committed locator is unique on the live screen, at every priority level.
- **F5.** Repair gate: allowed-fields check on the patch (condition 14) and a replay with no model run by CI, not by the authoring agent.
- **F6.** Amber on lower-priority match (condition 6), counted per suite; amber never counts as a pass (see "Amber").
- **F7.** READY decided by a CI job with no model access after k passes per platform (condition 11).
- **F8.** Pass-on-retry ledger with a quarantine threshold (condition 16).

## Notes

- **Author:** drafted by a coding agent using the `arch-decide` workflow. Revision 1 on 2026-11-13; revision 2 on 2026-11-13 after the revision-1 adversarial review; revision 3 on 2026-11-14 after the three-ADR adversarial review.
- **Gate 1, spike authorised by / date:** pending. Gate 1 now also requires the owner's answers to Q1, Q4 and Q8 and the frozen matrix weights.
- **Gate 2, approved by / date:** pending. The owner is the approval authority for gate 1. Whether gate 2 needs further approvers is owner input Q8. The security review of ADR 0010 applies.
- **Day 0 and start inputs:** not recorded.
- **Owner answers (Q1, Q2, Q4–Q8):** none recorded yet.
- **Matrix weights frozen on:** pending (register entry 9).
- **Matrix totals:** provisional, A +3, B +7, C +15, D −3, E +2 (max 80). Recomputed at gate 2.
- **Evidence:** [three-ADR adversarial review](../../../../research/mobile-test-automation-adr-0018-0019-0020-review.md); [adversarial review of revision 1](../../../../research/mobile-test-automation-adr-0018-review.md); [review of the earlier design](../../../../research/mobile-test-automation-critical-review.md); [revision 1 draft](../../../../research/mobile-test-automation-adr-0018-rev1-draft.md).

### Gate 1 checklist (Notes)

Gate 1 is not recorded until every line is marked. Where a line names a real person, app or environment, the mark records that the fact exists and where it lives, not the fact itself.

- [ ] Q1 answered (real-device sign-off) and recorded.
- [ ] Q8 answered (which constraints the owner can waive alone; the rest routed to a named approver).
- [ ] Q4 asked, approver named, and the five data classes stated; answer may follow before E4.
- [ ] Q2 answered by the app team: builds with protections off, delivery date, identifier request, known-bad states.
- [ ] Spike host, spike lead and independent second person named (Q7 spike part).
- [ ] Manual-test export source, population, seed and the written eligibility criteria (with the "cannot tell until E1" bucket) attached (QA lead; register entries 4, 56).
- [ ] E3 tree-dump tool, driver versions and settings fixed; Compose tag mapping to be run on and off.
- [ ] E4 runner and pinned version named; Appium arm and hub arm marked mandatory or optional (mandatory if Q1 is yes or unanswered).
- [ ] Appium server, both drivers and the Python client pinned to exact versions installable from the bank's mirrors (register entry 11).
- [ ] Thresholds, the 97% counting rule, the stop-loss, the total ceiling and the programme-stop floor frozen; matrix weights frozen.
- [ ] Gate 1 date and day 0 date fixed (the two lapse dates).
- [ ] Location outside the repository for bank-identifying facts named and approved; egress allowlist enforcement point named.
- [ ] Whether E8 runs, and whether hand-marking of blind targets at authoring is allowed, decided.

### Appendix: one-page spike protocol (definitions frozen at gate 1)

Every term below is defined before the export is opened (review finding S6). Weights and thresholds are frozen at gate 1.

- **Aliases.** APP-1 — the subject app. ENV-TEST — the test environment. The app team, the spike lead and the independent second person are referred to by role. Real names live outside the repository.
- **Export fields.** The columns the manual-test export must contain: id, steps, expected results, platform tag, priority. Source and format recorded (register entry 54).
- **Eligibility criteria.** The written rules, agreed with the QA lead, for sorting a test into simulator-eligible, needs-a-real-device, retire, or "cannot tell until E1". Draft rule of thumb (to be corrected by the app team and QA lead): needs a real device if it depends on camera capture, NFC or wallet, SMS or call passcode with no bypass, hardware attestation, Bluetooth, carrier state or device performance; biometrics, push, location, deep links and dark mode usually work on simulators.
- **Sampling method.** Random sample of 50 from the agreed population with a recorded seed; per platform or shared, recorded before sorting.
- **Tree-dump tool.** Appium at the pinned drivers; Android with `mapTestTagToResourceId` run both on and off; `maestro hierarchy` as well if Maestro is the E4 runner. Versions and settings recorded.
- **Reset.** The per-platform procedure that returns a test account to a known starting state between replays.
- **Fresh install.** The per-platform procedure that removes and reinstalls the app build before a replay.
- **Control.** A single interactive or asserted-on UI element a test step touches.
- **Blind.** A control for which every committed locator (id, text, structural, offset-with-under-tap) returns nothing while a positive anchor for the expected screen is present. Reachable-only-by-offset-tap is a separate category, not blind.
- **Known-bad state.** A reproducible way (app-team build, test data, or a response stub) to make one manual test's expected result false, named with the test that should catch it (E7).

### Collected owner decisions (placeholders)

Every `[OWNER TO DECIDE: …]` in this ADR, in one list:

1. Gate 1 date (the first lapse date; review computes 2026-12-11).
2. Days from gate 1 to day 0 (the second lapse date).
3. Spike lead.
4. App-team contact (by role).
5. Independent second person.
6. Location outside the repository for bank-identifying facts (app, environment, people, protections-off list, build/screenshot host).
7. Egress allowlist enforcement point.
8. Q1 answer (real-device sign-off).
9. Q8 answer (which constraints the owner can waive alone).
10. Q2 — app-team answers (builds, protections off, delivery date, identifier request, known-bad states).
11. Q7 spike host and lead.
12. Q4 approver and answer (five data classes; third-party tool server; Copilot tool-server policy).
13. Q5 answer (audit controls and retention).
14. Q6 answer (accountability and acceptable miss rate).
15. Q7 build answer (who builds and maintains; CI hosts; suite size).
16. E3 minimum control count.
17. E4 minimum authoring-funnel share (H11).
18. Credential path for about 400 unattended replays.
19. E5 hand-marking of blind targets at authoring (yes/no).
20. E7 — ten defects total or ten per platform.
21. Per-test human-minute ceiling (stop-loss).
22. Per-test token/dollar ceiling (stop-loss).
23. Total person-day ceiling.
24. Total model-spend ceiling.
25. Budget holder.
26. Programme-stop floor on the automatable share of the suite.
27. E4 runner and its pinned version; whether the Appium arm and hub arm are mandatory.
28. Appium server, both drivers and the Python client exact versions.
29. Frozen matrix weights and the date frozen.
