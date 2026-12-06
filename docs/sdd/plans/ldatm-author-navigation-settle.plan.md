---
type: plan
title: 'Plan: commit a navigation tap when the authored control leaves a visible screen'
description: >-
  Architecture and file-level plan for the SPEC-OK light spec
  ldatm-author-navigation-settle. Least machinery that satisfies AC-NS0..AC-NS2.
  No ADR. Tasks are in the sibling tasks file.
tags: [sdd, plan, mobile-test-automation, ldatm-skills, authoring]
---

# Plan: navigation settle

**Status: PLAN-OK 2026-12-05.** Law: [`../specs/ldatm-author-navigation-settle.spec.md`](../specs/ldatm-author-navigation-settle.spec.md) (SPEC-OK the same day; `CQ-NS1` signed as recommended). Tasks: [`ldatm-author-navigation-settle.tasks.md`](ldatm-author-navigation-settle.tasks.md).

Binding constitution is `.cursor/rules/architecture-principles.mdc`. This workspace has no separate eight-invariant checklist (`methodology_source` is `<none>`). The check below uses the principles that rule names: single responsibility, dependency inversion, open/closed, testability, security, maintainability. `check_gate` is `python3 tooling/skill-sync/skill_sync.py check`. `test_gate` is `<none>`; the practical regression gate remains `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`.

No ADR. No new module. No edit under `tooling/ldatm-authoring-skill/`. No skill-prose edit, so `skill_sync` is a check and not a projection rewrite. The replay template's `_poll_unique` stays a presence poll. Dir-D5 and the ADR 0020 lean source stay off the board.

---

## 1. Design choices (least machinery that satisfies the criteria)

| Choice | What it buys | Simpler option considered, and what it loses |
|---|---|---|
| One private identity predicate inside `author_observe_act.py`. `_unique_on` and the absence counter both call it. Identity stays what the spec names: same `type` and `node_id`, or, when `node_id` is empty, the same bounds and text. The search stays on `candidate_table` rows, which are already the visible nodes. | One definition of "this is the authored node." A hidden node does not keep the identity present, because `_unique_on` already ignores it. | Copying the `node_id` / bounds / text test into the settle loop. The next identity edit updates one site and leaves the other on the old rule. |
| Absence is "no candidate row has that identity." A row that is present and not `unique` on the authored rung resets the absence run and does not increment the stay-unique count. The stay-unique count still only increments, the way AC-OA5.2 is implemented today. | A duplicate that is still on screen is not a navigation. The existing twin fixture stays an uncommitted settle. | Treating `_unique_on is None` as "the control left." The first poll where the label becomes ambiguous would commit `departed` and stamp a step that never left the screen. |
| `settle_outcome` is written only on a committed act: `present` or `departed`. An uncommitted act omits the key. | AC-NS1.5 fail-closed is a property of commits. Deadline and refusal lines keep the fields they have today. | Writing `settle_outcome: null` on every act. Every existing assertion that compares a refusal or a deadline line would have to grow a key the criteria do not ask for. |
| A `departed` commit stores `match_count` from the pre-tap refetch row (`live["match_counts"][authored_rung]`). `candidate_id` and `authored_rung` stay the arguments `run_act` already checked against that row. | Stamp joins the plan to the act on `candidate_id`, then looks that id up in the observe page source. The refetch proves the row. It does not rename it. `candidate_table` numbers rows `c0`, `c1`, … by visible order, so a refetch can assign the same node a different id. | Copying `live["candidate_id"]` onto the act. The plan, written from the observe table, would then disagree with the act and stamp would refuse the navigation this spec exists to save. |
| Stamp grows one refusal. When `settle_outcome` is `departed` and `match_count` is missing or null, `stamp` returns reason `match_count`, exit 2, and writes nothing. Selector recovery stays `_latest_observe` plus `_derive_selector` on that observe file. | AC-NS2.1 is the path stamp already uses for a `present` commit. AC-NS2.2 closes the hole where a `departed` line with no count would still emit a script. | A second page-source fetch after the gesture, or a destination-screen proof. That is the residual the spec leaves open, and it would make a successful navigation unstampable again. |
| The breaker is unchanged. `committed` true already zeroes strikes for that `step_index`. | A `departed` commit resets the count because it is a commit. An uncommitted act still increments it. | A second strike counter keyed by `settle_outcome`. Two definitions of "this step made progress." |
| No skill-prose edit. The author skill already says the agent calls the helper and does not reimplement settle. | The rejected `--navigation` flag has nowhere to be documented into existence. `skill_sync` has no new pair to project. | A sentence in `ldatm-author/SKILL.md` explaining `departed`. It teaches nothing the helper does not already decide, and it forces a projection rewrite the criteria do not require. |

No new library. No new file. `author_stamp.py` still does not import `author_observe_act`. The replay script still does not import the helper.

---

## 2. Component responsibilities

Single responsibility: settle policy stays in the helper that already owns the gesture. Stamp stays the only writer of `<slug>.py`.

| Module | Owns | Does not own |
|---|---|---|
| `author_observe_act.py` | The identity predicate, the absence run, `settle_outcome` on the act line, the existing breaker | Which row the prose means; reading a page source at stamp time; the replay presence poll |
| `author_stamp.py` | The `departed` + missing `match_count` refusal; selector recovery from the observe `page_source_path` | Deciding that a screen changed; fetching a source after the gesture |
| `ladder_index.py` | `candidate_table`, unchanged | Settle policy |
| `replay_runtime.py` and the stamp template | The existing `_poll_unique` presence poll | A departed outcome at replay |
| `ldatm-author` skill prose | Unchanged | A `--navigation` flag |

Dependency direction is unchanged. `author_observe_act` may import `author_stamp.lint_text`. Stamp does not import the helper. The oracle depends on neither.

Open/closed: a committed act without `settle_outcome` is not a successful settle under the helper selftest (AC-NS1.5). Stamp fixtures that predate the key have no `settle_outcome`; they stay valid `present`-shaped commits and are not refused for lacking the key. Only an explicit `departed` with no `match_count` is the new refusal. Predecessor specs `ldatm-author-observe-act.spec.md` and `ldatm-author-seam-a-carry-forward.spec.md` are not edited. AC-NS1.3 revises the opening condition of AC-OA5.3 in this spec, and the helper implements that revised condition.

---

## 3. Settle loop

`run_act` still refetches once, refuses when that source is not visible or the authored rung is not unique, and performs one gesture against `live["bounds"]` before any settle poll. The loop then tracks two counters.

`unique_polls` increments when `_unique_on` returns a row. It does not reset. That is AC-OA5.2 as the code implements it today.

`absent_run` increments when the source passes `source_carries_visible` and `_identity_present` is false. It resets to 0 when the poll is not a visible source, when the identity is present but the rung is not unique, and when the rung is unique. A fetch that is not a string still ends the loop without incrementing `polls_completed` and without counting as absence. A string that fails to parse is `source_carries_visible` false: it is a finished poll, it breaks the absence run, and it is not a departed commit.

The loop stops when `unique_polls` reaches `min_polls`, when `absent_run` reaches `min_polls`, when the monotonic deadline has elapsed before either streak, or when fetch returns a non-string. A poll that completes a streak and also crosses the deadline commits. The deadline does not override a streak that already finished. Defaults stay `min_polls` 2 and `deadline_s` 15.

| Outcome | Record |
|---|---|
| `unique_polls >= min_polls` | `committed` true, `deadline_hit` false, `settle_outcome` `present`, `match_count` from the last unique settle hit. `candidate_id` and `authored_rung` are the `run_act` arguments. |
| `absent_run >= min_polls` | `committed` true, `deadline_hit` false, `settle_outcome` `departed`, `match_count` from the pre-tap refetch row. Same `candidate_id` and `authored_rung`. `polls_completed` and `settle_wait_s` are the polls that finished and the monotonic wait, as on a `present` commit. |
| Deadline first, or the source sequence ends with neither streak | `committed` false, `match_count` null, no `settle_outcome`. `deadline_hit` true only when the deadline branch fired. `polls_completed` is the polls that finished. One gesture. |

`finish` gains `settle_outcome` as an optional field and writes it only when the value is `present` or `departed`.

---

## 4. Stamp

`_merge_steps` already loads the latest observe for the step and derives the selector from that file. That call is the AC-NS2.1 recovery. It does not open any other XML.

Before that derivation, when `act["settle_outcome"] == "departed"` and `match_count` is not in the act or its value is null, return reason `match_count`. `_refuse` already exits 2, prints one JSON object, and writes nothing. The existing refusal selftest asserts no `<slug>.py` and `status` not `authored`. The new case uses that same assertion. Stamp does not call `finalize` and does not set `status`.

A `departed` act with `match_count` 1 whose observe file still contains the authored row stamps the way a `present` act does. A second XML file in the run folder that lacks the node is not read. A `departed` act whose observe file cannot recover the rung keeps the existing `_derive_selector` refusal (`candidate` or `not_unique` or `page_source`).

The emitted script still resolves the pre-tap selector and still polls until that selector is unique. Replay does not learn `departed`.

---

## 5. File-level touchpoints

Paths under `tooling/ldatm-skills-bundle/` unless noted.

| Path | Change | AC |
|---|---|---|
| `_ldatm/author_observe_act.py` | Identity predicate shared with `_unique_on`. Settle counters in §3. Selftest fixtures below. The existing stay-unique assertion requires `settle_outcome` `present`. | AC-NS0.2, AC-NS0.3, AC-NS1, DR-NS1 |
| `_ldatm/author_stamp.py` | One refusal in `_merge_steps`. Selftest: `departed` stamps from the observe file; missing `match_count` refuses; a post-gesture XML is not required. | AC-NS2 |
| `_ldatm/run_selftests.py` | No list change. Both modules are already in `HELPERS`. | AC-NS0.1 |
| `ldatm-author/SKILL.md`, projections, `tooling/ldatm-authoring-skill/` | Not edited. | AC-NS0.1 |

Selftest sequences, all on temporary folders, built from `STUDIO_FIXTURE_XML` in memory. No page source is added to the repository. The create control is the existing `floatingCreateButton` row.

| Fixture | Sequence after the pre-tap refetch | Expect |
|---|---|---|
| Stay-unique (existing `ok` case) | The control stays unique on two visible polls | `committed` true, `deadline_hit` false, `settle_outcome` `present`, one gesture. A commit that omits `settle_outcome` fails this assertion. |
| Twin (existing) | Unique, then the twin that keeps the node and drops uniqueness | `committed` false. Not `departed`. One gesture. |
| Departed | Two consecutive visible polls whose trees omit that node identity | `committed` true, `deadline_hit` false, `settle_outcome` `departed`, `match_count` equal to the refetch row's count, `candidate_id` the observe id, one gesture on the refetch bounds. |
| Non-visible between absences | Visible absence, a source with no `visible` attribute, visible absence | `committed` false. The absence run is 1 after the third poll. |
| Flicker | One visible absence, then the node is present again before `min_polls` absences | Not `departed`. |
| Deadline, neither streak | One visible absence, then the fake clock crosses `deadline_s` before a second absence and before two unique polls | `committed` false, `deadline_hit` true, `polls_completed` 1, no `settle_outcome`, one gesture. |
| Strikes | Two `committed` false acts on the step, then a `departed` commit | The next `act` is not exit 3 from the 3-strike rule. A third `committed` false with no commit in between still exits 3. |
| Stamp hit | Observe XML is the studio fixture. The only committed act is `departed` with `match_count` 1 and `candidate_id` `c2`. Another XML in the folder omits the create node. | Exit 0. `flow.py` exists. The selector comes from the observe file. |
| Stamp miss | The same act with `match_count` removed. A second case keeps `match_count` 1 and points `page_source_path` at a source that cannot recover `c2`. | Each exits 2, writes no `flow.py`, and leaves `status` unauthored. |

`c2` is the id `candidate_table` assigns on `STUDIO_FIXTURE_XML` in the stamp fixtures that already pass. The new stamp cases reuse `_prepare` and `_act`.

---

## 6. Order

```text
settle loop + helper selftest
stamp refusal + stamp selftest
both done ──► run_selftests.py and skill_sync.py check
```

The two modules share no edit, so the two selftest tasks may proceed at the same time. The gate waits on both. One branch. No second worktree. No simulator. No subjects-workspace batch. DR-NS1 is the helper selftest and does not re-open the 83-test batch.

**Serial for a mechanical reason:** the two tasks edit different files, and a single session can still do them one after the other. A second session may take `author_stamp.py` only if the owner asks. It must not take `author_observe_act.py`.

---

## 7. Migration

Existing act lines have no `settle_outcome`. The breaker treats them by `committed` alone. Stamp treats a missing `settle_outcome` as the pre-existing commit path. New commits from `run_act` always carry the key when `committed` is true.

No backfill of `run-20261205-150333`. That folder is evidence in the spec, and it stays in the subjects workspace.

---

## 8. Risks the plan accepts

| Risk | Why it is accepted | Where it shows up |
|---|---|---|
| A missed tap that leaves the control unique still commits `present` | AC-OA5.5, and the spec's residual. Departed is only for absence. | Spec §5 |
| The model picks the wrong unique row | The refetch proves that row was unique. It does not prove the prose named it. | Leaf-P2, same residual |
| Replay still requires the pre-tap control to be present | The stamp stores the pre-tap selector. A destination-screen proof would be a new replay contract and a new module. | Spec §5 residual. Plan §4 leaves `_poll_unique` alone. |
| `candidate_id` on the act is the observe id, not the refetch table's id | Stamp's join key is the id the plan and the observe file share. The refetch is the proof and the `match_count` source. | Plan §1 |
| Stay-unique polls need not be consecutive | AC-OA5.2's current counter only increments. Resetting it would change a committed behavior this spec says stays in force. | Plan §3 |
| A node that becomes hidden counts as absent | Identity is sought on candidate rows. `_unique_on` already cannot see a hidden node. | Plan §1 |

---

## 9. Constitution check

| Principle | How this plan applies it |
|---|---|
| Single responsibility | §2. The helper decides whether the act committed. Stamp decides whether that commit may become a script. Replay decides whether the frozen selector is on screen at replay. |
| Dependency inversion | Stamp depends on `ladder_index` for the table. It does not depend on the session helper. The helper does not grow a stamp-side XML reader. |
| Open/closed | `present` is the old commit plus a label. `departed` is the added branch. Refusal, deadline, and the twin fixture stay uncommitted. Predecessor specs stay as written. |
| Testability | Scripted XML and a fake clock. No simulator in the gate. DR-NS1 is that selftest. |
| Security | No new argv, no new secret field, no page source committed. The Glance gate is untouched. |
| Maintainability | One identity predicate. One new JSON field. No skill projection to keep in step. |

Interface segregation shows up as the existing `act` and `stamp` commands. A caller does not gain a navigation mode.

No style change: one process, one Appium session, localhost. No new service boundary, so there is no new consistency or partition choice.

Coupling: the act line is the only new seam between settle and stamp. Stamp reads `settle_outcome` and `match_count` and otherwise uses the observe file it already required. Cohesion stays inside each module.

---

## 10. What PLAN-OK unlocks

The task list [`ldatm-author-navigation-settle.tasks.md`](ldatm-author-navigation-settle.tasks.md): `NS10` (settle, `author_observe_act.py`), `NS20` (stamp, `author_stamp.py`), `NS90` (both selftests and `skill_sync.py check`). Ids disjoint from `OA`, `SA`, `P`, `H`, `MB`, `T`, `A`, and `R`.

Each code task is red then green: add the assertion, paste the failure, then make it pass. The Stage 4 analyze is recorded on that task list. Implementation starts after the task list is signed and that analyze pass is clean.
