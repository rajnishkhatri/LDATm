---
type: plan
title: 'Tasks: intent binding, arrival, human review and a provenance seal for the Author agent'
description: >-
  Atomic tasks for the PLAN-OK intent-binding plan, in waves A (arrival and the
  seal), B (the ask, pause and resume, the review) and C (replay-time assists,
  behind a data gate), with owner gates, file-level touchpoints, dependencies
  and one pass/fail check per task mapped to the EARS criteria. Includes the
  Stage-4 analyze record. TASKS-OK 2026-12-09.
tags: [sdd, tasks, mobile-test-automation, ldatm, author, synchronization, human-in-the-loop, provenance]
---

# Tasks: intent binding, arrival, review and the seal

**Status: TASKS-OK 2026-12-09** by the owner ("Give both", asked for PLAN-OK and TASKS-OK). `IB00`–`IB03`, `IB20` and `IB21` are done: the owner gave SPEC-OK, PLAN-OK and TASKS-OK and accepted ADR 0022; the five predecessor specs carry dated pointers (`IB01`); the SDK mirror holds the defer round trip (`IB20`); the owner approved arm C's policy table (`IB21`). Wave A is built and committed (`128bfbf`, 2026-12-09): `IB10`–`IB19` meet their pass/fail cells, and the eval pin is `v7 arrival and seal` (`f1bd39b0a9f4`), the label the owner chose. The owner opened Wave B on 2026-12-09 ("Start Wave B"): `IB22`–`IB34` are built, committed (`4a931d9`) and meet their pass/fail cells, and the eval pin is `v8 ask and review` (`07b157f2eeff`), the label the owner chose. The live defer-and-resume proof was replanned on 2026-12-09 with the owner's answer "Split: SDK probe, then device": `IB35` proves the SDK round trip with a probe, and `IB36` runs arm C once on the simulator. Each needs the owner's approval and a cost cap. Arm C's policy stays provisional until `IB36` passes, and `IB39` is met except for these two. Wave A was handed over through [`ldatm-author-intent-binding-implement.handoff.md`](ldatm-author-intent-binding-implement.handoff.md). Law: [`../specs/ldatm-author-intent-binding.spec.md`](../specs/ldatm-author-intent-binding.spec.md) (SPEC-OK 2026-12-09). Plan: [`ldatm-author-intent-binding.plan.md`](ldatm-author-intent-binding.plan.md) (PLAN-OK 2026-12-09). Ids `IB00`–`IB82` are disjoint from `OA`, `SA`, `P`, `H`, `MB`, `T`, `A`, `R`, `NS` and `AA`.

Paths are under `tooling/ldatm-skills-bundle/` unless noted. App paths are under `tooling/ldatm-app/`. A code task is red, then green: add the assertion named in its pass/fail cell, watch it fail, then make it pass. Use `python3 -B` for every helper command. Selftests use temporary folders and fixture XML. No task boots a simulator or calls a model, except `IB35`, which needs the owner's approval and a cost cap. Commit only when the owner asks.

---

## Checklist (criteria are measurable)

Every criterion names an observable: an exit code, a reason string, a JSON field, a file written or not, a verdict value, or a hook decision. Three are statements of scope rather than behaviour, and each is checked by absence:
- AC-IB0.4 (nothing is skipped autonomously): `finalize` refuses an unasked deviation;
- AC-IB2.3 (escalation only): the plan schema has no certainty field;
- AC-IB7.6 (what the seal does not prove): no verdict, skill or form text claims signing or tamper-proofing.

The owner answered `CQ-IB1`–`CQ-IB7` on 2026-12-09, each with the recommended option, and the tasks follow those answers. `CQ-IB8` (`IB22`) and `CQ-IB9` (`IB13`) were confirmed as drafted at SPEC-OK (`IB00`).

---

## Owner gates (no code)

| Id | Gate | Depends | Pass/fail |
|----|------|---------|-----------|
| IB00 | **Done 2026-12-09.** The owner confirms or changes `CQ-IB8` and `CQ-IB9`, and gives SPEC-OK. (`CQ-IB1`–`CQ-IB7` were answered on 2026-12-09.) | — | The spec's status line quotes SPEC-OK with a date, and §9 records both decisions. Met: "Accept both", both decisions signed as drafted. |
| IB01 | **Done 2026-12-09.** After SPEC-OK, each predecessor's status line gains a dated pointer to this spec's amendment (§3), as the `CQ-AA16` amendment did. No criterion text changes. | IB00 | `git diff` on the five predecessor files touches status lines only. Met: the five status lines carry the pointer, and no other line changed. |
| IB02 | **Done 2026-12-09.** PLAN-OK and TASKS-OK, after this analyze is re-run against the answered spec. | IB00 | Both status lines quote the owner's OK. Met: "Give both". |
| IB03 | **Done 2026-12-09.** The owner accepts ADR 0022. ADR 0021 gains a dated note that links to it (seven tools). | IB00 | ADR 0022 status Accepted with the owner's words; ADR 0021 links to ADR 0022, and ADR 0022 links back. Met. |

---

## Wave A — arrival and the seal (no human channel)

`IB10`–`IB13` touch different files and may run together. `IB14` waits on `IB10` and `IB13`. `IB15` waits on `IB13`. `IB16` waits on `IB10`–`IB12`.

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| IB10 | **Done 2026-12-09.** `_ldatm/author_stamp.py`: read `arrival_query` and `deadline_s` from the plan. Refuse `arrival_missing` on a `departed` act with no anchor, and `arrival_query` when the row is not unique and visible on the after-tap observe, is on the own observe, or names a keyboard key. Accept a completion pair without `in_progress_query`; keep the screen rule when one is given. Refuse `deadline_s` outside 15–120. Write `arrival_query` and `deadline_s` into the IR. | IB02 | AC-IB1.1, AC-IB1.2, AC-IB1.3, AC-IB1.5 | `author_stamp.py selftest` exits 0. On the studio fixture with an after-tap observe: a missing anchor exits 2 with `arrival_missing`, and no `<slug>.py` is written; an anchor also on the own observe exits 2 with `arrival_query`; a valid anchor stamps it into the IR; a pair with no in-progress query stamps; `deadline_s` 121 refuses. Met 2026-12-09: `author_stamp.py selftest` PASS; 11 of its 14 arrival cases failed before the change. A keyboard key is an `XCUIElementTypeKey` row or any row inside an `XCUIElementTypeKeyboard`. |
| IB11 | **Done 2026-12-09.** `_ldatm/author_stamp.py`, the emitted template: after `perform_step`, call `rt.wait_unique` for the arrival query and, on a completion claim, for the finished query, each bounded by the step's `deadline_s`. Add the required `--ledger` argument and call `rt.verify_seal(run_dir, ledger)` before the first gesture. ⚠️ Ask-first (stamped template). | IB10, IB12, IB13 | AC-IB1.3, AC-IB1.4, AC-IB7.1, AC-IB7.4 | `author_stamp.py selftest` exits 0. The emitted script parses (`ast`), calls `wait_unique` after each navigating step's `perform_step`, and calls `verify_seal` before the first `perform_step`. A sealed script run with no `--ledger` exits non-zero before any gesture (fake driver). Met 2026-12-09: the script calls `await_step`, which calls `rt.wait_unique`, after `perform_step`, and calls `rt.verify_seal` before `replay_once`; with no `--ledger` it exits non-zero before any gesture. A mismatch logs one `fail` line (`cause` `test`) and exits 3. |
| IB12 | **Done 2026-12-09.** `_ldatm/replay_runtime.py`: add `wait_unique(driver, query, deadline_s, min_polls)`, which returns hit or `arrival_timeout`/`finished_timeout` and never passes at its bound; `outcome_of` treats both as gaps. `_in_progress_gap` adds `no_in_progress_negation` only when an in-progress query was declared. ⚠️ Ask-first (replay evidence). | IB02 | AC-IB1.4, AC-IB1.6, AC-IB8.2, AC-IB0.2 | `replay_runtime.py selftest` exits 0. A fake driver that never shows the row returns `arrival_timeout` after the fake clock passes `deadline_s`, with at least `min_polls` reads, and `outcome_of` is `fail`. A completion claim with no declared in-progress query gains no `no_in_progress_negation`; with one declared and no negation, it still does. The module imports no model SDK. Met 2026-12-09: `replay_runtime.py selftest` PASS (arrival wait); the module imports no model SDK. |
| IB13 | **Done 2026-12-09.** `_ldatm/replay_runtime.py`: add `canonical_json`, `seal_manifest(run_dir, review)`, `verify_chain(ledger)`, `ledger_append(ledger, line)` (`O_APPEND` under a lock file), `verify_seal(run_dir, ledger)`. The manifest holds the files of AC-IB7.3 and never reads the credentials file. | IB02 | AC-IB7.1, AC-IB7.2, AC-IB7.3, AC-IB7.5, AC-IB7.6 | `replay_runtime.py selftest` exits 0. In a temp subjects root: seal, then verify passes; a changed byte in `<slug>.py`, `author-ir.json`, `replay_runtime.py`, `intake.json` or the profile fails with `provenance_mismatch: <that file>`; an edited earlier ledger line fails `verify_chain`, and an append then refuses with `ledger_chain_broken`; a deleted manifest for a ledgered run id fails; a run with no manifest and no ledger line verifies as `unsealed`. No string in the module claims signing. Met 2026-12-09: `replay_runtime.py selftest` PASS (seal). The manifest records the eval version as `skill_head` and `skill_tree_dirty` from `intake.provision.skill_tree`. |
| IB14 | **Done 2026-12-09.** `_ldatm/author_observe_act.py` `finalize`: the same arrival checks as `IB10` on the committed acts; the optional in-progress half of AC-OA6.1; record `terminal_anchor_unproven` (AC-IB1.7); on `authored`, call `seal_manifest` and `ledger_append` with `review: none`. The ledger path comes from `--ledger`, which the skill and the app pass from the binding. | IB10, IB13 | AC-IB1.1, AC-IB1.2, AC-IB1.7, AC-IB7.3 | `author_observe_act.py selftest` exits 0. A completion claim with only a finished query finalizes; a `departed` act with no anchor refuses `arrival_missing` and leaves `status` not `authored`; AA60-shaped fixture data records `terminal_anchor_unproven`; an authored finalize writes `seal-manifest.json` and one ledger line whose `prev_sha256` is the previous line's hash. Met 2026-12-09: `author_observe_act.py selftest` PASS. The intake's test data is read as the prose file plus `test_source.title`. Arm C passes `--ledger <subjects_root>/ledger/authored.jsonl`. |
| IB15 | **Done 2026-12-09.** `_ldatm/report_build.py`, `_ldatm/schemas/verdict.schema.json`: project `provenance.seal` (`sealed`, `mismatch`, `unsealed`) and `provenance.manifest_sha256`; a `mismatch` is never `PASS`; add `arrival_timeout` and `finished_timeout` to the evidence the verdict shows. ⚠️ Ask-first (verdict). | IB13 | AC-IB7.1, AC-IB7.4, AC-IB7.5 | `report_build.py selftest` exits 0, and the schema validates the three seal values. A replay log carrying `provenance_mismatch` projects `mismatch` and a verdict that is not `PASS`. Met 2026-12-09: `report_build.py` and `schema_check.py` selftests PASS. The verdict also carries `wait_timeouts`, the runs that hit each bound. |
| IB16 | **Done 2026-12-09.** Must-fail fixtures in the `author_stamp.py` and `replay_runtime.py` selftests: F02-like (the in-progress row never leaves), F05-like (chrome only, the content row missing), AA60 with the anchor removed from the after-tap observe. Fixture XML is synthetic, not copied from run folders. | IB10, IB11, IB12 | AC-IB8.1, DR-IB2 | Both selftests exit 0, and each of the three fixtures ends either in a stamp refusal or in a replay outcome that is not `pass`: 3 of 3. Met 2026-12-09: 3 of 3 in each selftest, beside positive controls that pass; with the guards switched off, a fixture reaches `pass` and the selftest fails. |
| IB17 | **Done 2026-12-09.** `src/plan-schema.ts`, `prompts/author-system.md`, `test/plan-schema.test.ts`, `test/prompt.test.ts`: accept `arrival_query`, `deadline_s` and an optional `in_progress_query`; refuse a `departed` step without `arrival_query` (the handler reads `settle_outcome` from the jsonl, as `act` already reads lines); the prompt states the arrival rule. | IB02 | AC-IB1.1, AC-IB10.2 | `npm --prefix tooling/ldatm-app test` and `run typecheck` exit 0. A plan whose `departed` step lacks the anchor is refused and not written; the prompt test finds the arrival sentence. Met 2026-12-09: typecheck exit 0, and 83 of 83 tests pass with no credentials. The SDK tool's strict step shape gains the two fields too. |
| IB18 | **Done 2026-12-09.** `ldatm-author/SKILL.md`, `ldatm-replay/SKILL.md`, then `python3 tooling/skill-sync/skill_sync.py` to project. The author skill states the arrival anchor and the optional in-progress query; the replay skill passes `--ledger {{subjects_root}}/ledger/authored.jsonl` and states the seal check. | IB10, IB11 | AC-IB10.1, AC-IB7.4 | `skill_sync.py check` shows `ldatm` OK. Both skills contain the new rules; neither claims signing. Met 2026-12-09: `skill_sync.py check` exit 0; neither skill claims signing. |
| IB19 | **Done 2026-12-09.** Wave A repo gate, and the eval version record (AC-AA0.2's rule). | IB10–IB18 | AC-IB0.1, AC-IB0.2, AC-IB0.3 | `run_selftests.py` exits 0; `skill_sync.py check` shows `ldatm` and `ldatm-authoring` OK; app typecheck and tests exit 0; `git diff -- tooling/ldatm-authoring-skill` is empty; `git status` shows no run artifact, page source, `.env` or `__pycache__`; the eval pin names the new version. Met 2026-12-09: `run_selftests.py` exit 0, `skill_sync.py check` exit 0, app typecheck and tests exit 0, the frozen tree's diff is empty, and `git status` shows none of those files. The eval pin is `v7 arrival and seal` (`f1bd39b0a9f4`, commit `128bfbf`), the owner's label, in `~/Documents/LDATm-subjects/eval/prompt-versions.md`; `eval_ledger.py check` exit 0. |

---

## Wave B — the ask, pause and resume, the review

`IB20` and `IB21` gate every arm C task (`IB30`–`IB36`). `IB22`–`IB24` may run together. Helper tasks touch `author_observe_act.py` one at a time: `IB23`, then `IB25`, then `IB26`, then `IB27`.

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| IB20 | **Done 2026-12-09.** Refresh the SDK docs mirror with the upstream hooks page's "Defer a tool call for later" section, by the procedure in `.claude/skills/cas-guard/FIRST_RUN.md`. Record how the deferred call re-runs on resume and the one-call-per-turn rule. | IB03 | AC-IB4.6 | `docs/reference/claude-agent-sdk/` holds the section with a `retrieved:` date. The policy file's resume row cites it, or says plainly what it doesn't cover. Met: `claude-code-hooks.md` (source `https://code.claude.com/docs/en/hooks.md`, retrieved 2026-12-09, body byte-identical). `cas_check.mjs`, `cas_ap_check.mjs` and `cas_guard_check.mjs` exit 0. Findings, carried into `IB31` and `IB35`: on resume the same call fires `PreToolUse` again; the resume must send no prompt; a resume does not restore the permission mode; `tool_deferred_unavailable` is its own outcome; the deferred session lasts until the 30-day default retention sweep. |
| IB21 | **Done 2026-12-09.** The owner approves the arm C policy table, quoted in the policy file. | IB20 | AC-IB4.6 | The policy file's approval line quotes the owner. Until then no `IB30`–`IB35` work starts. Met: "Approve the table", quoted in the policy file's §5. |
| IB22 | **Done 2026-12-09.** `_ldatm/author_stamp.py`: `named_targets(prose_step)` (the `CQ-IB8` floor), `rows_matching(phrase, rows)` (casefold, collapsed whitespace, label, name or value), the `prose_targets` refusal, the `binding_unconfirmed` refusal, binding records into the IR; probe acts never reach the plan or the IR. | IB19, IB00 | AC-IB2.2, AC-IB3.2, AC-IB3.6, AC-IB5.4 | `author_stamp.py selftest` exits 0. AA60's prose sentence yields the target "My Site"; a plan without it refuses `prose_targets`; a phrase that is not a verbatim substring refuses; `binding_ref` to an unanswered ask refuses; an A answer writes the anchors and a binding record with `tree_sha256`; a `probe` act is absent from the IR. Met 2026-12-09: `author_stamp.py selftest` PASS. `named_targets` gives "My Site" from AA60's sentence; a missing target, a phrase that is not verbatim, and a `binding_ref` to an unanswered ask or to no ask each refuse; an A answer writes the anchor and a binding record with `tree_sha256`, and a B answer binds the picked row; a probe act is in neither the IR nor the script. |
| IB23 | **Done 2026-12-09.** `_ldatm/author_observe_act.py`: number the prose steps (ordered-list items, an Expected block as `E`, `prose_unnumbered`); `route_steps` for C1–C3; `finalize` refuses `uncertain_step` and `unasked_deviation`; binding reuse by `tree_sha256` (`CQ-IB4`). | IB22 | AC-IB2.1, AC-IB2.3, AC-IB3.7, AC-IB5.1, AC-IB5.2, AC-IB5.3, AC-IB0.4 | `author_observe_act.py selftest` exits 0. An AA60-shaped run with no ask refuses `uncertain_step` naming the terminal step and C2; the same run with an answered A ask passes routing; an unnamed visible alert fails C3; a skipped prose step without an ask refuses `unasked_deviation`; a reused binding from a different `tree_sha256` does not cover C2. Met 2026-12-09: `author_observe_act.py selftest` PASS on each case. Routing also refuses reuse from a source run whose seal no longer verifies; an answered ask on a skipped prose step covers it, and a prose step that `setup_covers` names is not skipped. |
| IB24 | **Done 2026-12-09.** `_ldatm/author_forms.py` (new), `_ldatm/run_selftests.py` (add it to `HELPERS`): detached serve on `127.0.0.1`, one-time token per form, answer by exclusive create, a second answer rejected, rows rendered from page source with the proposal highlighted, model text labelled and escaped, never truncated; the review view of every authored step beside its prose. | IB19 | AC-IB3.4, AC-IB3.5, AC-IB6.6 | `author_forms.py selftest` exits 0, and `run_selftests.py`'s PASS line names it. A post with a wrong token is rejected; a second post is rejected and the first answer stays; `<script>` in a proposal renders escaped; a 100 KB proposal renders whole. Met 2026-12-09: `author_forms.py selftest` PASS, named in `run_selftests.py`'s PASS line. The form serves on `127.0.0.1`, its token file is `0600`, and no half-written answer is left behind. |
| IB25 | **Done 2026-12-09.** `_ldatm/author_observe_act.py`: `ask-open` (validates shape, appends `ask`, starts the form, pauses), `ask-wait --slice-s` (`pending` exit 0, or the answer), `ask-status`; an answer C ends `ask_stopped`; no timeout anywhere. | IB23, IB24 | AC-IB3.1, AC-IB3.3, AC-IB3.5, AC-IB3.6, AC-IB4.1, AC-IB4.7 | Selftest exits 0. A proposal with no reason refuses `ask_shape` and serves nothing; `ask-wait` with no answer returns `pending`, exit 0, within the slice; a bound A answer is returned and an `ask_answer` line appended; a C answer ends `attempted_and_failed` with `ask_stopped:`; no code path writes `ask_unanswered`. Met 2026-12-09: selftest PASS. The `ask` record also keeps `input_sha256`, so arm C's `ask-status --input -` finds an ask from the raw tool input; the helper is the one normaliser (policy row). |
| IB26 | **Done 2026-12-09.** `_ldatm/author_observe_act.py`: `pause` (`pause-state.json`, `pause` record, delete the Appium session); `resume` (boot, observe, check, rebuild through derived selectors with `target.reset_script` when set, `resume` record, `paused_s`); `act --probe`. | IB25 | AC-IB4.2, AC-IB4.3, AC-IB4.4, AC-IB4.5, AC-IB5.4 | Selftest exits 0 with a fake session client. Pause sends one session delete and writes the state file; resume on a matching fake screen records `matched`; on a moved screen it replays the committed non-probe steps and records `rebuilt`; when the rebuilt screen still differs it records `blocked` and the run stays paused; `paused_s` is excluded from the authoring clocks. Met 2026-12-09: selftest PASS with a fake session client. A rebuild runs the intake's pinned reset script; 65 paused minutes don't count toward the 60-minute stage cap; `finalize` records `paused_s` and keeps it out of `duration_s`. |
| IB27 | **Done 2026-12-09.** `_ldatm/author_observe_act.py` and `_ldatm/intake_form.py` (`apply-json` writes `intake-approved.sha256`, nothing else changes in the Glance): R1–R5, `awaiting_review`, `review-open`, applying a bound decision (approve seals with the review, reject and "prevent in setup" end `attempted_and_failed` with a non-empty reason); `deadline_s` above 15 and `terminal_anchor_unproven` raise R4. | IB26, IB24 | AC-IB6.1, AC-IB6.2, AC-IB6.3, AC-IB6.4, AC-IB6.5, AC-IB6.7, AC-IB1.5, AC-IB1.7, AC-IB4.1 | Selftests exit 0. A run with no trigger seals with `review: none`; each of R1–R5 alone sets `awaiting_review` and no seal; an approval without a justification is rejected; an approval seals with the token's sha256; a rejection with an empty reason is rejected; an intake edited after approval raises R5. The Glance selftest still passes. Met 2026-12-09: selftests PASS, the Glance's included. A `deadline_s` above 15 raises R4, as AC-IB1.5 says, though AC-IB6.1's R-list puts the extra wait under R2; an intake with no recorded approval raises R5 too. `intake-approved.sha256` leaves out the keys written after approval (`provision`, the timing, `target.build`, `target.login_profile`), so readiness never raises R5. |
| IB28 | **Done 2026-12-09.** `_ldatm/report_build.py`: `awaiting_review` is not authored; replay of a run that is not `authored` refuses. | IB27 | AC-IB6.1 | `report_build.py selftest` exits 0, and an `awaiting_review` fixture projects "not authored". Met 2026-12-09: `report_build.py selftest` PASS. A not-authored run's verdict is FAIL and `verdict.md` and `verdict.html` say "not authored"; the verdict schema is unchanged. The emitted script refuses `not_authored: <status>` before any gesture for every status but `authored`, a draft included. |
| IB30 | **Done 2026-12-09.** `src/tools.ts`, `src/tools-sdk.ts`, `src/options.ts`, `src/guard-probe.ts`, tests: the seventh tool `mcp__ldatm__ask` (handler re-checks through `ask-status` and returns `isError` with no bound answer); a `PreToolUse` hook on it with `onFailure: "block"` (`defer` with no bound answer for this exact input, `allow` with one, no `updatedInput`); the closed set of seven; no allow rule names `ask`; no `always_ask`. | IB21, IB25 | AC-IB4.6, AC-IB10.2 | App tests and typecheck exit 0. The probe shows: no answer → `defer`; a bound answer for the same input → `allow`; a bound answer for an altered input → `defer`; a store read that throws → blocked. `options.test` finds seven names and no `ask` in `allowedTools`. Met 2026-12-09: typecheck exit 0; the no-key tests pass (`ask.test.ts`, `options.test.ts`); the probe shows all four decisions. A malformed input (a field outside the shape, or the helper's `ask_shape`) is denied, not deferred, since no form can open for it. |
| IB31 | **Done 2026-12-09.** `src/runner.ts`, `src/cli.ts`, `src/session-record.ts`, tests: `stop_reason: "tool_deferred"` → helper `ask-open` and `pause`, `pause-state.json` with `session_id` and `deferred_tool_use`, a distinct paused exit code; `finalize` returning `awaiting_review` → paused for review; `--resume` checks `ask-status` and `resume`, then resumes the same `session_id` with the remaining spend and turn budget; paused time is excluded from the wall-clock abort. | IB30, IB26 | AC-IB4.5, AC-IB4.6, AC-IB6.7 | App tests exit 0 with a fake query stream. A deferred result exits with the paused code and never `success`; `--resume` with no bound answer exits paused without calling `query()`; with one, `query()` receives the stored `session_id` and a cap equal to the stop-loss cap minus the recorded spend. Also (from `IB20`): `--resume` sends no prompt and passes `permissionMode: "dontAsk"` again, and a `tool_deferred_unavailable` result exits paused, never `success`. Met 2026-12-09: 100 of 100 no-key tests pass. The paused code is 5, the helper's `PAUSED_EXIT`. A `tool_deferred` result writes `deferred-tool-use.json` and calls `ask-open` with arm C, the session id, spend, turns and the deferred call's id and name; a C answer exits 3 and a blocked screen exits 5, neither calling `query()`; `--resume` refuses `--fixture-source`. `src/cli.ts` needed no change: it passes argv through and exits with the runner's code. |
| IB32 | **Done 2026-12-09.** `src/plan-schema.ts`, `prompts/author-system.md`, tests: `prose_ref`, `prose_targets`, `binding_ref`, `setup_covers`, `low_confidence`, `helper_kind`; no field declares certainty; the prompt states when to ask and that `uncertain_step`, `unasked_deviation` and `awaiting_review` mean ask or stop. | IB22, IB23 | AC-IB10.2, AC-IB2.3, AC-IB5.2 | App tests exit 0. A plan carrying `certain: true` or any unknown field is refused; the prompt test finds the ask rule. Met 2026-12-09: typecheck exit 0 and the tests pass. `certain`, `confidence` and any unknown plan or step field refuse, and the SDK tool's strict shape gains the same fields. A probe act is not a step's act, so a departed probe needs no `arrival_query`. |
| IB33 | **Done 2026-12-09.** `ldatm-author/SKILL.md`, `ldatm-lifecycle/SKILL.md`, then `skill_sync.py`: the targets, binding and ask rules; how arms A and B wait (`CQ-IB7`); the review; parking a paused test in a batch (`CQ-IB2`). | IB25, IB27, IB00 | AC-IB10.1, AC-IB4.7, AC-IB4.8, AC-IB5.1 | `skill_sync.py check` shows `ldatm` OK, and the skills state each rule as the owner answered. Met 2026-12-09: `skill_sync.py check` exit 0 with `ldatm` OK. The author skill states the targets, `binding_ref`, T1–T5, the arm A and B wait, the review and the ask-or-stop rule; the lifecycle skill states the paused run and parking. |
| IB34 | **Done 2026-12-09.** cas-guard exit checks on `tooling/ldatm-app`: typecheck; `cas_ap_check.mjs`; `cas_guard_check.mjs`; the offline probe. | IB30, IB31 | AC-IB4.6 | Typecheck exit 0; both checkers exit 0 or list only pre-existing findings; the probe exits 0. The policy file records the status line. Met 2026-12-09: typecheck exit 0; `cas_ap_check.mjs` exit 0 (0 findings, 1 pre-existing info); `cas_guard_check.mjs` exit 0 (0 errors, 0 warnings); the probe exit 0 (23 pass). The policy file's status reads provisional until `IB35`; its rows are unchanged. |
| IB35 | **Replanned 2026-12-09** with the owner's answer "Split: SDK probe, then device": the fixture run this row named can't resume, because AC-AA11.4 forbids a fixture run an Appium session and AC-IB4.4 opens one on every resume. SDK proof of the defer round trip: `src/defer-probe.ts` (new; the runner doesn't import it) runs one real `query()` on the installed SDK, with a stand-in `ask` tool on an `ldatm` server, so the real matcher `mcp__ldatm__ask` and the real `askDeferGate` apply, over an in-memory answer store. The first call defers; the probe binds an answer, then resumes the stored `session_id` with no prompt, `permissionMode: "dontAsk"` and the same gate. No device, helper or run folder. Needs the owner's approval and a cost cap (`maxBudgetUsd`); the key comes from the environment, never argv. | IB34 | AC-IB4.6 | The first result has `stop_reason` or `terminal_reason` `tool_deferred` and a `deferred_tool_use` named `mcp__ldatm__ask`. On resume the gate sees the same input and returns `allow`, the handler runs once, the model receives its result, and the spend stays under the cap. It settles which TypeScript `query()` shape resumes with no prompt (the mirror shows only `prompt: ""`) and how a resumed result reports turns and cost, which `IB31`'s runner relies on; a shape that differs from `IB31`'s goes to `sdd-replan`. |
| IB36 | Live defer-and-resume on the simulator: one arm C run whose synthetic prose names a target no row matches (T1), so the run must ask. The owner answers on the served form, then `--resume` continues it. Not AA60's test. Needs the owner's approval and a cost cap, and the owner is told before it runs. | IB35 | AC-IB4.4, AC-IB4.6 | The run exits paused (5) with `pause-state.json` holding `session_id` and `deferred_tool_use`. `--resume` records `resume` `matched` or `rebuilt` and resumes the same `session_id`. One `ask_answer` record exists, and the tool result carries it. A run that ends without calling `ask` proves nothing and is recorded as such, not as a pass. Until it passes, the policy status stays provisional. |
| IB39 | Wave B repo gate and eval version record. | IB22–IB36 | AC-IB0.1, AC-IB0.3 | As `IB19`. Partly met 2026-12-09 for `IB22`–`IB34`: `run_selftests.py` exit 0, `skill_sync.py check` exit 0, app typecheck exit 0 and 100 of 100 no-key tests, the frozen tree's diff is empty, and `git status` shows no run artifact, page source, `.env` or `__pycache__`. Committed as `4a931d9`. The eval pin is `v8 ask and review` (`07b157f2eeff`, previous `f1bd39b0a9f4`), the owner's label, in `~/Documents/LDATm-subjects/eval/prompt-versions.md`; `eval_ledger.py check` exit 0. Open: `IB35` and `IB36`. |

---

## Wave C — replay-time assists (behind the data gate)

No task here starts before `IB50` passes.

| Id | Task / file-level touchpoint | Depends | EARS | Pass/fail |
|----|------------------------------|---------|------|-----------|
| IB50 | The data gate: an interstitial recorded by the `IB82` census or a live run, and ADR 0022 Accepted (`IB03`). `CQ-IB1` was answered on 2026-12-09. | IB03, IB82 | AC-IB9.5, DR-IB5 | The owner's go is recorded in the tasks status line, citing the recorded interstitial. |
| IB51 | `_ldatm/author_stamp.py`: emit `kind: assist` only with a bound "approved assist" decision, within AC-IB9.2's limits. | IB50 | AC-IB9.1, AC-IB9.2 | Stamp selftest exits 0. An unapproved assist refuses `assist_unapproved`; a destructive label, typing, a fourth assist, an error-text trigger or a bound above the deadline refuses `assist_limits`. |
| IB52 | `_ldatm/replay_runtime.py`, `_ldatm/report_build.py`, the schema: `fire_assist`, the `assist_fired` and `assist_skipped` logs, `assists_fired`, and the never-fired report. A run whose approved assist fired can still be `pass`, with the count (`CQ-IB1`). | IB51 | AC-IB9.3, AC-IB9.4 | Selftests exit 0. A fake page with the trigger fires once and logs it; one without logs `assist_skipped`; a run whose only event is a firing is `pass` with `assists_fired` 1. |
| IB53 | `_ldatm/author_forms.py`: offer "approved assist" for a helper step. | IB51 | AC-IB6.4 | Forms selftest exits 0, and the option appears only for helper steps. |
| IB59 | Wave C repo gate. | IB51–IB53 | AC-IB0.1, AC-IB0.3 | As `IB19`. |

---

## Measurement (offline, read-only, outside Git)

| Id | Task | Depends | EARS | Pass/fail |
|----|------|---------|------|-----------|
| IB80 | A read-only probe in a session scratchpad, recorded under `~/Documents/LDATm-subjects/measurers/`: anchor coverage over recorded `departed` steps, and the replay arrival race. | IB19 | DR-IB1, DR-IB3 | Coverage is 31/31 on the same corpus, or the task routes to `sdd-replan`; the race count is recorded. |
| IB81 | Asks per run, minutes per ask and per review, from the first Wave B live runs' records. | IB39 | DR-IB4 | Recorded; above one ask per three steps routes to `sdd-replan`. |
| IB82 | The interstitial census, rerun after any reset or permission change. | — | DR-IB5 | Recorded; a non-zero count opens `IB50`. |

---

## Stage-4 analyze (2026-12-09)

A read-only check of the spec, the plan and this list against `.cursor/rules/architecture-principles.mdc`. It ran first against the draft, then again the same day against the SPEC-OK spec with the owner's answers folded in. Both runs gave the same result: every criterion mapped, no dangling reference, and no CRITICAL finding.

### Baseline

| Gate | Result |
|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | Exit 0. The PASS line names `schema_check.py`, `intake_form.py`, `ladder_index.py`, `resolve_studio.py`, `report_build.py`, `replay_runtime.py`, `author_observe_act.py`, `author_stamp.py`, `author_carry.py`. |
| `python3 tooling/skill-sync/skill_sync.py check` | Exit 2: `ldatm` OK (48 pairs) and `ldatm-authoring` OK (2 pairs). The one drift is family `eval`: an extra, git-ignored `.claude/skills/eval-lifecycle/scripts/__pycache__/eval_measure.cpython-312.pyc` dated 2026-12-08 22:07, which predates this session. It is not this board's, and it must be cleared before `IB19`'s gate can read exit 0. **Cleared 2026-12-09:** the stray `.pyc` was deleted, and `skill_sync check` exits 0 (11 families, 0 drifted). |
| `npm --prefix tooling/ldatm-app run typecheck` | Exit 0. |
| `npm --prefix tooling/ldatm-app test` | Exit 0: 75 tests, 75 pass. |

### Grounding

| Reference | Found |
|---|---|
| `author_stamp.py`: `_poll_unique` (504), `perform_step` (571; called at 713), `note_evidence` (627; called at 725), `_read_page` (656; called at 721), `lint_text` (903, hash check 905), `stamp` (971, hashes at 1061–1063) | Present at those lines on `ab90c98`. The template imports `replay_runtime as rt` (line 358). |
| `replay_runtime.py`: `_in_progress_gap` (109), `evidence_gaps` (119), `review_ok` (240), `outcome_of` (257) | Present. |
| `author_observe_act.py`: `run_act` (414), session boot from `author-session.json` (666–695), `_completion_pair_holds` (730), `finalize` (796), `script_produced_by` (1053) | Present. |
| `report_build.py`: `runtime_matches_author` computed in the provenance block (55–90) | Present. |
| `intake_form.py`: token helpers `served_token_sha` (117), `verify_gate_token` (126); `cmd_serve` (748), `cmd_start` (detached, 764), `cmd_wait` (789, exits 1 on timeout), `cmd_apply_json` (819); `xcuitest_session_capabilities` (1393, `no_reset` true) | Present. `cmd_wait`'s timeout exit is the Glance's; the ask's `ask-wait` returns `pending` instead (AC-IB4.7). |
| `schemas/intake.schema.json` `test_source.path`, `target.build.tree_sha256` | Present (`tree_sha256` read by `report_build.py`). |
| `.ldatm/binding.toml` `subjects_root` | Present. |
| App: `src/options.ts`, `src/tools.ts`, `src/tools-sdk.ts`, `src/runner.ts`, `src/cli.ts`, `src/session-record.ts`, `src/plan-schema.ts`, `src/guard-probe.ts`, `prompts/author-system.md`, tests | Present. |
| Skills: `ldatm-author`, `ldatm-replay`, `ldatm-lifecycle` under `tooling/ldatm-skills-bundle/` | Present. |
| SDK mirror: `defer`, `tool_deferred`, `deferred_tool_use` (`hooks.md`, `typescript.md`); `dontAsk` (`permissions.md`) | Present, retrieved 2026-12-08. The upstream "Defer a tool call for later" round trip is **not** in the mirror: `IB20`. |
| `author_forms.py` | New file, planned (plan §1). |
| Dependencies | None new. |

### Cross-check

| Check | Result |
|---|---|
| Every spec sub-criterion has a task | See the map below. |
| Plan files match task files | Yes. The plan's §2 modules are the files the tasks touch. `intake_form.py` is touched once (`IB27`), for one write in `apply-json`. |
| Constitution | Plan §9. One new module, justified. No dependency points from stamp or the runtime back to the helper. |
| Unmeasurable criteria | None. Three scope criteria are checked by absence (checklist). |
| Ask-first leakage | Every ⚠️ seam has a gate task: the template, replay evidence and the verdict wait on SPEC-OK and PLAN-OK (`IB00`, `IB02`); arm C waits on `IB21`; Wave C waits on `IB50`. |
| Signed text edited | None. Predecessor pointers wait for `IB01`. |
| Open items | None. `CQ-IB1`–`CQ-IB7` were answered on 2026-12-09, and `CQ-IB8` and `CQ-IB9` were confirmed as drafted at SPEC-OK the same day. |

| AC | Tasks |
|---|---|
| AC-IB0.1 | IB19, IB39, IB59 |
| AC-IB0.2 | IB12, IB19 |
| AC-IB0.3 | IB19, IB39, IB59 |
| AC-IB0.4 | IB23 |
| AC-IB1.1 | IB10, IB14, IB17 |
| AC-IB1.2 | IB10, IB14 |
| AC-IB1.3 | IB10, IB11 |
| AC-IB1.4 | IB11, IB12 |
| AC-IB1.5 | IB10, IB27 |
| AC-IB1.6 | IB12 |
| AC-IB1.7 | IB14, IB27 |
| AC-IB2.1 | IB23 |
| AC-IB2.2 | IB22 |
| AC-IB2.3 | IB23, IB32 |
| AC-IB3.1 | IB25 |
| AC-IB3.2 | IB22 |
| AC-IB3.3 | IB25 |
| AC-IB3.4 | IB24 |
| AC-IB3.5 | IB24, IB25 |
| AC-IB3.6 | IB22, IB25 |
| AC-IB3.7 | IB23 |
| AC-IB4.1 | IB25, IB27 |
| AC-IB4.2 | IB26 |
| AC-IB4.3 | IB26 |
| AC-IB4.4 | IB26, IB36 |
| AC-IB4.5 | IB26, IB31 |
| AC-IB4.6 | IB20, IB21, IB30, IB31, IB34, IB35, IB36 |
| AC-IB4.7 | IB25, IB33 |
| AC-IB4.8 | IB33 |
| AC-IB5.1 | IB23, IB33 |
| AC-IB5.2 | IB23, IB32 |
| AC-IB5.3 | IB23 |
| AC-IB5.4 | IB22, IB26 |
| AC-IB6.1 | IB27, IB28 |
| AC-IB6.2 | IB27 |
| AC-IB6.3 | IB27 |
| AC-IB6.4 | IB27, IB53 |
| AC-IB6.5 | IB27 |
| AC-IB6.6 | IB24 |
| AC-IB6.7 | IB27, IB31 |
| AC-IB7.1 | IB11, IB13, IB15 |
| AC-IB7.2 | IB13 |
| AC-IB7.3 | IB13, IB14 |
| AC-IB7.4 | IB11, IB15, IB18 |
| AC-IB7.5 | IB13, IB15 |
| AC-IB7.6 | IB13 |
| AC-IB8.1 | IB16 |
| AC-IB8.2 | IB12 |
| AC-IB9.1 | IB51 |
| AC-IB9.2 | IB51 |
| AC-IB9.3 | IB52 |
| AC-IB9.4 | IB52 |
| AC-IB9.5 | IB50 |
| AC-IB10.1 | IB18, IB33 |
| AC-IB10.2 | IB17, IB30, IB32 |
| DR-IB1 | IB80 |
| DR-IB2 | IB16 |
| DR-IB3 | IB80 |
| DR-IB4 | IB81 |
| DR-IB5 | IB82, IB50 |

No CRITICAL finding: every criterion has a task, every file and function the plan names exists or is a planned new file, no new dependency, and no signed text changes. One baseline note: the `eval` family's stray `.pyc` (above) predates this board.
