---
name: ldatm-replay
type: skill
description: >-
  LDATm Stage 4 — Deterministic Replay & Cause Classification. Executes the
  authored flat replay script with zero model calls under the configured
  run_profile ('single' = 1x clean reset, 'rehearsal' = 20x fresh install +
  reset), enforcing the ADR 0018 Amber rule via the shared _ldatm/replay_runtime
  oracle and classifying every failure into the seven-way taxonomy
  (runner / test / data / environment / infra / app / session_crash) in
  replay-log.jsonl.
---

# LDATm Stage 4 — Replay (`ldatm-replay`)

> **Workspace binding.** Resolve `{{placeholder}}` tokens from `.ldatm/binding.toml`
> (or run `FIRST_RUN.md` auto-adapt if missing).

## Execution rules

1. **Zero model calls:** Replay executes `<run_dir>/<test-slug>.py` via
   `{{appium_python}}` — no LLM calls during replay.
2. **Profile run counts (AC-4.3):** every replay passes
   `--ledger {{subjects_root}}/ledger/authored.jsonl` (AC-IB7.4).
   - `run_profile == "single"`: `--runs 1 --replay` (clean app install + state reset
     when `target.reset_script` is configured).
   - `run_profile == "rehearsal"`: `--runs 20 --replay` (each run starts from fresh
     app uninstall/reinstall + `target.reset_script` reset, `usePrebuiltWDA = true`,
     `screenshotQuality = 0` lossless PNG with status-bar and home-indicator chrome
     bands excluded on any pixel check).
3. **Earned PASS — the terminal success-signal gate (AC-H1.1):** a terminal
   assertion step that defines a success signal (`wait_text`/`wait_id`) and does not
   observe it in its wait window records `"fail"` — a terminal step is **never**
   `pass` on "no amber, no miss." The verdict is decided by `rt.outcome_of(...)` in
   the vendored `replay_runtime`, never a hand-rolled fall-through.
4. **Amber rule (AC-4.1, AC-H3.1) via `rt.weaker`/`rt.RANK`:**
   - Rank order (strongest→weakest): `id > text > structural > offset+under-tap >
     vision_crop`. `vision_crop` is in `rt.RANK` and the weaker-rung check is guarded,
     so an unknown rung is never a `KeyError` mislabeled `runner` (AC-H2.3).
   - If a step resolves on a lower rung than `authored_rung` (or `offset+under-tap`
     whose `under_tap` differs from authored), flag `"amber": true` on that step. The
     amber scan MUST iterate **`setup_steps` + `steps`**, never `steps` alone, so a
     degraded login/setup step is not reported as a clean pass.
   - If `policies.on_weaker_rung == "stop"`, abort the run immediately; if
     `"amber_continue"`, finish the run and record `"result": "amber"` (unless a
     later step fails, which records `"fail"`). **Amber is never a clean pass** and
     never counts toward three consecutive greens.
   - **`pass_with_deviation` (AC-H3.3):** an `amber` deviation is promoted to
     `"result": "pass_with_deviation"` **only** when a human reviewer records an
     approval bound to this run's served gate token (`rt.outcome_of(..., review=,
     verify_token=)`) with a non-empty justification; absent that bound approval it
     stays `amber`. **Deferred:** the interactive post-run review form/loop is a
     follow-up spec + ADR — this stage only consumes a `review` object already present
     in the run dir; it does not serve a review UI.
5. **Mandatory seven-way failure classification (AC-4.2, AC-H2.0) via `rt.classify_write`:**
   Every `"fail"` run MUST set `"cause_class"` from gathered evidence (dialog /
   device-log / server-access **before** classifying, AC-H2.2 — an observed app/device
   refusal outranks a bare `locator_miss`) to one of:
   - `"runner"` — a logic fault in the replay runtime itself (e.g. an unhandled
     exception / `KeyError` before a step check).
   - `"session_crash"` — the Appium session/WDA/driver crashed, disconnected, or failed
     to establish.
   - `"test"` — required locator missed or assertion mismatch with a healthy app & env
     and no higher-ranked evidence.
   - `"data"` — missing account/seed precondition with a healthy app & env (reachable,
     never shadowed by `locator_miss → test`).
   - `"environment"` — device/OS/simulator pin or boot state (wrong runtime, sim not
     booted, disk floor), or an upload hang with nothing leaving the device.
   - `"infra"` — off-device infrastructure: tunnel down, local WordPress/docker/DB
     unreachable, or a request that left the device the server never persisted.
   - `"app"` — in-app error dialog or device-log refusal (e.g. `remoteAPIUnavailable` /
     `post-publish-failed` with zero server write).
6. **Seal check before the first gesture (AC-IB7.1, AC-IB7.4, AC-IB7.5):** the
   script recomputes every hash in `seal-manifest.json` and verifies the ledger
   chain up to the run's line. A difference, a broken chain, or a run id that is in
   the ledger with its manifest missing logs one `fail` line with `refused:
   provenance_mismatch: <first differing item>` and exits 3 without a gesture; the
   verdict records `provenance.seal` `mismatch` and is never a pass. A run with no
   manifest and no ledger line replays as `unsealed`. The seal is a record kept on
   this host: it detects a change made after `authored`, and it does not stop
   someone who rewrites both the run folder and the ledger (AC-IB7.6).
7. **Arrival waits (AC-IB1.3, AC-IB1.4):** after each gesture the script waits for
   the step's `arrival_query`, then for a claimed `finished_query`, each bounded by
   the step's `deadline_s` and read at least `min_polls` times. A wait never passes
   at its bound: it fails the run with `arrival_timeout` or `finished_timeout`.
8. **Approved assists (AC-IB9.1, AC-IB9.3, AC-IB9.4):** an `assist` step is a
   helper step the person's sealed review kept as an approved assist; it runs
   before the step it precedes (`before_step`). The script reads the page once:
   when the exact trigger (element type and label) is on screen it taps the
   exact target and logs `assist_fired`; otherwise it logs `assist_skipped`
   (`trigger_absent`) and taps nothing. A trigger whose target can't be tapped
   logs `assist_skipped` (`target_missing`) and fails the run as a locator miss.
   No model runs. The script refuses an assist no sealed review approved
   (`assist_unapproved: step N`) before any gesture. The verdict counts
   `assists_fired`, and a run whose assist fired can still pass, with the count;
   it lists in `assists_never_fired` each approved assist that fired in none of
   the replays.
9. **No silent auto-rewrite loop:** Do NOT modify `<test-slug>.py` to hide a failed
   replay. Log the run honestly in `<run_dir>/replay-log.jsonl` and advance to
   `ldatm-report`.

## Per-run JSONL record (`<run_dir>/replay-log.jsonl`)

Each line records: `run`, `replay: true`, `started_at`, `finished_at`, `duration_s`,
`reset_s`, `install_s`, `session_start_s`, `stall_count` (`findElements ≥ 15 s`),
`result` (`"pass" | "pass_with_deviation" | "amber" | "fail"`), `cause_class`,
`setup_steps[]` and `steps[]` (`name`, `authored_rung`, `resolving_rung`, `amber`,
`skipped`, `latency_s`, `page_source_s`, `screenshot_s`), `terminal_signal_defined`,
`success_signal_observed`, `evidence_gaps` when that list is non-empty, `provenance`
(the seal check: `seal`, `manifest_sha256`, `reason`), `assists` (each assist
event: `step_index`, `before_step`, `assist`, `event`, and `reason` when skipped),
`failure_source_path` (null when the session is dead), and an optional `review`
object (`reviewed`, `reviewer`, `justification`, `token`) when a deviation was
reviewed. Outcome fields that were never evaluated (`post_created`, `confirmed`,
`upload_visible`) are emitted as `null` ("not_checked") via `rt.honest(...)`, never a
default that reads as "checked and negative" (AC-H1.3).

## Fail-closed rule (AC-MB1.1, AC-MB1.2, AC-MB1.4)

A gap turns a would-be `pass`, `pass_with_deviation`, or `amber` into `fail`. The
gap codes are `no_terminal_signal` (evidence lacks `terminal_signal_defined == true`),
`no_step_records` (the record list is empty), `step_missing_amber` (a non-skipped
record lacks a boolean `amber`), and `unknown_rung` (a non-skipped record's
`authored_rung` or `resolving_rung` is absent or not in `RANK`).
`no_in_progress_negation` is added only when `completion_claim` is true,
an in-progress query was declared, and `in_progress_negation` is not true; a
claim that is absent or false, or one with no in-progress query, does not gain
that code. `arrival_timeout` and `finished_timeout` are gaps too. When a gap is the
reason for the fail, the cause is the evidence-based class if the evidence carries a
classifying signal, otherwise `test` (AC-MB1.3). Every existing fail path keeps its
result and its cause, including `session_crash`. `rt.weaker` does not raise on an
unknown rung.
