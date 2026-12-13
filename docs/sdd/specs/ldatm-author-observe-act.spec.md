---
type: specification
title: 'Light spec: ldatm-author observe/act helper, finished-state contract, and helper-owned phase metrics (Dir-D0, Dir-D1, Dir-D4)'
description: >-
  Light EARS specification for the chosen Stage-1 sequence Dir-D0 then Dir-D1
  and Dir-D4. Moves session attach, page-source uniqueness, and settle out of
  the authoring loop into one deterministic helper, makes the 3-strike / 8-minute
  bound and the author-meta clocks helper-owned, and tightens the finished-state
  authoring contract so a faster authoring loop cannot weaken AC-H1 or F04.
  OSS subject, pre-gate-1, indicative only. No wall-clock threshold.
tags: [sdd, specification, mobile-test-automation, ldatm-skills, authoring, measurement]
---

# Light spec: `ldatm-author` observe/act + finished-state

**Status:** SPEC-OK 2026-12-03 — `CQ-OA1..CQ-OA5` signed as written in §6. Criterion amendment 2026-12-08, from the Author agent spec's `CQ-AA16`, which the owner signed. **SPEC-OK given 2026-12-08** by the owner. AC-OA6.1 checks a completion claim's finished query on the screen after the step's tap, and AC-OA6.5's skill prose says so. Plan: [`../plans/ldatm-author-observe-act.plan.md`](../plans/ldatm-author-observe-act.plan.md) (PLAN-OK the same day). Tasks: [`../plans/ldatm-author-observe-act.tasks.md`](../plans/ldatm-author-observe-act.tasks.md) (TASKS-OK the same day). Implementation has not started. **Amended by reference 2026-12-09:** [`ldatm-author-intent-binding.spec.md`](ldatm-author-intent-binding.spec.md) §3 (SPEC-OK 2026-12-09) amends AC-OA6.1 (every navigating step also needs an arrival anchor, and the in-progress query is required only when declared), AC-OA6.4 (the replay gap applies only when an in-progress query was declared) and AC-OA6.5 (the skill prose states those rules). The criterion text below is unchanged; where the two conflict, that spec governs. **Amended 2026-12-13**, approved by the owner: AC-OA5.6 says what a scroll is, how it settles, and that replay and rebuild repeat it.
**Predecessor:** [`ldatm-measurement-baseline.spec.md`](ldatm-measurement-baseline.spec.md) (AC-MB1 fail-closed oracle, AC-MB4 observed window, AC-MB5.4 no-progress bound). [`ldatm-pipeline-hardening.spec.md`](ldatm-pipeline-hardening.spec.md) AC-H1 stays in force and is tightened where §2 says so. [`ldatm-pipeline-skills.spec.md`](ldatm-pipeline-skills.spec.md) AC-0, AC-3, and CQ-H1 stay in force.
**Handoff:** [`../plans/ldatm-author-observe-act.handoff.md`](../plans/ldatm-author-observe-act.handoff.md).
**Evidence:** `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md` (the model counts AC-MB5.4 strikes; the model types `author-meta` clocks). `tooling/ldatm-skills-bundle/_ldatm/resolve_studio.py` `resolve_point_on_tree` (hidden nodes consume id and text uniqueness; `visible="false"` is not a hit target). `intake_form.py` `_boot_ios_session` (same WDA and `no_reset` capabilities, then `quit()`, so `provision.session_id` is not a live authoring session). `replay_runtime.py` `outcome_of` / `evidence_gaps` / `honest`. Eval failure F04, fixed under recount F04-1 by author-skill rule 4 ("the success signal marks the finished state"); the residual the owner closed was a verdict that disagreed with the run. ADR 0020 rule 1 (lean source that drops `visible` and caps depth) is Proposed and is not adopted here (§5).
**Governance (`AGENTS.md` / ADR 0018 G1 & G3):** OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data, no held task. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. `tooling/ldatm-authoring-skill/` stays byte-frozen. The `tooling/ldatm-skills-bundle/ldatm-*` skills and `_ldatm/` helpers are in scope. Token and cost tracking stays dropped.

Two id spaces from the handoff stay distinct. **Dir-D0, Dir-D1, Dir-D4** are the work packages. **Leaf-D3, Leaf-D4, Leaf-D5, Leaf-D6, Leaf-D7, Leaf-D9, Leaf-P4, Leaf-P5** are the pyramid slices those packages contain. Leaf-P2 (which candidate, and which finished-state query, the prose means) stays model-owned.

---

## 1. Problem and goal

Stage 3 spends its wall-clock re-emitting session, page-source, and settle boilerplate, and the only records of that time are clocks the model types. AC-MB4 exists because those clocks are not a measurement. AC-MB5.4's 3-strike / 8-minute bound is real only as a `failure_reason` prefix the model writes. A faster loop that commits a toast or a still-spinning screen would mint a PASS that AC-H1 and F04 already reject.

**Goal:** one deterministic, zero-model helper owns session attach, the uniqueness table, one action plus settle, the no-progress bound, and the author-meta clocks. The model may commit only a candidate the latest table marks unique. Finished-state fields are required when the run claims completion, and replay stays fail-closed when they are absent. Phase metrics are helper-owned so a later Dir-D5 decision can be sized from this baseline.

---

## 2. Acceptance criteria (EARS — failure paths first)

The helper entry point is `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py`, subcommands `observe`, `act`, and `finalize` (`CQ-OA1` signed). Run-folder artifacts below are written only under the subjects workspace.

### AC-OA0 — No regression (Ubiquitous)

- **AC-OA0.1.** `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` and `python3 tooling/skill-sync/skill_sync.py check` MUST exit `0` after every task. The new helper's selftest MUST run as part of `run_selftests.py`. No run artifact, `.env`, page source, or `__pycache__` enters this repository. `tooling/ldatm-authoring-skill/` stays byte-identical. Held boards stay unstarted.
- **AC-OA0.2.** `resolve_studio.py`'s existing selftest MUST still pass. On its fixture XML, a hidden twin still makes the visible twin's id non-unique, and `value` is still the field contents rather than a locator.
- **AC-OA0.3.** `report_build.authoring_window` MUST keep ignoring `author-meta.started_at`, `finished_at`, and `duration_s` (AC-MB4.5). Helper stamps are additive. They do not become the verdict window.
- **AC-OA0.4.** Existing `evidence_gaps` codes keep their meaning. The one added code (AC-OA6.4) applies only when `completion_claim` is true.

### AC-OA1 — The no-progress bound is mechanical (Dir-D0, Leaf-D6)

This revises the last sentence of AC-MB5.4. The thresholds and the resolve-studio exception stay. The authoring agent is no longer the counter.

- **AC-OA1.1 (IF-THEN, strikes).** IF the helper has appended 3 `act` records for one `step_index` with `committed` false since the previous committed record for that index (or since the start of the run), THEN the next `observe` or `act` for that run MUST exit non-zero, append nothing further, and the stop record MUST be written by the helper.
- **AC-OA1.2 (IF-THEN, step clock).** IF the earliest helper `started_at` for that `step_index` is 8 minutes or more before the helper's current UTC time and that index has no committed record, THEN the same stop MUST fire. An unparseable stamp, a stamp with no UTC offset, or an end earlier than the start MUST fire the stop. It MUST NOT reset the clock.
- **AC-OA1.3 (IF-THEN, stage cap).** IF the earliest helper `started_at` in the run is `policies.stop_loss_minutes` or more ago (default 60 when the policy is absent), THEN the same stop MUST fire for the whole run. `policies.stop_loss_usd` stays unenforced.
- **AC-OA1.4 (IF-THEN, which stop).** IF AC-OA1.1, AC-OA1.2, or AC-OA1.3 fires AND `policies.on_unlocated_step` is `resolve_studio` AND `navigation-trace.json` has no step with that `step_index`, THEN the helper MUST exit non-zero with reason beginning `resolve_studio:` and MUST NOT set `author-meta.status`. OTHERWISE the helper MUST write `author-meta.json` with `status` `attempted_and_failed` and `failure_reason` beginning `no_progress:`.
- **AC-OA1.5 (WHILE, latched).** WHILE a `no_progress:` author-meta exists for the run, every later helper invocation MUST exit non-zero and MUST NOT append a committed step.
- **AC-OA1.6 (Ubiquitous, what counts).** An `observe` record starts the step clock and does not increment the strike count. An `act` that commits resets the strike count for that index. The count and the clock are derived from `author-steps.jsonl` (CQ-OA2). A caller that advances `step_index` to escape AC-OA1.1 still faces AC-OA1.3.

### AC-OA2 — Finalize owns the measurement fields (Dir-D0, Leaf-D9)

- **AC-OA2.1 (IF-THEN, caller clocks are discarded).** IF a caller passes `started_at`, `finished_at`, `duration_s`, `runtime_sha256`, or `rung_counts` into `finalize`, THEN those arguments MUST NOT appear in `author-meta.json`. The helper computes them.
- **AC-OA2.2 (WHEN, stamps).** WHEN `finalize` succeeds, `started_at` MUST be the earliest helper stamp in the run, `finished_at` MUST be the finalize stamp, both MUST be ISO-8601 UTC with an offset, and `duration_s` MUST be the sum of the helper's monotonic `duration_s` values on the jsonl records. A missing jsonl MUST make `finalize` exit non-zero and MUST NOT write `duration_s` of 0.
- **AC-OA2.3 (WHEN, identity the helper can actually compute).** WHEN `finalize` succeeds, `runtime_sha256` MUST be the sha256 of the `replay_runtime.py` the helper copied into the run folder, and it MUST equal the sha256 of `tooling/ldatm-skills-bundle/_ldatm/replay_runtime.py`. `rung_counts` MUST be the counts of `authored_rung` on committed jsonl records, with exactly the keys `id`, `text`, `structural`, `offset+under-tap`, and `vision_crop`. An `authored_rung` outside that set MUST make `finalize` exit non-zero.
- **AC-OA2.4 (Ubiquitous, provenance marker).** The written author-meta MUST contain `stamped_by` = `author_observe_act` and `steps_sha256` equal to the sha256 of the jsonl bytes it summarized. `agent` and `model` MAY be caller-supplied and MUST be `null` when omitted. The helper MUST NOT read a coding-agent transcript or store to fill them.
- **AC-OA2.5 (IF-THEN, script rejects the helper).** IF the emitted script's text imports `author_observe_act` or names that module, THEN `finalize` MUST exit non-zero and MUST NOT set `status` to `authored`. The replay script stays a flat file that imports `replay_runtime` (CQ-H1). Appium and the standard library remain allowed imports.

### AC-OA3 — Session attach reads intake and does not reinstall (Dir-D1, Leaf-D3)

- **AC-OA3.1 (IF-THEN, no approved intake).** IF `intake.json` is missing or `provision.status` is not `ready`, THEN `observe` and `act` MUST exit non-zero and MUST NOT create a session.
- **AC-OA3.2 (IF-THEN, dead provision session).** IF `provision.session_id` does not answer, THEN the helper MUST NOT treat it as the authoring session. It MUST boot at most one session for the run, using the same capability set as `_boot_ios_session` (`use_prebuilt_wda`, `use_new_wda` false, `no_reset` true, app path and udid from `intake.json`), and it MUST leave that session open. It MUST NOT call the reset script, MUST NOT delete the app, and MUST NOT set an auto-accept or extra permission capability.
- **AC-OA3.3 (WHEN, reuse).** WHEN `author-session.json` in the run folder names a session that still answers, `observe` and `act` MUST use that session and MUST NOT boot another. The file is helper-owned and holds `session_id` and `appium_url` only.
- **AC-OA3.4 (WHERE, android).** WHERE `target.platform` is `android`, the helper MUST exit non-zero with a named deferred status and MUST NOT run the iOS boot probe (AC-H6).
- **AC-OA3.5 (Ubiquitous, secrets and process model).** Each invocation is a separate process (CQ-OA3). The helper MUST NOT print `.env` values or put a secret on argv. A typed value is either a non-secret `--text` or a `--text-env KEY` read inside the process from `credentials.env_path`. An argv item that matches `schema_check`'s secret-like check MUST be refused. The jsonl stores `text_input_redacted` = `[typed]` and never the characters. No logged-in session blob is read or written.

### AC-OA4 — Observe returns a uniqueness table and refuses an invented selector (Dir-D1, Leaf-D4)

- **AC-OA4.1 (IF-THEN, unsafe snapshot settings).** IF an invocation would fetch source with `useFirstMatch`, `snapshotMaxDepth`, or `snapshotMaxChildren` set, THEN it MUST refuse before the fetch. The source used for the table MUST still carry `visible`, `name`, `resource-id`, `label`, `text`, and bounds. Other attributes MAY be excluded. A fetch that omits one of the required attributes MUST be treated as a failed observe, not as an empty screen.
- **AC-OA4.2 (Ubiquitous, one counter).** Id and text uniqueness MUST be computed by the same functions `resolve_point_on_tree` uses after this change. A hidden node increments the count and is not itself a candidate row. A visible node whose id or text count is greater than 1 is `ambiguous` on that rung. `label` / `text` is the accessible name; `value` is not a locator.
- **AC-OA4.3 (WHEN, the table).** WHEN `observe` succeeds, it MUST write the page source under the run folder and append one jsonl record with `phase` `observe`, UTC `started_at`, monotonic `duration_s`, `page_source_s`, `candidate_count`, and `ambiguous_count`. Each candidate row MUST have `candidate_id` (unique within that response), `type`, `node_id`, `text`, `visible` true, bounds, per-rung state `unique` | `ambiguous` | `absent` for `id`, `text`, `structural`, and `offset+under-tap`, and the match counts that produced those states. `strongest_unique` is the highest rung in ladder order that is `unique`, or null.
- **AC-OA4.4 (IF-THEN, invented selector).** IF `act` names a `candidate_id` or a rung that the latest `observe` for that `step_index` does not mark `unique`, THEN `act` MUST NOT perform the gesture, MUST append `committed` false, and that record counts toward AC-OA1.1.
- **AC-OA4.5 (IF-THEN, stronger rung available).** IF the chosen row's `strongest_unique` is a higher rung than the rung the caller asked to commit, THEN `act` MUST refuse as in AC-OA4.4. `offset+under-tap` is committable only when `id`, `text`, and `structural` are not `unique` for that row. `vision_crop` is committable only when those four are not `unique`. This helper does not run an OCR or icon matcher; a vision commit records the rung and the crop path the caller supplies only after that miss, and a vision commit while a stronger rung is unique MUST be refused.
- **AC-OA4.6 (Ubiquitous, structural parity).** The structural rung for a node MUST follow the parent, child type, and index rule already in `resolve_point_on_tree`, including that a container id does not replace a duplicate child.

### AC-OA5 — Act is one gesture plus a bounded settle (Dir-D1, Leaf-D5)

- **AC-OA5.1 (Ubiquitous, one gesture).** One `act` performs one `tap`, one `type`, or one `scroll`, then settle. A second gesture in the same invocation MUST be refused.
- **AC-OA5.2 (IF-THEN, settle does not end early).** IF `min_polls` is 2 and the authored rung is unique on poll 1 and not unique on poll 2, THEN the helper MUST NOT commit on poll 1. The default when the caller omits the flags is `min_polls` 2 and `deadline_s` 15. Both values MUST be recorded on the act line. They are policy defaults, not a measured settle time.
- **AC-OA5.3 (IF-THEN, deadline).** IF the deadline elapses before the authored rung has been unique on `min_polls` completed polls, THEN the record MUST have `deadline_hit` true, `committed` false, `polls_completed` equal to the polls that finished, and `settle_wait_s` equal to the monotonic wait. No gesture is retried inside the same `act`.
- **AC-OA5.4 (IF-THEN, offset must not satisfy a stronger authored rung).** IF `authored_rung` is `id`, `text`, or `structural`, THEN a unique `offset+under-tap` hit during settle MUST NOT set `committed` true. Success is the authored rung becoming unique.
- **AC-OA5.5 (WHEN, commit).** WHEN settle meets AC-OA5.2, the helper MUST append one `act` record with `committed` true, `candidate_id`, `authored_rung`, `match_count`, `polls_completed`, `settle_wait_s`, `deadline_hit` false, and the phase stamps from AC-OA4.3's clock rules. The gesture uses the bounds of the committed row from a source fetched at act time. If that refetch no longer marks the rung unique, the helper MUST NOT gesture and MUST record `committed` false.
- **AC-OA5.6 (WHEN, a scroll; amended 2026-12-13).** WHEN the gesture is `scroll`, the helper MUST make one upward drag over the part of the row the screen shows, from three quarters down to one quarter down, and hold it still at the end. It shows what lies below.
  - IF that part is under a third of the screen high, THEN no gesture is made, `committed` is false, and the helper prints why.
  - A scroll moves its own row and can rename it. So it settles when `min_polls` reads in a row show the same rows, with `settle_outcome` `present`. This replaces AC-OA5.2 and AC-OA5.5's test for a scroll only.
  - Replay and rebuild MUST make the same drag.

### AC-OA6 — Finished-state claims are linted, and replay stays fail-closed (Dir-D4, Leaf-P4, Leaf-P5, Leaf-D7 fields)

Leaf-P2 stays the model's: the helper does not decide which on-screen string the prose means. It checks that the pair the model declared was in the table, and replay checks that the pair actually held.

- **AC-OA6.1 (IF-THEN, completion claim missing its pair).** IF a committed record has `completion_claim` true and lacks either of these, THEN `finalize` MUST exit non-zero and MUST NOT set `status` to `authored`:
  - a `finished_query` that is a unique row on that step's after-tap observe, and is not a row on the observe the act was chosen from;
  - an `in_progress_query` that is a row on the observe the act was chosen from, or on an observe between the act and the after-tap observe, and is not a row on the after-tap observe. It may be unique or ambiguous: a spinner need not be unique to be negated.

  The after-tap observe is the latest `observe` row in `author-steps.jsonl` after the step's committed act and before the next committed act. For the last committed act, it is the latest `observe` row after it. A claim with no after-tap observe has no valid pair. Amended 2026-12-08 (author-agent `CQ-AA16`). Both queries used to be rows on the observe the act was chosen from, and a row shown only after the operation can never be on that observe.
- **AC-OA6.2 (IF-THEN, collection claim).** IF a committed record has `expected_count` set, THEN it MUST also carry `end_state_block_query` chosen from that observe. A missing block query MUST fail `finalize` as in AC-OA6.1. The replay contract for the count stays AC-H1.2 (`end_state_block_present` and `end_state_image_cells` >= N).
- **AC-OA6.3 (IF-THEN, server descriptor).** IF a committed record has `server_check` absent while `completion_claim` is true and the caller also set `write_claim` true, THEN `finalize` MUST refuse as in AC-OA6.1. WHEN the caller sets `server_check` to `not_checked`, the helper MUST record that string and MUST NOT substitute true or false. A descriptor that contains secret-like content MUST be refused. The helper MUST NOT open a database connection or put a password on argv. The replay script's write gate stays `outcome_of` (a write step with `post_created` not true fails).
- **AC-OA6.4 (IF-THEN, replay gap).** IF `evidence["completion_claim"]` is true and `evidence["in_progress_negation"]` is not true, THEN `evidence_gaps` MUST include `no_in_progress_negation`, and `outcome_of` MUST treat it as a gap under AC-MB1.1 (a would-be pass, `pass_with_deviation`, or `amber` becomes `fail`). A record with `completion_claim` absent or false MUST NOT gain this code. `success_signal_observed` stays false when the declared in-progress query is still present at the end of the wait, which already fails AC-H1.1.
- **AC-OA6.5 (Ubiquitous, skill checklist).** `ldatm-author` skill prose MUST state the AC-OA6.1 pair, named in `author-plan.json` after an observe of the screen the tap leads to (author-agent `CQ-AA16`), the AC-H1.2 collection rule, the AC-OA6.3 honest server field, and the rule that the model commits a `candidate_id` from the latest observe. The prose MUST tell the agent to call the helper for observe, act, and finalize, and that a helper `no_progress:` or `resolve_studio:` result ends the stage.

### AC-OA7 — Helper-owned metrics, and the scoreboard is computed (measurement)

- **AC-OA7.1 (IF-THEN, nothing invented).** IF `author-steps.jsonl` is missing, unreadable, or its sha256 differs from `author-meta.steps_sha256`, THEN `measure_authoring` MUST return phase fields as `null` and `phases_status` `not_recorded`. It MUST NOT substitute `author-meta.duration_s` or 0.
- **AC-OA7.2 (WHEN, one run).** WHEN the jsonl and the stamped author-meta agree, `measure_authoring(run_dir)` MUST return, from the jsonl only: per-phase `duration_s` sums for `observe`, `act`, and `settle` (settle is the `settle_wait_s` sum); `candidate_count` and `ambiguous_count` sums; `page_source_s` sum; `polls_completed` sum; `deadline_hit` count; and, on each committed record's echo in the summary, `candidate_id`, `authored_rung`, and `match_count`. From the script file: `script_loc` (line count) and `replay_imports_author_helper` (boolean). From `verdict.json` when present: `evidence_gaps`, and `terminal_signal_defined` as the verdict already projects it. A missing verdict leaves those keys `null`.
- **AC-OA7.3 (Ubiquitous, window stays AC-MB4).** The official authoring seconds in any batch figure MUST be `verdict.json.authoring_window` when its status is `ok`. Phase sums are a breakdown inside that window, not a second clock.
- **AC-OA7.4 (WHEN, batch driver).** WHEN a results note states a batch figure for this spec, the figure MUST equal a zero-model driver that calls `measure_authoring` on each run folder. The driver lives in the subjects workspace, outside this repository. The note cites its sha256 and tags every figure indicative. A figure with no driver output MUST be omitted.
- **AC-OA7.5 (IF-THEN, which runs count as the delta).** IF the comparison is the official before/after delta, THEN the after side MUST be a fresh batch: the same prose tests as the named before batch, `run_profile` `single`, one Glance approval, skill tree clean, helpers at a committed revision (the AC-MB0.2 rule). Script-line counts MAY be backfilled onto older scripts and MUST be tagged `backfill`. Phase clocks, candidate counts, and settle polls on a run with `phases_status` `not_recorded` MUST stay `not_recorded` and MUST NOT enter the official delta (CQ-OA5).

---

## 3. Decision rules (written before any new batch)

No rule here sets a wall-clock target. Research percentages in the handoff and the canvases are estimates and are not acceptance thresholds.

| Rule | Measurement | Decision |
|---|---|---|
| **DR-OA1** | Official delta: AC-MB4 seconds, earned-PASS count (verdict `PASS`), and the share of runs whose helper `failure_reason` begins `no_progress:`, on a fresh batch that passes AC-OA7.5. Evaluated only when at least 5 runs have an `ok` window; otherwise `not evaluated`. | Recorded. It does not by itself open Dir-D5, Dir-D2, Dir-D3, or Dir-D6. A later ADR is the only place those directions reopen. |
| **DR-OA2** | `no_in_progress_negation` and `no_terminal_signal` counts on that batch's verdicts. | A non-zero count is a finished-state miss to repair in the skill prose or the lint before any speed work continues. It is not a pass. |

---

## 4. Traceability

| Direction / leaf | AC | Tasks |
|---|---|---|
| Dir-D0 Leaf-D6 mechanical breaker | AC-OA1 | OA30 |
| Dir-D0 Leaf-D9 helper stamps | AC-OA2 | OA31 |
| Dir-D1 Leaf-D3 session attach | AC-OA3 | OA11, OA22 |
| Dir-D1 Leaf-D4 candidate table | AC-OA4 | OA10, OA20, OA21 |
| Dir-D1 Leaf-D5 act and settle | AC-OA5 | OA21 |
| Dir-D4 Leaf-P4, Leaf-P5, Leaf-D7 fields | AC-OA6 | OA31, OA40, OA50 |
| Measurement for a later Dir-D5 | AC-OA7, DR-OA1, DR-OA2 | OA32, OA60, OA61 |
| Gates | AC-OA0 | OA00, OA10, OA40, OA90 |

---

## 5. Non-goals, and the one new abstraction

**Out of scope until a later replan:** Dir-D2 (reason-then-serialize compiler), Dir-D3 (hash-pinned login and carry-forward), Dir-D5 (shared versioned step engine), Dir-D6 (local ranker). No POM or Screenplay emit, no session-blob restore, no semantic accept for carry-forward. No token, cost, transcript, or model-versus-shell split. No new third-party dependency. No edit under `tooling/ldatm-authoring-skill/`. No second human gate. The helper does not become the replay runner: replay stays the flat script plus `replay_runtime` (AC-OA2.5, CQ-H1).

**ADR 0020 rule 1 is not adopted.** That rule's lean source drops `visible` and caps depth. The shipped counter needs `visible` and counts hidden twins (AC-OA0.2, AC-OA4.2). Taking the lean source would change what "unique" means. That change is an ADR if anyone reopens it. This spec does not raise one.

**No other ADR.** Nothing here changes a decision of ADR 0018, 0019, or 0020, and Dir-D5 is the Ask-first widening that would relate 0016 and 0020. It stays closed.

**One new abstraction (G1).** A single ladder-index module under `_ldatm/`, called by `resolve_studio.py` and by the helper.

| | |
|---|---|
| What it buys | Authoring and the resolve studio cannot drift apart on "this id is unique". One characterization test (the existing studio fixture) locks both. |
| Simpler option considered | Copy the counting loops into the new CLI. It is fewer edits on day one and two definitions of uniqueness by the next change. |
| Larger option rejected for this package | A shared step engine that also replays (Dir-D5). It needs this baseline's measurements and its own ADR. |

Single-responsibility split, in one sentence: the helper owns attach, the table, the gesture, settle, the breaker, and the stamps; the model owns which unique row matches the prose and which pair is the finished state. The replay oracle owns whether that pair held.

**Residual the helper does not close.** A model can declare `completion_claim` false on a prose test that does complete, and it can pick a unique row that is the wrong control. Both remain Leaf-P2. AC-MB1 still fails a pass that has no terminal signal. AC-OA6.5 makes the false declaration a skill-prose miss. F04's "FAIL although the app behaved" direction is unchanged and is not claimed fixed by this spec.

---

## 6. Clarify — signed

`CQ-OA1..CQ-OA5` were answered on 2026-12-03, each with the recommended option. **SPEC-OK given 2026-12-03.** AC-OA6.1 and AC-OA6.5 were amended on 2026-12-08 under the Author agent spec's `CQ-AA16`, which the owner signed. The owner gave that amendment SPEC-OK on 2026-12-08.

- **CQ-OA1 — Helper surface.** **Signed 2026-12-03:** one CLI, `author_observe_act.py`, subcommands `observe`, `act`, and `finalize`.
- **CQ-OA2 — Step record.** **Signed 2026-12-03:** append-only `author-steps.jsonl` in the run folder, plus the thin summary `finalize` writes into `author-meta.json`. AC-OA1 derives strikes and clocks from the jsonl.
- **CQ-OA3 — Session lifetime.** **Signed 2026-12-03:** each invocation is a separate process. It reattaches using `author-session.json` and boots at most one session for the run (AC-OA3). No authoring-session daemon.
- **CQ-OA4 — Where the finished-state pair is enforced.** **Signed 2026-12-03:** skill prose checklist and `finalize` refuses an incomplete completion claim (AC-OA6.1, AC-OA6.5). The lint cannot see a claim the model never flags (§5 residual). Replay still fails a pass that has no terminal signal.
- **CQ-OA5 — Official delta.** **Signed 2026-12-03:** a fresh like-for-like batch is the official delta (AC-OA7.5). Offline backfill is limited to script-surface counts, tagged `backfill`. Phase clocks on runs the helper never wrote stay `not_recorded`.
