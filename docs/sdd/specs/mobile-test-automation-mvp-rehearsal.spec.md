---
type: specification
title: 'Light spec: LDATm MVP capability rehearsal (wave-1 bundle M2+M3+M1 on WordPress iOS + Bitwarden iOS)'
description: >-
  Light EARS specification (throwaway carve-out) for the pre–gate-1 LDATm
  capability rehearsal chosen at the Stage-1 human gate of 2026-11-14: the
  blind-spot census (M2), the vision-tier determinism calibration (M3) and the
  authoring + locator-ladder funnel (M1), on WordPress iOS and Bitwarden iOS,
  with the authoring arm as portable skill prose. Every result is indicative,
  never ADR 0018 gate-2 evidence. Harness code and captures live only in the
  subjects workspace; this repository receives the spec, the task list and the
  results document.
tags: [sdd, specification, mobile-test-automation, mvp, capability-rehearsal, locator-vision]
---

# Light spec: LDATm MVP capability rehearsal

**Status:** SIGNED 2026-11-14 — human approved AC-0 through AC-R and the task list, including the 2026-11-14 execution model. CQ1–CQ5 are answered individually under §8. R01 and the Wave B toolchain record are on main. M2/M3 proceed on WordPress after the Bitwarden vault-list stop.
**Mode:** light spec under the **throwaway carve-out** confirmed at the Stage-1 gate (GQ4, [brainstorm §6](../../research/mobile-test-automation-mvp-locator-vision-brainstorm.md)): one spec + task list, no separate plan document, constitution and `check_gate` stay on.
**Honesty header:** every number this rehearsal produces is **indicative — never ADR 0018 gate-2 evidence**. It measures capability-class analogs of the assumption register's H3, H6, H11 and H13–H20 on open-source subjects; it measures nothing about APP-1 **[gated-on-data: APP-1 export + builds, post gate 1]**.
**Binding:** `.sdd/binding.toml` — constitution `.cursor/rules/architecture-principles.mdc`; `check_gate = python3 tooling/skill-sync/skill_sync.py check` (green on 2026-11-14, exit 0); `test_gate = <none>`.
**Inputs:** [Stage-1 brainstorm + gate record](../../research/mobile-test-automation-mvp-locator-vision-brainstorm.md) (§3 slices, §4 HV1–HV7, §6 gate outcome), [ADR 0018](../../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md) (E3/E4/E6 protocols, assumption register, G3, Amber rule, stop-loss), [ADR 0019](../../architecture/adrs/application/mobile-test-automation/0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md) ("Complete the pins", compliance assertions), [ADR 0020](../../architecture/adrs/application/mobile-test-automation/0020-use-appium-3-behind-a-narrow-device-driver-port.md) (per-target version table, capture rules), [subjects & OSS landscape study](../../research/mobile-test-automation-subject-apps-and-oss-landscape.md) (§2.3 corpora, §3.1 slot 4, §4 workspace).

Honesty tags as in ADR 0018: **[verified]**, **[probed 2026-11-14]**, **[review]**, **[estimate]**, **[gated-on-data]**.

---

## 1. Problem and goal

The locator + vision capability that ADRs 0018/0019/0020 register has never run. The rehearsal buys the two numbers the Stage-1 audit says must be separated (premise P5):

- **Demand** — how often vision is even needed on modern declarative trees (M2: the E3-class census; H3 analog).
- **Capability** — whether the pinned vision stack decides deterministically on real app pixels (M3: the E6-class calibration; H6/H13/H14/H17/H18 analogs), and whether a coding agent can author tests that replay with no model through the locator ladder (M1: the E4-Appium-arm-class funnel; H11/H15/H16/H19/H20 analogs).

The deliverable is **evidence in the results document**, not a product. Nothing here advances ADR 0018 gate 1 or gate 2, retires anything, or starts any held task.

## 2. Scope and boundaries

**In scope:** M2 + M3 + M1 (Stage-1 gate GQ2) on **WordPress iOS** (hybrid UIKit/SwiftUI, provisioned and live) + **Bitwarden iOS** (≈99% pure SwiftUI, banking-adjacent UX) (GQ3 = S2). Authoring arm as **portable skill prose** runnable by Claude and Cursor coding agents (GQ2 owner constraint).

**Out of scope:** the ADR 0018 spike and every held task (`T01–T43`, `A01–A45`); APP-1 or any bank data, name or environment fact; the Android emulator arm (backlog); M4 (Maestro probe), M5 (matched-pair A/B), M6 (ownCloud prose probe) — backlog; any reusable runner, test format, `DeviceDriver` port or settle contract (ADR 0018 E4: "build nothing reusable"); UiAutomator2 installation (its 8.7.3 pin is recorded for the backlogged arm only).

**Placement (ADR 0018 G3):**

| Artifact | Lives in |
|---|---|
| Harness code, authored test scripts, tree dumps, screenshots, crops, templates, thresholds, app builds, containers, credentials | `~/Documents/LDATm-subjects/` only (no Git remote) |
| This spec, the task list, the results document | This repository |
| Authoring skill prose (no app data) | Decision §5 — this repository, dual-projected (CQ1 signed 2026-11-14) |

M1 sends OSS app screens, trees and prose to a coding agent — admissible because the subjects are public and Q4's five data classes are scoped to APP-1 (HV4). M2 and M3 make **zero model calls**; M3 additionally has **zero egress**.

## 3. Traceability

| Criterion group | Hypotheses it serves |
|---|---|
| AC-0 toolchain + hygiene | HV1, HV2, HV4, HV5 |
| AC-2 census (M2) | H3 analog; HV6 |
| AC-3 vision calibration (M3) | H6, H13, H14, H17, H18 analogs; HV6 |
| AC-1 authoring funnel (M1) | H11, H15, H16, H19, H20 analogs; HV3, HV7 |
| AC-R results document | HV6, HV7 (and closes the loop on all of the above) |

## 4. Acceptance criteria (EARS — failure paths first)

### AC-0 — Toolchain and hygiene

- **AC-0.1 (IF-THEN).** IF any installed version deviates from the pins — Appium server 3.9.0, XCUITest driver 12.12.4, `Appium-Python-Client` 6.1.6 (Node 22.14.0 already on host [probed 2026-11-14]); `rapidocr` 3.10.0 recognition-only, `numpy` 2.5.4, `Pillow` 13.0.0, `onnxruntime` 1.32.0 (conservative line 1.31.1 [review]), `opencv-python-headless` capped below 5.x (4.14.0.94) — THEN the actual version is recorded in the results document **before** any measurement is taken, or the run stops.
- **AC-0.2 (IF-THEN).** IF the vision environment starts with effective `onnxruntime` intra-op or inter-op threads ≠ 1, or `cv2` at 5.x or above, THEN the startup assertion fails and no vision measurement runs (ADR 0019 compliance assertion).
- **AC-0.3 (IF-THEN).** IF the Bitwarden iOS simulator build (zero-secret `Scripts/update_test_local_config.sh` + `xcodebuild`, [subjects study §3.1 slot 4](../../research/mobile-test-automation-subject-apps-and-oss-landscape.md)) or its local `vaultwarden` backend is not working within half a day [estimate], THEN the failure is recorded and M2/M3 proceed on WordPress alone — a recorded scope shrink, not a silent swap.
- **AC-0.4 (Ubiquitous).** No spike-class artifact enters this repository: no harness code, app build, screenshot, UI-tree dump, icon template, expected-text string or credential (G3 verbatim, extended to the rehearsal). Checked manually at each commit.
- **AC-0.5 (Ubiquitous).** Credentials are synthetic, live only in gitless mode-600 `.env` files or the local `vaultwarden` store, and never enter prose, logs, the repository, or a model context.
- **AC-0.6 (WHEN).** WHEN Appium is installed, WebDriverAgent is prebuilt once before any replay batch (first session 118 s, 15–18 s warm [review]), and first/warm session-start times are recorded (H20 analog).

### AC-2 — M2 blind-spot census (ADR 0018 E3 dry run)

- **AC-2.1 (IF-THEN, failure first).** IF a touched control cannot be located by any committed locator-ladder rung (id → text → structural → offset+under-tap), THEN it is labelled **blind** and the census records per blind control: text or icon, glyph height in pixels, and whether a located parent smaller than the screen exists (E3 protocol).
- **AC-2.2 (IF-THEN).** IF the blind share is ≤5% on both apps, THEN the results document states the demand-side headline plainly — "locator-first suffices; the vision tiers are a narrow fallback" — and M3's numbers enter the record as calibration evidence only.
- **AC-2.3 (WHEN).** WHEN trees are dumped, the tool, driver version and settings are named in the results document, at the AC-0.1 pins.
- **AC-2.4 (Ubiquitous).** Every control the pre-registered screens touch is hand-labelled into exactly one of **reachable / offset-only / blind** (offset-only additionally records whether the target has a located tree parent); shares are reported per control, per screen and per app, with a binomial interval on the blind share; minimum sample ≥50 touched controls per app [estimate] (CQ5).
- **AC-2.5 (WHERE).** WHERE the app is WordPress, the census screens are those touched by a pre-registered selection from the local `TC###`/AgentTests corpora; WHERE the app is Bitwarden, a pre-registered banking-adjacent screen list is used (CQ2). Both lists are written into the results document **before** labelling starts, and no screen is swapped afterwards.

### AC-3 — M3 vision-tier determinism calibration (ADR 0019 stack; E6 dry run)

- **AC-3.1 (IF-THEN, failure first).** IF any look-alike matches at a template's calibrated threshold, or any held-out target is missed in any tested environment, THEN that template **fails**; results are counted per target, never per attempt.
- **AC-3.2 (IF-THEN).** IF the settle probe is not run, THEN the results document states "pixel settle: unmeasured" explicitly (H13 analog; the probe itself: time a two-frame pixel diff on the pinned capture path).
- **AC-3.3 (Ubiquitous).** The stack is exactly the ADR 0019 pins (AC-0.1/AC-0.2); thresholds are calibrated **per template**, with **separate thresholds for text recognition and icon matching**; templates and crops come from M2's dumps and captures of real WordPress + Bitwarden screens, not synthetic images.
- **AC-3.4 (WHEN).** WHEN cross-host determinism is evaluated, calibration runs on the macOS host (~15 targets [estimate]) and evaluation on held-out targets inside a Docker `linux/amd64` container — a real x86_64 userland, CPU still emulated on Apple silicon, **not** bare-metal CI, stated as such (H14 analog) — with fresh captures per target plus look-alikes, disabled states and dark mode. Small-sample rule: report counts and intervals; treat as indicative.
- **AC-3.5 (WHEN).** WHEN the exact-read stratum runs, recognition-only OCR on tight crops is scored for exact match against the expected string, reported with glyph height, and the misread rate is reported above and below the 20 px floor estimate (H17/H18 analogs).
- **AC-3.6 (Ubiquitous).** M3 makes zero model calls and has zero egress; it may start as soon as its toolchain tasks are done.

### AC-1 — M1 authoring + locator-ladder funnel (ADR 0018 E4 Appium-arm dry run)

- **AC-1.1 (IF-THEN, failure first).** IF a test under authoring passes the per-test stop-loss — 60 human-minutes or 25 US dollars of model spend by the agent's own usage log, both [estimate], copied from ADR 0018 §1 (CQ4) — THEN authoring of that test stops, it is recorded as attempted-and-failed with the reason, and it counts as a funnel failure. No test is swapped in to replace it.
- **AC-1.2 (IF-THEN, amber).** IF a replay step resolves on a lower ladder rung than authored, or by an offset tap whose under-tap check is weaker than the authored locator, THEN the step is **amber — never a pass**: it does not count toward three consecutive green replays (ADR 0018 Amber rule).
- **AC-1.3 (IF-THEN).** IF a replay fails, THEN the failure is classified into exactly one of runner / test / data / environment / app before any pass rate is computed.
- **AC-1.4 (Ubiquitous).** 3–5 tests are authored from a pre-registered selection out of the local `TC###`/AgentTests corpora (written into the results document before authoring); authoring is performed by a coding agent executing the portable skill prose (§5) against a live Appium session on the WordPress iOS simulator build; the results document records **agent, model and skill version (git commit) per authored test**.
- **AC-1.5 (WHEN).** WHEN a test replays, each of its 20 replays starts from a fresh install plus SQL snapshot reset (`reset-state.sh`, ~1 s [verified]); per step, the resolving ladder rung is recorded; per run, pass / amber / fail with cause class.
- **AC-1.6 (WHEN).** WHEN replays run, per-step latency, page-source cost, screenshot cost and session-start times are recorded (H15/H20 analogs), and WebDriverAgent stall occurrences are recorded (H16 analog).
- **AC-1.7 (Ubiquitous).** One capture source per test: the lossless WebDriver full frame cropped on the host, `screenshotQuality` set to lossless explicitly; any pixel diff or OCR runs only on lossless frames with both system-chrome bands excluded (H19 analog; ADR 0020 rule 2).
- **AC-1.8 (Ubiquitous).** The funnel pass line is pre-registered as: at least ⌈2n/3⌉ of the n authored tests reach three consecutive green replays [estimate] (CQ3) — indicative only. The demand-side share — steps that needed more than structural locators — is reported with its raw counts.

### AC-R — Results document

- **AC-R.1 (IF-THEN, failure first).** IF any measured value lacks an honesty tag, or any M-section is filled before its pre-registered list exists, THEN the results document fails its own header contract; checked at each commit alongside AC-0.4.
- **AC-R.2 (Ubiquitous).** The results document exists at `docs/research/mobile-test-automation-mvp-results.md`, opens with the header "all numbers are indicative, never ADR 0018 gate-2 evidence", and carries the ADR 0018 tag legend.
- **AC-R.3 (Ubiquitous).** At close, every HV1–HV7 row and every H-analog row holds a measured value, an explicit "not measured, because …" line, or a recorded scope-shrink note — never silence.

## 5. Skill-prose placement (the one new-artifact decision)

**Decision (CQ1 signed 2026-11-14):** the authoring skill prose lives **in this repository**, dual-projected by the existing machinery — a member-less `skill-sync` family with source `tooling/ldatm-authoring-skill/` and projections `.claude/skills/ldatm-authoring/` + `.cursor/skills/ldatm-authoring/` (same shape as the `diagrams` family in `tooling/skill-sync/manifest.toml`).

- **What it buys:** (1) version provenance — AC-1.4 requires the results to name the skill version per authored test, which a git commit gives and a loose file cannot; (2) Claude/Cursor parity by the workspace's existing sync + drift gate, instead of hand-copied duplicates; (3) nothing in it is app data, so G3 is untouched.
- **The simpler thing rejected:** a prose file kept in `LDATm-subjects/` and pasted into each agent by hand — rejected because hand copies drift silently between the two agents and leave the per-test provenance column unfillable.
- **Scope marker:** the skill's frontmatter states it is the **capability-rehearsal authoring skill** — it falls with the MVP and is not the programme's authoring arm; promoting it later is a separate decision.

## 6. Clarify — questions resolved at this gate (each with a recommendation)

- **CQ1 — skill-prose placement.** Repo dual-projection per §5 (**recommended**), or keep it in `LDATm-subjects/` with the throwaway harness?
- **CQ2 — Bitwarden census screen set.** Recommended pre-registration (~10 screens): self-hosted server setup, login (masked field + reveal toggle), PIN setup, PIN/biometric unlock, vault list, item detail (masked password + copy), item edit, TOTP view (countdown ring), generator, settings/autofill. Confirm or amend before labelling.
- **CQ3 — funnel pass line.** At least ⌈2n/3⌉ of n authored tests reach three consecutive green replays (the E4 Appium-arm "2 of 3" analog scaled). Confirm or set another line.
- **CQ4 — per-test stop-loss.** Adopt ADR 0018 §1's current figures: 60 human-minutes / 25 US dollars per test, both [estimate]. Confirm or change.
- **CQ5 — census minimum sample.** ≥50 touched controls per app [estimate] (ADR 0018 E3's per-platform floor applied per app). Confirm or change.

## 7. Plan sketch and task list

Wave order (dependency-driven, from the brainstorm §5): **toolchain (R02–R05) → M2 (R06–R08) ∥ M3 (R09–R12) → M1 (R13–R16) → results close (R17)**. M3's template corpus feeds off M2's captures (R09 ← R06/R07); M1 is independent of M2/M3 results but shares the Appium install. Task list: [`docs/sdd/plans/mobile-test-automation-mvp-rehearsal.tasks.md`](../plans/mobile-test-automation-mvp-rehearsal.tasks.md). Task IDs `R01–R17` avoid the held boards (`T01–T43`, `A01–A45`).

Grounding: every path, pin and protocol above was verified against this repository or probed on this host on 2026-11-14 (brainstorm §2, §4); the one new dependency surface is the pinned npm/pip toolchain install already flagged as the ⚠️ ask-first item at the Stage-1 gate (~320 npm packages for server + driver [review], on this personal Mac, for throwaway use).

## 8. Sign-off gate

**Approve:** this spec (AC-0 … AC-R), the CQ1–CQ5 answers (or the recommendations stand), and the task list — then `sdd-implement` may start at R01. **A bare "yes" is not multi-option consent:** CQ answers are recorded individually below this line at sign-off.

*Sign-off record: 2026-11-14.*

- **CQ1 — skill-prose placement.** This repository, member-less `skill-sync` family, source `tooling/ldatm-authoring-skill/`, projections `.claude/skills/ldatm-authoring/` and `.cursor/skills/ldatm-authoring/` (repo dual-projection per §5).
- **CQ2 — Bitwarden census screen set.** Self-hosted server setup, login (masked field + reveal toggle), PIN setup, PIN/biometric unlock, vault list, item detail (masked password + copy), item edit, TOTP view (countdown ring), generator, settings/autofill.
- **CQ3 — funnel pass line.** At least ⌈2n/3⌉ of the n authored tests reach three consecutive green replays.
- **CQ4 — per-test stop-loss.** 60 human-minutes or 25 US dollars per test, both [estimate], from ADR 0018 §1.
- **CQ5 — census minimum sample.** At least 50 touched controls per app [estimate].
