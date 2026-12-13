---
type: architecture
title: ADR 0024 — Let the run's agent read a person's free-text answer, and bind it only through code checks or one confirm click
description: 'Accepted 2026-12-12 by the owner; agent-drafted with the free-text answer tasks, from the PLAN-OK plan''s §9 proposal. Amends ADR 0022 and ADR 0023 on one point. A person answers an ask in free text, bound to a one-time token as before. The run''s own agent reads the text on resume and returns a structured reading. Code checks the reading against the person''s words and the signed answer tables, and binds it with no click only when the person named the item by marker number or screen text; anything else waits for one confirm click. The agent can now write the answer store, but only through that check. The seal, the review of every lock, the pause and the rules model stay.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, author, human-in-the-loop]
---

# ADR 0024. Let the run's agent read a person's free-text answer, and bind it only through code checks or one confirm click

## Status

**Accepted — 2026-12-12, by the owner.** Asked "Do you give TASKS-OK and accept ADR 0024, with the three recommended answers to the open items?", the owner answered "Approve both". Agent-drafted and filed Proposed the same day, after the owner's "Plan ok" to the plan's five recommended answers, of which answer 5 says to raise this ADR. Accepted before any code (task `FA11`). Acceptance does not approve the arm C policy rows; they get their own approval before Wave 2 code (task `FA12`).

- Raised by the spec [`ldatm-author-free-text-answer.spec.md`](../../../../sdd/specs/ldatm-author-free-text-answer.spec.md) (SPEC-OK 2026-12-12) and its plan [`ldatm-author-free-text-answer.plan.md`](../../../../sdd/plans/ldatm-author-free-text-answer.plan.md) (PLAN-OK 2026-12-12), which proposes this ADR in its §9. Tasks: [`ldatm-author-free-text-answer.tasks.md`](../../../../sdd/plans/ldatm-author-free-text-answer.tasks.md).
- Amends [ADR 0022](0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) and [ADR 0023](0023-resolve-prose-targets-by-trying-first-under-an-executable-rules-model.md) on the one point under Decision. It keeps everything else in both.

## Context

ADR 0022 binds prose intent through a person: when the agent cannot settle a named target, a person answers on a local form, and the answer is bound to a one-time token. ADR 0023 keeps that, and lets code lock a target that a trial confirms. In both, the person's answer is a fixed choice: a row, or an item's exact screen text that code matches to one row. The agent cannot write the answer store.

The live runs of 2026-12-11 and 2026-12-12 showed where the fixed choice fails. The typed match refused a visible title, because a button and its label both carry it. It refused the test's own word, because no row shows it. A note beside an answer binds nothing. The owner asked for the answer to be free text that the agent reads for intent, with code checking what the agent then does, not the person's words.

A throwaway proof of concept (outside Git, offline, 75 answers on 11 recorded asks) showed that reading for intent works on those asks. It also showed the limit: code refused none of the 75 readings. Code can check that a reading is possible on the screen. It cannot check that the reading is what the person meant. The one reading the owner called wrong was held only by a confirm click.

**Options considered.**

| Option | For | Against |
|---|---|---|
| A. Keep fixed choices; fix the typed match (one item for a button and its label) | No model in the answer path | Still exact text; still no way to say "the second one" or "not this, try the menu" |
| B. Free text; a reading that passes the code checks always binds | Fewest clicks | The agent's reading of a "yes" or of a place ("the top one") binds unseen; a hidden instruction in a row's text could steer it |
| C. Free text; every reading waits for a confirm click | The person sees every binding | A click after every answer, also after "2" |
| **D. Free text; a reading binds with no click only when the person's own words hold the item's marker number or screen text; anything else waits for one confirm click** | Code, not the agent, decides when no click is needed. The common answers ("2", the item's text) cost no click. | Code still cannot check meaning: a number can be a step number |

## Decision

We will let the run's own agent read a person's free-text answer, and bind the reading only through code checks or one confirm click (option D).

1. **The person's words stay bound as before.** Each form has a one-time token, and takes one submit. The answer text is recorded verbatim.
2. **The agent reads; it does not decide.** On resume, before any device session opens, the run's agent gets the text as a tool result and returns a structured reading through one tool. That read turn has two tools and no device.
3. **Code checks the reading.** Each answer in it must quote the person, must be one the signed tables offer the decision, and a picked row must be one that can be picked. A reading that fails binds nothing.
4. **Code decides whether a click is needed.** A reading binds at once only when every answer is a pick of a row the person named by marker number or by screen text. Everything else (a stop, a yes to the agent's own pick, a pick by place) waits for one confirm click on a form whose lines code writes.
5. **The agent may now write the answer store, through that check only.** This is the amendment to ADR 0022 and ADR 0023: a binding is a person's press, or a reading that code checked against the person's text.
6. **The rules do not change.** A reading selects among the answers of Tables R4 and R5. The executable model, the walk, the seal and replay are untouched.

## Consequences

**Good.**
- A person answers in their own words, and can name any item on the screen.
- The agent gains no power to move the walk: every effect is one the signed tables already give a person's answer.
- Every lock still goes to the review, now with the words that led to it.

**Bad, and accepted.**
- A model is in the answer path. A reading can be possible and wrong. The guards are the name check, the confirm click, the review of every lock and `wrong_tap`.
- The subject app's page source shapes what the agent reads the answer against. A hidden instruction in a row's text can at most win a confirm form, whose line code writes from the row.
- Each confirm or ask-back costs another resume and a few model turns from the run's caps.
- The evidence is offline and mostly scripted. The first live run on this path is the first real data point.

## Compliance

- The helper's selftests hold one hand-written reading per refusal reason and per outcome; none calls a model.
- `conformance.py` and `explore.py` pass unchanged at every gate; `git diff` shows no change in the rules folder or `author_walk.py`.
- The arm C guard probe shows: in a read segment, the six other tools are denied and `read_answer` is allowed; in a device segment, `read_answer` is denied; a gate that throws blocks.
- The arm C policy file carries the changed rows, with the owner's quoted approval, before arm C code.

## Notes

- Indicative only: an open-source subject, before gate 1. Nothing here is ADR 0018 gate-2 evidence.
- Later rounds of the replan (a lock with no row, a failed step that goes on, a fall-back after a failed rebuild) change the rules model and are not decided here.
