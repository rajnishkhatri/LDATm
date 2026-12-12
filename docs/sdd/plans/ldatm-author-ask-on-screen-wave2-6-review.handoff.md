# Handoff — review Waves 2 to 6 of the ask-on-screen change

**Date:** 2026-12-11. **Start with `/code-review`** in a fresh session, one pull request at a time, in the order of the table below. This is SDD Stage 7. The reviewer finds defects and fixes nothing. What holds after checking goes to `/sdd-replan` as review fix round 3 (`F22` onward) on [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md), then `/sdd-implement`.

**Why this exists:** Waves 2 to 6 and review fix round 2 were merged into `main` on 2026-12-11, and none of them has had a Stage 7 review. Wave 1 had two (fix rounds `F1`–`F7` and `F8`–`F21`). The second of those read Wave 2's code only where its twelve items touched it. Each wave's gate was run by the session that built it; a gate shows the tests pass, not that the tests assert the right thing.

**State of `main`:** `abbb96e`, the merge of Wave 6. All six implementation waves are on it. No eval version was cut (`AS13`), and no wave used a device, a simulator, a model, a live Author or replay run, or a served form.

## What to review

| Piece | Tasks | Pull request | Merge on `main` | Commit | Range to diff | Size |
|---|---|---|---|---|---|---|
| Wave 2 | `AS50`–`AS62` | 6 | `af475b2` | `3b05036` | `3b05036^..3b05036` | 19 files, +3541 −121 |
| Fix round 2 | `F8`–`F21` | 7 | `15cee0b` | `0941562` | `af475b2..15cee0b` | 19 files, +1468 −227 |
| Wave 3 | `AS65`–`AS70` | 8 | `9dabab7` | `0738e07` | `15cee0b..9dabab7` | 7 files, +787 −42 |
| Wave 4 | `AS72`–`AS76` | 9 | `5a9dee3` | `81f70a9` | `9dabab7..5a9dee3` | 6 files, +1314 −2 |
| Wave 5 | `AS78`–`AS82` | 10 | `918c5f2` | `f7e7eab` | `5a9dee3..918c5f2` | 6 files, +389 −9 |
| Wave 6 | `AS84`–`AS88` | 11 | `abbb96e` | `742d593` | `918c5f2..abbb96e` | 7 files, +1484 −41 |

- Each pull request also holds one small commit that names the wave's commit on the board and the log. It changes no code.
- Wave 2's pull request merged `main` into its branch first, so it also shows an unrelated board change from pull request 5. Diff the single commit `3b05036` instead.
- Pass `/code-review` the pull request number. If it cannot diff a merged pull request, give it the range.
- Fix round 2 was itself the fix for a review. Review it as code, not as a list of closed items: a fix can be wrong.

Files by piece (docs and the two projected skill copies left out):

| File | W2 | Fix 2 | W3 | W4 | W5 | W6 |
|---|---|---|---|---|---|---|
| `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py` (11470 lines on `main`) | +1597 | +458 | +530 | +287 | +162 | +677 |
| `tooling/ldatm-skills-bundle/_ldatm/author_forms.py` (1924) | +925 | | +127 | | +41 | +137 |
| `tooling/ldatm-skills-bundle/_ldatm/author_walk.py` (3285) | +334 | +210 | +43 | | | |
| `tooling/ldatm-skills-bundle/_ldatm/author_stamp.py` (4868) | | +210 | +48 | +103 | +120 | |
| `tooling/ldatm-skills-bundle/_ldatm/author_views.py` (917, new in W4) | | | | +887 | +30 | |
| `tooling/ldatm-skills-bundle/_ldatm/author_memory.py` (547, new in W6) | | | | | | +547 |
| `docs/sdd/specs/ldatm-author-ask-on-screen.rules/conformance.py` (1143) | +4 | +107 | +4 | | | +75 |
| `tooling/ldatm-app/src/` (`tools.ts`, `tools-sdk.ts`, `runner.ts`, `guard-probe.ts`, `plan-schema.ts`) | +190 | +35 | | | | |
| `tooling/ldatm-app/test/` | +316 | +134 | | | | |
| `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`, `tooling/ldatm-app/prompts/author-system.md` | +40 | +17 | | | | |
| `.github/workflows/ldatm-selftests.yml` | | +4 | | | | |

Most of every helper diff is selftest code in the same file. Read the product hunks first, then check that the selftest beside them asserts what the board's pass/fail cell says.

**Governance (unchanged):**
- OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no bank or APP-1 data. Every OSS number is indicative, never ADR 0018 gate-2 evidence.
- Do not print `.env`, credential values or the API key, and never put a secret on argv. Never load a `.env` through a shell (`.`, `source`, `set -a`): parse it in Python and print names only. Never open a file under a "secrets" folder.
- No run artifacts, page source, screenshots or locator-memory files in Git. Selftest fixtures are synthetic.
- `tooling/ldatm-authoring-skill/` stays byte-frozen. Skills are edited only in `tooling/ldatm-skills-bundle/` and projected with `skill_sync.py`.
- `rules.py`, `tables.py`, `tests.py` and `explore.py` are signed. A finding that needs the model or the spec to change is the owner's, through `sdd-replan`; say so in the finding.
- The review changes no file. Always `python3 -B`. Install no packages. Never stash or reset. Commit, push or open a pull request only when the owner asks.
- Do not boot a simulator, call a model, run a live Author or replay run, or serve a real form and answer it.

## Read first

| # | File | Why |
|---|---|---|
| 1 | [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md) | The board. Each wave's section holds its rows with pass/fail cells, then a "green" note with the gate, the red results, "What differs from the rows as written" and "Findings for the owner". Read "Hard limits" too. |
| 2 | [`../specs/ldatm-author-ask-on-screen.spec.md`](../specs/ldatm-author-ask-on-screen.spec.md) | The law. Each board row cites its `AC-AS` ids. |
| 3 | [`../specs/ldatm-author-ask-on-screen.rules/rules.py`](../specs/ldatm-author-ask-on-screen.rules/rules.py) | The normative model of the run-time rules. `author_walk.py` mirrors its Tables R1 to R5. |
| 4 | [`../specs/ldatm-author-ask-on-screen.rules/conformance.py`](../specs/ldatm-author-ask-on-screen.rules/conformance.py) | Compares the helper with the model, by state and by the helper's own lines. Changed in four of the six pieces. |
| 5 | [`ldatm-author-ask-on-screen-wave1-review-fixes.handoff.md`](ldatm-author-ask-on-screen-wave1-review-fixes.handoff.md) | The last review's items, what was fixed as `F8`–`F21`, and the claims its checker rejected. |
| 6 | [`ldatm-author-intent-binding.permission-policy.md`](ldatm-author-intent-binding.permission-policy.md) | The arm C policy rows for `mcp__ldatm__ask`, with the owner's two approvals quoted in §5. The rows stay provisional: no live run. |
| 7 | [`ldatm-author-ask-on-screen-wave2-implement.handoff.md`](ldatm-author-ask-on-screen-wave2-implement.handoff.md) | What Wave 2 was asked to build. |

## What each piece changed

**Wave 2, the on-screen ask.** Every observe captures a screenshot (`_capture`, read, capture, read again). A lost device reopens one session and repeats an observe, never an act. The decision form: `ask_shape` in `author_walk.py`, `ask_open`, `ask_status_input`, `_ask_state` and `resume` in `author_observe_act.py`, the renderer and the answer check in `author_forms.py`. The review form shows each lock. In the app, the `ask` schema is a strict union of the signed form and the decision form, `askDeferGate` denies a Table R2 refusal with its next move, and `openAsk` ends with exit 3 on a lost device.

**Fix round 2.** A leave trial is judged at its deadline (`_steady_screen` polls with a sleep through the injected clock; the fold keeps the judge open). One list of standing locks (`standing_locks` in `author_walk.py`) feeds `finalize`, the IR and the review. `stamp` builds its finalize state with the fold and accepts a decision-form `binding_ref`. A rebuild takes a literal typed step from the plan. `_capture` returns the read it judged. Don't-tap parsing. The gate denies `free_text_credential` with its move. `_check_tables` in `conformance.py` compares the cells code reads, and CI runs `conformance.py`.

**Wave 3, the device ask and `wrong_tap`.** A failed return check with no rebuild asks the person to put the device back. `resume` after `back` checks the screen against the detour's start and rebuilds nothing (`_fold_resume`). After a `wrong_tap` answer, `resume` reads what to check from the lines before the answer. `_review_locks` shows the withdrawn tap as a failed trial.

**Wave 4, the views and the fingerprint.** `author_views.py` writes the main-flow view, the setup-and-arrival view and the locator map, and `main_flow_sha256` into `author-meta.json`. `derive_views` in `author_stamp.py` is the one entry, called from `stamp`, `review_status` and `_write_failed`. `_write_failed` lists what a stopped run lacks.

**Wave 5, assist limits and the fragile rung.** `multi_action_alert` and `t2_answered_steps` in `author_stamp.py` feed `_assist_limits`, `_assist_triggers` and the review's item marks. `assist_offered` in `author_forms.py` offers no assist for a barred item. `_profile_expansion` refuses a row with `kind`. `_review_items` raises R4 `fragile_rung` for a tap on `offset+under-tap`.

**Wave 6, the locator memory.** `author_memory.py` reads and appends `<subjects_root>/locator-memory/<app id>.jsonl`. An observe names the hit and the rejected rows for an unsettled own word; the walk's `memory_first` and `memory_rejected` rows (built in Wave 1) are now fed from that line. The review form offers keep or reject per lock, and `review_decision` carries `rejected_locks`. A sealed run appends `kept` lines and a rejection appends `rejected` lines, after the outcome is on disk.

## Where to look hardest

These are places where a defect would cost most or where the tests are thinnest. None is a confirmed defect.

1. **Tests that never failed on their own.** The builders recorded these as shown red by mutation, already true, or checked by absence. Check that each test would catch the fault it names:
   - Wave 3: most of `AS67` (the answer's record, the fold and `step_acts` already did what the row says).
   - Wave 5: the view side of `AS81` (`fragile` already held in the locator map).
   - Wave 6: several `AS85` and `AS87` claims; AC-AS8.6(a) already held; AC-AS9.5(g) is checked by absence.
2. **A path no selftest reaches.** No selftest reaches a memory write on `finalize`'s no-review path: every lock raises R3, so no lock stands there. Decide whether that path can run at all, and what it writes if it can.
3. **`conformance.py` was changed by the sessions it checks.** In Wave 6 it gained `_refusal_tails` (one replayed call per refusal cause, the shallowest only) and `_alert_act`, which leaves one kind of call out of the replay (Wave 6 finding 3). Check that the exclusion is as narrow as its comment says and that no other disagreement hides behind it.
4. **Exceptions that are dropped.** `derive_views` catches every exception and prints only its class name. The spec wants no result to depend on a view; check that a real defect in `author_views.py` would still be seen by a test, and that nothing else was wrapped the same way to make a test pass.
5. **The memory store's file handling.** `append` in `author_memory.py`: the lock file is created and never removed; check a crash while the lock is held, two writers, a partial last line, and what `is_secret` is given at each call site. The file name comes from the intake's app id through `store_path`; check its validation. Check that the write can never change a sealed run's status.
6. **The decision form as a web page.** `author_forms.py` puts agent-written text (reasoning, pick), screen text and the person's typed answer into HTML, and serves the screenshot. Check escaping, the one-token-per-form rule, and that an answer not offered binds nothing.
7. **The app's ask gate.** `askDeferGate` in `tools-sdk.ts`: which refusal causes are denied with a move, and that any other cause still throws so `onFailure: "block"` blocks. The `cas-guard` and `cas-build` checkers were last run in fix round 2.
8. **One lock list.** Fix round 2 made `standing_locks` the single source. Waves 3, 5 and 6 each added a reader (`_review_locks`, the item marks, the memory's kept locks). Check that none rebuilds locks its own way.
9. **Fixture-only paths.** Wave 3 findings 3 and 4 name code that only fixture observes reach. Check whether a real run can reach either.
10. **`author_observe_act.py` is 11470 lines** and every piece changed it. Look for helpers that now do the same thing twice, and for product code that only a selftest calls.
11. **Skill and prompt text against the code.** `ldatm-author/SKILL.md` and `prompts/author-system.md` were last edited in fix round 2. Waves 5 and 6 changed what the helper refuses and what an observe result holds (Wave 5 finding 2, Wave 6 finding 5).

## Already known — do not report these again

The board holds 18 findings the builders left for the owner, with nothing changed for them. Report one again only if the review shows it is worse than written.

- **Wave 3 (five):** the resume check after a `wrong_tap` against AC-IB4.2's wording; no return tap can follow a `wrong_tap`; an observe with no transport sets no device `ask_due`; `_rebuild_items` reads an act's observe by the act's `step_index`; `_open_failed_words` does not count a tap a person called wrong.
- **Wave 4 (four):** the app's own stops (`writeFailure` in `src/meta.ts`) list nothing `unavailable`; a fifth cause of a null fingerprint when the intake names no platform; a rejected review leaves helper rows `pending`; a label that reads like a candidate id nulls the fingerprint.
- **Wave 5 (three):** a two-action notice that is not an alert or sheet can still be an assist; the skill and the prompt do not state the two-action limit; a typed step on the position rung always misses at replay and raises no `fragile_rung`.
- **Wave 6 (six):** the model holds one memory row per word; `conformance.py` did not replay refusals before; the model and the helper disagree on a prose step's act inside an alert while a trial is unjudged; the locator map shows no memory rank; the skill and the prompt do not name the observe result's memory lists; an Android run has no app id.

Decided by the owner, so not defects:
- The helper does not refuse an `act` that names neither `--prose-ref` nor `--helper` (replan question 2, still open as a question).
- The arm C gate denies `free_text_credential` with its move (`F19`), quoted in the policy file's §5.
- CI runs both modes of `conformance.py`.
- `AS67`'s cell says the next act refuses `off_path`; it refuses `stale_observe` first, as Table R1's order gives.

Rejected by the last review's checker, with reasons in handoff 5: "`offered` drops typed"; "a non-trial leave is judged as if the screen changed"; "the in-memory walk omits bookkeeping"; "the walk selftest checks copies of its own tables"; "a missing `confidence` does not fire the low-confidence guard".

## Baseline on `main` (`abbb96e`)

Run these first. If one fails, stop and say so before reviewing.

| Check | Command | Last result |
|---|---|---|
| Helper selftests | `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | Exit 0, 13 helpers. CI on the Wave 6 head, 2026-12-11. |
| Rules conformance | `python3 -B docs/sdd/specs/ldatm-author-ask-on-screen.rules/conformance.py` | Exit 0, 28 tests in both modes. CI on the Wave 6 head. About two minutes. |
| App typecheck | `npm run typecheck` in `tooling/ldatm-app` | Exit 0, on `main`'s tree, 2026-12-11. |
| App tests, no key | `npm test` in `tooling/ldatm-app`, with every credential variable unset and a fresh `CLAUDE_CONFIG_DIR` | 143 of 143, on `main`'s tree, 2026-12-11. |
| Guard probe | `node dist/src/guard-probe.js` after the build | Exit 0, on `main`'s tree, 2026-12-11. |
| Skill projection | `python3 -B tooling/skill-sync/skill_sync.py check` | 0 drifted, on the Wave 6 branch before its commit. |
| Docs lint | `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` | 0 failures, same. |

- **CI runs only the first two.** The app's typecheck and tests are not in `.github/workflows/ldatm-selftests.yml`, so no pull request of Waves 3 to 6 ran them in CI.
- A fresh worktree has no `node_modules`. The builders ran the app checks through a temporary link to the main checkout's `node_modules` (the lock files are identical) and removed the link and `dist/` afterwards. Install nothing.
- CI uses Python 3.12; the local default is 3.14. `/opt/anaconda3/bin/python3.12` is available.

## Not verified

- **Wave 3's gate was not rerun by anyone but its builder.** The gates of fix round 2 and Waves 4, 5 and 6 were rerun once from outside the building session (selftests and conformance; not the five-run loop).
- **`cas_ap_check.mjs` and `cas_guard_check.mjs`** were last run in fix round 2. No app source changed after it.
- **Files outside Git.** Wave 3 changed `ask_on_screen_aa60.py` under `~/Documents/LDATm-subjects/measurers/`, added a result file for its `device-ask` variant and rewrote the result file of `AS46`'s check. They are not in any diff here.
- **Nothing ran on a device.** The decision form was never served to a person, and the arm C policy rows stay provisional.
- **The line numbers in the board's rows** date from before each wave and have drifted. Go by function names.

## Done looks like

- One list of findings per piece, most severe first. Each names the file and function, the inputs that go wrong and what comes out, and the `AC-AS` id or board row it breaks.
- Each finding says whether it was confirmed (a command run, with its output, or a failing assertion written in a scratch folder outside the repository) or only read.
- Each finding says whether a fix needs the model or the signed spec to change.
- A short list of what was read and found sound, so the next reader knows what was covered.
- No file in the repository changed, nothing committed. The owner decides what becomes fix round 3 through `/sdd-replan`.
