---
type: research
title: 'Adversarial review + live `/ldatm-lifecycle` validation (gallery-block, iPhone 16 / iOS 18)'
description: >-
  Results of an adversarial review of the implemented Phase-1 ldatm-* pipeline
  skills against ldatm-pipeline-skills.spec.md, plus a fresh end-to-end live
  validation of /ldatm-lifecycle driving ui-tests/gallery-block.md on the
  iPhone 16 / iOS 18.0 simulator (run-20261117-203535). What worked, what
  failed, and prioritized improvements for the next version.
tags: [research, mobile-test-automation, ldatm-skills, adversarial-review, validation, hitl]
---

# Adversarial review + live `/ldatm-lifecycle` validation

> **Indicative measurement on an OSS subject (`WordPress.app`) only — never ADR 0018 gate-2 evidence** (AGENTS.md / ADR 0018 G1 & G3). No APP-1/bank data, held boards, or ADR 0018 spike were touched. No run artifacts, `.env`, or captures were written into this repository.

**Date:** 2026-11-17
**Subject under test (SUT):** the implemented Phase-1 `ldatm-*` pipeline skills (spec: [`ldatm-pipeline-skills.spec.md`](../sdd/specs/ldatm-pipeline-skills.spec.md), marked DONE 2026-11-17).
**Live run:** `run-20261117-203535` — `ui-tests/gallery-block.md` on **iPhone 16 / iOS 18.0** (`WordPress.app`), `single` profile, agent `claude` / model `claude-opus-4-8`.
**Method:** two tracks — (A) a 26-agent adversarial review of the skills/helpers/schemas/artifacts, each finding independently verified; (B) a genuine fresh end-to-end `/ldatm-lifecycle` run with a human 1-click Glance approval, plus an independent WordPress-DB ground-truth check.

---

## 1. Executive summary

- **The pipeline runs end-to-end and the plumbing is sound.** A fresh `/ldatm-lifecycle` drove `intake → provision → author → replay → report` to a **schema-valid PASS** verdict on the iPhone 16 / iOS 18 simulator. The HITL Glance Gate, CSRF approval, `.env` 0600 isolation, pin/WDA provisioning, deterministic zero-LLM replay, report immutability, and the sync/hygiene gate all behaved as specified.
- **Portability is confirmed.** A `claude`/Opus-adapted authored script replayed **identically** to the prior `cursor`/Gemini original (same PASS, same rung profile `id×8 / text×2 / structural×1`). The coding-agent-neutral design holds across agents.
- **The verdict's *meaning* is the central weakness.** The adversarial review produced **26 findings — 12 CONFIRMED, 2 PLAUSIBLE, 4 refuted** (8 low/info below the verify threshold). The headline, confirmed by two independent reviewers *and* corroborated live, is that **a PASS is minted from "no step missed," not from "the expected outcome happened."** For `gallery-block.md` the run returns PASS even if the image upload hangs or the gallery is broken; the independent DB check found **0 attachments and 0 posts** — the PASS carries **zero server-side evidence** and rests on a single client-side editor locator.
- **Net:** the pipeline is a trustworthy *harness* but currently a weak *oracle*. The top next-version investment is making PASS *earned* (assert the actual end-state), followed by cause-classification completeness and the report-projection fixes.

| Track | Result |
|---|---|
| A — Adversarial review | 26 findings; **12 CONFIRMED + 2 PLAUSIBLE**; 4 refuted; 8 low/info |
| B — Live `/ldatm-lifecycle` | **PASS** (`run-20261117-203535`), schema-valid; pipeline total **846 s** |
| B — Independent DB ground truth | **0 attachments / 0 posts persisted** — PASS has no server-side evidence |

---

## 2. What worked well

### 2.1 Live lifecycle (observed this run)

- **HITL Glance Gate (AC-0.3, AC-1.4).** `intake_form.py` served the prefilled form on `127.0.0.1`, embedded a per-process CSPRNG CSRF token (`secrets.token_urlsafe(24)`), and blocked on a zero-LLM CLI `wait`. The human's single click drove a CSRF-validated `POST /submit` that wrote a schema-valid `intake.json` (`approval.approved_by="hitl"`, `channel="http_post"`) and shut the server down. The `http_post` loopback **works under Claude Desktop Preview**, not only Cursor.
- **Pre-registration order invariant (AC-1.1).** The pre-approval `provision` attempt correctly **failed** (`ERROR (AC-1.1): intake.json missing`) — no simulator/WDA work happened before approval.
- **Provision (AC-1.6).** Pins verified exactly (`appium 3.9.0`, `appium-xcuitest-driver 12.12.4`, `Appium-Python-Client 6.1.6`); a warm prebuilt-WDA session booted in **4.9 s** and quit cleanly → `provision.status="ready"`.
- **Deterministic zero-LLM replay (AC-3.2, AC-4).** The flat replay script drove 6 login + 12 test steps with **no model calls**, every step on its authored rung (no amber), reset+fresh-install per run, and honest per-step telemetry.
- **Report immutability + schema (AC-5.1, AC-5.2).** `report_build.py` produced `verdict.{json,md,html}`; `schema_check.py check verdict` → exit 0; durations/counts computed deterministically.

### 2.2 Controls the adversarial review verified as genuinely holding

- **Glance-Gate mechanics:** `.claude/launch.json` sets `autoVerify:false` + `autoPort:true`; bad/missing CSRF → **403** (constant-time `compare_digest`); server binds **127.0.0.1 only**, zero URL query params; skill prose forbids agent submission; the server is single-use (shuts down after a successful approval).
- **Secret isolation:** `.env` written **mode 0600**; **no secret values** leak into the served HTML, `preflight.json`, `intake.json`, or stdout (verified by `intake_form.py selftest`).
- **Immutability & schema:** `report_build.py` guards `replay-log.jsonl` by sha256 and never upgrades `amber`/`fail` to PASS; `intake.schema.json` rejects `approval.approved_by != "hitl"`.
- **Hygiene / G3 (AC-0.1, AC-0.2, AC-0.4):** `skill_sync.py check` → exit 0 (ldatm family included); **no run artifacts/.env/screenshots tracked in git**; no `.py`/`__pycache__` inside synced `ldatm-*` member dirs; `tooling/ldatm-authoring-skill/` byte-frozen.
- **Portability (HV):** the Opus-adapted script ≡ the Gemini original — identical PASS and rung profile.

---

## 3. Live validation — stage by stage (`run-20261117-203535`)

| Stage | Outcome | Notes |
|---|---|---|
| 1. Intake — Glance Gate | ✅ approved (`http_post`) | CSRF form, human 1-click; `intake.json` schema-valid |
| 1. Intake — Provision | ✅ `ready` | pins ✓, warm WDA **4.9 s**, clean quit |
| 2. Resolve | ⏭️ skipped | `want_resolve_walkthrough=false`; not escalated |
| 3. Author | ✅ authored | adapted proven flow; **portability** check (Opus vs Gemini) |
| 4. Replay | ✅ **pass** (1/1) | all rungs clean, `add-media` skipped (optional), `upload=True`, 2 WDA stalls |
| 5. Report | ✅ PASS | `verdict.*` written, schema-valid |

**Stage durations:** intake `603.0 s` (dominated by human glance latency — see §5 process note), resolve `n/a`, author `0.0 s` (adapted), replay `243.1 s`, report `0.001 s`, **pipeline total `846.2 s`**.
**Replay telemetry (medians):** session start `7.3 s`, page-source `2.5 s`, screenshot `0.09 s`, WDA stalls (≥15 s) `2`.

### 3.1 Independent ground-truth check (the decisive observation)

The replay logged `upload=True` and the verdict is PASS. Querying WordPress directly (outside the pipeline):

```
attachments_total      0
gallery_post_published  0
any_draft_or_autosave   0
```

**Nothing was persisted server-side.** This is *correct* WordPress-mobile behavior (media uploads on publish, and this test never publishes), so the PASS is defensible for the test's editor-only scope. But it means the PASS is earned **entirely by one client-side editor locator** (`"Image Block. Row 1"`), with no server-side corroboration — and, per §4, the same PASS would be produced if the gallery were broken. The DB check cannot even distinguish a working from a broken gallery for this editor-only test, which is exactly why the oracle needs an editor-side **count** assertion.

---

## 4. What failed / weaknesses (verified findings)

Severities are post-verification (a verifier's `corrected_severity` overrides the reviewer's claim). File references are to the authored replay script and the shared helpers.

### 4.1 CRITICAL — the oracle mints PASS without proving the outcome

- **F1 — PASS with no success oracle (CONFIRMED ×2).** `outcome_of()` (`gallery-block.py:1051–1063`): for a test with no `write` step, a run returns `pass` whenever no step went amber and nothing missed. An **image upload that hangs or errors still scores PASS**, and a genuinely broken gallery passes. `upload_visible` is computed but **not required** for PASS.
- **F2 — `pick-photos` counts picker thumbnails, not inserted images (CONFIRMED).** `gallery-block.py:185`. The iOS picker always shows the 3 seeded photos; tapping them + "Add" satisfies the step even if 0–1 images actually land in the block. The verdict implies a 3-image gallery it never verified.
- **F3 — Misleading default telemetry (CONFIRMED).** `post_created:false` / `confirmed:null` are logged whether or not they were ever evaluated (`gallery-block.py:1169`). A human auditor cannot distinguish "checked and failed" from "never checked" — the exact confusion this review had to resolve by querying the DB.

### 4.2 HIGH — cause classification and report projection

- **F4 — `classify_write` can never emit `data` (CONFIRMED).** `gallery-block.py:824`. An empty simulator photo library (a data/seed precondition failure) is misclassified `test` because `locator_miss` short-circuits first. One of the five mandated cause classes (AC-4.2) is unreachable.
- **F5 — `locator_miss` short-circuits before app/env evidence (CONFIRMED).** `gallery-block.py:824,957`. An app refusal modal (`remoteAPIUnavailable` / "Something went wrong") that prevents the next control is labeled `test`, not `app`, because dialog/phone/access evidence isn't gathered on a plain miss.
- **F6 — `report_build` ignores `setup_steps` for amber (CONFIRMED).** `report_build.py:48`. A **degraded (amber) login** — e.g. authored `id`, resolved `structural` — is reported as a clean PASS because the amber/rung scan only looks at `steps`, not `setup_steps`. Directly undercuts AC-4.1's "amber is never a pass" at the report layer.

### 4.3 MEDIUM

- **F7 — Amber % never computed (CONFIRMED).** `report_build.py:145`. AC-5.2 mandates "pass/amber/fail %" but only pass/fail are emitted; a 50%-amber rehearsal reads as "50% pass, 0% fail."
- **F8 — Glance Gate forgeable via `apply-json` / `--resume` (CONFIRMED).** `intake_form.py:707`. The HTTP path is CSRF-gated, but the CLI fallback accepts any `approved_by:"hitl"` with **no human nonce** — an injected or over-eager agent can self-approve, the actor AC-0.3 is meant to defend against. (The HTTP CSRF token itself was correctly *refuted* as the control here — see §4.5.)
- **F9 — Android falls through to the iOS boot probe (CONFIRMED).** `intake_form.py:808`. With `uiautomator2` installed, an Android intake skips the Phase-1 deferral, runs iOS pin checks, then attempts an XCUITest session against a `.apk` → spurious failure instead of a clean status.
- **F10 — Schema "no raw secrets" is structural-only (CONFIRMED).** `schemas/intake.schema.json:57`. A hand-authored/resumed `intake.json` with `keys_present:["WP_ADMIN_PASS=hunter2"]` or a secret in `provision.notes` validates clean and is written under `runs/<id>/`.
- **F11 — `redact()` is exact-substring only (PLAUSIBLE).** `gallery-block.py:213`. A transformed secret (e.g. the spaceless form of a spaced application password) in a subject debug log bypasses redaction; there is no final pass over the serialized log line.

### 4.4 LOW

- **F12 — DB password in docker argv (CONFIRMED).** `gallery-block.py:743`. `posts()` passes `MYSQL_PWD=<value>` as a docker argument → visible in the host process table (`ps -eww`) to any local process while the script runs. (Modeled fix used in this review's own DB check: export the var and pass `-e MYSQL_PWD` name-only.)
- **F13 — `vision_crop` missing from replay `RANK` (PLAUSIBLE).** `gallery-block.py:588`. If an author ever freezes `authored_rung="vision_crop"`, `weaker()` raises `KeyError`, caught as `cause_class="runner"` — a legitimate amber/fail mislabeled a runner crash. (Not exercised today because the vision tier is not emitted.)

### 4.5 Refuted (explicitly *not* issues)

- **CSRF does not stop a same-host shell agent → refuted to INFO.** AC-0.3 mandates exactly three controls (`autoVerify:false`, an embedded one-time CSRF token, prose forbidding submission) — all present. A shell agent could write `intake.json` directly regardless, so CSRF was never the control for that threat; its real job (cross-origin forgery defense + Preview origin acceptance) is done correctly. The residual (CLI-path self-approval) is tracked honestly as **F8**, not as a CSRF defect.
- Three further reviewer claims (an `outcome_of` edge case, a duplicate oracle framing, and a ladder-ranking claim) were reproduced but judged non-defects by their verifiers.

---

## 5. Process & environment observations (from running it live)

- **Synchronize on the blocking `wait`, not on "I clicked."** Mid-run, an eager read of `intake.json` (and a premature `provision`) fired *before* the Preview proxy's `POST /submit` write was observable — the pane reported `200 OK` while the file didn't yet exist on disk, which briefly looked like a loopback failure. The blocking `wait` is the correct synchronization primitive and returned cleanly once the human actually approved. **Recommendation:** `ldatm-intake` prose should explicitly forbid acting on approval until the `wait` subprocess returns 0, and the form could show a clearer "approved — return to your agent" state.
- **The replay hard-depends on a live HTTPS tunnel that is torn down between sessions.** `gallery-block.py` requires `tunnel_ok` (a cloudflared quick tunnel + WP served as that https host via header-driven `WP_HOME`/`WP_SITEURL`). It was down at the start of this run and had to be re-established before replay could proceed. **Recommendation:** have `ldatm-intake`/`provision` preflight-check `tunnel_ok` (or the chosen subject-reachability contract) so a run fails fast with an `environment` cause instead of getting deep before the first `tunnel_ok`. (The tunnel exposes the local WP publicly; it was torn down immediately after replay.)
- **Scope honesty:** this was a `single` run (not the `rehearsal` 20× / 3-consecutive-green profile), and the author stage was **adapted** from the proven prior flow rather than freshly re-derived live — so the portability claim is about *cross-agent script execution*, not fresh authoring.

---

## 6. Improvements / enhancements for the next version (prioritized)

### P1 — Make PASS *earned* (fixes F1–F3; highest value)
- In `outcome_of`, require the terminal step's success signal for PASS: if the terminal `tap-many`/`assert` ran and `upload_visible` is `False`, return **fail/amber**, never pass.
- Add a hard **editor end-state assertion**: the gallery block **and** the paragraph block are both present in the final `page_source`, and the gallery block contains **≥ the expected image-cell count** (`pick-photos.count`). Make that assertion the pass gate (fixes F2).
- Emit outcome fields only when evaluated: `post_created: "not_checked"` (or omit) when no persistence assertion ran (fixes F3).
- Consider an optional "save draft → assert attachment/post persists" step so editor-only tests can gain *server-side* evidence when desired.

### P2 — Complete cause classification (fixes F4, F5, F13)
- Add a **`data`** branch (empty photo library / missing seed / missing account with a healthy env) before falling through to `test`.
- Gather dialog/phone/access evidence on **every** miss (plain-tap and tap-many) and reorder `classify_write` so an observed app-error dialog or device-log refusal outranks a bare `locator_miss → test`.
- Add `vision_crop` to replay `RANK` (below `offset+under-tap`) and guard `weaker()` (`if authored in RANK and resolving in RANK`), matching `report_build`.

### P3 — Fix the report projection (fixes F6, F7)
- Scan `(setup_steps + steps)` in the amber/rung loop so a degraded login cannot read as a clean PASS (mirror `row_duration_s`, which already sums both).
- Compute and surface `amber_rate_pct` in `verdict.json`/`.md`/`.html` and the schema.

### P4 — Harden gate integrity & schema (fixes F8, F10)
- Bind `apply-json`/`--resume` approval to a **human-only one-time nonce** issued by the served form (written to a channel the agent can't read); have `provision` reject an intake whose approval lacks it.
- Add **content** validation: constrain `keys_present` items to env-name shape (no `=`/value), and add a post-check that scans string fields (`provision.notes`, `test_source.*`) for secret-like content.

### P5 — Secret-handling hardening (fixes F11, F12)
- Pass `MYSQL_PWD` via `env=` + `-e MYSQL_PWD` (name only) so the value never enters any process's argv.
- Add a final redaction pass over the fully serialized log line, including common transforms (whitespace-stripped, URL-encoded, `base64(user:secret)`).

### P6 — Android path (fixes F9)
- Add an explicit `else/return` after the Android branch: when `platform=="android"` and the driver **is** present, take a uiautomator2 path or record a distinct status — never fall into the iOS boot probe.

### P7 — Lifecycle robustness / UX (from §5)
- `ldatm-intake`: forbid acting on approval before the blocking `wait` returns; clarify the Preview-proxy race in prose.
- `ldatm-intake`/`provision`: preflight the subject-reachability contract (`tunnel_ok` or equivalent) so a torn-down tunnel yields a fast `environment` stop.

---

## 7. Finding inventory

| ID | Sev | AC | Where | One-line |
|---|---|---|---|---|
| F1 | critical | AC-4 | `gallery-block.py:1051` | PASS minted without requiring the success signal |
| F2 | medium | AC-4.3 | `gallery-block.py:185` | counts picker thumbnails, not inserted images |
| F3 | medium | AC-4.2 | `gallery-block.py:1169` | unevaluated `post_created`/`confirmed` logged as if checked |
| F4 | high | AC-4.2 | `gallery-block.py:824` | `data` cause unreachable |
| F5 | high | AC-4.2 | `gallery-block.py:824` | app refusals mislabeled `test` (no evidence on miss) |
| F6 | high | AC-5.1/4.1 | `report_build.py:48` | amber `setup_steps` reported as PASS |
| F7 | medium | AC-5.2 | `report_build.py:145` | amber % never computed |
| F8 | medium | AC-0.3/L.1 | `intake_form.py:707` | `apply-json`/`--resume` forgeable approval |
| F9 | medium | AC-1.6 | `intake_form.py:808` | Android falls through to iOS boot probe |
| F10 | medium | AC-1.5/5.2 | `intake.schema.json:57` | schema secret-check is structural-only |
| F11 | medium | AC-1.5 | `gallery-block.py:213` | `redact()` substring-only, no serialized pass |
| F12 | low | AC-1.5 | `gallery-block.py:743` | DB password in docker argv |
| F13 | low | AC-4.1 | `gallery-block.py:588` | `vision_crop` missing from `RANK` → KeyError |

> Note: the authored `gallery-block.py` lives under `~/Documents/LDATm-subjects/runs/<id>/` (outside this repo, per G3). Line numbers are stable across `run-20261117-gallery-smoke` and `run-20261117-203535` (the scripts differ only in `ROOT`). F6, F7, F10 are in-repo helpers/schemas.

## 8. Reproduction

- **Live run:** `/ldatm-lifecycle` → gallery-block.md, iPhone 16 / iOS 18.0, `single`; artifacts in `~/Documents/LDATm-subjects/runs/run-20261117-203535/` (`intake.json`, `author-meta.json`, `gallery-block.py`, `replay-log.jsonl`, `verdict.{json,md,html}`).
- **Verdict:** PASS (1/1), schema-valid; `report_build.py` + `schema_check.py check verdict` → exit 0.
- **Adversarial review:** 8-dimension fan-out (`AC-0.3`, `AC-1.5`, zero-LLM, oracle, report-immutability, ladder/cause, hygiene/G3, router/schema), each finding independently re-verified; 26 findings (12 CONFIRMED / 2 PLAUSIBLE / 4 refuted). Helper selftests (`intake_form.py`, `report_build.py`, `resolve_studio.py`, `schema_check.py` `selftest`) and `skill_sync.py check` all exit 0.
