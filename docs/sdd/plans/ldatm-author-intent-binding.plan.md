---
type: plan
title: 'Plan: intent binding, arrival, human review and a provenance seal for the Author agent'
description: >-
  Architecture and file-level plan for the SPEC-OK spec
  ldatm-author-intent-binding, in three waves. Wave A adds the arrival anchor,
  the bounded replay wait, the optional in-progress query and the provenance
  seal, with no human channel. Wave B adds routing by certainty, the served ask,
  pause and resume, and the review gate, on all three arms. Wave C adds the
  replay-time assist kind behind its data gate. Raises ADR 0022 (Accepted).
  PLAN-OK
  2026-12-09.
tags: [sdd, plan, mobile-test-automation, ldatm, author, synchronization, human-in-the-loop, provenance]
---

# Plan: intent binding, arrival, review and the seal

**Status: PLAN-OK 2026-12-09** by the owner ("Give both", asked for PLAN-OK and TASKS-OK). Law: [`../specs/ldatm-author-intent-binding.spec.md`](../specs/ldatm-author-intent-binding.spec.md) (SPEC-OK 2026-12-09). Tasks: [`ldatm-author-intent-binding.tasks.md`](ldatm-author-intent-binding.tasks.md). ADR: [`ADR 0022`](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) (Accepted 2026-12-09). Arm C policy: [`ldatm-author-intent-binding.permission-policy.md`](ldatm-author-intent-binding.permission-policy.md) (approved by the owner 2026-12-09).

The binding constitution is `.cursor/rules/architecture-principles.mdc`. `methodology_source` is `<none>`, so the check in §9 uses that rule's principles: single responsibility, dependency inversion, open/closed, testability, security, maintainability. `check_gate` is `python3 tooling/skill-sync/skill_sync.py check`. `test_gate` is `<none>`; the practical gates are the helper selftests and the app's no-key tests.

Paths are under `tooling/ldatm-skills-bundle/_ldatm/` unless noted. Arm C paths are under `tooling/ldatm-app/`.

---

## 1. Design choices (least machinery that satisfies the criteria)

| Choice | What it buys | Simpler option considered, and what it loses |
|---|---|---|
| The arrival anchor is one plan field, `arrival_query`, on each `departed` step, checked by the same screen helpers that check the completion pair (`_completion_pair_holds`, `author_observe_act.py` line 730). | One rule ("unique after, absent before") already proven on 31/31 recorded taps. No new settle loop. | A pre-declared target (S1-B): predicts rows nobody has seen, and would time out on AA60 every time. |
| Replay's wait is one `rt.wait_unique(driver, query, deadline_s, min_polls)` in `replay_runtime.py`, called by the template after `perform_step` for the arrival and finished queries. It reuses `_poll_unique`'s polling shape. | One bounded wait that fails at its bound, testable offline with a fake driver. | Calling `_poll_unique` from the template directly: it lives in the stamped script, so each fix means a re-stamp. In the runtime, it is fixed once and hashed by `runtime_sha256`. |
| The seal's write and verify halves both live in `replay_runtime.py`: `seal_manifest`, `ledger_append`, `verify_seal`, and one `canonical_json` used by all three. `finalize` imports it. | The run folder already carries `replay_runtime.py`, which is what the stamped script imports (`CQ-H1`), so replay can verify without a new import. One canonicalisation function on both sides. | A new `provenance.py`: replay would need a second vendored file, and the write and verify halves could drift. |
| The named-target floor (`named_targets`) and the row match (`rows_matching`) are pure functions in `author_stamp.py`. `finalize` imports them, as it already imports `lint_text`. | `stamp` refuses a dropped target; `finalize` routes on the same match. The dependency direction stays: the helper may import stamp, never the reverse. | A model extracting targets: a judgment where code should decide (`CQ-IB8`). |
| Routing is computed, not declared: `route_steps` in `author_observe_act.py` evaluates C1–C3 per step from the plan, `author-steps.jsonl` and the observe files at `finalize`. | No new per-step tool call, so no extra model turn per step. An agent that never asks is still stopped at `finalize` (`uncertain_step`). | A `check-route` call after every navigating step: one more turn per step, and an agent that skips it is caught only at `finalize` anyway. The agent may still ask mid-run; the code floor is at `finalize`. |
| The ask and review forms are one new module, `author_forms.py`: serve detached, issue a one-time token, accept one answer by exclusive create (`open(..., "x")`), render rows from page source. | Asks and reviews share token binding and rendering. `intake_form.py` (the Glance) and `resolve_studio.py` each keep their own server, so the Glance contract doesn't change. | Extending `intake_form.py`: couples the signed Glance (AC-H4.1) to the ask contract, and every ask edit would touch the Glance's selftests. |
| Pause and resume are helper subcommands (`pause`, `resume`) over the existing session code (`author-session.json`, the boot from `xcuitest_session_capabilities`, `author_observe_act.py` lines 666–695). Rebuild replays committed steps through the selectors `stamp` derives (`_derive_selector`). | One code path for all three arms. The device logic stays in Python with the rest of the device code. | Pause logic in the app runner: arm C only, and TypeScript would have to drive Appium. |
| Arm C pauses through a `PreToolUse` hook on a seventh tool, `mcp__ldatm__ask`, that returns `defer`; the tool has no allow rule, so the hook is its only approver, and its handler re-checks the answer (cas-guard approvals §2 and §7). | Stays in `dontAsk`. The process exits while paused. A missing hook or a parallel call is denied, not run unasked. | `canUseTool` or `AskUserQuestion`: denied in `dontAsk`, so arm C would move to `default`, and every AA43 row changes. |
| Status gains one value, `awaiting_review`. | The report and replay can tell "not yet reviewed" from "failed". | Reusing `draft`: a reviewed-pending test would look like one `stamp` never finished. |
| Replay takes the ledger path from the replay skill (`--ledger {{subjects_root}}/ledger/authored.jsonl`), and the script refuses a sealed run without it. | The manifest never names where its own proof lives. | Deriving it from `run_dir.parent.parent`: wrong when `runs_dir` is configured elsewhere. |

No new third-party dependency. No edit under `tooling/ldatm-authoring-skill/`.

---

## 2. Component responsibilities

| Module | Owns | Does not own |
|---|---|---|
| `author_observe_act.py` | `finalize`'s arrival check (Wave A); `route_steps`, R1–R5, `awaiting_review`, the seal call (B); `ask-open`, `ask-wait`, `ask-status`, `pause`, `resume`, `review-open` subcommands (B); `probe` acts (B) | Serving HTML; the replay wait; the seal's hashing rules |
| `author_stamp.py` | `arrival_query` and `prose_targets` checks on recorded observes; `named_targets`, `rows_matching`; `binding_ref` and binding records into the IR; the template's wait call and `--ledger` argument; `assist` emission (C) | Deciding certainty; review; device state |
| `author_forms.py` (new) | The ask and review forms: token, exclusive-create answer files, rendering rows from page source, escaping | Applying a decision to `author-meta.json` (the helper does that after reading a bound answer) |
| `replay_runtime.py` | `wait_unique`; the optional in-progress gap; `canonical_json`, `seal_manifest`, `ledger_append`, `verify_seal`; assist firing and counts (C) | Writing `author-meta.json`; any model call |
| `report_build.py`, `schemas/verdict.schema.json` | `provenance.seal`, `provenance.manifest_sha256`, `arrival_timeout`, `finished_timeout`, `assists_fired` (C) in the verdict | Re-judging a run |
| `ldatm-author/SKILL.md`, `ldatm-replay/SKILL.md` (bundle) | The arrival, target and ask rules; how arms A and B wait; passing `--ledger` | Enforcement: code enforces, prose explains |
| `tooling/ldatm-app/` | `plan-schema.ts` fields (A); the `ask` tool, its hook, the closed set of seven, `tool_deferred` as paused, `--resume`, caps across resumes (B, after the policy is approved) | Device state; review decisions |

---

## 3. Data shapes

**Plan step (`author-plan.json`), new optional fields:** `arrival_query` (required on a `departed` step), `deadline_s` (15 to 120), `prose_ref` (list of prose step numbers; empty for a helper step), `prose_targets` (list of `{phrase, on: "own"|"after"}`), `binding_ref` (ask id), `low_confidence` (bool), `helper_kind` (`dismiss`, `unplanned_screen`, `wait`). Plan level: `setup_covers` (prose step numbers a login profile replaces). `in_progress_query` becomes optional on a completion claim.

**Prose steps.** Code numbers the prose file (`intake.test_source.path`): each ordered-list item is a step, from 1. An "Expected" block becomes step `E`, checked on the terminal step's after-tap observe. A file with no ordered list raises R1 with `prose_unnumbered`, so a person reviews it.

**Records appended to `author-steps.jsonl`:** `ask` (ask id, `step_index`, trigger, prose step, proposal, reason, rows, observe path, `token_sha256`), `ask_answer` (ask id, choice, picked row or free text, `answered_at`), `pause`, `resume` (`matched`, `rebuilt`, `blocked`), `review_request`, `review_decision`. Probe acts carry `probe: true`.

**Files in the run folder:** `asks/<ask_id>.json` and `asks/<ask_id>.answer.json` (exclusive create), `asks/<ask_id>.token`; `pause-state.json`; `review-request.json`, `review-decision.json`, `review.token`; `seal-manifest.json`. `intake-approved.sha256`, written by `apply-json` at Glance approval, feeds R5's intake check.

**Ledger line** (`<subjects_root>/ledger/authored.jsonl`): `{"run_id", "manifest_sha256", "sealed_at", "prev_sha256"}`, where `prev_sha256` is the sha256 of the previous line's bytes, 64 zeros for the first. Appended with `O_APPEND` under an exclusive lock file, after `verify_chain` passes.

**IR additions (`author-ir.json`):** per navigating step `arrival_query` and `deadline_s`; per bound step a `binding` object (phrase, rows, ask id, `token_sha256`, `answered_at`, `tree_sha256`, `source` `ask` or `reused`); in Wave C, `kind: assist` steps (spec AC-IB9).

---

## 4. Wave A — arrival and the seal (no human channel)

1. **Plan and checks.** `write_plan` (app) and the helpers accept the new fields. `stamp` and `finalize` refuse `arrival_missing` and `arrival_query` (AC-IB1.1, AC-IB1.2). The completion pair's in-progress half becomes optional. `finalize` flags `terminal_anchor_unproven` (AC-IB1.7); before Wave B it is recorded only, because R4 does not gate yet.
2. **Template and runtime.** After `perform_step` (template line 713), the script calls `rt.wait_unique` for the arrival query, then for the finished query on a completion claim, each bounded by the step's `deadline_s`. A miss sets `arrival_timeout` or `finished_timeout`, and `outcome_of` treats either as a gap. `_in_progress_gap` (line 109) applies only when an in-progress query was declared. ⚠️ Ask-first: stamped template and replay evidence.
3. **Seal.** `finalize`, when it sets `authored`, calls `rt.seal_manifest` and `rt.ledger_append`. Before Wave B every seal records `review: none`. The script calls `rt.verify_seal(run_dir, ledger)` before its first gesture and refuses on mismatch. `report_build.py` projects `provenance.seal` and `manifest_sha256`. ⚠️ Ask-first: verdict.
4. **Fixtures.** The selftests gain the three must-fail fixtures (AC-IB8.1), built from `ladder_index.STUDIO_FIXTURE_XML`-style strings, with no device.
5. **Skill and prompt.** `ldatm-author` SKILL.md and `prompts/author-system.md` state the arrival rule and the optional in-progress query. `skill_sync` projects the skill.

Wave A changes what a stamped script does, so every Wave A change records a new eval version (AC-IB0.3).

---

## 5. Wave B — the ask, pause and resume, and the review

**Routing.** `route_steps` returns, per authored step, C1, C2 and C3 with reasons. `finalize` refuses `uncertain_step` while any failing step has no answered ask with its `step_index` (AC-IB2.1), and `unasked_deviation` for T3 (AC-IB5.3). Then it computes R1–R5 and either seals or sets `awaiting_review` and serves the review form.

**The ask, arms A and B (`CQ-IB7`, answered 2026-12-09).**
1. The agent writes the proposal to a file in the run folder and calls `ask-open --step-index N --proposal <path>`. The helper validates it (AC-IB3.1), appends `ask`, starts the form detached, pauses (closes the Appium session), and prints the URL.
2. The agent calls `ask-wait --ask-id X --slice-s 50`. It returns `{"status":"pending"}` with exit 0, or the bound answer. A `pending` result is never a failure.
3. After a few slices the skill ends the chat turn with "paused, waiting on <url>". On the person's next message the agent calls `ask-wait` again.
4. On an answer, the agent calls `resume`, then continues from the reported screen.

**The ask, arm C (after the policy is approved).**
1. The model calls `mcp__ldatm__ask` with the proposal. The hook finds no bound answer for this exact input and returns `defer`.
2. The runner sees `stop_reason: "tool_deferred"`, calls `ask-open` with `deferred_tool_use.input`, writes `session_id` and the deferred call into `pause-state.json`, and exits with the paused code.
3. `ldatm-author-agent --resume --run-dir …` calls `ask-status` (bound answer?) and `resume` (screen `matched` or `rebuilt`?), then calls `query()` with `resume: session_id` and the remaining spend and turn budget.
4. The hook now finds the bound answer and returns `allow`. The handler reads the answer through `ask-status` again and returns it as the tool result, or `isError` if none.
5. The round trip is in the mirror since `IB20` (2026-12-09, `claude-code-hooks.md`, "Defer a tool call for later"). On resume, the same call fires `PreToolUse` again. The resume must send no prompt, and it passes `permissionMode: "dontAsk"` again, because a resume doesn't restore the mode. A `tool_deferred_unavailable` result keeps the run paused. Which TypeScript `query()` shape sends no prompt is settled by the live run `IB35`.

**Pause and resume (all arms).** `pause` writes `pause-state.json`, appends `pause`, and deletes the Appium session. `resume` boots a session from `xcuitest_session_capabilities`, observes, and checks the last arrival anchor. On a mismatch it relaunches the app (with `target.reset_script` when the intake sets one), runs the setup steps and the committed non-probe steps through their derived selectors, and checks again. Then it appends `resume` with `matched`, `rebuilt` or `blocked`. Paused time is recorded as `paused_s` and excluded from the clocks.

**Review.** `review-open` writes `review-request.json` (every authored step beside its prose step, with the trigger items) and serves the form. The helper applies a bound decision: approve writes `authored`, the `review` object and the seal; reject or "prevent in setup" writes `attempted_and_failed` with the reason. In arm C the runner exits paused for review after `finalize`; the model never sees the form.

**Batch (`CQ-IB2`, answered 2026-12-09).** The lifecycle skill parks a paused test and moves on. A parked test resumes through `resume`, which rebuilds when the device has moved on.

---

## 6. Wave C — replay-time assists (gated)

No code until AC-IB9.5's gate holds. Then `stamp` emits `kind: assist` steps that a bound review decision approved, within AC-IB9.2's limits. `replay_runtime.py` gains `fire_assist(driver, step)`, which reads once, taps the exact target when the exact trigger is present, and logs `assist_fired` or `assist_skipped`. The verdict counts firings, and the run can still pass (`CQ-IB1`). The review form offers "approved assist".

---

## 7. Ask-first seams

| Seam | Wave | Who approves | Where recorded |
|---|---|---|---|
| Spec amends signed criteria (§3 of the spec) | all | owner, SPEC-OK | spec status line; predecessor status pointers (`IB01`) |
| Stamped template: the wait, `--ledger`, seal check | A | owner, with SPEC-OK and PLAN-OK | this plan |
| Replay runtime evidence and verdict schema | A | owner | this plan |
| Helper beyond AC-AA0.2 (route, ask, pause, resume, review, seal) | A, B | owner | spec AC-IB0.3 |
| ADR 0022 (human channel, seal, AC-SA1.5 reversal) | A–C | owner, Accepted | ADR status |
| Arm C policy table (seventh tool, `defer`) | B | owner, quoted | the policy file |
| ADR 0021's tool count | B | owner, at ADR 0022 acceptance | ADR 0021 dated note |
| Replay-time assist opcode | C | owner, at the data gate | tasks `IB50` |

---

## 8. Risks

| Risk | Mitigation |
|---|---|
| The defer handshake differs from what the plan assumes. | `IB20` refreshes the mirror before any resume code; the policy row stays "resume unverified" until a live run. |
| The C2 match asks too often (labels vary in case or spacing, or rows repeat). | DR-IB4 records asks per run; casefold and whitespace collapse are in the rule; bindings are reused per build (`CQ-IB4`). |
| Rebuild fails on flows that change app data under `noReset`. | The run stays paused with `resume_blocked`; the person restarts it. Recorded as a residual. |
| Seal false alarms, from line endings or a re-copied runtime. | Hashes are over bytes; `replay_runtime.py` is copied once at stamp and never rewritten; a selftest re-seals and re-verifies a byte-identical copy. |
| Wave A turns today's flaky passes into fails. | That's intended (G3). DR-IB3 sizes it from recorded replays first. |

---

## 9. Constitution check

- **Single responsibility:** forms serve and bind; the helper decides status; the runtime waits and verifies; the runner pauses the model. §2's table holds each line.
- **Dependency inversion and direction:** the stamped script depends on `replay_runtime.py` only. `author_observe_act` may import `author_stamp`, `author_forms` and `replay_runtime`; none of them imports `author_observe_act`. The app reaches the helpers only through CLIs.
- **Open/closed:** new plan fields are optional except `arrival_query` on `departed` steps; a recorded run with no seal replays as `unsealed` (`CQ-IB9`).
- **Testability:** every rule is a pure function over files, with selftests on fixtures and app no-key tests. The two live-only facts (defer resume, rebuild on a device) are named as provisional.
- **Security:** no secret enters a form, a manifest or the ledger; the credentials file is never hashed; forms bind to `127.0.0.1` with a one-time token; the model has no path to the review.
- **Maintainability:** one new module (`author_forms.py`), justified in §1. No new dependency.

No CRITICAL finding is known at drafting. Stage 4's analyze is in the tasks file.
