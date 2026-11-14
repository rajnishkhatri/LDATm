---
type: analysis
title: WordPress Mobile Setup and Open-Source Native Subject Landscape for LDATm (2026-11-14)
description: >-
  Primary-source technical audit and local setup blueprint for WordPress-iOS and
  WordPress-Android against a macOS localhost WordPress backend, paired with a
  14-ecosystem GitHub evaluation of open-source native mobile apps offering debug
  binaries, modern SwiftUI/Compose UI trees, deterministic local backends, and
  human manual QA test scripts for LDATm pipeline benchmarking.
tags: [mobile-test-automation, research, test-data, wordpress-mobile, oss-benchmarks, appium]
date: 2026-11-14
status: research — working subject is WordPress Mobile plus localhost (2026-11-14); other ecosystems held
---

# WordPress Mobile Setup and Open-Source Native Subject Landscape for LDATm

> **Scope and governance.** This study documents (1) the primary-source architecture and host setup for **WordPress for iOS** and **WordPress for Android** running against a self-hosted WordPress stack on macOS `localhost`, and (2) an empirical GitHub evaluation of **14 open-source mobile ecosystems** as test-data subjects for LDATm.
>
> **Working subject (owner, 2026-11-14).** The pipeline test subject is **WordPress for iOS and WordPress for Android**, driven against the self-hosted WordPress site on this Mac at `http://localhost:8888`. The other ecosystems in section 3 stay on file as alternatives. They are not provisioned and they are not part of the current subject set.
>
> **Status of record honoured.** Per `AGENTS.md` and [ADR 0018](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md) (Proposed), the signed-off spine specification (`docs/sdd/specs/mobile-test-automation-spine.spec.md`), ADRs 0001–0010 and 0012–0015 (Accepted), ADRs 0011, 0016, 0017, 0019, and 0020 (Proposed), and the on-hold draft (`docs/sdd/specs/o7-python-vision-pipeline.spec.md`) retain their recorded standing. This selection is a test-subject pin, not an ADR and not a spike start. No ADR 0018 experiment (`E1`–`E8`) has been started, and no application screenshot, UI tree, or runtime log has been sent to any model. All external checkouts, binaries, Docker volumes, and generated synthetic local `.env` files live outside this repository in `/Users/rajnishkhatri/Documents/LDATm-subjects/` with no Git remote (`ADR 0018` compliance rule `G3`).

---

## 1. Architectural Problem Statement & Quality-Attribute Lens

Viewed through **Hexagonal Architecture** (Alistair Cockburn) and the **Dependency Inversion Principle** (Robert C. Martin, *Clean Architecture*), LDATm's execution plane must depend strictly on **narrow binary and protocol contracts**—an `arm64` iOS Simulator `.app` bundle (`LC_BUILD_VERSION` platform `IOSSIMULATOR`), an Android `.apk` executable, a W3C WebDriver/Appium device port, and natural-language manual test prose—never on subject-application source code.

Evaluating open-source mobile applications as pipeline test data is a multi-objective quality-attribute optimization problem (Mark Richards & Neal Ford, *Fundamentals of Software Architecture*; Jez Humble & David Farley, *Continuous Delivery*):

1. **UI-Semantics Realism (Structural Coupling vs. Blind Spots):** Does the subject exercise genuine native accessibility hierarchies—specifically **SwiftUI** `.accessibilityElement(children: .combine)` and **Jetpack Compose** `semantics(mergeDescendants = true)` alongside legacy `UIKit` / Android XML `View` trees, `WKWebView` / `WebView` editors, system alerts, and soft-keyboard occlusion?
2. **Black-Box Binary Accessibility (Build & Provisioning Friction):** Does the project publish ready-to-install debug/simulator binaries on GitHub Releases, or can a clean debug binary be compiled locally with **zero proprietary signing keys or OAuth secrets**?
3. **Manual QA Prose Authenticity (Intake Fidelity / Spine Clause `M19`):** Does the ecosystem publish **real human-authored manual test cases** (with natural ambiguity, preconditions, tabular steps, negative flows, and expected outcomes) rather than only synthetic code assertions?
4. **State-Reset & Fault-Injection Determinism (Testability & Reproducibility):** Can the backend run entirely on macOS `localhost` (or embedded HTTP stubs) with sub-second database snapshot resets across $20\times$ replay runs and controlled backend defect seeding (e.g., mutated totals, HTTP `500`, disabled capabilities)?

**Key empirical finding:** Across 14 audited GitHub ecosystems, **no single repository maximizes all four axes simultaneously**. Projects with turnkey prebuilt iOS Simulator `.app` bundles (`saucelabs/my-demo-app-ios`) use legacy UIKit/Java XML Views; projects with 100% pure SwiftUI and Jetpack Compose (`bitwarden`, `element-x`) keep manual QA trackers outside public CSV/Markdown exports; and the largest public manual mobile QA repository on GitHub (`owncloud/QA`, 642 Markdown files) targets classic UIKit/View apps. Those gaps are why section 3 keeps a held list. The working subject is WordPress Mobile alone: content, a WebView block editor, REST and XML-RPC sync, and the Markdown test corpus already checked out beside the localhost site.

---

## 2. WordPress Mobile (`WordPress-iOS` & `WordPress-Android`) Technical Audit

Primary-source inspection was performed on `2026-11-14` against:
- [`wordpress-mobile/WordPress-iOS`](https://github.com/wordpress-mobile/WordPress-iOS) (`trunk` @ `1232ef5ed1`, latest release [`27.4`](https://github.com/wordpress-mobile/WordPress-iOS/releases/tag/27.4), and Xcode-16-era tags `25.4.2`–`26.2`)
- [`wordpress-mobile/WordPress-Android`](https://github.com/wordpress-mobile/WordPress-Android) (`trunk` @ `f852a92492`, latest release [`27.7`](https://github.com/wordpress-mobile/WordPress-Android/releases/tag/27.7))
- [`wordpress-mobile/test-cases`](https://github.com/wordpress-mobile/test-cases) and [`wordpress-mobile/GutenbergKit`](https://github.com/wordpress-mobile/GutenbergKit)

### 2.1 Host Toolchain & Version-Pinning Matrix

The target MacBook Pro (`arm64`, macOS Sonoma `14.6`) runs **Xcode `16.0` (`16A242d`, `iPhoneSimulator18.0.sdk`)** with `27–28 GiB` initially free disk space. Primary-source inspection uncovered three critical version skew hazards that break naive `trunk` builds if unaddressed:

| Subsystem | Stale / Naive Assumption | Verified Primary-Source Reality | Required Pin / Mitigation on This Mac |
|---|---|---|---|
| **`WordPress-iOS` Xcode Version** | `trunk` `.xcode-version` (`27.2`) looks like a WordPress app version | Following Apple's post-WWDC25 calendar-year numbering (`Xcode 16.3` $\to$ `Xcode 26.0` $\to$ `Xcode 27.2`), `trunk` requires **Xcode 27.2** (`PR #26344`). Furthermore, tags `25.7+` link Apple's `ImagePlayground.framework` introduced in **Xcode 16.2 (`iOS 18.2 SDK`)**, failing on Xcode `16.0` (`iOS 18.0 SDK`) with `error: no such module 'ImagePlayground'`. | Pin tag **[`25.4.2`](https://github.com/wordpress-mobile/WordPress-iOS/tree/25.4.2)** (`.xcode-version = 16.0-v7`, exact 1:1 CI match for Xcode `16.0` + `iOS 18.0` Simulator), or upgrade host Xcode to `16.2+` for pure-SwiftPM tags `25.8`–`26.2`. |
| **`WordPress-Android` Gradle JVM** | `README.md` recommends setting `JAVA_HOME` to **JDK 11** | `gradle-wrapper.properties` pins **Gradle `9.5.0`** with **AGP `9.3.1`** and `.java-version = 21.0` (`java = '11'` in `libs.versions.toml` is only the bytecode target). Gradle `9.5.0` aborts immediately on JDK 11, while `:libs:fluxc` uses `legacy-kapt` (`wellsql-processor`), which is brittle on JDK 24. | Provision isolated **Amazon Corretto `21.0.13`** (`LDATm-subjects/toolchains/jdk-21`), matching `settings.gradle`'s `assertJava21Amazon()` version expectation without altering system Homebrew formulas. |
| **Android SDK & Remote Cache** | Requires full Android Studio GUI + Automattic `a8c-secrets` | `WordPress/build.gradle` automatically falls back to `defaults.properties` and `WordPress/google-services.json-example` for `wordpressDebug` (`org.wordpress.android.prealpha`, `minifyEnabled false`). `compileSdkVersion = 37` requires package ID `platforms;android-37.0`. | Provision isolated command-line SDK (`platforms;android-37.0`, `build-tools;37.0.0`, `platform-tools`) and set `use_remote_build_cache_locally=false` in `developer.properties`. |

### 2.2 `localhost` Self-Hosted WordPress Connectivity & Login Protocol Evolution

A decisive architectural boundary in WordPress Mobile is how **"Enter your existing site address"** authenticates against a non-TLS `http://localhost:8888` server:

1. **Cleartext Transport Policy (`ATS` & Android Network Security):**
   - **iOS:** `WordPress/Info.plist` (on `25.4.2`, `26.2`, and `trunk`) sets `NSAppTransportSecurity` $\to$ `NSAllowsArbitraryLoads = true`. iOS Simulator shares the macOS loopback interface and connects directly to `http://localhost:8888`.
   - **Android:** `WordPress/src/main/res/xml/network_security_config.xml` sets `<base-config cleartextTrafficPermitted="true">`. Both `wordpressDebug` (`org.wordpress.android.prealpha`) and release APKs (`org.wordpress.android`) permit cleartext HTTP.
2. **WordPress Application Passwords vs. Legacy XML-RPC:**
   - **`WordPress-Android` (`27.7` / `trunk`) and `WordPress-iOS` (`25.8+` / `trunk`):** Replaced the native username/password form with `wordpress-rs` (`WpLoginClient`) **WP REST API Auto-Discovery (`/wp-json/`) + WordPress Application Passwords** (`wp-admin/authorize-application.php` via Chrome Custom Tabs on Android and `ASWebAuthenticationSession` on iOS), followed by `xmlrpc.php` site sync.
   - **`WordPress-iOS` (`25.4.2`):** Uses `WordPressAuthenticator`'s native `LoginSiteAddressViewController` $\to$ `LoginSelfHostedViewController`, authenticating directly with `wp-admin` username/password against `http://localhost:8888/xmlrpc.php` with no browser sheet.
   - **Mandatory Server Precondition (`WP_ENVIRONMENT_TYPE=local`):** WordPress Core's `wp_is_application_passwords_available()` **disables Application Passwords over plain HTTP** when `WP_ENVIRONMENT_TYPE` defaults to `'production'`. Without `define( 'WP_ENVIRONMENT_TYPE', 'local' );` in `wp-config.php`, `/wp-json/` omits `authentication.application-passwords`, causing Android `27.7` login to halt with `application_password_not_supported_error`.
3. **Cross-Platform Loopback Unification (`adb reverse`):**
   - WordPress embeds `WP_SITEURL` (`http://localhost:8888`) into `/wp-json/` discovery links and `authorize-application.php` redirects. If an Android Emulator connects via `http://10.0.2.2:8888`, WordPress responds with `http://localhost:8888/...` URLs that fail inside the emulator's own loopback.
   - Running **`adb reverse tcp:8888 tcp:8888`** maps emulator `localhost:8888` directly to macOS `localhost:8888`, allowing **both iOS Simulator and Android Emulator to consume the exact same `http://localhost:8888` site URL**.

### 2.3 WordPress Test-Script Corpora Extracted Locally

Three complementary WordPress test-script sources were provisioned into `/Users/rajnishkhatri/Documents/LDATm-subjects/corpora/` (with Git remotes stripped):

1. **`WordPress-iOS/Tests/AgentTests/` (`trunk`, `11` human-readable Markdown E2E specs + `app-instructions.md`):**
   - In March–May 2026 (`PR #25354`, `PR #25399`, `PR #25444`), Automattic replaced its legacy `XCUITest` suite on `trunk` with structured Markdown E2E specifications designed around four phases: **REST API Setup $\to$ Mobile UI Execution $\to$ Read-Only `GET` Verification $\to$ `DELETE` Cleanup**.
   - Covers `text-post-publish`, `post-with-category-and-tag`, `create-scheduled-post`, `create-blank-page`, `featured-image-add-remove`, `gallery-block`, `undo-redo-in-editor`, `image-optimization-enabled-by-default`, `users-screen-loads`, `view-site-from-my-site`, and `custom-post-preserve-publish-statuses` (plus `33` classic `XCUITest` methods and `53` `ScreenObject` classes preserved in `WordPress-iOS` `25.4.2` / `26.2`).
2. **`wordpress-mobile/test-cases` (`142` `TC###` manual test cases across `31` Markdown files + `78` reference images/GIFs):**
   - Organized into `basic-test-suite.md` (`15` core checks) and five Gutenberg/Jetpack functionality suites covering paragraph/heading split-merge, block inserter, drag-and-drop, media uploads (success, cancel, offline retry, mid-upload reopen), Cover, Buttons, Group nesting, Shortcode, Embeds, and Editor Theme colors.
3. **`WordPress-Android` E2E & Manual Dependency Smoke Playbook:**
   - `WordPress/src/androidTest/java/org/wordpress/android/e2e/` (`4` E2E test classes, `17` Page Objects) plus `docs/test_instructions_per_dependency_update.md` (`15+` step-by-step human smoke scripts covering image cropping, offline `UploadWorker` post recovery, Blogging Reminders, Notification Settings, WebViews, and QR auth).

---

## 3. External GitHub Research: 14 Open-Source Mobile Ecosystems Evaluated

All repository structures, star counts, SwiftUI/`@Composable` file counts, GitHub Release binary assets, CI workflows, and QA test-case repositories below were verified directly via `gh api`, GitHub Code/Issue Search, and HTTP header checks on `2026-11-14`.

### 3.1 Held alternatives (not the current subject)

The owner selected WordPress Mobile plus localhost on 2026-11-14. The four ecosystems below were the strongest complements if a later gap (prebuilt Simulator `.app`, order arithmetic, a larger manual-prose corpus, or a near-pure SwiftUI and Compose tree) needs a second subject. They are not checked out and they are not wired to the pipeline.

1. **Slot 1 — Turnkey Day-0 Binary & Gesture Baseline: Sauce Labs My Demo App**
   - **Repositories:** [`saucelabs/my-demo-app-ios`](https://github.com/saucelabs/my-demo-app-ios) (Swift UIKit) + [`saucelabs/my-demo-app-android`](https://github.com/saucelabs/my-demo-app-android) (Java XML Views). *(Older React Native repos `sample-app-mobile` and `my-demo-app-rn` were archived in May 2024.)*
   - **Why selected:** The **only** active OSS pair publishing **both** a prebuilt iOS Simulator `.app` (`SauceLabs-Demo-App.Simulator.XCUITest.zip`, `7.1 MB`) and Android `.apk` (`mda-2.3.0-27.apk`, `17.4 MB`) directly on [Release `2.3.0`](https://github.com/saucelabs/my-demo-app-ios/releases/tag/2.3.0). Runs 100% offline with fresh-install cart resets, `WKWebView`/`WebView`, touch signature canvas (`YPDrawSignatureView`), FaceID/biometrics, QR permission prompts, and built-in error/crash screens.
   - **Trade-off:** Zero SwiftUI (`0` files) and zero Jetpack Compose (`0` files); must not be used to estimate modern declarative UI-tree blind spots.

2. **Slot 2 — Monetary/Order Domain + Heavy SwiftUI & Compose + Dual Stub/Docker Backend: WooCommerce Mobile**
   - **Repositories:** [`woocommerce/woocommerce-ios`](https://github.com/woocommerce/woocommerce-ios) + [`woocommerce/woocommerce-android`](https://github.com/woocommerce/woocommerce-android).
   - **Why selected:** Heavy modern declarative UI—**`1,102` SwiftUI files** (`116` `.accessibilityElement` usages, including `.combine` order/stats rows) on iOS and **`506` `@Composable` files** on Android. Publishes universal Android APKs (`WooCommerce-26.1-rc-1-universal.apk`, `145.5 MB`) and shares the **exact same `localhost:8888` WordPress Docker container** (by adding the `woocommerce` plugin + `wc-smooth-generator`), **plus** includes `194` offline WireMock JSON stubs (`90` iOS, `104` Android) and `73` Maestro YAML smoke flows (`36` iOS, `37` Android). Exercises currency formatting, tax/subtotal arithmetic (`NUMERIC_COMPARE`), order status transitions, and refunds closely analogous to retail banking flows.
   - **Trade-off:** iOS GitHub Releases ship device `.xcarchive.zip` archives; Simulator `.app` requires local `xcodebuild`.

3. **Slot 3 — Authentic Human Manual QA Prose + Paired Appium/Gherkin Ground Truth: ownCloud Mobile**
   - **Repositories:** [`owncloud/ios-app`](https://github.com/owncloud/ios-app) + [`owncloud/android`](https://github.com/owncloud/android) + [`owncloud/QA`](https://github.com/owncloud/QA) + [`owncloud/ios-scenario-testing`](https://github.com/owncloud/ios-scenario-testing) + [`owncloud/android-scenario-testing`](https://github.com/owncloud/android-scenario-testing).
   - **Why selected:** **`owncloud/QA/Mobile/` contains `642` Markdown manual test-plan and release-execution files**—the richest public manual mobile QA corpus found on GitHub—written in real QA tabular prose (`Test Case | Steps | Expected Result | Result | Related Comment`) complete with preconditions, orientation checks, negative cases, human typos/shorthand, and `[AUTO]` cross-links to **`187` Cucumber `.feature` scenarios** (`77` iOS, `110` Android) backed by Appium step definitions. Pairs with a single-container `localhost:9200` backend (`owncloud/ocis`) for millisecond WebDAV/Graph state resets and HTTP `403`/`500`/`507` quota fault injection.
   - **Trade-off:** Classic UIKit (`0` SwiftUI) and Kotlin XML Views (`0` Compose).

4. **Slot 4 — Banking-Adjacent Security UX + ~99% Pure SwiftUI & Jetpack Compose: Bitwarden Native (+ Vaultwarden)**
   - **Repositories:** [`bitwarden/ios`](https://github.com/bitwarden/ios) + [`bitwarden/android`](https://github.com/bitwarden/android) + [`dani-garcia/vaultwarden`](https://github.com/dani-garcia/vaultwarden). *(Replaced the archived Xamarin `bitwarden/mobile` repo.)*
   - **Why selected:** Near-pure modern declarative native UI (**`452` SwiftUI files / `0` Obj-C** on iOS; **`375` `@Composable` files / `1` XML layout / `0` Java** on Android) implementing banking-grade UX controls: masked password fields with reveal toggles, PIN and biometric unlock, 30-second TOTP countdown rings, copy/paste clipboard expiry, autofill sheets, and destructive confirmation modals. `bitwarden/android` publishes `com.x8bit.bitwarden-fdroid.apk` (`88.9 MB`, zero Play Services dependencies), `bitwarden/ios` builds cleanly for Simulator with zero secrets (`Scripts/update_test_local_config.sh`), and both expose a built-in **"Self-hosted"** server URL selector on the login screen that connects to a lightweight `vaultwarden/server` SQLite container (`<100 ms` file-swap state reset).
   - **Supplement for pure prose checklists:** Pair with **[`thunderbird/thunderbird-android`](https://github.com/thunderbird/thunderbird-android)** (`542` `@Composable` files, prebuilt `thunderbird-26.0b3.apk`, **`127`-item manual release checklist** in `docs/release/testing-checklist.md`, + `greenmail/standalone` local IMAP/SMTP) or **[`element-hq/element-x-ios`](https://github.com/element-hq/element-x-ios) / [`element-x-android`](https://github.com/element-hq/element-x-android)** (`653` SwiftUI / `926` `@Composable` files, `0` Storyboards, `0` XML layouts).

### 3.2 Complete 14-Ecosystem Comparison Summary

- **Tier 1 (WordPress is active; the other three are held):**
  1. **WordPress + WooCommerce Mobile** (`wordpress-mobile/*`, `woocommerce/*`) — Hybrid UIKit/SwiftUI (`1,102` WC + `518` WP SwiftUI files) & Views/Compose (`506` WC + `322` WP `@Composable` files); prebuilt Android `.apk`s; `142` `TC###` manual cases + `11` iOS AgentTests `.md` specs + `73` Maestro flows; `localhost:8888` Docker + `416` combined WireMock stubs.
  2. **ownCloud Mobile + QA** (`owncloud/*`) — Classic UIKit + Kotlin XML Views; prebuilt `owncloud_4.8.4-original-release.apk` (`13.8 MB`) + zero-secret Simulator `xcodebuild`; **`642` manual QA `.md` files + `187` Gherkin scenarios**; `owncloud/ocis` Docker.
  3. **Bitwarden Native** (`bitwarden/ios`, `bitwarden/android`) — ~99% pure SwiftUI (`452` files) + Jetpack Compose (`375` files); prebuilt F-Droid `.apk` (`88.9 MB`) + zero-secret Simulator `xcodebuild`; `vaultwarden` SQLite Docker.
  4. **Sauce Labs My Demo App** (`saucelabs/my-demo-app-ios`, `my-demo-app-android`) — Prebuilt Simulator `.app.zip` (`7.1 MB`) **and** `.apk` (`17.4 MB`) on Releases; 100% offline local state; legacy UIKit/Java Views.
- **Tier 2 (Specialized Stress Subjects & QA Corpora):**
  5. **Thunderbird Mobile** (`thunderbird/thunderbird-android`, `thunderbird-ios`) — `542` Android `@Composable` files + `50` greenfield iOS SwiftUI files; prebuilt `thunderbird-26.0b3.apk` (`34.4 MB`); **`127`-item manual release checklist**; GreenMail local IMAP/SMTP Docker.
  6. **Element X** (`element-hq/element-x-ios`, `element-x-android`) — **100% pure SwiftUI (`653` files, `0` XIB/SB) + 100% pure Compose (`926` files, `0` XML)**; prebuilt `arm64-v8a` & `x86_64` APKs; local Matrix Synapse Docker; light on manual QA prose.
  7. **Brave Browser Mobile** (`brave/brave-core`, `brave/brave-browser`) — `392` iOS SwiftUI files + prebuilt `Bravearm64Universal.apk` (`203.4 MB`); **`3,142` public `"Manual test run"` GitHub Issues** (10–15 KB checklists per OS); heavy `100 GB+` Chromium iOS source build makes it ideal for **QA prose mining + Android APK** rather than local iOS compilation.
  8. **Nextcloud Mobile** (`nextcloud/ios`, `nextcloud/android`) — `165` iOS SwiftUI files + `16` Android `@Composable` files; prebuilt `103.4 MB` `.apk`; `nextcloud:latest` Docker (`~23` native manual items in `#14974`, extensible via WebDAV-compatible `owncloud/QA` suites).
  9. **Mozilla Firefox Mobile** (`mozilla-mobile/firefox-ios`, `mozilla-firefox/firefox` `fenix`) — `185` SwiftUI + `425` `@Composable` files and nightly Fenix APKs, **but** primary-source HTTP verification confirmed `mozilla.testrail.io` returns **`HTTP 302` to SSO login** (private TestRail), and `firefox-android` / `focus-ios` are archived.
  10. **Wikimedia Wikipedia** (`wikimedia/wikipedia-ios`, `apps-android-wikipedia`) — `273` SwiftUI + `127` `@Composable` files and rolling alpha `.apk` (`106.6 MB`), `9` MediaWiki regression pages, but multi-service production backend favors HTTP proxy stubbing over 1-container `localhost`.
- **Tier 3 & Disqualified Candidates (Verified Architectural Mismatches):**
  11. **DuckDuckGo (`apple-browsers`, `Android`) & Kickstarter (`ios-oss`, `android-oss`)** — Modern SwiftUI/Compose slices, but Kickstarter's backend is proprietary/closed-source (`MockService` only) and neither ships public manual QA suites (`duckduckgo/iOS` archived Feb 2025).
  12. **OpenMF / Mifos Banking (`mifos-mobile`, `mobile-wallet`, `android-client`)** — **Critical Stack Finding:** All three migrated to **Compose Multiplatform (`cmp-*`)**. While Android compiles to native `androidx.compose.ui` (useful with `apache/fineract` Docker), **`cmp-ios` has only `2`–`7` Swift bootstrap files and renders its entire iOS UI inside a Skia/Metal canvas (`ComposeUIViewController`)**, making it non-representative of UIKit/SwiftUI accessibility trees (useful only as an intentional canvas blind-spot stress test).
  13. **Oppia Android (`oppia/oppia-android`)** — Android-only (`0` iOS), XML DataBinding (`15` Compose files), no release APKs, heavy Bazel build.
  14. **OWASP Legacy Testbeds (`DVIA-v2`, `Android-InsecureBankv2`, `owasp-mastg`) & React Native Apps (`mattermost-mobile`, `Rocket.Chat.ReactNative`)** — **Disqualified as primary native subjects:** `DVIA-v2/Podfile` explicitly sets `EXCLUDED_ARCHS[sdk=iphonesimulator*] = "arm64"` (fails on Apple Silicon Simulator); `InsecureBankv2` is frozen at Android API `26`; `owasp-mastg` demos are single-screen PoCs; and Mattermost/Rocket.Chat render React Native Yoga/Fabric bridges rather than SwiftUI/Compose.

---

## 4. Provisioned External Subject Workspace (`/Users/rajnishkhatri/Documents/LDATm-subjects/`)

To honor `ADR 0018` rule `G3` and keep this repository pure design/documentation, all executable setup artifacts reside in `/Users/rajnishkhatri/Documents/LDATm-subjects/` (no Git remote):

```text
/Users/rajnishkhatri/Documents/LDATm-subjects/
├── binaries/
│   ├── ios/WordPress.app                         # Debug arm64 iphonesimulator bundle (tag 25.4.2, Xcode 16.0)
│   └── android/WordPress-wordpress-debug.apk     # Debug APK (wordpressDebug, org.wordpress.android.prealpha)
├── corpora/
│   ├── wordpress-ios-agent-tests/                # 11 Markdown E2E specs + simulator-sign-in.md
│   ├── wordpress-android-tests/                  # Android E2E suites, 17 Page Objects + 15+ manual smoke scripts
│   └── wordpress-mobile-test-cases/              # 142 TC### manual test cases + 78 reference screenshots/GIFs
├── toolchains/
│   ├── jdk-21/                                   # Isolated Amazon Corretto 21.0.13 (arm64 macOS)
│   └── android-sdk/                              # Isolated Android SDK (adb 37.0.1, platforms 36 & 37.0, build-tools)
├── wordpress-localhost/
│   ├── docker-compose.yml                        # MariaDB 11.4 + WordPress 6.7 (WP_ENVIRONMENT_TYPE=local on :8888)
│   ├── snapshots/baseline.sql                    # Deterministic SQL snapshot for ~1s replay state reset
│   └── scripts/
│       ├── up-and-seed.sh                        # Auto-generates synthetic .env, installs WP, verifies /wp-json/ & /xmlrpc.php
│       ├── reset-state.sh                        # Restores baseline.sql between replay runs
│       └── adb-reverse-localhost.sh              # Maps Android Emulator localhost:8888 -> MacBook localhost:8888
└── scripts/
    ├── setup-android-toolchain.sh                # Idempotent JDK 21 + Android SDK CLI installer
    ├── build-wordpress-ios-sim.sh                # Builds WordPress.app (iphonesimulator, arm64) & cleans DerivedData
    ├── build-wordpress-android-debug.sh          # Builds WordPress-wordpress-debug.apk & cleans build intermediates
    ├── create-android-avd.sh                     # Provisions arm64-v8a Pixel_8 API 35 AVD when emulator run is authorised
    └── fetch-oss-portfolio.sh                    # On-demand fetcher for Sauce Labs, ownCloud QA, WooCommerce, Bitwarden, Thunderbird
```

### Live Verification Summary of `localhost:8888` WordPress Stack

The self-hosted WordPress stack was booted and verified on `http://localhost:8888`:
- `GET http://localhost:8888/wp-json/` confirmed `authentication.application-passwords.endpoints.authorization = "http://localhost:8888/wp-admin/authorize-application.php"`.
- `GET http://localhost:8888/xmlrpc.php` confirmed `"XML-RPC server accepts POST requests only."`
- Two synthetic accounts (`ldatm_admin`, `ldatm_editor`) with runtime-generated random credentials (stored solely in gitless mode-`600` `.env`) and a baseline SQL snapshot (`snapshots/baseline.sql`) were verified.
