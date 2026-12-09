---
type: plan
title: 'Tasks: ldatm-author observe/act helper, finished-state contract, helper-owned metrics'
description: >-
  Atomic tasks for the PLAN-OK observe/act plan. File-level touchpoints,
  dependencies, and one pass/fail check per task mapped to the EARS criteria.
  Includes the Stage-4 analyze record.
tags: [sdd, tasks, mobile-test-automation, ldatm-skills, authoring]
---

# Tasks: `ldatm-author` observe/act + finished-state

**Status: TASKS-OK 2026-12-03.** Amendment 2026-12-08, from the author-agent spec's `CQ-AA16` (SPEC-OK): AC-OA6.1 and AC-OA6.5 change. In [`ldatm-author-agent.tasks.md`](ldatm-author-agent.tasks.md) Wave 4c, AA46 carries AC-OA6.1 and AA47 carries AC-OA6.5. Law: [`../specs/ldatm-author-observe-act.spec.md`](../specs/ldatm-author-observe-act.spec.md). Plan: [`ldatm-author-observe-act.plan.md`](ldatm-author-observe-act.plan.md). Ids `OA00`–`OA90` are disjoint from `P`, `H`, `MB`, `T`, `A`, and `R`. Implementation has not started.

Paths under `tooling/ldatm-skills-bundle/` unless noted. One branch. No second worktree. `OA10`, `OA11`, and `OA40` may run together after `OA00`. Everything that edits `author_observe_act.py` is serial. The fresh batch (`OA61`) starts only after the owner asks and the skill tree is clean. Commit only when the owner asks.

A code task is red then green: add the assertion named in the pass/fail cell, watch it fail, then make it pass. `python3 -B` for every helper command.

---

## Checklist (criteria are measurable)

Every AC names an observable: an exit code, a JSON field, a gap code, a sha256, or a line in skill prose. None is sent back for a rewrite. The 15-second settle default is a named constant the selftest reads, not a claim that 15 seconds is the right wait on a device. DR-OA1 stays `not evaluated` until `OA61` has five `ok` windows.

---

## Wave 0 — Gate baseline (serial, first)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| OA00 | Delete the two bytecode trees that make `skill_sync` red before this board: `.cursor/skills/okf-curator/scripts/__pycache__/` and `.cursor/skills/eval-lifecycle/scripts/__pycache__/`. No skill prose edit. | TASKS-OK | AC-OA0.1 | `python3 tooling/skill-sync/skill_sync.py check` exits `0`, and `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` exits `0`. The `ldatm` and `ldatm-authoring` families were already OK on 2026-12-03 (Stage-4 record below). |

---

## Wave 1 — Shared ladder, capabilities, oracle (parallel after OA00)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| OA10 | New `_ldatm/ladder_index.py`: visibility, id/text counts (a hidden node counts and is not a row), and the structural locator `resolve_point_on_tree` uses today. `resolve_studio.py` calls it and keeps hit-testing. Add `ladder_index.py` to `HELPERS` in `run_selftests.py` and to that file's PASS line. | OA00 | AC-OA0.2, AC-OA4.2, AC-OA4.6 | `resolve_studio.py selftest` still exits `0`, including the fixture cases at the create button (`id` / `floatingCreateButton`), the title (`text`), the duplicate photo (`structural` index 1), the hidden twin (rung is neither `id` nor `text`), and the value field (`user@example.com` is not a locator). `ladder_index.py selftest` exits `0` on that same fixture XML: the visible `dualSave` row is `ambiguous` on `id` because the hidden twin counts. |
| OA11 | `intake_form.py`: extract `xcuitest_session_capabilities(target, wda_derived)`. `_boot_ios_session` builds its probe from that dict and still calls `quit()`. | OA00. Parallel with OA10 and OA40. | AC-OA3.2 | `intake_form.py selftest` exits `0`. A fixture target yields `use_prebuilt_wda` true, `use_new_wda` false, `no_reset` true, and the fixture's app path and udid. The probe function's source still contains `quit`. |
| OA40 | `replay_runtime.py`: when `completion_claim` is true and `in_progress_negation` is not true, `evidence_gaps` includes `no_in_progress_negation` and `outcome_of` returns `fail` for a would-be pass, `pass_with_deviation`, or `amber`. Claim absent or false does not add the code. `report_build.py`: `_pass_claim_gaps` adds that code for a pass or `pass_with_deviation` claim only. `authoring_window` is not edited. | OA00. Parallel with OA10 and OA11. | AC-OA6.4, AC-OA0.3, AC-OA0.4 | Both selftests exit `0`. A complete record with the signal observed and no completion claim stays `pass` with no new code. The same record with `completion_claim` true and `in_progress_negation` false is `fail` and the code is present; with the negation true it stays `pass`. An `environment` gap cause is unchanged. A report fixture that claims `pass` with the claim and without the negation projects `FAIL`, `cause_breakdown.test == 1`, and the code in `evidence_gaps`. Changing `author-meta` `started_at` / `finished_at` / `duration_s` still leaves `authoring_window` identical. A row that already says `fail` keeps its cause. |

---

## Wave 2 — Helper CLI (serial; one writer of `author_observe_act.py`)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| OA20 | New `_ldatm/author_observe_act.py` subcommand `observe`, plus `candidate_table` over XML. Fixture `--xml` reads a file and does not open a socket. Refuse `useFirstMatch`, `snapshotMaxDepth`, and `snapshotMaxChildren` before any fetch. An observe appends one `author-steps.jsonl` line and writes the source under the run folder. Add the module to `HELPERS` and to the PASS line. | OA10 | AC-OA4.1, AC-OA4.2, AC-OA4.3 | Selftest exits `0`. On the studio fixture, `candidate_count` matches the visible rows, `ambiguous_count` includes the `dualSave` id, and a row's required attributes are present. A caller that sets `snapshotMaxDepth` exits `2` and appends nothing. A source missing `visible` exits non-zero and does not write an empty success line. The jsonl line has `phase` `observe`, offset `started_at`, monotonic `duration_s`, and `page_source_s`. |
| OA21 | `act` on a fake clock and a scripted source sequence. One of `tap`, `type`, `scroll`. Defaults `min_polls` 2 and `deadline_s` 15, both stored on the line. Refuse a `candidate_id` or rung the latest observe does not mark `unique`, a weaker rung when `strongest_unique` is higher, a second gesture, and a `vision_crop` commit while a rung 1–4 is unique. Offset uniqueness does not commit an `id`, `text`, or `structural` authored rung. A refetch that loses uniqueness does not gesture. | OA20 | AC-OA4.4, AC-OA4.5, AC-OA5.1, AC-OA5.2, AC-OA5.3, AC-OA5.4, AC-OA5.5 | Selftest exits `0`. Unique on poll 1 and not on poll 2 does not commit at poll 1. Deadline elapsed with `polls_completed` below `min_polls` yields `committed` false, `deadline_hit` true, and no second gesture. A successful settle yields `committed` true, `deadline_hit` false, and the recorded `candidate_id`, `authored_rung`, and `match_count`. Each refusal exits `2` and appends `committed` false. |
| OA22 | Session commands over a fake transport. Missing or non-ready intake exits non-zero and creates no session. A dead `provision.session_id` boots once from `xcuitest_session_capabilities` and does not quit; the boot script is not `_boot_ios_session`. A live `author-session.json` is reused and does not boot. Android exits `1` with a deferred status and does not build an iOS probe. Secret-like argv (the `schema_check._looks_secret` check `intake_form.py` already imports) exits `2`. `--text-env KEY` reads `credentials.env_path` inside the process; the jsonl stores `[typed]`. If `author-session.json` cannot be written, the helper quits that session before exit. | OA21, OA11 | AC-OA3.1, AC-OA3.2, AC-OA3.3, AC-OA3.4, AC-OA3.5 | Selftest exits `0` with no listening socket left open. The four cases above match the exit codes in the plan §3 table. The jsonl line for a type contains `[typed]` and does not contain the fixture secret. The capability dict on the boot path equals `xcuitest_session_capabilities` for the same target. |
| OA30 | Breaker derived only from `author-steps.jsonl`. Three `act` lines with `committed` false on one `step_index` stop the next call. Eight minutes from the earliest stamp for that index, or `policies.stop_loss_minutes` (default 60) from the earliest stamp in the run, do the same. A bad or backwards stamp stops. `observe` lines do not add strikes. `resolve_studio` plus a trace with no such index exits `4` and does not write `status`. Otherwise the helper writes `attempted_and_failed` and `failure_reason` beginning `no_progress:`. A later call exits `3` and appends no committed step. | OA22 | AC-OA1.1, AC-OA1.2, AC-OA1.3, AC-OA1.4, AC-OA1.5, AC-OA1.6 | Selftest exits `0` on a fake clock. The third failed act latches. An observe-only series does not latch at three lines and does latch when the fake clock passes 8 minutes. A second `step_index` does not clear a stage cap. The resolve-studio branch writes no `author-meta.status`. After `no_progress:`, another `act` exits `3` and the jsonl gains no committed line. |
| OA31 | `finalize`. Ignore caller `started_at`, `finished_at`, `duration_s`, `runtime_sha256`, and `rung_counts`. Write helper stamps, `duration_s` as the sum of jsonl monotonic durations, `runtime_sha256` of the copied `replay_runtime.py` equal to the bundle file, `rung_counts` from committed lines, `stamped_by` `author_observe_act`, and `steps_sha256`. Missing jsonl exits non-zero and does not write `duration_s` 0. Unknown `authored_rung` exits non-zero. A script whose text names `author_observe_act` exits `2` and does not set `authored`. Completion claim without a table-backed `finished_query` and an `in_progress_query` from that observe exits `2`. `expected_count` without `end_state_block_query` exits `2`. `write_claim` true with `server_check` absent exits `2`; `not_checked` is stored as that string; secret-like descriptor text exits `2`. No database connection. | OA30 | AC-OA2.1, AC-OA2.2, AC-OA2.3, AC-OA2.4, AC-OA2.5, AC-OA6.1, AC-OA6.2, AC-OA6.3 | Selftest exits `0`. Passed-in clocks do not appear in the written meta. A missing jsonl does not create `duration_s: 0`. `steps_sha256` equals `hashlib` over the jsonl bytes. A completion claim whose queries were not on the observe line exits `2` and `status` is not `authored`. `server_check` `not_checked` round-trips. `agent` omitted is `null`. |
| OA32 | `measure_authoring(run_dir)` in the same module. Missing jsonl, unreadable jsonl, or a sha256 mismatch returns phase fields `null` and `phases_status` `not_recorded`, never the meta `duration_s` and never 0. On agreement, return the phase sums, candidate and ambiguous sums, `page_source_s`, poll sums, `deadline_hit` count, committed `candidate_id` / `authored_rung` / `match_count`, `script_loc`, and `replay_imports_author_helper`. Official seconds are `verdict.json.authoring_window.seconds` when that status is `ok`, else `null`. Evidence keys come from the verdict when it exists. | OA31 | AC-OA7.1, AC-OA7.2, AC-OA7.3 | Selftest exits `0` on temporary run folders. A mismatched `steps_sha256` yields `not_recorded` even when `author-meta.duration_s` is `12`. A matching folder's `observe` sum equals the lines' `duration_s` sum. Official seconds equal the verdict window and stay `null` when the verdict is absent. |

---

## Wave 3 — Skill prose (after the helper and the oracle)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| OA50 | Edit bundle `ldatm-author/SKILL.md`: call `author_observe_act.py` for `observe`, `act`, and `finalize`; commit a `candidate_id` from the latest observe; the finished-state pair; collection count; `server_check` `not_checked`; stop when the helper returns `no_progress:` or `resolve_studio:`. Replace the sentence that says the agent counts AC-MB5.4 strikes. Edit bundle `ldatm-replay/SKILL.md` gap list to add `no_in_progress_negation` only when `completion_claim` is true. Then `python3 tooling/skill-sync/skill_sync.py fix`. Do not hand-edit `.cursor/skills/ldatm-*` or `.claude/skills/ldatm-*`. | OA32, OA40 | AC-OA6.5, AC-OA1, AC-OA6.4, AC-OA0.1 | `skill_sync.py check` exits `0`. The bundle author skill contains the helper module name, `completion_claim`, and `no_progress:`. The bundle replay skill contains `no_in_progress_negation`. `git diff -- tooling/ldatm-authoring-skill` is empty. |

---

## Wave 4 — Subjects workspace (outside Git; batch only when asked)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| OA60 | Create `~/Documents/LDATm-subjects/measurers/measure_authoring_batch.py`. It calls `measure_authoring` on each run folder it is given and prints the scoreboard. It is not copied into this repository. | OA32. Parallel with OA50. | AC-OA7.4 | On a temporary two-run folder, the driver's stdout equals two `measure_authoring` results joined, and `sha256` of the driver file is printed. No file under `docs/` or `tooling/` changes for this task. |
| OA61 | Fresh like-for-like OSS batch, only after the owner asks, from a clean skill tree on the committed helpers. Same prose tests as the named before batch, `run_profile` `single`, one Glance approval. Results note cites the OA60 driver sha256. Phase clocks of older runs stay `not_recorded`. Script line counts may be tagged `backfill`. DR-OA1 is `not evaluated` below five `ok` windows. DR-OA2 records the two gap counts. | OA50, OA60, owner asks, clean tree | AC-OA7.5, DR-OA1, DR-OA2 | The note's after-column figures equal the driver output. A run with `provision.skill_tree.dirty` true is excluded. No phase number in the note is copied from a pre-helper `author-meta.duration_s`. This task does not block OA90. |

---

## Wave 5 — Repo gate

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| OA90 | Regression gate for the repository half. Does not run the device. | OA10, OA11, OA32, OA40, OA50 | AC-OA0.1, AC-OA0.2 | `run_selftests.py` exits `0` and names `ladder_index.py` and `author_observe_act.py` in its PASS line. `skill_sync.py check` exits `0`. `git diff -- tooling/ldatm-authoring-skill` is empty. `git status` shows no page source, `.env`, or run folder added under the repository. |

---

## Stage-4 analyze (2026-12-03)

Read-only check of spec, plan, and this task list against the binding constitution (`.cursor/rules/architecture-principles.mdc`). `test_gate` is `<none>`.

### Baseline

| Gate | Result |
|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | Exit `0`. PASS line names `schema_check`, `intake_form`, `resolve_studio`, `report_build`, `replay_runtime`. |
| `python3 tooling/skill-sync/skill_sync.py check` | Exit `2`. `ldatm` OK (48 pairs). `ldatm-authoring` OK (2 pairs). Drift is outside this board: `okf` MISSING `.cursor/skills/okf-curator/scripts/__pycache__/_binding.cpython-314.pyc` (source has it, the `.claude` projection does not), and `eval` EXTRA `.cursor/skills/eval-lifecycle/scripts/__pycache__/eval_measure.cpython-314.pyc` (projection has it, `tooling/eval-skills-bundle` does not). |

The red check is a baseline finding, closed by `OA00` (delete those bytecode trees, no prose change). It is not a spec defect. Implementation starts at `OA00`, so later tasks see a green check.

### Grounding

| Plan / task reference | Found |
|---|---|
| `resolve_studio.py` `resolve_point_on_tree`, hidden-twin and structural fixture | Present. Selftest assertions at the create button, title, duplicate photo, hidden twin, and value field. |
| `intake_form.py` `_boot_ios_session` quits after recording `session_id` | Present. `drv.quit()` is in the probe. |
| `schema_check._looks_secret` | Present. `intake_form.py` already imports it. `OA22` uses that import. No new secret helper. |
| `replay_runtime.evidence_gaps` / `outcome_of` | Present. |
| `report_build._pass_claim_gaps` and `authoring_window` | Present. The window function does not read the three author-meta time fields. |
| `run_selftests.py` `HELPERS` | Present. The tuple is the list `OA10` and `OA20` extend. |
| Skill manifest family `ldatm` | Source `tooling/ldatm-skills-bundle`, members include `ldatm-author` and `ldatm-replay`, projections `.claude/skills` and `.cursor/skills`. New `_ldatm/*.py` files are not projected. `OA50` is the only sync. |
| Family `ldatm-authoring` | Separate source `tooling/ldatm-authoring-skill`. Tasks do not write it. |
| Subjects root | `~/Documents/LDATm-subjects/` exists (eval binding is there). `measurers/` is created by `OA60`. |
| Dependencies | No new package. The only `pyproject.toml` in the repo is `tooling/sdd-roles/validator/pyproject.toml`. This board does not edit it. |

`ladder_index.py` and `author_observe_act.py` are absent today. `OA10` and `OA20` create them. That is the expected state, not a dangling reference.

### Cross-check

| Check | Result |
|---|---|
| Every AC-OA sub-criterion has a task | See the map below. |
| Plan files match task files | Same set. The plan's optional public rename of `_looks_secret` is not taken; the existing import is the smaller edit. |
| Constitution | Single responsibility, dependency inversion, and the open/closed gap branch match plan §2 and §8. No new service boundary. No ADR. Dir-D5 stays out of the import graph (`OA31` refuses the import). |
| Unmeasurable criteria | None. |
| Ask-first leakage | No task vendors the helper into the replay script or adopts the ADR 0020 lean snapshot. |

| AC | Tasks |
|---|---|
| AC-OA0.1 | OA00, OA50, OA90 |
| AC-OA0.2 | OA10, OA90 |
| AC-OA0.3 | OA40 |
| AC-OA0.4 | OA40 |
| AC-OA1.1–1.6 | OA30 |
| AC-OA2.1–2.5 | OA31 |
| AC-OA3.1 | OA22 |
| AC-OA3.2 | OA11, OA22 |
| AC-OA3.3–3.5 | OA22 |
| AC-OA4.1–4.3 | OA20 |
| AC-OA4.2, AC-OA4.6 | OA10 |
| AC-OA4.4, AC-OA4.5 | OA21 |
| AC-OA5.1–5.5 | OA21 |
| AC-OA6.1–6.3 | OA31 |
| AC-OA6.4 | OA40, OA50 |
| AC-OA6.5 | OA50 |
| AC-OA7.1–7.3 | OA32 |
| AC-OA7.4 | OA60 |
| AC-OA7.5 | OA61 |

No CRITICAL finding remains open. `OA00` is the fix for the red baseline, and it has not been run yet.
