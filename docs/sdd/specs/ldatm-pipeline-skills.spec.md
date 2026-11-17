---
type: specification
title: 'Light spec: Phase-1 ldatm-* pipeline skills with internal-browser Glance HITL'
description: >-
  Light EARS specification (Phase-1 MVP carve-out) for the portable 6-skill
  ldatm-* pipeline family (ldatm-lifecycle, ldatm-intake, optional
  ldatm-resolve, ldatm-author, ldatm-replay, ldatm-report), shared _ldatm/
  schemas and zero-LLM localhost HTML tools for Cursor and Claude internal
  browsers, and .ldatm/binding.toml workspace binding.
tags: [sdd, specification, mobile-test-automation, ldatm-skills, hitl, appium]
---

# Light spec: Phase-1 `ldatm-*` pipeline skills

**Status:** DONE 2026-11-17 — `AC-0` through `AC-5` and `P00–P12` implemented and verified (selftests + live `run-20261117-gallery-smoke` on iPhone 16 / iOS 18 `WordPress.app`).
**Mode:** light spec under the **Phase-1 MVP carve-out** confirmed at the Stage-1 gate of 2026-11-17 ([brainstorm §6](../../research/mobile-test-automation-ldatm-lifecycle-skills-brainstorm.md)): one spec + task list, no separate plan document; constitution (`.cursor/rules/architecture-principles.mdc`) and `check_gate` (`python3 tooling/skill-sync/skill_sync.py check`) stay on.
**Governance header (`AGENTS.md` / ADR 0018 G1 & G3):** this specification builds Phase-1 skill prose and zero-LLM local HTML/CLI helpers for **open-source / synthetic subjects in `~/Documents/LDATm-subjects/` only**. It does **not** start the ADR 0018 spike, touches **no** APP-1 or bank data, starts **no** held task (`T01–T43`, `A01–A45`), and leaves `tooling/ldatm-authoring-skill/` untouched as the closed capability-rehearsal artifact. Every measurement produced on OSS subjects remains **indicative — never ADR 0018 gate-2 evidence**.

---

## 1. Problem and goal

The capability rehearsal proved that a coding agent can author flat Appium replay scripts with zero model calls on replay ([results §4](../../research/mobile-test-automation-mvp-results.md)), and exposed four workflow gaps when operated by a human in Cursor or Claude:

1. **No router or stage handoff:** stages were coordinated manually across ad-hoc scripts rather than through a lifecycle router like `sdd-lifecycle`.
2. **No Glance Gate before expensive device runs:** misread test targets, `.env` keys, or policies cost minutes of simulator/WDA work unless a human gets a fast **1-click glance approval** on prefilled settings first (Poka-Yoke).
3. **Slow blind-prose authoring (15–40 min per test):** when prose is ambiguous, letting the human tap through the live screen once ("show, don't tell") grounds locators faster than repeated LLM trial-and-error.
4. **Unmeasured stage durations:** results §5 (`HV7`) could not state average time per stage because stage start/end timestamps were never recorded.

**Goal:** deliver a self-driven, portable 6-skill `ldatm-*` family (`ldatm-lifecycle` router + `ldatm-intake` → `[optional] ldatm-resolve` → `ldatm-author` → `ldatm-replay` → `ldatm-report`) backed by stdlib-Python localhost HTML UIs in Cursor's and Claude's internal browsers, **zero LLM calls** on wait/tap/replay loops, and complete per-stage timing and verdict reporting.

---

## 2. Architecture, bundle layout, and placement

### 2.1 Architectural principles applied (G1 — what each abstraction buys vs simpler rejected option)

- **Dependency Inversion & Externalized Binding (`sdd-*` pattern):** skill bodies in `tooling/ldatm-skills-bundle/ldatm-*/SKILL.md` are coding-agent-neutral and resolve host/workspace specifics from `.ldatm/binding.toml` (`{{placeholder}}` tokens). *Simpler thing rejected:* separate forked `.cursor/skills` and `.claude/skills` prose trees, which drift silently or fail `skill_sync.py check`.
- **Request-Reply + Claim Check (Hohpe & Woolf):** `intake_form.py` and `resolve_studio.py` exchange data with the internal browser over `127.0.0.1` HTTP, persist canonical JSON files under `~/Documents/LDATm-subjects/runs/<run-id>/`, and return only redacted file paths + status to the coding agent's blocking CLI wait. *Simpler thing rejected:* LLM polling loops (burns tokens) or copy-paste-only HTML (2 actions + secret-paste risk; retained as an inline fallback button on the same form).
- **Single Responsibility & Optional Escape Hatch:** `ldatm-resolve` owns interactive human tap-to-locator capture; `ldatm-author` owns deterministic replay-script emission. Normal clear-prose runs skip `ldatm-resolve` completely.

### 2.2 Repository vs Subjects placement (ADR 0018 G3)

| Artifact | Location | Synced to `.cursor/skills` & `.claude/skills`? |
|---|---|---|
| Six skill definitions: `ldatm-lifecycle`, `ldatm-intake`, `ldatm-resolve`, `ldatm-author`, `ldatm-replay`, `ldatm-report` | `tooling/ldatm-skills-bundle/<skill>/SKILL.md` (+ per-skill binding docs) | **Yes** — single `[[family]]` `id = "ldatm"` in `tooling/skill-sync/manifest.toml` |
| Shared schemas & stdlib-Python CLIs (`intake_form.py`, `resolve_studio.py`, `report_build.py`, `schemas/*.json`, `binding.schema.md`, `binding.template.toml`) | `tooling/ldatm-skills-bundle/_ldatm/` | **No** (`skill_sync.py:88-93` walks `members` only, preventing `__pycache__` drift) |
| Workspace binding instance + Claude Preview config | `.ldatm/binding.toml` + `.claude/launch.json` (`autoVerify: false`, `autoPort: true`) | n/a (workspace config) |
| Run artifacts (`intake.json`, `navigation-trace.json`, `<test>.py`, `replay-log.jsonl`, `verdict.json`, `verdict.md`), `.env` credentials, screenshots, UI trees, crops, app builds | `~/Documents/LDATm-subjects/` only (`runs/<run-id>/`) | **Never in this repository** |

---

## 3. Canonical stage artifacts & schemas (`_ldatm/schemas/`)

Every stage artifact stamps `started_at` and `finished_at` (ISO-8601 UTC) plus `duration_s` so `ldatm-report` computes exact per-stage durations.

1. **`intake.json` (`intake.schema.json` — produced by `ldatm-intake`):**
   - `run_id`, `started_at`, `finished_at`, `duration_s`
   - `test_source`: `{ "kind": "prose", "path": "<abs-path>" }`
   - `target`: `{ "platform": "ios" | "android", "app_path": "<abs-path>", "device_name": "...", "udid": "...", "platform_version": "...", "appium_url": "http://127.0.0.1:4723" }`
   - `credentials`: `{ "env_path": "<abs-path-in-LDATm-subjects>", "keys_present": ["WP_ADMIN_USER", "..."] }` *(never raw secret values)*
   - `run_profile`: `"single"` (`1×` clean-reset pass) | `"rehearsal"` (`20×` fresh-install, `3` consecutive green pass)
   - `policies`: `{ "on_subject_unreachable": "stop" | "ask", "on_unlocated_step": "resolve_studio" | "abort", "on_weaker_rung": "amber_continue" | "stop", "stop_loss_minutes": 60, "stop_loss_usd": 25 }`
   - `approval`: `{ "approved_by": "hitl", "approved_at": "...", "channel": "http_post" | "chat_json_paste" }`
   - `provision`: `{ "status": "ready" | "deferred_android" | "failed", "pins_verified": true, "pin_deviations": [], "session_boot_s": 0.0 }`

2. **`navigation-trace.json` (`navigation-trace.schema.json` — optional, produced by `ldatm-resolve`):**
   - `run_id`, `started_at`, `finished_at`, `duration_s`
   - `steps[]`: `{ "index": 1, "action": "tap" | "type" | "scroll" | "snapshot", "tap_xy": [x, y], "text_input_redacted": "...", "intent_note": "...", "resolved_rung": "id" | "text" | "structural" | "offset+under-tap" | "vision_crop", "locator": {...}, "crop_path": null | "<abs-path>", "page_source_path": "<abs-path>", "screenshot_path": "<abs-path>" }`

3. **`author-meta.json` + `<slug>.py` (produced by `ldatm-author`):**
   - `run_id`, `started_at`, `finished_at`, `duration_s`, `status` (`"authored"` | `"attempted_and_failed"`), `failure_reason`, `script_path`, `agent`, `model`, `skill_commit`, `steps_authored`, `rung_counts`, `used_navigation_trace` (`bool`).

4. **`replay-log.jsonl` (produced by `ldatm-replay`):**
   - One JSON object per replay run: `run`, `started_at`, `finished_at`, `duration_s`, `reset_s`, `install_s`, `session_start_s`, `result` (`"pass"` | `"amber"` | `"fail"`), `cause_class` (`null` | `"runner"` | `"test"` | `"data"` | `"environment"` | `"app"`), `stall_count`, `steps[]` (`name`, `authored_rung`, `resolving_rung`, `amber`, `skipped`, `latency_s`, `page_source_s`, `screenshot_s`).

5. **`verdict.json` + `verdict.md` (`verdict.schema.json` — produced by `ldatm-report`):**
   - `run_id`, `test_id`, `run_profile`, `verdict` (`"PASS"` | `"AMBER"` | `"FAIL"`), `runs_executed`, `pass_count`, `amber_count`, `fail_count`, `pass_rate_pct`, `fail_rate_pct`, `three_consecutive_green` (`bool`), `cause_breakdown`, `rung_breakdown`, `stage_durations_s` (`intake`, `resolve`, `author`, `replay_total`, `replay_avg_per_run`, `report`, `pipeline_total`).

---

## 4. Acceptance criteria (EARS — failure paths first)

### AC-0 — Hygiene, sync gate, and anti-self-approval

- **AC-0.1 (IF-THEN, bytecode & drift guard).** IF any Python helper lives inside a synced `ldatm-*` skill directory or writes `__pycache__` under `.cursor/skills/` or `.claude/skills/`, THEN `check_gate` fails; all `.py` helpers MUST live in `tooling/ldatm-skills-bundle/_ldatm/`, run under `python3 -B` (`PYTHONDONTWRITEBYTECODE=1`), and `python3 tooling/skill-sync/skill_sync.py check` MUST exit `0`.
- **AC-0.2 (IF-THEN, G3 boundary).** IF any run artifact, `.env` file, screenshot, UI tree, vision crop, or authored replay script enters this Git repository, THEN the hygiene check fails.
- **AC-0.3 (IF-THEN, HITL integrity).** IF a coding agent submits or clicks **Approve** on the `intake_form.py` HTML page on the human's behalf, THEN it violates the Glance Gate invariant; `.claude/launch.json` MUST set `"autoVerify": false`, `intake_form.py` MUST embed a one-time CSRF token inside the served HTML form (with zero query parameters on the localhost URL so Claude Preview accepts the origin), and skill prose MUST forbid agent submission.
- **AC-0.4 (Ubiquitous).** `tooling/ldatm-authoring-skill/` remains byte-identical to its closed rehearsal state; held boards (`T01–T43`, `A01–A45`) and the ADR 0018 bank-app spike remain unstarted.

### AC-L — `ldatm-lifecycle` (Router)

- **AC-L.1 (IF-THEN).** IF the user invokes a named stage skill directly (`/ldatm-intake`, `/ldatm-resolve`, `/ldatm-author`, `/ldatm-replay`, `/ldatm-report`), THEN that skill executes directly without re-running `ldatm-lifecycle`.
- **AC-L.2 (IF-THEN).** IF `.ldatm/binding.toml` is missing on first run, THEN the skill inspects the workspace, proposes binding values, requires human confirmation before running any gate/device command, and persists `.ldatm/binding.toml` (matching `sdd-*` `FIRST_RUN.md`).
- **AC-L.3 (Ubiquitous).** `ldatm-lifecycle` inspects `LDATm-subjects/runs/<run-id>/`, routes sequentially (`intake → [resolve when requested or escalated] → author → replay → report`), and runs post-Intake stages self-driven without extra HITL prompts unless a policy in `intake.json` explicitly triggers an interrupt.

### AC-1 — `ldatm-intake` (Preflight + Internal-Browser Glance Form + Provision)

- **AC-1.1 (IF-THEN, pre-registration order).** IF simulator boot or Appium session creation runs before `intake.json` has been HITL-approved and written to disk, THEN `ldatm-intake` fails its order invariant.
- **AC-1.2 (IF-THEN, fallback path).** IF loopback `POST /submit` cannot reach `127.0.0.1`, THEN clicking **[Copy JSON for Chat]** on the HTML form validates all fields client-side against the schema rules and copies the JSON payload (with secret values omitted/kept on disk or flagged) so `intake_form.py --apply-json` records the identical `intake.json`.
- **AC-1.3 (IF-THEN, subject unreachable).** IF Appium/simulator provisioning fails to boot the target app, THEN `provision.status = "failed"` is recorded in `intake.json` and execution halts (or prompts 1-click choice if `on_subject_unreachable = "ask"`) — never silently swapping targets.
- **AC-1.4 (WHEN, Glance Gate).** WHEN `ldatm-intake` runs (unless `--resume <approved-intake.json>` is explicitly supplied), `intake_form.py` scans `~/Documents/LDATm-subjects/` to prefill detected prose tests, `.app`/`.apk` binaries, simulator UDIDs, `.env` keys, and default policies, serves the form on `127.0.0.1`, opens it in the IDE internal browser (Cursor `browser_navigate` or Claude `preview_start`), and waits via one blocking CLI `wait` command (**zero LLM calls** while waiting) until HITL clicks **[Approve & Start]**.
- **AC-1.5 (WHEN, `.env` read/write).** WHEN HITL edits or adds `.env` key-values in the Glance Form and submits, `intake_form.py` writes them directly to the selected `.env` file (`0600` permissions) in `LDATm-subjects/` and emits only key names (never secret values) to stdout and `intake.json`.
- **AC-1.6 (WHERE, platform scope).** WHERE `platform = "ios"`, Provision verifies ADR 0020 pins (recording any deviation before continuing) and verifies a warm prebuilt-WDA session; WHERE `platform = "android"`, `intake.json` validates cleanly and records `provision.status = "deferred_android"` unless `uiautomator2` is installed.

### AC-2 — `ldatm-resolve` (Optional Interactive Screen-Capture Studio)

- **AC-2.1 (IF-THEN, zero-overhead default).** IF `ldatm-resolve` is not manually invoked by HITL and `ldatm-author` resolves all required controls from prose, THEN `ldatm-resolve` does not run.
- **AC-2.2 (WHEN, interactive tap capture).** WHEN `ldatm-resolve` runs, `resolve_studio.py` serves a live Appium screen mirror in the IDE internal browser (`127.0.0.1`); each HITL tap/type on the mirrored canvas resolves `(x, y)` against `page-source.xml` into the highest ladder rung (`id → text → structural → offset+under-tap`, plus a tight M3 crop if blind), executes the action on Appium, refreshes the frame, and appends the step to `navigation-trace.json` with **zero LLM calls per tap** (plus a **[Snapshot Current Screen]** button for gestures performed directly on the native simulator window).

### AC-3 — `ldatm-author` (Script Authoring)

- **AC-3.1 (IF-THEN, escalation or stop-loss).** IF a required control cannot be located on any ladder rung (including deterministic local ADR 0019 vision crop match when available), THEN `ldatm-author` routes to `ldatm-resolve` when `on_unlocated_step = "resolve_studio"` or halts with `status = "attempted_and_failed"` when `"abort"` or when `stop_loss` (`60` min / `$25`) is reached — never swapping the test.
- **AC-3.2 (Ubiquitous).** `ldatm-author` reads `intake.json` (and `navigation-trace.json` when present, preferring its human-grounded locators), walks `id → text → structural → offset+under-tap` (`+ vision_crop` fallback) on a live Appium session for any remaining steps, writes `author-meta.json` (`agent`, `model`, `skill_commit`, timestamps), and emits one flat standalone Python replay script in `LDATm-subjects/runs/<run-id>/` that makes **zero model calls**.

### AC-4 — `ldatm-replay` (Deterministic Replay & Classification)

- **AC-4.1 (IF-THEN, Amber rule).** IF any step resolves on a lower rung than `authored_rung` (or weaker `under_tap`), THEN that step is flagged `amber = true` and that run's result is `amber` (never `pass`, never counting toward consecutive greens).
- **AC-4.2 (IF-THEN, cause classification).** IF a replay run fails, THEN `ldatm-replay` classifies the failure into exactly one of `runner | test | data | environment | app` from session, simulator, and local server logs before appending to `replay-log.jsonl`, and does **not** trigger automatic script rewriting.
- **AC-4.3 (WHERE, run profile).** WHERE `run_profile = "single"`, `ldatm-replay` executes `1` clean-reset run (`PASS` = `1/1` green); WHERE `run_profile = "rehearsal"`, `ldatm-replay` executes `20` fresh-install + state-reset runs (`PASS` = `≥3` consecutive green runs), recording install, reset, session-start, page-source, screenshot latencies, and WDA stalls (`≥15s`).

### AC-5 — `ldatm-report` (Read-Only Verdict & Stage Timing Report)

- **AC-5.1 (IF-THEN, immutability).** IF `ldatm-report` mutates or overrides any `result` or `cause_class` in `replay-log.jsonl`, THEN report validation fails.
- **AC-5.2 (Ubiquitous).** A deterministic CLI (`report_build.py`, zero LLM required) reads `intake.json`, optional `navigation-trace.json`, `author-meta.json`, and `replay-log.jsonl`, validates and writes `verdict.json` + `verdict.md` (with executed test/run counts, pass/amber/fail %, cause breakdown, rung breakdown, and per-stage + average-per-run durations), and presents the summary in chat (or internal browser).

---

## 5. Traceability (`Brainstorm HV` ↔ `Spec AC` ↔ `Tasks`)

| Hypothesis / Goal | Acceptance Criteria | Tasks (`ldatm-pipeline-skills.tasks.md`) |
|---|---|---|
| Baseline & sync hygiene (`HV1`, `HV5`) | AC-0.1, AC-0.2, AC-0.4 | P00, P01, P10, P12 |
| Internal-browser Glance HITL & `.env` (`HV2`, `P3`, `P6`) | AC-0.3, AC-1.1..AC-1.6 | P02, P03, P06 |
| Optional interactive `ldatm-resolve` (`HV3`, `P4`) | AC-2.1, AC-2.2 | P04, P07 |
| Self-driven router, author, replay, report (`HV4`, `P8`) | AC-L.1..L.3, AC-3.1..3.2, AC-4.1..4.3, AC-5.1..5.2 | P01, P05, P06, P08, P09, P11 |

---

## 6. Clarify — targeted questions for sign-off (each with a recommended default)

- **CQ1 — Default `run_profile` preselected on the Intake Glance Form.** Preselect `single` (`1×` clean-reset run for fast day-to-day verification — **recommended**), with `rehearsal` (`20×` fresh-install streak) one radio-click away on the same form?
- **CQ2 — `.env` editor mode in the Intake Glance Form.** Render detected `.env` keys with masked inputs (`••••••`, reveal/edit toggle, saved directly to disk mode `0600`, values never printed to stdout — **recommended**), or render `.env` file-path selector only?
- **CQ3 — End-to-end verification scope (Task P11).** Run a live smoke verification on `ui-tests/gallery-block.md` (`WordPress.app`, iPhone 16 / iOS 18 simulator, `single` profile) exercising the Glance Form + replay + `verdict.md`, plus a dry-run selftest of `resolve_studio.py` (**recommended**), or run offline fixture selftests only?
- **CQ4 — Pre-existing untracked `.pyc` cleanup (Task P00).** Remove the untracked `.cursor/skills/okf-curator/scripts/__pycache__/_binding.cpython-314.pyc` left on disk (`[probed 2026-11-17]`) so baseline `skill_sync.py check` starts at exit `0` before `P01` (**recommended**)?

---

## 7. Sign-off gate

**Approve:** this light spec (`AC-0` through `AC-5`), individual answers to `CQ1–CQ4` below, and the task list [`docs/sdd/plans/ldatm-pipeline-skills.tasks.md`](../plans/ldatm-pipeline-skills.tasks.md) — then `sdd-implement` may begin at `P00`/`P01`. **A bare "yes" is not multi-option consent.**

*Sign-off record: 2026-11-17.*

- **CQ1 — default `run_profile`.** `single` (`1×` clean-reset run) preselected on the Intake Glance Form; `rehearsal` (`20×` fresh-install streak) selectable via radio button on the same form.
- **CQ2 — `.env` editor mode.** Masked key-value inputs (`••••••`) with reveal/edit toggle in the Intake Glance Form, written directly to disk mode `0600` in `LDATm-subjects/`, zero secret values emitted to stdout or `intake.json`.
- **CQ3 — end-to-end verification scope (P11).** Live iOS simulator smoke on `ui-tests/gallery-block.md` (`WordPress.app`, iPhone 16 / iOS 18, `single` profile) exercising the Glance Form + replay + `verdict.md`, plus `resolve_studio.py` trace selftest.
- **CQ4 — baseline `.pyc` cleanup (P00).** Remove untracked `.cursor/skills/okf-curator/scripts/__pycache__/` so `skill_sync.py check` starts green at `0` before `P01`.
