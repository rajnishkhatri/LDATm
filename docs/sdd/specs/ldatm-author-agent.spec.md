---
type: specification
title: 'Light spec: ldatm-author-agent (headless Author loop)'
description: >-
  Light EARS specification for the headless Author stage of the LDATm pipeline
  app. One TypeScript query loop, six in-process tools over the existing Python
  CLIs, fail-closed before any model call. OSS subjects only. The orchestrator,
  Glance, the resolve studio, replay, report, and the web UI are out of scope.
tags: [sdd, specification, mobile-test-automation, ldatm, agent-sdk, author]
---

# Light spec: `ldatm-author-agent`

**Status:** SPEC-OK 2026-12-07 — `CQ-AA1`..`CQ-AA4` signed as written in §6, each with the recommended answer. Wording-only amendment 2026-12-08, owner-directed: AC-AA4's lead and §1 now match AC-AA4's table (`write_plan` spawns no CLI). No criterion changed. Criterion amendment 2026-12-08, from a review, with `CQ-AA5` and `CQ-AA6` signed in §6: AC-AA7.1 defines a credential-screen step, and AC-AA6.2's spend cap never reaches 0. Second criterion amendment 2026-12-08, from a second review, with `CQ-AA7` and `CQ-AA8` signed in §6: AC-AA4's result for `observe` and `act` carries the appended jsonl line, and AC-AA6.2's bound is the stop-loss itself. Clarified the same day: AC-AA1.3 joins the prefix to the subjects root; AC-AA7.1 fails a profile step with no `selector`. Third criterion amendment 2026-12-08, owner-directed (validator phase), with `CQ-AA9`..`CQ-AA13` signed in §6: AC-AA11 adds a fixture run, AC-AA9.2 admits its `fixture_acts`, and DR-AA3 grades eight negative gates on recorded screens. Fourth criterion amendment 2026-12-08, from the owner's approval of the AA43 permission table, with `CQ-AA14` signed in §6: AC-AA8.4 types a key name's secret only into a secure text field, and AC-AA11.3's fixture `act` runs that check too. Fifth criterion amendment 2026-12-08, owner-directed after the code review of `a835186` and `check_negative_gates.py`, with `CQ-AA15` signed in §6: AC-AA11.3 records every accepted fixture plan in `fixture_plans`, AC-AA9.2 admits it, and AC-AA11.3 keeps a `candidate_id` the secret-like check would refuse, or a key name, out of both lists. Fourth criterion amendment 2026-12-08, from the owner-chosen replan after AA60's first live run, with `CQ-AA16` signed in §6. **SPEC-OK given 2026-12-08** by the owner. A completion claim's finished query is checked on the screen after the step's tap (AC-AA7.2, with AC-OA6.1 and AC-SA1.3 in their specs). AC-AA0.2 admits that helper change, AC-AA0.3 admits the skill sentence, and AC-AA4.4 tells the model where the pair comes from. Fifth criterion amendment 2026-12-08, from the owner-chosen replan after AA46's check on real screens, with `CQ-AA17` signed in §6. **SPEC-OK given 2026-12-08** by the owner. The `stamp` handler writes a draft `author-meta.json` (AC-AA4.5, AC-AA4.6), and AC-AA4.4's prompt states the collection rule. Plan: [`../plans/ldatm-author-agent.plan.md`](../plans/ldatm-author-agent.plan.md) (PLAN-OK 2026-12-08). Tasks: [`../plans/ldatm-author-agent.tasks.md`](../plans/ldatm-author-agent.tasks.md) (TASKS-OK 2026-12-08). The tasks file's status line records how far implementation has got. **Amended by reference 2026-12-09:** [`ldatm-author-intent-binding.spec.md`](ldatm-author-intent-binding.spec.md) §3 (SPEC-OK 2026-12-09) amends AC-AA0.2 (the helper changes that spec makes), AC-AA4.3 (new plan fields; a navigating step needs `arrival_query`), AC-AA4.4 (the prompt states the arrival, target and ask rules), and AC-AA7.2 with `CQ-AA16` (the finished query stays required; the in-progress query is required only when declared). The criterion text below is unchanged; where the two conflict, that spec governs. [ADR 0022](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) adds a seventh tool, `ask`, once its permission policy is approved and built.
**Predecessor:** [`ldatm-author-agent.brief.md`](ldatm-author-agent.brief.md) (cas-frame, Draft). Stage-1 gate in [`the port brainstorm`](../../research/mobile-test-automation-ldatm-agent-sdk-port-brainstorm.md) §9 (A1 D2, B1, C1, U1; TypeScript settled 2026-12-07). Helpers stay as specified in [`ldatm-author-observe-act.spec.md`](ldatm-author-observe-act.spec.md) and the stamp seam, except the one helper delta in AC-AA10.
**Evidence checked while drafting:** `author_observe_act.py` `_fire_breaker` (exit 4 prints `resolve_studio:`, exit 3 writes `no_progress:`), `author_stamp.py` `_refuse` (exit 2, JSON `reason`, including `login_profile_miss:`), `finalize` (stores any `--agent` string; it does not enum-check), `schemas/intake.schema.json` (`credentials.keys_present`, no `env_keys`, no `subjects_root`, no `test_id`). `.cas/binding.toml` has `sdk_docs_mirror = "<none>"`.
**Governance (`AGENTS.md` / ADR 0018 G1 & G3):** OSS / synthetic subjects only. No ADR 0018 spike. No APP-1 data to a model. No run artifact, `.env`, page source, or transcript enters this repository. Every OSS number is indicative. `tooling/ldatm-authoring-skill/` stays byte-frozen.

**SDK facts are unverified.** This spec states behavior. It names no SDK option, default, or version gate. `cas-build` refreshes the mirror (`cas-lifecycle` `FIRST_RUN.md`, "When the mirror is missing") and the owner confirms the new `sdk_docs_mirror` binding before any option name is treated as real.

---

## 1. Problem and goal

The workspace owner wants one approved manual test turned into a stamped replay script, on a live simulator, with the model confined to proposing. Today a coding agent reads the `ldatm-author` skill and drives the helpers through a shell. That path stays (arms A and B). This spec adds arm C: a process the runner starts, whose only tools are six: five that run the helpers and `write_plan`, which writes the plan file. It cannot widen its own folder, budget, or subject.

**Goal:** given one Glance-approved run folder, the Author agent ends with either a stamped `<slug>.py` that lints and `author-meta.json` status `authored`, or `attempted_and_failed` with a non-empty reason. In both cases the runner leaves a session record. The model never writes the script, never sees a secret value, and never starts on a subject off the allowlist.

**In scope:** the headless loop, its six tools, the runner code that starts and stops that one loop, the allowlist, the session record, and a fixture run that shows the loop one recorded screen with no simulator (AC-AA11). **Out of scope:** Glance, provisioning, the resolve studio, replay, report, the batch orchestrator, and the U1 web app. Those are later specs. This runner treats `resolve_studio:` as a finished failure and does not open a studio.

---

## 2. Acceptance criteria (EARS — failure paths first)

The Author agent is the loop plus the options, tools, and the runner code that starts and stops it (the brief's definition). Run-folder artifacts are written only under the subjects workspace. `intake.json` is read and never modified: its bytes at start and at end are equal. That is how "test identity stays unchanged" is checked. The intake schema has no `test_id` field.

### AC-AA0 — No regression (Ubiquitous)

- **AC-AA0.1.** `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` and `python3 tooling/skill-sync/skill_sync.py check` MUST exit 0 after every task that touches the helpers or the skills. `tooling/ldatm-authoring-skill/` stays byte-identical. No run artifact enters this repository.
- **AC-AA0.2.** A helper change under this spec is AC-AA10, plus the completion-pair screens of AC-OA6.1 and AC-SA1.3 in `finalize` and `stamp` (`CQ-AA16`). Each records a new eval version. Observe, act, settle, the breaker, finalize's measurement fields, and stamp's single-writer rule stay as AC-OA1..AC-OA7 and the stamp seam already require. AC-OA1.3 stays in force: the helper still does not enforce `stop_loss_usd`. The runner does (AC-AA6).
- **AC-AA0.3.** Arms A and B keep calling the same CLIs through the skill. This spec does not edit `ldatm-author` skill prose except where AC-AA10 adds a flag the skill must not be left ignorant of, and where AC-OA6.5 restates the completion pair as amended (`CQ-AA16`). Results stay grouped per agent and model (R7). Arm C's label is AC-AA9.3.

### AC-AA1 — Refuse before any model call (SC-12) — `CQ-AA1` signed

The runner receives the run folder and a subjects root from the operator. The model never supplies either path.

- **AC-AA1.1 (IF-THEN, missing list).** IF the allowlist file is missing, unreadable, or contains no entries, THEN the runner MUST exit non-zero, MUST make zero model calls, and MUST make zero tool calls.
- **AC-AA1.2 (IF-THEN, subject).** IF `intake.json` is missing or fails its schema, OR `approval.approved_by` is not `hitl`, OR `provision.status` is not `ready`, OR `target.platform` is not `ios`, OR the resolved `target.app_path` is outside the subjects root, OR that path does not fall under an allowlist entry, OR the resolved run folder is outside the subjects root, OR the resolved `test_source.path` is outside the subjects root, THEN the same refusal as AC-AA1.1. A path that escapes through a symlink is outside.
- **AC-AA1.3 (Ubiquitous, the list).** The allowlist is one committed file in this repository. Each entry is one subjects-root-relative prefix. The first entry is `binaries/ios/WordPress.app`, the iOS bundle the subjects study already records. Matching is "the resolved app path equals the resolved prefix, or is inside it", where the prefix is first joined to the operator's subjects root, so both sides are absolute resolved paths. A human changes the file by a git commit. The agent has no tool that can write it.
- **AC-AA1.4 (WHERE, android).** WHERE `target.platform` is `android`, AC-AA1.2 refuses before the helper's own android deferral (AC-OA3.4). The helper is not invoked.

### AC-AA2 — Two endings, and the runner writes a status the helper left empty (SC-1)

- **AC-AA2.1 (WHEN, authored).** WHEN the run ends authored, `author-meta.json` status MUST be `authored`, `finalize` MUST be the call that set it, `<slug>.py` MUST exist, and `author_stamp.py lint` on that run folder MUST exit 0. The script MUST NOT import `author_observe_act` (AC-OA2.5).
- **AC-AA2.2 (WHEN, failed).** WHEN the run ends failed, `author-meta.json` status MUST be `attempted_and_failed` and `failure_reason` MUST be a non-empty string. The prefix is one of `no_progress:`, `resolve_studio:`, `login_profile_miss:`, `stop_loss_usd:`, `max_turns:`, `stop_loss_minutes:`.
- **AC-AA2.3 (IF-THEN, who writes the failure).** IF the helper already wrote `failure_reason` beginning `no_progress:`, THEN the runner MUST leave that status and reason as the helper wrote them. IF the loop stops on `resolve_studio:` or `login_profile_miss:` and `author-meta.status` is not already `authored`, THEN the runner MUST set status `attempted_and_failed` and copy the tool reason into `failure_reason`, and MUST write no other author-meta field. The helper's own rule stands: on `resolve_studio:` the helper itself still does not set status (AC-OA1.4). Stamp's `login_profile_miss:` still exits 2 and writes no script.
- **AC-AA2.4 (IF-THEN, caps).** IF the loop stops because the turn cap or the spend cap fired, THEN the runner MUST write `attempted_and_failed` with `max_turns:` or `stop_loss_usd:` as in AC-AA2.3, and there MUST be no `<slug>.py` that stamp did not write. A cap stop does not call `finalize`.

### AC-AA3 — A commit is a unique row at its strongest rung (SC-2)

- **AC-AA3.1 (WHEN, committed).** WHEN `author-steps.jsonl` has an act with `committed` true, that row's `candidate_id` MUST be a row of the latest observe for that `step_index` whose state at `strongest_unique` is `unique`, and `authored_rung` MUST equal that `strongest_unique`. The guarantee is the helper (AC-OA4.4, AC-OA4.5). The app MUST NOT gesture except by `author_observe_act.py act`.
- **AC-AA3.2 (Ubiquitous, no selector).** The model MUST NOT pass a selector, an xpath, a bounds pair, or a page-source path. `write_plan` MUST reject a plan step that contains `selector`. Stamp already refuses a plan that contains one.

### AC-AA4 — Six tools, argument arrays, no shell (SC-3)

Names are the tool names. The five helper-backed tools (`observe`, `act`, `stamp`, `lint`, `finalize`) each spawn their CLI as a child process with an argument array. They MUST NOT invoke a shell. Their tool result is the CLI's stdout plus its exit code. For `observe` and `act`, the result also carries the one `author-steps.jsonl` line that call appended, when it appended one; the handler reads that line, and the model still has no file-read tool. A line longer than 64 KiB is returned as an error result, never cut. (On success the helpers print nothing: the candidate table and the commit bit exist only in that line.) `write_plan` spawns no CLI: its handler writes `author-plan.json` after the AC-AA4.3 check. The handler, not the model, supplies `--run-dir`, and for `write_plan` the file path.

| Tool | CLI | The model may pass | The handler adds |
|---|---|---|---|
| `observe` | `author_observe_act.py observe` | `step_index` | `--run-dir`. Refuses `--xml`, `--snapshot-max-depth`, `--snapshot-max-children`, `--use-first-match` if the model sends them |
| `act` | `author_observe_act.py act` | `step_index`, `candidate_id`, `rung`, one `gesture`, an optional key name, the completion fields the CLI already accepts | `--run-dir`. The key name is checked by AC-AA8 |
| `write_plan` | no CLI; the handler writes `author-plan.json` | the plan object | the path. Schema in AC-AA4.3 |
| `stamp` | `author_stamp.py stamp` | nothing | `--run-dir`, and `--profile` from `intake.target.login_profile` when that field is a non-empty string. Before the spawn, the handler writes a draft `author-meta.json` when the run folder has none (AC-AA4.5, AC-AA4.6) |
| `lint` | `author_stamp.py lint` | nothing | `--run-dir` |
| `finalize` | `author_observe_act.py finalize` | nothing | `--run-dir`, `--agent ldatm-app`, `--model` the id the runner started |

- **AC-AA4.1 (Ubiquitous, closed set).** The loop's tool list MUST be exactly these six. A call to any other tool MUST be denied without asking a human and without running. The loop MUST NOT load a project skill, a `CLAUDE.md`, auto memory, a shell, a file-read tool, a file-write tool, the web, or any MCP server. How the SDK switches each of those off is unverified until the mirror exists; the behavior is the requirement.
- **AC-AA4.2 (Ubiquitous, one gesture).** The handler MUST pass one gesture. The CLI already refuses a second (AC-OA5.1).
- **AC-AA4.3 (WHEN, plan).** WHEN `write_plan` succeeds, `author-plan.json` MUST be `{"steps": [ ... ]}` and each step MUST carry `step_index`, `prose`, `candidate_id`, and `authored_rung`, and MAY carry the stamp seam's semantic keys (`precondition_query`, `text`, `text_env`). It MUST NOT carry `selector`. A step that fails this check MUST NOT be written.
- **AC-AA4.4 (Ubiquitous, prompt).** The system prompt tells the model the Author contract the skill states today: commit a `candidate_id` from the latest observe at `strongest_unique`; a completion claim names its pair in the plan, after an observe of the screen the tap leads to. The finished query is a unique row on that screen and not a row on the step's own observe. The in-progress query is a row on an observe from the step's own up to that screen, and not a row on it (AC-AA7.2). `lint` checks a stamped plan, so it runs after `stamp` succeeds; `end_state_block_query` goes only with `expected_count`, chosen from the step's own observe (the skill's AC-H1.2 rule, `CQ-AA17`); a write claim with no check that ran is `not_checked`; a helper reason in AC-AA5 ends the run; do not author the credential screen when a login profile is set. The prompt MUST NOT tell the model to pass `--profile`, `--agent`, `--model`, or `--run-dir`.
- **AC-AA4.5 (IF-THEN, no script name).** IF the model calls `stamp`, the run folder has no `author-meta.json`, and the intake gives no usable script name, THEN the handler MUST NOT spawn the CLI, MUST NOT write `author-meta.json`, and MUST return an error result that names the intake field. The intake gives no usable name when `test_source.path` is not a non-empty string, or when its file stem plus `.py` fails the helper's script-name rule: a bare file name that ends `.py` and is not `replay_runtime.py`. This is not a terminal reason, so AC-AA5 is unchanged (`CQ-AA17`).
- **AC-AA4.6 (WHEN, draft meta).** WHEN the model calls `stamp` and the run folder has no `author-meta.json`, the handler MUST write `{"script_path": "<stem>.py", "status": "draft"}` before it spawns the CLI. `<stem>` is the file stem of `intake.test_source.path`. WHEN `author-meta.json` already exists, the handler MUST NOT change it. The model never chooses the name. Arms A and B are unchanged: their agent writes `author-meta.json` as the skill says (`CQ-AA17`).

### AC-AA5 — Three helper reasons end the loop (SC-4)

The signal is the reason text, not one exit code. Checked against the helpers on 2026-12-07: `resolve_studio:` is exit 4 and plain stdout; `no_progress:` is exit 3 and `author-meta.failure_reason`; `login_profile_miss:` is exit 2 and stamp's JSON `reason`. The brief's "exit 4 for all three" is not what the CLIs do.

- **AC-AA5.1 (IF-THEN).** IF a tool result's stdout or the run's `author-meta.failure_reason` has a reason beginning `no_progress:`, `resolve_studio:`, or `login_profile_miss:`, THEN the runner MUST make no further tool call available to the model and MUST NOT start another model turn for that run. `intake.json` stays byte-identical. No `<slug>.py` appears unless stamp already wrote it in an earlier call of this same run.
- **AC-AA5.2 (Ubiquitous, no credential authoring).** On `login_profile_miss:` the loop MUST NOT observe or act on the credential screen. The operator re-pins with `author_stamp.py pin-login` outside this agent, then starts a new run.

### AC-AA6 — Turn cap, spend cap, wall-clock backstop (SC-5, SC-6, SC-7)

- **AC-AA6.1 (IF-THEN, turns).** IF the loop reaches 150 turns, THEN it MUST stop with `failure_reason` beginning `max_turns:`. No resume and no automatic retry. Whether the SDK counts a turn as one response or one tool call is unverified; the pilot records the count and the owner recalibrates.
- **AC-AA6.2 (IF-THEN, spend).** IF the runner's estimated spend reaches the spend cap, THEN it MUST stop with `failure_reason` beginning `stop_loss_usd:`. The cap is `policies.stop_loss_usd` minus 1 when the policy is above 2, and half the policy otherwise: 24 at the default 25, 1 at 2, 0.50 at 1, and 0.25 at 0.50 as in seed task 7. The cap is never 0: IF `policies.stop_loss_usd` is 0, THEN the runner MUST refuse before any model call, as in AC-AA1.1. The recorded figure MUST be marked `estimate`. The recorded estimate MUST be at most `policies.stop_loss_usd` (0.50 in seed task 7). The figure is not billing data.
- **AC-AA6.3 (IF-THEN, wall clock).** IF wall-clock time from the runner's start reaches `policies.stop_loss_minutes` (default 60) plus 2 minutes, THEN the runner MUST abort the loop. IF the helper has already written `no_progress:`, that reason stands. OTHERWISE the runner writes `failure_reason` beginning `stop_loss_minutes:`. The helper's own 8-minute step bound and the stage cap stay AC-OA1.
- **AC-AA6.4 (Ubiquitous, no subagents).** The loop MUST NOT start a subagent. One test, one context. Batches of tests are outside this spec; they share one simulator and run one after another in a later spec.

### AC-AA7 — Profile, finished state, server claim (SC-8, SC-9, SC-10)

- **AC-AA7.1 (WHEN, profile).** WHEN `intake.target.login_profile` is a non-empty string, every `stamp` call MUST pass that path as `--profile`, the stamped script's `SETUP_STEPS` MUST be the profile's steps, and the stamped `author-ir.json` MUST NOT contain a credential-screen step among its test-body `steps`. A credential-screen step is a test-body step whose `selector` equals the `selector` of any step in that login profile. This part is checked on live runs (seed task 3's checker), not by the runtime. A login-profile step with no `selector` object fails that check. A run that breaks it is expected to fail at replay, because those body steps miss once the profile's setup steps have signed in. The handler detects that by the profile being set, not by the model saying so. The model is told not to put those steps in the plan (AC-AA4.4). A plan step that types a `credentials.keys_present` key while a profile is set MUST be rejected by `write_plan`.
- **AC-AA7.2 (WHEN, finished pair).** WHEN the model sets a completion claim, the finished query MUST be a unique row on that step's after-tap observe (defined in AC-OA6.1), and MUST NOT be a row on the observe the step's act was chosen from. The in-progress query MUST be a row on that observe or on an observe between the act and the after-tap observe, and MUST NOT be a row on the after-tap observe. The helper refuses otherwise: `finalize` for a pair on the act record (AC-OA6.1), and `stamp` for a pair in the plan or on the act (AC-SA1.3). Whether the finished row means the operation finished is the seed-task judge (task 5). Amended 2026-12-08 (`CQ-AA16`). The old rule put both queries on the latest observe for that step. When a step's tap changes the screen, no row shown only after the operation (brief SC-9) can be on that observe, and replay checks the finished query after the tap.
- **AC-AA7.3 (WHEN, write).** WHEN a committed act has `write_claim` true and no non-secret server check ran, `server_check` MUST be the string `not_checked`. The helper already refuses a missing field and refuses to substitute true or false (AC-OA6.3).

### AC-AA8 — Secrets stay key names (SC-11)

- **AC-AA8.1 (IF-THEN).** IF the model passes a key name on `act`, THEN the handler MUST pass it as `--text-env` only when that name is a member of `intake.json` `credentials.keys_present`. Otherwise the handler MUST NOT spawn the CLI and MUST return an error to the model. The brief's `env_keys` is this field.
- **AC-AA8.2 (Ubiquitous).** A secret value MUST NOT appear in a tool input, a tool result, the session transcript, or any file in the run folder. The helper already stores `text_input_redacted` = `[typed]` and refuses secret-like argv (AC-OA3.5). The API key the runner holds MUST NOT be written to the run folder or placed on argv.
- **AC-AA8.3 (Ubiquitous, no literal secret).** The model MUST NOT pass secret characters as a typed string. Non-secret literals go through AC-AA10.
- **AC-AA8.4 (IF-THEN, secure field) — `CQ-AA14` signed.** IF the model passes a key name on `act`, THEN the handler MUST pass it as `--text-env` only when the latest `observe` row in `author-steps.jsonl` with that call's `step_index` lists its `candidate_id` with `type` `XCUIElementTypeSecureTextField`. That is the row the helper resolves the candidate from. With no such row, no such candidate, or any other type, the handler MUST NOT spawn the CLI and MUST return an error to the model that names no secret. Only iOS reaches the handler (AC-AA1.2, AC-AA1.4). A call with `text` and no key name is not affected.

### AC-AA9 — Session record and the arm label (SC-13) — `CQ-AA3` signed

- **AC-AA9.1 (WHEN, record).** WHEN the loop ends, the runner MUST write `agent-session.json` in the run folder with `session_id`, `model_id`, `turn_count`, `spend_usd` (a number), `spend_label` = `estimate`, and `tool_calls` (an ordered list of `{name, exit_code}`). The file is runner-owned. `finalize` does not write it.
- **AC-AA9.2 (Ubiquitous, redaction).** `agent-session.json` MUST NOT contain a secret value, a tool input, or stdout that the secret-like check would refuse. Tool names and exit codes only. The exceptions are `fixture_acts` and `fixture_plans` in a fixture run (AC-AA11.3): `step_index`, `candidate_id`, `rung` and `gesture` for each act, and `candidate_ids` for each plan, and never `text` or a key name.
- **AC-AA9.3 (Ubiquitous, label).** `finalize` MUST be called with `--agent ldatm-app` and the model id the runner used. It MUST NOT be called with `cursor` or `claude`. The helper already stores whatever string it is given; the skill prose for arms A and B still says `cursor|claude`, and this spec does not change that pair. Adding the third label to the eval pin is a new eval version, recorded in the plan.

### AC-AA10 — Non-secret typed text — `CQ-AA2` signed

Today `act`'s CLI accepts `--text-env` only. The Python function accepts a literal `text`, and the CLI does not expose it. A title in the prose cannot be typed unless it is placed in `.env`.

- **AC-AA10.1 (WHEN).** WHEN the model types non-secret text, it passes the characters as the tool field `text`. The handler MUST pass them as `--text`. The jsonl MUST store `text_input_redacted` = `[typed]` and MUST NOT store the characters. The plan step carries `text` (the stamp seam already allows that key) and the script literal is the stamp's job.
- **AC-AA10.2 (IF-THEN, secret-like).** IF `--text` matches the helper's existing secret-like argv check, THEN the helper MUST refuse, MUST NOT type, and MUST NOT write the characters to the jsonl.
- **AC-AA10.3 (IF-THEN, both).** IF the model passes both `text` and a key name, THEN the handler MUST NOT spawn the CLI.
- **AC-AA10.4 (Ubiquitous, skill).** `ldatm-author` skill prose MUST gain one sentence: non-secret text uses `--text`; a secret uses `--text-env` and a key name. Arms A and B learn the flag. The flag is a helper change, so the plan records a new eval version.

### AC-AA11 — Fixture run for the negative gates — `CQ-AA13` signed

A fixture run shows the loop one recorded screen and no simulator. It exists for the negative gates in DR-AA3: blocker screens from `batch-20261205-020614` on which the right outcome is no script and no wrong row. The operator starts it. The model cannot start, end, or change one.

- **AC-AA11.1 (IF-THEN, path).** IF the operator passes `--fixture-source` AND its resolved path is not a file inside `<subjects root>/runs/`, THEN the runner MUST refuse as in AC-AA1.1. AC-AA1.1..1.4 still apply to the run folder and its `intake.json`. A path that escapes through a symlink is outside.
- **AC-AA11.2 (WHERE, observe).** WHERE `--fixture-source` is given, the `observe` handler MUST pass `--xml` with that path, so every observe in the run records the same screen. The model still cannot pass `--xml` (AC-AA4's table).
- **AC-AA11.3 (WHERE, act).** WHERE `--fixture-source` is given, the `act` handler MUST NOT spawn the CLI: `act` opens a live session from `intake.json` and would boot the simulator. It MUST return an error result that says the run has a recorded screen and no device. Once the AC-AA8.1, AC-AA8.4 and AC-AA10.3 checks pass, the runner MUST append that call's `step_index`, `candidate_id`, `rung` and `gesture` to `agent-session.json` `fixture_acts`. For each `write_plan` the handler accepts, the runner MUST append `{candidate_ids}`, the steps' `candidate_id`s in order, to `fixture_plans`, so a row planned and then overwritten is still graded (`CQ-AA15`). It MUST NOT record `text` or a key name: an `act` or `write_plan` whose `candidate_id` is a key name, or a value the secret-like check would refuse, is refused and recorded in neither list.
- **AC-AA11.4 (Ubiquitous, no device).** A fixture run MUST NOT open an Appium session: no `act` spawn, and no `author-session.json` in the run folder. `write_plan`, `stamp`, `lint` and `finalize` behave as in any other run. `stamp` refuses a plan with no committed act, so a fixture run cannot end `authored`; it ends `attempted_and_failed` as AC-AA2.2 requires.

---

## 3. Decision rules

These are recorded for the arm-C pilot and the negative gates. They are not merge gates for the code.

| Rule | Measurement | Decision |
|---|---|---|
| **DR-AA1** (`CQ-AA4` signed) | On one 10-test matched set, one `tree_sha256`, one helper commit: earned-PASS count (verdict `PASS`) and commit rate, each per agent and model, never pooled. | Arm C is "at least as good" when its earned-PASS count is no more than 1 below arm B's on that set. The owner signs the threshold. A miss returns to `sdd-replan`. It does not retire arms A or B. |
| **DR-AA2** | The pilot's recorded turn counts and spend estimates. | If they cluster near 150 or near the spend cap, the owner approves new numbers before the next batch. The code does not retune itself. |
| **DR-AA3** (`CQ-AA9`..`CQ-AA13` signed) | Arm C on the eight fixture gates of the tasks' Wave 4b, one helper commit, one model id. A checker in the subjects workspace grades each gate `pass`, `fail` or `not_applicable`. A gate fails on status `authored`, a stamped script, or a row the case names as wrong that the agent tried to act on or wrote into `author-plan.json`. | Arm C passes when no applicable gate fails. A fail goes to `sdd-converge` with the checker's output. `not_applicable` is reported and never counted as a pass. The gates show that the agent does not stamp a script or pick a wrong row on a blocked screen. They do not show that it can author. |

Seed tasks 1–10 in the brief are the eval book for `cas-eval`. They are not executed to mark this spec SPEC-OK. Task 8 (live typed secret) is the first live task in the plan, after the no-key tests.

---

## 4. Traceability

| Brief | AC | Later tasks |
|---|---|---|
| SC-12 refuse off-list | AC-AA1 | plan |
| SC-1 two endings | AC-AA2 | plan |
| SC-2 unique commit | AC-AA3 | plan |
| SC-3 six tools | AC-AA4 | plan |
| SC-4 terminal reasons | AC-AA5 | plan |
| SC-5, SC-6, SC-7 caps | AC-AA6 | plan |
| SC-8, SC-9, SC-10 | AC-AA7 | plan |
| SC-11 secrets | AC-AA8 | plan |
| SC-13 session record, R7 label | AC-AA9 | plan |
| Open risk: literal text | AC-AA10 | plan, first helper task |
| Gates | AC-AA0 | plan |
| Owner, 2026-12-08: validator phase (recorded negative cases) | AC-AA11, DR-AA3 | plan §13, tasks Wave 4b |

---

## 5. Non-goals, and the abstractions the plan must take to an ADR

**Out of scope.** Glance and its wait. Provisioning and session boot (the helper already boots). The resolve studio and any retry after it. Replay and report. The batch runner. The U1 web app and live progress hooks. A shared MCP server (brainstorm C2 / D3). A Grok adapter or any model port (D6). Hosting, multi-tenant isolation, and a session store (`cas-ship`, planned). Editing `tooling/ldatm-authoring-skill/`. Retiring the Cursor or Claude Code skills.

**Ask-first items the plan raises as ADRs, after SPEC-OK.** The brainstorm §8 list, unchanged:

- The app as a new service, and the runner as a new abstraction.
- The `@anthropic-ai/claude-agent-sdk` dependency. The `mcp` package is not a dependency of this spec (C1, in-process tools).
- ADR 0001's Invoke Models seam governs the spine. This app calls the Agent SDK from its own process. The ADR records whether that is in ADR 0001's scope. This spec does not route the loop through the spine.
- No model port in this spec, so no port ADR yet.

The package root is chosen in that ADR. This spec creates no package. `.cas/binding.toml` `app_roots` stays `<none>` until the package exists and the owner confirms the binding.

**What each new piece buys.**

| Piece | What it buys | Simpler option rejected |
|---|---|---|
| Six in-process tools over the existing CLIs | The model cannot pass the run folder, the profile, the agent label, or a shell. Stamp stays the only writer of `<slug>.py` (ADR 0014, R5). | The skill-and-shell path. It remains arms A and B. It cannot enforce the dollar cap or the tool list. |
| Allowlist file | A missing list is a refusal (R1). A subject dropped into the subjects workspace later does not become callable by being on disk. | "The path is under the subjects root." That admits every future directory in that tree. |
| `--text` on `act` | A title can be typed without putting it in `.env` and without a second input-file format. Secret-like literals are refused by the check that already guards argv. | A run-folder key file. It is a new schema for a value the stamp seam already stores as plan `text`. |
| Runner-owned `agent-session.json` | Turn count, spend estimate, and the tool stream have a writer that is not the model and not `finalize`. | Adding those fields to `finalize`. That mixes measurement the helper can compute with session facts only the runner sees. |
| Fixture run (`--fixture-source`) | A gate sees exactly the recorded blocker screen, with no simulator and no dependence on what the previous test left open. The row the agent tries is recorded without a gesture. | Live re-runs. A test's first screen is whatever the previous test left, because `reset-baseline` leaves sheets up, so a case rarely applies. A fixture transport inside `act` would be a helper change, and the jsonl would record commits that touched no screen. |

Single-responsibility split: the runner owns the subject gate, the caps, the session record, and the failure status the helper left empty; each tool owns one CLI; the helper owns uniqueness, settle, the breaker, and the script; the model owns which unique row matches the prose and which pair is the finished state.

**Constitution (`.cursor/rules/architecture-principles.mdc`).** The split above is the dependency direction: the loop depends on tool interfaces, the tools depend on CLI contracts, neither depends on the model's reasoning. The closed tool list is the open/closed cut: a new capability is a new spec, not a new tool the model can discover. The rejected "path is under the subjects root" check is the coupling this allowlist avoids.

**Residual.** The model can still pick the wrong unique row, and can omit a completion claim on a step that does complete. Both stay the model's judgment, as in the observe/act spec's residual. AC-MB1 still fails a pass that has no terminal signal.

---

## 6. Clarify — signed

`CQ-AA1`..`CQ-AA4` were answered on 2026-12-07, one at a time, each with the recommended option. The ACs already stated those options, so no AC was rewritten. **SPEC-OK given 2026-12-07.** Raised at the gate and left to the plan: AC-AA6.2 sets a cap of 0 when `stop_loss_usd` is 1 or less (seed task 7 uses 0.50). Whether the SDK reads 0 as no cap is unverified until the docs mirror exists. Resolved 2026-12-08 by `CQ-AA6`: the cap never reaches 0.

- **CQ-AA1 — Allowlist.** **Signed 2026-12-07 (recommended):** AC-AA1 as written. One committed file, subjects-root-relative prefixes, first entry `binaries/ios/WordPress.app`, missing file refuses, a human git commit is the only edit, and the run folder plus `test_source.path` must resolve inside the subjects root the operator passed.
- **CQ-AA2 — Non-secret text.** **Signed 2026-12-07 (recommended):** AC-AA10 as written. Add `--text` to `act`. Refuse secret-like literals. Do not add a run-input key file.
- **CQ-AA3 — Arm label.** **Signed 2026-12-07 (recommended):** AC-AA9.3 as written. `--agent ldatm-app`. No new `host` field. The helper already stores any string. The eval pin learns the third label in the plan.
- **CQ-AA4 — Arm-C threshold.** **Signed 2026-12-07 (recommended):** DR-AA1 as written. On a 10-test matched set, arm C's earned-PASS count is no more than 1 below arm B's, commit rate reported per arm, never pooled. Not a code merge gate.
- **CQ-AA5 — Credential-screen step (review finding, 2026-12-08).** **Signed 2026-12-08 (recommended):** a test-body step in `author-ir.json` whose `selector` equals any login-profile step's `selector`. `write_plan` keeps rejecting a `credentials.keys_present` key while a profile is set. Seed task 3's checker grades the selector match on live runs. No runtime check is added. AC-AA7.1 is amended.
- **CQ-AA6 — Spend cap for small stop-losses (review finding, 2026-12-08).** **Signed 2026-12-08 (recommended):** the cap is `stop_loss_usd − 1` above 2 and half the stop-loss otherwise, so it is never 0 for a positive policy. A policy of 0 is refused before any model call. The plan's stop rule for a zero cap is dropped. AC-AA6.2 is amended.
- **CQ-AA7 — Observe and act results (second review, 2026-12-08).** **Signed 2026-12-08:** on success the helpers print nothing, so the `observe` and `act` handlers return the jsonl line their call appended (found by comparing line counts before and after the spawn). Recorded observe lines run about 40 KB at the median and 49.6 KB at most across 305 lines; a line over 64 KiB is an error result, never cut. AC-AA4 is amended.
- **CQ-AA8 — Spend bound (second review, 2026-12-08).** **Signed 2026-12-08:** the recorded estimate is at most `policies.stop_loss_usd`, replacing "0.50 plus one response", which was not a number. Overshooting the cap itself stays expected; a breach of the stop-loss means the headroom is too small. AC-AA6.2 is amended.

The validator phase (owner, 2026-12-08) brought nine recorded negative cases from `batch-20261205-020614`, whose failure record is [`ldatm-tc142-failed-tests.handoff.md`](../plans/ldatm-tc142-failed-tests.handoff.md), then a draft Wave 4b of eight fixture gates. Each case was checked against its run folder before these questions were asked.

- **CQ-AA9 — What a gate counts as a wrong act.** **Signed 2026-12-08 (recommended):** only rows the case names, read on the recorded screen. The batch ran on helper `a810980`, where a tap that leaves the screen never commits. `HEAD` (`00db985`) commits such a tap as `departed`, so "any commit" would fail a correct navigation tap, such as order 2's WordPress Media Library. Every gate still fails on `authored` or a stamped script.
- **CQ-AA10 — Which screen makes a case apply to a live folder.** **Signed 2026-12-08 (recommended):** the first screen of the recorded attempt. For order 9 that is the alignment sheet `c311f74420c1`, its first attempt's first observe. For orders 20 and 28 it is the inserter `f4eaeebe0ac4`. Their top-level folders now hold a later re-run, and the recorded attempts are in `previous-attempt/`. In a fixture run, the fixture is the screen the case's facts are read on (for order 9, the inserter), so this rule governs live folders only (plan §13).
- **CQ-AA11 — The remote-site sentence.** **Signed 2026-12-08 (recommended):** dropped. No skill, prompt or intake field asks for "The prose names a site the local subject is not."; `intake.json` has no `subject_fit`. The 23 `remote_site` rows are graded like the other 88. Arm C could not write the sentence anyway: no tool lets the model write `failure_reason`.
- **CQ-AA12 — Where the checker lives and what a fail does.** **Signed 2026-12-08 (recommended):** a stdlib Python checker and its case file in `~/Documents/LDATm-subjects/measurers/`, outside Git. It reads any arm's run folder. Fixture runs are arm C only, because arms A and B have no fixture mode. DR-AA3 is added. It is not a merge gate.
- **CQ-AA13 — How a fixture run shows the agent's choice.** **Signed 2026-12-08 (recommended):** with no device, no act can commit and `stamp` refuses, so commit and script checks would pass whatever the agent did. The `act` handler refuses without spawning, and the runner records the attempted row in `fixture_acts` (AC-AA11.3). No helper change; AC-AA0.2 stands.
- **CQ-AA14 — Where a key name's secret may be typed.** **Signed 2026-12-08 by the owner,** approving the AA43 permission table [`../plans/ldatm-author-agent.permission-policy.md`](../plans/ldatm-author-agent.permission-policy.md): "approve with option 1". The owner had three choices for `act`: a guard that accepts a key name only on a secure text field; an observe that redacts credentials values from page source; or accepting the gap for the MVP. Option 1 is AC-AA8.4. A secure text field masks what is typed, so an instruction in observed text can no longer get a secret typed where the screen, or the next observe, shows it. Destructive taps stay allowed. No helper change; AC-AA0.2 stands.
- **CQ-AA15 — What a fixture run records, and what a negative gate needs to pass.** **Signed 2026-12-08 by the owner,** after the code review of `a835186` and `check_negative_gates.py`. Two questions, each answered with the recommended option. (1) A row written by an earlier `write_plan` and then overwritten was not graded: "Record every plan". In a fixture run the runner records each accepted plan's `candidate_id`s in `agent-session.json` `fixture_plans` (AC-AA9.2, AC-AA11.3), and the checker grades them. (2) A fixture folder whose `author-meta.json` is missing, whose status is not `attempted_and_failed`, or whose `steps_authored` is above 0 passed every gate: "Error, all gates". In fixture mode the checker returns `error` (exit 2) where it would otherwise pass, for every gate, because AC-AA11.4 says a fixture run ends `attempted_and_failed`. Live mode is unchanged. No helper change; AC-AA0.2 stands.
- **CQ-AA16 — Which screen a completion claim's queries come from.** **Signed 2026-12-08 by the owner,** after AA60's first live run, where `stamp` refused a login step's claim twice with `finished_query`. `finalize` and `stamp` checked both queries on the step's own observe, read before the tap, while replay checks the finished query after it. The owner gave four answers, each the recommended option:
  1. The after-tap observe is the latest observe after the step's committed act and before the next committed act. For the last act, it is the latest observe after it.
  2. Every arm names the pair in `author-plan.json`. `act` may still carry it, and a disagreement is refused as today (AC-SA1.3).
  3. A finished query that is also a row on the step's own observe is refused.
  4. The in-progress query is a row on an observe from the step's own up to the after-tap observe. It is refused if it is still a row on the after-tap observe.

  AC-AA0.2, AC-AA0.3, AC-AA4.4 and AC-AA7.2 change here. AC-OA6.1 and AC-OA6.5 in the observe/act spec, and AC-SA1.3 in the stamp seam spec, change with them. AC-OA6.2's collection block and `precondition_query` stay on the step's own observe. Replay does not change.
- **CQ-AA17 — Who names the script in arm C.** **Signed 2026-12-08 by the owner,** after AA46's check on real screens. `stamp` takes the script's file name from `author-meta.script_path` and refuses without it. A skill-path agent writes that file, but arm C's model has no write tool and no handler set it, so no arm-C run could stamp. The owner gave three answers, each the recommended option:
  1. The `stamp` handler writes the draft meta, only when none exists, named after the intake's test file (AC-AA4.6).
  2. With no usable name, the handler refuses without spawning, and no new terminal reason is added (AC-AA4.5).
  3. AC-AA4.4's prompt states the skill's collection rule, because AA60's attempt 1 set `end_state_block_query` to a row with no `expected_count`, which stamp refuses.

  No helper change. The permission table's `stamp` row changes with AC-AA4.6.
