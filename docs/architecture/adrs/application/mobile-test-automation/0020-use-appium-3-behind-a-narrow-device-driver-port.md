---
type: architecture
title: ADR 0020 — Drive black-box mobile binaries through Appium behind a narrow DeviceDriver port; pin versions per target
description: 'Proposed registered-candidate record (2026-11-14) keeping Appium (XCUITest on iOS, UiAutomator2 on Android) behind a narrow Python DeviceDriver port for the custom hybrid runner assessed under ADR 0018, after a de-biased re-score against direct WDA/openatx, native Swift/Kotlin dual-runners, grey-box Espresso, and reusing an adopted runner''s native drivers. Replaces the stale "Appium 3" title pin with a per-target version table (local and hub columns, including Node and WebDriverAgent). Ties the gate and the iOS flip trigger to the Appium arm ADR 0018 adds to E4; puts the Compose tag-mapping setting and an identifier request before Espresso; rewrites the four rules to a measure-first lossless capture path, one lean page source per step, and split local/hub settle. It is the registered candidate driver layer for the Appium arm of E4, not evidence; it builds nothing until ADR 0018 gate 2.'
tags: [architecture, mobile-test-automation, adr, arch-decide, appium, xcuitest, uiautomator2, driver-seam]
---

# ADR 0020. Drive black-box mobile binaries through Appium behind a narrow DeviceDriver port; pin versions per target

## Status

**Proposed — 2026-11-14. Registered candidate for the Appium arm of experiment E4. Not yet accepted. Builds nothing.**

- This is the registered **candidate driver layer** for the custom Python hybrid (`locator + vision`) runner (shape B) assessed under [ADR 0018](0018-gate-the-proposed-reset-on-a-measured-spike.md) and paired with [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md). It fixes the driver choice and the version pins before the data is seen so the **Appium arm of experiment E4** (added in ADR 0018 revision 3) measures this exact layer. It is **not evidence** and is not admissible in the gate-2 decision (ADR 0018 Status; review finding X1).
- **[OWNER TO DECIDE: what did the 2026-11-14 owner direction cover — is this choice owner-directed, or agent-drafted awaiting review?]** Revision 2 read as an owner decision ("owner-directed", "We will"); the three-ADR review found no record of what that direction covered (review finding X8, register entry 3). This revision is written as an agent-drafted candidate.
- **Takes effect only if** ADR 0018 gate 2 chooses shape B (or shape B plus pixel locators), after the Appium arm of E4 measures replay stability, step latency, page-source cost and WebDriverAgent behaviour on the subject binaries.
- **Supersedes nothing.** This seam was decided for the Java design in [ADR 0016](0016-execute-the-committed-testcaseir-with-a-version-pinned-interpreter-delete-the-code-generation-stage.md) and [ADR 0017](0017-keep-the-modular-monolith-for-o7-record-the-execution-backend-flip-trigger.md) (both Proposed); this ADR is the Python-shape equivalent and cites them so the decision is not reinvented silently (review finding K14). If ADR 0018 chooses shape A, C or E, or is rejected or lapses, this ADR is marked **not pursued** alongside it.

Honesty tags as in [ADR 0018](0018-gate-the-proposed-reset-on-a-measured-spike.md): **[verified]**, **[review]**, **[measured 2026-11-14, one Mac, indicative]** (one loaded Apple-silicon Mac, iOS 18.0 simulator, Apple's Settings app; no Android, no Linux, no subject app), **[assumption]**, **[estimate]**. Revision 2 tagged only its matrix scores; this revision tags every number.

## Context

A custom hybrid (`locator + local vision`) runner must drive black-box mobile binaries with zero application source code — `.app` on the iOS Simulator and `.apk` on the Android Emulator — while feeding one host-side Python vision/settle process ([ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md)) and preserving a path to a standard W3C device hub for structural steps (ADR 0018 condition 2). Physical devices are not in this ADR's scope (see "Physical devices" below). **Web views are not yet addressed**; a webview context is a separate decision (review finding D17).

Appium is not a competing UI engine: it is a W3C WebDriver session and lifecycle layer over Apple's `XCUITest` (via `WebDriverAgent`) and Google's `UiAutomator2` (via `appium-uiautomator2-server`). **It unifies transport and session setup, not mobile UI semantics** — native selectors (`ios_predicate` vs `android_uiautomator`), OS extensions (`mobile:*`) and even idle-timeout units remain platform-specific.

### "Appium 3" is not a pin — the per-target version table (review finding X5)

Revision 2 named a major version and a method count in the title and no exact versions. That pin went stale on 2026-11-01, when the default releases of the XCUITest, UiAutomator2 and Espresso drivers began requiring the Appium 4 beta while the server's default stayed 3.9.0 [review]. Which drivers an unpinned install gets now depends on the host's Node patch level. The title drops the major version and the method count, and the versions are pinned per target:

| Component | Local simulator / emulator (pinned) | Incumbent device-cloud hub (Perfecto) |
|---|---|---|
| Node.js | 22.14.0 on this host [measured 2026-11-14, one Mac, indicative]; Appium 4 beta needs 22.22.2+ [review] | n/a (hub-side) |
| Appium server | 3.9.0 (current stable, 2026-10-27); **not** Appium 4 (4.0 in beta: 4.0.0-beta.8, 2026-11-13) [review] | 2.19.0 or **3.6.0** (default from **2026-11-15**, selected with the `appiumVersion` capability) [review] |
| XCUITest driver | **12.12.4** (fully supported for Xcode 16 / iOS 18); last Appium-3 line is 12.22.8 [review] | vendor-managed, unpublished [review] |
| WebDriverAgent | 16.12.8 (with XCUITest 12.12.4) / 16.17.7 (with 12.22.8); **17.0.0 shipped 2026-11-11**, into a monorepo [review] | vendor-managed, unpublished [review] |
| UiAutomator2 driver | **8.7.3** (last Appium-3 line) [review] | vendor-managed, unpublished [review] |
| Appium-Python-Client | 6.1.6 [review] | 6.1.6 (same client) |

Virtual devices on the hub run Appium 3.0–3.9 [review]. **The wire protocol is shared, but behaviour and available settings are not guaranteed to match between laptop and hub** — the hub manages its own driver versions and does not publish them, so a local 3.9.0 driver pin cannot be reproduced there (register entry 82). The `DeviceDriver` port (rule 1) is what makes this split cheap to absorb.

### Physical devices (moved out of the Context; review finding D11)

Revision 2's Context listed physical iPhone and physical Android as targets and weighted them, ahead of ADR 0018's trigger for a real-device tier. They are moved here and tied to that trigger (ADR 0018 condition 2: a real-device tier is added only on E2 under 50% or a yes to Q1). A black-box `.ipa` on a locally attached iPhone needs `WebDriverAgent` signed with an Apple development team, a provisioning profile, Developer Mode on the device and a root-started tunnel for iOS 18+; on the device cloud it needs `iOSResign=true` (which removes entitlements such as push) or cloud device UDIDs in the provisioning profile [review]. ADR 0018 never chartered local device work, so this stays open (register entry 26). **[OWNER TO DECIDE: are physical devices in scope now — reached only through the device cloud, or also on a locally attached bench — and who owns the signing material?]**

### De-biased trade-off matrix

Driver options are labelled `DR-n` so they do not collide with ADR 0018's shapes A–E (review finding D17):

- **DR-1. Appium combined (`XCUITest` + `UiAutomator2`)** behind a narrow Python `DeviceDriver` port.
- **DR-2. Direct Python-to-agent (`WebDriverAgent` HTTP + `openatx/uiautomator2`),** removing the Node.js Appium server.
- **DR-3. Specialized native dual-runner (`Swift XCTest` + `Kotlin UiAutomator`)** over localhost RPC to host Python.
- **DR-4. Grey-box Appium (`XCUITest` + `appium-espresso-driver` Compose mode).**
- **DR-5. Reuse an adopted runner's maintained native drivers** (e.g. Maestro's own `XCTest`/`UiAutomator` runners). Its real limits: an **internal driver protocol with a JVM client (not a Python library), no physical iPhone and not on the device cloud** — it is ADR 0018 shape A seen from the driver layer (review finding D3, register entry 35).

The matrix adds the three gated top-3 characteristics (reproducibility, security and privacy, verifiability) as rows (review finding K14), folds the Node/npm supply-chain approval into the security row, adds a team-skills/flake row, and merges the two speed rows into one capture-latency row (review finding D3: speed was double-counted). Scale `++` (+2) … `−−` (−2); weights sum to 41, maximum +82. Scores are [estimate] pending the Appium arm of E4 and E3.

| Criterion (weight) | DR-1 Appium | DR-2 Direct WDA+`openatx` | DR-3 Native Swift+Kotlin+RPC | DR-4 Grey-box Espresso | DR-5 Adopted runner's drivers |
|---|---|---|---|---|---|
| Reproducibility — version-pinnable deterministic capture/replay (5) | `+` W3C, pinnable; hub driver split | `0` `facebook-wda` lags, less pinnable on iOS | `+` in-process, deterministic | `0` Compose-skew | `0` runner-mediated |
| Security & privacy & supply-chain approvability (5) | `−` Node/npm footprint (see weaknesses) | `+` no Node Appium server | `+` no Node/npm supply chain | `−` debug-cert re-sign, keystore | `0` JVM runner footprint |
| Verifiability — faithful, inspectable replay evidence (4) | `+` standard W3C, inspectable page source | `+` same trees | `+` native expectations | `0` | `0` |
| Black-box binary fit, release-safe (5) | `++` out-of-process both OSes | `++` same OS mechanisms | `++` `bundleId`/`UiAutomator`, no source | `−` needs shared keystore + unminified APK | `+` black-box via the runner |
| Tree reach on SwiftUI & Compose (4) | `0` lean page source fixes SwiftUI (rule 2) | `0` identical trees | `+` fast in-daemon query | `++` unmerged Compose `Semantics` | `0` whatever the runner exposes |
| Local capture + command latency (4) | `+` WebDriver full frame ~80 ms, Node proxy negligible | `+` drops Node proxy (negligible gain) | `++` in-process ~20–60 ms | `+` Espresso syncs UI thread | `0` runner-mediated |
| Sim/Emu + physical iPhone + device-cloud hub reach (4) | `++` local + W3C hubs | `−` no device-cloud hub | `+` cloud splits runner upload | `0` keystore fragile on hubs | `−−` no physical iPhone, not on the device cloud |
| Live authoring ergonomics (3) | `+` stateful session; `appium-mcp` (floating-range caveat, D14) | `+` live REPL, two divergent APIs | `−` batch unless custom servers | `0` 20–60 s Gradle rebuild | `+` the runner's own loop |
| 24-month OS & toolchain upkeep (4) | `+` upstream absorbs OS churn | `−` `facebook-wda` low-activity (1.5.4) | `−−` custom servers re-invent WDA + u2 | `−` breaks on Kotlin/Compose/AGP bumps | `++` the runner's maintainer absorbs churn |
| Team skills & flake surface (3) | `0` common Appium skills; WDA flake | `−` two divergent client APIs | `−` bespoke native, scarce skills | `−` Compose-skew flake | `+` common, less bespoke |

**Weighted totals** (`++`=2 … `−−`=−2): **DR-1 +33, DR-3 +26, DR-2 +15, DR-5 +11, DR-4 −5.** Worked: DR-1 = 5−5+4+10+0+4+8+3+4+0 = 33; DR-2 = 0+5+4+10+0+4−4+3−4−3 = 15; DR-3 = 5+5+4+10+4+8+4−3−8−3 = 26; DR-4 = 0−5+0−5+8+4+0+0−4−3 = −5; DR-5 = 0+0+0+5+0+0−8+3+8+3 = 11.

**The original revision-2 totals were +28 (Appium), +15 (native), +9 (direct WDA) and +3 (Espresso)** over a six-criterion matrix of maximum +48. Re-scoring with the gated characteristics, a security/supply-chain row, a skills/flake row and the speed double-count removed left Appium ahead, by seven over the native runner here.

**The chosen option's weaknesses (review finding D3), stated:**

- **Node toolchain footprint:** about **320 npm packages for the Appium server and two drivers, and about 690 for the authoring tool server** [measured 2026-11-14, one Mac, indicative], with a postinstall script that an `ignore-scripts` policy blocks and floating transitive versions unless a lockfile is committed (register entry 68). This needs bank approval and scanning.
- **An Appium 3-to-4 migration is coming** (4.0 is in beta), so the pin is a moving target the port must absorb [review].
- **Appium's own drivers shipped six major versions each** in the same window the ADR holds against `WebDriverAgent`'s churn [review], so the upkeep advantage is relative, not absolute.

### Facts behind the scores

- **The Node proxy adds nothing measurable** [measured 2026-11-14, one Mac, indicative]: a direct `WebDriverAgent` screenshot took 79 ms against 73 ms through Appium; a direct absent-element find 70 ms against 63 ms through Appium (register entry 102). Revision 2's "~50 ms saved by dropping Node" is dropped.
- **The WebDriverAgent-churn argument against DR-2 is overstated** (review finding D12): WDA shipped 17.0.0 on 2026-11-11; the seven majors v9→v16 was accurate until then [review]. Most of those majors break the Node wrapper, not the HTTP interface a direct client would use. DR-2's real weakness is `facebook-wda`'s low activity, not WDA's version count; `openatx/uiautomator2` (Android) is active (3.7.1, MIT) while `openatx/facebook-wda` is not (register entry 91).

## Decision

**We will drive black-box mobile binaries through Appium (`XCUITest` on iOS, `UiAutomator2` on Android) at the versions pinned per target above, behind a narrow Python `DeviceDriver` port, governed by the engineering rules rewritten below to follow measurement.**

### Why

- **Technical justification.** Interactive authoring probes and mid-flow host-side vision ([ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md)) need a stateful command server on the simulator or device; DR-3 only works if we write and maintain custom HTTP servers inside Swift `XCTest` and Kotlin `UiAutomator`, re-inventing `WebDriverAgent` and `appium-uiautomator2-server` (upkeep `−−`). DR-2 saves no measurable local time and forfeits standard W3C cloud-hub execution. Without application source code and with minified, release-signed `.apk` builds, native Android cannot use Espresso's network synchronisation (DR-4) and reads the same `UiAutomator` tree Appium already exposes.
- **Business justification.** *Maintenance cost and time to market:* upstream Appium absorbs annual Xcode, iOS `RemoteXPC` and Android API-level breaks once, avoiding two bespoke per-OS runner codebases or a per-release keystore fight. *Strategic positioning (portability and reversibility):* standard W3C WebDriver preserves device-cloud reachability for structural steps (ADR 0018 condition 2), while isolating Appium behind a narrow port keeps per-platform replacement cheap if the Appium arm of E4 or E3 hits a bottleneck. *Supply-chain cost (accepted, not hidden):* the Node/npm footprint is a real approval and scanning cost, priced above, not a free lunch.

### The port, and a separate lifecycle interface (review findings D2, review item 3)

- **The `DeviceDriver` port covers the replay, settle and vision seam.** Replay, settle and vision modules call only this Python protocol — `find`, `rect`, `screenshot_roi`, `tap`, `type`, `page_source` — never `Appium-Python-Client` classes directly. **What is enforced is the import boundary, not a count of methods** (revision 2's "six-method" claim understated the build and is dropped). The `screenshot_roi` call is **one full WebDriver frame cropped on the host**; an element screenshot was about **2.6 times slower** (~233 ms against ~80 ms) [measured 2026-11-14, one Mac, indicative], so it is not used.
- **A separate `DeviceLifecycle` interface** holds the operations ADR 0018 condition 10 requires, which are not replay-seam calls: **install, launch, terminate, reset, back, scroll, alerts and permissions, deep links, pickers, biometrics, passcode simulation.** The shape-B spec writes it. **Selectors stay platform-specific inside the test** (`ios_predicate`/`ios_class_chain` vs `android_uiautomator`); the adapter normalises OS quirks (including `waitForIdleTimeout` in **seconds** on `XCUITest` vs **milliseconds** on `UiAutomator2` [review]).

### Engineering rules (rewritten to follow measurement)

1. **One lean page source per step is allowed; the default full serialisation is not** (review finding D6). A full `page_source` on a heavy SwiftUI screen is slow — 83–148 nodes took 0.8–2.1 s by default [measured 2026-11-14, one Mac, indicative] (revision 2's unsourced "3–8+ s" is dropped). But a **lean** page source, with the `visible` and `accessible` attributes excluded and `snapshotMaxDepth` capped, took about **0.1 s** — less than one `find_elements` call at 0.15 s [measured 2026-11-14, one Mac, indicative]. Replay may therefore issue **one lean page source per step** for the uniqueness, absence and under-tap checks (ADR 0018 conditions 6–8), and **a full source is allowed only on failure, for forensics**. It must not issue a default full-attribute serialisation on the happy path.
2. **Capture path chosen by measurement; lossless single source only** (review findings D1, D8, D9, D10, D15). On a local simulator the default is **one WebDriver full frame cropped on the host** (~76–95 ms) — **not** `simctl` (190–520 ms), which revision 2 mandated and which measured slower [measured 2026-11-14, one Mac, indicative]. Set `screenshotQuality` to lossless explicitly, because the default is lossy on one Appium-3 driver version (about 0.5% of pixels off by more than 8 levels on 12.12.4, at the settle threshold) and lossless on another, so an anchor captured under one version will not match pixel-for-pixel under the other (review finding D8). **One capture source per test bundle:** two capture paths differed in the Dynamic Island (rows 0–212) and home-indicator (rows 2343–2555) bands, so a diff excludes **both** system-chrome bands [measured 2026-11-14, one Mac, indicative]. **Never run a pixel diff or OCR on a lossy frame:** the iOS MJPEG stream's default quality is **25** [review], and even at quality 85 a stream still changes about **0.5 to 1% of pixels** against a lossless frame; the Android MJPEG stream defaults to **half resolution at quality 50** [review], and the compliance check covers both platforms. Android and the MJPEG stream are unmeasured here (no SDK on the host).
3. **Local simulator on the pinned host class against everything else.** Pixel settle runs only on a **local simulator on the pinned host class**; everything else — a remote W3C hub, and a hub-hosted simulator — disables multi-frame pixel-diff polling and runs structural-anchor plus `rect` stability only (ADR 0018 condition 2; review finding D10). **Test-level consequence: one simulator-only step removes the whole test from the hub tier.** Whether a multi-frame pixel settle is used at all — rather than the driver's own idle and explicit waits — is a shape-B spec decision measured by ADR 0018's settle probe, not assumed here.
4. **Idle-wait and session-guard settings, per platform.** The idle wait governs tap time: click median was **917 ms at defaults and 456 ms with `waitForIdleTimeout` at zero** [measured 2026-11-14, one Mac, indicative] (register entry 86). Setting it to zero speeds replay but **removes the driver's own wait for idle, which the settle check must then replace** — the trade-off is recorded, and the value is set per platform in the shape-B spec. Every call also carries `accessibilityDeadline` (off by default since XCUITest 12.8.0) and a client-side deadline, so a hung app cannot hang a replay.

### Gate and flip triggers (tied to the Appium arm; review findings X1, D4, D13)

The gate and the iOS trigger cite measurements that only the **Appium arm of E4** takes; the generic E4 runner records none of them. **There is no circularity with ADR 0018's 3% line:** ADR 0018 §2.0 selects shape B from the **existing (non-Appium) runner's** failure rate that the Appium arm shows a standard Appium session does not share, while this ADR's iOS trigger keys on the **Appium arm's own WebDriverAgent stall rate** — two different measurements, so one cannot feed the other.

- **iOS flip trigger.** If the Appium arm of E4 shows `WebDriverAgent` proxy or snapshot stalls causing more than 3% runner failures, or more than 2 s median per-step overhead on SwiftUI screens with rule 1 active (both [estimate] exit thresholds), pilot a direct Swift `XCTest` localhost adapter (DR-3) behind the iOS side of `DeviceDriver` only; Android stays on Appium.
- **Android: two cheaper steps before Espresso.** First, E3 runs the `UiAutomator2` `mapTestTagToResourceId` setting (driver 8.4.0+ [review], off by default, probably absent on the hub) **both on and off**; if turning it on brings the Compose blind share below ADR 0018's >15% line, no Espresso and no pixel locator is needed (register entry 92). Second, if the share stays high, request accessibility identifiers (or Compose test-tag exposure) from the app team (ADR 0018 Q2) — a possible no-code ask. Only if both fail, and QA `.apk` builds are unminified and signable with a shared keystore, pilot Espresso.
- **Android Espresso trigger (describe the condition correctly).** `appium-espresso-driver` (`driver: "compose"`) re-signs the app with a debug certificate by default, so the real pass condition is **"the QA build still runs correctly after re-signing"** [review]. **[OWNER TO DECIDE: Espresso probe — experiment id, owner, time box and pass bar — or mark it an unchartered follow-up.]**

## Consequences

- **Positive:** one W3C client drives local simulators/emulators and enterprise device hubs; upstream absorbs OS-level driver churn; live authoring agents and MCP servers attach directly; per-OS escape hatches (DR-2 for a platform, DR-3 for iOS, DR-4 for Compose) stay localised behind `DeviceDriver`.
- **Negative (accepted trade-offs):** host machines carry a Node.js + Java + Xcode/Android-SDK prerequisite with a sizeable npm footprint (~320 server+drivers, ~690 authoring server [measured 2026-11-14, one Mac, indicative]) that needs bank approval and scanning; iOS and Android selectors and `mobile:*` commands stay distinct per platform inside the bundle; **session start is not free** — 118 s for the first session and 15–18 s after [measured 2026-11-14, one Mac, indicative], so at 200 replays per platform with a fresh install before each (ADR 0018 E4) WebDriverAgent must be prebuilt or session start alone costs 1–2 hours [estimate] (register entry 87); the `appium-mcp` authoring server **embeds its own drivers at floating ranges in local mode**, so the authoring driver can differ from the pinned replay driver, and **its generator outputs Java, not Python** (review finding D14, register entry 73).
- **What losing options would have given:** DR-2 removes the Node.js server for local-only setups and keeps a viable Android fallback (`openatx/uiautomator2`); DR-3 delivers ~20–60 ms in-process queries without WDA [estimate]; DR-4 exposes unmerged Compose semantics when grey-box signing is permitted; DR-5 hands all OS-churn upkeep to the adopted runner's maintainer, at the cost of shape A's two negatives.
- **Web views are not yet addressed** and would need a separate webview-context decision.

## Compliance

All checks are future tense; none exists today.

- **Import boundary (`import-linter` / AST test):** only the `driver_appium` adapter module **will import** `appium.*`; replay, settle and vision modules **will fail** CI if they import Appium client types directly (the port rule).
- **Version pin check:** CI **will assert** that the installed Appium server, both drivers, WebDriverAgent and the Python client match the per-target pins, and **will reject** an unpinned or Appium-4-beta resolve on the local target; a hub session **will set** the `appiumVersion` capability explicitly (the hub default becomes 3.6.0 on 2026-11-15).
- **Replay page-source check:** a default full-attribute `page_source` on the replay path **will fail** CI; one lean page source per step **will be** allowed, and a full source **only on failure** (rule 1).
- **Capture-path check:** the settle and OCR paths **will reject** a lossy frame (MJPEG below lossless, or a driver version whose default screenshot is lossy) and **will require** one capture source per bundle with both system-chrome bands excluded, on iOS **and Android** (rule 2; revision 2's check covered iOS only — review finding D9).
- **Hub execution check:** remote-hub runs (including a hub-hosted simulator) **will reject** steps marked simulator-only and **will disable** multi-frame WAN screenshot polling (rule 3); the replay job **will run** under the **ADR 0018 egress allowlist** (driver server, test backend, device cloud only — not a blanket block).
- **Session-guard check:** every driver call **will carry** a client-side deadline and `accessibilityDeadline`, and the per-platform idle-wait value **will be** recorded in the run report (rule 4).

## Notes

- **Author:** agent-drafted on 2026-11-14 following the de-biased driver-matrix re-analysis; owner review pending (see Status). Revision this date applies the three-ADR adversarial review.
- **Gate:** Proposed; acceptance follows ADR 0018 gate 2 and the Appium arm of E4 plus E3.
- **Cross-references:** [ADR 0018](0018-gate-the-proposed-reset-on-a-measured-spike.md) (spike charter, condition 2, condition 10, the Appium arm of E4), [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md) (the local vision stack this driver feeds), [ADR 0016](0016-execute-the-committed-testcaseir-with-a-version-pinned-interpreter-delete-the-code-generation-stage.md) and [ADR 0017](0017-keep-the-modular-monolith-for-o7-record-the-execution-backend-flip-trigger.md) (the same seam decided for the Java design; both Proposed).
- **Evidence:** driver facts, version lines and local measurements from the [three-ADR adversarial review](../../../../research/mobile-test-automation-adr-0018-0019-0020-review.md) §2, §6.2 and register entries 26, 35, 68, 73, 82, 86, 87, 91, 92, 101–105 (fetched/measured 2026-11-14).
- **Collected owner decisions (placeholders):** (1) what the 2026-11-14 owner direction covered / owner-directed vs agent-drafted; (2) the Appium/driver/WebDriverAgent/client version pins for the spike (ADR 0018 register entry 11); (3) whether the Appium arm of E4 is mandatory (ADR 0018 — mandatory if Q1 is yes or unanswered); (4) whether physical devices are in scope now and who owns the signing material; (5) who approves the Node toolchain (register entry 68); (6) the Espresso probe's experiment id, owner, time box and pass bar.
