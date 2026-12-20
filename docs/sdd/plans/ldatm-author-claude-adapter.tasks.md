---
type: plan
title: 'Tasks: track A, step 1 — the Claude loop behind the port, in seven waves'
description: >-
  Atomic tasks for the plan ldatm-author-claude-adapter (PLAN-OK 2026-12-20).
  Owner gates first. Then seven waves: the parity record against today's
  code, the port's draft changes, the Claude adapter beside the runner, one
  driver with runner.ts deleted, the move into the adapter folder, the run
  viewer on the events file, and the close. Each task has file-level
  touchpoints, dependencies, a lane, its EARS criteria and a pass/fail check
  that is seen failing first. Includes the Stage-4 analyze record.
  TASKS-OK 2026-12-20.
tags: [sdd, tasks, mobile-test-automation, ldatm, author, agent-sdk, ports-and-adapters, track-a]
---

# Tasks: track A, step 1 — the Claude loop behind the port

**Status:** **TASKS-OK — 2026-12-20, by the owner.** Asked "Do you accept the task list (TASKS-OK)?", the owner answered "Accept the tasks". Agent-drafted the same day from [the plan](ldatm-author-claude-adapter.plan.md), PLAN-OK 2026-12-20, and [the spec](../specs/ldatm-author-claude-adapter.spec.md), SPEC-OK 2026-12-20. Waves 1 to 7 (`CA10` to `CA74`) are done, 2026-12-20, uncommitted on the branch `spec-track-a-claude-loop`. `CA04` to `CA08` are answered. `CA09` is answered "After the merge (Recommended)" and stays open until the owner cuts the version. The open readings are listed under "Wave 7 (2026-12-20)" below.

**Ids:** `CA01` to `CA09` are the owner's gates. `CA1x` to `CA7x` are waves 1 to 7. A task whose name starts with an `FF-` id is that fitness function's one task. Fix rounds after the Stage 7 review are appended below wave 7 as `CAF1` onward.

**How a check is trusted.** Every check is written first and seen failing: against the code before the change, or on the bad example its row names. "Red first" says which. Then the code makes it pass.

**Paths** are relative to `tooling/ldatm-app/` unless they start with `docs/`, `.sdd/`, `.claude/`, `.cursor/` or `~`.

---

## Hard limits

- **No new package.** `package.json`'s `dependencies` and `devDependencies`, and the lock file, are unchanged at every gate.
- **What the eval binding names doesn't change, apart from `tools-sdk.ts`.** `src/tools.ts`, `src/plan-schema.ts` and `prompts/*` have an empty diff at every gate. `src/tools-sdk.ts` changes only by `CA32` and moves only by `CA50`, and the text a model reads from a tool doesn't change (the parity record holds it).
- **No helper changes.** Nothing under `tooling/ldatm-skills-bundle/` is edited, so the helpers start no eval version.
- **No assertion changes** in an existing test (AC-CA1.2). A test may change its entry point, an import path, or a name that moved, and the row that changes it says so.
- **The test files of the plan's §2.4 are append-only** for new tests until `CA74`, so the parity record's keys don't shift.
- **The parity file is recorded once,** in `CA13`. It is re-recorded only on the owner's yes after `CA04`.
- **Nothing from a run enters this repository.** Fixtures are written by hand. The parity file is recorded from faked runs in temporary folders.
- **No live run.** No task starts a model, a simulator, Appium or the launcher. `defer-probe` and the intake-only command are not run against a model.
- **No `.env` file is read through a shell,** and no task prints a secret or puts one on argv.
- **The owner's files:** the subjects workspace's `.eval/binding.toml`, `.sdd/binding.toml`, the CI workflow, the permission policies, and ADR text. A task changes one only on the owner's word for that change.
- **Not touched:** `tooling/ldatm-app/prototype/` and `.claude/launch.json`.
- **Three strikes.** A task that fails three times stops and routes to `sdd-replan`. So does a task that can't be done as written: the spec's text is signed and is not edited.
- **Commits only when the owner asks.**

---

## Checklist (criteria are measurable)

| Criterion | Measurable? | How |
|---|---|---|
| AC-CA1.1 to AC-CA1.5 | Yes | The parity record over every run the tests make; the existing tests through the new entry; the events rows read back |
| AC-CA2.1 to AC-CA2.3 | Yes | Three source-reading tests (FF-28.1, FF-28.10, FF-28.11) |
| AC-CA2.4 | Yes | `git diff --stat` on the three paths is empty at each gate |
| AC-CA2.5 | Yes, by reading | The task list's `CA05` row and the change's description name the two lines |
| AC-CA3.1 to AC-CA3.10 | Yes | `test/claude-loop.test.ts` with a faked `query()`; DR-CA1 row by row (FF-28.13) |
| AC-CA4.1, AC-CA4.2 | Yes | The conformance suite over the Claude adapter and its three broken wrappers (FF-28.4, FF-28.12) |
| AC-CA4.3 | Yes | A source-reading test: no `DRAFT` mark in `src/ports/`; ADR 0028's note, by reading |
| AC-CA5.1 to AC-CA5.3 | Yes | Model rows read back from a faked run |
| AC-CA6.1, AC-CA6.2 | Yes | `options.test.ts`, `tools-sdk.test.ts` and `read.test.ts` pass with import changes only; a deep-equal of the options |
| AC-CA7.1 to AC-CA7.3 | Yes | `drive.test.ts` with a faked intake seam; the parity record |
| AC-CA8.1 | Yes | Each command's refusal with no arguments gives today's exit code; the README, by reading |
| AC-CA9.1 to AC-CA9.4 | Yes | A search of test titles for each new `FF-` id; the gate at each wave; the package test |
| AC-CA10.1 to AC-CA10.7 | Yes | `viewer/test_build_viewer.py` cases; `skill_sync.py check` |

**Checked by a person, not a test:** that the parity file is a fair record of today (`CA04`), and that the owner's files change only on the owner's word.

---

## Owner gates (no code)

| Id | Gate | When | Status |
|----|------|------|--------|
| CA01 | SPEC-OK | Before anything | **Done 2026-12-20:** "Accept the spec" |
| CA02 | PLAN-OK | Before the task list | **Done 2026-12-20:** "Accept the plan" |
| CA03 | TASKS-OK | Before wave 1 | **Done 2026-12-20:** "Accept the tasks" |
| CA04 | Review the parity file once: its keys per test file, and one or two runs' contents | After `CA15`, before wave 2 | **Done 2026-12-20:** asked "CA04: do you accept the parity file as the record of today's runner?", with the twelve unrecorded `stage-author.test.ts` runs and the unreached runner lines beside it, the owner answered "Accept the record". The parity file stays as recorded in `CA13`; the twelve runs stay unrecorded; the answer named no unreached line for a test |
| CA05 | Update lines 15 and 16 of `~/Documents/LDATm-subjects/.eval/binding.toml`: `tooling/ldatm-app/src/tools-sdk.ts` becomes `tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts` in `prompt_files` and in `version_files` | With `CA50`, in the same change | **Done 2026-12-20:** asked "How should those two lines be updated?" with both lines' text as it was and as it would be, the owner answered "Edit both lines for me". Only the `tools-sdk.ts` entry changed, on line 15 (`prompt_files`) and line 16 (`version_files`): `"tooling/ldatm-app/src/tools-sdk.ts"` became `"tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts"`. `diff` shows lines 15 and 16 only, and the file still parses. The change's description must name these two lines (AC-CA2.5) |
| CA06 | Change the `guard-probe` command's path in `docs/sdd/plans/ldatm-author-agent.permission-policy.md` and `ldatm-author-intent-binding.permission-policy.md` | With `CA50` | **Done 2026-12-20:** asked "How should the two lines be updated?" with both lines' text as it was and as it would be, the owner answered "Edit both lines for me". `ldatm-author-agent.permission-policy.md` line 77: `node tooling/ldatm-app/dist/src/guard-probe.js` became `node tooling/ldatm-app/dist/src/adapters/claude-sdk/guard-probe.js`. `ldatm-author-intent-binding.permission-policy.md` line 68: `` (`src/guard-probe.ts`, task `IB30`) `` became `` (`src/adapters/claude-sdk/guard-probe.ts`, task `IB30`) ``. The rest of each line is unchanged. That policy's five dated probe records (lines 79, 127, 154, 193, 237) keep the old path, as AC-CA8.1 keeps dated records |
| CA07 | Optional: chain `python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` into `test_gate` in `.sdd/binding.toml` (`CQ-CA8`). The exact text is offered at `CA66` | Wave 6 | **Done 2026-12-20:** asked "CA07: should the viewer's tests join test_gate in .sdd/binding.toml?" with line 9 as it was and the same line with ` && python3 -B tooling/ldatm-app/viewer/test_build_viewer.py` at its end, the owner answered "Add it to test_gate". Only line 9 changed: the chain now ends `npm --prefix tooling/ldatm-app test && python3 -B tooling/ldatm-app/viewer/test_build_viewer.py`, and the file still parses. The question said the viewer had 36 tests; it has 33 (26 before wave 6, 7 added). The comment on line 3, which names the two parts of `test_gate`, is unchanged, since the answer covered line 9 |
| CA08 | Accept ADR 0028's dated note (spec §4.1). The text is offered at `CA71` | Wave 7 | **Done 2026-12-20:** asked "CA08: do you accept this dated note for ADR 0028, to go under its Status?" with the note's full text, the owner answered "Accept the note". The note is under ADR 0028's Status, word for word as asked ("Wave 7" below), headed "Amendment note — 2026-12-20". Nothing else in the ADR changed |
| CA09 | Cut one eval version, since `version_files` changed | After `CA74` | **Answered 2026-12-20:** asked "CA09: when should the one eval version be cut?", with why the timing matters (the binding names the new path; `agent_repo` is the main checkout, which has the old path until the merge; the branch isn't committed), the owner answered "After the merge (Recommended)". No version is cut now; the owner cuts it at `main`'s merge commit, and the next live run of the Claude adapter is made from that commit. `eval_ledger.py` was not run. Open until the owner cuts it |

---

## Wave 1 — the parity record, against today's code

Lane `P`. Nothing in `src/` changes.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| CA10 | **Baseline.** Run `test_gate` with no key, the viewer's tests, the typecheck and both `cas` checkers on the branch's base. Run `guard-probe` (offline), and `defer-probe` and the intake-only command with no arguments, which refuse before any model call (`--model` is required), and record the three exit codes. Record the counts in the Stage-4 record. | CA03 | P | AC-CA9.3 | All exit 0. If `main` has moved since `0ed93bc`, the record says so and the counts are the new ones **Done 2026-12-20:** `main` hasn't moved; the counts equal the Stage-4 record's (sixteen helpers, 290 of 290, viewer 26 OK). `guard-probe` exits 0, `defer-probe` and the intake-only command exit 2 with their usage line |
| CA11 | **`test/support/claude-run.ts`**: `runClaude` and `runClaudeEnded`, with the signatures of `runAuthor` and `runAuthorEnded`, calling them. | CA10 | P | AC-CA1.2 | Typecheck exits 0. No test calls it yet **Done 2026-12-20:** typecheck exit 0; no test called it |
| CA12 | **Entry points.** In the test files of the plan's §2.4, calls of `runAuthor` and `runAuthorEnded` go to `runClaude` and `runClaudeEnded`. Other imports of `runner.js` stay until `CA45`. | CA11 | P | AC-CA1.2 | Same count, all pass. `git diff` on each file shows only import lines and call names **Done 2026-12-20:** four files call the runner's entries: `runner.test.ts` (2 calls), `stage-author.test.ts` (2), `tools.test.ts` (1), `drive.test.ts` (1). Their diff is import lines and call names only; 290 of 290. The other §2.4 files import other names from `runner.js` and make no run through its entries, so they don't change here |
| CA13 | **The parity recorder**, in `claude-run.ts` and in `test/support/world.ts`'s `call`: for each run, `author-meta.json`, `agent-session.json`, `pause-state.json`, `deferred-tool-use.json`, `helper-calls.jsonl`, the helper calls in order with their arguments, and the text of each tool result handed to the model; times, durations and temporary paths normalized. Keyed by test file and the run's order in it. `LDATM_PARITY=record` writes `test/fixtures/claude-parity.json`; otherwise it compares. At the end of each test file's process it fails when a key of that file wasn't compared. | CA12 | P | AC-CA1.3, AC-CA9.2 | **Red first:** compare mode with an empty parity file fails every recorded test. Recorded, then compared: all pass. A copy of the parity file with one helper argument changed fails the run that made it **Done 2026-12-20:** with an empty file, 64 tests fail, each on a missing key. Recorded once: 107 runs from four test files, 344 KB; a second recording was byte-identical. Compared: 290 of 290. One helper argument changed fails `runner.test.ts#5` only; a key no test makes fails its file's end check. Two readings, for `CA04`: the tool texts and the PreToolUse decisions are traced by wrapping the query's tools and hooks inside `claude-run.ts`, which covers `world.ts`'s `call` and `runner.test.ts`'s own, so `world.ts` is unchanged; and `runClaude` calls `runAuthorEnded` and returns its exit, as `runAuthor` does, so each record holds the ending |
| CA14 | **`test/claude-parity.test.ts`**: the parity file parses, every test file it names exists, and no key is duplicated. | CA13 | P | AC-CA1.3 | **Red first:** a parity file naming a missing test file fails **Done 2026-12-20:** a copy naming `gone.test.ts` failed; the real file passes. It also checks that each named file still imports `claude-run.ts` and that its runs are numbered 1 to n, with a second test over hand-written bad examples |
| CA15 | **Wave gate, and what isn't recorded.** `test_gate` green. Then run the suite once with `--experimental-test-coverage` (Node's own, no package) and list the lines of `dist/src/runner.js` that no test reaches, as the plan's §8 asks. The list goes to the owner with `CA04`. | CA14 | P | AC-CA9.3 | Gate exits 0. The list is in the Stage-4 record, each line with what it does **Done 2026-12-20:** `test_gate` exit 0 (sixteen helpers, 292 of 292); viewer 26 OK; typecheck 0; `cas_ap_check` 0 findings (a second info, on `claude-run.ts`'s option spread); `cas_guard_check` 0 and 0; `skill_sync` 0. The list is below, under "Wave 1" |

---

## Wave 2 — the port's draft changes

Lane `T`. The scripted adapter, the suite and the parity record stay green.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| CA20 | **`src/ports/author-loop.ts`**: `usage.usdMissing?`, `logRef?`, `open.callId?`, `open.callName?` (plan §3.1). | CA04 | T | AC-CA1.4, AC-CA3.3, AC-CA3.8 | **Red first:** a test that builds an outcome and a token with the new fields doesn't compile before. Then the tier is green **Done 2026-12-20:** the first test of the new `test/ports.test.ts` failed to compile with five errors; with the fields, 293 of 293 |
| CA21 | **`src/ports/tool-dispatcher.ts`**: `askState`, `AskReading`, `ToolResult.helper`, `HelperResult` (plan §3.2). **`test/ports.test.ts`**: each copy is the same type as its original in `tools.ts`. | CA20 | T | AC-CA6.1 | **Red first:** with one field of `AskReading` changed, `test/ports.test.ts` doesn't compile **Done 2026-12-20:** `detail` made a number fails to compile, and so does an extra optional field on `HelperResult`'s `fixturePlan`. `askState` is a required member, as §3.2 has it, so two hand-built dispatchers gain one member each and no assertion: `test/support/conformance.ts`'s dispatcher and the tools literal in `test/scripted-loop.test.ts`, each with an `askState` that rejects, since neither loop has an ask gate |
| CA22 | **`src/stages/dispatcher.ts`**: `askState` reads the ask once per call id; a later `call` with that id reuses it; `helper` is filled for every handled call. The scripted path doesn't read it. | CA21 | T | AC-CA1.3 | **Red first:** a test with counted helper spawns: `askState` then `call` for one id spawns `ask-status` once, and fails before. Scripted runs and the golden events file are unchanged **Done 2026-12-20:** three tests appended to `test/dispatcher.test.ts`, which didn't compile before. The dispatcher keeps the reading per call id and hands it to the handler as a fourth argument; `drive.ts`'s handler uses it in place of its own read, so the Claude path will spawn `ask-status` twice per allowed ask, as today, and the scripted path, which never calls `askState`, is unchanged. With no reader, `askState` rejects, so a gate that asks fails closed. 297 of 297; parity, FF-28.9 and FF-27.6 green |
| CA23 | **`src/ports/intake-agent.ts`**: the `IntakeAgent` type (plan §3.3). | CA20 | T | AC-CA7.3 | Typecheck exits 0. FF-28.2 still passes **Done 2026-12-20:** typecheck exit 0; FF-28.2 passes |
| CA24 | **FF-28.11, vendor words.** `VENDOR_WORDS` in `src/wire/limits.ts` (DR-CA2); the rule in `test/import-rules.test.ts`, with the one listed reader in `drive.ts`. Title: "ADR 0028 FF-28.11: …". | CA20 | T | AC-CA2.3, AC-CA9.1 | **Red first:** a made-up `stages/made-up.ts` holding `deferred_tool_use` fails the rule. The real tree passes **Done 2026-12-20:** the test didn't compile before `VENDOR_WORDS`; then every bad example fails and the real tree passes. The listed reader is `prepareResume` (`VENDOR_WORD_READERS`); without it, its read of `pause-state.json`'s `session_id` is found. A reading for the owner: `session_id` counts when read or declared, not as the key of `agent-session.json`, the app's own record, which `drive.ts`'s `record` writes. `PARITY_FILE` moved to `limits.ts`, as plan §2.1 says, and `claude-run.ts` and `claude-parity.test.ts` read it there |
| CA25 | **Wave gate.** | CA21–CA24 | T | AC-CA9.3 | `test_gate`, typecheck and both checkers exit 0. Parity compares green **Done 2026-12-20:** `test_gate` exit 0 (sixteen helpers, 298 of 298, 0 skipped); typecheck 0; `cas_ap_check` 0 findings, 2 info; `cas_guard_check` 0 and 0; viewer 26 OK; `skill_sync` 0. The parity file is byte-for-byte as recorded; no protected file changed |

---

## Wave 3 — the Claude adapter, beside the runner

Lane `A`. `runner.ts` is not changed, so today's path still runs and the parity record still compares it.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| CA30 | **`src/adapters/claude-sdk/stream.ts`**: `liveQuery`, `loopEvents`, `sdkResult`, `LoopEvent`, `QueryFn`, `QueryInput`, `TimerFn`, copied from `runner.ts`. The copy in `runner.ts` goes at `CA45`. | CA25 | A | AC-CA3.6 | The existing `loopEvents` cases, run in `test/claude-loop.test.ts` against the copy, pass **Done 2026-12-20:** `test/claude-loop.test.ts` didn't compile before `stream.ts`; then runner.test.ts's two `loopEvents` cases, copied unchanged, pass against the copy. `sdkResult` and `DeferredToolUse` are exported from the copy; `runner.ts` is unchanged |
| CA31 | **`src/adapters/claude-sdk/resume.ts`**: the recall and read prompts (copied); the opaque part written and read; DR-CA3's reading of a bare id. | CA25 | A | AC-CA3.4, AC-CA3.5 | **Red first:** an unreadable opaque, a bare id and a labelled id each have a test that fails against a stub **Done 2026-12-20:** three tests failed against a stub, then pass. `writeOpaque` and `readOpaque` (a session id: letters, digits, `_` and `-`, at most 256); `readPauseSession(value, labels)` for DR-CA3, longest label first; the recall and read prompts are copied and give `runner.ts`'s text for the same id |
| CA32 | **`src/tools-sdk.ts`**: `ToolHost.call`, used in place of `callTool(name, args, host.ctx)` when given; `ctx` optional only then. `askDeferGate` unchanged. | CA22 | A | AC-CA6.1, AC-CA1.3 | **Red first:** a host with `call` and no `ctx` fails before. `tools-sdk.test.ts` and `read.test.ts` pass unchanged. Parity, tool texts included, green **Done 2026-12-20:** the two new tests in `test/claude-loop.test.ts` didn't compile before. `ToolHost` is a union: `ctx` with no `call`, or `call` with no `ctx`. `onRefused` also gets the refused call's input and is awaited, so a host can list the call through a dispatcher (plan §3.2). `askDeferGate` and every text are unchanged; `tools-sdk.test.ts` and `read.test.ts` pass unchanged; 305 of 305 and parity green |
| CA33 | **`src/adapters/claude-sdk/loop.ts`**: `claudeLoop(deps)`, the three starts, options from `authorOptions` and `readOptions` with the segment's caps, the ask gate's reader from `tools.askState`, the time cap, the abort, spend from the result or the transcript, `usdMissing`, `logRef`. Label `ldatm-app`, capabilities as AC-CA3.10. | CA30–CA32 | A | AC-CA3.1–AC-CA3.10 | **Red first:** `test/claude-loop.test.ts` is written against a `claudeLoop` that throws, and fails **Done 2026-12-20:** ten tests failed against a stub that throws, then pass: AC-CA3.1 to AC-CA3.4, AC-CA3.7 to AC-CA3.10, the gate's id reused by the call, and AC-CA6.1's deep-equal against `authorOptions` and `readOptions` for a first, a resume and a read start. The ask gate is `askDeferGate` reading `tools.askState(input, toolUseID)`. Readings 1 to 6 below go to the owner |
| CA34 | **FF-28.13, DR-CA1 row by row**, in `test/claude-loop.test.ts`: each row's faked result gives the row's outcome, and `fromOutcome` gives the row's ending. Title: "ADR 0028 FF-28.13: …". | CA33 | A | AC-CA3.6, AC-CA9.1 | **Red first:** with one row's mapping swapped in a test copy of the table, the test fails **Done 2026-12-20:** the test didn't compile until `drive.ts` exported `fromOutcome` (one word, no behaviour change). Fifteen rows, through the adapter and `fromOutcome`; a copy with two rows' outcomes swapped fails on exactly those two |
| CA35 | **Model rows.** The adapter hands the sink a `model_turn` per text block and a `thinking` per thinking block, with part, turn and stop reason; no tool input. | CA33 | A | AC-CA5.1–AC-CA5.3 | **Red first:** rows read back from a faked run, against a loop that writes none. Typed text appears as `[typed]`; a tool input planted in a message is not in any model row **Done 2026-12-20:** two tests failed against the loop of `CA33`, then pass. `loopEvents` yields a `words` event per assistant message (its text and thinking blocks, its stop reason, and the text its `act` calls type); the copied `CA30` cases still pass. The adapter holds a turn's rows until the turn ends, because the SDK streams a turn's text before the `act` that types it |
| CA36 | **FF-28.12, the suite over the Claude adapter.** `test/support/claude-scenarios.ts` gives a faked `query()` per scenario; `test/conformance.test.ts` runs the suite and the three broken wrappers over the Claude adapter. Title: "ADR 0028 FF-28.12: …". | CA33, CA35 | A | AC-CA4.1, AC-CA4.2 | **Red first:** with no scenario for `read`, the suite fails. Then it passes, and each broken wrapper fails it **Done 2026-12-20:** with the `finish` play in place of `read`, the suite reports `read: the first segment ended finalized, not paused`; with the eight plays it returns no problem; each broken wrapper fails it on its own line. The conformance dispatcher's `askState` now answers (no answer in the first segment, an answer later) instead of rejecting; the scripted loop never calls it, and FF-28.4 is unchanged. The fake runs the ask gate and leaves out the closed-set guards, so the dispatcher's allowed set is what the suite reaches |
| CA37 | **Wave gate.** | CA34–CA36 | A | AC-CA9.3 | As `CA25` **Done 2026-12-20:** `test_gate` exit 0 (sixteen helpers, 320 of 320, 0 skipped, 0 todo); typecheck 0; `cas_ap_check` 0 findings, 4 info (two new, on the adapter's option spread and `stream.ts`'s copy of `liveQuery`); `cas_guard_check` 0 and 0; viewer 26 OK; `skill_sync` 0. The parity file's sha256 is the one taken before wave 3; `runner.ts`, `tools.ts`, `plan-schema.ts`, `prompts/`, `package.json` and the lock file are unchanged |

---

## Wave 4 — one driver

Lane `D`. The riskiest wave. A parity difference is fixed in the driver, never in the record.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| CA40 | **`src/args.ts`, `src/exec.ts`, `src/prompts.ts`**: `parseAuthorArgs`, `AuthorArgs`, `defaultExecFile` and the prompt paths, out of `runner.ts`, which imports them. | CA37 | D | AC-CA1.1 | Parity green; tier green **Done 2026-12-20:** `args.ts`, `exec.ts` and `prompts.ts` hold the runner's code unchanged; `runner.ts` imported and re-exported them until `CA45`. 320 of 320, the parity file unchanged |
| CA41 | **`src/adapters/claude-sdk/intake.ts`**: the intake seam over `runIntake`, returning the report; `runIntake`'s `outFile` becomes optional, so the intake-only command and `intake.test.ts` keep writing it. | CA37 | D | AC-CA7.3 | **Red first:** a seam test that expects a returned report and no file written. `intake.test.ts` passes unchanged **Done 2026-12-20:** the seam test (`intake.test.ts`, appended) failed to compile with no `claudeIntake`, then passes: a `rate_limit` intake returns its report, usage and fault, and writes no `intake-report.json`; the driver writes it. `outFile` is optional; the existing intake tests pass unchanged. The seam doesn't read the segment's caps, sink or signal yet: today's intake has its own caps and abort, and writes no model rows. 321 of 321 |
| CA42 | **`src/stages/drive.ts`**: the plan's §3.4, line by line: the intake seam with its fault and budget endings, `userPrompt` as the first message, the system prompt, fixture acts and plans, `spend_missing`, `logRef` as the record's `session_id`, DR-CA3 in `prepareResume`, `callId` and `callName` to `ask-open`, `failureReason` widened where parity shows it. | CA40, CA41 | D | AC-CA1.4, AC-CA3.5, AC-CA3.7, AC-CA7.1–AC-CA7.3 | **Red first:** new cases in `test/drive.test.ts` (an intake fault gives exit 4; no budget gives `stop_loss_usd`; a bare `session_id` resumes; `logRef` is recorded) fail before **Done 2026-12-20:** four tests appended to `drive.test.ts` failed to compile against the wave 1 driver ("'intake' does not exist in type 'DriveInput'", "'pauses' does not exist"), then pass. The driver takes in §3.4: the intake seam (a fault ends exit 4, `api_stop`; no budget left ends exit 3, `stop_loss_usd: intake left no budget (…)`), `userPrompt` as the first message, `logRef` as `session_id`, `spend_missing`, fixture acts and plans, DR-CA3 through `PauseRules`, `callId` and `callName` to `ask-open`, a late call answered exit 2 with no handler, a read ending `unavailable` not sent, and the owner's resume spend (`max(usd, earlier)` for a `reported` loop). The refusal log says "model call" on the Claude path and "loop call" on the scripted one (`callsModel`). One assertion changed, a reading: FF-28.11's snapshot of what `drive.ts` holds without its listed reader gains `deferred_tool_use`, which DR-CA2 sanctions in `prepareResume`. 325 of 325 |
| CA43 | **`src/adapters/claude-sdk/card.ts`** (from `legacy-run.ts`); **`src/cli.ts`** builds the Claude adapter, the intake seam and `drive()`, and exports the builder that `claude-run.ts` uses; **`claude-run.ts`** switches to it, mapping `RunPorts`. | CA42 | D | AC-CA1.1, AC-CA1.5 | The tier through the new composition **Done 2026-12-20:** `card.ts` holds `claudeCard`, `CLAUDE_LOOP_LABEL` and `CLAUDE_LOOP_NAME`. `cli.ts` exports `RunPorts` and `claudeRun(args, ports, rows)`: the Claude loop, the intake seam (unless `--no-intake`) and `drive()` with today's prompt, caps and helpers, pauses `{labels, unlabelled: true, recall: mcp__ldatm__ask, gated: true}`. `main()` and `claude-run.ts` (`claudeRun(…).run(admit ?? allow, signal)`) go through it. `intake-agent.ts`, `defer-probe.ts` and `intake-cli.ts` read the stream and the recall prompt through `cli.ts` re-exports until `CA50`, since FF-28.3 lets no flat file but `cli.ts` import an adapter |
| CA44 | **Parity.** Every recorded run compares equal through the new composition. | CA43 | D | AC-CA1.1, AC-CA1.3 | Parity green with no change to the parity file. A difference that can't be fixed within the spec routes to `sdd-replan` **Done 2026-12-20:** all 107 runs compare equal; sha256 `d1276bb…c9d540` unchanged. **The owner's seventh draft change:** asked "Add `open.input` to the port's resume token as a seventh draft change?", the owner answered "Add open.input". `ResumeToken.open.input` is added, after a red `ports.test.ts` case that failed to compile without it. The adapter fills it from `deferred_tool_use.input` for a call its gate didn't read through the dispatcher; a call the gate read is the dispatcher's already, so `CA33`'s token stays as asserted. The port has seven draft changes, where the plan has six. There is no extra `ask-status` spawn, the fakes are unchanged, and so is the parity file. Fixed in the driver: the run's helper signal is aborted when the run ends; the segment's time is the loop's `usage.ms`; an ask's state is read only when no gate read it (`gated`); a read with no result logs today's line. Fixed in the adapter: the start time is read once; a read segment's session is resumed by the next segment in the process; a read with no result reports its cost missing. Three more optional fields were added to the draft ports: `stopped.unsuccessful`, `ToolResult.fault` and `call(…, signal)`. **Decided 2026-12-20 by the owner:** the owner wrote "Accept the three port fields". The port now has ten draft changes, where the plan has six. At first `main()` didn't write the driver's rows to the Claude path's events file, so that AP52's three rows held. **Decided 2026-12-20 by the owner:** the owner wrote "wire AP52's rows". `main()` now hands the events writer to `claudeRun`. AP52's list became `run_card`, `stage_started`, `tool_call`, `tool_result`, `stage_ended`, and its end row is the last row. That test failed against the unwired `main()` first, then passed. FF-27.2 and FF-27.3 pass over the new rows. 327 of 327, and the parity file is unchanged |
| CA45 | **FF-28.10, one driver.** Delete `src/runner.ts` and `src/adapters/claude-sdk/legacy-run.ts`; the remaining test imports move to `args.ts`, `exec.ts`, `stream.ts` and `resume.ts`; `runner.ts` leaves `VENDOR_IMPORT_EXCEPTIONS`. The rule in `test/import-rules.test.ts`. Title: "ADR 0028 FF-28.10: …". | CA44 | D | AC-CA2.2, AC-CA9.1 | **Red first:** the rule fails while `runner.ts` exists. Then the tier and parity are green **Done 2026-12-20:** the FF-28.10 test failed with two findings while `runner.ts` and `legacy-run.ts` existed, then passes with both deleted. Imports moved to `args.js`, `exec.js`, `stream.js`, `resume.js`, `cli.js` (`RunPorts`) and `stages/drive.js` (`apiStopReason`). `stage-author.test.ts`'s `stageRun` calls `claudeRun` in place of `legacyRun`, a name that moved (AC-CA1.2); its ten runs stay unrecorded. Changed by this task's own text: FF-28.1's count is 4 and its title says "four". Four tests that read `runner.ts` as text now read the file its code moved to, one for one: `ask.test.ts` FA42 reads `stages/drive.ts`, and `prompt.test.ts` reads `adapters/claude-sdk/resume.ts` twice and `loop.ts` once (for the `readPrompt` caller). `claude-loop.test.ts`'s CA31 imports the runner's prompts from `resume.js`, so it now compares the adapter's prompts with themselves (a reading). 326 of 326 |
| CA46 | **Wave gate.** Also: `git diff --stat` on `src/tools.ts`, `src/plan-schema.ts` and `prompts/` is empty. | CA45 | D | AC-CA2.4, AC-CA9.3 | As `CA25` **Done 2026-12-20:** `test_gate` exit 0 (sixteen helpers' selftests PASS; 327 of 327, no key, after the owner's `open.input`); typecheck exit 0; `cas_ap_check` exit 0, 0 findings, 3 info, none new in kind; `cas_guard_check` exit 0, 0 errors, 0 warnings; `test_build_viewer.py` 26 OK; `skill_sync.py check` exit 0, 0 drifted. `git diff --stat` on `src/tools.ts`, `src/plan-schema.ts`, `prompts/` and the parity file is empty; nothing under `tooling/ldatm-skills-bundle/`, `package.json` or the lock file changed |

---

## Wave 5 — the move

Lane `M`. `CA05` and `CA06` are the owner's, in the same change.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| CA50 | **FF-28.1 over an empty list.** `VENDOR_IMPORT_EXCEPTIONS` becomes `[]`; `git mv` `options.ts`, `tools-sdk.ts`, `intake-agent.ts`, `defer-probe.ts`, `guard-probe.ts`, `intake-cli.ts` and `transcript-spend.ts` into `src/adapters/claude-sdk/`; imports follow. The FF-28.1 test checks the list is empty. | CA46 | M | AC-CA2.1 | **Red first:** with the list emptied and the files not yet moved, FF-28.1 fails on four files. Then green. `git diff -M --stat` shows seven renames **Done 2026-12-20:** with the list `[]` and the test checking `deepEqual(EXCEPTIONS, [])`, FF-28.1 failed on `defer-probe.ts`, `intake-agent.ts`, `options.ts` and `tools-sdk.ts`. After `git mv` it passes. `git diff --cached -M --stat` shows seven renames with 0 lines each, because `git mv` staged the rename and the edits stay unstaged. Each moved file changes only in import paths, apart from three paths that depend on where the file sits, listed under "Wave 5" below. The three `cli.ts` re-exports are gone: `defer-probe.ts`, `intake-agent.ts` and `intake-cli.ts` import `stream.js` and `resume.js` directly, and the wave 4 comment that said so in `intake-agent.ts` is gone. Also repointed: `card.ts`, `loop.ts` and `intake.ts` (`../../x.js` became `./x.js`), `cli.ts`, and nine test files (import paths only). The title changed from "apart from the four dated exceptions" to "over an empty exception list". Two tests that read source text now read the moved file: `options.test.ts` ("each option cites a mirror page") and `ask.test.ts` FA42. 327 of 327; the parity file is unchanged |
| CA51 | **The three commands.** The app's README gives their new paths. Each command run with no arguments gives today's exit code. | CA50 | M | AC-CA8.1 | The three exit codes equal the ones recorded in `CA10`. No command reaches a model **Done 2026-12-20:** the README gives `node dist/src/adapters/claude-sdk/intake-cli.js`, and a new "Probes" section gives `guard-probe` and `defer-probe` with their exit codes. Two source paths in the README now name the adapter folder. Each command was built and then run with no arguments, no key and a fresh `CLAUDE_CONFIG_DIR`. `guard-probe` exited 0, with 60 passes and no fail. `defer-probe` exited 2, printing `usage: --model <id> [--stop-loss-usd <n>]`. The intake-only command exited 2, printing its usage line. Both refusals come from the argument parser before any model call. That is 0, 2 and 2, as in `CA10`. One more call, which makes no model call, checks the intake-only command's new path depth: `--out` inside the worktree was refused, exit 2, with `is inside the repository`. That refusal comes before `runIntake`. Before the run, the seven old-path builds were removed from `dist/src/`, an ignored build folder, so that the old paths no longer exist and no test leans on them. The tier stayed at 327 of 327 |
| CA52 | **The binding's lines, put to the owner** with their exact text (`CA05`), and the two policies' path (`CA06`). | CA50 | M | AC-CA2.5 | The owner's answer is recorded in `CA05` and `CA06` **Done 2026-12-20:** both gates were put to the owner with the exact text. The owner answered "Edit both lines for me" to each, and both were edited as the `CA05` and `CA06` rows say. The binding's two lines are named in `CA05`, as AC-CA2.5 asks. No app test reads or writes the binding |
| CA53 | **Wave gate.** | CA51, CA52 | M | AC-CA9.3 | As `CA46` **Done 2026-12-20:** `test_gate` exit 0 (sixteen helpers' selftests PASS; 327 of 327, 0 skipped, 0 todo, no key); typecheck exit 0; `cas_ap_check` exit 0, 0 findings, 3 info (`loop.ts:208`, `stream.ts:67` and `claude-run.ts:134`, the same three as `CA46`), 85 files; `cas_guard_check` exit 0, 0 errors, 0 warnings; `test_build_viewer.py` 26 OK; `skill_sync.py check` exit 0, 0 drifted. The parity file's sha256 is `d1276bb…c9d540`, unchanged. `git diff --stat` is empty on `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `tooling/ldatm-skills-bundle/`, `package.json`, the lock file, `prototype/` and `.claude/launch.json` |

---

## Wave 6 — the run viewer reads the events file

Lane `V`. Files under `viewer/` and the two copies of the `ldatm-view` skill. The viewer's tests run at each task.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| CA60 | **Events-only runs.** `build_viewer.py` lists a run with `run-events.jsonl`, reads its rows, skips and counts an unknown row type, an unknown schema and a torn last line, and says once which fields it can't show. | CA53 | V | AC-CA10.1, AC-CA10.4 | **Red first:** a hand-written events-only run folder in `test_build_viewer.py` isn't listed before **Done 2026-12-20:** the two tests of the new `EventsFile` class failed first: the run wasn't listed, and its page said only that no transcript was found. `find_runs` now lists a folder with `run-events.jsonl`. `read_events` keeps a schema 1 row of the ten types and skips and counts the rest by why: a type it doesn't know, a schema it doesn't know, and a line that doesn't parse or has no time, a torn last line among them. `RunBuilder.feed_events` makes a page segment per stage segment, one model turn per stage segment, part and turn, a tool call per `tool_call` row with its result row's `ok`, a refused call per `tool_refused` row (field names only), and a stage, pause or resume event per row. The run's cost is the sum of its end rows' `usage.usd`, and its model is the one asked for. The note says once what the file doesn't hold (DR-CA4), then the skipped count. `viewer.src.html` gains words for the three new kinds and hides the token figures of a run that has none |
| CA61 | **The join** of the plan's §3.5, and the `unmatched` figure. | CA60 | V | AC-CA10.2 | **Red first:** a hand-written run with both sources, one turn and one call in each, shows each once; one row with no partner is shown and counted **Done 2026-12-20:** the test failed against `CA60`'s code: the run took today's path and showed the transcript's own text. `RunBuilder.join_events` gives each transcript segment the stage segment that started last before its prompt, and that segment's parts in row order, so a stage segment that holds a read and an author query maps both. A transcript turn is the n-th assistant message id of its segment, as the adapter counts them. A matched turn takes its words from the events file and keeps the transcript's tokens; a matched call takes its input from the events file and keeps the transcript's result. A row with no partner is put in by its time and marked with its one source, and counted: events turns and calls, and transcript turns with words or calls with no events row. Stage, pause and resume rows are put in too, and not counted. The run's note gives the count, and `main()` prints `unmatched` beside `without_transcript`. The page says on a lone row which source it came from. Readings 1 to 3 below go to the owner |
| CA62 | **Old runs.** A run with no events model rows takes today's path. | CA61 | V | AC-CA10.3 | The viewer's 26 existing tests pass unchanged **Done 2026-12-20:** the join runs only when the events file holds a `model_turn` or `thinking` row and the transcript has a segment. The 26 tests pass, and the file's first 331 lines are byte-for-byte as before: `git diff` shows only lines added after them. One more test builds a transcript run with and without an events file of card and stage rows and finds the two pages equal. It passes, and fails against a copy that joins for any events file |
| CA63 | **`--serve`** follows the events file as it grows. | CA61 | V | AC-CA10.5 | **Red first:** a served run with a row appended after the first read shows it on the next read, and doesn't before **Done 2026-12-20:** the test failed first: `changes()` returned no run after the row was appended. `files_of` now names `run-events.jsonl`, so `Live` reads a run again when its events file changes. An events-only run whose last stage segment has no end row, in files that changed in the last ten minutes, reads as running, with a call that has no result row as what it does |
| CA64 | **The guarantees.** No new import outside the standard library; no write into a run folder; the Host check; `read_rows` unchanged. | CA61 | V | AC-CA10.6 | A test hashes the run folder before and after a build. The existing Host and `read_rows` tests pass **Done 2026-12-20:** two tests. One hashes every path, mode and byte under a run folder with both sources before and after `main()` writes a page elsewhere and a `Live` page is built, and finds them equal; written first against a bad example, a file written into the folder, which it sees. The other reads the viewer's imports with `ast` and finds none outside `sys.stdlib_module_names`; on a bad example it names `requests` and `yaml`. `git diff` changes no line of `read_rows` or of the server's Host check, and their tests pass. The page from the fixtures was opened in the browser pane once, from the ignored `dist/` folder, and removed: both runs drew with no console error |
| CA65 | **The skill.** One paragraph in `.claude/skills/ldatm-view/SKILL.md` and its `.cursor` copy. | CA60 | V | AC-CA10.7 | `skill_sync.py check` exits 0 **Done 2026-12-20:** the paragraph went into the family's source, `tooling/ldatm-view-skill/SKILL.md`, which `tooling/skill-sync/manifest.toml` names, and was copied to both projections. It ends section 3 and says what the page shows for a run read from the events file alone, what it can't show, how a run with both sources is joined, and when to mention `unmatched`. `skill_sync.py check`: 12 families, 0 drifted, exit 0 |
| CA66 | **Offer `CA07`** with the exact line for `test_gate`. | CA62–CA65 | V | – | The owner's answer is recorded in `CA07` **Done 2026-12-20:** put to the owner with both lines' text; the answer, "Add it to test_gate", and the edit are in the `CA07` row |
| CA67 | **Wave gate,** with the viewer's tests. | CA66 | V | AC-CA9.3 | As `CA46`, and the viewer's tests pass **Done 2026-12-20:** `test_gate`, now with the viewer chained (`CA07`), exit 0: sixteen helpers' selftests PASS; 327 of 327, 0 skipped, 0 todo, no key; the viewer 33 OK (the 26 old, 7 new). Typecheck exit 0. `cas_ap_check` exit 0, 0 findings, the same 3 info as `CA53`, 85 files; `cas_guard_check` exit 0, 0 errors, 0 warnings. `skill_sync.py check` exit 0, 0 drifted. The parity file's sha256 is `d1276bb…c9d540`, unchanged. `git diff --stat` is empty on `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `tooling/ldatm-skills-bundle/`, `package.json`, the lock file, `prototype/` and `.claude/launch.json` |

---

## Wave 7 — close

Lane `C`.

| Id | Task / file-level touchpoint | Depends | Lane | EARS | Pass/fail |
|----|------------------------------|---------|------|------|-----------|
| CA70 | **Out of draft.** The DRAFT marks go from `src/ports/`; a source-reading test checks none is left. | CA67 | C | AC-CA4.3 | **Red first:** the test fails while a mark is there **Done 2026-12-20:** the test "AC-CA4.3: no file under src/ports/ says the port is a draft", appended to `test/ports.test.ts`, reads the five port sources as text. A line says the port is a draft when it holds `DRAFT` or says the shapes may change "without a new ADR"; a made-up file with both is found on its two lines. Against the tree it failed on eight lines in all five files: `author-loop.ts`, `intake-agent.ts`, `stage.ts`, `tool-dispatcher.ts` and `trace-sink.ts`. Each header now names its ADR rules and spec section without the mark and says the port is out of draft since track A, step 1, so a change is an amendment to ADR 0028 (rule 2). `stage.ts` is included: its mark cited rule 2 too. Only comments changed, and FF-28.11 still passes. 328 of 328 |
| CA71 | **ADR 0028's dated note,** put to the owner with its text (`CA08`). | CA70 | C | AC-CA4.3 | The owner's answer is recorded in `CA08`; the note is added only on a yes **Done 2026-12-20:** the note's text was drafted from §4.1's three ADR 0028 rows and brought up to date with what was built: ten changes while the port was a draft, where the plan has six. On the owner's "Accept the note" it is under ADR 0028's Status. AC-CA4.3 holds: no port file says it is a draft (`CA70`), and the ADR carries the note |
| CA72 | **Governance reconciled.** Each `FF-` id of the plan's §6 against the test title that names it; no skipped test in the suites `test_gate` runs. | CA70 | C | AC-CA9.1 | A table in the Stage-4 record, with no empty cell **Done 2026-12-20:** the table is in the Stage-4 record below, under "Governance reconciled": 20 rows, the 9 ADR 0028 ids and the 8 ADR 0027 ids of §6's rows, and the three rows with no id (parity, the viewer, the cas checks), with no empty cell. FF-28.13 is there with `CA34`'s title. 16 app titles name ADR 0028 (11 before this step) and 11 name ADR 0027. No skipped test in the suites `test_gate` runs; the viewer's one `skipUnless(node)` case runs in the gate, which reports `OK`. One reading below the table: no FF-27 title runs the Claude adapter's model rows through the events file |
| CA73 | **Docs.** The app's README (one driver, the loops); the architecture log; the Author board. | CA72 | C | – | `okf_lint` 0 warnings and 0 failures **Done 2026-12-20:** the app's README describes the one driver and the `claude-sdk` adapter's folder in "Loops", says "driver" where it said "runner", and tells what the viewer reads from `run-events.jsonl`, the join and `unmatched`; the three commands' paths were already given by `CA51`. A dated record on the [Author board](ldatm-author-agent.tasks.md), and an entry at the top of the [architecture log](../../architecture/log.md). `okf_lint.py` from the root: 2 bundles, 0 warnings, 0 failures, exit 0 |
| CA74 | **Close.** Put `CA09` (the eval version) to the owner, and say that a live run of the Claude adapter is the owner's to start. The §2.4 files' append-only rule ends. | CA73 | C | AC-CA9.4 | The owner's answers are recorded **Done 2026-12-20:** `CA09` was put to the owner with the timing question; the answer, "After the merge (Recommended)", is in the `CA09` row. The same report says a live run of the Claude adapter is the owner's to start. No model, simulator, Appium server or launcher was started in this step. The §2.4 files' append-only rule ends here |

---

## Stage-4 analyze (2026-12-20)

### Baseline

On this branch's base, `main` at `0ed93bc`, in a worktree with the main checkout's installed packages cloned in (the lock files are equal):

- `test_gate`: sixteen helpers PASS; the app's tier 290 of 290, 0 fail, 0 skipped, with no key and a fresh config folder.
- The viewer's tests: 26, OK.
- `npm run typecheck`: exit 0.
- `cas_ap_check`: 0 findings, 1 info (`src/runner.ts:1044`: options built where the checker can't see them), 73 files.
- `cas_guard_check`: 0 errors, 0 warnings, 73 files.
- `skill_sync.py check`: exit 0. `okf_lint`: 0 warnings, 0 failures.

`CA10` runs it again before wave 1.

### Grounding

Each path and name the plan uses was read on `0ed93bc`:

- **Exist:** `src/runner.ts` (1,134 lines), `src/stages/drive.ts`, `src/stages/dispatcher.ts`, `src/ports/author-loop.ts`, `tool-dispatcher.ts`, `trace-sink.ts`, `src/wire/limits.ts` (`VENDOR_IMPORT_EXCEPTIONS` with five entries), `src/adapters/claude-sdk/legacy-run.ts`, `src/options.ts`, `src/tools-sdk.ts` (`ToolHost` at line 263, `run` calling `callTool` at line 359, `askDeferGate` at line 217), `src/tools.ts` (`AskState` at line 91, `ToolResult` with `fixtureAct` and `fixturePlan`), `src/intake-agent.ts` (`outFile` at line 197), `src/user-prompt.ts` (`userPrompt` at line 69), `src/intake-report.ts`, `src/transcript-spend.ts`, `src/guard-probe.ts`, `src/defer-probe.ts`, `src/intake-cli.ts`, `viewer/build_viewer.py`, `viewer/viewer.src.html`, `viewer/test_build_viewer.py`, `test/support/world.ts` (`scripted` at line 79, which calls each tool's handler), `test/support/conformance.ts`, `test/support/broken-adapters.ts`.
- **Don't exist yet,** and are new in the plan: `src/args.ts`, `src/exec.ts`, `src/prompts.ts`, `src/ports/intake-agent.ts`, `src/adapters/claude-sdk/loop.ts`, `stream.ts`, `resume.ts`, `intake.ts`, `card.ts`, `test/support/claude-run.ts`, `test/support/claude-scenarios.ts`, `test/claude-loop.test.ts`, `test/claude-parity.test.ts`, `test/ports.test.ts`, `test/fixtures/claude-parity.json`.
- **Imports of `runner.js` in tests:** eleven test files and `test/support/world.ts`. `read.test.ts` imports `tools-sdk.js`, not the runner.
- **The eval binding** names `tooling/ldatm-app/src/tools-sdk.ts` at lines 15 and 16 of `~/Documents/LDATm-subjects/.eval/binding.toml`, read only.
- **The guard-probe command** is given in two permission policies; the intake-only command's path is in the app's README at line 43.
- **Node's own coverage** (`--experimental-test-coverage`) is in Node 22.14.0, so `CA15` adds no package.
- **SDK facts** come from the docs mirror (retrieved 2026-12-09): `defer` ends the turn with `stop_reason: "tool_deferred"` and the call in `deferred_tool_use` (`hooks.md`, line 254; `typescript.md`, line 2005). The installed SDK is 0.3.337.
- **No new dependency.** Every new file uses Node's own modules, the SDK and `zod`, which are already installed.

### Cross-check

- **Coverage.** Every criterion of the spec has at least one task: AC-CA1 (`CA11`–`CA15`, `CA42`–`CA44`), AC-CA2 (`CA24`, `CA45`, `CA46`, `CA50`, `CA52`), AC-CA3 (`CA30`–`CA34`, `CA42`), AC-CA4 (`CA36`, `CA70`, `CA71`), AC-CA5 (`CA35`), AC-CA6 (`CA21`, `CA32`), AC-CA7 (`CA41`, `CA42`), AC-CA8 (`CA51`), AC-CA9 (every gate, `CA24`, `CA34`, `CA36`, `CA45`, `CA72`, `CA74`), AC-CA10 (`CA60`–`CA65`).
- **Spec against plan.** The spec's §7 expected four draft changes to the port; the plan makes six (`askState`, `ToolResult.helper`). The owner accepted that by name at PLAN-OK. The plan's parity record holds more than AC-CA1.3 lists (the text of each tool result); that is stricter, not different.
- **Plan against the constitution.** No CRITICAL finding. Dependency direction holds in every wave: `runner.ts` never imports an adapter (`CA30` copies, `CA45` deletes). No secret reaches a row. No package is added.
- **A reading to confirm at implementation.** AC-CA1.1 names `read.test.ts` among the scenario files. It drives the tool server directly and makes no run, so it adds no parity key; it is held by AC-CA6.1 instead.
- **Open risk.** The parity record covers only what the tests run. `CA15` lists the rest for the owner at `CA04`, before any code moves.

### Governance reconciled (`CA72`, 2026-12-20)

Read only, from [the plan's §6](ldatm-author-claude-adapter.plan.md) and a search of the test titles. A title is the first argument of `test(…)` in `tooling/ldatm-app/test/`. Paths are relative to `tooling/ldatm-app/`.

**Plan §6 to test title.** Each `FF-` id of the table has at least one title that names ADR 0028 or ADR 0027 and the id. The three rows of §6 with no `FF-` id are given with the check that holds them, so no cell is empty.

| §6 row | Task | File | Title |
|---|---|---|---|
| FF-28.1 | CA50 | `test/import-rules.test.ts` | ADR 0028 FF-28.1: a vendor package is imported only under src/adapters/, over an empty exception list, and no exception is stale |
| FF-28.3 | AP (foundation), every wave | `test/import-rules.test.ts` | ADR 0028 FF-28.3: only src/cli.ts imports from src/adapters/, and src/stages/ imports no adapter and no vendor package |
| FF-28.4 | AP (foundation), CA36 | `test/conformance.test.ts` | ADR 0028 FF-28.4: the conformance suite passes for the scripted adapter; and ADR 0028 FF-28.4: the conformance suite fails for each of three broken adapters: … . Over the Claude adapter, the three broken wrappers are held by the second FF-28.12 title below |
| FF-28.7 | CA42 (through the seam) | `test/runner.test.ts` | ADR 0028 FF-28.7: the classifier and the clean stop: the recorded event is a usage limit, three near misses stay other, one model call, no author call after an intake fault |
| FF-28.8 | CA43 | `test/tools.test.ts` | ADR 0028 FF-28.8: finalize gets the loop's label: ldatm-app/scripted through the scripted loop, and exactly ldatm-app through the Claude loop |
| FF-28.10 | CA45 | `test/import-rules.test.ts` | ADR 0028 FF-28.10: one driver: runner.ts and legacy-run.ts are gone, and only stages/drive.ts drives an AuthorLoop |
| FF-28.11 | CA24 | `test/import-rules.test.ts` | ADR 0028 FF-28.11: no vendor word of DR-CA2 in src/stages/ or src/ports/ outside a comment, apart from the one listed reader in drive.ts |
| FF-28.12 | CA36 | `test/conformance.test.ts` | ADR 0028 FF-28.12: the conformance suite passes for the Claude adapter with a faked query() for each scenario, and fails when a scenario is missing; and ADR 0028 FF-28.12: the conformance suite fails for each of the three broken adapters wrapped around the Claude adapter |
| FF-28.13 | CA34 | `test/claude-loop.test.ts` | ADR 0028 FF-28.13: DR-CA1 row by row: each SDK result gives its outcome through the Claude adapter, and fromOutcome gives today's ending |
| FF-27.1 | AP (foundation) | `test/import-rules.test.ts` | ADR 0027 FF-27.1: exactly one source file opens run-events.jsonl for writing, under src/adapters/events-file/ |
| FF-27.2 | AP (foundation); CA44 | `test/stage-author.test.ts` | ADR 0027 FF-27.2: every row has the seven common fields, seq rises by one, each type is on the list with exactly its fields, and the card is first |
| FF-27.3 | AP (foundation), APF1; CA44 | `test/stage-author.test.ts` | Four titles starting "ADR 0027 FF-27.3:": five faked endings on the Claude path; the five endings as scripted stories through the port; a deferred ask whose pause write fails, on the Claude path and through the port |
| FF-27.4 | AP (foundation) | `test/stage-author.test.ts` | ADR 0027 FF-27.4: with the events file unwritable, a faked run ends with the same outcome, the same exit code and the same other files, and the dropped count is above zero |
| FF-27.5 | AP (foundation) | `test/stage-author.test.ts` | ADR 0027 FF-27.5: a secret-like string typed in an act call never appears in the events file; no tool_result row has a text field; a refused call's row has field names only |
| FF-27.6 | AP (foundation) | `test/e2e-scripted.test.ts` | ADR 0027 FF-27.6: the story of FF-28.9 gives the rows of test/fixtures/events-golden.jsonl, apart from the times |
| FF-27.7 | AP (foundation) | `test/events-writer.test.ts` | ADR 0027 FF-27.7: a second writer on the same file continues seq; after a torn last line it writes a newline first and counts one damaged row |
| FF-27.M1 | AP (foundation), APF6 | `test/wire.test.ts` | ADR 0027 FF-27.M1: the tally's list of row types is the wire's ten |
| Parity | CA13, CA14 | `test/claude-parity.test.ts`, and each recorded run in `test/runner.test.ts`, `stage-author.test.ts`, `drive.test.ts` and `tools.test.ts` through `test/support/claude-run.ts` | AC-CA1.3: the parity file parses, names only test files that go through claude-run.ts, and no key is duplicated; and AC-CA1.3: the parity file's check finds a missing test file, a duplicated key, a gap and a file off claude-run.ts |
| Viewer | CA60–CA65, CA07 | `viewer/test_build_viewer.py`, chained into `test_gate` on the owner's word (`CA07`) | Not test titles: 33 Python test cases, 26 from before wave 6 and 7 added by `CA60`–`CA64` |
| cas checks | every wave | `cas_ap_check.mjs` and `cas_guard_check.mjs`, outside the test tier | Not test titles: commands, run at each gate with `--mirror docs/reference/claude-agent-sdk tooling/ldatm-app` |

Not in §6 and unchanged since the foundation: FF-28.2, FF-28.5, FF-28.6 and FF-28.9 each still have their titles (`import-rules`, `cli-loop`, `packages` and `e2e-scripted` tests). No ADR 0028 id is without a title.

**Title to ADR.** A search of the app's test titles finds 16 that name ADR 0028, 11 that name ADR 0027 and 7 that name ADR 0029 (and 18 that name ADR 0026). Every title that holds an `FF-` id names its ADR beside it. Since the foundation's count (11, 11 and 7), ADR 0028 gained five: FF-28.10, FF-28.11, FF-28.13 and the two FF-28.12 titles. The new test of `CA70` is titled by its criterion, "AC-CA4.3: no file under src/ports/ says the port is a draft", because §6 gives it no `FF-` id.

**No skipped test.** A search of `tooling/ldatm-app/test/` and `src/` for `.skip(`, `.todo(` or a `skip` or `todo` option finds none, and the helpers' Python files hold no `unittest.skip`, `pytest.mark.skip` or `xfail`. One case of the viewer's tests is `@unittest.skipUnless(shutil.which("node"), …)` (`viewer/test_build_viewer.py:275`, from commit `d8fdd80`, before the foundation). Since `CA07` those tests run in `test_gate`, which itself runs `npm`, so `node` is on the path there and the case runs: the final gate's run reports `OK` with no skipped count ("Wave 7" below).

**What §6 asks that no `FF-` title checks.** §6's FF-27.x row reads "the events file's rules, over the new model rows". No FF-27 title runs a Claude run whose events file holds `model_turn` or `thinking` rows: the `stage-author.test.ts` stories that FF-27.2 to FF-27.5 run stream no assistant text. The adapter's model rows are held at the sink, by `test/claude-loop.test.ts`'s two `CA35` titles (AC-CA5.1 to AC-CA5.3), and the events writer's own tests write a `model_turn` row. So the rows' shape and their writing are each checked, but not the two together through the stage. A reading for the owner, not a change in this wave.

## Wave 1 (2026-12-20)

### The baseline, re-run (`CA10`)

`main` is still at `0ed93bc`, so the counts are the Stage-4 record's: `test_gate` exit 0, sixteen helpers PASS and 290 of 290 with no key and a fresh config folder; the viewer's 26 tests OK; typecheck exit 0; `cas_ap_check` 0 findings and 1 info; `cas_guard_check` 0 errors and 0 warnings; `skill_sync.py check` exit 0. The three commands, built and run with no arguments, no key and a fresh config folder: `guard-probe` exit 0 (it is offline), `defer-probe` exit 2 and the intake-only command exit 2, each with its usage line, before any model call. `CA51` compares against these three.

### The parity file (`CA13`)

`test/fixtures/claude-parity.json`: 107 runs, keyed by test file and order. `runner.test.ts` 95, `stage-author.test.ts` 10, `drive.test.ts` 1, `tools.test.ts` 1. Each run holds its exit, `RunEnding` and usage; the five files of AC-CA1.3; every helper spawn in order with its interpreter, argv and stdin (337 in all); each tool result's text as the model reads it (46 runs call a tool); and each PreToolUse decision made during the run (2 runs). Normalized: `started_at` and `paused_at` times, `active_s` and `duration_s`, temporary folders (numbered per run), the repository folder and the home folder. The endings: 20 `still_paused`, 14 `authored`, 14 `runner_error`, 11 `ended_without_finalize`, 11 `terminal`, 8 `gate_refused`, 7 `api_stop`, 5 `deferred`, 5 `max_turns`, 5 `stop_loss_minutes`, 4 `paused_review`, 2 `paused_unavailable`, 1 `stop_loss_usd`.

**Not in the parity file.** `ask`, `intake`, `prompt`, `meta`, `helper-trace`, `read`, `cli-loop` and `defer-probe` tests make no run through the runner's entries: they call tool handlers, hooks, helpers and pure functions directly, so they have no key and stay held by their own assertions. Twelve Claude-path runs in `stage-author.test.ts` go through `main()` (2) and through `legacyRun` in its `stageRun` helper (10), not through `claude-run.ts`, so their files are not recorded. Their own assertions (exit codes, events rows) still hold them. Whether they get recorded is the owner's at `CA04`.

### What no test reaches in `dist/src/runner.js` (`CA15`)

Node 22.14.0's own coverage (`node --test --experimental-test-coverage --test-coverage-include='dist/src/runner.js' dist/test/*.test.js`, no key): 94.98 % of lines, 88.94 % of branches, 85.48 % of functions. Run over the four recorded test files alone, the list is the same, plus `defaultExecFile`'s nonzero-exit and spawn-failure branches (`runner.js:982-988`), which only the real-helper tests reach and which make no run. The unreached lines, with `runner.ts`'s line and what each does:

| `runner.js` | `runner.ts` | What it does |
|---|---|---|
| 74-75 | 183 | `runAuthor`'s body. Unreached since `CA12`: `runClaude` calls `runAuthorEnded` and returns its exit, which is all `runAuthor` does |
| 109-110 | 219 | Throws when the intake's `stop_loss_usd` or `stop_loss_minutes` isn't a number, before any model call |
| 113-114 | 223 | Throws when the intake's `test_source.path` is missing, before any model call |
| 318-320 | 420 | The run's last `agent-session.json` write fails: logs it and the exit becomes 1 |
| 371-373 | 470 | An SDK result subtype the runner doesn't know becomes `runner_error` with the subtype as its class. A `never` default: the types make it unreachable |
| 420-422 | 519 | `writeEndingMeta` throws on an ending it doesn't know. A `never` default |
| 466-468 | 558 | `parseObject`: helper stdout that isn't one JSON object counts as no result |
| 559-561 | 668 | The read segment's result check on a subtype it doesn't know. A `never` default |
| 594 | 709 | In a resume's read segment, a tool call made after the segment ended is listed with exit 2 and not run |
| 597-598 | 712-713 | In a resume's read segment, a tool handler that throws is listed with exit 1 and stops the segment as `runner_error <class>` |
| 677-679 | 788 | After a read segment, the `agent-session.json` write fails: logs it and exits 1 |
| 703-705 | 821 | `--resume` when `pause-state.json` names no arm C ask with a session id: refused, exit 2 |
| 769-771 | 884 | On a resume, `ask-status` exits 2 with `answer_unbound` or `answer_unreadable`: the answer is set aside and the run stays paused, exit 5 |
| 777-779 | 892 | On a resume, `ask-status` fails any other way, or the status isn't `answered`: refused, exit 2 |
| 795-797 | 909 | On a resume, the helper's `resume` exits non-zero and not as blocked: refused, exit 2 |
| 873-875 | 990 | A stamp's stdout isn't JSON: the terminal reason stays the classified prefix |
| 890-891 | 1005 | `author-meta.json` is missing a readable `failure_reason`: no reason in the meta |
| 909-910 | 1035-1036 | The real timer (`setTimeout`). Every test hands its own |
| 914-916 | 1043-1044 | `liveQuery`'s body: the SDK's real `query()`. No test calls a model, by design |
| 962 | 1093 | `sdkResult` for an SDK error result: copies the message's `errors`. The fakes give `LoopEvent`s, not SDK messages, for error results |

Branches the run reaches only in part are not listed; line coverage is what `CA15` asks for.

## Wave 3 (2026-12-20)

### Readings for the owner, and what wave 4 must take in

1. **A resume's spend.** The SDK's `total_cost_usd` on a resumed session "continues from the total its transcript saved" (`sdk.d.ts`, `total_cost_usd`). The adapter reports the SDK's figure, as the runner reads it; the runner records `max(total, earlier spend)`, but `drive.ts` adds the outcome's `usd` to the earlier spend. On a resume or a read the adapter can't give the segment's own spend: the token's opaque part is the bare session id (the parity file holds `pause-state.json`'s `session_id` as `sess-1`), and the port gives it no earlier spend. The parity record will show it at `CA44`. Two ways, for the owner: a seventh draft change to the port, the run's earlier spend on `SegmentInput`, before `CA70` ends the draft; or the driver keeps the larger of its sum and the reported total for a loop whose spend is `reported`. **Decided 2026-12-20 by the owner:** asked "How should a resume's spend be counted?", the owner answered "Driver keeps larger". Wave 4's `drive.ts` (`CA42`) keeps the larger of the outcome's reported total and the earlier spend, `max(usd, earlier)`, for a loop whose `capabilities().spend` is `reported`, as `runner.ts` keeps `max(total, earlier spend)` today. (Corrected 2026-12-20: this line first said the larger of `earlier + usd` and `usd`, which is always the sum; see Wave 4, reading 6.) No seventh port change.
2. **Call ids.** The SDK hands a tool handler no tool_use id (`extra: unknown`, `sdk.d.ts` `SdkMcpToolDefinition`). An `ask` the gate allowed runs under the gate's id, matched by its input, so the dispatcher's reading is taken once and `ask-status` is spawned twice, as today. Every other call gets the adapter's own id (`ldatm-app-call-<n>`). So the viewer's join of `CA61` will find no transcript partner for those tool rows and will count them under `unmatched`.
3. **A handler fault's text.** The dispatcher catches the handler's throw and keeps only its class, so the adapter tells the model `<name> failed: <name> could not run its helper (<class>). The helper could not run, …` where today says `<name> failed: <message>. …`. The parity file holds two such texts (`act failed: killed.` and `observe failed: spawn … ENOENT.`). Wave 4 has to keep the message in `stages/dispatcher.ts`'s fault result.
4. **A call after the segment ended** goes through the dispatcher, as plan §3.2 says, so `tool_calls` lists it. The driver must then answer it with exit 2 and run no handler, as the runner does today. `drive.ts`'s handler doesn't do that yet.
5. **The deferred ask's input.** On the Claude path the gate defers, so `drive.ts`'s handler never sees the call and `seen.deferred` stays empty. `openAsk` needs the input for `deferred-tool-use.json`. The dispatcher sees it in `askState(input, callId)`, and the token carries `callId`, `callName` and `stepIndex`. **Decided 2026-12-20 by the owner:** asked "Add `open.input` to the port's resume token as a seventh draft change?", the owner answered "Add open.input". `ResumeToken.open.input?: Record<string, unknown>` is in `src/ports/author-loop.ts` (`CA44`). The Claude adapter fills it from `deferred_tool_use.input`, and the driver writes it as the proposal (`deferred-tool-use.json`) and in the `deferred` ending. The port now has seven draft changes, where the plan has six.
6. **A read that ends `tool_deferred_unavailable`.** The adapter returns `paused`, kind `unavailable`. `drive.ts` counts any `paused` read as sent; today that read is not `ok`, so the run stays paused.

### Choices made in this wave

- **`finalized` on the Claude path.** A `success` result after a `finalize` that exited 0 through the dispatcher is `finalized`. The conformance suite asks for it. `fromOutcome` gives `ended_without_finalize`, and the driver's own `finalized` makes the ending `authored`, as DR-CA1's ending column has it.
- **The read and resume starts.** The adapter uses today's read prompt and recall prompt, filled with `open.callId`. It doesn't read `start.prompt`, and it doesn't read `start.answer`: the answer reaches the model as the `ask` tool's result, as today.
- **The caps.** `authorOptions` and `readOptions` work the caps out from the run's stop-loss. The adapter hands them a stop-loss above the segment's spend cap, then sets `maxTurns` and `maxBudgetUsd` to the segment's own. A read start keeps `READ_TURN_CAP` under the run's. A segment with no spend, turns or time left makes no query.
- **Typed text.** Text the adapter's segments typed through `act` is `[typed]` in any later model row of the same process. A resume in a new process doesn't know what an earlier process typed.


## Wave 4 (2026-12-20)

### Readings for the owner

1. **Three optional fields on the draft ports (`CA44`), beyond the owner's seventh. Accepted 2026-12-20: the owner wrote "Accept the three port fields"; the port has ten draft changes, where the plan has six.** The owner answered "Add open.input" (Wave 3, reading 5), so `ResumeToken.open.input` is the seventh draft change. The adapter fills it only for a call its gate didn't read, which keeps `CA33`'s token assertion unchanged. The three below were added because parity can't be green without them. Each is optional, so the scripted loop and the conformance suite don't change. The ports' header allows a draft change until `CA70`. They go past the seven, so they are the owner's to accept, or to send to `sdd-replan`:
   - `stopped.unsuccessful?`: DR-CA1 gives `ended_without_finalize` for three cases: `success`, `error_max_structured_output_retries`, and a stream with no result. Today a read counts as sent only after `success` (AC-FA5.6).
   - `ToolResult.fault?`: the handler's message. With it the model reads today's `act failed: killed.`, and the dispatcher's own text keeps its prefix (`dispatcher.test.ts`).
   - `ToolDispatcher.call(…, signal?)`: when the adapter's time cap fires, it kills a helper that is still running, as the runner's abort did. Without it that run never ends.
2. **FF-28.11's snapshot (`CA42`)** gains `stages/drive.ts holds deferred_tool_use outside a comment`, an assertion change. `prepareResume` reads that field of `pause-state.json`, as DR-CA2 allows.
3. **FF-28.1's count (`CA45`)** goes from 5 to 4, and the title from "five" to "four". `CA45`'s text asks for it.
4. **Tests that read source text (`CA45`).** Four were re-pointed from `runner.ts` to the file its code moved to. `claude-loop.test.ts`'s CA31 now compares `resume.ts`'s prompts with themselves, so it no longer checks anything; `prompt.test.ts` still holds the prompt texts.
5. **The Claude path's events file (`CA44`). Decided 2026-12-20: the owner wrote "wire AP52's rows", and they are wired (see the `CA44` row).** `main()` doesn't write the driver's tool and model rows yet. AP52 asserts the file holds exactly `run_card`, `stage_started` and `stage_ended`, and AC-CA1.2 allows no change to that. Wiring the rows changes AP52's list. That is the owner's call, at wave 6 or in a replan.
6. **Owner wording "keep the larger".** Read literally, the larger of `earlier + usd` and `usd` is always the sum. `drive.ts` keeps `max(usd, earlier)`, as `runner.ts` did and as the parity record holds.
7. **Live-only differences that no recorded run reaches:**
   - A resumed segment with no result reads the transcript with floor 0, where the runner used the earlier spend.
   - A read segment's session carries to the next segment only within one process. Across processes, the pause records it, as today.

### Choices made in this wave

- **`PauseRules.gated`.** The Claude loop's gate decides whether an ask waits, so the driver reads `ask-status` for a call only when the gate gave no reading. That keeps the helper calls the parity file records. With no gate, as in the scripted loop, the driver decides as before.
- **The run's helper signal is aborted when the run ends.** Every helper of a run shares that signal, as every helper shared the runner's query abort.
- **A helper killed by the loop's own stop** is listed with exit 1 and doesn't end the run as `runner_error`, so the loop's ending stands, as today.

## Wave 5 (2026-12-20)

### Readings for the owner

1. **Three paths that depend on where the file sits.** A moved file keeps its contents apart from import paths (plan §2). These three are not imports, but the move would break them or leave them false, so each changed by depth alone:
   - `intake-agent.ts`'s `intakePromptPath()`: `"../../prompts/intake-system.md"` became `"../../../../prompts/intake-system.md"`. The tier reads the prompt through it.
   - `intake-cli.ts`'s app folder for `repositoryRoot`: `"../.."` became `"../../../.."`. No test reaches it, so `CA51` checked it with one call that makes no model call.
   - `defer-probe.ts`'s doc comment gives its own run command: `node dist/src/defer-probe.js` became `node dist/src/adapters/claude-sdk/defer-probe.js`.
2. **The binding names a path that exists only on this branch.** The eval binding's `agent_repo` is the main checkout. There, `tools-sdk.ts` stays at `src/tools-sdk.ts` until this branch merges. Until then, `prompt_files` and `version_files` name a file that the main checkout doesn't have. The plan's "in the same change" holds once the branch merges. `CA09` (one eval version) is still open.
3. **The index.** `git mv` staged the seven renames, and nothing else is staged. A slip of `git add -N .` while reading the stat put intent-to-add entries in the index for wave 1 to 4's new files and staged the deletions of `runner.ts` and `legacy-run.ts`. `git restore --staged`, run on exactly those seventeen paths, undid it. No file in the working tree changed.
4. **Stale builds.** `dist/` is ignored and isn't cleaned by `tsc`. The seven old-path builds were removed, so `node dist/src/guard-probe.js` no longer runs from a stale copy. `runner.js` and `legacy-run.js` were already gone.

### Choices made in this wave

- **No re-export left in `cli.ts`.** The moved files import `stream.ts` and `resume.ts` from their own folder. FF-28.3 allows that, since an adapter may import its own folder. A moved file that imported `cli.js` would close a loop through the composition root.
- **The README's "Probes" section** adds the two commands that AC-CA8.1 names but the README didn't give before. It describes their arguments and exit codes as the code has them, and it changes neither.

## Wave 6 (2026-12-20)

### Readings for the owner

1. **Every tool call but `ask` shows twice on a Claude run with both sources.** The SDK hands a tool handler no tool_use id (Wave 3, reading 2), so the adapter's rows carry `ldatm-app-call-<n>`, and the join by call id (plan §3.5) finds no partner for them. Each such call is shown once from each source, marked with its one source, and counted under `unmatched`, as AC-CA10.2 asks. On a live run that is most calls. Two other ways, both outside the plan's join and so the owner's: join a lone pair by segment, tool name and order; or carry the SDK's id to the handler, which today's SDK doesn't give.
2. **A deferred `ask` is counted unmatched.** The gate defers the call before its handler runs, so the events file holds a `paused` row and no `tool_call` row for it. The transcript's `ask` call is shown and counted.
3. **On an events-only page a Claude turn's words come after its calls.** The adapter holds a turn's rows until its next step (`CA35`), so the file lists a turn's tool rows first. The page keeps the file's order. On a joined page the words sit with the transcript's turn, before its calls.
4. **How the two sources meet.** A transcript segment belongs to the stage segment that started last before its prompt, by this Mac's clock, which both files use. Inside a stage segment, the transcript segments take its parts in the order the rows first name them, so a resume's read query and author query map to `read` and `author`. A transcript turn with no text or thinking has nothing to match and isn't counted.
5. **What an events-only run shows in place of what it lacks.** Its model is the run card's `model_requested`. Its cost is the sum of its end rows' `usage.usd`, which the page's cost tile still calls an estimate. Its status comes from `author-meta.json`, as today, and says that file is missing when it is.

### Choices made in this wave

- **Stage, pause and resume rows are shown on a joined page too,** put in by their time and not counted, since DR-CA4 takes them from the events file.
- **The join needs a model row.** An events file of card and stage rows alone, which every Claude run before track A has, leaves the page as it was (AC-CA10.3), and a test checks the two pages are equal.
- **The new tests sit below the old ones.** The test file's first 331 lines are byte-for-byte as before; the two imports the new tests need are with them.

## Wave 7 (2026-12-20)

### The gate

Run from the worktree root with no key and a fresh config folder, after `CA73`:

- `test_gate` from `.sdd/binding.toml`: exit 0. Sixteen helpers' selftests PASS; 328 of 328 app tests (327 and `CA70`'s one), 0 skipped, 0 todo; the viewer's 33 tests, `OK`.
- `npm --prefix tooling/ldatm-app run typecheck`: exit 0.
- `cas_ap_check` with `--mirror docs/reference/claude-agent-sdk tooling/ldatm-app`: exit 0, 0 findings, the same 3 info as `CA53` (`loop.ts:208`, `stream.ts:67`, `claude-run.ts:134`), 85 files. `cas_guard_check`: exit 0, 0 errors, 0 warnings, 85 files.
- `python3 tooling/skill-sync/skill_sync.py check`: exit 0, 12 families, 0 drifted.
- `okf_lint.py`: exit 0, 2 bundles, 0 warnings, 0 failures.
- The parity file's sha256 is `d1276bb…c9d540`, unchanged. `git diff --stat` is empty on `src/tools.ts`, `src/plan-schema.ts`, `prompts/`, `tooling/ldatm-skills-bundle/`, `package.json`, the lock file, `prototype/` and `.claude/launch.json`. The index still holds only wave 5's seven renames.

### ADR 0028's dated note, as put to the owner (`CA71`)

Drafted from the spec's §4.1, whose three rows on ADR 0028 each say "Same dated note", and brought up to date with what was built: the port has ten changes made while it was a draft, where the plan has six. It would go under the ADR's Status, as ADR 0021's amendment notes do. The link below is written from this folder; in the ADR it is `../../../../sdd/specs/…`, the same file:

> **Amendment note — 2026-12-20.** Recorded at the close of track A, step 1 ([its spec](../specs/ldatm-author-claude-adapter.spec.md), §4.1), on the owner's acceptance.
>
> - **Rule 2: the port is out of draft.** The Claude SDK adapter, in `src/adapters/claude-sdk/`, passes the conformance suite with a faked `query()` for each scenario, and fails it when wrapped by each of the three broken adapters (FF-28.12). The files under `src/ports/` no longer say the port is a draft, `stage.ts` included. From this date a change to the port's types is an amendment to this ADR.
> - **Rule 14: no dated exception is left.** `runner.ts` is deleted, and `src/stages/drive.ts` is the one driver of both loops (FF-28.10). `options.ts`, `tools-sdk.ts`, `intake-agent.ts` and `defer-probe.ts` moved into `src/adapters/claude-sdk/`, with `guard-probe.ts`, `intake-cli.ts` and `transcript-spend.ts`. FF-28.1 keeps checking that a listed exception is not stale, over an empty list.
> - **Rule 1: one seam type beside the port.** `IntakeAgent`, in `src/ports/intake-agent.ts`, is the intake agent as the driver calls it. The composition root hands the Claude adapter's implementation to the driver.
> - **Ten changes while the port was a draft**, where the step's plan had six. The plan's six: the spend can be missing (`usage.usdMissing`), a log reference (`logRef`), the call that paused (`open.callId` and `open.callName`), the `IntakeAgent` seam, the dispatcher's ask reading (`askState`), and the helper's result on a tool result (`ToolResult.helper`). The owner added a seventh, the paused call's input (`open.input`, "Add open.input"), and accepted three more ("Accept the three port fields"): `stopped.unsuccessful`, `ToolResult.fault`, and a stop signal on the dispatcher's `call`.

### `CA09`, as put to the owner (`CA74`)

`version_files` names `tooling/ldatm-app/src/adapters/claude-sdk/tools-sdk.ts` since `CA05`. A version id is taken over the files tracked at a commit of `agent_repo` that match `version_files` (the eval family's ledger schema, §9). `agent_repo` is the main checkout, where `tools-sdk.ts` stays at `src/tools-sdk.ts` until this branch is merged. So:

- **Before the merge**, there is no commit to take the id at: this branch is not committed. Once it is, its commit is in the same repository and could be named. Runs made from the main checkout before the merge are at commits that have no file at the new path.
- **After the merge**, the id is taken at `main`'s merge commit, which holds the file at the new path, and the next live run of the Claude adapter is made from that commit.
- **By §9's definition**, an id taken now at any earlier commit, `v19 author port`'s included, leaves `tools-sdk.ts` out, since no file at those commits matches the new path. Whether `eval_ledger.py check` flags that is not known here: it was not run, since the version is the owner's.

A live run of the Claude adapter is the owner's to start; no task in this step starts one (AC-CA9.4). With `CA74` the plan's §2.4 test files are no longer append-only.

### Open readings, carried and not fixed in this wave

1. **Most tool calls show twice in the viewer on a live Claude run** (wave 6, reading 1). The SDK hands a tool handler no tool_use id, so every call but `ask` carries `ldatm-app-call-<n>`, and the join by call id finds no partner. Two ways, both the owner's: join a lone pair by segment, tool name and order; or carry the SDK's id to the handler, which the SDK doesn't give today.
2. **A deferred `ask` is counted unmatched** in the viewer: the events file has a `paused` row and no `tool_call` row for it (wave 6, reading 2).
3. **On an events-only page a Claude turn's words come after its calls** (wave 6, reading 3).
4. **The viewer matches the two sources by this Mac's clock and by part order** (wave 6, reading 4).
5. **An events-only run shows the requested model and the sum of its end rows' cost** (wave 6, reading 5).
6. **`claude-loop.test.ts`'s CA31 compares `resume.ts`'s prompts with themselves** since the runner is gone (wave 4, reading 4); `prompt.test.ts` still holds the texts.
7. **Live-only differences no recorded run reaches** (wave 4, reading 7): a resumed segment with no result reads the transcript with floor 0, where the runner used the earlier spend; and a read segment's session carries to the next segment only within one process.
8. **The twelve Claude-path runs of `stage-author.test.ts` are not in the parity file** (wave 1; the owner's "Accept the record" kept them unrecorded); their own assertions hold them.
9. **A resume in a new process doesn't know what an earlier process typed**, so typed text is `[typed]` only within one process (wave 3, choices).
10. **No FF-27 title runs the Claude adapter's model rows through the events file** (`CA72`, above). The rows are checked at the sink and the writer is checked on its own.
11. **The eval binding names a path that exists only on this branch** until the merge (wave 5, reading 2), which is `CA09`'s question.
12. **AC-CA2.5:** the change's description must name lines 15 and 16 of the subjects workspace's `.eval/binding.toml` (`CA05`), when the owner asks for a commit or a pull request.

---

## Phase 8 — Convergence (Stage-7 review fixes, 2026-12-20)

Lane `C`. **Source:** the [review hand-over](ldatm-author-claude-adapter-review.handoff.md), Stage 7 of `c90ab87` at level `high`, fourteen findings. Findings 1 to 5 are the bugs this change adds; each gets one fix task below, red first, inside the signed spec. The rest go to the owner's list at the end of this section and are not fixed here. Iteration 1 of the converge loop. The hard limits above hold, and `test/fixtures/claude-parity.json` stays byte-for-byte unchanged: the new tests run through `claudeRun` directly, not the parity recorder.

| Id | Task / file-level touchpoint | source-ref | gap-type | Depends | EARS | Pass/fail |
|----|------------------------------|------------|----------|---------|------|-----------|
| CAF1 | **A call after the loop's own stop runs no helper, and the first ending wins.** `src/adapters/claude-sdk/loop.ts` (the host's `onRefused` hands the dispatcher the loop's stop signal, as the port's accepted `signal` field allows); `src/stages/drive.ts` (the handler answers `late` when that signal has aborted; a result that lands after it ends nothing, except a finalize that exited 0, which made the run `authored` in the runner too). | Finding 1 | partial | – | AC-CA1.1, AC-CA1.3 | **Red first:** `test/review-fixes.test.ts`, the two `CAF1` tests: calls after the time cap spawn no helper and are listed with exit 2; a terminal result in flight when the cap fires doesn't replace `stop_loss_minutes` **Done 2026-12-20:** red at `a69a2c0`: `observe` and `finalize` spawned after the cap, and the in-flight terminal result ended the run `resolve_studio`. Now the host's `onRefused` passes the aborted `stop.signal`, the handler answers `late` on it, and a result that comes back after it ends nothing (a `WeakSet` of such results, checked in `onResult` after the `finalized` line). Both green |
| CAF2 | **The device segment recalls the paused call after a read segment that ended on a deferred ask.** `src/stages/drive.ts` (`readSegment` keeps the paused token's `open` and takes only the read's opaque part). | Finding 2 | partial | – | AC-CA3.9 | **Red first:** the `CAF2` test: the device prompt is `recallPrompt("toolu_01")`, and the pause after a lost call passes `--tool-use-id toolu_01` **Done 2026-12-20:** red at `a69a2c0`: the device prompt named `toolu_09`. Now `next` is the paused token with the read's opaque part. Green |
| CAF3 | **Tool rows carry the turn their call came in (part a only).** `src/adapters/claude-sdk/loop.ts` (the host flushes the turn's held rows before the call reaches the dispatcher, after adding the call's typed text). Part (b), the turn through the port, is the owner's. | Finding 3 (a) | partial | – | AC-CA1.5, AC-CA5.2 | **Red first:** the `CAF3` test: model row, then `tool_call` and `tool_result` with the same turn, for two turns; `CA35`'s two tests pass unchanged **Done 2026-12-20:** red at `a69a2c0`: the tool rows said turn 0, then 1, and each turn's words came after its calls. Now `host.call` adds the call's typed text, then flushes the held rows, before the dispatcher; `held`, `flush` and `part` moved above the host so it can. Green; `CA35`'s two tests pass unchanged. A turn with no words still doesn't move the driver's count (part b, the owner's) |
| CAF4 | **The intake agent writes model rows with the part `intake_agent`.** `src/adapters/claude-sdk/intake-agent.ts` (`runIntake` takes an optional sink and hands it each `words` event's blocks); `src/adapters/claude-sdk/intake.ts` (the seam passes `input.trace`); `src/stages/drive.ts` (the seam gets a sink that writes the run's rows). | Finding 4 | missing | – | AC-CA5.2 | **Red first:** the two `CAF4` tests: the seam hands the sink a `thinking` and a `model_turn` row with part `intake_agent`; the driver's rows hold them **Done 2026-12-20:** red at `a69a2c0`: no row from either. Now `IntakeInput.trace?` takes the sink and `runIntake` writes a row per `words` block, numbered by its steps; the seam passes `input.trace`; the driver builds its sinks with one `modelRows` function, so the intake gets the run's rows. Both green. No port type changed: `IntakeAgentInput.trace` was already there |
| CAF5 | **Typed text is redacted as whole values only.** `src/adapters/claude-sdk/loop.ts` (`redact`: one pass, longest value first, a value that starts or ends with a letter or digit is matched only where no letter or digit touches it). | Finding 5 | partial | – | AC-CA5.1 | **Red first:** the `CAF5` test with the values `e` and `hello`; `CA35`'s two tests pass unchanged **Done 2026-12-20:** red at `a69a2c0`: `I typ[typed]d [typed] and [typ[typed]d], … th[typed] r[typed]sult.` Now `redactTyped` makes one regular-expression pass, the longest value first, with a letter-or-digit look-around on each word-like edge. Green; `CA35`'s two tests pass unchanged |
| CAF6 | **The gate, and a commit of this round.** | CAF1–CAF5 | – | CAF1–CAF5 | AC-CA9.3 | `test_gate`, the typecheck, both `cas` checkers, `skill_sync.py check` and `okf_lint` exit 0; the parity file's sha256 is unchanged **Done 2026-12-20:** see "The gate" below |

### The gate (`CAF6`)

Run from the worktree root with no key and a fresh config folder, after `CAF5`:

- `test_gate` from `.sdd/binding.toml`: exit 0. Sixteen helpers' selftests PASS; 335 of 335 app tests (328 and the seven of `test/review-fixes.test.ts`), 0 skipped, 0 todo; the viewer's 33 tests, `OK`.
- `npm --prefix tooling/ldatm-app run typecheck`: exit 0.
- `cas_ap_check` with `--mirror docs/reference/claude-agent-sdk tooling/ldatm-app`: exit 0, 0 findings, the same 3 info as `CA73` (`loop.ts:250`, moved from 208 by the new function above it; `stream.ts:67`; `claude-run.ts:134`), 86 files. `cas_guard_check`: exit 0, 0 errors, 0 warnings, 86 files.
- `python3 tooling/skill-sync/skill_sync.py check`: exit 0, 12 families, 0 drifted.
- `okf_lint.py`: exit 0, 2 bundles, 0 warnings, 0 failures.
- The parity file's sha256 is `d1276bb…c9d540`, unchanged. `git diff --stat` is empty on `src/tools.ts`, `src/plan-schema.ts`, `src/adapters/claude-sdk/tools-sdk.ts`, `prompts/`, `tooling/ldatm-skills-bundle/`, `package.json`, the lock file, `prototype/` and `.claude/launch.json`. No existing assertion changed; the seven new tests are in a new file.

### What this round changes beside its findings

- **Wave 7's open reading 3** (on an events-only page a Claude turn's words come after its calls) mostly no longer holds: since `CAF3` a turn's words reach the file before its first call's rows, when the adapter has read them by then. The viewer's tests are unchanged and pass. The reading's text above is not edited (append-only).
- **A result after the loop's stop** (`CAF1`): a `terminal` or `paused_review` result that comes back after the adapter stopped itself ends nothing, as in the runner. A `finalize` that exited 0 still makes the run `authored`, as it did in the runner, since the helper has already written `status: authored`.

### For the owner: not fixed in this round

Each is in the [review hand-over](ldatm-author-claude-adapter-review.handoff.md) with its scenario and fix. None was touched.

1. **Finding 3 (b): a turn with no text or thinking doesn't move the tool rows' turn.** Giving the driver the turn another way changes the port, which is out of draft: an amendment to ADR 0028.
2. **Finding 6: the intake agent's spend is lost from the caps when its report can't be written.** It predates this change (the runner did the same).
3. **Finding 7 (nit):** a read segment's `tool_deferred` result with no deferred call, or a `success` whose API error is a usage limit, now leaves the run paused, where the runner counted it sent.
4. **Finding 8 (nit):** the adapter checks a resume token's shape after the helper's `resume` has removed the pause.
5. **Finding 9 (nit):** FF-28.10 looks for the type's name, not for a call of `run`.
6. **Finding 10 (nit):** FA42 doesn't scan `loop.ts` or `stages/dispatcher.ts`. Its file list is part of its assertion (AC-CA1.2).
7. **Finding 11 (nit):** `stop_loss_minutes`'s minutes are read when the loop returns, not when the cap fired.
8. **Finding 12 (nit):** the parity recorder doesn't hold the query's prompt, its options or the events file. Recording them means re-recording `test/fixtures/claude-parity.json`, which only the owner may approve.
9. **Finding 13 (nit):** the driver keeps its own exit-code table beside `exitCodeFor`.
10. **Finding 14 (nit):** typed text named in a turn before the one that types it stays in clear in that turn's row. It depends on a reading of AC-CA5.1. `CAF3`'s earlier flush doesn't change it.

Wave 7's open readings 1 and 10 stay as they are: they are the owner's next piece of work.
