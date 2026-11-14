---
type: architecture
title: ADR 0020 — Use Appium 3 (XCUITest + UiAutomator2) behind a narrow DeviceDriver port
description: 'Owner-directed (2026-11-14) Proposed record selecting Appium 3 (XCUITest on iOS, UiAutomator2 on Android) behind a 6-method Python DeviceDriver port after adversarial re-analysis against direct WDA/openatx, native Swift/Kotlin dual-runners, and grey-box Espresso. Mandates four rules for SwiftUI XML stalls and pixel-settle screenshot speed, plus measured flip triggers from E3/E4. Builds nothing until ADR 0018 gate 2.'
tags: [architecture, mobile-test-automation, adr, arch-decide, appium, xcuitest, uiautomator2, driver-seam]
---

# ADR 0020. Use Appium 3 (XCUITest + UiAutomator2) behind a narrow DeviceDriver port

## Status

**Proposed — 2026-11-14. Owner-directed, not yet accepted. Builds nothing.**

- Records the owner's 2026-11-14 driver-layer decision for the custom Python
  hybrid (`locator + vision`) runner assessed under
  [ADR 0018](0018-gate-the-proposed-reset-on-a-measured-spike.md) and paired
  with [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md).
- Takes effect only if ADR 0018 gate 2 chooses shape B (or shape B plus pixel
  locators) after `E4` measures replay stability and step latency on the
  banking binaries. Until then this is a recorded design constraint, not a
  build instruction.
- Supersedes nothing. If ADR 0018 chooses shape A, C, or E, or is rejected or
  lapses, this ADR is marked not pursued alongside it.

## Context

A custom hybrid (`locator + local vision`) runner must drive black-box mobile
binaries with zero application source code — `.app` on iOS Simulator, `.ipa` on
physical iPhone, and `.apk` on Android Emulator and physical Android devices —
while feeding one host-side Python vision/settle process ([ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md))
and preserving a path to a standard W3C device hub (Perfecto) for structural
steps (ADR 0018 condition 2).

Appium 3 is not a competing UI engine: it is a W3C WebDriver session and
lifecycle layer over Apple's `XCUITest` (via `WebDriverAgent`) and Google's
`UiAutomator2` (via `appium-uiautomator2-server`). It unifies transport and
session setup, not mobile UI semantics — native selectors (`ios_predicate` vs
`android_uiautomator`), OS extensions (`mobile:*`), and even idle-timeout units
remain platform-specific.

An adversarial re-analysis removed double-counted maintenance rows and
corrected a false premise that host-side Python vision would have to be
rewritten in Swift and Kotlin under native runners (a native runner can talk to
host Python over localhost RPC). Four real options remain:

- **A. Appium 3 combined (`XCUITest` + `UiAutomator2`)** behind a narrow Python
  `DeviceDriver` port.
- **B. Direct Python-to-agent (`WebDriverAgent` HTTP + `openatx/uiautomator2`),**
  removing the Node.js Appium server.
- **C. Specialized native dual-runner (`Swift XCTest` + `Kotlin UiAutomator`),**
  exposing a minimal localhost RPC server to host Python.
- **D. Grey-box Appium (`XCUITest` + `appium-espresso-driver` Compose mode),**
  injecting an Espresso server signed with a shared keystore.

### De-biased trade-off matrix

Scale: `++` (`+2`) strong advantage, `+` (`+1`) advantage, `0` neutral,
`−` (`−1`) weakness, `−−` (`−2`) strong weakness. Maximum weighted score: `+48`.
Scores are `[estimate]` pending `E3` and `E4`.

| Orthogonal criterion (weight) | A. Appium 3 combined | B. Direct WDA + `openatx/u2` | C. Native Swift + Kotlin + RPC | D. Grey-box Appium + Espresso |
|---|---|---|---|---|
| **1. Black-box binary fit** — `.app`/`.ipa`/`.apk`, R8/release safe (5) | `++` out-of-process black-box on both OSes | `++` same OS black-box mechanisms | `++` `XCUIApplication(bundleId:)` + `UiAutomator` need no source | `−` requires shared keystore + unminified APK; server build breaks on Compose skew |
| **2. Tree reach on SwiftUI & Compose** (4) | `0` accessibility tree only; slow full `page_source` on SwiftUI | `0` identical `WDA` & `UiAutomator` trees | `+` fast in-daemon `XCUIElementQuery` on iOS; same `UiAutomator` tree on Android | `++` reads unmerged Compose `Semantics` + off-screen nodes |
| **3. Hybrid vision + pixel-settle speed** (4) | `0` local WebDriver PNG ~150–350 ms; remote hub 1–4 s/step | `+` drops Node proxy; fast localhost/ADB frame pull | `++` in-process `XCUIScreen` / `UiAutomation` capture (~20–60 ms) | `+` Espresso syncs UI thread, but no network `IdlingResource` without app source |
| **4. Sim/Emu + physical iPhone + Perfecto hub** (4) | `++` local + W3C hubs; upstream owns iOS 18–27 `RemoteXPC` | `−` no Perfecto hub; `facebook-wda` lags `WDA` v16 | `+` cloud runs split compiled test-runner upload from host Python vision | `0` Gradle rebuild + keystore signing fragile on locked-down enterprise hubs |
| **5. Live authoring ergonomics** — coding agent / MCP probe loop (3) | `++` stateful session; `appium-mcp` compatible | `+` live Python REPL, two divergent client APIs | `−` batch `xcodebuild`/`gradlew` unless custom HTTP servers are built | `0` 20–60 s Gradle server rebuild + `espresso`/`compose` subdriver switch |
| **6. 24-month OS & toolchain upkeep** (4) | `+` Node + Java + Xcode host tax, upstream absorbs OS churn | `−` `WebDriverAgent` shipped 7 major breaking versions in 2025–2026 | `−−` custom HTTP servers inside `XCTest` & `UiAutomator` re-invent WDA + u2-server | `−` breaks whenever the app bumps Kotlin, Compose, or AGP |
| **Weighted total** | **`+28`** | **`+9`** | **`+15`** | **`+3`** |

## Decision

**We will use Appium 3 (`XCUITest` on iOS and `UiAutomator2` on Android) behind
a narrow 6-method Python `DeviceDriver` port, governed by four mandatory
replay and screenshot rules.**

### Why

- **Technical justification:**
  - Interactive authoring probes and mid-flow host-side vision (`RapidOCR` /
    `OpenCV`) require a stateful command server running on the simulator or
    device. Option C only works if we write and maintain custom HTTP servers
    inside Swift `XCTest` and Kotlin `UiAutomator` — re-inventing
    `WebDriverAgent` and `appium-uiautomator2-server` in-house.
  - Option B saves ~50 ms per local command by dropping Node.js, but forfeits
    standard W3C cloud-hub execution and forces us to own Apple's `devicectl`
    and `RemoteXPC` signing churn directly (`appium/WebDriverAgent` moved from
    `v9` to `v16` across seven major breaking releases in 2025–2026, while
    `openatx/facebook-wda` was last benchmarked on `v7.1`).
  - Without application source code (`IdlingResource` registration) and with
    minified/release-signed `.apk` builds, native Android tests cannot use
    Espresso's network synchronization and read the exact same `UiAutomator`
    accessibility tree Appium already exposes.
- **Business justification:**
  - *Maintenance cost and time to market:* Upstream Appium absorbs annual Xcode,
    iOS `RemoteXPC`, and Android API level breaks once, avoiding two bespoke
    per-OS runner codebases.
  - *Strategic positioning (portability and reversibility):* Standard W3C
    WebDriver preserves Perfecto real-device reachability for structural steps
    (ADR 0018 condition 2), while isolating Appium behind a 6-method port keeps
    per-platform replacement cheap if `E3` or `E4` hits a platform bottleneck.

### Four mandatory engineering rules

1. **Narrow `DeviceDriver` port (Dependency Inversion):** Replay, settle, and
   vision modules call only a 6-method Python protocol (`find`, `rect`,
   `screenshot_roi`, `tap`, `type`, `page_source`), never `Appium-Python-Client`
   classes directly. Adapter code normalizes OS quirks internally (including
   `waitForIdleTimeout` in **seconds** on `XCUITest` vs **milliseconds** on
   `UiAutomator2`).
2. **No `page_source` during replay:** Full XML serialization on 50+ node
   SwiftUI screens can stall 3–8+ seconds inside `WebDriverAgent`.
   `page_source` is restricted to authoring (with `snapshotMaxDepth` capped and
   expensive `visible` attributes excluded when needed); replay issues direct
   `IOS_PREDICATE`, `IOS_CLASS_CHAIN`, or `ANDROID_UIAUTOMATOR` queries.
3. **Bypass WebDriver PNG base64 for local pixel-settle:** On local Simulators
   and Emulators, settle frames come from `xcrun simctl io screenshot`,
   `adb exec-out screencap`, or WDA MJPEG configured with
   `mjpegServerScreenshotQuality >= 85` (never the default `25`, whose JPEG
   artifacts corrupt `<0.5%` pixel-diff checks and small OCR glyphs).
4. **Split local vs. remote-hub settle modes:** On a remote W3C hub (where
   screenshot round-trips add 1–4 s per step over WAN), multi-frame pixel-diff
   polling is disabled; replay runs structural-anchor + `rect` stability only,
   matching ADR 0018 condition 2 (pixel steps are simulator-only).

### Recorded flip triggers

- **iOS flip trigger:** If `E4` shows `WebDriverAgent` proxy or snapshot stalls
  causing >3% runner failures or >2 s median per-step overhead on SwiftUI
  screens with Rule 2 active, pilot a direct Swift `XCTest` localhost adapter
  behind the iOS side of `DeviceDriver` only. Android remains on Appium.
- **Android Compose flip trigger:** If `E3` finds `UiAutomator2` blind on >15%
  of touched Jetpack Compose controls *and* QA `.apk` builds are unminified and
  signable with a shared keystore, test `appium-espresso-driver` (`driver:
  "compose"`) behind `DeviceDriver` before adding pixel locators for those
  controls.

## Consequences

- **Positive:** One W3C client drives local Simulators/Emulators and enterprise
  device hubs; upstream absorbs OS-level driver churn; live authoring agents
  and MCP servers attach directly; per-OS escape hatches stay localized behind
  `DeviceDriver`.
- **Negative (accepted trade-offs):** Host machines carry Node.js + Java +
  Xcode/Android SDK prerequisites; iOS and Android selectors and `mobile:*`
  commands remain distinct per platform inside the test bundle; local command
  latency is ~30–80 ms slower per step than in-process native runners.
- **What losing options would have given:** Option B removes the Node.js server
  process for local-only setups; Option C delivers ~20–60 ms in-process queries
  and native `XCTest` expectations without WDA; Option D exposes unmerged
  Compose semantics when grey-box signing is permitted.

## Compliance

- **Import boundary (`import-linter` / AST test):** Only the `driver_appium`
  adapter module may import `appium.*`; replay, settle, and vision modules fail
  CI if they import Appium client types directly (Rule 1).
- **Replay static check:** Calls to `page_source` on the replay execution path
  fail CI (Rule 2).
- **Session capability check:** Normalizes `waitForIdleTimeout` units per OS
  and rejects WDA MJPEG quality `< 85` whenever stream-backed settle or OCR is
  enabled (Rule 3).
- **Hub execution check:** Remote-hub runs reject steps marked simulator-only
  and disable multi-frame WAN screenshot polling (Rule 4).

## Notes

- **Author:** owner direction 2026-11-14 following adversarial driver-matrix
  re-analysis; recorded by coding agent (`arch-decide`).
- **Gate:** Proposed; acceptance follows ADR 0018 gate 2 and `E3`/`E4`
  measurements.
- **Cross-references:** [ADR 0018](0018-gate-the-proposed-reset-on-a-measured-spike.md)
  (spike charter, condition 2), [ADR 0019](0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md)
  (deterministic local vision stack).
