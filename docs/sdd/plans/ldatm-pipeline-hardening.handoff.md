# Handoff — `ldatm-*` pipeline hardening (oracle + cause-class + report + gate + secrets)

**Date:** 2026-11-17. **Start here in a fresh session, then run `/sdd-implement`.** Law: [`../specs/ldatm-pipeline-hardening.spec.md`](../specs/ldatm-pipeline-hardening.spec.md). Tasks: [`ldatm-pipeline-hardening.tasks.md`](ldatm-pipeline-hardening.tasks.md). Evidence: [`../../research/mobile-test-automation-ldatm-pipeline-adversarial-review.md`](../../research/mobile-test-automation-ldatm-pipeline-adversarial-review.md).

Governance (unchanged): OSS/synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1/bank data, no held task. Every number is indicative — never ADR 0018 gate-2 evidence. **Freeze distinction (important):** `tooling/ldatm-authoring-skill/` stays byte-frozen (AC-0.4); the `tooling/ldatm-skills-bundle/ldatm-*` skills are **in scope** and edited by this work. Nothing is committed or pushed.

## Why this work exists

A fresh `/ldatm-lifecycle` ran gallery-block.md end-to-end on iPhone 16 / iOS 18 to a schema-valid **PASS** (`run-20261117-203535`), and an 8-dimension adversarial review (26 findings; **12 CONFIRMED + 2 PLAUSIBLE**) verified each finding. The harness is sound; the **oracle is weak**: PASS is minted from "no step missed," not "the outcome happened." The independent DB check found **0 attachments / 0 posts** — the PASS had no server-side evidence. This board hardens the oracle, cause classification, report projection, the `apply-json`/`--resume` gate, schema secret checks, a secret-in-argv leak, and the Android fall-through. Full finding→fix detail is in the evidence doc (`F1..F13`, §4 and §6).

## State on main (verified 2026-11-17)

| Item | State | Where |
|---|---|---|
| `ldatm-pipeline-skills` (P00–P12) | DONE | spec/tasks marked DONE; HEAD `d6915b7` |
| Live validation `run-20261117-203535` | PASS (agent `claude`, model `claude-opus-4-8`) | `~/Documents/LDATm-subjects/runs/run-20261117-203535/` (outside repo) |
| Adversarial review | 12 CONFIRMED + 2 PLAUSIBLE | evidence doc (new, untracked) |
| This spec + tasks + handoff | DRAFT, not committed | `docs/sdd/{specs,plans}/ldatm-pipeline-hardening.*` |
| Prior smoke `run-20261117-gallery-smoke` | present (reference) | same line numbers as this run's script (differ only in `ROOT`) |

Nothing has been pushed. The 2026-11-17 review-fix wave of `ldatm-pipeline-skills.tasks.md` already touched `P02/P03/P04/P05`; this board is additive and does not reopen `AC-0..AC-5`.

## Before implementing: sign off the three questions

`/sdd-implement` needs an approved task list. The tasks are written for the **recommended** defaults; confirm or override them, then record the sign-off line in the spec:
- **CQ-H1** — shared `_ldatm/replay_runtime.py` (recommended) vs. flat-script prose+lint. Affects `H01`/`H02`.
- **CQ-H2** — missing terminal success signal → `fail` (recommended) vs. `amber`. Affects `H01`/`H03`.
- **CQ-H3** — bind `apply-json`/`--resume` to the served form's one-time token (recommended). Affects `H07`.

A bare "yes" is not multi-option consent. If CQ-H1 flips to flat-script, `H01`/`H02` change shape (prose + an emitted-script lint) — update those two cells before implementing.

## Wave plan

| Wave | Tasks | Mergeable branch | Writes | Coordination |
|---|---|---|---|---|
| H0 | H00 | (any) | nothing (baseline check) | gates must start green |
| H1 — oracle | H01→(H02∥H03)→H04 | `hardening/h1-oracle-runtime` | `_ldatm/replay_runtime.py` (new), `ldatm-author/SKILL.md`, `ldatm-replay/SKILL.md`, both projections via `skill_sync.py fix` | independent of H2/H3 |
| H2 — report | H05∥H06 | `hardening/h2-report` | `_ldatm/report_build.py`, `schemas/verdict.schema.json`, `schema_check.py` fixtures | **shares `schema_check.py` with H3** |
| H3 — gate/schema | (H07→H08)∥H09 | `hardening/h3-gate-schema` | `_ldatm/intake_form.py`, `schema_check.py`, `schemas/intake.schema.json` | **shares `schema_check.py` with H2** — run H2/H3 on one worktree, or merge one then rebase the other |
| H4 — close | H10 | (last) | board → DONE; optional live induced-broken-gallery smoke | after H1/H2/H3 merged |

Each wave's merge gate: `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` exits `0` (CI `.github/workflows/ldatm-selftests.yml`) **and** `python3 tooling/skill-sync/skill_sync.py check` exits `0`. Red→green: encode each finding as a failing `selftest` assertion first.

## Machine facts already on this Mac (do not reinstall)

- Node `v22.14.0`. iPhone 16 / iOS 18.0 simulator, UDID `55642314-E93F-45CA-AD8C-0690A988F927` (the only installed iOS runtime — there is no iOS 16). `WordPress.app` at `~/Documents/LDATm-subjects/binaries/ios/WordPress.app`.
- Appium `3.9.0`, `appium-xcuitest-driver 12.12.4`, `Appium-Python-Client 6.1.6` (the pins `provision` checks). Prefix `~/Documents/LDATm-subjects/toolchains/appium`; `APPIUM_HOME=.../home`; venv `.../toolchains/appium-venv` (Python 3.14.7). WDA derived data `.../toolchains/appium/wda-derived`, `usePrebuiltWDA`.
- Local WordPress: `~/Documents/LDATm-subjects/wordpress-localhost/` (docker-compose; `snapshots/baseline.sql` is the reset source) on `127.0.0.1:8888`. The simulator reaches it **only through a fresh cloudflared tunnel** (the app rejects plain `localhost` under ATS). `wp-config.php` derives `WP_HOME`/`WP_SITEURL` from the request `Host` + `X-Forwarded-Proto`, so a fresh quick-tunnel host auto-applies and survives the per-run DB reset. **No tunnel is left running — start a fresh one before any tap** (`~/Documents/LDATm-subjects/toolchains/cloudflared/cloudflared tunnel --url http://localhost:8888`), write its host to `runs/<id>/tunnel-host.txt`, and verify `tunnel_ok` before replay. Tear it down after (it exposes the local WP publicly).
- Authored replay scripts live at `runs/<id>/<slug>.py` and run as `appium-venv/bin/python -B <slug>.py --runs N --replay`; they read `tunnel-host.txt` and `wordpress-localhost/.env`. An independent server-side check queries the DB directly (`docker exec … mariadb`); a PASS whose gallery renders in-editor still shows **0 attachments** server-side (media uploads only on publish; this test never publishes) — the H1 oracle must assert editor end-state, not server persistence.
- Process note from the live run: synchronize on the blocking `intake_form.py wait` returning `0` as the approval signal — do **not** act on an eager `intake.json` read or a chat "I clicked" (the Preview proxy returns `200` before the write is observable).

## Fresh-session prompt

Read `docs/sdd/plans/ldatm-pipeline-hardening.handoff.md` and its linked spec + tasks. Sign off `CQ-H1..CQ-H3` (defaults recommended) and record the sign-off line in the spec. Then `/sdd-implement` the board starting at `H00`: oracle wave on `hardening/h1-oracle-runtime`, report wave on `hardening/h2-report`, gate/schema wave on `hardening/h3-gate-schema` (keep H2+H3 coordinated on `schema_check.py`), close with `H10`. Each task is red→green via the relevant `_ldatm/*.py selftest`; the merge gate is `run_selftests.py` + `skill_sync.py check`, both exit `0`. Do not edit `tooling/ldatm-authoring-skill/`. Do not start the ADR 0018 spike. Do not push; commit only when the human asks.
