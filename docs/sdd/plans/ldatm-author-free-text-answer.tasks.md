---
type: plan
title: 'Tasks: a free-text answer that the run''s agent reads on resume and code checks'
description: >-
  Atomic tasks for the PLAN-OK free-text answer plan, in its three waves: the
  helper alone (reading checks, one form per turn, the new forms, read-answer,
  the paused refusal, records, review); arm C (the read_answer tool, the read
  segment, the runner, the prompts); the skill text and one live run. Owner
  gates first, then file-level touchpoints, dependencies, lanes and one
  red-then-green pass/fail check per task, mapped to the EARS criteria.
  Includes the Stage-4 analyze record. TASKS-OK 2026-12-12.
tags: [sdd, tasks, mobile-test-automation, ldatm, author, human-in-the-loop]
---

# Tasks: a free-text answer that the run's agent reads on resume and code checks

**Status: TASKS-OK 2026-12-12.** Asked "Do you give TASKS-OK and accept ADR 0024, with the three recommended answers to the open items?", the owner answered "Approve both". So the three open items of the Cross-check take their recommended answers, and `FA10`, `FA11` and `FA15` are done. Agent-drafted the same day. Law: [`../specs/ldatm-author-free-text-answer.spec.md`](../specs/ldatm-author-free-text-answer.spec.md) (SPEC-OK 2026-12-12). Plan: [`ldatm-author-free-text-answer.plan.md`](ldatm-author-free-text-answer.plan.md) (PLAN-OK 2026-12-12). ADR: [ADR 0024](../../architecture/adrs/application/mobile-test-automation/0024-let-the-runs-agent-read-a-free-text-answer-and-bind-it-through-code-checks.md) (Accepted 2026-12-12). Board: [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md), Round 2 of its replan. **Wave 1 (`FA20` to `FA39`) is done, 2026-12-12:** its gate `FA39` passed, and the owner asked for the commit ("commit Wave 1"). Commit `7f58385` on branch `author-aa60-attempts-5-6-record` holds the four helper files only; it is not pushed. This file, the spec, the plan and ADR 0024 are not committed yet. The helper now reports `to_read`, which the app cannot handle until Wave 2, so no live run is made between the waves. **Wave 2 (`FA12`, `FA41` to `FA46`) is done, 2026-12-12:** the owner approved the policy rows ("Approve the rows (Recommended)"), the app handles `to_read` with a read segment, and gate `FA46` passed. Its status is provisional, because no live run was made. The owner asked for the commit ("commit Wave 2"). Commit `d1c9255` on the same branch holds 15 files: the app's source, prompts and tests, the policy file, and one helper change. It is not pushed. The helper change is `pause` keeping `deferred_tool_use`, which the owner allowed ("Fix the helper here (Recommended)"). This file, the spec, the plan and ADR 0024 are still not committed. **Wave 3's code-free part (`FA50`, `FA51`) is done, 2026-12-12:** the skill text of `ldatm-author` names `to_read`, `read-answer` and `paused` and tells an agent that calls the helper itself how to read an answer; the sync tool wrote its two projected copies; gate `FA51` passed. The owner asked for the commit ("Commit the working tree changes with a sensible message"). Commit `321809b` on the same branch holds the three skill files only; it is not pushed. This file, the spec, the plan and ADR 0024 are still not committed. `FA13` (the eval version) and `FA14` (the live run) are the owner's and are not done, so the status stays provisional. **Phase 4, convergence, 2026-12-12:** three reviewers read the three commits and reported 25 findings, two of them important, both on the path that binds with no click. They are sorted at the end of this file: `FA60` to `FA62` wait for the owner's word, `FA63` to `FA76` are fix tasks, and `FA77` is the gate. No fix is made yet. `FA13` now waits for `FA75` and `FA76`. **`FA60` is answered, 2026-12-12:** the owner said "Both rules"; the spec is amended and `FA78` is its fix task. **`FA61` is answered, 2026-12-12:** the owner said "Yes, tighten it"; `DR-FA3` is amended and `FA79` is its fix task. **`FA62` is answered and done, 2026-12-12:** the owner said "Change the words"; the policy row's Gap words now say two layers for four of the six tools. So `FA60` to `FA62` are all answered, and the fix tasks `FA63` to `FA76`, `FA78` and `FA79` are open. **The fix tasks are done and gate `FA77` passed, 2026-12-12:** the owner said "Start the fixes". `FA63` to `FA76`, `FA78` and `FA79` were each done red first, in the helper, the app, the app's read prompt and the skill text. The results, the gate's output and nine points found while fixing are at the end of this file, under "Phase 4 results". Nothing of it is committed. One point is the owner's to confirm: after `FA78`, a "yes" typed on a confirm form no longer binds the row that form showed. `FA13` and `FA14` are still the owner's and are not done, so the status stays provisional. **That point is answered and done, 2026-12-13:** the owner said "No, change it"; task `FA80`, at the end of this file, amended the spec and made a text that agrees, sent on a confirm form, confirm the reading that form showed. The gate was run again and passed. Nothing is committed. **`FA13` is done and `FA14`'s run is made, 2026-12-13:** the eval version is `57292d891f6a` ("v13 free-text answer"), and one live AA60 run went through two read segments. `maxTurns` counts turns for each `query()` call. The run ended `attempted_and_failed` at the stamp, and no `pick` was bound from a reading, so that part of the free-text path is still unproved live. The results are at the end of this file.

Paths are under `tooling/ldatm-skills-bundle/_ldatm/` unless noted. App paths are under `tooling/ldatm-app/`. "The rules folder" is `docs/sdd/specs/ldatm-author-ask-on-screen.rules/`. Line numbers were read on 2026-12-12 at `0cdc1a9` plus the work tree. They drift, so each one names its function too.

A code task is red, then green. First add the assertion that its pass/fail cell names after "Red first", and watch it fail. Then make it pass. Use `python3 -B` for every helper command. Selftests use temporary folders, fake transports, fake form starters and synthetic XML. A reading in a selftest is written by hand. No task boots a simulator, calls a model or uses the network, except `FA14`, which runs only when the owner asks.

---

## Hard limits

- **The rules do not change.** `git diff -- docs/sdd/specs/ldatm-author-ask-on-screen.rules tooling/ldatm-skills-bundle/_ldatm/author_walk.py` is empty at every gate. A task that needs a change there stops and routes to `sdd-replan` (AC-FA9.1).
- **`tooling/ldatm-authoring-skill/` is byte-frozen.** Replay, the seal manifest's file list and the breaker's counting are closed (AC-FA9.3). No new third-party dependency.
- **Nothing from a run enters the Git repository:** no run artifact, page source, screenshot, transcript or answer text. Fixtures are synthetic.
- **Free text never travels on argv.** An answer text and a reading go on stdin and into the run folder only.
- **No `.env` file is read through a shell,** and no task prints a secret.
- **No live run between Wave 1 and Wave 2.** After Wave 1 the helper reports `to_read` for a text answer, and the app does not handle it until `FA44`.
- **Commits only when the owner asks.**

---

## Checklist (criteria are measurable)

Every criterion of spec §4 has a pass/fail cell below. These are checked in a special way:

| Criterion | How it is measured |
|---|---|
| AC-FA1.6 (no match on the person's words) | By absence: `rows_matching` is not called on an answer text anywhere; `author_reading.py` reads the text in two functions only, the quote check and the name check (`FA22`). |
| AC-FA2.5 (the form does not say how to word an answer) | The help line is one fixed string, asserted byte for byte (`FA28`). Its text is open item 1 of the Cross-check. |
| AC-FA4.4 (no round limit) | A selftest runs four rounds on one ask, and no constant caps rounds (`FA34`). |
| AC-FA5.7 (one reader) | The read segment's options carry the run's model, and the app holds one `query` call site per segment (`FA43`). |
| AC-FA6.4 (no heading is a statement about the run) | Every heading on the three forms comes from one tuple of fixed strings; a selftest asserts the page's headings are a subset of it (`FA28`, `FA30`, `FA31`). |
| AC-FA8.3 (the reading prompt) | The required sentences are present in the fixed file (`FA45`). Whether a model follows them is live-only (`FA14`). |
| AC-FA9.1, AC-FA9.3 | By absence, at each wave gate (`FA39`, `FA46`, `FA51`). |
| AC-FA6.3, "WHERE the ask's page is served again" | Not built: no page is served again after a form's one submit. The sentence is recorded and printed (`FA36`, `FA44`). |

---

## Owner gates (no code)

| Id | Gate | Depends | Pass/fail |
|----|------|---------|-----------|
| FA10 | **TASKS-OK.** The owner reads this list and its Stage-4 record, and answers the open items in the Cross-check. | — | This file's status line quotes TASKS-OK, with the owner's words and a date. No code task starts before it. **Done 2026-12-12:** "Approve both". |
| FA11 | **Accept ADR 0024, before any Wave 2 code.** At acceptance, ADR 0022 and ADR 0023 each gain a dated note that links to it, and the index line changes from Proposed to Accepted. | FA10 | ADR 0024's status reads Accepted, with the owner's words and a date. Both earlier ADRs link to it. `okf_lint.py` exits 0. No Wave 2 task (`FA41`–`FA46`) starts before it. **Done 2026-12-12:** "Approve both"; both earlier ADRs carry the note. |
| FA12 | **Approve the arm C policy rows of plan §9, before any Wave 2 code.** On approval the rows are written into [`ldatm-author-intent-binding.permission-policy.md`](ldatm-author-intent-binding.permission-policy.md): the new row `mcp__ldatm__read_answer`; the six other tools in a read segment; the changed rows `mcp__ldatm__ask`, "Paused exit and `--resume`" and the answer store; the threat row's sentence. Load `cas-guard` first. | FA10 | The policy file quotes the owner's approval with a date, and its table holds the rows. `FA41`–`FA45` start only after it. **Done 2026-12-12:** "Approve the rows (Recommended)"; the policy file's §5 holds the record, and its table and threat table hold the rows. |
| FA13 | **One eval version, before the live run.** The owner adds `tooling/ldatm-app/prompts/resume-read.md` to the eval binding's file lists if they name prompt files one by one, and cuts one version for Waves 1 to 3, with the owner's label. No version is cut at a wave gate. | FA51 | `eval_ledger.py check`, run from the subjects workspace, exits 0, and `prompt-versions.md` names the new version, its label and its commit. **Done 2026-12-13:** version `57292d891f6a`, label "v13 free-text answer", at the merge commit `3a517f5` (`e824d80` gives the same id), previous `cce1d824a990`. The owner gave the label in the approval dialog, to "Which label do you give it, and may I write the entry?". The binding was not edited: `tooling/ldatm-app/prompts/*` already covers `resume-read.md`. `eval_ledger.py check` → exit 0 (0 warnings, 0 failures); the lint gate → 0 failures. |
| FA14 | **One live AA60 run on the free-text path, only when the owner asks.** One live task at a time, with the model the owner picks and under the owner's cost cap. | FA13 | The Author board records the run folder and, for each ask: the answer texts, each reading's outcome, how the lock was bound, and the number of resumes. It also records the four live-only facts of plan step 3.3. No run artifact enters Git. **Run made and recorded, 2026-12-13:** `run-20261213-130400-aa60-seed8-attempt7-freetext`, `claude-opus-5-5`, $1.77 of the owner's $5 cap; the record is "AA60 attempt 7" on [the Author board](ldatm-author-agent.tasks.md). Two read segments ran, and the four live-only facts are recorded. The answer texts are described there, not quoted: they stay in the run folder. Not seen live: a `pick` bound from a reading, with or without a click. The run itself ended `attempted_and_failed` at the stamp. See "`FA13` and `FA14` results" at the end of this file. |
| FA15 | **Link this file from the ask-on-screen board,** after TASKS-OK. Docs only. | FA10 | The board links here, and `okf_lint.py` exits 0. **Done 2026-12-12:** the board's replan subsection links this file. |

---

## Wave 1 — the helper (no model, no device)

Every Wave 1 task depends on `FA10`. Lane `R` (`FA20`–`FA26`) is the pure module. Lane `F` (`FA27`–`FA32`) is the forms; it needs `FA21` for the items. Lane `H` (`FA33`–`FA37`) is the run folder; it needs both. `FA38` proves the wave on one fixture run, and `FA39` is its gate.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| FA20 | **`author_reading.py` (new, leaf): the frame.** `READ_TRIES = 2`, `PROPOSALS_MAX = 5`; a `selftest` subcommand with a meta-check that fails when a refusal reason or an outcome has no named case; the file added to `HELPERS` in `run_selftests.py` (:12). It imports no sibling module. | FA10 | R | AC-FA1.7; `DR-FA1`, `DR-FA2` | **Done 2026-12-12, commit `7f58385`:** the frame, the meta-check and the `HELPERS` entry are in; `run_selftests.py` now names 14 helpers. Red first: a reason listed with no case makes the meta-check fail. Green: `python3 -B author_reading.py selftest` exits 0; an AST check finds no import of a sibling; `run_selftests.py` names the file in its PASS line. |
| FA21 | **`listed_items(rows, candidate_ids)`** in `author_reading.py`, by `DR-FA4`: every candidate; each visible row inside the screen that has screen text or is a control; not the application and window rows, scroll bars or single-letter keyboard keys; a text label or image whose box lies inside a button folds into that button. One numbering per screen, in reading order. Each item: `number`, `candidate_id`, `text`, `kind`, `position_hint` when texts repeat, `is_candidate`. | FA20 | R | AC-FA2.4(a), (b); `DR-FA4` | **Done 2026-12-12, commit `7f58385`:** `listed_items` follows `DR-FA4`'s words; a label or image folds only into a button. Red first, on hand-made rows: a button with a label inside gives one item, not two. Then: a candidate with no text is listed; a window row and a single-letter key are not; two items with one text get position hints; numbers run 1..N with no gap. |
| FA22 | **`quote_in(quote, texts)` and `named(quote, item, items)`** in `author_reading.py`, by `DR-FA3` as tightened: white space folded, case ignored; a quote is a substring of one answer text; a number names an item only where it stands alone as a number; a screen text names an item only as whole words, and never when two listed items share it. | FA20 | R | AC-FA1.1, AC-FA1.6; §2 "Named by the person"; `DR-FA3` | **Done 2026-12-12, commit `7f58385`:** with one rule stricter than `DR-FA3`'s words, so that the red-first case holds: a screen text of fewer than three letters or digits, or of digits only, names no item by its text (`NAME_TEXT_MIN = 3`). More answers get a confirm; none gets fewer. Red first: the quote "ok, the second one" does not name an item whose text is "OK". Then: "2" names item 2 and "step 12" does not name item 1 or 2; "tap Posts" names the one item "Posts"; it names neither when two items show "Posts"; an empty quote is not in any text; a quote split across two answer texts is not in the exchange. |
| FA23 | **`check_reading`, the refusals** in `author_reading.py`. Input: the decisions with what each is offered (`form_answers`' output, passed in), the items, the cited rows' flags (avoided, tappable, failed), the exchange's answer texts, the reading. Refusals in this order: `reading_shape`, `reading_quote`, `reading_not_offered`, `reading_row`. A `pick` of a row that is not a candidate is offered where the decision is offered `typed`. | FA22 | R | AC-FA1.1, AC-FA1.2, AC-FA1.3, AC-FA4.3 | **Done 2026-12-12, commit `7f58385`:** one case per refusal reason, each with a reading written by hand. Red first: one case per reason, each a hand-written reading. Among them: a quote not in the texts; a kept word's quote not in the texts; an answer for a decision the ask does not hold; two answers for one decision; `note` when the word's note is used; `go_on` for a word with `ask_due`; a `pick` of a row not on the cited observe, of an avoided row, of an untappable row for an own word, of a failed trial for an own word; a `pick` of a non-candidate row where `typed` is offered passes, and where it is not offered refuses; a question with two question marks. |
| FA24 | **`check_reading`, the outcome** in `author_reading.py`: `ask_back` when the reading holds a question or leaves a decision open; `confirm` when `sure` is false or any answer is not a checked tap; `bound` when `sure` is true and every answer is a checked tap. The result carries each check, each pick's `named` flag and the kept words. | FA23 | R | AC-FA1.5, AC-FA3.1, AC-FA3.2, AC-FA3.3, AC-FA7.2 | **Done 2026-12-12, commit `7f58385`:** one case per outcome. Red first: a `pick` the person named, with `sure: false`, gives `confirm`, not `bound`. Then one case per row of AC-FA3.2 (`note`, `go_on`, `wrong_tap`, `back`, stop, a pick by place) gives `confirm`; a named pick with `sure: true` gives `bound`; two decisions, one named and one not, give `confirm`; one decision left open gives `ask_back`; kept words change no outcome. |
| FA25 | **`kept_proposals(proposals, …)`** in `author_reading.py`: drop a proposal with no row or several, a row AC-FA1.3 would refuse, the row refused in this exchange, and a repeat; keep at most `PROPOSALS_MAX`, in the agent's order; return the dropped ones with reasons. | FA23 | R | AC-FA4.1; `DR-FA2` | **Done 2026-12-12, commit `7f58385`:** each drop reason has a case. Red first: a proposal on an avoided row is dropped with its reason. Then: a missing row, an untappable row for an own word, the refused row and a repeat are each dropped; seven good proposals give the first five. |
| FA26 | **The signed form's reading** in `author_reading.py`: answers `accept`, `pick` and `stop` only; `pick` needs a row of the rendered list; no answer and no question is choice D; a question is an ask-back. | FA24 | R | AC-FA9.2 | **Done 2026-12-12, commit `7f58385`:** the signed form's choices A to D come from the same checks. Red first: on a signed-form ask, a reading with no answer and no question gives choice D, not `ask_back`. Then: `accept` and `stop` give `confirm`; a named `pick` with `sure: true` gives `bound` as choice B; `go_on` refuses `reading_not_offered`. |
| FA27 | **A turn in the answer store.** `author_forms.py`: `form_paths` (:65) takes a turn, with today's names for turn 1 and `.t<n>` after; `form_token` (:90), `write_answer` (:111), `bound_answer` (:137) and `set_aside` (:153) follow. | FA10 | F | AC-FA5.5; AC-IB3.4 as amended | **Done 2026-12-12, commit `7f58385`:** `form_paths` takes the turn; `latest_turn` is new. Red first: turn 2 of an ask has its own token, and a submit with turn 1's token is refused `token_mismatch`. Then: a second submit on one turn's token is refused `already_answered`; turn 1's file names are today's. |
| FA28 | **The first form.** `author_forms.py`: `render_decision_html` (:690), `_decision_html` (:627), `_marker_box` (:567), `_ANSWER_LABELS` (:458), `_DECISION_JS` (:589). One box for the ask; per decision, code-drawn buttons for `go_on`, `wrong_tap`, `back`, stop and, where it has a pick, "Accept the agent's pick"; the screenshot with a numbered marker per item; one line per item; the help line. No per-row choice, no typed box, no note choice, no note field. Headings from one tuple of fixed strings. | FA21, FA27 | F | AC-FA2.2, AC-FA2.3, AC-FA2.4, AC-FA2.5, AC-FA6.4; `DR-FA5`; AC-AS7.1, AC-AS7.2 hold | **Done 2026-12-12, commit `7f58385`:** the first form has one box, the direct answers and the item list; the old per-row choices, typed box and note field are gone. Red first: the page holds one `<textarea>` and no radio input per row. Then: each direct answer offered by `form_answers` has one button with its code-written label, and none that is not offered; "Accept the agent's pick" only where the decision has a pick; a marker and a line per item; a candidate's line says so and gives its trial result; an avoided row's line says the test says not to tap it; nothing in the list or picture is an input; item text is escaped; an item with no text is described as AC-AS7.1 says; the help line is the fixed string. |
| FA29 | **Submits and the acknowledgment.** `author_forms.py`: `decision_answer_reason` (:745) becomes `submit_reason`, for the kinds `text`, `direct` and `confirm`; `make_server` (:1008) calls it and answers an accepted submit with the acknowledgment page. | FA28 | F | AC-FA2.1, AC-FA2.3(a), (b), AC-FA6.1 | **Done 2026-12-12, commit `7f58385`:** `submit_reason` replaces `decision_answer_reason` and `ask_answer_reason`; the old cases of `_selftest_decision_answers` are replaced. Red first: a submit with a text and a direct answer is refused, and the token stays unused. Then: an empty submit is refused with the fixed sentence; a direct submit needs an offered answer for every decision; a `confirm` submit is refused on a form that is not a confirm form; an accepted text submit's page says it was saved, the local time, and that the agent reads it when the run resumes; an accepted direct submit's page says what happens next; the server stops after the accepted submit, and stays up after a refused one. |
| FA30 | **The confirm form** in `author_forms.py`: the exchange in order; per decision one code-written line (the answer's label and, for a pick, the item's text, kind and number); the reading's sentence labelled as the agent's; "Yes, do this"; the box; the direct answers; the newest turn marked; detail folded; the build time. | FA29 | F | AC-FA3.4, AC-FA6.2, AC-FA6.4 | **Done 2026-12-12, commit `7f58385`:** the confirm form. Red first: the per-decision line is built from the row and the label, and a reading whose sentence names another item does not change it. Then: each earlier answer text is shown verbatim and escaped, with one line under it; exactly one box; "Yes, do this" present; the agent's sentence carries the agent label; headings are a subset of the fixed tuple. |
| FA31 | **The ask-back form** in `author_forms.py`: the exchange; the question labelled as the agent's, escaped and never truncated; each kept proposal as one line (item number, text, kind, the confidence word, the reason); no button per proposal; the box; the direct answers. A code-written variant names the failed check. | FA29 | F | AC-FA4.2, AC-FA1.4, AC-FA6.2, AC-FA6.4 | **Done 2026-12-12, commit `7f58385`:** the ask-back form, the agent's and the code-written one. Red first: a proposal line holds no input element. Then: a 600-character question is shown whole; a question with markup is escaped; the code-written variant shows the fixed line for each of the four refusal reasons; exactly one box. |
| FA32 | **The signed form with the same parts.** `author_forms.py`: `render_ask_html` (:343), `ask_answer_reason` (:196), `_ask_fields` (:207). Buttons A (accept the proposal) and C (stop); the box; the picture and the items. | FA28 | F | AC-FA9.2 (`S5`) | **Done 2026-12-12, commit `7f58385`:** the signed form is drawn with the same parts; `_ask_fields` is gone because `submit_reason` builds what is stored. Red first: the signed form shows the cited screenshot with markers. Then: A and C bind as today, with today's record fields; a submit that names B or D directly is refused; a text submit is accepted. |
| FA33 | **The request and the status.** `author_observe_act.py`: `_decision_request` (:2887) and the signed path of `ask_open` (:3039–3080) add `items` and the direct answers to the request; `_ask_state` (:3083), `ask_status` (:3184) and `ask_status_input` (:3190) report `to_read` with the exchange, the answer text and the items when the latest submit is a text with no accepted reading; a direct submit binds as today; a confirm submit binds the answers stored in that form's request. | FA26, FA29, FA30 | H | AC-FA2.3(a), AC-FA3.4(a), (b), AC-FA5.2, AC-FA8.1 | **Done 2026-12-12, commit `7f58385`:** `to_read` is reported by `ask-status`, `ask-status --input` and, as `answer_unread`, by `resume`. An answer file with no `kind` is read as a direct answer. Red first: after a text submit, `ask-status` prints `to_read`, not `answered`. Then: with no submit on the latest form it prints `pending`; a direct submit gives `answered` with today's `ask_answer` fields plus `bound_by: "direct"`; a confirm submit gives `answered` with the stored answers and `confirmed: true`; a text on a confirm form drops the stored reading and gives `to_read`; `--input` gives the same statuses. |
| FA34 | **`read-answer`.** `author_observe_act.py`, `main` (:4587): `read-answer --run-dir --ask-id --reading -`. It refuses `not_to_read` unless the status is `to_read`; runs `check_reading`; appends the `reading` record; on `bound` applies the answers through `_decision_answered` (:3127); on `confirm` or `ask_back` writes the next turn's request and token and starts its form; on a refusal returns the reason and, after `READ_TRIES` refusals for one answer text, opens the code-written ask-back. A confirmed stop ends the run as AC-AS6.7 says. | FA25, FA31, FA33 | H | AC-FA1.4, AC-FA3.3, AC-FA3.5, AC-FA4.4, AC-FA5.5; `DR-FA1` | **Done 2026-12-12, commit `7f58385`:** the code was written before its test; the test was then shown to fail with the quote check switched off, and with the `reading` line left out. Red first: a reading that fails the quote check binds nothing and appends a `reading` record with the reason. Then, each with a fake form starter: a `bound` outcome writes one `ask_answer` with `read: true`; a `confirm` outcome starts turn 2's form and binds nothing; an `ask_back` outcome the same; a second refused reading for one text opens the code-written ask-back, and a third call is refused; four rounds on one ask work; the reading arrives on stdin, and argv holds no text; a confirmed stop writes `ask_stopped:`. |
| FA35 | **The paused refusal.** `author_observe_act.py`: `run_observe` (:767), `run_act` (:1477) and the other commands that touch the device refuse `paused` while `pause-state.json` names an open ask. `resume`, `ask-status`, `ask-wait`, `read-answer` and `pause` are not refused. No line is appended. The check reads `pause-state.json` only, so a run folder without one behaves as today. | FA10 | H | AC-FA5.1 | **Done 2026-12-12, commit `7f58385`:** `observe`, `act` and `ask-open` refuse `paused`; older selftests that acted after an answer with no resume now end the pause first. Red first: on a paused fixture, `act` exits with `paused` and the fake device saw no call. Then: `observe` the same; `author-steps.jsonl` is byte-same after both; after `resume` removes the file, both run. |
| FA36 | **Records.** `author_observe_act.py`: an `ask_text` line when a text turn is first read; the `reading` line of `FA34`; on the binding `ask_answer`, `bound_by`, `read` or `confirmed`, `exchange` (each text with its turn), `kept`, and the reading's sentence as the exchange's last line. `_decision_answered` (:3127) gains the fields; `_answer_record` (:1425) keeps its signature and today's fields, because `conformance.py` calls it. | FA34 | H | AC-FA7.1, AC-FA7.2, AC-FA6.3 | **Done 2026-12-12, commit `7f58385`:** the lines were written with `FA33` and `FA34`; the test was shown to fail with the `ask_text` line left out. The `note` and `typed` fields of `ask_answer` are gone. Red first: an ask with two text turns has two `ask_text` lines and one `ask_answer` line. Then: `author_walk.fold` over the lines gives the same state as for a form pick of the same row; kept words are recorded verbatim with their kind and change no walk state; a kept word whose quote is not in the texts was refused at `FA23`. |
| FA37 | **The review.** `author_observe_act.py`: `_review_request` (:4038), `_answered_asks` (:2033), `_review_locks` (:3938). `author_forms.py`: `_ask_html` (:938), `_lock_html` (:867). For a lock from an exchange: the agent's pick and reasoning, the answer texts, the reading's sentence, and how it was bound. The run's kept words, once. | FA36 | H | AC-FA7.3 | **Done 2026-12-12, commit `7f58385`:** the review shows the exchange on the lock and on the ask, and the kept words once. Red first: the review item of a lock bound by a confirm shows the answer text and "confirmed". Then: a checked tap and a direct answer each show their own label; kept words appear once for the run; everything is escaped; a lock from a trial shows none of this. |
| FA38 | **One fixture run, end to end, offline.** A synthetic run folder: `ask-open`; a text submit; `to_read`; `read-answer` with a hand-written reading that needs a confirm; the confirm submit; `answered`; `resume` on a fake device. A second pass with a named pick binds at once. | FA35, FA37 | H | AC-FA5.4, AC-FA9.1 | **Done 2026-12-12, commit `7f58385`:** `_selftest_free_text_run`; the test was shown to fail with the name check switched off. Red first: the second pass ends `answered` with no confirm form written. Then: `author_walk.fold` over each pass's lines gives the same locks, due words and settled words as a form pick of the same row gives today; `conformance.py` passes unchanged; the walk's locks hold the row with source `person`; the fake device saw no call before `resume`. |
| FA39 | **Wave 1 gate.** | FA20–FA38 | — | AC-FA9.1, AC-FA9.3 | **Done 2026-12-12, commit `7f58385`:** all six commands exit 0 (`run_selftests.py` names 14 helpers; `conformance.py`: 28 tests; the app's `npm test`: 143 pass), and the `git diff` over the rules folder, `author_walk.py` and `tooling/ldatm-authoring-skill/` is empty. `run_selftests.py`, `conformance.py`, `author_walk.py selftest`, the check gate and `okf_lint.py` exit 0; the app's `npm test` still passes; the two `git diff` lines of the hard limits are empty. |

---

## Wave 2 — arm C

Every Wave 2 task depends on `FA11`, `FA12` and `FA39`. Load `cas-guard` and `cas-build` first; SDK facts come from the docs mirror. `FA41` and `FA42` can run side by side; `FA43` needs both; `FA44` needs `FA43`; `FA45` can run beside them.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| FA41 | **The tool `read_answer`.** `src/tools.ts`: the name beside `TOOL_NAMES` (:64), its description in `TOOL_DESCRIPTIONS` (:93), its handler, which spawns `read-answer` with the reading on stdin and returns the helper's result. `src/tools-sdk.ts`: its zod shape (AC-FA8.2), registered in `buildAuthorTools` (:238). | FA12 | T | AC-FA8.2, AC-FA8.4 | Red first, in a new `test/read.test.ts` with a fake helper: the handler passes the reading on stdin and nothing of it on argv. Then: a reading with an unknown field or a wrong type is refused by the schema; the handler returns each of the four outcomes as the helper gave it; it writes no file. `test/tools-sdk.test.ts` covers the shape. **Done 2026-12-12:** red first shown (`0 !== 1`: "not one of the seven tools"), then green. The tool is registered in both segments, eighth and last; the closed-set guards decide where it runs (`FA43`). `question`, `kept` and `proposals` are optional in the zod shape; the helper's check is the one that binds. One test case was replaced, not deleted: "the registered tool names are the six…" is now "…the eight, `read_answer` last…". |
| FA42 | **`to_read` in the gate and the `ask` handler.** `src/tools-sdk.ts` `askDeferGate` (:187): `to_read` allows. `src/tools.ts` `ask` handler (:238) and `readAskState` (:159): on `to_read` the result is the exchange, the answer text and the items, under a fixed heading that marks them as the person's words. | FA12 | T | AC-FA5.3(a), AC-FA8.1 | Red first, in `test/ask.test.ts`: the gate allows on `to_read`. Then: `pending` still defers; an unknown status still throws; the handler's `to_read` result holds the text verbatim and the fixed heading; `answered` and `stopped` are as today. **Done 2026-12-12:** red first shown (the gate gave `defer`, not `allow`), then green. A `to_read` state with no text or no ask id is refused as "did not arrive whole". The app reads no field named `note` or `typed` (Wave 1's point 8). |
| FA43 | **The read segment's options.** `src/options.ts`: `readOptions`, with `permissionMode: "dontAsk"`, `allowedTools` holding `read_answer` only, the closed-set guard limited to `ask` and `read_answer`, the ask gate, both hooks with `onFailure: "block"`, `maxTurns` the smaller of `READ_TURN_CAP` and what is left, the run's model, the remaining spend, `resume`, and the skip variable. In `authorOptions` (:136) the device segment's closed set does not hold `read_answer`. `src/guard-probe.ts` gains the read-segment cases. | FA41, FA42 | T | AC-FA5.1, AC-FA5.3(c), AC-FA5.6, AC-FA5.7 | Red first, in `test/options.test.ts`: `readOptions` allows no device tool. Then the guard probe prints and checks: in a read segment `observe`, `act`, `write_plan`, `stamp`, `lint` and `finalize` are denied and `read_answer` is allowed; in a device segment `read_answer` is denied; a gate whose store throws blocks; the model is the run's. The probe exits 0. **Done 2026-12-12:** red first shown (a stub `readOptions` gave the device tools), then green. `READ_TURN_CAP = 6`. The probe exits 0 with 60 checks, 24 of them new. |
| FA44 | **The runner's read segment.** `src/runner.ts`: `prepareResume` (:475) and `runAuthor` (:152). On `pending`: stay paused, no model call. On `to_read`: check the caps; run one `query` with `readOptions` and the `resume-read.md` prompt; record spend, turns and the session id through the helper's `pause`, as `repause` (:456) does, keeping `deferred_tool_use`; read `ask-status` again; `answered` goes on to today's device resume; `pending` or `to_read` exits `PAUSED_EXIT`; `stopped` exits 3. A deferred `ask` inside a read segment does not call `ask-open`. Any result other than `success` leaves the run paused. When a reading bound at once, the runner prints the reading's sentence. | FA43 | T | AC-FA5.2, AC-FA5.3, AC-FA5.4, AC-FA5.5, AC-FA5.6, AC-FA6.3 | Red first, in `test/runner.test.ts` with a fake `query` and a fake helper: on `to_read` the helper's `resume` is not called before the read segment ends. Then one case per branch: `pending` makes no `query` call; a bound reading goes on to the device segment in the same process and prints the sentence; a confirm exits 5 with no device call; a read segment that sends no reading exits 5; `error_max_turns` in a read segment exits 5, never 0; no cap left makes no `query` call; spend and turns of the read segment count toward the caps; `pause-state.json` keeps `deferred_tool_use`. **Done 2026-12-12:** red first shown (`0 !== 2`: no read segment ran), then green, with 12 cases. The other 11 were written after the code; five key checks were then switched off one at a time, and each made at least one case fail. **The helper changed for this task, at the owner's word** ("Fix the helper here (Recommended)", recorded in the policy file's §5): `pause` in `author_observe_act.py` dropped `deferred_tool_use` on a second pause, so the next `--resume` was refused. It now keeps the first one when a later pause on the same ask passes none; red first shown in the helper's selftest, and one case here runs the real `pause`. Beyond the cell: a read segment whose result is not `success` exits 5 even when the reading bound (the next `--resume` goes on); a failed `pause` after a read segment is a runner error, exit 1, as in `repause`; `agent-session.json` gets `ended_by: "read_segment"` when the run stays paused after one. |
| FA45 | **The prompts.** `prompts/resume-read.md` (new): fixed, one slot, the paused call's id; it tells the agent to call `ask` again with the same input, then `read_answer`, and holds the reading rules of AC-FA8.3. `prompts/author-system.md` line 17 and `TOOL_DESCRIPTIONS.ask`: no typed text and no note choice. `src/runner.ts`: a loader beside `recallPrompt` (:554). | FA12 | P | AC-FA8.3 | Red first, in `test/prompt.test.ts`: the file holds its slot exactly once. Then: each of the six required sentences of AC-FA8.3 is present; the system prompt no longer says "A note binds nothing" or names typed text; the prompt never holds an answer text. **Done 2026-12-12:** red first shown (no such file), then green. "Typed text" still stands in the system prompt where it means the step's own text for `act`; the test looks for the person's typed answer only. |
| FA46 | **Wave 2 gate.** | FA41–FA45 | — | AC-FA9.1, AC-FA9.3 | `npm run typecheck` and `npm test` exit 0; the guard probe exits 0; `cas_ap_check.mjs` and `cas_guard_check.mjs` do not exit 2 and show no error in the touched code; Wave 1's gates still pass. The report follows `cas-guard`'s exit format, with the live run marked not run. **Done 2026-12-12, commit `d1c9255`:** typecheck exit 0; `npm test` exit 0 (171 pass, 0 fail; 143 before); the guard probe exit 0 (60 pass); `cas_ap_check.mjs` exit 0 (0 findings, 1 info, as before); `cas_guard_check.mjs` exit 0 (0 errors, 0 warnings). Wave 1's gates, run after the helper change: `run_selftests.py` exit 0 (14 helpers); `conformance.py` exit 0 (28 tests); `author_walk.py selftest` exit 0; the check gate exit 0 (11 families, 0 drifted); `okf_lint.py` exit 0. The `git diff` over the rules folder, `author_walk.py` and `tooling/ldatm-authoring-skill/` is empty. The exit block is in the policy file, under the change of 2026-12-12. Status: provisional, because no live run was made. |

---

## Wave 3 — the skill text and the live run

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| FA50 | **The skill text.** `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`: "When to ask" (:195), "Waiting for an answer" (:269) and "Helper refusals that mean ask or stop" (:304). The ask text of `FA45`, and `read-answer` for an agent that calls the helper itself. | FA46 | S | AC-FA8.3 | The three sections name no typed text and no note choice, and name `to_read`, `read-answer` and `paused`. The check gate exits 0 with no drift. **Done 2026-12-12, commit `321809b`:** red first shown with a check script kept outside Git (24 failures before the edit, 0 after). "When to ask" gains the app's ask sentences. "Waiting for an answer" gains a `to_read` step and a part "Reading an answer text": call no device command, read `text`, `exchange` and `items`, send one reading on stdin with `read-answer`, the eight reading rules of `prompts/resume-read.md` (the six sentences of AC-FA8.3 among them), and what each outcome means. Choice D and the decision-form answer no longer name typed text or a note field. "Helper refusals" gains `paused`, `read_tries` and `not_to_read`. `skill_sync.py check` exited 2 after the edit (1 drifted); `skill_sync.py fix` wrote the two projected copies (`.claude/skills/ldatm-author/SKILL.md`, `.cursor/skills/ldatm-author/SKILL.md`); the check then exits 0 (11 families, 0 drifted). Beyond the cell: the text tells the agent to say the reading's `summary` to the person when a reading binds at once, since arms A and B have no runner to print it (AC-FA6.3). |
| FA51 | **Wave 3 gate.** Then `FA13` and, when the owner asks, `FA14`. | FA50 | — | AC-FA9.1, AC-FA9.3 | Every gate of `FA39` and `FA46` passes. **Done 2026-12-12, commit `321809b`:** typecheck exit 0; `npm test` exit 0 (171 pass, 0 fail); the app build exit 0 and the guard probe exit 0 (60 pass); `cas_ap_check.mjs` exit 0 (0 findings, 1 info, as before); `cas_guard_check.mjs` exit 0 (0 errors, 0 warnings); `run_selftests.py` exit 0 (14 helpers); `conformance.py` exit 0 (28 tests, 243.2 s); `author_walk.py selftest` exit 0; `skill_sync.py check` exit 0 (11 families, 0 drifted); `okf_lint.py` exit 0 (2 bundles, 0 warnings, 0 failures). The `git diff` over the rules folder, `author_walk.py` and `tooling/ldatm-authoring-skill/` is empty, and nothing under `_ldatm/` or `tooling/ldatm-app/` changed. Live run: not run. Status: provisional until `FA14`. |

---

## Found in Wave 1 (2026-12-12)

Wave 1's session reported these points. Points 1 and 2 go beyond the signed spec's words and wait for the owner; the rest are readings of the spec that the code now follows, recorded here so a reviewer can find them.

| # | Point | State |
|---|---|---|
| 1 | **`DR-FA3`, short texts.** The red-first case of `FA22` ("ok, the second one" must not name a button "OK") cannot hold under the whole-word rule alone: "ok" is a whole word. The code adds a stricter rule: a screen text shorter than three letters or digits names no item by its text. A marker number still names one. More answers get a confirm click; none gets fewer. | In the code. **Not in the spec; needs the owner's word.** |
| 2 | **`DR-FA3`, reply words.** "yes" can still name a button whose text is "Yes". If the agent then reads a plain "yes" as a tap on that button, and is sure, the reading binds with no click. | **Open; needs the owner's word.** |
| 3 | A quote cut from inside a word names nothing: "2" cut from "12" is not a marker number. | In the code; within `DR-FA3`. |
| 4 | `DR-FA4` only: nested rows with the same text are two items, and their shared text names neither. The proof of concept merged them. | In the code; within `DR-FA4`. |
| 5 | "The row the person refused" (AC-FA4.1) is read as: a pick shown on a confirm form that the person answered with new text. | In the code. |
| 6 | "Every other device command" (AC-FA5.1) includes `ask-open`, because a late ask reads the live screen. | In the code. |
| 7 | Choice D on the signed form binds at once, with no confirm, and records the answer text as `free_text` (spec note 4). | In the code. |
| 8 | `note` (the text field) and `typed` are gone from the `ask_answer` line and the answered result. The app does not read them by name. | In the code; `FA42` checks the app side. |
| 9 | `read-answer` exits 0 with `next: "paused"`; the paused exit code of AC-FA5.5 is the runner's (`FA44`). | In the code. |
| 10 | A reading with proposals and no question is refused `reading_shape`. A decision left open with no question gets the code-written ask-back. | In the code. |
| 11 | The confirm form's per-decision lines sit in a fold that starts open. | In the code. |
| 12 | Red first was not strict for `FA34`, `FA36` and `FA38`: their code came with `FA33`. Each test was then shown to fail with its key check switched off. | Reported, not redone. |

## Found in Wave 2 (2026-12-12)

Wave 2's session reported these points. None changes the signed spec's words. Point 1 changed the helper, at the owner's word.

| # | Point | State |
|---|---|---|
| 1 | **The helper's `pause` dropped `deferred_tool_use`** when called a second time for the same ask. The next `--resume` was then refused, and `FA44` could not keep the paused call. Today's `repause` path had the same fault. | Fixed in `author_observe_act.py`, at the owner's word ("Fix the helper here (Recommended)"). In commit `d1c9255`. |
| 2 | `read_answer` is denied, not removed, where it may not run, and the six device tools stay visible in a read segment. One server shape serves every segment. | In the code; the policy file's Gap column says so, and the owner approved it. |
| 3 | `question`, `kept` and `proposals` are optional in the app's zod shape. AC-FA8.2 lists them and does not say which are required. The helper's `reading_shape` check is the one that binds. | In the code. |
| 4 | A read segment whose result is not `success` exits 5 even when its reading bound. The next `--resume` finds `answered` and goes on. | In the code; within "any result other than `success` leaves the run paused". |
| 5 | The device segment's recall prompt says "in your last turn", though a read segment may now come between. The file's bytes are asserted, so it was left as is. | Looked at, 2026-12-13 (`FA14`): in the one device segment that followed a read segment, the agent called `ask` first, as the prompt asks. One observation; the file is unchanged. |
| 6 | On a resume, `start-record` runs after the read segment's model call. It writes nothing new on a resume. | In the code; no change. |
| 7 | Red first was not strict for 11 of the 12 `FA44` cases: the first was red before the code, the rest came after. Five key checks were then switched off one at a time, and each made at least one case fail. | Reported, not redone. |
| 8 | Live-only facts: that a second `query()` on one session in one process behaves as the first, that the session id holds across the two, and that the agent calls `ask` again as the read prompt asks. The tests use a fake `query`. | Seen live, 2026-12-13 (`FA14`): all three held in one run. See "`FA13` and `FA14` results". |

Wave 2's hand-over note for Wave 3 is outside Git: `~/Library/Application Support/Claude/side-session-notes/local_a30c6fa6-0821-40f5-a396-3f786f3b08dd/wave2-free-text-answer-handover.md`.

Wave 1's hand-over note for Wave 2, with the exact JSON shapes, is outside Git: `~/Library/Application Support/Claude/side-session-notes/local_56794464-7380-4b8d-aec1-8336a889ca2f/wave1-free-text-answer-handover.md`.

---

## Stage-4 analyze (2026-12-12)

A read-only check of the spec, the plan and this list against `.cursor/rules/architecture-principles.mdc`, with the spec, plan, ADR and this file untracked in the work tree. No code file was changed, and no device, model or network was used.

### Baseline

| Gate | Result |
|---|---|
| `python3 -B tooling/skill-sync/skill_sync.py check` | Exit 0: 11 families, 0 drifted, 0 shadow. |
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | Exit 0. The PASS line names 13 helpers, `author_walk.py` among them (R1 22, R2 3, R3 4, R4 11, R5 7, row cases 47). |
| `python3 -B docs/sdd/specs/ldatm-author-ask-on-screen.rules/conformance.py` | Exit 0: 28 tests, both modes, in 173 s. |
| `npm --prefix tooling/ldatm-app run typecheck` | Exit 0. |
| `npm --prefix tooling/ldatm-app test` | Exit 0: 143 tests, 143 pass, 0 fail, 0 skipped, with no key. It builds into the git-ignored `dist/`. |
| `cas_ap_check.mjs` on `tooling/ldatm-app` | Exit 0: 0 findings, 1 info (`src/runner.ts:639`, options built where the checker cannot see them), 0 stale rules. |
| `cas_guard_check.mjs` on `tooling/ldatm-app` | Exit 0: 0 errors, 0 warnings. |
| `python3 -B .claude/skills/okf-curator/scripts/okf_lint.py` | Exit 0 with the spec, the plan, ADR 0024 and this file in the tree: 2 bundles, 0 warnings, 0 failures. |
| SDK and mirror | Installed `@anthropic-ai/claude-agent-sdk` 0.3.337. Mirror `docs/reference/claude-agent-sdk`, retrieved 2026-12-09 (3 days old; the limit is 30). `onFailure: "block"` needs 0.3.317: met. |

### Grounding

Every path and name the tasks cite was found by a script on 2026-12-12, at the lines given, unless marked new.

| Reference | Found |
|---|---|
| `author_forms.py`: `form_paths` 65, `form_token` 90, `write_answer` 111, `bound_answer` 137, `set_aside` 153, `ask_answer_reason` 196, `_ask_fields` 207, `render_ask_html` 343, `_ANSWER_LABELS` 458, `_marker_box` 567, `_DECISION_JS` 589, `_decision_html` 627, `render_decision_html` 690, `decision_answer_reason` 745, `_lock_html` 867, `_ask_html` 938, `make_server` 1008, `_selftest_decision_answers` 1718 | Present. |
| `author_observe_act.py`: `run_observe` 767, `_answer_record` 1425, `run_act` 1477, `_answered_asks` 2033, `_decision_request` 2887, `ask_open` 3011, `_ask_state` 3083, `_decision_answered` 3127, `ask_status` 3184, `ask_status_input` 3190, `pause` 3290, `resume` 3587, `_review_locks` 3938, `_review_request` 4038, `main` 4587, `_selftest_decision_answered` 9563 | Present. `read-answer`: new (`FA34`). |
| `author_walk.py`: `offered` 1150, `form_answers` 1185, `answer` 1427, `fold` 1852 | Present, and not edited. `fold` skips a phase it does not know (read at 1852–1900), so `ask_text` and `reading` lines change no state. |
| `author_stamp.py`: `rows_matching` 589 | Present. It is where today's typed match lives; the Checklist's AC-FA1.6 row names it. |
| `run_selftests.py`: `HELPERS` 12 (13 helpers) | Present. |
| The rules folder: `conformance.py` (modes `states`, `lines`, `both`) | Present, and not edited. It imports `author_observe_act` and calls `_answer_record`, `run_observe`, `_walk_state`, `_walk_engage`, `_walk_finalize`, `_act_observe`, `_rebuild`, `_stamp`, `enforce_breaker`, `append`, `_append_jsonl` and `_read_jsonl`. **So `FA35` and `FA36` keep those names, their signatures and the fields they write.** It writes no `pause-state.json`, so the paused refusal does not reach it. |
| App: `src/tools.ts` (`TOOL_NAMES` 64, `ALLOWED_TOOL_NAMES` 68, `TOOL_DESCRIPTIONS` 83, `readAskState` 159); `src/tools-sdk.ts` (`askDeferGate` 187, `buildAuthorTools` 238); `src/options.ts` (`TURN_CAP` 41, `SKIP_DEFERRED_ON_RESUME` 63, `closedSetGuard` 77, `authorOptions` 136); `src/runner.ts` (`PAUSED_EXIT` 31, `runAuthor` 152, `repause` 457, `prepareResume` 475, `recallPrompt` 554); `src/guard-probe.ts`; `prompts/author-system.md`, `prompts/resume-recall.md`; tests `ask`, `runner`, `options`, `tools-sdk`, `prompt` | Present. |
| Skill: `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md` sections "When to ask" (195), "Waiting for an answer" (269), "Helper refusals that mean ask or stop" (304) | Present. |
| Policy file `docs/sdd/plans/ldatm-author-intent-binding.permission-policy.md`; checkers `.claude/skills/cas-build/scripts/cas_ap_check.mjs`, `.claude/skills/cas-guard/scripts/cas_guard_check.mjs` | Present. |
| New files | `author_reading.py` (`FA20`), `prompts/resume-read.md` (`FA45`), `test/read.test.ts` (`FA41`). Names the plan does not fix are proposed: `listed_items`, `quote_in`, `named`, `check_reading`, `kept_proposals`, `submit_reason`, `readOptions`, `READ_TURN_CAP`. |
| Dependencies | None new. |
| Not grounded offline | That a second `query()` on one session in one process behaves as the first, and that the session id holds across them. The mirror's `sessions.md` ("Resume by ID") says a resumed session picks up with full context; it does not speak of two resumes in one process. `FA14` checks it live. |

### Cross-check

| Check | Result |
|---|---|
| Spec ↔ plan | Each plan step names its criteria. The four notes of plan §12 are in the spec's text and change log. |
| Plan ↔ tasks | Plan steps 1.1–1.13 are `FA20`–`FA39`; 2.0–2.6 are `FA12`, `FA41`–`FA46`; 3.1–3.3 are `FA50`, `FA13`, `FA14`. Every seam of plan §10 has a gate: TASKS-OK (`FA10`), ADR 0024 (`FA11`), the policy rows (`FA12`), the eval version (`FA13`), the live run (`FA14`). The spec notes were approved at PLAN-OK. |
| Tasks ↔ constitution | As plan §13. `author_reading.py` imports no sibling (`FA20`'s AST check). The app reaches the helper by CLI with free text on stdin (`FA41`). The walk and the rules folder are closed (hard limits). |
| Zero-coverage criteria | **None.** A script found each of the 42 criterion ids of spec §4 (AC-FA1.1 to AC-FA9.3) and `DR-FA1` to `DR-FA5` in at least one task or Checklist cell. |
| Conflicts with the plan | One addition: `FA38`, an end-to-end fixture run, which the plan's step 1.13 implies but does not name. |
| Ask-first leakage | No code task runs before `FA10`. `FA41`–`FA45` wait on `FA11` and `FA12`. Only `FA14` touches a device or a model. |
| Signed text edited | The free-text spec was edited on 2026-12-12 for the four notes, on the owner's "Plan ok". The ask-on-screen spec, the intent-binding spec, the model files and the approved policy file are not edited. |

**Open items, answered at TASKS-OK 2026-12-12:** the owner took each recommendation ("Approve both").
1. **The form's help line** (AC-FA2.5) is a fixed string that `DR-FA5` does not list. Recommendation: "Answer in your own words. You can name an item by its number, its text or where it is." `FA28` asserts this string.
2. **ADR 0024** is filed Proposed with this list. Recommendation: accept it together with TASKS-OK, as ADR 0023 was, so Wave 2 is not held up later. The policy rows (`FA12`) still get their own approval at the start of Wave 2.
3. **Old selftests of the typed box and the note field** (`_selftest_decision_answers` in `author_forms.py`, parts of `_selftest_decision_answered`) test a form that no longer exists. Recommendation: each is replaced by the matching case of `FA29`, `FA33` or `FA34`, never just deleted; the wave report lists each replaced case.

---

## Phase 4 — Convergence (2026-12-12)

Stage 9 of the review of Waves 1 to 3. Three reviewers each read one commit as committed (`7f58385`, `d1c9255`, `321809b`) against the spec and this list. This section sorts their 25 findings. It is append-only: no task above is rewritten, and no code was changed while sorting. The findings, with the reviewers' proofs, are outside Git: `~/Library/Application Support/Claude/side-session-notes/local_1cad5b53-d2d9-4286-bfa8-bacd3f1b6380/free-text-answer-review-findings.md`. A source-ref below, such as `R1.2`, is that file's finding number: wave, then finding.

The gap types are `missing` (planned, not built), `partial` (built, criterion not met), `contradicts` (the code and the law disagree, or two parts of the law do; a spec problem, so it goes to `sdd-replan`) and `unrequested` (built, not in the spec). No finding is `missing` or `unrequested`.

Line numbers are at the wave's own commit and drift; each row names its function. "Before `FA14`" in the last column is a suggested order, not a decision: it marks what a person or the caps would meet in the first live run. The owner may move any row.

This is round 1. No ceiling on rounds has been agreed. Proposed: after round 2 the owner reviews before any round 3.

### Routes to `sdd-replan` (the owner's word first; no code task yet)

| Id | Source-ref | Gap-type | The disagreement | What the owner decides |
|----|-----------|----------|------------------|------------------------|
| FA60 | `R1.1` (important) | `contradicts` | AC-FA1.1 and `DR-FA3` accept a quote from any answer text of the exchange. §2 says a reading is of the latest answer text, and AC-FA3.4(b) says the earlier reading is dropped when the person answers a confirm form in words. So a pick the person just refused binds with no click when the agent quotes the older text (`read_answer`, `author_observe_act.py:3446`; `check_reading`, `author_reading.py:389`). Shown on the committed module: the texts "maybe number 2", then "no, not that one", with the quote "number 2" and `sure: true`, give `bound`. | Whether a checked tap needs its quote in the latest answer text, or whether a row the person refused in this exchange (`_refused_rows`) can never bind without a confirm, or both. Either way more answers get a confirm and none gets fewer. |
| FA61 | `R1.6` | `contradicts` | `DR-FA3` lets a quote that holds a longer item's text also name the item with the shorter text: "Blog Posts" names "Posts" (`named`, `author_reading.py:128`). Only equal texts cancel each other. | Whether a text that is part of another listed item's text names its item only when the quote does not hold the longer text. This joins points 1 and 2 of "Found in Wave 1", which also wait for the owner's word on `DR-FA3`. |
| FA62 | `R2.5` | `contradicts` | The approved policy row for the six denied tools says "Three layers". `write_plan`, `stamp`, `lint` and `finalize` have two: the helper's `paused` refusal covers `observe`, `act` and `ask-open` only (`_paused_on_ask`). | Whether the row's words change to say two layers for those four tools, or the helper also refuses them while an ask is open. The policy file is owner-approved, so its words change only at the owner's word. |

### Fix tasks (route: `sdd-implement`, red first, as the tasks above)

Every fix task depends on `FA51`. Lane `H` is the helper, lane `T` the app, lane `S` the skill text and the prompts. A task that changes a prompt file or the skill text must land before `FA13`, so the one eval version holds it.

| Id | Source-ref | Gap-type | Task / file-level touchpoint | Lane | EARS | Pass/fail | Order |
|----|-----------|----------|------------------------------|------|------|-----------|-------|
| FA63 | `R1.2` (important) | `partial` | **A marker number stands alone in the person's text, not only in the quote.** `author_reading.py`: `quote_stands` (:83) and `_number_alone` (:93). The joiner rule (`. , - / :` next to a digit) is applied at the quote's ends in the answer text. | H | `DR-FA3`; AC-FA3.3; `FA22` | Red first: with the answer text "wait 2.5 seconds, then pick whatever is right", a pick of item 2 with the quote "2" and `sure: true` gives `confirm`, not `bound`. Then: "1" cut from "items 1-2", from "1:30" and "2" from "2/3" name nothing; the quote "number 2" from "number 2 please" still binds; "2." at the end of a sentence still names item 2. | Before `FA14` |
| FA64 | `R1.3` | `partial` | **Proposals on the signed form are checked with the signed form's row check.** `author_reading.py`: `kept_proposals` (:414) takes `signed` and passes it to `_row_reason`. `author_observe_act.py`: `read_answer` (:3393) passes it. | H | AC-FA4.1, AC-FA9.2; `FA25` | Red first: on a signed-form ask, a reading with a question and one proposal for a listed item keeps the proposal, and the ask-back request holds it. Then: a proposal for a row that is not on the rendered list is dropped `row_unknown`; the decision-form cases of `FA25` pass unchanged. | Before `FA14` |
| FA65 | `R1.4` | `partial` | **A pressed button can be un-pressed, and a text send carries no button.** `author_forms.py`: the form script (`_ASK_JS`, `send` at :601). A second press on the pressed button clears it; "Send" with text in the box sends the text alone. | H | AC-FA2.2, AC-FA2.3(b) | Red first, with the form's script run under Node against a small DOM stub (no new dependency; the review's `stub.js` shows the way): after "Use the box or a button, not both.", a send of the text alone is accepted. Then: with two decisions, a button for one and words for the rest still refuses `mixed`, and un-pressing lets the text go; "Yes, do this" behaves the same. Say in the report where the check lives, since the helper's selftests run no script today. | Before `FA14` |
| FA66 | `R1.5` | `partial` | **The code-written ask-back does not say that every check passed.** `author_forms.py`: `_account_html` (:899) and `_checks_line` (:867). On an ask-back whose `code_reason` is a refusal reason, the fold names the failed check, or shows no check line. | H | AC-FA1.4, AC-FA6.4 | Red first: the page rendered from the request that two `reading_quote` refusals wrote does not hold "every quote is in your own words". Then: a confirm form still shows the fixed check line; the fixed strings stay a subset of `HEADINGS` and `CODE_LINES`. | Before `FA14` |
| FA67 | `R1.7` | `partial` | **The review shows a reading's sentence only on a lock that reading bound.** `author_observe_act.py`: `_lock_exchange` (:4263). A lock bound by a direct answer shows the answer texts and "direct", and no dropped reading's sentence as what the agent understood. | H | AC-FA7.3; `FA37` | Red first: a confirm form answered with "Accept the agent's pick" gives a review item with `bound_by: direct` and no `summary` of the dropped reading. Then: the checked-tap and confirm cases of `FA37` pass unchanged. | Can wait |
| FA68 | `R1.8` | `partial` | **The `paused` refusal holds when `pause-state.json` cannot be read.** `author_observe_act.py`: `_paused_on_ask` (:768). A file that is there and unreadable refuses `paused`; a folder with no file behaves as today. | H | AC-FA5.1; `FA35` | Red first: with an empty `pause-state.json`, `observe` refuses `paused` and appends no line. Then: `act` and `ask-open` the same; with no file, both run; `conformance.py` passes unchanged. | Can wait |
| FA69 | `R1.9` | `partial` | **Two selftest checks that cannot fail.** `author_observe_act.py`, `_selftest_read_answer` (:10096): the object `failing` is never the starter, so `failing.started == []` proves nothing. `author_reading.py`, `uncovered` (:477): the meta-check counts a case by its tag alone. | H | AC-FA1.7; `FA20`, `FA34` | Red first: the starter check fails when the form is started although it should not be. Then: the meta-check fails for a reason or an outcome that no case's reading produced, shown by leaving one case's body out. | Can wait |
| FA70 | `R2.1` | `partial` | **A read segment that ends with no result event still counts toward the caps.** `src/runner.ts`: `readSegment` (:521, the `used` figures at :569 to :584). A segment that called the model and gave no result records at least one turn, and says so in its log line. | T | AC-FA5.6; `FA44` | Red first, in `test/runner.test.ts`: after a read segment whose query throws, the `pause` call carries more turns than the paused figure. Then: the "no result" case the same; repeated resumes on a lasting fault reach the turn cap and stop. The `Math.max` on the cost stays as is until `FA14` shows what a resumed session reports. | Can wait |
| FA71 | `R2.2` | `partial` | **`repause` keeps the paused call.** The helper's `resume` deletes `pause-state.json` before the device segment, so the fix of "Found in Wave 2" point 1 does not reach `repause` (`src/runner.ts` :456 to :474; `pause` and `resume` in `author_observe_act.py`). The runner passes the call again, or the helper keeps it; the task picks one and says why. | T, H | The policy row "Paused exit and `--resume`"; `FA44` | Red first, with the real helper: after `resume` and then `repause`, `pause-state.json` holds `deferred_tool_use`, and the next `--resume` is not refused. Then: a pause on another ask does not carry the call. Point 1 of "Found in Wave 2" then holds as written. | Can wait |
| FA72 | `R2.3` | `partial` | **A reading that bound is printed, also when its segment did not end in success.** `src/runner.ts`: `prepareResume` (:629, at :680 and :716). The sentence is printed in the segment that bound it, or on the next `--resume` that finds `answered` with a `summary` not yet printed; the paused log line says that resuming again goes on. | T | AC-FA6.3; `FA44` | Red first, in `test/runner.test.ts`: a read segment that bound and then ended `error_max_turns` exits 5, and the reading's sentence was printed once across that run and the next `--resume`. Then: a reading that bound in a segment that ended in success is printed once, as today. | Before `FA14` |
| FA73 | `R2.4` | `partial` | **An answer the form accepted can always be read.** `src/tools.ts`: `readAskState` (:191), `unreadAnswer` (:317), `capStdout` (:615). The ask state is read whole, not cut at 64 KiB. A limit on the box's text would be a new rule and needs the owner's word; this task adds none. | T | AC-FA5.3(a), AC-FA4.4 | Red first, in `test/ask.test.ts` with a fake helper: a `to_read` state of 200 KiB comes back whole under the fixed heading. Then: a state that is not JSON is still refused as "did not arrive whole". | Can wait |
| FA74 | `R2.6`, `R2.7` | `partial` | **Two app tests that do not test what they name.** `test/runner.test.ts` (:1414, in the test at :1396): the fake `pause` writes no file, so the `deferred_tool_use` check reads the fixture. `test/read.test.ts` (:92): the unknown-field check uses the strict schema, not the shape the tool registers. First find out from the docs mirror, or from a no-key test of the registered tool, what the SDK does with an unknown top-level field. | T | `FA41`, `FA44` | Red first: the `deferred_tool_use` check fails when the runner's `pause` call would drop the call. Then: the unknown-field test runs against the registered shape and states what was found; if the SDK strips the field, the cell of `FA41` is noted here as met by the helper's `reading_shape` check alone. | Can wait |
| FA75 | `R3.1`, `R3.3`, `R3.6`, `R3.7` | `partial` | **The skill text: four gaps that need no prompt change.** `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`, the three sections of `FA50`. Choice D says to run `resume` first. The `paused` entry says that the record's own `next` is `resume`, and names `answer_pending` and `answer_unread`. A `read-answer` refusal with no `next` (`request_missing`, `form_exited`, `form_start_timeout`) means send the same reading again. Choice B names `picked_row` and no longer says the person always named the row. Then `skill_sync.py fix`. | S | AC-FA5.1, AC-FA5.4, AC-FA9.2; `FA50` | Red first: the `FA50` check script, with four new lines, fails on the committed text. Then it passes; `skill_sync.py check` exits 0; the app's `npm test` passes. | Before `FA14` |
| FA76 | `R3.2`, `R3.4`, `R3.5` | `partial` | **Reading rules that the skill text and the app's read prompt both lack.** `prompts/resume-read.md` and the skill text's "How to read the answer", in the same words. A bind with no click needs the marker number or the item's screen text inside the quote. On the decision form a "yes" to the agent's pick is a `pick` of that row, and `accept` is for the signed form. What `wrong_tap` and `back` mean. First prove `R3.5` on a hand-built screen: whether a label folded into a button makes the item's `candidate_id` the wrong row to pick; if so, say which id to send, or fix `_offered`. The six sentences of AC-FA8.3 stay word for word. | S, T | AC-FA8.3 ("at least"), AC-FA1.2; `FA45`, `FA50` | Red first, in `test/prompt.test.ts`: the new sentences are absent. Then present in both files, in the same words; the six sentences of AC-FA8.3 still pass; the read prompt still holds its one slot. This changes a prompt, so it lands before `FA13`. | Before `FA13` |
| FA77 | — | — | **Phase 4 gate.** Depends on `FA63` to `FA76`, and on `FA60` to `FA62` being answered. | — | AC-FA9.1, AC-FA9.3 | Every gate of `FA51` passes. `R1.10` (a direct submit with a string position raises in `submit_reason`) is not a task here: an uncommitted edit of the ask-on-screen work in the same checkout already makes positions integers; at this gate, show that a submit with the position "0" is refused and the token stays unused. The hard-limit diff is taken against the tree as it stood when this phase began, because that tree already held another session's uncommitted edits to `conformance.py` and `author_walk.py`. | — |

### Added to the live checks of `FA14`

These are not gaps in the code as read. They can only be settled by the live run.

- `R2.8` (important if true): `maxTurns: 6` in `readOptions` assumes the SDK counts turns for each `query()` call. If it counts the resumed session's earlier turns, every read segment ends `error_max_turns` at once. Check this first.
- `R2.1`, second half: whether `total_cost_usd` on a resumed session carries on from the earlier segments. If it starts from zero, `Math.max(event.total_cost_usd, paused.spentUsd)` drops a read segment's cost.
- Points 5 and 8 of "Found in Wave 2" stay on this list.

### Order

`FA13` now waits for `FA75` and `FA76`, because they change the skill text and a prompt. `FA14` waits for `FA13` as before. The suggested minimum before the live run is `FA60` answered, then `FA63` to `FA66`, `FA72`, `FA75` and `FA76`.

### Replan, 2026-12-12: `FA60` answered

Asked "For FA60, should a no-click bind need both: the quote in the latest answer, and a row not refused?", the owner answered **"Both rules"**. The spec changed first, as a replan must: its change log has the row, with the owner's words. In short:

- §2 "Named by the person": the quote must be found in the latest answer text of the exchange.
- §2 gains "Refused row": a row that a confirm form of this exchange showed as a `pick`, when the person answered that form with a new answer text and not with "Yes, do this". This is point 5 of "Found in Wave 1", now in the spec's words.
- §2 "Checked tap": a `pick` whose row passes AC-FA1.3, is named by the person, and is not a refused row.
- AC-FA3.2 and `DR-FA3` say the same.
- AC-FA1.1 is unchanged: a quote from any answer text of the exchange still passes the quote check. Only the tie between the person's words and a row is narrowed. More readings get a confirm; none gets fewer.

`FA60` is closed by this answer. `FA61` and `FA62` still wait for the owner's word. The code does not yet meet the amended words, so one fix task is added:

| Id | Source-ref | Gap-type | Task / file-level touchpoint | Lane | EARS | Pass/fail | Order |
|----|-----------|----------|------------------------------|------|------|-----------|-------|
| FA78 | `R1.1` (important); `FA60` | `partial` | **A checked tap needs the person's latest words, and never a refused row.** `author_reading.py`: `check_reading` (:343) takes the latest answer text and the refused rows; the name check (`quote_stands`, `named`, at :389) reads the latest text only; a `pick` of a refused row is never named. `author_observe_act.py`: `read_answer` (:3393) passes the exchange's last text and `_refused_rows` (:3360), which today feeds the proposals only. The quote check (`quote_in`) still reads every answer text. Do it with `FA63`, which changes the same name check. | H | §2 "Named by the person", "Refused row", "Checked tap"; AC-FA3.2, AC-FA3.3; `DR-FA3` as amended | Red first: with the answer texts "maybe number 2" and then "no, not that one", a pick of item 2 with the quote "number 2" and `sure: true` gives `confirm`, not `bound`, and its `named` flag is false. Then: after a confirm form that showed item 2 was answered with the text "not number 2", the same pick gives `confirm` (a refused row); a pick of another item that the latest text names binds at once; a quote from an older text still passes the quote check, so the reading is not refused `reading_quote`; kept words may still quote an older text; the signed form follows the same rule; the cases of `FA22`, `FA24` and `FA38` pass, changed only where they quoted an older text. | Before `FA14` |

`FA77`, the gate, now also depends on `FA78`. The suggested minimum before the live run becomes: `FA63` to `FA66`, `FA72`, `FA75`, `FA76` and `FA78`.

### Replan, 2026-12-12: `FA61` answered

Asked "For FA61, should a quote of "Blog Posts" stop naming the item "Posts"?", the owner answered **"Yes, tighten it"**. The spec changed first: its change log has the row, with the owner's words, and `DR-FA3` gains one sentence: a screen text found in the quote only inside another listed item's longer screen text does not name its own item; the longer text names the longer item. More readings get a confirm; none gets fewer.

`FA61` is closed by this answer. The answer covers this one rule only. Points 1 and 2 of "Found in Wave 1" (a screen text under three letters or digits names no item; a reply word such as "yes" can name a button "Yes") are other `DR-FA3` questions and still wait for the owner's word. `FA62` still waits too.

| Id | Source-ref | Gap-type | Task / file-level touchpoint | Lane | EARS | Pass/fail | Order |
|----|-----------|----------|------------------------------|------|------|-----------|-------|
| FA79 | `R1.6`; `FA61` | `partial` | **A text inside a longer item's text does not name the shorter item.** `author_reading.py`: `named` (:128). A place where the item's text stands in the quote does not count when it lies inside a place where another listed item's longer text stands as whole words. An item's texts are its own and its folded labels' (`item_texts`), on both sides. Do it with `FA63` and `FA78`, which change the same name check. | H | `DR-FA3` as amended; AC-FA3.2, AC-FA3.3; `FA22` | Red first: with the items 1 "Posts" and 2 "Blog Posts" and the answer text "tap Blog Posts", a pick of item 1 with the quote "Blog Posts" and `sure: true` gives `confirm`, not `bound`. Then: a pick of item 2 with that quote binds; with the answer text "tap Posts", a pick of item 1 binds; a quote that holds "Posts" on its own and also "Blog Posts" names both items; "Save" and "Save draft" behave the same; a marker number still names item 1; a text that two items share still names neither. | Before `FA14` |

`FA77`, the gate, now also depends on `FA79`. The suggested minimum before the live run becomes: `FA63` to `FA66`, `FA72`, `FA75`, `FA76`, `FA78` and `FA79`.

### Replan, 2026-12-12: `FA62` answered and done

Asked "For FA62, should the policy row's words change, or the helper refuse the four tools too?", the owner answered **"Change the words"**. This is a change of words only, so it is done here and has no fix task:

- In [`ldatm-author-intent-binding.permission-policy.md`](ldatm-author-intent-binding.permission-policy.md), the row "The six other tools …, in a read segment" now says in its Gap column: three layers for `observe` and `act`; two for `write_plan`, `stamp`, `lint` and `finalize`, which the helper's `paused` refusal does not cover.
- The file's §5 holds the record, with the owner's words and the exit checks. Typecheck, `cas_ap_check.mjs` and `cas_guard_check.mjs` exit 0. No code changed, so the guard probe was not run again. The policy file's edit is not committed.
- The row's decision, mechanism and guarantee, and every other row, are unchanged. A helper refusal for the four tools is not built; it stays a hardening idea, not a task.

`FA60`, `FA61` and `FA62` are now all answered. `FA77`, the gate, waits only for the fix tasks.

### Note, 2026-12-12: commit `6b00475` landed while this phase was written

Another session committed the review fixes of the ask-on-screen work as `6b00475`, on the same branch, after commit `321809b`. It changes the helper, the app, the skill text, `conformance.py` and `author_walk.py`. For this phase that means:

- The three reviews read the commits `7f58385`, `d1c9255` and `321809b`. Before a fix task starts, check its finding against the code as it stands now. The line numbers in the fix tasks are older than `6b00475`; the function names hold.
- `R1.10` is in that commit: `submit_reason` in `author_forms.py` now takes integer positions only. `FA77` still shows the refusal at the gate.
- The hard-limit diff of `FA77` is taken against `6b00475`, not against an uncommitted tree: the fix tasks add no change to the rules folder, `author_walk.py` or `tooling/ldatm-authoring-skill/` beyond that commit.
- The checkout no longer holds another session's uncommitted code edits, so the helper fixes can start in it.

### Phase 4 results, 2026-12-12: the fix tasks are done, and gate `FA77` passed

The owner said "Start the fixes". Every fix task was done red first: the new check was shown to fail, then the code was changed, then the check passed. Nothing is committed. No simulator, no model call and no network was used.

| Task | Result | Where the check lives |
|---|---|---|
| FA63 | **Done.** A marker number names an item only where it stands alone in the person's answer text. What stands next to the number is read from the answer text, not from the quote. Red: the quote "2" cut from "wait 2.5 seconds…" gave `bound`. Now `confirm`. "1" from "items 1-2", "1:30", "2" from "2/3" and from "2,5" name nothing. "number 2" from "number 2 please", "2." at a sentence's end and "1," still bind. | `author_reading.py`, case "FA63 a number stands alone in the person's text" |
| FA78 | **Done.** `check_reading` takes the refused rows, and reads names from the latest answer text only. `read_answer` passes both. The quote check still reads every answer text. Red: the texts "maybe number 1", then "no, not that one", with the quote "number 1", gave `bound`. Now `confirm`, `named` false. A pick of a refused row is never a checked tap; another item named in the latest text binds; a kept word may quote an older text; the signed form follows the same rule. | `author_reading.py`, case "FA78 the latest answer text, and never a refused row"; `author_observe_act.py`, `_selftest_read_answer`, round 4 |
| FA79 | **Done.** A screen text found only inside another listed item's longer text does not name its own item. Red: "tap Blog Posts" with a pick of "Posts" gave `bound`. Now `confirm`. A pick of "Blog Posts" binds; "tap Posts" binds "Posts"; a quote that holds "Posts" alone and "Blog Posts" names both; the same for "Save" and "Save draft"; a marker number still names; a shared text names neither. | `author_reading.py`, case "FA79 a text inside a longer item's text" |
| FA64 | **Done.** `kept_proposals` takes `signed` and uses the signed form's row check; `read_answer` passes it. Red: on a signed-form ask every proposal was dropped `row_unknown`. Now a proposal for a listed item is kept and the ask-back request holds it; one for a row not on the list is dropped. | `author_reading.py`, case "FA25 kept proposals"; `author_observe_act.py`, `_selftest_read_answer`, "signed-proposals" |
| FA65 | **Done.** In the form's script a second press on the pressed button takes it back. With one decision, a refused send leaves no button pressed, so "Send" then sends the text alone. Red: the second send still carried the button and was refused again. With two decisions, a button for one and words for the rest is still refused `mixed`, and un-pressing lets the text go. "Yes, do this" behaves the same. | `author_forms.py`, `_selftest_form_script`: the form's own script runs under Node against a small DOM stub. See "Found while fixing", point 2. |
| FA66 | **Done.** The ask-back that code writes for a refused reading shows no check line and no fold. Red: it said "every quote is in your own words" under a line that said a check failed. The ask-back for a decision left open still shows the line, because that reading passed every check. The agent's own ask-back and the confirm form are unchanged. | `author_forms.py`, `_selftest_ask_back_form` |
| FA67 | **Done.** `_lock_exchange` shows a reading's sentence only on a lock bound by a checked tap or a confirm. Red: a confirm form answered with a button showed the dropped reading's sentence. Now the review item has `bound_by: direct`, the answer texts, and no `summary`. | `author_observe_act.py`, `_selftest_review_exchange`, "dropped" |
| FA68 | **Done.** A `pause-state.json` that is there and cannot be read refuses `paused` for `observe`, `act` and `ask-open`, and appends no line. Red: with an empty file `observe` ran and called the device. See "Found while fixing", point 3. | `author_observe_act.py`, `_selftest_paused_refusal` |
| FA69 | **Done.** The starter check now uses a starter that records its tries: one try, no form started. It fails on a copy where the form is started. The meta-check now counts a reason or an outcome only when the tagged case's run got it from `check_reading`. It fails on a copy with the `reading_row` case's body left out: "no named case produced reason:reading_row". | `author_observe_act.py`, `_selftest_read_answer`; `author_reading.py`, `uncovered` and `selftest` |
| FA70 | **Done.** A read segment that ends with no result event counts as one turn and says so in its log line. Its cost is unknown and stays out of the spend. Red: the `pause` call carried the old turn count. Repeated resumes on a lasting fault now reach the turn cap, and the next resume calls no model. The `Math.max` on the cost is unchanged, as the task says. | `test/runner.test.ts`, the test named `FA70` and the "any read segment result other than success" test |
| FA71 | **Done. The runner passes the call again.** `repause` gives the helper's `pause` the paused call's id and name, and the file the runner wrote when the ask was deferred. Why this choice: the runner already holds the id, read before `resume` removed `pause-state.json`; the helper would need a second file to keep it. The helper's `pause` command takes `--tool-use-id`, `--tool-name` and `--proposal`, and refuses `deferred_call_unreadable` when a part is missing or the file is not a JSON object inside the run folder. Red, with the real helper: after `resume` and `repause` the state held no `deferred_tool_use`. Now it holds the call, and the next `--resume` reaches the device segment. A pause on another ask does not carry the call (the helper's selftest, unchanged). Point 1 of "Found in Wave 2" now holds as written. | `test/runner.test.ts`, test `FA71`; `author_observe_act.py`, the `IB31` pause cases |
| FA72 | **Done.** When a read segment did not end in success, the runner reads `ask-status` once more. If the reading bound, it prints the reading's sentence and says that no form is open and that `--resume` goes on. Red: the sentence was never printed. It is printed once across that run and the next `--resume`, and once when the segment ends in success, as before. | `test/runner.test.ts`, the two tests named `FA72` |
| FA73 | **Done.** `readAskState` carries a `to_read` state whole. Red: a state of 200 KiB was refused. A state that is not JSON is still refused as "did not arrive whole". No limit on the box's text was added. See "Found while fixing", point 5. | `test/ask.test.ts`, test `FA42` |
| FA74 | **Done.** The `deferred_tool_use` check now runs the real helper's `pause`, so it reads what the runner's call left. It fails on a copy whose pause names another ask. The unknown-field test now calls the registered tool through the SDK's own server, with no key. See "Found while fixing", point 6. | `test/runner.test.ts`, "a deferred ask inside a read segment"; `test/read.test.ts`, test `FA74` |
| FA75 | **Done.** The skill text: choice D says to run `resume` first; choice B names `picked_row`; the `paused` entry names the record's own `next`, `answer_pending`, `answer_unread` and the unreadable state of `FA68`; a `read-answer` refusal with `request_missing`, `form_exited` or `form_start_timeout` means send the same reading again. `skill_sync.py fix` wrote the two projected copies. Red: the `FA50` check script with the new lines gave 20 failures on the committed text. Now 0. | `fa50_check.py` in the shared notes folder |
| FA76 | **Done.** `prompts/resume-read.md` and the skill text hold the same new rules: a bind with no click needs the marker number or the whole screen text inside the quote, from the latest answer text; which words name an item for code and which do not; on the decision form a "yes" is a `pick`, and `accept` is the signed form's; what `wrong_tap` and `back` mean; which row id a pick sends. The example "the second one" as a way to name an item is gone from both. The six sentences of AC-FA8.3 are word for word as before, and the read prompt still holds its one slot. `R3.5` was proved first: see "Found while fixing", point 7. | `test/prompt.test.ts`, test `FA76`; `fa50_check.py` |
| FA77 | **Passed.** See the block below. | — |

```
Policy table: no row changed by the fix tasks (the wording change of FA62 was approved by the owner, "Change the words", 2026-12-12)
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0
Tier: npm --prefix tooling/ldatm-app test, with no credentials and a fresh CLAUDE_CONFIG_DIR → exit 0; 181 pass, 0 todo, 0 fail
Anti-patterns: cas_ap_check.mjs → exit 0; 0 findings, 1 info (runner.ts:894, as before), 0 stale
Guard checker: cas_guard_check.mjs → exit 0; 0 errors, 0 warnings
Probe: npx tsc -p tsconfig.json → exit 0; node dist/src/guard-probe.js → exit 0 (60 pass, 0 fail)
Helpers: python3 -B run_selftests.py → exit 0 (14 helpers PASS; author_forms: "form script under node"; author_reading: 14 cases)
Rules: python3 -B conformance.py → exit 0 (28 tests, 185.7 s); python3 -B author_walk.py selftest → exit 0
Docs: okf_lint.py → exit 0 (2 bundles, 0 warnings, 0 failures); skill_sync.py check → exit 0 (11 families, 0 drifted)
Hard limits: git diff 6b00475 over the rules folder, author_walk.py and tooling/ldatm-authoring-skill/ → empty
R1.10: a served form refuses a direct submit whose position is the string "0" (400, "answers"), writes no answer, and then takes the same submit with position 0 under the same token (200)
Live run: not run. No simulator, no model call, no network.
Status: provisional: FA13 (the eval version) and FA14 (the live run) are the owner's and are not done
```

#### Found while fixing

1. **`FA78` changes what a "yes" in words does on a confirm form.** The spec's new term "refused row" is a row that a confirm form showed, when the person answered that form with a new text and not with "Yes, do this". So "yes, number 2", typed on a confirm form that shows item 2, no longer binds: the person gets one more confirm form and presses the button. Code cannot tell a typed yes from a typed no. Two selftests that expected the old behaviour were changed to say this (`_selftest_read_answer`, round 4; `_selftest_exchange_records`). The wording of "refused row" is the agent's, not the owner's, so this is the owner's to confirm. **Answered 2026-12-13, "No, change it": see `FA80` at the end of this file.**
2. **The check of `FA65` needs Node.** The helper's selftests ran no script before. `_selftest_form_script` runs the form's script with `node` when one is on PATH, and the PASS line then says "form script under node". Without Node it checks nothing and the PASS line says "form script NOT RUN: no node on PATH". The helper itself needs no Node, so no dependency was added.
3. **The unreadable-state refusal of `FA68` names no next move.** It prints `detail: pause_state_unreadable` and no `next`, because `resume` cannot read that file either and refuses `not_paused`. The skill text tells the agent to stop and tell the person.
4. **`FA70` leaves a no-result segment's cost out of the spend.** No figure for it exists. `FA14` still has to show what a resumed session reports.
5. **`FA73` carries only the `to_read` state whole.** An `answered` state is still cut at 64 KiB in the tool result, so a very long answer text can cut the `exchange` the model sees after the bind; the bound answers come first and are not cut. The spawn's own buffer is 8 MiB. A limit on the box's text is still the owner's call.
6. **What `FA74` found about an unknown field.** On the installed SDK (0.3.337) the registered tool drops an unknown top-level field before the handler runs, and the call goes on without it. The advertised schema does not close the top level. An unknown field inside an answer, a kept word or a proposal is refused by the SDK with no spawn. So the cell of `FA41`, "refuses an unknown field", holds inside the lists, and at the top level the field is dropped and can bind nothing. The strict schema `authorSchemas.read_answer` is used by tests only.
7. **`R3.5`, proved on a hand-built screen.** A label inside a button is folded into the button's item. When the decision's row is that label, a pick of the item's own id is refused `reading_not_offered` unless the form offers a typed answer, and a pick of the label's id passes. So the new rule says: send the row you gave the decision, also when the person names the button around it. `_offered` is unchanged. Whether a real screen gives the walk a folded label as a candidate is not shown.
8. **`FA13` has more to hash.** `prompts/resume-read.md` changed again, the skill text changed again, and one tool message in `src/tools.ts` changed ("did not arrive whole").
9. **An example in the new rule was changed for a test.** The words "the lower one" are a made-up answer in the app's tests, and one test forbids them in the prompt. The rule's example says "the bottom one".

### Replan and result, 2026-12-13: a typed "yes" on a confirm form (`FA80`)

Point 1 of "Found while fixing" was the owner's to confirm. Asked "Should a "yes" typed on a confirm form still need one press of "Yes, do this"?", the owner answered "No, change it". The scope changed, so the spec was amended first, then the code, red first. Nothing is committed. No simulator, no model call and no network was used.

| Task | Source | Gap type | What | Owner | Criterion | Pass when |
|---|---|---|---|---|---|---|
| FA80 | point 1 of "Found while fixing"; the owner's "No, change it" | `contradicts` | **A text that agrees, sent on a confirm form, confirms the reading that form showed.** Spec: §2 gains "Agreed in words", and "Refused row" and "Confirm" change; AC-FA3.4(b) changes; AC-FA3.6 and `DR-FA6` are new; §8 gains one residual. `author_reading.py`: `agrees`, and `check_reading` takes `shown`. `author_observe_act.py`: `_refused_rows` skips a text that agrees and returns what the latest confirm form showed; the bound record says `bound_by: agreed`. `author_forms.py`: the review's label. The read prompt and the skill text gain one sentence. | H, A | AC-FA3.6, `DR-FA6`, AC-FA3.1, AC-FA7.3, AC-IB2.3 | Red first: "yes" on a confirm form gives `bound`, not one more confirm form. Then: `sure: false` still adds a confirm; a reading that is not the one the form showed is not confirmed; a "yes" on a form that is not a confirm form still waits; a text with a word of refusal, a question mark or the name of another item confirms nothing; "hm, not number 2" still leaves item 2 a refused row (`FA78` holds). |

**Result: done, and gate `FA77` was run again and passed.**

- **The rule.** Code decides, from the person's words alone, whether the text agrees (`DR-FA6`): it opens with a word of agreement, holds no word of refusal and no question mark, and names no item other than the ones the form showed. The agent's part is to send the same answers again, with `sure: true`. So AC-IB2.3 holds: the agent can still only add a confirm.
- **Red.** `author_reading.py`: the case "FA80 agreement in words on a confirm form" failed (no `agrees`, no `shown`). `author_observe_act.py`: round 5 of `_selftest_read_answer` gave `outcome: confirm` and a sixth form. Both pass now.
- **What binds.** "yes", "y", "yup", "ok", "sounds good to me", "looks alright", "that's right" bind the reading the form showed, as `bound_by: agreed` with `confirmed: true`. "yes, number 2", on a form that showed item 2, binds as a checked tap, as it did before `FA78`.
- **What does not.** "no", "nah", "n", "not that one", "yes but the other one", "ok, number 2" on a form that showed item 1, "yes?", "hm, yes" and an empty text. Each gets a confirm form, as before. No form asks for fixed words.
- **`FA78` holds.** Round 4 of `_selftest_read_answer` now uses "hm, not number 2": item 2 stays a refused row and waits for a confirm. The pure case "FA78 the latest answer text, and never a refused row" is unchanged and passes.
- **Review.** A lock bound this way shows both answer texts, the reading's sentence and the label "confirmed in words" (`_selftest_review_exchange`, "agreed").
- **The checks are live.** On a scratch copy, leaving rule (4) out of `agrees` fails the pure case and the end-to-end case "agree-other"; leaving `agreed` out of `_lock_exchange` fails the review case.
- **Texts.** `prompts/resume-read.md` and the skill text hold the same new sentence; `test/prompt.test.ts` (test `FA76`) and `fa50_check.py` require it, and both failed before the edit. `skill_sync.py fix` wrote the two projected copies.
- **Plan.** The record shape in the plan now lists `agreed` among the values of `bound_by`.

```
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0
Tier: npm --prefix tooling/ldatm-app test, with no credentials and a fresh CLAUDE_CONFIG_DIR → exit 0; 181 pass, 0 todo, 0 fail
Anti-patterns: cas_ap_check.mjs → exit 0; 0 findings, 1 info, 0 stale
Guard checker: cas_guard_check.mjs → exit 0; 0 errors, 0 warnings
Probe: npx tsc -p tsconfig.json → exit 0; node dist/src/guard-probe.js → 60 pass, 0 fail
Helpers: python3 -B run_selftests.py → exit 0 (14 helpers PASS; author_reading: 15 cases; author_forms: "form script under node")
Rules: python3 -B conformance.py → exit 0 (28 tests, 258.8 s); python3 -B author_walk.py selftest → exit 0
Docs: okf_lint.py → exit 0; skill_sync.py check → exit 0 (0 drifted)
Hard limits: git diff 6b00475 over the rules folder, author_walk.py and tooling/ldatm-authoring-skill/ → empty
Live run: not run
Status: provisional: FA13 and FA14 are the owner's and are not done
```

**Open after `FA80`, for the owner:**

1. **The two word lists and the rule's wording were drafted by the agent.** They are in `DR-FA6`. They are short and in English. A text they miss costs one more confirm form. **Answered:** asked "Do the two word lists in DR-FA6 (agreement and refusal words) look right to you?", the owner answered "Lists are fine" (2026-12-13).
2. **One known weak spot.** A text that opens with a word of agreement and then points elsewhere without naming an item, such as "yes, the top one", reads as agreement. It binds only if the agent also sends the reading the form showed. The review shows the text and the label.
3. **The runner's line.** For a bind of this kind the runner prints "the agent's reading bound with no confirm". The words are not exact for a typed yes. They are not changed here.
4. **`FA13`.** The read prompt and the skill text changed once more.

## `FA13` and `FA14` results (2026-12-13)

Both rows were asked for by the owner ("lets check this in a new session: the eval version (FA13) and the live run (FA14). The first thing to check in that live run is whether maxTurns: 6 counts turns per query() call."). No helper, app, prompt, skill or rules file was changed.

**`FA13`.** Done; its row holds the record.

**`maxTurns`, offline first.** No page says in one sentence how `maxTurns` counts on a resumed session. Three places point one way:

- `docs/reference/claude-agent-sdk/configuration.md`, "Limit turns and spend": with streaming input "the session stays alive past a cap result, and the max-turns count starts over".
- `docs/reference/claude-agent-sdk/skills.md`, "Compact history with `/compact`": the example runs one `query()` with `maxTurns: 2`, then a second on the same conversation with `continue: true, maxTurns: 1`.
- The installed SDK's types (`sdk.d.ts`, 0.3.337): `maxTurns` is the "Maximum number of conversation turns before the query stops" (line 2107), and a result's `num_turns` "counts model round-trips within one turn" (line 6607).

The owner chose to confirm it in the first read segment ("First read segment (Recommended)"), with no probe.

**`FA14`: the run.** `~/Documents/LDATm-subjects/runs/run-20261213-130400-aa60-seed8-attempt7-freetext/`, `claude-opus-5-5`, 40 turns, about $1.77 (estimate) of the owner's $5 cap, five launches (one start and four resumes), exits `5`, `5`, `5`, `5`, `3`. The full record is "AA60 attempt 7" on [the Author board](ldatm-author-agent.tasks.md). Before the run: the app build exit 0, and `npm --prefix tooling/ldatm-app test`, run with no credentials, exit 0 (181 pass, 0 fail).

| Read segment | Turns before | `maxTurns` | Turns used | Cost | Session id | Calls | Outcome | Device segment after it |
|---|---|---|---|---|---|---|---|---|
| 1 (`ask-0002`, first text) | 22 | 6 | 4 | $0.16 | held | `ask`, `read_answer` (refused `reading_not_offered`), `read_answer` | `confirm`: a `note`, `sure: true` | none: exit `5`, a confirm form |
| 2 (`ask-0002`, text on the confirm form) | 26 | 6 | 3 | $0.13 | held | `ask`, `read_answer` | `bound`, `bound_by: agreed`, with kept words (`later_step`) | same process; `matched`; the agent called `ask` first |

The result subtype of a read segment is not written to any file. Segment 2's was `success`, since the runner goes on to the device segment only then. Segment 1 used 4 of 6 turns, so it did not end `error_max_turns`.

| Live-only fact | Result |
|---|---|
| `R2.8`: `maxTurns: 6` counts turns for each `query()` call | **Yes.** 4 and 3 turns ran under a cap of 6, on a session with 22 and 26 turns behind it. |
| `R2.1`, second half: `total_cost_usd` on a resumed session carries on | **Yes.** The recorded spend rose by each read segment's cost; had the total started from zero, `Math.max` would have kept the paused figure. The SDK's own comment says the same (`sdk.d.ts` line 6533). |
| A second `query()` on one session in one process behaves as the first | **Yes**, once: read segment 2 and the device segment after it ran in one process. |
| The session id holds across the read segment and the device segment | **Yes.** One id for all six segments. |
| The agent calls `ask` again, then sends one reading | **Yes**, in both read segments. In the first it sent two readings, because the first was refused. |
| The recall prompt ("in your last turn") after a read segment | **Worked**, once. |

**Not proved by this run.** No reading held a `pick`, so these were not seen live: a named item binding with no click; a pick that waits for a confirm press; `ask_back` and proposals after a no; a refused row; a reading on the signed form (the owner answered `ask-0001` and `ask-0003` with a button). The deny side of the policy rows was not reached either: the agent called no device tool in a read segment and no `read_answer` in a device segment.

**Found in the run, for the owner. None is fixed.**

1. **The run could not finish from the owner's words.** After the failed probe, `ask-0002` offered a pick of a listed item, a note, wrong tap or stop. The owner's text said the screen was right and to continue, and named no item. The agent read it as `go_on` (not offered, refused), then as a `note`. A note binds nothing, so "My Site" stayed pending and `stamp` refused `arrival_pending` four times. An accepted signed-form ask (`ask-0003`) did not clear it. Attempt 5 met the same wall, and attempt 6 passed it only because the owner named a row. Open: should the read prompt lead the agent to propose a pick of the row it already suspects (it named the site title button in its own reasoning), with `sure: false`; or should the form offer an answer that accepts the screen?
2. **The first reading cost a try on an answer the ask did not offer.** `go_on` was offered on `ask-0001` and not on `ask-0002`. Whether the `to_read` result makes the offered answers plain enough to the agent was not checked.
3. **Kept words changed nothing.** The owner's request to change the step so that it passes was kept as `later_step` and bound nothing, as the spec says. The run then failed on the very step the words were about.
4. **`finalize` refused with no reason.** In segment 5 the tool result held exit code 2 and an empty stdout.
5. **A read segment's figures are not logged.** `launch.log` holds no turn count, cost or result subtype for a segment, and `agent-session.json` is overwritten at each pause. This session took snapshots while the run was going.
6. **The owner's cost cap is not in code.** The Glance form's `stop_loss_usd` is a hidden field fixed at 25, so the app's cap was $24. The $5 cap was held by checking the recorded spend at each pause, and by a 10-minute limit on each segment.
7. **The runner's line for a typed yes** still says "bound with no confirm" (point 3 of "Open after `FA80`").
8. **The row asks for the answer texts on the board.** This session was told to keep answer texts out of Git, so the board describes them. The owner may decide which rule stands.

```
Eval version: 57292d891f6a "v13 free-text answer" at 3a517f5; eval_ledger.py check → exit 0
Build: npx tsc -p tsconfig.json (tooling/ldatm-app) → exit 0
Tier: npm --prefix tooling/ldatm-app test, no credentials → exit 0; 181 pass, 0 todo, 0 fail
Live run: one run, approved by the owner (model claude-opus-5-5, cap $5): estimated spend $1.77, 40 turns; ended attempted_and_failed (no_progress: loop ended without finalize)
Secrets: check_secret_absent.py → exit 0 (66 files absent, the transcript included)
Git: no run artifact, page source, screenshot or answer text added
Status: FA13 done. FA14: the run is made and recorded; the read segment, the session and the cap facts are proved live; a pick bound from a reading and the deny side are not.
```

### Replan, 2026-12-13: finding 1, no answer accepts the screen for an expected word

`sdd-replan`, for finding 1 above. This entry records the owner's choice and the route. No spec text, plan, task, code, prompt, skill text or rules file was changed. No model was called and no run was made.

**What the records show.** Read in the run folder: the `ask`, `ask_text`, `reading` and `ask_answer` records of `author-steps.jsonl`, and `asks/ask-0002.json`.

- `ask-0002` offered `typed`, `note`, `wrong_tap` and `stop`. `go_on` was not offered. The form's buttons were wrong tap and stop.
- The agent named the site title button as its best guess in its own reasoning, on `ask-0001` and on `ask-0002`. AC-AS6.2 of the ask-on-screen spec makes a decision for a word with no candidate carry no row and no pick. So the form could not offer "Accept the agent's pick".
- The first answer text named no item. Try 1 read it as `go_on`: refused `reading_not_offered`. Try 2 read it as `note`: `confirm`, then `bound` by a typed yes (`bound_by: agreed`). A note locks nothing.
- After the note bound, `ask_due` was cleared and `arrival_pending` stayed (the observe after `ask-0003`). Only a pick of a row clears the word; `L17` on the ask-on-screen board holds that check, and attempt 6 shows it live.
- **Checked offline, with no model:** `check_reading`, as it stands at `e824d80`, was run on the recorded `ask-0002` with a hand-made reading: a `pick` of the title button's row, quoting the owner's own first text. Every check passes and the outcome is `confirm`, with `sure` true or false. So today's code takes that reading, and one press would have locked the word. A `go_on` reading is refused, as in the run.

**The options put to the owner.**

| | A. Reading rules only | C. The agent's guess as a button | B. A new answer, "this screen is the one" |
|---|---|---|---|
| What changes | The read prompt and the skill text, in the same words. When the person accepts the screen for an expected word and names no item, the agent sends a `pick` of the row it suspects, with `sure: false`. | The ask may carry the agent's best-guess row for a word with no candidate, and the form offers "Accept the agent's pick". | Table R5 gets a new answer for an arrival word after a failed probe. |
| What the person does | Answers in words, resumes, presses "Yes, do this" or types a yes, resumes. | One press on the first form. No read turn. | One press, or words and one confirm. |
| What it locks | The word to the suspected row, source `person`, as attempt 6 did. | The same. | A lock with no row. What replay then checks is `D4`, which is not measured. |
| What the review shows | The item, the answer texts, the reading's sentence, and that it was confirmed. | The item, bound `direct`. | A new kind of item. |
| Rules model and conformance run | No change. `conformance.py` and `explore.py` pass as they are (AC-FA9.1). | Tables R4 and R5 keep their effects; AC-AS6.2 changes. Expected: no model change. Not shown. | `rules.py`, Tables R4 and R5, the search and `conformance.py` all change. |
| Size | Small. A new eval version and one live run. | Medium. | Large. It is `FT8`, Round 3 of the approved order. |
| Weak spot | It rests on the agent following the rule; no code forces it. The agent reads "the screen is right" as a tap the person did not name. The confirm form is the guard. | It still needs the agent to give a guess. | It needs `D4` answered first. |

Recommended: A. The owner's `D5` answer already covers it: a reading that rests on the agent's best guess waits for one confirm.

**The owner's choice.** Asked "AA60 attempt 7 could not finish: after a failed probe, no answer lets you accept the screen for "My Site", a word no item shows. Which fix do you want?", the owner answered **"A: reading rules (Recommended)"**.

Asked "Which smaller findings from the same run should go into the same change?", the owner chose **"Offered answers in read"**, **"Note gives one more probe"** and **"finalize with no reason"**, and did not choose "Read segment figures". With them the owner wrote: "if there is no ambiguity or question is related to previous answer, don't ask and deduce it from reasoning. in case confidence score is low or there is ambiguity or issue is showstopper, then ask. don". The text ends there.

**What goes into the change.** `sdd-spec` writes the text and the tasks; these rows only name the scope.

| Row | What | Source | Likely touches (the agent's reading, for `sdd-spec` to confirm) |
|---|---|---|---|
| 1 | **Option A.** When the person accepts the screen for an expected word and names no item, the reading is a `pick` of the row the agent suspects, with `sure: false`. | Finding 1; `L17` | AC-FA8.3; `prompts/resume-read.md` and the skill text, in the same words. Tables R1 to R5 and the model stay. |
| 2 | **The agent sees what the ask offers when it reads.** Today the `to_read` result holds the text, the exchange and the items, and no list of offered answers (`_ask_state`, `author_observe_act.py:3214`). It must also be plain that where `typed` is listed, a pick of any listed item is offered (AC-FA1.2). Row 1 needs this. | Finding 2 | AC-FA5.3(a), AC-FA8.1; the helper's `to_read` state; one prompt sentence. |
| 3 | **A note gives an arrival word one more probe, and the agent is told so.** | A hypothesis, see below | The skill text's decision-form answer section; the app's prompt. |
| 4 | **`finalize` gives its reason when it refuses.** | Finding 4 | Not known until the cause is found. |

**Hypotheses, not shown.**

- Row 3. Table R5 gave "My Site" one more probe after the note. The agent then wrote that its probe was used up, and asked on the signed form. The cause may be that nothing told it: the skill text says a note is "guidance for another try" and does not name the probe. The record that would check it: the `ask` result in segment 4 of the run's transcript.
- Row 4. The cause of the empty result is not known. The first check, with no model: run the helper's `finalize` on a copy of the run folder and read its exit code, stdout and stderr.

**What stays out.**

- Finding 3 (kept words): it works as the spec says. A change to the test's text is `FT9`.
- Finding 5 (a read segment's figures): the owner did not choose it. It stays with `L7`.
- Findings 6 to 8 were not part of this replan.
- Options B and C. B stays `FT8`, behind `D4`, in Round 3. C is not started.

**The owner's sentence on asking, and how it is read here.** The readings are the agent's, not the owner's.

- As a rule for the run's agent: when an answer leaves no doubt, or a new question is about what the person has just answered, the agent goes on from its own reasoning and does not open another ask. Attempt 7 asked about "My Site" on three asks and one confirm form. Rows 1 and 3 work that way.
- As a rule for this session: do not ask a question whose answer follows from the last one.
- Not read into it: a bind with no confirm. Under option A the person still gets one confirm form, because `D5` ("Only checked taps") and AC-IB2.3 stand. If the owner means that this press should go too, that changes `D5` and AC-IB2.3; `sdd-spec` raises it in its clarify pass only if the text cannot be written without it.

**What happens to the rows above.**

- `FA13`: stays done for `57292d891f6a`. The change edits a prompt and the skill text, so it needs a new eval version before its live run.
- `FA14`: stays as recorded. Its two unproven parts, a pick bound from a reading and the deny side, move to the next live run, which is also the proof of row 1.
- AA60 on [the Author board](ldatm-author-agent.tasks.md): still not passed. Its next attempt comes after this change.
- No task above is rewritten.

**Route.** The scope changed, so the spec is amended first: `sdd-spec`, then the plan and the tasks, then `sdd-implement`. Hard limits for that work, from AC-FA9: no line of `rules.py` and no cause, answer, "Offered for" rule or effect of Tables R1 to R5 changes; `conformance.py` and `explore.py` pass unchanged at every gate.

### Result, 2026-12-13: the four rows are fixed directly (`FA81` to `FA84`)

After the replan above the owner wrote: "lets just skip sdd-* ceremonies and fix them directly". So the route changed: no spec amendment, no plan and no task rows were written. The four rows were fixed in the same session, each red first. Nothing is committed. No model was called, no simulator was used and no run was made. The ids `FA81` to `FA84` are only names for the checks below.

| Id | Row | What changed | Red first | Where the check lives |
|---|---|---|---|---|
| FA81 | 1, option A | `prompts/resume-read.md` and the skill text, in the same words. When the person says the screen is the right one for an expected word and names no item, the agent sends a `pick` of the one listed item it thinks marks that screen, the one its own reasoning in the ask named, with `sure: false`. A note or `go_on` leaves the word open. A note is only for words that guide another try. | The new test failed: the sentences were absent. | `test/prompt.test.ts`, test "FA81, FA82" |
| FA82 | 2 | The `to_read` result holds `offered`: for each decision its `answers` by name, and in `pick` which rows a pick may name (`any_item`, `candidates` or none). `typed` is never shown; it is told as a pick of any listed item. The list is read from the same decisions the reading is checked against (`offered_summary` in `author_reading.py`, called in `_ask_state`). The read prompt, the skill text and the result's fixed heading name it. The app passes the helper's state on whole, so `src/tools.ts` changed in its heading and one comment only. | `_selftest_to_read` failed: `offered` was absent. The app's heading check failed. | `author_reading.py`, case "FA82 what the agent is told each decision offers", which also shows that every answer told passes the offered check and no other does; `author_observe_act.py`, `_selftest_to_read`; `test/ask.test.ts`, test `FA42` |
| FA83 | 3 | `prompts/author-system.md` and the skill text say: a note on an expected word gives that word one more probe, taken through another row, before the agent asks again. | The new test failed: the sentence was absent. | `test/prompt.test.ts`, test `FA83` |
| FA84 | 4 | Every refusal of `finalize` prints a reason. With no stamped plan it prints `not_stamped`, with `next: stamp` and one sentence. The other silent exits are named too: `meta_unreadable`, `carried_run`, `steps_missing`, `rung_unknown`, `script_names_helper`, `completion_pair`, `server_check_missing`, `server_check_secret`, `block_query_missing`, `started_at_unreadable`, `duration_unreadable`, `no_steps`. The order of the checks and every exit code are unchanged. | `_selftest_finalize_reasons` failed: exit 2 and nothing printed. | `author_observe_act.py`, `_selftest_finalize_reasons`; it also fails if any path of `finalize` returns 2 with no reason |

**The cause of finding 4, now shown.** On a scratch copy of the run folder, with no model and no device, the helper's `finalize` exited 2 and printed nothing on stdout or stderr. The folder holds no `author-ir.json`, because every `stamp` had refused `arrival_pending`. `finalize` reads the stamped plan first (`_accepted_ir`) and returned before any check that names a reason. After the fix the same command on the same copy prints `not_stamped`. The app needed no change: it reads only the exit code and `awaiting_review` from a `finalize` result.

**What the agent would now be told on the recorded asks** (computed from the run's own ask files, with no model): `ask-0001`: `go_on`, `pick`, `note`, `wrong_tap`, `stop`, with a pick of any listed item. `ask-0002`: the same without `go_on`. `ask-0003`, the signed form: `accept`, `pick`, `stop`.

**Not proven. Only a live run can show these.**

- That the agent follows the new rule and sends the pick. No code forces it.
- That the agent uses the extra probe after a note. Row 3 is still a hypothesis: the transcript of segment 4 was not read.
- The lock that a pick of the agent's own marker leaves is a lock to one row, as in attempt 6. Whether that row's locator holds on another site is `D4`'s question and is not answered here.

**Left as it was.**

- The spec was not amended, on the owner's word. Its text is behind the code in two places: AC-FA5.3(a) and AC-FA8.1 do not name `offered` in the `to_read` result, and AC-FA8.3 does not list the new reading rules (it says "at least", so the six it lists still hold). The reasons that `finalize` prints are in no spec table; they are not causes of Table R1.
- Tables R1 to R5, `rules.py`, `author_walk.py` and `tooling/ldatm-authoring-skill/` are untouched.
- The "Go on" button of `ask-0001` still leaves an expected word open when the person presses it. That is the form's side (options B and C), not this change.
- Selftests that call `finalize` without catching its output now print the refusal lines. They pass as before.

**Before a live run.** Two prompts and the skill text changed, so a new eval version is needed (the owner's row, as `FA13` was). The next AA60 attempt is then the proof of `FA81`.

```
Policy table: no row changed
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0
Tier: npm --prefix tooling/ldatm-app test, with no credentials and a fresh CLAUDE_CONFIG_DIR → exit 0; 183 pass, 0 todo, 0 fail (181 before, and 3 failing while red)
Anti-patterns: cas_ap_check.mjs → exit 0 before and after; 0 findings, 1 info (runner.ts:894, as before), 0 stale
Guard checker: cas_guard_check.mjs → exit 0; 0 errors, 0 warnings
Probe: npx tsc -p tsconfig.json → exit 0; node dist/src/guard-probe.js → exit 0 (60 pass, 0 fail)
Helpers: python3 -B run_selftests.py → 14 helpers PASS (author_reading: 16 cases; author_forms: "form script under node")
Rules: python3 -B conformance.py → exit 0 (28 tests, 101.8 s); explore.py not run again: it reads only the rules folder, which is unchanged
Skill text: fa50_check.py → 0 failures; skill_sync.py fix wrote the two projected copies; skill_sync.py check → exit 0 (0 drifted)
Docs: okf_lint.py → 0 warnings, 0 failures
Hard limits: git diff e824d80 over the rules folder, author_walk.py and tooling/ldatm-authoring-skill/ → empty
Live run: not run. No simulator, no model call, no network.
Status: provisional: the eval version and the live run are the owner's and are not done; nothing is committed
```

### Live result, 2026-12-13: AA60 attempt 8 checks `FA81` to `FA84`

The four rows were committed as `d3d32be`, the owner had eval version `ff70b90f0197` ("v14 accepted-screen pick") cut, and one AA60 run followed. It ended `authored` and sealed, and the owner passed AA60 with it ("Yes, AA60 passes"). The record is "AA60 attempt 8" on [the Author board](ldatm-author-agent.tasks.md).

| Id | Seen live? |
|---|---|
| FA81 | **Yes, in one run.** The person accepted the screen and named no item. The agent's first reading was a `pick` of its own marker with `sure: false`; one confirm press locked the word, and `stamp` then passed. |
| FA82 | **Yes.** The `to_read` state listed `pick`, `note`, `wrong_tap` and `stop`. No reading was refused `reading_not_offered`; attempt 7 had one. |
| FA83 | **Not reached.** No note was given, so the extra probe is still not seen, and its cause is still a hypothesis. |
| FA84 | **Not reached.** `finalize` did not refuse. |

This also shows live what `FA14` left open in part: a `pick` bound from a reading after a confirm press. A pick bound with no press (a named item) is still not seen. One run is one case, not a rate.

**New findings.**

| # | Finding | Status |
|---|---|---|
| 9 | A read segment that the API refuses says only "an SDK error result" in the launch log. The reason (`billing_error`) is only in the transcript. | Fixed in Round 1, 2026-12-13 (`R2`): the log names the SDK's error. Not seen live yet |
| 10 | `launch_author.py` passes `CLAUDE_CODE_ENTRYPOINT` from a desktop session on to the app, and calls were then refused "Credit balance is too low". Without the variable they passed. Why it has that effect is not known, and segment 1 ran with it set. | Fixed in Round 1, 2026-12-13, outside Git: the launcher passes on no `CLAUDE*` variable of the session around it. Not run live yet |
