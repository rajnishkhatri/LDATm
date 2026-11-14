---
type: analysis
title: 'SDD Stage 1 — Brainstorm: MVP fast proof of the locator + vision authoring/resolution arm (ADRs 0018–0020)'
description: >-
  Stage-1 brainstorm for a minimum viable proof of the locator-first +
  local-vision-fallback capability that ADRs 0018/0019/0020 register as
  candidates. Audits the premises (the bank-app spike is blocked pre-gate-1;
  the OSS subject workspace is provisioned and live), re-poses the MVP as a
  pre-gate capability rehearsal on open-source subject apps whose results are
  indicative, never gate-2 evidence, generates six directions, validates the
  lead bundle's hypotheses against repo and host evidence, and poses the
  direction-level human gate. Long-term design stays in the backlog.
tags: [mobile-test-automation, sdd-brainstorm, mvp, locator-vision, appium, research]
date: 2026-11-14
status: brainstorm — Stage 1, direction not yet chosen (human gate below)
---

# SDD Stage 1 — Brainstorm: MVP fast proof of the locator + vision arm

**Stage:** SDD Stage 1 (brainstorm / ideation)
**Target:** `mobile-test-automation` · MVP proof of the locator + vision authoring / locator-resolution capability
**Binding:** `.sdd/binding.toml` — constitution `.cursor/rules/architecture-principles.mdc`; ADR home `docs/architecture/adrs/application/mobile-test-automation/`; `test_gate = <none>`; `check_gate = skill-sync drift guard`
**Inputs:** [ADR 0018](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md) (spike charter, pre–gate 1), [ADR 0019](../architecture/adrs/application/mobile-test-automation/0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md) (candidate vision stack for E6), [ADR 0020](../architecture/adrs/application/mobile-test-automation/0020-use-appium-3-behind-a-narrow-device-driver-port.md) (candidate driver layer for the E4 Appium arm), [three-ADR adversarial review](mobile-test-automation-adr-0018-0019-0020-review.md), [subject-apps & OSS landscape study](mobile-test-automation-subject-apps-and-oss-landscape.md)

> Honesty tags as in ADR 0018: **[verified]** checked against this repository or this host on 2026-11-14; **[probed 2026-11-14]** a command run on this Mac today for this brainstorm; **[review]** taken from the three-ADR review; **[estimate]** a judgement, not a measurement; **[gated-on-data]** cannot be measured until a named input exists.

---

## 1. Intent, restated and confirmed

The user asked (2026-11-14): referring to ADRs 0018, 0019 and 0020, build a **minimum viable product as a fast proof that the locator + vision capability works for a reliable authoring / locator-resolution arm**. Focus on the MVP; the long-term solution/design goes to the backlog. First prove the relevant hypothesis.

In ADR terms: the capability under test is the **shape-B arm** — a coding agent authors a test once against a live session (authoring funnel, H11), the test replays with **no model** through a locator ladder over Appium at the ADR 0020 pins (H4-class, H15, H16, H20), and for controls the tree cannot see, the **ADR 0019 deterministic local vision tiers** resolve the target (H6, H13–H19). The deliverable of the MVP is **evidence about these hypotheses**, not a product. Nothing here advances gate 1 or gate 2 of ADR 0018, retires anything, or starts any held task.

## 2. Premise audit

The problem statement is itself a hypothesis. Every load-bearing premise, checked:

| # | Premise | Status | Evidence |
|---|---|---|---|
| P1 | The locator + vision capability is unproven and worth proving first | **verified** | "The design has never run" — no pipeline code, no converted test ([0018:32](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md)). H3, H5, H6, H11 and H13–H21 are unmeasured assumptions (0018 assumption register); ADRs 0019/0020 "build nothing" and are explicitly *not evidence* (0019:12, 0020:12). |
| P2a | A fast proof can start **on the bank subject app** | **refuted** | Gate 1 is not recorded (0018 Notes: "Gate 1 … pending"); `AGENTS.md:35` forbids starting the spike and sending any APP-1 data to a model pre–gate-1/Q4. Q2 builds don't exist. A bank-app MVP is blocked on owner + app-team calendar time, not engineering time. |
| P2b | A fast proof can start **on OSS subject apps** | **verified** | The external subjects workspace exists and is live [probed 2026-11-14]: `~/Documents/LDATm-subjects/` holds `WordPress.app` (iOS sim build) and `WordPress-wordpress-debug.apk`; the localhost WordPress backend answers `HTTP 200` on `:8888/wp-json/`; iOS 18.0 simulators (iPhone 16 family) present; Docker 28.0.1 present; Node 22.14.0 matches the ADR 0020 pin table ([0020:33](../architecture/adrs/application/mobile-test-automation/0020-use-appium-3-behind-a-narrow-device-driver-port.md)). Corpora extracted locally: 142 `TC###` manual cases + 11 Markdown E2E specs ([subjects study §2.3](mobile-test-automation-subject-apps-and-oss-landscape.md)). |
| P3 | Toolchain is ready to run today | **refuted in detail** | [probed 2026-11-14] `appium` is **not installed**, `maestro` is **not installed**, and the ADR 0019 Python stack (`rapidocr`/`cv2`) is **not importable** in system Python; no venv found under `LDATm-subjects` (sweep: system PATH + `LDATm-subjects` to depth 3 — a venv elsewhere would be missed). Install steps are known and pinned (0019 "Complete the pins"; 0020 version table): ~half a day [estimate]. "Fast" survives; "zero setup" does not. |
| P4 | OSS-subject results prove the relevant hypothesis | **partially — must be re-posed** | They prove/refute the **capability class** (can the arm author-and-replay deterministically; does the vision stack give the same decision on real app screens). They are **inadmissible as gate-2 evidence** and do not measure the APP-1 instance numbers: eligible share H2 and blind share H3 are app-specific **[gated-on-data: APP-1 export + builds, post gate 1]**. ADR 0018 makes the same distinction for the review's own pre-gate measurements ("[measured … one Mac, indicative]"), which is the precedent this MVP extends. |
| P5 | "Locator + vision" is one thing to prove | **refuted as framed — split** | The ADRs' own demand-side logic puts identifiers/structural locators ahead of vision: VS-4 (ask for identifiers) outscores VS-1 (the vision stack) +32 to +31, and pixel locators are built only in the >5%-blind, identifiers-refused bands ([0019:70–72](../architecture/adrs/application/mobile-test-automation/0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md), 0018 §2.3). The MVP must therefore measure **demand** (how often vision is even needed on modern trees) separately from **capability** (whether the vision tier behaves when needed), or it proves the wrong thing. |
| P6 | An MVP now violates nothing in the status of record | **verified, with conditions** | The interim hold covers only `T01–T43`/`A01–A45` and draft-spec plans ([0018:144](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md)); this MVP is neither. Q4's five data classes are "of this app" = APP-1 ([0018:139](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md), `AGENTS.md:35`) — OSS app screens and prose are public and outside it. G3 hygiene binds: MVP code, screenshots, templates and builds stay in `LDATm-subjects` (no Git remote), never this repository ([0018:345](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md)). The throwaway carve-out applies: spike-class work is exempt from spec/plan/task gates (0018 §1 "Process", citing the sdd-lifecycle carve-out). |

**Re-posed framing (per P2a/P4/P5), which the human gate below confirms:** the MVP is a **pre–gate-1 capability rehearsal on open-source subject apps**, run on engineering time while the real spike waits on owner/app-team calendar time. It can prove or refute the *capability-class* hypotheses and de-risk the spike's protocol, harness and toolchain; it cannot choose a programme shape, and its numbers enter the record as **indicative**, tagged like the review's own measurements. No live system with an open defect exists (nothing has ever run), so there is no blocking D0 direction.

## 3. Directions (~6)

Three high-probability directions follow named repo patterns; three are exploratory. Each MVP slice is throwaway code living in `LDATm-subjects`, results written back here with honesty tags.

### M1 — Authoring + locator-resolution funnel on WordPress (the E4-Appium-arm dry run) · high-probability · **lead candidate**

**Pattern followed:** ADR 0018 E4 "Appium arm" protocol ([0018:154](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md): author 3 tests as flat throwaway scripts, replay 20×, record per-step latency, screenshot cost, session start, failure causes, "build nothing reusable") + ADR 0020 pin table + the provisioned subjects workspace (reset script `reset-state.sh` exists for ~1 s state resets).
**What it does:** a coding agent authors 3–5 tests from the real `TC###` / AgentTests corpora against a live Appium session on the WordPress iOS simulator build (Android optional second platform); each test replays 20× from fresh install + SQL snapshot reset; every step records which ladder rung resolved it (id → text → structural → offset+under-tap).
**Measures:** authoring funnel yield (H11-class), replay pass rate with no model (H4-class, same build), WebDriverAgent stall rate (H16), session/screenshot costs (H15, H20 — extending the review's indicative numbers), and — the demand-side number — **how often any step needed more than structural locators**.
**Tradeoffs / what breaks if chosen:** model-authoring spend (bounded: a per-test stop-loss copied from 0018 §1 applies); iOS-first leaves Android unmeasured unless the AVD is provisioned; WordPress is hybrid UIKit/SwiftUI, so it under-stresses pure-declarative trees (that is M2/Bitwarden's job). Invariant stressed: reproducibility (the top-3 characteristic the arm exists to serve).

### M2 — Blind-spot census on modern trees (the E3 dry run) · high-probability

**Pattern followed:** ADR 0018 E3 protocol ([0018:153](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md)): dump trees on the screens the selected tests visit, hand-label every touched control reachable / offset-only / blind, report shares with intervals.
**What it does:** runs the census on WordPress (hybrid) **and Bitwarden iOS** (≈99% pure SwiftUI, banking-adjacent UX: masked fields, PIN/biometric unlock, TOTP rings — [subjects study §3.1 slot 4](mobile-test-automation-subject-apps-and-oss-landscape.md)). **Class over instance:** the recurring defect class is "modern declarative trees hide controls"; measuring it on two app classes brackets the bank app's likely band instead of patching one instance.
**Measures:** the class-level H3 analog. **If even pure-SwiftUI/Compose apps sit ≤5% blind, the vision tier is over-weighted and the MVP's headline answer is "locator-first suffices; vision is a narrow fallback"** — the cheapest possible refutation, and a demand-side result (the expensive capability never fires). No model calls; can start the moment Appium is installed.
**Tradeoffs:** hand-labelling effort (~1–2 days); Bitwarden iOS needs a local `xcodebuild` (zero-secret script exists per the subjects study). Stresses: verifiability (the labelled census is the evidence artifact).

### M3 — Vision-tier determinism calibration (the E6 dry run) · high-probability

**Pattern followed:** ADR 0019 pinned stack + E6 protocol ([0018:156](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md)): exactly the pinned libraries (`rapidocr` 3.10.0 recognition-only, `opencv-python-headless` <5.x `TM_CCOEFF_NORMED`, `numpy`+`Pillow`), per-template calibrated thresholds, look-alikes, exact-read stratum, glyph-height floor.
**What it does:** calibrates and evaluates on **real subject-app crops** (WordPress + Bitwarden screens from M2's dumps) instead of Apple Settings/synthetic images, and runs the cross-host arm in a **Docker `linux/amd64` container** [probed: Docker present] — upgrading H14 from "emulated Rosetta, untested on real x86_64" ([0018:74](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md)) to a real x86_64 userland (still not bare-metal CI, stated as such).
**Measures:** H6, H14, H17, H18 analogs on real app pixels; the settle-probe timing (H13/H15) on the one pinned capture path. Entirely local, zero model calls, zero egress — may run before anything else.
**Tradeoffs:** proves the fallback tier, not the authoring arm — alone it answers the user's question only half-way; template corpus is small at first (small-sample rule from E6 applies: report counts + intervals, treat as indicative). Stresses: reproducibility (same decision, not same bits).

### M4 — Maestro-first authoring probe (the shape-A lens) · exploratory

Author the same 3–5 corpus tests with **Maestro + its tool server** (not installed today [probed]; cloud tools blocked and analytics off per 0018 E4 rules) — zero custom code, YAML flows in Git. WooCommerce's 73 public Maestro flows are reference patterns ([subjects study §3.1 slot 2](mobile-test-automation-subject-apps-and-oss-landscape.md)). **Programme-level demand-side:** if an adopted runner reaches the same funnel yield with no custom arm at all, the case for building shape B shrinks to its real-device and vision residuals. **Tradeoffs:** no OCR/icon locators and no physical-iPhone path (0018 alternative A), so it cannot test the vision half; a second vocabulary. What breaks: M4 results seduce toward shape A before the E3-class demand number exists — run it only beside M2, never instead.

### M5 — Matched-pair A/B: locator-only vs locator+vision replay · exploratory

Same authored tests, same build, same host, same seeds and resets; arm 1 caps the ladder at structural, arm 2 enables the ADR 0019 tiers. Measures **what vision buys** (pass-rate delta, amber rate per 0018's Amber rule) rather than whether it works in isolation. **Confounds enumerated:** app build drift (pin one build), capture-path mixing (one source per bundle, 0020 rule 2), display profile (pinned), order effects (interleave runs). **Clean toggle exists** — the tier cap is a flag in our own throwaway harness, so the A/B is admissible as designed (no matched-seed workaround needed). Depends on M1's harness + M3's calibrated thresholds, so it is **wave 2 by construction**.

### M6 — Intake-fidelity probe on authentic foreign prose (ownCloud QA) · exploratory · deferred-behind-M1

**Under-used signal:** the richest public manual-QA corpus already identified in this workspace — `owncloud/QA`, 642 Markdown files of real tabular QA prose with typos and `[AUTO]` Gherkin cross-links ([subjects study §3.1 slot 3](mobile-test-automation-subject-apps-and-oss-landscape.md)) — is catalogued but unused. Author from *that* prose (messy, like a real bank export) against the ownCloud app + one-container `ocis` backend, and score authored tests against the paired Gherkin ground truth. Tests the authoring arm's robustness to prose the WordPress specs are too clean to represent (spine clause M19's concern). **Tradeoffs:** a whole new app + backend to stand up; classic UIKit/XML trees under-stress the vision tier. Defer until M1 shows the funnel works on clean prose.

## 4. Hypotheses for the lead bundle, validated against evidence

Lead bundle = **M2 + M3 in parallel (wave 1a, no model calls), then M1 (wave 1b)** — the minimum set that answers both halves of the user's question (demand for vision; capability of locator-first authoring + vision fallback).

| # | Hypothesis | Verdict | Evidence |
|---|---|---|---|
| HV1 | Works because the subject stack is already provisioned and live | **validated** | [probed 2026-11-14] binaries present, `localhost:8888/wp-json/` → 200, iPhone 16 / iOS 18 simulators listed, snapshot + reset scripts present ([subjects study §4](mobile-test-automation-subject-apps-and-oss-landscape.md)). |
| HV2 | Works because the driver layer is pinned and installable in ~half a day | **validated with correction** | Exact pins exist ([0020:31–38](../architecture/adrs/application/mobile-test-automation/0020-use-appium-3-behind-a-narrow-device-driver-port.md)); host Node 22.14.0 matches [probed]. Correction: nothing is installed yet [probed]; first-session cost is 118 s, 15–18 s after ([0020:118](../architecture/adrs/application/mobile-test-automation/0020-use-appium-3-behind-a-narrow-device-driver-port.md)), so WebDriverAgent prebuild is part of setup. |
| HV3 | Works because real manual-test prose exists locally | **validated** | `LDATm-subjects/corpora/` holds the three WordPress corpora [probed]; 142 `TC###` cases + 11 Markdown E2E specs ([subjects study §2.3](mobile-test-automation-subject-apps-and-oss-landscape.md)). |
| HV4 | Safe because no bank data is touched | **validated** | Q4's five data classes are scoped to APP-1 ([0018:139](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md); `AGENTS.md:35`); subjects are public OSS apps with synthetic runtime-generated credentials in a gitless `.env` ([subjects study §4](mobile-test-automation-subject-apps-and-oss-landscape.md)). |
| HV5 | Safe because it is neither the spike nor held work | **validated** | The spike's experiments are defined on APP-1 and start at day 0 after gate 1 ([0018:137](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md)); the interim hold names only `T01–T43`/`A01–A45` and draft-spec planning ([0018:144](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md)). Precedent: the three-ADR review's own pre-gate local measurements, recorded as indicative throughout 0018/0019/0020. |
| HV6 | Proves the relevant hypothesis | **validated as re-posed, refuted as literally asked** | Proves/refutes capability-class analogs of H3 (band on two app classes), H6, H11, H13–H20. Does **not** measure H2 or H3 on APP-1 and is not admissible at gate 2 **[gated-on-data: APP-1 export + builds]**. The results doc must carry this tag in its header or it becomes the exact "argument instead of measurement" failure ADR 0018 exists to block. |
| HV7 | "Fast" is honest | **validated as a number** | ~0.5 day toolchain install [estimate] + E3-class census 1–2 days + E6-class calibration 3–4 days + E4-arm authoring 3–5 days (ADR 0018's own effort column, [0018:153–156](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md)) ⇒ **wave 1 ≈ 1–2 engineering weeks**, parallelizable to ~1 calendar week [estimate]. Not hours; said plainly. |

Context-blindness check: no hypothesis above references an API, path or helper this repo or host does not contain; every path was listed or probed today. The toolchain sweep's scope is stated in P3.

## 5. Dependency structure and cost axes

- **Do-regardless (hygiene, no gate needed):** pinned toolchain install (Appium 3.9.0 + XCUITest 12.12.4 + UiAutomator2 8.7.3 + Python client per 0020; `rapidocr`/`opencv`/`numpy`/`Pillow` venv per 0019's full-closure pins); results file skeleton `docs/research/mobile-test-automation-mvp-results.md` with honesty tags and the "indicative, not gate-2 evidence" header; all code/screenshots/templates in `LDATm-subjects` (G3).
- **Wave 1a (independent-parallel, zero model calls):** M2 census ∥ M3 vision calibration. Neither needs the other; both feed M5's design.
- **Wave 1b (needs a model/agent for authoring):** M1 funnel. Independent of M2/M3 results but shares the Appium install.
- **Wave 2 (sequenced):** M5 needs M1's harness + M3's thresholds. M4 is independent-parallel to M1 if desired (one extra install). M6 deferred-behind-M1.
- **Capability vs operational deliverable:** this MVP is a **capability proof**. The operational deliverable (the real spike's gate-1 package: owner answers Q1/Q4/Q8, app-team builds, export) is a different goal on a shared substrate, and **its load-bearing cost is calendar time (waiting on four other parties), not engineering time** — the MVP spends otherwise-idle engineering time inside that wait and relieves none of it. Choosing the MVP must not be mistaken for progress on gate 1.
- **Backlog (per the user's instruction):** the shape-B replay spec, `DeviceDriver`/`DeviceLifecycle` ports, settle contract, repair allowlist tooling, triage (E8-class), ownCloud/WooCommerce/Element X portfolio breadth, Android AVD arm if not picked in the gate.

## 6. Human gate — direction-level acceptance only

Constitution check: no direction needs a new ADR now (throwaway carve-out; the stacks exercised are exactly the 0019/0020 registered candidates). One ⚠️ ask-first item, stated up front: wave 1 installs the pinned npm/pip toolchains (~320 npm packages for Appium server + drivers per [0020:77](../architecture/adrs/application/mobile-test-automation/0020-use-appium-3-behind-a-narrow-device-driver-port.md)) **on this personal Mac, for throwaway use** — the bank-mirror approval question stays with the real spike.

Questions (explicit ids; a bare "yes" is not multi-option consent):

- **GQ1 — framing.** Confirm the re-posed framing (P2a/P4): the MVP is a pre–gate-1 capability rehearsal on OSS subjects; results are indicative, never gate-2 evidence. (If your mental model was "start the ADR 0018 spike itself", that is refuted above and needs gate 1 first.)
- **GQ2 — wave-1 bundle.** (a) M2+M3+M1 (recommended lead: demand + vision capability + authoring funnel); (b) M1 only (fastest headline, no demand number); (c) M2+M3 only (zero model spend, defers the authoring proof); (d) add M4 to the chosen bundle.
- **GQ3 — subject scope.** (S1) WordPress iOS only; (S2) WordPress + Bitwarden iOS (recommended: brackets hybrid vs pure-SwiftUI; Bitwarden is banking-adjacent); (S3) also provision the Android emulator arm now.
- **GQ4 — outcome class.** Throwaway/exploratory ⇒ light spec only at sdd-spec (runbook §6 carve-out) — confirm, or name it durable (full spec + plan gates apply).

**Advance:** on acceptance → `sdd-spec` with the chosen bundle + the validated hypotheses HV1–HV7 (light-spec mode if GQ4 confirms throwaway). Loop back here if the framing in GQ1 is rejected.

### Gate outcome — recorded 2026-11-14

- **GQ1: accepted.** The MVP is a pre–gate-1 capability rehearsal on OSS subjects; results are indicative, never ADR 0018 gate-2 evidence.
- **GQ2: M2 + M3 + M1**, with an owner-added constraint: **the authoring arm's LLM reasoning is implemented as skill prose** (a portable skill definition runnable by both Claude and Cursor coding agents), not bespoke orchestration code. This follows the workspace's own dual-projection skill pattern (`.cursor/skills/` + `.claude/skills/`, kept in sync by `tooling/skill-sync/`). Consequence for M1's measurements: the results file records which agent + model executed the skill per authored test, since funnel yield and cost (H10/H11-class) are agent-dependent; running the same skill prose on both agents is an optional comparison arm, not a wave-1 requirement.
- **GQ3: S2** — WordPress (ready today) + Bitwarden iOS (pure SwiftUI, banking-adjacent). Android emulator arm stays in the backlog.
- **GQ4: throwaway — light spec.** Runbook §6 carve-out applies at `sdd-spec`. MVP harness code and all captures stay in `LDATm-subjects` (G3); whether the authoring *skill prose* (which contains no app data) lives in the repo as a skill or stays with the throwaway harness is a placement decision for `sdd-spec`.

**Next stage:** `sdd-spec` (light), input = this document §3 (M2, M3, M1 definitions), §4 (HV1–HV7), and the skill-prose constraint above.
