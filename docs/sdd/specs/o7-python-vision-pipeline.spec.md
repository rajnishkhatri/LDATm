---
type: specification
title: 'Spec (draft, on hold): Python o7 Vision-Augmented Mobile Test Automation Pipeline'
description: >-
  Draft SDD Stage-2 EARS specification, on hold, for the Python o7
  pipeline (a proposed, on-hold replacement for the o1–o6 and Java-era specs). Covers
  black-box Simulator .app and Android .apk binary intake, Stage 1 Agentic
  Intake, Stage 2 Bi-Modal VLM + UI-Tree Walkthrough, Stage 3 Two-Ring Execution
  (Ring 1 $0-token 4-tier deterministic replay + Ring 2 on-failure VLM triage &
  bounded repair gate before DevOps/Dev/Management escalation), and Phase 1
  Coding Agents -> Phase 2 Sandboxed Anthropic / AWS Strands Agents evolution.
tags: [sdd, specification, mobile-test-automation, o7-python, vision-grounding]
---

# Spec (draft, on hold): Python `o7` Vision-Augmented Mobile Test Automation Pipeline

**Status:** DRAFT — **ON HOLD (2026-11-13).** This document describes shape D of [ADR 0018](../../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md) (Proposed, revision 2): shape B plus three staged parts that each need their own ADR. It is a hypothesis, not a plan: do not derive a plan, tasks or code from it. Every figure marked `~` and the `0.86` threshold are unmeasured assumptions (ADR 0018 assumption register). If the ADR 0018 spike selects shape B, the in-scope parts of this spec are revised against the ADR 0018 conditions that apply (2, 6–8 and 10–19) before any sign-off. Known internal inconsistencies (the unlisted anti-flake laws, the device profile named in two files, the stage count) are not fixed in this draft and are fixed in that same revision. The adversarial review of this draft is [`docs/research/mobile-test-automation-adr-0018-review.md`](../../research/mobile-test-automation-adr-0018-review.md).
**Would replace, only if ADR 0018 is accepted with shape B:** `mobile-test-automation-spine.spec.md` (`o1`), `mobile-test-automation-ash-capture.spec.md`, and `mobile-test-automation-o7-interpreter.spec.md` (Java-era fork). Until then those documents keep their recorded status.
**Target Stack:** Python 3.12+, `Pydantic v2`, `Appium-Python-Client` (Appium 3 W3C), `XCUITest` (local iOS Simulator), `UiAutomator2` (local Android Emulator), local deterministic CV/OCR (`opencv-python-headless`, macOS `Vision` / `RapidOCR`), `FastMCP`, and Phase 2 `strands-agents` / `anthropic` SDKs.
**Hard Input Constraint:** **100% Black-Box Binaries Only.** Zero application source code is exposed to the pipeline. Inputs are compiled iOS Simulator `.app` bundles (`iphonesimulator`, `arm64`) and Android `.apk` executables, plus manual test prose.

---

## 1. Problem & Architectural Goal

Manual mobile test suites written in natural language are expensive to execute by hand and brittle to maintain as code scripts when **no application source code is available** (preventing QA from adding SwiftUI `accessibilityIdentifier`s or Jetpack Compose `testTag`s).

This draft proposes a **spend-once-at-authoring, run-for-$0-at-replay, triage-before-alerting** pipeline (unmeasured; see the Status line):

1. **Authoring (Stages 1 & 2):** Use multimodal reasoning models (via Cursor, Claude Code, and GitHub Copilot in Phase 1; via sandboxed Anthropic / AWS Strands Agents in Phase 2) to parse manual prose and walk the live app on local iOS Simulator + Android Emulator—fusing **UI-tree hierarchy** with **Set-of-Marks (`SoM`) visual grounding** to emit a compact, self-contained `<test_id>.o7/` bundle.
2. **Repetitive Execution — Ring 1 (~99% of runs, $0.00 Token Cost):** Execute `<test_id>.o7/` bundles via a lightweight, zero-LLM Python Appium interpreter using a **4-Tier Deterministic Locator Cascade** (Native ID/Predicate → Anchor-Relative Sub-Region → ROI Local OCR → ROI Visual Patch `SSIM >= 0.86`) hardened by five anti-flake laws.
3. **On-Failure Triage & Repair — Ring 2 (~1% of runs, Pre-Alert Gate):** Only when Ring 1 fails, invoke a VLM Triage & Repair Agent **before** alerting DevOps, Developers, or Management—separating repairable UI/locator drift (auto-patching the `.o7` bundle and proving it passes Ring 1 deterministically) from transient emulator glitches and genuine product regressions.

---

## 2. Target Artifacts & Contracts

### 2.1 Package & Module Layout (`o7-core` Python Package)

| Module / Surface | Responsibility | LLM Imports Allowed? |
|---|---|---|
| `o7.contracts` | `Pydantic v2` models + exported JSON Schemas (`AppBinaryManifest`, `IntentPlan`, `FlowIR`, `ReplayReport`, `TriageVerdict`) | **NO (`PF1`)** |
| `o7.binary` | Stage 0 black-box inspector (`vtool`/`otool`/`plutil` for `.app`; `apkanalyzer`/`aapt2` for `.apk`) | **NO (`PF1`)** |
| `o7.gate` | Static bundle validator (schema, `anchors/*.png` SHA-256 integrity, bounded waits, no literal secrets) | **NO (`PF1`)** |
| `o7.vision` | Local deterministic CV/OCR utilities (`SoM` overlay renderer, occlusion check, `RapidOCR`/Apple `Vision`, OpenCV `SSIM`) | **NO (`PF1`)** |
| `o7.replay` | **Ring 1** custom Appium W3C interpreter (boot lock, pixel+rect settle, 4-tier cascade, verified text entry) | **NO (`PF1`)** |
| `o7.mcp_server` | `FastMCP` server + CLI (`o7 ...`) exposing deterministic observe/probe/act/gate/replay tools to Phase 1 & Phase 2 agents | **NO (`PF1`)** |
| `o7.agents` | **Phase 2** AWS Strands / Anthropic sandbox agents (`IntakeAgent`, `WalkthroughAgent`, **Ring 2** `FailureTriageAgent`) + 3 `MemoryStore`s | **YES** |
| `.cursor/skills/o7-*` | **Phase 1** coding-agent skills (`o7-intake`, `o7-walkthrough`, `o7-triage-repair`) driving the `o7` CLI / `FastMCP` tools | Coding-agent host |

### 2.2 Self-Contained `.o7/` Test Bundle Format

Every automated test is stored in Git as a directory `<test_id>.o7/`:

```text
tests/<test_id>.o7/
├── flow.ir.json            # Canonical sorted-key JSON validated by o7.contracts.FlowIR
├── anchors/                # Small (2–10 KB) PNG reference crops for Tier-4 SSIM & tie-breaking
│   ├── <step_id>_ios.png
│   └── <step_id>_android.png
└── walkthrough.meta.json   # Provenance: binary SHA-256s, Simulator/AVD profiles, SoM confidence
```

### 2.3 Closed Step Operations & 4-Tier `LocatorBundle` Contract

- **Closed Step Operations (`op`):**
  - `LAUNCH_APP` · `OPEN_DEEPLINK` · `TAP` · `LONG_PRESS` · `TYPE` · `CLEAR` · `SCROLL_UNTIL_VISIBLE` · `SWIPE` · `HIDE_KEYBOARD` · `HANDLE_SYSTEM_ALERT` · `SWITCH_CONTEXT` (`NATIVE_APP` | `WEBVIEW`) · `EXTRACT_TEXT` (binds runtime variable `${vars.name}`) · `CALL_SUBFLOW` · `WAIT_FOR_ANCHOR` · `ASSERT`
- **Closed Assertion Kinds (`assertion.kind`):**
  - `ELEMENT_VISIBLE` · `ELEMENT_ABSENT` · `TEXT_EQUALS` · `TEXT_CONTAINS` · `TEXT_REGEX` · `NUMERIC_COMPARE` · `VISUAL_PATCH_SSIM` (deterministic local SSIM check; zero LLM)
- **4-Tier Deterministic `LocatorBundle` (per platform: `targets.ios` and `targets.android`):**
  1. **Tier 1 (`native_selector`):** `accessibility_id` | `ios_predicate` | `ios_class_chain` | `android_id` | `android_uiautomator`.
  2. **Tier 2 (`anchor_relative`):** Structural `anchor` selector (e.g., merged SwiftUI cell or Compose row) + normalized tap offset `rel_xy: [rx, ry]` (`0.0–1.0` within the anchor's live bounding box).
  3. **Tier 3 (`local_ocr`):** Exact or regex text matched via local deterministic OCR strictly inside normalized screen `roi: [x1, y1, x2, y2]`.
  4. **Tier 4 (`visual_patch`):** Relative path `anchors/<step>_<platform>.png` + `min_ssim` (default `0.86`, floor `0.80`) matched via OpenCV strictly inside `roi`. Also usable as a `corroborate: true` two-factor check on Tier 1/2 matches.

---

## 3. Acceptance Criteria (EARS — Failure Paths First)

### 3.1 Stage 0 — Black-Box Binary & Environment Preflight (`o7 inspect-binary` / `o7 env lock`)

- **IF** an iOS binary input is a device-compiled `.ipa` or `.app` whose Mach-O `LC_BUILD_VERSION` platform is not `IOSSIMULATOR` (`7`), **THEN** `o7 inspect-binary` MUST fail immediately with `IOS_DEVICE_BINARY_NOT_SIMULATOR_COMPATIBLE` before booting Appium.
- **IF** an Android `.apk` contains native libraries (`lib/<abi>/`) that exclude the target Android Emulator's CPU ABI (`arm64-v8a` or `x86_64`), **THEN** `o7 inspect-binary` MUST fail immediately with `ANDROID_ABI_MISMATCH`.
- **IF** the booted iOS Simulator or Android Emulator resolution, pixel density, or theme (`light`/`dark`) mismatches the profile pinned in `flow.ir.json`, **THEN** `o7 env lock` MUST either reconfigure the simulator/emulator deterministically or abort with `ENV_PROFILE_MISMATCH` before Step 1 executes.

### 3.2 Stage 1 — Agentic Intake & Static Bundle Gate (`o7 intake` / `o7 gate`)

- **IF** manual test prose contains unresolved business ambiguity (e.g., unspecified account type, missing test-data key, contradicted expected outcome), **THEN** Stage 1 Intake MUST populate `ambiguity_flags[]` on `IntentPlan`, and `o7 gate` MUST block Stage 3 replay until `ambiguity_flags` is empty.
- **IF** `flow.ir.json` contains a literal credential, API token, or raw PII instead of a `${vault:...}`, `${env:...}`, or `${data:...}` reference, **THEN** `o7 gate` MUST fail pre-replay with `LITERAL_SECRET_FORBIDDEN` (`PF3`).
- **IF** any step in `flow.ir.json` omits a finite `timeout_ms` (`100 <= timeout_ms <= 60000`), references an unknown `op`, or references an `anchors/*.png` file that is missing or mismatches its recorded SHA-256, **THEN** `o7 gate` MUST fail with zero emulator/simulator execution (`PF3`).
- **WHEN** valid manual prose and `AppBinaryManifest` are processed by Stage 1 Intake, **THEN** it MUST emit a schema-valid `IntentPlan` substituting any matching verified subflow from **Procedural Subflow Memory** (e.g., `CALL_SUBFLOW` → `subflows/login.o7`) rather than duplicating boilerplate steps.

### 3.3 Stage 2 — Bi-Modal Walkthrough & Locator Synthesis (`o7 observe` / `o7 probe`)

- **IF** a screen snapshot contains PII/secrets matching the screening ruleset prior to VLM egress, **THEN** `o7 observe` MUST redact the text in XML and mask the corresponding bounding box on the screenshot/`SoM` image before sending the payload to any model.
- **IF** an interactive UI node's tap center is overlapped by the soft keyboard (`isKeyboardShown == true`) or a modal/system-alert scrim, **THEN** `o7 observe` MUST tag that candidate `OCCLUDED` in the `SoM` candidate table so it cannot be emitted without a preceding `HIDE_KEYBOARD` or `HANDLE_SYSTEM_ALERT` step.
- **IF** a visual text/icon region detected on the screenshot has `IoU < 0.30` with every interactive leaf in the Appium XML tree (e.g., SwiftUI `.combine` merged row or unlabeled Compose/canvas control), **THEN** `o7 observe` MUST emit an explicit `XML_BLIND_SPOT` candidate in the `SoM` overlay so the VLM can ground it via Tier 2 (`anchor_relative`), Tier 3 (`local_ocr`), or Tier 4 (`visual_patch`).
- **IF** a VLM-proposed Tier 1 or Tier 2 structural locator returns `count != 1` or resolves to an element whose bounding box has `IoU < 0.50` with the intended `SoM` box on the live Simulator/Emulator, **THEN** `o7 probe` MUST reject that candidate before sealing the `.o7` bundle (`PF4`).
- **WHEN** Stage 2 Walkthrough completes all steps on iOS Simulator (`XCUITest`) and Android Emulator (`UiAutomator2`), **THEN** it MUST seal `<test_id>.o7/` and verify that a cold, zero-LLM **Ring 1** `o7 replay` passes (`exit 0`) on both platforms before marking the bundle `READY`.

### 3.4 Stage 3, Ring 1 — 4-Tier Deterministic Replay ($0.00 Token Cost, ~99% Target)

- **Ubiquitous (`PF1`):** `o7.replay` MUST contain **zero** LLM/VLM client dependencies and make **zero** model API calls; repetitive Ring 1 execution MUST consume `$0.00` in model tokens.
- **WHEN** a Ring 1 session starts, **THEN** `o7.replay` MUST lock environment determinism: disable Android window/transition/animator scales (`0`), enable iOS `ReduceMotionEnabled`, freeze Simulator status bar (`9:41`, charged `100%`), set implicit wait to `0`, and set Appium `waitForIdleTimeout` to `2s`.
- **WHEN** executing an interactive step (`TAP`, `LONG_PRESS`, `TYPE`), **THEN** `o7.replay` MUST first pass the **Dual Settle Check**: two consecutive frame/rect samples `150ms` apart within `timeout_ms` showing ROI pixel change `< 0.5%` and target `rect` displacement `Δx == 0, Δy == 0`.
- **IF** the soft keyboard is open and overlaps the resolved target `rect`, **THEN** `o7.replay` MUST deterministically dismiss the keyboard and re-read the target `rect` before tapping.
- **WHEN** resolving a step's `LocatorBundle`, **THEN** `o7.replay` MUST evaluate committed candidates in strict tier order (`Tier 1` → `Tier 2` → `Tier 3` → `Tier 4`), enforcing `min_ssim >= 0.80` inside `roi` for Tier 4, and recording `matched_tier` in `ReplayReport`.
- **IF** a step resolves via Tier 3 or Tier 4 when Tier 1 or Tier 2 was present in the bundle, **THEN** `o7.replay` MUST mark the step `PASS` AND emit `LOCATOR_TIER_DEGRADED` telemetry (`PF6`) so proactive locator maintenance can run offline before total breakage.
- **WHEN** executing `TYPE`, **THEN** `o7.replay` MUST focus the target, input the resolved value (never logging secret values), re-read the element's `text`/`value` attribute (or character count on masked secure fields), and retry once if keystrokes were dropped.
- **IF** all committed tiers (`1..4`) fail to uniquely locate the target within `timeout_ms`, or an `ASSERT` / `post_condition` fails, **THEN** Ring 1 MUST immediately stop (no runtime guessing), capture a **Failure Forensics Bundle** (pre/post PNGs, live XML, device/app crash logs, failed step context), and hand off to **Ring 2** (if `--triage-on-fail` is enabled in CI) or exit red directly (in local dev `--no-triage` mode).

### 3.5 Stage 3, Ring 2 — On-Failure VLM Triage & Bounded Repair Gate (Pre-Alert)

- **Ubiquitous:** Ring 2 MUST execute **only** when Ring 1 fails; it MUST NEVER intercept or slow down passing Ring 1 runs.
- **IF** Ring 2 classifies the failure as `ENV_INFRA_FLAKE` (e.g., Appium/WDA socket drop, emulator boot hang, backend `502`/`503` banner), **THEN** the runner MUST reset app/emulator state and execute **at most 1** clean Ring 1 retry; if the retry passes, record `PASSED_ON_INFRA_RETRY` with zero bug alert to application developers; if it fails again, escalate strictly to the **Infra / DevOps** channel.
- **IF** Ring 2 classifies the failure as `LOCATOR_DRIFT_REPAIRABLE` (the business screen and expected app behavior are visually intact, but an identifier, hierarchy wrapper, or icon styling changed), **THEN** Ring 2 MUST run a bounded Stage 2 re-grounding pass (max `3` attempts) to produce a candidate `.o7` patch and run a fresh **Ring 1 ($0-token, zero-LLM)** verification:
  - **WHEN** the fresh Ring 1 verification **passes**, **THEN** Ring 2 MUST emit `DRIFT_REPAIRED_PENDING_MERGE` with the diffed `.o7` patch/PR and **suppress false-positive bug alerts** to Dev / Management (`PF5`).
  - **IF** the fresh Ring 1 verification **fails**, **THEN** Ring 2 MUST NOT auto-heal or mask the failure; it MUST escalate as `UNRESOLVED_FAILURE` with full forensics (`PF5`).
- **IF** Ring 2 classifies the failure as `TRUE_APP_DEFECT` (app crash/ANR, broken navigation, error modal, or wrong business/assertion value), **THEN** Ring 2 MUST **never** modify the `.o7` test bundle or assertions; it MUST emit an annotated **Defect Packet** (expected vs. actual visual comparison, exact repro `.o7` step, app/crash logs, and VLM root-cause summary) for **Dev / DevOps / Management**.

### 3.6 Phase 1 → Phase 2 Evolution & Memory Contract (Anthropic / AWS Strands Sandbox)

- **Ubiquitous:** Every device, binary, gate, and replay capability MUST be exposed through the shared `o7` CLI and `FastMCP` server so Phase 1 `SKILL.md` workflows and Phase 2 Strands Agents invoke identical underlying Python functions.
- **WHERE** Phase 2 autonomous sandbox execution is enabled, **THEN** the agent runtime MUST run inside an isolated container/sandbox using **AWS Strands Agents (`strands-agents`) / Anthropic SDK** with:
  1. `MCPClient` bound to `o7.mcp_server` + a sandboxed Python interpreter `@tool`;
  2. `MemoryManager` configured with three isolated `MemoryStore` namespaces: **`schematic_memory`** (app screens, navigation edges, system/modal handlers per `app_version`), **`element_catalog`** (verified 4-tier `LocatorBundle`s per screen), and **`procedural_subflows`** (verified `.o7` subflows);
  3. **Write-back discipline:** Memory write-back into `element_catalog` and `procedural_subflows` MUST occur **only** after a green Ring 1 deterministic verification (`PF4`/`PF5`), preventing hallucinated locators from poisoning shared agent memory.

---

## 4. Non-Goals

- **No `o1`–`o6` artifacts or Java/Spring Boot runtime:** Per-test Java/TestNG code generation, Maven/ArchUnit builds, and the 45-task Postgres `ASH-Capture` Java service are out of scope for this draft (their retirement is proposed by ADR 0018 and is not in force).
- **No app source code instrumentation:** The pipeline never reads Swift/Kotlin source repos or requires developer-added test tags.
- **No LLM calls on passing CI runs:** Ring 1 never calls an LLM or VLM during normal execution.
- **No silent auto-commit of weakened assertions:** Ring 2 may propose updated *locators* when visual semantics match, but may **never** rewrite an `ASSERT` expected value (e.g., changing `"$25.00"` to `"$0.00"`) to make a failing test pass.

---

## 5. Stage-2 Clarify Pass (5 Targeted Decisions with Recommended Defaults)

C1–C5 are recorded for a later Stage-2 gate. They are not open for confirmation while this spec is on hold (section 6), and they do not close `ADR-0018-OK`:

| ID | Clarify Question | Recommended Default | Why |
|---|---|---|---|
| **C1** | **Ring 2 Drift Patch Landing Policy:** When Ring 2 repairs a drifted locator and proves it passes a fresh Ring 1 deterministic run, should it open a **Git branch/PR for 1-click human merge** or auto-commit directly to the test branch? | **A — Open a Repair PR / candidate branch (`DRIFT_REPAIRED_PENDING_MERGE`)** | Prevents any edge-case wrong-button drift repair from entering `main` unreviewed while still suppressing false bug pages to Dev/Management. |
| **C2** | **Local OCR Engine Selection (Tier 3 & `SoM`):** Which local zero-token OCR engine should `o7.vision` standardize on? | **A — `RapidOCR` (ONNX Runtime, cross-platform macOS + Linux CI) with optional Apple `Vision` fast-path on macOS** | Keeps behavior identical between macOS developer laptops (where iOS Sim runs) and Linux CI containers (where Android Emu can run). |
| **C3** | **Phase 1 Memory Storage Backend:** Before Phase 2 cloud databases/Bedrock KB exist, where do the 3 memory stores live in Phase 1? | **A — Git-tracked JSONL/Markdown files under `.o7-memory/` implementing Strands `MemoryStore` protocol** | Zero external DB setup in Phase 1, human-inspectable in Git, and plugs straight into Strands `MemoryManager` in Phase 2. |
| **C4** | **Python Package & Dependency Manager:** Standardize Python tooling for `o7-core`? | **A — `uv` + `pyproject.toml` (Python 3.12+, `ruff`, `pytest`, `import-linter`)** | Fastest reproducible lockfile (`uv.lock`) for both local coding agents and Phase 2 Strands container sandboxes. |
| **C5** | **Optional Explicit Visual Assertion (`ASSERT_VISUAL`):** Should Stage 3 Ring 1 stay **100% local `VISUAL_PATCH_SSIM` + OCR only** ($0.00 always), or also allow an opt-in VLM `ASSERT_VISUAL` tag? | **A — Strictly local `VISUAL_PATCH_SSIM` + OCR in Ring 1 ($0.00 always); VLM runs exclusively in Stage 1/2 and Ring 2 Triage** | Guarantees 100.0% $0.00 token spend across all repetitive Ring 1 executions with zero exceptions. |

---

## 6. Sign-Off Gate

**CLOSED TO SIGN-OFF — on hold behind the ADR 0018 spike gate.** `SPEC-OK` is not requested. The C1–C5 defaults above are unconfirmed.
If the spike selects shape B, the in-scope parts of this spec are revised against the ADR 0018 conditions that apply and return to Stage 2 before any plan, task list or scaffold. If it selects shape A or C, or ADR 0018 is rejected or lapses, this draft is closed as not pursued.
