---
type: specification
title: 'Light spec: ldatm-* pipeline hardening (oracle, cause-class, report, gate, secrets)'
description: >-
  Follow-on light EARS specification that hardens the Phase-1 ldatm-* pipeline
  after the 2026-11-17 adversarial review + live gallery-block validation.
  Makes a PASS verdict earned (real success oracle), completes 5-way cause
  classification, fixes the report projection (setup-step amber, amber %),
  hardens the apply-json/--resume gate and schema secret checks, removes a
  secret-in-argv leak, and fixes the Android fall-through.
tags: [sdd, specification, mobile-test-automation, ldatm-skills, hardening, hitl]
---

# Light spec: `ldatm-*` pipeline hardening

**Status:** APPROVED 2026-11-17 — signed off `CQ-H1..CQ-H3` (§5); `/sdd-implement` in progress. `CQ-H2` resolved as an expanded taxonomy + reviewer-gated `pass_with_deviation` (see §5), which revises `AC-H1`/`AC-H2`/`AC-H3` below. **Amended by reference 2026-12-09:** [`ldatm-author-intent-binding.spec.md`](ldatm-author-intent-binding.spec.md) §3 (SPEC-OK 2026-12-09). AC-H3.3 stays the replay-time path for `pass_with_deviation`. The interactive review loop that §4 deferred is that spec's AC-IB6, with [ADR 0022](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md). AC-H4.1's served one-time token binds each ask answer and each review decision, with a token of its own per form. The criterion text below is unchanged; where the two conflict, that spec governs.
**Predecessor:** [`ldatm-pipeline-skills.spec.md`](ldatm-pipeline-skills.spec.md) (DONE 2026-11-17). This spec does not reopen `AC-0..AC-5`; it adds `AC-H0..AC-H6`.
**Evidence:** [`../../research/mobile-test-automation-ldatm-pipeline-adversarial-review.md`](../../research/mobile-test-automation-ldatm-pipeline-adversarial-review.md) — 12 CONFIRMED + 2 PLAUSIBLE findings (`F1..F13`) + a live `run-20261117-203535` PASS whose independent DB check found 0 persisted artifacts.
**Governance header (`AGENTS.md` / ADR 0018 G1 & G3):** OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1/bank data, no held task. Every measurement stays **indicative — never ADR 0018 gate-2 evidence**. **Freeze scope:** AC-0.4 freezes `tooling/ldatm-authoring-skill/` (the closed rehearsal artifact) — **not** the `tooling/ldatm-skills-bundle/ldatm-*` skills, which this spec intentionally edits.

---

## 1. Problem and goal

The live validation proved the pipeline runs end-to-end and the harness (gate, provision, replay loop, report immutability, hygiene) is sound — but the **verdict is a weak oracle**: a PASS is minted from "no step missed," not "the expected outcome happened." The gallery run PASSED while the WordPress DB held **0 attachments and 0 posts**; the same PASS would be produced if the upload hung or the gallery were broken. Secondary gaps: one of the five cause classes is unreachable, app refusals are mislabeled `test`, an amber *setup* step is reported as a clean PASS, the amber % AC-5.2 mandates is never emitted, the `apply-json`/`--resume` gate accepts a forgeable approval, the intake schema's secret check is structural-only, a DB password is passed in docker argv, and Android with `uiautomator2` installed falls through to the iOS boot probe.

**Goal:** make a PASS *earned* and the telemetry trustworthy, without regressing any `AC-0..AC-5` behavior or the zero-LLM / G3 / hygiene guarantees.

---

## 2. Acceptance criteria (EARS — failure paths first)

### AC-H0 — No regression, gate stays green (Ubiquitous)
`python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` and `python3 tooling/skill-sync/skill_sync.py check` MUST exit `0` after every task; no run artifact / `.env` / screenshot / `__pycache__` enters this repository; `tooling/ldatm-authoring-skill/` stays byte-identical; held boards stay unstarted.

### AC-H1 — A PASS is earned by the end-state, not by step survival (F1, F2, F3)
- **AC-H1.1 (IF-THEN, success signal gates pass).** IF a test's terminal assertion step defines a success signal (e.g. `wait_text`/`wait_id` such as `Image Block. Row 1`) and that signal is **not** observed within its wait window, THEN the run result MUST be `fail` with a `cause_class` derived from evidence (never a hardcoded default) — **never `pass`**. A terminal step MUST NOT fall through to `pass` on "no amber, no miss." A deviation (weaker-rung / weaker `under_tap` resolution) yields `amber`, which becomes `pass_with_deviation` only via AC-H3.3; absent that approval it stays `amber`.
- **AC-H1.2 (IF-THEN, end-state count).** IF the test asserts a gallery/collection of N items, THEN the emitted script MUST assert the editor end-state in `page_source` (the expected block(s) present **and** image-cell count `>= N`), not merely that N picker thumbnails were tappable.
- **AC-H1.3 (Ubiquitous, honest telemetry).** An outcome field that was never evaluated (e.g. `post_created`, `confirmed`) MUST be emitted as `null` / `"not_checked"` (or omitted), never a default value (`false`/`null`) that reads as "checked and negative."

### AC-H2 — Seven-way cause classification is complete and evidence-based (F4, F5, F13; `CQ-H2a`)
- **AC-H2.0 (Ubiquitous, expanded taxonomy).** The cause taxonomy MUST be seven-way: `environment`, `infra`, `app`, `data`, `test`, `runner`, `session_crash`, where `environment` = device/OS/simulator pin or boot state; `infra` = off-device infrastructure the test depends on (tunnel down, WordPress/docker/DB unreachable, network); `session_crash` = the Appium session/WDA/driver crashed, disconnected, or failed to establish; `runner` = a logic fault in the replay runtime itself (e.g. a `KeyError`); `app`/`data`/`test` unchanged. `verdict.schema.json` `cause_breakdown` MUST carry all seven keys.
- **AC-H2.1 (IF-THEN, data reachable).** IF a run fails on a seed/precondition shortfall with a healthy app+env (e.g. empty photo library, missing account/seed row), THEN `cause_class` MUST be `data` — `data` MUST be reachable, not shadowed by `locator_miss → test`.
- **AC-H2.2 (IF-THEN, evidence before classify).** IF any step misses (plain tap or tap-many), THEN dialog / device-log / server-access evidence MUST be gathered **before** classification, and an observed app-error dialog or device-log refusal MUST outrank a bare `locator_miss → test` (so app refusals classify `app`).
- **AC-H2.3 (IF-THEN, vision rung ranked).** IF `authored_rung == "vision_crop"`, THEN the replay rank table MUST contain `vision_crop` and the weaker-rung check MUST be guarded (`authored in RANK and resolving in RANK`) so no `KeyError` is mislabeled `runner`.

### AC-H3 — The report projects degradation faithfully (F6, F7)
- **AC-H3.1 (IF-THEN, setup amber counts).** IF any `setup_steps[]` entry resolved on a weaker rung than authored (or a weaker `under_tap`), THEN `report_build.py` MUST treat the run as `amber` — the amber/rung scan MUST iterate `setup_steps + steps`, never `steps` alone.
- **AC-H3.2 (Ubiquitous, amber %).** `verdict.json`/`.md`/`.html` and `verdict.schema.json` MUST carry `amber_rate_pct` alongside `pass_rate_pct`/`fail_rate_pct`.
- **AC-H3.3 (IF-THEN, pass_with_deviation is HITL-gated; `CQ-H2b`).** IF a run is `amber` (a deviation is present) AND a human reviewer records an approval **bound to this run's served gate token** (per AC-H4.1) with a non-empty `justification`, THEN the verdict MUST project `pass_with_deviation` carrying `review = {reviewed, reviewer, justification, token}`; absent that bound approval it MUST stay `amber` — a deviation MUST NOT self-promote to a clean `pass`. `verdict.schema.json` MUST add the `PASS_WITH_DEVIATION` verdict and the `review` object. **Deferred (out of scope for this board):** the interactive post-run review UI/loop is a new HITL loop captured as a follow-up spec + ADR; this board builds only the verdict-model support (schema fields, oracle/report projection) and the token-bound reviewed-flag it reuses from AC-H4.1 — it does not serve a review form.

### AC-H4 — The approval gate and schema reject forgery and secret content (F8, F10)
- **AC-H4.1 (IF-THEN, bound approval).** IF `apply-json` or `--resume` writes an `intake.json` that is not bound to a token issued by a served Glance form for this run, THEN it MUST be rejected; `provision` MUST refuse an `intake.json` whose approval lacks that binding. (Per `CQ-H3`: a bar-raise binding, not a cryptographic guarantee against a same-host agent — see the refuted D1 note in the evidence doc.)
- **AC-H4.2 (IF-THEN, content secret-check).** IF `keys_present[]` contains a `KEY=value` item, or any string field (`provision.notes`, `test_source.*`, `credentials.*`) contains secret-like content, THEN `schema_check.py`/`validate_payload` MUST reject it — the secret check MUST be content-based, not structural-only.

### AC-H5 — No secret value in argv; serialized-log redaction (F11, F12)
- **AC-H5.1 (IF-THEN, no argv secret).** IF a replay/DB helper invokes a subprocess needing a secret (e.g. `MYSQL_PWD`), THEN the value MUST pass via the child environment (`env=`, `-e NAME` name-only), never as a command argument visible in the host process table.
- **AC-H5.2 (Ubiquitous, final redaction).** Redaction MUST include a final pass over the fully serialized log line, covering common transforms (whitespace-stripped, URL-encoded, `base64(user:secret)`), not only exact substrings.

### AC-H6 — Android path is defined, never the iOS boot probe (F9)
- **AC-H6.1 (WHERE, android).** WHERE `platform == "android"` and `appium-uiautomator2-driver` is installed, `provision` MUST take a defined UiAutomator2 path or record a distinct status and return — it MUST NOT run iOS pin checks or an XCUITest boot probe against a `.apk`.

---

## 3. Traceability (`Finding ↔ AC ↔ Task`)

| Finding (sev) | AC | Tasks |
|---|---|---|
| F1 weak oracle (critical), F2 thumbnail count (med), F3 unevaluated telemetry (med) | AC-H1 | H01, H02, H03 |
| F4 `data` unreachable (high), F5 miss→test short-circuit (high), F13 `vision_crop` KeyError (low) | AC-H2.1–H2.3 | H01, H03 |
| `CQ-H2a` expanded taxonomy (`infra`, `session_crash`) | AC-H2.0 | H01, H03, H06 |
| F6 setup amber→PASS (high), F7 amber % missing (med) | AC-H3.1, AC-H3.2 | H05, H06, H03 |
| `CQ-H2b` reviewer-gated `pass_with_deviation` | AC-H3.3 | H01, H05, H06, H07 |
| F8 forgeable apply-json/resume (med), F10 structural secret-check (med) | AC-H4 | H07, H09 |
| F11 substring redact (med), F12 DB pass in argv (low) | AC-H5 | H01 |
| F9 Android fall-through (med) | AC-H6 | H08 |

---

## 4. Non-goals

No new test subjects or corpora; no ADR 0019 vision tier build (only make `vision_crop` rank-safe); no rehearsal (20×) run; no change to the `single`/`rehearsal` profiles, the locator ladder order, or the HTTP CSRF/`autoVerify:false` design (validated as working). The flat-script property is revisited only as far as `CQ-H1` decides. **Deferred to a follow-up spec + ADR (not built here):** the interactive post-run deviation-**review** UI/loop that lets a human approve a `pass_with_deviation` live — this board builds only the verdict-model support and the token-bound reviewed-flag it reuses (AC-H3.3), not a served review form.

## 5. Clarify — sign-off questions (each with a recommended default)

- **CQ-H1 — Where the oracle/cause/redaction logic lives.** Extract it into one tested `tooling/ldatm-skills-bundle/_ldatm/replay_runtime.py` that authored scripts import (**recommended** — one red/green-tested contract; consciously revises the authored script's "no shared harness" note to "flat + one import from the versioned `_ldatm/` runtime"), or keep scripts fully standalone and enforce the contract through `ldatm-author`/`ldatm-replay` prose + an emitted-script lint?
- **CQ-H2 — Missing terminal success signal → `fail` or `amber`.** Record `fail` with `cause_class` from evidence (**recommended** — a terminal assertion that never fired is a failed test, not a degraded pass), or `amber`?
- **CQ-H3 — `apply-json`/`--resume` binding.** Bind to the one-time token issued by a served Glance form for this run (**recommended** — raises the bar from "any JSON" to "JSON bound to a served gate," consistent with the already-intended review-fix; a determined same-host agent can still self-approve, which the refuted D1 finding documents as accepted), or add a human-entered nonce displayed only in the form?

**Sign-off record (2026-11-17, owner `rajnish.khatri`).** `AC-H0..AC-H6` approved with the `CQ-H2`-driven revisions above. Multi-option consent recorded:
- **CQ-H1 → shared runtime.** `tooling/ldatm-skills-bundle/_ldatm/replay_runtime.py` is the single tested home; authored scripts import it (the "no shared harness" note is consciously revised to "flat + one import from the versioned `_ldatm/` runtime").
- **CQ-H2 → expanded taxonomy + reviewer-gated `pass_with_deviation`** (not the bare `fail`/`amber` default). (a) Failures carry an evidence-based `cause_class` over a **seven-way** taxonomy (`environment`, `infra`, `app`, `data`, `test`, `runner`, `session_crash`) — AC-H2.0. (b) A deviation can become `pass_with_deviation` only when a human reviewer approves it, bound to this run's served gate token, with a justification — AC-H3.3; the interactive review loop itself is deferred (§4).
- **CQ-H3 → served one-time token binding** for `apply-json`/`--resume` (AC-H4.1), and the same token binds the AC-H3.3 reviewed-flag.

The task list [`../plans/ldatm-pipeline-hardening.tasks.md`](../plans/ldatm-pipeline-hardening.tasks.md) is reshaped for these decisions (H01/H03/H05/H06/H07); `/sdd-implement` begins at `H00`.
