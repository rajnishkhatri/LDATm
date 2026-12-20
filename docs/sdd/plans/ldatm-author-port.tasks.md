---
type: plan
title: 'Tasks: the Author app foundation, in seven waves that follow F1 to F7'
description: >-
  Atomic tasks for the draft plan ldatm-author-port. Owner gates first: the
  spec, the plan, three ADRs, the policy table, the two files of the gate, one
  eval version and the usage limit. Then seven waves in the owner's order, one
  task for each fitness function, each seen failing on a bad example before it
  is trusted, with file-level touchpoints, dependencies, lanes and a pass/fail
  check mapped to the EARS criteria. Includes the Stage-4 analyze record.
  TASKS-OK 2026-12-19. Waves 1 to 8 built and green 2026-12-19.
  The usage limit was raised 2026-12-19. One eval version and T9-d still
  wait for the owner.
tags: [sdd, tasks, mobile-test-automation, ldatm, author, agent-sdk, ports-and-adapters, trace, stage-contracts]
---

# Tasks: the Author app foundation

**Status:** **TASKS-OK — 2026-12-19, by the owner.** Asked "Do you accept the foundation's spec, plan, tasks and ADRs 0027, 0028 and 0029?", the owner answered "Accept all". Agent-drafted the same day from [the plan](ldatm-author-port.plan.md) and [the spec](../specs/ldatm-author-port.spec.md), both accepted by the same answer. `AP01` to `AP05` are done, and waves 1 to 8 (`AP10` to `AP98`) are built and green as of 2026-12-19, merged into `main` as `3b83941` (pull request 15); `AP11` and `AP12` were done on the owner's yes. The usage limit (`AP07`) was raised: the owner answered "Raised" on 2026-12-19. **Still the owner's:** one eval version (`AP06`) before any live run, and the open picks (`AP09`). T9-d (`AP08`) was answered "Not now" and stays open. `AP06` and `AP08` were put to the owner by id at `AP98`.

**Ids:** `AP01` to `AP09` are the owner's gates. `AP1x` to `AP9x` are waves 1 to 8. A task whose name starts with an `FF-` id is that fitness function's one task. `APF1` onward are the fix rounds after the Stage 7 review, appended below wave 8.

**How a check is trusted.** Every check is written first and seen failing: against the code before the change, or on the bad example its row names. "Red first" says which. Then the code makes it pass.

---

## Hard limits

- **Nothing the eval binding names moves.** `src/tools.ts`, `src/tools-sdk.ts`, `src/plan-schema.ts` and `prompts/*` keep their paths. `git diff --stat -M` shows no rename under `tooling/ldatm-app/` at any gate.
- **No new package.** `package.json`'s `dependencies` and `devDependencies` are unchanged at every gate.
- **The helpers' big files are closed:** `author_observe_act.py`, `author_stamp.py`, `author_views.py`, `author_carry.py`, `intake_form.py`, `report_build.py` and `replay_runtime.py` are not edited. A task that needs a change there stops and routes to `sdd-replan`.
- **Nothing from a run enters this repository.** Fixtures and the golden file are written by hand. The tally prints to the screen.
- **No live run.** No task here starts a simulator, Appium, the launcher or a model. The first live run after the foundation is the owner's, after `AP06` and `AP07`.
- **No `.env` file is read through a shell,** and no task prints a secret or puts one on argv.
- **The CI workflow, `.sdd/binding.toml` and the eval binding are the owner's.** `AP11` and `AP12` change the first two only on the owner's word for that change.
- **Chaos tests run in fixtures only.** No fault is injected into a run on a device.
- **Commits only when the owner asks.**

---

## Checklist (criteria are measurable)

| Criterion | Measurable? | How |
|---|---|---|
| AC-AP1.1 to AC-AP1.5 | Yes | The CI run's result, the binding's key, and the tier passing with no key set |
| AC-AP2.1 to AC-AP2.5 | Yes | Counted model calls, the exit code, and the meta file's fields, with a faked model call |
| AC-AP3.1 to AC-AP3.8 | Yes | The selftest builds run folders and compares the printed counts; file hashes show nothing was written |
| AC-AP4.1 to AC-AP4.8 | Yes | Three source-reading tests, the package test, and the existing suite |
| AC-AP5.1 to AC-AP5.12 | Yes | Rows read back from a temporary run folder; an unwritable file; a planted string |
| AC-AP6.1 to AC-AP6.14 | Yes | The checker's JSON and exit code on a good and a bad example for each rule; call counts; file hashes |
| AC-AP7.1 to AC-AP7.12 | Yes | The conformance suite, three broken adapters, the command-line refusals, one end-to-end run |
| AC-AP8.1 | Yes, by reading | Spec §8 holds the three parts |
| AC-AP8.2 | Yes | The package test, and the wave gates' file lists |
| AC-AP8.3 | Yes | The compiler: the author stage function is assigned to a `StageFn` |
| AC-AP9.1 to AC-AP9.4 | Yes, by `AP96` | A search of the test titles for each `FF-` id, and of the suite for a skipped test |

**One criterion is checked by a person, not a test:** AC-AP1.5, that the two gate files change only on the owner's word.

---

## Owner gates (no code)

| Id | Gate | Depends | Pass/fail |
|----|------|---------|-----------|
| AP01 | **SPEC-OK.** The owner reads [the spec](../specs/ldatm-author-port.spec.md) and answers `CQ-AP1` to `CQ-AP9` (§14.3), each by its id. The reading covers §8, the three later parts written as interfaces only (AC-AP8.1). | — | The spec's status line quotes the owner's words and the date. A `CQ` answered other than as recommended is edited into the spec first. **Done 2026-12-19:** "Accept all". The nine `CQ` items stand as drafted |
| AP02 | **PLAN-OK and TASKS-OK.** The owner reads the plan and this list. Reading the governance table (plan §6) is the consent of §10.20's row 12: a check blocks only after the owner has seen what it is for. | AP01 | Both status lines quote the owner's words and the date. No code task starts before it. **Done 2026-12-19:** "Accept all" |
| AP03 | **Accept ADR 0027, ADR 0028 and ADR 0029,** each by its number, before the wave that builds on it: 0028 before wave 2, 0027 before wave 5, 0029 before wave 6. | AP01 | Each ADR's status reads Accepted, with the owner's words and a date, and its line in the architecture index changes. `okf_lint.py` exits 0. **Done 2026-12-19:** "Accept all", to a question that named the three numbers. All three read Accepted |
| AP04 | **The amendment notes.** When ADR 0028 is accepted, ADR 0021 and ADR 0026 each gain a dated note under Status that links to it. | AP03 | Both notes are there. `okf_lint.py` exits 0. **Done 2026-12-19** |
| AP05 | **Approve [the policy table](ldatm-author-port.permission-policy.md),** before wave 7. | AP01 | Its approval line quotes the owner's words and the date **Done 2026-12-19:** the owner wrote "I approve the permission policy"; the policy's approval line quotes it |
| AP06 | **One eval version for the foundation, before any live run.** Waves 3 and 6 add files under the helpers' folder, and wave 7 edits one line of `tools.ts`. The owner cuts one version after wave 8, with the owner's label. No version is cut at a wave gate. | AP97 | `eval_ledger.py check`, run from the subjects workspace by the owner, names the new version |
| AP07 | **The account's API usage limit,** raised or confirmed by the owner before any live run, the arm-C pilot included. | — | The owner says so, and the Author board records the date **Done 2026-12-19:** asked at `AP98` by its id, the owner answered "Raised". The [Author board](ldatm-author-agent.tasks.md) records it with the date |
| AP08 | **T9-d.** After `AP33` gives the count, the owner decides whether the report stage is run on the app's ended runs, after a probe on a copy. | AP33 | The owner's answer is recorded in the brainstorm's §11.3 **Answered 2026-12-19:** asked by its id at `AP98`, the owner answered "Not now". The [brainstorm's §11.3](../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md) records it; no probe is made and T9-d stays open |
| AP09 | **The open picks:** T4, T7-c and T8-e. Nothing in this list builds on them. | — | Each stays listed as open in the spec's §14.2 until the owner picks |

---

## Wave 1 — F1, the gate

Lane `G`. `AP11` and `AP12` are the owner's files.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| AP10 | **Baseline.** Run the app's tier with no key set, and the Python selftests, before any change. Record the counts in the Stage-4 record below. | AP02 | G | AC-AP1.4 | Both exit 0. The record holds the test count and the date. **Done 2026-12-19:** 219 of 219 pass with no credentials and a fresh config folder; fourteen helpers PASS |
| AP11 | **CI steps,** in `.github/workflows/ldatm-selftests.yml`: set up Node 22.14, `npm ci` in `tooling/ldatm-app`, `npm test` there, with no secret passed to the job. Rename the first step, which says "four" selftests where there are fourteen. | AP10, the owner's word | G | AC-AP1.1, AC-AP1.2, AC-AP1.5 | **Red first:** on a branch, one app test is made to fail and the CI job fails. Reverted, the job passes **Done 2026-12-19, on the owner's yes:** three steps after the Python ones (Node 22.14.0 with the npm cache on the app's lock file, `npm ci`, `npm test` in `tooling/ldatm-app`), no secret; the first step is now "Run the _ldatm selftests", with no count. The file parses with its seven steps; it has not run on GitHub yet |
| AP12 | **`test_gate`** in `.sdd/binding.toml`, set as `CQ-AP5` was answered. | AP01, the owner's word | G | AC-AP1.3, AC-AP1.5 | The key names a command that runs the app's tier. Running it exits 0 **Done 2026-12-19, on the owner's yes:** `test_gate` runs the helpers' selftests, then the app's tests with no API key, no OAuth token and a fresh Claude config folder; the header comment says so. Run from the repository root it exits 0: sixteen helpers, 261 of 261 |

---

## Wave 2 — F2, a clean stop

Lane `S`. Needs ADR 0028 accepted (`AP03`), because rule 8 of that ADR amends AC-26.6.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| AP20 | **`classifyApiError(code, text)`** in `src/api-error.ts`: a pure function by `DR-AP1`. | AP10, AP03 | S | AC-AP2.3 | **Red first:** `api-error.test.ts` gains one case for each row of `DR-AP1`; they fail before the function exists. **Done 2026-12-19:** four `DR-AP1` tests failed to compile before the function existed, then passed. The installed SDK's type also has `verification_required`, which the mirror doesn't document; by `DR-AP1` it is `other` |
| AP21 | **The ending** in `src/runner.ts`: an error classed `usage_limit` or `auth` ends the stage with `api_usage_limit` or `api_auth`, makes no further model call, and exits 4. `PAUSED_EXIT` stays 5. Every other ending keeps its code. | AP20 | S | AC-AP2.1, AC-AP2.5 | **Red first:** `runner.test.ts` plays the event of 2026-12-15 through the faked model call: today it exits 1 as `runner_error`. After: exit 4, one model call counted. **Done 2026-12-19:** the event exited 1 before, and exits 4 after, with one model call. One existing case changed, as this row names it: the 2026-12-15 event in "each result subtype maps to its plan §4 ending" now expects exit 4 and `api_usage_limit`; a case was added there for `unknown` with other text, which stays exit 1 |
| AP22 | **The intake-agent case** in `src/intake-agent.ts` and `src/runner.ts`: its outcome carries the fault class, and the author loop doesn't start after `usage_limit` or `auth`. | AP21 | S | AC-AP2.2 | **Red first:** with the intake agent's faked call ending on the usage-limit event, the author's faked call is counted once today. After: zero times. **Done 2026-12-19:** the author's call was counted once before, and zero times after. The class travels as `api_fault` on the intake report (`IntakeRun` in `intake-agent.ts`), so it holds when a list was already kept. A read segment that ends on such a fault still leaves the run paused (exit 5): the plan names no change there, so it stays as today |
| AP23 | **FF-28.7.** One test group whose title names ADR 0028: the recorded event maps to `usage_limit`; a changed wording under `unknown`, the same text under `invalid_request`, and a context-length error each map to `other`; one model call; zero author calls after an intake fault. | AP22 | S | AC-AP2.1 to AC-AP2.3 | **Bad examples:** the three that must stay `other`. Widening the text match to "limit" makes the group fail. **Done 2026-12-19:** `runner.test.ts`, "ADR 0028 FF-28.7: …". With the real classifier widened to "limit", it and one other test failed; restored, both pass |
| AP24 | **The record** in `src/meta.ts`'s caller: `failure_reason` starts with `api_usage_limit:` or `api_auth:`, then the API's own line. Wave gate. | AP21 | S | AC-AP2.4 | `meta.test.ts` reads the prefix back. The whole tier is green. **Done 2026-12-19:** both tiers green: 229 of 229 app tests, fourteen helpers |

---

## Wave 3 — F3, the tally

Lane `T`. **This wave adds one file under the helpers' folder** (`AP06`).

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| AP30 | **`stage_tally.py` (new): the frame.** `--runs-root <dir>`, a `selftest` that builds run folders in a temporary directory, and no write anywhere else. It imports no sibling module yet. | AP10 | T | AC-AP3.1, AC-AP3.2, AC-AP3.8 | **Red first:** the selftest's cases exist and fail. After: a hash of every file in the built folders is the same before and after a tally; an unparseable `author-meta.json` is counted and doesn't stop it **Done 2026-12-19:** the selftest's 28 checks failed against a stub, then passed. A hash of every built file is the same before and after; an unparseable `author-meta.json` is counted and the tally goes on. A folder holding `batch.json` and no `intake.json` is reported as not a run |
| AP31 | **Each run's facts and the groups:** the furthest stage by `DR-AP6`, finished or not, agent and model with their fallbacks, platform, app or skill path, fixture or not; counts by agent, model and platform; the `unknown` group and the fixture group; the author's outcomes apart from the replay's. | AP30 | T | AC-AP3.3 to AC-AP3.5 | The selftest builds one folder for each stage reached and each group, and the printed counts match **Done 2026-12-19:** twelve built folders, one for each stage and group, in the selftest. Until wave 6 the infrastructure class is a list of five prefixes in the file, which the table's map replaces |
| AP32 | **T9-d's count:** runs with no verdict that meet the report stage's entry condition. | AP31 | T | AC-AP3.6 | A built set with two such runs prints 2 **Done 2026-12-19:** the report's entry is read from the brainstorm's first cut: no `verdict.json`, `intake.json` parses, and the replay left rows or the author's status is `attempted_and_failed`. A built set with two such runs prints 2 |
| AP33 | **`HELPERS` entry, and one read-only run.** Add the file to `run_selftests.py`. Run the tally once on the real runs root and give the owner the counts in the conversation. Nothing is written into this repository. | AP32 | T | AC-AP3.1, AC-AP3.8 | `run_selftests.py` exits 0 with fifteen helpers. `git status` shows no new file from the run **Done 2026-12-19:** fifteen helpers PASS. Run once on the real runs root: 338 run folders and 12 batch folders; the counts were given to the owner in the conversation, and `git status` was the same before and after |

---

## Wave 4 — F4, the skeleton

Lane `K`. The three rule tests are pure functions over a list of files, so each can be shown a bad file.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| AP40 | **The folders and `src/wire/limits.ts` (new):** `src/ports/`, `src/adapters/`, `src/stages/`, `src/wire/`; the list of vendor packages; the five import exceptions, each with the track A task that ends it. | AP24 | K | AC-AP4.4, AC-AP9.3 | The tier compiles. `limits.ts` exports both lists **Done 2026-12-19:** `limits.ts` exports the vendor list, the two runtime packages, the five dated exceptions with the track A step of spec §8.1 that ends each, and the loop names. A folder comes into being with its first file: `wire/` now, `adapters/` and `stages/` in wave 5, `ports/` in wave 7 |
| AP41 | **FF-28.1.** `test/import-rules.test.ts` (new), titled for ADR 0028: a vendor package is imported only under `src/adapters/`, apart from the five exceptions; a stale exception fails. It reads imports with the TypeScript compiler the app already has. | AP40 | K | AC-AP4.1, AC-AP4.2 | **Bad examples:** a made-up file outside `adapters/` that imports the SDK; a list with a sixth, stale entry. Each makes the rule fail. The real tree passes **Done 2026-12-19:** the real tree passes; a made-up stage file importing the SDK fails in five forms (named, `import type`, re-export, dynamic `import()`, an import type), and a sixth, stale exception fails |
| AP42 | **FF-28.2.** In the same file: `src/ports/` and `src/wire/` import only each other and Node's own modules. | AP40 | K | AC-AP4.4 | **Bad example:** a made-up port file that imports `../tools.js` fails **Done 2026-12-19:** a made-up port importing `../tools.js`, and a made-up wire file importing `zod`, each fail |
| AP43 | **FF-28.3.** In the same file: only `src/cli.ts` imports from `src/adapters/`; `src/stages/` imports no adapter and no vendor package. | AP40 | K | AC-AP4.4, AC-AP4.5 | **Bad examples:** a made-up stage file that imports an adapter; a made-up flat file that does. Each fails **Done 2026-12-19:** a made-up stage and a made-up flat file importing an adapter, a stage importing the SDK, and one adapter importing another, each fail. An adapter may import its own folder |
| AP44 | **FF-28.6.** `test/packages.test.ts` (new), titled for ADR 0028: `dependencies` is exactly the two packages of ADR 0021, each an exact version; the lock file exists. | AP40 | K | AC-AP4.7, AC-AP8.2 | **Bad examples:** a made-up manifest with a third package; one with a `^` range. Each fails **Done 2026-12-19:** a third package, a `^` range and a missing lock file each fail |
| AP45 | **`--loop`** in `parseAuthorArgs` (`src/runner.ts`) and `src/cli.ts`: `claude-sdk` is the default; an unknown value is refused with exit 2 before any spawn. | AP40 | K | AC-AP4.3, AC-AP4.5 | **Red first:** `--loop nothing` is accepted today as an unknown flag error of another kind, or ignored. After: exit 2, zero spawns counted **Done 2026-12-19:** before, `--loop nothing` and `--loop claude-sdk` alike exited 2 as `Unknown option '--loop'`. After, `cli.ts` has a `main(argv, ports)`; `--loop nothing` exits 2 with zero spawns, and `claude-sdk`, given or by default, reaches the gate. `parseAuthorArgs` sets `loop` only when given, so the existing parse test is unchanged |
| AP46 | **Wave gate.** | AP41 to AP45 | K | AC-AP4.6, AC-AP4.8 | The tier is green. `git diff --stat -M` shows no rename. The existing tests are unchanged **Done 2026-12-19:** 235 of 235, fifteen helpers. `git diff --stat -M` shows no rename; `package.json` and the lock file are unchanged; no existing test changed apart from `AP21`'s named case |

---

## Wave 5 — F5, the run events file

Lane `E`. Needs ADR 0027 accepted (`AP03`). This wave leaves the helpers' folder alone.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| AP50 | **`src/wire/events.ts` and `src/wire/reasons.ts` (new):** the row types and `validateRow`; the reason codes and classes, the map from each of the runner's endings to a code, the prefix map, and `exitCodeFor`. | AP46, AP03 | E | AC-AP5.3, AC-AP6.10 | **Red first:** `test/wire.test.ts` (new) has a row of an unknown type, a row missing `run_id`, and a row with one field too many; `validateRow` refuses each. Every ending in the runner's `Ending` type maps to one code: a missing case doesn't compile **Done 2026-12-19:** `wire.test.ts` failed to compile before the modules existed, then passed. The runner's `Ending` is typed as the wire's `RunEnding` where `runAuthorEnded` returns it, so a kind added to one and not the other doesn't compile, and `codeForEnding` has no default. `RunEnding` also names two endings from before the loop, `gate_refused` and `still_paused` |
| AP51 | **`src/adapters/events-file/writer.ts` (new):** the one writer. `seq` before the write; a failed write is dropped and counted; a missing final newline is repaired and counted; no error reaches the caller. | AP50 | E | AC-AP5.1, AC-AP5.2, AC-AP5.4, AC-AP5.9 | **Red first:** `test/events-writer.test.ts` (new) writes three rows and reads them back; a text over the limit is cut and marked **Done 2026-12-19:** the tests failed to compile before the writer existed, then passed: three rows read back valid; a 16,010-character text is cut to `ROW_TEXT_CHARS` and marked; with a folder in the file's place, two rows are dropped and counted and nothing throws |
| AP52 | **The stage function's shell and the composition root:** `src/stages/author.ts` (new) writes the card when there is none, `stage_started`, runs what it is handed, and writes `stage_ended`; `src/adapters/claude-sdk/legacy-run.ts` (new) hands it the runner; `src/runner.ts` gains a second entry that returns the ending beside the exit code; `src/cli.ts` wires them. No check runs yet. | AP51 | E | AC-AP5.5 to AC-AP5.7, AC-AP5.10, AC-AP8.3 | **Red first:** `test/stage-author.test.ts` (new) runs a faked authored run and finds no events file today. After: the card is row 1, with one start row and one end row. The function is assigned to a `StageFn`. The exit code is the runner's own **Done 2026-12-19:** before, an authored faked run through `main` left no events file; after, card, start and end rows. `src/ports/stage.ts` is written now with `StageOutcome`, `StageFn` and the stage's recorder, marked draft, because this task needs them; `AP80` adds the other ports. The stage opens the events file only when the runner calls `admit`, after the gate has passed, so a refused folder gets no file. The run id is the run folder's name. `--resume` is a start row in `resume` mode |
| AP53 | **FF-27.1.** In `test/import-rules.test.ts`, titled for ADR 0027: exactly one source file opens `run-events.jsonl` for writing. | AP51 | E | AC-AP5.4 | **Bad example:** a made-up second module that appends to the file fails the rule **Done 2026-12-19:** in `import-rules.test.ts`; a made-up second module that appends to the file fails |
| AP54 | **FF-27.2.** In `test/stage-author.test.ts`, titled for ADR 0027: every row of a faked run's file has the seven common fields, `seq` rises by one, each type is on the list and has exactly its fields, and the card is first. | AP52 | E | AC-AP5.3, AC-AP5.5 | **Bad examples:** `AP50`'s three rows, and a file whose card is second **Done 2026-12-19:** in `stage-author.test.ts`, over the five stories; `AP50`'s three rows and a card in second place each fail |
| AP55 | **FF-27.3.** Titled for ADR 0027: every started segment has an end row, in five faked endings on the Claude path: a finish, a pause, a fault, a cap and a cancel. | AP52 | E | AC-AP5.6 | **Bad example:** an ending that returns before the end row is written fails. `AP88` adds the scripted stories **Done 2026-12-19:** five stories: a finish, a pause (a deferred ask), a fault (the stream throws), a cap (`error_max_turns`), and a cancel (the wall clock aborts the query). The Claude path has no other cancel. A file with its end row removed fails |
| AP56 | **FF-27.4.** Chaos, in a fixture, titled for ADR 0027: with the events file made unwritable, a faked run ends with the same outcome, the same exit code and the same other files, and the dropped count is above zero. | AP52 | E | AC-AP5.1 | **Bad example:** a writer that throws makes the run end differently, and the test fails **Done 2026-12-19:** a folder in the events file's place; outcome, exit and every other file equal, three rows dropped. A writer that throws makes the stage reject, and the check sees it |
| AP57 | **FF-27.7.** Titled for ADR 0027: a second writer on the same file continues `seq`; after a torn last line it writes a newline first and counts one damaged row. | AP51 | E | AC-AP5.2, AC-AP5.3 | **Bad example:** a writer that restarts `seq` at 1 fails. The reader half of this function is `AP71`'s **Done 2026-12-19:** a second writer continues `seq` and counts segment 2; a torn line gets a newline and one damaged row. A `seq` that restarts at 1 fails |
| AP58 | **Wave gate.** | AP53 to AP57 | E | AC-AP5.12, AC-AP4.8 | The tier is green. `agent-session.json` and `helper-calls.jsonl` from a faked run are byte-equal to today's **Done 2026-12-19:** 251 of 251, fifteen helpers. For each of the five stories, `agent-session.json` and `helper-calls.jsonl` with the stage around the runner equal those without it, once the clock fields and the temporary folder's path are set aside |

---

## Wave 6 — F6, the stage contract

Lanes `C` (Python) and `A` (the app). Needs ADR 0029 accepted (`AP03`). **This wave adds four files under the helpers' folder and edits two** (`AP06`).

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| AP60 | **`schemas/stage-contract.json` (new):** five stages with their entry and exit rules by `DR-AP4` and the brainstorm's first cut; the statuses; the reason codes of `DR-AP3` with their prefixes; the platforms with a device adapter; the author's files, completed by reading the helpers. Rules of the other four stages are marked not applied. | AP58, AP03 | C | AC-AP6.5, AC-AP6.14 | The file parses. Every rule has the six fields **Done 2026-12-19:** 32 rules, each with its six fields, a `check` and, on two author entry rules, a `mode`; 14 are applied, all the author's. The author's files are the gate's seven, plus the 16 its helpers and the app write: `run-events.jsonl`, `helper-calls.jsonl`, `pause-state.json`, `deferred-tool-use.json`, `asks`, the four review files, `seal-manifest.json`, `author-start.json`, `author-start-prose.txt`, the three view files and `failure-sources`. The intake agent's report and folder are left out, as they come before the loop. An entry rule that reads another stage's file names that stage in `from` |
| AP61 | **FF-29.6.** `schemas/author-meta.schema.json` (new) and the kind in `schema_check.py`, titled for ADR 0029 in the selftest: one good example for each of the four statuses passes; an unknown status and a wrong type are refused. The schema uses only the keywords the house validator supports. | AP60 | C | AC-AP6.9 | **Bad examples:** the two named. The selftest fails before the kind exists **Done 2026-12-19:** the selftest failed with the schema moved aside (5 failures), then passed. The kind lists 42 fields, from the writers' code and the skill's text; a check that the schema uses only the validator's keywords is in the selftest. Over the 291 real `author-meta.json` files, read only, it warns on none |
| AP62 | **`stage_contract.py` (new):** `check` with `--mode`, `--claimed` and `--ledger`; the author's rule functions, which call the intake kind, the approved hash and `verify_seal`; `example`; `selftest`; added to `HELPERS`. It reads only. | AP61 | C | AC-AP6.6 to AC-AP6.8 | **Red first:** the selftest's cases exist and fail. After: the JSON answer and exit codes 0, 2 and 3 are as plan §3.2 says; a hash of the run folder is unchanged by a check **Done 2026-12-19:** with every rule made to pass, the selftest failed 19 cases; then it passed. Exit 3 also covers a missing folder and a non-empty folder for `example`. The checker imports `approved_intake_sha256` and `verify_seal` and edits neither file. **A reading to confirm:** a pause on an ask can come before any `author-meta.json` (three app runs of 2026-12-12 and 13 did). The brainstorm's first cut defines a pause by its pause state, so the four meta rules don't apply to such a pause; read literally, `author.exit.meta_present` would turn each of those pauses into exit 3 |
| AP63 | **FF-29.1.** In the checker's selftest, titled for ADR 0029: every applied rule id in the table has a good example that passes and a bad example it refuses, matched by id. A meta-check fails when an applied rule has neither. | AP62 | C | AC-AP6.13 | **Bad example:** adding an applied rule with no example fails the selftest **Done 2026-12-19:** 14 applied rules, 28 examples, matched by id. A made-up applied rule with no example is caught |
| AP64 | **FF-29.2.** In the checker's selftest, titled for ADR 0029: all five stages have an entry list and an exit list, and each boundary's two sides name the same file and schema kind. | AP60 | C | AC-AP6.5 | **Bad example:** a made-up table in which replay's entry reads a kind the author's exit doesn't leave is refused **Done 2026-12-19:** the made-up replay entry and a stage with no exit list are each caught |
| AP65 | **FF-29.8.** In the checker's selftest, titled for ADR 0029: in resume mode a valid pause state passes, a folder with author output and no pause state is refused, and a fresh start on a used folder warns. | AP62 | C | AC-AP6.7 | **Bad example:** the second case **Done 2026-12-19:** also an ask and a review both open (refused) and an open review with no pause state (taken) |
| AP66 | **FF-29.7.** `src/stages/contract.ts` (new), and `test/contract.test.ts` (new) titled for ADR 0029: the checker is spawned with no shell and a time limit from `limits.ts`; a spawn error, a timeout and output that isn't the answer each give `check_unavailable`. | AP62 | A | AC-AP6.3 | **Bad examples:** the three named. On entry the faked loop is called zero times; on exit no file changes **Done 2026-12-19:** `CHECK_TIMEOUT_MS` is 15,000. The timeout is tested with the test runner's mock clock at the limit itself. A checker that throws, a code other than 0 or 2, an answer for the other side and an exit code that disagrees with the answer are each unavailable. The composition root builds the check from the helpers' binding; a binding that can't be read is unavailable |
| AP67 | **FF-29.3.** The entry check in `src/stages/author.ts`, titled for ADR 0029 in `test/stage-author.test.ts`: a blocking entry rule that fails makes no model call and no device call, ends `failed` with `entry_check_failed`, exits 2, and names the rule in both stage rows. A warning is recorded and the run goes on. | AP66 | A | AC-AP6.1, AC-AP6.4 | **Bad example:** an intake that fails its kind. Both call counts are zero **Done 2026-12-19:** the entry check runs before the stage writes anything, so the fresh rule doesn't see the stage's own card. **A reading:** spec §6.1 gives `stage_ended` only an `exit` list, so when the entry refuses the run, that list names the entry rules that refused it |
| AP68 | **FF-29.4.** The exit check in `src/stages/author.ts`, titled for ADR 0029: a blocking exit rule that fails gives `failed` with `exit_check_failed` and exit 3, whatever the loop reported, and every other file in the run folder has the same hash before and after. | AP67 | A | AC-AP6.2, AC-AP6.8, AC-AP6.10 | **Bad example:** a faked run that reports authored and leaves no script. Today it exits 0 **Done 2026-12-19:** red before, as the row said: the faked authored run with no script exited 0. Also: a sealed authored example exits 0; a loop that reports a failure over an authored folder exits 3; a pause with no meta yet exits 5; and through `main` the faked helpers exit 3. The exit check is skipped when the loop never ran |
| AP69 | **FF-29.5.** `test/wire.test.ts`, titled for ADR 0029: the codes and classes in `reasons.ts` equal the table's, and every ending maps to exactly one. | AP60 | A | AC-AP6.10 | **Bad example:** a made-up table with one more code fails **Done 2026-12-19:** codes, classes, outcomes and prefixes compared both ways |
| AP70 | **The failure record and the gate's list:** `src/meta.ts` writes `failure_code`, `agent` and `model`, with the code derived from the stored reason; `src/gate.ts` reads the author's files and the supported platforms from the table. | AP69 | A | AC-AP6.11, AC-AP6.12 | **Red first:** `meta.test.ts` finds no `failure_code` today. A stored `no_progress: device_lost` keeps its reason and gets `device_lost`. `gate.test.ts` passes with the list read from the table **Done 2026-12-19:** red at compile, then green. `writeFailure` takes who wrote it; an agent and model already recorded are kept. **Changed test:** "an existing no_progress reason is unchanged" now checks that the reason and status are kept and the code is added, since the row asks for the code. The gate reads the table from the path the runner passes, else from its own binding's helpers folder; an unreadable table refuses |
| AP71 | **FF-27.M1.** In `stage_tally.py`: runs with a card, runs with a start row and no end row, dropped rows, by group. Its reader skips and counts a torn line and an unknown type. | AP62 | C | AC-AP5.11, AC-AP3.7 | **Bad examples** in the selftest: a file with a torn last line, and one with a row of an unknown type. Both are counted and neither stops it **Done 2026-12-19:** red, then green. The tally's list of row types is checked against the wire's by an app test |
| AP72 | **FF-29.M1.** In `stage_tally.py`: each check's share of warns and blocks, the infrastructure share, runs that say authored while the exit check blocks, and the reason codes derived by the table's map, by group. | AP71 | C | AC-AP3.7, AC-AP3.5 | The selftest's built set prints the expected shares. A reason with an unknown prefix is counted as `unmapped` **Done 2026-12-19:** the tally runs the author's exit check over each run that reached the author, with no claim, and the seal only against `--ledger`. The real counts were given to the owner in the conversation, not written here |
| AP73 | **Wave gate.** | AP60 to AP72 | C, A | AC-AP4.8 | Both tiers are green, with sixteen helpers. `skill_sync.py check` exits 0 **Done 2026-12-19:** 261 of 261, sixteen helpers; `skill_sync.py check` exit 0; `okf_lint` 0 warnings, 0 failures; typecheck exit 0; the SDK anti-pattern checker 0 findings and the guard checker 0 errors |

---

## Wave 7 — F7, the port

Lane `P`. Needs the policy table approved (`AP05`).

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| AP80 | **The ports (new):** `src/ports/author-loop.ts`, `tool-dispatcher.ts`, `trace-sink.ts`, `stage.ts`, as spec §7 and §8.2 have them, each marked as a draft in its header. | AP73, AP05 | P | AC-AP7.5 | The tier compiles. FF-28.2 still passes **Done 2026-12-19:** `author-loop.ts`, `tool-dispatcher.ts` and `trace-sink.ts` beside `stage.ts`, each marked draft. Spec §7 names `ToolResult` and leaves its shape open; it is `ok`, the `text` a model would read, and `paused` (`ask` or `review`) when the call paused the run. 261 of 261 and FF-28.2 still pass |
| AP81 | **`src/stages/dispatcher.ts` (new):** a `ToolDispatcher` over `callTool`, and the traced wrapper that writes `tool_call`, `tool_result` and `tool_refused`. | AP80 | P | AC-AP7.1, AC-AP5.8 | **Red first:** `test/dispatcher.test.ts` (new) asks for a tool outside the set: no handler runs, a refusal comes back, and a `tool_refused` row is written **Done 2026-12-19:** red at compile, then green. A name outside the set gets a refusal that names the allowed tools and no value; the handler is handed the call id; a handler that throws reaches the driver as a fault and the loop as a failed result. `redactInput` applies `DR-AP5` to `act` only, as the spec says |
| AP82 | **`src/adapters/scripted/loop.ts` (new):** plays a script of the steps of plan §3.3; returns a fault and never throws; stops at a cap; reports usage with every outcome; writes no file. | AP81 | P | AC-AP7.4, AC-AP7.6 to AC-AP7.8 | **Red first:** `test/scripted-loop.test.ts` (new), one case for each step kind **Done 2026-12-19:** red at compile, then nine cases green. Every step is one turn, so a tool row carries the turn of the last model row before it. The token's opaque part is the next segment's index; a resume or read start plays the first segment of its kind at or after it, so a read segment that ends with no new token is passed over. `parseScript` refuses an unknown step with its place |
| AP83 | **FF-28.4.** `test/support/conformance.ts` and `test/support/broken-adapters.ts` (new), and `test/conformance.test.ts` (new) titled for ADR 0028: the suite passes for the scripted adapter. | AP82 | P | AC-AP7.10 | **Bad examples:** three broken adapters, one that calls a tool outside the set, one that retries a usage-limit fault, one that throws. The suite fails for each **Done 2026-12-19:** the suite returns a list of problems, empty for the scripted adapter. Each broken adapter is caught by its own line: one that keeps the first segment's dispatcher reaches `act` in a read start; one that replays a usage-limit fault plays the segment twice; one that throws on a fault rejects. The ledger logs each handler under the segment that is running, so a kept dispatcher can't hide |
| AP84 | **`src/stages/drive.ts` (new):** the driver over the port. It admits a segment, calls the loop, and records a pause through the same helper calls the runner makes, keeping the token as plan §3.4 says. A read start gets `ask` and `read_answer` only, as on the Claude path. A token another adapter wrote is refused with exit 2. | AP82 | P | AC-AP7.3, AC-AP7.11 | **Red first:** `test/drive.test.ts` (new), with fake helpers from `test/support/fake-helpers.ts`: a pause writes what the runner's pause writes; a stored label of another loop is refused and the loop is called zero times **Done 2026-12-19:** red at compile, then green. The pause goes through `ask-open` with the runner's flags in the runner's order, and the same `deferred-tool-use.json`; the session id holds `ldatm-app/scripted:<opaque>`. **Readings:** (1) the driver defers an `ask` the way the Claude path's gate does (no bound answer for this input), and leaves the shape check to the handler; (2) `--tool-name` is `ask`, not the SDK's tool name, so the Claude path's `--resume` refuses a scripted pause; (3) the driver also writes the `paused` and `resumed` rows and `agent-session.json`, so the minutes cap carries over a resume; (4) a read segment has sent its reading when it ends paused or stopped without finalize. A pause state written by the Claude path, by `ldatm-app:` or by another label exits 2 with zero loop calls and no helper. The file is about 430 lines, against the plan's estimate of 100 |
| AP85 | **FF-28.5.** `--loop scripted` and `--script` in `src/cli.ts`, and `test/cli-loop.test.ts` (new) titled for ADR 0028: refused without `--fixture-source`, with `--resume`, or with a model other than `scripted`. A missing `--script` is a usage error. | AP84 | P | AC-AP7.2 | **Bad examples:** the three command lines. Each exits 2 with zero spawns counted **Done 2026-12-19:** before, `--loop scripted` was "no such loop" and `--script` didn't parse. After: the three refusals each exit 2 with zero spawns; a missing `--script` is a usage error; a script whose real path is outside the subjects root, or that isn't a script, is refused; a good command line reaches the gate. `parseAuthorArgs` gains `--script` (plan §2.1, runner edit 1); `LOOP_NAMES` is `claude-sdk`, `scripted` |
| AP86 | **FF-28.8.** The label: one line of `src/tools.ts` takes `finalize`'s agent from the tool context, with `ldatm-app` as the default. Titled for ADR 0028 in `tools.test.ts`, it replaces ADR 0021's check of the fixed flag. | AP84 | P | AC-AP7.9 | **Red first:** with the scripted loop, `finalize` gets `ldatm-app` today. After: `ldatm-app/scripted`. With the Claude loop: exactly `ldatm-app` **Done 2026-12-19:** red as the row says: through the driver the scripted loop's `finalize` got `ldatm-app`. After: `ldatm-app/scripted`; through the runner, exactly `ldatm-app`. `tools.ts` changes the one `--agent` line and gains the optional `agent` field of `ToolContext`. **Changed test:** "stamp adds --profile only when a profile is set, and finalize names ldatm-app" is now "…, and finalize names the model and the binding's ledger", its `--agent` check moved to FF-28.8 |
| AP87 | **FF-28.9.** `test/e2e-scripted.test.ts` (new), titled for ADR 0028: `test/fixtures/scripted-story.json` goes through the stage function, the port, the dispatcher, the writer and the real checker. The fake `finalize` lays down the checker's own `authored` example. A first segment pauses; a second resumes and finishes; the outcome is `done`; the folder holds no file the table doesn't list. | AP85, AP86 | P | AC-AP7.12 | **Bad example:** the same story with the script file left out by the fake `finalize` ends `failed` with `exit_check_failed` **Done 2026-12-19:** green with the real checker over two segments: paused (`ask_open`, exit 5), then done (exit 0). The bad example ends `exit_check_failed` on `author.exit.authored_has_script`, exit 3. **Readings:** the fake `finalize` writes the example in a sibling folder of the same name and copies it in, `intake.json` and `intake-approved.sha256` included, because the seal hashes them; "a file the table lists" is the author's files, every rule's file in all five stages, and the script the meta names with `replay_runtime.py` beside it. A made-up `notes.txt` is caught |
| AP88 | **FF-27.3, extended.** The five endings of `AP55`, now as scripted stories. | AP87 | P | AC-AP5.6 | Each story's file has one end row for each start row **Done 2026-12-19:** in `stage-author.test.ts`, five scripted stories through the stage and the driver: a finish (`authored`), a pause (`ask_open`), a fault (`api_usage_limit`), a cap (151 turns, `max_turns`) and a cancel from the stage's signal (`runner_error`). Each file has one end row for its start row and passes FF-27.2's checks |
| AP89 | **FF-27.5.** Titled for ADR 0027: a secret-like string typed in an `act` call never appears in the events file; no `tool_result` row has a text field; a refused call's row has field names only. | AP87 | P | AC-AP5.8 | **Bad example:** a traced wrapper that copies the input as it is fails on the planted string **Done 2026-12-19:** in `stage-author.test.ts`: typed text, a key name, and a value in a refused call's input are each absent from the file; `act`'s fields read `[typed]` and `[key]`; the refused row's `fields` is `["command"]`. A wrapper that copies the input is caught on the planted string |
| AP90 | **FF-27.6.** `test/fixtures/events-golden.jsonl` (new, written by hand), titled for ADR 0027: the story of `AP87` gives the same rows, apart from the times. | AP87 | P | AC-AP5.3 | **Bad example:** renaming one field in a row type fails until the golden file is updated on purpose **Done 2026-12-19:** in `e2e-scripted.test.ts`, eighteen rows equal. **A reading:** besides the times (`at`, and `ms` on the end rows) the card's Node version is set aside too, because it is the machine's; the two package versions stay in the file, so a dependency change updates it on purpose. A `tool_result` field renamed from `bytes` to `size` fails |
| AP91 | **Wave gate.** | AP80 to AP90 | P | AC-AP8.2, AC-AP4.8 | Both tiers are green. `src/adapters/claude-sdk/` holds one file. `package.json` is unchanged **Done 2026-12-19:** `test_gate` from the repository root exits 0: sixteen helpers PASS, 287 of 287 with no key, 0 skipped. Typecheck exit 0; `cas_ap_check` 0 findings (one info line, as before); `cas_guard_check` 0 errors, 0 warnings; `skill_sync.py check` exit 0; `okf_lint` 0 warnings, 0 failures. `src/adapters/claude-sdk/` holds `legacy-run.ts` only; `package.json` and the lock file are unchanged; `git diff --stat -M` shows no rename |

---

## Wave 8 — close

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| AP95 | **The README** of `tooling/ldatm-app/`: the exit-code table with codes 4 and 5, and `--loop`. | AP91 | D | `DR-AP2` | The table has six rows and matches `exitCodeFor` **Done 2026-12-19:** six rows, codes 0 to 5, each with the reason codes `exitCodeFor` gives it; `check_unavailable` is 2 on entry and 4 on exit. A one-off script outside the repository compared every reason code on both sides with the compiled `exitCodeFor`: 26 codes, 0 differences. A new "Loops" section documents `--loop`: `claude-sdk` by default; `scripted` with `--model scripted`, `--fixture-source` and `--script` under the subjects root, and no `--resume`. The line that said one placeholder test is present, and "once the CLI is wired", are gone |
| AP96 | **Reconcile the checks with the ADRs.** For each `FF-` id in the three Compliance sections, find the test title that names it, and for each test title that names an ADR, find the id in that ADR. Search the suite for a skipped test. | AP91 | D | AC-AP9.1, AC-AP9.2, AC-AP9.4 | A table of 26 ids against 26 titles, with no row empty on either side, added to the Stage-4 record. No skipped test **Done 2026-12-19:** the table is in the Stage-4 record below, 26 ids, no empty cell. 20 ids are checked in the app's tests and six in the helpers' selftests; four ids (FF-27.3, FF-28.4, FF-28.9, FF-29.7) have more than one title. The 26 app titles that name ADR 0027, 0028 or 0029 each name an id in that ADR. No skipped test in the gate's suites. Three things seen, none blocking, are listed under the table for the owner |
| AP97 | **The docs.** The Author board and the architecture log record what landed. `okf_lint.py` and `skill_sync.py check` exit 0. | AP96 | D | — | Both commands exit 0 **Done 2026-12-19:** a dated record on the [Author board](ldatm-author-agent.tasks.md) of what changes for an Author run, what changed for the eval binding, and what waits for the owner; an entry at the top of the [architecture log](../../architecture/log.md). `okf_lint.py`: 2 bundles, 0 warnings, 0 failures. `skill_sync.py check`: 12 families, 0 drifted, exit 0 |
| AP98 | **Hand the owner the three things that are theirs:** `AP06`, `AP07` and `AP08`. | AP97 | D | — | Each is asked, by its id **Done 2026-12-19:** each was put to the owner by its id in this session's report, with nothing answered on the owner's behalf. Their answers are recorded where each row above says, when given. Answers the same day: `AP07` "Raised"; `AP06` "Not yet", so no eval version is cut and no live run starts; `AP08` "Not now". Also mentioned to the owner, not edited: the policy's "What has and hasn't been verified" block still says no code exists, and the readings in rows `AP84`, `AP86`, `AP87` and `AP90` are theirs to confirm |

**A standing step, after the foundation.** When a real run shows a broken contract, the contract table gets one rule and the rule gets one bad example, and the rule's id goes into ADR 0029's Compliance section (ADR 0029, rule 16). A failure that was the model's judgement goes to the evals, not to a check.

---

## Fix round 1 — the Stage 7 review of 2026-12-19

**Status: APPROVED, 2026-12-19, by the owner.** Asked "Do you approve fix round 1 as proposed?", the owner answered "Approve, with APF6". So `APF6` is in the round. Next: `sdd-implement`, on a new branch cut from `main`. Nothing below is started. Moving `AP06` after `APF8` was not asked, and stays the owner's call. **Built 2026-12-19:** `APF1` to `APF8` are done and green on a branch cut from `main` at `3b83941`, not yet committed; each row says what was seen.

**Trigger:** `sdd-replan` trigger (c), a review finding. The foundation went into `main` as `3b83941` (pull request 15). A Stage 7 review of `1ebe9a4` and `0811449`, run from [the review handoff](ldatm-author-port-review.handoff.md), reported six findings. Each was checked again against the code on `main` before this round was drafted. All six hold. Three are rated or routed differently from the review, and each row says why.

**What this round changes:** the task list only. No spec text, ADR, criterion, decision rule or policy row changes: every fix brings the code or the docs back to what the signed spec already says. So the round goes from approval straight to `sdd-implement`, not through `sdd-spec`.

**Where it runs:** a new branch cut from `main` at `3b83941`. The branch `author-aa60-attempts-5-6-record` is merged and is not reused. The hard limits above still hold. In particular, `author_observe_act.py` is not edited: finding 2 is fixed in the schema, not in the writer.

**For `AP06`:** `APF3` edits a file under the helpers' folder and `APF4` an adapter. The one eval version for the foundation is still uncut ("Not yet"), so cutting it after `APF8` covers this round too. Moving `AP06` after `APF8` is the owner's call.

| Id | Finding (review severity → this round's) | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------------------|------------------------------|---------|------|------|-----------|
| APF1 | 1 (High → **Medium**) | **A failed pause write is a runner fault.** In `src/runner.ts` and `src/stages/drive.ts`, `openAsk`'s write of `deferred-tool-use.json` can throw outside any `try`. A failure there returns `runner_error` with class `record_write`, as the runner's meta and session writes already do (`runner.ts`, the end of `runAuthorEnded`). The segment's usage goes back with the ending. `runner.ts` is serial | — | S | `DR-AP2`, AC-AP5.6, AC-AP6.10 | **Red first:** one story for each driver in `test/stage-author.test.ts`. A deferred ask is reached, then `deferred-tool-use.json` is a folder. Today each ends `gate_refused`, exit 2, with zero usage. After: `runner_error`, exit 1, an end row whose usage counts the turns that ran, and `author-meta.json`'s reason `no_progress: runner_error record_write`. Titled "ADR 0027 FF-27.3: …", as an ending of that function **Done 2026-12-19:** red on both stories: exit 2, end reason `gate_refused`, end usage `{"turns":0,"usd":0,"tool_calls":0}`, no meta reason. After, both pass: exit 1, `runner_error`, end-row turns of at least 1, and `no_progress: runner_error record_write`. Each driver's write now sits in a `try` that logs and returns `record_write` |
| APF2 | 1, the backstop | **The stage tells a refusal from a fault.** In `runAuthorStage` (`src/stages/author.ts`), a throw from the run *before* `admit` stays `gate_refused`, exit 2. A throw *after* `admit` has opened the events file becomes `runner_error`, exit 1, with no exit check. The comments in `author.ts` and `cli.ts` that say the runner throws only before its first model call are corrected. **A2:** this catch names the failure it handles, a driver throw after the segment started. Its end row's usage is zero, because the driver's figures are lost with the throw; `APF1` removes the one throw known today | APF1 | S | `DR-AP2`, AC-AP6.10 | **Red first:** a faked run that calls `admit` and then throws exits 2 as `gate_refused` today; after, exit 1 and `runner_error`. A faked run that throws before `admit` still exits 2 with no events file. **Trade-off:** benefit, any later throw after the start is labelled as a runner fault and the tally stops counting it as a contract refusal; cost, about five lines and two cases. Verdict: add **Done 2026-12-19:** red: the after-`admit` throw exited 2. After: exit 1, end row `runner_error` and `failed`, and the check asked for its entry side only; the before-`admit` throw exits 2 with no events file and no check. The comments in `author.ts` and `cli.ts` are corrected. One consequence the row's rule implies: an intake that `runAuthorEnded` reads after `admit` and finds without its stop-loss policies now ends exit 1, not 2 |
| APF3 | 2 (Medium, agreed) | **The `author-meta` kind takes the memory keys.** `schemas/author-meta.schema.json` gains `memory_write_failed` and `memory_skipped`, both strings. `author_observe_act.py` has written them since ask-on-screen Wave 6, and AC-AP6.9 asks for "the fields the six writers write today". `author.exit.meta_shape` stays at warn (ADR 0029, rule 7) | — | C | AC-AP6.9 | **Red first:** in `schema_check.py`'s selftest, titled "ADR 0029 FF-29.6: …", one `authored` meta carrying each key must pass. It fails before the keys are added. **Trade-off:** benefit, no false shape warning on a run whose memory write failed, so the warn-to-block decision isn't skewed; cost, two schema lines and two selftest lines. Verdict: add **Done 2026-12-19:** red: `selftest: FAIL (2 failures)`, "unexpected property 'memory_write_failed'" and "'memory_skipped'". After the two schema keys: `selftest: PASS` |
| APF4 | 3 (Low, agreed; **not tied to finding 1**) | **The scripted loop reports its usage on a caught throw.** In `src/adapters/scripted/loop.ts`, the catch in `run` reports the turns `play` had counted, not zero. Finding 1's throw is in the driver, after the loop has returned, so the two share no path. The check goes in the conformance suite, which AC-AP7.10 makes the place that holds every adapter to AC-AP7.6, so track A's adapters meet it too | — | P | AC-AP7.6, AC-AP7.10 | **Red first:** `test/support/conformance.ts` gains a line: a `trace` sink that throws on the second model turn must give an outcome with `usage.turns` of at least 1. The scripted adapter fails it today. FF-28.4 still passes for the scripted adapter, and each of the three broken adapters still fails. **Trade-off:** benefit, every later adapter is held to the usage rule on its fault path; cost, about three lines and one suite line. Verdict: add **Done 2026-12-19:** red: FF-28.4 for the scripted adapter failed with "sink fault: reported 0 turns after a throw on the second model turn". The loop now keeps its turn count outside `play`, and its catch reports it. Both FF-28.4 titles pass, so each broken adapter still fails, and `scripted-loop.test.ts` passes |
| APF5 | 4, 5, 6 (Low, agreed; 6 is wider) | **The records say what is true.** (a) The commit status stated inside the wave 8 commit: `ldatm-author-port.tasks.md`'s status line, the 2026-12-19 entry of `docs/architecture/log.md`, and the Author board's foundation record say "merged into `main` as `3b83941` (pull request 15)" and no longer state a commit's own status. (b) The Author board's events-file bullet says the Claude loop writes the card and the stage rows only (AC-AP5.10), and the scripted loop also writes tool calls, pauses and resumes. (c) The README's exit-codes paragraph says the `stage_ended` row always carries the reason code, and `failure_code` is in `author-meta.json` only when the app's runner wrote the failure. That leaves out a helper's `no_progress:` reason and the stage's own `entry_check_failed`, `exit_check_failed` and `check_unavailable`, which change no file (AC-AP6.8). The review named only the first of these | APF2 | D | AC-AP5.10, AC-AP6.8, AC-AP6.11 | Each sentence matches the code it describes. The README's exit-2 row no longer promises "No model call was made" for a fault that `APF2` now sends to exit 1. `okf_lint.py` exits 0 **Done 2026-12-19:** (a) the three records now say "merged into `main` as `3b83941` (pull request 15)". (b) The board's bullet says the Claude loop writes the card and stage rows only, and the scripted loop also writes tool calls, pauses and resumes. (c) The README says the reason code is always in the `stage_ended` row, and `failure_code` only when the runner wrote the failure, naming the helper's `no_progress:` and the stage's three codes, checked against `meta.ts` and both drivers. Exit 1's row names a record write and a throw after the segment starts; exit 2's row says such a fault exits 1. `okf_lint.py`: 0 warnings, 0 failures |
| APF6 | `AP96`'s finding 1 and 2 (ticked by the owner, 2026-12-19) | **Two titles that name no ADR.** `test/wire.test.ts`'s "FF-27.M1: …" becomes "ADR 0027 FF-27.M1: …", and the tally's selftest message "FF-27.M1: the tally raised …" gains "ADR 0027" | — | D | AC-AP9.1 | Both name their ADR. The `AP96` table is unchanged. **Trade-off:** benefit, AC-AP9.1 holds with no exception; cost, two strings. Verdict: add; the owner ticked it **Done 2026-12-19:** "ADR 0027 FF-27.M1: the tally's list of row types is the wire's ten" and "ADR 0027 FF-27.M1: the tally raised …". The Stage-4 record's two findings are marked closed |
| APF7 | — | **The `AP96` table, kept true.** The new titles of `APF1`, `APF3` and `APF4` extend FF-27.3, FF-29.6 and FF-28.4. Add them to the Stage-4 record's reconciliation | APF1, APF3, APF4 | D | AC-AP9.1 | Every new title names its id and ADR, and the table has no empty cell. No skipped test **Done 2026-12-19:** the FF-27.3, FF-28.4 and FF-29.6 rows name `APF1`, `APF4` and `APF3`; `APF4`'s line is in the suite both FF-28.4 titles run. App titles naming ADR 0027, 0028 or 0029 are now 29: 11, 11 and 7, counted with a search. A search for `.skip(`, `.todo(` or a skip option in the app's tests finds none |
| APF8 | — | **Round gate.** | APF1 to APF7 | — | AC-AP4.8 | `test_gate` exits 0, with the app's count up by the new tests and sixteen helpers. Typecheck exit 0; `cas_ap_check` 0 findings; `cas_guard_check` 0 errors; `skill_sync.py check` exit 0; `okf_lint.py` 0 warnings, 0 failures. `package.json` and the lock file are unchanged; `git diff --stat -M` shows no rename. The architecture log and the Author board record the round **Done 2026-12-19:** `test_gate`'s two parts exit 0: `selftests: PASS` for the sixteen helpers, and the app's tests 290 of 290 with no key (287 before, plus `APF1`'s two and `APF2`'s one), 0 skipped. Typecheck exit 0; `cas_ap_check` 0 findings, 1 info, in 73 files; `cas_guard_check` 0 errors, 0 warnings; `skill_sync.py check` 12 families, 0 drifted; `okf_lint.py` 0 warnings, 0 failures. `package.json` and `package-lock.json` show no diff, and `git diff --name-status -M` lists only modified files besides the new review handoff. The log's top entry and the Author board record the round. `AP06` is put to the owner by id |

**Not in this round, from the review's "found sound" list:** a check for CommonJS `require(…)` and for an events-file name built from pieces (FF-28.1, FF-27.1). `src/` is ESM only and has one events writer, so the benefit is low against the cost of extending the import reader. Verdict: not now.

**Order:** `APF1`, then `APF2`, which share `stage-author.test.ts` and the runner's paths. `APF3` (Python) and `APF4` (the adapter) may run beside them. `APF5` comes after `APF2`, because the README's exit-2 sentence depends on it. Then `APF6`, `APF7` and `APF8`.

---

## Stage-4 analyze (2026-12-19)

Read only. Nothing was changed by this pass.

### Baseline

Run by hand on 2026-12-19, on this Mac with Node 22.14.0. The API key was removed from each command's environment. No device was attached, and no simulator, Appium server, launcher or model was started.

| Command | Result |
|---|---|
| `npm --prefix tooling/ldatm-app test` | Exit 0. 219 tests: 219 pass, 0 fail, 0 skipped |
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | Exit 0. Fourteen helpers, each PASS |
| `python3 tooling/skill-sync/skill_sync.py check` (the binding's `check_gate`) | Exit 0. 12 families, 0 drifted |
| `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` | Exit 0. 2 bundles, 0 warnings, 0 failures |

**Re-run at `AP10`, 2026-12-19, before any code change,** on Node 22.14.0, with every API key and token variable unset and `CLAUDE_CONFIG_DIR` set to a fresh empty folder: the app's tier exited 0 with 219 of 219 passing, 0 skipped; the Python selftests exited 0 with fourteen helpers, each PASS.

The binding's `test_gate` is `<none>` today, so the first two rows are not a gate anyone runs: F1 makes them one. `git status` was the same before and after the test runs: they wrote only the ignored `dist/` folder.

### Grounding

Every existing path the plan names was probed on 2026-12-19, and each exists.

- **The app:** `src/cli.ts`, `runner.ts`, `api-error.ts`, `intake-agent.ts`, `meta.ts`, `tools.ts`, `tools-sdk.ts`, `plan-schema.ts`, `gate.ts`, `options.ts`, `helper-trace.ts`, `defer-probe.ts`; `prompts/`; `README.md`, `package.json`, `package-lock.json`; `test/runner.test.ts`, `api-error.test.ts`, `meta.test.ts`, `gate.test.ts`, `tools.test.ts`. The test folder holds 20 flat test files.
- **The helpers:** `schema_check.py`, `run_selftests.py`, `replay_runtime.py`, `intake_form.py`, `report_build.py`, `author_observe_act.py`, `author_stamp.py`, `author_views.py`, `author_carry.py`, `schemas/intake.schema.json`.
- **The owner's files and the mirror:** `.github/workflows/ldatm-selftests.yml`, `.sdd/binding.toml`, `docs/reference/claude-agent-sdk/typescript.md`.

**Vendor imports today,** read with a search of `src/`: five files import the Agent SDK (`runner.ts`, `options.ts`, `tools-sdk.ts`, `intake-agent.ts`, `defer-probe.ts`), which is the list of AC-AP4.1. Three files import `zod`, a schema library that is not a vendor package (spec §2). No file uses a dynamic `import()`.

**New paths,** which don't exist and are created by the task named: the four folders and their files under `tooling/ldatm-app/src/` (`AP40`, `AP50` to `AP52`, `AP66`, `AP80` to `AP84`), the new tests and `test/support/` and `test/fixtures/`, and under the helpers' folder `schemas/stage-contract.json`, `schemas/author-meta.schema.json`, `stage_contract.py` and `stage_tally.py`.

**APIs relied on, each read in the code this session:**

| What | Where |
|---|---|
| `runAuthor(args, ports): Promise<number>`, and `RunPorts` | `runner.ts:170`, `:89-99` |
| The `Ending` type the reason map covers, ten kinds | `runner.ts:101-111` |
| A read segment's two tools, `ask` and `read_answer` | `options.ts:66`, `runner.ts:606` |
| `callTool(name, input, ctx)`, which refuses an unknown name | `tools.ts:148`, `:172` |
| `finalize`'s fixed `--agent ldatm-app` | `tools.ts:164` |
| `writeFailure(runDir, reason)` | `meta.ts:5` |
| `apiErrorLine`, and the error code beside its text | `api-error.ts:27`, `runner.ts:402`, `:984-996` |
| The SDK's documented error codes | mirror `typescript.md`, `SDKAssistantMessageError`, retrieved 2026-12-09 |
| `--resume` refuses `--fixture-source` | `runner.ts:160` |
| The gate's list of author files, and its fixture rule | `gate.ts:117-125`, `:108-110` |
| `verify_seal(run_dir, ledger)` and `seal_manifest` | `replay_runtime.py:645`, `:462` |
| The schema checker's kinds and its selftest list | `schema_check.py:8`, `:424` |
| `HELPERS`, fourteen entries | `run_selftests.py:12-27` |
| The test script's one-level glob | `tooling/ldatm-app/package.json` |

**New dependencies:** none. No package is added, so no dependency raises an ADR.

**Two things the grounding couldn't settle,** each left to the task that meets it:

- Whether provisioning rewrites `intake.json` after the approved hash is taken. `author.entry.intake_approved` starts at warn for that reason (`CQ-AP6`).
- What a read segment ends as for the driver over the port. `AP84` reads `readSegment` (`runner.ts:606`) and follows it.

### Cross-check

| Check | Result |
|---|---|
| Every `AC-AP` criterion has a task | Yes: 71 criteria, each cited by at least one task row. AC-AP8.1 is met by the spec's own §8 and is read at `AP01` |
| Every fitness function of the three ADRs has exactly one task, and the plan's governance table names the same task | Yes: 26 ids (8, 9 and 9), each with one task, and the plan's table names the same task for each. FF-27.3's task `AP55` is extended by `AP88` |
| Every task maps to a criterion, a decision rule, or a docs step | Yes, apart from `AP97` and `AP98`, which are a docs step and a hand-over. Task ids are unique, and every dependency names a task that exists |
| Spec ↔ ADRs | The five amendments of spec §4.1 are the ones ADR 0028 and ADR 0029 name. The reason codes of `DR-AP3` are ADR 0029's rule 11 classes. The row types of spec §6.1 are ADR 0027's ten |
| Spec ↔ constitution | The plan's §9 finds no violation. Dependency direction is held by three import rules |
| References to files or APIs that don't exist | None found. The new paths are listed above |
| Zero-coverage requirements | None found |

**Findings, none CRITICAL.**

| # | Finding | Where it goes |
|---|---|---|
| 1 | `test_gate` is `<none>` today, so the Stage-4 rule "the test gate is green before implementation" has no gate to read. The baseline above was run by hand | `AP10` to `AP12` |
| 2 | The spec's FF-27.3 and FF-27.2 are first proven on the Claude path's faked runs, and on the scripted loop only in wave 7 | By design: plan §5. `AP88` and `AP90` close it |
| 3 | AC-AP1.5 is checked by a person | The checklist says so |
| 4 | Two drivers exist after wave 7 | Accepted by the owner (risk R3). Track A ends it |

**Open items for the owner after TASKS-OK (2026-12-19):** the policy table (`AP05`), which wasn't part of the acceptance question; the two files of F1 (`AP11`, `AP12`); one eval version (`AP06`); the usage limit (`AP07`); T9-d after the tally (`AP08`); and the three open picks (`AP09`). The nine `CQ` items were accepted as drafted with the spec, and the three ADRs were accepted by number.

### Reconciliation of the checks with the ADRs (`AP96`, 2026-12-19)

Read only, from the three Compliance sections and a search of the test titles. In the app's tests a title is the first argument of `test(…)`. The Python selftests have no test function: a case's title is its comment line, and each of its failure messages starts with the same ADR and id.

**ADR to title.** Each of the 26 ids has at least one title that names the id and its ADR.

| Id | Task | File | Title |
|---|---|---|---|
| FF-27.1 | AP53 | `test/import-rules.test.ts` | ADR 0027 FF-27.1: exactly one source file opens run-events.jsonl for writing, under src/adapters/events-file/ |
| FF-27.2 | AP54 | `test/stage-author.test.ts` | ADR 0027 FF-27.2: every row has the seven common fields, seq rises by one, each type is on the list with exactly its fields, and the card is first |
| FF-27.3 | AP55, AP88, APF1 | `test/stage-author.test.ts` | ADR 0027 FF-27.3: every started segment has an end row, in five faked endings on the Claude path: …; and ADR 0027 FF-27.3: every started segment has an end row, in the five endings as scripted stories through the port: …; and, from `APF1`, two titles "ADR 0027 FF-27.3: a deferred ask whose pause write fails ends runner_error, exit 1, with the segment's usage in its end row, …", on the Claude path and through the port |
| FF-27.4 | AP56 | `test/stage-author.test.ts` | ADR 0027 FF-27.4: with the events file unwritable, a faked run ends with the same outcome, the same exit code and the same other files, and the dropped count is above zero |
| FF-27.5 | AP89 | `test/stage-author.test.ts` | ADR 0027 FF-27.5: a secret-like string typed in an act call never appears in the events file; no tool_result row has a text field; a refused call's row has field names only |
| FF-27.6 | AP90 | `test/e2e-scripted.test.ts` | ADR 0027 FF-27.6: the story of FF-28.9 gives the rows of test/fixtures/events-golden.jsonl, apart from the times |
| FF-27.7 | AP57 | `test/events-writer.test.ts` | ADR 0027 FF-27.7: a second writer on the same file continues seq; after a torn last line it writes a newline first and counts one damaged row |
| FF-27.M1 | AP71 | `_ldatm/stage_tally.py`, selftest | ADR 0027 FF-27.M1 and ADR 0029 FF-29.M1: the events file's rows, and the exit check over each run; message "ADR 0027 FF-27.M1: the events columns" |
| FF-28.1 | AP41 | `test/import-rules.test.ts` | ADR 0028 FF-28.1: a vendor package is imported only under src/adapters/, apart from the five dated exceptions, and no exception is stale |
| FF-28.2 | AP42 | `test/import-rules.test.ts` | ADR 0028 FF-28.2: src/ports/ and src/wire/ import only each other and Node's own modules |
| FF-28.3 | AP43 | `test/import-rules.test.ts` | ADR 0028 FF-28.3: only src/cli.ts imports from src/adapters/, and src/stages/ imports no adapter and no vendor package |
| FF-28.4 | AP83, APF4 | `test/conformance.test.ts` | ADR 0028 FF-28.4: the conformance suite passes for the scripted adapter; and ADR 0028 FF-28.4: the conformance suite fails for each of three broken adapters: …. `APF4` adds no title: its sink-fault line is in `test/support/conformance.ts`, run by both titles |
| FF-28.5 | AP85 | `test/cli-loop.test.ts` | ADR 0028 FF-28.5: --loop scripted is refused without --fixture-source, with --resume, or with a model other than scripted; each exits 2 with zero spawns |
| FF-28.6 | AP44 | `test/packages.test.ts` | ADR 0028 FF-28.6: package.json lists exactly ADR 0021's two runtime packages, each an exact version, and the lock file is present |
| FF-28.7 | AP23 | `test/runner.test.ts` | ADR 0028 FF-28.7: the classifier and the clean stop: the recorded event is a usage limit, three near misses stay other, one model call, no author call after an intake fault |
| FF-28.8 | AP86 | `test/tools.test.ts` | ADR 0028 FF-28.8: finalize gets the loop's label: ldatm-app/scripted through the scripted loop, and exactly ldatm-app through the Claude loop |
| FF-28.9 | AP87 | `test/e2e-scripted.test.ts` | ADR 0028 FF-28.9: one scripted run goes end to end through the stage function, the port, the dispatcher, the events writer and the real checker: …; and ADR 0028 FF-28.9: the same story with the script left out by the fake finalize ends failed with exit_check_failed |
| FF-29.1 | AP63 | `_ldatm/stage_contract.py`, selftest | ADR 0029 FF-29.1: every applied rule has a good example that passes and a bad example it refuses |
| FF-29.2 | AP64 | `_ldatm/stage_contract.py`, selftest | ADR 0029 FF-29.2: all five stages have both lists, and each boundary's two sides name the same file and kind |
| FF-29.3 | AP67 | `test/stage-author.test.ts` | ADR 0029 FF-29.3: a blocking entry rule that fails makes no model call and no device call, ends failed with entry_check_failed and exit 2, and names the rule in both stage rows; … |
| FF-29.4 | AP68 | `test/stage-author.test.ts` | ADR 0029 FF-29.4: a blocking exit rule that fails gives failed with exit_check_failed and exit 3, whatever the loop reported, and every other file in the run folder has the same hash before and after |
| FF-29.5 | AP69 | `test/wire.test.ts` | ADR 0029 FF-29.5: the codes, classes, outcomes and prefixes in reasons.ts equal the contract table's, and every ending maps to exactly one code |
| FF-29.6 | AP61, APF3 | `_ldatm/schema_check.py`, selftest | ADR 0029 FF-29.6: the author-meta kind takes each of the four statuses, and refuses an unknown status and a wrong type; and, from `APF3`, the message "ADR 0029 FF-29.6: an authored author-meta with {key} was refused", for `memory_write_failed` and `memory_skipped` |
| FF-29.7 | AP66 | `test/contract.test.ts` | Four titles, each starting "ADR 0029 FF-29.7:": the spawn with no shell; a spawn error, a timeout and output that isn't the answer; the real checker on an example folder; an unavailable checker on entry and on exit |
| FF-29.8 | AP65 | `_ldatm/stage_contract.py`, selftest | ADR 0029 FF-29.8: resume mode takes a valid pause state, refuses author output with no pause state, and a fresh start on a used folder warns |
| FF-29.M1 | AP72 | `_ldatm/stage_tally.py`, selftest | ADR 0027 FF-27.M1 and ADR 0029 FF-29.M1: the events file's rows, and the exit check over each run; messages "ADR 0029 FF-29.M1: …" |

Each id's task row records the bad example it was seen failing on (AC-AP9.2).

**Title to ADR.** 26 app test titles name ADR 0027, 0028 or 0029: 8, 11 and 7. Each names an id that is in that ADR's Compliance table. Fix round 1 adds three ADR 0027 titles, two from `APF1` and one renamed by `APF6`: 29 titles, 11, 11 and 7, each still naming an id in its ADR. The other ADR named in a title is ADR 0026, in 18 titles in `intake.test.ts` and `runner.test.ts`. Eleven of them also name a part of it, Decision 1 to 3 or AC-26.1 to AC-26.8, and each of those is in ADR 0026; the other seven name the ADR alone. ADR 0026 is outside this foundation, and its checks have no `FF-` ids. The FF-28.6 title names ADR 0021 for its two runtime packages, which ADR 0021 lists.

**No skipped test.** A search of `tooling/ldatm-app/test/`, `src/` and the helpers' Python files for `.skip(`, `.todo(`, a `skip` or `todo` option, `unittest.skip`, `pytest.mark.skip` or `xfail` finds none. The run of `test_gate` at the end of wave 8 reports 0 skipped.

**Three things seen, none blocking, left for the owner** (wave 8 makes no code change):

| # | What | Where |
|---|---|---|
| 1 | One app test title names an id and not its ADR: "FF-27.M1: the tally's list of row types is the wire's ten". It is a cross-check beside FF-27.M1, whose own case in the tally's selftest names ADR 0027. AC-AP9.1 asks every fitness function's title to name its ADR; adding "ADR 0027" to this title would close it. **Closed by `APF6`, 2026-12-19** | `test/wire.test.ts` |
| 2 | One failure message in the tally's selftest, "FF-27.M1: the tally raised …", has no ADR; the case's other messages do. **Closed by `APF6`, 2026-12-19** | `_ldatm/stage_tally.py` |
| 3 | The run viewer's tests skip one case when `node` isn't on the path (`@unittest.skipUnless`, from commit `d8fdd80`). Those tests are outside `test_gate` and CI, and the case predates this foundation | `viewer/test_build_viewer.py` |

### Follow-ups seen in passing, not part of this list

| What | Where |
|---|---|
| The helper trace leaves out a typed value only in the `--text=` form, not as a separate `--text <value>` pair | `helper-trace.ts:41` |
| The architecture index's summary line stops at ADR 0023, and one entry has its date twice | `docs/architecture/index.md` |
| The booted simulator's screen and control ports answer on this Mac's network address, with the firewall off. The guard is the owner's choice, before any gate-1 subject runs | The handoff's flag |
