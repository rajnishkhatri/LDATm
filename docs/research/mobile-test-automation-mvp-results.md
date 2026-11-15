---
type: analysis
title: 'LDATm MVP capability rehearsal — results (in progress)'
description: >-
  Results document for the pre–gate-1 LDATm capability rehearsal (wave-1 bundle
  M2+M3+M1 on WordPress iOS + Bitwarden iOS). §0 was pre-registered on
  2026-11-14. §1, §2 and §3 are recorded; §4 is recorded and §5–§6 stay open. Every number that
  lands here is indicative, never ADR 0018 gate-2 evidence.
tags: [mobile-test-automation, mvp, capability-rehearsal, results, locator-vision]
date: 2026-11-14
status: §0 pre-registered 2026-11-14; §2 and §3 measured 2026-11-15; §4 recorded 2026-11-15; §5–§6 open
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

Filled 2026-11-15 by the wave-C writer (R08), after `R06-COMPLETE.json` closed the capture set. §0.a existed before any labelling; §0.b's screens were never captured (shrink below).

- **Dump tool, driver version, settings (AC-2.3):** Appium 3.9.0, XCUITest driver 12.12.4, `Appium-Python-Client` 6.1.6; `screenshotQuality` 0 (lossless WebDriver PNG); iPhone 16 / iOS 18.0 simulator, UDID `55642314-E93F-45CA-AD8C-0690A988F927`; `usePrebuiltWDA` against derived data `toolchains/appium/wda-derived`; subject `WordPress.app` 25.4.2 (`org.wordpress`). Recorded identically in `R06-COMPLETE.json` and every per-screen `meta.json`. **[verified]**

- **Capture inventory (R06 closure, 2026-11-15):** 39 registered screens across the five §0.a flows — **kept 27, recorded-absent 1, prerequisite-not-met 8, stopped-path 3** (`LDATm-subjects/captures/r06-wordpress/R06-COMPLETE.json`; each kept screen holds `page-source.xml` + lossless `screenshot.png` + `meta.json`). **[probed 2026-11-15]** Per flow: flow 1 — 1 kept, 8 prerequisite-not-met (More onward); flow 2 — 5 kept, 1 recorded-absent (the template picker "did not appear before the editor"), 1 stopped-path (confirmation); flow 3 — 7 kept, 1 stopped-path (confirmation after Schedule); flow 4 — 6 kept, 1 stopped-path (remove-featured-image); flow 5 — 8 kept. **[probed 2026-11-15]** *Amended-vocabulary note:* the pre-registered three-state closure vocabulary (kept / recorded-absent / prerequisite-not-met) had no state for a screen stopped under the three-failure rule; the human-approved replan of 2026-11-15 added **stopped-path** as a fourth legal state, and `R06-COMPLETE.json` uses all four. **[verified]** Two byte-identical capture pairs — two registered surfaces over one physical screen — are counted once in the census: `04-featured-image-add-remove/04-post-settings` == `05-set-featured-image`, and `05-gallery-block/05-gallery-block` == `06-add-media`. **[probed 2026-11-15]**

- **R07 scope shrink (Bitwarden):** `R07-SCOPE-SHRINK.md` in the capture tree records, in substance: R05 closed with the vault list unmet — session `f834f5aa-2d83-4c85-8918-96bc6c00a782` ended with `TimeoutException` and an empty UI hierarchy; M2/M3 stay on WordPress; R05 was not retried. No Bitwarden screen was captured and no Bitwarden control was labelled. **[verified]**

- **Stopped paths (recorded, not silent):**
  1. *The app's final server-write taps error reproducibly over a live tunnel.* Flow 2/07: the single sanctioned attempt reached the final publish tap and the dialog "An error occured / Something went wrong" reappeared (session `c02ef102-154c-4bdd-ba90-71ddc2dddcd3`; no retry). Flow 3/08: the approved re-drive stopped after three failures — the same dialog was visible after each Schedule tap (session `a7945403-c7b3-4234-ae27-74a1912b3c3c`). Flow 4/07: the featured-image upload (also a server write) did not complete within 60 s on a fresh tunnel and the hung sheet was fully reset. Everything client-side up to those taps captured cleanly. **[probed 2026-11-15]**
  2. *Books on More is prerequisite-not-met, not a census miss.* The local site has public REST post type `book` (label Books, rest base `books`) registered, but WordPress iOS 25.4.2 builds the More list from fixed rows (`postsRow`/`pagesRow`/`mediaRow`/`commentsRow`) in `BlogDetailsViewController` and does not read `blog.postTypes`; no site setting adds the row. Flow 1 from More onward is recorded prerequisite-not-met (8 meta-only records), and the custom-post-type entry appears in no kept tree. **[verified]**

- **Census method (AC-2.1/AC-2.4):** unit = one touched-control interaction (tap, type, or in-app verification locate) that a §0.a flow performs on a kept, visible capture state; each unit hand-labelled against that capture's `page-source.xml` by the committed ladder (accessibility id → text/label → structural → offset+under-tap). Flow 1 contributes no unit (its touched controls lie on the prerequisite-not-met path). The same physical control touched by several flows counts once per flow; the unique-control dedup is reported alongside. Full per-control label table: `LDATm-subjects/captures/r08-census/labels.json` (+ `.csv`) — kept out of this repository per AC-0.4. **[probed 2026-11-15]**

- Shares per app — reachable / offset-only / blind, with binomial interval on blind (AC-2.4):

| App | Controls touched | Reachable | Offset-only | Blind | Blind interval (Wilson 95%) |
|---|---|---|---|---|---|
| WordPress iOS | 34 **[probed 2026-11-15]** | 34 (100%) | 0 (0%) | 0 (0%) | 0–10.2% |
| Bitwarden iOS | **unmet** — 0 captured (R05 vault-list stop + R07 shrink); nothing labelled, no shares, no interval | — | — | — | — |

  - Resolving-rung distribution over the 34 units: accessibility id 25, text/label 5, structural 4, offset+under-tap 0. Every kept screen is 100% reachable (per-screen table in `labels.json`). **[probed 2026-11-15]**
  - **Census floor (CQ5, ≥50 touched controls per app): unmet — shortfall recorded.** The closed kept set yields 34 touch units for WordPress (the stops, the recorded-absent picker and flow 1's prerequisite removed the rest); deduplicated across flows that is ~24 unique physical controls, whose blind interval is 0–13.8% (Wilson 95%). Bitwarden's floor is unmet at zero. **[probed 2026-11-15]**

- **Per-blind-control records (text/icon, glyph px, smaller located parent): none — no touched control in the kept set was blind.** The one pixels-only demand found is verification-side, not locate-side: in flow 5's final editor, *which* image a gallery sub-block renders is not in the tree (the in-block image button is `name=''`/`label=''`), while the gallery block, its three `Image Block. Row N` sub-blocks and the upload `spinner` are all tree-locatable — an expected-pixels assertion (M3-class), not a locate failure. **[probed 2026-11-15]**

- Notable labelling judgements (judgement tagged **[estimate]**, tree facts **[probed 2026-11-15]**):
  - *Date picker Next Month:* exposed as id `DatePicker.NextMonth` with `accessible=false`; the earlier three-failure stop assumed accessibility id "Next Month" (test-class cause). The corrected re-drive used the real id — flow 3's kept `07-schedule` shows Dec 1, 2026.
  - *Pre-publish primary button:* id stays `publish` while its visible label flips Publish → Schedule; a text-rung locator must track the label, the id rung must tolerate the mismatch.
  - *Photo-library cells:* the three newest cells carry the byte-identical name "Photo, November 14, 11:44 AM"; selecting three distinct photos (flow 5) resolves only structurally (index), and the thumbnail pixels are not in the tree.
  - *Gutenberg paragraph text:* the `XCUIElementTypeTextView` itself is nameless; it is reached via the stable "Paragraph Block. Row N" prefix of its content-dependent ancestor label (text-predicate / structural rung) — labelled reachable, the fragile-label caveat is judgement **[estimate]**.
  - *Capture-state fidelity:* in the kept editor states the typed title text sits in "Paragraph Block. Row 1" and the `post-title` element reads "Empty"; `post-title` is nonetheless present and id-locatable in every editor tree, and is what the census labels.
  - *Day cell for the picked date:* the December grid was not captured; "Tuesday, December 1" is labelled from the November grid's identical control template (names computable from the date) **[estimate]**.

- **≤5%-on-both-apps check (AC-2.2): cannot be claimed — Bitwarden is unmeasured** (R05 vault-list stop, R07 shrink), so the pre-registered both-apps condition fails on coverage, not on a measured share. What WordPress alone shows, plainly: 0 of 34 touched controls were blind (point estimate 0%), but the sample is below the 50-control floor and the Wilson 95% upper bound is 10.2% — consistent with "locator-first suffices; the vision tiers are a narrow fallback" on this app class, and too small to assert ≤5% even for WordPress alone. The headline sentence is therefore **not** entered into the record. **[probed 2026-11-15]**

## §3 M3 — vision-tier determinism calibration (E6 dry run; H6/H13/H14/H17/H18 analogs)

*(zero model calls, zero egress)*

- Template corpus provenance (real app crops from §2 captures; counts): **241 crops, WordPress only** (Bitwarden: none — R07 shrink) — icon 45, text 58, disabled 18, look-alike 5, dark-mode 115, per `LDATm-subjects/corpora/r09-wordpress-vision/provenance.json` (final corpus; all 39 registered screens consumed, 10 dark screens). Every crop records its source screen capture under `captures/r06-wordpress/` (light) or `captures/r06-wordpress-darkmode/` (dark); the final audit-repair pass traced all 241/241 crops as recorded; zero synthetic images. The corpus is written solely by the vision worktree's agent (single-writer rule extended after the 2026-11-14 overwrite incident, which that agent detected and rebuilt). **[probed 2026-11-15]**
- Per-template calibrated thresholds + guard bands, text vs icon separated (AC-3.3): **recorded (R10)**, `r10-thresholds.json` + `r10-calibration-split.json`. 15 calibration targets (6 icon, 9 text) drawn by a results-blind deterministic rule recorded **before any evaluation** (`recorded_before_any_evaluation: true`); the other 88 eligible targets held out entirely. Each template stores its own pass line and guard band — no shared threshold. Methods separated: **icon** = greyscale `TM_CCOEFF_NORMED` at native resolution (pass line one quarter down from self-match toward the best remaining score, fail line one quarter up; the gap is the guard band; icon pass lines 0.862–0.973); **text** = recognition-only confidence on the tight crop where the normalised read must equal the expected accessibility-label string (text pass lines ≈ 0.735–0.750). Two targets failed at calibration itself (thresholds zeroed): `c0048` "Sheet Grabber" (a visual pill, no glyph text) and `c0057` (expected string carries a zero-width space); 13 of 15 clear a measured 0.01 gap. **[probed 2026-11-15]**
- Cross-host evaluation, held-out targets in the `linux/amd64` container — per-target results, look-alikes, disabled states, dark mode (AC-3.1/AC-3.4): **measured (R11)**, `r11-results.json` + `toolchains/r11-container.log`. Container `ldatm-vision-amd64:r04`: `uname -m` = `x86_64`, startup assertion PASS (`cv2` 4.14.0, intra-op/inter-op threads 1/1), recognition-model hash verified, network **none** — x86_64 userland, CPU emulated on Apple silicon, **not bare-metal**. AC-3.1 failure rule applied, counted per target: **6 PASS / 7 FAIL / 2 NOT-TESTED** of 15 (the two NOT-TESTED, `c0025`/`c0057`, had no visible held-out instance — split presence came from hidden tree elements). **Look-alikes: 421 tests across the 15 templates (30 each for 13 templates, 20 and 11 for two), zero matches at any calibrated threshold; zero off-target false accepts in full-screen scans** (best off-target score 0.66 vs icon pass lines ≥ 0.862). Every FAIL but the Sheet Grabber is a light-template-vs-dark-pixels miss: all 6 dark icon variants missed by wide margins (NCC 0.08–0.53 against pass lines ≥ 0.862), both available fresh-light icon instances hit at NCC ≈ 1.0, and every dark variant of a glyph-text target hit (8/8 across 6 targets). Read plainly: separate per-template thresholds held against every look-alike and off-target surface, and light-calibrated templates find their targets in fresh light captures — but **light icon templates do not transfer to dark mode; dark mode needs its own templates and calibration; text recognition transfers to dark.** All indicative. **[probed 2026-11-15]**
- Exact-read stratum (recognition-only, tight crops) with glyph heights; misread rate above/below the 20 px floor (AC-3.5): **measured (R11), 284 reads.** Every crop's ink height is ≥ 27 px at this 3× Retina scale, so the sub-20 px stratum is empty — **no data below the floor** (no rate is invented for it). Misread rate at ≥ 20 px: **44/284 = 15.5%**, concentrated in expected strings carrying a zero-width space (14), the Sheet Grabber pill (7), and small caption labels ("Show year picker" 7, "Image caption. Empty" 6, "Learn More…" 4, "Search your library…" 4), plus the two tunnel hostnames; per-row glyph heights are in `r11-results.json`. Note: most of these expected strings are accessibility labels that are not literally painted on screen, so an exact read-back of them cannot succeed — a corpus-construction lesson, not an OCR floor result **[estimate]**. **[probed 2026-11-15]**
- Settle probe on the pinned capture path, or the explicit line "pixel settle: unmeasured" (AC-3.2): **measured (R12).** Two-frame pixel diff on the pinned path — lossless WebDriver frame (1178×2556 px), both system-chrome bands excluded (status-bar rows 0–177, home-indicator rows 2454–2556) — over 15 runs: two-frame total median 0.136 s, p95 0.140 s, min 0.129 s, max 0.154 s; components per frame-pair: capture median 0.095 s, decode+crop median 0.021 s, diff median 0.020 s; all 15 diffs showed 0 changed pixels on the settled screen. Evidence: `LDATm-subjects/captures/r12-settle-probe/r12-settle-probe.json` (session `c59ef27c-c86b-4788-aae5-acc756f39326`, same AC-2.3 pins). **[probed 2026-11-15]**
- Small-sample statement (counts + intervals): every per-target rate in `r11-results.json` carries its raw counts and a Wilson 95% interval — e.g. 3 of 3 held-out hits → [0.44, 1.00]; a single-instance stratum at 1 of 1 → [0.21, 1.00]; a dark-icon miss at 0 of 1 → [0.00, 0.79]. Held-out instance counts per target run 1–3, so no per-target rate is treated as more than indicative; the only large-n statements are the look-alike/off-target zero-false-accept counts (421 and the full-screen scans) and the 284-read exact-read stratum. **[probed 2026-11-15]**

## §4 M1 — authoring + locator-ladder funnel (E4 Appium-arm dry run; H11/H15/H16/H19/H20 analogs)

Recorded 2026-11-15. Indicative only. Never ADR 0018 gate-2 evidence.

**R18 outcome, opened as recorded.** FAIL. The publish write is classified **never arrives**. After the canonical URL followed the fresh tunnel host, login worked, two scripted publish taps still showed the error dialog, the phone logged `post-coordinator-post-publish-failed: remoteAPIUnavailable`, Apache saw no app write after login, `debug.log` stayed empty, and `wp_posts` gained no post. Featured-image upload was not run. Elapsed 39 minutes on 2026-11-15. The tunnel was stopped. This is indicative, never ADR 0018 gate-2 evidence. When a replay shows that same phone line and no write leaves the device, the cause class is **app**. A replay that shows a different fact is classified from its own log.

**Human decision, 2026-11-15: run D2 anyway.** Author and replay all five §0.a tests. Tests 2–4 die at their final server-write step and are recorded by cause class. The funnel line fails honestly. Upload limits and `wp-config` were not changed. The Host-following `WP_HOME` / `WP_SITEURL` fix already in the local site was left as it was. A new quick tunnel to `http://127.0.0.1:8888` returned HTTP 200, and `url` / `home` followed that host, before any tap **[probed 2026-11-15]**. The tunnel was stopped after the replay matrix.

Pins checked before measurement matched the machine list: Node v22.14.0, Xcode 16.0 (16A242d), WordPress.app 25.4.2, iPhone 16 / iOS 18.0 UDID `55642314-E93F-45CA-AD8C-0690A988F927`, Appium 3.9.0, XCUITest 12.12.4, Appium-Python-Client 6.1.6, prebuilt WebDriverAgent, `screenshotQuality` 0. No pin deviation **[probed 2026-11-15]**.

**Per-test provenance and funnel (AC-1.4):**

| Test (corpus id) | Agent | Model | Skill commit | Human min | Model spend | Authored? | 3-consec-green? |
|---|---|---|---|---|---|---|---|
| `post-editor/custom-post-preserve-publish-statuses.md` | Cursor coding agent | Grok 4.7 | `9d3409ac3bf0ac34c02625fd726036274234368c` | 4 **[estimate]** | not exposed | no | no |
| `ui-tests/create-blank-page.md` | Cursor coding agent | Grok 4.7 | `9d3409ac3bf0ac34c02625fd726036274234368c` | 25 **[estimate]** | not exposed | yes | no |
| `ui-tests/create-scheduled-post.md` | Cursor coding agent | Grok 4.7 | `9d3409ac3bf0ac34c02625fd726036274234368c` | 15 **[estimate]** | not exposed | yes | no |
| `ui-tests/featured-image-add-remove.md` | Cursor coding agent | Grok 4.7 | `9d3409ac3bf0ac34c02625fd726036274234368c` | 40 **[estimate]** | not exposed | yes | no |
| `ui-tests/gallery-block.md` | Cursor coding agent | Grok 4.7 | `9d3409ac3bf0ac34c02625fd726036274234368c` | 20 **[estimate]** | not exposed | yes | yes |

- Stop-loss events (AC-1.1, attempted-and-failed, never swapped): no test hit the 60-minute or 25-dollar line. Model spend was not exposed by this session, so no dollar figure is stated. Test 1 was recorded attempted-and-failed without using the clock: a live session (id `7c4e48a3-1619-4f02-9339-f7096d72cfb2`) opened My Site straight onto `Blog Details Table`, whose rows are the fixed set (Posts, Media, Pages, Comments, and the other fixed rows) and do not include Books. The site still serves REST type `book` (HTTP 200, name Books) **[probed 2026-11-15]**. WordPress iOS 25.4.2 builds More from fixed rows and does not list `blog.postTypes`. No script was emitted, so test 1 was not replayed. It was not swapped.
- Replay matrix (20× per authored test from fresh install + `reset-state.sh`): cause class is recorded on every non-pass run before the yield below is stated (AC-1.2/AC-1.3/AC-1.5). Each replay uninstalled and reinstalled `WordPress.app`, ran `reset-state.sh`, and started a session with `usePrebuiltWDA` and `screenshotQuality` 0. Run-level counts:

  | Test | Pass | Amber runs | Fail | Cause class |
  |---|---|---|---|---|
  | create-blank-page | 0 | 0 | 20 | app |
  | create-scheduled-post | 0 | 0 | 20 | app |
  | featured-image-add-remove | 0 | 0 | 20 | environment |
  | gallery-block | 20 | 0 | 0 | — |

  Tests 2 and 3: every confirm tap showed the dialog "Something went wrong" / "An error occured", the phone logged `post-coordinator-post-publish-failed: remoteAPIUnavailable`, and the post-tap Apache window contained no write. Class **app** **[probed 2026-11-15]**. The first attempt at scheduled replay 15 died in the runner on a stale element before a result row was written; the lookup now skips a stale node and retries, and logged runs 15–20 are the completed replays. Test 4: the photo cell was tapped, `CurrentFeaturedImage` did not appear within the 45 s wait **[estimate]**, Apache recorded no request in that window, and the phone log did not contain `post-coordinator-post-publish-failed`. That is not the R18 publish refusal. Class **environment** **[probed 2026-11-15]**. On featured run 6 the photo step resolved `offset+under-tap` (under-tap name `Tags`) instead of the authored structural rung. That step is amber. The run stayed **fail**, because the upload still did not complete; amber is not a separate run in the table. Test 5: 20 passes, including 20 consecutive green replays. The editor showed the paragraph and three gallery images. No test step on a passing run resolved below its authored rung.
- Per-step latency, page-source cost, screenshot cost, session starts, WebDriverAgent stalls (AC-1.6), medians over the 20 replays **[probed 2026-11-15]**. Latency is the step action. Page-source and screenshot costs are timed separately and the frames are discarded except one representative per test. A stall is one `findElements` command at or above 15 s **[estimate]**; every recorded stall was that command.

  | Test | Session start med (min–max) s | Install med s | SQL reset med s | Page source med / p95 s | Screenshot med s | Stalls |
  |---|---|---|---|---|---|---|
  | create-blank-page | 6.825 (5.754–16.411) | 3.952 | 0.532 | 2.007 / 2.691 | 0.081 | 0 |
  | create-scheduled-post | 7.370 (6.037–30.928) | 4.335 | 0.538 | 2.474 / 5.811 | 0.085 | 0 |
  | featured-image-add-remove | 6.866 (5.837–10.392) | 3.653 | 0.569 | 2.501 / 3.897 | 0.086 | 22 |
  | gallery-block | 7.053 (6.575–10.834) | 3.882 | 0.567 | 2.654 / 4.349 | 0.085 | 44 |

  Slow steps, median latency: title entry about 39 s (blank, scheduled) and about 59 s (featured, gallery); scheduled day-cell about 32 s; featured photo wait about 77 s; gallery photo selection about 69 s. The 45 s upload wait inside the featured photo step is an **[estimate]**.
- Capture-rule compliance — one lossless WebDriver source, chrome bands excluded (AC-1.7): `screenshotQuality` was 0. Each kept frame is a PNG of 1178×2556, the same size as the R12 frame, so the excluded bands stay status-bar rows 0–177 and home-indicator rows 2454–2556. One representative lossless frame per test was kept under the subjects capture tree. Intermediate PNGs were not kept. No pixel comparison was required for the pass/fail rule; the gallery check was the tree label `Image Block. Row 1` after three structural photo taps, and the kept frame shows three images. **[probed 2026-11-15]**
- **Funnel yield vs pre-registered pass line (AC-1.8):** the line is at least 4 of 5 tests with three consecutive green replays **[estimate]**, from §0.c. The count is **1 of 5**. Gallery-block has 20 consecutive passes. The other four do not: test 1 has no replays, and tests 2–4 have zero passes. The line is not met.
- **Demand-side share — steps whose authored rung is below structural (offset+under-tap), with raw counts:** 0 of 38 authored steps. By rung: id 29, text 7, structural 2, offset+under-tap 0. The two structural steps are the featured photo cell and the gallery's three-photo selection. Two optional controls did not appear and have no authored rung (the blank-page template picker, and "Add Media" on the gallery sheet). Login setup, which is outside those 38, resolved on the id rung. **[probed 2026-11-15]**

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
