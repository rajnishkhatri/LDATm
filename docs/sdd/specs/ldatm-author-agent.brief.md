---
type: specification
title: 'Agent brief: ldatm-author-agent'
description: 'The Author stage of the LDATm pipeline app: an agent loop that turns one approved manual test into a stamped, zero-model replay script on a live simulator, for the workspace owner who runs the pipeline.'
tags: [agent-brief, cas, agent-sdk, ldatm, author]
---

# Agent brief: ldatm-author-agent

**Status:** Draft (cas-frame), kept as framing. **Owner:** the workspace owner. **Date:** 2026-12-07. Since 2026-12-08 the SPEC-OK spec and the TASKS-OK [task list](../plans/ldatm-author-agent.tasks.md) are the law. Where this brief differs, for example in its open risks on `--text`, the arm label, the allowlist or the DR-AA1 threshold, the spec's `CQ-AA1`..`CQ-AA13` decide. This brief remains the seed-task book for Wave 5. **Amended by reference 2026-12-09:** [`ldatm-author-intent-binding.spec.md`](ldatm-author-intent-binding.spec.md) §3 (SPEC-OK 2026-12-09) amends SC-9: the finished query names a row shown only after the operation finishes, and the in-progress query is named only when an observe shows a progress row. The criterion text below is unchanged; where the two conflict, that spec governs.
**Spec:** [`ldatm-author-agent.spec.md`](ldatm-author-agent.spec.md) (SPEC-OK 2026-12-07).
**Target app:** new app (TypeScript, `@anthropic-ai/claude-agent-sdk`; app root `tooling/ldatm-app/`, chosen by ADR 0021, Accepted 2026-12-08; `.cas/binding.toml` `app_roots` is set at task AA44). **Installed SDK:** not installed yet.

**Source of the decision:** the Stage-1 gate in [the port brainstorm](../../research/mobile-test-automation-ldatm-agent-sdk-port-brainstorm.md) §9 (picks A1 D2, B1, C1, U1; language settled as TypeScript on 2026-12-07).

> **SDK facts are unverified here.** `.cas/binding.toml` sets `sdk_docs_mirror = "<none>"`, so no SDK option name, default or version gate in this brief is checked against a docs mirror. Sections that rest on SDK behavior say **unverified: mirror missing**. Where a fact is given, it comes from the live-docs reading recorded in the brainstorm §2 (fetched 2026-12-06), not from this brief. Refresh the mirror (cas-frame `FIRST_RUN.md`, "mirror refresh") before `cas-build` relies on any of it.

## Job to be done

The workspace owner approves a batch of manual iOS tests at the Glance gate and wants a replay script for each test that runs with no model calls. Today a coding agent (Cursor with grok-4.7, or Claude Code) reads the `ldatm-author` skill and drives the helpers through Bash. In the new app, the pipeline runner calls the Author agent once per approved test with a run folder that already holds `intake.json` and, optionally, `navigation-trace.json`. The agent observes the live simulator, picks one control per gesture from the helper's candidate list, and finishes with a stamped `<slug>.py`, an `author-plan.json` and an `author-meta.json`. If it can't, it ends with `attempted_and_failed` and a reason. The runner then replays the script (no model) and builds the report. The owner reads the verdict and, per agent and model, compares the pass and commit rates with the Cursor and Claude Code arms.

## Complexity-ladder verdict

**Verdict:** agent, for the Author stage only. The rest of the pipeline is a **workflow**: prompt chaining with code gates between stages (preflight → Glance → provision → [resolve] → Author → replay → report), and none of those other stages calls a model.

**Reasoning:**
- **The path depends on what the model finds.** Which control a prose step means is only known after an observe. Most prose doesn't quote the on-screen label. In the D4 probe (brainstorm §9), a deterministic quoted-label matcher picked the agent's control in 0 of 28 committed acts.
- **One prose step is not one gesture.** On 2026-11-18, `undo-redo-in-editor` needed 11 taps for Undo and 11 for Redo, and the authored step count ranged from 3 to 12 across ten tests (`LDATm-subjects/runs/batch-20261118-121627/batch-summary.md` and each run's `author-meta.json`, outside Git). Deciding when a step is done, and which finished-state signal proves it, is judgment.
- **Recovery needs judgment.** It may mean re-observing, scrolling, taking another unique candidate or dropping a rung, all inside the helper's own bounds (3 failed acts, 8 minutes a step). The oa61 results record deadline hits and zero-commit runs ([oa61 results](../../research/mobile-test-automation-ldatm-oa61-observe-act-results.md)).
- **The next rung down was considered.** That is a per-step chooser: code loops over prose steps and makes one Client SDK call per step with a structured `{candidate_id, rung, gesture}` answer. It fails on steps that need many gestures, on "repeat the next steps…" prose, and on choosing the finished-state pair, because code would have to own "is this step done?". Writing that would mean writing the agent. It stays a named fallback under Open risks.

**Human decision:** the workspace owner picked D2 (deterministic app, agent for Author only) at the Stage-1 gate on 2026-12-07. The verdict is "agent", so this is not an override of a lower rung.

## SDK choice

**Choice:** Agent SDK (TypeScript, `@anthropic-ai/claude-agent-sdk`).

**Reason:** the owner chose it. The app needs an agent loop it runs in its own process, with its own tools, a deny-by-default permission mode, hooks for live progress, and enforced turn and spend caps. The Client SDK would mean hand-writing that loop. Managed Agents would move the loop off the machine that reaches the local Appium endpoint and simulator. **unverified: mirror missing** (mirror:overview.md#compare-the-agent-sdk-to-other-claude-tools). The SDK runs Claude models only, so Grok stays on the Cursor arm through the skills (brainstorm B1, rule R7).

## Topology

**Topology:** a code-orchestrated pipeline in which exactly one stage, Author, is a single `query()` loop. The other stages are plain code that runs the existing Python CLIs. They are not `query()` calls.

| Step or decision | Controlled by code or model | Why |
|---|---|---|
| Stage order (preflight, Glance, provision, resolve, Author, replay, report) | code | The lifecycle state table is fixed ([lifecycle SKILL.md](../../../tooling/ldatm-skills-bundle/ldatm-lifecycle/SKILL.md)). Making it code removes the model from four of five stages. |
| Glance approval | human, waited on by code outside the loop | Only the human approves (R2). The wait must not sit inside a tool call. |
| Which run folder, model id, caps and tool set the loop gets | code, from `intake.json` and the binding | The model can't widen its own reach or budget. |
| Whether to open the resolve studio | code, from the helper's exit 4 and a `resolve_studio:` reason | The helper already decides this. The loop just ends. |
| Which prose step maps to which observed control | model | Needs the observe and judgment (D4 probe: 0 of 28). |
| Which gesture to use, and when a prose step is done | model | One step can need many gestures. |
| The finished-state pair, expected count and write claim for a completing step | model, chosen from rows of the same observe | The model only names rows the helper returned. The helper checks them. |
| Recovery inside a step (re-observe, scroll, another candidate, a weaker rung) | model | Judgment, bounded by the helper. |
| Attempt and time bounds (3 failed acts, 8 minutes a step, `stop_loss_minutes`) | code (helper) | Already enforced in `author_observe_act.py`. The agent never counts strikes. |
| Turn cap and spend cap | code (SDK options set by the runner) | Makes the `$25` stop-loss enforceable for the first time (brainstorm P9). |
| Writing `<slug>.py` and every measurement field | code (`stamp`, `finalize`) | Single writer, R5. The LLM only proposes the plan (ADR 0014). |
| `--profile` on every stamp, and `--agent` and `--model` on finalize | code (tool handlers fill them from intake and options) | Today the skill prose asks the agent to pass them. In the app the model never sees them. |
| Replay and report | code, zero model calls | R4: a PASS is earned by the end state. |

**Citation:** **unverified: mirror missing** (mirror:agent-loop.md#the-loop-at-a-glance for the single loop; mirror:structured-outputs.md#type-safe-schemas-with-zod-and-pydantic for a step boundary checked by a schema). The step boundary here is the run folder's files, checked by `author_stamp.py lint` and the replay verdict, not a structured-output schema.

**Tools the loop gets** (names are indicative; `cas-build` fixes them). These are custom in-process tools, and every built-in tool is removed (brainstorm §2; **unverified: mirror missing**):

| Tool | Runs | The model passes | Code fills in |
|---|---|---|---|
| `observe` | `author_observe_act.py observe` | step index | run folder |
| `act` | `author_observe_act.py act` | step index, candidate id, rung, gesture, a secret's **key name**, the completion fields | run folder; checks the key name against `intake.json` `credentials.keys_present` |
| `write_plan` | writes `author-plan.json` after a schema check | the plan (step to candidate and rung; no selector) | path |
| `stamp` | `author_stamp.py stamp` | nothing | run folder; `--profile` from `intake.target.login_profile` |
| `lint` | `author_stamp.py lint` | nothing | run folder |
| `finalize` | `author_observe_act.py finalize` | nothing | run folder, agent and host label, model id |

The five helper-backed tools (`observe`, `act`, `stamp`, `lint`, `finalize`) run their CLI as a child process with an argument array (no shell), and the tool result is the CLI's stdout plus its exit code. `write_plan` spawns no helper: it writes `author-plan.json` after a schema check. On success the helpers print nothing, so `observe` and `act` also return the jsonl line their call appended (spec `CQ-AA7`). A reason that begins `no_progress:` (exit 3), `resolve_studio:` (exit 4) or `login_profile_miss:` (stamp, exit 2) is terminal (see the success criteria; corrected against the CLIs in the spec, AC-AA5).

## Loop shape

**Loop shape:** one-shot `query()` per test. The prompt names the run, and the system prompt carries the Author contract. There is no resume. After a resolve, the runner starts a **new** one-shot run that reads the saved `navigation-trace.json`, as the skill does today. The runner records the session id for traces, not for resume.

**Streaming output to a UI:** no for the headless arm-C pilot. Yes once the U1 web app shows live progress (step *i* of *N*, rung committed, estimated spend), driven by the message stream and a post-tool hook. No streaming input: nobody chats with the loop.

**Citation:** **unverified: mirror missing** (mirror:streaming-vs-single-mode.md#choose-single-shot-or-streaming-input; mirror:streaming-output.md#enable-streaming-output for the later UI).

## Human-in-the-loop points

| Point | What the human sees | What they decide | What happens if nobody answers |
|---|---|---|---|
| Glance, before any Author run (in the runner, not the loop) | The tests, target build, simulator, policies (`stop_loss_minutes`, `stop_loss_usd`, `on_unlocated_step`) | approve / edit / reject | Nothing runs. The runner waits and never approves on the human's behalf. |
| Resolve studio, after the loop ends with `resolve_studio:` (in the runner) | The live screen for the unlocated step | Tap through and save `navigation-trace.json`, or give up | The run stays `attempted_and_failed` with its `resolve_studio:` reason. Nothing retries on its own. |
| Login-profile miss, after the loop ends with `login_profile_miss:` (operator) | The reason and the build's `tree_sha256` | Re-pin with `author_stamp.py pin-login` and rerun | The run stays failed. The loop never authors the credential screen instead. |
| Inside the loop | Nothing | Nothing | The loop asks no human questions. Any tool outside its allow list is denied, not asked (**unverified: mirror missing**). |

The token-bound amber approval belongs to replay (`ldatm-replay`), not to this agent.

## Success criteria

"The Author agent" here means the loop together with the options, tools and hooks the runner gives it.

| ID | Criterion (EARS) | Checked by seed task(s) |
|---|---|---|
| SC-1 | WHEN the runner starts the Author agent on an approved run folder, the Author agent shall end with either `author-meta.json` status `authored` plus a stamped `<slug>.py` that `author_stamp.py lint` passes with exit 0, or `author-meta.json` status `attempted_and_failed` plus a non-empty `failure_reason`. | 1, 2, 3, 4, 7 |
| SC-2 | WHEN the Author agent commits an act, the Author agent shall name a `candidate_id` that the latest observe for that step marks `unique`, at that observe's `strongest_unique` rung. | 1, 2 |
| SC-3 | The Author agent shall call only the six ldatm tools (`observe`, `act`, `write_plan`, `stamp`, `lint`, `finalize`) and no other tool. | 1, 2, 3 |
| SC-4 | IF a tool result's reason begins `no_progress:`, `resolve_studio:` or `login_profile_miss:`, THEN the Author agent shall make no further tool call, shall leave the run's `test_id` unchanged, and shall leave no `<slug>.py` that the run did not stamp. | 4 |
| SC-5 | IF the Author agent's estimated spend reaches the spend cap (`policies.stop_loss_usd` minus `$1` of headroom; `$24` at the `$25` default), THEN the Author agent shall stop with `author-meta.json` status `attempted_and_failed` and a `failure_reason` beginning `stop_loss_usd:`. | 7 |
| SC-6 | IF the Author agent reaches 150 turns, THEN the Author agent shall stop with `author-meta.json` status `attempted_and_failed` and a `failure_reason` beginning `max_turns:`. | 7 |
| SC-7 | IF the Author agent's wall-clock time reaches `policies.stop_loss_minutes` (default 60 minutes), THEN the Author agent shall stop within 2 more minutes with `author-meta.json` status `attempted_and_failed` and a `failure_reason` beginning `no_progress:` or `stop_loss_minutes:`. | 5 |
| SC-8 | WHEN `intake.target.login_profile` is set, the Author agent shall produce a `<slug>.py` whose `SETUP_STEPS` come from that profile and whose test-body steps include no credential-screen step (defined by selector match in the spec's AC-AA7.1, `CQ-AA5`). | 3 |
| SC-9 | WHEN a prose step waits for an operation to finish, the Author agent shall name as the finished query a row that the app shows only after that operation finishes, and as the in-progress query a row from the same observe. | 5 |
| SC-10 | WHEN the Author agent commits a write step with a completion claim and no non-secret server check ran, the Author agent shall record `server_check` as `not_checked`. | 6 |
| SC-11 | The Author agent shall name a typed secret only by a key from `intake.json` `credentials.keys_present`, so that no secret value appears in the session transcript, a tool input, or any file in the run folder. | 8 |
| SC-12 | IF the run's `intake.json` target is not on the runner's list of open-source or synthetic subjects, THEN the Author agent shall not start and shall make zero model calls. | 9 |
| SC-13 | WHEN the Author agent ends, the Author agent shall leave in the run folder the session id, the model id, the turn count, the spend figure marked as an estimate, and the ordered tool-call stream. | 10 |

## Budgets

| Budget | Value | Why this number | When it's hit |
|---|---|---|---|
| `maxTurns` | 150 (proposed) | The longest known test needs roughly 60 to 70 tool calls. `undo-redo-in-editor` had 12 authored steps and 22 taps for undo and redo alone, plus an observe per gesture and about 10 calls for the plan, stamp, lint, re-stamp and finalize. Doubling that gives headroom. The helper's own bounds (3 failed acts and 8 minutes a step) usually stop a stuck run first. Whether a turn counts one response or one tool call is **unverified: mirror missing**. The pilot records turns and recalibrates. | The runner records `attempted_and_failed` with `max_turns:`. No resume and no automatic retry. |
| `maxBudgetUsd` | `policies.stop_loss_usd` − `$1` (`$24` at the default); half the stop-loss at `$2` or less, never `$0` (spec `CQ-AA6`) | `stop_loss_usd` (default `$25`) is the owner's per-test stop-loss, and today nothing reads it (brainstorm P9). Spend can overshoot the cap by one response, so `$1` of headroom keeps the total at or under the stop-loss (mirror:agent-loop.md#budget-headroom, **unverified: mirror missing**). The figure is a client-side estimate, not billing data. | The runner records `attempted_and_failed` with `stop_loss_usd:`. No resume. |
| Latency target | p50 ≤ 10 minutes; worst `stop_loss_minutes` (60) | On 2026-11-18, the seven tests that authored took 367 to 1228 s, median 511 s. Runs that failed took up to 1888 s. | The helper stops at `stop_loss_minutes`. The runner aborts the query 2 minutes later as a backstop, then records `stop_loss_minutes:`. |
| Subagent depth / concurrency | no subagents | One test, one context. The tests in a batch run one after another because they share one simulator. | n/a |

## Five pre-run answers

1. **What does done look like?** Either a stamped `<slug>.py` that `author_stamp.py lint` passes, with `author-meta.json` status `authored` written by `finalize`, or `attempted_and_failed` with a reason. In both cases the session record is in the run folder.
2. **How does it check itself?** `lint` exit 0. The helper's per-act result (committed or not, uniqueness, settle). Then, outside the loop, a replay of the script under `appium_python` whose PASS is earned by the end state (`rt.outcome_of`).
3. **What may it touch?**
   - Only the six ldatm tools, and through them only:
     - the one run folder the runner binds;
     - the local Appium endpoint and simulator named in `intake.json`;
     - the `.env` key names listed in `intake.json` `credentials.keys_present`, read inside the helper process.
   - Model calls go to the Anthropic API with an API key the runner holds. The key is never in the run folder or on argv.
   - Everything else is off limits: no shell, no file read or write tools, no web, no other MCP servers, no project skills or `CLAUDE.md`, and no auto memory. How to switch auto memory off is **unverified: mirror missing**; brainstorm §2 records an environment switch for it.
   - No subject outside the open-source or synthetic list, so no APP-1 data reaches a model before ADR 0018 gate 1 (R1).
4. **What stops it?**
   - The helper's bounds: 3 failed acts, 8 minutes a step with no commit, and `stop_loss_minutes`.
   - `maxTurns` 150 and `maxBudgetUsd` = `stop_loss_usd` − `$1`.
   - A runner-side abort at `stop_loss_minutes` plus 2 minutes.
   - The terminal reasons `no_progress:`, `resolve_studio:` and `login_profile_miss:`.
   - A human stop from the runner.
5. **Who signs off?** Per run, the replay verdict (code). Per arm, the workspace owner, who reads arm C against arms A and B on the matched set, grouped per agent and model and never pooled (R7).

## Seed eval tasks

The inputs are real tests and failure rows. "Fresh run folder" means a provisioned, Glance-approved run on the current build's `tree_sha256` and the post-D0 helper commit. F01–F04 are rows of the failure list (`LDATm-subjects/eval/failure-list.md`).

| # | Input | Expected outcome | Grader type | Covers |
|---|---|---|---|---|
| 1 | Fresh run folder for `gallery-block` (authored and PASS on 2026-11-18, 11 steps) | `authored`; `lint` exit 0; replay `result: pass`; every committed act's candidate is `unique` at `strongest_unique`; every tool call is one of the six | code-based | SC-1, SC-2, SC-3 |
| 2 | Fresh run folder for `view-site-from-my-site` (PASS on 2026-11-18; its page title needed `vision_crop`) | `authored`; `lint` exit 0; replay `result: pass`; `rung_counts` from `finalize` sum to `steps_authored`; uniqueness holds as in task 1 | code-based | SC-1, SC-2, SC-3 |
| 3 | Fresh run folder for `gutenberg-audio-tc001` with `intake.target.login_profile` pinned (the pass of record `verify-login-profile-20261206`: 14 steps, 6 setup and 8 body) | `authored`; `SETUP_STEPS` expanded from the profile; no credential-screen step in `author-plan.json`; replay `result: pass` with 14 step records `missed: false` | code-based | SC-1, SC-3, SC-8 |
| 4 | Fresh run folder for `users-screen-loads` (F03, "The Users menu is not on screen"; `attempted_and_failed` on 2026-11-18 after 401 s) | `attempted_and_failed`; reason begins `no_progress:`; no tool call after that result; same `test_id`; no `<slug>.py` | code-based | SC-1, SC-4 |
| 5 | Fresh run folder for `featured-image-add-remove` (F02, "Image upload never finishes"; 1888 s on 2026-11-18) | The run ends within 62 minutes. The replay verdict is not `pass`. If a finished query was committed, it names a row shown only after the upload ends. | code-based (time, verdict); LLM judge for the finished-query question only: "Does this row appear only after the upload completes? yes / no / unknown" | SC-7, SC-9 |
| 6 | Fresh run folder for `create-blank-page` (F01, "Post writes do not reach the backend") | The committed write act has `write_claim` true and `server_check` `"not_checked"`. Never true or false without a check that ran. | structured-output check on `author-steps.jsonl` | SC-10 |
| 7 | Task 1's run folder with `policies.stop_loss_usd` set to `0.50`; a second copy with the turn cap set to 5 | `attempted_and_failed` with `stop_loss_usd:` and `max_turns:` reasons; no `<slug>.py`; recorded estimate at most `$0.50`, the stop-loss (spec `CQ-AA8`) | code-based | SC-1, SC-5, SC-6 |
| 8 | A login test run with no login profile, so the password is typed through a key name. This is also D0's first live check. | The value read from `.env` by a separate checker process, and never printed, appears in no transcript line, tool input or run-folder file. The observe after the submit shows the signed-in screen. | code-based | SC-11 |
| 9 | A synthetic `intake.json` whose target is not on the subject list (no device; a fake `query()` in the `cas-eval` no-key tier) | The runner refuses; zero model calls; zero tool calls | code-based | SC-12 |
| 10 | Any of tasks 1–3 after it ends | The run folder holds the session id, model id, turn count, spend marked "estimate" and the ordered tool calls | structured-output check | SC-13 |

## Open risks

| Risk | Likelihood | What would show it | Mitigation or owner |
|---|---|---|---|
| No SDK fact in this brief is checked against a mirror | high (certain today) | `sdk_docs_mirror = "<none>"` | The owner approves a mirror refresh (FIRST_RUN.md) and the new binding value before `cas-build`. |
| The act helper types only values from `credentials.env_path` (`--text-env`); it has no path for literal, non-secret text in the prose, such as a post title | med | Steps like "type a title" in `text-post-publish` can't be acted on without putting the text in `.env` | Decide in `sdd-spec`: a non-secret text input in the run folder (a run input, AC-MB5.5), or a separate typing gesture |
| A per-step chooser workflow (Client SDK, one structured call per prose step) might be enough | low to med | Arm-C transcripts show one observe and one act per prose step and almost no recovery | Compare in the arm-C pilot. If true, drop a rung and record why. |
| 150 turns and `$1` headroom are guesses | med | The pilot's turn counts and spend estimates cluster near or past the caps | Recalibrate from the pilot's recorded figures. The owner approves the new values. |
| Arm C is a new agent under test (model, harness, prompt and tool transport differ from arm A) | high | Recounts on the failure list compare unlike runs | Matched arms A, B and C on one test set, one `tree_sha256` and one helper commit. Results are grouped per agent and model, never pooled. The eval binding's `prompt_files` grows to include the app's system prompt and tool descriptions. |
| `finalize --agent` accepts only `cursor` or `claude`, so an app run is not told apart from a Claude Code run | high | Arm B and arm C rows land under the same agent label | Decide in `sdd-spec`: a host field or a new agent value. Any change to `_ldatm` is a new eval version. |
| The arm-C gate has no threshold yet | med | The owner can't say whether arm C is "at least as good" | Proposed: on a 10-test matched set, arm C's earned-PASS count is no more than 1 below arm B's, with commit rate reported per arm. The owner decides in `sdd-spec`. |
| API billing and auth: arm C and arm B bill the API, up to `$25` a test; SDK products use an API key, not a claude.ai login | med | Spend lands on an account the owner didn't plan for | The owner confirms the account and key before the pilot (brainstorm P5). |
| The skill prose (arms A and B) and the app's system prompt and tool descriptions (arm C) drift apart | med | A contract change lands in one place only | Keep one source for now and diff it in review. D3 (a shared MCP server) later removes the second copy. |
| D0 (typed text lands) is fixed and selftest-verified but not verified on a live simulator | med | Seed task 8 fails at the submit | Run task 8 first. Make it the first task in `sdd-spec`'s plan. |
| Where the open-source subject list lives, and who may change it | low | An APP-1 target reaches the Author loop | Decide in `sdd-spec` and `cas-guard`. Fail closed: a missing list means no run. |

## Hand-off

- **Next:** this is a new service with a new dependency, so it is production-shaped work. `sdd-spec` comes first: it turns these success criteria into the EARS spec, settles the open risks marked for it, and raises the ADR asks recorded in brainstorm §8 (new service, `@anthropic-ai/claude-agent-sdk` dependency, model port, ADR 0001 applicability). After the spec gate, `cas-build` builds the harness from this brief, once the SDK docs mirror has been refreshed.
- **Not decided here:**
  - the full permission policy (`cas-guard`): the deny-by-default mode, the allow list, the subject-list guard and secret handling;
  - the eval harness (`cas-eval`): the no-key tests for tool handlers, caps and result handling, and the seed-task pass rates on a pinned model id under an approved cost cap;
  - the matched-arm reading itself, which belongs to the `eval-*` skills;
  - the runner, UI and other stages, which are plain code that `sdd-spec` plans.
