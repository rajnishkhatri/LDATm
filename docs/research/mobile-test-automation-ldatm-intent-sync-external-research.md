---
type: research
title: 'Intent-based screen sync for the Author agent: external research (R1 to R6)'
description: >-
  External-evidence pass behind the AA60 intent-sync spike. What gives mobile UI
  automation the most stability, reliability and repeatability, and how strong
  the evidence is: synchronization, interruptions, animation and timing, screen
  identity and intent, humans in the loop, and flakiness evidence. Every claim
  cited with its URL and graded; mechanisms ranked and fitted to LDATm (iOS,
  Appium 3 XCUITest, a non-adaptive model-free replay, an LLM only at authoring,
  three arms with no pinned model). Indicative; decides nothing.
tags: [research, mobile-test-automation, ldatm, author, synchronization, flakiness, human-in-the-loop]
---

# Intent-based screen sync for the Author agent — external research

> **What this is.** Step 1 of the handoff [`../sdd/plans/ldatm-author-intent-sync-spike.handoff.md`](../sdd/plans/ldatm-author-intent-sync-spike.handoff.md): the external evidence behind the owner's four proposed changes to the Author agent (wait for the next intended screen; judge screens by intent and ask with a proposal; conditional assist steps that also work at replay; a person reviews deviations). It answers the handoff's questions R1 to R6 and ranks the mechanisms. Step 2, the spike that applies this to LDATm, is [`mobile-test-automation-ldatm-intent-sync-spike.md`](mobile-test-automation-ldatm-intent-sync-spike.md).
>
> **Status.** Indicative. Nothing here is ADR 0018 gate-2 evidence. It decides nothing.
>
> **Method.** One coordinated research run on 2026-12-09: five parallel research tracks (synchronization with animation and timing; interruptions; screen identity and intent; humans in the loop; flakiness evidence), then one synthesis. Search queries were generic, with no project, company or user details. Each track was told what the repo already knew, so it was not redone:
> - from [`mobile-test-automation-authoring-intelligence-brainstorm.md`](mobile-test-automation-authoring-intelligence-brainstorm.md): runtime self-healing rejected for documented false heals; degraded-pass statuses; no iOS screen-identity false-merge rate; the text-free signature double bind;
> - from [`o7-agents-md-external-research.md`](o7-agents-md-external-research.md) §6: Maestro's wait constants, and Selenium's rule against mixing implicit and explicit waits;
> - from [`mobile-test-automation-adr-0018-0019-0020-review.md`](mobile-test-automation-adr-0018-0019-0020-review.md) rows 86 and 88: `waitForIdleTimeout` governs tap latency; `accessibilityDeadline`; what `simctl` can set.
>
> None of those facts was contradicted. The working notes and the full synthesis stay outside Git, in the session's notes folder.

## 1. Bottom line

The mechanisms with the strongest evidence are unclever:
- **wait on an explicit target-state condition with a fixed bound**, and fail at the bound;
- **decide "this is the intended screen" with author-chosen deterministic anchors**, not similarity scores or model verdicts;
- **normalize app state before a run**;
- **measure repeatability over many runs**;
- **never let a retry, a heal or an optional step turn a failure into a pass**.

The best numbers are peer-reviewed but mostly not mobile:
- Condition waits fully removed async-wait flakiness in 23 of 42 fixes; sleeps removed it in 0 of 20 (§3).
- In Chromium's CI, tests with a flaky history revealed more than a third of real regressions, so rerun-to-pass hides real bugs at a measurable rate (§8).

Models belong at authoring time:
- Of the runs the best published mobile trajectory judges call successful, about 4–14% are failures (derived, §6).
- Agents' own "done" claims were premature 10–49% of the time across GPT-4o-based frameworks (§6).
- Swapping a judge's backbone model moves its accuracy by 5.6–10.5 points. That matters directly when three unpinned agents must produce interchangeable scripts.

The evidence is thinnest exactly where LDATm sits (§10):
- almost no number was measured on iOS or XCUITest;
- **no study** measures whether conditional "if present" steps stabilize tests or hide defects;
- nobody has priced what disabling animations costs in fidelity;
- no study reports a false-accept rate for accessibility-anchor screen checks.

**The sharpest lesson.** A stabilizer and a masker are often the same mechanism with a different trigger. A step that waits for a spinner to clear is a condition wait, the best-supported flakiness fix. A step that dismisses an *unexpected* alert behaves like rerun-to-pass, the best-documented way to hide regressions. So for any proposed assist or conditional step, ask two things: does it fail at its bound, and does it leave a record every time it fires? If either answer is no, it masks.

## 2. How to read the evidence

- **Access date.** Every source was accessed on **2026-12-09**.
- **Grades:** primary docs, primary source code, peer-reviewed, preprint, industry report, vendor claim, blog, forum.
- **Platform flags** mark Android-only, web-only and iOS evidence.
- **"Unverified"** marks a figure seen only in a search summary or secondary source.
- **"Derived"** marks arithmetic on counts a paper reports.
- **"Fit" lines** are inferences for LDATm:
  - an LLM agent authors scripts on an iOS simulator through the Appium 3 XCUITest driver, reading the accessibility tree after each action;
  - a version-pinned, non-adaptive interpreter replays the committed script with no model;
  - app state carries over between runs (`no_reset`);
  - arms A, B and C run different agents with no pinned model.

## 3. R1 — Synchronization: condition waits removed races that sleeps only narrowed

**Two families answer different questions.**

**In-process idle sync** waits until the app reports nothing pending. It answers "is the app busy?", not "is this the intended screen?". Examples:
- XCTest's implicit quiescence;
- Espresso's main-looper sync and IdlingResources;
- Detox's DetoxSync;
- Flutter's `pumpAndSettle`.

They all break the same way: endless animations, repeating timers, polling or a busy main thread make them hang or time out.
- The Appium driver says an app that loops on its main thread is effectively not automatable without source changes, and that accessibility snapshots have no bounded XCTest timeout ([WDA slowness](https://github.com/appium/appium-xcuitest-driver/blob/master/docs/troubleshooting/wda-slowness.md), primary docs).
- Detox lists looping animations, hidden loaders, WebSockets and short polling as things that keep its sync busy ([Detox synchronization](https://wix.github.io/Detox/docs/troubleshooting/synchronization), primary docs).
- `pumpAndSettle` throws when an infinite animation outlasts its 10-minute default ([Flutter API](https://api.flutter.dev/flutter/flutter_test/WidgetTester/pumpAndSettle.html), primary docs).

**Condition polling** waits for a stated UI fact with a fixed timeout and poll interval. Examples:
- XCTest `waitForExistence`, `waitForNonExistence` and `wait(for:toEqual:)` ([Apple XCUIElement](https://developer.apple.com/documentation/xcuiautomation/xcuielement.md), primary docs);
- Selenium `WebDriverWait`;
- Appium's implicit wait;
- Maestro `extendedWaitUntil`, which fails at its timeout ([Maestro](https://docs.maestro.dev/api-reference/commands/extendedwaituntil), primary docs);
- Compose `waitUntil`.

The one primary source that compares the families is Android's. In bigger UI tests it recommends waiting until "a specific text or component is shown" rather than tracking every async operation, and it says sleeps slow tests without removing flakiness ([Android big test stability](https://developer.android.com/training/testing/instrumented-tests/stability), primary docs, Android, qualitative).

**Appium 3 XCUITest driver facts** (current release v13.9.1, 2026-12-09):
- The `waitForQuiescence` capability was **removed in v11.0.0 (2026-04-14)**. The driver now hardcodes quiescence on, so time bounds are the only controls ([CHANGELOG](https://github.com/appium/appium-xcuitest-driver/blob/master/CHANGELOG.md), primary docs; [wda/startup.ts](https://github.com/appium/appium-xcuitest-driver/blob/master/lib/commands/wda/startup.ts), primary source code).
- The bounds ([settings](https://appium.github.io/appium-xcuitest-driver/latest/reference/settings/), primary docs; [WDA FBTouchAction source](https://github.com/appium/appium-ios/blob/main/packages/webdriveragent/WebDriverAgentLib/Categories/XCUIApplication+FBTouchAction.m), primary source code):
  - `waitForIdleTimeout`, default 10 s, for element-level actions;
  - `animationCoolOffTimeout`, default 2 s, a separate settle after W3C actions and coordinate taps;
  - `accessibilityDeadline`, default 0 (off).
- WebDriverAgent's source now lives in the `appium/appium-ios` monorepo.
- Apple's condition waits run only inside an XCTest bundle, so an Appium client must rebuild them by polling.
- Selenium's explicit waits poll every 500 ms and ignore not-found errors; Appium's server-side implicit wait polls at the same interval ([FluentWait.java](https://github.com/SeleniumHQ/selenium/blob/trunk/java/src/org/openqa/selenium/support/ui/FluentWait.java); [base-driver timeout.ts](https://github.com/appium/appium/blob/master/packages/base-driver/lib/basedriver/commands/timeout.ts), primary source code).

**How much flakiness condition waits remove.** Measured only outside mobile:

| Study | Finding | Grade |
|---|---|---|
| [Luo et al., FSE 2014](https://mir.cs.illinois.edu/marinov/publications/LuoETAL14FlakyTestsAnalysis.pdf) | Async wait was 74 of 161 root causes (45%). `waitFor` fixes removed flakiness in **23 of 42**; sleep fixes in **0 of 20**. Caveat: the `waitFor` bounds averaged 13.04 s against 1.52 s, so part of the gain may be patience. | peer-reviewed, Java |
| [Eck et al., ESEC/FSE 2019](https://arxiv.org/abs/1907.01466) | Mozilla fixed 86% of async-wait flakes with an await or `waitFor`; every async-wait flake began in test code. | peer-reviewed |
| [Lam et al., ICSE 2020](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/07/LamETAL20FaTB.pdf) | Async wait was 78% of fixed flaky tests at Microsoft. In 4 of 5 "increase timeout" fixes, shortening the timeout again left the failure rate unchanged: the longer timeout was not the fix. | peer-reviewed industry study |
| [Presler-Marshall et al., AST 2019](https://kstolee.github.io/assets/papers/kai2019ast.pdf) | Contrary: on a slow netbook a fixed sleep gave the fewest total failures. A framework-idle wait gave zero flaky tests. One 30-build run; the text says 5 s, the code listing shows 2 s. | peer-reviewed workshop, web |
| [Romano et al., ICSE 2021](https://arxiv.org/abs/2103.02669) | Async wait was 52% of web UI flakes but **32.5% of 83 Android** ones; environment 22.9%. Perfect sync addresses about a third of mobile UI flakiness. | peer-reviewed, Android + web |

No controlled measurement of XCTest, Espresso, Detox or Maestro sync against sleeps was found.

**Target screen versus spinner.** No source compares them. Detox documents loaders that keep spinning when a server error never reaches the UI. So "spinner gone" is unreliable both ways: it can hang on an error, and once the spinner stops it passes on any outcome, including an error screen. A target-state predicate fails closed when the app lands on the wrong screen. "Spinner gone" is at best a precondition.

*Fit.* Express each arrival as a committed predicate over the accessibility tree: named anchors of the next screen exist. Poll it at a fixed interval with a fixed timeout that fails the step. WebDriverAgent's always-on quiescence covers the other half of the job, not acting mid-transition. Every parameter is data in the script. It is black-box (no app change), model-free at replay, and independent of which agent wrote it.

## 4. R2 — Interruptions: pre-grant and name them; blanket auto-accept taps wrong buttons

**Apple's line.** XCTest UI interruption monitors are not watchers. They are tried only when an element the test needs is *blocked*, newest first. Apple says not to write a monitor for an expected alert: wait for it, check it and tap it in the test body ([Handling UI interruptions](https://developer.apple.com/documentation/xctest/handling-ui-interruptions.md), primary docs). WWDC20 session 10220 adds three things ([video page](https://developer.apple.com/videos/play/wwdc2020/10220/), primary docs):
- an implicit bottom-of-stack handler dismisses interrupting elements, and banner notifications since Xcode 12;
- `resetAuthorizationStatus(for:)` makes permission flows deterministic but may terminate the app;
- Apple's demo handler dismisses the app's own "Retry" error alert, so generic handlers absorb error UI by design.

On iOS 17, SpringBoard alerts stopped reaching handlers; an Apple engineer called it a bug and suggested tapping through SpringBoard directly ([forum 737880](https://developer.apple.com/forums/thread/737880), forum). None of this is reachable from an Appium client, which cannot register XCTest monitors.

**Appium's three tiers, ranked in reverse order of convenience:**
- **Blanket.** `autoAcceptAlerts` / `autoDismissAlerts` (off by default) act on "all iOS alerts" for the session ([capabilities](https://appium.github.io/appium-xcuitest-driver/latest/reference/capabilities/), primary docs). A button selector that is invalid or matches nothing **falls back silently** to a default button choice ([settings](https://appium.github.io/appium-xcuitest-driver/latest/reference/settings/), primary docs).
  - On an iOS 18 simulator with driver 7.26.2, auto-accept tapped "Don't Allow" instead of "Allow Once"; only a class-chain selector fixed it ([discuss.appium.io 43915](https://discuss.appium.io/t/driver-acceptalert-is-tapping-dont-allow/43915), forum, single report).
- **Targeted automatic.** `autoClickAlertSelector` taps the first match as soon as a new alert is detected, and overrides the blanket tier (settings, primary docs).
- **Explicit.** `mobile: alert` with `accept`, `dismiss` or `getButtons`, and an optional exact `buttonLabel` ([execute methods](https://appium.github.io/appium-xcuitest-driver/latest/reference/execute-methods/), primary docs).

System alerts belong to SpringBoard and need `respectSystemAlerts` or `defaultActiveApplication=com.apple.springboard`. The docs don't say whether the blanket tier covers in-app alerts, what its default algorithm picks, or whether firings are reported.

**Prevention has the most consistent support.**
- Detox `launchApp({permissions})` ([device API](https://wix.github.io/Detox/docs/api/device)), Espresso `GrantPermissionRule` ([Android](https://developer.android.com/reference/androidx/test/rule/GrantPermissionRule)) and Maestro `launchApp` ([Maestro](https://docs.maestro.dev/api-reference/commands/launchapp)) all make pre-granting the main path (primary docs). Maestro grants everything by default.
- On iOS through Appium:
  - `appium:permissions` and `mobile: setPermission` work on the **simulator only**;
  - `mobile: resetPermission` works on simulators and devices;
  - `clearApp` is documented as possibly not fully reliable;
  - launch arguments are ignored if the app is already running.
- Onboarding and what's-new screens belong to the app. No black-box tool suppresses them unless the app reads a launch flag or its state is seeded.

**Conditional steps exist, unmeasured.**
- Maestro `runFlow` with `when: visible/notVisible` skips its block when false. `optional: true` lets a step fail without failing the test, which hides any failure of that step. Maestro itself warns that conditions on unstable UI make tests flaky, and doesn't say how long a `visible` guard waits or how skips are reported ([Maestro conditions](https://docs.maestro.dev/advanced/conditions), primary docs).
- UiAutomator `UiWatcher` fires only while a lookup retries ([Android](https://developer.android.com/reference/androidx/test/uiautomator/UiWatcher), primary docs).
- **No study measures whether "if present" steps reduce flakiness or mask defects.**
- How common pop-ups are: app-blocking pop-ups appeared in 42% of 87 top Android apps. An automatic dismisser resolved them in 87.1% of apps, but some misplaced close taps redirected the app ([PopSweeper, arXiv 2412.02933](https://arxiv.org/html/2412.02933v1), preprint, Android).
- 16 GUI-agent models were all vulnerable to injected pop-ups ([AnTrap, arXiv 2608.24099](https://arxiv.org/abs/2608.24099), preprint, abstract only).

**Unknown that may matter most.** Nobody documents whether XCTest's implicit handler is active during WebDriverAgent-driven taps. If it is, some alerts are dismissed silently in every Appium run.

*Fit.* With carried-over state, prompts and nags depend on what earlier runs left. That is the UI form of order dependence: Luo et al. fixed 14 of 19 order-dependency flakes by setting up or cleaning state. So the evidence favors a committed precondition step that normalizes state over branching around history. For what remains, the defensible shape is a named, guarded step:
1. match the alert by exact title and button set;
2. tap an exact label;
3. bound the wait;
4. fire at most once;
5. record fired or skipped, and treat a first-ever firing as a review event.

Blanket auto-accept fits worst: it needs no model, but its button choice is not deterministic and its firings are invisible.

## 5. R3 — Animation and timing: every knob pins as data; the fidelity cost is unpriced

- **Disabling animations.**
  - Espresso recommends turning off the three animation scales ([setup](https://developer.android.com/training/testing/espresso/setup), primary docs, Android).
  - On iOS, `UIView.setAnimationsEnabled(false)` is app code; a test can trigger it only if the app reads a launch argument ([Apple](https://developer.apple.com/documentation/uikit/uiview/setanimationsenabled(_:).md), primary docs).
  - The black-box switch is `appium:reduceMotion` (simulator only). The driver says it helps reduce flakiness, but gives no number (vendor claim inside primary docs). Reduce Motion also sends the app down its reduced-motion code paths, so the replay tests a slightly different app.
- **The fidelity cost.** Animation timing caused 26 of 235 (11.1%) flaky UI tests, yet only 4 fixes disabled animations ([Romano et al.](https://arxiv.org/abs/2103.02669), peer-reviewed). **No source quantifies the bugs hidden by disabling animations.**
- **Settle detection** comes in two kinds:
  - framework-level, "is anything scheduled?": Flutter, DetoxSync, and WDA's 2 s cool-off;
  - geometric, "has the target stopped moving?": Playwright treats an element as stable after two animation frames with the same bounding box ([actionability](https://playwright.dev/docs/actionability), primary docs, web).
  - Maestro's `waitForAnimationToEnd` waits up to 15 s but **passes when it times out** with the screen still moving ([Maestro](https://docs.maestro.dev/api-reference/commands/waitforanimationtoend), primary docs). A strict replayer should not copy that.
- **Polling and timeouts.**
  - Every surveyed framework polls at a fixed interval (500 ms in Selenium and Appium; 100 ms pump steps in Flutter). **None documents exponential or adaptive back-off.**
  - Defaults span three orders of magnitude: Compose 1 s, Maestro `assertVisible` 7 s ([Maestro](https://docs.maestro.dev/api-reference/commands/assertvisible)), Appium idle 10 s, Flutter settle 10 minutes.
- **Longer timeouts cut both ways.**
  - Mozilla fixed 85% of timeout flakes by raising the timeout (Eck et al.).
  - Microsoft found 4 of 5 sampled increases were not the real fix, and used that to make tests up to 78% faster (Lam et al. 2020).
  - In web suites, 31 of 49 async-wait fixes adjusted a wait time ([Pei et al., arXiv 2305.08592](https://arxiv.org/abs/2305.08592), preprint, web).
- **`accessibilityDeadline`.** The driver advises enabling it only around risky steps, not for a whole session (WDA slowness page, primary docs).

*Fit* (inferences):
1. Pin every timing parameter in the committed script or session config: the idle bound, the cool-off, `accessibilityDeadline`, `reduceMotion`, and each wait's timeout and poll interval.
2. Treat every timeout as a hard failure, and record the time actually waited.
3. Poll at a fixed interval.
4. If Reduce Motion is used, keep a periodic replay with animations on.

## 6. R4 — Screen identity and intent: anchors carry the accuracy; model judges still mislabel

**Whole-screen equivalence is the weakest method.**
- Ten near-duplicate detectors on pages from 1,031 web sites reached a best F1 of **0.60** (random 0.32). Thresholds did not transfer: recall on distinct pairs fell from 81% to 53% on unseen apps. Pages differing only by an extra list item overlapped with genuinely distinct pages, so no threshold could separate them ([Yandrapally et al., ICSE 2020](https://people.ece.ubc.ca/amesbah/resources/papers/icse20.pdf), peer-reviewed, web).
- On Android, the choice among five state-equivalence definitions significantly changed failure detection, with no false-merge rate reported ([Jiang et al., IEEE TR 2019](https://www.cs.cityu.edu.hk/~wkchan/papers/trel2019-jaing+zhang+chan+zhang.pdf), peer-reviewed, Android).
- The only iOS number: Apple's visual same-screen model, trained on more than 1,000 iPhone apps, scores F1 **0.83** ([Feiz et al., IUI 2022](https://machinelearning.apple.com/research/screen-relationships), peer-reviewed, iOS, abstract only).

**What tools ship is explicit author-chosen anchors**, and none publishes an error rate:
- Maestro `assertVisible`, with a 7 s retry;
- Selenium `isLoaded()` ([design strategies](https://www.selenium.dev/documentation/test_practices/design_strategies/));
- Trailblaze waypoints ([devlog](https://block.github.io/trailblaze/devlog/2026-05-23-pack-ecosystem-vision/), vendor claim);
- Appium locators ([locator strategies](https://appium.github.io/appium-xcuitest-driver/latest/reference/locator-strategies/), primary docs).

Two Appium caveats: `name` values can change with the app's language, and `snapshotMaxDepth` (default 50) can hide a deeply nested anchor. **No tool or paper publishes a false-accept rate for anchor checks on any platform.**

**An agent's own "done" is not an oracle.**
- SPA-Bench's premature-termination rate (claimed success, task failed) ran from **0.100 (SeeAct) to 0.494 (AutoDroid)** across GPT-4o-based frameworks, and 0.97–1.0 for fine-tuned open agents ([SPA-Bench](https://arxiv.org/html/2410.15164), preprint, Android; denominator summarized by a fetch tool).
- Success shrinks under third-party evaluation:
  - authors' own benchmarks report 71–96% ([AutoDroid](https://arxiv.org/abs/2308.15272), peer-reviewed; [AppAgent](https://arxiv.org/html/2312.13771), preprint);
  - AndroidWorld's original best agent scored 30.6% against 80% for humans ([AndroidWorld](https://arxiv.org/html/2405.14573), preprint);
  - LlamaTouch measured AutoDroid at 14.02% when humans validated it ([LlamaTouch, UIST 2024](https://arxiv.org/html/2404.16054), peer-reviewed).
- On iOS, AXNav's planner sometimes could not tell when to stop ([AXNav, CHI 2024](https://arxiv.org/html/2310.02424), peer-reviewed, iOS).

**Judges and oracles:**

| Mechanism | Best measured result | Residual error | Platform, grade | Model at replay? |
|---|---|---|---|---|
| Trajectory judge ([MobileJudgeBench](https://arxiv.org/html/2608.11434v2)) | accuracy 90.9, precision 87.6, recall 96.3 (human agreement 88.4%) | ~12% of "success" verdicts wrong (derived); final frame only: 80.5–85.5; backbone swing 5.6–10.5 points; one backbone permissive (71 false accepts against 7 false rejects) | Android, preprint | yes |
| Judges in [A3](https://arxiv.org/html/2501.01149) | precision 85.7 (general) / 96.0 (fine-tuned) | ~14% / 4% of successes wrong (derived); judge choice moved success by up to 9 points | Android, preprint | yes |
| Per-step evaluator ([Pan et al., COLM 2024](https://arxiv.org/html/2404.06474)) | 89.8–92.9% accuracy on Android; 43/50 human agreement on iOS | 7/50 on iOS | Android + iOS, peer-reviewed | yes |
| Web judges ([AgentRewardBench](https://arxiv.org/html/2504.08942)) | no LLM judge above 70% precision; rule checks 83.8% precision, 55.9% recall | — | web, preprint | yes |
| Free-form bug oracle ([Trident](https://arxiv.org/html/2407.03037v2)) | precision 0.50–0.72; 0.60 on 10 iOS apps | many false alarms | Android + iOS, preprint | yes |
| Single-question checks ([AUITestAgent](https://arxiv.org/html/2407.09018)) | 18/20 anomalies, 2/44 false alarms (single-prompt baseline 0.30) | — | Android, preprint | yes |
| LLM-written assertion run as code ([Aladdin](https://arxiv.org/html/2604.02079v1)) | precision 90.3, recall 81.2 | ~10.9% false pass, ~18.8% false fail (derived) | Android, preprint | **no** |
| LLM-written UIAutomator oracles ([AndroB2O, ASE 2025](https://ojcchar.github.io/files/40-ase25-br-oracles.pdf)) | accuracy 61.2, precision 72.7 | 35 false positives against 70/81 for direct LLM | Android, peer-reviewed | **no** |
| Exact-match checks plus embeddings ([LlamaTouch](https://arxiv.org/html/2404.16054)) | 94.93% agreement with humans; **18.85%** without the exact checks; −1.7 points without the fuzzy ones | over-accepts slightly | Android, peer-reviewed | exact part: **no** |

**Where accuracy comes from.**
- The LlamaTouch ablation: the deterministic exact checks carry almost all of it.
- VeriSafe Agent: an LLM writes a formal spec once and rules check actions at runtime, giving 94.33–98.33% verification accuracy, 16–30 points above LLM verifiers ([arXiv 2503.18492](https://arxiv.org/abs/2503.18492), preprint).
- AndroidWorld grades tasks from system state, which is more durable than UI matching.
- No study tests "deterministic check first, model only when ambiguous" for screen identity.
- Calibrated abstention exists only for click targeting ([SafeGround, arXiv 2602.02419](https://arxiv.org/abs/2602.02419), preprint).

*Fit.* At replay only model-free checks qualify:
- conjunctions of exact predicates on author-chosen anchors;
- anchors that depend on content, to separate same-layout lookalikes;
- predicates the LLM wrote at authoring and committed as data.

At authoring, a judge is at most an advisory second opinion against a premature "done", and its verdict moves with the backbone. The remaining risk becomes authoring error (a wrong or over-permissive anchor, about 11% false pass in Aladdin's setting). Replay qualification (§8) and human review (§7) catch that. All quantitative support for this split is Android or web.

## 7. R5 — Humans in the loop: ask by rule with a proposal; review heals with evidence

**When to ask.**
- Horvitz treats acting, asking and doing nothing as regions between two probability thresholds ([CHI 1999](https://www.erichorvitz.com/chi99horvitz.pdf), peer-reviewed).
- KnowNo makes it concrete ([CoRL 2023](https://arxiv.org/pdf/2307.01928), peer-reviewed, robotics):
  - the agent lists candidate next steps as multiple choice, plus "none of these";
  - conformal prediction keeps only the plausible ones;
  - a person chooses only when more than one survives;
  - it met a set success level with **10–24% less human help**, though in highly ambiguous settings it still asked in 92% of trials.
- Left alone, models decide badly and inconsistently when to ask. On 500 underspecified issues ([Ambig-SWE, ICLR 2026](https://arxiv.org/html/2502.13069v3), peer-reviewed, coding agents):
  - asking recovered up to 89% of full-spec performance;
  - one model failed to ask when needed in 44% of cases under a neutral prompt;
  - Qwen 3 Coder never asked;
  - Llama 3.1 70B asked needlessly 95% of the time under one prompt.
- **No controlled study compares proposal-style ("confirm my guess") questions with open questions.** KnowNo's closed set with an escape option is the closest validated analogue.
- A warning about the format: in a 180-person study, clarifying questions raised satisfaction but people then accepted more wrong outputs unchanged ([arXiv 2611.01087](https://arxiv.org/abs/2611.01087), preprint, abstract only).

**GUI agents with a human mid-task.**
- Magentic-UI's success rose from **30.3% to 51.9%** with a simulated user, and it asked in only 10% of tasks. Its action guards are tiered by irreversibility ([arXiv 2507.22358](https://arxiv.org/html/2507.22358), preprint, web).
- CowPilot reached 95% success with people doing 15.2% of the steps ([NAACL 2025 demo](https://arxiv.org/abs/2501.16609), peer-reviewed, web).
- On mobile, training an agent to ask before critical actions raised well-timed questions from 5.8% to 52.6%, but task success was 7.9% ([InquireMobile, ACL 2026](https://arxiv.org/html/2508.19679v2), peer-reviewed).

**Approval gates.** LangGraph, the OpenAI Agents SDK and Pydantic AI share one contract: mark a tool as needing approval; the run stops with the pending calls; a person approves, rejects with a message or edits; the run resumes from saved state ([LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts); [OpenAI Agents SDK HITL](https://openai.github.io/openai-agents-python/human_in_the_loop/); [Pydantic AI deferred tools](https://pydantic.dev/docs/ai/tools-toolsets/deferred-tools/), primary docs). Documented pitfalls:
- code before the pause runs again on resume, so re-read external state after a long pause;
- saved state and reviewer are not authenticated;
- exactly-once execution is not guaranteed.

None publishes approval latency or rejection rates. (The Claude Agent SDK's own mechanisms are the `cas-guard` skill's ground and are covered in the spike, not here.)

**Self-healing tools: two review models.**
- **Heal now, change the test only on approval.**
  - Katalon shows each heal as broken locator, proposed locator, method and screenshot, with Approve and Discard. It excludes Verify and Wait steps because healing them may cause false positives ([Katalon docs](https://docs.katalon.com/katalon-studio/maintain-tests/self-healing-tests-in-katalon-studio), vendor primary docs).
  - BrowserStack re-runs after approval and labels a fix that needs healing again "Re-healed", meaning the fix was wrong ([BrowserStack docs](https://www.browserstack.com/docs/test-companion/web-testing/test-lifecycle/make-self-heals-permanent), vendor primary docs).
  - Healenium recommends disabling healing for absence checks ([README](https://github.com/healenium/healenium-web), primary docs).
- **Persist automatically, review afterwards.** mabl ([help page](https://help.mabl.com/docs/how-auto-heal-works), vendor docs, unverified: fetch returned 403).

**How often heals and repairs go wrong.**
- On 733 web breakages, VISTA repaired 81% correctly against 57% for WATER. WATER **never** detected mis-selection, a locator silently resolving to the wrong element; VISTA caught 80% of them ([Stocco et al., ESEC/FSE 2018](https://people.ece.ubc.ca/amesbah/resources/papers/fse18-vista.pdf), peer-reviewed, web).
- METER preserved 38.8% of broken actions on 6 iOS apps against 63.7% on 22 Android apps ([TSE 2022](https://ira.lib.polyu.edu.hk/handle/10397/94338), peer-reviewed, unverified at source).
- A practitioner benchmark of 136 perturbations found unsupervised healing picked the wrong element roughly one time in four; its author warns this is not a general rate ([SD Times, Sep 2026](https://sdtimes.com/test/the-false-heal-problem-in-ai-test-automation/), blog).
- 300 autonomous repair runs documented agents weakening assertions and deleting tests in order to pass ([arXiv 2605.01471](https://arxiv.org/abs/2605.01471), preprint, abstract only).
- **No peer-reviewed false-heal rate exists for any commercial tool.**

**Reviewers are biased in predictable ways.**
- Meta engineers accepted 73% of LLM test improvements, but only after automatic filters removed candidates that failed or added nothing ([Alshahwan et al., FSE 2024](https://arxiv.org/abs/2402.09171), peer-reviewed industry study).
- Reviewers given LLM-flagged issues looked only where flagged, found no more severe problems and saved no time ([arXiv 2411.11401](https://arxiv.org/abs/2411.11401), preprint).
- A "security tool" label raised patch adoption regardless of correctness ([Papotti et al., EMSE 2024](https://iris.unitn.it/bitstream/11572/445495/1/Papotti-Paramitha-Massacci-s10664-024-10506-z.pdf), peer-reviewed).

*Fit.*
- Asking behaviour varies by model, so **when to ask must be a harness rule**, not the agent's preference. The question should be proposal-style with "none of these", and the answer must be recorded and bound to the run on every arm.
- A live device doesn't serialize: after any pause, observe the screen again.
- Review should borrow:
  - from Katalon, one row per deviation with evidence and Approve/Discard;
  - from BrowserStack, a model-free re-run after approval;
  - from Katalon and the repair-agent study, keep assertions out of any change;
  - from the bias studies, show unchanged steps too, and avoid "AI-verified" labels.

## 8. R6 — Flakiness: flaky-history tests caught a third of regressions; ten clean runs prove little

**Root causes.** Async wait is the largest single cause, but its share varies:

| Study | Async-wait share | Other leading causes |
|---|---|---|
| [Luo et al., FSE 2014](https://mir.cs.illinois.edu/marinov/publications/LuoETAL14FlakyTestsAnalysis.pdf) (Apache) | 74/161 (45%) | concurrency 20%, test order 12% |
| [Romano et al., ICSE 2021](https://arxiv.org/abs/2103.02669), all UI | 106/235 (45.1%) | environment 18.7%, test-runner API 17.0% |
| Romano et al., Android subset (83) | 32.5% | environment/platform 22.9%, test-script logic 24.1% |
| [Eck et al., ESEC/FSE 2019](https://arxiv.org/abs/1907.01466) (Mozilla) | 22% | concurrency 26% |
| [Lam et al., ICSE 2020](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/07/LamETAL20FaTB.pdf) (Microsoft, fixed) | 78% | — |
| [Gruber et al., ICST 2021](https://arxiv.org/abs/2101.09077) (Python) | small | order dependence 59%, infrastructure 28% |

- **78% of flaky tests were flaky from the day they were written** (Luo), so qualifying a script when it is authored pays off.
- **86% of Microsoft's flaky tests were flaky only in CI**, never in 100 local reruns ([Lam et al., ISSTA 2019](https://www.microsoft.com/en-us/research/wp-content/uploads/2019/11/LamETAL19RootFinder.pdf), peer-reviewed industry study). Qualify in the replay environment.
- The only iOS-adjacent root-cause work: a 2026 preprint on 15 Swift projects finds async/await, XCTest expectations and timeout vocabulary predict flakiness ([arXiv 2609.25516](https://arxiv.org/abs/2609.25516), preprint). No peer-reviewed XCUITest or simulator root-cause study was found.

**Industry.**
- Google: about 1.5% of runs flaky, 16% of tests ever flaky, 84% of pass-to-fail transitions involving a flaky test ([2016](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html), industry report). **25.46% of Android-emulator tests were flaky**, the worst category ([2017](https://testing.googleblog.com/2017/04/where-do-our-flaky-tests-come-from.html), industry report). The 2016 author warned that quarantine could mask a real race.
- Microsoft reruns once and suppresses known flaky tests for 30 days (Lam 2020).
- Chromium reruns up to five times.
- Meta scores flakiness probabilistically from CI results ([Meta 2020](https://engineering.fb.com/2020/12/10/developer-tools/probabilistic-flakiness/), industry report).
- Apple reports 44% less flakiness for under 1% lost fault detection ([ICSE-SEIP 2020](https://2020.icse-conferences.org/details/icse-2020-Software-Engineering-in-Practice/2/Modeling-and-Ranking-Flaky-Tests-at-Apple), abstract only, unverified).
- Spotify cut flakiness from 6% to 4% by making it visible per team ([Spotify 2019](https://engineering.atspotify.com/2019/11/test-flakiness-methods-for-identifying-and-dealing-with-flaky-tests/), industry report).

**Retries hide bugs at a measurable rate.**
- In 10,000 Chromium builds, **more than a third of regression faults were triggered by tests that had flaked at some point**, and 45.3% of fault-revealing tests had flaked in the previous 35 builds. A per-test flakiness label would have written off about **76.2%** of fault-triggering failures; classifying each failure cut that to **20.3%** ([Haben et al., arXiv 2302.10594](https://arxiv.org/abs/2302.10594), preprint).
- In Luo, 24% of flaky-test fixes changed product code, and 94% of those fixed a real bug.
- About 10% of Mozilla's "intermittent" failures were permanent (Eck).
- The widely repeated "one in six newly flaky tests is a product bug" is an anonymous blog comment: unverifiable.
- The distinction the evidence supports is **per failure, not per test**.

**Repeatability needs two run counts** ([Gruber et al.](https://arxiv.org/abs/2101.09077); [FlakeFlagger, ICSE 2021](https://par.nsf.gov/servlets/purl/10273428), peer-reviewed; [τ-bench](https://arxiv.org/abs/2406.12045), preprint):
- one to three reruns confirm that a single failure was flaky;
- about **170 runs** give 95% confidence that a passing test is not flaky;
- of 811 flaky tests, only 26% showed up within 10 runs, 45% within 100 and 67% within 1,000;
- 500 reruns reproduced only 17–43% of known flaky tests at Microsoft;
- **pass^k** (all k trials pass) is the honest measure, not pass@k: gpt-4o fell from about 61% at k = 1 to about 25% at k = 8.

The smallest per-run failure rate that N clean replays rule out at 95% confidence (derived):

| N | 5 | 10 | 20 | 30 | 50 | 100 | 170 | 300 |
|---|---|---|---|---|---|---|---|---|
| Rules out failure rate ≥ | 45% | 26% | 14% | 9.5% | 5.8% | 3.0% | 1.7% | 1.0% |

*Fit.*
- Qualify each authored script with N clean replays on the replay simulator image.
- Report pass^N and a per-run failure bound.
- Confirm a failure with one to three replays, but never flip it to a pass.
- Track a rolling per-script flake rate.
- Measure with assists off and on, logging assist firings. Running each arm's script for the same prose test N times gives a cross-agent repeatability measure no published study offers.

## 9. Ranked mechanisms and their fit to LDATm

"Strong" means several peer-reviewed or industrial studies with measured, consistent outcomes. "Moderate" means one peer-reviewed study, several preprints, or consistent primary-doc guidance without numbers. "Weak" means vendor claims, forums, blogs or a single preprint.

| Rank | Mechanism | Evidence | What it buys | Fit to LDATm |
|---|---|---|---|---|
| 1 | Repeatability measurement: N clean replays before trust, pass^N with a bound, per-failure triage, rolling flake rate | **Strong** (Gruber, FlakeFlagger, Lam; Google, Meta; Chromium and τ-bench preprints); unit and CI data, no mobile study | repeatability (detects, doesn't fix) | Model-free, runs on the replayer; compare pass^N across arms A, B and C |
| 2 | Fail-closed replay: no rerun-to-pass, no auto-pass quarantine, no replay-time heal or search | **Strong** that the alternatives harm (Chromium; Luo, Lam, Eck real-bug shares; VISTA mis-selection; repair agents weakening assertions) | trustworthy verdicts | Native to ADR 0016's interpreter; confirmation replays may label a failure, never flip it |
| 3 | Target-state condition waits: committed predicate, fixed timeout and poll, fail at the bound | **Strong to moderate** (Luo 23/42 vs 0/20; Eck 86%; Lam; Android, Apple, Selenium docs); one contrary web result; no mobile measurement | stability against async wait (about a third of Android UI flakes) | Black-box client polling over Appium 3; agent-independent once committed |
| 4 | Deterministic anchor predicates for screen identity and intent, proposed by the model at authoring | **Moderate** (LlamaTouch ablation, AndroB2O; Aladdin, VeriSafe preprints; evidence against global similarity); Android and web only | reliability: right screen, intent achieved | Matches the authoring/replay split; watch `snapshotMaxDepth`, localized names, same-layout lookalikes |
| 5 | State normalization: pre-grant permissions, reset or seed, fixed start screen | **Moderate, indirect** (order dependence 50–59% of unit flakes; Luo 14/19); primary docs for Appium, Detox, Espresso, Maestro | removes dependence on run history | Conflicts with the `no_reset` default, so it must be a committed precondition; permissions are simulator-only; a reset brings back onboarding |
| 6 | Framework idle sync with pinned bounds | **Moderate to weak** (docs and source; one web result) | no acting mid-transition | Always on in Appium 3; pin its three bounds; never use it as the arrival check |
| 7 | Motion reduction | **Weak** (doc advice, vendor claim; fidelity cost unmeasured) | stability | Simulator-only; keep a periodic replay with animations on |
| 8 | Named, guarded interruption steps, bounded and logged | **Weak** (Apple: handle expected alerts explicitly; Appium `mobile: alert`; forum evidence against blanket handlers; no stability measurement) | stability, and reliability if every firing is visible | `respectSystemAlerts` plus `mobile: alert` with an exact `buttonLabel`; needs a new guarded step type |
| 9 | Rule-triggered, proposal-style asking at authoring | **Moderate, other domains** (KnowNo, Ambig-SWE, InquireMobile; Magentic-UI) | fewer wrong guesses committed | The trigger must be a harness rule; answers recorded and bound |
| 10 | Review of authored deviations with evidence | **Weak to moderate** (Katalon, BrowserStack vendor docs; reviewer-bias studies) | catches wrong assists and anchors | Deterministic replay is the pre-filter; show every step, not only flagged ones |
| 11 | LLM/VLM judge as an authoring second opinion | **Moderate on accuracy, mostly preprints**; Android, plus 43/50 on iOS | catches some premature "done" | Authoring only and advisory; verdicts shift with the backbone |

**Evidence *against*, as stability tools:**
- fixed sleeps as an arrival signal;
- the agent's own "done";
- whole-screen similarity thresholds and visual classifiers, which also need a model at replay;
- blanket auto-accept with silently falling-back selectors;
- `optional`-style steps and pass-at-timeout settles;
- replay-time healing, rerun-to-pass and quarantine.

**Two LDATm constraints reshape the ranking.**
- **Unpinned agents raise the value of every model-free mechanism.** Premature "done" ranges from 0.10 to 0.49 across agents, judge backbones swing 5.6–10.5 points, and one model never asked while another over-asked 95% of the time. Ranks 1–5 make the three arms' scripts comparable; ranks 9–11 need rules around them to be usable at all.
- **Carried-over state raises the value of normalization and of guarded steps.**

The spike applies all of this to the Author loop, with the repo's own evidence (the AA60 screens, a census of 390 recorded screens).

## 10. What this research could not establish

**Most numbers are Android-only or web-only:**
- screen equivalence;
- premature termination and every large judge benchmark;
- LLM-written assertions;
- pop-up prevalence;
- condition-versus-sleep comparisons;
- every rerun-count recommendation (unit tests).

The iOS numbers are few and small: Apple's same-screen F1 0.83 (abstract only), AXNav's hand-scored 85.5% and 70.0%, Pan et al.'s 43 of 50, Trident's 0.60 precision, METER's 38.8% (unverified), and a Swift preprint.

**Nothing was found, on any platform, for:**
- whether "if present" steps reduce flakiness or mask defects;
- defects masked by auto-dismiss;
- the fidelity cost of disabling animations;
- how much Reduce Motion or lower idle bounds change iOS flakiness;
- target-state waits against spinner-gone waits;
- false-accept rates of accessibility-anchor screen checks;
- proposal-style against open questions;
- a peer-reviewed false-heal rate for any commercial tool;
- an N recommendation for UI or mobile tests;
- XCUITest or simulator root causes;
- whether XCTest's implicit interruption handler acts during WebDriverAgent sessions.

**Not verified at the source, or internally inconsistent:**

| Claim | Status |
|---|---|
| Apple's 44% flakiness cut | abstract only |
| Firefox crash medians (Rahman & Rigby) | secondary, via the Parry survey |
| "One in six newly flaky tests is a product bug" | anonymous blog comment |
| mabl and other vendors' review workflows | search summaries or blocked fetches |
| SAGE-Agent, Buçinca, METER/GUIDER effect sizes | search summaries only |
| SPA-Bench termination denominators | summarized by a fetch tool |
| SleepReplacer figures | authors' page |
| FlakeScanner, Shaker, Poker and Thor figures | search snippets only |
| Presler-Marshall's wait length | text says 5 s, code listing 2 s |
| Luo's `waitFor` share | 54% in a finding, 42/74 = 57% in the body |
| Romano's async-wait count | 105 in a table, 106 summed from subcategories |
| AUITestAgent's abstract "94%" | not in its results table |
| Appium's wrong-button auto-accept | one forum report |
| The iOS 17 monitor regression | an Apple engineer's forum reply; the fix only an anecdote |

**Why this matters for LDATm.** Because the literature has no iOS numbers for anchor false-accepts, conditional steps or animation fidelity, a replay ledger that records the following would be first-of-kind evidence:
- assist-firing rate;
- pass^N per arm;
- per-failure classification;
- audited false passes.

## 11. Sources

All accessed 2026-12-09; grades are given inline above. Grouped by track:

- **Synchronization and timing:**
  - Appium XCUITest driver: [settings](https://appium.github.io/appium-xcuitest-driver/latest/reference/settings/), [capabilities](https://appium.github.io/appium-xcuitest-driver/latest/reference/capabilities/), [execute methods](https://appium.github.io/appium-xcuitest-driver/latest/reference/execute-methods/), [locator strategies](https://appium.github.io/appium-xcuitest-driver/latest/reference/locator-strategies/), [CHANGELOG](https://github.com/appium/appium-xcuitest-driver/blob/master/CHANGELOG.md), [WDA slowness](https://github.com/appium/appium-xcuitest-driver/blob/master/docs/troubleshooting/wda-slowness.md), [wda/startup.ts](https://github.com/appium/appium-xcuitest-driver/blob/master/lib/commands/wda/startup.ts);
  - WebDriverAgent: [FBTouchAction](https://github.com/appium/appium-ios/blob/main/packages/webdriveragent/WebDriverAgentLib/Categories/XCUIApplication+FBTouchAction.m);
  - Appium and Selenium: [base-driver timeout.ts](https://github.com/appium/appium/blob/master/packages/base-driver/lib/basedriver/commands/timeout.ts), [Selenium FluentWait](https://github.com/SeleniumHQ/selenium/blob/trunk/java/src/org/openqa/selenium/support/ui/FluentWait.java), [Selenium waits](https://www.selenium.dev/documentation/webdriver/waits/);
  - Apple: [XCUIElement](https://developer.apple.com/documentation/xcuiautomation/xcuielement.md), [setAnimationsEnabled](https://developer.apple.com/documentation/uikit/uiview/setanimationsenabled(_:).md);
  - Android: [big test stability](https://developer.android.com/training/testing/instrumented-tests/stability), [Espresso setup](https://developer.android.com/training/testing/espresso/setup);
  - Detox: [synchronization](https://wix.github.io/Detox/docs/troubleshooting/synchronization), [DetoxSync](https://github.com/wix-incubator/DetoxSync/blob/master/README.md);
  - Flutter: [pumpAndSettle](https://api.flutter.dev/flutter/flutter_test/WidgetTester/pumpAndSettle.html);
  - Maestro: [extendedWaitUntil](https://docs.maestro.dev/api-reference/commands/extendedwaituntil), [waitForAnimationToEnd](https://docs.maestro.dev/api-reference/commands/waitforanimationtoend), [assertVisible](https://docs.maestro.dev/api-reference/commands/assertvisible);
  - Playwright: [actionability](https://playwright.dev/docs/actionability);
  - studies: [Presler-Marshall AST 2019](https://kstolee.github.io/assets/papers/kai2019ast.pdf), [SleepReplacer](https://sepl.dibris.unige.it/SleepReplacer.php), [Pei et al.](https://arxiv.org/abs/2305.08592).
- **Interruptions:**
  - Apple: [Handling UI interruptions](https://developer.apple.com/documentation/xctest/handling-ui-interruptions.md), [WWDC20 10220](https://developer.apple.com/videos/play/wwdc2020/10220/), [forum 737880](https://developer.apple.com/forums/thread/737880);
  - Appium forum: [discuss.appium.io 43915](https://discuss.appium.io/t/driver-acceptalert-is-tapping-dont-allow/43915);
  - other tools: [Detox device API](https://wix.github.io/Detox/docs/api/device), [GrantPermissionRule](https://developer.android.com/reference/androidx/test/rule/GrantPermissionRule), [UiWatcher](https://developer.android.com/reference/androidx/test/uiautomator/UiWatcher), [Maestro launchApp](https://docs.maestro.dev/api-reference/commands/launchapp), [Maestro conditions](https://docs.maestro.dev/advanced/conditions);
  - studies: [PopSweeper](https://arxiv.org/html/2412.02933v1), [AnTrap](https://arxiv.org/abs/2608.24099), [Thorve et al. ICSME 2018](https://people.cs.vt.edu/nm8247/publications/empirical-study-flaky-pdf.pdf).
- **Screen identity and intent:**
  - screen equivalence: [Yandrapally ICSE 2020](https://people.ece.ubc.ca/amesbah/resources/papers/icse20.pdf), [Jiang IEEE TR 2019](https://www.cs.cityu.edu.hk/~wkchan/papers/trel2019-jaing+zhang+chan+zhang.pdf), [Feiz IUI 2022](https://machinelearning.apple.com/research/screen-relationships);
  - tool anchors: [Selenium design strategies](https://www.selenium.dev/documentation/test_practices/design_strategies/), [Trailblaze devlog](https://block.github.io/trailblaze/devlog/2026-05-23-pack-ecosystem-vision/);
  - agents and benchmarks: [SPA-Bench](https://arxiv.org/html/2410.15164), [AutoDroid](https://arxiv.org/abs/2308.15272), [AppAgent](https://arxiv.org/html/2312.13771), [AndroidWorld](https://arxiv.org/html/2405.14573), [LlamaTouch](https://arxiv.org/html/2404.16054), [AXNav](https://arxiv.org/html/2310.02424), [Mobile-Agent-E](https://arxiv.org/html/2501.11733);
  - judges: [MobileJudgeBench](https://arxiv.org/html/2608.11434v2), [A3](https://arxiv.org/html/2501.01149), [Pan et al.](https://arxiv.org/html/2404.06474), [AgentRewardBench](https://arxiv.org/html/2504.08942);
  - oracles and verification: [Trident](https://arxiv.org/html/2407.03037v2), [AUITestAgent](https://arxiv.org/html/2407.09018), [Aladdin](https://arxiv.org/html/2604.02079v1), [AndroB2O](https://ojcchar.github.io/files/40-ase25-br-oracles.pdf), [VeriSafe Agent](https://arxiv.org/abs/2503.18492), [SafeGround](https://arxiv.org/abs/2602.02419).
- **Humans in the loop:**
  - when to ask: [Horvitz CHI 1999](https://www.erichorvitz.com/chi99horvitz.pdf), [KnowNo](https://arxiv.org/pdf/2307.01928), [Ambig-SWE](https://arxiv.org/html/2502.13069v3), [SAGE-Agent](https://aclanthology.org/2026.findings-acl.2028/), [Zhang, Knox & Choi](https://arxiv.org/abs/2410.13788), [Is That Clear?](https://arxiv.org/abs/2611.01087);
  - GUI agents with a person: [Magentic-UI](https://arxiv.org/html/2507.22358), [CowPilot](https://arxiv.org/abs/2501.16609), [InquireMobile](https://arxiv.org/html/2508.19679v2);
  - approval-gate frameworks: [LangGraph](https://docs.langchain.com/oss/python/langgraph/interrupts), [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/human_in_the_loop/), [Pydantic AI](https://pydantic.dev/docs/ai/tools-toolsets/deferred-tools/);
  - self-healing tools: [Katalon](https://docs.katalon.com/katalon-studio/maintain-tests/self-healing-tests-in-katalon-studio), [BrowserStack](https://www.browserstack.com/docs/test-companion/web-testing/test-lifecycle/make-self-heals-permanent), [Healenium](https://github.com/healenium/healenium-web), [mabl](https://help.mabl.com/docs/how-auto-heal-works);
  - test repair: [VISTA](https://people.ece.ubc.ca/amesbah/resources/papers/fse18-vista.pdf), [METER](https://ira.lib.polyu.edu.hk/handle/10397/94338), [SD Times](https://sdtimes.com/test/the-false-heal-problem-in-ai-test-automation/), [Lee](https://arxiv.org/abs/2605.01471);
  - reviewer bias: [Alshahwan FSE 2024](https://arxiv.org/abs/2402.09171), [Tufano](https://arxiv.org/abs/2411.11401), [Papotti EMSE 2024](https://iris.unitn.it/bitstream/11572/445495/1/Papotti-Paramitha-Massacci-s10664-024-10506-z.pdf), [Buçinca CSCW 2021](https://arxiv.org/abs/2102.09692v1).
- **Flakiness:**
  - root-cause studies: [Luo FSE 2014](https://mir.cs.illinois.edu/marinov/publications/LuoETAL14FlakyTestsAnalysis.pdf), [Romano ICSE 2021](https://arxiv.org/abs/2103.02669), [Eck ESEC/FSE 2019](https://arxiv.org/abs/1907.01466), [Lam ICSE 2020](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/07/LamETAL20FaTB.pdf), [Lam ISSTA 2019](https://www.microsoft.com/en-us/research/wp-content/uploads/2019/11/LamETAL19RootFinder.pdf), [Gruber ICST 2021](https://arxiv.org/abs/2101.09077), [Swift preprint](https://arxiv.org/abs/2609.25516), [Parry survey](https://o-parry.github.io/papers/2021a.pdf);
  - industry: [Google 2016](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html), [Google 2017](https://testing.googleblog.com/2017/04/where-do-our-flaky-tests-come-from.html), [Meta 2020](https://engineering.fb.com/2020/12/10/developer-tools/probabilistic-flakiness/), [Apple ICSE-SEIP 2020](https://2020.icse-conferences.org/details/icse-2020-Software-Engineering-in-Practice/2/Modeling-and-Ranking-Flaky-Tests-at-Apple), [Spotify 2019](https://engineering.atspotify.com/2019/11/test-flakiness-methods-for-identifying-and-dealing-with-flaky-tests/);
  - reruns and repeatability: [Haben et al.](https://arxiv.org/abs/2302.10594), [FlakeFlagger](https://par.nsf.gov/servlets/purl/10273428), [τ-bench](https://arxiv.org/abs/2406.12045).
