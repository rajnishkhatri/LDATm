---
type: plan
title: 'Plan: the Author app foundation, in seven waves that follow F1 to F7'
description: >-
  Architecture and file-level plan for the draft spec ldatm-author-port. Seven
  waves follow the owner's order: the gate, the clean stop, the tally, the
  skeleton, the run events file, the stage contract and the port. It lists
  each new and changed file, the data shapes the spec leaves to the plan, the
  governance table that maps every fitness function to its ADR, and what
  stays manual. Nothing moves that the eval binding names. PLAN-OK
  2026-12-19.
tags: [sdd, plan, mobile-test-automation, ldatm, author, agent-sdk, ports-and-adapters, trace, stage-contracts]
---

# Plan: the Author app foundation

**Status:** **PLAN-OK — 2026-12-19, by the owner.** Asked "Do you accept the foundation's spec, plan, tasks and ADRs 0027, 0028 and 0029?", the owner answered "Accept all". Agent-drafted the same day from [the spec](../specs/ldatm-author-port.spec.md), which is SPEC-OK by the same answer. [The task list](ldatm-author-port.tasks.md) follows it.

**Sizes are estimates.** No line count here was measured.

## 1. Design choices (least machinery that satisfies the criteria)

| Choice | What it buys | The simpler or other thing, and why not |
|---|---|---|
| The stage function is handed its run function by the composition root. For the Claude path that is a 30-line shim over `runAuthor` | The stage folder imports no vendor code, so the import rules hold for it from the first day. Stage rows, the exit check and the outcome are one piece of code for both loops | Have the stage function import `runner.ts`. Simpler by one file, but the stage would depend on the SDK and FF-28.3 would start with an exception |
| `runner.ts` stays the Claude path's driver, with four small edits | The paid path isn't rewritten before the pilot | Move it behind the port now. That is option C of ADR 0028, which the owner's O-1a ruled out |
| A new driver over the port, about 100 lines, used by the scripted loop | The port is exercised end to end with no key | Drive the scripted loop through `runner.ts` by faking `query()`. That is what the tests do today, and it would prove nothing about the port |
| The driver records a pause through the existing pause helper, and stores the token in fields that helper already writes | No new pause file and no change to a 14,000-line helper, which the owner chose not to touch | A new `resume-token.json` beside `pause-state.json`. Two files for one fact, and the exit rule would have to read both |
| The contract table is data, and each rule names a function in the checker | A rule's level and file can change without code. The table is one place for the app, the tally and a later runner | Rules as code only. Then the tally and the gate couldn't read the list of files |
| The reason codes are typed in the app and also held in the table, with one test that keeps them equal | Type safety in the app, and one list for Python | Read the JSON at run time. One list, but the compiler no longer knows the codes |
| The checker builds its own good examples, and offers them as a command | The app's end-to-end test lays down a sealed, authored folder without re-writing the seal in TypeScript | Write the seal in the test. A second copy of the seal's format |
| Import rules read the source with the compiler the app already has | No new package; it sees `import type`, re-exports and dynamic imports | A regular expression over import lines misses those. TSArch is a new package, which §10.20 of the brainstorm marks "not now" |
| Tests stay flat in `test/`, with shared pieces in `test/support/` | The test script's glob is one level deep, so nothing about the script changes | Nested test folders. They wouldn't run without changing the script |
| The tally is one new file | It never grows the two big helpers | A flag on the report builder. It would mix a read-only count into a stage |

**New abstractions, and what each buys.** Four folders and four interfaces are new. ADR 0028 states what the port buys and the simpler thing rejected (a second loop beside the first). The contract table is ADR 0029's. Nothing else is new: the writer, the driver and the checker are plain modules.

## 2. Components and files

Paths are relative to the repository root. **New** files don't exist today. **Changed** files exist, and the line says what changes.

### 2.1 The app: `tooling/ldatm-app/`

| File | New or changed | What it holds |
|---|---|---|
| `src/wire/events.ts` | New | The row types of spec §6.1, the ten type names, and a pure `validateRow` |
| `src/wire/reasons.ts` | New | `ReasonCode`, `ReasonClass`, the map from each of the runner's endings to a code, the map from a stored reason's prefix to a code, and `exitCodeFor` (spec `DR-AP2`, `DR-AP3`) |
| `src/wire/limits.ts` | New | Every number and list a check uses: the text limit of a row, the checker's time limit, the vendor packages (today one, the Agent SDK; `zod` isn't one), the five import exceptions with the track A step that ends each |
| `src/ports/author-loop.ts`, `tool-dispatcher.ts`, `trace-sink.ts`, `stage.ts` | New | The interfaces of spec §7 and §8.2. Types only |
| `src/adapters/events-file/writer.ts` | New | The one writer (AC-AP5.1 to AC-AP5.4). It implements `TraceSink` and the stage-row calls |
| `src/adapters/scripted/loop.ts` | New | The scripted adapter (AC-AP7.8) |
| `src/adapters/claude-sdk/legacy-run.ts` | New | The shim: calls the runner and hands the stage what it ended as. The only file the foundation adds under `claude-sdk/` |
| `src/stages/author.ts` | New | The author stage function: entry check, run, exit check, stage rows, a `StageOutcome`. It has the `StageFn` shape |
| `src/stages/contract.ts` | New | Spawns the checker with no shell, reads its JSON, and turns a checker that can't run into `check_unavailable` |
| `src/stages/drive.ts` | New | The driver over the port (AC-AP7.11) |
| `src/stages/dispatcher.ts` | New | `ToolDispatcher` over today's `callTool`, and the traced wrapper that writes the three tool rows |
| `src/cli.ts` | Changed | Becomes the composition root: reads `--loop` and `--script`, builds the writer, the loop and the stage function, and exits with `exitCodeFor` |
| `src/runner.ts` | Changed, four edits | (1) `parseAuthorArgs` accepts `--loop` and `--script`. (2) A second entry returns the ending beside the exit code; `runAuthor` keeps its signature. (3) The ending uses the classifier (AC-AP2.1). (4) An intake-agent fault of class `usage_limit` or `auth` ends the run before the author loop (AC-AP2.2) |
| `src/api-error.ts` | Changed | Gains the pure `classifyApiError` of `DR-AP1` |
| `src/intake-agent.ts` | Changed | Its outcome carries the fault class |
| `src/meta.ts` | Changed | `writeFailure` also writes `failure_code`, `agent` and `model` (AC-AP6.11) |
| `src/tools.ts` | Changed, one line | `finalize` gets the label from the tool context; the default stays `ldatm-app` (AC-AP7.9). **The eval binding names this file**, so the change is part of the foundation's one eval version |
| `src/gate.ts` | Changed | Reads the list of author files and the supported platforms from the contract table (AC-AP6.12) |
| `README.md` | Changed | The exit-code table (it lacks code 5 today, and gains code 4), and `--loop` |
| `test/*.test.ts` | New, flat | One file per fitness function or group, named in the task list |
| `test/support/` | New | `conformance.ts` (the suite), `broken-adapters.ts`, `fake-helpers.ts` |
| `test/fixtures/` | New | `scripted-story.json` and `events-golden.jsonl`. Both are written by hand. Neither comes from a run |

**Files that don't move (AC-AP4.6, T9-b).** `src/tools.ts`, `src/tools-sdk.ts`, `src/plan-schema.ts` and `prompts/*` are named by path in the eval binding. The foundation edits one line of `tools.ts` and moves none of them.

### 2.2 The helpers: `tooling/ldatm-skills-bundle/_ldatm/`

| File | New or changed | What it holds |
|---|---|---|
| `schemas/stage-contract.json` | New | The contract table (§3.1) |
| `schemas/author-meta.schema.json` | New | The `author-meta` kind. It uses only the keywords the house validator supports |
| `stage_contract.py` | New | The checker: `check`, `example` and `selftest` (§3.2) |
| `stage_tally.py` | New | The tally (AC-AP3), with `selftest` |
| `schema_check.py` | Changed | Knows the kind `author-meta`, with its bad examples in the selftest |
| `run_selftests.py` | Changed | `HELPERS` gains `stage_contract.py` and `stage_tally.py` |

**Every file in this table starts a new version for the evals,** for every path. The waves put them in as few commits as the order allows, and the owner cuts one version for the foundation (task `AP06`).

**Not changed:** `author_observe_act.py`, `author_stamp.py`, `author_views.py`, `author_carry.py`, `intake_form.py`, `report_build.py`, `replay_runtime.py` and every skill's text.

### 2.3 The owner's files

| File | What is proposed | Who changes it |
|---|---|---|
| `.github/workflows/ldatm-selftests.yml` | Three steps after the Python ones: set up Node 22.14, `npm ci` in `tooling/ldatm-app`, `npm test` there. The first step's name says "four" selftests, and there are fourteen | The owner, or the implementing thread on the owner's word (task `AP11`) |
| `.sdd/binding.toml` | `test_gate` set as `CQ-AP5` is answered | The owner (task `AP12`) |
| The eval binding, in the subjects workspace | Nothing is proposed here | The owner, in the eval thread |

## 3. Data shapes the spec leaves to the plan

### 3.1 The contract table

```json
{
  "schema_version": "1.0",
  "device_adapters": ["ios"],
  "statuses": ["draft", "awaiting_review", "authored", "attempted_and_failed"],
  "reasons": [
    { "code": "device_lost", "class": "infra", "outcome": "failed", "prefixes": ["no_progress: device_lost"] },
    { "code": "no_progress", "class": "agent", "outcome": "failed", "prefixes": ["no_progress:"] }
  ],
  "stages": {
    "author": {
      "files": ["author-steps.jsonl", "author-plan.json", "author-ir.json", "author-session.json", "author-meta.json", "agent-session.json", "sources"],
      "entry": [
        { "id": "author.entry.intake_valid", "layer": "schema", "level": "block", "file": "intake.json", "kind": "intake", "check": "kind_valid", "applied": true }
      ],
      "exit": [
        { "id": "author.exit.meta_present", "layer": "schema", "level": "block", "file": "author-meta.json", "kind": "author-meta", "check": "file_is_object", "applied": true }
      ]
    },
    "replay": {
      "entry": [
        { "id": "replay.entry.authored", "layer": "rule", "level": "block", "file": "author-meta.json", "kind": "author-meta", "check": "author_state_is_authored", "applied": false }
      ]
    }
  }
}
```

- A longer prefix wins over a shorter one, so `no_progress: device_lost` maps before `no_progress:`.
- `applied: false` marks a rule that is written down for the runner. The checker refuses to run it, and FF-29.1 asks for no example.
- The `files` list for the author is the gate's list today (`gate.ts:117-125`), and it gains `run-events.jsonl`, `helper-calls.jsonl` and the pause files the helpers write. The first task of wave 6 reads the helpers to complete it.

### 3.2 The checker's commands and its answer

```
stage_contract.py check <stage> <entry|exit> --run-dir <dir> [--mode start|resume] [--claimed done|paused|failed] [--ledger <path>]
stage_contract.py example <authored|paused|failed|fresh> --run-dir <empty dir> [--ledger <path>]
stage_contract.py selftest
```

```json
{ "stage": "author", "side": "exit", "state": "authored", "blocked": [], "warned": ["author.exit.agent_model_present"], "not_checked": [] }
```

| Exit code | Meaning |
|---|---|
| 0 | It ran, and no blocking rule failed |
| 2 | It ran, and a blocking rule failed. This is the schema checker's code for "invalid" |
| 3 | The stage has no applied rule, or the arguments are wrong |
| Anything else, or output that isn't this object | The app treats the checker as unavailable (AC-AP6.3) |

`example` writes the selftest's good example of that state into an empty folder. The selftest uses it, and so does the app's end-to-end test, so both languages share one example. For `authored` it seals the folder with the helpers' own functions (`replay_runtime.py:462`, `:645`).

### 3.3 A script for the scripted loop

```json
{ "schema": 1, "segments": [
  { "start": "first", "steps": [
    { "say": "I look at the screen first." },
    { "call": "observe", "input": { "step_index": 1 } },
    { "pause": "ask" } ] },
  { "start": "resume", "steps": [
    { "call": "stamp", "input": {} },
    { "finalize": true } ] } ] }
```

Other steps: `{ "think": "..." }`, `{ "fault": "usage_limit" }` for each fault class, and `{ "stall": true }`, which never ends and so tests the caps.

### 3.4 Where the token is kept

The driver over the port hands the pause helper the same flags the runner does today. It writes the token's `opaque` into the field that holds the session id, as `<the loop's label>:<opaque>`, and reads the `open` ask or review back from the helper's own `open` field. A resume whose stored label isn't the selected loop's is refused (AC-AP7.3). The Claude path's pause is untouched.

## 4. The design, in one picture

It is the diagram of [the risk report](../../architecture/risk/mobile-test-automation/ldatm-author-port-risk-report.md), §1, which shows the design after the accepted mitigations. In words: the composition root builds one writer, one loop and one stage function; the stage function runs the entry check, the run and the exit check, and writes the stage rows; the checker and the tally sit with the schemas; and every arrow into the run folder is an append or a helper's own write.

## 5. Waves

Each wave ends green on the gate before the next starts. The order is the owner's F1 to F7.

| Wave | Item | What lands | Touches the helpers' folder |
|---|---|---|---|
| 0 | Owner gates | SPEC-OK, PLAN-OK and TASKS-OK; the three ADRs; the policy table; the two files of F1 | No |
| 1 | F1 | The baseline, the CI steps and the binding's `test_gate` | No |
| 2 | F2 | The classifier, the two endings, exit code 4, the intake-agent case | No |
| 3 | F3 | The tally with its selftest, run once, read only | **Yes** |
| 4 | F4 | The four folders, `limits.ts`, the three import rules, the package check, `--loop` | No |
| 5 | F5 | The row types, the writer, the reason codes, the stage function's shell, the card and the stage rows on the Claude path. The tally's columns over the events file wait for wave 6, so that this wave leaves the helpers' folder alone | No |
| 6 | F6 | The table, the `author-meta` kind, the checker, the entry and exit checks in the stage function, the failure fields, the gate reading the table, the tally's new columns | **Yes** |
| 7 | F7 | The ports, the dispatcher, the scripted adapter, the conformance suite, the driver, the scripted rules of the command line, the label, the end-to-end run, the golden file | No |
| 8 | Close | The README, the amendment notes, the governance table reconciled, one eval version, the board | No |

**One dependency crosses the order.** Wave 5's stage rows need a reason code, and the codes are wave 6's. So wave 5 writes the app's typed list (`reasons.ts`), and wave 6 writes the table and the test that keeps the two equal.

**Two fitness functions of ADR 0027 land in wave 7,** because they need the scripted loop: the redaction of tool-call rows (FF-27.5) and the golden file (FF-27.6). FF-27.3 lands in wave 5 over the Claude path's faked endings and is extended in wave 7.

## 6. The governance table

Per `arch-validate`. Every automated row runs in the no-key tier, in CI once F1 lands. Thresholds are in `src/wire/limits.ts` or the contract table.

### 6.1 Automated

| Check | ADR | Kind | Threshold | Level | Task |
|---|---|---|---|---|---|
| FF-27.1 One writer of the events file | 0027 | Reads source | Exactly one source file opens it for writing | Blocks | `AP53` |
| FF-27.2 Row shape, `seq`, closed types, the card first | 0027 | Fixture | Seven common fields; ten types; `seq` rises by 1 | Blocks | `AP54` |
| FF-27.3 Every started segment has an end row | 0027 | Fixture | One end row for each start row, in five stories | Blocks | `AP55`, extended by `AP88` |
| FF-27.4 An unwritable events file changes nothing else | 0027 | Chaos, in a fixture | Same outcome, same exit code, same other files; dropped count above 0 | Blocks | `AP56` |
| FF-27.5 Redaction of tool-call rows | 0027 | Fixture | A planted string appears 0 times; `tool_result` has no text | Blocks | `AP89` |
| FF-27.6 The golden file | 0027 | Fixture | Rows equal the file, apart from times | Blocks | `AP90` |
| FF-27.7 `seq` across processes, a torn tail, the readers | 0027 | Fixture | `seq` continues; one damaged row counted; unknown rows skipped | Blocks | `AP57` |
| FF-28.1 Vendor imports only under `adapters/` | 0028 | Reads source | Five listed exceptions, none stale | Blocks | `AP41` |
| FF-28.2 Ports and wire import only each other | 0028 | Reads source | 0 other imports | Blocks | `AP42` |
| FF-28.3 Only `cli.ts` imports adapters; stages import none | 0028 | Reads source | 0 other imports | Blocks | `AP43` |
| FF-28.4 The conformance suite | 0028 | Fixture | Passes for the scripted adapter; fails for 3 broken ones | Blocks | `AP83` |
| FF-28.5 The scripted loop's rules on the command line | 0028 | Fixture | 3 refusals, 0 spawns | Blocks | `AP85` |
| FF-28.6 The runtime packages | 0028 | Reads source | Exactly 2, each an exact version; the lock file is there | Blocks | `AP44` |
| FF-28.7 The classifier and the clean stop | 0028 | Fixture | 4 classifier cases; 1 model call; 0 author calls after an intake fault | Blocks | `AP23` |
| FF-28.8 The label | 0028 | Fixture | The Claude loop's is exactly `ldatm-app` | Blocks | `AP86` |
| FF-28.9 One scripted run end to end | 0028 | Fixture | Outcome `done`; 0 files outside the table's list | Blocks | `AP87` |
| FF-29.1 A good and a bad example for every applied rule | 0029 | Fixture, Python selftest | 1 of each for every applied id | Blocks | `AP63` |
| FF-29.2 Five stages; each boundary's two sides agree | 0029 | Reads the table | 5 stages; 0 mismatches | Blocks | `AP64` |
| FF-29.3 A refused entry spends nothing | 0029 | Fixture | 0 model calls, 0 device calls | Blocks | `AP67` |
| FF-29.4 A blocked exit changes no file | 0029 | Fixture | Every other file's hash unchanged; exit code 3 | Blocks | `AP68` |
| FF-29.5 The app's codes equal the table's | 0029 | Fixture | 0 differences; every ending maps to 1 code | Blocks | `AP69` |
| FF-29.6 The `author-meta` kind | 0029 | Fixture, Python selftest | 4 good examples; 2 bad ones refused | Blocks | `AP61` |
| FF-29.7 A checker that can't run | 0029 | Fixture | `check_unavailable` on both sides; 0 files changed | Blocks | `AP66` |
| FF-29.8 The resume mode | 0029 | Fixture, Python selftest | 1 pass, 1 refusal, 1 warn | Blocks | `AP65` |
| FF-27.M1 Cards, missing end rows, dropped rows, by group | 0027 | Monitor | Reported, no threshold yet | Reports | `AP71` |
| FF-29.M1 Each check's warns and blocks, the infrastructure share, by group | 0029 | Monitor | Reported. A shape rule moves to block at 0 false alarms, on the owner's word | Reports | `AP72` |

### 6.2 Run-time checks

These protect one run. The fitness functions above prove they are applied.

| Check | ADR | Level at filing |
|---|---|---|
| The author's entry rules (spec `DR-AP4`) | 0029 | Three block, two warn |
| The author's exit rules (spec `DR-AP4`) | 0029 | Six block, three warn |
| The app's gate: the allowlist, the paths, the fixture rules | 0021 | Blocks, as today |

### 6.3 Manual

| What | Who | When |
|---|---|---|
| Moving a rule from warn to block | The owner | On the tally's numbers, with a dated note in ADR 0029 |
| A new rule after a real failure | Whoever reads the run proposes; the owner accepts | When a run shows a broken contract |
| Nothing moves, renames or deletes a run folder | The owner | Reviewing the runner's and the console's specs |
| The eval binding, and one eval version for the foundation | The owner | Task `AP06`, before any live run |
| The account's usage limit | The owner | Before any live run |
| A behaviour check at each SDK bump | The owner (ADR 0021) | Each bump |
| Reading this table before a check blocks | The owner | At TASKS-OK |

### 6.4 Ungoverned, and flagged

| What | Why it has no check | What would give it one |
|---|---|---|
| The lifecycle skill's stage table, and the eval binding's file list, against the contract table | One is prose and the other is outside this repository | The runner, which replaces the prose table's use |
| The evals' version id against the app's behaviour code | The binding is the owner's (risk R1) | The eval thread |
| The two drivers giving the same result | The owner declined the shared test (risk R3) | Track A |
| A library's tracing switched off | No library with tracing is installed | The runner's ADR |

### 6.5 Numbers to watch, with no gate

`author_observe_act.py` is 14,059 lines, `author_stamp.py` is 5,064 and `runner.ts` is 1,056. The foundation adds to none of the first two and about 40 lines to the third. The app has 6,295 test lines for 5,189 source lines; the foundation adds an estimated 600 to 900 of each.

**The nine-intersection walk of `arch-validate` isn't run here.** It validates a design against what is built, and nothing is built. It belongs after wave 7.

## 7. Ask-first seams

| Seam | Why it needs the owner | Task |
|---|---|---|
| The CI workflow and `.sdd/binding.toml` | They are the owner's files | `AP11`, `AP12` |
| Three ADRs, and the amendment notes on ADR 0021 and ADR 0026 | Only the owner accepts an ADR | `AP03`, `AP04` |
| The policy table | NOT approved | `AP05` |
| One eval version | A helper change is a new version for every path | `AP06` |
| `tools.ts`, one line | The eval binding names the file | Inside `AP86`, covered by `AP06` |
| Any live run | The usage limit isn't confirmed | Not in this plan |

## 8. Risks

The register is [the risk report](../../architecture/risk/mobile-test-automation/ldatm-author-port-risk-report.md). Four risks shape the order of work:

- **A wrong blocking rule costs a paid run.** The six blocking exit rules go in with a good and a bad example each, and the first live run after wave 6 is the owner's call.
- **The interfaces may be wrong.** They are a draft, and nothing outside `src/` depends on them.
- **Two drivers.** Wave 7 keeps the new driver small, and it reuses the runner's pause helper calls so the two can't differ on what a pause writes.
- **The seal check needs the ledger.** `verify_seal` takes the ledger's path. The app passes it. The tally passes none, so it reports the seal rule as not checked.

## 9. Constitution check

- **Single responsibility:** the writer writes rows; the checker checks; the stage function orders the three steps and decides nothing about a rule; an adapter calls a model; the driver admits and records. The tally counts and writes nothing.
- **Dependency direction:** `wire` and `ports` depend on nothing in the app. Stages depend on ports and wire. Adapters depend on ports and wire. Only the composition root knows an adapter. Three import rules hold this.
- **Open/closed:** a new loop is a new folder and one line in the selector. A new rule is a row in the table and a function in the checker. The helpers' big files, replay, the seal and every rule of ADR 0022 to ADR 0026 are closed to this change.
- **Liskov and interface segregation:** every adapter passes one conformance suite. The sink an adapter sees has two calls, and the stage rows are not on it.
- **Testability:** every check is a pure function with a bad example. Everything runs with no key, no device and no network.
- **Security:** no secret reaches a row; typed text and key names are replaced. Nothing leaves this Mac. The checker is spawned with no shell. Fixtures are written by hand.
- **Maintainability:** no new package. New code goes into new small files. Every number a check uses is in one place.

No CRITICAL finding is known at drafting. The Stage-4 record is in the task list.
