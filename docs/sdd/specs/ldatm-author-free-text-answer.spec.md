---
type: specification
title: 'Spec: a person answers an ask in free text, the agent reads it, and code checks the reading'
description: >-
  EARS amendment to the ask-on-screen spec and, through it, to the
  intent-binding spec. The ask form gets one free-text box in place of the
  per-row choices, the typed-text match and the note. The run's own agent reads
  the answer when the run resumes and returns a structured reading. Code checks
  the reading, not the person's words: the quote is the person's, the answer is
  one that Tables R4 and R5 offer, and a picked row can be picked. A reading
  binds with no click only when every answer is a tap that the person named by
  marker number or screen text; anything else waits for one confirm click. After
  a no the agent proposes rows, and code drops the ones that cannot be picked.
  Tables R1 to R5 and the rules model do not change. Round 2 of the replan of
  2026-12-12. OSS subject, pre-gate-1, indicative only. SPEC-OK 2026-12-12.
tags: [sdd, specification, mobile-test-automation, ldatm, author, human-in-the-loop]
---

# Spec: a person answers an ask in free text, the agent reads it, and code checks the reading

**Status:** **SPEC-OK 2026-12-12** by the owner, who answered "Spec ok" to "Do you sign this spec draft (SPEC-OK) with its eight drafting decisions as drafted?". Agent-drafted. The owner had approved the replan that calls for it ("Approve the replan") and answered `D5` and `D6` (§9). No plan, task or code exists yet; the arm C policy rows of §3.1 still need the owner's approval before arm C code (AC-FA8.4).

| Date | Change |
|---|---|
| 2026-12-12 | Drafted from rows `FT1`–`FT7`, `FT10` and `FT12` of the replan on [the ask-on-screen board](../plans/ldatm-author-ask-on-screen.tasks.md), with the owner's answers to `D5` and `D6`. |
| 2026-12-12 | SPEC-OK by the owner, with `CQ-FA1` to `CQ-FA8` as drafted. |
| 2026-12-12 | Four notes found while the plan was grounded in the code, each approved by the owner at PLAN-OK ("Plan ok", to "Do you approve this plan (PLAN-OK) with the five recommended answers in its section 12?"): `DR-FA3` is tightened (whole words; a shared text names no item); AC-FA1.2 says when a `pick` of a row that is not a candidate is offered; AC-FA7.1 puts each answer text on an `ask_text` record; AC-FA9.2 settles the signed form against AC-FA1.5. |
| 2026-12-12 | Review finding `R1.1` (task `FA60` of the task list): a pick the person had just refused could bind with no click, because the agent could quote an older answer text of the exchange. Asked "For FA60, should a no-click bind need both: the quote in the latest answer, and a row not refused?", the owner answered "Both rules". So §2 gains "Refused row", and "Named by the person", "Checked tap", AC-FA3.2 and `DR-FA3` change: a row is named only by a quote from the latest answer text, and a refused row is never a checked tap. AC-FA1.1 is unchanged: a quote from any answer text of the exchange still passes the quote check. More readings get a confirm; none gets fewer. |
| 2026-12-12 | Review finding `R1.6` (task `FA61` of the task list): a quote that holds a longer item's screen text also named the item with the shorter text, so "Blog Posts" named an item "Posts". Asked "For FA61, should a quote of \"Blog Posts\" stop naming the item \"Posts\"?", the owner answered "Yes, tighten it". `DR-FA3` gains one sentence: a screen text found in the quote only inside another listed item's longer screen text does not name its own item. More readings get a confirm; none gets fewer. |
| 2026-12-13 | Found while fixing `FA78`: the term "Refused row" was the agent's wording, and it made a "yes" typed on a confirm form wait for one more press. Asked "Should a \"yes\" typed on a confirm form still need one press of \"Yes, do this\"?", the owner answered "No, change it". So §2 gains "Agreed in words", "Refused row" and "Confirm" change, AC-FA3.4(b) changes, and AC-FA3.6 and `DR-FA6` are new: an answer text on a confirm form that code reads as agreement confirms the reading that form showed. Code decides this from the person's words, so AC-IB2.3 holds. The rule's words and the two word lists were drafted by the agent (task `FA80`). Asked "Do the two word lists in DR-FA6 (agreement and refusal words) look right to you?", the owner answered "Lists are fine" (2026-12-13). Fewer readings get a second confirm; a text that code does not read as agreement gets one, as before. |

Signed text this spec amends: [`ldatm-author-ask-on-screen.spec.md`](ldatm-author-ask-on-screen.spec.md) ("the ask-on-screen spec", SPEC-OK 2026-12-10) and [`ldatm-author-intent-binding.spec.md`](ldatm-author-intent-binding.spec.md) ("the intent-binding spec"). Ids: `AC-FA` criteria, `CQ-FA` clarify items and `DR-FA` decision rules. They are not task ids, and they are not the replan's `FT` rows.

## 1. Problem and goal

**Problem.** On the decision form a person answers by picking a row, or by typing an item's exact screen text, which code matches to exactly one row. In the live runs of 2026-12-11 and 2026-12-12 the typed match refused a visible title (two rows carry it, a button and its own label) and refused the test's own word (no row shows it). A note beside an answer binds nothing. The owner asked for the answer to be free text that the agent reads for intent, with code checking what the agent then does and not the person's words.

**Evidence.** A throwaway proof of concept, outside Git, read 75 free-text answers on 11 recorded asks, offline (`~/Documents/LDATm-subjects/poc/freeform-hitl/findings.md`). Reading for intent worked on those asks. Code refused none of the 75 readings: it can check that a reading is possible on the screen, not that it is what the person meant. The one reading the owner called wrong was held only by the confirm click. Twice the form hid a correct reading. §8 says how far this evidence goes.

**Goal.** One free-text box per ask. The run's agent reads the answer; code checks the reading and decides whether a confirm click is needed; the form says what was understood. The answers and their effects stay those of Tables R4 and R5, so the run-time rules and their model do not change.

## 2. Definitions

Terms of the ask-on-screen spec's §2 hold. This spec adds:

- **Answer text:** what the person typed in the form's box for one ask, verbatim.
- **Direct answer:** an answer the person gives by pressing a code-drawn button of the form (AC-FA2.3). It needs no reading.
- **Exchange:** for one ask, in order: its answer texts, the agent's readings of them, and the forms served, from the ask's first form until an answer is bound or the run stops.
- **Reading:** the agent's structured account of what the latest answer text of an exchange means (shape: AC-FA8.2).
- **Reading answer:** one entry of a reading. It gives one decision of the ask one answer of Table R5 or, for an ask on the signed form, one of that form's four choices.
- **Named by the person:** a reading answer's row is named when its quote is found in the latest answer text of the exchange and holds the row's marker number as a whole number, or the row's screen text (`DR-FA3`).
- **Agreed in words:** the person answered a confirm form with an answer text, and code reads that text as agreement with what the form showed (`DR-FA6`).
- **Refused row:** a row that a confirm form of this exchange showed as a `pick`, when the person answered that form with a new answer text that is not agreed in words, and not with "Yes, do this" (AC-FA3.4(b)).
- **Checked tap:** a reading answer that is a `pick` whose row passes AC-FA1.3, is named by the person, and is not a refused row.
- **Confirm:** one press of the form's "Yes, do this" button, bound to that form's one-time token. An answer text sent on that form with that token, where it is agreed in words and its reading is the one the form showed, is a confirm too (AC-FA3.6).
- **Proposal:** one row the agent offers the person after a no (AC-FA4).
- **Kept words:** a part of an answer text that is not an answer to the ask: a standing rule for the run, guidance for a later step, or words about the tool itself.
- **Read turn:** the model turn in which the run's agent reads an answer text and sends a reading. It touches no device.

## 3. Amendments by reference

The signed text of each criterion below is not edited. Once this spec is SPEC-OK, the amendment named here governs where the two conflict. Every other signed criterion holds as written.

### 3.1 Signed criteria this spec changes

A criterion with no spec named is in the ask-on-screen spec. "Adds" means that no signed word is removed.

| Criterion | Signed words | Amendment | This spec |
|---|---|---|---|
| AC-AS6.6(b) | "typed text is the exact screen text of the item the person found. IF code matches it to exactly one row …" | Retired. A row is bound from a reading answer that passes AC-FA1, or from a direct answer. The conditions on the row are the signed ones: on the cited observe, not an avoided row and, for an own word, tappable and not a failed trial. | AC-FA1.3, AC-FA3 |
| AC-AS6.6(c) | "the note is sent to the agent verbatim and binds nothing" | The whole answer text is sent to the agent verbatim. The `note` answer of Table R5 is given by a reading answer, and keeps its signed effect and its once-per-word limit. | AC-FA1.2, AC-FA5.3 |
| AC-AS6.6(h) | "The form MUST NOT show … rows that are not candidates" | The form lists the items of the cited screen, each with a marker, so that the person can name any of them. Accessibility names and internal ids stay hidden. | AC-FA2.4 |
| AC-AS7.5(b) | "code-drawn markers on each candidate and probed row" | Markers on every listed item (`DR-FA4`). | AC-FA2.4 |
| AC-AS7.6(b), (c) | "one line per candidate row … trial result"; the position hint | The lines are the item list of AC-FA2.4. A candidate's line keeps its trial result and position hint. | AC-FA2.4 |
| AC-AS7.7(a), (b), (c) | one choice per candidate row; "The item isn't listed: type its exact screen text"; "Try again with my note" | Replaced by one free-text box for the whole ask. | AC-FA2.2 |
| AC-AS7.7(d), (e) | "None of these: stop the run"; `go_on`, `wrong_tap`, `back` with code-written labels | Kept as direct answers, with one more: "Accept the agent's pick", where the decision has a pick. | AC-FA2.3 |
| AC-AS7.7(f) | "one optional note, recorded verbatim" | Retired: the box is the note. | AC-FA2.2 |
| AC-AS7.5, last line | "A page opens only to ask; none shows progress between asks." | Adds: the page of an ask shows that ask's exchange. | AC-FA6 |
| AC-AS8.3 | the review of every lock | Adds, for a lock that came from an exchange: the answer texts, the reading's sentence and how it was bound. | AC-FA7.3 |
| AC-AS10.1 | the `ask` schema | Adds the tool `read_answer`; the `ask` result carries the exchange. | AC-FA8 |
| AC-IB3.4 (intent-binding) | "or a second answer arrives for the same ask, THEN the helper MUST reject it and keep the first bound answer" | Each form of an exchange issues its own one-time token, and one submit is accepted per token. An ask may so hold several answer texts, in order. A second submit for one token is rejected as signed. | AC-FA5.5 |
| AC-IB3.5 (intent-binding), the four choices | "A accept the proposal; B … pick a row from the rendered list; C …; D …" | On the signed form, A and C are direct answers. B and D are given through the box: a reading answer that picks a row is B, and an answer text with no reading answer that binds is D. | AC-FA2.3, AC-FA9.2 |
| AC-IB4.4 (intent-binding) | "WHEN an answer is bound and the run resumes, the helper MUST open a new Appium session …" | An answer text is not a bound answer. The session opens only when a reading, a confirm or a direct answer has bound the ask's answers. | AC-FA5 |
| AC-IB4.5 (intent-binding) | "No model call happens while paused." | Adds: other than read turns, which count toward the run's spend and turn caps. | AC-FA5.6 |
| Arm C policy, rows `mcp__ldatm__ask` and "Paused exit and `--resume`", and the threat row's "the choices are fixed" | as approved 2026-12-11 | A new capability `mcp__ldatm__read_answer`; `--resume` may start a read turn before `resume`; "the answers are fixed, and text selects one only through a reading that code checked". Each row change needs the owner's approval before code, as `AS12` did. | AC-FA8.4 |

### 3.2 Signed criteria relied on unchanged

- **Tables R1 to R5 and the model** (`rules.py`, `tables.py`, `explore.py`): every cause, answer, "Offered for" rule and effect. A reading only selects among the answers the tables offer (AC-FA9.1).
- **AC-IB2.3** (intent-binding): "Code decides certainty; the agent can only escalate." Code decides whether a reading binds with no click; the agent's `sure` can only add a confirm (AC-FA3.1).
- **AC-IB4.1** (no timeout): an unanswered form keeps the run paused.
- **AC-IB4.2 and AC-AS6.11, AC-AS6.12** (the resume check and the rebuild), once the answers are bound.
- **AC-AS6.1 to AC-AS6.5, AC-AS6.7, AC-AS6.9, AC-AS6.10, AC-AS6.13, AC-AS6.14**: when an ask is due, its shape, its cause, a stop, the same ask again, the device ask and the timing refusals.
- **AC-AS7.1 to AC-AS7.4, AC-AS7.6(a), (d), (e)**: how an item with no text is described, no stand-in picture, the test step, the steps to reproduce, the word, the agent's pick and its reasoning.
- **AC-AS7.7(g)**: one submit binds every decision, or none.
- **AC-AS8.2** (coverage) and the reject per lock: a lock from a reading has source `person`.
- **AC-AS11.3**: replay, the seal manifest and the breaker stay closed.

## 4. Acceptance criteria (EARS, failure paths first)

### AC-FA1 — Code checks every reading

- **AC-FA1.1 (IF-THEN, a quote that is not the person's).** IF a reading answer's `quote`, or a kept word's `quote`, is empty or is not found in the answer texts of the exchange (`DR-FA3`), THEN the helper MUST refuse the reading with `reading_quote` and bind nothing.
- **AC-FA1.2 (IF-THEN, an answer the ask does not offer).** IF a reading answer names no decision of the ask, or a decision gets two reading answers, THEN the helper MUST refuse the reading with `reading_shape`. IF a reading answer gives a decision an answer that Tables R4 and R5 do not offer it (`offered` in the model), THEN the helper MUST refuse the reading with `reading_not_offered`. Either way it binds nothing. A `pick` of a row that is not a candidate of the word is offered where Table R4 lists `typed` for the decision's cause; it binds as the signed typed answer does, as a `pick` of that row.
- **AC-FA1.3 (IF-THEN, a row that cannot be picked).** IF a `pick` names a row that is not on the cited observe (AC-AS6.2(a), (f)), or an avoided row, or, for an own word, a row that is not tappable or that already failed a trial, THEN the helper MUST refuse the reading with `reading_row` and bind nothing.
- **AC-FA1.4 (IF-THEN, a refused reading).** IF a reading is refused, THEN the helper MUST append a `reading` record with the reason, keep the answer text, and give the agent the reason. The agent may send one more reading for the same answer text (`READ_TRIES`, `DR-FA1`). IF that one is refused too, THEN the helper MUST open an ask-back (AC-FA4.2) whose line is written by code and names the failed check.
- **AC-FA1.5 (IF-THEN, a decision left open).** IF a reading passes AC-FA1.1 to AC-FA1.3 and gives no reading answer to some decision of the ask, THEN it binds nothing (AC-AS7.7(g)) and the helper MUST treat it as an ask-back (AC-FA4.2). On the signed form AC-FA9.2 governs.
- **AC-FA1.6 (Ubiquitous, no match on the person's words).** Code MUST NOT decide a binding by matching the answer text against screen text. It reads the answer text for two things only: whether a quote is in it (AC-FA1.1) and whether a row is named (§2).
- **AC-FA1.7 (Ubiquitous, selftests).** One selftest per refusal reason of this section and per outcome of AC-FA3, each with a reading written by hand. No selftest calls a model.

### AC-FA2 — The form: one box, the direct answers and the items

- **AC-FA2.1 (IF-THEN, an empty submit).** IF a submit carries no answer text and not a direct answer for every decision, THEN the form MUST refuse it, say that an answer or a button is needed, bind nothing and keep the token unused.
- **AC-FA2.2 (Ubiquitous, one box).** The form MUST offer one free-text box for the whole ask. It MUST NOT offer a choice per row, a typed-text box, a note choice or a separate note field.
- **AC-FA2.3 (Ubiquitous, direct answers).** For each decision the form MUST offer, as code-drawn buttons with code-written labels, the answers that name no item and that Tables R4 and R5 offer that decision: `go_on`, `wrong_tap`, `back` and stop. Where a decision has a pick, it MUST also offer "Accept the agent's pick", which binds as a `pick` of that row. On the signed form the buttons are A (accept the proposal) and C (stop). Also:
  - (a) a direct answer binds as signed, with no reading and no confirm;
  - (b) IF a submit carries both an answer text and a direct answer, THEN the form MUST refuse it and say to use one of the two.
- **AC-FA2.4 (Ubiquitous, the items).** The form MUST show the cited observe's screenshot with a numbered marker on each listed item, and a list with one line per item: its marker number, screen text, kind and, when texts repeat, a position hint. Also:
  - (a) which rows are listed is `DR-FA4`. A button and its own text label are one item;
  - (b) a candidate of an asked word is always listed, and its line says so and gives its trial result;
  - (c) an avoided row that is listed says that the test says not to tap it;
  - (d) nothing on the picture or in the list is a choice. Pointing at a line highlights its marker;
  - (e) AC-AS7.1 and AC-AS7.2 hold for every listed item.
- **AC-FA2.5 (Ubiquitous, what the form says about answering).** The form MUST say that the person may answer in their own words and may name an item by its marker number, its text or its place. It MUST NOT say how an answer has to be worded.

### AC-FA3 — What a checked reading does

- **AC-FA3.1 (IF-THEN, the agent is unsure).** IF a reading that passed AC-FA1 has `sure: false`, THEN it MUST NOT bind without a confirm. The agent's `sure` can only add a confirm; it never removes one (AC-IB2.3).
- **AC-FA3.2 (IF-THEN, an answer code cannot tie to the person's words).** IF any reading answer of a reading that passed AC-FA1 is not a checked tap, THEN the reading MUST NOT bind without a confirm. That holds for `note`, `go_on`, `wrong_tap`, `back`, stop, an accepted pick, a `pick` whose row the person did not name in the latest answer text, and a `pick` of a refused row.
- **AC-FA3.3 (WHEN, every answer is a checked tap).** WHEN a reading passed AC-FA1, has `sure: true`, and every reading answer is a checked tap, the helper MUST bind it at once. Each `pick` has the effect Table R5 gives `pick`, and its record carries `read: true`.
- **AC-FA3.4 (WHEN, a confirm is needed).** WHEN AC-FA3.1 or AC-FA3.2 holds, the helper MUST serve the confirm form (AC-FA5.5). It shows the exchange and, for each decision, one line written by code that says what would happen: the answer's code-written label and, for a `pick`, the item's screen text, kind and marker number. It shows the reading's sentence, labelled as the agent's. It offers "Yes, do this" and the box. Also:
  - (a) "Yes, do this" binds the reading, and the record carries `confirmed: true`;
  - (b) an answer text in the box is a new answer text of the exchange; the reading is dropped, unless AC-FA3.6 binds it;
  - (c) the direct answers stay offered.
- **AC-FA3.6 (WHEN, the person agrees in words).** WHEN the person answers a confirm form with an answer text that is agreed in words (`DR-FA6`), and the reading of that text passed AC-FA1, has `sure: true`, and gives every decision the same answer and the same row as the form showed, the helper MUST bind that reading with no further press. The record carries `confirmed: true` and `bound_by: "agreed"`, and AC-FA6.3 applies. IF any of these does not hold, THEN AC-FA3.1 to AC-FA3.4 apply as written; the person is never told to use fixed words.
- **AC-FA3.5 (IF-THEN, a stop by reading).** IF a confirmed reading sets any decision to stop, THEN AC-AS6.7 applies as signed.

### AC-FA4 — Asking back, and proposals

- **AC-FA4.1 (IF-THEN, a proposal that cannot be picked).** IF a proposal names no row or more than one, or a row that AC-FA1.3 would refuse, or the row the person refused in this exchange, or a row an earlier kept proposal names, THEN the helper MUST drop it, record it with the reason, and not show it. The helper keeps at most `PROPOSALS_MAX` proposals (`DR-FA2`), in the agent's order.
- **AC-FA4.2 (WHEN, the agent asks back).** WHEN a reading holds a question, or AC-FA1.4 or AC-FA1.5 opens an ask-back, the helper MUST serve the ask-back form (AC-FA5.5). It shows the exchange, the question labelled as the agent's, the kept proposals, and the box. Also:
  - (a) each proposal is one line: the item's marker number, screen text and kind, the agent's confidence word (high, medium or low) and its one-line reason;
  - (b) a proposal is picked by naming its item, as any item is; the form offers no button per proposal;
  - (c) the direct answers stay offered.
- **AC-FA4.3 (IF-THEN, a question that is empty or double).** IF an ask-back reading's question is empty, or holds more than one question mark, THEN the helper MUST refuse the reading with `reading_shape` (AC-FA1.4). The question is shown escaped and never truncated.
- **AC-FA4.4 (Ubiquitous, no round limit).** An exchange has no limit on its rounds. The run's spend and turn caps bound it (AC-FA5.6), and the person can stop the run on every form.

### AC-FA5 — Reading on resume, and the pause

- **AC-FA5.1 (WHILE, an exchange is open).** WHILE an ask's exchange is open, the run MUST stay paused as AC-AS6.8 and AC-IB4.3 say: no Appium session is open, and the helper MUST refuse `observe`, `act` and every other device command with `paused`. The arm C gate MUST deny them the same way. This refusal is about the pause only; it is not a row of Table R1, and no act reaches the walk.
- **AC-FA5.2 (IF-THEN, a resume with nothing to read).** IF the run is resumed while the latest form of an open exchange has no accepted submit, THEN the resume MUST be refused as today, with no model call.
- **AC-FA5.3 (WHEN, a resume finds an unread answer text).** WHEN the run is resumed and the latest form's submit is an answer text with no reading, the runner MUST start a read turn before `resume` (AC-IB4.4). In it:
  - (a) the `ask` call for the same input returns the exchange and the answer text, marked as the person's words;
  - (b) the agent sends one reading through `read_answer` (AC-FA8.2), and at most `READ_TRIES` readings for one answer text;
  - (c) no other tool is allowed.
- **AC-FA5.4 (WHEN, the answers are bound).** WHEN a checked reading binds at once, or a confirm or a submit of direct answers is accepted, the resume goes on as signed: `resume` opens the session and checks the screen (AC-IB4.2, AC-AS6.11), and the agent acts on a picked row for an own word (AC-AS6.6(a)).
- **AC-FA5.5 (WHEN, a confirm or an ask-back is needed).** WHEN a reading needs a confirm (AC-FA3.4) or asks back (AC-FA4.2), the helper MUST serve the next form of the exchange with a new one-time token, append its record, and end the segment with the paused exit code. No device session is opened for it.
- **AC-FA5.6 (Ubiquitous, caps).** Read turns count toward the run's spend and turn caps (AC-IB4.5). Paused time stays excluded, as signed.
- **AC-FA5.7 (Ubiquitous, one reader).** The read turn is a turn of the run's own agent, with the model the run was started with. This spec adds no second model channel and pins no model.

### AC-FA6 — The form acknowledges, and reads as a short conversation

- **AC-FA6.1 (WHEN, a submit is accepted).** WHEN the form accepts a submit, the page MUST say, where the answer was given: that it was saved, at what local time, and that the agent reads it when the run resumes or, for a direct answer or a confirm, what happens next.
- **AC-FA6.2 (Ubiquitous, the exchange on every later form).** Every form of an exchange after the first MUST show the exchange in order: each answer text verbatim and escaped, and under it one line that says what the agent understood, or what it asked.
- **AC-FA6.3 (WHEN, a reading binds at once).** WHEN a checked reading binds with no confirm, the helper MUST record the reading's sentence as the last line of the exchange, and the runner MUST print it. WHERE the ask's page is served again, it MUST show the exchange with that line and say that the run went on.
- **AC-FA6.4 (Ubiquitous, shape).** A form of an exchange MUST mark its newest turn, offer at most one box, fold the per-decision lines and the check results under the one-line account, and say when the page was built. Its headings and labels are fixed strings written by code (`DR-FA5`); none is a statement about the run.

### AC-FA7 — Records, kept words and the review

- **AC-FA7.1 (Ubiquitous, records).** For each turn of an exchange `author-steps.jsonl` MUST hold: the answer text verbatim on an `ask_text` record, with the turn's number; and a `reading` record with the reading as sent, each check's result, each `pick`'s `named` flag, and the outcome (`bound`, `confirm`, `ask_back` or `refused`). An ask has one `ask_answer` record, the one that binds; it repeats the exchange's answer texts with their turn numbers and records a confirm or a direct answer. Nothing of a run enters the Git repository.
- **AC-FA7.2 (Ubiquitous, kept words).** A reading's kept words MUST be recorded verbatim with their kind (`run_rule`, `later_step`, `tool_feedback` or `other`). They bind nothing, change no state of the walk, and need no confirm. AC-FA1.1 applies to their quotes.
- **AC-FA7.3 (Ubiquitous, the review).** For each lock that came from an exchange, the review item of AC-AS8.3 MUST also show: the agent's pick and reasoning from the ask, the answer texts of the exchange, the reading's sentence, and how the lock was bound (a checked tap, a confirm, or a direct answer). The review MUST list the run's kept words once.

### AC-FA8 — Tool shapes, prompt and policy

- **AC-FA8.1 (Ubiquitous, `ask`).** The `ask` input is unchanged (AC-AS10.1(g) to (l)). On a resume its result is the exchange and the unread answer text (AC-FA5.3), or the bound answers, as today.
- **AC-FA8.2 (Ubiquitous, `read_answer`).** A new tool `read_answer` takes:
  - `ask_id`;
  - `summary`: one or two plain sentences to the person that say what the agent understood;
  - `sure`: a boolean;
  - `question`: empty, or one question to the person;
  - `answers`: a list of `{decision, answer, row, quote}`, where `decision` is the decision's place in the ask, `answer` is an answer of Table R5 (on the signed form: `accept`, `pick` or `stop`), and `row` is a candidate id of the cited observe for a `pick` and null otherwise;
  - `kept`: a list of `{kind, text, quote}`;
  - `proposals`: a list of `{decision, row, confidence, reason}`.

  Its result is the outcome (`bound`, `confirm`, `ask_back` or `refused` with the reason) and the next move. The helper, not the tool handler, runs the checks.
- **AC-FA8.3 (Ubiquitous, the reading prompt).** The text that tells the agent how to read an answer is fixed and written in code. It MUST say at least: a short reply is a full answer, read against the agent's own question and pick; every reading answer quotes the person word for word; with one leading reading and some doubt, send it with `sure: false` and ask no open question; after a no, propose rows, likeliest first, low-confidence ones included; ask one question and never say how to word the reply; words about the run or the tool that are not an answer are kept words.
- **AC-FA8.4 (IF-THEN, the arm C policy).** IF the policy rows of §3.1 are not approved by the owner, THEN no arm C code of this spec is written. The capability `mcp__ldatm__read_answer` is allowed only in a read turn, and its handler writes nothing but the helper call.

### AC-FA9 — Scope and no regression

- **AC-FA9.1 (IF-THEN, the rules stay).** IF a task of this spec would change a cause, an answer, an "Offered for" rule or an effect of Tables R1 to R5, or a line of `rules.py`, THEN it MUST stop and route to `sdd-replan`. `conformance.py` and `explore.py` pass unchanged at every gate.
- **AC-FA9.2 (Ubiquitous, both forms).** The box, the direct answers, the reading and its checks apply to an ask on the decision form and to an ask on the signed form. On the signed form a reading answer is `accept`, `pick` (choice B) or `stop`; an answer text whose reading binds none of them is choice D, and binds nothing. A reading with no reading answer and no question is choice D, as today; one with a question is an ask-back (AC-FA4.2).
- **AC-FA9.3 (Ubiquitous, what stays closed).** `tooling/ldatm-authoring-skill/` stays byte-frozen. Replay, the seal manifest's file list and the breaker's counting are not touched (AC-AS11.3). No new third-party dependency.

## 5. Decision rules

| Id | Rule | Value | Why |
|---|---|---|---|
| `DR-FA1` | `READ_TRIES`: readings the agent may send for one answer text | 2 | One retry lets the agent fix a slip the helper names; more would spend turns on an answer the person can restate. |
| `DR-FA2` | `PROPOSALS_MAX`: proposals shown on one ask-back | 5 | The proof of concept's lists held three to five. |
| `DR-FA3` | How a quote and a name are compared | Runs of white space are folded to one space and case is ignored. A quote is in the exchange when it is a substring of one answer text. A row is named when the quote is in the latest answer text and holds its marker number standing alone as a number, or its whole screen text standing as whole words. A screen text that two listed items share names neither. A screen text found in the quote only inside another listed item's longer screen text does not name its own item; the longer text names the longer item. | The quote check proves the agent added no instruction. The name check is the one tie between the person's words and a row that code can see. |
| `DR-FA4` | Which rows the form lists as items | Every candidate of an asked word. Besides them, each visible row inside the screen that has screen text or is a control, other than the application and window rows, scroll bars, single-letter keyboard keys, and a text label or image inside a button, which is part of that button. | The proof of concept's list: 5 to 26 items on the recorded screens. |
| `DR-FA5` | Fixed strings | "Your answer", "Your reply", "Yes, do this", "Accept the agent's pick", and the code-written labels of AC-AS7.7(d), (e). | A heading that read like a claim drew a "yes" that was not an answer (`G18`). |
| `DR-FA6` | When an answer text on a confirm form is agreement | Case is ignored and punctuation is dropped. The text agrees when all four hold. (1) It opens with a word of agreement (yes, y, ya, yea, yeah, yep, yup, ok, okay, k, sure, correct, alright, fine, good, great, perfect, confirm, confirmed, agreed, exactly) or with one of: sounds good, looks good, looks alright, looks right, looks fine, looks ok, looks okay, that's right, that is right, that's correct, that is correct, that's it, go ahead, do it, do this, do that. (2) It holds no word of refusal: no, n, na, nah, nope, not, never, wrong, but, other, another, instead, neither, none, except, cannot, a word that ends in "n't", or one of those written with no apostrophe (dont, doesnt, isnt, wont, cant). (3) It holds no question mark. (4) It names no listed item (`DR-FA3`) other than the rows the form showed as picks. | Code, not the agent, decides that no press is needed (AC-IB2.3). The lists are short and in English: a text they miss gets one more confirm form, which is the safe side. Rule (4) keeps "ok, number 3" from confirming a form that showed item 2. |

## 6. Traceability

| Replan row | Criteria | Findings it answers |
|---|---|---|
| `FT1` one free-text answer | AC-FA2 | `L2`–`L4`, `L10`; `E2`, `E4` |
| `FT2` the reading | AC-FA7.1, AC-FA8.2 | rounds 1 to 4 |
| `FT3` code checks the reading | AC-FA1 | `C1`–`C4` |
| `FT4` today's effects | AC-FA1.2, AC-FA9.1 | rounds 1 and 2 |
| `FT5` what a reading does (`D5`) | AC-FA3 | the one wrong reading; `G6`, `G15` |
| `FT6` ask back, proposals | AC-FA4, AC-FA5.5 | `E3`, `E5`; `G8`–`G10`, `G16` |
| `FT7` acknowledgment, conversation | AC-FA6 | `E1`; `G18`; the two page faults |
| `FT10` the review shows the words | AC-FA7.3 | `G6`, `C1`–`C3` |
| `FT12` kept words | AC-FA7.2 | `G5`, `G13`, `G17` |
| `D6` who reads, and when | AC-FA5 | `E9`, `G7` |
| `S5` the signed form's picture | AC-FA2.4 with AC-FA9.2 | `L10` |
| `R3`, the typed box's sentences | dropped by AC-FA2.2 | `L3`, `L4` |

## 7. Non-goals

- **A lock with no row** ("this screen is it", `FT8`, `D4`), **a failed step that goes on** (`FT9`), **a fall-back after a failed rebuild** (`FT11`, `D7`): each changes Tables R1 to R5 or AC-IB4.2, and belongs to a later round.
- **`S4`** (a signed-form ask refused while a word's `ask_due` is set): it adds a refusal to Table R1 or R2, so it is not in this spec (`CQ-FA6`).
- **A tap outside a sheet or menu, the three meanings of "skip", a wide "do not tap"**: no answer of Table R5 has those effects. Such words are kept words, or the agent asks back.
- **A runner that resumes by itself** when an answer is saved. The launcher is outside Git; §8 names the cost.
- **A second model channel, a pinned model, or screenshots for the agent.**
- **Round 1's rows** (`R1`–`R5`, `S1`, `S2`).

## 8. Residuals

- **The evidence is from a different set-up.** The proof of concept read each answer at once, with a separate model call that also got the screenshot. This spec has the run's agent read on resume, from rows. 58 of the 75 answers were scripted, 37 are on one ask, and no live run used the path. The live AA60 run that the replan places after this round is the first real data point.
- **Code still cannot check meaning.** A checked tap proves that the person's words hold the item's number or text, not that the person meant a tap. A number can be a step number. The guards are the item list on the form, the review of every lock (AC-AS8.3) and `wrong_tap`.
- **A plain "yes" costs a second step.** It is not a checked tap, so it waits for a confirm. "Accept the agent's pick" is the one-press way (`CQ-FA2`).
- **Agreement in words is a word list.** `DR-FA6` reads the opening words of a text, in English. "Yes, the top one", typed on a confirm form that showed the lower item, opens with a word of agreement and names no item, so code reads it as agreement; it binds only if the agent also sends the reading the form showed. An agreement the lists miss costs one more confirm form.
- **Each round of an exchange needs a `--resume`.** With no runner that resumes by itself, a confirm or an ask-back means: answer, resume, answer, resume.
- **A reading that binds at once is acknowledged late.** The agent reads on resume, so the page cannot say what was understood when the answer is saved (AC-FA6.1, AC-FA6.3).
- **The answer text reaches the agent, as a note does today.** It can select only among the answers code offers, and a reading that goes beyond the person's words needs a quote it cannot produce.
- **Kept words have no effect.** A standing rule is recorded and shown in the review; nothing carries it to a later step.

## 9. Clarify

### Answered by the owner, 2026-12-12

- **The replan.** "Approve the replan", to "Do you approve this replan proposal, so I can go on to the spec text for Round 2?".
- **`D5`, when a reading may take effect with no confirm click.** "Only checked taps (Recommended)": no click only when the reading is a tap on one item that passes every code check; one confirm click for everything code cannot check: a stop or a fail, a yes to the agent's own proposal, a reading that rests on the agent's best guess.
- **SPEC-OK.** "Spec ok", to "Do you sign this spec draft (SPEC-OK) with its eight drafting decisions as drafted?".
- **`D6`, who reads the answer, and when.** "The run's agent, on resume (Recommended)": the same agent, with the model picked for the run, reads the answer as its first turn after the pause, before the device session opens; an ask-back pauses the run again without touching the device.

### Drafting decisions, confirmed at SPEC-OK 2026-12-12

| Id | Decision as drafted | Alternative |
|---|---|---|
| `CQ-FA1` | "Passes every code check" (`D5`) includes that the person named the row by marker number or screen text (AC-FA3.2). So code, not the agent, decides that no click is needed, and AC-IB2.3 holds unchanged; no ADR is drafted. | Let the agent's `sure` decide for any pick that passes AC-FA1.3. That changes AC-IB2.3 and would need an ADR. |
| `CQ-FA2` | The form keeps buttons for the answers that name no item, and adds "Accept the agent's pick" (AC-FA2.3). A press is the person's own act and needs no reading. | The box only. Every answer, "yes" included, then goes through a reading and, by `D5`, a confirm. |
| `CQ-FA3` | One box for the whole ask, also when it holds several decisions (AC-FA2.2). The reading says which decision each answer is for. | One box per decision. |
| `CQ-FA4` | A proposal is always one row, shown under its marker number, and is picked by naming the item (AC-FA4.1, AC-FA4.2). Numbers on a form always mean markers. | A numbered list of proposals of its own, which can clash with marker numbers. |
| `CQ-FA5` | No limit on the rounds of an exchange (AC-FA4.4). | A cap, after which the form offers the direct answers only. |
| `CQ-FA6` | `S4` leaves this round, because it changes Table R1 or R2 (§7). | Keep it here and accept a change to the model in Round 2. |
| `CQ-FA7` | The signed form is covered in this round (AC-FA9.2). | The decision form only; alert and sheet asks keep choices A to D. |
| `CQ-FA8` | The agent reads from rows, as the arm C agent sees a screen today; it gets no screenshot. | Send the cited screenshot in the read turn, as the proof of concept did. |
