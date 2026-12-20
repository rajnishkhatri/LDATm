---
type: architecture
title: ADR 0023 — Resolve prose targets by trying the likeliest item under an executable rules model, ask on the screen only when blocked, and remember reviewed locks per app
description: 'Accepted 2026-12-10 by the owner; agent-drafted with the ask-on-screen tasks, from the PLAN-OK plan''s §12 proposal. Amends ADR 0022 on three points. Code may lock a named target when a trial, a probe or an arrival screen confirms it, and every such lock goes to the review. The run-time rules have a normative executable model, rules.py, and the helper is checked against it trace by trace. A per-app locator memory outside Git ranks later trials and never covers a word. Keeps ADR 0022''s seal, review gate and pause, and ADR 0021''s seven tools. The owner accepts it before Wave 1 code (task AS11).'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, author, human-in-the-loop]
---

# ADR 0023. Resolve prose targets by trying the likeliest item under an executable rules model, ask on the screen only when blocked, and remember reviewed locks per app

## Status

**Accepted — 2026-12-10, by the owner.** Asked to give TASKS-OK and accept ADR 0023 with the three recommendations, the owner answered "Approve both". Agent-drafted and filed Proposed the same day with the task list (plan §14, answer 4), and accepted before any Wave 1 code (task `AS11`). Acceptance also approves the locator-memory store outside the run folder and outside Git, which lands in Wave 6.

**Amendment note — 2026-12-12.** Amended by [ADR 0024](0024-let-the-runs-agent-read-a-free-text-answer-and-bind-it-through-code-checks.md) (Accepted 2026-12-12) on one point: a person may answer an ask in free text, the run's agent reads it, and the reading binds only after code checks it against the person's words, with one confirm click unless the person named the item. So the agent may write the answer store, through that check only. Everything else here stands.

**Amendment note — 2026-12-14.** Amended by [ADR 0025](0025-fall-back-to-the-tapped-element-and-leave-deviations-to-the-end-review.md) (Accepted 2026-12-14) on one point: at `finalize`, a word the test names that no screen item shows becomes a deviation for the end review, not a refusal and an ask.

- Raised by the spec [`ldatm-author-ask-on-screen.spec.md`](../../../../sdd/specs/ldatm-author-ask-on-screen.spec.md) (SPEC-OK 2026-12-10) and its plan [`ldatm-author-ask-on-screen.plan.md`](../../../../sdd/plans/ldatm-author-ask-on-screen.plan.md) (PLAN-OK 2026-12-10), which proposes this ADR in its §12. Tasks: [`ldatm-author-ask-on-screen.tasks.md`](../../../../sdd/plans/ldatm-author-ask-on-screen.tasks.md).
- It amends [ADR 0022](0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) (Accepted). It supersedes nothing. At acceptance, ADR 0022 gains a dated note that links here.
- LDATm MVP tooling on open-source subjects. Its numbers are indicative, never ADR 0018 gate-2 evidence.

## Context

ADR 0022 lets only a person bind a prose target that code cannot match to exactly one row. AA60 (seed 8, a WordPress iOS login) showed what that costs (spec §11):

- **Late asks.** Attempts 3 and 4 did every step first, and asked only after `finalize` refused `uncertain_step`.
- **Three pauses for one step.** Attempt 4 paused three times for step 6 and the Expected line: "Continue" (2 rows), "Log In" (3 rows) and "My Site" (0 rows).
- **Noisy forms.** Each form listed 50 to 52 rows.
- **One binding per plan step.** Step 6 needed three bindings, a plan step carries one, and the run ended `no_progress`.

Four forces follow:

- **Most ambiguity is cheap to settle by trying.** "Continue" has two candidates, and the page's button works. "Log In" is a word the test says not to tap. "My Site" is one tap away, on the Posts screen. A person adds little to any of these, and each ask costs a pause.
- **A wrong try is a real risk.** A trial on the wrong item can change data. A wrong item that leaves the screen passes a code check that only sees the screen change (spec §8). So every lock still needs a person's eyes, once, at the end.
- **The rules are too subtle for prose.** Tries, detours, probes, asks and their latches interact. Three review rounds of the prose rules still found serious findings (61, then 44, then 11 of 25 checked; architecture log, 2026-12-10). A search of every reachable state of a model found twenty gaps that row-by-row reading missed.
- **Runs of one app repeat the same words.** A later run of the same app should try first what a reviewed run kept. But a binding confirmed by another run must not count as a pass in this one (owner's `CQ-AS24`: "Try it first").

The owner's directions: try first, lock the first item that code confirms, avoid what the test says not to tap, and ask only when blocked or unsure (`CQ-AS7` to `CQ-AS10`); review only when choices were made, and every lock is one (`CQ-AS23`); try a remembered item first on any build (`CQ-AS24`).

**Alternatives, per sub-decision.** Plan §1 and §4 give the options for the second and third. The first follows the owner's direction.

1. **Who may lock a named target.**
   - (a) A person only, as ADR 0022 is built. Safe, but AA60 attempt 4 shows the cost: three asks, three pauses and forms of 50 rows for one step.
   - (b) The agent's own pick, unchecked. What ADR 0022 replaced: nobody checks a word like "My Site".
   - (c) **Code locks when a trial, a probe or an arrival screen confirms it; every lock goes to the review; the run asks on the screen only when a word is blocked or below `CONFIDENCE_MIN`.** Chosen.
2. **Where the run-time rules live, and how the helper follows them.**
   - (a) Prose rules in the spec, with selftests read from the prose. Three review rounds still found serious gaps.
   - (b) The helper imports `rules.py` through an adapter from real observes to the model's state. `rules.py` is not in the projected skill bundle, so the helper would need a vendored copy. The model's shapes do not fit real runs: `expect` is per prose step, not per act; `stay` "works" when the abstract screen is unchanged; the rebuild is simulated from the test's taps.
   - (c) Selftests generated from Tables R1 to R5 alone. Less code, but a table row tests one guard in isolation. The twenty gaps `explore.py` found were in how rows interact.
   - (d) **The helper mirrors `rules.py` by name and order in a pure module, `author_walk.py`, and `conformance.py` drives both with the model's search traces and fails at the first difference.** Chosen. With it, the walk's state is a fold over `author-steps.jsonl`, not a second `walk-state.json` that can disagree after a crash.
3. **What carries over from one run to the next.**
   - (a) Keep AC-IB3.7's reuse: a sealed sibling run on the same build tree covers a phrase. That is a pass without a try, and it fires on the second run of a build.
   - (b) Read earlier runs' `author-ir.json` files. The spec forbids it (AC-AS8.10).
   - (c) Keep hints in the seal ledger. That mixes provenance with hints.
   - (d) No memory. No new store, but every run ranks from nothing.
   - (e) **A per-app, append-only store under `<subjects_root>/locator-memory/`, outside every run folder and outside Git, written only at a seal or a rejection. It ranks a remembered row first, and never covers a word.** Chosen.

**What each option gives, and loses:**

| Sub-decision | Option | Gives | Loses |
|---|---|---|---|
| Lock | (a) person only | A person on every ambiguous word | Pauses and long forms for words a try settles; one binding per plan step |
| Lock | (b) agent, unchecked | No pauses | Nobody checks intent |
| Lock | (c) code-confirmed, reviewed | Zero asks for AA60 when the agent ranks well; every lock still reviewed | A wrong item that leaves the screen can lock; a wrong try can change data |
| Rules | (b) adapter | One copy of the rules | A vendored model and real facts bent into abstract shapes |
| Rules | (c) table rows only | Less code | Misses how rows interact |
| Rules | (d) mirror plus conformance | "Change `rules.py` first" becomes a test that fails | Two copies to keep in step; a bounded search (28 tests) |
| Memory | (a) old reuse | No new store | A pass without a try |
| Memory | (d) none | No new store | No ranking from earlier reviews |
| Memory | (e) per-app store | Reviewed rows tried first; a rejected row tried last | A new store outside Git; stale rows must work again |

## Decision

We will let code lock a named target when a trial, a probe or an arrival screen confirms it, send every such lock to the end review, keep the run-time rules in a normative executable model that the helper is checked against trace by trace, ask a person on the screen only when a word is blocked or below `CONFIDENCE_MIN`, and keep a per-app locator memory outside Git that ranks later trials and never covers a word.

This amends ADR 0022 on three points:

- **Locks that code confirms, each one reviewed.** For a word with more than one candidate, the run tries the likeliest item first: a remembered row, else the row an instruction in the test singles out, else the agent's ranking. Code confirms only the effect the act declared (`leave` or `stay`) on the next steady screen. A word the arrival screen shows on several rows is locked `shown`. An expected word that no row shows is found with one probe. Every lock is an R3 item in the review. Code never tries a don't-tap word or a conflicting word, and only a person locks a conflicting word. Only a person's answer clears `terminal_anchor_unproven`, as ADR 0022 says.
- **A normative executable model.** [`rules.py`](../../../../sdd/specs/ldatm-author-ask-on-screen.rules/rules.py) holds the refusals, latches, ask causes and answers (spec Tables R1 to R5, generated from it). Where prose and model disagree, the model wins. A rule change edits `rules.py` first, as a spec amendment the owner signs; then `tables.py`, `explore.py` and `conformance.py`; then the helper.
- **A per-app memory that only ranks.** A remembered row is tried first on any build, locks only by working again in this run, and raises R3 again. A row a reviewer rejected is tried last. A `probe` or `shown` lock, or one on the fragile rung, is never written. The memory never covers a word, and no question about it is put to a person.

ADR 0022's seal, its review gate on `authored`, and its pause with no timeout stand. The served, token-bound form stays the one human channel; it gains a decision form with the real screenshot and code-drawn markers. ADR 0021's seven tools stand: `ask` takes both forms, with no eighth tool. Replay, the seal's file list, the replay script's template and the breakers do not change (AC-AS11.3).

**Technical justification:**
- It keeps ADR 0014's rule, "the model proposes; determinism disposes". The agent ranks; code confirms the declared effect; a person reviews.
- Locks are keyed by prose step and word, so one plan step can carry many. That removes the cause of attempt 4's `no_progress`.
- One state, folded from the append-only log, serves the walk, `stamp`, resume and a crash alike.
- `conformance.py` turns "the helper follows the model" into a check that fails, over the same search that found the twenty gaps.
- The memory is a separate, append-only file per app, under its own lock, so it cannot change a seal or a run's outcome.

**Business justification:**
- **User satisfaction (the owner's attention):** AA60 expects zero asks, or one, instead of three pauses. Each form shows only the candidate rows, on the real screenshot.
- **Cost:** fewer pauses mean fewer cache-cold resumes and fewer 14 s session reopens (ADR 0022's estimate). A trial on a row that does nothing costs up to its deadline, at most `TRIAL_CAP` (5) times per word.
- **Time to market:** Wave 1 lands the rules and the walk whole, and AA60 attempt 5 can run after Wave 3.
- **Strategic positioning:** a run's choices are recorded, reviewed and sealed, and the memory makes each later run of the app cheaper without trusting it.

## Consequences

**Good:**
- AA60's "Continue" locks by a trial, "Log In" is never tapped, and "My Site" locks by one probe through "Posts", with no ask (spec §11).
- Asks come on the screen they are about, before the run moves on, and hold only the words that need a person.
- The refusal order and the latches are one tested source. A drift between the model and the helper fails a gate.

**Bad, and accepted:**
- **A wrong item that leaves the screen passes the code check.** Only the step's arrival words, the `wrong_tap` answer and the review catch it (spec §8). A step with no arrival word has no such guard.
- **A trial or a probe can change data.** Trials touch only rows that read the word, and avoided rows are refused.
- **Greedy may pick a different control** than the one the author meant. The review shows each lock with its untried candidates before it reaches the memory.
- **Two copies of the rules.** `rules.py` and `author_walk.py` must change together, and the app keeps a hand copy of the step filter (`arrivalReason`), checked by one no-key test.
- **The model's search is bounded:** 28 small tests, at most 6 to 8 acts each, and three Table R1 rows the search cannot reach. Their row selftests and the AA60 fixture cover them.
- **A new store outside Git.** It needs its own lock, secret skip and selftests, and it can hold stale rows. A stale row is always tried, never trusted.
- **The helper grows.** Three new modules (`author_walk.py`, `author_views.py`, `author_memory.py`), and `author_observe_act.py` gains a rebuild inside `observe`, a `start-record` subcommand and stdin free text.

**What the losing options would have given:**
- A person only: the strongest check on intent, at the cost AA60 showed.
- The agent unchecked: no pauses, and no check.
- An adapter: one copy of the rules, but a vendored model and bent facts.
- Table rows only: less code, and the interaction gaps again.
- The old reuse: no new store, and a pass with no try.
- No memory: nothing new to keep, and no learning across runs.

**Constraints on future work:**
- A run-time rule changes in `rules.py` first, by a spec amendment the owner signs, then the tables, `explore.py`, `conformance.py`, then the helper. A helper change that `conformance.py` rejects is a defect, not a new rule.
- The memory is append-only, per app and platform. A correction is a new line. It is never shared across apps, and device class is never a key.
- A view, the fingerprint, the start record and the memory stay outside the seal, and nothing reads a view as input.
- Anything promoted into the production design needs its own decision on the memory store's place and protection.

**How this sits with other ADRs:**
- **ADR 0022 (Accepted):** amended on the three points above. Its seal, review gate, pause, one-time token and arm C `defer` stand. AC-IB3.7's reuse is retired (`CQ-AS24`).
- **ADR 0021 (Accepted):** arm C stays beside the skill path with seven tools. `act` and `ask` gain fields; no tool is added.
- **ADR 0014 (Accepted):** code still decides; the agent's `confidence` can only cause a refusal, never a pass.
- **ADR 0016 (Proposed):** replay is untouched, so its non-adaptive replay principles hold as they do under ADR 0022.
- **ADR 0012 (Accepted):** the seal ledger keeps its chain shape. The memory is a separate file and carries no provenance.

## Compliance

- **Automated, the model (`docs/sdd/specs/ldatm-author-ask-on-screen.rules/`):** `explore.py` over `tests.py` reports no dead end, refused next move, wrong seal, code lock on a due word, avoided row tapped or conflicting word tried; `conformance.py` exits 0, comparing `rules.py` and `author_walk.py` call by call, and the five table names and orders.
- **Automated, helper selftests (`python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`):** one named case per row of Tables R1 (22), R2 (3), R3 (4), R4 (11) and R5 (7), with a meta-check that fails when a row has no case; a run whose words all work on the first trial pauses zero times; a run with no lock and no detour stamps the same IR and script bytes as before; the memory's concurrency, secret skip and no-hit rules.
- **Automated, app no-key tests (`npm --prefix tooling/ldatm-app test`):** the closed set is still seven names; the app's `arrivalReason` picks the same steps' acts as the helper's `step_acts` on one log; free text travels on stdin, never argv.
- **Automated, every wave gate:** `git diff` is empty under `tooling/ldatm-authoring-skill/`, and on `enforce_breaker`'s counting, the seal's file list, the replay template and the replay functions; `git status` shows no run artifact, page source, screenshot, transcript or locator-memory file.
- **Manual, before any Wave 1 code:** the owner accepts this ADR (task `AS11`).
- **Manual, before Wave 2's arm C code:** the owner re-approves the arm C policy rows for `mcp__ldatm__ask` (`CQ-AS94`, task `AS12`).
- **Manual, after Wave 3, when the owner asks:** AA60 attempt 5, one live run, measured against spec §11 and DR-AS1 to DR-AS7 (task `AS14`).

## Notes

Author: agent-drafted with the ask-on-screen task list, 2026-12-10, from the plan's §12 proposal.
Approved by / date: —
Superseded date: —
Last modified / by / what: 2026-12-10 / agent / filed Proposed.
