---
type: architecture
title: ADR 0026 — Run the intake agent before the author, and hand the author what earlier runs used
description: 'Accepted 2026-12-15 by the owner. After the intake form is approved and before the author''s first model call, the Author app runs a small read-only intake agent over earlier runs that code picks. Code checks its list, saves it in the run folder, and puts it in the author''s first message as suggestions. The author still confirms each item on the live screen, and the end review names a deviation that matches an earlier passing run. No ask or coverage rule changes.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, author, intake, agent-sdk]
---

# ADR 0026. Run the intake agent before the author, and hand the author what earlier runs used

## Status

**Accepted 2026-12-15, by the owner.** The owner saw that runs keep asking what earlier runs already answered and said "lets first work on connecting the intake agent output to authoring agent input". After reading the design, the owner added the 10-test validation suite and said "Yes, build it". Agent-drafted the same day, with the code.

**Amendment note — 2026-12-19.** Amended by [ADR 0028](0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md) (Accepted 2026-12-19) on one point. AC-26.6 starts the author with no list when the intake agent fails. One case is added: when the intake agent ends on a usage-limit or an auth fault, the author loop isn't started, and the run ends with that reason. Every other failure of the intake agent still starts the author with no list.

- Builds the real agent of the [intake agent brief](../../../../sdd/specs/ldatm-intake-agent.brief.md), whose Console trial ran on 2026-12-14. It changes one point of the brief: the owner sees the agent's report in the run viewer and the end review, not on the intake form.
- Runs inside the local Author app of [ADR 0021](0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md). Nothing is hosted.
- Changes no rule of [ADR 0022](0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md), [ADR 0023](0023-resolve-prose-targets-by-trying-first-under-an-executable-rules-model.md) or [ADR 0025](0025-fall-back-to-the-tapped-element-and-leave-deviations-to-the-end-review.md).

## Context

The author agent starts each run knowing nothing of earlier runs. In the six `gallery-block` runs of 2026-12-12 and 2026-12-13 the owner answered 18 questions, and 8 were repeats. Runs 4 to 7 each asked about "My Site". Earlier passing runs had already tapped the controls the test calls "+", "Post" and "Gallery", which the app labels otherwise.

The locator memory of AC-AS9 can't help here. It learns only from sealed runs, and no `gallery-block` run of the app was sealed. It names a row only among the rows whose text matches the word, so it has nothing to offer for "+".

The intake trial showed that a small agent can read earlier runs and say, for each step, what worked before. Its report covered 11 of the owner's 18 questions. But nothing carried the report into a run.

**Options considered.**

| Option | For | Against |
|---|---|---|
| A. Run the agent before the intake form and show its report there, as the brief planned | The owner can correct the intent before the run | A model call before approval, which today's intake rule forbids; up to 2 more minutes before the form opens |
| **B. Run it after the form is approved, before the author; put its checked list in the author's first message** | No new click, no rule change; the author tries the earlier items first | A wrong reading of the test reaches the author unchecked; the author may still ask where the rules make it |
| C. B, plus let a confirmed candidate cover the word in the helper | Fewer end-review items | Changes signed coverage rules and the rules model |
| D. Rely on the locator memory alone | Already built | Covers no word whose text the screen doesn't show; learns only from sealed runs |

## Decision

We will run the intake agent after the intake form is approved and before the author's first model call, and hand the author its checked list (option B).

1. **Code picks the runs.** The earlier runs are the other run folders beside this one with the same platform, and the same app id where both runs record one. The same test is the same test file name. Code takes up to 4 runs of the same test: passing runs first, then Author app runs that asked questions, then others, newest first in each group. It adds the newest passing run of each of the 2 other tests whose wording is closest. A run counts as passing when its replay verdict is PASS.
2. **Code picks the files.** From each run: its script, its `author-plan.json`, and a digest of its questions and answers that code builds. No screen, transcript, log or `.env` file is given.
3. **The agent reads only those files.** It has two tools: one reads a file by the name code gave it, and one hands back its list. Every built-in tool is removed, the permission mode is `dontAsk`, and a closed-set guard denies any other tool. Its caps are 15 turns, $0.75 and 5 minutes, and its model is the run's model.
4. **A fixed output.** The agent hands back the test's intent, candidates for each step, earlier answers and open questions through the second tool, whose input schema the SDK checks. The SDK's `outputFormat` is not used: it adds a tool of its own, and the docs mirror doesn't say whether the closed-set guard and `dontAsk` would let it through.
5. **Code checks the list.** It keeps a candidate only when its locator appears word for word in the files of the run it names, and records the rest as dropped. The first list with a miss is sent back once, so the agent can copy the locator exactly. Code sets whether each run passed from its verdict, and never marks a failed run's candidate as the one to try first. It copies each earlier answer's question and answer from the run's digest, with what the answer did written by code from the specs (Table R5 of the ask spec, AC-IB3.5). The agent's own line on an answer is kept as its reading and shown as such. Both rules came from Tier 1 of the validation suite on 2026-12-15. It writes `intake-report.json` in the run folder. The agent's session runs in an `intake-agent` folder inside the run folder, so the run viewer still finds one transcript for the run.
6. **The author gets suggestions.** The first message lists the candidates and earlier answers for each step, marked as data from earlier runs. The system prompt says to try an earlier item first, and to tap the item an earlier passing run used when the test's word shows under another name, instead of asking.
7. **The review says when it matched.** A deviation of ADR 0025 whose element is a passing earlier run's first candidate for that step names that run.
8. **Nothing else changes.** A candidate is never a lock: only a trial on the live screen locks a word, and the coverage, ask and memory rules stay as they are.

### Acceptance criteria

- **AC-26.1** WHEN a run starts that is not a resume, and code finds at least one earlier run, the app shall run the intake agent once, before the author agent's first model call.
- **AC-26.2** IF code finds no earlier run, THEN the app shall make no intake model call, record why in `intake-report.json`, and start the author with no list.
- **AC-26.3** The intake agent shall be able to call only its read tool and its list tool, and the read tool shall read only a file name in the list code picked.
- **AC-26.4** WHEN the intake agent returns a list, the app shall keep only candidates whose locator appears word for word in the files of the run each one names, and record each dropped candidate with its reason.
- **AC-26.4a** WHEN the intake agent marks a failed run's candidate as the one to try first, the app shall clear that mark.
- **AC-26.4b** WHEN the checked list holds an earlier answer, the app shall give what the answer did in code-written words, and shall label the agent's line on it as the intake agent's reading, not the person's words.
- **AC-26.5** WHEN the checked list holds a candidate or an earlier answer, the author's first message shall carry it inside tags that mark it as data from earlier runs.
- **AC-26.6** IF the intake agent fails, hits its turn cap or spending cap, or runs past 5 minutes before it hands back a list, THEN the app shall record the reason and start the author with no list. With no cost figure from the loop or its transcript, the report counts the whole $0.75 cap.
- **AC-26.7** The app shall subtract the intake agent's spend and time from the run's stop-loss, on the first segment and on every resume.
- **AC-26.8** WHEN a run resumes after a pause, the app shall not run the intake agent again.
- **AC-26.9** WHEN a deviation's element is the first candidate a passing earlier run gave for that prose step, its review item shall name that run.

## Consequences

**Good.**
- The author starts knowing what earlier runs of the same app tapped, and what the person answered.
- On the seventh AA61 run, "+", "Post", "Gallery" and the second "+" had a passing run's item, so the agent need not ask.
- The `intake-only` command runs the agent with no device, so the 20 runs of Tier 1 of the validation suite cost $15 at most.

**Bad, and accepted.**
- A run costs about $0.30 and a minute more when earlier runs exist.
- The owner doesn't see or correct the stated intent before the author starts. A wrong intent can mislead the agent; the live screen and the end review still decide.
- Rules still make the author ask before a helper step or a skipped prose step, even when an earlier answer exists. Reusing a person's answer is a separate decision.
- Run files are sent to the model as the author's own are. This stays limited to open-source and synthetic subjects before ADR 0018 gate 1.

## Compliance

- No-key tests in `tooling/ldatm-app` cover the run picking, the file digest, the locator check, the options, every result subtype, the report, the first-message list, and a runner run that skips intake when no earlier run exists.
- The helper's selftests cover a review item that names a matching earlier run.
- The validation suite in the intake brief: Tier 1 with the `intake-only` command, and Tier 2 live runs after the owner approves the spend.

## Notes

- Indicative only: an open-source subject, before gate 1. Nothing here is ADR 0018 gate-2 evidence.
- The helpers changed, so this is a new eval version; the owner labels it in `prompt-versions.md`.
