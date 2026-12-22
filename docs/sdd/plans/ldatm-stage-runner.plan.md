---
type: plan
title: 'Plan: unit B — the stage runner'
description: >-
  PLAN-OK 2026-12-20. The owner accepted it as drafted; it was revised for
  the owner's answers E3, E7 and E10, and the owner confirmed the revisions
  the same day. The
  plan for the spec ldatm-stage-runner: the design choices and what each
  rejected, the files, the data shapes the spec leaves open, six build waves
  for an unattended build, the governance table of fitness functions FF-31.1
  to FF-31.13, and the seams that need the owner. The runner is a new folder
  under src/, four new port files, four new adapter folders and one new first
  argument at the composition root. It runs intake, author, replay and
  report; resolve stays with the skill path. Two engines are built: the
  plain loop in wave 3, before any package, and LangGraph in wave 4.
tags: [sdd, plan, mobile-test-automation, ldatm, stage-runner, langgraph, ports-and-adapters]
---

# Plan: unit B — the stage runner

**Status:** **PLAN-OK — 2026-12-20, by the owner.** Asked whether they accept the plan (item S2 of [the approval sheet](ldatm-stage-runner.approval-sheet.md)), the owner answered "Accept the plan". Three other answers of the same sitting changed the text (E3, E7 and E10), so the revisions went back to the owner once. Asked "Do you confirm the stage runner's revisions and its seven new defaults?", the owner answered "Confirm all". From [the spec](../specs/ldatm-stage-runner.spec.md), SPEC-OK 2026-12-20 by the same two answers. The text is as it was when the owner confirmed it (commit `c6a25bf`). No task has been started: by the owner's answer X1 ("Yes, that order") the build comes after the build, review and fixes of track A, step 2. The sheet holds every answer in the owner's words and lists what the revisions changed.

**With it:** [the task list](ldatm-stage-runner.tasks.md), [ADR 0031, Accepted 2026-12-20](../../architecture/adrs/application/mobile-test-automation/0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md) and [the permission policy, approved 2026-12-20](ldatm-stage-runner.permission-policy.md).

## 1. Design choices

Each names what it buys and the simpler thing it was chosen over.

1. **The run folder routes; the engine only steps.** One function, `routeOf(runDir)`, answers what is next. Every node and every edge calls it. *Rejected:* edges that follow the graph's own state. The probe's S4 shows that shape runs a device stage twice after a crash.
2. **One wait node holds every pause.** A stage reports `paused` as its outcome and never calls the engine. *Rejected:* `interrupt()` inside each stage node, which is what LangGraph's examples show. The probe's S1 shows it calls the stage twice per resume and crosses resumes.
3. **The engine sits behind a port, and both engines are built.** This is the new abstraction (the G1 case). It buys three things: LangGraph is imported in one folder; one shared suite tests every engine; and the plain loop is a fallback with no package. *Rejected in the first draft:* the graph written straight into the runner. *Changed by the owner's answer E10:* the first draft built one engine; "Build both" makes the port carry two.
4. **The process ends at a pause.** A resume is always a new advance from the files. `--wait` is a loop around that, not a second path. *Rejected:* a process that sleeps on the pause. It would hold a lock and need its own recovery path.
5. **The Author stage is used as built.** It wraps itself already. The generic wrapper passes it through by a marker on the function. *Rejected:* moving the Author stage under the generic wrapper, which would change the driver that track A just settled.
6. **The three Python stages are thin.** A stage function decides which helper command to run from the files, runs it through the helper-runner port, and reports what the files show. It parses no helper output beyond what today's skills read. *Rejected:* porting helper logic into TypeScript.
7. **Routing reads few fields; the contract checks the rest.** The routing function reads presence and three status fields. A folder that looks right and isn't is caught by the next stage's entry check, with the rule's id. *Rejected:* a routing function that validates, which would be a second checker.
8. **One lock for the runs folder, one stop file per run.** *Rejected:* a stop by process id (a reused id could end the wrong process), and a per-device permit (T4 is open).
9. **One composition root.** `cli.ts` gains the first argument `run`. *Rejected:* a second entry file, which would need the import rule widened.
10. **The plain loop is written first, with the shared suite.** Wave 3 has no package yet, so the suite is proven on the forty-line engine. LangGraph's engine in wave 4 then starts red against a suite that exists. *Rejected:* the plain loop as an afterthought in wave 6, which would let the suite be shaped by LangGraph's behaviour.
11. **The composition root loads the LangGraph adapter only when that engine is asked for.** A dynamic import inside its branch. *Rejected:* a static import, which would load 21 packages for a run on the plain loop and make it no fallback when one of them breaks.
12. **Resolve is not a node.** By the owner's answer E3. The routing function answers `blocked` when a walkthrough is wanted and its file is missing. *Rejected by the owner:* a resolve node that pauses for the walkthrough.
13. **A helper that asks is left alone.** By the owner's answer E7. The intake helper's retry-or-stop page is served by the helper as today; the runner's cap of 600 seconds bounds the wait. *Rejected by the owner:* a `--no-ask` flag on the helper.

## 2. Files

**New**

| File | What it holds |
|---|---|
| `src/ports/checkpoint.ts`, `helper-runner.ts`, `engine.ts`, `run-commands.ts` | Types only (spec §8, DR-SR8) |
| `src/runner/route.ts` | `routeOf`, `nextStage`, `openPause`. Pure |
| `src/runner/with-contract.ts` | The generic wrapper and the marker |
| `src/runner/stages/intake.ts`, `replay.ts`, `report.ts` | The three stage functions. No `resolve.ts` (E3) |
| `src/runner/advance.ts` | One advance: lock, route, engine, result |
| `src/runner/lock.ts`, `stop.ts` | DR-SR6 |
| `src/runner/commands.ts` | `RunCommands` over the above |
| `src/adapters/helper-exec/runner.ts` | The helper runner over `src/exec.ts` |
| `src/adapters/checkpoint-file/files.ts` | `CheckpointFiles` on disk |
| `src/adapters/plain-loop/engine.ts` | The plain loop, about forty lines (E10) |
| `src/adapters/langgraph/tracing-off.ts`, `saver.ts`, `graph.ts`, `engine.ts` | The LangGraph engine, the default |
| `test/support/stand-in-helpers.ts`, `engine-suite.ts`, `runner-child.ts`, `fixtures/runs/*` | Stand-ins, the shared engine suite, the child-process harness, hand-written run folders |
| `test/runner-*.test.ts` | The tests the task list names |

**Changed**

| File | Change | Note |
|---|---|---|
| `src/ports/stage.ts` | The pause kind gains one value, `approval` | An amendment to ADR 0028 (sheet A4) |
| `src/wire/events.ts` | `PausedRow` and `ResumedRow` kinds gain the same one | Schema stays 1 |
| `src/wire/reasons.ts` | Five codes; their exit codes | Sheet A5 |
| `src/wire/limits.ts` | `RUNTIME_PACKAGES` becomes five names; `ENGINE_NAMES`; helper time caps; the step bound | Owner's text for the package list (sheet D1) |
| `src/stages/contract.ts` | The stage's name becomes a parameter | The Author's calls don't change |
| `src/cli.ts`, `src/args.ts` | The first argument `run`, its four subcommands, and `--engine` | Without `run`, as today |
| `package.json`, `package-lock.json` | Three dependencies | Only to the text accepted on the sheet (D1) |
| `test/packages.test.ts` | Its expected list and its count | The one existing assertion this unit changes |
| `_ldatm/schemas/stage-contract.json` | Three stages' rules applied (DR-SR3), five reasons | Starts an eval version (sheet C1) |
| `_ldatm/stage_contract.py` | Ten check functions, the rule group, the claimed-outcome filter, selftest cases | The same |

Two helper files change, not three. The first draft added a `--no-ask` flag to `intake_form.py`; the owner's answer E7 ("Let helpers ask") removed it.

**Not changed:** `_ldatm/intake_form.py`, `_ldatm/resolve_studio.py`, `src/stages/drive.ts`, `src/stages/author.ts`, `src/stages/dispatcher.ts`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/*`, every Author adapter, the viewer, `stage_tally.py`, the skills' own text, `.ldatm/binding.toml`.

## 3. Data shapes the spec leaves open

**The marker.** `withContract` sets a property on the function it returns, keyed by a module-private `Symbol`. `isContracted(fn)` reads it. The Author stage function is marked where the composition root builds it.

**Helper commands.** Each as an argument list handed to the helper runner.

| Stage | When | Command | Cap |
|---|---|---|---|
| start command | Before the first advance | `intake_form.py preflight --subjects-root <root> --test <name> --platform <p> [--app] [--env] [--profile]` | 60 s |
| intake | No `intake.json` | `intake_form.py start --run-dir <dir> --subjects-root <root>` | 10 s |
| intake | Approved, not provisioned | `intake_form.py provision --run-dir <dir> --subjects-root <root>`, with no flag about asking. When the intake's policy `on_subject_unreachable` is `ask`, the helper serves its retry-or-stop page and waits inside this call (`intake_form.py:1541`) | 600 s, the page's wait included (AC-SR3.8) |
| replay | | `<appium_python> <run_dir>/<script> --runs <n> --replay --ledger <root>/ledger/authored.jsonl`, with `<n>` 1 for `single` and 20 for `rehearsal` | 900 s for each run |
| report | | `report_build.py build --run-dir <dir> --subjects-root <root>`, then `schema_check.py check verdict <dir>/verdict.json` | 120 s each |

`<appium_python>` comes from `.ldatm/binding.toml` through `src/binding.ts`, as the Author's tools get it. The caps are proposals; the first wave checks them against the helpers' own timeouts.

**The engine's state.** `{ run_id: string, stage: StageName | null, segment: number, pause: { kind, id } | null }`. Nothing else, ever (DR-SR5).

**The step bound.** 12 for one advance: four stages, their pauses, and slack. With AC-SR12.2 (a stage runs once in an advance) a correct engine doesn't reach 12, so the shared suite tests the bound by handing the engine a smaller one.

**The engine's name.** `ENGINE_NAMES = ["langgraph", "plain"]` in `src/wire/limits.ts`. `--engine` is checked against it; absent means `langgraph`. LangGraph's own recursion limit is set to the same number.

**The stop poll.** One timer in `advance.ts`, one second, cleared when the advance ends.

## 4. The design, in one picture

```
cli.ts (composition root)
  ├─ (no `run`)  → the Author command, as today
  └─ run start|resume|stop|status → runner/commands.ts  (RunCommands)
                                         │
        runner/advance.ts ── lock.ts (runs folder) ── stop.ts (run folder)
            │
            ├─ runner/route.ts ── reads the run folder only ──► next stage | done | blocked
            │
            ├─ StageEngine (port) ◄── adapters/plain-loop/engine.ts   (--engine plain: a loop, no checkpoint)
            │                     ◄── adapters/langgraph/engine.ts    (the default; loaded only when asked for)
            │        graph.ts:  START ─► [stage node] ─► route ─► [stage node] … ─► END
            │                              │  paused
            │                              ▼
            │                          [wait node]  interrupt(pointer) ── process may exit
            │        saver.ts ── CheckpointFiles (port) ◄── adapters/checkpoint-file/
            │                                                  <run>/runner-checkpoint/
            └─ stages, each through withContract:
                 intake ─┐
                 replay  ├─ runner/stages/*.ts ── HelperRunner (port) ◄── adapters/helper-exec/
                 report ─┘                                                  └─► Python helpers
                 (resolve: not a node. A wanted walkthrough with no trace file is a blocked route)
                 author ──── stages/author.ts, as built (its own wrapper, its own loop port)

Every wrapped stage: entry check → stage_started → stage fn → exit check → stage_ended
                     (stage_contract.py)                                    (run-events.jsonl)
```

## 5. Waves

One wave per session, at most eight tasks, a gate task last. Every check runs with no key and no device.

| Wave | What it builds | Needs a new package | Ends with |
|---|---|---|---|
| 1 | Re-grounding; the reasons, the kinds, the port files; the fixture folders; routing | No | The routing table test green |
| 2 | The contract for three stages: the checker's functions, the applied rules, the generic wrapper | No | Every stage the runner runs checked in and out on fixtures |
| 3 | The helper runner, the three stage functions, the shared engine suite and the plain loop | No | The plain loop green on the shared suite |
| 4 | The packages, tracing off, the checkpoint files, the saver, the graph, the LangGraph engine | **Yes** | The LangGraph engine green on the same suite |
| 5 | The advance, the lock, the stop, the commands, `--wait`, a whole run over processes | No more | The golden file green |
| 6 | The chaos fixtures, adopted runs, the readers, the policy probe, the close | No more | Every gate green |

**Both engines are built (the owner's answers H2 and E10).** The plain loop and the shared suite are task `SR37` in wave 3. The LangGraph engine is wave 4 and must pass that suite. The `--engine` option is in `SR54`. The whole-run test (`SR56`) and the chaos fixtures (`SR61`) run once for each engine, and `SR63` resumes a run under the other engine in both directions.

**After wave 6:** one code review session, then one fix session (tracks plan, R8).

## 6. The governance table

| Id | What it checks | Kind | Wave | Test file | Blocks |
|---|---|---|---|---|---|
| FF-31.1 | Imports: `@langchain/*` in one folder; runner and ports import no adapter; the root loads the LangGraph adapter only in its branch | Reads source | 4, 5 | `import-rules.test.ts` | Yes |
| FF-31.2 | Each stage function runs with no engine; every stage the engine gets is wrapped | Fixture | 3, 5 | `runner-stages.test.ts` | Yes |
| FF-31.3 | The routing table, twice; agreement with `stage_tally.py` | Fixture | 1 | `runner-route.test.ts` | Yes |
| FF-31.4 | Checkpoint files: allowed keys, size, whole or absent, discard stays in its folder | Fixture | 4 | `runner-checkpoint.test.ts` | Yes |
| FF-31.5 | Each device effect once across pauses; a resume for another run or pause refused | Fixture | 5 | `runner-e2e.test.ts` | Yes |
| FF-31.6 | Checkpoint deleted, damaged or stale: same stages | Fixture | 6 | `runner-chaos.test.ts` | Yes |
| FF-31.7 | Tracing asked for by the shell: no tracer, no outbound call | Fixture | 4 | `runner-tracing.test.ts` | Yes |
| FF-31.8 | A second runner refused; a paused run holds no lock | Fixture | 5, 6 | `runner-lock.test.ts` | Yes |
| FF-31.9 | No node has a retry policy | Fixture | 4 | `runner-graph.test.ts` | Yes |
| FF-31.10 | `dependencies` is exactly DR-SR9's list | Reads source | 4 | `packages.test.ts` | Yes |
| FF-31.11 | The chaos fixtures of DR-SR7 | Fixture | 6 | `runner-chaos.test.ts` | Yes |
| FF-31.12 | The golden file of stage rows | Fixture | 5 | `runner-e2e.test.ts` | Yes |
| FF-31.13 | Both engines pass the shared suite; a run changes engine at a pause with the same effects | Fixture | 3, 4, 6 | `runner-engines.test.ts` | Yes |

**Manual, by the owner:** the first live run of the runner on a device, and the first on Android. Neither is part of the build.

**Ungoverned, and said so:** that the skill path takes no lock; that a LangGraph bump is noticed only when someone bumps it.

## 7. Seams that need the owner first

| Seam | Why | Sheet |
|---|---|---|
| Building at all | ADR 0021's hold | H1 |
| Three packages in `package.json` | ADR 0021's package list | P1 to P3, D1 |
| The port's pause kinds | ADR 0028, rule 2 | A4 |
| The card no longer first | ADR 0027, rule 9 | A3 |
| The reasons list and three stages' rules | ADR 0029 | A5, A6 |
| The helpers' bundle changes | The eval binding's `version_files` | C1 |
| The runner may start an agent run | The permission policy | S5 |

A wave that reaches one of these without the owner's answer stops and parks the task.

**All seven were answered on 2026-12-20.** Three answers changed the drafts, so one more gate came first: the owner's confirmation of the revisions (gate G0 of the task list). The owner gave it the same day: "Confirm all". The task list's gates table holds each answer.

## 8. Risks to the build

| Risk | What the plan does |
|---|---|
| A helper's command or flag differs from what this plan read | `SR10` re-grounds every command of §3 before code |
| The typed saver doesn't fit `BaseCheckpointSaver` 1.2.3 | `SR43` is its own task, red first on the probe's flow. Three fails park it and wave 4's gate reports it |
| The three stages' rules refuse folders of real shape | `SR14` writes the fixture folders from the helpers' own schemas and selftest outputs, not from memory |
| The child-process chaos tests are slow or flaky | Each case is one start and one resume on stand-ins; the harness has a ten-second cap a case |
| Track A, step 2 lands changes in the same files first | The branch is stacked on it. `SR10` reads what is there |
| The two engines behave differently in a case the suite lacks | The suite is written before either engine passes it, and the whole-run and chaos tests run for both |
| A stand-in can't show the retry page's real wait | `SR31` uses a stand-in that waits past the cap. The real page is the owner's to try on a device |

## 9. Constitution check

- **Single responsibility:** routing answers what is next; the wrapper checks and records; a stage function runs one helper; the engine steps; the commands compose.
- **Dependency direction:** `runner/` depends on ports and wire. Adapters depend on ports. Only `cli.ts` knows an adapter.
- **Open/closed:** a second engine, a second checkpoint store or a second helper runner is a new adapter.
- **Liskov:** every engine passes the same suite; every stage function has the one `StageFn` shape.
- **Testability:** every check runs with no key, no device and no Python where a stand-in serves. Time and the process are handed in.
- **Security:** the runner adds no tool and no permission. Helpers run from argument lists. The policy table states what the runner may start.
- **Maintainability:** exact versions; one folder imports the package; the checkpoint is safe to lose.
- **Simplicity (A1):** no fan-out, no retry, no streaming, no pruning, no resolve stage. The one new abstraction is argued in §1, choice 3. The second engine is the owner's choice (E10), and is about forty lines.

No CRITICAL finding is known at drafting. The Stage-4 record is in [the task list](ldatm-stage-runner.tasks.md).
