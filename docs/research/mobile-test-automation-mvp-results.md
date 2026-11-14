---
type: analysis
title: 'LDATm MVP capability rehearsal — results (skeleton, no measurements yet)'
description: >-
  Results document for the pre–gate-1 LDATm capability rehearsal (wave-1 bundle
  M2+M3+M1 on WordPress iOS + Bitwarden iOS). §0 was pre-registered on
  2026-11-14. M-sections are still unmeasured. Every number that
  lands here is indicative, never ADR 0018 gate-2 evidence.
tags: [mobile-test-automation, mvp, capability-rehearsal, results, locator-vision]
date: 2026-11-14
status: §0 pre-registered 2026-11-14; M-sections unmeasured
---

# LDATm MVP capability rehearsal — results

> **Header contract (AC-R.2). All numbers in this document are indicative — never ADR 0018 gate-2 evidence.** They are capability-class measurements on public open-source subject apps (WordPress iOS, Bitwarden iOS), taken pre–gate-1 on one personal Mac. They measure nothing about APP-1 **[gated-on-data: APP-1 export + builds, post gate 1]** and are inadmissible at ADR 0018 gate 2. Precedent for recording them at all: the three-ADR review's own pre-gate measurements, tagged the same way throughout ADRs 0018–0020.

**Spec:** [`mobile-test-automation-mvp-rehearsal.spec.md`](../sdd/specs/mobile-test-automation-mvp-rehearsal.spec.md) · **Tasks:** [`mobile-test-automation-mvp-rehearsal.tasks.md`](../sdd/plans/mobile-test-automation-mvp-rehearsal.tasks.md) · **Gate record:** [brainstorm §6](mobile-test-automation-mvp-locator-vision-brainstorm.md)

**Honesty tags (ADR 0018):** **[verified]** checked against this repository or host · **[probed YYYY-MM-DD]** a command run on this Mac that day · **[review]** from the three-ADR review · **[estimate]** a judgement, not a measurement · **[gated-on-data]** unmeasurable until a named input exists. Every measured value below must carry a tag (AC-R.1); a section filled before its §0 pre-registered list exists violates the same criterion.

---

## §0 Pre-registered lists (R01 — written before any labelling or authoring)

Dated 2026-11-14. Written before any labelling or authoring. No M-section below is filled by this record.

- **0.a WordPress test selection (3–5, corpus order) + screens touched:** the first five AgentTests in lexicographic path order (`git ls-files 'Tests/AgentTests/**/*.md'` [probed 2026-11-14]), excluding `app-instructions.md` (login and REST boundary prose, not a test). Source: `/Users/rajnishkhatri/Documents/LDATm-subjects/corpora/wordpress-ios-agent-tests/Tests/AgentTests/` [verified]. Titles and the surfaces below are the words in those files [verified]. The sibling `TC###` corpus at `/Users/rajnishkhatri/Documents/LDATm-subjects/corpora/wordpress-mobile-test-cases/` was not used for this prefix: AgentTests is the first corpus named in the subjects study, and its path order is a single order.

  1. `post-editor/custom-post-preserve-publish-statuses.md` — Preserve User-Selected Status When Publishing a Custom Post. Surfaces the steps name: My Site; More; a custom post type entry (the file's example is Books); the new custom post (title); the pre-publish sheet; Post Settings (Visibility set to Private); More Options (Pending Review); the Date row; the confirmation screen.
  2. `ui-tests/create-blank-page.md` — Create and Publish a Blank Page. Surfaces the steps name: the My Site tab; the create-content bottom sheet (Page); the page template picker (Blank page), when it appears; the page title; Publish; the pre-publish confirmation, when it appears; the confirmation screen.
  3. `ui-tests/create-scheduled-post.md` — Create a Scheduled Post. Surfaces the steps name: the My Site tab; the create-content bottom sheet (Post), when it appears; the post title; Publish; the pre-publish sheet; the publish date; Schedule; the confirmation screen.
  4. `ui-tests/featured-image-add-remove.md` — Add and Remove Featured Image. Surfaces the steps name: the My Site tab; the create-content bottom sheet (Post), when it appears; the post title and paragraph block; Post Settings; Set Featured Image (or the featured-image placeholder); the device photo library; Remove or Remove Featured Image.
  5. `ui-tests/gallery-block.md` — Add a Gallery Block. Surfaces the steps name: the My Site tab; the create-content bottom sheet (Post), when it appears; the post title and paragraph block; the block inserter; the Gallery block; Add Media (or the media picker); the device photo library; the editor (named in the file's verification).

- **0.b Bitwarden census screen list (CQ2 as signed off):** the ten screens signed on 2026-11-14, in that order: self-hosted server setup; login (masked field + reveal toggle); PIN setup; PIN/biometric unlock; vault list; item detail (masked password + copy); item edit; TOTP view (countdown ring); generator; settings/autofill.

- **0.c Frozen decision rules (CQ3–CQ5 as signed off):** funnel pass line: at least ⌈2n/3⌉ of the n authored tests reach three consecutive green replays [estimate]. This registered selection sets n = 5, so the line is at least ⌈10/3⌉ = 4 of those 5 [estimate]. That arithmetic is the signed rule applied to the registered n, not a replay result, and it is indicative only. Per-test stop-loss: 60 human-minutes or 25 US dollars per test, both [estimate], from ADR 0018 §1. Census floor per app: at least 50 touched controls per app [estimate].

## §1 Toolchain record (R02–R05)

| Component | Pin (spec AC-0.1) | Installed | Tag |
|---|---|---|---|
| Node.js | 22.14.0 (on host) | 22.14.0 | [probed 2026-11-14] |
| Appium server | 3.9.0 | 3.9.0 (`LDATm-subjects/toolchains/appium`) | [probed 2026-11-14] |
| XCUITest driver | 12.12.4 | 12.12.4 (`APPIUM_HOME` under that prefix; `appium driver list`) | [probed 2026-11-14] |
| Appium-Python-Client | 6.1.6 | 6.1.6 (`LDATm-subjects/toolchains/appium-venv`, Python 3.14.7) | [probed 2026-11-14] |
| UiAutomator2 driver | 8.7.3 — **not installed; Android arm backlogged** | n/a | [verified] |
| rapidocr (recognition-only) | 3.10.0 | 3.10.0 (`LDATm-subjects/toolchains/vision-venv`, Python 3.14.7). Recognition-only smoke read of a Pillow-drawn glyph `A` (`vision-venv-checks/glyph-a.png`); not an M3 calibration | [probed 2026-11-14] |
| onnxruntime (threads 1/1 asserted) | 1.32.0 (conservative 1.31.1) | 1.32.0. Startup assertion: effective intra-op and inter-op threads 1/1. A mis-pinned stub (`cv2` 5.0.0.93) exited 1 and was removed | [probed 2026-11-14] |
| numpy / Pillow | 2.5.4 / 13.0.0 | 2.5.4 / 13.0.0 | [probed 2026-11-14] |
| opencv-python-headless | 4.14.0.94 (<5.x) | 4.14.0.94 (`cv2.__version__` reports 4.14.0, major 4) | [probed 2026-11-14] |

- Session start, first / warm (H20 analog): 223.478 s / 13.875 s. iPhone 16 simulator, iOS 18.0 runtime `com.apple.CoreSimulator.SimRuntime.iOS-18-0` (18.0 - 22A3351), UDID `55642314-E93F-45CA-AD8C-0690A988F927`. App `binaries/ios/WordPress.app` (`org.wordpress`). Sessions `10303008-6078-4131-9271-08718f3dd764` and `a53ed786-079e-4727-b093-4acb5f1923af`, both quit. [probed 2026-11-14]
- WebDriverAgent prebuilt before replay batches (AC-0.6): prebuilt once (`xcodebuild build-for-testing`, destination id of that iPhone 16, derived data `toolchains/appium/wda-derived`). Product `WebDriverAgentRunner-Runner.app` (appium-webdriveragent 16.12.8) codesign-valid. `appium driver run xcuitest build-wda --name "iPhone 16"` selects iPhone 16 Pro first, so the prebuild used the iPhone 16 destination id. The first codesign failed on `com.apple.provenance`; the successful build passed `OTHER_CODE_SIGN_FLAGS=--strip-disallowed-xattrs`. Sessions used `usePrebuiltWDA` and that derived-data path. [probed 2026-11-14]
- Docker `linux/amd64` container assertion (R04): image `ldatm-vision-amd64:r04` is linux/amd64. Container `ldatm-vision-amd64` printed `uname -m` = `x86_64` and the same startup assertion exited 0. x86_64 userland, CPU emulated on Apple silicon, not bare-metal. [probed 2026-11-14]
- Bitwarden subject build + vaultwarden backend (R05, half-day timebox): build and backend are working. Recorded scope shrink — M2/M3 proceed on WordPress alone, because the vault list was not reached on the replanned attempt (session `f834f5aa-2d83-4c85-8918-96bc6c00a782`, `TimeoutException`, visible control names: none, elements=0). This is the stopped UI step, not the AC-0.3 half-day build-or-backend failure. `bitwarden/ios` main requires Xcode 27.2; this host is Xcode 16.0, so the simulator build used commit `59f98219ad9299b63cbe4493e065710eb4235b29` (`.xcode-version` 16.2). Zero-secret `Scripts/update_test_local_config.sh` wrote only `BITWARDEN_FLAGS = $(inherited)`. `Bitwarden.app` (`com.8bit.bitwarden`, 2024.6.0, iphonesimulator arm64) built after omitting the embedded watch app (no watchOS simulator runtime) and clearing `SDKROOT` for the Mint host tools. Container `ldatm-vaultwarden` is `vaultwarden/server` 1.37.5 (source `dani-garcia/vaultwarden` `81ec096`) on `https://127.0.0.1:8222`. A synthetic account exists at `LDATm-subjects/secrets/bitwarden.env` (mode 600). The iPhone 16 / iOS 18.0 session opened the Self-hosted settings screen. Earlier attempts had not reached the vault list. The third died in `r05-reach-vault.py` with `AttributeError: WebElement has no attribute set_value` while Save and the keyboard were visible. This replanned attempt typed with `click`, `clear`, and `send_keys` and still did not reach the vault list. The file-swap of `db.sqlite3` restored the user count from 2 to 1, the file matched the snapshot, and the original account login returned HTTP 200. [probed 2026-11-14]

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
