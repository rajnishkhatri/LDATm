# Handoff — implement `ldatm-author-agent` (arm C, headless Author loop)

**Date:** 2026-12-08. **Start the next session with `/sdd-implement`** on [`ldatm-author-agent.tasks.md`](ldatm-author-agent.tasks.md). Work the board in its order, red then green, and run each task's pass/fail cell before moving on. A blocked task goes to `sdd-replan`; never route around the board.

Governance: OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. Do not print `.env`, credential values or the API key, and never put a secret on argv. Do not write run artifacts, page source, transcripts, `agent-session.json` or captures into this Git repository. `tooling/ldatm-authoring-skill/` stays byte-frozen. Never approve a Glance on the human's behalf.

`HEAD` on `main` at handoff: `00db985`. Nothing from the spec, plan or tasks session is committed (see "Working tree" below). Commit only when the owner asks.

## Read first, in this order

| # | File | Why |
|---|---|---|
| 1 | [`ldatm-author-agent.tasks.md`](ldatm-author-agent.tasks.md) (**TASKS-OK 2026-12-08**) | The board. Each task has its files, dependencies, ACs and a pass/fail cell. The Stage-4 grounding table lists the code facts the tasks rest on. |
| 2 | [`ldatm-author-agent.plan.md`](ldatm-author-agent.plan.md) (**PLAN-OK 2026-12-08**) | §1 design choices, §2 units, §3 field-to-flag table, §4 endings and exit codes, §7 the no-key test per AC, §13 the validator phase. |
| 3 | [`../specs/ldatm-author-agent.spec.md`](../specs/ldatm-author-agent.spec.md) (**SPEC-OK 2026-12-07**, three amendments 2026-12-08) | The law: AC-AA0..AC-AA11, DR-AA1..DR-AA3, and `CQ-AA1`..`CQ-AA13` with the owner's answers. |
| 4 | [ADR 0021](../../architecture/adrs/application/mobile-test-automation/0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md) (**Proposed**) | The new app, its dependencies, and the ADR 0001 scope exception. Nothing under `tooling/ldatm-app/` is built until it is Accepted. |
| 5 | [`../specs/ldatm-author-agent.brief.md`](../specs/ldatm-author-agent.brief.md) | Seed tasks 1–10 for Wave 5. |
| 6 | [`ldatm-tc142-failed-tests.handoff.md`](ldatm-tc142-failed-tests.handoff.md) | The failure record behind the Wave 4b gates. |

## Gate state

| Gate | State |
|---|---|
| Spec, plan, tasks | SPEC-OK, PLAN-OK, TASKS-OK. Stage-4 analyze is recorded in the tasks file. |
| ADR 0021 | **Proposed.** AA03 is the owner's acceptance, including the ADR 0001 scope exception and its dated back-link note in ADR 0001. |
| SDK docs mirror | **Missing.** `.cas/binding.toml` has `sdk_docs_mirror = "<none>"`. No SDK option name, default or version gate may be written from memory. AA02 builds the mirror. |
| Baseline | `run_selftests.py` exits `0`. `skill_sync.py check` exits **`2`** on two missing `okf-curator/scripts/__pycache__/*.pyc` files. AA01 clears it, so implementation starts at AA01. |

## Who unblocks what

| Tasks | Waits on | Who |
|---|---|---|
| AA01 | nothing | agent. Re-check that `.cursor/skills/okf-curator/scripts/__pycache__/` is untracked and gitignored before deleting that one folder. TASKS-OK approved this task; delete nothing else. |
| AA10, then AA11 | AA01 | agent. Serial: both touch the helper or the skill. No ADR needed. |
| AA02 | nothing | agent proposes the mirror; **owner confirms** the `sdk_docs_mirror` value |
| AA03 | — | **owner** accepts ADR 0021 |
| AA04 | — | **owner** confirms the API key and the account it bills (Wave 4b and Wave 5 only) |
| AA20–AA28 (Wave 2) | AA03 | agent. May run beside Wave 1; different files. |
| AA40–AA44 (Wave 3) | AA02, AA03 | agent, with **owner** approval of the AA43 permission table and the AA44 binding values |
| AA90 | AA11, AA28, AA43, AA44 | agent. The repo gate; no device. |
| AA85, AA86 | AA90 | agent. AA86 writes only in `~/Documents/LDATm-subjects/measurers/`. |
| AA91–AA98, AA99 | AA85, AA86, AA04 | **owner asks** for each run. The owner makes each fixture run folder and byte-copies its `intake.json`. Each run can bill up to $24. |
| AA60–AA62, AA70 (Wave 5) | AA90, AA04 | **owner asks.** Boots the one simulator; one run at a time. |

**A first session can do:** AA01 → AA10 → AA11. Then AA02's proposal, and stop for the owner's AA02 and AA03 answers. If ADR 0021 is already Accepted, Wave 2 (AA20–AA28) can follow.

## Skills to load (CLAUDE.md rule: load before reading files or running commands)

| Work | Skill |
|---|---|
| Driving the board | `sdd-implement` (`sdd-replan` when blocked, `sdd-converge` for gaps) |
| AA02 mirror | `cas-lifecycle`, its `FIRST_RUN.md` "Mirror refresh procedure" |
| AA40–AA42, AA85 harness code | `cas-build` |
| AA43 permissions | `cas-guard` |
| Every no-key test of tools, options or result handling; Wave 5 pass rates and costs | `cas-eval` |
| Reading transcripts or failure lists afterward | `eval-lifecycle`, not `cas-eval` |

## Traps already found (re-check by `grep`, not by line number)

The line numbers in the tasks' grounding table are from the working tree, which includes the uncommitted helper change below. Re-locate each fact by searching before you edit.

1. On success, `observe` and `act` print nothing. The candidate table and the commit bit exist only in the `author-steps.jsonl` line the call appended. The handlers return that line, and a line over 64 KiB is an error result, never cut (`CQ-AA7`, AA27).
2. Helper flags are kebab-case (`--step-index`, `--candidate-id`, `--text-env`, …). Map them through plan §3's fixed table, never by field name. `--completion-claim` and `--write-claim` are on/off flags.
3. `.ldatm/binding.toml` starts with a `[binding]` header. `python_cmd` is `python3 -B`, and `appium_python` is the venv Python plus `-B`. Both are argv prefixes: split on spaces, and refuse `|`, `;`, `$` or a quote. Resolve `helpers_dir` against the repository root.
4. The three terminal reasons have three shapes: `resolve_studio:` is exit 4 on stdout, `no_progress:` is exit 3 in `author-meta.failure_reason`, and `login_profile_miss:` is stamp's exit 2 with a JSON `reason`.
5. The `act` CLI always opens a live Appium session from `intake.json` (`prepare_session`). Never spawn it in a fixture run (AA85).
6. `stamp` refuses a plan with no committed act, and `finalize` exits 2 without a stamped IR. A run that stops on its own ends as `no_progress: loop ended without finalize` (plan §4).
7. `intake.json` carries `credentials.keys_present` (not `env_keys`), no `subject_fit` and no `test_id`. `stop_loss_usd` may be 0 by schema, and the gate refuses 0 (AA22).
8. The current helper commits a tap whose node departs as `settle_outcome: "departed"`. The batch of record ran on `a810980`, which never did. That is why Wave 4b grades named rows, not any act.
9. Node is `v22.14.0` and npm `10.9.2`. `engines.node` is `>=22.14 <23`.
10. Every SDK option name stays unverified until the AA02 mirror exists, with a `mirror:<page>.md#<slug>` citation in a code comment.

## Working tree at handoff (uncommitted)

| What | State | Note |
|---|---|---|
| This feature's docs | untracked: the spec, brief, plan, tasks, this handoff, ADR 0021, and the port brainstorm under `docs/research/`; modified: `docs/architecture/index.md` and `log.md` (ADR 0021 entries) | Commit when the owner asks. |
| `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py` | **modified, 204+ / 21− against `HEAD`**, in `_selector_refusal`, `run_act`, `AppiumTransport` and the selftests: the D0 typing transport, selftest-verified, not yet verified live | **Ask the owner before AA10** whether to commit it first. AA10 edits this file, and AA90's diff check (`git diff --stat -- tooling/ldatm-skills-bundle/_ldatm`) would otherwise mix it with `--text`. |
| `.cas/`, `.claude/skills/cas-*`, `.cursor/skills/cas-*`, `tooling/cas-skills-bundle/`, `docs/agent-sdk/` | untracked, from the `cas-*` skills install | AA02 and AA44 edit `.cas/binding.toml`, which is not committed yet. |
| `AGENTS.md`, `CLAUDE.md`, `docs/CONVENTIONS.md`, `docs/skills/*`, `tooling/skill-sync/manifest.toml`, others | modified by other sessions | Unrelated unless the owner folds them in. Do not revert. |

## Commands

```bash
python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py
```

```bash
python3 tooling/skill-sync/skill_sync.py check
```

```bash
python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py
```

After AA20 exists:

```bash
npm --prefix tooling/ldatm-app run typecheck
```

```bash
npm --prefix tooling/ldatm-app test
```

## Do not

- Commit, push or open a PR unless the owner asks.
- Change a helper beyond `act --text` (AC-AA0.2). Touch no other `_ldatm` script.
- Hand-edit `.cursor/skills/ldatm-author/` or `.claude/skills/ldatm-author/`. Use `skill_sync.py fix`.
- Run Wave 4b gates or Wave 5 tasks unasked. Both bill the API, and Wave 5 boots the simulator.
- Write the fixture run folders' `intake.json` for the owner, or edit an approved intake.
- Mount `tooling/sdd-roles/kernel/corpus/catalog-projections/claude-code/hooks/hooks.json` into `.claude/settings.json`.
- Delete another session's files beyond AA01's one `__pycache__` folder.

## Fresh session start

Open `docs/sdd/plans/ldatm-author-agent-implement.handoff.md`, then run `/sdd-implement` on `docs/sdd/plans/ldatm-author-agent.tasks.md`. Ask the owner the `author_observe_act.py` commit question first. Then do AA01, AA10 and AA11, each to its pass/fail cell, and report what waits on AA02, AA03 and AA04.
