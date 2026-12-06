---
type: plan
title: 'Tasks: commit a navigation tap when the authored control leaves a visible screen'
description: >-
  Atomic tasks for the PLAN-OK navigation-settle plan. File-level touchpoints,
  dependencies, and one pass/fail check per task mapped to the EARS criteria.
  Includes the Stage-4 analyze record.
tags: [sdd, tasks, mobile-test-automation, ldatm-skills, authoring]
---

# Tasks: navigation settle

**Status: TASKS-OK 2026-12-05.** Law: [`../specs/ldatm-author-navigation-settle.spec.md`](../specs/ldatm-author-navigation-settle.spec.md). Plan: [`ldatm-author-navigation-settle.plan.md`](ldatm-author-navigation-settle.plan.md) (PLAN-OK the same day). Ids `NS10`, `NS20`, and `NS90` are disjoint from `OA`, `SA`, `P`, `H`, `MB`, `T`, `A`, and `R`. Stage 4 analyze was clean before implementation.

Paths under `tooling/ldatm-skills-bundle/` unless noted. One branch. No second worktree. `NS10` and `NS20` may run together. `NS90` waits on both. No simulator. No subjects-workspace batch. Commit only when the owner asks.

A code task is red then green: add the assertion named in the pass/fail cell, watch it fail, then make it pass. `python3 -B` for every helper command. Selftests use temporary folders and `ladder_index.STUDIO_FIXTURE_XML`. They do not boot a simulator and they do not import Appium.

---

## Checklist (criteria are measurable)

Every AC names an observable: an exit code, a JSON field, a gesture count, or a file the stamp did or did not write. None is sent back for a rewrite. DR-NS1 is the helper selftest. It does not re-open the 83-test batch. The 15-second default stays the named constant the existing stay-unique assertion already reads.

---

## Wave 1 — Settle and stamp (parallel files)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| NS10 | `_ldatm/author_observe_act.py`. Extract the identity match `_unique_on` already uses (same `type` and `node_id`, or, when `node_id` is empty, the same bounds and text) into one private predicate. `_unique_on` calls it and still requires the authored rung to be `unique`. Settle, after the one pre-tap gesture, tracks `unique_polls` (increments only, does not reset) and `absent_run`. A visible poll with no candidate row of that identity increments `absent_run`. A non-visible poll, a present-but-not-unique poll, and a unique poll each reset `absent_run` to 0. A non-string fetch ends the loop and is not an absence. A string that fails to parse is non-visible. Write `settle_outcome` only when `committed` is true: `present` when `unique_polls` reaches `min_polls` (`match_count` from the last unique settle hit), `departed` when `absent_run` reaches `min_polls` (`match_count` from the pre-tap refetch row, `candidate_id` and `authored_rung` the `run_act` arguments). Deadline before either streak: `committed` false, `deadline_hit` true, no `settle_outcome`, `polls_completed` equal to the polls that finished. A streak that finishes on the poll that also crosses the deadline still commits. Defaults stay `min_polls` 2 and `deadline_s` 15. One gesture. Do not edit the breaker: `committed` true already resets strikes. | TASKS-OK. Parallel with NS20. | AC-NS0.2, AC-NS0.3, AC-NS1.1, AC-NS1.2, AC-NS1.3, AC-NS1.4, AC-NS1.5, DR-NS1 | `author_observe_act.py selftest` exits `0`. The existing stay-unique case has `settle_outcome` `present`, `committed` true, `deadline_hit` false, and one gesture; a commit that omits the key fails that assertion. The twin case stays `committed` false and is not `departed`. Two consecutive visible polls that omit the authored node identity yield `committed` true, `deadline_hit` false, `settle_outcome` `departed`, `match_count` equal to the refetch row, the observe `candidate_id`, and one gesture on the refetch bounds. A non-visible poll between two absences leaves `committed` false. One absence followed by the node present again is not `departed`. One visible absence and then the fake clock past `deadline_s` yields `committed` false, `deadline_hit` true, `polls_completed` 1, and no `settle_outcome`. Two `committed` false acts, then a `departed` commit, do not make the next `act` exit 3 for the 3-strike rule. Three `committed` false acts with no commit in between still exit 3. |
| NS20 | `_ldatm/author_stamp.py`, inside `_merge_steps`. When `settle_outcome` is `departed` and `match_count` is missing or null, return reason `match_count` before any selector write. Recovery stays `_latest_observe` and `_derive_selector` on that observe `page_source_path`. Do not read a second XML. Do not change `_poll_unique` or the script template. Stamp still does not import `author_observe_act` and still does not set `status`. | TASKS-OK. Parallel with NS10. | AC-NS2.1, AC-NS2.2 | `author_stamp.py selftest` exits `0`. A `departed` act with `match_count` 1 and `candidate_id` `c2`, observe XML the studio fixture, plus another XML in the run folder that omits `floatingCreateButton`, exits 0, writes `flow.py`, and the IR selector is `{"kind":"id","node_id":"floatingCreateButton"}`. The same act with `match_count` removed exits 2, writes no `flow.py`, and leaves `status` unauthored. A `departed` act with `match_count` 1 whose observe file cannot recover `c2` does the same. An existing accept fixture with no `settle_outcome` still exits 0. |

---

## Wave 2 — Repo gate

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| NS90 | Regression gate for this board. No device. No edit under `tooling/ldatm-authoring-skill/`. No skill-prose edit. | NS10, NS20 | AC-NS0.1 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` exits `0` and its PASS line still names `author_observe_act.py` and `author_stamp.py`. `python3 tooling/skill-sync/skill_sync.py check` exits `0`. `git diff -- tooling/ldatm-authoring-skill` is empty. `git status` shows no page source, `.env`, `__pycache__`, or run folder added under the repository. |

---

## Stage-4 analyze (2026-12-05)

Read-only check of the spec, the plan, and this task list against the binding constitution (`.cursor/rules/architecture-principles.mdc`). `test_gate` is `<none>`. `methodology_source` is `<none>`.

### Baseline

| Gate | Result |
|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | Exit `0`. PASS line names `schema_check.py`, `intake_form.py`, `ladder_index.py`, `resolve_studio.py`, `report_build.py`, `replay_runtime.py`, `author_observe_act.py`, `author_stamp.py`, `author_carry.py`. Printed `ERROR` lines are the intake selftest's refusal cases; the process still exited `0`. |
| `python3 tooling/skill-sync/skill_sync.py check` | Exit `0`. `SUMMARY: 10 families, 0 drifted, 0 shadow`. `ldatm` OK (48 pairs). `ldatm-authoring` OK (2 pairs). |

Both gates are green before implementation. This board has no bytecode-cleanup task.

### Grounding

| Plan / task reference | Found |
|---|---|
| `author_observe_act.py` `run_act` settle loop, `_unique_on`, `source_carries_visible`, `finish` | Present. The loop commits only when `unique_polls` reaches `min_polls`. `source_carries_visible` is false on a parse error and on a document with no `visible` attribute. `finish` does not write `settle_outcome`. |
| `enforce_breaker` | Present. `committed` true sets strikes back to 0 for that `step_index`. `committed` false increments. `NS10` does not edit this function. |
| `author_stamp.py` `_merge_steps`, `_latest_observe`, `_page_xml`, `_derive_selector`, `_refuse` | Present. The selector is derived from the step's latest observe file. `_refuse` exits 2 and emits one JSON object. Stamp's import ban already includes `author_observe_act`. |
| `_act` / `_prepare` / `c2` | Present. `_act` defaults `candidate_id` `c2` and `match_count` 1. `_prepare` writes `sources/observe-0001.xml` from `STUDIO_FIXTURE_XML`. The existing accept case asserts that `c2` stamps `{"kind":"id","node_id":"floatingCreateButton"}` and does not set `status` to `authored`. |
| `_poll_unique` in the stamp template | Present. It returns when the selector has been unique for `min_polls`. `NS20` does not edit it. |
| `run_selftests.py` `HELPERS` | Present. Both modules are already listed, and the PASS line already names them. No list edit. |
| Skill manifest | Family `ldatm` source is `tooling/ldatm-skills-bundle` (members include `ldatm-author`). Family `ldatm-authoring` source is `tooling/ldatm-authoring-skill`. Tasks write neither family's prose. New behavior stays in `_ldatm/*.py`, which is not a projected skill file. |
| Dependencies | No new package. The only `pyproject.toml` in the repo is `tooling/sdd-roles/validator/pyproject.toml`. This board does not edit it. |

### Cross-check

| Check | Result |
|---|---|
| Every AC-NS sub-criterion has a task | See the map below. |
| Plan files match task files | Same pair: `author_observe_act.py` and `author_stamp.py`. The plan's "no skill edit" and "no replay-template edit" are held by omitting those paths. |
| Constitution | Single responsibility and the open/closed `departed` branch match plan §2 and §9. Stamp does not depend on the helper. No new service boundary. No ADR. |
| Unmeasurable criteria | None. |
| Ask-first leakage | No task adds `--navigation`, a destination-screen proof, a new module, or an edit under `tooling/ldatm-authoring-skill/`. |
| Zero-coverage | DR-NS1 is `NS10`. AC-NS0.1 is `NS90`. |

| AC | Tasks |
|---|---|
| AC-NS0.1 | NS90 |
| AC-NS0.2 | NS10 |
| AC-NS0.3 | NS10 |
| AC-NS1.1 | NS10 |
| AC-NS1.2 | NS10 |
| AC-NS1.3 | NS10 |
| AC-NS1.4 | NS10 |
| AC-NS1.5 | NS10 |
| AC-NS2.1 | NS20 |
| AC-NS2.2 | NS20 |
| DR-NS1 | NS10 |

No CRITICAL finding. TASKS-OK was given on 2026-12-05 after this analyze. `NS10`, `NS20`, and `NS90` are the implementation tasks.
