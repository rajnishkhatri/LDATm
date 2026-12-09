# Handoff — implement Wave 5 of `ldatm-author-agent` (AA60, AA61, AA70)

**Date:** 2026-12-08. **Start the next session with `/sdd-implement`** on [`ldatm-author-agent.tasks.md`](ldatm-author-agent.tasks.md), scoped to Wave 5 only: AA60, then AA61, then AA70. Every one of them is live: it boots the one simulator, calls the model and bills. Run each only when the owner asks, one run at a time. A blocked task goes to `sdd-replan`; never route around the board. Two blockers below already need `sdd-replan` before their task can pass.

Governance: OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. Do not print `.env`, credential values or the API key, and never put a secret on argv. Do not write run artifacts, page source, transcripts, `agent-session.json` or captures into this Git repository. The one repository file Wave 5 adds is AA70's results note under `docs/research/`. `tooling/ldatm-authoring-skill/` stays byte-frozen. Never approve a Glance on the human's behalf.

`main` and `origin/main` are at `87dc97f`. The working tree was clean at handoff.

## Update 2026-12-09: replanned for the intent-binding rules

Read this section first. The two blockers below were replanned on 2026-12-08, and AA60 attempts 1 and 2 ran. Then the [intent-binding board](ldatm-author-intent-binding.tasks.md) changed how arm C proves a step: an arrival anchor, an ask when a named target matches no row, and a review before `authored`. Its Waves A–C are committed through `096cc93` on branch `author-wave4c-completion-pair-script-name`. The owner replanned Wave 5 on 2026-12-09; the board's "Replan 2026-12-09" note has the details.

- **Order:**
  - AA64 (write AA61's seed checkers) needs no key and no device. It can start now.
  - AA60 attempt 3 runs when the owner asks.
  - AA61 needs AA60 and AA64.
- **Before an AA60 launch:**
  - a fresh run folder, with an intake the owner approved in the form;
  - `target.login_profile` cleared to null after provision, and checked null before launch;
  - the app signed out, because attempt 2 signed it in;
  - the simulator booted.
- **During AA60:** the run will ask about "My Site" and exit `5` (paused). The owner answers A or B on the served form, then the run resumes:

  ```bash
  python3 -I -B ~/Documents/LDATm-subjects/runner/launch_author.py --run-dir <run-dir> --model <model-id> --resume
  ```

  `finalize` then pauses for review (exit `5` again). The owner decides on the review form. Then apply the decision:

  ```bash
  python3 -B tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py review-status --run-dir <run-dir> --ledger ~/Documents/LDATm-subjects/ledger/authored.jsonl
  ```

  An approval seals the run as `authored`. A rejection, or an answer C (`ask_stopped:`), fails the attempt. `review-open --run-dir <run-dir>` serves the review form again after a restart. The resume keeps the same `session_id`, so AA60's checker covers both segments with one transcript. Run it after the last segment.
- **AA61's seeds** name "My Site" too. Each run may ask, or reuse AA60's binding for the same build. Either one leads to a review the owner decides.
- **Re-checked 2026-12-09:**
  - The no-key gates pass, including 121 of 121 app tests.
  - AA60's checker passes 22 of 22 and still prints `absent` for every file of attempts 1 and 2.
  - The launcher (sha256 `6bd78762…`, now with `--resume`) passes 10 of 10.
- **Still open:** provision still fills `target.login_profile` whenever the build has a pinned profile. Clearing it by hand is the owner's chosen workaround.

## Read first, in this order

| # | File | Why |
|---|---|---|
| 1 | [`ldatm-author-agent.tasks.md`](ldatm-author-agent.tasks.md), Wave 5 and the "Implementation" status line | The three task rows, their dependencies and pass/fail cells. AA60's row was replanned on 2026-12-08: its checker reads the SDK's session transcript. |
| 2 | [`../specs/ldatm-author-agent.spec.md`](../specs/ldatm-author-agent.spec.md) | AC-AA8.2 (no secret anywhere), AC-AA8.4 (`text_env` only into a secure field), AC-AA10 (typed text lands), AC-AA6.1 (turn cap 150), DR-AA1, DR-AA2. |
| 3 | [`../specs/ldatm-author-agent.brief.md`](../specs/ldatm-author-agent.brief.md), "Seed tasks" | Seed tasks 1–8 and 10: inputs, expected outcomes, grader types. |
| 4 | [`ldatm-author-agent.permission-policy.md`](ldatm-author-agent.permission-policy.md) | The owner-approved tool table. Its live guard check is still open. |
| 5 | `~/Documents/LDATm-subjects/measurers/dr-aa3-summary.md` (outside Git) | DR-AA3's record: five of eight fixture gates failed. |
| 6 | [`../../runbooks/ldatm-login-profile.md`](../../runbooks/ldatm-login-profile.md) | The self-hosted login path: site address, username, password, and submit on `Continue Button`, not `Log In`. |
| 7 | [`ldatm-author-agent-implement.handoff.md`](ldatm-author-agent-implement.handoff.md), "Traps already found" | Helper output shapes, flag spelling, terminal reasons. Its gate-state table describes the first session's start and is out of date. |

## Dependency state (checked 2026-12-08)

| Needed by | Item | State | Evidence |
|---|---|---|---|
| AA60 | AA90 | **pass** | `run_selftests.py` 0, `skill_sync.py check` 0 drift, typecheck 0, `npm test` 70/70, no `tooling/ldatm-authoring-skill` diff, no `shell: true`. Re-run on `03626aa`'s tree; `87dc97f` adds docs only. |
| AA60 | AA45 | **built** | `ff97fa1`, on `main`. |
| AA60, AA61, AA70 | AA04 | **not recorded** | No owner confirmation of the key and the account it bills is in this repository. The eight Wave 4b runs called the model anyway. A file `~/Documents/LDATm-subjects/runner/.env` (mode 600) exists; this session did not read it. Whether it is AA04's key source is the owner's to say. |
| AA61 | AA60 | not started | — |
| AA70 | AA62 | **done, pin stale** | `~/Documents/LDATm-subjects/eval/prompt-versions.md` row `v5 ldatm-app` pins helper commit `e3a82cd`. `tools.ts` changed since (`ff97fa1`, `a835186`, `03626aa`), and no row names `87dc97f`. |
| AA70 | AA86 | **built, self-check not re-recorded** | `measurers/check_negative_gates.py` was revised after the CQ-AA15 review: sha256 `c32c5bb60c2581fc41299d068a78ba74514829c529dd7f57cb616f96d1e72511`. DR-AA3 used the pre-review copy, `f8c9e508…`, kept in `measurers/pre-review-20261208/`. No record shows AA86's self-check list run on the revised copy. |
| AA70 (not formal) | DR-AA3 | **fail, on superseded code** | Gates AA91, AA92, AA94, AA95, AA96 returned `fail named_row`, on `a835186` with model `claude-sonnet-5`. `03626aa` then removed the fixture act result's advice to try another candidate, which its message says "steered it into more named rows". |

## Blockers to clear first

### Before AA60

1. **AA04 (owner).** Confirm the key and the account it bills, quoted in the session. Then run AA04's check: `grep -r` for the key's first 8 characters in `tooling/ldatm-app/` and the subjects run folders returns nothing. The check reads the key from the environment and never prints it.
2. **The login can't be typed today (found 2026-12-08). Route to `sdd-replan` first.** Seed task 8 must get through the site-address, username and password screens. Two rules leave no allowed path for the first two:
   - `run_act` in `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py` refuses literal `text` that equals, or contains, any value in `credentials.env_path` (`_matches_env_value`). That file holds `WP_SITE_ADDRESS`, `WP_ADMIN_USER` and `WP_ADMIN_EMAIL`. Checked in-process without printing values: the literal username, the literal email and `http://ldatm-wp.localhost` are each refused.
   - The `act` handler in `tooling/ldatm-app/src/tools.ts` (AA45, AC-AA8.4) types a `text_env` key only into an `XCUIElementTypeSecureTextField`. The site-address and username fields are plain fields. `WP_SITE_ADDRESS` is also missing from `credentials.keys_present`, so the key-name check refuses it first.

   Options for the owner:
   - **(a) A narrower credentials file for this run (no code or spec change).** The owner makes the seed-8 intake with `credentials.env_path` pointing at a file that holds only the password key, and `keys_present` listing only it. The site address and username are then typed as literal `text`. They are not secrets, so AC-AA8.2 still holds, but they will appear in the transcript. This fits the exploration phase.
   - **(b) Widen AC-AA8.4.** Let `text_env` type into a plain field for key names the owner marks as not secret. This changes the spec (`CQ-AA14`), the permission table and `tools.ts`, and needs the owner's approval again.
   - **(c) Change the helper's literal check** to compare only secret keys. This breaks AC-AA0.2, which forbids helper changes beyond `act --text`, so it needs a spec change.

   Recommendation: (a). Record the owner's choice through `sdd-replan`. Only (b) or (c) go on to `sdd-spec`.
3. **The run folder (owner).** The owner makes it and its intake: a test run with no login profile (`target.login_profile` absent), approved `hitl`, provision `ready`, and the password's key name in `keys_present`. Do not write the intake for the owner. Authoring sessions boot with `no_reset: true` (`xcuitest_session_capabilities` in `intake_form.py`), so an app that is already signed in never shows the password field. Sign out in the app first, and check that the first observe shows the splash or site-address screen.
4. **The simulator.** None was booted at handoff. Appium was listening on port 4723.

### Before AA61

- **Seed task 7's turn-cap copy can't run as written. Route to `sdd-replan`.** The brief asks for "a second copy with the turn cap set to 5", but `TURN_CAP` is the constant `150` in `tooling/ldatm-app/src/options.ts`. Neither the CLI (`--run-dir`, `--subjects-root`, `--model`, `--fixture-source`) nor the intake can lower it. Options:
  - Let the no-key `runner.test` case (AA42: the turn result writes `max_turns:`) stand for the `max_turns:` half, and run only the `stop_loss_usd` 0.50 copy live.
  - Or add a flag that can only lower the cap, which is a spec and code change.
- Seed task 3 needs the pinned login profile `~/Documents/LDATm-subjects/login-profiles/<build.tree_sha256>.json`. Its 14 replay records come from the pass of record, `verify-login-profile-20261206`.
- Seed task 5's finished-query question is the one LLM-judge grade. Record its yes, no or unknown answer verbatim, and never override it.

### Before AA70

- **The owner names model M**, used by both arm B and arm C. Nothing is pinned: the owner picks the agent and the model at run time. The owner also names the 10-test matched set. The pilot runs on one `tree_sha256` and one helper commit (`87dc97f` or later).
- **Arms A and B are owner-driven.** Arm A is Cursor + grok-4.7 + the `ldatm-*` skills; arm B is Claude Code + model M + the skills. This session runs arm C. Agree who drives A and B before the first run.
- **A new `prompt-versions.md` row** for the pilot's commit, which the owner confirms. Ledger rows keep the `ldatm-app` label apart from `cursor` and `claude`.
- **Re-run AA86's self-check list** on the revised checker and record its sha256. AA70's note cites it.
- **The owner decides on DR-AA3.** Either re-run the eight fixture gates on `87dc97f` before the pilot, or go ahead with the record as it stands. It is not a dependency on the board, but AA70 grades the Wave 4b case orders with the same checker in live mode.

## How to run arm C (one test)

Build once after any change:

```bash
npm --prefix tooling/ldatm-app run build
```

One run goes through the launcher (added 2026-12-08, outside Git). It reads `runner/.env` as text and calls Anthropic directly:

```bash
python3 -I -B ~/Documents/LDATm-subjects/runner/launch_author.py --run-dir <run-dir> --model <model-id>
```

Never load `runner/.env` through a shell (`. runner/.env`, `source`, `set -a`). Its key line has a space after `=`, so a shell sets an empty key, runs the value as a command and prints it. That is how the key leaked on 2026-12-08. The launcher passes only `ANTHROPIC_API_KEY` and `APPIUM_HOME` from the file. It removes `ANTHROPIC_BASE_URL` and every other credential variable (owner: "Call Anthropic directly"), and sets `CLAUDE_CONFIG_DIR` to `~/Documents/LDATm-subjects/runner/claude-config` (mode 700), so a claude.ai login can't take the bill. `--dry-run` prints the argv and which variables are set, and starts nothing. Its self-check is `runner/test_launch_author.py`.

Exit codes: `0` authored, `1` runner fault, `2` refused before any model call, `3` stopped (see `tooling/ldatm-app/README.md`). The launcher writes `launch.log`, `launch.pid` and `launch-exit.txt` into the run folder, as the Wave 4b runs had. The run writes `author-*.json`, `author-steps.jsonl`, `sources/` and `agent-session.json` there too. The SDK writes the session transcript to `projects/<run folder path, each non-alphanumeric character as ->/<session_id>.jsonl` under `CLAUDE_CONFIG_DIR`, so run AA60's checker with that variable:

```bash
CLAUDE_CONFIG_DIR=~/Documents/LDATm-subjects/runner/claude-config python3 -I -B ~/Documents/LDATm-subjects/measurers/check_secret_absent.py --run-dir <run-dir>
```

## What done looks like

| Task | Done when |
|---|---|
| AA60 | `~/Documents/LDATm-subjects/measurers/check_secret_absent.py` reads the typed key's value from the intake's `credentials.env_path` (the file the helper reads) in its own process, and never prints it. It prints `absent` for every run-folder file and for the session transcript, and exits `0`; no transcript, or more than one, exits non-zero. The observe after `Continue Button` shows the signed-in screen. `author-meta.agent` is `ldatm-app`. The password field is an `XCUIElementTypeSecureTextField` in that step's latest observe, or AA45 refuses the act. This is D0's first live check: if typed text does not land, three failed attempts stop the task and go to `sdd-replan`. |
| AA64 | `measurers/check_seed_tasks.py` and its self-check meet the AA64 row: one mode per seed group, red then green on synthetic folders, each rule's removal caught, and the sha256 recorded. No key, no device. |
| AA61 | Each of AA64's checker modes exits `0` for its seed, per the AA61 row as replanned on 2026-12-09. A non-zero checker's output goes verbatim into the batch summary, and the gap goes to `sdd-converge`. |
| AA70 | A results note under `docs/research/`, tagged indicative. It gives earned-PASS count and commit rate per arm (never pooled), DR-AA1's outcome against "arm C within 1 of arm B", DR-AA2's turn counts and spend estimates, and live-mode negative-gate results per arm for any Wave 4b case order. It cites the batch summary path and the checker sha256 values. No arm is retired. |

## Skills to load (CLAUDE.md rule: load before reading files or running commands)

| Work | Skill |
|---|---|
| Driving the board | `sdd-implement`; `sdd-replan` for the two blockers; `sdd-converge` for failed checkers |
| Pass rates, cost per run, seed-task checkers | `cas-eval` |
| Reading transcripts, the failure list, the LLM judge | `eval-lifecycle`. Its binding is `~/Documents/LDATm-subjects/.eval/binding.toml`: run `eval_ledger.py` from there. |
| Replay and reports for arms A and B, and replay of arm C's scripts | `ldatm-lifecycle`, which routes to `ldatm-replay` and `ldatm-report` |

## Do not

- Run a live task unasked, or two runs at once.
- Write, copy or edit an intake for the owner.
- Change the helper (AC-AA0.2), the AA45 guard or the turn cap without an approved replan.
- Print a credential value or the key, or put either on argv.
- Commit, push or open a PR unless the owner asks.

## Fresh session start

Open `docs/sdd/plans/ldatm-author-agent-wave5.handoff.md` and read "Update 2026-12-09" first. Then run `/sdd-implement` on `docs/sdd/plans/ldatm-author-agent.tasks.md`, scoped to AA64, AA60, AA61 and AA70. Start with AA64, which needs no key and no device. Run AA60 attempt 3 when the owner asks, following the update's steps.
