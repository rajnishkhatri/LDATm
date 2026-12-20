---
type: plan
title: 'Plan: unit B — the stage runner'
description: >-
  DRAFT, not accepted. The plan for the spec ldatm-stage-runner: the design
  choices and what each rejected, the files, the data shapes the spec leaves
  open, six build waves for an unattended build, the governance table of
  fitness functions FF-31.1 to FF-31.12, and the seams that need the owner.
  The runner is a new folder under src/, four new port files, two new adapter
  folders and one new first argument at the composition root. The first three
  waves need no new package, so they hold whichever engine the owner picks.
tags: [sdd, plan, mobile-test-automation, ldatm, stage-runner, langgraph, ports-and-adapters]
---

# Plan: unit B — the stage runner

**Status:** **DRAFT — not accepted.** Agent-drafted on 2026-12-20 from [the spec](../specs/ldatm-stage-runner.spec.md), itself a draft. No task has been started. The owner's answers are collected on [the approval sheet](ldatm-stage-runner.approval-sheet.md).

**With it:** [the task list](ldatm-stage-runner.tasks.md), [ADR 0031, Proposed](../../architecture/adrs/application/mobile-test-automation/0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md) and [the permission policy, not approved](ldatm-stage-runner.permission-policy.md).

## 1. Design choices

Each names what it buys and the simpler thing it was chosen over.

1. **The run folder routes; the engine only steps.** One function, `routeOf(runDir)`, answers what is next. Every node and every edge calls it. *Rejected:* edges that follow the graph's own state. The probe's S4 shows that shape runs a device stage twice after a crash.
2. **One wait node holds every pause.** A stage reports `paused` as its outcome and never calls the engine. *Rejected:* `interrupt()` inside each stage node, which is what LangGraph's examples show. The probe's S1 shows it calls the stage twice per resume and crosses resumes.
3. **The engine sits behind a port.** This is the new abstraction (the G1 case). It buys three things: LangGraph is imported in one folder; the chaos suite is written against the port and so tests any engine; and the owner's choice H2 costs one adapter, not a rewrite. *Rejected:* the graph written straight into the runner. It would be about thirty lines shorter and would tie every test to the package.
4. **The process ends at a pause.** A resume is always a new advance from the files. `--wait` is a loop around that, not a second path. *Rejected:* a process that sleeps on the pause. It would hold a lock and need its own recovery path.
5. **The Author stage is used as built.** It wraps itself already. The generic wrapper passes it through by a marker on the function. *Rejected:* moving the Author stage under the generic wrapper, which would change the driver that track A just settled.
6. **The four Python stages are thin.** A stage function decides which helper command to run from the files, runs it through the helper-runner port, and reports what the files show. It parses no helper output beyond what today's skills read. *Rejected:* porting helper logic into TypeScript.
7. **Routing reads few fields; the contract checks the rest.** The routing function reads presence and three status fields. A folder that looks right and isn't is caught by the next stage's entry check, with the rule's id. *Rejected:* a routing function that validates, which would be a second checker.
8. **One lock for the runs folder, one stop file per run.** *Rejected:* a stop by process id (a reused id could end the wrong process), and a per-device permit (T4 is open).
9. **One composition root.** `cli.ts` gains the first argument `run`. *Rejected:* a second entry file, which would need the import rule widened.

## 2. Files

**New**

| File | What it holds |
|---|---|
| `src/ports/checkpoint.ts`, `helper-runner.ts`, `engine.ts`, `run-commands.ts` | Types only (spec §8, DR-SR8) |
| `src/runner/route.ts` | `routeOf`, `nextStage`, `openPause`. Pure |
| `src/runner/with-contract.ts` | The generic wrapper and the marker |
| `src/runner/stages/intake.ts`, `resolve.ts`, `replay.ts`, `report.ts` | The four stage functions |
| `src/runner/advance.ts` | One advance: lock, route, engine, result |
| `src/runner/lock.ts`, `stop.ts` | DR-SR6 |
| `src/runner/commands.ts` | `RunCommands` over the above |
| `src/adapters/helper-exec/runner.ts` | The helper runner over `src/exec.ts` |
| `src/adapters/checkpoint-file/files.ts` | `CheckpointFiles` on disk |
| `src/adapters/langgraph/tracing-off.ts`, `saver.ts`, `graph.ts`, `engine.ts` | The LangGraph engine |
| `test/support/stand-in-helpers.ts`, `runner-child.ts`, `fixtures/runs/*` | Stand-ins, the child-process harness, hand-written run folders |
| `test/runner-*.test.ts` | The tests the task list names |

**Changed**

| File | Change | Note |
|---|---|---|
| `src/ports/stage.ts` | The pause kind gains two values | An amendment to ADR 0028 (sheet A4) |
| `src/wire/events.ts` | `PausedRow` and `ResumedRow` kinds gain the same two | Schema stays 1 |
| `src/wire/reasons.ts` | Six codes; their exit codes | Sheet A5 |
| `src/wire/limits.ts` | `RUNTIME_PACKAGES` becomes five names; helper time caps; the step bound | Owner's text for the list (sheet D1) |
| `src/stages/contract.ts` | The stage's name becomes a parameter | The Author's calls don't change |
| `src/cli.ts`, `src/args.ts` | The first argument `run` and its four subcommands | Without it, as today |
| `package.json`, `package-lock.json` | Three dependencies | Only to the text accepted on the sheet (D1) |
| `test/packages.test.ts` | Its expected list and its count | The one existing assertion this unit changes |
| `_ldatm/schemas/stage-contract.json` | Four stages' rules applied (DR-SR3), six reasons | Starts an eval version (sheet C1) |
| `_ldatm/stage_contract.py` | Eleven check functions, the rule group, the claimed-outcome filter, selftest cases | The same |
| `_ldatm/intake_form.py` | One flag on `provision`, `--no-ask`. Today the intake's own policy `on_subject_unreachable` decides whether the helper serves a retry-or-stop page and waits (`intake_form.py:1541`), and no flag overrides it. With the flag the helper records the failure and exits; a resume is the retry (CQ-SR7) | The same. Parked if it grows past the flag and its selftest case |

**Not changed:** `src/stages/drive.ts`, `src/stages/author.ts`, `src/stages/dispatcher.ts`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/*`, every Author adapter, the viewer, `stage_tally.py`, the skills' own text, `.ldatm/binding.toml`.

## 3. Data shapes the spec leaves open

**The marker.** `withContract` sets a property on the function it returns, keyed by a module-private `Symbol`. `isContracted(fn)` reads it. The Author stage function is marked where the composition root builds it.

**Helper commands.** Each as an argument list handed to the helper runner.

| Stage | When | Command | Cap |
|---|---|---|---|
| start command | Before the first advance | `intake_form.py preflight --subjects-root <root> --test <name> --platform <p> [--app] [--env] [--profile]` | 60 s |
| intake | No `intake.json` | `intake_form.py start --run-dir <dir> --subjects-root <root>` | 10 s |
| intake | Approved, not provisioned | `intake_form.py provision --run-dir <dir> --subjects-root <root>` | 600 s |
| resolve | | None (CQ-SR3) | |
| replay | | `<appium_python> <run_dir>/<script> --runs <n> --replay --ledger <root>/ledger/authored.jsonl`, with `<n>` 1 for `single` and 20 for `rehearsal` | 900 s for each run |
| report | | `report_build.py build --run-dir <dir> --subjects-root <root>`, then `schema_check.py check verdict <dir>/verdict.json` | 120 s each |

`<appium_python>` comes from `.ldatm/binding.toml` through `src/binding.ts`, as the Author's tools get it. The caps are proposals; the first wave checks them against the helpers' own timeouts.

**The engine's state.** `{ run_id: string, stage: StageName | null, segment: number, pause: { kind, id } | null }`. Nothing else, ever (DR-SR5).

**The step bound.** 12 for one advance: five stages, their pauses, and slack. LangGraph's own recursion limit is set to the same number.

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
            ├─ StageEngine (port) ◄── adapters/langgraph/engine.ts
            │        graph.ts:  START ─► [stage node] ─► route ─► [stage node] … ─► END
            │                              │  paused
            │                              ▼
            │                          [wait node]  interrupt(pointer) ── process may exit
            │        saver.ts ── CheckpointFiles (port) ◄── adapters/checkpoint-file/
            │                                                  <run>/runner-checkpoint/
            └─ stages, each through withContract:
                 intake ─┐
                 resolve ├─ runner/stages/*.ts ── HelperRunner (port) ◄── adapters/helper-exec/
                 replay  │                                                  └─► Python helpers
                 report ─┘
                 author ──── stages/author.ts, as built (its own wrapper, its own loop port)

Every wrapped stage: entry check → stage_started → stage fn → exit check → stage_ended
                     (stage_contract.py)                                    (run-events.jsonl)
```

## 5. Waves

One wave per session, at most eight tasks, a gate task last. Every check runs with no key and no device.

| Wave | What it builds | Needs a new package | Ends with |
|---|---|---|---|
| 1 | Re-grounding; the reasons, the kinds, the port files; the fixture folders; routing | No | The routing table test green |
| 2 | The contract for four stages: the checker's functions, the applied rules, the generic wrapper | No | Every stage checked in and out on fixtures |
| 3 | The helper runner and the four stage functions | No | Each stage called directly on stand-ins |
| 4 | The packages, tracing off, the checkpoint files, the saver, the graph, the engine | **Yes** | A run through two pauses in one test |
| 5 | The advance, the lock, the stop, the commands, `--wait`, a whole run over processes | No more | The golden file green |
| 6 | The chaos fixtures, adopted runs, the readers, the policy probe, the close | No more | Every gate green |

**If the owner picks the plain loop (H2).** Waves 1 to 3 stand as written. Wave 4 loses its package, saver and checkpoint tasks and builds a loop of about forty lines behind the same port. Waves 5 and 6 stand, with the checkpoint cases dropped from the chaos list.

**After wave 6:** one code review session, then one fix session (tracks plan, R8).

## 6. The governance table

| Id | What it checks | Kind | Wave | Test file | Blocks |
|---|---|---|---|---|---|
| FF-31.1 | Imports: `@langchain/*` in one folder; runner and ports import no adapter | Reads source | 4 | `import-rules.test.ts` | Yes |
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

**Manual, by the owner:** the first live run of the runner on a device, and the first on Android. Neither is part of the build.

**Ungoverned, and said so:** that the skill path takes no lock; that a LangGraph bump is noticed only when someone bumps it.

## 7. Seams that need the owner first

| Seam | Why | Sheet |
|---|---|---|
| Building at all | ADR 0021's hold | H1 |
| Three packages in `package.json` | ADR 0021's package list | P1 to P3, D1 |
| The port's pause kinds | ADR 0028, rule 2 | A4 |
| The card no longer first | ADR 0027, rule 9 | A3 |
| The reasons list and four stages' rules | ADR 0029 | A5, A6 |
| The helpers' bundle changes | The eval binding's `version_files` | C1 |
| The runner may start an agent run | The permission policy | S5 |

A wave that reaches one of these without the owner's answer stops and parks the task.

## 8. Risks to the build

| Risk | What the plan does |
|---|---|
| A helper's command or flag differs from what this plan read | `SR10` re-grounds every command of §3 before code |
| The typed saver doesn't fit `BaseCheckpointSaver` 1.2.3 | `SR43` is its own task, red first on the probe's flow. Three fails park it and wave 4's gate reports it |
| The four stages' rules refuse folders of real shape | `SR14` writes the fixture folders from the helpers' own schemas and selftest outputs, not from memory |
| The child-process chaos tests are slow or flaky | Each case is one start and one resume on stand-ins; the harness has a ten-second cap a case |
| Track A, step 2 lands changes in the same files first | The branch is stacked on it. `SR10` reads what is there |

## 9. Constitution check

- **Single responsibility:** routing answers what is next; the wrapper checks and records; a stage function runs one helper; the engine steps; the commands compose.
- **Dependency direction:** `runner/` depends on ports and wire. Adapters depend on ports. Only `cli.ts` knows an adapter.
- **Open/closed:** a second engine, a second checkpoint store or a second helper runner is a new adapter.
- **Liskov:** every engine passes the same suite; every stage function has the one `StageFn` shape.
- **Testability:** every check runs with no key, no device and no Python where a stand-in serves. Time and the process are handed in.
- **Security:** the runner adds no tool and no permission. Helpers run from argument lists. The policy table states what the runner may start.
- **Maintainability:** exact versions; one folder imports the package; the checkpoint is safe to lose.
- **Simplicity (A1):** no fan-out, no retry, no streaming, no pruning, no studio driving. The one new abstraction is argued in §1, choice 3.

No CRITICAL finding is known at drafting. The Stage-4 record is in [the task list](ldatm-stage-runner.tasks.md).
