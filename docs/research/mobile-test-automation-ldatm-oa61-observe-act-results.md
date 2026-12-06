# OA61 results — observe/act after-batch (`batch-20261203-164918`)

**Date:** 2026-12-03. **Indicative OSS only — never ADR 0018 gate-2 evidence.**

Law: [`../sdd/specs/ldatm-author-observe-act.spec.md`](../sdd/specs/ldatm-author-observe-act.spec.md). Driver: `~/Documents/LDATm-subjects/measurers/measure_authoring_batch.py`, sha256 `30fe8ad4c3b1be4b16b4d9c593243327c232d7a9f642bbc6e86b80f8fc3c43df`. Skill head on every intake: `232a962` (dirty false). Glance: one approval at `2026-12-03T16:49:18Z`, `run_profile` `single`.

Named before batch for script-surface comparison: `batch-20261128-201141` (and, where present, `batch-20261120-011126`). Do **not** treat the 201141 AC-MB4 seconds as a like-for-like observe/act wall-clock baseline for DR-OA1 — see §3.

## 1. Per-test scoreboard (driver output + verdict)

| Test | Verdict | Window s | phases | observe_s | act_s | settle_s | committed acts | script_loc | helper import | Notes |
|---|---|---:|---|---:|---:|---:|---:|---:|---|---|
| 01 create-blank-page | PASS | 335 | ok | 19.2 | 87.9 | 68.3 | 1 | 1093 | false | Live observe/act loop (5 observe / 5 act lines); 4 `deadline_hit` |
| 02 create-scheduled-post | FAIL | 130 | ok | 20.8 | 60.4 | 43.5 | 2 | 865 | false | Live loop; replay rows both `pass` yet projected FAIL (anomaly — §4) |
| 03 featured-image-add-remove | PASS | 7 | ok | 6.7 | 0 | 0 | 0 | 864 | false | Single observe, no act; near prior script |
| 04 gallery-block | PASS | 6 | ok | 5.9 | 0 | 0 | 0 | 816 | false | Single observe, no act |
| 05 image-optimization… | PASS | 3 | ok | 2.5 | 0 | 0 | 0 | 699 | false | Single observe, no act |
| 06 post-with-category-and-tag | AMBER | 5 | ok | 4.3 | 0 | 0 | 0 | 1175 | false | Single observe; replay `amber`/`test` on `enter-title` |
| 07 text-post-publish | PASS | 5 | ok | 4.6 | 0 | 0 | 0 | 791 | false | Single observe, no act |
| 08 undo-redo-in-editor | PASS | 3 | ok | 2.7 | 0 | 0 | 0 | 1087 | false | **Byte-identical** to 201141 script sha `a057b5ebf62d` |
| 09 users-screen-loads | (none) | — | not_recorded | — | — | — | — | — | — | Provision failed; `users_menu_absent` |
| 10 view-site-from-my-site | PASS | 4 | ok | 2.8 | 0 | 0 | 0 | 819 | false | Single observe, no act |

`carried_from` is absent on every authored meta. `stamped_by` is `author_observe_act` on every authored meta. `evidence_gaps` is `[]` on every verdict that exists.

## 2. Decision rules

| Rule | Standing | Reading |
|---|---|---|
| **DR-OA1** | **Recorded, not a speed win claim** | ≥5 `ok` windows exist, so the rule can be evaluated as a record. Earned PASS = **7**. `no_progress:` share = **0**. Official after-seconds are dominated by **3–7 s** windows on runs with **zero committed acts** — those are not observe/act authoring loops. Only 01 (335 s) and 02 (130 s) show multi-step helper use. **Do not** advertise a wall-clock improvement vs prior batches from this after-column alone. |
| **DR-OA2** | **0 / 0** | `no_in_progress_negation` count = 0. `no_terminal_signal` count = 0 (as projected `evidence_gaps`). Does **not** prove finished-state pairs were authored; most scripts were not rebuilt from helper commits. |

## 3. What OA61 actually proved

1. **Helpers are live on a clean tree.** Intake skill head `232a962`, dirty false; finalize stamps and `author-steps.jsonl` exist; `measure_authoring` returns `phases_status` `ok` when jsonl ↔ `steps_sha256` agree.
2. **Observe/act works when the agent uses it.** Tests 01–02 show candidate tables, settle polls, deadline hits, and committed rows.
3. **Most of the batch skipped the grounding loop.** Seven authored runs have one observe, zero acts, 3–7 s windows, and 699–1175 LOC scripts that replay many steps. `undo-redo` is byte-identical to the 201141 script. That is **informal prior-script reuse**, not Dir-D1 authoring, and not Dir-D3 carry-forward (no hash gate, no `carried_from`).
4. **Emitted Python is still the bulk.** Every measured `script_loc` is 699–1175; `replay_imports_author_helper` is **false** everywhere. Dir-D1 did not remove boilerplate emit — that is Dir-D2 (Seam A).
5. **Login / shared prefix still re-paid in full scripts.** Even short-window PASS scripts embed the full flat body; there is no hash-pinned login artifact.

## 4. Anomalies (out of Dir-D2/D3 unless the owner folds them in)

- **02 FAIL with 2/2 replay `pass`.** Verdict projects FAIL / `three_consecutive_green` false under `single` with `runs_executed` 2. Treat as a report/profile anomaly to triage separately.
- **09 readiness.** Same Users-menu absence pattern as earlier batches (`users_menu_absent`).
- **Finalize accepted `authored` with zero committed acts** while `steps_authored` claims large N. Allowed today; a Seam A stamp path should make “authored steps” equal IR/stamp input, and carry-forward should be an explicit `carried_from` path.

## 5. Implication for the next package

| Direction | OA61 implication |
|---|---|
| **Dir-D2** (reason-then-serialize + flat-script stamp) | Open. Stable enough helper records exist on 01–02 to shape IR; script_loc proves the emit problem remains. |
| **Dir-D3** (hash-pinned login + exact carry-forward) | Open **and urgent**. The batch already “carried” scripts informally; formalize with prose+runtime(+build) hash pins, `carried_from`, and replay-as-validity — or forbid silent copy. |
| **Dir-D5 / Dir-D6** | Still deferred. Measurement plumbing works; this batch is not a clean Dir-D1 Δ. |
