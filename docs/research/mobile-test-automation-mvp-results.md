---
type: analysis
title: 'LDATm MVP capability rehearsal — results (skeleton, no measurements yet)'
description: >-
  Results document for the pre–gate-1 LDATm capability rehearsal (wave-1 bundle
  M2+M3+M1 on WordPress iOS + Bitwarden iOS). Skeleton only: created at the
  spec gate, before sign-off and before any task has run. Every number that
  lands here is indicative, never ADR 0018 gate-2 evidence.
tags: [mobile-test-automation, mvp, capability-rehearsal, results, locator-vision]
date: 2026-11-14
status: skeleton — spec gate open, nothing measured
---

# LDATm MVP capability rehearsal — results

> **Header contract (AC-R.2). All numbers in this document are indicative — never ADR 0018 gate-2 evidence.** They are capability-class measurements on public open-source subject apps (WordPress iOS, Bitwarden iOS), taken pre–gate-1 on one personal Mac. They measure nothing about APP-1 **[gated-on-data: APP-1 export + builds, post gate 1]** and are inadmissible at ADR 0018 gate 2. Precedent for recording them at all: the three-ADR review's own pre-gate measurements, tagged the same way throughout ADRs 0018–0020.

**Spec:** [`mobile-test-automation-mvp-rehearsal.spec.md`](../sdd/specs/mobile-test-automation-mvp-rehearsal.spec.md) · **Tasks:** [`mobile-test-automation-mvp-rehearsal.tasks.md`](../sdd/plans/mobile-test-automation-mvp-rehearsal.tasks.md) · **Gate record:** [brainstorm §6](mobile-test-automation-mvp-locator-vision-brainstorm.md)

**Honesty tags (ADR 0018):** **[verified]** checked against this repository or host · **[probed YYYY-MM-DD]** a command run on this Mac that day · **[review]** from the three-ADR review · **[estimate]** a judgement, not a measurement · **[gated-on-data]** unmeasurable until a named input exists. Every measured value below must carry a tag (AC-R.1); a section filled before its §0 pre-registered list exists violates the same criterion.

---

## §0 Pre-registered lists (R01 — written before any labelling or authoring)

*(empty — filled at R01, dated; no M-section below may be filled before its list is recorded here)*

- **0.a WordPress test selection (3–5, corpus order) + screens touched:** —
- **0.b Bitwarden census screen list (CQ2 as signed off):** —
- **0.c Frozen decision rules (CQ3–CQ5 as signed off):** funnel pass line —; per-test stop-loss —; census floor per app —

## §1 Toolchain record (R02–R05)

| Component | Pin (spec AC-0.1) | Installed | Tag |
|---|---|---|---|
| Node.js | 22.14.0 (on host) | — | — |
| Appium server | 3.9.0 | — | — |
| XCUITest driver | 12.12.4 | — | — |
| Appium-Python-Client | 6.1.6 | — | — |
| UiAutomator2 driver | 8.7.3 — **not installed; Android arm backlogged** | n/a | [verified] |
| rapidocr (recognition-only) | 3.10.0 | — | — |
| onnxruntime (threads 1/1 asserted) | 1.32.0 (conservative 1.31.1) | — | — |
| numpy / Pillow | 2.5.4 / 13.0.0 | — | — |
| opencv-python-headless | 4.14.0.94 (<5.x) | — | — |

- Session start, first / warm (H20 analog): — / —
- WebDriverAgent prebuilt before replay batches (AC-0.6): —
- Docker `linux/amd64` container assertion (R04): — *(x86_64 userland; CPU emulated on Apple silicon; not bare-metal CI)*
- Bitwarden subject build + vaultwarden backend (R05, half-day timebox): — *(on failure: recorded scope shrink to WordPress)*

## §2 M2 — blind-spot census (E3 dry run; H3 analog)

*(blocked on §0.a/§0.b)*

- Dump tool, driver version, settings (AC-2.3): —
- Shares per app — reachable / offset-only / blind, with binomial interval on blind (AC-2.4):

| App | Controls touched | Reachable | Offset-only | Blind | Blind interval |
|---|---|---|---|---|---|
| WordPress iOS | — | — | — | — | — |
| Bitwarden iOS | — | — | — | — | — |

- Per-blind-control records (text/icon, glyph px, smaller located parent): —
- **≤5%-on-both-apps check (AC-2.2):** — *(if yes: "locator-first suffices; the vision tiers are a narrow fallback", and §3 is calibration evidence only)*

## §3 M3 — vision-tier determinism calibration (E6 dry run; H6/H13/H14/H17/H18 analogs)

*(zero model calls, zero egress)*

- Template corpus provenance (real WordPress + Bitwarden crops from §2 captures; counts): —
- Per-template calibrated thresholds + guard bands, text vs icon separated (AC-3.3): —
- Cross-host evaluation, held-out targets in the `linux/amd64` container — per-target results, look-alikes, disabled states, dark mode (AC-3.1/AC-3.4): —
- Exact-read stratum (recognition-only, tight crops) with glyph heights; misread rate above/below the 20 px floor (AC-3.5): —
- Settle probe on the pinned capture path, or the explicit line "pixel settle: unmeasured" (AC-3.2): —
- Small-sample statement (counts + intervals): —

## §4 M1 — authoring + locator-ladder funnel (E4 Appium-arm dry run; H11/H15/H16/H19/H20 analogs)

*(blocked on §0.a/§0.c)*

**Per-test provenance and funnel (AC-1.4):**

| Test (corpus id) | Agent | Model | Skill commit | Human min | Model spend | Authored? | 3-consec-green? |
|---|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — | — |

- Stop-loss events (AC-1.1, attempted-and-failed, never swapped): —
- Replay matrix (20× per test from fresh install + ~1 s SQL reset): pass / **amber** / fail per run, cause class per failure (runner/test/data/environment/app) (AC-1.2/AC-1.3/AC-1.5): —
- Per-step latency, page-source cost, screenshot cost, session starts, WebDriverAgent stalls (AC-1.6): —
- Capture-rule compliance — one lossless WebDriver source, chrome bands excluded (AC-1.7): —
- **Funnel yield vs pre-registered pass line (AC-1.8):** —
- **Demand-side share — steps needing more than structural locators, with raw counts:** —

## §5 Hypothesis closure (AC-R.3 — no row stays silent)

| Row | What the rehearsal can say | Value / "not measured, because …" | Tag |
|---|---|---|---|
| HV1 provisioned subjects | confirmed in use? | — | — |
| HV2 toolchain in ~half a day | actual install effort | — | — |
| HV3 corpora usable for authoring | — | — | — |
| HV4 no bank data touched | hygiene sweep result | — | — |
| HV5 neither spike nor held work | — | — | — |
| HV6 proves the capability class (not APP-1) | — | — | — |
| HV7 "fast" ≈ 1–2 engineering weeks | actual elapsed | — | — |
| H3 analog — blind band on two app classes | §2 | — | — |
| H6 analog — same decision, no false match | §3 | — | — |
| H11 analog — authoring funnel yield | §4 | — | — |
| H13 analog — settle probe | §3 | — | — |
| H14 analog — cross-host agreement (x86_64 userland) | §3 | — | — |
| H15 analog — screenshot cost | §4 | — | — |
| H16 analog — WebDriverAgent stalls | §4 | — | — |
| H17 analog — exact-read on tight crops | §3 | — | — |
| H18 analog — glyph floor | §3 | — | — |
| H19 analog — one capture source | §4 | — | — |
| H20 analog — session-start cost | §1/§4 | — | — |

## §6 Headline findings

*(empty until R17; written last, from the tables above, never ahead of them)*
