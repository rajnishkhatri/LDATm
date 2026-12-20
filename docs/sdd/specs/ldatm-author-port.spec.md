---
type: specification
title: 'Spec: the Author app foundation — the gate, a clean stop, the tally, the skeleton, the run events file, stage contracts and the Author port'
description: >-
  EARS spec for the foundation the owner picked as O-1a on 2026-12-19: seven
  items, F1 to F7, that every later track reads or writes. The app's no-key
  tests run in CI and as the test gate. A usage-limit or auth error ends a run
  with its own reason and exit code. A read-only tally sorts the existing runs.
  The app gets folders for ports, adapters and stages, one composition root and
  import rules. Each run gets one events file with a run card, stage rows and
  model rows. One contract table checks the author stage on the way in and on
  the way out, and the stage ends with a typed outcome. The Author loop gets a
  port, a scripted adapter and a conformance suite, proven by one scripted run
  with no key and no device. The Claude SDK code's move, the stage runner's
  seams and what the console reads are written as interfaces and not built.
  SPEC-OK 2026-12-19. OSS subjects, pre-gate-1, indicative only.
tags: [sdd, specification, mobile-test-automation, ldatm, author, agent-sdk, ports-and-adapters, trace, stage-contracts]
---

# Spec: the Author app foundation

**Status:** **SPEC-OK — 2026-12-19, by the owner.** Asked "Do you accept the foundation's spec, plan, tasks and ADRs 0027, 0028 and 0029?", the owner answered "Accept all". Agent-drafted the same day. The owner picked what it covers, by id, in [the brainstorm's §11.3](../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md), and answered the mitigations of [the risk pass](../../architecture/risk/mobile-test-automation/ldatm-author-port-risk-report.md). The nine drafting decisions of §14.3 stand as drafted: they were named to the owner beside the question, and the owner changed none. No code exists yet. The text is signed now, so a later change comes by reference, from a replan or a new spec, and not by an edit here.

| Date | Change |
|---|---|
| 2026-12-19 | Drafted from [the handoff](../plans/ldatm-model-neutral-author.handoff.md) and the brainstorm's §11.2, after the owner's picks (O-1a, O-2a, O-3a and the tracks) and the risk pass. |
| 2026-12-19 | **SPEC-OK.** The owner answered "Accept all". The criteria are unchanged from the draft; only this status, the line below and §14.3's first paragraph record the acceptance. |

**With it:** [ADR 0027](../../architecture/adrs/application/mobile-test-automation/0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md), [ADR 0028](../../architecture/adrs/application/mobile-test-automation/0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md) and [ADR 0029](../../architecture/adrs/application/mobile-test-automation/0029-check-each-stage-in-and-out-from-one-contract-table.md), all Accepted 2026-12-19; [the plan](../plans/ldatm-author-port.plan.md), PLAN-OK; [the task list](../plans/ldatm-author-port.tasks.md), TASKS-OK; [the permission policy](../plans/ldatm-author-port.permission-policy.md), NOT approved: it wasn't part of the question.

**Ids:** `AC-AP` criteria, `DR-AP` decision rules and `CQ-AP` clarify items. `FF-27.x`, `FF-28.x` and `FF-29.x` are the fitness functions of the three ADRs. Task ids (`AP..`) are in the task list.

## 1. Problem and goal

**Problem.** Three tracks are waiting to be built on the Author app: other models behind a port, a stage runner, and a console. Each would have to reshape the app first, and each needs the same four things, which don't exist:

- a file that says, for every run, who ran it, under what settings and how it ended;
- one statement of what each stage reads and must leave, checked from outside the stage;
- a typed end for a stage: done, paused, or failed with a coded reason;
- a gate that runs the app's checks without anyone remembering to.

Two things are also wrong today. A run that hits the account's usage limit ends as an unnamed runner error, so a batch carries on and the failure counts against the agent. And 70 of 336 run folders have no verdict, all 25 of the app's runs among them, and nobody can sort them.

**Goal.** One small foundation that fixes those contracts and adds no new capability by itself. A person sees two changes: a clean stop on a usage-limit or auth error, and a count of what the existing runs reached. Everything else is for the three tracks.

**The owner's two conditions bind every item.** The trade-off is still done, and a feature or a check is added only when its benefit clearly exceeds its cost. §3 states both for each item. What isn't worth it now is listed in §12 with what would bring it back.

## 2. Definitions

| Term | Meaning |
|---|---|
| Run folder | `~/Documents/LDATm-subjects/runs/<run-id>/`. The record of a run (ADR 0027). Never inside this Git repository |
| Loop | The code that calls a model turn after turn and offers it tools. Today: the Claude Agent SDK's `query()` |
| Adapter | One loop behind the port, in its own folder under `src/adapters/` |
| Vendor package | A model vendor's SDK or a provider's client. Today there is one: `@anthropic-ai/claude-agent-sdk`. `zod` is a schema library and is not one |
| Segment | One start of the author stage in one process: the first start, or one resume. A run that pauses twice has three segments |
| Part | Which loop a model row came from inside a segment: `author`, `read` (the read-only loop over a person's answer) or `intake_agent` |
| Driver | The code that admits a segment, calls the loop, and records a pause or an end. Today: `runner.ts` |
| Claude path | A run with `--loop claude-sdk`, the default: today's code |
| Scripted loop | An adapter that plays a written script and calls no model |
| Fixture run | A run started with `--fixture-source`: one recorded screen and no device (AC-AA11) |
| Contract table | `schemas/stage-contract.json`: what each stage reads and must leave (ADR 0029) |
| Entry check, exit check | The contract's rules applied before a stage starts and after it ends |
| Block, warn | A rule at level block stops the stage or fails its outcome. A rule at level warn is recorded and the run goes on |
| Stage outcome | `done`, `paused`, or `failed` with a reason code |
| Reason code | One word from a closed list that says how a stage ended (`DR-AP3`) |
| Fault class | What crosses the port when a model call fails: `usage_limit`, `auth`, `refusal`, `retries_exhausted` or `other` |
| No-key tier | The tests that need no API key, no device and no network: `npm test` in the app, and the Python selftests |
| Fitness function | A check that fails the build when a decision of an ADR stops holding |

## 3. What is in, and why: benefit, cost and verdict

Sizes are estimates. None was measured.

| # | Item | What it buys | What it costs | Verdict |
|---|---|---|---|---|
| F1 | The gate: the app's no-key tests in CI and as the binding's `test_gate` | Every check below is enforced without anyone remembering. Today ADR 0021's "automated" checks run only when someone types `npm test` | A few lines in two files that are the owner's to change. CI needs Node and a download from the npm registry | In. Without it every other check is ungoverned |
| F2 | A clean stop on a usage-limit or auth error | A batch can stop on one exit code. The failure is counted as infrastructure and not as the agent's. The newest app run ended this way | About an hour: one pure classifier and two endings | In. Live runs, the pilot included, are blocked on it |
| F3 | A read-only tally of the stage each existing run reached | The "before" numbers, and the count the owner needs for T9-d. It changes nothing in the pipeline | One script of about 200 lines. As a file in the helpers' folder it starts a new version for the evals | In |
| F4 | Folders for ports, adapters and stages, one composition root, and import rules | New code has a place, and a rule can be read from the tree. A second model later touches one folder | Small. Until track A the rules guard only new code, because the five files that import the SDK are exceptions | In, with that limit stated |
| F5 | The run events file: a run card, the author stage's rows, model rows | Every run says who ran it and how it ended, even when it never reaches a verdict. One contract for the evals, the viewer and the console | About 150 lines and its tests. The model's words sit in the run folder a second time | In |
| F6 | The stage contract table, applied to the author stage: entry and exit checks, a schema for `author-meta.json`, a typed outcome | A run that ends without its file is named when it happens. Failures can be counted by cause | One table, one checker, one schema, one bad example for each rule. Two child processes of about 50 ms in a run. A wrong blocking rule costs a paid run, so shape rules warn first | In, scoped as §10.19 of the brainstorm scopes it |
| F7 | The port's interfaces, a scripted adapter, a conformance suite, and one scripted run end to end | The contracts are proven to fit together before anything is built on them, with no key | About a day. The interfaces are written before real code sits behind them, so they are marked draft | In, as a draft interface |

**Left out on purpose.** The move of the Claude SDK code behind the port, the stage runner, the checkpointer, the console, and any second model. §8 writes down their seams. §12 lists everything else that was considered and deferred.

## 4. Amendments by reference

This spec edits no signed text. It changes the following by reference.

### 4.1 Signed text this spec changes

| Signed text | What changes | Why |
|---|---|---|
| AC-AA2.2 of [the author-agent spec](ldatm-author-agent.spec.md): the list of `failure_reason` prefixes | Two prefixes are added: `api_usage_limit:` and `api_auth:` (AC-AP2.4) | F2 |
| The author-agent spec's exit codes (0, 1, 2, 3, and 5 for a pause) | One code is added: 4, an infrastructure stop (`DR-AP2`). No existing code changes its meaning | F2 |
| ADR 0026, AC-26.6: when the intake agent fails, the author starts with no list | One case is added: when the intake agent ends on a usage-limit or an auth fault, the author loop isn't started (AC-AP2.2) | F2. Carried by ADR 0028 |
| ADR 0021: "Only the runner and the options module import the SDK" | A vendor package is imported only under `src/adapters/`, with five dated exceptions (AC-AP4.1) | F4. Carried by ADR 0028 |
| ADR 0021, Compliance: "`finalize` always gets `--agent ldatm-app`" | `finalize` gets the loop's label, and the Claude loop's label is exactly `ldatm-app` (AC-AP7.9) | F7. Carried by ADR 0028 |

### 4.2 Signed text relied on, unchanged

| Signed text | How this spec relies on it |
|---|---|
| AC-AA9.2: `agent-session.json` holds no tool input | The session record doesn't change. The events file is a new file with its own rule (AC-AP5.8) |
| AC-AA10.1: typed text is stored as `[typed]` | Model rows follow the same rule |
| AC-AA11.1 to AC-AA11.4: a fixture run has no device, and can't end `authored` | The scripted loop starts from the command line only on a fixture run (AC-AP7.2) |
| ADR 0021: no shell; the gate refuses with zero model calls; no other runtime dependency | All three stand. The new checker is spawned with no shell, and no package is added |
| ADR 0022 to ADR 0025: the ask, the review, the seal, the free-text reading | Unchanged. A pause keeps its three kinds |

## 5. Acceptance criteria (EARS, failure paths first)

### AC-AP1 — The gate (F1)

- **AC-AP1.1 (IF-THEN, failure).** IF the app doesn't compile or any test of its no-key tier fails, THEN the CI job MUST fail.
- **AC-AP1.2 (Ubiquitous, CI).** The CI workflow MUST install the app's packages from its lock file and run `npm test` in `tooling/ldatm-app`, under the Node version the app's `package.json` names, beside the Python selftests.
- **AC-AP1.3 (Ubiquitous, binding).** `.sdd/binding.toml` `test_gate` MUST name a command that runs the app's no-key tier (`CQ-AP5`).
- **AC-AP1.4 (Ubiquitous, no key).** The no-key tier MUST pass with no API key in the environment and no device attached.
- **AC-AP1.5 (Ubiquitous, whose change).** The workflow file and the binding MUST be changed by the owner, or on the owner's word for that change. The task list holds the proposed text.

### AC-AP2 — A clean stop on a usage-limit or auth error (F2)

- **AC-AP2.1 (IF-THEN, stop).** IF a model call ends with an error that `DR-AP1` maps to `usage_limit` or `auth`, THEN the app MUST end the stage as `failed` with the reason `api_usage_limit` or `api_auth`, MUST make no further model call in that run, and MUST exit with code 4.
- **AC-AP2.2 (IF-THEN, intake agent).** IF the intake agent's loop ends on such an error, THEN the author loop MUST NOT start, and the stage ends as in AC-AP2.1.
- **AC-AP2.3 (Ubiquitous, classifier).** The classifier MUST be a pure function of the SDK's error code and the API's text. It MUST decide by the code first. It MUST read the text only when the code is `unknown`, and only for the one phrase of `DR-AP1`. Every other error MUST map to `other` and end as it does today.
- **AC-AP2.4 (WHEN, record).** WHEN a run ends this way, `author-meta.json` MUST hold the status `attempted_and_failed` and a `failure_reason` that starts with `api_usage_limit:` or `api_auth:` and then gives the API's own line, so the class can be worked out again later.
- **AC-AP2.5 (Ubiquitous, refusal).** A model refusal MUST end as it does today, with the reason code `model_refusal`.

### AC-AP3 — The stage tally (F3)

- **AC-AP3.1 (Ubiquitous, read only).** `stage_tally.py` MUST write nothing into a run folder and nothing into this repository. It prints to standard output.
- **AC-AP3.2 (IF-THEN, unreadable).** IF a file in a run folder can't be read or parsed, THEN the tally MUST count that run as unreadable for that file and go on.
- **AC-AP3.3 (Ubiquitous, each run).** For every run folder under the runs root it is given, the tally MUST work out: the furthest stage reached (`DR-AP6`); whether it finished, meaning it has `verdict.json`; the agent and the model, from the verdict, else `author-meta.json`, else the run card, else `unknown`; the platform, from `intake.json`, else `unknown`; whether the app or the skill path ran it; and whether it was a fixture or scripted run.
- **AC-AP3.4 (Ubiquitous, grouped).** Counts MUST be grouped by agent, model and platform, and never pooled into one rate. Runs with no agent or model MUST form their own group. Fixture and scripted runs MUST form their own group.
- **AC-AP3.5 (Ubiquitous, columns).** The author's outcomes and the replay's outcomes MUST be separate columns and never averaged. The share of stage ends classed as infrastructure MUST be its own column.
- **AC-AP3.6 (Ubiquitous, T9-d's count).** The tally MUST count the runs that have no verdict and meet the report stage's entry condition.
- **AC-AP3.7 (WHERE the contract table exists).** WHERE the table of AC-AP6 exists, the tally MUST derive each failed run's reason code from the table's map, MUST report each check's share of warns and blocks, and MUST count runs whose meta says `authored` while the exit check blocks.
- **AC-AP3.8 (Ubiquitous, selftest).** The tally MUST have a selftest over run folders it builds in a temporary directory, and `run_selftests.py` MUST run it.

### AC-AP4 — The skeleton, the composition root and the import rules (F4)

- **AC-AP4.1 (IF-THEN, vendor import).** IF a file under `src/` and outside `src/adapters/` imports a vendor package and isn't on the list of dated exceptions, THEN FF-28.1 MUST fail. The list is `runner.ts`, `options.ts`, `tools-sdk.ts`, `intake-agent.ts` and `defer-probe.ts`, each with the track A task that ends it.
- **AC-AP4.2 (IF-THEN, stale exception).** IF a file on the list no longer imports a vendor package, THEN FF-28.1 MUST fail until the file is taken off the list.
- **AC-AP4.3 (IF-THEN, unknown loop).** IF `--loop` names a loop the composition root doesn't know, THEN the app MUST refuse with exit code 2 before any process is spawned.
- **AC-AP4.4 (Ubiquitous, folders).** New code MUST go in `src/ports/`, `src/adapters/<name>/`, `src/stages/` or `src/wire/`. `src/ports/` and `src/wire/` MUST import only each other and Node's own modules. `src/stages/` MUST import no adapter and no vendor package.
- **AC-AP4.5 (Ubiquitous, composition root).** `src/cli.ts` MUST be the only file under `src/` that imports from `src/adapters/`. `--loop` picks the loop, and `claude-sdk` is the default.
- **AC-AP4.6 (Ubiquitous, nothing moves).** An existing file under `src/` or `prompts/` MUST NOT move or be renamed. The eval binding names `src/tools.ts`, `src/tools-sdk.ts`, `src/plan-schema.ts` and `prompts/*` by path.
- **AC-AP4.7 (Ubiquitous, packages).** `package.json` MUST list exactly the two runtime packages of ADR 0021, each as an exact version.
- **AC-AP4.8 (Ubiquitous, no regression).** On the Claude path, behaviour MUST change only as AC-AP2, AC-AP5 and AC-AP6 say. The app's existing tests MUST pass, apart from the ones the plan names as changed.

### AC-AP5 — The run events file (F5)

- **AC-AP5.1 (IF-THEN, never stops a run).** IF a row can't be written, THEN the writer MUST drop it, count it and return. The run's outcome, its exit code and its other files MUST be what they would be with a writable file.
- **AC-AP5.2 (IF-THEN, torn tail).** IF the file doesn't end in a newline when the writer opens it, THEN the writer MUST write a newline first and count one damaged row. `seq` continues from the last row that parses.
- **AC-AP5.3 (Ubiquitous, rows).** `run-events.jsonl` MUST be append-only. Every row MUST hold `schema` (1), `run_id`, `seq`, `at`, `type`, `stage` and `segment`. `seq` starts at 1 and rises by one for each row given out, a dropped one included. `type` MUST be one of the ten of §6.1, and a row MUST hold exactly its type's fields.
- **AC-AP5.4 (Ubiquitous, one writer).** One module, under `src/adapters/events-file/`, MUST be the only code in the app that opens the file for writing. It writes in line: no background thread and no second process.
- **AC-AP5.5 (WHEN, card).** WHEN the author stage starts and the file holds no run card, the app MUST write the card as the first row, with the fields of §6.1.
- **AC-AP5.6 (WHEN, stage rows).** WHEN a segment of the author stage starts, the app MUST write `stage_started`. WHEN it ends in any way the process can see (a finish, a pause, a fault, a cap, a cancel, a refused entry or a blocked exit), the app MUST write `stage_ended` with the outcome, the reason code, the duration, the usage, the ids of the checks that blocked or warned, and the counts of dropped and damaged rows.
- **AC-AP5.7 (Ubiquitous, no values).** A stage row MUST NOT hold a field's value, or any text from a person, a model or a screen.
- **AC-AP5.8 (Ubiquitous, model rows).** A model row holds the model's own words: its text, its thinking summary, and the input of a tool call. In a tool call's input, typed text MUST be stored as `[typed]` and a key name as `[key]`. A `tool_result` row MUST NOT hold the result's text: it holds whether the call succeeded, the size, and a reference. A `tool_refused` row holds the refusal the app wrote and the names of the input's fields, never their values. A screen or a page source is referenced by file and never copied.
- **AC-AP5.9 (Ubiquitous, size).** A text longer than the limit in `src/wire/limits.ts` MUST be cut and marked as cut.
- **AC-AP5.10 (WHERE the Claude path).** WHERE the loop is `claude-sdk`, the foundation writes the card and the stage rows and no model rows. The SDK's transcript stays the place to read that path's turns (`CQ-AP4`).
- **AC-AP5.11 (Ubiquitous, readers).** The tally MUST skip and count a line it can't parse and a row whose type it doesn't know.
- **AC-AP5.12 (Ubiquitous, nothing else changes).** The helpers' files and `agent-session.json` MUST stay as they are, and nothing is copied out of them.

### AC-AP6 — The stage contract, applied to the author stage (F6)

- **AC-AP6.1 (IF-THEN, entry refused).** IF an entry rule at level block fails, THEN the app MUST NOT start the loop: no model call and no device call. The outcome is `failed` with `entry_check_failed`, the exit code is 2, and the stage rows name the rule ids.
- **AC-AP6.2 (IF-THEN, exit blocked).** IF an exit rule at level block fails, THEN the outcome MUST be `failed` with `exit_check_failed` and the exit code 3, whatever the loop reported. The app MUST NOT change any file in the run folder because of it, apart from appending to the events file.
- **AC-AP6.3 (IF-THEN, checker unavailable).** IF the checker can't be spawned, doesn't end in time, or prints something that isn't its result, THEN the reason MUST be `check_unavailable`. On entry the loop doesn't start, and the exit code is 2. On exit the outcome is `failed`, the exit code is 4, and no file is changed.
- **AC-AP6.4 (IF-THEN, warn).** IF a rule at level warn fails, THEN the run MUST go on, and the stage row MUST name the rule id.
- **AC-AP6.5 (Ubiquitous, table).** `schemas/stage-contract.json` MUST list, for each of the five stages, its entry rules and its exit rules. Each rule has an id, a layer (`schema`, `rule` or `guard`), a level, the file and schema kind it reads, and whether it is applied yet. The table also holds the statuses, the reason codes with their classes and prefixes, and the platforms that have a device adapter.
- **AC-AP6.6 (Ubiquitous, checker).** `stage_contract.py check <stage> <entry|exit> --run-dir <dir>` MUST print one JSON object with the state it found and the ids that blocked, warned and were not checked. It exits 0 when no blocking rule failed and 2 when one did. It MUST read only, and write nothing. The app passes the seal ledger's path with `--ledger`; a rule that needs a file the caller didn't name is reported as not checked.
- **AC-AP6.7 (Ubiquitous, author entry).** The author's entry rules are those of `DR-AP4`. A resume MUST be checked in resume mode.
- **AC-AP6.8 (Ubiquitous, author exit).** The author's exit rules are those of `DR-AP4`. The checker works out the state from the files (`authored`, `paused`, `failed` or `none`) and compares it with what the loop reported.
- **AC-AP6.9 (Ubiquitous, meta schema).** `schema_check.py` MUST know a kind `author-meta`: the fields the six writers write today, and the closed list of statuses `draft`, `awaiting_review`, `authored` and `attempted_and_failed`.
- **AC-AP6.10 (Ubiquitous, typed outcome).** The author stage function MUST return a `StageOutcome`: `done`, `paused`, or `failed` with a reason code of `DR-AP3`. Every way the driver can end MUST map to exactly one code, and the exit code MUST follow `DR-AP2`.
- **AC-AP6.11 (WHEN, failure record).** WHEN the app writes a failure into `author-meta.json`, it MUST also write `failure_code`, `agent` and `model`. The code MUST be the one the table's map gives for the `failure_reason` that is stored, so that when another writer's reason is kept, the code follows that reason.
- **AC-AP6.12 (Ubiquitous, one list).** The gate MUST read the list of author files from the table. Its own copy goes.
- **AC-AP6.13 (Ubiquitous, examples).** Every applied rule MUST have a good example that passes and a bad example it refuses, in the checker's selftest, and `run_selftests.py` MUST run it.
- **AC-AP6.14 (WHERE another stage).** WHERE a rule belongs to another stage, the foundation lists it in the table as not yet applied. The checker MUST refuse to check a stage that has no applied rule, with its own exit code.

### AC-AP7 — The Author port (F7)

- **AC-AP7.1 (IF-THEN, tool outside the set).** IF a loop asks for a tool that isn't in the segment's allowed set, THEN the dispatcher MUST refuse without calling a handler, hand the loop a refusal, and write a `tool_refused` row.
- **AC-AP7.2 (IF-THEN, scripted from the command line).** IF `--loop scripted` is given without `--fixture-source`, or with `--resume`, or with a model other than `scripted`, THEN the app MUST refuse with exit code 2 and spawn nothing.
- **AC-AP7.3 (IF-THEN, another adapter's token).** IF a resume names a token that another adapter wrote, THEN the driver MUST refuse with exit code 2 and call no loop.
- **AC-AP7.4 (IF-THEN, fault).** IF a model call fails, THEN the adapter MUST return a fault with a class and MUST NOT throw. It MUST NOT retry a `usage_limit`, an `auth` or a `refusal` fault.
- **AC-AP7.5 (Ubiquitous, interfaces).** `src/ports/` MUST hold the interfaces of §7, marked as a draft.
- **AC-AP7.6 (Ubiquitous, caps and usage).** A segment MUST be given what is left of each cap. An adapter MUST stop at a cap and MUST report its usage with every outcome.
- **AC-AP7.7 (Ubiquitous, no files).** An adapter MUST write no file. Its model rows go through the sink.
- **AC-AP7.8 (Ubiquitous, scripted adapter).** The scripted adapter MUST play a script of these steps: say, think, call a tool, pause (each of the three kinds), finish, fail with each fault class, and stall. Its label is `ldatm-app/scripted` and its model is `scripted`.
- **AC-AP7.9 (Ubiquitous, label).** The loop's label MUST be the agent the run records, on the run card and through `finalize`. The Claude loop's label MUST be exactly `ldatm-app`.
- **AC-AP7.10 (Ubiquitous, conformance).** The conformance suite MUST be one function that takes an adapter's factory and checks AC-AP7.1 and AC-AP7.4 to AC-AP7.7, a pause and a resume, a read start that reaches no device tool, and a cancel that can be called twice. It MUST pass for the scripted adapter and MUST fail for each of three broken adapters.
- **AC-AP7.11 (Ubiquitous, driver).** A driver over the port MUST admit a segment, call the loop, and record a pause through the pause helper the runner uses today, with no new pause file and no change to that helper.
- **AC-AP7.12 (Ubiquitous, end to end).** One scripted run MUST go through the stage function, the port, the dispatcher, the events writer and the real checker, with no key and no device: a first segment that ends in a pause, a second that resumes and finishes, and a typed outcome of `done`. The run folder MUST then hold no file the contract table doesn't list.

### AC-AP8 — Designed here, built later

- **AC-AP8.1 (Ubiquitous, written).** §8 holds the interfaces for the Claude SDK code's move, the stage runner's wrapper with its next-stage rule and what a checkpoint may hold, and what the console reads.
- **AC-AP8.2 (Ubiquitous, not built).** The foundation MUST NOT add a LangGraph package or import, a runner, a checkpointer, a console, a server, a page, or a second provider's client. Under `src/adapters/claude-sdk/` it adds one file only: the shim of the plan's §2.
- **AC-AP8.3 (Ubiquitous, one shape).** The author stage function MUST have the `StageFn` shape of §8.2, so the runner can call it as it is.

### AC-AP9 — The checks themselves

- **AC-AP9.1 (Ubiquitous, named).** Every fitness function's test title MUST name its id and its ADR.
- **AC-AP9.2 (Ubiquitous, seen failing).** Every fitness function MUST be committed with a bad example that makes it fail.
- **AC-AP9.3 (Ubiquitous, one place for numbers).** Every number a check uses MUST be in `src/wire/limits.ts` or in the contract table.
- **AC-AP9.4 (Ubiquitous, no silent skip).** A test MUST NOT be skipped, and a check MUST NOT be set from block to warn, without a dated note in its ADR.

## 6. Contracts

### 6.1 The rows of `run-events.jsonl`

Every row has `schema`, `run_id`, `seq`, `at`, `type`, `stage` and `segment`. A model row also has `part` and `turn`.

| Type | Its own fields |
|---|---|
| `run_card` | `agent`, `loop`, `model_requested`, `platform`, `fixture`, `skill_tree` (`head`, `dirty`, copied from `intake.json`), `packages` (name to version, and Node's), `tools_allowed`, `caps` (`turns`, `usd`, `minutes`), `intake` (`approved_sha256`, `run_profile`, `policies`) |
| `stage_started` | `mode` (`start` or `resume`), `entry` (`blocked`, `warned`: lists of rule ids) |
| `stage_ended` | `outcome`, `reason`, `class` (when failed), `ms`, `usage` (`turns`, `usd`, `tool_calls`), `exit` (`blocked`, `warned`), `dropped_rows`, `damaged_rows` |
| `paused` | `kind` (`ask`, `review` or `unavailable`), `open_id`, `step_index` (when there is one) |
| `resumed` | `kind`, `open_id`, `agent`, `loop`, `model_requested` |
| `model_turn` | `text`, `cut`, `stop_reason` |
| `thinking` | `text`, `cut` |
| `tool_call` | `call_id`, `name`, `input` (redacted as AC-AP5.8 says) |
| `tool_result` | `call_id`, `name`, `ok`, `bytes`, `ref` (`file`, `line`) when the helper left a record |
| `tool_refused` | `call_id`, `name`, `reason`, `fields` |

### 6.2 `DR-AP1` — How an API error is classed

| The SDK's error code | Class | Reason code |
|---|---|---|
| `authentication_failed`, `oauth_org_not_allowed`, `account_on_hold`, `cloud_credential_error` | `auth` | `api_auth` |
| `billing_error`, `rate_limit` | `usage_limit` | `api_usage_limit` |
| `unknown`, and the API's text contains "reached your specified API usage limits" | `usage_limit` | `api_usage_limit` |
| A stop reason of `refusal` | `refusal` | `model_refusal` |
| Anything else: `invalid_request`, `model_not_found`, `server_error`, `max_output_tokens`, `overloaded`, or `unknown` with any other text | `other` | `runner_error`, as today |

The codes are the SDK's documented list (mirror `typescript.md`, `SDKAssistantMessageError`, retrieved 2026-12-09). The phrase in the third row is the one text seen, on 2026-12-15, when the code was `unknown`; the mirror doesn't document it. `CQ-AP3` asks the owner to confirm the table.

### 6.3 `DR-AP2` — Exit codes

| Code | Meaning | Since |
|---|---|---|
| 0 | The stage is done: authored | Today |
| 1 | The runner failed: `runner_error`, a model refusal included | Today |
| 2 | Refused before the loop started: the gate, a usage error, an entry check, or an entry check that couldn't run | Today, with the entry check added |
| 3 | A finished failure: a cap, a stop the helpers named, no finalize, or a blocked exit check | Today, with the blocked exit added |
| 4 | An infrastructure stop: `api_usage_limit`, `api_auth`, or an exit check that couldn't run. A batch must not start another run | New |
| 5 | Paused | Today |

### 6.4 `DR-AP3` — Reason codes

The list is closed. A stored `failure_reason` whose prefix isn't in the map derives `unmapped`.

| Outcome | Code | Class | Where it comes from today |
|---|---|---|---|
| done | `authored` | – | The run ended authored |
| paused | `ask_open` | – | A deferred ask |
| paused | `awaiting_review` | – | The end review |
| paused | `ask_unavailable` | – | The deferred tool is missing in the resumed session |
| failed | `api_usage_limit`, `api_auth` | infra | New (AC-AP2) |
| failed | `device_lost` | infra | `no_progress: device_lost` |
| failed | `start_record_unavailable` | infra | The prefix of that name |
| failed | `check_unavailable` | infra | New (AC-AP6.3) |
| failed | `max_turns`, `stop_loss_usd`, `stop_loss_minutes` | cap | The three caps |
| failed | `ended_without_finalize` | agent | The loop ended with no finalize |
| failed | `no_progress` | agent | Any other `no_progress:` |
| failed | `model_refusal` | agent | A refusal |
| failed | `resolve_studio` | agent | The prefix of that name |
| failed | `ask_stopped`, `review_rejected`, `review_returned` | person | The prefixes of those names |
| failed | `prose_changed`, `login_profile_miss` | data | The prefixes of those names |
| failed | `gate_refused`, `entry_check_failed`, `exit_check_failed` | contract | The gate today; the two checks are new |
| failed | `runner_error` | runner | The runner threw, or the API failed in a way `DR-AP1` doesn't class |
| failed | `unmapped` | unknown | A stored reason with an unknown prefix |

### 6.5 `DR-AP4` — The author stage's rules

| Id | Side | Layer | Level at filing | What holds |
|---|---|---|---|---|
| `author.entry.intake_valid` | entry | schema | block | `intake.json` passes the `intake` kind |
| `author.entry.platform_supported` | entry | guard | block | The intake's platform is one the table lists as having a device adapter. Today that is `ios` |
| `author.entry.pause_state_valid` | entry, resume | rule | block | The pause state names one open ask or review |
| `author.entry.intake_approved` | entry | guard | warn | The intake's hash is the approved one (`CQ-AP6`) |
| `author.entry.fresh` | entry, start | rule | warn | The folder holds no author output (`CQ-AP6`) |
| `author.exit.meta_present` | exit | schema | block | `author-meta.json` exists and is an object |
| `author.exit.status_known` | exit | schema | block | Its status is on the list |
| `author.exit.outcome_matches` | exit | rule | block | The state the files show is the one the loop reported |
| `author.exit.authored_has_script` | exit | rule | block | An authored run names its script, and the script exists |
| `author.exit.authored_sealed` | exit | guard | block | An authored run's seal verifies, by the helpers' own `verify_seal`, against the ledger the caller names |
| `author.exit.paused_has_open` | exit | rule | block | A paused run has exactly one open ask or review |
| `author.exit.meta_shape` | exit | schema | warn | The file passes the `author-meta` kind: no unknown key, each field its type |
| `author.exit.agent_model_present` | exit | rule | warn | `agent` and `model` are there (`CQ-AP8`) |
| `author.exit.reason_mapped` | exit | rule | warn | A failed run's reason derives a code other than `unmapped` |

The allowlist and the path checks stay in the app's gate. They read the app's own allowlist file, and the contract doesn't repeat them.

### 6.6 `DR-AP5` — What a tool-call row keeps

`act`'s `text` becomes `[typed]`. `act`'s `text_env` becomes `[key]`. Every other field of a tool's input is kept as the model wrote it. Nothing of a tool's result is kept.

### 6.7 `DR-AP6` — The furthest stage a run reached

Read from which files exist, latest first: `verdict.json` means report; `replay-log.jsonl` means replay; any file the table lists for the author means author; `navigation-trace.json` means resolve; `intake.json` means intake; otherwise none. Until F6 lands, the tally uses the gate's own list of author files.

## 7. The port

A draft, by the owner's answer of 2026-12-19: these shapes may change without a new ADR until the Claude SDK adapter passes the conformance suite in track A.

```ts
interface AuthorLoop {
  readonly label: string;                       // the agent the run records
  capabilities(): { pause: boolean; read: boolean; thinking: boolean; spend: "reported" | "estimated" | "none" };
  run(segment: SegmentInput): Promise<SegmentOutcome>;
  cancel(runId: string): Promise<void>;         // safe to call twice
}

type SegmentStart =
  | { kind: "first"; message: string }
  | { kind: "resume"; token: ResumeToken; answer: string }
  | { kind: "read"; token: ResumeToken; prompt: string };   // no device tool is in the allowed set

interface SegmentInput {
  runId: string; runDir: string; modelId: string; systemPrompt: string;
  start: SegmentStart;
  caps: { turns: number; usd: number; ms: number };          // what is left
  tools: ToolDispatcher;
  trace: TraceSink;
  signal: AbortSignal;
}

type SegmentOutcome = { usage: { turns: number; usd: number; ms: number } } & (
  | { kind: "finalized" }
  | { kind: "paused"; pause: "ask" | "review" | "unavailable"; token: ResumeToken }
  | { kind: "stopped"; reason: "max_turns" | "stop_loss_usd" | "stop_loss_minutes" | "ended_without_finalize" | "cancelled" }
  | { kind: "fault"; class: "usage_limit" | "auth" | "refusal" | "retries_exhausted" | "other"; reason: string });

type ResumeToken = {
  adapter: string;                                           // the label of the loop that paused
  open: { kind: "ask" | "review"; id: string; stepIndex?: number };   // the driver reads these
  opaque: string;                                            // only the adapter reads this
};

interface ToolDispatcher {
  readonly allowed: readonly string[];
  call(name: string, input: unknown, callId: string): Promise<ToolResult>;   // refuses a name outside `allowed`
}

interface TraceSink {
  modelTurn(row: { part: Part; turn: number; text: string; stopReason?: string }): void;
  thinking(row: { part: Part; turn: number; text: string }): void;
}
```

**Three notes.**

- A read start ends `paused` again, `stopped` or `fault`. It never finalizes. This is read from `runner.ts:597-660` and is confirmed when the Claude adapter is written, which is what "draft" covers.
- The dispatcher wraps today's `callTool`, which already refuses an unknown name. A traced dispatcher writes the three tool rows, so every adapter's tool rows are the same.
- The driver, not the adapter, owns the gate, the entry check, the caps and the pause file.

## 8. Designed here, built later

Nothing in this section is built by the foundation. Each part says which thread builds it.

### 8.1 The Claude SDK code's move (track A)

- `src/adapters/claude-sdk/` gets a loop that implements `AuthorLoop` over `query()`, and takes in `options.ts`, `tools-sdk.ts`, `intake-agent.ts` and `defer-probe.ts`. The five dated exceptions end.
- The driver logic of `runner.ts` merges into the driver over the port, so one driver is left.
- The token's `opaque` holds the SDK's session id and the deferred call. The pause helper has to store a token it doesn't read. The owner chose not to change that helper now.
- The adapter turns the SDK's messages into model rows through the sink, and the run viewer gets a second reader.
- **`tools-sdk.ts` is named by path in the eval binding.** The change that moves it says so, and the owner updates the binding in the same change (T9-b). `tools.ts` and `plan-schema.ts` don't move.
- The conformance suite runs against the Claude adapter with a faked `query()`. When it passes, the port stops being a draft.

### 8.2 The stage runner's seams (track B, behind ADR 0021's hold)

```ts
type StageName = "intake" | "resolve" | "author" | "replay" | "report";

type StageOutcome =
  | { stage: StageName; outcome: "done" }
  | { stage: StageName; outcome: "paused"; pause: { kind: "ask" | "review" | "unavailable"; id: string } }
  | { stage: StageName; outcome: "failed"; reason: ReasonCode; class: ReasonClass; checks: string[] };

type StageFn = (run: { runId: string; runDir: string }, signal: AbortSignal) => Promise<StageOutcome>;

// Track B writes these two. The foundation has their shape inside the author stage function only.
declare function withContract(stage: StageName, fn: StageFn): StageFn;        // entry check, fn, exit check, stage rows
declare function nextStage(runDir: string): StageName | "done" | "blocked";  // pure: the run folder's files and the table

// All a checkpoint may hold. No message, no text, no tool input.
type CheckpointPointers = { run_id: string; stage: StageName; segment: number; pause?: { kind: string; id: string } };
```

- `StageOutcome` and `StageFn` are built in the foundation, because F6 needs them. The rest is the runner's.
- The owner decided that the checkpointer is files in the run folder behind LangGraph's `BaseCheckpointSaver`. The foundation writes no interface in that shape: nothing here can vouch for it (risk R4), and the H8 probe comes first. What the foundation fixes is the rule: a checkpoint holds pointers and never content, a write is whole or absent, and when a checkpoint and the stage files disagree the stage files win.
- The runner's spec repeats that nothing moves, renames or deletes a run folder (T9-c).

### 8.3 What the console reads (track C, behind its own gate)

- The rows of `run-events.jsonl`, schema 1, as §6.1 has them. A reader skips what it doesn't know.
- `author-meta.json`, by the `author-meta` kind.
- Screens and page sources by the file names the rows reference. Nothing is copied for the console.
- It writes nothing into a run folder. Commands from a page wait for the runner.

### 8.4 The skill path's run card, and the card's way to the evals

- On the skill path the intake helper writes the run card, with the agent and the model passed in.
- The report stage copies the card's agent, model and platform into `verdict.json`, and falls back to `author-meta.json`.
- Both are built when the helpers next change, as one change, because each helper change is a new version for the evals.

## 9. Permission policy

The scripted loop is a new loop, so it has a policy table: [the permission policy](../plans/ldatm-author-port.permission-policy.md). **It is NOT approved.** The Claude path's approved policy of 2026-12-08 is unchanged.

## 10. Risks carried

[The risk report](../../architecture/risk/mobile-test-automation/ldatm-author-port-risk-report.md) has the register. Three risks stay high:

- **The evals' version id doesn't cover the app's behaviour code** (R1, at 6). The owner routed it to the eval thread. The run card's commit is the pin meanwhile.
- **Two drivers run the author stage until track A** (R3, at 6). The owner left the shared test out.
- **LangGraph's checkpointer** (R4, at 9 by the rule). The H8 probe is what moves it.

## 11. Every decision handed over

Each row ends as **Written** (in this spec or a named ADR), **Merged** (into a named ADR) or **Deferred** (with what would unlock it).

### 11.1 The handoff's "Decided" table

| Decision | Ends as |
|---|---|
| LangGraph is the stage runner | **Deferred** to the runner's ADR, which amends ADR 0021's "No other runtime dependency". Unlocked by the owner's review of the arm-C pilot (O-3a) and the H8 probe |
| The runner is written in TypeScript, in the Author app | **Deferred** with it. §8.2 writes the shapes it will use |
| The checkpointer is files in the run folder, behind `BaseCheckpointSaver` | **Deferred** with it. §8.2 fixes what a checkpoint may hold |
| No LangSmith or Langfuse; traces stay local; a library's own tracing is off | **Written**: ADR 0027, rule 16. Its check waits for a library that has tracing |
| Tracing is one event file per run, with a run card and stage rows | **Written**: ADR 0027; AC-AP5 |
| The current scope: the usage-limit stop, the port with the Claude adapter behind it, a fixture-mode probe | The stop is **Written** (AC-AP2). The port is **Written** (ADR 0028; AC-AP7). The Claude adapter's move and the probe are **Deferred** to track A by the owner's O-1a and O-2a; the probe also waits for the owner to name a provider |
| Every stage gets a check in and a check out, tied to fitness functions | **Written**: ADR 0029; AC-AP6.1 to AC-AP6.14. Applied to the author stage now. The other four stages are **Deferred** to the runner |
| Anything pulled in sits behind a port, as one adapter | **Merged** into ADR 0028, rules 4 and 6 |
| The frontend console has its own brainstorm | **Deferred** to its own gate. §8.3 writes what it reads |

### 11.2 The brainstorm's §10.19: the nine parts and the six fitness functions

| Part | The brainstorm's verdict | Ends as |
|---|---|---|
| 1. Entry checks on all five stages | Take | **Written**: ADR 0029 rule 5. Rows for five stages; applied to the author. The rest **Deferred** to the runner |
| 2. Exit checks where a schema exists | Take | **Written** as rows in the table; applying them is **Deferred** to the runner |
| 3. "The stage ended and left its file" | Take | **Written**: `author.exit.meta_present` and `author.exit.outcome_matches` |
| 4. A schema and rules for `author-meta.json` | Take | **Written**: AC-AP6.9, AC-AP6.11 |
| 5. A schema for every step row | Not now | **Deferred** until the step file's shape stops changing |
| 6. A schema for replay rows | Not now | **Deferred**. The report already lists the gaps |
| 7. The guards that exist, by calling them | Take | **Written**: the intake kind, the approved hash and the seal are called. The allowlist stays in the gate |
| 8. "No file outside the contract", at run time | Not at run time; one fixture test | **Written** as the last sentence of AC-AP7.12 |
| 9. A validator library in TypeScript | No | **Deferred**, with no date. ADR 0029 option C records why |
| A. Every stage enters through the wrapper | – | **Deferred** to the runner. FF-29.2 holds the half that reads the table |
| B. A good and a bad example for every rule | – | **Written**: FF-29.1 |
| C. A refused entry makes no model or device call | – | **Written**: FF-29.3 |
| D. What one stage leaves is what the next requires | – | **Written**: FF-29.2 |
| E. Stop at every boundary and resume | – | **Deferred** to the runner |
| F. The share of stage runs refused, by group | – | **Written**: FF-29.M1 |

### 11.3 The brainstorm's §10.20: the practices

| # | Practice | Ends as |
|---|---|---|
| 1 | An ADR only when every option has a real trade-off | **Written**: three ADRs. F1, F2 and F3 have none |
| 2 | A weighted trade-off matrix in each ADR, with the options that lost | **Written** in each |
| 3 | Both reasons, technical and business | **Written** in each Decision |
| 4 | Read the newest Accepted ADRs first | Done: ADR 0021 to ADR 0026. Three amendments are in ADR 0028 |
| 5 | Mark a supersession on both ADRs | **Written** in ADR 0028's Status. The notes on ADR 0021 and ADR 0026 are a task at acceptance |
| 6 | Account for every decision handed over | This section |
| 7 | Every check names its ADR | **Written**: AC-AP9.1 and the governance table in the plan |
| 8 | Checks come from the worksheet's measures | **Written**: FF-28.7 (no repair after an infrastructure failure), the grouped tally. The runner's loop bound is **Deferred** to the runner |
| 9 | Say how each measure can be gamed | **Written**: AC-AP3.4 and AC-AP3.5 |
| 10 | Four families of fitness function | **Written**: tests, two monitors, and one chaos fixture (FF-27.4). The other two chaos fixtures are **Deferred** to the runner |
| 11 | A threshold and a place in CI for each check | **Written**: AC-AP9.3 and F1 |
| 12 | Consent before a check blocks | **Written** as an owner gate in the task list |
| 13 | A check must be able to fail | **Written**: AC-AP9.2 |
| 14 | A dated exception for anything switched off or set to warn | **Written**: ADR 0027 (model rows on the Claude path), ADR 0028 rule 14, AC-AP9.4 |
| 15 | A failure seen in use becomes a rule with a bad fixture | **Written**: ADR 0029 rule 16, and a standing step in the task list |
| 16 | Components are folders | **Written**: AC-AP4.4 |
| 17 | Risk-storm, and mitigate where the score is high | Done for this design. The runner's reliability pass is **Deferred** to its thread |
| 18 | Each mitigation is priced and the owner decides | Done: the risk report's §6 |
| 19 | An unmitigated high risk comes first | **Written**: F2 is the second wave, after the gate |
| 20 | Sign-off item by item | **Written**: the owner gates are by id |
| 21 to 25 | Approval thresholds, TSArch, team checklists, production governance, a signed record | **Deferred** (§12) |
| – | Complete pins on every verdict | **Written**: the run card, and `author.exit.agent_model_present` at warn |
| – | Tool versions pinned | **Written**: FF-28.6 |
| – | The infrastructure share as its own trend; the author's stability apart from the replay's | **Written**: AC-AP3.5 |
| – | One golden file for the event rows | **Written**: FF-27.6 |
| – | New checks go into new small files, not the big helpers | **Written**: the plan's file list |
| – | One constants file | **Written**: AC-AP9.3 |

### 11.4 The brainstorm's §10.18: the fifteen checks of the runner

Rows 1 (its second half), 11, 12 and 14 apply now and are **Written** as FF-28.1, FF-27.1 to FF-27.3, FF-27.4 and FF-28.6. Row 13 is **Deferred** to track A. The other ten are the runner's, and are **Deferred** to its ADR.

## 12. Deferred, with what brings each back

| Item | Comes back when |
|---|---|
| The Claude SDK code behind the port; model rows on the Claude path; one driver | Track A, which the owner picked as the next track (O-2a) |
| A non-Claude loop (T2-f), and a new provider receiving run files | Track A's probe. The owner names the provider and accepts its data terms |
| The stage runner, the checkpointer, checks on all five stages, the chaos fixtures at each boundary | Track B: the owner's review of the arm-C pilot, and the H8 probe |
| The console | Track C: the frontend brainstorm's gate |
| The run card on the skill path, and the copy into `verdict.json` | The next change to the helpers |
| One shared test over both drivers | The owner declined it on 2026-12-19. Track A ends the second driver |
| The pause helper storing an adapter's token | Track A. The owner chose not to change the helper now |
| A change to the eval binding's `version_files` | The eval thread. The owner decides it, key by key |
| A schema version and an order number on the helpers' rows (T7-c) | Open: the owner hasn't picked it |
| The lint over the id chain (T8-e) | Open: the owner hasn't picked it |
| Intake-to-author policy (T4) | Open: the owner hasn't picked it |
| The report stage run on the app's ended runs (T9-d) | The owner, once the tally gives the count and a probe on a copy has run |
| Schemas for step rows and replay rows | The step file's shape stops changing |
| A validator library in TypeScript; TSArch | The hand-written rules outgrow `node --test` |
| A size limit on the existing helpers; complexity metrics | Not planned. The sizes are numbers to watch in the governance table |
| A written approval-thresholds file; team checklists | More than one approver, or a release process |
| A hash chain and a signed run card; checks against a live system | Production hardening, at gate 1 |
| A hosted trace platform; the console from another device | Parked by the owner |

## 13. Traceability

| Item | Criteria | ADR | Fitness functions |
|---|---|---|---|
| F1 | AC-AP1 | – | It is what makes every other check governed |
| F2 | AC-AP2 | ADR 0028 (rule 8) | FF-28.7 |
| F3 | AC-AP3 | – | FF-27.M1, FF-29.M1 |
| F4 | AC-AP4 | ADR 0028 | FF-28.1, FF-28.2, FF-28.3, FF-28.6 |
| F5 | AC-AP5 | ADR 0027 | FF-27.1 to FF-27.7 |
| F6 | AC-AP6 | ADR 0029 | FF-29.1 to FF-29.8 |
| F7 | AC-AP7 | ADR 0028 | FF-28.4, FF-28.5, FF-28.8, FF-28.9 |
| The seams | AC-AP8 | ADR 0027, ADR 0028, ADR 0029 | None yet: nothing is built |
| The checks | AC-AP9 | All three | The governance table in the plan |

## 14. Clarify

### 14.1 Answered by the owner, 2026-12-19

The brainstorm's §11.3 is the record of the first four rounds. The fifth round was the risk pass.

| Question | The owner's answer |
|---|---|
| The order | O-1a, O-2a, O-3a |
| The tracks | T0-a, T1-a, T2-f, T5-b, T7-a, T8-a, T8-b, T8-d as §10.19 scopes it, T8-f, T9-a, T9-b, T9-c |
| Where the contract table lives | With the schemas, in the Python helpers' folder |
| The model's own words | They go into the events file. Screens stay as references |
| How the card reaches the evals | The report copies its fields into `verdict.json` |
| Who writes the card on the skill path | The intake helper; designed now, built later |
| Who owns the reason lists | The pipeline, as tags |
| The account's usage limit | Not yet raised or confirmed. The owner does it before any live run |
| The runner's spec | Its own, later |
| The port's shape | Widen it, and mark it a draft |
| A blocked exit | Derive it, and change no file |
| The evals' version id | The card pins it, and the eval thread decides |
| The small mitigations | Accepted: classify by the SDK's error code; redact and label apart; the resume mode, the derived code, the readers and the exceptions. Not accepted: one shared test over both loops |

### 14.2 Open: the owner hasn't picked

T4, T7-c and T8-e have no pick. T9-d waits for the tally's count. The probe's provider is named at run time. The eval binding's `version_files` is the eval thread's. The foundation builds on none of them.

### 14.3 Drafting decisions, for the owner to confirm at SPEC-OK

Each has a recommended answer, and the spec is written to it. **Accepted as drafted on 2026-12-19.** The nine were named to the owner beside the acceptance question, with `CQ-AP5` pointed out as going a step past T8-b's words, and the owner answered "Accept all". The owner didn't answer them one by one, so any one can still be changed by its id, through a replan.

| Id | Question | Recommended, and why |
|---|---|---|
| `CQ-AP1` | Is a new exit code, 4, right for an infrastructure stop? | Yes. A batch needs one code that means "don't start another run", and no existing code changes |
| `CQ-AP2` | After the intake agent ends on a usage-limit or auth error, should the author not start? This amends AC-26.6 | Yes. The author would hit the same limit on its first call |
| `CQ-AP3` | Is `DR-AP1`'s table right: `rate_limit` and `billing_error` as a usage limit, four account codes as auth, and `server_error` left as today? | Yes. It keeps to documented codes, and widens nothing beyond usage and auth |
| `CQ-AP4` | Do model rows and tool rows on the Claude path wait for track A? | Yes. Writing them now means translating SDK messages in `runner.ts`, which track A moves anyway |
| `CQ-AP5` | Is `test_gate` the app's tier alone, as T8-b says, or the app's tier chained after the Python selftests? | Chained. Half of ADR 0029's checks are Python selftests, and one gate should cover every check. This goes a step past T8-b's words, so it needs the owner's yes |
| `CQ-AP6` | Do `author.entry.intake_approved` and `author.entry.fresh` start at warn? | Yes. Nobody has checked whether provisioning rewrites `intake.json` after approval, or whether a second start on a used folder is relied on. The tally will show |
| `CQ-AP7` | Is the scripted loop selectable from the command line, on a fixture run only, or only in tests? | From the command line. The selector then has two real values, and a recorded screen gives an events file with no key. The cost is two flags, and it can't end `authored` there |
| `CQ-AP8` | Does a missing `agent` or `model` in `author-meta.json` warn first? The brainstorm's §10.20 says "refuses" | Warn first. It is a new check on shape, and every skill-path failure would trip it today |
| `CQ-AP9` | Does a model refusal keep exit code 1? | Yes. Nothing about it changes except that it gains a reason code |

## 15. Non-goals

- No change to what the author agent may do, to its prompts, or to any rule of ADR 0022 to ADR 0026.
- No new package, no second model, no runner, no console.
- No change to the eval binding, and no new file the evals must read.
- No Android tooling. The contract names the platform as data, so the rule doesn't change when Android arrives.
- No run, device or model is needed to build or check any of it.
