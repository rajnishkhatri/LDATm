---
type: specification
title: 'Light spec: ldatm-author Seam A stamp and hash-pinned login / carry-forward (Dir-D2, Dir-D3)'
description: >-
  Light EARS specification for Dir-D2 (reason-then-serialize author-plan IR and
  a deterministic flat-script stamp) and Dir-D3 (out-of-Git hash-pinned login
  profile and exact carry-forward). Closes the OA61 gap where helper-backed
  runs still hand-emitted 700–1100 line scripts or copied a prior script with
  no carried_from. OSS subject, pre-gate-1, indicative only. No wall-clock
  threshold and no emit-cut percentage.
tags: [sdd, specification, mobile-test-automation, ldatm-skills, authoring, measurement]
---

# Light spec: Seam A stamp + carry-forward

**Status:** SPEC-OK 2026-12-03 — `CQ-SA1`..`CQ-SA5` signed as written in §6, each with the recommended answer. Criterion amendment 2026-12-08, from the Author agent spec's `CQ-AA16`. **SPEC-OK given 2026-12-08** by the owner. AC-SA1.3 checks a completion pair on the screens AC-OA6.1 names. Criterion amendment 2026-12-14, on the owner's "Yes, fix it": AC-SA1.3 lets the plan correct a `finished_query` that the act named before its tap and that no row then had. Plan: [`../plans/ldatm-author-seam-a-carry-forward.plan.md`](../plans/ldatm-author-seam-a-carry-forward.plan.md) (PLAN-OK the same day). Tasks: [`../plans/ldatm-author-seam-a-carry-forward.tasks.md`](../plans/ldatm-author-seam-a-carry-forward.tasks.md) (TASKS-OK the same day). Implementation has not started. **Amended by reference 2026-12-09:** [`ldatm-author-intent-binding.spec.md`](ldatm-author-intent-binding.spec.md) §3 (SPEC-OK 2026-12-09) amends AC-SA1.3 (`stamp` also checks every arrival anchor on the recorded observes) and AC-SA1.5 (reversed only for `kind: assist` steps a reviewer approved, built in Wave C behind a data gate; every other guard still fails the replay and never branches). The criterion text below is unchanged; where the two conflict, that spec governs.
**Predecessor:** [`ldatm-author-observe-act.spec.md`](ldatm-author-observe-act.spec.md) (AC-OA* stays in force except the finalize success path revised in AC-SA2.1). [`ldatm-measurement-baseline.spec.md`](ldatm-measurement-baseline.spec.md) AC-MB4.1 (carried window) and AC-MB5 (portable script) stay. [`ldatm-pipeline-hardening.spec.md`](ldatm-pipeline-hardening.spec.md) AC-H1 and AC-H5 stay. [`ldatm-pipeline-skills.spec.md`](ldatm-pipeline-skills.spec.md) CQ-H1 stays: one flat `<slug>.py` plus `import replay_runtime`.
**Handoff:** [`../plans/ldatm-author-seam-a-carry-forward.handoff.md`](../plans/ldatm-author-seam-a-carry-forward.handoff.md).
**Evidence:** [`../../research/mobile-test-automation-ldatm-oa61-observe-act-results.md`](../../research/mobile-test-automation-ldatm-oa61-observe-act-results.md) (`batch-20261203-164918` at `232a962`). Helpers worked on tests 01–02. Seven other authored runs had one observe, zero committed acts, 3–7 s windows, and 699–1175 line scripts. `undo-redo` matched the 201141 script bytes. `carried_from` was absent. `replay_imports_author_helper` was false on every run. DR-OA1 is a record (earned PASS 7, `no_progress:` 0), not a speed claim. DR-OA2 gaps were 0/0 and do not prove finished-state pairs were rebuilt. [`../../research/mobile-test-automation-authoring-intelligence-brainstorm.md`](../../research/mobile-test-automation-authoring-intelligence-brainstorm.md) Tier B2/B3/B4 and contradiction 1 (a stamp of the shared body is widened shared code unless replay stays the flat file plus the existing oracle).
**Code the criteria name:** `author_observe_act.py` writes `author-steps.jsonl`, copies `replay_runtime.py`, and sets `stamped_by` = `author_observe_act`. `finalize` today sets `status` `authored` with zero committed acts. `candidate_table` stores rung state, match counts, bounds, `node_id`, `text`, and `type`. It does not store the structural parent/index dict. Typed characters are stored as `text_input_redacted` = `[typed]`. `authoring_window` already returns `status` `carried` with null seconds when `carried_from` is present (AC-MB4.1), including a non-empty string. `verdict.json` uses `verdict` `PASS`. Intake prose is `test_source.path` with `kind` `prose`; nothing hashes those bytes today.
**Governance (`AGENTS.md` / ADR 0018 G1 & G3):** OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data, no held task. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. `tooling/ldatm-authoring-skill/` stays byte-frozen. The `tooling/ldatm-skills-bundle/ldatm-*` skills and `_ldatm/` helpers are in scope. Do not print `.env`.

Two id spaces stay distinct. **Dir-D2** and **Dir-D3** are this package. **Leaf-P1, Leaf-D7, Leaf-D8** are the Dir-D2 slices. **Leaf-R1, Leaf-R2** are the Dir-D3 slices.

---

## 1. Problem and goal

Dir-D1 made observe/act available. OA61 showed the remaining authoring cost is the flat Python the model still emits, and the reuse the batch already practiced with no hash and no `carried_from`.

**Goal:** the model binds prose to helper records in an author-plan. A deterministic stamp is the only writer of `<slug>.py` on the author path. A carry command is the only writer that copies a prior green script into a new run, and it writes `carried_from`. A login profile lives outside Git, is hash-pinned, and is expanded into that same flat script as setup steps. Replay stays the flat script plus `replay_runtime`. No wall-clock target. No emit-cut percentage.

---

## 2. Acceptance criteria (EARS — failure paths first)

New commands live at `tooling/ldatm-skills-bundle/_ldatm/author_stamp.py` (`stamp`, `lint`, `pin-login`) and `author_carry.py` (`carry`). Run-folder artifacts and the login profile are written only under a subjects root. Draft CQ answers are named on the criteria they control.

### AC-SA0 — No regression (Ubiquitous)

- **AC-SA0.1.** `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` and `python3 tooling/skill-sync/skill_sync.py check` MUST exit `0` after every task. The new modules' selftests MUST run as part of `run_selftests.py`. No run artifact, `.env`, page source, or `__pycache__` enters this repository. `tooling/ldatm-authoring-skill/` stays byte-identical. Held boards stay unstarted. The new modules import only the standard library and existing `_ldatm` modules. They MUST NOT call a model or open a network socket.
- **AC-SA0.2.** Observe, act, settle, breaker, and session selftests of `author_observe_act.py` MUST stay green. Ladder uniqueness (AC-OA4) MUST be unchanged. `stamped_by` = `author_observe_act` MUST still be written when finalize accepts a run (AC-OA2.4). Added keys are `script_stamped_by`, `script_sha256`, `ir_sha256`, and, when a profile was expanded, `login_profile_sha256`.
- **AC-SA0.3.** `report_build.authoring_window` MUST stay as AC-MB4 specifies. A present `carried_from` (string or object) MUST still yield `status` `carried` with null bounds and null seconds. The window MUST still ignore `author-meta.started_at`, `finished_at`, and `duration_s`. Existing `evidence_gaps` codes MUST keep their meaning. No new gap code is added.
- **AC-SA0.4.** `replay_runtime.py` MUST NOT gain a function that walks steps and performs gestures, waits, or login. The oracle surface stays `outcome_of`, `evidence_gaps`, `classify_write`, `weaker`, `RANK`, `redact`, `honest`, `build_docker_sql_cmd`, and `docker_exec_sql`. A task that needs a shared step engine stops for an ADR. That engine is Dir-D5 and is out of this package.
- **AC-SA0.5.** Folders under `batch-20261203-164918` and `batch-20261128-201141` MUST NOT be rewritten. Test 02's verdict anomaly and the Users readiness block stay out of this package.

### AC-SA1 — A bad plan never becomes a script (Dir-D2, Leaf-P1, Leaf-D7) — `CQ-SA1` signed

The model writes `author-plan.json` in the run folder. The stamp merges it with `author-steps.jsonl` and the stored observe XML. Locator facts come from `ladder_index` over that XML. The model does not supply a selector string.

- **AC-SA1.1 (IF-THEN, jsonl is not the plan).** IF `author-steps.jsonl` is missing, its sha256 differs from `author-meta.steps_sha256` when that field is already present, a plan step has no committed `act` with the same `step_index`, or a committed `act` has no plan step, THEN `stamp` MUST exit non-zero, write no `<slug>.py`, and MUST NOT set `status` to `authored`.
- **AC-SA1.2 (IF-THEN, invented or weaker selector).** IF the plan names a `candidate_id` or `authored_rung` that the observe preceding that committed act does not mark `unique`, or the rung is weaker than that row's `strongest_unique`, THEN `stamp` MUST refuse as in AC-SA1.1. Re-reading the stored page source MUST use `ladder_index`. IF that read cannot recover a selector payload for the committed rung (id string, text, structural parent/type/index, offset bounds, or the `vision_crop` path already stored on the act line), THEN `stamp` MUST refuse. The plan MUST NOT be able to supply those payloads.
- **AC-SA1.3 (IF-THEN, finished-state contradiction).** IF the plan and the committed act record both set a completion pair, `expected_count`, `end_state_block_query`, `write_claim`, or `server_check` and the values differ, THEN `stamp` MUST refuse. One exception (amended 2026-12-14, `L26`): WHEN the act's `finished_query` names no row on the step's after-tap observe and the act makes no completion claim, the plan's `finished_query` is used in its place, under the same screen checks. A refusal of one step names its `step_index`. IF either side sets them, the completion pair MUST meet AC-OA6.1 as amended 2026-12-08: the finished query is on the after-tap observe, and the in-progress query is gone from it. The other queries MUST be rows on that observe under the AC-OA6.2–AC-OA6.3 rules, and a secret-like `server_check` MUST be refused. A missing pair on a `completion_claim` MUST be refused. `server_check` `not_checked` MUST be kept as that string.
- **AC-SA1.4 (IF-THEN, secrets and typed text).** IF any plan or merged-IR string matches `schema_check`'s secret-like check, THEN `stamp` MUST refuse. A `type` step MUST carry either a non-secret `text` or a `text_env` key name, not both, and not neither. `text_env` is the key name only. `stamp` MUST NOT read `credentials.env_path`. The jsonl value `[typed]` MUST NOT be copied into the script as the characters to type.
- **AC-SA1.5 (IF-THEN, guard is not a branch).** IF `precondition_query` is set and is not a row on that observe, THEN `stamp` MUST refuse. The emitted step MUST fail the replay when the precondition is absent. It MUST NOT skip the step or take an else branch.
- **AC-SA1.6 (WHEN, merged IR).** WHEN `stamp` accepts the plan, it MUST write `author-ir.json` as the canonical merged document and set `ir_sha256` to the sha256 of those bytes. Later `lint` and `finalize` MUST refuse when the file's bytes no longer hash to `ir_sha256`.

### AC-SA2 — Finalize accepts a stamp, and a hand edit is not authored (Dir-D2, Leaf-D8) — `CQ-SA2` signed

This revises the success path of `finalize`. Refusal paths already in AC-OA2 and AC-OA6 stay: helper import, bad rung, missing jsonl, incomplete completion claim, secret-like descriptor.

- **AC-SA2.1 (IF-THEN, no matching stamp).** IF the run has no `author-ir.json`, `script_sha256` differs from the sha256 of `<slug>.py`, or `script_stamped_by` is not `author_stamp`, THEN `finalize` MUST exit non-zero and MUST NOT set `status` to `authored`. Zero committed acts MUST NOT set `authored`. Caller-supplied `steps_authored` MUST NOT be kept. On success, `steps_authored` MUST equal the number of steps in `author-ir.json`.
- **AC-SA2.2 (IF-THEN, carried meta is frozen).** IF `author-meta.carried_from` is already set, THEN `finalize` MUST exit non-zero before it writes. It MUST leave the file bytes unchanged.
- **AC-SA2.3 (WHEN, stamp output).** WHEN `stamp` succeeds, `<slug>.py` MUST take its run folder from its own file location, MUST read intake at run time, and MUST NOT contain an absolute run-folder path or the intake `target.app_path` literal (AC-MB5.1, AC-MB5.2). `author-meta.script_path` MUST be the file name. The script MUST `import replay_runtime` and MUST call `outcome_of`. It MUST NOT define `outcome_of`, `evidence_gaps`, `redact`, or `classify_write`, and MUST NOT import `author_observe_act` or `author_stamp`. Profile steps MUST be emitted as `SETUP_STEPS` and land on the replay row's `setup_steps`. Plan steps MUST be emitted as `STEPS`. A DB query in the template MUST go through `docker_exec_sql` (AC-H5.1). Failure-source capture MUST follow AC-MB5.3.
- **AC-SA2.4 (IF-THEN, lint).** IF `lint` sees a script whose bytes differ from `script_sha256`, a secret-like literal, a forbidden import or definition from AC-SA2.3, or a missing `outcome_of` call, THEN it MUST exit non-zero. `finalize` MUST refuse `authored` when `lint` would refuse.
- **AC-SA2.5 (Ubiquitous, re-stamp).** The supported repair of a script is to change `author-plan.json` and run `stamp` again. `stamp` overwrites `<slug>.py` and `author-ir.json` only after AC-SA1 passes, and it replaces `script_sha256` and `ir_sha256` with the new bytes.

### AC-SA3 — Skill prose matches the stamp path (Dir-D2)

- **AC-SA3.1 (Ubiquitous).** `ldatm-author` skill prose MUST tell the agent to write `author-plan.json`, to call `author_stamp.py stamp`, and to treat a lint failure as a re-stamp. It MUST say the agent does not hand-edit `<slug>.py` and does not type `script_sha256`, `ir_sha256`, `steps_authored`, or the helper clocks. It MUST keep the AC-OA6 checklist and the rule that a helper `no_progress:` or `resolve_studio:` ends the stage.

### AC-SA4 — Carry-forward copies only an exact green pin (Dir-D3, Leaf-R2) — `CQ-SA3` and `CQ-SA5` signed

Pins are the sha256 of the prose file bytes (`intake.test_source` kind `prose`), the sha256 of the source run's vendored `replay_runtime.py`, and the sha256 of the source `<slug>.py`. `target.build.tree_sha256` is recorded from the target intake and is not part of the pin.

- **AC-SA4.1 (IF-THEN, refuse).** IF the target intake is missing or `provision.status` is not `ready`, the target run id equals the source, the target already contains a `*.py` other than none, the prose file is missing or its bytes do not hash to the source prose pin, the source `verdict.json` field `verdict` is not `PASS`, the source `provenance.script_portable` is not true, or any of the three pins differ from the source files, THEN `carry` MUST exit non-zero, MUST NOT write a script, runtime, or `author-meta.json` in the target, and MUST NOT write `verdict.json`.
- **AC-SA4.2 (WHEN, hit).** WHEN the pins match, `carry` MUST copy the source script bytes and the source `replay_runtime.py` bytes into the target, and MUST write `author-meta.json` equal to the source meta plus `carried_from` as an object `{source_run_id, prose_sha256, runtime_sha256, script_sha256}` and plus `carry_build_tree_sha256` copied from the target intake (null when the intake has none). It MUST NOT copy intake, `.env`, `replay-log.jsonl`, `verdict.json`, or page source. It MUST NOT call `finalize` and MUST NOT set a verdict.
- **AC-SA4.3 (Ubiquitous, no similarity).** `carry` has no similarity, embedding, or partial-hash mode. An unknown mode MUST exit non-zero and write nothing.
- **AC-SA4.4 (WHEN, stdout).** WHEN `carry` finishes, refused or accepted, it MUST print one JSON object and no other stdout. `result` is `hit`, `hash_mismatch`, `not_green`, `pin_miss`, `target_not_ready`, `target_occupied`, or `not_portable`. The object MUST NOT contain credential values, env file contents, or selector text from the script.
- **AC-SA4.5 (Ubiquitous, historical runs).** `carry` MAY adopt a prior green script that has no `ir_sha256`. OA61 folders stay as recorded. Nothing in this package rewrites them to add `carried_from`.

### AC-SA5 — Login profile is an out-of-Git pin expanded into the flat script (Dir-D3, Leaf-R1) — `CQ-SA4` signed

- **AC-SA5.1 (IF-THEN, pin miss).** IF `stamp` is given a login profile and the profile's `runtime_sha256` differs from the bundle `replay_runtime.py`, or its `tree_sha256` differs from the target intake build hash, or its file bytes differ from its `ir_sha256`, THEN `stamp` MUST exit non-zero with reason beginning `login_profile_miss:`, MUST NOT write `<slug>.py`, and MUST NOT inline login steps from `author-plan.json` instead.
- **AC-SA5.2 (WHEN, hit).** WHEN the profile pin matches, `stamp` MUST expand the profile's steps as `SETUP_STEPS` in the same flat script and record `login_profile_sha256`. Those steps run as UI actions on every replay, including a fresh install. The script MUST NOT read or write a session blob, cookie jar, or logged-in snapshot.
- **AC-SA5.3 (IF-THEN, pin-login writer).** IF `pin-login` is asked to write inside the git repository, the destination is outside the subjects root the caller names, a step contains a secret-like literal, or a `type` step has no `text_env` key name, THEN it MUST exit non-zero and write no profile. On success the profile file contains the merged IR steps, `runtime_sha256`, `tree_sha256`, and `ir_sha256`, and no credential value. The default subjects root when the flag is omitted is `~/Documents/LDATm-subjects`. Selftests pass a temporary subjects root.
- **AC-SA5.4 (Ubiquitous, omitted profile).** A `stamp` invocation with no profile MUST still stamp the plan. `login_profile_sha256` MUST be null. Skill prose MUST say: when the prose includes signing in, pass the profile; do not author the credential screen in the test-body plan while that profile matches.

### AC-SA6 — Measurement stays helper-owned (measurement)

- **AC-SA6.1 (IF-THEN, phases).** IF the jsonl is missing, unreadable, or its sha256 differs from `steps_sha256`, THEN phase fields MUST stay null and `phases_status` `not_recorded`, as AC-OA7.1. Identity fields in AC-SA6.2 MUST still be filled from files that are present. They MUST NOT be replaced with 0.
- **AC-SA6.2 (WHEN, one run).** WHEN `measure_authoring` runs, it MUST return the AC-OA7.2 fields plus `window_status` (the verdict window status, else null), `script_sha256`, `ir_sha256`, `login_profile_sha256`, `script_produced_by` (`stamp` when the stamp hashes match, `carry` when `carried_from` is present, otherwise `unknown`), and `carry_pin_complete` (true only when `carried_from` is an object whose three hashes match the target prose bytes, vendored runtime, and script). `informal_copy` MUST be null unless the caller passes a set of earlier script hashes; then it is true when `carried_from` is absent and the script hash is in that set, else false.
- **AC-SA6.3 (Ubiquitous, clocks).** Official authoring seconds MUST remain `authoring_window.seconds` when `window_status` is `ok`. A `carried` window MUST NOT be reported as 0 seconds. Phase sums MUST NOT become a second official clock.
- **AC-SA6.4 (WHEN, batch driver).** WHEN a results note states a figure for this spec, the figure MUST equal a zero-model driver in the subjects workspace that calls `measure_authoring` and records each `carry` stdout object. The note cites the driver sha256 and tags every figure indicative. The driver MUST report carry `hit` / `hash_mismatch` / `not_green` / `pin_miss` / `target_not_ready` / `target_occupied` / `not_portable` counts, login profile hit / miss / absent counts, and the split of `window_status` `ok` versus `carried`. The in-repo selftest covers `measure_authoring` on temporary folders. The driver is not copied into this repository.

---

## 3. Decision rules (written before any new batch)

No rule sets a wall-clock target or an emit-cut percentage. Research percentages in the brainstorm are not acceptance thresholds. DR-OA1 and DR-OA2 are unchanged and are not re-opened by this package.

| Rule | Measurement | Decision |
|---|---|---|
| **DR-SA1** | On a fresh batch that passes the AC-MB0.2 clean-tree rule: count of runs with `script_produced_by` `stamp`, their `script_loc`, and count of `unknown`. Evaluated only when at least 5 runs have a verdict window; otherwise `not evaluated`. | Recorded. It does not open Dir-D5 or Dir-D6. |
| **DR-SA2** | `informal_copy` true count, and `carry_pin_complete` false count, on that batch. | A non-zero `informal_copy` count is a contract miss to repair in the skill prose or the lint before any reuse claim. It is not a pass. |
| **DR-SA3** | Login profile hit, miss, and absent counts from the stamp refusals and the meta field. | Recorded. A miss names `login_profile_miss`. It does not by itself change the pin. |

---

## 4. Traceability

| Direction / leaf | AC | Tasks |
|---|---|---|
| Gates, no Dir-D5, OA61 folders left as recorded | AC-SA0 | SA10, SA30, SA40, SA51, SA90 |
| Dir-D2 Leaf-P1, Leaf-D7 merged IR | AC-SA1 | SA10, SA11, SA12, SA13, SA30 |
| Dir-D2 Leaf-D8 stamp, lint, finalize revision | AC-SA2 | SA12, SA13, SA30 |
| Dir-D2 skill prose | AC-SA3 | SA40 |
| Dir-D3 Leaf-R2 exact carry-forward | AC-SA4 | SA20, SA21 |
| Dir-D3 Leaf-R1 login profile | AC-SA5 | SA12, SA14, SA40 |
| Measurement | AC-SA6, DR-SA1, DR-SA2, DR-SA3 | SA31, SA50, SA51 |

---

## 5. Non-goals, and the one new abstraction

**Out of scope:** Dir-D5 (shared versioned step engine), Dir-D6 (local ranker), POM or Screenplay emit, session-blob or logged-in restore, semantic or embedding carry accept, token or USD telemetry, rewriting OA61 or the test 02 verdict, and the Users readiness block. No new third-party dependency. No edit under `tooling/ldatm-authoring-skill/`. No second human gate beyond the SDD spec and plan gates. The stamp template emits the gesture loop into the flat file. It does not move that loop into `replay_runtime`.

**No ADR in this spec.** Contradiction 1 of the authoring-intelligence brainstorm says a template that copies the shared body is widened shared code if a second engine executes it. AC-SA0.4 keeps execution in the flat script and the oracle in the runtime that already ships. If a plan task cannot satisfy the criteria without adding a step walker to `replay_runtime`, that task stops and an ADR is raised. This spec does not raise one.

**One new abstraction (G1).** Two commands: `author_stamp.py` owns merge, emit, lint, and `pin-login`. `author_carry.py` owns the pin check and the copy.

| | |
|---|---|
| What it buys | One writer of `<slug>.py` on the author path, and one writer of `carried_from` on the reuse path. OA61's hand-emitted and silently copied scripts stop qualifying as `authored`. |
| Simpler option considered | A shorter skill prompt that still asks the model to emit Python. OA61 already had the helper prompt and still produced 699–1175 line scripts with `replay_imports_author_helper` false. |
| Larger option rejected | A shared step engine inside `replay_runtime` (Dir-D5). It needs its own ADR relating ADR 0016 and ADR 0020, and this package's measurements are what would size it. |

Single-responsibility split: the stamp owns the bytes of the script; the carry command owns whether a prior script may be copied; `replay_runtime` owns the verdict; the model owns which unique row matches the prose. Login steps are data in an out-of-Git profile, expanded by the stamp, not a third runner.

**Residuals this package does not close.** The model can bind the right unique row to the wrong prose step, and it can supply non-secret `text` that is not what was typed, because the jsonl stores only `[typed]`. A hand-written `carried_from` string still produces a carried window under AC-MB4.1; `carry_pin_complete` records that the CLI's object was not what the file contains. F04's direction is unchanged.

---

## 6. Clarify — signed

`CQ-SA1`..`CQ-SA5` were answered on 2026-12-03, each with the recommended option. **SPEC-OK given 2026-12-03.** AC-SA1.3 was amended on 2026-12-08 under the Author agent spec's `CQ-AA16`, which the owner signed. The owner gave that amendment SPEC-OK on 2026-12-08.

- **CQ-SA1 — IR source of truth.** **Signed 2026-12-03 (recommended):** `ladder_index` and the jsonl supply locator and settle facts, including a structural payload re-derived from the stored page source. The model writes `author-plan.json` with prose binding, an optional precondition, finished-state choices, non-secret typed text, and `text_env` key names. Disagreeing facts refuse. The stamp reads the merged `author-ir.json` only. AC-SA1 stands.
- **CQ-SA2 — Stamp versus hand-edit.** **Signed 2026-12-03 (recommended):** the agent does not edit `<slug>.py`. Repair is a re-stamp. `lint` and `finalize` fail when the script bytes differ from `script_sha256`. AC-SA2 stands.
- **CQ-SA3 — Carry pin set.** **Signed 2026-12-03 (recommended):** eligibility is `prose_sha256` + `runtime_sha256` + `script_sha256`. The build hash is stored on the target and checked by replay, not by the lookup. AC-SA4's pin set stands.
- **CQ-SA4 — Login artifact.** **Signed 2026-12-03 (recommended):** a profile file outside Git, pinned to runtime and build hashes. `stamp` expands it into `SETUP_STEPS` of the same flat script. A pin miss refuses. Omitting the profile still stamps the plan. No session restore. No shared login engine. AC-SA5 stands.
- **CQ-SA5 — OA61 silent copies.** **Signed 2026-12-03 (recommended):** `carry` may adopt a prior green script when the pins match, including a script with no IR. It always writes `carried_from`. OA61 folders are not rewritten. AC-SA4.5 stands.
