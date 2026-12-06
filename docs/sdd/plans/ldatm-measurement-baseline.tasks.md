---
type: plan
title: 'Tasks: ldatm-* measurement baseline (one-worktree plan)'
description: >-
  Task board and light plan for the ldatm-measurement-baseline spec. Records the
  design choices, the file-level touchpoints, which work is worth running in
  parallel and what a worktree costs in this repository, then the atomic tasks
  MB00–MB70 with one pass/fail check each.
tags: [sdd, plan, tasks, mobile-test-automation, ldatm-skills, measurement, worktrees]
---

# ldatm-measurement-baseline — Tasks

**Status: APPROVED 2026-11-19 — written for the owner's answers to `CQ-MB1..CQ-MB5` and for the eleven post-answer items listed in the spec's §6, which the owner confirmed as written. MB00–MB02, MB10–MB16, and MB31–MB52 done. `MB31` is FAIL, class app. DR-2 is not evaluated. DR-3 earned PASS is 4. Drift has not started. `main` batch-record commit is `d5d4d7c`.** Law: [`../specs/ldatm-measurement-baseline.spec.md`](../specs/ldatm-measurement-baseline.spec.md). Evidence: [`../../research/mobile-test-automation-authoring-intelligence-brainstorm.md`](../../research/mobile-test-automation-authoring-intelligence-brainstorm.md) and [`../../research/mobile-test-automation-ldatm-usage-telemetry-feasibility.md`](../../research/mobile-test-automation-ldatm-usage-telemetry-feasibility.md). Light-spec carve-out: one spec plus this board, no separate plan document. Task ids `MB00…MB70` are disjoint from `P00–P12`, `H00–H10`, `T01–T43`, `A01–A45`, `R01–R18`.

---

## Plan

### Design choices (least machinery that satisfies the criteria)

| Choice | What it buys | Simpler thing rejected, and why |
|---|---|---|
| A gap can only turn a would-be pass into a fail; every existing fail path and its cause stay as they are. `report_build.py` re-derives the gaps from the log row | Environment, infra and data causes stay reachable on the early-failure path every script uses, and the verdict no longer depends on the script having called the oracle correctly | Failing on a gap before the existing checks — relabels environment and infra failures as `test`. Runtime only — the script writes `result` itself |
| The skill-tree state is stamped once by `provision` into `intake.json`; the report copies it | Describes the tree the run actually used, exists even for runs that never reach report, and does not change when a verdict is rebuilt | Computing it at report time — a later commit or edit would silently flip old runs |
| Script and runtime hashes are computed by `report_build.py` from the files in the run folder | Records which script and oracle graded a run with no change to authored scripts or the runtime | Stamping at replay start — needs new emitted code in every script or new shared runtime code |
| Authoring time is one window for every agent: provision stamp to the modification time of `author-meta.json`, capped by the first replay start | No agent store, no new prose, the same rule for authored and aborted runs, and the same answer on every rebuild | Helper-written stage marks called from skill prose — a new helper and a call the model can forget. The replay row's own start as the primary end — it is stamped by model-written code and missing from 5 of 12 logs on disk |
| Scripts become portable by contract, and the report flags a script that is not | Drift and control replays can run an unedited copy in a new folder | Editing the path in each copy — the script hash then differs and "unedited" cannot be checked |
| Readiness runs inside `intake_form.py provision` and writes `provision.readiness` | Reuses the existing "provision ready" gate, so the lifecycle router needs no new stage or artifact | A standalone helper and sidecar — a second gate to route on |
| Readiness is one generic check kind: a command with a timeout and a declared cause, listed in a manifest in the subjects workspace (new abstraction) | Every app-specific assertion stays outside Git; a backend probe and an app-level canary are the same kind | Built-in HTTP / SQL / simulator check kinds — app knowledge inside the helper |
| Results figures come from a zero-model script kept with the runs | A figure must match a script's output instead of being typed in. The script itself is outside Git and untested, which the spec states as a limit | A figure typed into the note by the supervising agent |
| The tunnel is brought up by the readiness manifest's first entry and its host is a named run input | App-level checks can run at provision, and a copied script finds its host in the new folder | Each authoring agent starting its own tunnel after provision — readiness cannot use it and a copy cannot find it |
| Drift uses a manual copy protocol and one `single` run folder per replay | No carry-forward mechanism is built before DR-4 says it is worth building, and each folder's verdict keeps its normal meaning | A carry-forward CLI — that is brainstorm item B3, out of scope |

No new library dependency: `plistlib`, `hashlib`, `subprocess`, `fnmatch` and `json` are standard library, and the git command line is already required. No new helper file and no new schema file: every change lands in files that exist today.

### File-level touchpoints and single writers

| Lane | Where it runs | Writes (single writer for these files) | Tasks |
|---|---|---|---|
| **0 — supervisor and device** | `main` checkout | This board, the spec, the results note; everything under `~/Documents/LDATm-subjects/` | MB00–MB02, MB31–MB32, MB40–MB70 |
| **A — core** | worktree `mb-core`, branch `baseline/mb-core` | `_ldatm/replay_runtime.py`, `_ldatm/report_build.py`, `_ldatm/intake_form.py`, `_ldatm/schema_check.py`, `_ldatm/schemas/intake.schema.json`, `_ldatm/schemas/verdict.schema.json`, the `SKILL.md` of `ldatm-author`, `ldatm-replay`, `ldatm-intake`, `ldatm-report` and `ldatm-lifecycle`, and their two projections | MB10–MB16 |

Paths are under `tooling/ldatm-skills-bundle/`. Lane A must keep the names the subjects-side batch form imports from `intake_form.py` (`build_intake_manifest`, `_write_secret_file`, `GLANCE_TOKEN_NAME`); `MB40` checks that.

### What is worth running in parallel

**Parallel (Lane A starts after `MB02`, Lane 0 after `MB01`):** `{ MB10 → MB11 → MB12 → MB13 → MB14 → MB15 → MB16 }` ∥ `{ MB31 → MB32 }`.

- Lane 0 writes only the subjects workspace, so the half-day write-path attempt (`MB31`) and the subject's readiness manifest (`MB32`) proceed while Lane A edits the helpers.

**Serial, and why:**

- **Inside Lane A.** `MB11`, `MB13` and `MB14` all edit `report_build.py`; `MB12` and `MB15` both edit the one provision-writer in `intake_form.py`; `MB15` needs the bundle id from `MB12`. A second code lane would hold one small task and cost a second worktree, session and merge.
- **Everything on the device.** One simulator, one Appium port, one local site and one tunnel: `MB31`, `MB42`, `MB51`, `MB60`, `MB62` and `MB63` cannot overlap each other, whatever the worktree layout.
- **Integration, the batch and drift.** Each consumes the merged result of what precedes it.

With usage tracking dropped there is no second code lane left: the telemetry helper was the only work that touched no existing file. Parallelism now means exactly one thing — code alongside device work. The critical path is device time (the write-path timebox, about four hours of batch, then drift), which no lane layout shortens.

### What a worktree costs here (measured 2026-11-19)

| Item | Finding |
|---|---|
| Create | `git worktree add` in seconds; 47 MB each |
| Per-worktree environment | None. Helpers are standard library; `.ldatm/`, `.sdd/`, `.okf/` bindings and both skill projections are tracked, so a session opened at the worktree root has them |
| Gates per merge | `run_selftests.py` 4.4 s, `skill_sync.py check` 0.2 s, OKF lint 0.1 s |
| Merge conflicts | None expected: only Lane A edits tracked code, and `main` adds only documents |
| **Hard prerequisite** | The hardening wave is uncommitted (12 modified files plus untracked `replay_runtime.py`). A worktree cut from today's `HEAD` would not contain it. `MB01` must land first |
| **Live runs** | Never from a lane. `helpers_dir` resolves relative to the open workspace, the batch form pins the `main` checkout path, and the skill-tree stamp would name an unmerged branch (AC-MB0.2) |
| Supervision | One extra agent session to brief and one diff to review |
| Hygiene | 12 earlier worktrees (569 MB) are still registered, all already merged into `main`. `MB41` removes this board's one; removing the old twelve is the owner's call |

**Conclusion: one worktree.** Its purpose is isolation rather than speed: device work on `main` calls the helpers in that checkout, so they must not be half-edited while `MB31` runs.

### Worktree commands (supervisor, from the `main` checkout)

```bash
git worktree add ../LDATm-worktrees/mb-core -b baseline/mb-core
# after the lane's gates are green and its diff is reviewed:
git merge --no-ff baseline/mb-core
git worktree remove ../LDATm-worktrees/mb-core && git branch -d baseline/mb-core
```

**Lane prompt.** "Open `../LDATm-worktrees/mb-core`. Read the spec and this board. `/sdd-implement` tasks `MB10`–`MB16` in order. Edit only Lane A's files. No device, no live run, no commit to `main`."

---

## Standing rules on every task

1. Helpers live in `tooling/ldatm-skills-bundle/_ldatm/`, are standard-library only, and run with `python3 -B`. No `.py` or `__pycache__` in synced `ldatm-*` member directories.
2. Run outputs, `.env`, captures, authored scripts, readiness manifests and one-off analysis scripts stay in `~/Documents/LDATm-subjects/` — nothing app-specific in this repository (AC-MB0.1 / G3).
3. `tooling/ldatm-authoring-skill/` stays byte-identical (AC-0.4).
4. Merge gate: `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`, `python3 tooling/skill-sync/skill_sync.py check` and the OKF lint exit `0`, in the lane before merge and on `main` after.
5. Red → green: add the failing `selftest` assertion that encodes the criterion, then make it pass. No model call in `provision`, `replay` or `report`. No helper reads a coding agent's transcript or application database.
6. One writer per file (table above). Only the supervisor edits this board, the spec and the results note.
7. Commit only when the owner asks. Three failures of one step stop the slice and return to `sdd-replan`.

---

### Wave 0 — Base (Lane 0, serial)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification |
|----|------------------------------|---------|------|------------------------|
| MB00 | Remove the untracked Cursor hook probe: delete `.cursor/hooks.json` and `.cursor/hooks/`. Note under this table that the Cursor hook route was not tested | sign-off | AC-MB0.1 | `git status --short -- .cursor/hooks.json .cursor/hooks` prints nothing; the "not tested" line is present |
| MB01 | Owner-approved commit on `main` of the hardening wave and the pending research, spec and plan documents | MB00 | AC-MB0.1, AC-MB0.2 | `git status --porcelain` is empty; the three gates exit `0`; the new `HEAD` is reported to the owner |
| MB02 | Create the `mb-core` worktree with the command above | MB01 | AC-MB0.1 | `git worktree list` shows `mb-core` at the `MB01` commit; `run_selftests.py` exits `0` in it |

**MB00 (2026-11-19).** The Cursor hook route was not tested. The untracked probe (`.cursor/hooks.json` and `.cursor/hooks/telemetry_probe.py`) was removed without a capture. Token and cost tracking stays dropped (spec §6 item 1).

**MB01 (2026-11-19).** Owner approved the commit on `main`. `HEAD` is `654c005` (`654c005568280d75713d405b21a77eb9582fb0d6`). The three gates exited 0. `git status --porcelain` was empty at that commit.

**MB02 (2026-11-19).** Worktree `/Users/rajnishkhatri/Documents/LDATm-worktrees/mb-core` is branch `baseline/mb-core` at `654c005`. `run_selftests.py` exited 0 in that worktree.

**MB10–MB16 (2026-11-19).** Implemented in the worktree by the lane session. Committed on `baseline/mb-core` as `531c65e`. The diff is the 21 Lane A files only; `tooling/ldatm-authoring-skill/` is untouched. Each task had a recorded red assertion before its green exit 0.

**MB40 (2026-11-19).** Merged `baseline/mb-core` into `main` with no conflict. Merge commit `1984599` (`1984599f61326a2563a9d185cf914ee0e6fd5d0d`). On `main`, `run_selftests.py` exited 0 (schema_check, intake_form, resolve_studio, report_build, replay_runtime), and `skill_sync.py check` and `okf_lint.py` exited 0. `git diff tooling/ldatm-authoring-skill/` was empty. The subjects-side batch form imported `build_intake_manifest`, `_write_secret_file`, and `GLANCE_TOKEN_NAME` from the merged helpers and rendered its page; no approval was submitted.

**MB41 (2026-11-19).** Worktree `mb-core` removed. Branch `baseline/mb-core` deleted after the merge (`531c65e`). `git worktree list` no longer shows `mb-core`. This board record is commit `2ce4f82`.

**MB43 (2026-11-19).** Copies under `~/Documents/LDATm-subjects/captures/mb43-oracle/`, rebuilt with the merged `report_build.py`. The three 2026-11-18 passes (04 gallery-block, 05 image-optimization, 10 view-site) stayed `PASS` with `evidence_gaps: []`. The two pre-hardening passes whose replay rows lack a terminal signal (`run-20261117-203535`, `run-20261117-gallery-smoke`) turned `FAIL` with `evidence_gaps: ["no_terminal_signal", "signal_not_observed"]`. Each original `verdict.json` sha256 was unchanged. `run-20261117-225348` already carries the signal, so it was not one of the two pre-hardening folders.

**MB31 (2026-11-19): FAIL, class app.** One scripted publish on `accessing-accuracy-stunning-treating.trycloudflare.com` showed "An error occured" / "Something went wrong". The phone logged `remoteAPIUnavailable`. No post was created. Evidence: `~/Documents/LDATm-subjects/captures/mb31-serverwrite/`. Refused publish: app, detectable before authoring: yes, `runs/run-20261118-121627-01-create-blank-page`. Stuck featured-image upload: environment, detectable before authoring: yes, `runs/run-20261118-121627-03-featured-image-add-remove/author-meta.json`. Empty category list: app, detectable before authoring: yes, `runs/run-20261118-121627-06-post-with-category-and-tag/author-meta.json`. Missing Users menu: app, detectable before authoring: yes, `runs/run-20261118-121627-09-users-screen-loads/author-meta.json`.

**MB32 (2026-11-19).** Manifest `~/Documents/LDATm-subjects/readiness/org.wordpress.json`. Commands in `readiness/bin/ldatm_readiness.py`. Teardown argv is `readiness/teardown.json` (`tunnel-down`). Hand run in `captures/mb32-readiness/run`: tunnel, reset, backend, category `mobile-qa`, and a 1×1 media upload each exited 0, and `tunnel-host.txt` was written. `users` exited 1 (permanent on WordPress iOS 25.4.2). `write` exited 1 because `MB31` is FAIL. Teardown stopped only the tunnel that run started.

**MB42 (2026-11-19).** Live `provision --skip-boot` from `main`, intakes bound with `apply-json`. Record: `~/Documents/LDATm-subjects/captures/mb42-readiness/results.json`. No case wrote `author-meta.json` or a script. `category-absent-2`: `failed` / `category-mobile-qa` / `app`, `tunnel-host.txt` present (the first tunnel name did not answer; that attempt is `category-absent`). `media-unwritable`: `failed` / `featured-image-upload` / `environment`. `users-permanent`: `failed` / `users-menu` / `app` — the lifecycle failing case, stopped before authoring. `write-canary`: `failed` / `write-canary` / `app`. After the baseline restore, `restored-gallery`: `ready` / `readiness.status` `passed`. A write test stays failed because `MB31` is FAIL. None of the readiness objects were `invalid`.

**MB50 (2026-11-19).** Results note [`../../research/mobile-test-automation-ldatm-measurement-baseline-results.md`](../../research/mobile-test-automation-ldatm-measurement-baseline-results.md). Empty per-test and batch tables, DR-2, DR-3, and DR-4 copied from the spec, MB31 and MB43 outcomes recorded, retro tables carried from the feasibility note with their derivation tags. States that tokens and cost for the Cursor-authored runs are not recoverable. Committed before any batch run.

**MB51 (2026-11-19).** Batch `batch-20261120-011126`, one Glance approval, `single`, agent Cursor, model grok-4.7, from `main` at `b5035bc`. Five write tests failed readiness on `write-canary` / `app`. Users failed on `users-menu` / `app`. Gallery, image-optimization, undo-redo, and view-site authored in fresh contexts, each replayed once, and each verdict is `PASS` with `evidence_gaps: []`, an `ok` authoring window, and `script_portable: true`. No replay needed a repeat. No script was written for a readiness failure.

**MB52 (2026-11-19).** Figures from `~/Documents/LDATm-subjects/runs/batch-20261120-011126/measure_batch.py`, sha256 `8be4ea8a0b5f65031d4ddce853c8d6942c784ad7846bee1f0790dae301f47c20`. Earned PASS 4. Readiness-blocked 6 runs, 313.42 s. DR-2 not evaluated (4 valid windows). DR-3 record is 4. No dirty run, no abort, no infrastructure repeat, no contract miss. The results note cites that sha256.

---

### Wave 1 — Lane A: core (worktree `mb-core`, serial inside)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| MB10 | `_ldatm/replay_runtime.py`: add `evidence_gaps(records, evidence) -> list[str]`. In `outcome_of`, wherever the result would be `pass`, `pass_with_deviation` or `amber` and the list is non-empty, return `fail` with the evidence-based cause when the evidence carries a classifying signal, else `test`. Leave every existing fail path as it is. Update existing selftest fixtures to carry complete records | MB02 | AC-MB1.1, AC-MB1.2, AC-MB1.3, AC-MB1.4 | `replay_runtime.py selftest` exits `0`: `outcome_of([], {})` is `fail`/`test` (was `pass`); `outcome_of([], {"environment": True})` is `fail`/`environment` (was `pass`); the same with `tunnel_down` is `fail`/`infra` and with `data_shortfall` is `fail`/`data`; a complete record with the signal defined and observed is `pass`; removing the signal, the `amber` field, or using rung `"ocr"` each gives `fail`/`test` with the matching gap code; an amber record with a valid review but a gap is `fail`, and without a gap is still `pass_with_deviation`; `session_crash` evidence and "signal defined, not observed, environment" both return exactly what they return today; `weaker("ocr", "id")` raises nothing |
| MB11 | `_ldatm/report_build.py`: `effective_run_result` re-derives the gaps for a row that claims `pass` or `pass_with_deviation` (signal key not true: `no_terminal_signal`; success not observed: `signal_not_observed`; empty step records; every non-skipped record in `setup_steps` plus `steps`), projects `fail`, and the cause accumulator counts that run under `test`. The verdict gains `evidence_gaps` (sorted; empty when no pass claim was overridden). `_ldatm/schemas/verdict.schema.json` and the `schema_check.py` sample: `evidence_gaps` required | MB10 | AC-MB1.5 | `report_build.py selftest` exits `0`: for each of a `pass` and a `pass_with_deviation` claim — a signal key false, a signal key absent, no step records, a step lacking `amber`, an unknown rung, and a gap that sits only in `setup_steps` each yield verdict `FAIL` with `cause_breakdown.test == 1` and `cause_breakdown.app == 0` and the matching code in `evidence_gaps`; a complete `pass` row yields `PASS` with `evidence_gaps: []`; a row that already says `fail` keeps its own cause and leaves `evidence_gaps: []`; `replay-log.jsonl` sha256 unchanged; a verdict lacking `evidence_gaps` fails `schema_check` |
| MB12 | `_ldatm/intake_form.py`: one provision-writer used by every site that writes `manifest["provision"]` (ready, skip-boot, failed, deferred Android), so later keys are never dropped. It records `target.build` (`plistlib`; `sorted-tree-v1` as the spec defines it), `provision.reset_script_sha256`, and `provision.skill_tree` (`git --no-optional-locks`, repository root resolved from the helper's own location). `_ldatm/schemas/intake.schema.json`: the three keys optional. `_ldatm/schema_check.py`: sample updated | MB11 | AC-MB2.1, AC-MB2.2, AC-MB2.3, AC-MB2.4, AC-MB2.6 | `intake_form.py selftest` exits `0`. Identity on a temporary `.app`: fields match the fixture plist; hashing twice is equal; changing one byte changes `tree_sha256`; changing a file under a nested `Frameworks/X.framework/_CodeSignature/` does not; retargeting a symlink does; an unreadable plist gives `identity_status: "unavailable"` and the same provision status as before. Reset script: a readable file gives its sha256, an unreadable path and a null setting each give `null`. Skill tree on a temporary git repository: clean gives `dirty: false`, a modified tracked file gives `true`, an untracked file gives `true`, no repository gives both `null`. An intake built by the existing manifest builder without the new keys still validates, and a second `provision` run on each intake the first run wrote passes entry validation |
| MB13 | `_ldatm/report_build.py`: provenance adds `script_name`, `script_sha256` (the file `<run_dir>/<base name of author-meta.script_path>`), `runtime_sha256`, `runtime_matches_author`, `skill_head` and `skill_tree_dirty` (copied from `intake.json`), `build`, and `script_portable` (false when the script text contains the run id or the intake's `target.app_path`); rendered in `verdict.md` / `.html`. `_ldatm/schemas/verdict.schema.json` and the `schema_check.py` sample: the keys required, each nullable | MB12 | AC-MB2.5, AC-MB5.2 | `report_build.py selftest` exits `0`: hashes equal `hashlib` over the fixture files; with `script_path` pointing outside the run folder, the in-folder file of that name is the one hashed; a missing script or runtime file gives `null`; `runtime_matches_author` is `true`, `false` and `null` in three fixtures; `skill_head`, `skill_tree_dirty` and the four `build` fields equal the intake's values and are `null` when the intake has none; a script containing its run id gives `script_portable: false`, one containing the app path gives `false`, one with neither gives `true`, no script gives `null`; a verdict lacking any of these keys fails `schema_check` |
| MB14 | `_ldatm/report_build.py`: `authoring_window` per AC-MB4 — start `intake.json.finished_at`; end the earlier of the `author-meta.json` modification time and the earliest replay row `started_at`; `carried` and `invalid` statuses with a `reason`; `resolve_s`; `script_modified_after_end`; never reads the three `author-meta` time fields. `verdict.md` / `.html` print it and label the author stage duration "self-reported". `_ldatm/schemas/verdict.schema.json` and the `schema_check.py` sample: required top-level `authoring_window {status, start, end, end_source, seconds, reason, resolve_s, script_modified_after_end}` | MB13 | AC-MB4.1, AC-MB4.2, AC-MB4.3, AC-MB4.4, AC-MB4.5, AC-MB4.6, AC-MB4.7 | `report_build.py selftest` exits `0`, with file times set by `os.utime`: intake finished 18:00:00Z, `author-meta.json` modified 18:09:50Z and the first replay row started 18:10:00Z gives `ok`, 590 s, `author_meta_mtime`; moving the modification time to 18:15:00Z gives 600 s, `replay_start`; rows without `started_at` and a missing replay log each give `author_meta_mtime`; `provision.status: "failed"`, an end at or before the start, a start without a UTC offset, a missing `author-meta.json`, and an absolute `script_path` outside the folder each give `invalid` with a `reason` and `seconds: null`; `carried_from` gives `carried`; a trace with `duration_s` 444 gives `resolve_s: 444` and no trace gives `null`; a script modified after the end gives the flag `true`; changing `author-meta.started_at`, `finished_at` and `duration_s` changes nothing in the window; two builds of one folder give an identical window; `verdict.md` and `verdict.html` each contain "self-reported" and the observed seconds; a verdict lacking `authoring_window` fails `schema_check` |
| MB15 | `_ldatm/intake_form.py`: `run_readiness(manifest_path, ctx)`, called through the provision-writer on every path that reaches `ready` (after the boot step, and under `--skip-boot`), with `finished_at` stamped after the last check on each of those paths. Manifest: `{schema_version, bundle_id, checks: [{id, argv[], timeout_s, cause_on_fail, applies_to?[]}]}` at `<subjects_root>/readiness/<bundle_id>.json`; child env adds `LDATM_RUN_DIR`, `LDATM_SUBJECTS_ROOT`, `LDATM_TEST_PATH`, `LDATM_ENV_PATH`. `_ldatm/schemas/intake.schema.json`: optional `provision.readiness`. A readiness failure does not serve the retry page | MB14 | AC-MB3.1, AC-MB3.2, AC-MB3.3, AC-MB3.4, AC-MB3.5, AC-MB3.7 | `intake_form.py selftest` exits `0` with a temporary subjects root: a passing check gives `readiness.status: "passed"` and `provision.status: "ready"`; a check exiting `3` with cause `data` gives `failed`, names the check, leaves the next check unrun and returns non-zero; a sleeping check gives `timed_out: true`; no manifest gives `not_configured` and `ready`; malformed JSON and a secret-like argv item each give `invalid` with no check run; an `applies_to` glob that does not match records `applicable: false`; check output containing a marker string appears nowhere in `intake.json`; with a check that sleeps 2 seconds, `finished_at` is at least 2 seconds after the provision start, both under `--skip-boot` and through the normal ready path with an injected boot function; a second `provision` run on each written intake passes entry validation |
| MB16 | Prose, then `skill_sync.py fix` and `check`. `ldatm-author/SKILL.md`: the portable-script contract (run folder from the script's own location; target fields read from that folder's `intake.json`; no absolute run-folder or app path; `script_path` is the file name); any other run-scoped input is read from a file in the run folder that `author-meta.json` names in `run_inputs`; the row carries `terminal_signal_defined`, `success_signal_observed` and `evidence_gaps`; save the failure source; the no-progress bound of 3 consecutive failed attempts or 8 minutes on one step, recorded with the `no_progress:` prefix, unless the unlocated-control policy routes the step to the resolve studio first. `ldatm-replay/SKILL.md`: the per-run record list gains those three keys and `failure_source_path`; the fail-closed rule. `ldatm-intake/SKILL.md`: identity, the skill-tree stamp, readiness outcomes, and that a failed readiness stops before authoring. `ldatm-lifecycle/SKILL.md`: readiness in the intake exit condition. `ldatm-report/SKILL.md`: the summary gives the observed authoring time and calls the author stage duration self-reported | MB10, MB15 | AC-MB1.4, AC-MB5.1, AC-MB5.3, AC-MB5.4, AC-MB5.5 | Each SKILL states its rule with the AC id, including the words "consecutive failed", "file name" and `run_inputs`; no secret or app-specific string added; `skill_sync.py check` exits `0` with `OK ldatm`; `_ldatm/` absent from `.cursor/skills` and `.claude/skills` |

---

### Wave 1 — Lane 0: device work (`main` checkout, alongside Lane A)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification |
|----|------------------------------|---------|------|------------------------|
| MB31 | Server-write second attempt, timebox half a day, evidence under `captures/mb31-serverwrite/`. Start app-side, because R18 established that the write never leaves the device: (1) which remote API the app selected at login for the self-hosted site (untested hypothesis: none usable, hence `remoteAPIUnavailable`); (2) a stale host in the app's site record against the fresh tunnel host; (3) transport security on write endpoints. Also classify each of the four 2026-11-18 failure states — refused publish, stuck featured-image upload, empty category list, missing Users menu item — as `data`, `infra`, `environment` or `app`, and say whether a check can detect it before authoring. No new tool install without asking the owner by name | MB01 | AC-MB7.1 | One outcome line is written under this table: fixed — one scripted publish completes with no error dialog and the post exists server-side — or FAIL with the classification reached; each of the four states has a cause, a "detectable before authoring: yes / no", and its evidence path |
| MB32 | Subject readiness manifest and command scripts in the subjects workspace for the OSS app. First entry: bring the tunnel up, write its host to `tunnel-host.txt` in the run folder and confirm the site answers through it. Then: the reset script, backend reachability, one check per state `MB31` marked detectable, and an app-level write canary with `applies_to` limited to the write tests. Also a teardown command the batch driver runs after report | MB31 | AC-MB3.6, AC-MB3.8 | Run by hand on a healthy environment, each command exits `0` and `tunnel-host.txt` appears in the run folder — with two expected exceptions: when `MB31` ended FAIL the write canary exits non-zero, and a check for a state that is permanent on this build (the missing Users menu item) exits non-zero for the test it applies to; final verification is `MB42` |

---

### Wave 2 — Integrate (Lane 0)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification |
|----|------------------------------|---------|------|------------------------|
| MB40 | Merge `baseline/mb-core` into `main` | MB16 | AC-MB0.1 | The merge completes with no conflict; each of the five helper selftests exits `0` on `main`; `skill_sync.py check` and the OKF lint exit `0`; `git diff tooling/ldatm-authoring-skill/` is empty; the subjects-side batch form module imports against the merged helpers and renders its page with no approval submitted |
| MB41 | Remove the worktree and delete the merged branch; owner-approved commit | MB40 | AC-MB0.2 | `git worktree list` no longer shows `mb-core`; `git status --porcelain` is empty |
| MB42 | Live readiness check on the device. Induce each inducible state `MB31` marked detectable, one at a time, and provision; show a permanent state by provisioning the test it applies to; run the full lifecycle once on one failing case; restore and provision again | MB32, MB41 | AC-MB3.1, AC-MB3.6, AC-MB3.8 | Provision reads the manifest without `invalid` and leaves `tunnel-host.txt` in the run folder; each induced or permanent state gives `provision.status: "failed"` with the expected check id and cause; in the lifecycle run no `author-meta.json` and no script appear in the run folder; after restore a non-write test gives `readiness.status: "passed"`, and a write test does too when `MB31` ended fixed |
| MB43 | Offline oracle reading: copy the three 2026-11-18 pass folders (tests 04, 05, 10) and the two pre-hardening pass folders to a scratch directory and build their verdicts with the merged `report_build.py` | MB40 | AC-MB1.5 | The three 2026-11-18 copies stay `PASS` with `evidence_gaps: []`; the two pre-hardening copies turn `FAIL` with a non-empty `evidence_gaps`; each original folder's `verdict.json` sha256 is unchanged |

---

### Wave 3 — Instrumented baseline (Lane 0, device, serial)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification |
|----|------------------------------|---------|------|------------------------|
| MB50 | Create `docs/research/mobile-test-automation-ldatm-measurement-baseline-results.md` with the empty per-test and batch tables, DR-2, DR-3 and DR-4 copied from the spec, the `MB31` and `MB43` outcomes, and the retro tables carried over from the feasibility note with their derivation tags; owner-approved commit before any batch run | MB42, MB43 | AC-MB6.1, AC-MB6.2, AC-MB7.3 | The note exists with frontmatter, empty batch tables and the tagged retro tables, states that tokens and cost for the Cursor-authored runs are not recoverable, and is committed before `MB51` starts; OKF lint exits `0` |
| MB51 | Run the ten-test batch from `main` at the `MB50` commit: `single` profile, one Glance approval, the agent and model the owner selects at launch, one fresh agent context per test. Repeat once, by the `MB60` copy protocol, any replay that ends with cause `environment`, `infra` or `session_crash` | MB50 | AC-MB7.3, AC-MB7.8, AC-MB0.2 | Ten run folders exist for the same ten test files as 2026-11-18; every `intake.json` has `run_profile: "single"`, the same `approval.gate_token_sha256`, a `target.build`, and a `provision.skill_tree.head` equal to the `MB50` commit; every run whose boot succeeded has `provision.readiness`; every run that reached report has a `verdict.json` with the provenance keys, `evidence_gaps` and `authoring_window`; each replay killed by infrastructure has exactly one repeat folder |
| MB52 | Compute the results with a zero-model script kept in the subjects workspace (reads `intake.json`, `verdict.json`, `replay-log.jsonl`, the existence of failure-source files, and `author-meta.json` except its three time fields), fill the results note from its output, and evaluate DR-2 and DR-3 | MB51 | AC-MB7.2, AC-MB7.4, AC-MB7.5, AC-MB7.6, AC-MB7.7, AC-MB7.8, AC-MB5.3, AC-MB5.4 | Every batch figure in the note equals the script's output and the note cites the script's sha256; a run whose skill tree is dirty or unstamped is listed and contributes to no figure; agent, model, author status and failure reason cells are tagged self-reported; each abort is listed with its `failure_reason` and observed seconds; each replay killed by infrastructure is listed with its repeat's result; each non-pass replay with a live session and no failure source, and each script with `script_portable: false`, is listed as a contract miss; a mixed batch has per-group figures with n; DR-2 reads a stated outcome or "not evaluated", and DR-3 a stated outcome; the note opens with the indicative-only line |

---

### Wave 4 — Drift replay (Lane 0, device, **gated**)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification |
|----|------------------------------|---------|------|------------------------|
| MB60 | Control arm: replay each earned-PASS, portable script 3 times on its authoring build. First adapt the subjects-side batch form (outside Git) to take a build path and a list of scripts, so one Glance approval issues the arm's intakes. Each replay is one `single` run folder holding a copy of the script, its vendored `replay_runtime.py`, its `author-meta.json` with `carried_from` added, and fresh run inputs written by readiness. Then evaluate the gate | MB52 | AC-MB8.1, AC-MB8.2, AC-MB8.4, AC-MB4.1 | The arm's intakes share one `approval.gate_token_sha256`; every control intake has the source run's `target.build.tree_sha256` and `provision.reset_script_sha256`; every control verdict has `authoring_window.status: "carried"` and a `script_sha256` equal to its source run's; each source run's `replay-log.jsonl` sha256 is unchanged; a provision blocked at readiness is recorded with its check id; the control table and the number of scripts with `PASS` on 3 of 3 are stated; if that number is below 5 the board stops here and returns to `sdd-replan` |
| MB61 | Obtain two other builds as simulator `.app` bundles (fetch the release tags into the shallow source clone and build), in a folder the batch form does not discover, so the baseline's default app cannot change; timebox one day | MB60 | AC-MB8.1 | Two bundles exist whose `Info.plist` versions are the nearest newer minor release and one about three minor releases newer than the authoring build's 25.4.2; or the timebox outcome is recorded and the board returns to `sdd-replan` |
| MB62 | Drift arm, first other build: apply to that build any app-side step the `MB31` fix needs; then the `MB60` copy protocol under fresh approved intakes naming that build; replay and report; 3 replays per script, repeating once a replay that fails with cause `environment`, `infra` or `session_crash` | MB61 | AC-MB8.3, AC-MB8.4, AC-MB4.1 | Every run's `intake.json` and `verdict.json` show that build's version and the source run's `reset_script_sha256`; after each script's first replay the app installed on the simulator reports that version (`simctl appinfo`); `authoring_window.status` is `carried`; `runtime_matches_author` is `true`; every `script_sha256` equals its source run's; each non-pass replay with a live session has a failure source or is listed; a provision blocked at readiness is recorded with its check id |
| MB63 | Drift arm, second other build, same protocol as `MB62` | MB62 | AC-MB8.3, AC-MB8.4, AC-MB4.1 | Every run's `intake.json` and `verdict.json` show the second build's version and the source run's `reset_script_sha256`; after each script's first replay the app installed on the simulator reports that version (`simctl appinfo`); `authoring_window.status` is `carried`; `runtime_matches_author` is `true`; every `script_sha256` equals its source run's; each non-pass replay with a live session has a failure source or is listed; a provision blocked at readiness is recorded with its check id |
| MB64 | Compute the drift tables with the zero-model script, fill the drift section of the results note, and evaluate DR-4 | MB63 | AC-MB8.5, AC-MB7.7 | Every figure equals the script's output; script-level survival is stated per build with n, with flaky and deviation scripts listed separately and any script left out for a build named; each first failing step comes from comparing the replay's row with the script's control row; step-level survival is stated by rung with n; each script's authoring agent and model is listed; DR-4 has a stated outcome taken from the lower build |

---

### Wave 5 — Close

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification |
|----|------------------------------|---------|------|------------------------|
| MB70 | Full sweep and close: gates, G3 sweep, board marked `DONE` with date; the next spec named by DR-4 is stated, or "undecided — owner's call" when drift did not run | MB52, and MB64 or a recorded gate stop | AC-MB0.1 | All three gates exit `0`; no capture, `.env` or `__pycache__` tracked; `tooling/ldatm-authoring-skill/` byte-identical; board `DONE` |
