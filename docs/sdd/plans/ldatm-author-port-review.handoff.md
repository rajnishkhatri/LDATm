# Handoff — review the Author app foundation (`AP10`–`AP98`)

**Date:** 2026-12-19. **Start with `/code-review`** in a fresh session. This is SDD Stage 7: the reviewer finds defects and fixes nothing. What holds up after checking goes to `/sdd-replan` as an appended fix round on [`ldatm-author-port.tasks.md`](ldatm-author-port.tasks.md), then `/sdd-implement`. Load `cas-lifecycle` before any Agent SDK question, as the CLAUDE.md rule says. It routes to `cas-build` for the harness and `cas-guard` for the gate, the scripted loop's refusals and the checker's spawn.

**Why this exists:** the foundation went into `main` through [rajnishkhatri/LDATm#15](https://github.com/rajnishkhatri/LDATm/pull/15) on 2026-12-19, and none of it has had a Stage 7 review. Each wave's gate was run by the session that built it. A gate shows that the tests pass, not that they assert the right thing. The owner merged it and asked for this handoff.

**State of `main`:** `3b83941`, the merge of pull request 15. No eval version is cut for the foundation: `AP06` was answered "Not yet". The account's usage limit was raised (`AP07`). No task used a device, a simulator, Appium, the launcher or a model.

## What to review

| Piece | Tasks | Commit | Range to diff | Size |
|---|---|---|---|---|
| **The foundation, waves 1 to 7** | `AP10`–`AP91` | `1ebe9a4` | `1ebe9a4^..1ebe9a4` | 55 files, +6903 −80 |
| Wave 8, docs only | `AP95`–`AP98` | `0811449` | `0811449^..0811449` | 5 files, +107 −18 |
| The spec, plan, policy, risk report and ADRs 0027 to 0029 | `AP01`–`AP05` | `e323d38` | read, don't diff | 13 files, docs only |

- Review the first piece as code. Read wave 8 only to check that the README's exit-code table and its `--loop` section match the code.
- Pass `/code-review` the range. Pull request 15 also holds four earlier commits (`a344802`, `a9c19b6`, `f593a94`, `d8fdd80`), so the PR number would widen the review.
- **Out of scope unless the owner adds them:** `d8fdd80`, which adds the intake agent of ADR 0026, the viewer and three helper fixes (38 files, +3023 −142), and `f593a94`, which logs the API's error text (8 files, +102 −7). The log records no Stage 7 review of either. Ask the owner whether they should be a second review.

Files in the foundation commit, by area (docs left out):

| Area | Files | What |
|---|---|---|
| `tooling/ldatm-app/src/wire/` (new) | `events.ts` 177, `reasons.ts` 150, `limits.ts` 37 | Row types and `validateRow`; the reason codes, classes, prefix map and `exitCodeFor`; every number a check uses (AC-AP9.3) |
| `tooling/ldatm-app/src/ports/` (new) | `author-loop.ts`, `tool-dispatcher.ts`, `trace-sink.ts`, `stage.ts` | Draft interfaces of spec §7 and §8.2 |
| `tooling/ldatm-app/src/stages/` (new) | `author.ts` 167, `contract.ts` 103, `dispatcher.ts` 92, `drive.ts` 465 | The stage function, the checker's spawn, the traced dispatcher, the driver over the port |
| `tooling/ldatm-app/src/adapters/` (new) | `claude-sdk/legacy-run.ts` 86, `events-file/writer.ts` 120, `scripted/loop.ts` 181 | The Claude loop's run, the one events writer, the scripted loop |
| `tooling/ldatm-app/src/` (changed) | `cli.ts` +165, `runner.ts` +124, `gate.ts`, `meta.ts`, `api-error.ts`, `intake-agent.ts`, `tools.ts` (one line) | The composition root, `main(argv, ports)`, `--loop` and `--script`, the clean stop, the failure record, the gate's list read from the table |
| `tooling/ldatm-app/test/` | 14 test files changed or new, plus `support/` and `fixtures/` | One test for each `FF-` id; the stage-author and e2e stories; the golden file |
| `tooling/ldatm-skills-bundle/_ldatm/` | `stage_contract.py` 593, `stage_tally.py` 527, `schemas/stage-contract.json` 562, `schemas/author-meta.schema.json` 199, `schema_check.py` +64, `run_selftests.py` +2 | The contract checker and its table, the read-only tally, the `author-meta` kind |
| Owner's files, changed on the owner's yes | `.github/workflows/ldatm-selftests.yml`, `.sdd/binding.toml` | CI runs the app's tests with no secret; `test_gate` runs both tiers with no key |

**Governance:**
- Do not print `.env`, credential values or the API key, and never put a secret on argv. Never load a `.env` through a shell (`.`, `source`, `set -a`): parse it in Python and print names only.
- No run artifacts in Git. Fixtures and the golden file are written by hand. `stage_tally.py` may be run read-only on the real runs root, with its counts printed to the screen and not saved.
- The review changes no file. Always use `python3 -B`. Install no packages. Never stash or reset. Commit, push or open a pull request only when the owner asks.
- Do not boot a simulator, start Appium or the launcher, call a model, or make a live run.
- Every finding that proposes a new check gets a trade-off: benefit, cost and a verdict.
- The spec's text is signed. A finding that needs it changed is the owner's, through `sdd-replan`: say so in the finding.

## Read first

| # | File | Why |
|---|---|---|
| 1 | [`ldatm-author-port.tasks.md`](ldatm-author-port.tasks.md) | The board. Each row's "Done" note records the red result, the bad example, the readings, and any changed existing test. Read "Hard limits", and the Stage-4 record's `AP96` table of the 26 ids against their test titles |
| 2 | [`../specs/ldatm-author-port.spec.md`](../specs/ldatm-author-port.spec.md) | The law: AC-AP1 to AC-AP9, `DR-AP1` (the classifier), `DR-AP2` (exit codes), `DR-AP3` (reason codes), `DR-AP4` (entry and exit rules), `DR-AP5` (redaction), `DR-AP6` (the furthest stage) |
| 3 | [`ldatm-author-port.plan.md`](ldatm-author-port.plan.md) | §2 the files, §3 the table, the checker's answer, the script and where the token is kept, §6 the governance table |
| 4 | ADRs [0027](../../architecture/adrs/application/mobile-test-automation/0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md), [0028](../../architecture/adrs/application/mobile-test-automation/0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md) and [0029](../../architecture/adrs/application/mobile-test-automation/0029-check-each-stage-in-and-out-from-one-contract-table.md) | The numbered rules each finding can cite, and the Compliance tables |
| 5 | [`ldatm-author-port.permission-policy.md`](ldatm-author-port.permission-policy.md) | What the scripted loop may do, as the owner approved it on 2026-12-19 |
| 6 | [`../../architecture/risk/mobile-test-automation/ldatm-author-port-risk-report.md`](../../architecture/risk/mobile-test-automation/ldatm-author-port-risk-report.md) | R1 to R7 and what the owner accepted. R3, two drivers, is accepted until track A |

## Where to look hardest

These are places where a defect would cost the most or where the tests are thinnest. None of them is a confirmed defect.

1. **Two drivers.** `src/stages/drive.ts` is 465 lines, against the plan's estimate of 100. It repeats what `runner.ts` does for a pause, a resume and a read segment, and the owner declined a shared test (R3). Compare the helper calls, their flags and order, `deferred-tool-use.json`, `agent-session.json` and the caps carried over a resume against the runner's. Find where the two can drift with no test seeing it.
2. **The readings the builders made**, which are still the owner's to confirm. Check that each is coded as written and that none hides a defect:
   - `AP62`: a pause on an ask can come before any `author-meta.json`, so the four meta rules don't apply to such a pause.
   - `AP67`: when the entry check refuses a run, `stage_ended`'s `exit` list names the entry rules.
   - `AP84`: the four readings on the driver's ask, `--tool-name ask`, the rows and session file it writes, and when a read segment counts as sent.
   - `AP86`: the label comes from `ctx.agent`, with `ldatm-app` as the default.
   - `AP87`: what counts as a file the table lists.
   - `AP90`: the Node version on the card is set aside in the golden comparison.
3. **Errors that are swallowed on purpose.** The events writer drops a failed write and counts it (FF-27.4). Check that nothing else on the stage's path catches an error to keep a test green (A2 of the runbook). Check also that an error from `admit`, the card or the checker can't leave a start row with no end row.
4. **The checker's spawn and its answer.** `src/stages/contract.ts`: no shell, the argv, the time limit `CHECK_TIMEOUT_MS`, and when an answer counts as unavailable (exit 2 on entry, 4 on exit). Check what happens to a partial stdout, a large stdout, an answer for the wrong side, and a checker killed by the timeout while it still holds files open. `stage_contract.py` must read only: check every path it opens.
5. **The scripted loop's refusals** (`cli.ts`, `scripted`, `readScript`). The script's real path must be under the subjects root: check symlinks, a path that changes between the check and the read, `..`, and a root that is itself a symlink. Check that `--resume` is refused by both `parseAuthorArgs` and `scripted`, and that no process is spawned before each refusal.
6. **Redaction (`DR-AP5`).** `redactInput` in `src/stages/dispatcher.ts` applies only to `act`. Check that every other tool's input, a refused call's row, the card and the `stage_ended` reason can't carry typed text or a credential value. The helper trace has a known gap with a separate `--text <value>` pair (below); check whether the events file has the same gap.
7. **The classifier (`DR-AP1`, R6).** `classifyApiError` matches text that the SDK doesn't document. Check the boundaries: case, surrounding text, the `verification_required` code, and an error that has both a code and text.
8. **The exit codes.** `exitCodeFor` against `DR-AP2`. `device_lost` and `start_record_unavailable` are classed infrastructure but exit 3, which follows `DR-AP2` as written. Check that the README, the runner's own `process.exit` paths and `main` agree, including the usage errors that exit 2 before the stage starts.
9. **The import rules read source with the TypeScript compiler** (`test/import-rules.test.ts`). Check the forms they might miss: `require`, `import x = require(...)`, `export * from`, a template-literal `import()`, and a JSON import. Check that the FF-27.1 search for files that open `run-events.jsonl` can't be dodged by building the file name.
10. **The contract table against the helpers.** `schemas/stage-contract.json` lists the author's files and rules, and the gate now reads its file list from the table. Check every file the helpers and the app write against that list. A missing file would make a real run fail `author.exit.*`, or be refused by the gate.
11. **`author-meta.schema.json`** refuses unknown keys. It was checked against the 291 real meta files, read only, with no warning. Check it against every writer: `meta.ts`, `author_stamp.py` and `author_observe_act.py`'s `_write_failed`.
12. **Existing tests that changed.** Three were changed on purpose, and each row names it: `AP21` (the 2026-12-15 event now expects exit 4), `AP70` ("an existing no_progress reason is unchanged") and `AP86` (the stamp test's `--agent` check moved). Check that none was weakened.
13. **`stage_tally.py` on real folders.** It is read-only by its selftest's hash check. Check symlinked run folders, a huge `run-events.jsonl`, and unreadable files.

## Already known — do not report these again

Report one of these again only if the review shows it is worse than written.

- **The three non-blocking findings from `AP96`** (the task list's Stage-4 record):
  - `test/wire.test.ts`'s title "FF-27.M1: …" names no ADR.
  - One failure message in `stage_tally.py`'s selftest names no ADR.
  - The viewer's tests have a `skipUnless(node)` outside the gate.
- **Follow-ups in the task list:**
  - The helper trace leaves out a typed value only in the `--text=` form (`helper-trace.ts`).
  - The architecture index's summary line stops at ADR 0023.
  - The simulator's ports answer on the network address.
- **The policy's "What has and hasn't been verified" block** still says no code exists. Updating it is the owner's call.
- **Accepted by the owner:**
  - Two drivers until track A (R3).
  - The evals' version id doesn't cover `runner.ts`, `options.ts` or the new folders (R1). That is routed to the eval thread.
- **By design:**
  - A blocked exit check makes the outcome `failed` while `author-meta.json` may still say `authored` (R5). The events file and the exit code carry the outcome.
  - `failure_code` keeps a reason another writer stored first (R7).

## Baseline on `main` (`3b83941`)

Run these first. If one fails, stop and say so before reviewing.

| Check | Command (repository root unless noted) | Last result |
|---|---|---|
| The gate | `test_gate` from `.sdd/binding.toml` | Exit 0: sixteen helpers PASS, 287 of 287 app tests with no key, 0 skipped, on `0811449`, 2026-12-19 |
| CI | The `selftest` job of `.github/workflows/ldatm-selftests.yml` | Passed twice on pull request 15 |
| Typecheck | `npm --prefix tooling/ldatm-app run typecheck` | Exit 0 at the wave 7 gate |
| SDK anti-patterns | `node .claude/skills/cas-build/scripts/cas_ap_check.mjs` on the app | 0 findings, one info line, at the wave 7 gate |
| Guard checker | `node .claude/skills/cas-guard/scripts/cas_guard_check.mjs` on the app | 0 errors, 0 warnings, at the wave 7 gate |
| Skill projection | `python3 -B tooling/skill-sync/skill_sync.py check` | 12 families, 0 drifted |
| Docs lint | `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` | 2 bundles, 0 warnings, 0 failures |

- Each checker's own `SKILL.md` gives its arguments. Read it before you run the checker.
- A fresh worktree has no `node_modules`. Install nothing: link the main checkout's folder for the run, and remove the link and `dist/` afterwards.

## Not verified

- **Nothing ran on a device or a model.** The Claude path is proven only on faked model calls. The scripted loop has never run from the command line on a real fixture run.
- **The two drivers have never been compared on one run** (item 1).
- **The policy's approval covers the scripted loop as designed.** No one has checked the built code against it from outside the building sessions.
- **Line numbers in the task rows** were written while each wave was built, so they may have moved. Go by function names.

## Done looks like

- One list of findings, most severe first. Each finding names the file and function, the inputs that go wrong and what comes out, and the `AC-AP` id, `DR-AP` rule, ADR rule or task row it breaks.
- Each finding says whether it was confirmed (by a command run, with its output, or by a failing assertion written in a scratch folder outside the repository) or only read.
- Each finding says whether a fix needs the signed spec or an ADR to change.
- Each proposed new check carries its trade-off.
- A short list of what was read and found sound, so the next reader knows what was covered.
- No file in the repository has changed, and nothing is committed. The owner decides what becomes the fix round, through `/sdd-replan`.
