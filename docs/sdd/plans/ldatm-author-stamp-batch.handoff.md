# Handoff — fresh stamp batch (Dir-D2 measurement)

**Date:** 2026-12-03. **Start the next session with `/ldatm-lifecycle`.** Do not implement. Do not open a second Glance after the human approves the one this session shows.

Governance: OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. Do not print `.env` or credential values. Do not write run artifacts into this Git repository.

## Skill tree

Checked in this session, before the handoff was written:

- `skill_tree_stamp()` → `head` `a810980c27b07900a74a78fc833dc3172471093a`, `dirty` false
- `python3 tooling/skill-sync/skill_sync.py check` → exit 0 (10 families, 0 drifted)
- `main` matches `origin/main`. No new commit was created. The stamp paths were already committed.

That commit is `a810980` — “Land Seam A stamp and carry so a script has one writer and a reuse is a pin.” It contains `author_stamp.py`, `author_carry.py`, the observe/act measurement fields, and the `ldatm-author` skill projections. Eval skills, `AGENTS.md`, and the other dirty docs are outside the stamp. Leaving them uncommitted does not exclude the batch.

Re-check `skill_tree_stamp()` before the Glance. If `dirty` is true, stop. Do not commit unrelated files to force it clean.

## What this run is

One fresh batch on the same ten WordPress iOS prose tests as `batch-20261120-011126` and `batch-20261203-164918`, profile Single. The human clicks **Approve & Start**. Never click Approve, never `browser_click`, never `POST /submit`.

Accept the batch only when `BATCH_APPROVED` names a new id and every intake records head `a810980c27b07900a74a78fc833dc3172471093a` and `dirty` false. Do not reuse `batch-20261203-160210`, `batch-20261203-162223`, or `batch-20261203-164918`. Do not rewrite OA61 folders.

`users-screen-loads` failed readiness on `users-menu` in both earlier batches. If it fails again, stop that run before authoring. It is not a pass.

## What the author skill will and will not do

Follow the helper loop and the stamp section in `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`:

- `author_observe_act.py` for observe, act, and finalize
- `author-plan.json` binds each prose step to a `candidate_id` and `authored_rung` from a committed act
- `author_stamp.py stamp` is the only writer of `<slug>.py`
- A login step uses `author_stamp.py stamp --profile`. A `login_profile_miss:` is not a cue to copy login steps into the plan

The skill does **not** name `author_carry.py`. This batch measures the stamp path (DR-SA1). A `script_produced_by` of `carry` will not appear unless the agent calls the carry command on its own. Do not treat a zero carry count as a failed batch.

The stop-loss section still tells the agent to track `started_at` and to write `author-meta.json` itself. Do not. Clocks and `attempted_and_failed` / `no_progress:` belong to the helper.

## Comparison

`batch-20261203-164918` is the before side for the stamp. Its scripts are `unknown`, with no `carried_from`, and they match the 2026-11-28 scripts at a line ratio of 0.995 or higher. `batch-20261120-011126` is the older window baseline. Do not read a shorter window as a speedup.

| Question | Before | After field |
|---|---|---|
| Did the stamp replace the hand-written script? | OA61: `script_produced_by` would be `unknown` | DR-SA1: count of `stamp`, their `script_loc`, count of `unknown`. Needs five verdict windows or it stays `not evaluated` |
| Did reuse stay silent? | OA61 hashes match 2026-11-28 | DR-SA2: `informal_copy` |
| Did the helper own the clock? | DR-OA1 already recorded at `232a962` | A new `ok` window only where acts committed. A present `carried_from` yields window status `carried` and null seconds |

`~/Documents/LDATm-subjects/measurers/measure_authoring_batch.py` calls `measure_authoring` with no earlier-hash set, so its `informal_copy` is null. Cite the sha256 the driver prints. For DR-SA2, call `measure_authoring(run_dir, earlier_script_hashes=...)` with the sha256 of every non-`replay_runtime.py` script under `batch-20261128-201141` and `batch-20261203-164918`. `informal_copy` is true only when `carried_from` is absent and the new script hash is in that set.

Record, per test: provision status, `script_produced_by`, `script_loc`, `informal_copy`, `carry_pin_complete`, authoring-window status and seconds, host verdict, and whether any act committed. Phase sums on `phases_status` `not_recorded` stay out of the delta.

## Do not

- Do not implement, restamp OA61, or open Dir-D5.
- Do not approve the Glance.
- Do not commit during the run to change the skill-tree head.
- Do not put page source, screenshots, `.env`, or credentials into this repository or into the session report.

---

**Next session first message (copy-paste):**

```text
/ldatm-lifecycle

Handoff: docs/sdd/plans/ldatm-author-stamp-batch.handoff.md
Open one Glance for the same ten WordPress iOS prose tests as batch-20261120-011126, profile Single, on skill tree a810980 (dirty false). I will click Approve & Start. Do not click it. After approval, author, replay, and report, then record DR-SA1 and DR-SA2 against batch-20261203-164918. Do not treat a shorter window as a speedup. Carry is not in the author skill, so a zero carry count is expected.
```
