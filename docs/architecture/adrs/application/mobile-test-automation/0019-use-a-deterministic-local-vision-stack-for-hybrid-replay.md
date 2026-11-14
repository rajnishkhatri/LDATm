---
type: architecture
title: ADR 0019 — Use a deterministic local vision stack for the OCR and icon tiers of hybrid replay
description: 'Proposed registered-candidate record (2026-11-14) of the local CPU vision stack proposed for the OCR and icon tiers of the hybrid locator+vision shape assessed under ADR 0018, written as the stack experiment E6 will test, not a decision taken. numpy+Pillow for frame crops, opencv-python-headless for scoped non-text icon matching, rapidocr+onnxruntime (CPU, pinned) for scoped recognition-only OCR, custom glue only. No language or vision-language model on the replay path; a fixed-weight recognition network runs locally. Asking the app team for identifiers is the preferred option where granted; this stack is the fallback for the residual blind list. Pixel settle is owned by the shape-B replay spec. Every number carries an honesty tag.'
tags: [architecture, mobile-test-automation, adr, vision, deterministic-replay, ocr, opencv]
---

# ADR 0019. Use a deterministic local vision stack for the OCR and icon tiers of hybrid replay

## Status

**Proposed — 2026-11-14. Registered candidate for experiment E6. Not yet accepted. Builds nothing.**

- This is the separate pixel-locator ADR that [ADR 0018](0018-gate-the-proposed-reset-on-a-measured-spike.md) §3 names. It is written as **the stack experiment E6 will test, not a decision already taken**: it fixes the libraries before the data is seen and states what failure means, so E6 tests this exact stack rather than a stand-in (ADR 0018 review finding X6; register entry 12). It is **not evidence** and is not admissible in the gate-2 decision (ADR 0018 Status).
- **[OWNER TO DECIDE: is ADR 0019 a registered candidate for E6 (the framing used here), or a pending decision awaiting acceptance?]** Revision 2 read as an owner decision ("owner-directed", "We will"); the three-ADR review found no record of what that direction covered (review finding X8, register entry 3). This revision is written as a registered candidate. **[OWNER TO DECIDE: did the owner waive the Java/Python and model-egress constraints, or is that conditional on ADR 0018 gate 2?]**
- **It takes effect only if** ADR 0018 gate 2 chooses shape B (or shape B plus pixel locators), **and** E3 finds a blind-control band that opens the pixel-locator path, **and** E6 passes. The bands are exactly ADR 0018 §2.3: **E5 and E6 run above 5% blind**; **pixel locators are built above 15% blind with identifiers refused and the experiments passed**; in the **5–15% band it is the owner's option, for a counted list only**. The worse platform decides. Until then this stack is a recorded preference, not a build instruction.
- **[OWNER TO DECIDE: is E5 (vision-model grounding) a precondition for ADR 0019, or may blind targets be hand-marked at authoring so that E6 alone gates this stack?]** ADR 0019's replay path uses no vision model, so E5 tests a capability this stack does not use (review finding K6); hand-marking the few blind targets at authoring would let E6 gate it alone.
- **[OWNER TO DECIDE: does pixel settle belong in this ADR, or in the shape-B replay spec?]** This revision places pixel settle in the shape-B spec (see the scope note below). If the owner wants it here, the three-gate definition and the driver-wait comparison move into this ADR.
- **Scope note — pixel settle is owned by the shape-B replay spec, not this ADR.** Pixel settle (a multi-frame screenshot diff to prove a screen stopped moving) is a shape-B replay-spec decision, not this ADR's (review finding X4; register entries 24, 37). A whole-frame 0.5% change threshold cannot see a small spinner — on a 1179×2556 frame, 0.5% is a 122-pixel square while a 40-pixel spinner changes about 0.05% [measured 2026-11-14, one Mac, indicative] — so any settle gate must work on regions and exclude system bars, and must be compared with the drivers' own idle and explicit waits (zero build cost) before it is adopted. That contract belongs to the shape-B spec and [ADR 0020](0020-use-appium-3-behind-a-narrow-device-driver-port.md) rules 3–4. This ADR covers only the **OCR and icon tiers** for blind controls; the frame-diff primitive (`numpy`+`Pillow`) is named here because the same library serves crops.
- **Supersedes nothing.** If ADR 0018 is rejected or lapses, or if E6 fails, or if gate 2 chooses shape A, C or E, this ADR is marked **not pursued** alongside ADR 0018 (register entry 37). The frame-diff primitive, if any settle is adopted at all, moves to the shape-B replay spec under that outcome.

Honesty tags, as in [ADR 0018](0018-gate-the-proposed-reset-on-a-measured-spike.md): **[verified]**, **[review]**, **[measured 2026-11-14, one Mac, indicative]** (one loaded Apple-silicon Mac, iOS 18.0 simulator, Apple's Settings app, synthetic images; no Android, no Linux, no subject app), **[assumption]**, **[estimate]**.

## Context

### Forces

Hybrid replay needs two local, model-free vision jobs on the replay path, for the few controls the UI tree cannot locate (the blind list from ADR 0018 experiment E3):

1. **Scoped OCR** — read exact text inside a region of an element the UI tree already found, where the tree has no text node.
2. **Scoped icon match** — find a non-text icon inside that same region.

Both must give the **same decision** for the same control on every host the suite runs on, with no model call, or replay stops being deterministic (ADR 0018 conditions 6–8, 10–11). The libraries must run on CPU on macOS (iOS Simulator) and Linux CI (Android Emulator), with licences the bank's software review will accept. Pixel settle is a third job, out of scope here (Status).

### Determinism: the requirement is the same decision, not the same bits

Revision 2 claimed the stack is **"bit-identical across macOS/Linux"** and gives **"identical output across laptop and CI"**. Both are removed. The requirement is restated: **the same decision, not the same bits**, and a pixel step replays only on the host class it was authored on unless E6 proves identity on that exact pair. Facts [measured 2026-11-14, one Mac, indicative] unless noted:

- **Same host and settings repeat bit-identically.** Twelve idle simulator frames were byte-identical; repeated OCR gave identical strings, scores and boxes.
- **Raw outputs differ across CPU architectures, thread counts, optimisation levels and library versions.** arm64 against emulated x86_64, same pins, same PNG: most raw tensor elements differ; template scores differ by about 1e-6 to 5e-6 (same peaks).
- **At decision level the picture is mostly good, but not perfect.** Decoded text agreed on 1,120 of 1,120 crops in one test and differed on 2 of 360 small low-contrast crops in another (confidence 0.85–0.95 on both hosts, which a score guard band would not catch). A **zero-variance (flat) template scored 0.0 on one architecture and 1.0 on the other**; with four repeated identical icons the **best-match location differed by architecture**.
- **The second architecture was emulated (Rosetta, no AVX), so a real Linux runner is untested** [review] (register entry 95).
- **The input is never the same** [review]: the iOS Simulator runs only on macOS, and an Android emulator image differs between an Apple-silicon laptop (arm64) and x86_64 Linux CI, so the bytes going into the stack differ by host.

The decision below replaces the false claim with a host-class rule.

### Alternatives considered, and the trade-off matrix

Options are labelled `VS-n` so they do not collide with ADR 0018's shapes A–E or ADR 0020's driver options (review finding D17). Airtest + Poco is **rejected outright and is not in the matrix**: it replaces Appium's drivers (breaking device-cloud reachability) and pins legacy `numpy<2.0`, `opencv-contrib-python<=4.6.0.66` and `facebook-wda==1.5.0` (airtest 1.4.3, 2025-12-04 [verified]; register entry 99) — the rejection is factually right and kept.

The five options compared:

- **VS-1: this local stack** — `numpy`+`Pillow` crops, `opencv-python-headless` icon match, `rapidocr`+`onnxruntime` CPU OCR, custom glue, scoped to a located element.
- **VS-2: the Appium image and OCR plugins** — `@appium/images-plugin` 5.0.2 + `appium-ocr-plugin` 0.3.0 [review]. Whole-screen find-by-image that cannot be scoped to a tree-located element, running OpenCV 4.5.5 and Tesseract.js in WebAssembly — a different, slower numeric path whose scores are not evidence for native `opencv-python`. Its one edge: `appium-ocr-plugin` has an `ocrValidChars` allow-list, which `rapidocr` lacks (register entry 32).
- **VS-3: the platform OCR, iOS-only replay** — Apple Vision on macOS. iOS replay runs only on macOS, so it would not by itself break per-platform identity (register entry 32), but Linux CI cannot run it, so Android decisions would differ; it violates the one-engine rule.
- **VS-4: ask the app team for identifiers; build no pixel locators** — the cheapest option where the app team grants it. This is ADR 0018 experiment E3's identifier request (or exposing Compose test tags as resource ids). It removes blindness for every control it covers, with no vision at all, but depends entirely on the app team and covers nothing they will not tag (review finding V13).
- **VS-5: driver-native waits only** — structural locators plus the drivers' own idle and explicit waits, no OCR/icon vision. Reads nothing a blind control needs, but is fully deterministic and needs no new library; it is really the settle alternative (change: compare pixel settle with driver-native waits), included here for completeness.

Scale: `++` (+2) … `−−` (−2). Weights sum to 22; maximum weighted score +44. Scores are [estimate] informed by the [measured 2026-11-14, one Mac, indicative] facts above and in §6.1 of the review.

| Criterion (weight) | VS-1 local stack | VS-2 Appium plugins | VS-3 platform OCR (iOS) | VS-4 ask for identifiers | VS-5 driver-native waits |
|---|---|---|---|---|---|
| Reads/matches a tree-blind control, text and icon (5) | `++` scoped OCR + icon | `+` whole-screen only | `+` text only, iOS only | `++` removes blindness where granted | `−−` reads nothing |
| Cross-host decision identity (4) | `+` agrees at decision level; 2/360 hard crops differ | `−` WASM third numeric path | `−−` macOS-only engine | `++` an id is host-independent | `++` structural, host-independent |
| Scoped to a located element (3) | `++` crop to the anchor region | `−−` whole-screen | `0` | `++` an id is exact | `++` structural |
| Licence & supply-chain approvability (3) | `−` 20 distributions; macOS OpenCV wheel bundles GPLv3 FFmpeg | `+` Appium-org, fewer distributions | `+` OS-provided | `++` nothing new installed | `++` nothing new installed |
| Independence from app-team action, no source change (3) | `++` works on any build | `++` works on any build | `++` works on any build | `−−` fully depends on the app team | `+` structural locators may still need ids |
| Keeps Appium as the only driver → device hub reachable (4) | `++` | `+` an Appium plugin | `−` iOS-only engine | `++` | `++` |

**Weighted totals** (`++`=2 … `−−`=−2): **VS-1 +31, VS-4 +32, VS-5 +21, VS-2 +8, VS-3 +2.** Worked: VS-1 = 10+4+6−3+6+8 = 31; VS-2 = 5−4−6+3+6+4 = 8; VS-3 = 5−8+0+3+6−4 = 2; VS-4 = 10+8+6+6−6+8 = 32; VS-5 = −10+8+6+6+3+8 = 21.

**Reading the totals.** VS-4 (ask for identifiers) edges VS-1 by one point, and that is the honest result: where the app team exposes an identifier, no pixel locator should be built at all (this is why ADR 0018 E3 prices the identifier request first, and §2.3 builds pixel locators only where identifiers are refused). VS-1 is the best option **for the residual controls the app team will not tag**. VS-5 (driver-native waits) wins nothing for reading blind controls but is the right owner of settle. VS-1 carries its own weaknesses: a `−` on supply-chain approvability and only a qualified `+` on cross-host identity.

## Decision

**We will ask the app team for identifiers first (VS-4, via ADR 0018 E3); and for the residual blind controls they will not expose, we will build the OCR and icon tiers from the pinned libraries below (VS-1), custom glue only, replaying a pixel step only on the host class it was authored on until E6 proves cross-host identity for that exact pair.**

### Why

- **Technical justification.** For a control the app team will not tag, the search must be scoped to a located element (VS-1 `++`, VS-2 `−−`), run on CPU on both macOS and Linux, keep Appium as the only driver so a real-device hub stays reachable (ADR 0018 condition 2), and read exact text deterministically. Only VS-1 meets all four. The measured cross-host risk is contained by replaying on the authoring host class until E6 clears the exact pair.
- **Business justification.** *Cost:* $0 model cost per replay, against a cloud VLM's per-run cost; identifiers (VS-4) are cheaper still where available. *Time to market:* the default models are bundled and run with the network blocked [review], so no new cloud vendor and no per-call egress approval is needed — though the licence review of the 20-distribution closure is a real lead-time cost (register entry 75). *Strategic positioning:* isolating the stack behind the custom glue and keeping Appium as the only driver (ADR 0020) makes the tier reversible if E6 fails, and keeps the device-cloud path open for structural steps.

### What each losing option would have given

- **VS-4 (identifiers)** would have removed blindness with no vision at all and the best cross-host identity — which is why it is preferred where granted; it loses only on the controls the app team refuses to tag.
- **VS-2 (Appium plugins)** would have ridden Appium's own plugin ecosystem and brought a character allow-list, at the cost of whole-screen-only matching and a WASM numeric path.
- **VS-3 (platform OCR)** would have given fast on-device OCR for iOS, at the cost of a macOS-only engine that breaks cross-platform identity.
- **VS-5 (driver-native waits)** would have added nothing to install and settled screens deterministically, at the cost of reading no blind control at all — which is why it owns settle, not the blind-read problem.

### Pinned stack

| Job | Library | Why |
|---|---|---|
| Crops, frame diff (settle primitive, owned by the shape-B spec) | `numpy` 2.5.4 + `Pillow` 13.0.0 [review] | PNG decode and integer subtraction are deterministic: 12 idle simulator frames were byte-identical, the status-bar clock changed 0.085% of pixels, about 70 ms per full frame [measured 2026-11-14, one Mac, indicative]. Smallest surface. |
| Scoped icon template matching | `opencv-python-headless` (`cv2.matchTemplate`, `TM_CCOEFF_NORMED`) [review] | Deterministic correlation; headless wheel, no GUI deps. See the icon-matching limits below. |
| Scoped OCR | `rapidocr` 3.10.0 + `onnxruntime`, CPU provider, **recognition-only on a tight crop** [review] | Apache-2.0 model weights; recognition-only read 480 of 480 synthetic amounts exactly at 16–36 ms per crop [measured 2026-11-14, one Mac, indicative]. |

### Pin the text-recognition mode (review finding V3)

OCR runs **recognition-only on a tight crop**, not the default detect-classify-recognise pipeline, built as **one engine object with fixed settings** because the library's per-call flags are sticky (review finding V8). The mode changes everything [measured 2026-11-14, one Mac, indicative]: recognition-only took **16–36 ms** and read **480 of 480** amounts exactly; the default pipeline took **0.4–1.5 s** and split or dropped amounts by crop shape. The revision-2 claim of "30 to 180 ms" is wrong for every configuration measured (register entry 96).

### Define "exact match" (review finding V2)

"Exact match" was undefined and is now specified, because naive equality fails on real reads [measured 2026-11-14, one Mac, indicative]:

- **The expected string comes from the manual test, not from what was read.** OCR confirms the on-screen text equals the manual test's expected result; it never supplies the expected value.
- **Normalisation** before comparison: trim, collapse internal **spacing** (spaces between digit groups drop in recognition-only), and apply a fixed **confusable** map only where the expected string is numeric (`O`↔`0`, `l`↔`I` collapse; `$`↔`5`/`S` observed). The map is declared and versioned, never inferred per read.
- **Masks (bullet-obscured fields) never read exactly** — 0 of 32 bullet masks read exactly — so masked fields are asserted structurally (field present and non-empty), never by OCR text.
- **Minimum glyph height, set from E6.** Misreads were 16% at 17 px or below against 2% at 20 px or above [measured 2026-11-14, one Mac, indicative]. The pinned display profile (ADR 0018 register entry 67) keeps asserted text at or above **[OWNER TO DECIDE: minimum glyph height, px, set from E6]** (20 px is the current floor [estimate]); text below it is read structurally or the identifier is requested.
- **Confidence is not a guard.** 28 of 75 wrong reads scored 0.95 or higher [measured 2026-11-14, one Mac, indicative], so the manual-test expected string is the only check.
- **The engine has no character allow-list** — the bundled model has an 18,708-character dictionary [review] — so normalisation and the manual-test string do the work a whitelist would.

### Icon matching limits and controls (review finding V1)

`TM_CCOEFF_NORMED` is **not scale-invariant, blind to dimming, fails across themes, and degenerate on flat templates** [measured 2026-11-14, one Mac, indicative]: a 2% scale change dropped an exact match from 1.00 to 0.957 (4% to 0.897); a greyed, disabled chevron scored 0.99998 against the enabled template, so **state cannot be read from the match score**; a light-mode template on a dark-mode screen peaked at 0.213, so **light and dark need separate templates**; a flat near-zero-variance template scored 0.0 on arm64 and 1.0 on x86_64. Controls for this behaviour, all calibrated in E6:

- **Greyscale, native resolution, no resizing.**
- **A variance floor:** a near-zero-variance template is rejected at authoring (it is the degenerate case above).
- **A second-peak margin:** the best match must exceed the second-best peak by a calibrated margin, or the match is ambiguous and reported amber (with four identical icons the best-match location was host-dependent, so an ambiguous peak must not silently pick one).
- **A guard band:** a score above the pass threshold is a pass, below the fail threshold a fail, and between them **amber** (never a silent pass).
- **Per-template thresholds**, not one global threshold.
- **Image matching is for non-text icons only, and never asserts text or amounts.** A `$1,250.00`/`$1,260.00` pair scores **0.972** with `TM_CCOEFF_NORMED` [measured 2026-11-14, one Mac, indicative] — correcting revision 2's "~0.95 similarity", an SSIM figure from the earlier review for a different algorithm (review finding V15).
- **Disabled/dimmed state is asserted structurally**, never inferred from the match.
- **Uniqueness is proven at authoring; the scoped search runs at replay.** The template is unique in the whole viewport when the test is authored; at replay the search is scoped to the located anchor region. This two-step rule allows **legitimately repeated row icons** — a repeated icon is tapped only via its located row anchor, never by a bare viewport match (review finding V11).

### Complete the pins (review finding V7)

The lockfile pins the **full install closure — 20 distributions, not five** (review finding V4):

- `rapidocr` 3.10.0, `numpy` 2.5.4, `Pillow` 13.0.0, `onnxruntime` 1.32.0 (one day old on 2026-11-14 [review]; conservative line 1.31.1), `opencv-python-headless` **capped below the 5.x line** — 5.0.0.93 is what an unbounded resolve selects, so the lock pins 4.14.0.94 unless E6 clears 5.x (register entry 89) — plus the 15 transitive distributions. [review]
- **The model identity and hashes (sha256):** `PP-OCRv6_det_small` (090f04ab…), `PP-OCRv6_rec_small` (6f327246…), `ch_ppocr_mobile_v2.0_cls` (e47acedf…) [review]. **The bundled default is the pinned model and run-time model downloads are forbidden** — only the bundled defaults run with the network blocked; any other model downloads at run time from an external host (review finding V9).
- **`onnxruntime` CPU provider with intra-op and inter-op threads both pinned to 1** [review], the optimisation level pinned, and the effective thread value asserted at startup, because `rapidocr` silently drops a pin above the host CPU count (review finding V7).

### Licences and size (review finding V4)

`rapidocr` 3.10.0 and its bundled weights are **Apache-2.0** [review] and `onnxruntime` is MIT, but the `opencv-python-headless` wheel on **macOS arm64 bundles a GPLv3 FFmpeg build** and the **Linux wheel an LGPL one** [review] (and `Shapely` bundles LGPL GEOS). For an internal, undistributed tool this is a **software-review and approval question, not a licence breach** (GPL terms bite on distribution); the lead time and ruling are register entry 75, and the fallback if the wheel is rejected is register entry 29. Size: about **112 MB of wheels on macOS arm64 and 146 MB on Linux x86_64, about 290 MB installed** [review] (revision 2's "~115 MB" was right for macOS and about 27% low for Linux — review finding V15).

## Guardrails (from ADR 0018 §4 and the review)

- **Model-free wording (review finding V6):** there is **no language or vision-language model** on the replay path. A **fixed-weight text-recognition network runs locally** (three small CPU networks: detector, classifier, recogniser). **[OWNER TO DECIDE: does the bank's model governance cover a local fixed-weight OCR network used in release evidence?]** (register entry 31).
- **Blind controls with no located parent** (canvas, full-screen web content, custom-drawn views) have no region to scope to. ADR 0018 E3 records, per blind control, whether a located parent smaller than the screen exists (review findings V10, K4; register entry 110). A blind control with no located parent is **not** handled by this stack: that test **stays manual** or is sent back as an identifier request.
- **Screens that block screenshots** (Android `FLAG_SECURE`) break every tier, not only settle: OCR, icon matching and any pixel assertion on such a screen are unavailable, and those steps — the icon steps, the text-recognition steps and the assertions — **stay manual** or structural (review finding V12). Prevalence on the subject app is unmeasured and is an app-team question (ADR 0018 register entry 48).
- A match on a weaker tier than authored, an ambiguous icon peak, or an OCR read that needed confusable normalisation, is **amber, not pass** (ADR 0018 condition 6 and the "Amber" rule): it does not count toward READY, toward E4's green replays, or toward release sign-off.
- **Pixel steps are simulator-only, and only on a local simulator on the pinned host class** — never a hub-hosted simulator (ADR 0018 condition 2; ADR 0020 rule 4; review finding D10). Every other step runs on structural locators against a device hub.

## Assets (review finding K11)

Icon templates, expected strings and match thresholds are first-class artifacts, not loose files:

- **Where they live.** A template is a crop of an app screen and carries a screenshot's data rules, so templates (and the screenshots they come from) live **outside this repository**, in the evidence location ADR 0018 §1 names; the repository holds only non-identifying references (a hash and a manual-test id). Expected strings come from the manual test. Thresholds are versioned alongside the template reference.
- **Human review of a changed template.** A template changes when the app's icon drifts; a changed template, string reference or threshold lands **only as a human-merged pull request**, reviewed against the manual test and the authoring uniqueness proof.
- **Place in the repair allowlist.** Templates and match thresholds **have a defined place on the repair allowlist** (ADR 0018 condition 14): a model-drafted repair may **propose** a template or threshold change, but it lands only through that human-merged pull request. An **OCR expected string is an assertion's expected value** (it comes from the manual test) and is therefore **never** on the allowlist and never changed by a repair.

## Consequences

- **Positive:** about **112 MB of wheels on macOS arm64 and 146 MB on Linux x86_64** [review], about 290 MB installed; $0 model cost per replay; Appium stays the only driver, so a real-device hub stays reachable for structural steps.
- **Negative:** pixel steps inherit host sensitivity (CPU architecture, font scale, dark mode, runtime image), contained by replaying on the authoring host class until E6 clears the exact pair, and by per-template thresholds; the licence closure needs a software-review ruling (register entry 75); OCR on a blind step costs 16–36 ms recognition-only [measured 2026-11-14, one Mac, indicative], more if the crop is loose.
- **Unmeasured until the spike:** whether this exact stack clears E6 (every held-out target found on both host classes and runtimes, zero look-alike matches, exact-read stratum passing); whether a real Linux x86_64 host agrees with macOS (untested — emulated only). Failure of E6 retires the OCR and icon tiers; the frame-diff primitive, if any settle is adopted, moves to the shape-B replay spec (Status).

## Compliance

All checks are future tense; none exists today.

- The lockfile **will pin** all 20 distributions, the three OCR model sha256 hashes, both thread settings, the optimisation level and the OpenCV major; run reports **will record** them; run-time model downloads **will be** blocked.
- The replay job **will import** no language or vision-language model client (ADR 0018 fitness function F1) and **will run** under the **ADR 0018 egress allowlist** — the named enforcement point permits only the driver server, the test backend and the device cloud, and denies all other egress (not a blanket block).
- A startup assertion **will confirm** the effective `onnxruntime` thread counts equal the pins.
- The authoring gate **will reject** a near-zero-variance template, **will require** a whole-viewport uniqueness proof and a second-peak margin for every authored anchor, and **will enforce** the minimum glyph height for any OCR-asserted text.
- The E6 results file **will name** the engine, algorithm, versions, the per-template calibrated thresholds, the guard band, the exact-read stratum result and the host classes tested, before any pixel locator is committed.
- Icon templates and thresholds **will land** only through a human-merged pull request (their place on the repair allowlist); an OCR expected string **will never** be on the allowlist.

## Notes

- **Author:** agent-drafted on 2026-11-14 using the `arch-decide` workflow; written as a registered E6 candidate (see Status). Revision this date applies the three-ADR adversarial review.
- **Gate:** Proposed; acceptance follows ADR 0018 gate 2 and the E3-band / E6 (and E5 unless hand-marking) outcomes in Status.
- **Cross-references:** [ADR 0018](0018-gate-the-proposed-reset-on-a-measured-spike.md) (spike charter, conditions, E3/E5/E6, the blind-control bands, the repair allowlist and the Amber rule); [ADR 0020](0020-use-appium-3-behind-a-narrow-device-driver-port.md) (the driver layer that keeps Appium as the only driver and owns the capture-path and settle-mode rules).
- **Evidence:** library, licence and measurement facts from the [three-ADR adversarial review](../../../../research/mobile-test-automation-adr-0018-0019-0020-review.md) §2, §6.1 and register entries 29, 75, 89, 90, 94–97, 106, 109, 110 (local checks 2026-11-14).
- **Build-size note:** revision 2's "~500 LoC glue" figure is dropped as an unmeasured [estimate]; the glue's size is not estimated here and is not load-bearing.
- **Collected owner decisions (placeholders):** (1) registered candidate vs pending decision; (2) whether the Java/Python and model-egress constraints are waived; (3) whether E5 is a precondition or blind targets may be hand-marked; (4) whether pixel settle belongs in this ADR; (5) minimum glyph height from E6; (6) whether model governance covers a local OCR network; (7) the approver's ruling on the OpenCV wheel. The OpenCV-major cap, the E5 decision and the blind-band triggers are owned by ADR 0018.
