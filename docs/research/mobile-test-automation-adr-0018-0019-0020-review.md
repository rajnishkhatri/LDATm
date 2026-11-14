---
type: analysis
title: ADRs 0018, 0019 and 0020 — adversarial review and pre-spike decision register (2026-11-14)
description: >-
  Adversarial review of the three Proposed ADRs that frame the mobile test
  automation spike (0018 spike charter, 0019 local vision stack, 0020 Appium 3
  behind a device-driver port), written to surface every open decision and
  missing datum before spike code is written. Includes facts established by
  desk research and local measurement on 2026-11-14, recommended charter
  changes, and a deduplicated decision register.
tags: [mobile-test-automation, adr-0018, adr-0019, adr-0020, review, spike, decision-register]
date: 2026-11-14
status: review — not a decision record
---

# ADRs 0018, 0019 and 0020 — adversarial review and pre-spike decision register

Files reviewed, all uncommitted, in `docs/architecture/adrs/application/mobile-test-automation/`:

- `0018-gate-the-proposed-reset-on-a-measured-spike.md` (cited as **ADR18:line**)
- `0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md` (**ADR19:line**)
- `0020-use-appium-3-behind-a-narrow-device-driver-port.md` (**ADR20:line**)

Earlier reviews: [the previous design](mobile-test-automation-critical-review.md) and [ADR 0018 revision 1](mobile-test-automation-adr-0018-review.md).

Purpose: gather as many decision points and as much data as possible before investing in the spike. Section 6 lists what was established today. Section 8 is the decision register.

## 1. Verdict

**The spike is still the right next step. As chartered it cannot answer the questions the two new ADRs depend on, and ADR 0019 contains one claim that measurement shows to be false.**

1. **The spike never measures the shape the new ADRs are about.** ADR 0019 and ADR 0020 apply only to shape B, a thin Python runner over Appium. Experiment E4 runs an existing runner, with Maestro as the candidate, and records pass counts, minutes and tokens. It records no step latency and exercises no Appium session. ADR 0020's acceptance gate and both of its flip triggers cite measurements that no experiment takes. Shape B can be chosen only by elimination.
2. **"Bit-identical across macOS and Linux" is false as written.** A local test on the same pinned versions and the same image bytes gave different raw outputs on two CPU architectures. In a small share of hard cases it gave a different decoded string. The screenshots themselves also differ across the hosts ADR 0019 names, so the input is never the same.
3. **Two owner answers that decide which shapes are even admissible are collected last.** Whether release sign-off needs real devices, and which constraints the owner can waive, are asked at gate 2. One written answer could remove shape A, or make the device-hub arm mandatory, before any spike work.
4. **Most of ADR 0020's research is accurate, and its choice is robust within the options it lists.** Its numbers are mostly unsourced, and two were contradicted by a same-day local measurement. Its "Appium 3" pin went stale on 2026-11-01.
5. **Both new ADRs are honest about their force.** Each says it builds nothing and falls with ADR 0018. Filed before the evidence, they still read as decisions and can anchor the spike. ADR 0018 does not yet mention them.

The cheapest high-value actions are in section 7: add a small Appium arm to the spike, move three owner questions to gate 1, and correct the determinism claim.

## 2. What the three ADRs get right

These points were checked and held.

| Kept strength | Evidence |
|---|---|
| Both new ADRs build nothing, supersede nothing and defer to gate 2 | ADR19:12-21, ADR20:12-23 |
| ADR 0020's matrix arithmetic is correct, and its winner is robust within its four options | Recomputed at weights 5/4/4/4/3/4: +28, +9, +15, +3, maximum 48. A re-score with added security and skills rows left Appium about 10 points ahead |
| ADR 0020's driver facts are accurate where checked | Idle-timeout units (seconds on iOS, milliseconds on Android); MJPEG default quality 25; excluding `visible` and `accessible` cut page source from about 2.1 s to 0.11 s locally |
| A dependency-inversion seam with an import-boundary check is the right hedge | An Appium 3 to 4 migration is already in beta |
| One OCR engine, no GPU, no PyTorch, no cloud vision | The alternatives that were checked (EasyOCR, docTR) hard-require PyTorch |
| Image matching never asserts text or amounts | Measured: `$1,250.00` against `$1,260.00` scores 0.972 with the chosen method |
| Pinning versions, model files and thread count is necessary | Same host, same settings: bit-identical on repeat. Thread count, optimisation level and library version each changed raw outputs |
| The default OCR models are bundled and run with the network blocked | rapidocr 3.10.0 wheel, Apache-2.0, includes a model licence file |
| The Airtest rejection is factually right | airtest 1.4.3 pins `numpy<2.0`, `opencv-contrib-python<=4.6.0.66`, `facebook-wda==1.5.0` |
| numpy and Pillow for frame differencing is sound and cheap | PNG decode and integer subtraction hashed identically on both architectures; about 70 ms per full frame |
| ADR 0018 tags its numbers, shows totals against its own direction, and discloses the statistical limits of E4, E7 and E8 | ADR18 matrix note and threshold column |

## 3. Cross-cutting findings

These change what the spike must do. Each was raised by at least two independent reviewers and survived a skeptic's check.

### X1. Shape B is never measured (critical)

- E4 authors and replays with "one existing runner" (ADR18:134). The candidate does not use Appium or WebDriverAgent.
- Appium appears only in an optional three-test arm on a remote device hub.
- ADR 0020 says it takes effect "after E4 measures replay stability and step latency" (ADR20:19). E4 records neither step latency nor WebDriverAgent stalls.
- ADR 0020's iOS flip trigger reads "more than 3% runner failures or more than 2 s median per-step overhead ... with Rule 2 active" from E4. No experiment has Rule 2 active.
- The rule that selects shape B is "E4 below 97% for reasons a custom runner would fix" (ADR18:156). Nothing tests that an Appium runner fixes them, and nobody is named to make that judgement.
- A circularity: ADR 0018 selects B when runner failures exceed 3%, and ADR 0020 flips iOS away from Appium at the same 3%.
- **Nuance:** the owner may name Appium with its tool server as the E4 runner. With the stated candidate, no Appium data is produced.

### X2. Cross-host determinism is asserted, and measurement contradicts it (critical for the wording, high for the design)

- ADR19:46 says ONNX CPU inference is "bit-identical across macOS/Linux for the same input". ADR19:88 promises "identical OCR/template output across laptop and CI".
- Measured today, arm64 against x86_64 on the same Mac, same pins, same PNG: most raw tensor elements differ. Template scores differ at about the sixth decimal for real matches.
- At decision level the picture is mostly good: in one test 1,120 of 1,120 recognition-only crops decoded to the same string. In another, 2 of 360 small low-contrast crops decoded differently, with confidence 0.85 to 0.95 on both hosts. A score guard band would not have caught them.
- A zero-variance template scored 0.0 on one architecture and 1.0 on the other. With four identical row icons, the best-match location differed by architecture.
- **The input is never the same.** iOS Simulator runs only on macOS. An Android emulator on an Apple-silicon laptop runs an arm64 image, and one on x86_64 Linux CI runs a different image.
- E6 asks for "a second host". A second identical Mac satisfies it and proves nothing about laptop-to-CI.
- **Limit of this evidence:** the x86_64 runs were under Rosetta, which exposes no AVX. A real Linux CI runner is a third numeric path that nobody has tested.

### X3. The owner answers that set the admissible shapes come last (critical)

- ADR18:46 says that with all six constraints in force only C and E are admissible.
- The first decision row says a real-device sign-off requirement excludes shape A.
- Q1 (real devices for sign-off) and Q8 (which constraints the owner can waive) are scheduled for gate 2, after three to five weeks of simulator work.
- If Q1 is yes, E4's replay work on a simulator-only runner is at risk. E1 to E3 and E7 stay informative.

### X4. Pixel settle is a decision nobody owns and no experiment measures (high)

- ADR19:53 names a "3-gate settle loop". It is defined nowhere in the three ADRs.
- ADR19:16-19 gates the whole ADR on E5 and E6. ADR19:96-97 says the settle tier "does not depend on E5/E6 and stands alone".
- ADR 0020 rules 3 and 4 presume pixel settle for plain shape B.
- No ADR compares pixel settle with what the drivers already do: XCUITest and UiAutomator2 idle waits and explicit waits, at zero build cost.
- The only threshold written down, 0.5% of pixels, cannot see a spinner. On a 1179 by 2556 frame, 0.5% is a 122-pixel square. A 40-pixel spinner changes 0.05%.
- A two-sample pixel gate costs at least half a second per step on iOS through the capture path rule 3 mandates.

### X5. "Appium 3" is not a pin (high)

- ADR 0020 names no versions.
- Since 2026-11-01 the default releases of the XCUITest, UiAutomator2 and Espresso drivers require Appium 4 beta. The Appium server's default is still 3.9.0.
- Which drivers an unpinned install gets depends on the host's Node patch level.
- The last driver lines for Appium 3 are XCUITest 12.22.8 and UiAutomator2 8.7.3. For Xcode 16 and iOS 18, upstream's fully supported XCUITest driver is 12.12.4.
- Perfecto offers Appium 2.19.0 and 3.6.0 on real devices, with 3.6.0 the default from 2026-11-15. It manages driver versions itself and does not publish them.
- So "one W3C client drives local and hub" (ADR20:140) hides a version split. The wire protocol is shared. Behaviour and available settings are not guaranteed to be.

### X6. ADR 0019's gate does not match ADR 0018's decision table (high)

- ADR 0018 runs E5 and E6 at over 5% blind. It builds pixel locators at over 15% blind, refused, with E5 and E6 passing. In the 5 to 15% band, tests stay manual unless the owner opts in, and only for a counted list.
- ADR19:17-18 takes effect at over 5% blind with E5 and E6 passing. It drops "owner's option", "counted list only" and "the worse platform decides".
- The index and the log state a third reading, over 15%.
- ADR19:80 allows the E6 probe on a different engine. ADR19:94-95 says E6 tests "this stack". ADR 0018 binds E6 to no engine.
- E5 needs 50 blind cases per platform. That needs roughly a 17 to 25% blind share, so the pixel-locator row may be unreachable by rule.

### X7. ADR 0018 and the surrounding files do not know the new ADRs exist (high)

- ADR 0018 section 3 still speaks of a later pixel-locator ADR with "its own evidence". ADR 0019 is that ADR, filed with none.
- Root `AGENTS.md`, the ledger and the draft spec's status line do not mention 0019 or 0020. An agent reading only `AGENTS.md` and ADR 0018 will not learn that they are not build instructions.
- The two new ADRs add at least ten assumptions with no row in ADR 0018's register and no experiment: settle effectiveness, cross-host identity, screenshot latency, WebDriverAgent stall rate, port sufficiency, OCR exact-read accuracy, and others.
- Lapse and "not pursued" rules are worded three ways across the three ADRs.

### X8. Unsourced numbers are back (high)

- ADR 0018 condition 4 requires every unmeasured number to be tagged. ADR 0019 has no tags. ADR 0020 tags only its scores.
- About a dozen figures in ADR 0020 and six in ADR 0019 have no source. Two are contradicted by measurement (section 6). Two are stale as of this week.
- "Owner-directed" appears in both ADRs, the index and the log. None records what the direction covered. This repeats the gap that ADR 0018's Q8 exists to close.

### X9. Gaps found by the completeness check (high to medium)

A final critic read the three ADRs against the list above and found points no reviewer had raised.

| ID | Severity | Gap |
|---|---|---|
| K1 | High | The charter keeps builds and screenshots out of the repository but writes the record in. The results file, the app and environment "by name", owner answers with a person's name, and which app protections were switched off all go under `docs/`. This repository has a remote on github.com; its visibility was not checked. Whether that is an approved place for those facts is not asked. |
| K2 | High | The data rule and Q4 name screenshots, UI trees and logs. They omit the manual-test text the authoring agent must read, and the authored flows it writes. Manual tests can contain internal URLs, account data and sometimes credentials. |
| K3 | High | "Outbound network blocked" on the replay job cannot be met as written. ADR 0020 requires the same replay to reach a remote device hub. Locally the runner must reach the driver server and the app must reach its test backend. The control has to be an allowlist, with a named enforcement point. |
| K4 | High | Plain shape B already needs a pixel check. It allows taps at an offset inside a located element, and condition 7 requires checking what is under the tap. For a control absent from the tree, only pixels can do that. E3 counts "relative position" as reachable, so these controls never count as blind and never trigger ADR 0019. |
| K5 | Medium | Raw spike evidence is deleted when ADR 0018 is accepted. ADRs 0019 and 0020 are accepted after that, on the same evidence. |
| K6 | Medium | ADR 0019 is gated on E5, a test of a vision model, although its replay stack uses no such model. A person can mark the few blind targets by hand at authoring. If Q4 allows only Copilot, E5 may be unrunnable and ADR 0019 would never take effect for an unrelated reason. |
| K7 | Medium | "Amber" has no stated consequence. Nothing says whether an amber run counts towards READY, towards E4's three green replays, or towards release sign-off. The draft spec treats it as a pass. |
| K8 | Medium | No experiment records how long a replay takes or how many simulators one host can run. Gate 2 cannot size the machines that shapes A, B and D need, and the matrix has no host-cost row. |
| K9 | Medium | The decision table has no benefit measure and no "stop the programme" row. The spike measures the three shares whose product is the automatable part of the suite. Nothing multiplies them or sets a floor. |
| K10 | Medium | E4 needs about 400 unattended logins from fresh installs. The credential rule allows only a person typing or the keychain and names no injection path. If each fresh install raises a new-device challenge, E4 cannot run unattended. |
| K11 | Medium | Icon templates, expected OCR strings and match thresholds have no home, no review rule and no place in the repair allowlist. A template is a crop of an app screen and carries a screenshot's data rules. |
| K12 | Medium | E6 needs 30 distinct targets and 30 look-alikes. The counted list of blind controls is unlikely to hold that many, and E6 has no small-sample rule. |
| K13 | Low | The stated reason for Python over Java is one-sided. The Python Appium client has shipped four majors since 2023, the latest in August 2026. Only the vision stack makes Python a hard requirement. |
| K14 | Low | ADR 0020 decides a driver seam that ADR 0016 already decided for Java, and cites neither it nor ADR 0017. Its matrix scores none of the three gated characteristics. |

**Where the critic defended the ADRs.** These points temper the findings above:

- Appium is the driver in shapes B, C and D, in the hub arm, and in the design of record. ADR 0020's core choice is the lowest-regret decision in the set. The criticism that its gate is in the wrong place is an argument to apply it more widely.
- The port is what makes the "Appium 3" staleness cheap to fix. The mistake is naming a major version in the title.
- The port's six methods are scoped to replay, settle and vision modules. Lifecycle operations belong to an interface the ADR has not written yet. Drop the number from the title; keep the import boundary.
- Rule 3's durable content is right: never run a pixel diff or OCR on lossy frames. Rewrite it as "lossless frames only, capture path chosen by measurement".
- ADR 0020's flip triggers have numbers. Recording a numeric exit before the data exists is good practice. The fix is to add the measurements, not remove the triggers.
- ADR 0019 before E6 is defensible as pre-registration: it fixes the candidate before the data is seen and states what failure means. Relabel it as the registered E6 candidate.
- Several ADR 0019 criticisms are really about ADR 0018's inputs, which ADR 0019 carried faithfully: the uniqueness rule and E6's look-alike bar.

## 4. Findings by ADR

Severity is after the skeptic's check.

### 4.1 ADR 0019 — local vision stack

| ID | Severity | Finding |
|---|---|---|
| V1 | High | Template matching cannot tell a dimmed or disabled icon from an enabled one. A light-mode template on a dark-mode screen peaked at 0.21. A 2% change in screen scale dropped an exact match from 1.00 to 0.957 and raised the count of positions at or above 0.8 from 2 to 8. E6's single threshold does not fit this behaviour. |
| V2 | High | "Exact OCR string match" is undefined. Measured in recognition-only mode: bullet masks never read exactly (0 of 32), spaces between digit groups drop, `O`/`0` and `l`/`I` collapse. 28 of 75 wrong reads scored 0.95 or higher, so confidence does not flag them. |
| V3 | High | The OCR operating mode is unpinned, and it changes everything. Recognition-only on a tight crop took 16 to 36 ms and read 480 of 480 amounts exactly. The default detect-classify-recognise pipeline took 0.4 to 1.5 s per crop and split or dropped amounts depending on crop shape. The ADR's "30 to 180 ms" holds only for the first mode. |
| V4 | High | "Permissive licences" and "five packages" are wrong as written. The install closure is 20 distributions. The macOS arm64 OpenCV wheel bundles a GPLv3 FFmpeg build; the Linux wheel's is LGPL. For an internal, undistributed tool this is an approval and scanner question, not a breach. |
| V5 | Medium | Misread rate depends on glyph size: 16% at 17 px or below against 2% at 20 px or above, on synthetic crops. No minimum glyph height is set, so the pinned display scale matters. |
| V6 | Medium | "Model-free" is inaccurate. The OCR step runs three neural networks. ADR19:59-61 already narrows the exclusion to LLM and VLM imports, so this is a wording gap. The open question is whether the bank's model governance covers a local OCR network in release evidence. |
| V7 | Medium | The pin list is incomplete: no version bounds except rapidocr 3.10.0, no optimisation level, no inter-op thread setting, no choice between OpenCV 4 and 5. An unbounded resolve selects OpenCV 5.0.0.93. A thread count above the host's CPU count is silently ignored. |
| V8 | Medium | The library's per-call flags are sticky: passing a flag to one call changes the engine object for later calls. Results then depend on call order. |
| V9 | Medium | Non-default models are fetched at run time from an external model host. The bundled default avoids this. The ADR does not say which model is pinned. |
| V10 | Medium | "Search is always scoped inside a located element's region" has no answer for blind controls with no located parent, such as canvas or full-screen web content. E3 does not record whether a blind control has one. |
| V11 | Medium | The uniqueness rule is ambiguous. It does not say uniqueness is proven at authoring and the scoped search runs at replay. As written it excludes legitimately repeated row icons. |
| V12 | Medium | Screens that block screenshots are handled for settle only. OCR steps, icon steps and assertions on those screens are not addressed. |
| V13 | Medium | The alternatives table omits the serious options: driver-native waits, asking for identifiers, a character allow-list (which the rejected Appium OCR plugin has and rapidocr lacks), and Apple's OCR for iOS-only replay. |
| V14 | Medium | No trade-off matrix, no business justification and no losing-option trade-offs, which the ADR rules require. |
| V15 | Low | The "~0.95 similarity" figure is an SSIM number from the earlier review, quoted for a different algorithm. The cited plugin version is stale (4.1.1; current is 5.0.2). Size figures are right for macOS and about 27% low for Linux. |

### 4.2 ADR 0020 — Appium 3 behind a device-driver port

| ID | Severity | Finding |
|---|---|---|
| D1 | High | Rule 3 may point the wrong way on iOS. Measured locally, a WebDriver full screenshot took about 80 ms. The mandated `simctl` capture took 190 to 520 ms. The Node proxy added nothing measurable. Android and the MJPEG stream were not measured. |
| D2 | High | The six-method port expresses 4 of the draft spec's 15 operations and none of ADR 0018 condition 10's lifecycle operations. It has no install, reset, scroll, back, alerts, deep links or biometrics. Existing drivers expose 12 to 20 calls. It is not built in the spike, so it cannot mislead a measurement. It does understate build size. |
| D3 | High | The matrix gives the winner no negative cell. Criterion 1 does not discriminate between three options. Speed is counted twice. There is no row for security approval, flake or team skills. The option "reuse an adopted runner's maintained native drivers" is missing; it is option C without its two negatives. |
| D4 | High | The Android flip trigger skips a cheaper step. Since driver 8.4.0, UiAutomator2 has a setting that maps Compose test tags to resource ids from outside the app, off by default. With it off, E3's blind share may be inflated and wrongly trip the 15% line. |
| D5 | High | No criterion or consequence covers bank approval of the Node toolchain. Measured footprint: about 320 npm packages for the server and two drivers, about 690 for the authoring tool server, one post-install script, floating transitive versions unless a lockfile is committed. |
| D6 | High | Rule 2 bans the cheapest tree read. A lean page source took about 0.1 s, less than one element query at 0.15 s. Upstream documents slow element search as its own problem with the same cause, so the stall can survive rule 2. The "3 to 8+ s on 50+ nodes" figure is unsourced; a local screen with 83 to 148 nodes took 0.8 to 2.1 s. |
| D7 | Medium | Tap time is governed by a setting the ADR names but gives no value. Median tap was 917 ms at defaults and 456 ms with the idle wait at zero. Zero removes the driver's own wait for idle, which the settle check would then have to replace. |
| D8 | Medium | Default screenshots are lossy on one Appium-3 driver version and lossless on another. On 12.12.4 about 0.5% of pixels were off by more than 8 levels, right at the settle threshold. An anchor captured under one version will not match pixel-for-pixel under the other. |
| D9 | Medium | MJPEG at quality 85 is not a safe line. It still changes about 0.5 to 1% of pixels noticeably. The Android stream defaults to half resolution at quality 50, and the compliance check covers iOS only. |
| D10 | Medium | Rule 3's capture tools exist only where the simulator is hosted. A Perfecto-hosted simulator is a remote hub under rule 4. "Pixel steps are simulator-only" really means "local simulator on the pinned host class only". |
| D11 | Medium | The Context adds physical iPhone and physical Android as targets and criterion 4 weights them, ahead of ADR 0018's trigger. A black-box `.ipa` on a locally attached iPhone needs WebDriverAgent signed with a development team, a provisioning profile, and Developer Mode on the device. None of that is recorded. |
| D12 | Medium | The WebDriverAgent churn argument against option B is overstated. Version 17 shipped on 2026-11-11. Most of those majors break the Node wrapper, not the HTTP interface a direct client would use. Appium's own drivers shipped six majors each in the same window. |
| D13 | Medium | The Espresso trigger is unchartered: no experiment id, time box, owner or pass bar. The driver re-signs the app with a debug certificate by default, so the real condition is "the QA build still runs after re-signing". |
| D14 | Medium | "appium-mcp compatible" scores `++` without its packaging facts. In local mode it embeds its own Appium and drivers at floating ranges, so the authoring driver can differ from the pinned replay driver. Its built-in test generator outputs Java. |
| D15 | Medium | Two capture paths gave different frames of the same static screen, in the Dynamic Island and home-indicator bands. Region diffs must exclude both, and a bundle should use one capture source. |
| D16 | Medium | Session start cost is absent: 118 s for the first session and 15 to 18 s after, measured locally. E4 requires a fresh install before each of 200 replays per platform. |
| D17 | Low | Option letters A to D collide with ADR 0018's shapes A to E. Web views are never mentioned. |

### 4.3 ADR 0018 — spike charter, third pass

| ID | Severity | Finding |
|---|---|---|
| S1 | High | E1 wires another team's delivery date to a shape verdict. "No installable build by working day 5" selects shape C. A late build is a calendar fact, not evidence that simulators are unviable. |
| S2 | High | Shape C leads the totals on cells nothing in the spike can fill. Its security cell says "Copilot only" with no pending mark, although C also sends page source and screenshots to a model. The hub arm that would measure C has no threshold, so no result can fail it. |
| S3 | High | E4's 97% rule is ambiguous. It does not say how mixed failure causes are scored, or what happens if only four of ten tests are authored. The authoring funnel that tests H11 has no threshold. |
| S4 | High | The time box counts from the day E1 passes, but E4 cannot start until the Q4 approver answers, and the clock does not pause. If the answer is "Copilot only", note that the Copilot policy for tool servers is disabled by default on business plans. |
| S5 | High | E2's "near half" band (36 to 64%) contradicts the hard 50% line the decision table uses. Its eligibility criteria are to be written at sorting time, after the data is seen. |
| S6 | High | Day 0 cannot be validly recorded yet. About fifteen inputs are unnamed and six terms have no operational definition: export fields, eligibility criteria, sampling method, tree-dump tool, reset, fresh install. |
| S7 | High | E3 does not name the tool, driver version or settings that dump the tree. The blind share depends on them. It also has no minimum sample size. |
| S8 | Medium | The stop-loss fires on an average over tests 6 to 10, which exists only after all ten are authored. The time-box clause is the only real stop. |
| S9 | Medium | The lapse date is reachable for the signature, not for the start inputs. Day 0 needs input from at least four other parties in about 19 working days. |
| S10 | Medium | The decision table has four collisions. One example: a passing platform may continue (row 4) against "the worse platform decides". |
| S11 | Medium | E6 states no statistical bound, uses one threshold for two different techniques, and may not find 30 icon targets in a 20-test sample. It is also held behind Q4 although, with a local stack, it sends nothing off the host. |
| S12 | Medium | E7 does not say whether ten defects means ten per platform. A suite that truly catches 80% of defects passes "9 of 10" fairly often by luck. |
| S13 | Medium | The largest recurring cost, breakage on a new build, is not measured. One replay of the authored tests on the next build would give a first number. |
| S14 | Medium | The data rules cover models but not the candidate runner's own cloud and telemetry paths. Its tool server exposes cloud-upload tools, and its command line collects analytics unless switched off. |
| S15 | Medium | The elapsed-time ceiling is understated. The charter's own boxes allow up to 40 working days to a decision, before any wait for Q4. |
| S16 | Low | The index says nineteen conditions; ADR 0018 lists eighteen, because number 9 was moved without a note. "E3" and "E4" also name risk-report facts in the constraints table. |

## 5. Where the first-pass findings were wrong or overstated

119 findings went through a refutation pass. 72 were confirmed as written, 47 were corrected, none was refuted outright. The corrections that matter:

- **Cross-architecture output is mostly the same at decision level.** The claim "bit-identical" is false; "the decoded text usually agrees" is true. The remaining risk is small, real, and concentrated in small or low-contrast text.
- **ADR 0019's 5% trigger is not invented.** It is ADR 0018's trigger for running E5 and E6. The mismatch is "automatic effect" against "owner's option".
- **The licence point is an approval question, not a breach.** GPL terms bite on distribution.
- **The six-method port cannot mislead the spike,** because the spike builds no port.
- **Maestro's drivers are not a drop-in for option C.** Its driver protocol is internal with a JVM client, and it cannot reach physical iPhones or Perfecto.
- **The Rule 3 measurement is one loaded Mac and Apple's Settings app,** not the bank app. It shows the rule is unproven, not that the reverse is proven.
- **ADR 0019 does not formally breach condition 4,** which governs ADR 0018's own text. It repeats the pattern condition 4 was written to stop.
- **Writing the two ADRs early is defensible** as banked preferences. The defect is their "We will" voice and the missing cross-references.

## 6. Facts established on 2026-11-14

Desk research used primary sources fetched today. Local measurements used one Apple-silicon Mac under load, an iOS 18.0 simulator, Apple's Settings app, and synthetic rendered images. **No Android measurement exists**, because the host has no Android SDK. Treat every local number as indicative.

### 6.1 Vision stack

| Question | Finding |
|---|---|
| Is OCR output identical across CPU architectures? | No at tensor level. Decoded text agreed in most tests and differed on 2 of 360 hard crops. Real Linux x86_64 is untested. |
| Is OCR output stable on one host? | Yes: bit-identical on repeat with fixed versions and settings. Thread count, optimisation level and onnxruntime version each change raw outputs. |
| How fast is OCR on a crop? | Recognition-only: 16 to 36 ms. Default pipeline: 0.4 to 1.5 s, about 1.2 to 1.5 s at one thread. |
| Can OCR read amounts exactly? | Recognition-only on a tight crop: 480 of 480 across 15 strings, 4 fonts, 4 sizes, light and dark. Loose crops and the default pipeline split or drop them. |
| What does it misread? | Bullet masks, spaces between groups, `O`/`0`, `l`/`I`, `$` as `5` or `S`. The bundled model has 18,708 character classes and no allow-list. |
| What does the install contain? | 20 distributions. 112 MB of wheels on macOS arm64, 146 MB on Linux x86_64, about 290 MB installed. |
| Licences? | rapidocr 3.10.0 and its bundled weights: Apache-2.0. OpenCV wheel on macOS arm64 bundles GPLv3 FFmpeg; Linux bundles LGPL. |
| Does it need the network? | Not with the bundled default models. Other models download at run time. |
| Current versions | rapidocr 3.10.0 (2026-10-08). onnxruntime 1.32.0 (uploaded 2026-11-13; macOS 14+ arm64, Python 3.11+). OpenCV has a 4.x and a 5.x line. |
| Template matching limits | Not scale-invariant. Blind to dimming. Fails across themes. Degenerate on flat templates. Amount pairs score about 0.97. |
| Is frame differencing deterministic? | Yes for PNG decode and integer subtraction. Twelve idle simulator frames were byte-identical; the status-bar clock changed 0.085% of pixels. |

### 6.2 Driver layer

| Question | Finding |
|---|---|
| Current Appium | Server 3.9.0 stable (2026-10-27); 4.0 in beta. Default drivers have required Appium 4 beta since 2026-11-01. Python client 6.1.6. |
| Last Appium-3 driver lines | XCUITest 12.22.8, UiAutomator2 8.7.3. For Xcode 16 and iOS 18 the fully supported XCUITest driver is 12.12.4. |
| WebDriverAgent | Version 17.0.0 on 2026-11-11, moved into a monorepo. Seven majors from v9 to v16 was accurate until then. |
| Perfecto | Real devices: Appium 2.19.0 and 3.6.0, default 3.6.0 from 2026-11-15. Virtual devices: 3.0 to 3.9. Driver versions unpublished. Android sessions bypass the Appium server unless a capability is set. |
| Screenshot cost, iOS simulator | WebDriver full frame about 80 ms. Element screenshot about 200 ms. `simctl` 190 to 520 ms. |
| Page source cost, iOS simulator | Default: 0.8 to 2.1 s at 83 to 148 nodes. With `visible` and `accessible` excluded: about 0.1 s. One element query: 0.15 s. |
| Tap cost | 917 ms at defaults, 456 ms with the idle wait at zero. |
| Session start | 118 s first time, 15 to 18 s after. |
| Compose controls | UiAutomator2 can map Compose test tags to resource ids from outside the app since 8.4.0. Off by default. Probably absent on the Perfecto hub. |
| Espresso driver | Needs server and app to share a signature. By default it re-signs the app with a debug certificate. |
| Authoring tool server | An Appium-organisation project, Apache-2.0. Embeds its own drivers in local mode. Generator outputs Java. |
| Candidate runner for E4 | Needs Java 17+. Lists Android API levels 29 to 34. Still no physical iPhone. Its tool server exposes cloud tools. |
| Copilot | Token-metered since 2026-06-01. Tool-server policy disabled by default on business plans. |
| This workstation | Java 11, Node 22.14.0, Xcode 16.0, no Android SDK. It cannot run the E4 candidate today. |

## 7. Recommended changes before gate 1

None of these needs code. All three ADR files are untracked, so every change is still free of history.

**To the spike charter (ADR 0018)**

1. **Add a small Appium arm.** Three tests, 20 replays each, on a local simulator, authored once into a flat throwaway script. Record per-step latency, page-source and screenshot cost, session start, and failure causes. Rule out building anything reusable: no test format, no port, no locator ladder. Without it, ADR 0020 has no data to be accepted or flipped on.
2. **Move Q1 and Q8 to gate 1.** Ask Q4 at gate 1 too; its answer is still only required before E4. Stop the clock while waiting for the Q4 approver.
3. **Split the E1 outcome.** "Build supplied and login fails" is a technical fail. "No build by the app team's own committed date" pauses the clock and selects nothing.
4. **Make E4 scorable.** Define the pass rate, how an unauthored test counts, a funnel threshold for H11, and per-test reporting. Say whether a test is authored once or once per platform.
5. **Fix E2 and E3 before the data is seen.** Agree eligibility criteria with the QA lead as a gate 1 attachment. Name the tree-dump tool, driver version and settings for E3, and run the Compose tag mapping both on and off. Record glyph height and whether each blind control has a located parent.
6. **Bind E6 to the ADR 0019 stack and to a different host class.** Use separate thresholds for OCR and icons. Add an exact-read stratum for OCR and a small settle probe, or state that settle is unmeasured. Let E6 run before Q4, since nothing leaves the host.
7. **Give the hub arm a threshold and an explicit Appium version.** The hub default changes on 2026-11-15.
8. **Add a gate 1 checklist and a one-page spike protocol** that defines the six undefined terms. Freeze the matrix weights at gate 1. Pre-register which failure classes point to which shape, and who classifies.
9. **Cover the runner's own data paths:** cloud tools blocked, analytics off.
10. **Replay once on the next build** if one arrives, to get a first drift number.
11. **Re-cost the time box** and restate the ceiling honestly.
12. **Add a Status bullet** saying ADRs 0019 and 0020 are preferences for shape B, are not evidence, and fall with ADR 0018. Add their assumptions to the register.

**To ADR 0019**

13. Replace "bit-identical across macOS/Linux" with: pixel steps replay only on the host class they were authored on, unless E6 passes on that exact pair.
14. Pin the operating mode: recognition-only on a tight crop. Define exact match: normalisation, confusable characters, masks, minimum glyph height. Expected strings come from the manual test, not from what OCR read.
15. Complete the pin list: the full closure in a lockfile, model hash, both thread settings, optimisation level, OpenCV major. Reword the licence sentence.
16. Decide who owns pixel settle. Define the three gates, compare them with driver-native waits, and resolve the contradiction between Status and Consequences.
17. Align the gate with ADR 0018: owner's option, counted list only, local simulators only.
18. Add the missing template parts and tag every number.

**To ADR 0020**

19. Replace the title's pin with a version table that has a local column and a hub column, including Node.
20. Rewrite rule 3 as "measure first": default to one WebDriver full frame cropped on the host, one capture source per bundle, both system-chrome bands excluded.
21. Rewrite rule 2 to allow one lean page source per step for uniqueness, absence and under-tap checks.
22. State the port's real operation list, or stop calling it six methods.
23. Tie both flip triggers to the Appium arm. Put the Compose tag-mapping setting before Espresso.
24. Move physical devices out of the Context, or record what they require. Add a security and supply-chain row.
25. Rename the option letters, and record what the owner direction covered.

## 8. Decision register

### 8.1 The minimum set

The critic reduced the full register to the decisions that block the spike, in order. The first five can each be settled with one message this week.

| # | Who | Blocks | Decision |
|---|---|---|---|
| M1 | Owner, with whoever signs a release | Gate 1 | Does sign-off need real devices, and which of the six constraints can the owner waive alone? (Q1 and Q8, pulled forward.) |
| M2 | App team | Gate 1 | Which app is the subject, who is the contact, and can they supply a simulator build and an emulator build with protections off, by what date? Would they add identifiers to a counted list? |
| M3 | Infrastructure | Gate 1 | Which Mac is the spike host, who are the spike lead and the independent second person, and may that host hold a protections-off build and install the simulator runtime, Android tools, Node.js and a JVM? |
| M4 | QA lead | Gate 1 | What is the manual-test export (system, format, fields, count), from which population is the sample drawn, and what are the written criteria for eligible, needs a real device, and retire? |
| M5 | Security or approver | E4 | Which model endpoints and coding agents may receive manual-test text, screenshots, UI trees, logs and authored flows? May a third-party tool server be connected? Who is the named approver? (Q4, widened; ask now.) |
| M6 | Owner | Gate 1 | Charter text: which runner and version E4 uses, whether a local Appium arm is added, whether the hub arm is mandatory, and which tool, settings and rubric E3 uses. |
| M7 | Owner | Gate 1 | Are thresholds, matrix weights, the 97% counting rule, the stop-loss and a total budget ceiling frozen at gate 1? Is a programme-stop row added? |
| M8 | Owner | Gate 1 | Are ADRs 0019 and 0020 decisions awaiting acceptance, or registered candidates for E6 and the Appium arm? Which blind-share trigger applies? Is pixel settle part of plain shape B? |
| M9 | Owner | Gate 1 | Is the lapse rule split into a gate 1 date and a later day 0 date? Where do the results file and Notes keep bank-identifying facts? |
| M10 | App team | E4 | How is a test account reset? Does a fresh install trigger device registration or a one-time passcode? How do credentials reach about 400 unattended replays? |
| M11 | Owner | E4 | Which exact versions are pinned for the E4 runner, the Appium server, both drivers and the Python client, and are they installable from the bank's mirrors? |

### 8.2 The full register

111 entries, merged from 214 raised by the reviewers. 17 are fully answered, 36 are partly answered (the facts are in hand but a decision or a bank-specific confirmation is open), and 58 are open. "Blocks" says what the entry holds up: gate 1 (the go-ahead for the spike), E4 (the first experiment that sends app screens to a model), gate 2 (acceptance), or only an ADR's wording. Answers marked "Partly" and all local measurements carry the limits stated in section 9.

### Owner decision

| # | Blocks | ADR | Question | Answer or cheapest way to get it |
|---|---|---|---|---|
| 1 | Gate 1 | 0018, 0020 | Does release sign-off require execution on real devices (Q1), who signs releases, and what evidence do they accept today? | Ask/do: One written question to whoever signs releases, QA lead copied; ask for the last sign-off record; record in ADR 0018 Notes. |
| 2 | Gate 1 | 0018 | Which of the six constraints of record can the owner waive alone, and which need security, audit or the release authority (Q8)? | Ask/do: Owner marks each row of the ADR18:37-44 table 'mine to waive' or names the approver; ten to thirty minutes. |
| 3 | Gate 1 | 0018, 0019, 0020 | What exactly did the owner direct on 2026-11-14: was the Java constraint waived and Python and simulators-first accepted, or is that conditional on gate 2? | Ask/do: One dated sentence in each ADR's Notes in the owner's words, or relabel as 'agent-drafted, awaiting owner review'. |
| 4 | Gate 1 | 0018, 0019, 0020 | Does gate 1 approve ADR 0018 alone, or also the thresholds and flip triggers that ADRs 0019 and 0020 add? | Ask/do: One line in ADR 0018 Notes: 'gate 1 covers ADR 0018 only; 0019/0020 thresholds are hypotheses', or the reverse. |
| 5 | Gate 1 | 0018, 0020 | Is a local Appium measurement added (an E3 timing probe, or 3 to 5 of the E4 tests) so ADR 0020's triggers and latency claims are measured? | Answered: Partly. As chartered, E4 measures neither step latency nor WebDriverAgent stalls (ADR18:134; both words occur zero times in ADR 0018). Sizing data from this Mac on Apple's Settings app: find 170 ms, rect 85 ms, screenshot 82 ms, page source 1.4 s, session start 15-18 s. Whether to add the measurement is the owner's call. |
| 6 | Gate 1 | 0018, 0019, 0020 | Which tool, driver version and settings dump the UI tree in E3 on each platform, and what is the written rubric for 'blind'? | Answered: Partly. Recommended: Appium at pinned drivers; Android UiAutomator2 driver 8.4.0+ with mapTestTagToResourceId=true and snapshotMaxDepth 70; iOS snapshotMaxDepth 50 raised toward 62 (one reviewer says 62 outright); if Maestro runs E4, also dump with `maestro hierarchy` and report both. Proposed rubric: blind only if blind in both. The owner must still write it into the charter. |
| 7 | Gate 1 | 0018 | Who is the spike lead, and who is the second person who labels E3 and E5, seeds E7 and E8, and classifies E4 failures? | Ask/do: Two names in Notes (a QA engineer for about three days), or record the separation as waived and the results weaker. |
| 8 | Gate 1 | 0018, 0020 | Is the E4 hub arm on the incumbent device cloud mandatory or optional, decided at gate 1 alongside E8 and any shape B arm? | Ask/do: Three yes/no lines in Notes at gate 1, after Q1 and hub access are answered. |
| 9 | Gate 1 | 0018 | Are the matrix weights, and any E1-E8 threshold the owner wants changed, frozen at gate 1 before results exist? | Ask/do: One Notes line: 'weights as written, frozen on <date>', or the changed values. |
| 10 | Gate 1 | 0018, 0019, 0020 | Does the 2026-12-11 lapse date stand, and should it be split into a gate 1 date and a later day 0 date? | Answered: Partly. Computed: 20 working days from 2026-11-16 to 2026-12-11 (19 with US Thanksgiving; one reviewer said a flat 19). Day 0 on 2026-12-11 gives E1 deadline 2026-12-18, first box end 2027-01-12, second box end 2027-01-26, gate 2 request due 2027-02-09. Keeping or re-dating is the owner's call. |
| 11 | Gate 1 | 0018 | Which app is the spike's subject, which platform goes first if only one build arrives, and how representative is it of the others? | Ask/do: Owner names the app in Notes with one sentence on why; favour the team that answers the questionnaire fastest. |
| 12 | Gate 1 | 0018, 0019, 0020 | Must E6 test exactly the stack ADR 0019 pins (not the Appium images plugin), on one named capture path, and must a B arm use ADR 0020's Appium version? | Answered: Partly. The plugin is feasible (@appium/images-plugin 5.0.2, 2026-10-27, Appium 3) but runs OpenCV 4.5.5 in WebAssembly, so its scores are not evidence for native opencv-python, and its find-by-image cannot be scoped to a tree-located element. ADR19:80 invites a different engine; ADR 0020 rule 3 allows three capture sources. The owner still decides. |
| 13 | Gate 1 | 0018, 0019 | In the 5-15% blind band with identifiers refused, do E5 and E6 run, and does a pass unlock ADR 0019 or do the tests stay manual? | Ask/do: One sentence added to ADR 0018 row 158 and mirrored in ADR 0019 Status. |
| 14 | Gate 1 | 0018 | Where do spike code, builds, screenshots and the ten authored tests live, and is that machine bank-managed? | Ask/do: Name the host and directory in Notes once security has said which machine may hold the build. |
| 15 | Gate 1 | 0018 | What is the spike's total ceiling in person-days and model spend, including any second time box, and who holds the budget? | Ask/do: One number for days and one for dollars in Notes, with a named budget holder. |
| 16 | Gate 1 | 0018 | What are the written definitions of simulator-eligible, needs-real-device, retire, 'control' and 'blind', fixed before the export is opened? | Answered: Partly. Draft from memory only, unverified: needs a real device if it depends on camera capture, NFC or wallet, SMS or call passcode with no bypass, hardware attestation, Bluetooth, carrier state or device performance; biometrics, push, location, deep links and dark mode usually work on simulators; add 'cannot tell until E1'. App team and QA lead must correct it. |
| 17 | Gate 1 | 0018, 0019, 0020 | Is a rehearsal of the E3/E4/E6 harness on an open-source app authorised before gate 1, and under which guards against it becoming the product? | Ask/do: Notes line: authorised or not, cap of two or three days, work outside the repo, both runner arms or neither, numbers excluded from results. |
| 18 | Gate 1 | 0018, 0019 | What does 'second host' mean in E6, which machine is it, is it provisioned, and which target types must E6 include? | Ask/do: Owner amends the E6 row and names the host in the gate-1 start inputs. |
| 19 | Gate 1 | 0018, 0019 | Is the E6 threshold global or per template, and are the 50 attempts fresh captures? | Answered: Partly. Score fall-off is template-specific (at 4% scale an outline eye scored 0.897, a chevron 0.963) and repeats on one image are bit-identical. Recommendation: per-template thresholds, fresh launch and capture per attempt. Cost: 1,500-2,250 launches per platform, 12-19 machine hours at 30 s each. The owner still has to change the charter. |
| 20 | E4 | 0018, 0020 | Which existing runner, at which pinned version, does the owner name for E4: Maestro, or Appium through its tool server with scripted replay? | Answered: Partly. Candidate facts: Maestro CLI 2.12.1 (2026-11-02), Apache-2.0, needs Java 17+; runs on simulators, emulators and physical Android; 'Physical iOS devices are not yet supported'; not on the incumbent hub; ships `maestro mcp` with cloud-upload tools; has assertScreenshot but no text-recognition or image locator. The owner still has to name the runner. |
| 21 | E4 | 0018, 0020 | Which Appium line and exact versions does the spike pin (Appium 3.9.0 with the last Appium-3 drivers, or Appium 4 beta), and what triggers a re-check? | Answered: Partly. Recommended: appium 3.9.0, uiautomator2-driver 8.7.3, Appium-Python-Client 6.1.6; xcuitest-driver 12.12.4 (WDA 16.12.8) on this Mac's Xcode 16.0, or 12.22.8 (WDA 16.17.7) on Xcode 26+ (other reviewers pinned 12.22.8 unconditionally). Appium 4 is beta only (4.0.0-beta.8, 2026-11-13, Node 22.22.2+); the hub tops out at 3.6.0. Install by explicit version with a lockfile. |
| 22 | E4 | 0018 | Should the spike try the third-party runner that replays the same YAML flows over an Appium endpoint, before hand-authoring Appium tests for the hub arm? | Answered: Partly. devicelab-dev/maestro-runner: Apache-2.0 (prebuilt device drivers free but not open source), 529 stars, drivers for UIAutomator2, WebDriverAgent (physical iPhones need --team-id) and Appium. Listed clouds are BrowserStack, Sauce Labs, LambdaTest and TestingBot; the incumbent hub is not listed. The 'no parallel runs with Appium' claim is unverified. All claims are the vendor's own. |
| 23 | E4 | 0018 | What counts toward the 60 human minutes in the stop-loss: authoring only, or also review, data set-up and reruns? | Ask/do: One sentence added to the charter; log time with a stopwatch sheet per test. |
| 24 | E4 | 0018, 0019, 0020 | Is pixel settle part of baseline shape B, what exactly is the settle check, and what measurement would justify it? | Answered: Partly. ADR 0018's shape B excludes pixels; ADR 0020 rules 3-4 and ADR 0019 assume them. Three gates are implied (structural anchor, rect stability, multi-frame pixel diff); parameters exist only in the on-hold spec (two samples 150 ms apart, under 0.5% change). One simctl capture took 200-524 ms, so 150 ms is unachievable there. No experiment measures settle. |
| 25 | Gate 2 | 0018 | Does the owner want E8, the triage confusion matrix, run in this spike? | Ask/do: Yes/no in Notes at gate 1. |
| 26 | Gate 2 | 0018, 0020 | Are physical iPhones reached only through the incumbent hub, or also on a locally attached device bench? | Answered: Partly. Local needs WebDriverAgent signed with an Apple development team, Developer Mode, a root-started tunnel for iOS 18+ and an .ipa provisioned for the device. Perfecto needs iOSResign=true (replaces the signature, removes entitlements such as push) or cloud device UDIDs in the provisioning profile. ADR 0018 never chartered the local work. The decision is open. |
| 27 | Gate 2 | 0020 | Do bundles carry native selector strings (predicate, class chain, UiSelector) or a neutral selector schema compiled by the adapter? | Ask/do: Decide after E3 shows which selector kinds the app's controls need; record as input to the shape-B spec revision. |
| 28 | Gate 2 | 0019, 0020 | What approval thresholds route an ADR to someone other than the owner? | Answered: Partly. No approval-criteria file exists for this project: docs/architecture/adrs/common is empty (checked 2026-11-14). ADR 0020 touches security (new toolchain) and cross-team (app team) thresholds. The thresholds themselves are the owner's to set. |
| 29 | Gate 2 | 0019 | If the licence review rejects the OpenCV wheel, is the fallback a source build without FFmpeg, or dropping rapidocr and calling the recognition model directly? | Ask/do: Wait for the licence ruling; if rejected, a half-day spike decoding PP-OCRv6_rec_small output with numpy only. |
| 30 | Gate 2 | 0018, 0019 | Per platform, on which host class are pixel-step tests authored and on which are they replayed? | Ask/do: One decision recorded in ADR 0018 Notes once the CI host specification is known. |
| 31 | Gate 2 | 0018, 0019 | Does 'no model on the replay path' exclude only LLMs and VLMs, and does model governance cover a local OCR network used in release evidence? | Ask/do: One sentence from the owner, then one question to the model-risk or QA governance contact. |
| 32 | Gate 2 | 0018, 0019 | Should E6 include a comparison arm: Tesseract with a character whitelist, Apple Vision for iOS, or the plugin lookup with a client-side crop? | Answered: Partly. Desk facts: iOS replay only runs on macOS, so Apple Vision would not break per-platform identity; @appium/images-plugin is 5.0.2 (not the 4.1.1 ADR 0019 cites) and accepts client-cropped images; appium-ocr-plugin 0.3.0 uses Tesseract.js, peers on Appium 3 and has an ocrValidChars allow-list. Spending spike time is the owner's call. |
| 33 | ADR text | 0018, 0019, 0020 | Are ADRs 0019 and 0020 decisions awaiting acceptance or deferred candidate records, and does 'takes effect' need a separate explicit acceptance at gate 2? | Ask/do: Choose the wording for both Status lines and the AGENTS.md paragraph in one editing pass. |
| 34 | ADR text | 0018, 0020 | Will the driver options in ADR 0020 be relabelled so they do not reuse ADR 0018's shape letters? | Ask/do: Approve word labels or DR-1 to DR-4 in one editing pass with the other fixes. |
| 35 | ADR text | 0018, 0020 | Should ADR 0020's matrix add 'reuse an existing native runner's drivers' as an option, and how does that relate to ADR 0018 shape A? | Answered: Partly. Maestro (Apache-2.0, cli-2.12.1) drives iOS through its own XCTest runner over HTTP and Android through an instrumentation app over gRPC, but the protocol is internal and the client is JVM, so it is not a Python library; no physical iPhones or Perfecto. Trailblaze (Block, Apache-2.0) replays without a model on emulators and simulators. The owner decides. |
| 36 | ADR text | 0018, 0019 | Is template uniqueness judged inside the anchor region or across the viewport, with what suppression radius and margin, and are repeated row icons allowed? | Answered: Partly. Three identical row chevrons give three peaks at 1.0, so viewport-wide uniqueness rejects them; a unique icon gives 1.0 then 0.30. With four identical icons the best match was y=260 on arm64 and y=60 on x86_64 from identical input, so allowing repeats makes the tapped target host-dependent. The rule is the owner's; the margin needs E6. |
| 37 | ADR text | 0018, 0019 | If E6 fails or shape A is chosen, does any part of ADR 0019 survive, and under which record? | Ask/do: One line in ADR 0019 Status: settle moves to the shape-B spec; ADR 0019 lapses if E6 fails or shape A or C wins. |

### App team

| # | Blocks | ADR | Question | Answer or cheapest way to get it |
|---|---|---|---|---|
| 38 | Gate 1 | 0018, 0019, 0020 | What share of screens on each platform is SwiftUI, UIKit, Compose, Views, web view, React Native or Flutter? | Ask/do: One questionnaire line to the app-team lead; a rough percentage per platform is enough. Class names in the E3 dump confirm it. |
| 39 | Gate 1 | 0018, 0020 | Which CPU ABIs does the QA Android build contain, and is it minified, debuggable and re-signable with a shared keystore? | Ask/do: Add to the build request, or run `aapt2 dump badging` and list `lib/` on any QA APK. |
| 40 | Gate 1 | 0018 | Does a simulator and emulator build already exist in the app team's pipeline, which protections does it switch off, and by what date will they deliver it? | Ask/do: Ask the app-team lead whether developers run the app in a simulator and emulator today; ask for the CI job name. |
| 41 | Gate 1 | 0018 | What counts as a 'known-bad state', which method (defect build, test data, response stub) can the team deliver for ten cases, and how long does each take? | Ask/do: Agree the definition in the protocol page; ask which of the three methods is cheapest for the team and by when. |
| 42 | Gate 1 | 0018, 0019, 0020 | Would the app team add identifiers (or expose Compose test tags as resource ids) for a counted list of controls, with what lead time, approver and answer deadline? | Ask/do: Ask in principle now in the Q2 message with an example request; note the Android driver setting may make it a no-code ask. |
| 43 | Gate 1 | 0018, 0019, 0020 | Which root, jailbreak, emulator, debugger or tamper detection (and which vendor) is in the app, is it off in QA builds, and does the app run after re-signing? | Ask/do: Questionnaire line to the app's security champion for the protection list per build variant; confirm in E1. |
| 44 | Gate 1 | 0018 | Does the test backend enforce App Attest or Play Integrity verdicts, which emulators and simulators cannot satisfy? | Answered: Partly. Platform facts: on Android an empty deviceRecognitionVerdict means the app is not on a physical device (developer.android.com, fetched 2026-11-14); App Attest is not supported in the iOS Simulator (from memory only; Apple's page did not render). Whether the bank's test backend enforces verdicts is open. |
| 45 | Gate 1 | 0018 | Is certificate pinning active in QA builds? | Ask/do: One questionnaire line. |
| 46 | Gate 1 | 0018 | What are the login and step-up methods in the test environment (password, one-time passcode by SMS, email or app, biometrics), and is there a fixed-passcode bypass? | Ask/do: One questionnaire line. |
| 47 | Gate 1 | 0018 | Which test environment can a simulator on the spike host reach, and is it shared with manual testers? | Ask/do: Questionnaire line: environment name, URL scheme, VPN need, uptime window. |
| 48 | E4 | 0018, 0019, 0020 | Which screens block screenshots (Android FLAG_SECURE or an iOS equivalent) on the build QA will supply, and is that switched off in the test build? | Ask/do: Add to the Q2 build request; in E1 and E3 take one screenshot per visited screen and count black or failed captures. |
| 49 | E4 | 0018 | Does a fresh install trigger device registration or a one-time passcode at login, and how long does a test-account reset take? | Ask/do: Ask the test-environment owner for the reset procedure and any registration bypass; time ten install-login cycles in E1. |
| 50 | E4 | 0018 | Can feature flags, A/B variants, onboarding and what's-new screens be pinned for the test accounts? | Ask/do: One questionnaire line. |
| 51 | Gate 2 | 0018 | Can the app team supply two consecutive builds per platform (previous and current release), or will a new build land inside the time box? | Ask/do: Add to the build request; ask for the release calendar for the next six weeks. |
| 52 | Gate 2 | 0018, 0019, 0020 | Does the app already have UI tests, accessibility identifiers on iOS, and Compose test tags (with testTagsAsResourceId) on Android? | Ask/do: One question to the app team with one screen's identifiers as a sample, or dump one QA screen with mapTestTagToResourceId on. |
| 53 | Gate 2 | 0018, 0019 | Which languages and scripts does the app display on the screens in scope? | Ask/do: Ask the app-team contact for supported locales in the test environment; add a 'locale' column to the E3 census. |

### QA lead

| # | Blocks | ADR | Question | Answer or cheapest way to get it |
|---|---|---|---|---|
| 54 | Gate 1 | 0018 | Where do the manual tests live, what does an export contain (steps, expected results, platform tag, priority), and how many tests exist for the chosen app? | Answered: Partly. The repository already fixes the sources: spine spec line 28 'Ingestion = Excel (POI) + Octane REST', Octane by API key; risk-report.md:778 names ALM Octane (the first reviewer cited only the brainstorm note). A week-0 request for 10-20 real workbooks was planned; whether it was sent is unrecorded. Fields, platform tag and suite size remain unknown. |
| 55 | Gate 1 | 0018 | Are manual tests written once for both platforms or tagged per platform? | Ask/do: Look at the platform column of the export. |
| 56 | Gate 1 | 0018 | From which population is the random sample of 50 drawn: all tests, the regression pack only, or those executed within a year? | Ask/do: Agree the frame and a random seed in one message; record both in the charter. |
| 57 | Gate 1 | 0018 | How many synthetic accounts exist, are they shared with manual testers, and how is one reset? | Ask/do: Questionnaire line; ask for the reset procedure in writing. |
| 58 | Gate 1 | 0018 | Is there a defect history that maps past regression defects to the tests that caught or missed them? | Ask/do: Export the last 20 regression defects with linked test ids. |
| 59 | Gate 1 | 0018, 0020 | Which iOS and Android versions must the tests cover (app minimum, production share, latest), and which Xcode and Android SDK versions build the app? | Ask/do: Ask for the app's deployment targets and build toolchain, and the OS list in the current manual test plan. |
| 60 | E4 | 0018 | How long does a typical test take by hand, and how many steps does it have? | Ask/do: Median duration and step count from the five-test sample export. |
| 61 | Gate 2 | 0018 | Which share of tests needs hardware or services a simulator lacks (camera, NFC, SMS, push, wallet, attestation)? | Ask/do: QA lead's estimate by app area; E2 then measures it. |
| 62 | Gate 2 | 0018 | How many tester-hours does one regression cycle take, and how many cycles run per year? | Ask/do: One figure from the last cycle's plan. |
| 63 | Gate 2 | 0018, 0020 | How many distinct driver-port operations do the real tests need, against ADR 0020's six-method port? | Ask/do: Tally step verbs of the 50 E2 tests (tap, type, scroll, back, picker, wait, read, biometric, passcode, reset); half a day. |
| 64 | Gate 2 | 0018, 0019 | Do manual tests assert amounts or text on controls that may be blind, and in which formats (currency symbols, separators, minus signs, locales, dark mode, font scale)? | Ask/do: Mark assertion steps by type in the E2 sample while triaging. |
| 65 | Gate 2 | 0018, 0019 | In E6, must a disabled or dimmed icon be rejected, and is dark mode in scope or pinned out? | Answered: Partly. Measured: TM_CCOEFF_NORMED scores a greyed chevron 0.99998 against the enabled template and an inverted dark-mode icon -1.0, so state cannot come from the match and dark mode needs separate templates. Whether the suite needs either is for the QA lead. |
| 66 | Gate 2 | 0019 | What is the string-comparison contract for OCR (normalisation rules), and may OCR assert monetary amounts? | Answered: Partly. On 28 synthetic crops 12 failed naive exact match (box splits, l read as I, bullets as an ellipsis, a dropped space). 10 of 160 synthetic amounts misread in recognition-only and 2 of 88 with the detector, all with confidence above 0.86, mostly at glyph heights under 18 px. Rules are a QA and owner call. |
| 67 | Gate 2 | 0018, 0019 | What display profile is pinned per platform (device model, scale factor, font scale, theme), and is a second profile ever required? | Answered: Partly. A 4% scale change dropped an outline icon's score to 0.897 and 6% to 0.819, so each extra profile needs its own templates. Text under about 20 px high misread 16% of the time against 2% above it, so a 1x or 2x profile is riskier than 3x. No profile is recorded in the three ADRs. |

### Security / approver

| # | Blocks | ADR | Question | Answer or cheapest way to get it |
|---|---|---|---|---|
| 68 | Gate 1 | 0018, 0019, 0020 | Is installing the candidate runner and its runtimes (Node.js/npm packages, a JVM, Appium server and drivers) approved on the spike Mac and CI, under which npm rules? | Answered: Partly. Data for the request: Appium server 3.9.0 is 322 packages, 77 MB, with a postinstall script that an ignore-scripts policy blocks; xcuitest-driver 12.22.8 is 261 packages; uiautomator2-driver 8.7.3 is 228; appium-mcp 1.99.3 is 1,113; all Apache-2.0. WebDriverAgent listens on 8100 and stayed up after the session; real iOS 18+ devices need a root tunnel. Approval is open. |
| 69 | Gate 1 | 0018 | May a protections-off QA build and test credentials be held on the spike host? | Ask/do: One question to the security contact naming the host. |
| 70 | E4 | 0018 | Which model endpoints and coding agents may receive screenshots, UI trees and logs of this app (Q4), who is the named approver, and is the Copilot tool-server policy enabled? | Answered: Partly. GitHub's docs say the tool-server policy for Copilot Business and Enterprise 'is disabled by default'; the bank's setting is unknown. Since 2026-06-01 Copilot is token-metered with 19 US dollars included per Business seat per month, so ask about an overage budget. Risk-report facts say prompts never leave the bank and test data is mock 'mostly'. Approval is open. |
| 71 | E4 | 0018 | What data classification do test-environment screenshots and UI trees carry? | Ask/do: Send three sample screenshots from the test environment to the data owner for a ruling. |
| 72 | E4 | 0018 | Is test-environment data confirmed fully synthetic for the accounts the spike will use? | Ask/do: Written confirmation from the test-data owner for the specific spike accounts. |
| 73 | E4 | 0018, 0020 | Which authoring tool server (the runner's MCP server) may be installed and connected to the coding agent, and which outbound data paths must be disabled? | Answered: Partly. Maestro: MAESTRO_CLI_NO_ANALYTICS turns analytics off; cloud tools upload only after `maestro login` or with MAESTRO_CLOUD_API_KEY. appium-mcp 1.99.3: leave AI_VISION_ENABLED unset, set REMOTE_SERVER_URL_ALLOW_REGEX and ALLOW_REMOTE_APP_URLS=false, point it at the pinned local server; it emits Java/TestNG, not Python or YAML. mobile-mcp: telemetry on by default (MOBILEMCP_DISABLE_TELEMETRY). Bank approval is open. |
| 74 | E4 | 0018 | May the coding agent's session observe the login screen while a person types credentials? | Ask/do: Agree a rule: the agent attaches only after login, or login is a pre-authored subflow run without the agent. |
| 75 | Gate 2 | 0019 | Will third-party software review accept the 20 Python distributions, including the OpenCV wheel with bundled FFmpeg and the Shapely wheel with LGPL GEOS, and how long does it take? | Answered: Partly. Facts: only the macOS arm64 OpenCV wheel bundles GPLv3 FFmpeg with x264/x265 (upstream called it unintended on 2026-08-14; another reviewer read the notice as LGPL 2.1); the Linux wheel has LGPL 2.1 FFmpeg and end-of-life OpenSSL 1.1.1k; Shapely bundles LGPL GEOS; rapidocr is Apache-2.0, onnxruntime MIT. Approval and lead time are unknown. |
| 76 | Gate 2 | 0019 | Which OCR recognition model is used (bundled multilingual PP-OCRv6 or a Latin-only model), where do its files come from, and may they be mirrored internally? | Answered: Partly. rapidocr 3.10.0 bundles PP-OCRv6_det_small (sha256 090f04ab...), PP-OCRv6_rec_small (6f327246..., 18,708-character dictionary, CJK plus Latin) and ch_ppocr_mobile_v2.0_cls (e47acedf...); Baidu PaddleOCR weights, Apache-2.0; it ran with the network blocked. Any other model, including English-only ones, downloads from www.modelscope.cn. The approver must still accept the provenance. |
| 77 | Gate 2 | 0018 | Which of the earlier audit controls does internal audit require, and where and for how long must run and defect reports be kept (Q5)? | Ask/do: One conversation with internal audit, as both reviews recommend. |

### Infrastructure

| # | Blocks | ADR | Question | Answer or cheapest way to get it |
|---|---|---|---|---|
| 78 | Gate 1 | 0018, 0019, 0020 | Which Mac is the spike host, who operates it, and is it ready (Xcode runtime, Android toolchain, Java, Node, disk)? | Answered: Partly. If it is this workstation, no: macOS 14.6, M1 Pro, Xcode 16.0 with the iOS 18.0 runtime only, Node 22.14.0, Java 11 (Maestro needs 17+), no Android SDK, adb, emulator, Appium or Maestro, and 19 GiB free disk (earlier reviewers said 28-29). Whether it can reach the test environment is unknown. |
| 79 | Gate 1 | 0018 | What is the network path from a simulator on the spike host to the test environment (VPN, proxy, internal certificates)? | Ask/do: Open the test environment's login URL in the simulator's browser before any build arrives. |
| 80 | Gate 1 | 0018, 0019, 0020 | Are internal mirrors available for npm, PyPI, Android SDK components and Xcode runtimes, and can hosts install the 20-package OCR closure and models with the network blocked? | Ask/do: Ask for mirror URLs; try `npm view appium version` and `pip download -r lock.txt --only-binary :all:` through them on both host types. |
| 81 | E4 | 0018, 0020 | Does the spike lead have incumbent device-hub credentials and a free session inside the time box, and would the hub arm use real or virtual devices? | Answered: Partly. Manual testers already use the hub; whether the spike lead has an account is unknown. Hub credentials and a pinned device pool were a week-0 ask of the design of record; whether that was ever sent is the first thing to check. The hub default becomes Appium 3.6.0 on 2026-11-15, so any session must pin appiumVersion. |
| 82 | Gate 2 | 0018, 0020 | Which Appium server and driver versions does the incumbent hub run on real and virtual devices, can drivers be pinned, and how long will Appium 3 be supported? | Answered: Partly. Perfecto real devices: Appium 2.19.0 and 3.6.0 (default from 2026-11-15, chosen with appiumVersion; policy 'latest and previous'); virtual devices up to 3.9. The vendor manages drivers and publishes no 3.x driver versions, so a local 3.9.0 pin cannot be reproduced there. Open: driver and WDA versions, cloud type, per-command round trip, Appium 4 timeline. |
| 83 | Gate 2 | 0018, 0019, 0020 | Can the bank's CI run iOS simulators (macOS runners) and Android emulators (Linux with KVM), and what are the runner CPU architecture, OS and graphics mode? | Answered: Partly. Constraints: Android emulators need hardware acceleration; x86_64 Linux with /dev/kvm works, but an accelerated emulator cannot run inside another VM without nested KVM; ARM64 hosts need arm64-v8a images, so a Mac-authored test replays on a different image on x86_64 CI; iOS Simulator needs macOS. An arm64 Linux runner is worth asking about. Bank capacity is open. |
| 84 | Gate 2 | 0018, 0020 | Can the incumbent hub host simulators and emulators, and does the bank's contract include virtual devices, parallel sessions, and at what cost per device minute? | Answered: Partly. Yes per Perfecto's pages: `useVirtualDevice` capability, iOS simulators 17.4+ (default iPhone 17, iOS 26.5; zipped ARM64 .app), Android emulators 10+ (default Pixel 8, Android 14); secured screens need `securedScreenInstrument`. The pages still list Appium 1.17.1+ and 2.2+, so Appium 3 on virtual devices needs confirming. What the bank's contract allows and costs is open. |

### Answered by desk research or a local check

| # | Blocks | ADR | Question | Answer or cheapest way to get it |
|---|---|---|---|---|
| 85 | E4 | 0018 | How will tokens and dollars per authored test be measured under the agent that Q4 allows? | Answered: Partly. If Copilot: since 2026-06-01 usage consumes AI Credits by token at each model's API rate; Business includes 19 US dollars per seat per month, Enterprise 39; admins can set user-level budgets. A per-test breakdown is unconfirmed. The 25-dollar-per-test stop-loss exceeds a Business seat's monthly allowance, so ten tests need an approved overage budget. |
| 86 | E4 | 0020 | Which driver timeouts and guards must be set so a hung app cannot hang a replay? | Answered: Set `accessibilityDeadline` (off by default, from xcuitest-driver 12.8.0) and a client-side deadline on every call. waitForIdleTimeout, not animationCoolOffTimeout as first answered, governs tap time: click median 917 ms at defaults, 960 ms with cool-off 0, 456 ms with waitForIdleTimeout 0. Choosing 0 moves synchronisation to the runner's settle check; the spike lead decides on the bank app. |
| 87 | E4 | 0018, 0020 | How long does a fresh Appium session take, and does E4's fresh-install-per-replay budget allow for it? | Answered: Warm session start is 18-40 s on this host (one reviewer measured 18.3 s, the skeptic 35-40 s); cold with a WebDriverAgent build about 2 minutes (118 s). At 200 replays per platform that is 1-2 hours of session start alone, so prebuild WebDriverAgent. Applies only if the E4 runner is Appium; Maestro's start cost is unmeasured. |
| 88 | E4 | 0018 | Which device states can the local iOS simulator tooling set without extra software? | Answered: Xcode 16.0 simctl has install, uninstall, erase, launch, openurl, privacy (permissions), push, status_bar, ui appearance light/dark, location, keychain, io screenshot/video, addmedia and pasteboard. It has no SMS and no biometric subcommand; biometric enrolment goes through the driver (`mobile: enrollBiometric`). Source: `xcrun simctl help` run 2026-11-14. |
| 89 | Gate 2 | 0019 | What exactly does the ADR 0019 stack install (versions, licences, sizes, dependencies), and which OpenCV and onnxruntime lines go in the lockfile? | Answered: 20 distributions on Python 3.12: rapidocr 3.10.0, numpy 2.5.4, Pillow 13.0.0, opencv-python-headless 5.0.0.93 (4.14.0.94 is the conservative line), onnxruntime 1.32.0 (one day old; conservative pin 1.31.1, not 1.31.0 as one reviewer wrote), plus 15 transitive. Wheels 108-118 MB macOS arm64, 135-140 MB Linux; installed 285-304 MB (reviewers differ). The lock must cap OpenCV. |
| 90 | Gate 2 | 0018, 0019 | What are the host prerequisites for the vision stack? | Answered: Apple-silicon Mac on macOS 14 or later (onnxruntime 1.24+ ships only macosx_14_0_arm64 wheels; the last version with Intel-Mac wheels is 1.23.2, 2025-10-27); Python 3.12 or 3.13; Linux glibc 2.28+ for manylinux_2_28 wheels, x86_64 or aarch64. Source: pypi.org/pypi/onnxruntime/json. |
| 91 | Gate 2 | 0020 | Is a direct Python-to-agent driver (ADR 0020 option B) viable enough to keep as the iOS or Android fallback? | Answered: Android: openatx/uiautomator2 is active (3.7.1 on 2026-10-23, MIT) with its own on-device agent. iOS: openatx/facebook-wda is low-activity (1.5.4 on 2025-09-03, last commit 2026-07-01, newest benchmark WDA 7.1.1 from March 2024); it would need validating against WDA 16/17 and does not launch or sign WDA itself. |
| 92 | Gate 2 | 0018, 0020 | Can Compose test tags be exposed as resource ids without an app change? | Answered: Yes, if the app sets testTag values. The UiAutomator2 driver setting mapTestTagToResourceId (false by default, 'Available since driver version 8.4.0') maps Compose testTag onto resource-id for attributes, page source and id lookups. Whether the app sets test tags is a question for the app team. Source: appium-uiautomator2-driver README, fetched 2026-11-14. |
| 93 | Gate 2 | 0018 | Which open-source app would be used for a rehearsal? | Answered: Candidate: the open-source Bitwarden mobile apps. Android repo: GPL-3.0, AndroidX Compose, minimum SDK 29, AndroidX Biometrics; iOS repo: GPL-3.0, Swift. SwiftUI on iOS, a default screenshot block on Android and the need for an account or self-hosted server are from memory only and must be checked. It means running a binary, not reusing its code. |
| 94 | Gate 2 | 0019 | Is there any published accuracy comparison of local OCR engines on mobile UI text or small fonts? | Answered: None found; results covered receipts, handwriting and scanned documents. The PP-OCRv6 small model card reports 93.3 on 'Printed EN', which is not UI text. Local synthetic stand-in: recognition-only read 480/480 amounts and 288/320 plain UI strings (all misses were the deliberately confusable 'O0O0 l1I'). E6 remains the only source. |
| 95 | Gate 2 | 0018, 0019 | Are template-match and OCR outputs identical across CPU architectures (macOS arm64 against Linux x86_64), at bit level or only at decision level? | Answered: Partly. Not bit-identical: template scores differ by 1e-6 to 5e-6 (same peaks) and OCR tensors differ. Decoded strings mostly agree, but samples conflict: 1,120 of 1,120 identical in one run; 2 of 360 and 2 of 80 differed in others. Rosetta proxy only; native Linux is untested. Until E6, replay pixel steps on the authoring host class. |
| 96 | Gate 2 | 0019, 0020 | How long does local OCR take on a small crop with this stack? | Answered: M1 Pro, 420x90 crop, 15 runs: default pipeline median 528 ms (476-862); without classifier 503 ms; recognition only 14 ms (12-33); default at one thread 1220 ms. No configuration falls in ADR 0019's 30-180 ms. The first measurement (1114 ms default, 22 ms recognition-only) was taken under load and is superseded. |
| 97 | Gate 2 | 0019 | Is OCR output stable across repeat runs and thread counts on one host, and which onnxruntime thread settings are pinned at what cost? | Answered: Yes at the decoded level: identical strings, scores, boxes across repeats and thread counts; raw tensors change with threads and onnxruntime version. Pin intra-op and inter-op threads to 1 (one reviewer allows 2) and assert the effective value: rapidocr drops pins above the CPU count. Cost: recognition-only 34 ms against 12 ms; full pipeline 1.55 s against 0.5 s. |
| 98 | ADR text | 0018, 0019, 0020 | Does ADR 0018 define a 'hybrid' shape, and do the conditions, amendment and fitness function that ADRs 0019 and 0020 cite exist as cited? | Answered: 'Hybrid' occurs zero times in ADR 0018; the nearest is 'Shape B plus pixel locators for the counted list only' (ADR18:159). Conditions 6-8, 10 and 11 exist but do not state cross-host determinism. 'Amendment 10' is the review's non-binding item. F1 exists under 'None exists today'. Of 19 cross-references checked, 7 hold and 12 do not. |
| 99 | ADR text | 0019, 0020 | Are the Airtest and facebook-wda facts used to reject alternatives still true? | Answered: Yes. airtest 1.4.3 (2025-12-04) requires numpy<2.0, opencv-contrib-python<=4.6.0.66 and facebook-wda==1.5.0; facebook-wda's last release is 1.5.4 on 2025-09-03. The 'last benchmarked on v7.1' wording was not verified. Source: pypi.org JSON fetched 2026-11-14. |
| 100 | ADR text | 0018, 0019, 0020 | Is the repository structurally clean with the three ADRs in place? | Answered: Yes. okf_lint: 22 bundles, 3 warnings (all under cases/, unrelated), 0 failures. All relative links in the three ADRs resolve. The word search finds no retirement claim in ADR 0019, ADR 0020 or the 2026-11-14 index and log entries. |
| 101 | ADR text | 0019, 0020 | What does each screenshot capture path cost per frame, is it lossless, and is a host-side bypass needed for a settle loop? | Answered: Partly. iOS simulator on this M1 Pro: WebDriver screenshot 76-95 ms median, element screenshot 233 ms, simctl PNG 265-356 ms, so no bypass is needed and Rule 3's simctl path is slower. Reviewers disagree on whether the default is lossless; set screenshotQuality 0 explicitly. Android and WDA MJPEG are unmeasured (no SDK here). The host was under load. |
| 102 | ADR text | 0020 | How much per-command time does the Node.js Appium server add over talking to WebDriverAgent directly? | Answered: Not measurable above noise here. Direct WebDriverAgent screenshot median 79 ms against 73 ms through Appium; direct absent-element find 70 ms against 63 ms through Appium; WDA /status alone 8 ms. Source: measure_wda3.py run 2026-11-14. |
| 103 | ADR text | 0019, 0020 | Do frames from different capture sources match pixel for pixel? | Answered: Not for the full frame. WebDriver 1178x2556 against simctl 1179x2556 (last column cropped). 1.52% of pixels differ, in two bands: rows 0-212 (Dynamic Island area) and rows 2343-2555 (home indicator); rows 213-2342 are identical. Same-source consecutive frames are identical. Exclude both system bands, not the status bar only as first answered. |
| 104 | ADR text | 0020 | Does MJPEG quality matter for settle and for matching? | Answered: Not for a frame-to-frame settle diff: static frames are identical at 25, 85, 100. Against a lossless frame, pixels off by more than 8 levels: 3.75% at 25, 0.475% at 85, 0.0% at 100. Quality 85 sits at the spec's 0.5% threshold, so it is unsafe; lossless single-source capture is the line. Android MJPEG defaults to quality 50. |

### Only the spike can answer

| # | Blocks | ADR | Question | Answer or cheapest way to get it |
|---|---|---|---|---|
| 105 | Gate 2 | 0020 | How slow is page source on the bank app's heaviest screens, and does excluding the visible and accessible attributes fix it? | Answered: Partly, indicative only (Apple Settings, not the bank app): 148 nodes cost 1.7 s by default and 0.10-0.14 s with visible and accessible excluded; the lean source was cheaper than one find_elements call (0.15 s). A predicate matching 23 elements took 2.0 s. Bank-app numbers are unknown. |
| 106 | Gate 2 | 0019 | Which OCR configuration is the contract: detector on or off, recognition-only on a tight crop, angle classifier, and matching colour space? | Answered: Partly; reviewers conflict. Classifier off (it read '****0093' as 'E600x***'). Two reviewers: recognition-only on a tight single-token crop (amounts 480/480 exact, 25-71 ms; bullet masks, spacing and O/0 fail). A third reviewer's claimed answer is unsupported; its skeptic prefers detector on with Det.limit_type=max. For icons: grey with a threshold above about 0.95, not colour. |
| 107 | Gate 2 | 0018, 0019 | Which Android emulator graphics mode is pinned? | Ask/do: Pin one software renderer and the emulator version; in E1 hash the same static screen on both hosts. |
| 108 | Gate 2 | 0018, 0019 | What confidence floor and margin rule turn an OCR read or template score into pass, amber or fail? | Ask/do: Calibrate in E6 on the 15 calibration targets; report the weakest true and strongest false score per host. |
| 109 | Gate 2 | 0019 | Which template-matching settings apply: grey or colour, mask or none, and how are duplicates and flat templates handled? | Answered: Partly. Suggested defaults: greyscale, native resolution, no resizing; reject near-zero-variance templates at authoring (a flat template scored 0.0 everywhere on arm64 and 1.0 on x86_64); require a uniqueness check; separate light and dark templates (cross-mode peak 0.213); a 2% scale change drops a match to 0.957. Whole-viewport match at 1179x2556: grey 85 ms, colour 232 ms. |
| 110 | Gate 2 | 0018, 0019 | How many blind controls have no located ancestor smaller than the screen (canvas, full-screen web content, custom views)? | Ask/do: Add one column to the E3 census sheet: smallest located ancestor and its share of the viewport. |
| 111 | Gate 2 | 0019 | Of the controls E3 finds blind, how many carry text and how many are icons or custom-drawn? | Ask/do: Add one column to the E3 hand-labelling sheet: blind control type (text, icon, custom-drawn, amount). |

## 9. Method and confidence

- **Lenses.** Seven independent reviewers: ADR 0019 on its merits, ADR 0020 on its merits, consistency across the three, a third pass on ADR 0018, external facts for the vision stack, external facts for the driver layer, and a pre-spike decision register. A separate skeptic per lens then tried to refute each finding and checked each claimed answer.
- **Result.** 119 findings: 72 confirmed, 47 corrected, 0 refuted. After checking: 7 critical, 40 high, 60 medium, 12 low. Many are the same point found by several lenses; sections 3 and 4 merge them.
- **Decision points.** 214 were raised. Skeptics checked 160: 143 kept, 8 answers corrected, 6 newly answered, 2 found unsupported, 1 dropped. 54 were not individually checked; all of those were unanswered questions. A separate pass merged duplicates into the 111 entries of section 8.2. A final critic chose the minimum set in section 8.1 and raised the gaps in X9; the critic's points were not put through a skeptic.
- **Local measurements.** Reviewers installed the vision libraries and Appium in a scratch directory and ran small tests. These used one loaded Apple-silicon Mac, an iOS 18.0 simulator, Apple's Settings app and synthetic images. They did not use the bank app, a Linux host, an Android emulator or a real device.
- **Not established.** Any Android timing or tree behaviour. OCR and matching behaviour on real app screenshots. Cross-host identity on a real Linux CI runner. Whether the bank app sets screenshot blocking, emulator detection or signature checks. Perfecto's driver versions.
- **No file under review was edited.**
