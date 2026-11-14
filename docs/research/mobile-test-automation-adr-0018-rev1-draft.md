---
type: reference
title: 'ADR 0018 rev 1 (replaced draft, 2026-11-13) — kept only so line citations in the adversarial review resolve'
description: 'REPLACED DRAFT, NOT A DECISION. First draft of ADR 0018 as written on 2026-11-13 before the adversarial review. It was replaced in place by ADR 0018 revision 2 under docs/architecture/adrs/application/mobile-test-automation/. Line numbers are unchanged from the draft the review cites. Do not implement or cite as a decision.'
tags: [mobile-test-automation, adr-0018, replaced-draft]
---

# ADR 0018. Retire o1–o6 and the Java monolith; adopt the Python o7 vision-augmented black-box pipeline with two-ring execution

## Status

**Proposed** — 2026-11-13, awaiting owner acceptance at the unified `o7` Stage-2 gate.

- **Withdraws / replaces Proposed ADRs:** `ADR 0016` (Spring Boot `o7` interpreter fork keeping `o1` live) and `ADR 0017` (Spring Boot modular monolith re-affirmation for `o7`), plus `ADR 0011` (Proposed on-prem MinIO object-lock store).
- **Supersedes upon acceptance:** `ADR 0001` through `ADR 0010` and `ADR 0012` through `ADR 0015` (the Java/Spring Boot/Perfecto `o1` spine and `ASH-Capture` series).

## Context

**Forces compelling a clean-slate architectural reset:**

1. **Specification overhang without runtime validation (Gall's Law).** Between July and August 2026, the workspace accumulated ~24,050 lines of `o1`–`o6` specs, 17 ADRs, 88+ planned tasks (`T01`–`T43`, `A01`–`A45`), and 4 mutually incompatible `TestCaseIR` shapes, with **zero lines of runtime pipeline code** and zero real manual workbooks (`M16`) executed. Keeping `o1` (Java/TestNG codegen) and `o7` (IR interpreter) simultaneously live inside a Spring Boot monolith doubled maintenance cost before Commit 1.
2. **Hard black-box binary reality.** The pipeline receives **no application source code**—only compiled **Simulator `.app` bundles** (`iphonesimulator`, `arm64`) for local iOS Simulator (`XCUITest`) and **`.apk` binaries** for local Android Emulator (`UiAutomator2`). QA cannot add `Modifier.testTag()` in Jetpack Compose or `.accessibilityElement(children: .contain)` in SwiftUI. Pure XML hierarchy approaches (`getPageSource()`) fail on ~15–35% of modern native screens due to erased Compose `resource-id`s, merged SwiftUI row cells, keyboard-occluded `visible="true"` nodes, and unlabeled vector/canvas controls.
3. **New token & agent economics.** Frontier multimodal reasoning tokens (Opus, Gemini, Fable, Astra) are cheap and readily available inside interactive coding agents (**Cursor, Claude Code, GitHub Copilot**) for Phase 1 authoring, while **AWS Strands Agents (`strands-agents`)** and the **Anthropic SDK** provide a Python-native runtime, `MCPClient`, and pluggable `MemoryManager` for Phase 2 autonomous sandbox execution. The legacy Java/Spring Boot constraint no longer serves team velocity or agent-SDK alignment.
4. **Zero-token repetitive execution vs. low-noise failure operations.** Repetitive regression runs in CI must consume **$0.00 in LLM tokens** and run with deterministic `pass^k` stability (~99% of runs). Conversely, when the ~1% failure occurs, paging DevOps, Developers, or Management on a raw locator break creates alert fatigue and destroys trust; an on-failure VLM triage/repair pass can separate test-side UI drift from genuine app defects before any human is paged.

**Alternatives considered:**

- **Option 1 — Unified Python `o7` Vision-Augmented Pipeline + Two-Ring Execution (Chosen):** Spend rich multimodal VLM + UI-tree tokens *once* during Stage 2 Walkthrough to synthesize a verified 4-tier deterministic `.o7` bundle; run Stage 3 Ring 1 at $0 token cost via a ~600-LoC Python Appium interpreter (structural + anchor-relative + local OCR + local OpenCV SSIM); invoke Ring 2 VLM triage/repair *only* when Ring 1 fails, prior to human escalation.
- **Option 2 — Retain Java/Spring Boot `o1` + `o7` Dual Monolith (`ADRs 0001–0017`):** Rejected. Carries heavy enterprise Java/Postgres/MinIO ceremony, straddles two execution engines, lacks multimodal grounding for black-box SwiftUI/Compose apps, and mismatches Python-first Strands/Anthropic agent tooling.
- **Option 3 — Pure Runtime Vision Agent on Every Run (Midscene / `mobile-use` live per step):** Rejected. Incurs continuous per-run VLM token spend, adds 2–5s latency per step, and suffers compounding `pass^k` stochastic variance across repetitive CI suites.
- **Option 4 — Pure Structural Replay Only (VLM at Walkthrough, Appium W3C Selectors Only at Replay):** Rejected as sole mechanism; incorporated as Tiers 1–2 of Ring 1. Alone, it hard-fails on the ~10–15% of black-box Compose/canvas/icon controls that lack unique accessibility nodes or structural anchors.

### Weighted Trade-Off Matrix

Scores: `++` strong advantage, `+` positive fit, `0` neutral, `−` weakness, `−−` disqualifying.

| Contextual factor (weight) | 1. Python `o7` + Two-Ring Hybrid (Chosen) | 2. Java `o1`+`o7` Monolith | 3. Live VLM Every Run | 4. Pure W3C Replay Only |
|---|:---:|:---:|:---:|:---:|
| **Replay stability / minimal flakiness on black-box binaries (5)** | **++** 4-tier cascade + settle/occlusion laws | − XML-only, blind to Compose/SwiftUI | − `pass^k` stochastic drift | + on IDs, **−−** on unlabeled icons |
| **Repetitive execution token cost = $0 (5)** | **++** $0.00 on ~99% Ring 1 runs | ++ $0.00 at replay | **−−** VLM billed every step, every run | ++ $0.00 at replay |
| **Low false-alarm noise to DevOps / Dev / Mgmt (4)** | **++** Ring 2 filters drift & infra before alerting | − raw `LOCATOR_NOT_FOUND` red builds | 0 silent wrong-heals risk masking bugs | − raw red builds on UI restyling |
| **Phase 1 (Coding Agents) → Phase 2 (Strands Sandbox) fit (4)** | **++** single Python package + `MCP` + `SKILL.md` | −− Java spine vs. Python agent SDK split | + Python/TS | + Python |
| **Implementation simplicity / time-to-first-green-test (4)** | **++** ~600-LoC interpreter + filesystem `.o7` bundles | **−−** 88+ tasks before first test | + thin wrapper | ++ simplest interpreter |

## Decision

**We will retire `o1`–`o6` (including per-test Java code generation, the Spring Boot spine monolith, Perfecto cloud coupling, and the Postgres `ASH-Capture` ScreenGraph) and standardize exclusively on the Python `o7` Vision-Augmented Black-Box Pipeline targeting local iOS Simulator (`XCUITest`) and Android Emulator (`UiAutomator2`).**

Specifically, we commit to five architectural pillars:

1. **Black-Box Binary Contract (Stage 0 Gate):** The pipeline consumes **only** compiled Simulator `.app` bundles (verified `LC_BUILD_VERSION` platform `IOSSIMULATOR` = 7) for iOS Simulator and `.apk` binaries (verified host ABI) for Android Emulator—never application source code. Package IDs, launchable activities, permissions, and URL schemes are extracted deterministically from the binaries (`plutil`, `otool`/`vtool`, `apkanalyzer`/`aapt2`).
2. **Three-Stage Pipeline Decomposition:**
   - **Stage 1 — Agentic Intake:** LLM prose skills convert messy manual test prose into a strict Pydantic-validated `IntentPlan` (resolving reusable subflows, vault/data placeholders, and explicit ambiguity flags).
   - **Stage 2 — Bi-Modal Walkthrough & 4-Tier Locator Synthesis:** Synchronized local capture fuses W3C UI hierarchy XML with local OCR and icon-contour detection into a **Set-of-Marks (`SoM`)** visual overlay, surfacing `XML_BLIND_SPOT` and `OCCLUDED` elements. A frontier multimodal reasoning model (Opus, Gemini, Fable, Astra) selects targets, synthesizes a **4-Tier `LocatorBundle`** per platform (`ios` and `android`), verifies `count == 1` uniqueness and post-action transitions live on the Simulator/Emulator, and seals a Git-trackable `<test_id>.o7/` directory bundle (`flow.ir.json` + tight `anchors/*.png` crops).
   - **Stage 3 — Two-Ring Execution & Triage:**
     - **Ring 1 — 4-Tier Deterministic Replay (~99% target, $0.00 tokens, zero LLM):** A lightweight Python Appium W3C interpreter executes `flow.ir.json` on pinned Simulator/AVD profiles with OS animations disabled and status bars frozen. Each target resolves deterministically across: **Tier 1** (Native ID / `-ios predicate string` / `UiSelector`) → **Tier 2** (Anchor-Relative sub-region `anchor + rel_xy` for merged SwiftUI/Compose rows) → **Tier 3** (ROI-bounded local OCR via Apple `Vision` / `RapidOCR`) → **Tier 4** (ROI-bounded local OpenCV `SSIM >= 0.86` template match against `anchors/*.png`, also used as a two-factor tie-breaker).
     - **Ring 2 — On-Failure VLM Triage & Bounded Repair Gate (~1% fallback, pre-alert):** Triggered **strictly after** Ring 1 fails. A VLM + reasoning agent inspects the failure forensics bundle (expected vs. actual screenshots, `SoM` overlay, live XML, crash/logcat/system logs) and routes into exactly three outcomes **before** any human alert fires:
       1. `LOCATOR_DRIFT_REPAIRABLE` — App behavior is intact, UI/selector shifted. Agent runs a bounded sandbox walkthrough to synthesize an updated `.o7` patch, **proves it passes Ring 1 deterministically ($0-token replay)**, opens a candidate PR, and suppresses false DevOps/Dev bug pages.
       2. `ENV_INFRA_FLAKE` — Emulator, WDA, or test-backend transient fault. Executes 1 clean-state deterministic retry; alerts infra only if persistent.
       3. `TRUE_APP_DEFECT` — Genuine crash, wrong financial calculation, or broken flow. Escalates an annotated Defect Packet (visual diff, repro steps, logs, VLM root-cause analysis) to Dev / DevOps / Management.
3. **Zero-Rewrite Two-Phase Agent Evolution:**
   - **Phase 1:** Interactive coding agents (**Cursor, Claude Code, GitHub Copilot**) execute Stages 1–2 and Ring 2 via workspace `SKILL.md` playbooks calling the `o7` Python CLI and `FastMCP` server.
   - **Phase 2:** Headless container sandbox running **Anthropic / AWS Strands Agents** (`strands-agents` Python SDK) connected to the *identical* `o7` `FastMCP` tools, a sandboxed Python interpreter tool, and Strands `MemoryManager` backed by three stores: **Schematic Memory** (app screen/route/modal schema), **Element Catalog Memory** (verified 4-tier locators), and **Procedural Subflow Memory** (reusable `.o7` subflows such as login).

**Technical justification:**
- **Solves the black-box Compose/SwiftUI ceiling without runtime AI flake:** Tier 2 (`anchor_relative`) and Tiers 3–4 (ROI-bounded local OCR/SSIM on pinned emulator geometry) close the 10–15% gap where XML trees have zero child nodes, while keeping Ring 1 a 100% deterministic mathematical function of UI tree + framebuffer pixels.
- **Preserves `pass^k` integrity and prevents silent wrong-heals:** Unlike runtime self-healing clouds that silently click plausible wrong buttons and turn broken builds green, Ring 1 **always fails closed**, and Ring 2 repairs are **never trusted until a fresh Ring 1 deterministic replay passes** and emits a reviewable `.o7` diff.
- **Eliminates cross-language impedance:** One Python 3.12+ codebase owns Pydantic schemas, Appium W3C execution, OpenCV/OCR grounding, FastMCP tools, and Phase 2 AWS Strands Agents.

**Business justification:**
- **Cost:** $0.00 LLM token spend across ~99% of repetitive CI executions; Phase 1 authoring rides existing flat/bundled coding-agent seats.
- **Time to market:** Drops ~80% of unbuilt Java/Postgres/MinIO scaffolding; first end-to-end black-box test bundle is achievable in days rather than a 22-week roadmap.
- **Operational trust (DevOps / Dev / Management):** Eliminates noisy "boy-who-cried-wolf" Appium locator failures from paging engineering teams while delivering high-signal, visually annotated bug reports on real regressions.

## Consequences

- **Supersession & retirement ledger:**
  - `ADRs 0001–0010, 0012–0015`: Superseded upon acceptance of this ADR. Core security/integrity *principles* survive in simpler Python form: model-isolation boundary (`0001`/`0013` → Ring 1 imports zero LLM SDKs; credentials via vault/env references only), content redaction before VLM egress (`0009` → Python screening filter in `o7 observe`), and repair gating (`0014` → Ring 2 patches must pass deterministic Ring 1 before PR creation).
  - `ADRs 0011, 0016, 0017`: Withdrawn (`Proposed` ADRs replaced directly by this decision).
- **Accepted trade-offs & constraints imposed:**
  - **Pinned Simulator / AVD display profiles are mandatory.** Tier 4 `visual_patch` SSIM matching is deterministic only when Walkthrough and Replay share pinned resolution, DPI scale, theme (light/dark), and frozen status bar (`o7 env lock` enforces this at boot).
  - **Local Sim/Emulator fidelity ceiling.** Hardware-only behaviors (physical camera optics, carrier SIM push, Apple Secure Enclave hardware attestation, OEM Samsung/Xiaomi framework quirks) are out of scope for local Sim/Emulator runs; because the interpreter speaks standard W3C Appium, pointing at a real-device W3C hub remains a future capability extension rather than a rewrite.
  - **Ring 2 latency on the 1% failure path.** Failed runs take an extra ~30–90 seconds for VLM forensics/repair validation before emitting a final CI status—an intentional trade to prevent false-positive human escalations.

## Compliance

Enforced via automated Python CI checks (`pytest` + `ruff` / `import-linter`), replacing the retired Java ArchUnit suite:

- **`PF1` — Ring 1 Zero-LLM Isolation (automated, CI-blocking):** Static import-graph check (`import-linter`) asserting `o7.replay` and `o7.gate` have **zero** transitive imports of `anthropic`, `boto3`, `strands`, `openai`, `google.genai`, or `o7.agents`. Repetitive replay cannot accidentally spend tokens or invoke a model.
- **`PF2` — Binary Platform & ABI Gate (automated, pre-walkthrough):** `o7 inspect-binary` rejects any iOS bundle whose Mach-O `LC_BUILD_VERSION` is not `IOSSIMULATOR` (platform `7`) and any `.apk` lacking host emulator ABI compatibility.
- **`PF3` — Bundle Schema & No-Literal-Secrets Gate (automated, pre-replay):** `o7 gate` validates `flow.ir.json` against the strict `Pydantic v2` schema, verifies every referenced `anchors/*.png` exists with SHA-256 match, and rejects literal credentials (only `${vault:...}` / `${env:...}` / `${data:...}` references allowed).
- **`PF4` — Live Uniqueness & Settle Proof at Walkthrough (automated, authoring gate):** Stage 2 refuses to seal a Tier 1/2 structural candidate unless a live probe against the booted Simulator/Emulator returned `count == 1` within `IoU >= 0.5` of the VLM-selected `SoM` box.
- **`PF5` — Ring 2 Repair Proof-Before-Propose (automated, triage gate):** Ring 2 may never emit `DRIFT_REPAIRED_PENDING_MERGE` unless the candidate `.o7` patch passes a fresh, LLM-free **Ring 1** `o7 replay` run end-to-end (`exit 0`). Unverified repairs classify as `UNRESOLVED_FAILURE` and escalate with full forensics.
- **`PF6` — Tier-Degradation Telemetry (automated, per run):** Every Ring 1 run records `matched_tier ∈ {1, 2, 3, 4}` per step; any step resolving on Tier 3 or Tier 4 when Tier 1/2 was declared emits `LOCATOR_TIER_DEGRADED` for proactive offline refresh before complete breakage.

## Notes

- **Author:** Architecture & SDD workflow (`arch-decide`), following exhaustive workspace audit and 2026 VLM/GUI-agent SOTA review.
- **Date:** 2026-11-13 (drafted in `Proposed` status).
- **Approved by / date:** Pending owner acceptance (`ADR-0018-OK`).
