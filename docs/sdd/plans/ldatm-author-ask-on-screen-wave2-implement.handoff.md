# Handoff — implement Wave 2 of the ask-on-screen change (`AS50`–`AS62`)

**Date:** 2026-12-11. **Start with `/sdd-implement`** on [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md), Wave 2.

**Scope.** Wave 2, `AS50`–`AS62`: the on-screen ask, screenshots, a lost device, the decision form and its answers, resume, the review form per lock, and the app's arm C ask.
- The owner gave the go for Wave 2 on 2026-12-11, after Wave 1 and its review fixes.
- **`AS12` is still open.** The owner must re-approve the arm C policy rows before `AS59` and `AS60`, and `AS61` follows `AS59`. Build `AS50`–`AS58` first. Then stop and ask the owner for `AS12` (see "The `AS12` stop" below).
- `AS13` (the eval version) and `AS14` (AA60 attempt 5) wait on Wave 3. Neither is this session's. No eval version is cut at Wave 2's gate.

**Governance (unchanged):**
- OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**.
- Do not print `.env`, credential values or the API key, and never put a secret on argv. Never load a `.env` file through a shell (`.`, `source`, `set -a`): parse it in Python and print names only. Never open a file under a "secrets" folder.
- Do not write run artifacts, page source, screenshots, transcripts, captures or locator-memory files into this Git repository. Fixture XML and PNGs in selftests are synthetic (a hand-built PNG header is enough), never copied from run folders.
- `tooling/ldatm-authoring-skill/` stays byte-frozen.
- Never approve a Glance, an ask, a review or a policy row on the human's behalf. Never write or edit an intake for the owner.
- Commit, push or open a PR only when the owner asks. If on `main`, branch first. Never stash or reset.

## Repository state at handoff

- Wave 1 is `252a34e`, and its review fixes are `cd1a8b5`. Both are on `author-ask-on-screen-spec-plan`, together with the docs commit `36327bf`.
- That branch merged into `main` through PR [rajnishkhatri/LDATm#3](https://github.com/rajnishkhatri/LDATm/pull/3), merge commit `51ca8c0`, on 2026-12-11. This handoff was merged after it. Start Wave 2 from `main`, on a new branch.
- **The tasks' line numbers are from `a9ebdc7` and have drifted.** Wave 1 added about 3,200 lines to `author_observe_act.py`. Each row also names its function. Here is where they sit at `cd1a8b5`:

| Name in the task | File | Line at `cd1a8b5` |
|---|---|---|
| `run_observe` / `run_act` / `_write_failed` | `author_observe_act.py` | 552 / 1202 / 737 |
| `ask_open` / `_ask_state` / `ask_status_input` | `author_observe_act.py` | 2444 / 2509 / 2557 |
| `_resume_anchor` / `resume` / `_review_request` | `author_observe_act.py` | 2698 / 2882 / 3112 |
| `AppiumTransport` | `author_observe_act.py` | 3489 |
| `ask_answer_reason` / `render_ask_html` / `render_review_html` | `author_forms.py` (unchanged) | 193 / 301 / 333 |
| `ask_refusal` / `offered` / `answer` / `fold` | `author_walk.py` | 660 / 1147 / 1245 / 1640 |
| `toolShapes` (`ask` at 90) / `askDeferGate` | `tooling/ldatm-app/src/tools-sdk.ts` | 58 / 129 |
| `TOOL_DESCRIPTIONS` / `askShapeRefusal` | `tooling/ldatm-app/src/tools.ts` | 80 / 176 |
| `openAsk` | `tooling/ldatm-app/src/runner.ts` | 431 |

- The eval pin is still `v11 prose_step hint` (`4276925793e6`, commit `6c4e512`).

## Read first, in this order

| # | File | Why |
|---|---|---|
| 1 | [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md) | The board: its status line, "Hard limits", Owner gates (`AS12`), Wave 2, and the criterion→task map. Each pass/fail cell starts "Red first:": that is the test to write first. |
| 2 | [`ldatm-author-ask-on-screen.plan.md`](ldatm-author-ask-on-screen.plan.md) | §1 (the fold), §3 (the `ask`, `ask_answer` and resume records of the decision form), §4 (how `rules.py` and the helper stay one), §7 (Wave 2), §12 (seams). |
| 3 | [`../specs/ldatm-author-ask-on-screen.rules/rules.py`](../specs/ldatm-author-ask-on-screen.rules/rules.py) and `tables.py` | Tables R2 (ask refusals), R4 (ask causes) and R5 (answers) are the rules `AS52`–`AS54` and `AS57` implement. `author_walk.py` already mirrors them; Wave 2 wires them to real records and forms. |
| 4 | [`../specs/ldatm-author-ask-on-screen.spec.md`](../specs/ldatm-author-ask-on-screen.spec.md) | The law (SPEC-OK 2026-12-10). Wave 2 needs §3.1, §4.0 R2/R4/R5, AC-AS5, AC-AS6, AC-AS7, AC-AS8.3, AC-AS10.1, AC-AS10.2(h)(l), AC-AS10.3, AC-AS10.6, AC-AS10.7, AC-AS11.2, AC-AS11.3 and AC-AS12.6. |
| 5 | [`ldatm-author-intent-binding.permission-policy.md`](ldatm-author-intent-binding.permission-policy.md) | The arm C rows `AS12` re-approves: the `mcp__ldatm__ask` row, its input line and the threat row. Read before `AS59`. |
| 6 | [`ldatm-author-ask-on-screen-implement.handoff.md`](ldatm-author-ask-on-screen-implement.handoff.md) | Wave 1's handoff. Its "Traps" still hold. |
| 7 | `docs/architecture/log.md`, the 2026-12-11 entries | Wave 1 and its review fix round: what the fold now rebuilds, and the line mode of `conformance.py`. |

## Baseline (at `cd1a8b5`, 2026-12-11)

All of these passed. Re-run them before the first edit. Do not install packages. In a fresh worktree, `npm` needs `node_modules`; ask the owner rather than install.
- `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`: exit 0, 11 helpers, five runs in a row.
- From `docs/sdd/specs/ldatm-author-ask-on-screen.rules/`, `python3 -B conformance.py`: 28 tests in both modes (`states` and `lines`), about 100 s.
- `npm --prefix tooling/ldatm-app run typecheck`: exit 0.
- `npm --prefix tooling/ldatm-app test`: 129/129.
- `python3 tooling/skill-sync/skill_sync.py check`: 0 drifted.
- `python3 -B .claude/skills/okf-curator/scripts/okf_lint.py`: 0 warnings, 0 failures.

## Order of work

The board's Wave 2 lead gives the lanes. In short:
1. Lane `H`, in `author_observe_act.py`, one at a time: `AS50` (screenshots), then `AS51` (lost device).
2. Lane `W`, alongside: `AS52` (`ask_shape` in `author_walk.py`).
3. Lane `F`, in `author_forms.py`: `AS56` (the decision form) after `AS50` and `AS52`, then `AS57` (the answer check).
4. Lane `H` again: `AS53` (`ask_open` / `ask_status_input`) after `AS51` and `AS52`; then `AS54` (answers) after `AS53` and `AS57`; then `AS55` (resume).
5. `AS58` (the review form per lock) after `AS55` and `AS56`.
6. **The `AS12` stop**, below. Then `AS59` and `AS60` (app, arm C), then `AS61` (ask text, then `skill_sync.py`).
7. `AS62` is the gate.

Each code task is red then green: add the assertion in the row's pass/fail cell, watch it fail, then make it pass. Run the touched helper's `selftest` after every change. Run `conformance.py` after every change to `author_walk.py` or to a line the fold reads.

## The `AS12` stop

When `AS50`–`AS58` are green, stop and report to the owner before touching `tools-sdk.ts`, `tools.ts` or `runner.ts` for the ask.
- Show the owner the three policy rows `AS12` covers: the `mcp__ldatm__ask` row, its input line, and the threat row's "the choices are fixed".
- List the four code changes spec §3.1 names:
  1. the `ask` schema takes the decision form;
  2. the gate denies a Table R2 refusal with its move, instead of throwing;
  3. `ask-status --input` applies AC-AS6.10;
  4. `step_index` 0 is accepted.
- Load `cas-guard` first. Write the owner's re-approval into the policy file only with the owner's own words and the date. Never write it for them.
- If the owner declines, or changes a row, the change goes to `sdd-replan`.

## Traps

- **`rules.py` is the law for run-time rules.** If `author_walk.py` and `rules.py` disagree, the helper is wrong. If `rules.py` looks wrong, stop: a change to it is a spec amendment the owner signs (`sdd-replan`, then the owner). Never edit `rules.py`, `tables.py`, `tests.py` or `explore.py`.
- **Every new record must fold.** Wave 1's review found that the helper only matched the model when the model's state was injected, because `fold` rebuilt almost nothing from the log. `fold` now rebuilds the whole state. Each record Wave 2 adds or changes must be read back by `fold`, and `conformance.py --mode=lines` must write it the way the helper does. That means the decision-form `ask`, the `ask_answer` with its answers and `lock_withdrawn`, the resume `anchor`, and the review fields. A record the fold does not read is the Wave 1 bug again.
- **A person's lock is keyed by row identity, not candidate id.** Candidate ids change from screen to screen, so the fix round keyed locks and failed rows by `row_identity`. A `pick` or `typed` answer (`AS54`) must write the identity.
- **After a rebuild, the observe line describes the landing screen** (`_describe_landing`). `AS50`'s screenshot must be of that same screen. Capture the landing screen's PNG when `_describe_landing` rewrites the line, or the form's markers will sit on the wrong picture.
- **`off_path_set.start_line` is the act's 1-based observe line.** Any code `AS51` or `AS55` adds that reads it must count the same way.
- **`probe_for` reaches the helper as one JSON argv item** (`--probe-for=<json>`). Any new app field with free or dash-leading values follows the same one-item rule. Free text goes on stdin (`--free-text=-`), never argv.
- **The app holds a copy of the step filter** (`stepActs` in `src/plan-schema.ts`, mirroring `author_walk.step_acts`). Change both together if Wave 2 changes what counts as a step.
- **Skills are edited in one place.** Edit `tooling/ldatm-skills-bundle/ldatm-*/SKILL.md`, then run `python3 tooling/skill-sync/skill_sync.py`. Never edit the copies under `.claude/skills/` or `.cursor/skills/`.
- **Always use `python3 -B`.** A stray `__pycache__` makes `skill_sync check` fail.
- **Large lines.** The `ask` record carries every decision's rows. Keep each line under the 64 KiB limit the plan's risks name. The PNG goes to `sources/`, never inline.
- **No page between asks** (AC-AS7.5). The form server serves one ask and stops.

## Gates that stay closed

| Item | Needs |
|---|---|
| `AS59`, `AS60`, `AS61` | `AS12`, the owner's re-approval, quoted with a date in the policy file. |
| Wave 3 (`AS65`–`AS70`) | `AS62` green and the owner's go. |
| `AS13` eval version | Wave 3's gate and the owner's binding edit. |
| `AS14` AA60 attempt 5 | Wave 3, `AS13`, and the owner asking. One live task at a time. |

## What done looks like (this session)

`AS50`–`AS61` each meet their pass/fail cell, and `AS62`'s gate holds:
- `run_selftests.py` exits 0;
- `conformance.py` exits 0 over all 28 tests in both modes;
- the app's typecheck and tests exit 0;
- `skill_sync.py check` shows 0 drifted;
- `git diff -- tooling/ldatm-authoring-skill` is empty, and AC-AS11.3's diffs are empty (no change to `enforce_breaker`'s counting, the seal manifest's file list, the replay template or `replay_runtime.py`'s replay functions);
- `git status` shows no run artifact, page source, screenshot, `.env` or `__pycache__`.

Then:
- the board's rows and status line are updated;
- `docs/architecture/log.md` gains a 2–4 line entry;
- `okf_lint` reports 0 warnings and 0 failures;
- the owner is asked about committing and about Wave 3.

## Skills to load (CLAUDE.md rule: load before reading files or running commands)

| Work | Skill |
|---|---|
| Driving the board | `sdd-implement`; `sdd-replan` when a task is blocked or the board is wrong; `sdd-converge` for gaps after the gate |
| Helpers, forms, ask, resume, review | `ldatm-lifecycle`, which routes to `ldatm-author` |
| `AS12`, and the gate in `AS59` | `cas-guard` |
| The app's ask schema and runner (`AS59`, `AS60`) | `cas-build`; `cas-eval` for its no-key tests |
| Prompt and skill text (`AS61`) | `cas-build` for the prompt; the `ldatm-author` skill for its own text |
| Any doc under `docs/` | `okf-curator` |

## Do not

- Boot a simulator, call a model or run a live Author or replay run.
- Serve a real form and answer it. Selftests drive the answer path with a fake submit.
- Write, copy or edit an intake for the owner, or write the owner's `AS12` approval.
- Change signed spec text, the model files, ADR 0022 or ADR 0023, or an approved policy row without `AS12`.
- Touch `enforce_breaker`'s counting, the seal manifest's file list, the replay template or the replay functions of `replay_runtime.py` (AC-AS11.3).
- Add a third-party dependency or install packages. Read a PNG's size from its header, without an image library.
- Print a credential value or the key, or put either on argv.
- Commit, push or open a PR unless the owner asks.

## Fresh session start

1. Open this file.
2. Check the repository state above: start from `main`, on a new branch.
3. Load `sdd-implement`.
4. Re-run the baseline.
5. Start `AS50` and `AS52`.
