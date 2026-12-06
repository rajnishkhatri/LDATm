---
type: plan
title: 'Plan: ldatm-author observe/act helper, finished-state contract, helper-owned metrics'
description: >-
  Architecture and file-level plan for the SPEC-OK light spec
  ldatm-author-observe-act. Least machinery that satisfies AC-OA0..AC-OA7.
  No task list yet. No ADR.
tags: [sdd, plan, mobile-test-automation, ldatm-skills, authoring]
---

# Plan: `ldatm-author` observe/act + finished-state

**Status: PLAN-OK 2026-12-03.** Law: [`../specs/ldatm-author-observe-act.spec.md`](../specs/ldatm-author-observe-act.spec.md) (SPEC-OK the same day; `CQ-OA1..CQ-OA5` signed). Handoff: [`ldatm-author-observe-act.handoff.md`](ldatm-author-observe-act.handoff.md). Tasks: [`ldatm-author-observe-act.tasks.md`](ldatm-author-observe-act.tasks.md).

Binding constitution is `.cursor/rules/architecture-principles.mdc`. This workspace has no separate eight-invariant checklist (`methodology_source` is `<none>`). The check below uses the principles that rule names: single responsibility, dependency inversion, open/closed, testability, security, maintainability. `check_gate` is `python3 tooling/skill-sync/skill_sync.py check`. `test_gate` is `<none>`; the practical regression gate remains `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`.

---

## 1. Design choices (least machinery that satisfies the criteria)

| Choice | What it buys | Simpler option considered, and what it loses |
|---|---|---|
| One ladder-index module. `resolve_studio.py` keeps hit-testing and calls the module for id/text counts, visibility, and the structural locator. The helper's candidate table calls the same functions. | AC-OA4.2 and AC-OA4.6 stay one definition. The existing studio selftest is the characterization lock (AC-OA0.2). | Copying the counting loops into the helper. Fewer moves on day one, two definitions of "unique" on the next edit. |
| The table, settle, breaker, finalize lint, and `measure_authoring` are pure functions. The CLI is an argv wrapper over them. Fixture XML and a fake clock drive the selftest. | Every AC except the live HTTP attach is testable with no simulator and no new dependency. | Shelling a live session inside `run_selftests.py`. The gate would depend on a booted device and would flap. |
| Per-invoke process, `author-session.json`, at most one boot (CQ-OA3). Boot uses a capability dict shared with `_boot_ios_session` and does not quit. The provision probe still quits, so `provision.session_id` stays a dead id. | Matches the signed process model. One definition of `use_prebuilt_wda`, `use_new_wda` false, and `no_reset` true (AC-OA3.2). | Importing nothing and duplicating the four flags. The next WDA change updates one call site and leaves the other behind. A daemon is the signed-off larger option and is out of the plan. |
| Append-only `author-steps.jsonl`. Candidate rows live on the observe line. `steps_sha256` is the hash of that file. | Strikes, clocks, and the lint input survive process exit (CQ-OA2). One hash covers the summary. | A rewritten `author-meta.json` as the only log. A later write replaces the strike history. A sidecar JSON per observe adds a second file to hash. |
| `finalize` overwrites clocks, `runtime_sha256`, and `rung_counts`, and writes `stamped_by`. `report_build.authoring_window` is not edited. | AC-MB4.5 stays true (AC-OA0.3). Model-typed clocks cannot become the scoreboard. | Teaching the verdict to trust helper stamps. That reopens the trust problem AC-MB4 closed, one level down. |
| Finished-state lint at `finalize`, plus one new gap `no_in_progress_negation` when `completion_claim` is true (CQ-OA4). `report_build._pass_claim_gaps` learns the same code for pass claims only. | A flagged claim without the pair cannot be `status: authored`. A replay that still claims pass is overridden the way AC-MB1.5 already overrides `no_terminal_signal`. Old runs have no `completion_claim`, so their results stay put (AC-OA0.4). | Prose only. That is the AC-MB5.4 failure mode this package is closing. Re-deriving the gap for `amber` rows in the report would widen `_pass_claim_gaps` past its current pass-claim scope; `outcome_of` already closes amber. |
| Official delta is a fresh batch. The in-repo deliverable is `measure_authoring`. The driver script and the batch stay in the subjects workspace (AC-OA7.4, CQ-OA5). | Figures have a tested function behind them. This repository never gains run artifacts. | Computing the delta by hand in the results note. AC-MB7.7 already forbids that. |
| Default settle is `min_polls` 2 and `deadline_s` 15, stored as named constants and copied onto the act line. | AC-OA5.2 is executable. A later change of the constant is a one-line policy edit, recorded per run, and needs no ADR. | Making the model pass the numbers every time. The sleep ceiling returns as soon as a caller picks a large deadline. The risk that 15 seconds is short on a slow snapshot is accepted because the line records `deadline_hit` and DR-OA1 does not treat a deadline as a pass. |
| Replay script must not import the helper (AC-OA2.5). `finalize` greps the script text for the module name. | Dir-D5 cannot land as an import slipped into the emitted file. | An AST import walker. It catches more spellings and is more code than the criterion asks for. |

No new library. HTTP stays `urllib`, as in `LiveBridge`. JSON, hashlib, and XML stay in the standard library. The iOS boot, when it runs, is a subprocess of the subjects venv's Python, the same interpreter `_boot_ios_session` already uses, so this helper does not import `appium`.

No ADR. Dir-D5 (shared replay engine), the ADR 0020 lean snapshot, and a `DeviceDriver` port are the Ask-first items, and this plan does not build them. The ladder-index module is the G1 abstraction already justified in the spec §5.

---

## 2. Component responsibilities

Single responsibility: each module owns one reason to change.

| Module | Owns | Does not own |
|---|---|---|
| `ladder_index.py` (new) | Visibility, id and text counts (hidden nodes count), structural locator for one element, candidate rows from an XML document | Hit-testing a point, HTTP, gestures, verdicts |
| `resolve_studio.py` | Point hit-test, crop, the studio HTTP server. Calls `ladder_index` for counts and the structural locator | Authoring strikes, author-meta |
| `author_observe_act.py` (new) | CLI `observe` / `act` / `finalize`; session file; one gesture; settle; breaker; finalize lint; `measure_authoring` | Which row the prose means (the model), whether the finished state held at replay |
| `intake_form.py` | `xcuitest_session_capabilities(target, wda_derived)` plus the existing probe, which still quits | Authoring reuse of that session |
| `replay_runtime.py` | `no_in_progress_negation` inside `evidence_gaps` / `outcome_of` | Fetching a tree |
| `report_build.py` | Pass-claim re-derivation of that one code in `_pass_claim_gaps` | Authoring clocks |
| `ldatm-author` skill prose | Checklist: call the helper, commit a `candidate_id`, declare the finished-state pair | Counting strikes |
| `ldatm-replay` skill prose | The gap-code list gains `no_in_progress_negation` | Authoring |

Dependency direction: `resolve_studio` and `author_observe_act` depend on `ladder_index`. Neither depends on the other. `author_observe_act` depends on `intake_form.xcuitest_session_capabilities` and on `schema_check._looks_secret` (or a function moved next to it if the private name is the wrong seam — the plan's task list should call the public secret check, extracting one if the leading underscore is the only export). The oracle does not depend on the helper. That is what keeps Dir-D5 out of the import graph.

Open/closed: a run with `completion_claim` absent exercises the existing gap list unchanged. The new code is an added branch, not a rewrite of `no_terminal_signal`.

---

## 3. Record shapes (single writer: the helper)

All of these live under the run folder in the subjects workspace. None are committed here.

**`author-session.json`** — `{session_id, appium_url}`. Written only after the session answers. If the file cannot be written, the helper quits that session before exiting, so an unrecorded session is not left up.

**`author-steps.jsonl`** — one JSON object per line.

Observe line: `phase` `observe`, `step_index`, `started_at` (ISO-8601 with offset), `duration_s` (monotonic), `page_source_s`, `candidate_count`, `ambiguous_count`, `page_source_path` (relative, under the run folder), `candidates[]` as AC-OA4.3 defines a row.

Act line: `phase` `act`, `step_index`, the same clocks, `gesture` (`tap` | `type` | `scroll`), `candidate_id`, `authored_rung`, `match_count`, `committed`, `polls_completed`, `settle_wait_s`, `deadline_hit`, `min_polls`, `deadline_s`, and the optional claim fields `completion_claim`, `finished_query`, `in_progress_query`, `expected_count`, `end_state_block_query`, `write_claim`, `server_check`. Typed text is stored as `text_input_redacted` = `[typed]`.

**`author-meta.json`** — existing keys, with `started_at`, `finished_at`, `duration_s`, `runtime_sha256`, and `rung_counts` always helper-computed. Added keys: `stamped_by` = `author_observe_act`, `steps_sha256`. Caller-supplied `agent` and `model` pass through or are `null`. `failure_reason` is set only by the helper on the stop path.

Exit status, for one vocabulary in the tests. The spec's law is the reason prefix and a non-zero exit; the numbers are a plan choice:

| Exit | When |
|---|---|
| 0 | Success |
| 1 | Session, transport, or android-deferred |
| 2 | Contract refusal: secret-like argv, unsafe snapshot setting, invented selector, stronger-rung short-circuit, finalize lint, script imports the helper |
| 3 | `no_progress:` stop, including the stage cap |
| 4 | `resolve_studio:` redirect |

---

## 4. File-level touchpoints

Paths under `tooling/ldatm-skills-bundle/` unless noted.

| Path | Change | AC |
|---|---|---|
| `_ldatm/ladder_index.py` | **New.** Counts, structural locator, `candidate_table(xml)`. Stdlib only. | AC-OA4 |
| `_ldatm/resolve_studio.py` | Call the module. Hit-test and the fixture selftest stay. | AC-OA0.2, AC-OA4.2, AC-OA4.6 |
| `_ldatm/author_observe_act.py` | **New.** CLI and the pure functions. Selftest on the studio fixture XML and a fake clock. | AC-OA1..OA3, AC-OA5, AC-OA6.1..6.3, AC-OA7 |
| `_ldatm/intake_form.py` | Extract `xcuitest_session_capabilities`. Probe still quits and its selftest stays green. | AC-OA3.2 |
| `_ldatm/replay_runtime.py` | One gap branch plus selftest cases: claim true without negation fails; claim absent does not add the code. | AC-OA6.4, AC-OA0.4 |
| `_ldatm/report_build.py` | `_pass_claim_gaps` adds `no_in_progress_negation` for a pass claim. `authoring_window` untouched. | AC-OA6.4, AC-OA0.3 |
| `_ldatm/run_selftests.py` | `HELPERS` gains `ladder_index.py` and `author_observe_act.py`. | AC-OA0.1 |
| `ldatm-author/SKILL.md` | Helper loop, candidate commit, finished-state pair, server `not_checked`, stop on helper reasons. Revise the AC-MB5.4 sentence that says the agent counts. | AC-OA6.5, AC-OA1 |
| `ldatm-replay/SKILL.md` | Gap-code list gains `no_in_progress_negation`, conditional on `completion_claim`. | AC-OA6.4 |
| `.cursor/skills/ldatm-*` and `.claude/skills/ldatm-*` | Not edited by hand. `python3 tooling/skill-sync/skill_sync.py fix` then `check`. | AC-OA0.1 |
| Subjects workspace | Later, on a clean `main`: the batch driver and a fresh batch. Not a file in this repository. | AC-OA7.4, AC-OA7.5 |

`schema_check.py` gains a callable secret check only if the helper cannot already call the existing one without importing a private name. No new `author-meta` JSON Schema: the helper selftest is the checker, and there is no schema file for author-meta today.

`tooling/ldatm-authoring-skill/` is not a touchpoint.

---

## 5. Order, and what may run in parallel

```text
ladder extract ──► helper CLI (observe, act, settle, session, breaker, finalize, measure)
oracle gap (replay_runtime + report_build) ──► independent of the ladder
both done ──► skill prose + skill_sync
merged to a clean tree ──► subjects driver and the fresh batch
```

The oracle lane and the ladder extract share no file, so they may proceed at the same time. The helper CLI waits on the ladder extract. Skill prose waits on the CLI flags the selftest already calls, so the checklist names real arguments. The batch waits on a committed skill tree (the AC-MB0.2 rule applied to this package): a live run from a half-edited checkout would stamp `skill_tree.dirty` and could not enter the official delta.

**One branch. No second worktree in the default plan.** The 2026-11-19 baseline board measured a worktree at about 47 MB and the gates at a few seconds. The reason to skip a second worktree here is the batch rule above, not the disk cost: device work starts only after the helpers are on the clean tree, and until then one branch can hold both the oracle lane and the helper lane. A second session may take the oracle files only (`replay_runtime.py`, `report_build.py`, `ldatm-replay/SKILL.md`) if the owner asks for it. It must not take `resolve_studio.py` or the new helper.

**Serial for a mechanical reason:** anything that boots the one simulator. The selftests do not. The fresh batch does, and it cannot overlap another Appium user of that simulator.

---

## 6. Migration

Existing run folders stay valid. They have no `author-steps.jsonl` and no `completion_claim`, so `measure_authoring` returns `phases_status` `not_recorded` and `evidence_gaps` does not grow the new code. No backfill of phase clocks (CQ-OA5). Script line counts may be computed later and tagged `backfill`.

`resolve_point_on_tree`'s results on the current fixture must be unchanged after the extract. That fixture is the only tree the new selftests add, and it is already in `resolve_studio.py`. No captured page source is added to this repository.

Provision's external behavior is unchanged: it still boots, records `session_id`, and quits. Authoring no longer treats that id as live.

---

## 7. Risks the plan accepts

| Risk | Why it is accepted | Where it shows up |
|---|---|---|
| The model never sets `completion_claim` | Leaf-P2. The lint cannot see an unflagged claim. AC-MB1 still fails a pass with no terminal signal. | Spec §5 residual. DR-OA2 counts the gaps that do get flagged. |
| The model picks the wrong unique row | The table proves the row existed. It does not prove it is the control the prose named. | Same residual. |
| `deadline_s` 15 is short for a slow source fetch | The constant is policy. The act line records `deadline_hit`. Changing it does not reopen the spec. | AC-OA5.2 |
| `steps_sha256` covers a line that embeds the candidate table | One hash, long lines on a large tree. A second file would be a new writer. | §1 jsonl choice |
| Report does not re-derive the new gap on an `amber` claim | `_pass_claim_gaps` already ignores amber. `outcome_of` does not. Widening the report is a different change. | §1 lint row |
| Advancing `step_index` dodges the 3-strike count | The stage cap still fires (AC-OA1.6). | AC-OA1.3 |

---

## 8. Constitution check

| Principle | How this plan applies it |
|---|---|
| Single responsibility | §2. The model, the helper, and the oracle change for different reasons. |
| Dependency inversion | Studio and helper both depend on `ladder_index`. The replay oracle does not depend on the authoring CLI. |
| Open/closed | New gap is conditional. Existing codes and the authoring window stay. |
| Testability | Pure functions, fixture XML, fake clock. The device batch is the only live proof, and it is outside the selftest gate. |
| Security | Secret-like argv refused. Typed secrets come from `env_path` by key name. No secret in the jsonl. No new human gate, so the Glance token binding is untouched. |
| Maintainability | One uniqueness definition. One capability dict. Skill copies are generated by `skill_sync`, not edited in two projections. |

Interface segregation shows up as three subcommands rather than one call that observes, acts, and finalizes. A caller that only finalizes does not open a session.

No style change: this stays one process on one machine, talking to Appium on localhost. No new service boundary, so there is no new consistency or partition choice.

---

## 9. What PLAN-OK unlocks

The task list `docs/sdd/plans/ldatm-author-observe-act.tasks.md`, with file-level tasks, dependency and parallel markers from §5, and one pass/fail check per task mapped to the AC ids. Suggested id prefix `OA`, disjoint from `P`, `H`, `MB`, `T`, `A`, and `R`.

Implementation does not start at PLAN-OK. It starts after the task list is signed and the Stage-4 analyze pass is clean.
