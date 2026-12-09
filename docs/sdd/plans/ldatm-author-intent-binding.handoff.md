# Handoff — spec and ADR: intent binding, arrival, human review and a provenance seal for the Author agent

**Date:** 2026-12-09. **This is SDD Stages 2–4 (spec, clarify, plan, tasks) plus one ADR, not implementation.**

Start by loading `sdd-spec`. Then load:
- `cas-guard` before designing arm C's ask tool or its pause and resume. The CLAUDE.md rule says to load it first.
- `arch-decide` for the ADR.
- `ldatm-author`, which states today's Author contract.
- `okf-curator` before touching any doc under `docs/`.

**Governance (unchanged).**
- OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**.
- Do not print `.env`, credential values or the API key, and never put a secret on argv. Never load a `.env` file through a shell (`.`, `source`, `set -a`): parse it in Python and print names only.
- Do not write run artifacts, page source, transcripts or captures into this Git repository.
- `tooling/ldatm-authoring-skill/` stays byte-frozen.
- Never approve a Glance or a review on the human's behalf.
- Commit, push or open a PR only when the owner asks.

**Repository state at handoff.**
- Branch `author-wave4c-completion-pair-script-name`, at `ab90c98`.
- Uncommitted:
  - `docs/sdd/plans/ldatm-author-agent.tasks.md`, AA60 attempt 2's record, from an earlier session;
  - `docs/architecture/log.md`: the hold, and the 2026-12-09 direction entry;
  - `docs/research/mobile-test-automation-ldatm-intent-sync-external-research.md` and `…-spike.md`, the research and spike notes;
  - `docs/sdd/plans/ldatm-author-intent-sync-spike.handoff.md`, the spike's handoff;
  - this handoff.
- `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` reports 0 warnings and 0 failures.

## 1. The decision to specify

The owner chose a direction on 2026-12-09, after the spike. It is recorded in [`../../architecture/log.md`](../../architecture/log.md), the top entry, and in detail in §11 of [`../../research/mobile-test-automation-ldatm-intent-sync-spike.md`](../../research/mobile-test-automation-ldatm-intent-sync-spike.md). **Read §11 in full first.** Read §1–§10 and the external research note only where §11 points to them.

The direction, in short:
- **Fast when certain, a person when not (Q8).** Code decides what counts as certain; the agent can only escalate. A step takes the fast path only when all three hold:
  - **C1:** its arrival anchor is unique after the tap and absent before;
  - **C2:** every target the prose names matches exactly one visible row, or a binding a person already confirmed;
  - **C3:** no helper step was needed.

  Anything else asks with a proposal and goes to review.
- **Arrival (Q2, Q3).**
  - Every navigating step (settle `departed`) gets an arrival anchor. The agent names it after it observes the screen, `stamp` checks it, and replay waits for it with a limit and fails at that limit.
  - The in-progress query becomes optional, checked only when declared.
- **Intent binding (Q2).** A prose target that matches no row, or more than one, pauses the run with a proposal. AA60's prose says "My Site", but that screen shows "LDATm Localhost Test Site" and only the Posts screen's back button says "My Site". The person's answer goes into the IR as concrete anchors plus a binding record. Replay uses only the anchors.
- **Pause and resume (Q4).** An ask pauses until it is answered. There is no timeout and no fail. The state is saved and the run resumes from the same point.
  - **Arm C:** a `PreToolUse` `defer`, then resume on the same `session_id`.
  - **Device:** close the Appium session while paused. On resume, reopen it with `noReset`, check the screen still matches, and rebuild it by replaying the committed steps if it doesn't.
- **Review (Q6, Q5).** A person reviews before `authored` when any of these held:
  - R1, a deviation from the prose;
  - R2, a helper step;
  - R3, a resolved ambiguity;
  - R4, low confidence or a weaker locator rung;
  - R5, a setup substitution.

  Nothing is skipped autonomously. An alert seen while authoring is dismissed and recorded. Only an assist the reviewer approved may fire at replay, which reverses AC-SA1.5 for that case only. The reviewer may instead prevent the assist in setup, make it a regular step, or reject the test.
- **Provenance seal (Q1).** "Commit" means `status: authored`. At that moment, seal a manifest holding:
  - the sha256 of every file replay reads;
  - the sha256 of the approved intake, the prose and the login profile;
  - the review decision and its token.

  Append the manifest's hash to an append-only, hash-chained ledger outside the run folder. The subjects workspace is not a Git work tree. Replay recomputes the hashes and refuses to run on any mismatch. Signing waits for production hardening.
- **Replay-time assist kind (slice 3).** Specify it in this spec, but build it only behind its data gate: no interruption has been recorded yet, with 0 alerts in 390 screens.
- **False-pass guards (S5).** They ride along: F02 and F05 become must-fail fixtures, and no model judges anything at replay.

## 2. What to produce

1. **One spec**, working name `docs/sdd/specs/ldatm-author-intent-binding.spec.md`, written in EARS with a clarify pass. It amends these by reference, without rewriting the signed specs:
   - AC-OA6.1, AC-OA6.4 and AC-OA6.5 (`ldatm-author-observe-act.spec.md`);
   - AC-AA0.2, AC-AA4.3, AC-AA4.4, AC-AA7.2 and CQ-AA16 (`ldatm-author-agent.spec.md`);
   - SC-9 (`ldatm-author-agent.brief.md`);
   - AC-SA1.3 and AC-SA1.5 (`ldatm-author-seam-a-carry-forward.spec.md`);
   - AC-H3.3 and AC-H4.1 (`ldatm-pipeline-hardening.spec.md`, whose line 82 deferred the interactive review loop to exactly this kind of follow-up spec and ADR).
2. **One ADR**, `0022`, in `docs/architecture/adrs/application/mobile-test-automation/`, from `.cursor/skills/arch-decide/references/adr-template.md`. Its status stays **Proposed** until the owner accepts it. It covers:
   - the human channel: the served ask form, pause and resume, and the review gate;
   - the provenance seal;
   - the scoped reversal of AC-SA1.5;
   - how this sits with ADR 0014 (arrival stays a code decision), ADR 0016 (`healPolicy NONE`, closed opcode set) and ADR 0021 (arm C beside the skill path).
3. **A plan and task list** per `sdd-spec`, in waves:
   - **Wave A: deterministic arrival and the seal.** It needs no human channel. Its changes to the stamped template, replay and the verdict are still Ask-first.
   - **Wave B: the ask, pause and resume, and the review.**
   - **Wave C:** the replay-time assist kind, behind its data gate.
4. **Arm C's permission policy table** for the new ask tool and the `defer` path, following `cas-guard`'s step 2. Mark it **NOT approved** until the owner approves it. Write no harness code.

## 3. Clarify-pass items (ask the owner; don't assume)

| Id | Question | Leaning |
|---|---|---|
| Q5c | When an approved assist fires at replay, is the verdict pass or amber? | pass with a count |
| Q9 | In a batch, while one test is paused | park it and release the device |
| Q10 | May the agent take probe steps to gather evidence for a proposal, such as tapping Posts to read the back-button label? | yes, recorded as helper steps and kept out of the replay script |
| Q11 | Is a binding a person confirmed reused by later tests on the same app build? | yes, keyed by the build's `tree_sha256` |
| R-list | Are R1–R5 the complete review triggers? They are the agent's reading of the owner's "etc." | confirm |
| Alert split | A single dismiss action (OK, Close, "Not now") is dismissed and recorded. A choice that changes app state (Allow versus Don't Allow) asks. | confirm |
| Arms A, B | How does an IDE-chat arm wait on an ask without a tool-call timeout? | design question |

## 4. Facts already checked (cite them; don't re-derive)

**Replay reads the finished query once.**
- `author_stamp.py`: `perform_step` at line 713, then one `_read_page` at line 721, then `note_evidence` at line 725.
- There is no wait after the tap, a latent race.
- `_poll_unique` (line 504) waits only for the step's own control, before the gesture.

**Today's provenance.**
- `stamp` writes `script_sha256`, `ir_sha256` and `login_profile_sha256` (`author_stamp.py` line 1061).
- `lint` checks them (line 905).
- `finalize` derives `script_produced_by` (`author_observe_act.py` line 1024).
- The report compares only `replay_runtime.py`, as `runtime_matches_author` (`report_build.py` line 60).
- `intake.json` is not sealed.

**The intake and the ask channel.**
- The intake sets `no_reset: True` and grants no permission automatically (`intake_form.py` line 1393).
- Arm C runs in `dontAsk` with six tools and a closed-set `PreToolUse` guard. `dontAsk` denies `AskUserQuestion` and skips `canUseTool`.
- A hook `defer` gives `stop_reason: "tool_deferred"`. Both facts are from the SDK docs mirror `docs/reference/claude-agent-sdk/`, retrieved 2026-12-08, for SDK 0.3.337.

**Recorded screens** (spike §3 and §11.2).
- All 31 recorded `departed` taps had an anchor on the id rung.
- The screens show 0 alerts, 0 spinners and 0 nags across 390 captures.
- "My Site" appears in none of AA60's 14 captures. It is a visible back button on the Posts screen in 6 earlier runs.

## 5. Not in scope

**AA60 attempt 3 is released to run now.** It runs under the Wave 4c rule, owned by the Wave 5 session, not this one. Spike §11.5 lists what it needs and a by-hand provenance stopgap. If its result arrives while you write the spec, cite it. Don't run it.

## 6. Done when

- The spec, the ADR (Proposed), the plan and the tasks exist, and `sdd-spec`'s spec↔plan↔tasks cross-check passes.
- The clarify items in §3 are answered by the owner, or still listed as open in the spec.
- The arm C policy table is written and marked approved or **NOT approved**.
- A 2–4 line entry goes in `docs/architecture/log.md`.
- `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` reports 0 warnings and 0 failures.
- The owner has been asked to accept the spec and the ADR.

## 7. Do not

- Write code, change the helper, the template, replay or the app, or run the simulator, Appium, the launcher or a model.
- Edit a signed spec's text. Amend by reference from the new spec.
- Approve the ADR, the policy table or any review on the owner's behalf.
- Treat a vendor claim as evidence of reliability without saying it is a vendor claim.
- Commit unless the owner asks.

## 8. Fresh session start (paste this)

> Read `docs/sdd/plans/ldatm-author-intent-binding.handoff.md`, then §11 of `docs/research/mobile-test-automation-ldatm-intent-sync-spike.md`. Load `sdd-spec`, with `cas-guard` for arm C and `arch-decide` for the ADR. Write one spec, ADR 0022 (Proposed), the plan and the tasks for the owner's 2026-12-09 direction. Ask the owner the clarify items in §3. No code and no runs, and commit only if asked.
