---
type: architecture
title: ADR 0022 — Bind prose intent through a person, pause without a timeout, gate authored on review, and seal what replay runs
description: 'Accepted 2026-12-09 by the owner; agent-drafted the same day from the owner''s direction after the intent-sync spike. The Author stage routes each step by certainty that code decides: steps whose arrival anchor, prose targets and lack of helper steps code confirms go fast; anything else pauses the run with a proposal on one served, token-bound form, with no timeout, and resumes from saved state (arm C through a PreToolUse defer on a seventh tool). A person reviews deviations, helper steps and ambiguities before authored. At authored the replay artifacts are sealed in a hash-chained ledger outside the run folder, and replay refuses any change. Reverses AC-SA1.5 only for assists a reviewer approved, built behind a data gate. Keeps ADR 0014''s code-decided arrival; sits with ADR 0016''s non-adaptive replay; amends ADR 0021''s six-tool list on acceptance.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, author, human-in-the-loop, provenance]
---

# ADR 0022. Bind prose intent through a person, pause without a timeout, gate `authored` on review, and seal what replay runs

## Status

**Accepted — 2026-12-09, by the owner.** Asked "Do you accept the spec (with CQ-IB8 and CQ-IB9 as drafted) and ADR 0022?", the owner answered "Accept both". Agent-drafted and filed Proposed the same day.

**Amendment note — 2026-12-10.** Amended by [ADR 0023](0023-resolve-prose-targets-by-trying-first-under-an-executable-rules-model.md) (Accepted 2026-12-10) on three points: code may lock a target that a trial, a probe or an arrival screen confirms, and every such lock goes to the review; the run-time rules live in an executable model, `rules.py`, that is normative; a per-app locator memory outside Git ranks later trials and never covers a word. This ADR's seal, review gate and pause stand.

**Amendment note — 2026-12-12.** Amended by [ADR 0024](0024-let-the-runs-agent-read-a-free-text-answer-and-bind-it-through-code-checks.md) (Accepted 2026-12-12) on one point: a person may answer an ask in free text, the run's agent reads it, and the reading binds only after code checks it against the person's words, with one confirm click unless the person named the item. So the agent may write the answer store, through that check only. Everything else here stands.

**Amendment note — 2026-12-14.** Amended by [ADR 0025](0025-fall-back-to-the-tapped-element-and-leave-deviations-to-the-end-review.md) (Accepted 2026-12-14) on one point: at `finalize`, a word the test names that no screen item shows becomes a deviation for the end review, not a refusal and an ask.

- Raised by the spec [`ldatm-author-intent-binding.spec.md`](../../../../sdd/specs/ldatm-author-intent-binding.spec.md) (SPEC-OK 2026-12-09), from the owner's direction of 2026-12-09 in §11 of the [intent-sync spike](../../../../research/mobile-test-automation-ldatm-intent-sync-spike.md).
- It is the follow-up ADR that [`ldatm-pipeline-hardening.spec.md`](../../../../sdd/specs/ldatm-pipeline-hardening.spec.md) §4 deferred the interactive review loop to.
- LDATm MVP tooling on open-source subjects. Its numbers are indicative, never ADR 0018 gate-2 evidence.
- It amends [ADR 0021](0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md)'s tool list from six to seven, once arm C's policy table is approved and the tool is built. ADR 0021 carries a dated note of 2026-12-09 that links here. It supersedes nothing.

## Context

AA60 asked the Author agent to reach "the My Site screen". That screen shows "LDATm Localhost Test Site", `site-title-button` and the `Blog Details Table`; only the Posts screen's back button says "My Site". The prose names a screen by the label other screens give it. No locator can match that, and today the agent binds it alone, with nobody checking. Four forces follow:

- **Intent needs a person, and asking costs attention.** Models misjudge when to ask (spike research §7), so code must decide when a step is certain. Approval prompts on routine steps get approved unread, so asks must stay rare.
- **A person can take hours.** The owner ruled out a timeout: an ask pauses until answered. A process that waits that long pins the device and outlives Appium's idle timeout. Arm C runs in `dontAsk`, which denies `AskUserQuestion` and never calls `canUseTool` (SDK mirror `permissions.md#dont-ask-mode-dontask`).
- **Nothing waits for arrival.** Replay reads the page once after a tap (`author_stamp.py` lines 713–725), the async-wait shape that research §3 and §8 name as the largest flake class.
- **Nothing proves the replayed test is the reviewed one.** `stamp`'s hashes sit beside the files they describe in a writable run folder, replay never checks them, and `intake.json` is not sealed. The subjects workspace is not a Git work tree, and run artifacts never enter this repository.

**Alternatives, per sub-decision:**

1. **The human channel.**
   - (a) Each arm's native channel (spike S2-B): host chat for arms A and B, `AskUserQuestion` for arm C. Arm C would leave `dontAsk`, so every row of the approved AA43 policy changes, and chat answers are neither bound nor recorded.
   - (b) One served form that fails closed at a timeout (S2-A as first recommended). The owner rejected the timeout.
   - (c) **One served, token-bound form on every arm, with pause and resume behind it** (S2-A's form, S2-C's state mechanism). Chosen.
2. **The review.** (a) Reuse `pass_with_deviation` at replay (S4-B): the test is `authored` before anyone approves it, and review repeats per run. (b) Review in chat or a diff (S4-C): unbound, and the agent relays the approval. (c) **An authoring-time served review form that decides `authored`** (S4-A). Chosen.
3. **Proving nothing changed.** (a) Today's hashes beside the files. (b) A Git commit: no work tree, and run artifacts stay out of this repository. (c) **A manifest plus an append-only, hash-chained ledger outside the run folder, checked by replay.** Chosen. (d) Signing or anchoring the chain (ADR 0012's load-bearing half). Deferred to production hardening.
4. **Surprises at replay.** (a) Prevent only, never branch (S3-C). (b) Global allow-listed handlers (S3-B): they fire anywhere and can hide defects. (c) **Authored, exact, reviewed assists, behind a data gate** (S3-A). Chosen, because the owner asked for assists at replay; built only once an interstitial is recorded (0 in 390 recorded screens so far).

**Trade-off matrix for the human channel** (weights are the agent's reading of this phase, for the owner to adjust; 3 = best):

| Factor | Weight | (a) native per arm | (b) form + timeout | (c) form + pause/resume |
|---|---:|---:|---:|---:|
| Owner's "pause until answered" | 3 | 2 | 0 | 3 |
| One recorded, token-bound evidence shape on every arm | 3 | 0 | 3 | 3 |
| Keeps arm C's approved `dontAsk` policy | 2 | 0 | 3 | 2 |
| Device and cost while a person thinks | 2 | 1 | 1 | 3 |
| Build cost | 1 | 3 | 2 | 1 |
| **Weighted total** | | **11** | **19** | **29** |

Option (c) loses a point on arm C's policy because it adds a seventh tool and a `defer` hook, which need a newly approved table. It loses on build cost because pause, device close, resume and rebuild are new code.

## Decision

We will route every authored step by certainty that code decides, send every uncertain step to a person through one served, token-bound ask that pauses the run with no timeout, gate `authored` on a person's review whenever a deviation, helper step, ambiguity, uncertainty or setup substitution occurred, and seal what replay runs at `authored` so replay refuses any change.

- **Certainty is code's call.** A step goes fast only when its arrival anchor is unique after the tap and absent before (C1), every target the prose names matches exactly one visible row or a confirmed binding (C2), and no helper step was needed (C3). The agent may always ask; it can never declare a step certain.
- **Arrival is a deterministic wait.** Every navigating step carries an arrival anchor the agent names after it has seen the screen. `stamp` checks it on the recorded screens, and replay waits for it after the gesture and fails at the step's bound. The in-progress query becomes optional.
- **One human channel, three arms.** The helper serves the ask and the review on a local form bound to a one-time token, the AC-H4.1 mechanism. The answer goes into the IR as concrete anchors plus a binding record; replay uses only the anchors.
- **Pause, then resume where it stopped.** While an ask or a review waits, the run saves its state, closes the Appium session and leaves the simulator booted. On resume it reopens the session with `noReset`, checks the screen, rebuilds by replaying committed steps if needed, and stays paused if that fails. Arm C pauses through a `PreToolUse` hook that returns `defer` on a seventh tool, `ask`, and resumes the same `session_id`, without leaving `dontAsk`.
- **Review decides `authored`.** Approve seals; reject ends `attempted_and_failed` with the reviewer's reason. The model never sees or makes the decision.
- **The seal.** A manifest of every file replay reads and every input the test was authored from, plus the review decision, goes into the run folder; its hash goes onto a hash-chained ledger under the subjects root. Replay recomputes both before its first gesture.
- **AC-SA1.5 is reversed for one case only:** an assist a reviewer approved, built behind its data gate. Every other guard still fails the replay and never branches.

**Technical justification:**
- It keeps ADR 0014's rule, "the model proposes; determinism disposes": the model names anchors and proposes bindings, and code or a person disposes.
- It closes the P11 race with a condition wait, the best-evidenced synchronization fix in the research (spike S1).
- One evidence shape on every arm keeps the arms comparable (ADR 0021's R7) and puts every human decision in the run folder, bound to a token.
- `defer` lets arm C's process exit while a person thinks, so a pause costs no model calls and holds no process.
- The seal turns "the files agree with each other" into "these are the files that were approved", which replay can check without a person.

**Business justification:**
- **User satisfaction (the owner's trust):** every judgment that matters reaches a person with its evidence, and nothing is skipped or bound silently.
- **Cost:** asks are rare by construction; a pause spends nothing; no model runs at replay. The known cost is about 14 s to reopen a warm session per ask (rehearsal R02–R05, indicative) and a cache-cold first turn after a resume.
- **Time to market:** Wave A (arrival and the seal) needs no human channel and lands first.
- **Strategic positioning:** a sealed, reviewed, replayable test is the audit answer the production design will need, and the ledger's shape matches ADR 0012's chain.

## Consequences

**Good:**
- AA60's "My Site" becomes one ask with a proposal, answered once, then a concrete anchor.
- A wrong or slow screen fails at a bounded wait with evidence, instead of on one read.
- A test that changed after approval can't replay as if it hadn't.

**Bad, and accepted:**
- **New surface.** Ask, pause, resume, rebuild, review and seal are new helper paths, and the stamped template, replay runtime and verdict change (Ask-first seams).
- **Arm C grows.** A seventh tool, a `defer` hook, a paused exit and `--resume`. The resume handshake is documented only on an upstream page the SDK mirror lacks, so it stays provisional until a live defer-and-resume run passes.
- **Arms A and B** wait through slice polling and end the chat turn paused; that is a skill-prose contract, not a code guarantee.
- **Rebuild under `noReset`** can fail on flows that change app data; the run then stays paused for the person.
- **The ledger is not signed or anchored.** It detects change by anyone who does not also rewrite the ledger consistently. It does not stop a same-host actor who does (ADR 0012's point). That waits for production hardening.
- **Assists** add a branch to replay once built. They are exact, observed, reviewed and counted, but they are still a branch.

**What the losing options would have given:**
- Native per-arm channels: no helper change, but three evidence shapes, arm C out of `dontAsk`, and unbound chat answers.
- A form with a timeout: simpler state, but it fails runs the owner wants paused.
- Replay-time `pass_with_deviation`: already built, but the test is `authored` before anyone approves it.
- Global handlers: cover unseen surprises, but hide defects by design.
- Prevent-only: the strongest repeatability, kept as the first choice wherever setup can prevent the surprise.

**Constraints on future work:**
- A new route condition, trigger or assist kind needs a spec change, not a prompt change.
- The ledger is append-only. A correction is a new line, never an edit.
- Anything promoted into the production design signs or anchors the chain first.

**How this sits with other ADRs:**
- **ADR 0014 (Accepted):** arrival stays a code decision. This ADR adds a person, not a model, as the second authority.
- **ADR 0016 (Proposed, the o7 interpreter):** its principles hold for LDATm's Python replay: no model, `healPolicy` NONE, bounded waits that fail. The arrival wait is a bounded synchronization wait, not a heal. An approved assist is an authored opcode, not a search. If ADR 0016 is accepted, its closed opcode set and conformance corpus need the same assist opcode before o7 can replay such a test. This ADR does not modify ADR 0016.
- **ADR 0021 (Accepted):** arm C stays beside the skill path. Its "exactly six in-process tools" becomes seven on acceptance, and its rule "a new tool for the loop needs a spec change" is met by the spec above.
- **ADR 0012 (Accepted):** the ledger reuses its chain shape. Its anchoring is deferred here, as stated.

## Compliance

- **Automated, helper selftests (`run_selftests.py`):** the three must-fail fixtures (F02-like, F05-like, AA60 without its anchor) are caught; `stamp` and `finalize` refuse a missing or non-distinguishing anchor; replay refuses a changed file, a broken chain and a missing manifest for a ledgered run; an unbound or second answer is rejected; `finalize` refuses an uncertain step without an answered ask and sends a triggered test to review.
- **Automated, app no-key tests (`npm --prefix tooling/ldatm-app test`):** the closed set is exactly seven names; the `ask` hook returns `defer` with no bound answer and `allow` with one; no allow rule names `ask`; `tool_deferred` exits with the paused code, never success.
- **Automated, guard checker:** `cas_guard_check.mjs` exits 0 on `tooling/ldatm-app` (no `always_ask` or ask rule on a `defer` tool under `dontAsk`).
- **Manual, before any arm C code (done 2026-12-09):** the owner approves [the arm C policy table](../../../../sdd/plans/ldatm-author-intent-binding.permission-policy.md), quoted in that file.
- **Manual, once, before arm C relies on resume:** one live defer-and-resume run, owner-approved, under a cost cap.
- **Manual, at acceptance (done 2026-12-09):** ADR 0021 gains a dated note that links here (the tool list becomes seven), and this ADR links back.
- **Manual, Wave C gate:** the owner confirms an interstitial was recorded before any assist code.

## Notes

Author: agent-drafted (sdd-spec plan pass, 2026-12-09).
Approved by / date: the owner / 2026-12-09 ("Accept both", with the spec's SPEC-OK).
Superseded date: —
Last modified / by / what: 2026-12-09 / agent, at the owner's acceptance / status Accepted; ADR 0021's dated note added and linked. Decision unchanged.
Prior modification: 2026-12-09 / agent / filed Proposed.
