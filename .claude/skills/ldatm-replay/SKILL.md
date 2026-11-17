---
name: ldatm-replay
type: skill
description: >-
  LDATm Stage 4 — Deterministic Replay & Cause Classification. Executes the
  authored flat replay script with zero model calls under the configured
  run_profile ('single' = 1x clean reset, 'rehearsal' = 20x fresh install +
  reset), enforcing the ADR 0018 Amber rule and classifying every failure into
  runner / test / data / environment / app in replay-log.jsonl.
---

# LDATm Stage 4 — Replay (`ldatm-replay`)

> **Workspace binding.** Resolve `{{placeholder}}` tokens from `.ldatm/binding.toml`
> (or run `FIRST_RUN.md` auto-adapt if missing).

## Execution rules

1. **Zero model calls:** Replay executes `<run_dir>/<test-slug>.py` via
   `{{appium_python}}` — no LLM calls during replay.
2. **Profile run counts (AC-4.3):**
   - `run_profile == "single"`: `--runs 1 --replay` (clean app install + state reset
     when `target.reset_script` is configured).
   - `run_profile == "rehearsal"`: `--runs 20 --replay` (each run starts from fresh
     app uninstall/reinstall + `target.reset_script` reset, `usePrebuiltWDA = true`,
     `screenshotQuality = 0` lossless PNG with status-bar and home-indicator chrome
     bands excluded on any pixel check).
3. **Amber rule (AC-4.1):**
   - Ladder rank: `id (5) > text (4) > structural (3) > offset+under-tap (2) > vision_crop (1)`.
   - If a step resolves on a lower rung than `authored_rung` (or `offset+under-tap`
     whose `under_tap` differs from authored), flag `"amber": true` on that step.
   - If `policies.on_weaker_rung == "stop"`, abort the run immediately; if
     `"amber_continue"`, finish the run and record `"result": "amber"` (unless a
     later step fails, which records `"fail"`). **Amber is never a pass** and never
     counts toward three consecutive greens.
4. **Mandatory 5-way failure classification (AC-4.2):**
   Every `"fail"` run MUST set `"cause_class"` to one of:
   - `"runner"` — WebDriver/Appium crash or unhandled script exception before step check.
   - `"test"` — required locator missed or assertion mismatch with healthy app & env.
   - `"data"` — missing account/seed precondition.
   - `"environment"` — tunnel down, local server unreachable, or upload hang without app refusal.
   - `"app"` — in-app error dialog or device log refusal (e.g. `remoteAPIUnavailable` with zero server write).
5. **No silent auto-rewrite loop:** Do NOT modify `<test-slug>.py` to hide a failed
   replay. Log the run honestly in `<run_dir>/replay-log.jsonl` and advance to
   `ldatm-report`.

## Per-run JSONL record (`<run_dir>/replay-log.jsonl`)

Each line records: `run`, `replay: true`, `started_at`, `finished_at`, `duration_s`,
`reset_s`, `install_s`, `session_start_s`, `stall_count` (`findElements ≥ 15 s`),
`result` (`"pass" | "amber" | "fail"`), `cause_class`, and `steps[]` (`name`,
`authored_rung`, `resolving_rung`, `amber`, `skipped`, `latency_s`, `page_source_s`,
`screenshot_s`).
