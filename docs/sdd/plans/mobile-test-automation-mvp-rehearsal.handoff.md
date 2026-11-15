# Handoff — LDATm MVP capability rehearsal, waves D1–E (after the wave-C merge)

**Date:** 2026-11-15. **Start here in a fresh session.** Law: [`mobile-test-automation-mvp-rehearsal.spec.md`](../specs/mobile-test-automation-mvp-rehearsal.spec.md). Tasks: [`mobile-test-automation-mvp-rehearsal.tasks.md`](mobile-test-automation-mvp-rehearsal.tasks.md). Results: [`../../research/mobile-test-automation-mvp-results.md`](../../research/mobile-test-automation-mvp-results.md). This file replaces the 2026-11-14 remainder handoff in place; that version is in git history (`f361a68`).

Waves A, B and C are merged on `main` (`fa3adca`). Nothing has been pushed. Every number that lands in the results doc is indicative and never ADR 0018 gate-2 evidence. Do not start the ADR 0018 bank-app spike. Do not send bank-app manual-test text, screenshots, UI trees, logs, or authored flows to a model. The subjects are public OSS: M1 may send WordPress screens, trees and prose to a coding agent (HV4).

## State on main (verified 2026-11-15)

| Id | State | Where it lives |
|---|---|---|
| R01–R04 | Done | Results §0 and §1. |
| R05 | Closed, vault list unmet — recorded shrink | §1. Do not retry. Leave `src/bitwarden-ios` and container `ldatm-vaultwarden` alone. |
| R06 | Closed 2026-11-15 | `captures/r06-wordpress/R06-COMPLETE.json`: 39 screens — kept 27, recorded-absent 1, prerequisite-not-met 8, stopped-path 3. Dark-mode: 11 screen directories under `captures/r06-wordpress-darkmode/`. |
| R07 | Closed as shrink | `R07-SCOPE-SHRINK.md` in the capture tree; recorded in §2. No Bitwarden screen was ever captured. |
| R08 | Done | §2: WordPress 34 touched controls, 0 blind (Wilson 95% 0–10.2%); census floor unmet and recorded; Bitwarden unmet at zero. The ≤5%-both-apps headline was **not** entered. |
| R09 | Done | 241 crops, `corpora/r09-wordpress-vision/provenance.json`; zero synthetic. Single writer = the vision agent. |
| R10 | Done | `r10-thresholds.json` + `r10-calibration-split.json`: 15 targets, per-template thresholds, 2 zeroed at calibration. |
| R11 | Done | `r11-results.json` + `toolchains/r11-container.log`: 6 PASS / 7 FAIL / 2 NOT-TESTED; 421 look-alike tests, zero false accepts; light icon templates do not transfer to dark mode; exact-read 284 reads, misread 15.5% (mostly unpainted accessibility-label strings — corpus-construction lesson). |
| R12 | Done | §3: two-frame settle on the pinned path — median 0.136 s, p95 0.140 s, 15 runs. |
| R13–R17 | Not started | This handoff. |
| R18 | **New**, not started | Added by the 2026-11-15 wave-D readiness replan (board, WP-R1 table). The blocker fix below. |

UiAutomator2 8.7.3 stays uninstalled. Results §4–§6 are empty; §4 still carries a stale "(blocked on §0.a/§0.c)" line, which the D2 writer replaces with the R18 outcome note.

## The blocker D2 runs into

The three stopped-path screens are the app's final server-writes: the publish tap (flow 2/07), the schedule tap (flow 3/08), the featured-image upload (flow 4/07). They failed reproducibly even over a live verified tunnel. §0.a tests 2, 3 and 4 end on exactly those steps. Test 1's core path needs a custom-post-type row on More that WordPress iOS 25.4.2 does not build (prerequisite-not-met); it is authored as attempted-and-failed under AC-1.1 and never swapped. n = 5 and the frozen pass line is 4 of 5 (§0.c): unreachable while the server-write path fails (at most 1 of 5), and zero slack after the fix — tests 2–5 must all reach three consecutive greens. So R18 runs before any authoring, in D1, beside R13.

## R18 — server-write repair (D1, subjects-only worktree)

Worktree `rehearsal/r18-serverwrite-env`, cut from `main`; it commits nothing to this repository. **Timebox: half a day.** R18 may retap publish/schedule — sanctioned here only, superseding the old handoff's do-not-repeat line. It does not reopen R05, R06 or R08 and rewrites no §2 figure. The census record stands.

1. Start a fresh tunnel (`toolchains/cloudflared/cloudflared`) to `http://127.0.0.1:8888`; verify HTTP 200 through it before any tap. Never reuse a dead hostname.
2. Turn on server-side visibility: `wordpress-localhost/` is docker-compose — tail the web container's access/error logs and enable `WP_DEBUG_LOG`.
3. Reproduce once: a scripted publish tap on a throwaway post while the logs run. Classify where the write dies: never arrives / arrives and errors (status, PHP error) / redirects to a stale canonical host.
4. Apply the smallest fix the logs name. First candidate: make `siteurl`/`home` follow the request Host (a small mu-plugin), so WordPress's canonical URL tracks each session's quick-tunnel hostname instead of a stale one. For the featured-image hang: raise upload size/time limits, then retest on the fresh tunnel.
5. Re-verify on a fresh session: one scripted publish tap completes with no "An error occured" dialog and the post is publish-status server-side (DB or REST read), and one featured-image upload completes. Evidence — logs, scripts' output, before/after session ids — under `captures/r18-serverwrite/`.
6. No new tool install without asking the human by name. Three failures of one step stop the slice (standing rule) and return to sdd-replan.

## Ask once, only if R18 fails

If the timebox ends without the green re-verify, ask the human one question and wait for one answer:

1. **Run D2 anyway.** Author and replay all five tests; tests 2–4 die at their final step every run and are recorded by cause class; the funnel line fails honestly in §4.
2. **Skip the replays.** Close §4 as "not measured, because the subject environment cannot complete server-writes", and go to R17.

A bare yes is not an answer. Do not choose between these two inside the session.

## Wave plan

| Wave | Starts when | Mergeable branch | Writes | Other worktrees |
|---|---|---|---|---|
| D1 | Now — C is merged | `rehearsal/r13-authoring-skill` | Skill source `tooling/ldatm-authoring-skill/`, both projections, new member-less family in `tooling/skill-sync/manifest.toml` (shape: the `diagrams` family). No results section. | `rehearsal/r18-serverwrite-env` (subjects only, no repo commit) |
| D2 | D1 merged **and** R18 outcome recorded — after an R18 FAIL, only once the human has answered | `rehearsal/wave-m1` | Results §4, opening with the R18 outcome line. R14, R15, R16 stay on this one worktree. | none |
| E | D2 merged | `rehearsal/r17-results-close` | Results §5 and §6. | none |

Task reminders (full cells on the board):

- **R13** — frontmatter marks the skill capability-rehearsal-scoped; pass cell = `python3 tooling/skill-sync/skill_sync.py check` exit 0 with both projections byte-identical to source; grep the skill files for credentials, screen content, APP-1 — must find nothing.
- **R14** — the five §0.a tests, authored by a coding agent executing the skill against a live Appium session; per test record agent, model, skill git commit, human minutes, model spend; stop-loss 60 min / $25 [estimate]; attempted-and-failed recorded, never swapped (test 1 will be).
- **R15** — 20 replays per authored test from fresh install + `reset-state.sh`; per-step resolving rung; per run pass/**amber**/fail + cause class; one lossless WebDriver capture source, chrome bands excluded; latency, page-source cost, screenshot cost, session starts, WebDriverAgent stalls.
- **R16** — §4 tables: funnel yield vs the 4-of-5 line as pre-registered; demand-side share with raw counts.
- **R17** — §5 row by row (HV1–HV7 and H-analogs; the Bitwarden rows record the shrink, never silence), §6 headlines written last, honesty-tag sweep, hygiene search, board updated to DONE with date.

## Housekeeping before D1

Eight old worktrees sit under `/Users/rajnishkhatri/Documents/LDATm-worktrees/` (r01-preregistration, r03-vision-venv, r06-device-captures, r06-remainder, r09-corpus-close, r09-vision-corpus, wave-m2-m3, wave-toolchain). Everything mergeable is merged; the rest had empty repo diffs by rule. Remove them (`git worktree remove <path>`, then delete the branches) or leave them — but **do not reuse any of them**. Cut D1's two worktrees fresh from `main`.

## Machine facts already on this Mac

Do not reinstall these. Record a deviation in §1 before any new measurement if a pin is no longer true.

- Node `v22.14.0`. Xcode 16.0 (16A242d). WordPress.app `25.4.2`. iPhone 16 / iOS 18.0 simulator, UDID `55642314-E93F-45CA-AD8C-0690A988F927`.
- Appium prefix: `~/Documents/LDATm-subjects/toolchains/appium`. `APPIUM_HOME` is `.../toolchains/appium/home`. Python venv: `.../toolchains/appium-venv` (Python 3.14.7).
- WebDriverAgent derived data: `.../toolchains/appium/wda-derived`, product `WebDriverAgentRunner-Runner.app`; the working prebuild passed `OTHER_CODE_SIGN_FLAGS=--strip-disallowed-xattrs`; sessions use `usePrebuiltWDA`.
- WordPress app: `~/Documents/LDATm-subjects/binaries/ios/WordPress.app`. Local site: `~/Documents/LDATm-subjects/wordpress-localhost/` (docker-compose; `snapshots/` is the SQL reset source) on `127.0.0.1:8888`, title "LDATm Localhost Test Site". The simulator reaches it only through a temporary tunnel; `localhost` from the app was rejected. No tunnel is left running — start a fresh one before a tap.
- cloudflared binary: `~/Documents/LDATm-subjects/toolchains/cloudflared/cloudflared`.
- Vision venv: `~/Documents/LDATm-subjects/toolchains/vision-venv`. Container `ldatm-vision-amd64`, image `ldatm-vision-amd64:r04` — idle in D1–E.
- Bitwarden checkout `~/Documents/LDATm-subjects/src/bitwarden-ios` at `59f98219`; container `ldatm-vaultwarden`; synthetic account `~/Documents/LDATm-subjects/secrets/bitwarden.env` (mode 600). Leave all three alone. Never print that file; never copy a password, token, or recovery code into this repository or into a prompt.
- Check free disk before a capture wave. `git status` and `git diff` hang on this checkout while files are iCloud-evicted (`ls -lO` shows `dataless`); run `brctl download` first. `git rev-parse` and `git log` are safe.

## Fresh-session prompt

Read `docs/sdd/plans/mobile-test-automation-mvp-rehearsal.handoff.md`. Act as supervisor; implementing agents get one fresh worktree each, cut from `main`; do not reuse the eight old worktrees. Start D1: `rehearsal/r13-authoring-skill` (R13) and `rehearsal/r18-serverwrite-env` (R18, subjects-only, half-day timebox). Merge R13 only after `skill_sync.py check` exits 0; record R18's outcome. If R18 failed, ask the one D2 question and wait. Then D2 on `rehearsal/wave-m1` (R14–R16, results §4), then E on `rehearsal/r17-results-close` (R17, §5–§6). Do not retry R05 or touch Bitwarden. Do not reopen R06 or R08. Do not push. Commit only when the human asks.
