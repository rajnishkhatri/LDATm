# ldatm-pipeline-skills — Tasks

**Status: DONE 2026-11-17 — all tasks `P00–P12` verified green (selftests + live HITL Glance Gate + `WordPress.app` `gallery-block.md` iOS 18 smoke `PASS` in `LDATm-subjects/runs/run-20261117-gallery-smoke/`).**
Light spec carve-out (Phase-1 MVP): one spec + this atomic task board, no separate plan document. Task IDs `P00…P12` stay disjoint from held boards (`T01–T43`, `A01–A45`) and the closed rehearsal board (`R01–R18`).

**Order:** `P00` (baseline gate clean) → `P01` (schemas + binding contract) → `{ P02 (intake_form.py) ∥ P04 (resolve_studio.py) ∥ P05 (report_build.py) }` → `P03` (`.claude/launch.json` + `.ldatm/binding.toml`) → `{ P06 (lifecycle + intake skills) ∥ P07 (resolve skill) ∥ P08 (author skill) ∥ P09 (replay + report skills) }` → `P10` (`manifest.toml` sync + drift check) → `P11` (live/fixture E2E smoke) → `P12` (hygiene + docs close).

**Standing rules on every task:**
1. All Python CLIs live in `tooling/ldatm-skills-bundle/_ldatm/` (never inside `ldatm-*/` member directories) and run with `python3 -B` (`PYTHONDONTWRITEBYTECODE=1`) so `__pycache__` never enters synced skill trees (AC-0.1).
2. All run outputs, `.env` files, screenshots, UI trees, crops, and authored scripts stay in `~/Documents/LDATm-subjects/runs/<run-id>/` — zero app/run artifacts in this repo (AC-0.2 / ADR 0018 G3).
3. `tooling/ldatm-authoring-skill/` stays byte-identical to its closed rehearsal commit; held boards `T01–T43` and `A01–A45` stay untouched (AC-0.4).
4. `python3 tooling/skill-sync/skill_sync.py check` and `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` exit `0` before close.

---

### Wave 0 — Baseline & shared `_ldatm/` contracts

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| P00 | Baseline gate hygiene (per CQ4): remove untracked `.cursor/skills/okf-curator/scripts/__pycache__/` and verify both `skill_sync.py check` and `okf_lint.py` start green | sign-off | AC-0.1 | `python3 tooling/skill-sync/skill_sync.py check` exits `0` (was exit `2` before P00) and `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` exits `0` |
| P01 | Create `tooling/ldatm-skills-bundle/_ldatm/` contract & JSON schemas: `binding.schema.md`, `binding.template.toml`, `FIRST_RUN.md`, and `schemas/{intake,navigation-trace,verdict}.schema.json` + stdlib validator `tooling/ldatm-skills-bundle/_ldatm/schema_check.py` (with `selftest`) | P00 | AC-L.2, AC-1.2, AC-5.2 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/schema_check.py selftest` exits `0` (valid fixtures pass; missing `approved_by`, raw secret leak in `intake.json`, or missing `started_at`/`finished_at` exits non-zero) |

---

### Wave 1 — Zero-LLM localhost HTML & report CLIs (`_ldatm/`)

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| P02 | Build `tooling/ldatm-skills-bundle/_ldatm/intake_form.py` (stdlib only): `preflight` (scans `LDATm-subjects/` for prose tests, `.app`/`.apk`, simulators, `.env` keys), `start`/`serve` (`127.0.0.1`, CSRF token embedded in `GET /` HTML — zero URL query params; `.env` masked editor saving `0600` on disk; `[Approve & Start]` `POST /submit` + `[Copy JSON for Chat]` fallback), `wait` (blocking file/event wait, 0 LLM calls), `--apply-json`, and `selftest` | P01 | AC-0.3, AC-1.1, AC-1.2, AC-1.4, AC-1.5 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/intake_form.py selftest` exits `0`: verifies `GET /` has embedded CSRF token and no URL query requirement, bad CSRF returns `403`, valid `POST /submit` writes mode-`0600` `.env` + redacted `intake.json` and wakes `wait`, and stdout contains zero secret values |
| P03 | Wire workspace binding `.ldatm/binding.toml` + Claude Desktop Preview `.claude/launch.json` (`name: "ldatm-hitl"`, `python3 -B tooling/ldatm-skills-bundle/_ldatm/intake_form.py serve`, `"autoPort": true`, `"autoVerify": false`) | P02 | AC-0.3, AC-L.2, AC-1.4 | JSON parse of `.claude/launch.json` confirms `"autoVerify": false`, `"autoPort": true`, and origin-clean config; `.ldatm/binding.toml` resolves all keys in `binding.schema.md` |
| P04 | Build `tooling/ldatm-skills-bundle/_ldatm/resolve_studio.py` `[parallel P02]` (stdlib + optional subjects Appium/Pillow): serves internal-browser live screen mirror, maps canvas `(x, y)` against `page-source.xml` bounds to compute highest rung (`id → text → structural → offset+under-tap`, plus tight M3 crop when blind), forwards action to Appium, supports `[Snapshot Current Screen]` + `[Finish Walkthrough]`, writes `navigation-trace.json`, includes offline XML+PNG fixture `selftest` | P01 `[parallel P02]` | AC-2.1, AC-2.2 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/resolve_studio.py selftest` exits `0` against synthetic/fixture XML+PNG: `(x,y)` on id-tagged control resolves `id`, duplicate-label cell resolves `structural`, nameless icon resolves `offset+under-tap` + crop, writes schema-valid `navigation-trace.json` |
| P05 | Build `tooling/ldatm-skills-bundle/_ldatm/report_build.py` `[parallel P02]` (stdlib only): pure read-model projection from `intake.json` + optional `navigation-trace.json` + `author-meta.json` + `replay-log.jsonl` → `verdict.json` + `verdict.md` (with HTML preview option), computing executed tests/runs, pass/amber/fail %, cause breakdown, rung breakdown, and exact stage durations; refuses any mutation of `replay-log.jsonl`; includes `selftest` | P01 `[parallel P02]` | AC-4.1, AC-5.1, AC-5.2 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/report_build.py selftest` exits `0`: verifies `amber` step never produces `PASS`, `replay-log.jsonl` sha256 is unchanged before/after, and `stage_durations_s` + rates match fixture math |

---

### Wave 2 — Portable `ldatm-*` skill definitions & `skill-sync` projection

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| P06 | Author `ldatm-lifecycle/SKILL.md` and `ldatm-intake/SKILL.md` (+ per-skill binding copies per `sdd-*` self-contained pattern) under `tooling/ldatm-skills-bundle/`: router state table, interrupt rules, mandatory Glance Gate before Provision, Cursor (`browser_navigate`) + Claude (`preview_start`) internal-browser instructions, hard *"Never click Approve for HITL"* rule, iOS pin check + Android `deferred_android` handling | P01, P02, P03 | AC-0.3, AC-L.1..L.3, AC-1.1..1.6 | Both `SKILL.md` files pass frontmatter check, contain explicit anti-self-approval rule, pre-registration-before-boot invariant, and zero hardcoded user secrets or APP-1 strings |
| P07 | Author `ldatm-resolve/SKILL.md` `[parallel P06]` under `tooling/ldatm-skills-bundle/`: optional invocation rules (manual fast-authoring or `on_unlocated_step = "resolve_studio"` escalation), internal-browser `resolve_studio.py` workflow, `navigation-trace.json` handoff to `ldatm-author` | P01, P04 `[parallel P06]` | AC-2.1, AC-2.2 | `SKILL.md` specifies skip-by-default rule, internal-browser tap studio commands, and `navigation-trace.json` output contract |
| P08 | Author `ldatm-author/SKILL.md` `[parallel P06]` under `tooling/ldatm-skills-bundle/`: consumes `intake.json` + optional `navigation-trace.json`, walks `id → text → structural → offset+under-tap` (+ local ADR 0019 vision crop fallback when all four tree rungs miss), enforces `60 min / $25` stop-loss, writes `author-meta.json` + flat zero-model replay script in `LDATm-subjects/runs/<run-id>/` | P01 `[parallel P06]` | AC-0.4, AC-3.1, AC-3.2 | `SKILL.md` preserves closed ladder + stop-loss + no-swap invariants; `git diff tooling/ldatm-authoring-skill/` is empty |
| P09 | Author `ldatm-replay/SKILL.md` and `ldatm-report/SKILL.md` `[parallel P06]` under `tooling/ldatm-skills-bundle/`: `single` (`1×`) vs `rehearsal` (`20×` fresh-install + state-reset) execution, Amber rule, 5-way failure classification (`runner|test|data|environment|app`), no auto-rewrite loop, and read-only `report_build.py` invocation | P01, P05 `[parallel P06]` | AC-4.1..4.3, AC-5.1, AC-5.2 | Both `SKILL.md` files match `replay-log.jsonl` and `verdict.schema.json` contracts and state Amber + read-only-report rules explicitly |
| P10 | Register `[[family]] id = "ldatm"` (`source = "tooling/ldatm-skills-bundle"`, `members = ["ldatm-lifecycle", "ldatm-intake", "ldatm-resolve", "ldatm-author", "ldatm-replay", "ldatm-report"]`, `projections = [".claude/skills", ".cursor/skills"]`) in `tooling/skill-sync/manifest.toml`; run `skill_sync.py fix` and `skill_sync.py check` | P06, P07, P08, P09 | AC-0.1, AC-0.4 | `python3 tooling/skill-sync/skill_sync.py check` exits `0` with `OK ldatm` and `OK ldatm-authoring`; `_ldatm/` is absent from `.cursor/skills/` and `.claude/skills/` |

---

### Wave 3 — End-to-end verification & close

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail verification (red → green) |
|----|------------------------------|---------|------|--------------------------------------|
| P11 | End-to-end verification per CQ3 in `~/Documents/LDATm-subjects/runs/`: run `ldatm-intake` Glance Gate → `ldatm-author` / `ldatm-replay` (`single` profile on `ui-tests/gallery-block.md`, `WordPress.app`, iPhone 16 / iOS 18) → `ldatm-report`, plus `resolve_studio.py` trace verification; confirm `verdict.json` + `verdict.md` report exact stage durations and pass/fail % | P10 | AC-1.4, AC-2.2, AC-3.2, AC-4.3, AC-5.2 | `verdict.json` validates via `schema_check.py`, `stage_durations_s` has positive measured floats for every executed stage, and 0 LLM calls occurred during `wait`, `replay`, and `report` |
| P12 | Final hygiene & governance sweep: update `AGENTS.md` workflow-skills table if appropriate, verify `git status` contains zero captures/scripts/`.env`/`__pycache__`, `git diff tooling/ldatm-authoring-skill/` is empty, `skill_sync.py check` exits `0`, `okf_lint.py` exits `0`; mark this board `DONE` | P11 | AC-0.1, AC-0.2, AC-0.4 | Both gates exit `0`; G3 grep/status check clean; board marked `DONE` with date |

---

### Review-fix wave — 2026-11-17 (code review of `d6915b7`)

Fixes stay inside `P02` / `P04` / `P05` / `P03`. No new task ids. `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` is the merge gate (`.github/workflows/ldatm-selftests.yml`).

| Area | What changed |
|---|---|
| Resolve ladder | Anonymous inner nodes promote to the owning control's unique id; structural index counts visible direct children only; hidden twins count toward uniqueness; `value` is not a text locator; a failed crop is not recorded. |
| Resolve input | `type` sends W3C key actions and stores the characters in `locator.input_text`. `text_input_redacted` stays `"[typed]"`. Studio rows use `textContent`. Bad JSON returns 400. |
| Intake | `apply-json` requires the Glance CSRF token. `.env` is confined to the subjects workspace and written only after schema validation. Re-preflight drops a stale `intake.json`. Android always records `deferred_android`. A missing interpreter records `failed`. `ask` serves a one-click retry/stop page. |
| Report | `single` PASS is exactly 1/1. Rung totals use the longest step list. |
