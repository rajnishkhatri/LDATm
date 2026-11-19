---
name: ldatm-report
type: skill
description: >-
  LDATm Stage 5 — Read-Only Verdict & Stage-Duration Report. Runs the zero-LLM
  report_build.py projection over intake.json, optional navigation-trace.json,
  author-meta.json, and replay-log.jsonl to emit schema-validated verdict.json,
  verdict.md, and verdict.html without mutating any replay result.
---

# LDATm Stage 5 — Report (`ldatm-report`)

> **Workspace binding.** Resolve `{{placeholder}}` tokens from `.ldatm/binding.toml`
> (or run `FIRST_RUN.md` auto-adapt if missing).

## Immutability rule (AC-5.1)

`ldatm-report` is a **pure read-model projection**. It never re-drives the phone,
never alters `replay-log.jsonl` (`report_build.py` verifies `sha256` before and
after), and never upgrades an `amber` or `fail` run to `PASS`.

## Procedure

1. Run the deterministic report builder (zero LLM tokens required):

   ```bash
   {{python_cmd}} {{helpers_dir}}/report_build.py build \
     --run-dir "<run_dir>" \
     --subjects-root "{{subjects_root}}"
   ```

2. Verify schema compliance:

   ```bash
   {{python_cmd}} {{helpers_dir}}/schema_check.py check verdict "<run_dir>/verdict.json"
   ```

3. Read `<run_dir>/verdict.md` and present a concise summary in chat containing:
   - **Verdict** (`PASS` / `AMBER` / `FAIL`) and `run_profile` (`single` vs `rehearsal`)
   - **Runs executed** and **Pass / Amber / Fail %** (+ cause breakdown if any failed)
   - **Stage durations** (`intake`, `resolve`, `author`, `replay` total & avg/run, `report`, `pipeline_total`).
     Call the author stage duration **self-reported** (AC-MB4.6).
   - **Observed authoring window** (`authoring_window`: status, start, end, end source, seconds).
     This is the measured authoring time (AC-MB4.3, AC-MB4.6). Do not present
     `author-meta.json` `duration_s` as that measurement.
   - **Evidence gaps** (`verdict.json` `evidence_gaps`), empty when no pass claim was overridden (AC-MB1.5).
   - **Replay telemetry medians** (session start, page source, screenshot, WDA stalls)
   - Explicit honesty note: *indicative measurement on OSS subject — never ADR 0018 gate-2 evidence.*
