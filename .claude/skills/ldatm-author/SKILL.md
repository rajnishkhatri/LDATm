---
name: ldatm-author
type: skill
description: >-
  LDATm Stage 3 — Test Script Authoring. Reads approved intake.json (plus
  optional navigation-trace.json from ldatm-resolve) and drives a live Appium
  session to emit one flat, standalone, zero-model Python replay script in
  LDATm-subjects/runs/<run-id>/ with per-step locator-ladder rungs and
  author-meta.json provenance.
---

# LDATm Stage 3 — Author (`ldatm-author`)

> **Workspace binding.** Resolve `{{placeholder}}` tokens from `.ldatm/binding.toml`
> (or run `FIRST_RUN.md` auto-adapt if missing).

> **Record preservation (AC-0.4 / ADR 0018 G1).** Do NOT edit
> `tooling/ldatm-authoring-skill/`; that skill stays frozen as the closed MVP
> rehearsal artifact. All scripts and captures generated here stay strictly in
> `{{runs_dir}}/<run-id>/` outside this Git repository.

## Inputs (from `<run_dir>/`)

1. `intake.json` — specifies `test_source.path` (manual prose Markdown), `target`
   (Appium endpoint, binary, simulator UDID, reset script), `credentials.env_path`,
   and `policies` (`stop_loss_minutes`, `stop_loss_usd`, `on_unlocated_step`).
2. `navigation-trace.json` *(optional)* — human-grounded locators and crops from
   `ldatm-resolve`. When present, prefer its resolved rungs and locators first before
   probing remaining steps live. A step with `"action": "type"` replays
   `locator.input_text` after focusing the control. `text_input_redacted` is only
   the marker `"[typed]"` and is not the keystrokes.

## Closed locator ladder (Chain of Responsibility)

For each step in the manual prose test, drive the live Appium session using
`{{appium_python}}` and pick the **highest** rung that uniquely locates the target
control (ambiguous multi-match does not locate — drop to the next rung):

| Priority | Rung | Meaning |
|---|---|---|
| 1 (highest) | `id` | Unique accessibility id (`AppiumBy.ACCESSIBILITY_ID` / `resource-id`). |
| 2 | `text` | Unique visible label or text (`XCUIElementType*` label/name predicate). |
| 3 | `structural` | Scoped under a uniquely located parent container + child type/index. |
| 4 | `offset+under-tap` | Coordinate `(x, y)` + recorded `under_tap` element descriptor. |
| 5 (fallback) | `vision_crop` | Deterministic local ADR 0019 crop/OCR match via `{{vision_python}}` ONLY when rungs 1–4 leave a blind control unlocated and `{{vision_python}} != "<none>"`. |

## Stop-loss & unlocated-control escalation (AC-3.1)

- Track `started_at` (ISO-8601 UTC) when Stage 3 begins.
- Enforce `policies.stop_loss_minutes` (default `60`) and `policies.stop_loss_usd`
  (default `$25`).
- If a required control cannot be located on rungs 1–5:
  - When `policies.on_unlocated_step == "resolve_studio"` and `navigation-trace.json`
    was not yet captured for that step: route to `ldatm-resolve` once.
  - Otherwise (or if stop-loss fires): stop immediately, write `author-meta.json`
    with `"status": "attempted_and_failed"` and `"failure_reason"`, emit no fake
    locator, and **never swap in a different test**.

## Output contract (AC-3.2)

1. **One flat, self-contained replay script** `<run_dir>/<test-slug>.py`:
   - Replays every step in order using `STEPS` with `"authored_rung"` frozen per step.
   - Makes **zero LLM / model calls** at replay time.
   - Reads credentials at runtime from `credentials.env_path` and redacts every secret
     value from stdout and `replay-log.jsonl`.
   - Supports `--runs <N> --replay` writing per-run JSON lines to
     `<run_dir>/replay-log.jsonl`.
2. **`<run_dir>/author-meta.json`:**
   ```json
   {
     "run_id": "<run_id>",
     "started_at": "<ISO-8601Z>",
     "finished_at": "<ISO-8601Z>",
     "duration_s": 0.0,
     "status": "authored",
     "failure_reason": null,
     "script_path": "<run_dir>/<test-slug>.py",
     "agent": "<cursor|claude>",
     "model": "<model-name>",
     "skill_commit": "<git rev-parse HEAD>",
     "steps_authored": 0,
     "rung_counts": {"id": 0, "text": 0, "structural": 0, "offset+under-tap": 0, "vision_crop": 0},
     "used_navigation_trace": false
   }
   ```
