---
type: plan
title: 'Tasks: ldatm-author Seam A stamp and hash-pinned login / carry-forward'
description: >-
  Atomic tasks for the PLAN-OK Seam A plan. File-level touchpoints,
  dependencies, and one pass/fail check per task mapped to the EARS criteria.
  Includes the Stage-4 analyze record.
tags: [sdd, tasks, mobile-test-automation, ldatm-skills, authoring, measurement]
---

# Tasks: Seam A stamp + carry-forward

**Status: TASKS-OK 2026-12-03.** Amendment 2026-12-08, from the author-agent spec's `CQ-AA16` (SPEC-OK): AC-SA1.3 changes. In [`ldatm-author-agent.tasks.md`](ldatm-author-agent.tasks.md) Wave 4c, AA46 carries it. Law: [`../specs/ldatm-author-seam-a-carry-forward.spec.md`](../specs/ldatm-author-seam-a-carry-forward.spec.md). Plan: [`ldatm-author-seam-a-carry-forward.plan.md`](ldatm-author-seam-a-carry-forward.plan.md). Ids `SA10`–`SA90` are disjoint from `OA`, `P`, `H`, `MB`, `T`, `A`, and `R`. Implementation has not started.

Paths under `tooling/ldatm-skills-bundle/` unless noted. One branch. No second worktree. `SA10` and `SA20` may run together. Everything that edits `author_stamp.py` is serial. Everything that edits `author_observe_act.py` is serial. The fresh batch (`SA51`) starts only after the owner asks and the skill tree is clean. Commit only when the owner asks.

A code task is red then green: add the assertion named in the pass/fail cell, watch it fail, then make it pass. `python3 -B` for every helper command. Selftests use temporary folders and `ladder_index.STUDIO_FIXTURE_XML`. They do not boot a simulator and they do not import Appium.

---

## Checklist (criteria are measurable)

Every AC names an observable: an exit code, a JSON field, a sha256, a source pattern, or a line in skill prose. The replay-time half of AC-SA1.5 and AC-SA5.2 is proved in-repo by a pure guard and by the emitted source (no skip, no else, no session blob, setup steps after install). A live fresh install is `SA51`, and it does not block `SA90`. DR-SA1 stays `not evaluated` until that batch has five verdict windows. None is sent back for a rewrite.

---

## Wave 1 — Stamp refusals and carry (parallel files)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| SA10 | New `_ldatm/author_stamp.py` with `stamp`. Imports are the standard library, `ladder_index`, and `schema_check` only. Add it to `HELPERS` in `run_selftests.py` and to that file's PASS line. Refuse, exit 2, write no `<slug>.py`, and do not set `status` `authored`, when: the jsonl is missing; `author-meta.steps_sha256` is present and differs from the jsonl bytes; a plan step has no committed act at that `step_index`; a committed act has no plan step; the merged step list is empty; any plan or merged string matches `schema_check._looks_secret`; a `type` step has `text` and `text_env`, or neither. `text_env` is copied as the key name. Stamp does not read `credentials.env_path`. The jsonl value `[typed]` is not the characters the script will type. Stdout is one JSON object. | TASKS-OK. Parallel with SA20. | AC-SA0.1, AC-SA1.1, AC-SA1.4 | `author_stamp.py selftest` exits `0`. Each refusal above leaves the run folder without `<slug>.py` and without `status` `authored`. A secret-like prose string refuses. A type step with only `text_env` is not refused for AC-SA1.4. The module source contains no `urllib`, `socket`, `appium`, or `author_observe_act` import. `run_selftests.py` names `author_stamp.py` in its PASS line. |
| SA20 | New `_ldatm/author_carry.py` with `carry --source --target`. Add it to `HELPERS` and to the PASS line. Implement plan §4 rows 1–7: unknown `--mode`, target not ready, same run id, missing pin file, kind other than `prose`, zero or many source scripts, target already containing any `*.py`, verdict not `PASS`, `script_portable` not true, prose hash mismatch, and a present source-meta `runtime_sha256` or `script_sha256` that differs from the source file. Each refusal exits 2, writes no script, runtime, or `author-meta.json` in the target, and writes no `verdict.json`. Stdout is one JSON object whose `result` is the row's code, with no credential, env contents, or selector text. | TASKS-OK. Parallel with SA10. | AC-SA4.1, AC-SA4.3, AC-SA4.4 | `author_carry.py selftest` exits `0`. One fixture per §4 refusal row yields that `result` and a target directory whose file list is unchanged. `--mode similar` is `pin_miss` and writes nothing. A second JSON object is not printed. |
| SA21 | Carry hit, plan §4 row 8, in the same module. Copy the source script bytes and the source `replay_runtime.py` bytes. Write author-meta equal to the source meta plus `carried_from` `{source_run_id, prose_sha256, runtime_sha256, script_sha256}` plus `carry_build_tree_sha256` from the target intake, or null when the intake has none. Do not copy intake, `.env`, `replay-log.jsonl`, `verdict.json`, or page source. Do not call `finalize` and do not write a verdict. A source with no `ir_sha256` and no `script_sha256` still hits when the three file pins match. Stdout is `{"result":"hit","source_run_id":"<id>"}` and nothing else. | SA20. Parallel with SA11. | AC-SA4.2, AC-SA4.4, AC-SA4.5 | Selftest exits `0`. Target script and runtime bytes equal the source. Target author-meta is the source object plus the two added keys. Target has no `verdict.json` and no copied `.env`. A fixture with no `ir_sha256` returns `hit`. The stdout parses as one object and its values do not include the fixture selector string or the fixture secret. |

---

## Wave 2 — Stamp accept, lint, login profile (serial on `author_stamp.py`)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| SA11 | `stamp` re-reads the observe `page_source_path` with `ladder_index.candidate_table` and `structural_locator`. Refuse when the plan's `candidate_id` or `authored_rung` is not `unique` on that observe, when the rung is weaker than `strongest_unique`, when the stored XML cannot recover the payload, or when a plan field tries to supply `selector`. Refuse when the plan and the act disagree on a completion pair, `expected_count`, `end_state_block_query`, `write_claim`, or `server_check`. A completion claim without the AC-OA6 pair refuses. A query that is not a row on that observe refuses, including `precondition_query`. `server_check` `not_checked` is kept as that string. A secret-like descriptor refuses. On accept, write canonical `author-ir.json` and set `ir_sha256` to the sha256 of those bytes. Selector payloads match plan §3. | SA10 | AC-SA1.2, AC-SA1.3, AC-SA1.5, AC-SA1.6 | Selftest exits `0` on `STUDIO_FIXTURE_XML`. The `floatingCreateButton` row stamps an `id` selector whose `node_id` is that name. A plan that also carries a `selector` object exits 2 and writes no script. A weaker rung refuses and writes no script. A structural commit on the fixture's duplicate-photo row recovers `parent_id`, `parent_type`, `child_type`, and `index` from `structural_locator`. A vision act without `vision_crop` on the line refuses. Disagreeing `server_check` values refuse. `not_checked` round-trips into the IR. After accept, `hashlib` over `author-ir.json` equals `ir_sha256`. |
| SA12 | Emit `<slug>.py` from the IR with the plan §3 template. `author-meta.script_path` must already be a bare `*.py` name other than `replay_runtime.py`; otherwise refuse and write nothing. The script sets the run folder from `Path(__file__).resolve().parent`, reads intake at run time, and contains neither an absolute run-folder path nor the fixture `target.app_path`. It imports `replay_runtime`, calls `outcome_of`, and does not define `outcome_of`, `evidence_gaps`, `redact`, or `classify_write`, and does not import `author_observe_act` or `author_stamp`. Plan steps become `STEPS`. Profile steps become `SETUP_STEPS` and are copied onto the replay row's `setup_steps`. A pure `guard_status(present)` returns `fail` when the precondition is absent; the emitted guard calls that outcome and has no `else` and no skip. The template calls `docker_exec_sql` for a query and does not open a database for `not_checked`. Failure-source capture writes `failure-sources/run-<n>.xml` only while the session is alive. The script contains no session-blob, cookie-jar, or logged-in-snapshot read or write. Setup steps sit in the same replay function as the fresh install. | SA11 | AC-SA1.5, AC-SA2.3, AC-SA5.2 | Selftest exits `0`. `ast.parse` of the emitted script finds the `outcome_of` call, the `docker_exec_sql` call, `SETUP_STEPS`, `STEPS`, and `setup_steps`, and finds no forbidden def or import. The fixture app path and the temp run-folder path are absent from the file. `guard_status(False)` is `fail` and `guard_status(True)` is not. The emitted guard has no `orelse`. The source contains `failure-sources/run-` and does not contain `cookie`, `session_blob`, or `logged_in`. |
| SA13 | `lint` and `lint_text`. Exit 2 when the script bytes differ from `script_sha256`, when a secret-like literal is present, when AC-SA2.3's forbidden import or definition is present, when `outcome_of` is not called, or when `author-ir.json` no longer hashes to `ir_sha256`. Re-stamp: a changed `author-plan.json` that still passes AC-SA1 overwrites `<slug>.py` and `author-ir.json` and replaces both hashes. A changed plan that fails AC-SA1 leaves the previous script and IR bytes in place. | SA12 | AC-SA1.6, AC-SA2.4, AC-SA2.5 | Selftest exits `0`. Flipping one byte of the script makes `lint` exit 2. Restoring it and flipping one IR byte does the same. A re-stamp with a new non-secret `prose` changes `script_sha256` and `ir_sha256` to the new files. A re-stamp whose plan names an unknown `candidate_id` exits 2 and the previous file sha256 values are unchanged. |
| SA14 | `pin-login` and `stamp --profile`. Refuse, write no profile, when the destination resolves inside the git checkout (walk parents of this file for `.git`), when it resolves outside the `--subjects-root`, when a step matches `_looks_secret`, or when a `type` step lacks `text_env` or also has `text`. Default `--subjects-root` is `~/Documents/LDATm-subjects`. Selftests pass a temporary root and never write the default. On success the profile holds `steps`, `runtime_sha256` of the bundle `replay_runtime.py`, the caller `tree_sha256`, and `ir_sha256` of the canonical steps array, and no credential value. `stamp` refuses with a reason beginning `login_profile_miss:` and writes no script when the profile runtime hash, tree hash, or steps hash misses, and it does not copy login steps out of `author-plan.json`. A hit expands those steps as `SETUP_STEPS` and sets `login_profile_sha256` to the sha256 of the profile file. A stamp with no profile still stamps and sets `login_profile_sha256` to `null`. | SA13 | AC-SA5.1, AC-SA5.2, AC-SA5.3, AC-SA5.4 | Selftest exits `0`. A destination under the repo root writes nothing. A matching profile's `runtime_sha256` equals `hashlib` of the bundle runtime, and the stamped script's `SETUP_STEPS` length equals the profile step count. A flipped `tree_sha256` exits 2, the reason starts with `login_profile_miss:`, and `<slug>.py` is absent. Omitting `--profile` leaves `login_profile_sha256` JSON null and still writes the plan steps. |

---

## Wave 3 — Finalize and measure (serial on `author_observe_act.py`)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| SA30 | Revise `finalize`. If `carried_from` is already set, exit 2 before any write and leave the file bytes unchanged. Keep the existing jsonl, rung, helper-import, and AC-OA6 refusals, and give each of those fixtures a valid stamp so the assertion still reaches that rule. Then require `author-ir.json`, `script_sha256` equal to `<slug>.py`, `script_stamped_by` `author_stamp`, `lint_text` success, and at least one committed act whose count equals the IR step count. Otherwise exit 2 and do not set `authored`. On success keep `stamped_by` `author_observe_act`, set `steps_authored` from the IR, and overwrite a caller-supplied `steps_authored`. Do not edit `replay_runtime.py` or `report_build.py`. Observe, act, settle, breaker, and session selftests stay. | SA13 | AC-SA0.2, AC-SA2.1, AC-SA2.2, AC-SA2.4 | `author_observe_act.py selftest` exits `0`. The old unstamped happy path exits non-zero and is not `authored`. A stamped happy path still asserts the helper clocks, `steps_sha256`, the runtime copy, and `stamped_by` `author_observe_act`, and `steps_authored` equals the IR length even when the caller passed `99`. A `carried_from` string or object exits 2 and the meta bytes are identical. A stamped run whose script contains `import author_observe_act` exits 2. A stamped completion claim with queries off the observe exits 2. |
| SA31 | Extend `measure_authoring`. On a missing, unreadable, or hash-mismatched jsonl, phase fields stay null and `phases_status` stays `not_recorded`. Still fill `window_status`, `script_sha256`, `ir_sha256`, `login_profile_sha256`, `script_produced_by`, and `carry_pin_complete` from files that exist; a missing file is null, never 0. `script_produced_by` is `carry` when `carried_from` is present, else `stamp` when the stamp hashes match, else `unknown`. `carry_pin_complete` is true only for an object whose three hashes match the target prose, vendored runtime, and script. `informal_copy` is null unless the caller passes a set of earlier script hashes. `window_status` is the verdict window status or null. Official seconds stay the window seconds only when that status is `ok`. A carried window's seconds stay null. Phase sums are not copied into the official seconds. | SA30 | AC-SA6.1, AC-SA6.2, AC-SA6.3, AC-SA6.4 | Selftest exits `0` on temporary folders. A mismatched `steps_sha256` yields `not_recorded` and a present script's `script_sha256`, not 0. A carried object whose hashes match yields `script_produced_by` `carry` and `carry_pin_complete` true even when stamp keys are also present. A carried string yields `carry` and `carry_pin_complete` false, and official seconds stay null when the verdict window is `carried`. A prior-hash set marks `informal_copy` true only when `carried_from` is absent. The AC-OA7.2 keys are still present. |

---

## Wave 4 — Skill prose (after the commands exist)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| SA40 | Edit bundle `ldatm-author/SKILL.md`. Tell the agent to write `author-plan.json`, to call `author_stamp.py stamp`, and to treat a lint failure as a re-stamp. Say the agent does not hand-edit `<slug>.py` and does not type `script_sha256`, `ir_sha256`, `steps_authored`, or the helper clocks. Keep the AC-OA6 checklist and the rule that a helper `no_progress:` or `resolve_studio:` ends the stage. When the prose includes signing in, pass the profile, and do not author the credential screen in the test-body plan while that profile matches. Then `python3 tooling/skill-sync/skill_sync.py fix`. Do not hand-edit `.cursor/skills/ldatm-author/` or `.claude/skills/ldatm-author/`. | SA14, SA21 | AC-SA3.1, AC-SA5.4, AC-SA0.1 | `skill_sync.py check` exits `0`. The bundle author skill contains `author-plan.json`, `author_stamp.py`, `stamp`, `lint`, `script_sha256`, `no_progress:`, and the signing-in profile sentence. `git diff -- tooling/ldatm-authoring-skill` is empty. |

---

## Wave 5 — Subjects workspace (outside Git; batch only when asked)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| SA50 | Create `~/Documents/LDATm-subjects/measurers/measure_seam_a_batch.py`. It calls `measure_authoring` and records each `carry` stdout object. It prints carry counts for all seven result codes, login profile hit / miss / absent, and the split of `window_status` `ok` versus `carried`. It makes no model call. It is not copied into this repository. | SA31. Parallel with SA40. | AC-SA6.4 | On a temporary two-run folder the driver's stdout equals the helper results, and the driver file's sha256 is printed. `git status` in this repository shows no file added for this task. |
| SA51 | Fresh OSS batch, only after the owner asks, from a clean skill tree on the committed helpers. The results note's figures equal the SA50 driver, cite that driver's sha256, and tag every figure indicative. DR-SA1 is `not evaluated` below five verdict windows and does not open Dir-D5 or Dir-D6. DR-SA2 records `informal_copy` and `carry_pin_complete` false counts. DR-SA3 records login hit, miss, and absent. Do not rewrite `batch-20261203-164918` or `batch-20261128-201141`. | SA40, SA50, owner asks, clean tree | AC-SA6.4, AC-SA0.5, DR-SA1, DR-SA2, DR-SA3 | The note's counts equal the driver output. A run with `provision.skill_tree.dirty` true is excluded. Sha256 of `author-meta.json` in each run of the two named batches is unchanged. This task does not block SA90. |

---

## Wave 6 — Repo gate

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| SA90 | Regression gate for the repository half. Does not run the device. | SA14, SA21, SA31, SA40 | AC-SA0.1, AC-SA0.3, AC-SA0.4, AC-SA0.5 | `run_selftests.py` exits `0` and its PASS line names `author_stamp.py` and `author_carry.py`. `skill_sync.py check` exits `0`. `git diff -- tooling/ldatm-authoring-skill` is empty. `git diff -- tooling/ldatm-skills-bundle/_ldatm/replay_runtime.py` and `git diff -- tooling/ldatm-skills-bundle/_ldatm/report_build.py` are empty. `replay_runtime.py` still defines `outcome_of`, `evidence_gaps`, `classify_write`, `weaker`, `RANK`, `redact`, `honest`, `build_docker_sql_cmd`, and `docker_exec_sql`, and no new function walks steps. `git status` shows no page source, `.env`, `__pycache__`, or run folder added under the repository, and no edit to `docs/sdd/specs/o7-python-vision-pipeline.spec.md`. |

---

## Stage-4 analyze (2026-12-03)

Read-only check of spec, plan, and this task list against the binding constitution (`.cursor/rules/architecture-principles.mdc`). `test_gate` is `<none>`. `methodology_source` is `<none>`, so there is no separate eight-invariant checklist. The principles applied are the ones the plan names.

### Baseline

| Gate | Result |
|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | Exit `0`. PASS line names `schema_check.py`, `intake_form.py`, `ladder_index.py`, `resolve_studio.py`, `report_build.py`, `replay_runtime.py`, `author_observe_act.py`. |
| `python3 tooling/skill-sync/skill_sync.py check` | Exit `0`. `SUMMARY: 10 families, 0 drifted, 0 shadow`. `ldatm` 48 file-pairs, `ldatm-authoring` 2 file-pairs. |

Both gates are green before implementation. No cleanup task is required.

### Grounding

| Plan / task reference | Found |
|---|---|
| `author_observe_act.finalize`, `measure_authoring`, `stamped_by`, `steps_sha256` | Present. Finalize today sets `authored` without a script stamp. SA30 revises that success path. |
| `ladder_index.candidate_table`, `structural_locator`, `STUDIO_FIXTURE_XML` | Present. The fixture includes `floatingCreateButton`. The structural return has `parent_id`, `parent_type`, `child_type`, `index`. |
| `schema_check._looks_secret` | Present. `author_observe_act.py` already imports it. SA10 uses that function. No new secret helper. |
| `replay_runtime.py` oracle surface | Present: `outcome_of`, `evidence_gaps`, `classify_write`, `weaker`, `RANK`, `redact`, `honest`, `build_docker_sql_cmd`, `docker_exec_sql`. No step walker. SA90 forbids adding one. |
| `report_build.authoring_window` | Present. A `carried_from` string or object already returns `carried` with null seconds. Tasks do not edit it. |
| `run_selftests.py` `HELPERS` | Present. The tuple is the list SA10 and SA20 extend. |
| Skill manifest family `ldatm` | Source `tooling/ldatm-skills-bundle`, members are the six `ldatm-*` skill dirs, projections `.claude/skills` and `.cursor/skills`. New `_ldatm/*.py` files are not projected. SA40 is the only sync. |
| Family `ldatm-authoring` | Separate source `tooling/ldatm-authoring-skill`. Tasks do not write it. |
| Intake `test_source.kind` `prose`, `target.build.tree_sha256`, `provision.status` | Present in `schemas/intake.schema.json`. |
| Subjects root | `~/Documents/LDATm-subjects/` exists. `measurers/` is the directory SA50 writes into. |
| Dependencies | No new package. The only `pyproject.toml` in the repo is `tooling/sdd-roles/validator/pyproject.toml`. This board does not edit it. |

`author_stamp.py` and `author_carry.py` are absent today. SA10 and SA20 create them. That is the expected state, not a dangling reference.

### Cross-check

| Check | Result |
|---|---|
| Every AC-SA sub-criterion has a task | See the map below. |
| Plan files match task files | Same set: `author_stamp.py`, `author_carry.py`, `author_observe_act.py`, `run_selftests.py`, bundle `ldatm-author/SKILL.md`, then `skill_sync`. `replay_runtime.py` and `report_build.py` stay unread by the diff. |
| Constitution | Single responsibility and the dependency arrow (finalize imports `lint_text`; stamp does not import the session helper) match plan §2 and §10. No new service boundary. No ADR. Dir-D5 stays out of `replay_runtime`. |
| Unmeasurable criteria | None. Live install behavior is delegated to SA51 and does not block the repo gate. |
| Ask-first leakage | No task adds a step walker, a second human gate, a new dependency, or an edit under `tooling/ldatm-authoring-skill/`. |

| AC | Tasks |
|---|---|
| AC-SA0.1 | SA10, SA20, SA40, SA90 |
| AC-SA0.2 | SA30 |
| AC-SA0.3 | SA90 |
| AC-SA0.4 | SA90 |
| AC-SA0.5 | SA51, SA90 |
| AC-SA1.1, AC-SA1.4 | SA10 |
| AC-SA1.2, AC-SA1.3 | SA11 |
| AC-SA1.5 | SA11, SA12 |
| AC-SA1.6 | SA11, SA13, SA30 |
| AC-SA2.1, AC-SA2.2 | SA30 |
| AC-SA2.3 | SA12 |
| AC-SA2.4 | SA13, SA30 |
| AC-SA2.5 | SA13 |
| AC-SA3.1 | SA40 |
| AC-SA4.1, AC-SA4.3 | SA20 |
| AC-SA4.2, AC-SA4.5 | SA21 |
| AC-SA4.4 | SA20, SA21 |
| AC-SA5.1, AC-SA5.3 | SA14 |
| AC-SA5.2 | SA12, SA14 |
| AC-SA5.4 | SA14, SA40 |
| AC-SA6.1–6.3 | SA31 |
| AC-SA6.4 | SA31, SA50, SA51 |
| DR-SA1, DR-SA2, DR-SA3 | SA51 |

No CRITICAL finding remains open. Implementation starts at `SA10` and `SA20`.
