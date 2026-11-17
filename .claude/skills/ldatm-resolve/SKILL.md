---
name: ldatm-resolve
type: skill
description: >-
  LDATm Stage 2 (Optional) — Interactive Screen-Capture & Intent Grounding
  Studio. Mirrors the live Appium screen inside Cursor's or Claude's internal
  browser so human taps map (x, y) deterministically against page-source.xml
  into the locator ladder (id -> text -> structural -> offset+under-tap + tight
  vision crop) and emit navigation-trace.json with zero LLM calls per tap.
---

# LDATm Stage 2 (Optional) — Interactive Resolve Studio (`ldatm-resolve`)

> **Workspace binding.** Resolve `{{placeholder}}` tokens from `.ldatm/binding.toml`
> (or run `FIRST_RUN.md` auto-adapt if missing).

## When this stage runs (AC-2.1)

`ldatm-resolve` is **skipped by default** when test prose is clear. Run it ONLY when:
1. The human explicitly invokes `/ldatm-resolve` (or checked *"Open interactive
   screen-tap walkthrough first"* in `ldatm-intake`) for fast "show, don't tell"
   authoring, OR
2. `ldatm-author` escalates an unlocated/ambiguous step under
   `policies.on_unlocated_step == "resolve_studio"`.

## Why an internal-browser mirror is used

Native OS mouse clicks directly on the macOS iOS Simulator or Android Emulator window
do not emit WebDriver events back to Appium. `resolve_studio.py` mirrors the live
Appium screenshot inside the IDE's internal browser (`127.0.0.1`) so every click on
the mirrored screen captures exact `(x, y)` → `page-source.xml` bounding-box
intersection → highest unique ladder rung (`id → text → structural → offset+under-tap`
+ tight PNG crop if blind), forwards the real tap to Appium, and refreshes the screen
with **zero LLM calls per tap**. For gestures performed directly on the native
simulator (pinch, system sheet), the human clicks **[Snapshot Current Screen]**.

## Procedure

1. Verify `<run_dir>/intake.json` exists (`provision.status == "ready"`). Ensure an
   active Appium session is open against `target.app_path` and note its `session_id`
   (or pass `--xml` / `--png` when running against saved captures).
2. Launch `resolve_studio.py` and open it in the IDE internal browser:
   - **Cursor:** start `{{python_cmd}} {{helpers_dir}}/resolve_studio.py serve --run-dir "<run_dir>" --session-id "<session_id>"` in background, read `"url"` from `<run_dir>/resolve-server-state.json`, and call `browser_navigate` (`cursor-ide-browser`).
   - **Claude Desktop:** export `LDATM_RUN_DIR` to the run directory and `LDATM_SESSION_ID`
     to the live Appium session, then call `preview_start` with `"name": "ldatm-resolve"`
     (`.claude/launch.json` passes `--run-dir` and `--session-id`; `"autoVerify": false`).
     If either variable is unset, `serve` exits and does not bind `runs/.active-run`.
3. Block with zero LLM calls until the human clicks **[Finish Walkthrough]**:
   ```bash
   {{python_cmd}} {{helpers_dir}}/resolve_studio.py wait --run-dir "<run_dir>" --timeout 1800
   ```
4. Validate `<run_dir>/navigation-trace.json`:
   ```bash
   {{python_cmd}} {{helpers_dir}}/schema_check.py check navigation-trace "<run_dir>/navigation-trace.json"
   ```
5. Hand `<run_dir>/navigation-trace.json` to `ldatm-author`.
