# Handoff — plan and fix the second Wave 1 review of the ask-on-screen change

**Date:** 2026-12-11. **Start with `/sdd-replan`** to place these fixes on [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md), then `/sdd-implement`.

**Why this exists:** a second review of Wave 1 (`252a34e`) and its first fix round (`cd1a8b5`, F1–F7) found more defects. Each claim was checked against the code on 2026-12-11. This file keeps only what held, with the evidence, and lists what was rejected so it is not fixed by mistake.

**Order the owner chose:** commit Wave 2's working tree first (branch `author-ask-on-screen-wave2`, the main checkout), then plan these fixes on top of it. Wave 2 edits the same two helpers (`author_observe_act.py`, `author_walk.py`), plus `tools.ts` and the author skill. Every line number below is from `cd1a8b5` and will drift; each item also names its function. Re-check each item against the Wave 2 commit before planning it: Wave 2 may already have changed it (items 7 and 12 most likely).

**Replanned 2026-12-11, after Wave 2 was committed (`3b05036`) and merged (`main` at `af475b2`).** Each item was read again against the merged code; nothing was run. The fixes are on the board as `F8`–`F21`, in the section "Review fix round 2", **approved by the owner on 2026-12-11 ("Approve as proposed")**. `/sdd-implement` works from that section. **Implemented on 2026-12-11 and committed as `0941562`:** every fix was red first and the `F21` gate held; the board's note under the `F8`–`F21` table records the gate, what each task did beyond its cell, and what is still open. What the re-read changed:

| Item | After Wave 2 | Board |
|---|---|---|
| 1 | Still there, both halves. | `F8`, `F9` |
| 2 | Still there. Wave 2's decision-form pick is the first thing that writes a person lock, so it can now happen in a run. | `F10` |
| 3 | Wider: four lock rebuilds now. `_person_locks` misses a decision-form pick, `_standing_locks` drops a later lock of a word that was once withdrawn, `_ir_locks` builds no `person` lock. | `F11` |
| 4 | Still there. | `F13` |
| 5 | The main defect is fixed in `3b05036`. The unchecked claim stays. | `F16` |
| 6 | Still there. With no plan yet it must still refuse, which `AS69` relies on. | `F14` |
| 7 | Still there (the helper loop's `act` line and the bare `--probe`). The helper-side rule is the owner's question 2 on the board. | `F17` |
| 8 | Still there. | `F18` |
| 9 | Rewritten: `_bindings` wants the row as a string and Wave 2 writes an identity list, so a decision-form `binding_ref` always refuses. Fix that and the prose-step filter together. | `F12` |
| 10 | Still there. | `F20` |
| 11 | Fixed in `3b05036`. | none |
| 12 | Still there, in Wave 2's `_capture`. | `F15` |

One Wave 2 finding joins the round if the owner says yes: the arm C gate blocks an ask refused `free_text_credential` without telling the model (`F19`, the owner's question 3).

Line numbers below are from `cd1a8b5`; in the merged code they moved (for example `_detour_close` is at about line 124 still, `_steady_screen` 326, `_person_locks` 1977, `_rebuild_preflight` 3286, `_bindings` 664). Go by the function names.

**Governance (unchanged):**
- OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. Every OSS number is indicative, never ADR 0018 gate-2 evidence.
- Do not print `.env`, credential values or the API key, and never put a secret on argv. Never load a `.env` through a shell (`.`, `source`, `set -a`): parse it in Python and print names only. Never open a file under a "secrets" folder.
- No run artifacts, page source, screenshots or locator-memory files in Git. Selftest fixtures are synthetic.
- `tooling/ldatm-authoring-skill/` stays byte-frozen. Edit skills only in `tooling/ldatm-skills-bundle/`, then project with `skill_sync.py`.
- Never edit `rules.py`, `tables.py`, `tests.py` or `explore.py`. `conformance.py` is the one file in the rules folder that may change. If a fix seems to need the model or the signed spec to change, stop: that is `sdd-replan` and the owner.
- Always `python3 -B`. Install no packages. Never stash or reset. Commit, push or open a PR only when the owner asks.
- Every fix is red first: the failing assertion in the touched helper's selftest, `conformance.py` or an app test, then the fix.

## Read first

| # | File | Why |
|---|---|---|
| 1 | [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md) | The board, its status line and the Wave 1 rows these fixes amend (`AS20`–`AS47`). |
| 2 | [`../specs/ldatm-author-ask-on-screen.rules/rules.py`](../specs/ldatm-author-ask-on-screen.rules/rules.py) | The normative model. `observe` (judging), `return_check`, `offered`, the `ANSWERS` table. |
| 3 | [`../specs/ldatm-author-ask-on-screen.spec.md`](../specs/ldatm-author-ask-on-screen.spec.md) | AC-AS2.14 (the judge's wait), AC-AS6.12 (rebuild), AC-AS8.3 (review items), AC-AS10.2 and AC-AS10.3, §3.1's amendments to AC-IB3.2 and AC-IB6.1. |
| 4 | `tooling/ldatm-skills-bundle/_ldatm/author_walk.py` | `fold` and its `_fold_*` helpers, `_detour_close`, `step_acts`, `observe`. |
| 5 | `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py` | `_steady_screen`, `_judge_observe`, `_person_locks`, `_open_failed_words`, `_rebuild_preflight`, `_rebuild_items`, `run_act`. |
| 6 | `tooling/ldatm-skills-bundle/_ldatm/author_stamp.py` | `_dont_spans`, `_step_targets`, `_bindings`, `_ir_locks`, the finalize check in `stamp`. |
| 7 | [`../specs/ldatm-author-ask-on-screen.rules/conformance.py`](../specs/ldatm-author-ask-on-screen.rules/conformance.py) | Two modes: `states` and `lines`. Line mode runs every act with `deadline_s: 0`, which is why item 1 was never seen. |

## Confirmed defects (fix these)

Severity is the checker's, not the reviewer's, where they differ.

### 1. A leave trial whose result is still pending is lost — High

- `author_walk.observe` (about line 968) keeps the judge open for a `leave` trial on an unchanged screen when `judge_deadline_hit` is false. `_judge_observe` then writes no `trial_result` and no `act_line`.
- `_fold_observe` (about line 1386) sets `state["judge"] = None` on every observe that is not an alert, so the next fold has no open trial. The act is not failed, not locked, not pending, and stays a step. This part came from F1 in `cd1a8b5`.
- `_steady_screen` (`author_observe_act.py`, about line 326) stops after 8 reads with no sleep, so on a real device it usually ends before the 15 s `DEFAULT_DEADLINE_S`. AC-AS2.14(a) says the wait ends only on two equal reads that differ from the act's observe, or at the deadline.
- Fix both halves: the fold keeps the judge when an observe carries no result for it (and the act settled); the wait polls until the deadline, with a sleep between reads, through the injected clock.
- Red first: a fold selftest with an observe line that has no `trial_result` after a committed leave trial (the judge must stay open); an observe selftest whose clock does not jump, on an unchanged screen; and a line-mode case in `conformance.py` with a non-zero deadline and one early observe.

### 2. A person's pick that fails on an unchanged screen never closes its detour — Medium

- `_detour_close` (`author_walk.py`, about line 124) counts any `lock_withdrawn` as a screen change and waits for `return_check: passed`. That is right for a `wrong_tap` answer line, which withdraws a lock after a leave that worked. A same-screen failed pick has `trial_result: failed`, `lock_withdrawn`, no `off_path_set` and never gets a return check.
- Later dismiss, unplanned_screen and wait acts then stay inside the detour, and `step_acts` (used by stamp and the rebuild) drops them.
- Fix: the judging line counts as a screen change only when it carries `off_path_set`, or is a `wrong_tap` answer line.
- Red first: a `step_acts` selftest with a same-screen failed person pick followed by a dismiss: the dismiss must be a step act.

### 3. The three lock rebuilds disagree — High

- `fold` drops a withdrawn lock and keeps a later one.
- `_ir_locks` (`author_stamp.py`, about line 715) keeps the first lock per `(prose_ref, word)` and never reads `lock_withdrawn`. The IR, and through ADR 0023 the locator memory, can hold a withdrawn row.
- `_person_locks` (`author_observe_act.py`, about line 1819) appends every lock and never reads `lock_withdrawn`, so a withdrawn lock still covers C2.
- A `pick` or `typed` answer for an arrival word writes no `lock` field (only `answers` on the `ask_answer` line), so it never reaches the IR's lock list.
- Fix: derive standing locks in one place, from `author_walk.fold`'s `locks`, and use it in all three. Check with Wave 2's AC-AS8.3 work what a person lock's IR record shows.
- Red first: a stamp selftest where a person pick is withdrawn and a later trial locks another row of the same word: the IR names only the later row. A route selftest where the only lock of a word is withdrawn: C2 is not covered.

### 4. Stamp seals while an arrival word is pending — Medium-High

- `stamp` (`author_stamp.py`, about line 1760) reads a top-level `arrival_pending` list from the lines. No line writes that key, at `252a34e` either: the latch is at `latches.arrival_pending`, and since `cd1a8b5` also as `arrival_pending_set` / `arrival_pending_cleared`. So Table R1's `arrival_pending` row never refuses `finalize`, and stamp writes the IR and the script.
- Fix: build the finalize state with `author_walk.fold`, as the helper does.
- Red first: a stamp selftest whose last observe sets `arrival_pending_set` and never clears it: stamp refuses `arrival_pending`.

### 5. The R2 for a word's failed trials never fires — Medium

- `_open_failed_words` (`author_observe_act.py`) needs `word` (or `prose_ref` and `word`) on the line with `trial_result: failed`. The judging observe writes only `act_line` and the result (`author_walk.observe`'s `result` has no word).
- Fix: resolve the word through `act_line` to the act's `trial_for`, or take it from the fold's `failed`.
- Not checked: the reviewer's further claim that, with a start record, `finalize` refuses `uncertain_step` before the review items are built. Check whether any path reaches this R2 (a word settled or answered with no lock) and test that path.
- Red first: a review selftest built from real helper lines (no planted `word`).

### 6. A rebuild refuses every literal typed step — Medium-High

- An act line stores `text_input_redacted: "[typed]"` and `typed_word`, never the literal (`run_act`, about line 1335).
- `_rebuild_items` passes `literal = act.get("text")`, which is always `None`, and `_rebuild_preflight` (about line 2776) then returns `rebuild_text_unknown`. It never uses the plan step's own `text`, which `_rebuild_items` already carries as `text`.
- Fix: the preflight accepts a type step whose plan `text` is non-empty and not secret-like; keep refusing one with neither plan text nor `text_env`.
- Red first: a rebuild selftest with a real act line (no planted `text`) and plan text "hello-literal": preflight passes.

### 7. The skill still drives `act` without the walk — Medium-High (`AS44`, Wave 1)

- `ldatm-author/SKILL.md` line 57 still documents `act --step-index N --candidate-id <id> --rung <rung> --gesture …`, and line 220 still documents `act ... --probe`.
- `run_act` runs the walk only when `--prose-ref` or `--helper` is given (`engaged`, about line 1268). A skill-driven run therefore taps with no Table R1 check.
- The app refuses an act with both or neither before spawn (AC-AS10.1(a)); the skill path has no such check.
- Fix: the skill documents `--prose-ref` / `--helper`, `--helper probe --probe-for=["N","word"]`, `--expect` and `--confidence`, and drops the bare `--probe`. Decide with the owner whether the helper should also refuse an act with neither when `author-start.json` exists: that would be a helper-side rule the spec does not state today.
- Red first: a `prompt.test.ts` (or skill-text) assertion that no `act` example lacks `--prose-ref` or `--helper`, and none uses bare `--probe`. Then `skill_sync.py`.
- `TOOL_DESCRIPTIONS.ask` is `AS61`, Wave 2's scope. Check it in the Wave 2 commit; it is not a Wave 1 defect.

### 8. Don't-tap parsing — Medium, and Low

- Medium: `_dont_spans` (`author_stamp.py`, about line 455) treats `'` as an opening quote. In `Do not tap Cancel, use the user's "Save". Tap Go.` the apostrophe in "user's" opens a quote that never closes, so the span runs to the end and Go becomes don't-tap. `_QUOTED` already refuses an apostrophe inside a word; `_dont_spans` must do the same.
- Low: `_step_targets` groups by the raw phrase, so "Save" and "save" are two targets (one don't-tap, one own) instead of one conflicting word. Group by `_norm(phrase)`.
- Red first: both sentences as `_step_targets` selftests.

### 9. `binding_ref` binds picks from any prose step — Medium

- `_bindings` (`author_stamp.py`, about line 664) takes every `pick` or `typed` row of the answered ask, whatever prose step each decision was for, and does not compare it with the plan step's `prose_ref`.
- Fix: keep only the decisions whose `prose_ref` is one of the plan step's; refuse `binding_unconfirmed` when none is left.
- Red first: an ask with decisions for prose steps 1 and 2, cited by a plan step for prose 1: only step 1's row is bound.

### 10. CI does not run `conformance.py` — process

- `.github/workflows/ldatm-selftests.yml` runs `run_selftests.py` only. Both conformance modes (about 95 s) never run at merge. Add `python3 -B docs/sdd/specs/ldatm-author-ask-on-screen.rules/conformance.py` as a step, or at least `--mode=lines`.

## Wave 2 items to check in that commit (not Wave 1's)

### 11. The screenshot crash in line mode — already fixed

- At review time, `_capture` called `transport.screenshot` and line mode's `_LineTransport` had none, so a rebuild that landed raised `AttributeError`. Wave 2's working tree has since added `screenshot` to `_LineTransport`, and `conformance.py --mode=lines` passed 28/28 on that tree (2026-12-11, 90 s).
- The reviewer's "a live session loses the line" did not hold: the real transport has the method, and device errors go through `_on_device`. Confirm the fix is in the Wave 2 commit.

### 12. The judged read is replaced after the capture — Medium (reviewer said High)

- `run_observe` sets `xml` to `_capture`'s later read after `_steady_screen` decided `judge_deadline_hit`. On success the later read has the same rows and bounds (`_screen_key`), so the judgment is the same. When the reads still differ (`screen_moving`), an unchecked, still-moving read is judged and saved.
- Fix: on `screen_moving` or a failed capture, judge and save the steady read; the line has no screenshot, with its reason.
- Red first: a fake transport whose post-capture read differs twice: the line's rows are the steady read's.

## Rejected (do not fix)

- **"`offered` drops typed."** On purpose. `rules.py`'s `ANSWERS` row for `typed` says the model treats it as `pick`, and `explore.py` relies on that. In `cd1a8b5` only selftests call `offered`. Wave 2's `form_answers` adds `typed` where Table R4 lists it, and a selftest checks it is offered.
- **"A non-trial leave is judged as if the screen changed."** The fold does set a `step` judge whatever `screen_changed` says, but `author_walk.observe` checks for arrival only when the rows changed (`if kind == "step" and changed`, about line 999). An unchanged screen settles nothing. The only difference from the model is a one-call `judge_pending` latch, which an observe clears anyway.
- **"The in-memory walk omits bookkeeping."** True of `do_act` and `observe` in `author_walk.py`, but no path reads that state after the call: every call rebuilds from the lines, and `_walk_engage` takes only `settled` from `do_act`. It limits what states mode can catch; it is a coverage note, not a bug.
- **"The walk selftest checks copies of its own tables."** `conformance.py` compares `GUARDS`, `CAUSES` and the other tables with `rules.py` directly. The real gap is item 10.
- **"A missing `confidence` does not fire the low-confidence guard."** The spec never says a missing score is low (AC-AS2.4). Making it required is a schema choice for the owner, a nit at most.

## Not verified

- The TypeScript step-filter test's single log (the reviewer says its detour never closes, so a broken close stays green). Re-check after item 2.
- The reviewer's "FIXED" section, beyond item 1's fold part. Their note that `_fold_failures` never calls `return_check` is a fair test gap.

## Done looks like

- Items 1–10 fixed (or, for 7's helper-side rule, decided by the owner), each with a red-first test; item 12 fixed in Wave 2's code if not already.
- `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` exits 0 five times in a row.
- `conformance.py` passes all 28 tests in both modes, with a line-mode case for item 1.
- `npm --prefix tooling/ldatm-app run typecheck` and `npm --prefix tooling/ldatm-app test` exit 0.
- `python3 tooling/skill-sync/skill_sync.py check` shows 0 drifted; `git diff -- tooling/ldatm-authoring-skill` is empty.
- The board's status line and a 2–4 line entry in `docs/architecture/log.md` record the round; `python3 -B .claude/skills/okf-curator/scripts/okf_lint.py` passes.
- `git status` shows no `__pycache__`, `dist/`, run artifact or `.env`. A `node_modules` symlink, if used for the app tests, is removed.
