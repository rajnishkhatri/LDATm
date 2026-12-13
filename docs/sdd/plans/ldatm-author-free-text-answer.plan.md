---
type: plan
title: 'Plan: a free-text answer that the run''s agent reads on resume and code checks'
description: >-
  Architecture and file-level plan for the SPEC-OK spec ldatm-author-free-text-answer,
  in three waves. Wave 1 is the helper alone, with no model: a pure module that
  checks a reading, an answer store with one form per turn, the new form (one box,
  direct answers, numbered items, the confirm and ask-back forms), a read-answer
  command, a paused refusal for device commands, the records and the review. Wave 2
  is arm C: a read_answer tool, a read segment with two tools and no device, the
  runner's resume path, the prompts and the policy rows, which the owner approves
  first. Wave 3 is the skill text and one live run on the owner's word. Tables R1
  to R5 and the rules model do not change. Proposes ADR 0024. PLAN-OK 2026-12-12.
tags: [sdd, plan, mobile-test-automation, ldatm, author, human-in-the-loop]
---

# Plan: a free-text answer that the run's agent reads on resume and code checks

**Status: PLAN-OK 2026-12-12** by the owner, who answered "Plan ok" to "Do you approve this plan (PLAN-OK) with the five recommended answers in its section 12?": the five questions of §12 take their recommended answers. Agent-drafted the same day. Law: [`../specs/ldatm-author-free-text-answer.spec.md`](../specs/ldatm-author-free-text-answer.spec.md) (SPEC-OK 2026-12-12), which amends by reference [`../specs/ldatm-author-ask-on-screen.spec.md`](../specs/ldatm-author-ask-on-screen.spec.md) and [`../specs/ldatm-author-intent-binding.spec.md`](../specs/ldatm-author-intent-binding.spec.md). The earlier plan, whose code this one changes: [`ldatm-author-ask-on-screen.plan.md`](ldatm-author-ask-on-screen.plan.md). Board: [`ldatm-author-ask-on-screen.tasks.md`](ldatm-author-ask-on-screen.tasks.md), Round 2 of the replan of 2026-12-12. Tasks: [`ldatm-author-free-text-answer.tasks.md`](ldatm-author-free-text-answer.tasks.md). No code is written.

The binding constitution is `.cursor/rules/architecture-principles.mdc`. `check_gate` is `python3 tooling/skill-sync/skill_sync.py check`. `test_gate` is `<none>`. The practical gates are the helper selftests (`run_selftests.py`), the rules conformance check (`conformance.py`, unchanged), and the app's no-key tests (`npm run typecheck` and `npm test` in `tooling/ldatm-app/`).

Paths below: `H` is `tooling/ldatm-skills-bundle/_ldatm/`, `A` is `tooling/ldatm-app/`. Line numbers are as read on 2026-12-12.

---

## 1. Design choices (least machinery that satisfies the criteria)

| # | Choice | What it buys | The simpler or other thing, and why not |
|---|---|---|---|
| 1 | **The checks on a reading are one pure module**, `H/author_reading.py`: no file, no device, no model. Input: the ask's decisions, what each is offered, the listed items, the exchange's answer texts and the reading. Output: each check's result and one outcome. | Every refusal reason and outcome has a hand-written selftest that needs no fixture run (AC-FA1.7). | Inside `author_forms.py` (1,900 lines, renders and serves) or `author_observe_act.py` (11,000 lines): the checks would be tested through a form or a run folder. |
| 2 | **The walk is not touched.** A bound reading goes through today's `_decision_answered` and `author_walk.answer`. A `pick` of a row that is not a candidate of the word is applied as today's typed answer is: `pick` with that row. | `rules.py`, `tables.py`, `explore.py`, `conformance.py` and `author_walk.py` stay byte-same (AC-FA9.1). | A new answer in Table R5: a model change, which Round 2 excludes. |
| 3 | **One form per turn of an exchange**, each with its own request, token and answer file. A form's server still stops after its one accepted submit. | AC-IB3.4's one-submit-per-token stays as built (`write_answer`, exclusive create). The confirm form's request holds the exact answers it shows, so "Yes, do this" binds what was shown. | One long-lived server per ask: a second submit on one token, and a process that outlives the pause. |
| 4 | **`--resume` runs two segments in one process**: a read segment, then today's device segment. The read segment is one `query()` on the same session with two tools (`ask`, `read_answer`), a small turn cap and no device. The device segment is today's path, unchanged. | The read turn's limits are static options, checked offline by the guard probe. Today's resume path keeps its guarantees and tests. | One segment, in which `read_answer` opens the device session when it binds: saves about two model turns, but the tool set must then change mid-segment by a hook that reads the run folder, and a tool of the read turn touches the device. |
| 5 | **The answer text reaches the agent only as a tool result**, marked as the person's words, never inside the resume prompt. | The resume prompt stays a fixed file with one slot, the paused call's id (today's guarantee). | Put the text in the prompt: it would read as an instruction with the runner's authority. |
| 6 | **A paused run refuses device commands in the helper**, by reading `pause-state.json` at the top of `observe` and `act` (AC-FA5.1). The read segment's options deny the same tools one layer earlier. | Holds for every arm. Today nothing refuses them (the walk's `paused` field is read by no guard). | Rely on the app's tool list alone: arm B has none. |
| 7 | **Listed items are computed by code** from the cited observe's rows (`DR-FA4`), with one numbering per screen. The same list goes to the form and to the agent. | "2" means the same item to the person, the agent and the name check. | Today's markers are per decision (`position.n`) and only on candidates. |

No new third-party dependency. One new helper module, one new app test file, two new prompt files.

## 2. Component responsibilities

| Component | Keeps | Gains |
|---|---|---|
| `H/author_reading.py` (new, pure) | — | `check_reading`: the quote check, the shape check, the offered check, the row check, the name check, the proposal filter, and the outcome (`bound`, `confirm`, `ask_back`, `refused` with a reason). `listed_items`: which rows are items, and their numbers. |
| `H/author_forms.py` | tokens, exclusive-create answers, the server, the review page | the turn in `form_paths`; the first form (box, direct answers, items); the confirm form; the ask-back form; the acknowledgment page; `submit_reason` in place of `decision_answer_reason`; the signed form drawn with the same parts; the exchange on the review page |
| `H/author_observe_act.py` | `ask-open`, `pause`, `resume`, the records, the walk calls | the status `to_read` in `ask-status`; the command `read-answer`; `reading` and `ask_text` records; the `paused` refusal; the exchange in the review request |
| `H/author_walk.py`, the rules folder | everything | nothing |
| `A/src/tools.ts`, `A/src/tools-sdk.ts` | today's seven tools, `askDeferGate` | the tool `read_answer` and its schema; `to_read` in the gate and in the `ask` handler |
| `A/src/options.ts` | `authorOptions` | `readOptions`, the read segment's options |
| `A/src/runner.ts` | the paused exit, the caps, the device resume | the read segment before the device resume |
| `A/prompts/` | `resume-recall.md` | `resume-read.md` (fixed, one slot); the ask text of `author-system.md` |
| `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md` | the skill path | the same ask text, for an agent that calls the helper itself |

## 3. Data shapes

**Answer store, in the run folder.** Turn 1 keeps today's names; turn `n` ≥ 2 adds `.t<n>`.

```text
asks/<ask_id>.json            the first form's request: decisions, offered, items, direct answers
asks/<ask_id>.token           its one-time token
asks/<ask_id>.answer.json     its one accepted submit
asks/<ask_id>.t2.json         the next form: kind "confirm" or "ask_back", the exchange so far,
                              and for a confirm the reading's answers exactly as shown
asks/<ask_id>.t2.token, .t2.answer.json, …
```

**A submit** is one of three kinds, and the form refuses a mix (AC-FA2.3(b)):

```json
{"kind": "text", "text": "the second one, the blue button"}
{"kind": "direct", "answers": [{"position": 0, "answer": "go_on"}]}
{"kind": "confirm"}
```

**`ask-status`** adds one status. `pending`: the latest form has no accepted submit. `to_read`: its submit is a text with no accepted reading; the result carries the exchange, the answer text and the items. `answered` and `stopped`: as today.

**Records in `author-steps.jsonl`.** The walk's `fold` skips phases it does not know, so the two new phases change no state.

```json
{"phase": "ask_text", "ask_id": "…", "turn": 1, "text": "…", "answered_at": "…", "token_sha256": "…"}
{"phase": "reading", "ask_id": "…", "turn": 1, "try": 1, "reading": {…as sent…},
 "checks": {"quote": true, "shape": true, "offered": true, "row": true},
 "named": [true], "outcome": "confirm", "reason": null, "proposals_dropped": []}
{"phase": "ask_answer", "ask_id": "…", "answers": [{"position": 0, "answer": "pick", "row": "…", "read": true}],
 "bound_by": "checked_tap | confirm | agreed | direct", "exchange": [{"turn": 1, "text": "…"}], "kept": […], …today's fields}
```

**The `read_answer` input** is AC-FA8.2's, unchanged.

## 4. How the rules stay unchanged

- A reading answer is checked against `form_answers(state, word, cause, cited)`, the walk's own list of what a decision is offered. The module adds no rule of its own about causes.
- A bound reading reaches the walk as the same `choice` tuples a form submit produces today.
- `python3 -B docs/sdd/specs/ldatm-author-ask-on-screen.rules/conformance.py` runs unchanged at every gate, and so does `python3 -B H/author_walk.py selftest`. A task that needs either file changed stops and goes to `sdd-replan` (AC-FA9.1).

## 5. Waves

| Wave | What | Needs a model or a device | Gate to start |
|---|---|---|---|
| 1 | The helper: reading checks, store, forms, `read-answer`, `paused`, records, review | no | TASKS-OK |
| 2 | Arm C: tool, read segment, runner, prompts | no (no-key tests and the offline probe) | the policy rows of §9 approved; ADR 0024 Accepted |
| 3 | The skill text; then one live AA60 run on the free-text path | the live run does | the owner asks for the run, and names the model and the cost cap |

Each wave ends green on its gates before the next starts.

## 6. Wave 1 — the helper

| Step | Files | Change | Criteria | Check |
|---|---|---|---|---|
| 1.1 | `H/author_reading.py` (new) | `listed_items(rows, candidates)` by `DR-FA4`: candidates always; a label or image inside a button folds into the button; one numbering per screen | AC-FA2.4(a), (b) | row selftests on hand-made rows |
| 1.2 | `H/author_reading.py` | `check_reading`: refusals `reading_quote`, `reading_shape`, `reading_not_offered`, `reading_row`; the name check; the outcome rules of AC-FA3; the question rule; the proposal filter and `PROPOSALS_MAX` | AC-FA1.1–1.3, 1.5, 1.6; AC-FA3.1–3.3; AC-FA4.1, 4.3 | one selftest per reason and per outcome, readings written by hand (AC-FA1.7) |
| 1.3 | `H/author_forms.py` `form_paths` :65, `write_answer` :111, `bound_answer` :137 | the turn; one accepted submit per turn's token | AC-FA5.5; AC-IB3.4 as amended | selftest: a second submit on one token is refused; a new turn has a new token |
| 1.4 | `H/author_forms.py` `render_decision_html` :690, `_decision_html` :627, `_marker_box` :567, `_ANSWER_LABELS` :458 | the first form: one box, direct-answer buttons per decision, the screenshot with a marker per item, the item list; no per-row choice, no typed box, no note field | AC-FA2.2–2.5 | selftest on the rendered page: the fixed strings of `DR-FA5`, no `<input type=radio>` per row, every item escaped |
| 1.5 | `H/author_forms.py` `decision_answer_reason` :745 → `submit_reason`; `make_server` :1008 | the three submit kinds; refuse an empty submit and a mix; the acknowledgment page | AC-FA2.1, 2.3(b); AC-FA6.1 | selftests per refusal; the token stays unused after a refusal |
| 1.6 | `H/author_forms.py` | the confirm form and the ask-back form: the exchange, code-written lines, the agent's sentence or question labelled as the agent's, proposals as lines, one box, newest turn marked, detail folded, build time | AC-FA3.4; AC-FA4.2; AC-FA6.2, 6.4 | selftests on the rendered pages |
| 1.7 | `H/author_forms.py` `render_ask_html` :343, `ask_answer_reason` :196 | the signed form with the same parts: buttons A and C, the box, the picture and items | AC-FA9.2 (`S5`) | selftest: A and C bind as today; B and D only through a reading |
| 1.8 | `H/author_observe_act.py` `_ask_state` :3083, `ask_status` :3184, `ask_status_input` :3190 | the status `to_read`; a direct submit binds as today; a confirm binds the reading stored in that form's request | AC-FA2.3(a); AC-FA3.4(a); AC-FA5.2 | selftests on a fixture run folder |
| 1.9 | `H/author_observe_act.py`, `main` :4587 | the command `read-answer --run-dir --ask-id --reading -` (stdin): refuse when nothing is to be read; run `check_reading`; append `reading`; then bind, or write the next form and start it, or return the refusal; after `READ_TRIES` refusals open a code-written ask-back | AC-FA1.4; AC-FA3.3; AC-FA5.5; `DR-FA1` | selftests for each outcome with a fake form starter |
| 1.10 | `H/author_observe_act.py` `run_observe` :767, `run_act` :1477, and the other device commands | refuse `paused` while `pause-state.json` names an open ask; no line reaches the walk | AC-FA5.1 | selftest: a paused fixture refuses both, and the fake device saw no call |
| 1.11 | `H/author_observe_act.py` `_decision_answered` :3127, `_answer_record` :1425 | `ask_text` lines; `read`, `bound_by`, `exchange` and `kept` on the binding `ask_answer` | AC-FA7.1, 7.2 | selftest on the written lines; `fold` gives the same state as for a form pick |
| 1.12 | `H/author_observe_act.py` `_review_request` :4038, `_answered_asks` :2033; `H/author_forms.py` `_ask_html` :938, `_lock_html` :867 | the review shows the exchange, the reading's sentence, how the lock was bound, and the kept words once | AC-FA7.3 | selftest on the review request and page |
| 1.13 | gates | `run_selftests.py`, `conformance.py`, `author_walk.py selftest`, the check gate | AC-FA9.1, 9.3 | all green; `git diff --stat` shows no change in the rules folder, `author_walk.py` or `tooling/ldatm-authoring-skill/` |

## 7. Wave 2 — arm C

Load `cas-guard` and `cas-build` first. SDK facts come from the docs mirror (`docs/reference/claude-agent-sdk`, retrieved 2026-12-09; installed SDK 0.3.337).

| Step | Files | Change | Criteria | Check |
|---|---|---|---|---|
| 2.0 | `ldatm-author-intent-binding.permission-policy.md` | the rows of §9, on the owner's quoted approval | AC-FA8.4 | the policy file's approval section |
| 2.1 | `A/src/tools.ts` :64–98, `A/src/tools-sdk.ts` :74–156 | the tool name `read_answer`, its zod schema (AC-FA8.2) and description; its handler spawns `read-answer` with the reading on stdin and returns the helper's result | AC-FA8.2, 8.4 | `test/tools-sdk.test.ts`; a new `test/read.test.ts` with a fake helper |
| 2.2 | `A/src/tools-sdk.ts` `askDeferGate` :187; `A/src/tools.ts` `ask` handler :238 | `to_read` → allow, and the handler returns the exchange, the answer text and the items, marked as the person's words; every other state as today | AC-FA5.3(a); AC-FA8.1 | `test/ask.test.ts` |
| 2.3 | `A/src/options.ts` | `readOptions`: `permissionMode: "dontAsk"`; `allowedTools` holds `read_answer` only; the closed-set guard's set is `ask` and `read_answer`; the ask gate; both hooks `onFailure: "block"`; the turn cap `READ_TURN_CAP`; the same model and the remaining spend. In the device segment's set, `read_answer` is not a name. | AC-FA5.3(c), 5.6, 5.7 | `test/options.test.ts`; `src/guard-probe.ts` gains read-segment cases: `observe` and `act` denied, `read_answer` allowed, `read_answer` denied in the device segment, a throwing gate blocks |
| 2.4 | `A/src/runner.ts` `prepareResume` :475, `runAuthor` :152, `repause` :456 | on `to_read`: check the caps, run the read segment with `resume-read.md`, record its spend, turns and session id through the helper's `pause`, then read `ask-status` again: `answered` goes on to today's device resume; `pending` or `to_read` exits paused; `stopped` exits 3. A deferred `ask` inside a read segment never calls `ask-open` again. The re-pause keeps `deferred_tool_use` as first written. Any result other than `success` leaves the run paused, never success. | AC-FA5.2–5.5 | `test/runner.test.ts` with a fake `query` and a fake helper, one case per branch |
| 2.5 | `A/prompts/resume-read.md` (new), `A/prompts/author-system.md` line 17, `TOOL_DESCRIPTIONS` | the fixed reading rules of AC-FA8.3; the ask text no longer speaks of typed text or a note choice | AC-FA8.3 | `test/prompt.test.ts`: each required sentence is present; one slot only |
| 2.6 | gates | `npm run typecheck`, `npm test`, the guard probe, `cas_ap_check.mjs`, `cas_guard_check.mjs` | — | all quoted in the wave's report |

## 8. Wave 3 — the skill text and the live run

- **3.1** `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`, "When to ask" (:195–268), "Waiting for an answer" (:269) and the refusals list (:304): the same ask text, and `read-answer` for an agent that calls the helper itself. The check gate stays green.
- **3.2** A new eval version, because the prompt, a tool description and the skill text change (the earlier plan's rule).
- **3.3** One live AA60 run on the free-text path. Only when the owner asks, with the model and cost cap the owner names. It is the first check of four things no offline test shows: that the agent calls `ask` and then `read_answer` as the read prompt says; that a second `query()` on one session in one process behaves as the first; that the session id holds across them; and how a real person's answers read from rows, with no screenshot.

## 9. Proposed arm C policy rows (not approved; the policy file is not edited)

| Capability | Decision | Mechanism | Guarantee | Gap / note |
|---|---|---|---|---|
| `mcp__ldatm__read_answer`: send one reading of the person's latest answer text | allow in a read segment; deny elsewhere | In `readOptions` it is the one name in `allowedTools`. In the device segment the closed-set guard denies the name. The handler passes the reading to the helper on stdin and returns the result; the helper runs every check. | The agent cannot bind an answer that fails a check. A binding with no click needs the person's own words to hold the item's marker number or screen text. | Code cannot check meaning (spec §8). The review shows every lock, with the words. |
| The six other tools (`observe`, `act`, `write_plan`, `stamp`, `lint`, `finalize`), in a read segment | deny | Not in `allowedTools` under `dontAsk`; the closed-set guard denies them; the helper refuses `paused` | No device touch and no plan write while a person's answer is open | Three layers; the first two are names only |
| `mcp__ldatm__ask`, row changed | human approves later | As today, and `to_read` → `allow`: the handler returns the exchange and the answer text as data | The text arrives as a tool result, not as a prompt | The text is the person's; the rows it is read against are the subject app's |
| "Paused exit and `--resume`", row changed | allow, runner only | `--resume` may start a read segment when `ask-status` reports `to_read`; the device `resume` still runs only after `answered` | No model call while the latest form is unanswered; no device session until the answers are bound | Read turns spend from the run's caps |
| The answer store, row changed | the agent writes it only through a checked reading | `read-answer` is the one new writer; it writes after `check_reading`, by exclusive create | A binding is a person's press, or a reading that code checked against the person's text | A reading of a wrong but possible item passes; see row 1 |
| Threat row | — | "the answers are fixed, and text selects one only through a reading that code checked" | — | — |

**Prompt-injection exposure (the workspace's method, not an SDK rule).** The subject app's page source shapes the agent's reading. An instruction hidden in a row's text could push the agent to read "yes" as a pick of that row. What holds it: a pick the person did not name by number or text needs a confirm click, and the confirm form's line is written by code from the row, not by the agent. What does not: a person who names an item by a text that the page chose to show.

**ADR proposal (text only; no ADR file is written).** ADR 0024, "Let the run's agent read a person's free-text answer, and bind it only through code checks or one confirm click". It amends ADR 0022's "bind prose intent through a person" and ADR 0023 in one way: the person's words are still bound to a one-time token, and the mapping from words to an answer is now the agent's, checked by code. It keeps the seal, the review of every lock and the pause. ADR 0021's seven tools become eight.

## 10. Ask-first seams

| Seam | Wave | Who approves | Where recorded |
|---|---|---|---|
| PLAN-OK, then TASKS-OK, before any code | all | owner | this plan's status line; the tasks file's |
| The four notes on the signed spec (§12, 1 to 4) | before 1 | owner | the spec's change log |
| ADR 0024, proposed (§9) | 2 | owner, Accepted before Wave 2 code | the ADR's status |
| The arm C policy rows of §9 | 2, before arm C code | owner, quoted | the policy file |
| A new eval version for the prompt, tool and skill text | 2, 3 | owner | the subjects workspace's eval records |
| The live AA60 run | 3 | owner asks; names the model and the cap | the Author board |
| Any commit | any | owner asks | — |

## 11. Risks

| Risk | Effect | What the plan does |
|---|---|---|
| The agent reads from rows, not the picture (`CQ-FA8`). "The blue one" cannot be read. | More ask-backs than the proof of concept showed | The live run measures it. Sending the screenshot is a later spec change. |
| The read prompt is a request, not a mechanism: the agent may answer in prose and send no reading. | The run stays paused; the next `--resume` tries again | The runner logs it; the caps bound it; the person can press stop. |
| Each confirm or ask-back needs another `--resume` (spec §8). | A slow exchange | Not solved here. The launcher is outside Git. |
| Two forms of one exchange, the old page still open in a browser. | A submit on a used token | It is refused, as today; the page says when it was built. |
| A row's text is short ("OK", "1") and sits inside the person's sentence by chance. | A pick counted as named, so no confirm | Note 1 of §12 tightens `DR-FA3`. |
| `author_forms.py` grows. | Harder to read | The checks sit in the new pure module; the forms share one set of parts. |

## 12. Owner answers at PLAN-OK, 2026-12-12

The owner took each recommended answer ("Plan ok"). Notes 1 to 4 came up while grounding the plan in the code. Each changes or settles a sentence of the signed spec, and the spec's change log now carries them.

| # | Question | Recommended answer |
|---|---|---|
| 1 | **`DR-FA3`, when a row is "named".** As signed, a row is named when the quote holds its whole screen text. A row whose text is "OK" would be named by "ok, the second one". And when two listed items show the same text, the text names both. | Tighten it: the text must stand as whole words in the quote, and a text that two listed items share names neither. A marker number must stand alone as a number. More answers then get a confirm click; none gets fewer. |
| 2 | **AC-FA1.2, a pick of an item the agent did not list as a candidate.** Today's typed answer can bind such a row. The model's `offered` lists only candidates, so the signed sentence would refuse it. | Allow it where Table R4 offers `typed` for the cause, under AC-FA1.3's row conditions, as the replan's `FT4` says. It binds as today's typed answer does. |
| 3 | **AC-FA7.1, where an answer text is recorded.** A second `ask_answer` line for one ask would be read by the walk as a second answer. | Each text gets an `ask_text` line when it is read; the one binding `ask_answer` line repeats the exchange. |
| 4 | **AC-FA1.5 against AC-FA9.2, on the signed form.** One says a decision left open is an ask-back; the other says it is choice D. | On the signed form, a reading with no answer and no question is choice D, as today; with a question it is an ask-back. |
| 5 | **ADR 0024** (§9), and **two segments in one `--resume`** (§1, choice 4). | Yes to both. The spec's `CQ-FA1` said no ADR was needed for AC-IB2.3, and that holds; this ADR is for a different change, who writes the answer store. |

## 13. Constitution check

- **Single responsibility:** `author_reading` checks; `author_forms` renders, serves and stores submits; `author_observe_act` owns the run folder, the records and the device; `author_walk` decides and is untouched; the app carries the reading to the helper and decides nothing.
- **Dependency direction:** `author_reading` imports no sibling. `author_observe_act` imports it; `author_forms` may import it for `listed_items`. The app reaches the helper only through its CLI, with free text on stdin.
- **Open/closed:** the walk, the rules model, replay, the seal and the breaker are closed to this change. The new record phases are additive, and `fold` skips them. Today's device resume path is not edited beyond the branch that precedes it.
- **Testability:** every check is a pure function with a hand-written selftest. The forms are tested on rendered pages, the runner with a fake `query`. The four live-only facts are named in step 3.3.
- **Security:** the answer text and the reading travel on stdin and in the run folder, never on argv and never into Git. Forms stay on `127.0.0.1` with one-time tokens. Everything shown is escaped. The agent gets no new secret and no new file-writing tool.
- **Maintainability:** one new module, justified in §1; no new dependency; no second copy of a rule.

No CRITICAL finding is known at drafting. Stage 4's analyze, the grounding pass and the baseline run go in the tasks file.
