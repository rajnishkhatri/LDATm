---
type: specification
title: 'Spec: intent binding, arrival, human review and a provenance seal for the Author agent'
description: >-
  EARS specification for the owner's 2026-12-09 direction after the intent-sync
  spike. A step takes the fast path only when code confirms its arrival anchor,
  its prose targets and the absence of helper steps; anything else pauses the
  run with a proposal, with no timeout, and resumes once a person answers. A
  person reviews deviations, helper steps and ambiguities before authored.
  Replay artifacts are sealed at authored in a hash-chained ledger outside the
  run folder, and replay refuses any change. Amends signed criteria by
  reference. OSS subject, pre-gate-1, indicative only. Draft, not SPEC-OK.
tags: [sdd, specification, mobile-test-automation, ldatm, author, synchronization, human-in-the-loop, provenance]
---

# Spec: intent binding, arrival, human review and a provenance seal

**Status:** **SPEC-OK 2026-12-09** by the owner, who answered "Accept both" when asked to accept this spec, with `CQ-IB8` and `CQ-IB9` as drafted, and ADR 0022. Agent-drafted the same day. The owner answered the seven clarify items on 2026-12-09, each with the recommended option (§9, `CQ-IB1`–`CQ-IB7`), and confirmed both drafting decisions (`CQ-IB8`, `CQ-IB9`) at SPEC-OK. Plan: [`../plans/ldatm-author-intent-binding.plan.md`](../plans/ldatm-author-intent-binding.plan.md) (PLAN-OK 2026-12-09). Tasks: [`../plans/ldatm-author-intent-binding.tasks.md`](../plans/ldatm-author-intent-binding.tasks.md) (TASKS-OK 2026-12-09). Arm C policy: [`../plans/ldatm-author-intent-binding.permission-policy.md`](../plans/ldatm-author-intent-binding.permission-policy.md) (approved by the owner 2026-12-09; AC-IB4.6's "which is **NOT approved**" describes the state at SPEC-OK, and its text is left as signed). ADR: [`ADR 0022`](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) (Accepted 2026-12-09).

**Direction:** the owner's answers of 2026-12-09, recorded in [`../../architecture/log.md`](../../architecture/log.md) and in §11 of the spike [`../../research/mobile-test-automation-ldatm-intent-sync-spike.md`](../../research/mobile-test-automation-ldatm-intent-sync-spike.md). Handoff: [`../plans/ldatm-author-intent-binding.handoff.md`](../plans/ldatm-author-intent-binding.handoff.md).

**Predecessors, amended by reference (§3), never edited:** [`ldatm-author-observe-act.spec.md`](ldatm-author-observe-act.spec.md), [`ldatm-author-agent.spec.md`](ldatm-author-agent.spec.md), [`ldatm-author-agent.brief.md`](ldatm-author-agent.brief.md), [`ldatm-author-seam-a-carry-forward.spec.md`](ldatm-author-seam-a-carry-forward.spec.md), [`ldatm-pipeline-hardening.spec.md`](ldatm-pipeline-hardening.spec.md). [`ldatm-author-navigation-settle.spec.md`](ldatm-author-navigation-settle.spec.md) is unchanged.

**Evidence (indicative OSS only, never ADR 0018 gate-2 evidence):**
- AA60 attempts 1 and 2: the prose names "the My Site screen", and the string "My Site" is in none of the 14 captures. The signed-in screen shows "LDATm Localhost Test Site" 4 times, `site-title-button` and the `Blog Details Table`. "My Site" is a visible back button on the Posts screen in 6 earlier runs (spike §3.1, §11.2).
- All 31 recorded `departed` taps had an arrival anchor on the id rung. 0 alerts, 0 spinners and 0 nags in 390 recorded screens (spike §3.2).
- Replay reads the page once after the tap: `perform_step` at `author_stamp.py` line 713, one `_read_page` at line 721, then `note_evidence` at line 725. `_poll_unique` (line 504) waits only for the step's own control, before the gesture (spike P11).
- Provenance today: `stamp` writes `script_sha256`, `ir_sha256` and `login_profile_sha256` (`author_stamp.py` line 1061); `lint` checks them (line 905); `finalize` derives `script_produced_by` (`author_observe_act.py` line 1024); the report compares only `replay_runtime.py`, as `runtime_matches_author` (`report_build.py` line 60). `intake.json` is not sealed.
- Arm C runs in `dontAsk` with six tools and a closed-set `PreToolUse` guard. `dontAsk` denies `AskUserQuestion` and skips `canUseTool`. A hook `defer` ends the turn with `stop_reason: "tool_deferred"` (SDK docs mirror `docs/reference/claude-agent-sdk/`, retrieved 2026-12-08, SDK 0.3.337: `permissions.md#dont-ask-mode-dontask`, `hooks.md#outputs`, `typescript.md` `SDKResultMessage`).

**Governance (`AGENTS.md`, ADR 0018 G1 and G3):** OSS and synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 or bank data. No run artifact, page source, transcript or capture enters this repository. `.env` files are never printed or loaded through a shell, and no secret goes on argv. `tooling/ldatm-authoring-skill/` stays byte-frozen. Nobody approves a Glance, an ask or a review on the owner's behalf.

---

## 1. Problem and goal

AA60 showed three gaps:
- **The prose names screens by intent.** "My Site" is the label other screens give the signed-in screen, not text on it. No locator can match it. Today the agent binds it silently, and nobody checks the binding.
- **Nothing waits for arrival.** Authoring settles on the tapped control leaving (AC-NS1), and replay reads the next screen once (P11). A slow screen is a flake, and a wrong screen is caught only if the finished query happens to be absent.
- **Nothing proves the replayed test is the one that was authored.** The hashes sit beside the files they describe, in a writable folder, and replay never checks them.

**Goal.** Fast and deterministic when code can confirm a step. Otherwise pause with a proposal and resume when a person answers, with no timeout. A person reviews every deviation, helper step and ambiguity before `authored`. Nothing is skipped autonomously. At `authored` the replay artifacts are sealed, and replay refuses on any change. No model judges anything at replay.

---

## 2. Definitions

- **Navigating step:** a step whose committed act has `settle_outcome` `departed` (AC-NS1.4).
- **Own observe / after-tap observe:** the observe a step's act was chosen from, and the latest observe after its committed act and before the next committed act, as AC-OA6.1 defines it.
- **Arrival anchor (`arrival_query`):** a query naming one row that is visible and unique on the after-tap observe, is not a keyboard key, and is absent from the own observe (spike §3.1).
- **Prose step:** code numbers the prose file (`intake.test_source.path`): each ordered-list item is a step, from 1, and an "Expected" block is step `E`, checked on the terminal step's after-tap observe. `prose_ref` and `setup_covers` name these numbers.
- **Named target:** a phrase from a prose step that names a control, a screen or a text. Code extracts a floor set (AC-IB2.2); the agent may add more in `prose_targets`.
- **Binding:** a person's confirmation that a named target means given rows. It is stored as a binding record and carried into the IR as concrete anchors.
- **Ask:** a served, token-bound question with a proposal, answered by a person. **Pause:** the run's state while an ask or a review waits.
- **Helper step:** an authored step with an empty `prose_ref`: a dismissed alert, a handled unplanned screen, an extra wait, or a probe step.
- **Review triggers R1–R5:** §4, AC-IB6.1. **Certainty conditions C1–C3:** AC-IB2.1.
- **Seal:** the provenance manifest written at `authored`, and its line in the ledger.
- **Ledger:** `<subjects_root>/ledger/authored.jsonl`, where `subjects_root` is `.ldatm/binding.toml`'s `subjects_root`. It is append-only and hash-chained, outside every run folder.

---

## 3. Amendments by reference

The signed text of each criterion below is not edited. Once this spec is SPEC-OK, the amendment named here governs where the two conflict, and each predecessor's status line gains a dated pointer to this spec when its owner-approved amendment lands (task `IB01`).

| Signed criterion | Where | Amendment | Here |
|---|---|---|---|
| AC-OA6.1 | observe/act spec | The finished query stays required on a completion claim. The in-progress query is required only when declared; when declared, its screen rule is unchanged. Every navigating step also needs an `arrival_query`. | AC-IB1.1, AC-IB1.2 |
| AC-OA6.4 | observe/act spec | `no_in_progress_negation` is added only when an in-progress query was declared. | AC-IB1.6 |
| AC-OA6.5 | observe/act spec | The skill prose states the arrival anchor, the optional in-progress query, `prose_ref`, `prose_targets` and the ask. | AC-IB10.1 |
| AC-AA0.2 | author-agent spec | The helper changes this spec makes are allowed: arrival, route, ask, pause and resume, review, seal. Each records a new eval version. | AC-IB0.3 |
| AC-AA4.3 | author-agent spec | A plan step may carry `arrival_query`, `prose_ref`, `prose_targets`, `deadline_s`, `low_confidence`, `binding_ref`, and the plan may carry `setup_covers`. A navigating step without `arrival_query` fails `write_plan`'s check. | AC-IB1.1, AC-IB10.2 |
| AC-AA4.4 | author-agent spec | The prompt states this spec's arrival, target and ask rules. | AC-IB10.2 |
| AC-AA7.2 | author-agent spec | "Arrival required, in-progress when declared", as AC-OA6.1 above. | AC-IB1.2 |
| CQ-AA16 | author-agent spec | Its screen rules stand for each half of the pair. Its "both queries required" becomes "finished required, in-progress when declared". | AC-IB1.2 |
| SC-9 | author-agent brief | The finished query names a row shown only after the operation finishes. The in-progress query is named only when an observe shows a progress row. | AC-IB1.2 |
| AC-SA1.3 | stamp seam spec | `stamp` also checks every `arrival_query` on the recorded observes. | AC-IB1.3 |
| AC-SA1.5 | stamp seam spec | Reversed **only** for `kind: assist` steps a reviewer approved (Wave C, AC-IB9). A `precondition_query` guard still fails the replay when absent and never branches. | AC-IB9.1 |
| AC-H3.3 | hardening spec | Stays the replay-time path for `pass_with_deviation`. The authoring-time review here is a separate gate that decides `authored`. | AC-IB6 |
| AC-H4.1 | hardening spec | Its served one-time token binds each ask answer and each review decision, with its own token per form. | AC-IB3.4, AC-IB6.4 |
| Hardening §4 deferral (line 82) | hardening spec | The deferred "interactive review loop" is AC-IB6 with ADR 0022. | AC-IB6 |

---

## 4. Acceptance criteria (EARS, failure paths first)

The helpers stay under `tooling/ldatm-skills-bundle/_ldatm/`. "Unique" and "visible" keep their AC-OA4 and AC-NS1 meanings. Defaults stay `min_polls` 2 and `deadline_s` 15.

### AC-IB0 — No regression and governance (Ubiquitous)

- **AC-IB0.1.** `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`, `python3 -B tooling/skill-sync/skill_sync.py check`, `npm --prefix tooling/ldatm-app run typecheck` and `npm --prefix tooling/ldatm-app test` MUST exit 0 after every wave. `tooling/ldatm-authoring-skill/` MUST stay byte-identical. No run artifact, page source, `.env`, transcript or `__pycache__` enters this repository.
- **AC-IB0.2.** No model is called at replay, and no replay step judges a screen by anything but committed queries (G6).
- **AC-IB0.3.** Each helper, template, replay-runtime, prompt or skill change under this spec records a new eval version (AC-AA0.2's rule, extended).
- **AC-IB0.4.** Nothing in this spec skips a prose step autonomously. A step is skipped, added or reordered only with an answered ask (AC-IB5.3) and a review (AC-IB6).

### AC-IB1 — Arrival (Wave A)

- **AC-IB1.1 (IF-THEN, navigating step without an anchor).** IF a plan step's committed act is `departed` and the step has no `arrival_query`, THEN `write_plan` (arm C) MUST refuse the plan, and `stamp` and `finalize` MUST refuse on every arm, with reason `arrival_missing`. No `<slug>.py` is written and `status` is not `authored`.
- **AC-IB1.2 (IF-THEN, anchor that does not distinguish).** IF an `arrival_query` is not a unique visible row on the step's after-tap observe, or is a row on its own observe, or names a keyboard key, THEN `stamp` and `finalize` MUST refuse with reason `arrival_query` (G1). A completion claim's `finished_query` keeps AC-OA6.1's screen rule. Its `in_progress_query` is optional; when present, it keeps AC-OA6.1's screen rule; when absent, the pair is valid without it. A person cannot waive this rule.
- **AC-IB1.3 (WHEN, stamp).** WHEN `stamp` succeeds, every navigating step in `author-ir.json` MUST carry `arrival_query` and `deadline_s`, and the emitted script MUST wait for the arrival query after that step's gesture.
- **AC-IB1.4 (IF-THEN, replay arrival bound).** IF the arrival query, or a completion claim's finished query, is not unique on a page read after the gesture by the time the step's `deadline_s` elapses, THEN the step MUST fail with evidence `arrival_timeout` (or `finished_timeout`), and the run's result MUST NOT be `pass` (G3). The wait polls at least `min_polls` reads and never passes at its bound.
- **AC-IB1.5 (WHEN, longer deadline).** WHEN a plan step declares `deadline_s` above 15, it MUST be at most 120, and the step MUST raise review trigger R4 (AC-IB6.1). The emitted script uses the authored deadline. No deadline is shortened by time since the last interaction.
- **AC-IB1.6 (IF-THEN, replay gap only when declared).** IF `evidence["completion_claim"]` is true, an in-progress query was declared, and `evidence["in_progress_negation"]` is not true, THEN `evidence_gaps` MUST include `no_in_progress_negation`, as AC-OA6.4 states. IF no in-progress query was declared, THEN that code MUST NOT be added.
- **AC-IB1.7 (IF-THEN, terminal anchor that proves no content).** IF the terminal step's arrival or finished query names a row whose text appears neither in the prose nor in the intake's test data, and no binding (AC-IB3) confirms it, THEN `finalize` MUST record `terminal_anchor_unproven` and raise R4 (G2). AA60's `site-title-button` is such a row until a person binds it.

### AC-IB2 — Routing by certainty (Wave B)

- **AC-IB2.1 (IF-THEN, an uncertain step without an answered ask).** IF any authored step fails one of C1, C2 or C3, and no answered ask (AC-IB3) with that `step_index` resolves it, THEN `finalize` MUST refuse with reason `uncertain_step` and the failing step indexes and conditions, and MUST NOT set `authored`:
  - **C1:** a navigating step's `arrival_query` passes AC-IB1.2;
  - **C2:** every named target of the step matches exactly one visible row on the observe it names (`on: own` or `on: after`), by casefolded, whitespace-collapsed equality with the row's label, name or value, or is covered by a confirmed binding;
  - **C3:** the step's span holds no helper step, and no visible `XCUIElementTypeAlert` or `XCUIElementTypeSheet` node that the plan does not name (T2).
- **AC-IB2.2 (IF-THEN, a dropped target).** IF a code-extracted named target is missing from the step's `prose_targets`, or a `prose_targets` phrase is not a verbatim substring of that prose step, THEN `stamp` MUST refuse with reason `prose_targets`. The code floor extracts: every quoted phrase ("…", '…', “…”), and every run of capitalised words directly before one of *screen, page, tab, button, field, menu, sheet, dialog, alert, row, link* (`CQ-IB8`). On AA60's prose, the floor extracts "My Site".
- **AC-IB2.3 (Ubiquitous, escalation only).** The agent MAY ask at any step (T4). It MUST NOT mark a step certain: no plan or tool field overrides C1–C3. Code decides certainty; the agent can only escalate.

### AC-IB3 — The ask and the binding (Wave B)

- **AC-IB3.1 (IF-THEN, an ask with no proposal).** IF an ask has no proposal sentence, no reason, or names a row that is not on the observe it cites, THEN the helper MUST refuse it with reason `ask_shape` and serve no form.
- **AC-IB3.2 (IF-THEN, a binding nobody confirmed).** IF a plan step's `binding_ref` names no answered ask, or an ask whose choice was not A or B, THEN `stamp` MUST refuse with reason `binding_unconfirmed`.
- **AC-IB3.3 (IF-THEN, wrong screen).** IF the person answers C (wrong screen, stop), THEN the run MUST end `attempted_and_failed` with `failure_reason` `ask_stopped: <step_index>`, and MUST NOT be sealed.
- **AC-IB3.4 (IF-THEN, unbound answer).** IF an answer file is not bound to the one-time token the served ask form issued for that ask (AC-H4.1's mechanism), or a second answer arrives for the same ask, THEN the helper MUST reject it and keep the first bound answer. The bar is AC-H4.1's: a raised bar, not a cryptographic guarantee against a same-host agent (`CQ-H3`).
- **AC-IB3.5 (WHEN, an ask is opened).** WHEN the agent asks, the helper MUST append an `ask` record to `author-steps.jsonl` (ask id, `step_index`, trigger T1–T5, the prose step, the proposal sentence and reason, the proposed rows, the observe cited, the token's sha256) and serve a local form showing: the prose step; the proposal, labelled as the agent's; the cited observe's distinguishing rows, rendered by code from the page source, with the proposed rows highlighted; and four choices:
  - **A** accept the proposal;
  - **B** right screen, another anchor: pick a row from the rendered list;
  - **C** wrong screen: stop;
  - **D** free text, recorded verbatim. D binds nothing; the agent must act on it and ask again before relying on any binding.
- **AC-IB3.6 (WHEN, an answer binds a target).** WHEN an answer is A or B for a target, the helper MUST append an `ask_answer` record, and the plan step that uses it MUST carry `binding_ref`. `stamp` MUST write into `author-ir.json` the concrete anchors and a binding record: the prose phrase, the rows, the ask id, the token's sha256, the answer time, and the app build's `tree_sha256` from `intake.target.build`. Replay MUST use only the anchors.
- **AC-IB3.7 (WHERE, binding reuse; `CQ-IB4`).** WHERE a binding with the same normalised prose phrase was confirmed on a run whose `intake.target.build.tree_sha256` equals this run's, `route` MAY treat that phrase as covered under C2 and MUST record the reuse (source run, ask id) in the step's binding record. A different or missing `tree_sha256` never reuses. A reused binding still raises R3 (AC-IB6.1).

### AC-IB4 — Pause and resume (Wave B)

- **AC-IB4.1 (IF-THEN, no timeout).** IF an ask or a review stays unanswered, THEN the run MUST stay paused. No timeout fires, no `ask_unanswered` or `review_unanswered` failure exists, and nothing is assumed approved.
- **AC-IB4.2 (IF-THEN, the screen moved while paused).** IF on resume the screen does not show the last observe's arrival anchor (or, before any navigation, its act's row) as a unique visible row, THEN the helper MUST rebuild by relaunching the app, running the setup steps and replaying the committed steps through their recorded selectors, and check again. IF the rebuilt screen still does not match, THEN the run MUST stay paused with `resume_blocked: screen_mismatch`, and tell the person. It MUST NOT continue on an unchecked screen.
- **AC-IB4.3 (WHEN, pause).** WHEN a run pauses, the helper MUST write `pause-state.json` (the open ask or review, the arm, the `session_id` where there is one, the committed step count, the paused-at time, spend and turns so far), append a `pause` record, close the Appium session, and leave the simulator booted and untouched.
- **AC-IB4.4 (WHEN, resume).** WHEN an answer is bound and the run resumes, the helper MUST open a new Appium session from `xcuitest_session_capabilities` (`noReset` true, `intake_form.py` line 1393), observe, check the screen per AC-IB4.2, and append a `resume` record (`matched`, `rebuilt` or `blocked`).
- **AC-IB4.5 (Ubiquitous, caps across a pause).** The stop-loss spend and turn caps (AC-AA6) span every resume of one run. Paused time is excluded from the wall-clock stop-loss and from the authoring clocks, and is recorded as `paused_s`. No model call happens while paused.
- **AC-IB4.6 (WHERE, arm C).** WHERE the run is arm C, a `PreToolUse` hook on `mcp__ldatm__ask` MUST return `defer` when no bound answer exists for that exact call, and `allow` only when one does. The runner MUST treat `stop_reason: "tool_deferred"` as paused, neither success nor failure: it persists `session_id` and `deferred_tool_use`, calls the helper's pause, and exits with a distinct paused code. `--resume` MUST resume the same `session_id` only after the helper reports a bound answer and a `matched` or `rebuilt` screen. The ask handler MUST re-check the answer and return `isError` when none is bound. Mechanism details and their verification status are in the arm C policy, which is **NOT approved**; no arm C code is written before it is.
- **AC-IB4.7 (WHERE, arms A and B; `CQ-IB7`).** WHERE the run is arm A or B, the helper's `ask wait` MUST return within a bounded slice with `{"status": "pending"}` and exit 0 when no answer is bound yet, so a host tool-call timeout never fails the run. The skill polls in slices of about 50 s, then ends the chat turn with the run paused and the form's URL, and resumes on the person's next message by calling `ask wait` again.
- **AC-IB4.8 (WHERE, a batch; `CQ-IB2`).** WHERE a test pauses inside a batch, the batch MUST park it (pause state written, device session closed) and go on to the next test. The parked test resumes later through AC-IB4.4, rebuilding when needed.

### AC-IB5 — Helper steps, alerts and probes (Wave B)

- **AC-IB5.1 (IF-THEN, a state-changing alert; `CQ-IB6`).** IF an observe shows an alert or sheet whose actions change app state (for example Allow and Don't Allow), THEN the agent MUST ask (T2) before acting on it.
- **AC-IB5.2 (WHEN, a single-action alert; `CQ-IB6`).** WHEN an observe shows an alert with a single dismiss action (OK, Close, "Not now"), the agent MAY dismiss it with one act, and the plan MUST record that act as a helper step (`prose_ref` empty, `helper_kind` `dismiss`), which raises R2.
- **AC-IB5.3 (IF-THEN, an unasked skip or reorder).** IF a prose step is named by no `prose_ref` and by no `setup_covers`, or `prose_ref` goes backwards, and no answered ask covers it, THEN `finalize` MUST refuse with reason `unasked_deviation` (T3).
- **AC-IB5.4 (WHERE, probe steps; `CQ-IB3`).** WHERE the agent takes a probe step to gather evidence for a proposal (for example tapping Posts to read the back button "My Site"), the act MUST be recorded with `probe` true, MUST be excluded from the plan and the replay script, and MUST raise R2. Rebuild (AC-IB4.2) MUST NOT replay probe steps.

### AC-IB6 — The review gate (Wave B)

- **AC-IB6.1 (IF-THEN, a trigger without a review; R-list `CQ-IB5`).** IF any of these holds, THEN `finalize` MUST NOT set `authored`, and MUST set `status` `awaiting_review` and serve the review form:
  - **R1 deviation:** a prose step skipped, added or reordered by `prose_ref`, or a prose file with no numbered steps (`prose_unnumbered`);
  - **R2 helper step:** a dismissed alert, a handled unplanned screen, an extra wait (a `deadline_s` above 15) or a probe step;
  - **R3 resolved ambiguity:** any answered ask, or any binding, reused ones included;
  - **R4 uncertainty:** `low_confidence` on a step, an `authored_rung` weaker than the step's strongest unique rung, or `terminal_anchor_unproven`;
  - **R5 setup substitution:** a non-empty `setup_covers`, or an `intake.json` whose sha256 differs from the one recorded when the Glance was approved.
- **AC-IB6.2 (IF-THEN, reject).** IF the reviewer rejects, THEN `status` MUST be `attempted_and_failed` with `failure_reason` `review_rejected: <reason>`, and the reason MUST be non-empty. IF the reviewer chooses "prevent in setup" for a helper step, THEN the run MUST end `attempted_and_failed` with `review_returned: prevent_in_setup: <note>`, for a new run under a new Glance.
- **AC-IB6.3 (IF-THEN, approval without a justification).** IF an approval lacks a reviewer name, a decision for every trigger item, or a non-empty justification, THEN the helper MUST reject it (AC-H3.3's rule) and the run stays `awaiting_review`.
- **AC-IB6.4 (WHEN, approve).** WHEN a bound approval arrives, the helper MUST write `status` `authored` with a `review` object (reviewer, token sha256, decisions, justification, time) and seal (AC-IB7). For each helper step the reviewer chooses one of: keep it as a regular step; keep it as an approved assist (offered only once Wave C is built, AC-IB9); prevent it in setup (AC-IB6.2); reject the test.
- **AC-IB6.5 (WHEN, no trigger).** WHEN none of R1–R5 holds, `finalize` MUST set `authored` and seal with no review. No sampled audit runs.
- **AC-IB6.6 (Ubiquitous, what the reviewer sees).** The form MUST show every authored step beside its prose step, unchanged ones included, with each trigger item highlighted. For each item it shows the prose step, the authored step, the distinguishing rows before and after, the arrival anchor, the agent's reason, and any ask and answer. Model text is labelled as the agent's and escaped, never truncated.
- **AC-IB6.7 (Ubiquitous, the model never reviews).** No tool exposes the review decision to the model. In arm C, the run ends paused for review after `finalize`, and the helper applies the decision.

### AC-IB7 — The provenance seal (Wave A)

- **AC-IB7.1 (IF-THEN, any change after authored).** IF any file in a run's seal manifest has a sha256 different from the manifest's, or the manifest's sha256 is not on an intact ledger chain, or the run id is in the ledger and the manifest is missing, THEN replay MUST refuse before its first gesture with `provenance_mismatch: <first differing item>`, and the verdict MUST record `provenance.seal` `mismatch` and MUST NOT be `pass`.
- **AC-IB7.2 (IF-THEN, a broken chain on append).** IF the ledger's chain does not verify when a seal is appended, THEN the helper MUST refuse with `ledger_chain_broken`, write no ledger line, and leave `status` unchanged.
- **AC-IB7.3 (WHEN, seal).** WHEN a test becomes `authored` (AC-IB6.4, AC-IB6.5), the helper MUST write `seal-manifest.json` in the run folder holding:
  - the sha256 of every file replay reads: `<slug>.py`, `author-ir.json`, the run folder's `replay_runtime.py`, `intake.json`, and the login profile when one is set;
  - the sha256 of what the test was authored from: the approved `intake.json`, the prose file, and the login profile;
  - the review decision and its token's sha256, or `review: none` (AC-IB6.5);
  - `run_id`, `sealed_at`, and the eval version.

  It MUST then append one line to the ledger: `run_id`, `manifest_sha256`, `sealed_at`, and `prev_sha256`, the sha256 of the previous line's bytes (all zeros for the first line). The credentials file is never hashed or read for the seal; only its key names are recorded.
- **AC-IB7.4 (WHEN, replay verifies).** WHEN replay starts, before the first gesture, it MUST recompute every manifest hash and the manifest's own hash, verify the ledger chain up to that run's line, and record `provenance.manifest_sha256` and `provenance.seal` `sealed` in the verdict.
- **AC-IB7.5 (IF-THEN, a legacy run; `CQ-IB9`).** IF a run folder has no manifest and its run id is not in the ledger, THEN replay MUST run, and the verdict MUST record `provenance.seal` `unsealed`. Drafting decision; the stricter alternative is to refuse.
- **AC-IB7.6 (Ubiquitous, what the seal does not prove).** The seal detects any change after `authored` by anyone who does not also rewrite the ledger consistently. The ledger sits in a writable folder on the same host and is not signed or anchored, so it does not stop a same-host actor who rewrites both (ADR 0012's point). Signing and anchoring wait for production hardening.

### AC-IB8 — False-pass guards and must-fail fixtures (Wave A)

- **AC-IB8.1 (IF-THEN, must-fail fixtures pass).** IF any of these fixtures yields a stamp that succeeds and a replay evidence outcome of `pass`, THEN the helper selftests MUST fail (G7):
  - an F02-like page where the in-progress row never leaves;
  - an F05-like page where only chrome remains and the content row is missing;
  - AA60's recorded screens with the arrival anchor removed from the after-tap observe.
- **AC-IB8.2 (Ubiquitous, no retry kind).** No step kind retries a gesture, and no wait passes silently at its bound (G3).

### AC-IB9 — Replay-time assists (Wave C, behind its data gate)

- **AC-IB9.1 (IF-THEN, an assist nobody approved).** IF an IR step has `kind` `assist` without a review decision "approved assist" bound to the run's review token, THEN `stamp` MUST refuse with `assist_unapproved`, and replay MUST refuse the script. AC-SA1.5 stays in force for every other step.
- **AC-IB9.2 (IF-THEN, an assist outside its limits).** IF an assist is not `dismiss` or `skip`, types text, has an inexact trigger (element type and label) or tap target, names a destructive or data-changing label (delete, publish, purchase and the like), is triggered by error text, fires more than once, would make more than three assists in the test, or has a bound above its step's deadline, THEN `stamp` MUST refuse with `assist_limits`. Only an assist observed while authoring may be written.
- **AC-IB9.3 (WHEN, replay meets an assist).** WHEN replay reaches an assist placed before step N, it MUST read the page once; if the exact trigger is present, tap the exact target and log `assist_fired`; otherwise log `assist_skipped`. No model runs.
- **AC-IB9.4 (WHEN, the verdict; `CQ-IB1`).** WHEN an approved assist fires, the verdict MUST count it (`assists_fired`), and the run can still be `pass`, with the count. An approved assist that has not fired in k replays MUST be reported.
- **AC-IB9.5 (Ubiquitous, the data gate).** No Wave C task starts until an interstitial is recorded (the M4 census or a live run) and ADR 0022 is Accepted, which carries the AC-SA1.5 reversal.

### AC-IB10 — Skill, prompt and plan schema on every arm

- **AC-IB10.1 (Ubiquitous, skill).** `ldatm-author` skill prose MUST state, through `skill_sync`: the arrival anchor and its screen rule; the optional in-progress query; `prose_ref`, `prose_targets`, `setup_covers` and `binding_ref`; when to ask and how to wait for an answer; and that a helper `uncertain_step`, `unasked_deviation` or `awaiting_review` result means ask or stop, never work around it.
- **AC-IB10.2 (Ubiquitous, arm C).** The app's plan schema (`write_plan`) MUST accept the fields of §3's AC-AA4.3 row and refuse AC-IB1.1's missing anchor. Its system prompt MUST state the same rules as AC-IB10.1. The tool list grows to seven only under the approved policy (AC-IB4.6).

---

## 5. Decision rules

| Rule | Measurement | Decision |
|---|---|---|
| **DR-IB1** anchor coverage (M1) | Share of recorded `departed` steps with a qualifying arrival anchor, recomputed by a read-only probe outside Git after Wave A. | Below 31/31 on the same corpus means the anchor rule changed; stop and replan. |
| **DR-IB2** must-fail fixtures (M2) | AC-IB8.1's three fixtures through `stamp` and the replay evidence functions. | Must be 3 of 3 caught, or Wave A is not done. |
| **DR-IB3** replay arrival race (M5) | Count of recorded replays whose terminal finished query was absent on the single read (`replay-log.jsonl`, `failure-sources/`). | Recorded, not gated. It sizes how much Wave A's wait changes replay outcomes. |
| **DR-IB4** human cost (L2) | Asks per run, minutes per ask and per review, from `ask`, `ask_answer` and `review` records. | Recorded after Wave B's first live runs. If asks exceed one per three steps, revisit the C2 matching rule before adding a model judge. |
| **DR-IB5** Wave C gate (M4) | The interstitial census over every recorded screen, rerun after any reset or permission change. | Wave C stays parked while it reads 0. |

---

## 6. Traceability

| Direction item (spike §11) | AC | Wave |
|---|---|---|
| Arrival anchor, replay wait (S1-A, Q2, Q3) | AC-IB1 | A |
| In-progress optional (Q3) | AC-IB1.2, AC-IB1.6 | A |
| Provenance seal (Q1) | AC-IB7 | A |
| False-pass guards (S5) | AC-IB1.2, AC-IB1.4, AC-IB1.7, AC-IB8 | A |
| Routing by certainty (Q8) | AC-IB2 | B |
| Intent binding and the ask (Q2) | AC-IB3 | B |
| Pause and resume (Q4) | AC-IB4 | B |
| Helper steps and alerts (Q5) | AC-IB5 | B |
| Review (Q6) | AC-IB6 | B |
| Replay-time assist kind (slice 3) | AC-IB9 | C |
| Skill, prompt, plan schema | AC-IB10 | A (arrival fields), B (ask fields) |
| No regression | AC-IB0 | all |

---

## 7. Non-goals

- AA60 attempt 3. It runs under the Wave 4c rule, owned by the Wave 5 session.
- A model or vision judge at replay (S5-C, rejected), or a second-opinion judge while authoring (S5-B, deferred to DR-IB4).
- Global interruption handlers (S3-B) and any retry kind.
- Signing or anchoring the ledger. Production hardening.
- A change to AC-NS1 or AC-NS2, to the locator ladder, or to `tooling/ldatm-authoring-skill/`.
- Pre-granting permissions at provision (S3-C's "now" half). It is an intake change with its own Glance impact; it waits for a recorded prompt.

---

## 8. Residuals this spec does not close

- **The agent chooses the targets beyond the code floor.** AC-IB2.2's floor catches quoted phrases and "the X screen" forms, AA60's included. A target phrased otherwise is checked only if the agent lists it, and the reviewer sees it only when another trigger fires.
- **A step with no qualifying anchor can't be authored as navigating.** AC-IB1.2 is not waivable. Such a step ends in an ask whose only useful answers are C or D.
- **Rebuild under `noReset`.** App data survives a relaunch, so rebuilding a login flow can fail. AC-IB4.2 then keeps the run paused for the person.
- **Same-host actors.** The ask and review tokens and the ledger raise the bar; they don't stop an actor on the same host who rewrites them (`CQ-H3`, AC-IB7.6).
- **Unseen surprises at replay.** A surprise first seen at replay fails the run with evidence. Wave C covers only assists observed while authoring.

---

## 9. Clarify

### Answered by the owner, 2026-12-09

Asked in this session on 2026-12-09. The owner chose the recommended option for each.

| Id | Handoff id | Question | Answer | Affects |
|---|---|---|---|---|
| **CQ-IB1** | Q5c | When an approved assist fires at replay, is the verdict pass or amber? | **Pass with a count.** The verdict records `assists_fired`; an approved assist that never fires in k replays is reported. | AC-IB9.4 |
| **CQ-IB2** | Q9 | In a batch, while one test is paused: park it and release the device, or hold the device and block the batch? | **Park and release.** Write the pause state, close the Appium session, go on; the parked test checks and rebuilds its screen on resume. | AC-IB4.8 |
| **CQ-IB3** | Q10 | May the agent take probe steps to gather evidence for a proposal? | **Yes, as helper steps:** `probe` true, out of the plan and the replay script, never replayed on a rebuild, and they raise R2. | AC-IB5.4 |
| **CQ-IB4** | Q11 | Is a confirmed binding reused by later tests on the same app build? | **Reuse per build,** keyed by `intake.target.build.tree_sha256`. Each reuse is recorded and still raises R3. | AC-IB3.7 |
| **CQ-IB5** | R-list | Are R1–R5 the complete review triggers? This draft adds "intake edited after the Glance approval" to R5. | **Confirmed, with the intake-edit addition to R5.** | AC-IB6.1 |
| **CQ-IB6** | Alert split | A single dismiss action is dismissed and recorded; a state-changing choice asks. | **Confirmed:** a single-action alert is dismissed and recorded; a state-changing choice asks. | AC-IB5.1, AC-IB5.2 |
| **CQ-IB7** | Arms A, B | How does an IDE-chat arm wait on an ask without a tool-call timeout? | **Poll, then pause:** `ask wait` returns `pending` within a slice of about 50 s; after a few slices the agent ends its turn with the run paused and the form's URL, and resumes on the person's next message. | AC-IB4.7 |

### Drafting decisions, confirmed by the owner at SPEC-OK, 2026-12-09

- **CQ-IB8 — The named-target floor (AC-IB2.2).** **Signed 2026-12-09 as drafted.** Quoted phrases, and capitalised words before a UI noun. It is deterministic, and it catches AA60. **Rejected:** trusting the agent's list alone (the AA60 case slips through); a model extracting targets (a judgment where code should decide).
- **CQ-IB9 — Runs sealed before this spec (AC-IB7.5).** **Signed 2026-12-09 as drafted.** They replay as `unsealed`. A run id that is in the ledger can't fall back to `unsealed`. **Rejected:** refusing every unsealed run, which breaks every recorded run at once while the seal is new.
