# Portable LDATm pipeline skills — install & workspace binding

Six skills that drive the Phase-1 LDATm mobile test-automation pipeline end to end —
from a 1-click Glance Approval HTML form in Cursor's or Claude's internal browser,
through optional interactive tap-grounding, into zero-model Appium replay and
deterministic verdict reporting.

| Skill | Stage & responsibility |
|---|---|
| `ldatm-lifecycle` | **Router** — inspects run artifacts in `{{runs_dir}}` and routes `intake → [resolve] → author → replay → report`. |
| `ldatm-intake` | **Stage 1 (Preflight + Glance Gate + Provision)** — opens prefilled HTML Glance Form in IDE internal browser, saves `.env` (`0600`) + `intake.json` on 1-click approve, then verifies pins and boots Appium. |
| `ldatm-resolve` | **Stage 2 (Optional Interactive Walkthrough)** — live Appium screen mirror in internal browser; human taps map `(x, y)` to ladder rungs + crops in `navigation-trace.json` with 0 LLM calls per tap. |
| `ldatm-author` | **Stage 3 (Authoring)** — compiles manual prose (+ optional `navigation-trace.json`) against a live Appium session into one flat zero-model replay script. |
| `ldatm-replay` | **Stage 4 (Replay)** — runs `single` (`1×`) or `rehearsal` (`20×`) from clean state, enforcing the Amber rule and 5-way failure cause classification (`runner|test|data|environment|app`). |
| `ldatm-report` | **Stage 5 (Report)** — pure read-model projection via `report_build.py` emitting `verdict.json`, `verdict.md`, `verdict.html`, and exact stage durations. |

## Sync & bytecode-isolation rule (AC-0.1)

- Only the six `ldatm-*/` directories are listed in `tooling/skill-sync/manifest.toml` (`members`) and mirrored to `.cursor/skills/` and `.claude/skills/`.
- All executable Python helpers (`intake_form.py`, `resolve_studio.py`, `report_build.py`, `schema_check.py`) live in `_ldatm/` **outside** `members` and set `sys.dont_write_bytecode = True` (`python3 -B`), so `__pycache__` never pollutes synced skill folders.
