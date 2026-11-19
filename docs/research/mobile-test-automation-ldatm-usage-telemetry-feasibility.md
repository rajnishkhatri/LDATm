---
type: research
title: 'Feasibility check: per-run token, cost and time telemetry when the coding agent and model are chosen at runtime'
description: >-
  Evidence note for clarify question CQ-MB1 of the ldatm-measurement-baseline
  spec. Tests, on the fifteen run folders and the two coding agents' local
  stores on one machine, whether a zero-model helper can attribute authoring
  tokens, cost, turns and a model-versus-shell time split to a pipeline run
  without pinning the agent or model. Finding: not feasible from the agents'
  local stores in an agent-neutral way; token and cost tracking is dropped.
  Records what survives (an observed authoring window that reads no time value
  typed by a model) and the one-off retro numbers. OSS subject, pre-gate-1,
  indicative only.
tags: [mobile-test-automation, research, ldatm, telemetry, tokens, feasibility, adversarial-review]
date: 2026-11-19
status: research (evidence for a spec decision), 2026-11-19 — indicative, OSS-subject only, pre-gate-1; not an ADR and not gate-2 evidence
---

# Usage telemetry under runtime choice of agent and model — feasibility check

> **Indicative, open-source subject only — never ADR 0018 gate-2 evidence.** Every number comes from the WordPress-iOS runs in the subjects workspace and from the two coding agents' local stores on one Mac. The stores were read through scripts that emit counts, durations, timestamps, identifiers and model names only; no message text, tool input or tool output was extracted. No write was issued to either store; one database sidecar file's modification time changed during the reads and could not be attributed.

## 1. Question and outcome

**Question (owner, 2026-11-19), verbatim.** "no. we need flexibility of choosing at runtime. we cann't pin now. if it is not feasible, then lets drop this token / cost tracking and focus on other specs."

**Outcome: tracking that works for whichever agent is chosen at runtime is not shown to be feasible. It cannot be done from the agents' local stores, and token and cost tracking is dropped from the spec.** One channel was not tested: whether Cursor's hook payloads carry token fields. A probe hook was installed on 2026-11-19 and never triggered, so dropping tracking without that test is the owner's choice.

| Requirement | Claude Code | Cursor |
|---|---|---|
| Model chosen at runtime | Holds for requests the harness writes as message lines; a helper model used inside a tool can be missing entirely | Base model recoverable; the priced variant is ambiguous |
| Token counts per run | Readable, but only as an approximate, boundary-dependent figure | **Absent from the local stores** — the usage count is zero on every message record; only context-size snapshots exist. Hooks untested |
| Cost per run | Not recorded; a Claude Code-only estimate is possible | Absent |
| Model-versus-shell time split | Derivable, but the answer moves with the stage boundary | Derivable only from an undocumented, credential-bearing database |
| Stage boundary (when authoring starts and ends) | **No helper records author entry or exit** | Same |

Two things decide it. Cursor, which authored 11 of the 15 runs on disk, keeps no usage token counts on disk. And for either agent the limiting factor is the authoring boundary, not the model: every inferred boundary changes the numbers materially.

## 2. Method

Three probes, each followed by independent skeptics who wrote their own scripts and tried to refute the probe (eight agents, read-only): a prototype of per-run attribution over the Claude Code store, checked by three skeptics (attribution, token arithmetic, runtime choice); a capability survey of the Cursor store, checked by one; and an impact analysis of the two spec documents, checked by a completeness critic. The revised spec was then reviewed by four more.

Honesty tags: **[measured]** = produced by a probe or skeptic script; "(one source)" marks a figure a single agent produced and no other reproduced; "(simulated)" marks a result obtained by changing an input rather than observed on disk. **[estimate]** = derived with an assumption stated beside it.

Runs on disk: 4 folders authored with Claude Code (two models; one folder is a copy of another, so 3 distinct authorings) and 11 with Cursor (two models). Store versions: Claude Code 2.1.325 and 2.1.326; Cursor 3.27.14 (record versions 18 and 3).

The raw results and the probe and skeptic scripts are kept in the subjects workspace under `captures/usage-feasibility-20261119/`. Their derived index files were not kept.

## 3. Claude Code store

**What holds [measured].**

- One response is written as several transcript lines carrying identical usage: 6,974 assistant lines were 2,151 messages when the probe ran (the store is live; 2,276 message ids by the time the last skeptic ran). Counting once per message id is exact; summing lines overcounts about 3.2 times.
- A forked session re-copies its parent's lines: 1,145 lines here, of which 581 share a line id with the original. Dropping lines whose session id differs from the file's removes them.
- The model is recorded per message. No message id carries two models (0 of 2,276), mid-session model switches are visible, and for the four run folders the recorded model equals the self-reported one.
- The right session is identifiable: an independent method (matching file creation times in the run folder to tool calls) picks the same session in 4 of 4 run folders.

**What fails [measured].**

- **The drafted window is empty.** `author-meta.json` timestamps are typed by the model. Start equals finish in 2 of the 3 distinct authorings, giving 0 messages; in the third the window misses the message that wrote the script.
- **Any inferred window moves the numbers (one source).** Across plausible boundaries for the same run, output tokens move by −13 % to +47 % and wall time by −20 % to +101 %. On the one run with real device probing, the model's share of authoring time is 70 %, 60 % or 55 % depending on the boundary.
- **Selecting by "mentions the run id" is unusable.** 11 to 27 files mention each run; later sessions that only discuss a run would be counted, and every pair of runs overlaps.
- **The only guard against later sessions was a timestamp that moves (simulated).** `verdict.json.finished_at` is re-stamped on every report build; with it moved to today, all 15 runs — including the 11 Cursor ones — pick up unrelated Claude Code messages.
- **Recorded usage is not total usage.** The harness's own session totals exceed the transcript sums; on output tokens the transcript is 0 to 17.6 % lower across ten sessions, and 40 % lower in one session where a helper model made web calls that never appear as message lines. The gap is explained — requests the harness makes without writing a message line — and those requests can be counted per window: none in three of the four windows, and one in run 225348 worth 329,244 cache-read tokens, about USD 0.17 (one source).
- **Cache-read tokens are not comparable between runs (one source):** 49 % to 90 % of them are context the session carried before the run started.
- **Cost is recorded only as a session-cumulative total.** A local price table reproduces the harness's own cost figures exactly, 13 of 13 rows (one source), so a Claude Code-only estimate is possible, from an undocumented cache.

## 4. Cursor store

- The saved transcripts (56 files, 4,106 lines) hold message text and tool calls only: no timestamps, no model, no usage **[measured]**.
- The usage count field exists on every message record in Cursor's application database and is zero on all of them: 10,270 of 10,270 records across the 47 sessions of the two workspaces; the per-session usage field is empty on 47 of 47 **[measured]**. The only token numbers are context-size snapshots.
- The same database does hold a per-message timeline, and de-duplicated tool-call counts reproduce the transcripts in 10 of 10 batch runs (probe; the skeptic re-derived two) **[measured]**. It is not a fit source for a pipeline helper:
  - it is undocumented and version-specific, and its rows were still being rewritten 43 to 54 minutes after a session ended (one source);
  - it is the application's credential and conversation store for every workspace on the machine (authentication-token keys are present; existence only was checked);
  - a run maps to its session with high confidence only because this batch named each run id in a sub-agent's first message — an ordinary single run maps at medium confidence;
  - its time split measures what the agent loop was blocked on, not model work versus shell work, and which share, if any, reaches 60 % differs between the three windows tried (self-reported, provision-to-replay, whole session) in 6 of 10 runs (one source).
- A Cursor hook was installed as a probe on 2026-11-19 and never triggered, so whether hook payloads carry token fields on this version remains unverified.
- Identity holds up: store evidence, when time-windowed, identifies the authoring agent in 15 of 15 runs, and the base model matches the self-reported one in all 15 (the 4 Claude Code folders and the 11 Cursor runs). Raw mention counts identify the agent in only 2 of 15, because both stores mention almost every run afterwards **[measured]**.

## 5. What survives: an observed authoring window

Authoring time can be bounded without any agent store and without any time value typed by a model: **start** at `intake.json.finished_at`, stamped by the provision helper, and **end** at the filesystem modification time of `author-meta.json`, the author stage's exit artifact, capped by the earliest replay row's `started_at` when a row carries one. The same rule applies to every agent and to authored and aborted runs alike, and an unchanged folder gives the same answer on every rebuild.

It is not free of the model. The end is the moment the agent last wrote a file, and the cap is a clock read by model-written script code: that row field is present in 7 of the 12 replay logs on disk and in none of the Claude Code runs' logs. The window is also an upper bound: it includes any wait before the agent starts. And it has known blind spots, which the spec records as flags rather than hides — a script edited after the window closed (seen once, in a Claude Code run), a human resolve walkthrough inside the window, and a copied run folder.

On the 2026-11-18 batch **[measured, recomputed for this note]**; every window ended at the `author-meta.json` modification time, 2 to 16 seconds before replay started:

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

Rows are rounded; the total is of the unrounded values. On that day each agent also set up its own site tunnel inside this window (the tunnel file was written 151 to 465 seconds after provision finished), so a later batch whose readiness step brings the tunnel up first is not like-for-like with these figures. The self-reported figures understate authoring by 26 %. The three aborts are 46.1 % of self-reported authoring time and 43.3 % of observed time; their mean is 20.7 minutes self-reported and 26.1 minutes observed. `verdict.json.stage_durations_s.author` copies the self-reported figure, which is 0.0 in three of the four Claude Code run folders.

## 6. One-off retro numbers

These are a one-time, offline reading of the stores as they stood on 2026-11-19. They are not produced by any pipeline helper and cannot be reproduced from the repository.

**Cursor batch of 2026-11-18** — derived from Cursor's application database (Cursor 3.27.14; record versions 18 and 3), de-duplicated **[measured]**. Times are inside each run's self-reported window. Steps and tool calls are given for that window and for the longer provision-to-replay window (within 16 seconds of the §5 window):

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

- In aggregate the model share is 40 % and the shell share 59 % on the self-reported windows, and 55 % and 45 % on the provision-to-replay windows (one source). Neither share reaches 60 % in aggregate.
- 1,744 of the 4,767 shell seconds are waits on backgrounded jobs: 1,228 s in test 03, 480 s in test 08 and 36 s in test 07; 1,321 s of them ran to a ceiling the model set (one source). Test 06's 1,072 s is five foreground shell calls.
- The orchestrating parent session added 63 model steps, 51 tool calls and about 420 s of model time that belong to no single run.
- The eleventh Cursor run (the 2026-11-17 smoke run) is not in the table: it ran inside a shared, long-lived session, its self-reported window is 0.02 s, and it maps to that session at medium confidence only.
- Tokens and cost for every Cursor-authored run: **not recoverable**.

**Claude Code runs of 2026-11-17** — from transcripts (Claude Code 2.1.325 and 2.1.326), recorded requests only **[measured, lower bound; boundary-sensitive per §3]**. The window ends at the write of `author-meta.json`; it starts at provision ready for the first two rows and at the end of the resolve walkthrough for the third (from provision ready that run is 1,921 s):

| Run | Model | Wall (s) | Model turns | Tool calls | Output tokens | Authoring cost |
|---|---|---|---|---|---|---|
| 203535 | claude-opus-4-8 | 663 | 11 | 16 | 44,715 | about USD 3.45 **[estimate]** |
| 225348 | claude-opus-4-8 | 392 | 11 | 17 | 25,986 | about USD 2.86 **[estimate]**, plus about 0.17 for one unrecorded request |
| 232639 | claude-sonnet-5 | 896 | 43 | 43 | 60,881 | about USD 3.01 **[estimate]** |

The cost column applies the harness's local price table to the recorded tokens; it is Claude Code-only, from one source, and an estimate. The fourth folder on disk is a copy of 225348 and is excluded.

## 7. If usage tracking is revisited

A Claude Code-only usage record would be sound only with all of the following, none of which exist today: helper-written stage marks at author entry, re-entry and exit; the session identified from the helper's own process environment rather than from run-id text or self-report (such environment variables were observed in a sub-agent's shell only, not confirmed in a main session); the record written once and never recomputed on a report rebuild; sub-agents included by their identifier link; and every figure labelled as recorded requests, with cache-read tokens left out of cross-run comparison unless each run starts in a fresh session. It would still record nothing for a run authored by any other agent. For Cursor, the only untested route is a hook that writes counts into the run folder at run time. Claude Code's headless mode, which the brainstorm cited, returns usage per invocation; it would give per-run figures only if each pipeline stage ran as its own headless invocation, which is not how runs are driven today, and it was not assessed here.

## 8. Limits

One machine, one day of batch runs, two Claude Code versions and one Cursor version, three distinct Claude Code authorings and eleven Cursor runs. No Claude Code run used a sub-agent while authoring, so that path was not exercised on real data. Both stores are undocumented and their formats may change. Retention of either store was not determined. Several figures come from a single agent and are marked.
