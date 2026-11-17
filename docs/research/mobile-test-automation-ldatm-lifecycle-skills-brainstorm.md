---
type: analysis
title: 'SDD Stage 1 — Brainstorm: Self-driven ldatm-* lifecycle skills with internal-browser Glance HITL'
description: >-
  Stage-1 brainstorm restructuring the LDATm MVP capability-rehearsal workflow
  into a portable 6-skill family (ldatm-lifecycle, ldatm-intake, ldatm-resolve,
  ldatm-author, ldatm-replay, ldatm-report) for Cursor and Claude coding agents,
  steered by a 1-click HTML Glance Gate in the IDE internal browser over a
  zero-LLM Python stdlib loopback server.
tags: [mobile-test-automation, sdd-brainstorm, ldatm-skills, hitl, appium, internal-browser]
date: 2026-11-17
status: Stage-1 gate closed 2026-11-17 — advanced to sdd-spec (light spec)
---

# SDD Stage 1 — Brainstorm: `ldatm-*` pipeline skills with Glance HITL

**Stage:** SDD Stage 1 (brainstorm / ideation)
**Target:** `mobile-test-automation` · Phase-1 skill-driven LDATm pipeline (`ldatm-*`)
**Binding:** `.sdd/binding.toml` — constitution `.cursor/rules/architecture-principles.mdc`; `check_gate = python3 tooling/skill-sync/skill_sync.py check`; `test_gate = <none>`
**Inputs:** [MVP rehearsal spec](../sdd/specs/mobile-test-automation-mvp-rehearsal.spec.md), [MVP rehearsal tasks](../sdd/plans/mobile-test-automation-mvp-rehearsal.tasks.md), [MVP rehearsal results](mobile-test-automation-mvp-results.md), [existing rehearsal skill](../../tooling/ldatm-authoring-skill/SKILL.md), [SDD portable bundle](../../tooling/sdd-skills-bundle/_sdd/INSTALL.md), [ADR 0018](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md), [ADR 0019](../architecture/adrs/application/mobile-test-automation/0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md), [ADR 0020](../architecture/adrs/application/mobile-test-automation/0020-use-appium-3-behind-a-narrow-device-driver-port.md)

> Honesty tags as in ADR 0018: **[verified]** checked against this repository or host; **[probed 2026-11-17]** a command run on this Mac today; **[review]** from prior adversarial reviews; **[estimate]** a judgement, not a measurement; **[gated-on-data]** unmeasurable until a named input exists.

---

## 1. Intent, restated and confirmed

Restructure the multi-step LDATm capability-rehearsal workflow into a **self-driven, portable skill family (`ldatm-*`)** modeled on `sdd-lifecycle`, runnable in Cursor and Claude coding agents today and callable by custom pipeline agents later:

- **`ldatm-lifecycle`** — router and state-machine index over run artifacts.
- **`ldatm-intake`** — preflight discovery + a **mandatory 1-click HTML Glance Approval form** inside Cursor's or Claude's internal browser (catching intent/target misunderstandings before expensive device runs) + Appium/device provisioning.
- **`ldatm-resolve`** *(optional)* — interactive HITL screen-capture / walkthrough studio when test prose is ambiguous or when the human wants fast "show, don't tell" locator grounding.
- **`ldatm-author`** — prose (+ optional walkthrough trace) to one flat, zero-model replay script via the locator ladder (`id → text → structural → offset+under-tap`) plus local vision fallback.
- **`ldatm-replay`** — deterministic execution (`1×` single run or `20×` rehearsal streak) with per-step rung tracking and failure cause classification (`runner | test | data | environment | app`).
- **`ldatm-report`** — read-only verdict, pass/amber/fail breakdown, and stage wall-clock telemetry.

All non-LLM push/pull between the internal-browser HTML UI and the coding agent uses local CLI/HTTP tooling (`127.0.0.1`), burning **zero LLM calls** while waiting for human input. Pre–gate-1 governance (`AGENTS.md`) stays strictly in force: OSS subjects in `~/Documents/LDATm-subjects/` only, zero APP-1/bank data, held boards (`T01–T43`, `A01–A45`) untouched.

---

## 2. Premise audit

| # | Premise | Status | Evidence |
|---|---|---|---|
| P1 | Both Cursor and Claude provide an internal browser capable of rendering a local HTML form | **verified** | Cursor exposes `cursor-ide-browser` MCP (`browser_navigate`) **[verified]**; Claude Desktop exposes Preview/Browser pane via `.claude/launch.json` + `preview_start` (user-confirmed + docs verified). |
| P2 | An external server/MCP can unsolicited-push form submissions into an idle chat turn | **refuted (as raw push)** → **re-posed** | MCP is client-initiated (`tools/call`). Re-posed as **Request-Reply + Claim Check** (Hohpe & Woolf): agent starts `127.0.0.1` Python HTTP server, opens the URL in the internal browser, and awaits one blocking CLI `wait` command (0 LLM polling turns). |
| P3 | Claude Preview accepts query strings (`?token=...`) in `.claude/launch.json` `url` and leaves pages untouched | **refuted** | Claude Preview requires origin-only `url` in `launch.json` and defaults to `"autoVerify": true` (which lets the agent inspect/click its own preview). Fix: embed CSRF token in `GET /` HTML and set `"autoVerify": false` in `.claude/launch.json`. |
| P4 | Native mouse clicks on the macOS iOS Simulator window stream tap coordinates back to Appium | **refuted** | WebDriverAgent does not emit passive events for native OS clicks on Simulator. Fix for `ldatm-resolve`: mirror the live Appium screen inside `resolve_studio.py` in the internal browser so clicks on the canvas capture exact `(x, y)` → `page-source.xml` rung + M3 crop with 0 LLM calls per tap. |
| P5 | Separate Cursor/Claude skill folders can share one `manifest.toml` family, and `.py` scripts can live inside synced skill dirs | **refuted** | `tooling/skill-sync/skill_sync.py:111-125` requires byte-identical files across projections **[verified]**. Further, `[probed 2026-11-17]` running `.py` inside a synced skill dir creates `__pycache__/*.pyc` and trips `DRIFT ... exit 2`. Fix: follow `sdd-*` (`tooling/sdd-skills-bundle/`): agent-neutral `SKILL.md` with `{{placeholder}}` binding + all `.py` helpers isolated in non-synced `_ldatm/` (`skill_sync.py:88-93` walks `members` only **[verified]**). |
| P6 | Phase-1 MVP can read/write synthetic OSS credentials in `.env` | **verified** | Permitted in gitless `~/Documents/LDATm-subjects/` (`AGENTS.md`, AC-0.4/AC-0.5) provided zero bank/APP-1 data is touched and `.env` never enters this repository. |
| P7 | Existing `ldatm-authoring` is already the programme authoring arm | **refuted** | `tooling/ldatm-authoring-skill/SKILL.md:14` states it falls with the MVP rehearsal **[verified]**, and `mobile-test-automation-mvp-results.md:122-127` cites its git SHA as provenance. Naming the new stage `ldatm-author` avoids collision and preserves `ldatm-authoring` untouched (ADR 0018 G1). |
| P8 | Stage durations were measured in the first rehearsal | **refuted** | `mobile-test-automation-mvp-results.md:164` records that stage wall-clock totals were not measured **[verified]**. Every `ldatm-*` stage artifact will stamp `started_at` and `finished_at` so `ldatm-report` computes actual stage durations. |

---

## 3. Six candidate directions

1. **D1 — Stdlib Python Loopback Form (`127.0.0.1`) + Copy-JSON Fallback on One HTML Screen (Chosen bridge).**
   `intake_form.py` (`start`/`serve` + blocking `wait`) serves a schema-driven prefilled HTML form, writes `.env` + `intake.json` on `POST /submit`, and includes a `[Copy JSON]` fallback button. *Pros:* 1-click UX in both internal browsers, 0 LLM polling calls, zero third-party deps. *Cons:* ~150 LoC stdlib Python to maintain.
2. **D2 — Pure Static HTML + Copy-Paste JSON Only.**
   Static HTML generates JSON to clipboard; human pastes into chat. *Pros:* zero ports/processes. *Cons:* 2 user actions (click + paste) every run; secrets edited in HTML risk entering chat paste.
3. **D3 — Local stdio MCP Gate Server (`ldatm-hitl-mcp`).**
   Dedicated MCP server blocks `tools/call` on form submit. *Pros:* uniform tool call. *Cons:* 40–60s SDK tool timeouts clip human review time; requires per-IDE MCP config (`⚠️ Ask-first`).
4. **D4 — 5-Skill Pipeline (fold M2/M3 directly into `ldatm-author`, no separate `resolve`).**
   *Pros:* one fewer stage. *Cons:* loses the interactive HITL walkthrough ("show, don't tell") accelerator when prose is ambiguous.
5. **D5 — 6-Skill Pipeline with Optional Interactive `ldatm-resolve` Studio (Chosen stage topology).**
   `intake → [optional resolve] → author → replay → report` under `ldatm-lifecycle`. Normal prose skips `resolve`; ambiguous flows or fast-capture use `resolve_studio.py` in the internal browser to capture live taps into `navigation-trace.json`. *Pros:* Single Responsibility between human walkthrough capture and script generation; cuts 20–40 min live guessing. *Cons:* adds `navigation-trace.schema.json` + `resolve_studio.py`.
6. **D6 — `sdd-*`-Style Portable Bundle + `_ldatm/` Shared Runtime + `.ldatm/binding.toml` (Chosen repo layout).**
   Single `tooling/ldatm-skills-bundle/` source with `members = [6 skills]` projected to `.cursor/skills` and `.claude/skills`, plus `_ldatm/` holding schemas and Python CLIs outside `members`. *Pros:* zero Markdown duplication, immune to `__pycache__` sync drift, matches `tooling/sdd-skills-bundle/` **[verified]**. *Cons:* requires a thin `.ldatm/binding.toml` schema.

---

## 4. Hypotheses for the lead bundle (D1 + D5 + D6), validated

- **HV1 (Drift-free shared scripts):** Placing `.py` tools and JSON schemas in `tooling/ldatm-skills-bundle/_ldatm/` while listing only the six `ldatm-*` skill directories in `manifest.toml` `members` keeps `skill_sync.py check` exit `0` even if Python runs — **validated** against `tooling/skill-sync/skill_sync.py:88-93` **[verified]**.
- **HV2 (Zero-LLM HITL wait):** Splitting `intake_form.py` into `start`/`serve` + blocking `wait` lets Cursor (`browser_navigate`) and Claude (`preview_start` via `.claude/launch.json`) open the internal browser first and block in a single shell command — **validated** against Cursor tool schemas and Claude Preview config rules **[verified]**.
- **HV3 (Deterministic tap grounding in `ldatm-resolve`):** Intersecting internal-browser canvas `(x, y)` clicks with Appium `page-source.xml` bounds deterministically yields the ladder rung (`id → text → structural → offset+under-tap`) and tight crop coordinates (`r09_r10_wordpress_vision.py:380-409`) with zero model calls per tap — **validated** against existing subjects scripts **[verified]**.
- **HV4 (Provisioned OSS subjects):** `WordPress.app` (iOS 18 simulator) and Appium 3.9.0 / XCUITest 12.12.4 / prebuilt WDA + ADR 0019 vision venv are already installed in `~/Documents/LDATm-subjects/` **[verified]** (`mobile-test-automation-mvp-results.md:45-56`); `WordPress-wordpress-debug.apk` exists on disk while `uiautomator2@8.7.3` remains uninstalled **[verified]**.
- **HV5 (Governance & record preservation):** Keeping `tooling/ldatm-authoring-skill/` frozen and writing all run artifacts/scripts/`.env` under `~/Documents/LDATm-subjects/runs/` preserves ADR 0018 G1 and G3 **[verified]**.

---

## 5. Dependency structure

```text
_ldatm/ schemas + binding contract
   ├──► intake_form.py + .claude/launch.json ──► ldatm-intake
   ├──► resolve_studio.py ─────────────────────► ldatm-resolve (optional)
   └──► stage timing + verdict schema ─────────► ldatm-author ──► ldatm-replay ──► ldatm-report
                                                        ▲
                                         ldatm-lifecycle (router over all 5 stages)
```

---

## 6. Stage-1 gate outcome — recorded 2026-11-17

- **Bridge:** **D1** — stdlib Python localhost loopback form (`127.0.0.1`) rendered in Cursor / Claude internal browser with 1-click Glance Approval + Copy-JSON fallback; `.env` read/written in `LDATm-subjects/` for Phase 1 (strict vault/keychain hygiene remains in backlog).
- **Stages:** **D5** — 6 skills (`ldatm-lifecycle`, `ldatm-intake`, optional interactive `ldatm-resolve`, `ldatm-author`, `ldatm-replay`, `ldatm-report`).
- **Layout:** **D6** — `sdd-*`-style single source bundle (`tooling/ldatm-skills-bundle/` + `_ldatm/` + `.ldatm/binding.toml`) projected to `.cursor/skills` and `.claude/skills`; existing `tooling/ldatm-authoring-skill/` stays frozen as the closed rehearsal skill.
- **Platform scope:** **iOS live in Phase 1** (`WordPress.app`); Android schema-ready in `intake.json`, `UiAutomator2` install deferred.
- **Outcome class:** **Phase-1 MVP light spec** — advance to `sdd-spec` (`docs/sdd/specs/ldatm-pipeline-skills.spec.md` + `docs/sdd/plans/ldatm-pipeline-skills.tasks.md`).
