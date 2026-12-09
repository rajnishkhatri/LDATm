# Handoff — implement intent binding for the Author agent (`IB10` onward)

**Date:** 2026-12-09. **Start with `/sdd-implement`** on [`ldatm-author-intent-binding.tasks.md`](ldatm-author-intent-binding.tasks.md).

**Scope:** Wave A, `IB10`–`IB19`: the arrival anchor and the provenance seal. None of it boots a simulator or calls a model. After `IB19` passes, report to the owner and ask before going on to Wave B.
- `IB35` and Wave C keep their own gates (see "Gates that stay closed").
- Wave B's no-key tasks are `IB22`–`IB34`.

**Governance (unchanged):**
- OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**.
- Do not print `.env`, credential values or the API key, and never put a secret on argv. Never load a `.env` file through a shell (`.`, `source`, `set -a`): parse it in Python and print names only.
- Do not write run artifacts, page source, transcripts or captures into this Git repository. Fixture XML in selftests is synthetic, never copied from run folders.
- `tooling/ldatm-authoring-skill/` stays byte-frozen.
- Never approve a Glance, an ask or a review on the human's behalf.
- Commit, push or open a PR only when the owner asks. Never stash, reset or switch branches.

## Repository state at handoff

- Branch `author-wave4c-completion-pair-script-name`, at `674e0a4`. Nothing is pushed. The intent-binding commits are:
  - `61d5a3b`: the docs;
  - `59a411e`: the open items;
  - `674e0a4`: the policy approval.
- `tooling/` is unchanged since `ab90c98`, so the plan's grounding line numbers still hold at the start.
- One uncommitted file isn't this board's: `docs/sdd/plans/ldatm-author-agent.tasks.md`, which holds the AA60 attempt 2 and AA63 records. Leave it alone, and never stage it.
- The ledger folder `~/Documents/LDATm-subjects/ledger/` doesn't exist yet. Selftests use temporary folders, never the real subjects root.

## Read first, in this order

| # | File | Why |
|---|---|---|
| 1 | [`ldatm-author-intent-binding.tasks.md`](ldatm-author-intent-binding.tasks.md) | The board. Its status line, Wave A, the Stage-4 baseline and grounding, and the AC→task map. Each row's pass/fail cell is the red test to write first. |
| 2 | [`../specs/ldatm-author-intent-binding.spec.md`](../specs/ldatm-author-intent-binding.spec.md) | The law (SPEC-OK). Wave A needs §2 (definitions), §3 (amendments by reference), AC-IB0, AC-IB1, AC-IB7, AC-IB8 and §9 (`CQ-IB9`: legacy runs replay as `unsealed`). |
| 3 | [`ldatm-author-intent-binding.plan.md`](ldatm-author-intent-binding.plan.md) | PLAN-OK. Where each function lives, the data shapes (`arrival_query`, `deadline_s`, the seal manifest and ledger line), and the Ask-first seams table. |
| 4 | [ADR 0022](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) | Accepted. The why, and the decision record for the three ⚠️ seams in Wave A. |
| 5 | `ldatm-author` and `ldatm-replay` skills (`tooling/ldatm-skills-bundle/`) | Today's Author and replay contracts. |
| 6 | [`ldatm-author-agent-implement.handoff.md`](ldatm-author-agent-implement.handoff.md), "Traps already found" | Helper output shapes, flag spelling and terminal reasons, from the Author board's first session. |
| 7 | [`ldatm-author-intent-binding.permission-policy.md`](ldatm-author-intent-binding.permission-policy.md) | Wave B only. Arm C's ask-tool policy, approved 2026-12-09. A change to any row needs the owner's approval again. |

## Gate state (checked 2026-12-09)

| Item | State | Evidence |
|---|---|---|
| `IB00`–`IB03` | done | SPEC-OK, PLAN-OK and TASKS-OK; ADR 0022 Accepted; five predecessor status lines point at the spec. |
| `IB20`, `IB21` | done | The mirror holds `docs/reference/claude-agent-sdk/claude-code-hooks.md` (retrieved 2026-12-09). The owner approved the policy table: "Approve the table". |
| ⚠️ seams in `IB11` (stamped template), `IB12` (replay evidence), `IB15` (verdict) | cleared | Covered by SPEC-OK, PLAN-OK and ADR 0022. The board's "Ask-first leakage" row records this. Stay inside what the tasks say; anything wider goes to `sdd-replan`. |
| Baseline | green | These checks pass:<br>- `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`: exit 0;<br>- `python3 tooling/skill-sync/skill_sync.py check`: exit 0, 11 families, 0 drifted;<br>- `npm --prefix tooling/ldatm-app run typecheck`: exit 0;<br>- `npm --prefix tooling/ldatm-app test`: 75/75;<br>- `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py`: 0 warnings, 0 failures.<br>Re-run them before the first edit. |
| Eval version pin | `v6 after-tap pair` (`6bd0cce38fcc`, commit `ab90c98`) | `~/Documents/LDATm-subjects/eval/prompt-versions.md`. `IB19` needs a new entry for Wave A's commit (see traps). |

## Order of work

1. `IB10` (`author_stamp.py`) and `IB17` (the app's plan schema and prompt) can start at once.
2. Do `IB12` and `IB13` **one after the other**. The board says `IB10`–`IB13` "touch different files", but `IB12` and `IB13` both edit `_ldatm/replay_runtime.py`.
3. `IB11` follows `IB10`, `IB12` and `IB13`.
4. `IB14` follows `IB10` and `IB13`.
5. `IB15` follows `IB13`.
6. `IB16` follows `IB10`–`IB12`.
7. `IB18` follows `IB10` and `IB11`.
8. `IB19` is the gate.

Each code task is red then green: add the assertion in the row's pass/fail cell, watch it fail, then make it pass. Run the touched helper's `selftest` after every change.

## Traps

- **Skills are edited in one place.** Edit `tooling/ldatm-skills-bundle/ldatm-*/SKILL.md`, then run `python3 tooling/skill-sync/skill_sync.py` to project. Never edit the copies under `.claude/skills/` or `.cursor/skills/`.
- **Always use `python3 -B`.** A stray `__pycache__/*.pyc` made `skill_sync check` exit 2 on 2026-12-09, and `IB19` checks that none appears in `git status`.
- **`--ledger` becomes required for sealed scripts (`IB11`)**, and replay verifies the seal before the first gesture. Scripts stamped before Wave A have no seal: they replay as `unsealed` (`CQ-IB9`) and are never refused for it. Keep both paths in the selftests.
- **The manifest never reads the credentials file** (AC-IB7.3). The seal is a record, not a signature: no verdict, skill or form text may claim signing or tamper-proofing (AC-IB7.6).
- **`IB19`'s eval pin needs a commit, and the commit needs the owner.** When Wave A is green:
  1. Ask the owner whether to commit.
  2. After the commit, run `.claude/skills/eval-lifecycle/scripts/eval_ledger.py version id --commit <sha>` with `~/Documents/LDATm-subjects` as the working directory (the eval binding lives there).
  3. Let the owner choose the label in the approval dialog. Don't pick it for them.
- **AA60 attempt 3 is not this session's.** The Author board says attempt 3 waits on the spike, which may change the completion rule it would test, and this spec does change it (AC-OA6.1's in-progress half becomes optional, and an arrival anchor becomes required). Whether attempt 3 runs before or after Wave A is the owner's call. The recommendation is after Wave A, so it tests the new rule. Don't run it.
- **Wave A changes what this checkout stamps and replays.** Tell the owner before any live Author or replay run happens here while Wave A is half-built.

## Gates that stay closed

| Item | Needs |
|---|---|
| Wave B (`IB22`–`IB34`) | `IB19` green and the owner's go. Then load `cas-guard` before `IB30`, `IB31` and `IB34`. The policy file is the approved table: build to it, and don't change it. |
| `IB35` (live defer and resume) | The owner's approval and a cost cap. It also settles which TypeScript `query()` shape resumes with no prompt. |
| Wave C (`IB50`–`IB59`) | `IB50`'s data gate: a recorded interstitial (`IB82`) and the owner's go. |
| `IB80` | `IB19`. Offline and read-only, recorded under `~/Documents/LDATm-subjects/measurers/`, outside Git. |
| `IB82` | The owner. It needs a device. |

## What done looks like (this session)

`IB10`–`IB18` each meet their pass/fail cell, and `IB19`'s gate holds:
- `run_selftests.py` exits 0;
- `skill_sync.py check` shows `ldatm` and `ldatm-authoring` OK;
- the app's typecheck and tests exit 0;
- `git diff -- tooling/ldatm-authoring-skill` is empty;
- `git status` shows no run artifact, page source, `.env` or `__pycache__`;
- the eval pin names the new version, once the owner has committed.

Then:
- the board's rows and status line are updated;
- `docs/architecture/log.md` gains a 2–4 line entry;
- `okf_lint` reports 0 warnings and 0 failures;
- the owner is asked about committing and about Wave B.

## Skills to load (CLAUDE.md rule: load before reading files or running commands)

| Work | Skill |
|---|---|
| Driving the board | `sdd-implement`; `sdd-replan` when a task is blocked or the board is wrong; `sdd-converge` for gaps after the gate |
| Helpers, template, replay, report | `ldatm-lifecycle`, which routes to `ldatm-author`, `ldatm-replay` and `ldatm-report` |
| The app's plan schema and prompt (`IB17`) | `cas-build`; `cas-eval` for its no-key tests |
| Arm C's tool, hook and resume (Wave B) | `cas-guard` |
| Any doc under `docs/` | `okf-curator` |

## Do not

- Boot a simulator, call a model or run a live Author or replay run.
- Write, copy or edit an intake for the owner.
- Change signed spec text, ADR 0022's decision or the approved policy table. A needed change goes to `sdd-replan`, then to the owner.
- Widen a ⚠️ seam beyond its task row.
- Print a credential value or the key, or put either on argv.
- Commit, push or open a PR unless the owner asks.

## Fresh session start

1. Open this file.
2. Load `sdd-implement`.
3. Re-run the baseline.
4. Start `IB10` and `IB17`.
