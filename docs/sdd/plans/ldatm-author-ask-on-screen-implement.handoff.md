# Handoff — implement Wave 1 of the ask-on-screen change (`AS20`–`AS47`)

**Date:** 2026-12-10. **Start with `/sdd-implement`** on [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md).

**Scope:** Wave 1, `AS20`–`AS47`: the run-time rules, the walk and the tool shapes. None of it boots a simulator or calls a model. After `AS47`'s gate holds, report to the owner and ask before going on to Wave 2.
- Wave 2 (`AS50`–`AS62`) needs the owner's go. Its arm C code (`AS59`, `AS60`) also waits on `AS12`, the owner's re-approval of the arm C policy rows.
- `AS13` (the eval version) and `AS14` (AA60 attempt 5) wait on Wave 3. Neither is this session's.

**Governance (unchanged):**
- OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**.
- Do not print `.env`, credential values or the API key, and never put a secret on argv. Never load a `.env` file through a shell (`.`, `source`, `set -a`): parse it in Python and print names only. Never open a file under a "secrets" folder.
- Do not write run artifacts, page source, screenshots, transcripts, captures or locator-memory files into this Git repository. Fixture XML in selftests is synthetic, never copied from run folders.
- `tooling/ldatm-authoring-skill/` stays byte-frozen.
- Never approve a Glance, an ask or a review on the human's behalf. Never write or edit an intake for the owner.
- Commit, push or open a PR only when the owner asks. If on `main`, branch first. Never stash or reset.

## Repository state at handoff

- Branch `author-ask-on-screen-spec-plan`, cut from `main` at `a9ebdc7`. One commit holds the spec, its model folder, the plan, the tasks, ADR 0023, this handoff, and the edits to the log, the index, ADR 0022 and both boards. Nothing is pushed.
- Start the new session from this branch (a worktree cut from it sees every file), and build Wave 1 on a branch of its own or on this one, as the owner says.
- `tooling/` is unchanged since `a9ebdc7`, so the tasks' line numbers hold at the start. They drift as you edit; each one also names its function.
- The eval pin is `v11 prose_step hint` (`4276925793e6`, commit `6c4e512`). No new version is cut in Wave 1 (`AS13`, Wave 3's gate).

## Read first, in this order

| # | File | Why |
|---|---|---|
| 1 | [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md) | The board. Its status line, "Hard limits", Wave 1, the Stage-4 baseline, grounding and cross-check, and the criterion→task map. Each row's pass/fail cell starts "Red first:": that is the test to write first. |
| 2 | [`../specs/ldatm-author-ask-on-screen.rules/rules.py`](../specs/ldatm-author-ask-on-screen.rules/rules.py), with `tables.py`, `tests.py`, `explore.py`, `run1.py` | The normative run-time rules. `author_walk.py` mirrors this file: same function names, same table order, same names. Read it whole before `AS20`. |
| 3 | [`../specs/ldatm-author-ask-on-screen.spec.md`](../specs/ldatm-author-ask-on-screen.spec.md) | The law (SPEC-OK 2026-12-10). Wave 1 needs §2, §3, §4.0 (Tables R1–R5, generated), AC-AS1 to AC-AS4, AC-AS6.1, AC-AS6.5, AC-AS6.12, AC-AS8, AC-AS10, AC-AS11, AC-AS12, §8 and §11. |
| 4 | [`ldatm-author-ask-on-screen.plan.md`](ldatm-author-ask-on-screen.plan.md) | PLAN-OK. §1 design choices, §2 modules, §3 data shapes, §4 how `rules.py` and the helper stay one, §6 Wave 1, §12 seams, §14 the owner's answers. |
| 5 | [ADR 0023](../../architecture/adrs/application/mobile-test-automation/0023-resolve-prose-targets-by-trying-first-under-an-executable-rules-model.md) | Accepted. The why. It amends [ADR 0022](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md), whose seal, review gate and pause stand. |
| 6 | [`../specs/ldatm-author-intent-binding.spec.md`](../specs/ldatm-author-intent-binding.spec.md) | Signed, amended by reference. Read the criteria the new spec's §3.1 table names. Never edit it. |
| 7 | [`ldatm-author-intent-binding-implement.handoff.md`](ldatm-author-intent-binding-implement.handoff.md) and [`ldatm-author-agent-implement.handoff.md`](ldatm-author-agent-implement.handoff.md), their "Traps" | Helper output shapes, flag spelling, `python3 -B`, skill projection. |

## Gate state (checked 2026-12-10)

| Item | State | Evidence |
|---|---|---|
| `AS10` TASKS-OK | done | The owner answered "Approve both", with the cross-check's three recommendations. |
| `AS11` ADR 0023 | done | Accepted 2026-12-10. It also approves the locator-memory store (Wave 6). |
| `AS15` board links | done | Both boards link the tasks file. |
| `AS12` arm C policy rows | open | Owner only, before `AS59` and `AS60`. Not Wave 1. |
| Baseline | green | All of these passed on 2026-12-10:<br>- `python3 tooling/skill-sync/skill_sync.py check`: exit 0, 11 families, 0 drifted;<br>- `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`: exit 0, 10 helpers;<br>- `npm --prefix tooling/ldatm-app run typecheck`: exit 0;<br>- `npm --prefix tooling/ldatm-app test`: 121/121;<br>- `python3 -B .claude/skills/okf-curator/scripts/okf_lint.py`: 0 warnings, 0 failures.<br>Re-run them before the first edit. Do not install packages. |
| The model's search | clean | From the rules folder, every test in `tests.py` runs with `python3 -B run1.py <test>`: 26 of 28 have no finding; `own_word_untappable` and `every_candidate_fails` report `unsealable` by design. |

## Order of work

The board's Wave 1 lead gives the lanes. In short:
1. `AS20` first: `author_walk.py`, a leaf module that imports no sibling.
2. Then, side by side:
   - lane `W`, one after the other: `AS21` → `AS22` → `AS23` → `AS24` → `AS25` → `AS26` (the 47 row selftests: R1 22, R2 3, R3 4, R4 11, R5 7), then `AS27`, `conformance.py`;
   - lane `R`: `AS28`;
   - lane `T`, in `author_stamp.py`: `AS29`, then `AS38` → `AS39`;
   - lane `H`, all in `author_observe_act.py`, one at a time: `AS30`, `AS33`, `AS32`, `AS31`, `AS34`, `AS35`, `AS36`, `AS37`, in the order their dependencies allow;
   - the app lanes: `AS40`–`AS43`, each in its own file.
3. `AS44` (prompt and skill) after `AS21`, `AS40` and `AS41`.
4. `AS45` (the synthetic AA60-like run, in Git), then `AS46` (the §11 fixture checker, outside Git, under `~/Documents/LDATm-subjects/measurers/`).
5. `AS47` is the gate.

Each code task is red then green: add the assertion in the row's pass/fail cell, watch it fail, then make it pass. Run the touched helper's `selftest` after every change, and `conformance.py` after every change to `author_walk.py` once it exists.

## Traps

- **`rules.py` is the law for run-time rules.** If `author_walk.py` and `rules.py` disagree, the helper is wrong. If `rules.py` looks wrong, stop: a change to it is a spec amendment the owner signs (`sdd-replan`, then the owner). Never edit `rules.py`, `tables.py`, `tests.py` or `explore.py` in this wave. `conformance.py` is the one new file in the rules folder.
- **The model is abstract.** Screens are ids, rows are ids, and `expect` is per prose step. The plan's §4 "mapping it relies on" says how `conformance.py` writes real-looking lines from abstract screens. If two abstract screens of a test share their rows, it stops with an error rather than compare.
- **The walk's state is a fold over `author-steps.jsonl`** (plan §1). No new state file. Every change is a field on the line that shows it.
- **`stamp` applies Table R1's `finalize` rows `stale_observe` and `arrival_pending`** (`AS38`, the owner's TASKS-OK answer 1). `uncertain_step` stays at `finalize`: `author_stamp.py` must not import the route check.
- **The app holds a copy of the step filter** (`arrivalReason` in `src/plan-schema.ts`). It changes in step with `author_walk.step_acts` (`AS42`).
- **Skills are edited in one place.** Edit `tooling/ldatm-skills-bundle/ldatm-*/SKILL.md`, then run `python3 tooling/skill-sync/skill_sync.py` to project. Never edit the copies under `.claude/skills/` or `.cursor/skills/`.
- **Always use `python3 -B`.** A stray `__pycache__` makes `skill_sync check` fail, and the rules folder must not gain one in Git.
- **Large lines.** An observe line now carries the word table and row-set hash; keep it under the 64 KiB line limit the plan's risks name.
- **Wave 1 changes what this checkout stamps.** Tell the owner before any live Author or replay run happens here while Wave 1 is half-built.

## Gates that stay closed

| Item | Needs |
|---|---|
| Wave 2 (`AS50`–`AS62`) | `AS47` green and the owner's go. Load `cas-guard` before the arm C tasks; `AS59` and `AS60` also wait on `AS12`. |
| Waves 3 to 6 | Each the owner's go after the previous gate. |
| `AS13` eval version | Wave 3's gate and the owner's binding edit. |
| `AS14` AA60 attempt 5 | Wave 3, `AS13`, and the owner asking. One live task at a time. |
| `AS90`–`AS93` measurement | Live runs after Wave 3. |

## What done looks like (this session)

`AS20`–`AS46` each meet their pass/fail cell, and `AS47`'s gate holds:
- `run_selftests.py` exits 0 and names `author_walk.py`;
- `conformance.py` exits 0 over all 28 tests;
- the app's typecheck and tests exit 0;
- the synthetic AA60-like run reaches `awaiting_review` with zero asks (`AS45`);
- `skill_sync.py check` shows 0 drifted;
- `git diff -- tooling/ldatm-authoring-skill` is empty;
- `git status` shows no run artifact, page source, `.env` or `__pycache__`.

Then:
- the board's rows and status line are updated;
- `docs/architecture/log.md` gains a 2–4 line entry;
- `okf_lint` reports 0 warnings and 0 failures;
- the owner is asked about committing and about Wave 2.

## Skills to load (CLAUDE.md rule: load before reading files or running commands)

| Work | Skill |
|---|---|
| Driving the board | `sdd-implement`; `sdd-replan` when a task is blocked or the board is wrong; `sdd-converge` for gaps after the gate |
| Helpers, stamp, route, finalize | `ldatm-lifecycle`, which routes to `ldatm-author` |
| The app's tool shapes, plan schema, runner (`AS40`–`AS43`) | `cas-build`; `cas-eval` for its no-key tests |
| Prompt and skill text (`AS44`) | `cas-build` for the prompt; the `ldatm-author` skill for its own text |
| Any doc under `docs/` | `okf-curator` |

## Do not

- Boot a simulator, call a model or run a live Author or replay run.
- Write, copy or edit an intake for the owner.
- Change signed spec text, the model files, ADR 0022 or ADR 0023, or the approved policy table. A needed change goes to `sdd-replan`, then to the owner.
- Touch `enforce_breaker`'s counting, the seal manifest's file list, the replay template or the replay functions of `replay_runtime.py` (AC-AS11.3).
- Add a third-party dependency or install packages.
- Print a credential value or the key, or put either on argv.
- Commit, push or open a PR unless the owner asks.

## Fresh session start

1. Open this file.
2. Check the repository state above: the session starts from `author-ask-on-screen-spec-plan`.
3. Load `sdd-implement`.
4. Re-run the baseline.
5. Start `AS20`.
