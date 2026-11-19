---
type: specification
title: 'Light spec: ldatm-* measurement baseline (fail-closed oracle, build identity, readiness checks, observed authoring time, portable scripts, instrumented batch, gated drift replay)'
description: >-
  Follow-on light EARS specification that turns the Tier-A items of the
  2026-11-18 authoring-intelligence brainstorm into instruments and one
  measured baseline for the Phase-1 ldatm-* pipeline. Makes every PASS
  fail-closed, records build and provenance identity (record-only), blocks
  unpassable runs with zero-model readiness checks before authoring, replaces
  the self-reported authoring duration with an observed window that reads no
  time value typed by a model, makes authored scripts portable between run
  folders, re-runs the ten-test batch instrumented, and replays green scripts
  across builds behind an explicit entry gate. Token and cost tracking is
  dropped by owner decision. OSS subject, pre-gate-1, indicative only.
tags: [sdd, specification, mobile-test-automation, ldatm-skills, measurement, readiness, drift]
---

# Light spec: `ldatm-*` measurement baseline

**Status:** APPROVED 2026-11-19 — `CQ-MB1..CQ-MB5` answered by the owner. Eleven items decided or changed after those answers are listed in §6; the owner confirmed all eleven as written the same day. `/sdd-implement` begins at `MB00`.
**Predecessor:** [`ldatm-pipeline-hardening.spec.md`](ldatm-pipeline-hardening.spec.md) (implemented 2026-11-17; still uncommitted — task `MB01` commits it). This spec leaves `AC-0..AC-5` and `AC-H0..AC-H6` in force with three stated changes: `AC-MB1` tightens `AC-H1.1` while keeping `AC-H2`'s evidence-based causes; `AC-MB5.1` changes how an authored script locates its run folder (`AC-3.2`); `AC-MB5.4` adds a stop condition beside the `AC-3.1` stop-loss.
**Evidence:** [`../../research/mobile-test-automation-authoring-intelligence-brainstorm.md`](../../research/mobile-test-automation-authoring-intelligence-brainstorm.md) — Tier A items A4, A5, A6 and A7; A2 in part (bundle identity and reset-script hash; no seed fingerprint, driver versions or locale pins); and the record-only halves of A1 (stage time), A3 (hashes recorded, not enforced) and A8 (failure source captured, not analysed). [`../../research/mobile-test-automation-ldatm-usage-telemetry-feasibility.md`](../../research/mobile-test-automation-ldatm-usage-telemetry-feasibility.md) — why usage tracking is dropped, and the observed authoring window. The ten-test batch of 2026-11-18 (3 PASS / 7 FAIL; summary in the subjects workspace). The recorded R18 outcome in [`../../research/mobile-test-automation-mvp-results.md`](../../research/mobile-test-automation-mvp-results.md).
**Governance header (`AGENTS.md` / ADR 0018 G1 & G3):** OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1/bank data, no held task. Every measurement stays **indicative — never ADR 0018 gate-2 evidence**. `tooling/ldatm-authoring-skill/` stays byte-frozen (AC-0.4); the `tooling/ldatm-skills-bundle/ldatm-*` skills and `_ldatm/` helpers are in scope.
**Phase note (owner, 2026-11-19):** "initial phases or exploration, proof of concepts, MVP." Highest-signal levers first; production-stability enforcement is deferred (§5).

---

## 1. Problem and goal

The pipeline runs end to end, but the questions the brainstorm raised cannot be answered from data:

- **Usage is not measured, and this spec will not measure it.** The coding agent and model are chosen at runtime. Cursor, which authored 11 of the 15 runs on disk, keeps no usage token counts in its local stores (zero on all 10,270 message records checked); its hook route was not tested. Claude Code's are readable, but attributing them to a run depends on a stage boundary the pipeline does not record. The owner's decision is to drop token and cost tracking (§5, §6).
- **Authoring time is self-reported.** `author-meta.json` timestamps are typed by the model: start equals finish in 2 of the 3 distinct Claude Code authorings on disk, and on the 2026-11-18 batch the self-reported total is 8,064 s against 10,870 s observed (the AC-MB4 window). `verdict.json` copies the self-reported figure.
- **The suite barely passes.** 3 of 10 tests passed, and all three are tests with no server write. Of the seven replays, four failed: two on the app's refused publish write, one because the Appium session could not open, one on a test defect. Three authorings aborted before any replay: a featured-image upload that never completed, an empty category list, and a menu with no Users item on this build. The publish write was already classified "never leaves the device" (`remoteAPIUnavailable`) and its repair attempt (R18, 2026-11-15) is recorded FAIL. The three aborts took 46 % of self-reported authoring time (43 % of observed time).
- **A PASS can still be unearned.** `replay_runtime.outcome_of([], {})` returns `pass`, and so does a call carrying only environment evidence; an unknown rung name reads as "not weaker"; a step record with no `amber` field reads as clean.
- **Nothing identifies what ran.** `intake.json` holds only the binary path; `skill_commit` was stamped from a tree with uncommitted helper changes; the vendored runtime hash is recorded at author time and not at report time.
- **Authored scripts cannot be replayed anywhere else.** All 12 scripts on disk hardcode their own run folder and the app bundle path, so an unedited copy writes into the original run and installs the original build. All 12 also read a `tunnel-host.txt` that each authoring agent created for itself after provision; no helper, skill or manifest owns that tunnel.
- **Drift is a placeholder.** The 20–30 %/release figure is unmeasured, one build is on disk, and three green scripts are too few to measure it.

**Goal:** build the smallest set of zero-model, agent-neutral instruments that make later numbers trustworthy, run one instrumented baseline, and replay green scripts across builds only when enough of them exist — with each measurement tied to a decision rule written before the data (§3).

---

## 2. Acceptance criteria (EARS — failure paths first)

### AC-MB0 — No regression; measurement runs are reproducible (Ubiquitous)
- **AC-MB0.1.** `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`, `python3 tooling/skill-sync/skill_sync.py check` and the OKF lint MUST exit `0` after every task; no run artifact / `.env` / capture / `__pycache__` enters this repository; `tooling/ldatm-authoring-skill/` stays byte-identical; held boards stay unstarted.
- **AC-MB0.2.** A live pipeline run that feeds §3 MUST execute from the integration checkout (`main`) at a committed skill tree — never from a lane worktree.

### AC-MB1 — The oracle fails closed (A4)
- **AC-MB1.1 (IF-THEN, never a pass on a gap).** IF `outcome_of` would otherwise return `pass`, `pass_with_deviation` or `amber` and an evidence gap exists, THEN it MUST return `fail`. Every existing fail path keeps its result and its evidence-based cause.
- **AC-MB1.2 (Ubiquitous, the gaps).** The evidence gaps are `no_terminal_signal` (the evidence lacks `terminal_signal_defined == true`), `no_step_records` (`records` — the setup and step records the script passes — is empty), `step_missing_amber` (a non-skipped record lacks a boolean `amber`) and `unknown_rung` (a non-skipped record's `authored_rung` or `resolving_rung` is absent or not in `RANK`). `weaker()` keeps its `AC-H2.3` guard (no `KeyError`).
- **AC-MB1.3 (IF-THEN, cause of a gap failure).** IF a gap turns the result into `fail`, THEN the cause MUST be the evidence-based class when the evidence carries a classifying signal (`environment`, `tunnel_down` or `infra_unreachable`, `data_shortfall`, an app dialog or device-log refusal), else `test`.
- **AC-MB1.4 (Ubiquitous, visible in the row).** The runtime MUST expose the gap list, and every replay row MUST carry `terminal_signal_defined`, `success_signal_observed`, and `evidence_gaps` when it is non-empty.
- **AC-MB1.5 (IF-THEN, independent re-derivation).** IF a `replay-log.jsonl` row claims `pass` or `pass_with_deviation` but does not carry `terminal_signal_defined == true` (`no_terminal_signal`) and `success_signal_observed == true` (`signal_not_observed`), or has no step records, or holds a non-skipped setup or step record without a boolean `amber` or with an unknown rung, THEN `report_build.py` MUST project that run as `fail` with cause `test` and write the codes of the gaps it found to `verdict.json.evidence_gaps`, regardless of what the script wrote. That list is empty when no pass claim was overridden. (A rebuilt verdict for a pre-hardening log therefore turns FAIL; that is intended.)

### AC-MB2 — Build and provenance identity, record-only (A2 in part; the recording half of A3)
- **AC-MB2.1 (IF-THEN, identity unavailable).** IF `target.app_path` is not a readable iOS `.app` directory with a parseable `Info.plist`, THEN `provision` MUST record `target.build.identity_status = "unavailable"` with a reason and `null` identity fields, and the provision outcome MUST NOT change because of it.
- **AC-MB2.2 (WHEN, identity).** WHEN `provision` writes `intake.json` for an iOS `.app`, the helper (never the model) MUST record `target.build = {identity_status: "ok", bundle_id, version, build_number, tree_sha256, hash_method: "sorted-tree-v1"}`. `sorted-tree-v1` is the sha256 over every file in sorted relative-path order, each contributing its relative path and the sha256 of its content (a symlink contributes its target string), excluding any path with a component named `_CodeSignature` at any depth.
- **AC-MB2.3 (Ubiquitous, reset script).** `provision.reset_script_sha256` MUST hold the sha256 of `target.reset_script` when that file is readable, else `null`.
- **AC-MB2.4 (WHEN, skill-tree stamp).** WHEN `provision` writes `intake.json`, it MUST record `provision.skill_tree = {head, dirty}`, computed by the helper with git over `tooling/ldatm-skills-bundle`, `.claude/skills/ldatm-*` and `.cursor/skills/ldatm-*`: `dirty` is `true` when any tracked change or untracked file exists there, and both fields are `null` when git or one of those paths is unavailable.
- **AC-MB2.5 (Ubiquitous, verdict provenance).** `verdict.json.provenance` MUST additionally carry `script_name` and `script_sha256` (the file in the run folder whose name is the base name of `author-meta.script_path`), `runtime_sha256` (the vendored `replay_runtime.py` in the run folder), `runtime_matches_author` (against `author-meta.runtime_sha256`), `skill_head` and `skill_tree_dirty` (copied from `intake.json`), `script_portable` (AC-MB5.2) and `build` (`bundle_id`, `version`, `build_number`, `tree_sha256`). A value that cannot be computed is `null`, never a default.
- **AC-MB2.6 (Ubiquitous, no enforcement).** Nothing in AC-MB2 refuses, blocks or re-classifies a run. Refuse-on-mismatch is deferred (§5).

### AC-MB3 — Readiness checks stop an unpassable run before authoring (A5)
- **AC-MB3.1 (IF-THEN, check fails).** IF an applicable readiness check exits non-zero or exceeds its timeout, THEN `provision` MUST set `provision.status = "failed"`, record `provision.readiness.status = "failed"` with the failing check's `id` and declared cause, skip the remaining checks, and exit non-zero — so no authoring stage starts.
- **AC-MB3.2 (IF-THEN, invalid manifest).** IF the manifest is malformed, or any check id or argv item contains secret-like content, THEN `provision` MUST fail with `provision.readiness.status = "invalid"` and run no check.
- **AC-MB3.3 (IF-THEN, not configured).** IF no manifest exists at `<subjects_root>/readiness/<bundle_id>.json` (or the bundle id is unavailable), THEN `provision.readiness.status` MUST be `"not_configured"` and provision proceeds — it MUST NOT read as passed.
- **AC-MB3.4 (WHEN, checks run).** WHEN a manifest exists, `provision` MUST run each applicable check in order, without a shell, with a required per-check timeout, and record per check `id`, `applicable`, `exit_code`, `timed_out`, `duration_s` and `cause_on_fail` (`data` | `infra` | `environment` | `app`), plus the manifest's path and sha256. A check with `applies_to` globs runs only when the test file name matches one; a check without them runs for every test.
- **AC-MB3.5 (Ubiquitous, no content).** Check stdout and stderr MUST NOT be written to `intake.json`. All app-specific check logic lives in the subjects workspace, never in this repository.
- **AC-MB3.6 (WHERE, OSS subject: the checks).** WHERE the subject is the OSS WordPress iOS app, the subjects workspace MUST hold a manifest with a check, carrying the matching cause, for each of these 2026-11-18 failure states that task `MB31` classifies as detectable before authoring: the refused publish write, the stuck featured-image upload, the empty category list and the missing Users menu item. The write check is an app-level canary applied only to tests that write.
- **AC-MB3.7 (Ubiquitous, stamp order).** Every path that sets `provision.status = "ready"` MUST stamp `intake.json.finished_at` after the last readiness check has finished, so readiness seconds belong to intake and never to authoring.
- **AC-MB3.8 (WHERE, OSS subject: the tunnel).** WHERE the subject needs a tunnel for the app to reach its site, the manifest's first entry MUST be a subject-side command — never a model call — that brings the tunnel up and writes its host to `tunnel-host.txt` in the run folder, so that the later checks and the authored script use that one tunnel.

### AC-MB4 — Observed authoring time (the stage-time half of A1)
The window reads no time value typed by a model. Its bounds are a provision stamp, a filesystem modification time and, when present, a clock read by the running script. It is an upper bound on authoring effort: it includes any wait before the agent starts. Two things are not detected: a second provision after authoring began, which moves the start, and a copy of a run folder authored under AC-MB5.1 that lacks the `carried_from` marker.
- **AC-MB4.1 (IF-THEN, carried run).** IF `author-meta.json` carries `carried_from`, THEN `verdict.json.authoring_window.status` MUST be `"carried"` with `null` bounds and `null` seconds, because no authoring happened in that run.
- **AC-MB4.2 (IF-THEN, invalid window).** IF `provision.status` is not `"ready"`, or a bound is missing, unparseable or lacks a UTC offset, or the end is not later than the start, or `author-meta.script_path` is an absolute path outside the run folder (a copied run), THEN `authoring_window.status` MUST be `"invalid"` with a `reason` and `seconds = null` — never zero and never the self-reported duration.
- **AC-MB4.3 (WHEN, bounds).** WHEN `report_build.py` builds a verdict, it MUST set the window start to `intake.json.finished_at` and the window end to the earlier of the filesystem modification time of `author-meta.json` and the earliest `replay-log.jsonl` row `started_at` (when any row carries one), and record `authoring_window = {status: "ok", start, end, end_source, seconds, reason: null}` with `end_source` either `author_meta_mtime` or `replay_start`.
- **AC-MB4.4 (Ubiquitous, companions).** `authoring_window` MUST also carry `resolve_s` (the `duration_s` of `navigation-trace.json` when that file exists, else `null`) and `script_modified_after_end` (whether the script file was modified after the window end; `null` when there is no script).
- **AC-MB4.5 (Ubiquitous, no model-typed time).** The window MUST NOT read `author-meta.started_at`, `author-meta.finished_at` or `author-meta.duration_s`.
- **AC-MB4.6 (Ubiquitous, labelled).** `verdict.md` and `verdict.html` MUST print the observed window and label the author stage duration "self-reported".
- **AC-MB4.7 (Ubiquitous, stable on rebuild).** Rebuilding a verdict from an unchanged run folder MUST produce an identical `authoring_window`.

### AC-MB5 — Authored-script contract additions
These rules are carried by skill prose. A helper checks only AC-MB5.2; the others are verified by listing misses in the results.
- **AC-MB5.1 (Ubiquitous, portable script).** The authored script MUST take its run folder from its own file location and read the app path, simulator id, Appium URL, reset script and credentials path from that folder's `intake.json` at run time; it MUST NOT contain an absolute path to a run folder or an app bundle; and `author-meta.script_path` MUST be the script's file name.
- **AC-MB5.2 (IF-THEN, portability flag).** IF the script file contains the run id or the value of `target.app_path` as a literal, THEN `report_build.py` MUST set `provenance.script_portable = false`; otherwise `true`, and `null` when there is no script.
- **AC-MB5.3 (IF-THEN, failure source — the capture half of A8).** IF a replay run ends `fail` or `amber` while its session is alive, THEN the script MUST save the live page source once, at the first failing or amber step, to `<run_dir>/failure-sources/run-<n>.xml` and record `failure_source_path` in the row. IF the session is dead, THEN `failure_source_path` MUST be `null`. A session counts as alive unless the row's cause is `session_crash`. The capture is one bounded attempt and MUST NOT change the result or cause.
- **AC-MB5.4 (IF-THEN, no-progress bound).** IF authoring makes 3 consecutive failed attempts to commit one step, or spends 8 minutes on one step without committing it, THEN — unless `policies.on_unlocated_step` routes that step to the resolve studio first (AC-3.1) — it MUST stop, write `author-meta.json` with `status = "attempted_and_failed"` and a `failure_reason` beginning `no_progress:`, and never swap in a different test. The authoring agent counts its own attempts and no helper verifies them; the only observable is the `failure_reason` prefix, which the results list beside each abort's observed seconds.
- **AC-MB5.5 (Ubiquitous, run inputs).** Any other run-scoped input the script needs (for the OSS subject, the site host in `tunnel-host.txt`) MUST be read from a file in its run folder that `author-meta.json` names in `run_inputs`.

### AC-MB6 — Retro measure of the earlier runs, recorded once (A7)
- **AC-MB6.1 (IF-THEN, not recoverable).** IF a metric could not be recovered (tokens and cost for every Cursor-authored run), THEN the results note MUST say "not recoverable", not an estimate presented as measured.
- **AC-MB6.2 (Ubiquitous, one-off).** The retro is the offline reading made on 2026-11-19 and recorded in the feasibility note. The results note MUST carry its tables with every value tagged by derivation — the store and its version, the window used, "recorded requests only" for Claude Code token figures and "estimate" for cost. No retro script enters `_ldatm/` or the skill bundle, and no further retro measurement is part of this spec.

### AC-MB7 — Instrumented baseline batch
- **AC-MB7.1 (precondition, write path).** Before the batch, the server-write defect MUST have a recorded outcome from one half-day timeboxed attempt: fixed — one scripted publish completes with no error dialog and the post exists server-side — or FAIL with the classification reached. A FAIL does not stop the batch; in that branch the write tests are expected to stop at readiness.
- **AC-MB7.2 (IF-THEN, dirty run).** IF a run's `provision.skill_tree.dirty` is `true` or `null`, THEN that run MUST be flagged and excluded from every aggregate and every per-group figure, before any grouping.
- **AC-MB7.3 (WHEN, the batch).** WHEN the batch runs, it MUST use the same ten prose tests as 2026-11-18, `run_profile = single` and one Glance approval, with the results-note tables and §3 rules committed before the first run. The agent and model are whatever the owner selects when the batch starts; this spec pins neither.
- **AC-MB7.4 (Ubiquitous, per-test results).** The results note MUST report per test: agent, model, author status, failure reason and steps authored (read from `author-meta.json` and tagged self-reported); verdict; cause; readiness status and blocked seconds; observed authoring seconds with its end source, `resolve_s` and the script-modified flag; replay time; rung counts; the verdict's `evidence_gaps` and, tagged script-reported, the row's; `script_portable`; and whether each non-pass replay with a live session has its failure source. The intake stage duration is not reported, because in a batch it includes queueing.
- **AC-MB7.5 (Ubiquitous, batch figures).** The results note MUST report for the batch: the earned-PASS count (verdict `PASS`), the abort share of observed authoring time (§3 DR-2), and the readiness-blocked count and seconds (the sum of readiness check durations).
- **AC-MB7.6 (IF-THEN, mixed batch).** IF the batch's runs do not all report the same agent and model, THEN each batch figure MUST also be stated per agent-and-model group with its n, and a run with no `author-meta.json` MUST be listed as "no agent recorded".
- **AC-MB7.7 (Ubiquitous, computed not transcribed).** Every batch and drift figure in the results note MUST equal the output of a zero-model script kept with the runs in the subjects workspace, whose sha256 the note cites, and MUST carry an honesty tag. That script reads `intake.json`, `verdict.json`, `replay-log.jsonl`, the existence of failure-source files, and `author-meta.json` except its three time fields. The retro tables of AC-MB6 are carried over as recorded and are exempt.
- **AC-MB7.8 (IF-THEN, replay killed by infrastructure).** IF a baseline replay ends `fail` with cause `environment`, `infra` or `session_crash`, THEN it MUST be listed separately and repeated once in a fresh folder by the AC-MB8.2 copy protocol, both results reported, and the script counted as an earned PASS only when the repeat's verdict is `PASS`.

### AC-MB8 — Cross-build drift replay, gated (A6)
- **AC-MB8.1 (IF-THEN, gate).** IF fewer than 5 scripts survive the control arm, or fewer than two other builds — the nearest newer minor release and one about three minor releases newer, identified by `target.build.version` — are obtained inside the one-day build timebox, THEN the drift wave MUST NOT start; the shortfall is recorded and the board returns to `sdd-replan`.
- **AC-MB8.2 (WHEN, control arm).** WHEN the gate is evaluated, each earned-PASS script whose `script_portable` is `true` MUST be replayed 3 times, zero-model, on its authoring build. Each replay runs in a fresh `single` run folder whose intake has the source run's `target.build.tree_sha256` and `provision.reset_script_sha256`, and which holds a copy of the script, its vendored runtime, its `author-meta.json` with `carried_from` added, and fresh run inputs (AC-MB5.5). The source run's `replay-log.jsonl` MUST be byte-identical afterwards.
- **AC-MB8.3 (WHEN, drift arm).** WHEN the gate passes, each surviving script MUST be replayed 3 times on each other build by the same protocol under a fresh approved intake naming that build, unedited (`script_sha256` equal to the source run's), with its vendored runtime unchanged (`runtime_matches_author == true`), zero-model. Which build a replay installed is confirmed once per script and build by the supervisor from the simulator; no artifact records it.
- **AC-MB8.4 (Ubiquitous, survival).** A script survives on a build when its verdict is `PASS` on 3 of 3 replays. One or two passes is "flaky"; any `AMBER` is "deviation"; both count as not survived and are listed separately. A replay that fails with cause `environment`, `infra` or `session_crash` is repeated once, and if it fails that way again the script is left out for that build and n is restated. A control or drift provision that fails readiness is recorded as "blocked at readiness" with the check id, and the script is likewise left out for that build.
- **AC-MB8.5 (Ubiquitous, results).** The results note MUST tabulate per script and build: the three results; cause; the first failing step — the first step of that script's control row that has no record in the replay's row — with its authored rung from the control row; whether a failure source was captured; and the script's self-reported authoring agent and model. In aggregate it MUST state script-level survival per build, and step-level survival by rung — steps reached that resolved on their authored rung or a stronger one, over steps reached, counting the first failing step as reached — with n beside every rate.

---

## 3. Decision rules (written before the data)

| Rule | Measurement | Decision |
|---|---|---|
| **DR-2** | Abort share: observed seconds of runs whose author status is `attempted_and_failed`, over observed seconds of all runs with a valid window (AC-MB4), pooled across the batch with any per-group split beside it. Evaluated only when at least 5 runs have a valid window; otherwise "not evaluated". | At or below 20 % → readiness and the no-progress bound are done. Above 20 % → each abort is examined: a state a readiness check should have caught sends that check back for repair; a `no_progress:` stop sends the bound's values back for revision; an abort with no stated reason is a contract miss, fixed in the skill prose first. The comparator is 43 % on the 2026-11-18 batch, which Cursor with grok-4.7 authored and whose windows include each agent's own tunnel setup; it is a reference, not a like-for-like baseline. |
| **DR-3** | Earned-PASS count under the fail-closed oracle (AC-MB1, AC-MB7). A record, not a threshold. | Reported as is. Task `MB43` gives the direct oracle reading: the three existing 2026-11-18 pass folders, rebuilt under the new report, must stay `PASS`. A 2026-11-18 pass that fails in the new batch is listed with its cause and its row's script-reported `evidence_gaps`; no label is attached. |
| **DR-4** | The lower of the two other builds' script-level survival rates (AC-MB8.4). | At or above 80 % → whole-script carry-forward (brainstorm B3) is the next Tier-B spec. Below 50 % → drift forensics (B7) first. Between → more builds before deciding. The 20–30 % placeholder is replaced by the measured figure with its n. |
| ~~DR-1~~ | ~~Baseline shares of authoring wall time: `model` versus `tool_shell`.~~ | ~~The share at or above 60 % names the next lever.~~ **Retired:** no agent-neutral input. |
| ~~DR-5~~ | ~~Tokens per earned PASS.~~ | ~~Recorded only.~~ **Removed** with token tracking. |

**If the write-path attempt fails.** With `MB31` FAIL, the write tests (01, 02, 03, 06, 07) stop at readiness, and so does test 09 once the Users-menu check exists. Four tests are authored (04, 05, 08, 10). DR-2 then reads "not evaluated" (fewer than five windows), DR-3 is a record, and Wave 4 cannot start (at most four green scripts against a gate of five). In that branch the batch is an instrument shake-down: it delivers the earned-PASS count under the fail-closed oracle, the readiness-blocked count and seconds, the observed authoring times and the contract-miss lists, and it decides nothing. The next step is then the owner's call.

**What the retro says about DR-1's question.** It cannot be answered from this data. The indicative reading for the 2026-11-18 batch is a model share of 40 % and a shell share of 59 % on self-reported windows, and 55 % and 45 % on provision-to-replay windows. Neither reaches 60 % in aggregate; which share, if any, reaches 60 % differs between the three windows tried in 6 of 10 runs; and the split measures what the agent loop was blocked on, not model work versus shell work (1,744 of the 4,767 shell seconds are waits on backgrounded jobs). The choice between the observe/act helper (B1/B2) and wait discipline (B5) therefore falls to the owner.

---

## 4. Traceability (`Brainstorm item ↔ AC ↔ Task`)

| Item | AC | Tasks |
|---|---|---|
| A4 fail-closed oracle | AC-MB1 | MB10, MB11, MB16, MB43 |
| A2 build identity (in part); A3 recording half | AC-MB2 | MB12, MB13 |
| A5 data-state preflight (named "readiness" here; "preflight" already means form discovery) | AC-MB3 | MB15, MB32, MB42 |
| A1 stage-time half: observed authoring time | AC-MB4 | MB14, MB60, MB62, MB63 |
| Script contract: portability and run inputs (needed by A6), A8 capture half, no-progress bound | AC-MB5 | MB13, MB16, MB52 |
| A7 retro measure | AC-MB6 | MB50 |
| Write-path second attempt; instrumented batch | AC-MB7 | MB31, MB50, MB51, MB52, MB64 |
| A6 drift replay | AC-MB8 | MB60, MB61, MB62, MB63, MB64 |
| Gates and reproducibility | AC-MB0 | MB00, MB01, MB02, MB40, MB41, MB51, MB70 |

---

## 5. Non-goals

- **No token or cost tracking (owner, 2026-11-19).** As a consequence of the same finding, model turns, tool calls and any model-versus-shell time split are not recorded either (§6, item 2). No helper reads a coding agent's transcript or application database. Agent and model identity stays self-reported in `author-meta.json`: the agent and base model agreed with store evidence on all 15 runs on disk, and the model variant is ambiguous for the ten batch runs. What a later usage record would need is listed in the feasibility note.
- **Deferred by the owner (2026-11-19).** A3 enforcement — hash seal-and-verify and any refuse-on-mismatch: "hash checking / validation is for later stages". The three offline studies of A8: "A8 will check when we will plan for other tiers". Only their record-only pieces are built (AC-MB2.5, AC-MB5.3).
- **Not built:** any Tier B, C or D item — no observe/act helper, shared engine, carry-forward mechanism (AC-MB8 uses a manual copy protocol), sub-flow, screen anchor, catalog, graph or memo.
- **Unchanged:** the locator ladder and its order, the `single` / `rehearsal` profiles, the seven cause classes, the one human gate, the Glance form, and `stage_durations_s` with its keys. The skills' `stop_loss_usd` policy stays written and unmeasured. No new human loop.
- **No cost enforcement**, no new dependency (stdlib and the git command line only), no new test subject or corpus.
- **Not reproducible from this repository alone:** the batch and drift figures are computed by a script kept with the runs, outside Git (AC-MB7.7).
- **Regulated-target questions stay open:** whether build identity may be projected into a verdict is settled here for the OSS subject only.

No ADR is raised: nothing here changes a decision of ADR 0018, 0019 or 0020, adds a human loop, or widens the shared runtime beyond oracle logic. One new abstraction is introduced and justified in the task board's plan section (the readiness manifest).

---

## 6. Clarify — questions, answers, and what was decided afterwards

**The questions as asked, and the owner's answers (2026-11-19).**

- **CQ-MB1 — Baseline agent and model.** Run the baseline on Claude Code with one pinned model named at sign-off, or on Cursor, or on both? **Answer, verbatim:** "no. we need flexibility of choosing at runtime. we cann't pin now. if it is not feasible, then lets drop this token / cost tracking and focus on other specs."
- **CQ-MB2 — Server-write second attempt.** Spend one more half-day timebox on the write path, starting from app-side causes, then run the baseline whatever the outcome? **Accepted.**
- **CQ-MB3 — No-progress bound.** Stop after 3 consecutive failed attempts on one step, or 8 minutes on one step without committing it? **Accepted.** (The three 2026-11-18 aborts averaged about 21 minutes self-reported and 26 minutes observed, under the 60-minute stop-loss.)
- **CQ-MB4 — Drift gate.** Start drift only with at least 5 scripts green on 3 of 3 control replays and 2 other builds (the nearest newer minor release and one about three minors newer), k = 3, build timebox one day? **Accepted.**
- **CQ-MB5 — Decision thresholds.** Accept DR-1, DR-2 and DR-4 as written? **Accepted.**

**What the feasibility check found (same day).** Per-run token and cost figures are absent from Cursor's local stores, untested through Cursor hooks, and available for Claude Code only as an approximate figure that moves with the inferred stage boundary. Tracking that works for whichever agent is chosen at runtime is therefore not shown to be feasible.

**Decided or changed after the answers — put to the owner for confirmation, each with its alternative where there is one.**

| # | Item | Why, and the alternative where there is one |
|---|---|---|
| 1 | Token and cost tracking is removed (the telemetry helper, its criteria and DR-5) without testing the Cursor hook channel; `MB00` removes the probe. | The `CQ-MB1` answer. Alternative: send one short prompt in Cursor first, so the installed probe fires once, and decide on its result. |
| 2 | DR-1 is retired; model turns, tool calls and the time split are not recorded. | They have the same sources as tokens. DR-1 was accepted "as written" under `CQ-MB5`, so this needs a fresh yes. |
| 3 | DR-2 is re-based on the observed window (46 % self-reported becomes 43 % observed), its terms are defined, and it is evaluated only with at least 5 valid windows. | The self-reported duration is not a measurement. |
| 4 | AC-MB4 is added: an observed authoring window in the verdict. | DR-2 and the per-test results need a time no model types. |
| 5 | AC-MB5.1, AC-MB5.2 and AC-MB5.5 are added: authored scripts must be portable and name their run inputs. | Drift replay (A6, AC-MB8) is impossible with the scripts as they are written today. |
| 6 | AC-MB6 keeps the one-off retro tables, which include one-time token and cost-estimate figures for three Claude Code runs. | They are recorded history, not tracking. Alternative: leave those two columns out. |
| 7 | AC-MB7.6 and AC-MB7.8 are added: per-group figures when a batch mixes agents or models, and one repeat for a baseline replay killed by infrastructure. | A consequence of runtime choice; and one infrastructure death should not remove a script from the count. |
| 8 | AC-MB3.8 is added: readiness brings the tunnel up before provision. | Until now each authoring agent started its own; app-level checks cannot run without it. It moves roughly 2.5 to 8 minutes per test out of the authoring window relative to 2026-11-18. |
| 9 | DR-3, DR-4 and AC-MB8 gained definitions (DR-3 is a record; survival is 3 of 3; the lower build decides; control and drift copy runs). | They could not be computed as first written. |
| 10 | "Focus on other specs" is read as: continue with the remaining items of this spec. | Alternative: stop this spec at the oracle and readiness items (AC-MB1 to AC-MB3) and drop the batch and drift waves. |
| 11 | If the write-path attempt fails, the batch still runs, as accepted under `CQ-MB2`, but only four tests are authored, no decision rule is evaluated and drift cannot start (§3). | Stated so the `CQ-MB2` and `CQ-MB4` answers are confirmed with this consequence in view. Alternative: decide after `MB31` whether to run the batch. |

**Sign-off record.** `CQ-MB1..CQ-MB5` answered as above on 2026-11-19. Confirmation of items 1–11: **given by the owner on 2026-11-19 — "Confirm all 11" — every item as written, no alternative taken.** So: tracking is dropped without the hook test (item 1), the one-off retro figures stay (item 6), the spec continues through the batch and drift waves (item 10), and the batch runs even if the write-path attempt fails (item 11).

The task list is [`../plans/ldatm-measurement-baseline.tasks.md`](../plans/ldatm-measurement-baseline.tasks.md).
