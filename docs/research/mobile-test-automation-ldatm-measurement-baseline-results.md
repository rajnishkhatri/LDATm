---
type: research
title: 'LDATm measurement baseline results (instrumented batch and gated drift)'
description: >-
  Results note for the ldatm-measurement-baseline spec. Holds the decision
  rules written before the data, the MB31 and MB43 outcomes, the one-off retro
  tables carried from the feasibility note, and empty per-test and batch
  tables to be filled from a zero-model script after the instrumented batch.
  OSS subject, pre-gate-1, indicative only.
tags: [mobile-test-automation, research, ldatm, measurement, baseline, results]
date: 2026-11-19
status: research — batch figures filled from measure_batch.py; drift not run; indicative, OSS-subject only, pre-gate-1; not an ADR and not gate-2 evidence
---

# LDATm measurement baseline — results

> **Indicative measurement on an OSS subject only — never ADR 0018 gate-2 evidence.** Batch figures equal the output of `~/Documents/LDATm-subjects/runs/batch-20261120-011126/measure_batch.py`, sha256 `8be4ea8a0b5f65031d4ddce853c8d6942c784ad7846bee1f0790dae301f47c20`. Drift cells are still empty.

Tokens and cost for the Cursor-authored runs are **not recoverable**. Cursor's local stores hold no usage token counts (zero on all 10,270 message records checked), and the Cursor hook route was not tested. No estimate is substituted for those figures.

## 1. Decision rules (copied before the batch)

Copied from the spec, unchanged, so the batch is scored against rules that were written first.

| Rule | Measurement | Decision |
|---|---|---|
| **DR-2** | Abort share: observed seconds of runs whose author status is `attempted_and_failed`, over observed seconds of all runs with a valid window (AC-MB4), pooled across the batch with any per-group split beside it. Evaluated only when at least 5 runs have a valid window; otherwise "not evaluated". | At or below 20 % → readiness and the no-progress bound are done. Above 20 % → each abort is examined: a state a readiness check should have caught sends that check back for repair; a `no_progress:` stop sends the bound's values back for revision; an abort with no stated reason is a contract miss, fixed in the skill prose first. The comparator is 43 % on the 2026-11-18 batch, which Cursor with grok-4.7 authored and whose windows include each agent's own tunnel setup; it is a reference, not a like-for-like baseline. |
| **DR-3** | Earned-PASS count under the fail-closed oracle (AC-MB1, AC-MB7). A record, not a threshold. | Reported as is. Task `MB43` gives the direct oracle reading: the three existing 2026-11-18 pass folders, rebuilt under the new report, must stay `PASS`. A 2026-11-18 pass that fails in the new batch is listed with its cause and its row's script-reported `evidence_gaps`; no label is attached. |
| **DR-4** | The lower of the two other builds' script-level survival rates (AC-MB8.4). | At or above 80 % → whole-script carry-forward (brainstorm B3) is the next Tier-B spec. Below 50 % → drift forensics (B7) first. Between → more builds before deciding. The 20–30 % placeholder is replaced by the measured figure with its n. |

**DR-2 outcome:** not evaluated. Four runs have a valid authoring window, and the rule requires at least five. **[computed]**

**DR-3 outcome:** earned PASS count is 4 (`gallery-block.md`, `image-optimization-enabled-by-default.md`, `undo-redo-in-editor.md`, `view-site-from-my-site.md`). The three 2026-11-18 passes that were in this batch (04, 05, 10) stayed `PASS`. No label is attached. **[computed]**

**DR-4 outcome:** not evaluated — drift has not run.

**If MB31 stays FAIL.** The write tests (01, 02, 03, 06, 07) stop at readiness, and so does test 09 once the Users-menu check exists. Four tests can be authored (04, 05, 08, 10). DR-2 then reads "not evaluated" (fewer than five windows). DR-3 stays a record. Wave 4 cannot start. The batch would be an instrument shake-down and would decide nothing.

## 2. Outcomes already recorded

**MB31 (2026-11-19): FAIL, class app.** One scripted publish on a fresh tunnel host showed "An error occured" / "Something went wrong". The phone logged `post-coordinator-post-publish-failed: remoteAPIUnavailable`. Apache recorded the login `POST /xmlrpc.php` and no later app request. `wp_posts` stayed at the two seeded posts. Evidence: `~/Documents/LDATm-subjects/captures/mb31-serverwrite/`. This repeats the R18 classification: the write never leaves the device.

**MB43 (2026-11-19), offline oracle.** Copies rebuilt with the merged `report_build.py`. The three 2026-11-18 passes stayed `PASS` with `evidence_gaps: []`: tests 04 gallery-block, 05 image-optimization, and 10 view-site. The two pre-hardening passes whose replay rows lack a terminal signal turned `FAIL` with `evidence_gaps: ["no_terminal_signal", "signal_not_observed"]`: `run-20261117-203535` and `run-20261117-gallery-smoke`. Each original `verdict.json` sha256 was unchanged. `run-20261117-225348` already carries the signal, so it was not one of those two folders.

## 3. Instrumented batch

Batch `batch-20261120-011126`. One Glance approval. `run_profile` `single`. Skill tree clean at `b5035bc` on every run, so none are excluded. Agent and model are not the same on every run, because six runs have no `author-meta.json`. Those six are listed as **no agent recorded**. The four authored runs are self-reported Cursor / grok-4.7.

No run has `provision.skill_tree.dirty` true or null. No authoring abort. No replay with cause `environment`, `infra`, or `session_crash`. No contract miss: no non-pass replay with a live session lacked a failure source, and no script has `script_portable: false`.

### Per test

Agent, model, author status, failure reason, and steps authored are **self-reported**. The other cells are **computed**. A script-reported evidence-gap cell of "absent" means the replay row did not carry `evidence_gaps` (the list is omitted when empty).

| Test | Agent | Model | Author status | Failure reason | Steps authored | Verdict | Cause | Readiness | Blocked s | Observed s | End source | resolve_s | Script modified after end | Replay s | Rung counts | Verdict evidence_gaps | Row evidence_gaps | script_portable | Failure source |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01 create-blank-page | no agent recorded | | | | | | app | failed `write-canary` | 68.471 | | | | | | | | | | no replay |
| 02 create-scheduled-post | no agent recorded | | | | | | app | failed `write-canary` | 67.612 | | | | | | | | | | no replay |
| 03 featured-image-add-remove | no agent recorded | | | | | | app | failed `write-canary` | 29.316 | | | | | | | | | | no replay |
| 04 gallery-block | cursor | grok-4.7 | authored | | 11 | PASS | | passed | 0 | 1650 | author_meta_mtime | | false | 235.353 | id 10, structural 1 | [] | absent | true | n/a (pass) |
| 05 image-optimization-enabled-by-default | cursor | grok-4.7 | authored | | 4 | PASS | | passed | 0 | 2120 | author_meta_mtime | | false | 48.863 | id 3, text 1 | [] | absent | true | n/a (pass) |
| 06 post-with-category-and-tag | no agent recorded | | | | | | app | failed `write-canary` | 68.127 | | | | | | | | | | no replay |
| 07 text-post-publish | no agent recorded | | | | | | app | failed `write-canary` | 11.978 | | | | | | | | | | no replay |
| 08 undo-redo-in-editor | cursor | grok-4.7 | authored | | 12 | PASS | | passed | 0 | 2977 | author_meta_mtime | | false | 241.317 | id 12 | [] | absent | true | n/a (pass) |
| 09 users-screen-loads | no agent recorded | | | | | | app | failed `users-menu` | 67.916 | | | | | | | | | | no replay |
| 10 view-site-from-my-site | cursor | grok-4.7 | authored | | 3 | PASS | | passed | 0 | 3566 | author_meta_mtime | | false | 75.948 | id 2, text 1 | [] | absent | true | n/a (pass) |

Intake stage duration is not reported. In a batch it includes queueing. `resolve_s` is null on every verdict that exists.

### Batch

| Figure | Value | n | Honesty |
|---|---|---|---|
| Earned PASS (verdict `PASS`) | 4 | 10 | computed |
| Abort share of observed authoring time (DR-2) | not evaluated | 4 valid windows | computed |
| Readiness-blocked count | 6 | 10 | computed |
| Readiness-blocked seconds | 313.42 | 6 | computed |

The batch mixes a recorded agent with runs that have no agent, so the same figures by group:

| Group | Earned PASS | Abort share | Readiness-blocked count | Readiness-blocked seconds | n |
|---|---|---|---|---|---|
| cursor / grok-4.7 | 4 | not evaluated (4 valid windows) | 0 | 0 | 4 |
| no agent recorded | 0 | not evaluated (0 valid windows) | 6 | 313.42 | 6 |

No agent recorded: `create-blank-page.md`, `create-scheduled-post.md`, `featured-image-add-remove.md`, `post-with-category-and-tag.md`, `text-post-publish.md`, `users-screen-loads.md`.

## 4. Retro measure, carried once (2026-11-19)

Carried from [`mobile-test-automation-ldatm-usage-telemetry-feasibility.md`](mobile-test-automation-ldatm-usage-telemetry-feasibility.md). One-off. No retro script enters `_ldatm/` or the skill bundle. No further retro measurement is part of this spec.

Derivation tags below are the ones on the source note: **[measured]** unless a cell says otherwise. Claude Code token figures are recorded requests only. Claude Code cost figures are **[estimate]**.

### Observed window on the 2026-11-18 batch

**[measured, recomputed for the feasibility note].** Every window ended at the `author-meta.json` modification time, 2 to 16 seconds before replay started. Rows are rounded; the total is of the unrounded values.

| Test | Author status | Self-reported (s) | Observed (s) |
|---|---|---|---|
| 01 create-blank-page | authored | 420 | 619 |
| 02 create-scheduled-post | authored | 367 | 845 |
| 03 featured-image-add-remove | attempted and failed | 1,888 | 2,316 |
| 04 gallery-block | authored | 694 | 1,062 |
| 05 image-optimization-enabled-by-default | authored | 511 | 720 |
| 06 post-with-category-and-tag | attempted and failed | 1,429 | 1,758 |
| 07 text-post-publish | authored | 678 | 864 |
| 08 undo-redo-in-editor | authored | 1,228 | 1,405 |
| 09 users-screen-loads | attempted and failed | 401 | 630 |
| 10 view-site-from-my-site | authored | 448 | 652 |
| **Total** | | **8,064** | **10,870** |

The self-reported figures understate authoring by 26%. The three aborts are 46.1% of self-reported authoring time and 43.3% of observed time **[measured]**. On that day each agent also set up its own site tunnel inside the window, so these figures are not like-for-like with a later batch whose readiness step brings the tunnel up first.

### Cursor batch of 2026-11-18

Derived from Cursor's application database (Cursor 3.27.14; record versions 18 and 3), de-duplicated **[measured]**. Times are inside each run's self-reported window. Steps and tool calls are given for that window and for the longer provision-to-replay window.

| Test | Model time (s) | Shell time (s) | Model steps: self-reported / provision-to-replay | Tool calls: self-reported / provision-to-replay |
|---|---|---|---|---|
| 01 | 292 | 128 | 11 / 27 | 16 / 48 |
| 02 | 181 | 186 | 8 / 42 | 9 / 69 |
| 03 | 650 | 1,237 | 66 / 97 | 87 / 158 |
| 04 | 396 | 297 | 22 / 43 | 35 / 68 |
| 05 | 413 | 97 | 29 / 44 | 43 / 70 |
| 06 | 331 | 1,072 | 38 / 60 | 60 / 120 |
| 07 | 220 | 457 | 24 / 35 | 39 / 59 |
| 08 | 323 | 905 | 16 / 23 | 24 / 34 |
| 09 | 160 | 240 | 33 / 52 | 48 / 91 |
| 10 | 299 | 148 | 17 / 33 | 25 / 58 |
| **Total** | **3,265** | **4,767** | **264 / 456** | **386 / 775** |

In aggregate the model share is 40% and the shell share 59% on the self-reported windows, and 55% and 45% on the provision-to-replay windows (one source) **[measured]**. 1,744 of the 4,767 shell seconds are waits on backgrounded jobs **[measured]**.

Tokens and cost for every Cursor-authored run: **not recoverable**.

### Claude Code runs of 2026-11-17

From transcripts (Claude Code 2.1.325 and 2.1.326), recorded requests only **[measured, lower bound]**. The cost column applies a local price table to the recorded tokens and is **[estimate]**.

| Run | Model | Wall (s) | Model turns | Tool calls | Output tokens | Authoring cost |
|---|---|---|---|---|---|---|
| 203535 | claude-opus-4-8 | 663 | 11 | 16 | 44,715 | about USD 3.45 **[estimate]** |
| 225348 | claude-opus-4-8 | 392 | 11 | 17 | 25,986 | about USD 2.86 **[estimate]**, plus about 0.17 for one unrecorded request |
| 232639 | claude-sonnet-5 | 896 | 43 | 43 | 60,881 | about USD 3.01 **[estimate]** |

The fourth folder on disk is a copy of 225348 and is excluded. These token and cost figures are recorded history for three Claude Code runs. They are not a tracking system, and they do not cover the Cursor-authored runs.

## 5. Drift

Not started. DR-4 stays "not evaluated" until the control gate passes.
