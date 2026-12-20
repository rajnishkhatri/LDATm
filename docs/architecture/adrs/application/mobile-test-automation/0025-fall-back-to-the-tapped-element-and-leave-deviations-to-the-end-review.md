---
type: architecture
title: ADR 0025 — Match a test's words by text first, fall back to the element the step tapped, and leave each deviation to the end review
description: 'Accepted 2026-12-14 by the owner, who asked for it after the seventh AA61 run. At finalize, a word the test names that no screen item shows no longer refuses the run and calls for an ask. It becomes a deviation: the element the step''s own act tapped stands in for the word, or, when the step tapped nothing, the deviation says so. Each deviation is one item of the one review at the end, where the person accepts the run as passed with deviations or rejects it for a rerun or a fail. Amends ADR 0022 and ADR 0023 on one point.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, author, human-in-the-loop]
---

# ADR 0025. Match a test's words by text first, fall back to the element the step tapped, and leave each deviation to the end review

## Status

**Accepted 2026-12-14, by the owner.** On the voice call after the seventh AA61 run, the owner chose this design and then said "Let's go straight to making the changes. Our intention is to have minimal interruptions." and "we need to add it as ADR". Agent-drafted the same day, with the code.

- Amends [ADR 0022](0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) and [ADR 0023](0023-resolve-prose-targets-by-trying-first-under-an-executable-rules-model.md) on the one point under Decision. It keeps everything else in both.
- The rule is AC-AS8.12 of [`ldatm-author-ask-on-screen.spec.md`](../../../../sdd/specs/ldatm-author-ask-on-screen.spec.md), amended the same day. It closes finding `L28` on the [ask-on-screen task list](../../../../sdd/plans/ldatm-author-ask-on-screen.tasks.md).

## Context

ADR 0023 lets code lock a word the test names when a trial confirms it, and asks a person only when blocked. At `finalize`, every word the test names had to be covered: one screen item showing the word, a lock, a typed word or a don't-tap word. A word that nothing covered refused the run with `uncertain_step`, and the agent asked about each such word.

The seventh AA61 run showed that this ends in a dead end. The test says "+", "Post" and "Gallery"; the app labels those controls "Create", "Blog post" and "Gallery block". The test says "My Site" and "Add Media"; the app never shows either. The run did every step on the phone, and the script passed stamp and lint. Then `finalize` refused six such words. Five asks followed. The person answered `go_on`, which by the answer table changes nothing, and `finalize` refused the same words again. No answer the form offered could settle a word whose control is on no screen. The run spent about $6 after its steps were done and ended unauthored.

The owner wants the run to finish with as few interruptions as possible, and to keep the final word with a person.

**Options considered.**

| Option | For | Against |
|---|---|---|
| A. Keep the refusal; make `go_on` lock the word | Small change | Still one ask per word, mid-run; a lock with no row means nothing to replay |
| B. A list of aliases from test words to app labels | No ask once the list exists | Someone keeps the list; a new app or test starts empty |
| C. Match by accessibility id instead of text | Stable ids | The test's words are not ids; same dead end for "+" |
| **D. Text first; else the element the step's own act tapped; record each fallback as a deviation, decided once in the end review** | No mid-run ask for these words; the element is already the one the script taps; the person sees every fallback | A wrong tap that the text would have caught is only caught at the review |

## Decision

We will match each word the test names by text first, fall back to the element the step tapped, and leave each fallback to the end review (option D).

1. **Text first.** A word stays covered as before: one screen item showing it, a lock, a typed word or a don't-tap word.
2. **Then the tapped element.** At `finalize`, a word that nothing covers becomes a deviation. When a step's act of the word's prose step was kept, the deviation is `element`: it names that act's element by its screen text, id and rung. The script already taps that element, so replay fails if it is missing.
3. **Else the gap is named.** When no kept act names the word's prose step, the deviation is `missing`: the step was skipped, or done by a helper.
4. **No refusal, no ask.** `finalize` no longer refuses `uncertain_step` for a word the test names. It still refuses it for a phrase the agent listed that fails C2.
5. **One decision at the end.** Each deviation is one R2 item of the review. Approving the review accepts every deviation: the run is authored, and `author-meta.json` records `deviations` and `passed_with_deviations: true`. Rejecting a deviation leaves the run unauthored, and the person reruns or fails it.
6. **The amendment.** In ADR 0022 and ADR 0023, an uncovered word needed a person's answer before the run could end. It now needs the person's approval of the review, which shows it.

## Consequences

**Good.**
- A run whose steps all worked ends in one review, not one ask per word.
- The review shows what the test said and what the run used instead, side by side.
- The words the person accepts are what a later intake can offer as candidates for the same app.

**Bad, and accepted.**
- A tap on the wrong element passes the run's own checks and is caught only by the person at the review.
- A `missing` deviation can hide a step that was never done. The review names it as such.
- Changing the test's own words to match the app is not part of this decision. It stays a separate change to the test and to intake.

## Compliance

- The rules model (`rules.py`) gives `finalize` the same outcome as the helper. `conformance.py`, `tests.py` and `explore.py` pass.
- The walk's selftests hold an `element` and a `missing` deviation, and a word that text still covers.
- The helper's selftests show a run with a deviation going to the review and not refusing.
- A copy of the seventh AA61 run reaches the review with six deviations.

## Notes

- Indicative only: an open-source subject, before gate 1. Nothing here is ADR 0018 gate-2 evidence.
- Words that block in the middle of a run (an ask with cause `no_candidate`) still ask. Moving them to the end review too is not decided here.
