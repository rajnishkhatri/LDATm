# ldatm-pipeline-hardening — Tasks

**Status: DONE 2026-11-17 — implemented via `/sdd-implement` (signed off `CQ-H1`=shared runtime, `CQ-H2`=expanded 7-way taxonomy + reviewer-gated `pass_with_deviation`, `CQ-H3`=served token; reshaped cells H01, H03, H05, H06, H07). All H00–H10 green: `run_selftests.py` (5 helpers), `skill_sync.py check`, `okf_lint.py` all exit `0`; `tooling/ldatm-authoring-skill/` byte-identical; no run artifacts tracked. H08 (android branch) was already satisfied by the code from the prior review-fix wave — its test was strengthened to cover the non-`--skip-boot` path. The optional live induced-broken-gallery smoke (H10) was not run (requires a fresh tunnel + simulator session; left for a live validation session). Nothing committed or pushed.** Law: [`../specs/ldatm-pipeline-hardening.spec.md`](../specs/ldatm-pipeline-hardening.spec.md). Handoff: [`ldatm-pipeline-hardening.handoff.md`](ldatm-pipeline-hardening.handoff.md). Evidence: [`../../research/mobile-test-automation-ldatm-pipeline-adversarial-review.md`](../../research/mobile-test-automation-ldatm-pipeline-adversarial-review.md). Light-spec carve-out: one spec + this board, no separate plan doc. Task ids `H00…H10` are disjoint from `P00–P12`, `T01–T43`, `A01–A45`, `R01–R18`.

**Order:** `H00` (baseline green) → `{ H01 → (H02 ∥ H03) → H04 }` (oracle wave) ∥ `{ H05 ∥ H06 }` (report wave) ∥ `{ (H07 → H08) ∥ H09 }` (gate/schema wave) → `H10` (close). The three middle waves are independent and may run on separate worktrees.

**Standing rules on every task:**
1. All Python helpers live in `tooling/ldatm-skills-bundle/_ldatm/` and run with `python3 -B` (`PYTHONDONTWRITEBYTECODE=1`); no `.py`/`__pycache__` in synced `ldatm-*` member dirs (AC-0.1, AC-H0).
2. All run outputs, `.env`, screenshots, crops, authored scripts stay in `~/Documents/LDATm-subjects/runs/<id>/` — zero app/run artifacts in this repo (AC-0.2 / G3).
3. **Freeze distinction:** `tooling/ldatm-authoring-skill/` stays byte-identical (AC-0.4). Editing `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md` and `ldatm-replay/SKILL.md` **is in scope** — they are different artifacts.
4. Merge gate before every merge: `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` exits `0` (CI: `.github/workflows/ldatm-selftests.yml`) **and** `python3 tooling/skill-sync/skill_sync.py check` exits `0`.
5. Red → green: add/extend the helper's own `selftest` with a failing assertion that encodes the finding, then make it pass. No LLM calls in `wait`/`replay`/`report`.

---

### Wave H0 — Baseline

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| H00 | Confirm a clean start: run `run_selftests.py` and `skill_sync.py check`; capture the current `verdict`/`replay-log` field shape from `runs/run-20261117-203535/` as the regression reference | sign-off | AC-H0 | Both gates exit `0` before any edit; reference fields noted |

---

### Wave H1 — Oracle & cause classification (`CQ-H1` = shared runtime)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| H01 | Create `tooling/ldatm-skills-bundle/_ldatm/replay_runtime.py`: single tested home for `outcome_of` (success-signal-gated pass + end-state element/count assertion + honest unevaluated fields + `pass_with_deviation` when an amber deviation carries a token-bound `review`), `classify_write` (**seven** classes — `environment`, `infra`, `app`, `data`, `test`, `runner`, `session_crash`; reachable `data`; evidence-before-classify; app/device-refusal outranks bare miss; tunnel/env-unreachable → `infra`; Appium session drop → `session_crash`), the amber/`RANK` logic (incl. `vision_crop`, guarded), `redact` (final serialized pass + transforms), and a `docker_exec_sql` helper that passes `MYSQL_PWD` via `env`/`-e NAME`. Add `selftest`. | H00 | AC-H1.1, AC-H1.2, AC-H1.3, AC-H2.0, AC-H2.1, AC-H2.2, AC-H2.3, AC-H3.3, AC-H5.1, AC-H5.2 | `python3 -B _ldatm/replay_runtime.py selftest` exits `0`: terminal success signal absent → `fail` (not `pass`); <N image-cell end state → `fail`; empty-photo fixture → `data`; app-dialog fixture → `app`; tunnel-down fixture → `infra`; session-drop fixture → `session_crash`; `authored_rung="vision_crop"` does not `KeyError`; an amber deviation with a token-bound `review` → `pass_with_deviation`, without it stays `amber`; a spaceless-transform secret is redacted; no secret appears in any captured argv |
| H02 | Update `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`: authored script MUST import `replay_runtime` and emit a terminal assertion that gates `pass` on the success signal + end-state count (AC-H1), and MUST emit unevaluated outcome fields as `null`/`"not_checked"` | H01 | AC-H1.1, AC-H1.2, AC-H1.3 | SKILL states the import + end-state-assert + honest-telemetry contract; no hardcoded secrets/APP-1 strings; frontmatter check passes |
| H03 | Update `tooling/ldatm-skills-bundle/ldatm-replay/SKILL.md`: amber scan includes `setup_steps`; a terminal step with no success signal is never `pass`; **seven-way** classification is evidence-based and complete (incl. `infra`, `session_crash`); a deviation stays `amber` and only becomes `pass_with_deviation` via a token-bound reviewer approval (the interactive review loop is deferred — note it); no auto-rewrite | H01 | AC-H1.1, AC-H2.0, AC-H2.1, AC-H2.2, AC-H3.1, AC-H3.3 | SKILL matches the `replay_runtime` contract and the `replay-log.jsonl` fields; states amber-incl-setup, no-pass-without-signal, the seven classes, and the deferred reviewer-gated `pass_with_deviation` explicitly |
| H04 | `python3 tooling/skill-sync/skill_sync.py fix` then `check` after the SKILL edits (re-project `ldatm` family) | H02, H03 | AC-0.1, AC-H0 | `skill_sync.py check` exits `0` with `OK ldatm`; `_ldatm/` absent from `.cursor/skills` & `.claude/skills` |

---

### Wave H2 — Report projection

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| H05 | `tooling/ldatm-skills-bundle/_ldatm/report_build.py`: iterate `(setup_steps + steps)` in the amber/rung loop (mirror `row_duration_s`); compute `amber_rate_pct`; project `PASS_WITH_DEVIATION` + the `review` object (`reviewed`, `reviewer`, `justification`, `token`) when an amber run carries a token-bound review; extend `cause_breakdown` to the seven classes; surface all in `verdict.md`/`.html`. Extend `selftest`. | H00 | AC-H3.1, AC-H3.2, AC-H3.3, AC-H2.0 | `report_build.py selftest` exits `0`: a run with an amber `setup_steps` entry yields verdict `AMBER` (was `PASS`); an amber run with a token-bound `review` yields `PASS_WITH_DEVIATION` carrying reviewer+justification; `amber_rate_pct` present and correct; `cause_breakdown` has seven keys; `replay-log.jsonl` sha256 unchanged before/after |
| H06 | `tooling/ldatm-skills-bundle/_ldatm/schemas/verdict.schema.json`: add required `amber_rate_pct` (keep pass/fail %); add `PASS_WITH_DEVIATION` to the `verdict` enum and an optional `review` object (`reviewed`, `reviewer`, `justification`, `token`); extend `cause_breakdown` required keys to the seven classes (`+infra`, `+session_crash`); update `schema_check.py` fixtures | H05 | AC-H3.2, AC-H3.3, AC-H2.0 | `schema_check.py selftest` exits `0`; `schema_check.py check verdict runs/run-20261117-203535/verdict.json` still validates after a rebuild; a `PASS_WITH_DEVIATION` verdict with a `review` object validates, and one without `review` is rejected |

---

### Wave H3 — Gate & schema hardening

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| H07 | `tooling/ldatm-skills-bundle/_ldatm/intake_form.py`: `apply-json`/`--resume` MUST carry the one-time token issued by a served Glance form for this run; `provision` rejects an `intake.json` whose approval lacks that binding. Expose the same token-verification helper so the AC-H3.3 reviewed-flag can bind to it (no served review form — verification only). Extend `selftest`. | H00 | AC-H4.1, AC-H3.3 | `intake_form.py selftest` exits `0`: a free-form `apply-json` without a valid served token is rejected; `provision` refuses an unbound/forged `intake.json`; the normal HTTP-approved path still succeeds; the token-verify helper accepts a token it issued and rejects a forged one |
| H08 | `tooling/ldatm-skills-bundle/_ldatm/intake_form.py`: add an explicit android branch — `platform=="android"` with `uiautomator2` present takes a defined path/status and returns; never runs iOS pin checks or the XCUITest boot probe | H07 | AC-H6.1 | `intake_form.py selftest` exits `0`: android-with-driver-present does not invoke the iOS boot probe and records a distinct, documented status; iOS path unchanged |
| H09 | `tooling/ldatm-skills-bundle/_ldatm/schema_check.py` + `schemas/intake.schema.json`: content checks — `keys_present[]` items are env-name shape (reject `=`/value), and `validate_payload` scans string fields (`provision.notes`, `test_source.*`, `credentials.*`) for secret-like content | H00 | AC-H4.2 | `schema_check.py selftest` exits `0`: `keys_present=["WP_ADMIN_PASS=hunter2"]` and a secret in `provision.notes` both fail validation; a clean `intake.json` still passes |

---

### Wave H4 — Close

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| H10 | Full sweep: `run_selftests.py` exits `0`, `skill_sync.py check` exits `0`, `okf_lint.py` exits `0`; `git status`/`git diff tooling/ldatm-authoring-skill/` clean; no captures/`.env`/`__pycache__` tracked; optionally re-run the live `/ldatm-lifecycle` smoke on `gallery-block.md` to confirm the stronger oracle still PASSes a working gallery and now FAILs an induced broken one; mark this board `DONE` with date | H04, H05, H06, H08, H09 | AC-H0 | All gates exit `0`; G3 sweep clean; (if run) induced-broken-gallery smoke yields `fail`/`amber`, healthy yields `pass`; board `DONE` |

---

### Deferred — follow-up spec (NOT in this board; `CQ-H2b`)

The interactive post-run **deviation-review** loop (a served form where a human approves an `amber` run into `pass_with_deviation` live, analogous to the Intake Glance Gate) is a new HITL loop. It is **out of scope here** and must be its own light spec + an ADR under `docs/architecture/adrs/application/mobile-test-automation/` before it is built. This board delivers only the verdict-model support (`review` object, `PASS_WITH_DEVIATION` projection) and the token-bound reviewed-flag it reuses (AC-H3.3 / H06 / H07).
