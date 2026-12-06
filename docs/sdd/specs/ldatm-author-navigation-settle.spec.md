---
type: specification
title: 'Light spec: commit a navigation tap when the authored control leaves a visible screen'
description: >-
  Light EARS specification for the author-helper settle gap that discarded
  successful screen changes on the OSS WordPress audio rehearsal. A tap whose
  control remains unique still commits as AC-OA5 specifies. A tap whose control
  is absent on the required consecutive visible polls also commits, so replay
  can be stamped. OSS subject, pre-gate-1, indicative only.
tags: [sdd, specification, mobile-test-automation, ldatm-skills, authoring]
---

# Light spec: navigation settle

**Status:** SPEC-OK 2026-12-05 — `CQ-NS1` signed as recommended in §6. Plan: [`../plans/ldatm-author-navigation-settle.plan.md`](../plans/ldatm-author-navigation-settle.plan.md) (PLAN-OK the same day). Tasks: [`../plans/ldatm-author-navigation-settle.tasks.md`](../plans/ldatm-author-navigation-settle.tasks.md) (TASKS-OK the same day).
**Predecessor:** [`ldatm-author-observe-act.spec.md`](ldatm-author-observe-act.spec.md) AC-OA5 (one gesture plus bounded settle) and AC-OA1 (3-strike bound). [`ldatm-author-seam-a-carry-forward.spec.md`](ldatm-author-seam-a-carry-forward.spec.md) AC-SA1 (stamp reads the pre-tap observe, not a selector the model invents).
**Evidence:** `~/Documents/LDATm-subjects/runs/run-20261205-150333` on `001-gutenberg-audio-tc001.md`. The phone moved Blog Post Row → Posts, Create → editor, and Add block → block search. Those three acts are `committed` false, `deadline_hit` true. The Posts label committed only because the next screen still has a `Posts` node. No `<slug>.py` was stamped, so replay did not run. The same path, driven outside the helper, published `ldatm-tone-b.m4a` and showed it in the published post. Indicative on the open-source WordPress subject — never ADR 0018 gate-2 evidence.
**Governance (`AGENTS.md` / ADR 0018 G1 & G3):** OSS / synthetic subjects only. No ADR 0018 spike, no APP-1 / bank data. `tooling/ldatm-authoring-skill/` stays byte-frozen. Run artifacts stay in the subjects workspace.

---

## 1. Problem and goal

AC-OA5.5 commits an act only when the authored control is still unique on `min_polls` polls after the gesture. That check means "the locator we are about to freeze is still on this screen." A navigation step succeeds by leaving that screen, so the check records the successful tap as `committed` false. Three such acts trip AC-OA1.1. The helper writes no replay script. Stage 4 never starts.

The session is not dropping the new screen. Each settle poll reads it. The save rule ignores the new labels and asks only whether the old control is still unique.

**Goal:** one `act` still performs one gesture. Settle then commits on either of two outcomes: the authored control stayed unique (unchanged AC-OA5.5), or it was absent on `min_polls` consecutive visible polls (this spec). A commit of either kind is eligible for the existing stamp. A poll that is not a visible source, a control that flickers away for fewer than `min_polls` polls, and a deadline with neither stable outcome stay uncommitted.

---

## 2. Acceptance criteria (EARS — failure paths first)

The helper entry point stays `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py`. "Node identity" is the match `_unique_on` already uses: same `type` and `node_id`, or, when `node_id` is empty, the same bounds and text. "Visible source" means `source_carries_visible` is true. Defaults stay `min_polls` 2 and `deadline_s` 15.

### AC-NS0 — No regression (Ubiquitous)

- **AC-NS0.1.** `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` and `python3 tooling/skill-sync/skill_sync.py check` MUST exit `0`. No run artifact, `.env`, page source, or `__pycache__` enters this repository. `tooling/ldatm-authoring-skill/` stays byte-identical.
- **AC-NS0.2.** AC-OA5.1, AC-OA5.2, AC-OA5.4, and AC-OA5.5 stay in force for the outcome where the authored control remains. A stay-unique commit MUST still set `committed` true and `deadline_hit` false. Offset uniqueness MUST still not satisfy an `id`, `text`, or `structural` rung. One invocation MUST still perform one gesture and MUST NOT retry it.
- **AC-NS0.3.** AC-OA1 stays in force. An uncommitted act still counts as a strike. A commit of either outcome resets the strike count for that `step_index`. AC-OA4.4 and AC-OA4.5 still refuse a gesture when the pre-tap refetch is not unique on the authored rung.

### AC-NS1 — A control that leaves a visible screen can commit (failure paths first)

- **AC-NS1.1 (IF-THEN, a non-visible poll is not absence).** IF a settle poll does not satisfy `source_carries_visible`, THEN that poll MUST NOT count toward a departed commit, and it MUST break the consecutive-absence run. The helper MUST NOT treat a parse failure or a source with no `visible` attribute as "the control left."
- **AC-NS1.2 (IF-THEN, a flicker does not commit).** IF the authored node identity is absent on fewer than `min_polls` consecutive visible polls and is then present again, THEN the helper MUST NOT commit on the departed outcome. The stay-unique count follows AC-OA5.2 unchanged.
- **AC-NS1.3 (IF-THEN, deadline with neither outcome).** IF `deadline_s` elapses before the authored control has been unique on `min_polls` polls and before it has been absent on `min_polls` consecutive visible polls, THEN the record MUST have `committed` false, `deadline_hit` true, `polls_completed` equal to the polls that finished, and `settle_wait_s` equal to the monotonic wait. This revises the opening condition of AC-OA5.3. The rest of AC-OA5.3 (no second gesture) stays.
- **AC-NS1.4 (WHEN, departed commit).** WHEN the authored node identity is absent on `min_polls` consecutive visible polls, the helper MUST append one `act` record with `committed` true, `deadline_hit` false, `settle_outcome` `departed`, `candidate_id`, `authored_rung`, and `match_count` taken from the pre-tap refetch (the row that was unique before the gesture). `polls_completed` and `settle_wait_s` follow AC-OA5.5. The gesture MUST already have been sent once, against the pre-tap bounds.
- **AC-NS1.5 (WHEN, stay commit is labeled).** WHEN settle commits because the authored control stayed unique, the same record MUST set `settle_outcome` `present`. Existing stay-unique assertions that omit the key fail closed: a committed record without `settle_outcome` is not a successful settle under this spec.

### AC-NS2 — The stamp still reads the pre-tap screen

- **AC-NS2.1 (IF-THEN, departed commit is stampable).** IF the only committed act for a step has `settle_outcome` `departed` and `match_count` 1, THEN `author_stamp.py` MUST recover the selector from that step's pre-tap observe page source, the same way it recovers a `present` commit. It MUST NOT require the departed node to exist in a source fetched after the gesture.
- **AC-NS2.2 (IF-THEN, missing pre-tap proof).** IF a departed record has no `match_count`, or the observe page source cannot recover the authored rung for that `candidate_id`, THEN `stamp` MUST exit non-zero, write no `<slug>.py`, and MUST NOT set `status` to `authored` (AC-SA1.1, AC-SA1.2).

---

## 3. Decision rules

No rule here sets a wall-clock target. The TC001 publish is evidence of the gap, not an acceptance threshold.

| Rule | Measurement | Decision |
|---|---|---|
| **DR-NS1** | On a fixture, a scripted source where the authored node is absent on 2 consecutive visible polls yields `committed` true and `settle_outcome` `departed`. A scripted source where the node stays unique yields `present`. A non-visible poll between two absences does not commit. | Recorded by `author_observe_act.py selftest`. It does not by itself re-open the 83-test batch. |

---

## 4. Traceability

| Change | AC |
|---|---|
| Stay-unique settle unchanged | AC-NS0.2, AC-OA5.5 |
| Departed settle | AC-NS1 |
| Stamp reads the pre-tap observe | AC-NS2, AC-SA1 |
| Selftest gate | AC-NS0.1, DR-NS1 |

---

## 5. Non-goals

**Out of scope.** A new replay runner, a second human gate, a change to `resolve_studio`, and a change to what "unique" means (AC-OA4). No edit under `tooling/ldatm-authoring-skill/`. No new third-party dependency. No ADR: this does not change ADR 0018, 0019, or 0020, and it does not adopt ADR 0020's lean source.

**Residual this spec does not close.** A tap that misses, and leaves the authored control unique on the same screen, still commits as `present` under AC-OA5.5. A model can still choose the wrong unique row (Leaf-P2). Replay still locates the pre-tap control; it does not store the destination screen as the proof that the tap worked.

**No new module (G1).** `settle_outcome` is one field on the existing act record. The simpler alternative, a caller flag `--navigation`, was rejected because a missed flag reproduces today's discarded taps. A shared step engine that also replays (Dir-D5) stays the larger option already rejected by the observe/act spec.

---

## 6. Clarify — signed

`CQ-NS1` was answered on 2026-12-05 with the recommended option. **SPEC-OK given 2026-12-05.**

- **CQ-NS1 — What counts as "the control left"?** **Signed 2026-12-05:** absence of the authored node identity on `min_polls` consecutive polls whose source passes `source_carries_visible`, as AC-NS1 states. The stay-unique path is unchanged. No per-step navigation flag. **Rejected:** commit on the first poll that lacks the node (a one-frame flicker becomes a saved step). **Rejected:** require the model to pass `--navigation` (the flag is how the current bug returns).
