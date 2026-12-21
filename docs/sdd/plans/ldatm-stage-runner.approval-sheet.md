---
type: plan
title: 'Approval sheet: unit B — the stage runner'
description: >-
  The owner's sitting on unit B, the stage runner. All 37 items were answered
  on 2026-12-20, and each answer is recorded here in the owner's words. Three
  answers changed the drafts (E3: resolve leaves the runner; E7: a helper may
  ask; E10: both engines are built), so the last section, "Revisions after
  the sitting", lists every criterion, rule, task and number that changed and
  the seven new defaults taken. The owner confirmed that section and the
  seven defaults the same day: "Confirm all". The documents are accepted as
  revised. The build has not started.
tags: [sdd, plan, approval, mobile-test-automation, ldatm, stage-runner, langgraph]
---

# Approval sheet: unit B — the stage runner

**Where this stands.** All 37 items are answered, and the revisions are confirmed. The owner answered the 37 items on 2026-12-20, each on screen. Three answers changed the drafts (E3, E7 and E10), so the revisions and the seven new defaults went back to the owner once, the same day. Asked "Do you confirm the stage runner's revisions and its seven new defaults?", the owner answered **"Confirm all"**.

**What that settles.** The spec is SPEC-OK, the plan is PLAN-OK and the task list is TASKS-OK. ADR 0031 is Accepted. The permission policy is approved. ADR 0021 carries the dated note of A1 and A2. Each is dated 2026-12-20 and is as revised in commit `c6a25bf`. Nothing on this sheet is open.

**What it doesn't start.** The build. By the owner's answer X1 it comes after the build, review and fixes of track A, step 2.

**How to read the tables.** The first four columns are the items as the owner saw them. They are not changed, so that each answer stands beside the text it answered. Where an answer changed an item, the last column says so.

**In one paragraph.** The unit adds a runner that takes one test from intake to report in code: it asks the run folder what is next, checks every stage in and out, stops at each human step with the process ended, and resumes from the files. A probe showed LangGraph's pause fits in one shape under three rules, and that under those rules its checkpoint adds no durability. The build makes no live run.

## H. The two decisions that come first

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| H1 | **Is unit B built now?** ADR 0021 holds further app work until the arm-C pilot is reviewed; the hold was lifted for this spec only | Yes | Nothing in the runner depends on what the pilot finds, and the build makes no live run. Cost: about eight sessions spent before the pilot says whether the app's Author path is kept. To wait instead costs calendar time only | "Yes, build it now (Recommended)" |
| H2 | **Which engine?** (a) LangGraph 1.8.1, as decided in T3. (b) A plain loop of about forty lines behind the same port, with no package and no checkpoint | (a) if fan-out (T4) is the next thing built on it; otherwise (b). On this unit's criteria alone, (b) is enough | (a): 21 packages, a saver of our own to maintain, a known base for fan-out. (b): nothing to install and about 260 fewer lines; fan-out would be ours to write. Waves 1 to 3 are the same for both, so this can be answered as late as gate G4 | "LangGraph 1.8.1". The plain loop was the option marked as recommended; the owner chose LangGraph. See also E10 |

## S. The documents

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| S1 | [The spec](../specs/ldatm-stage-runner.spec.md) | Accept | 11 criteria groups, failure paths first; the probe's record; 23 features and checks, 7 of them declined | "Accept the spec". **Revised since** for E3, E7 and E10; **the revisions confirmed ("Confirm all"); SPEC-OK 2026-12-20** |
| S2 | [The plan](ldatm-stage-runner.plan.md) | Accept | One new folder, four port files, three adapter folders. One new abstraction, the engine port | "Accept the plan". **Revised since; the revisions confirmed ("Confirm all"); PLAN-OK 2026-12-20** |
| S3 | [The task list](ldatm-stage-runner.tasks.md) | Accept | Six waves, 47 tasks, then one review session and one fix session | "Accept the tasks". **Revised since; the revisions confirmed ("Confirm all"); TASKS-OK 2026-12-20** |
| S4 | [ADR 0031](../../architecture/adrs/application/mobile-test-automation/0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md), Proposed | Accept, with H2's answer written into it | Ten rules. It records that the checkpoint is dead weight by design | First: "walk me through proposed nodes, conditional nodes, full graph of langgraph stage runner". After a walk-through of the five stage nodes, the wait node and the route: "Accept ADR 0031". **Revised since; the revisions confirmed ("Confirm all"); Accepted 2026-12-20** |
| S5 | [The permission policy](ldatm-stage-runner.permission-policy.md), not approved | Approve | The Author stage starts by itself after a person's approval. Weakest row: an adopted run's edited intake is a warning, as today | "Approve the policy". **Revised since; the revised rows confirmed ("Confirm all"); approved 2026-12-20** |

## A. Amendments by reference

No accepted text is edited by these drafts.

| Id | Accepted text | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| A1 | ADR 0021's hold, for the stage runner | Add the dated note below when ADR 0031 is accepted | The hold stays for the console | "Add the note". Added to ADR 0021 on 2026-12-20, at ADR 0031's acceptance, as written below with the dates filled in |
| A2 | ADR 0021: "No other runtime dependency" | The same note | Five packages named instead of two. Not needed if H2 is (b) | "Accept the change" |
| A3 | ADR 0027, rule 9, and AC-AP5.5: the card is the first row | Accept | In a runner-made run the intake's rows come first, because the card needs the approved intake. Readers find the card by type already | "Accept" |
| A4 | ADR 0028, rule 2, and ADR 0027's `paused` and `resumed` rows: the pause kinds | Accept two more, `approval` and `walkthrough` | The port's type changes for the first time since it left draft. The schema number stays 1 | "Accept the two kinds". **Changed by E3: one kind, `approval`** |
| A5 | ADR 0029 and DR-AP3: the closed list of reasons | Accept six more (spec DR-SR4) | 32 codes instead of 26. A stop in the Author stage still writes `runner_error` (E6) | "Accept the six codes". **Changed by E3: five codes, 31 in all** |
| A6 | ADR 0029: the other four stages' rules | Apply them, with the six changes of spec DR-SR3 | Eleven new check functions. The first cut had six faults found by reading; real folders may show more | "Apply them". **Changed by E3: three stages, five changes, ten check functions** |

**A1 and A2, the note proposed for ADR 0021** (the dates were the owner's to fill). Its text was not changed by the revisions. It is in ADR 0021 since 2026-12-20, with each `DATE` below set to 2026-12-20 and no other word changed:

```markdown
**Amendment note — DATE.** Amended by [ADR 0031](0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md) (Accepted DATE) on two points. (1) The review of the arm-C pilot no longer comes before the stage runner: the owner allowed that unit to be built on DATE. It still comes before the console and any other further app work. (2) "No other runtime dependency" becomes: exactly five runtime packages, each an exact version: the two above, `@langchain/langgraph` 1.8.1, `@langchain/core` 1.5.6 and `@langchain/langgraph-checkpoint` 1.2.3. LangChain's tracing is switched off in code and no hosted tracing platform is used. The decision is otherwise unchanged.
```

The link in it is written from ADR 0021's own folder. A line for ADR 0021's Notes section would say: `Amendment note: DATE / agent, at ADR 0031's acceptance by the owner / dated note linking ADR 0031 (the stage runner; three packages); decision otherwise unchanged.`

## P. Packages

All MIT, as the registry states. None has an install script. Not needed if H2 is (b).

| Id | Package | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| P1 | `@langchain/langgraph` **1.8.1** | Accept with H2 (a) | The graph and the interrupt | "Accept 1.8.1" |
| P2 | `@langchain/core` **1.5.6** | Accept with P1 | P1's peer. It holds the tracing switch, and brings `langsmith` 0.16.1, the hosted-tracing client the runner never calls | "Accept 1.5.6" |
| P3 | `@langchain/langgraph-checkpoint` **1.2.3** | Accept with P1 | The saver's base class. Named directly because P1 doesn't re-export all the saver needs | "Accept 1.2.3" |
| P4 | 18 more by the lock file: `@langchain/langgraph-sdk` 1.18.3 (with `eventemitter3` 5.0.4, `p-queue` 9.3.5, `p-timeout` 7.0.2), `@langchain/protocol` 0.0.21, `@standard-schema/spec` 1.1.0, `@types/json-schema` 7.0.15, `@cfworker/json-schema` 4.1.9, `base64-js` 1.5.1, `eventemitter3` 4.0.7, `is-network-error` 1.3.2, `js-tiktoken` 1.0.21, `langsmith` 0.16.1, `mustache` 4.2.0, `p-finally` 1.0.0, `p-queue` 6.6.2, `p-retry` 7.1.1, `p-timeout` 3.2.0 | Accept with P1 | 68 MB on disk. They run in the process that holds the model key | "Accept the 18" |
| P5 | `@langchain/langgraph-checkpoint-validation` 1.2.1 | Don't add | It would bring `vitest` and `yargs`. Our own tests of the saver instead; LangGraph's own suite is then not run | "Leave it out (Recommended)" |

## C. Files the eval binding names, and the eval version

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| C1 | The helpers' folder changes: `stage_contract.py` (eleven checks, the rule group), `schemas/stage-contract.json` (four stages applied, six reasons), `intake_form.py` (one flag, `provision --no-ask`) | Accept. **One eval version, cut once by the owner after wave 3,** when the last of the three has changed | Any change under the helpers' folder starts a version. No rule of the Author stage changes, apart from the fresh-folder warning no longer counting the events file. Until the version is cut, runs on the new code have none of their own | "Accept, one version after wave 3". **Changed by E3 and E7: two helper files, not three** |
| C2 | Nothing a model reads changes: the skills' text, the prompts, `tools.ts`, `tools-sdk.ts`, `plan-schema.ts` | Note | The runner's own files are not proposed for `version_files`, as the Author's driver isn't there today | "Confirm" |

## D. The owner's files, with the exact proposed text

| Id | File | Recommendation | Exact text, and trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| D1 | `tooling/ldatm-app/package.json`, the `dependencies` block | Accept with H2 (a), applied by task `SR40` | Below | "Accept that text" |
| D2 | `tooling/ldatm-app/package-lock.json` | Regenerated from D1 by `npm install --package-lock-only --ignore-scripts` | The owner reviews its diff: 21 new entries, the versions of P1 to P4 | "Accept" |
| D3 | `.sdd/binding.toml` | No change | The gates pick up the new tests by their file pattern | "Confirm: no change" |
| D4 | The CI workflow | No change | Its `npm ci` step installs 21 more packages on each run | "Confirm: no change" |
| D5 | The subjects workspace's `.eval/binding.toml`, `.ldatm/binding.toml`, `.cas/binding.toml` | No change | See C2 | "Confirm: no change" |

**D1** (not changed by the revisions):

```json
  "dependencies": {
    "@anthropic-ai/claude-agent-sdk": "0.3.337",
    "@langchain/core": "1.5.6",
    "@langchain/langgraph": "1.8.1",
    "@langchain/langgraph-checkpoint": "1.2.3",
    "zod": "4.6.7"
  },
```

## E. Clarify defaults taken

None was asked before the sitting; each had a safe default. The spec's §15 has the reasons.

| Id | Default taken | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| E1 | The process ends at a pause; `--wait` is the opt-in (`CQ-SR1`) | Keep | A caller must resume. A paused run holds nothing | "Keep: the process ends" |
| E2 | The runner may delete its own stale checkpoint files, inside the run folder (`CQ-SR2`) | Keep | The one thing in a run folder that is ever deleted. They hold nothing the folder lacks | "Keep: it may delete them" |
| E3 | The runner doesn't drive the resolve studio; it waits for the skill path's trace file (`CQ-SR3`) | Keep | Resolve still needs a skill agent | First: "explain with visual flow diagram how option A and B will work? i will decide after reviewing it". After the two flows: "lets not work on resolve stage. current resolve is not intuitive. we will fix in future. keep resolve in backlog for now". To the follow-up, what the runner should do when an intake asks for a walkthrough and no trace file is there: "Leave resolve out (Recommended)". **Changes the drafts** |
| E4 | A failed Author stage goes to report; no loop back through resolve (`CQ-SR4`) | Keep | The lifecycle table's `resolve_studio` loop isn't in the runner | "Keep: go to report" |
| E5 | One runner at a time for a runs folder (`CQ-SR5`) | Keep | No two devices at once until T4 is settled | "Keep: one at a time" |
| E6 | A stop in the Author stage writes today's `runner_error` row; the driver isn't changed (`CQ-SR6`) | Keep for now | A tally counts such a stop as a runner error | "Keep for now" |
| E7 | No helper asks a person inside a segment; provisioning stops instead, and a resume is the retry (`CQ-SR7`) | Keep | An intake whose policy says "ask" gets a failed stage and a resume, not a retry page | "Let helpers ask". To the follow-up, whether the 600-second cap on provisioning should still apply while the retry-or-stop page waits: "Keep the 600 s cap (Recommended)". **Changes the drafts** |
| E8 | The Author flags come from the command on every start and resume; no options file (`CQ-SR8`) | Keep | The caller must pass them each time | "Keep: from the command" |
| E9 | One composition root; `cli.ts` gains the first argument `run` (`CQ-SR9`) | Keep | One more branch in a file track A, step 2 also changes | "Keep: one root" |
| E10 | Only one engine is built (`CQ-SR10`) | Keep | The other answer to H2 is written only if picked | "Build both". **Changes the drafts** |

**The options the owner picked, as they read on screen.**

- **E3, "Leave resolve out":** "No resolve node, no 'walkthrough' pause kind, and resolve's contract rules are not applied. The run stops as blocked with a reason that names the walkthrough. You do it by the skill path as today and start the run again, and it goes on to the Author stage. A4 becomes one new pause kind and A6 three stages."
- **E7, "Let helpers ask":** "A helper may serve its own retry page and wait inside a stage. The runner's process then waits on a person outside the pause mechanism."
- **E7, "Keep the 600 s cap":** "If nobody answers the page within ten minutes, the intake stage ends as failed, the helper is stopped and the lock is freed. A resume tries provisioning again. The wait is bounded."
- **E10, "Build both":** "The plain loop is written as a second adapter of about forty lines and runs the same tests. It gives a fallback with no package, at the cost of a second engine to keep."

## X. Against the drafts of track A, step 2

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| X1 | Both units change `src/cli.ts`, `src/wire/limits.ts` and `schemas/stage-contract.json`. A2's "no new package" and "the table gains one name" are true of A2 alone | Build A2 first, as the stacked branches already say | An ordering note, not a conflict. If B were built first, A2's two statements would need a line each | "Yes, that order" |

## U. What stays unproven

| Id | Item | Recommendation | Trade-off | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| U1 | The runner on a device; on Android; with a real Author loop inside it; the typed saver against LangGraph's base class; LangGraph's own saver suite; fan-out; a LangGraph version bump; whether the four stages' rules fit every real folder | Accept as known gaps | The build shows the runner on stand-in helpers and the scripted loop only. The first live run is the owner's, after the build | "Acknowledged" |

---

## Revisions after the sitting

**The owner confirmed this section on 2026-12-20.** Shown the three groups of revisions (R1, R2, R3), the totals (89 criteria, 46 tasks, six waves), the seven new defaults one by one (N1 to N7) and the two gaps (a made-up trace file lifts the walkthrough block; no other run can start in that runs folder while the retry page waits), and asked "Do you confirm the stage runner's revisions and its seven new defaults?", the owner answered **"Confirm all"**.

It lists everything that differs between the text the owner first answered (commit `322621b`) and the text the owner confirmed (commit `c6a25bf`). Nothing else changed.

### R1. From E3: resolve leaves the runner

| What | Was | Is now |
|---|---|---|
| The stages the runner runs | Five | Four: intake, author, replay, report |
| The graph | Five stage nodes and the wait node | Four stage nodes and the wait node |
| The route, when the intake wants a walkthrough and `navigation-trace.json` is not there (DR-SR1, row 4) | Next stage `resolve` | `blocked`, reason `walkthrough_needed`, exit 2. With the file there, the route goes on to the Author stage. The route never answers `resolve` |
| AC-SR1.9 | Did not exist | New: the row above, as a criterion |
| AC-SR1.7 (agreement with the stage tally) | The two agree | The same, with the tally's `resolve` read as `intake` |
| AC-SR5.7 (the resolve stage function) | Paused with `walkthrough`, done when the file is there | Dropped. The id is kept, marked dropped |
| AC-SR5.4, AC-SR9.2 | Named intake, resolve, replay, report | Name intake, replay, report |
| New pause kinds (A4; DR-SR2; `PauseKind`) | Two: `approval`, `walkthrough` | One: `approval` |
| New reason codes (A5; DR-SR4) | Six, 32 in all | Five, 31 in all. `awaiting_walkthrough` is gone, because it was the paused code of the resolve stage. The five: `stage_done`, `awaiting_approval`, `provision_failed`, `helper_unavailable`, `run_stopped` |
| Stages whose contract rules become applied (A6; DR-SR3) | Four | Three: intake, replay, report. Resolve's three rules stay `applied: false`, untouched |
| Changes to the first-cut rules (DR-SR3) | Six | Five. The one about `resolve.exit.*` is gone |
| New check functions in `stage_contract.py` | Eleven, 22 selftest cases | Ten, 20 cases. `run_id_is_intakes` was resolve's and is not written |
| The spec's features table, F22 | "The runner drives the resolve studio itself: not now" | "Resolve in the runner: not now", with the owner's words |
| The spec's deferred list | "The runner driving the resolve studio" | "Resolve in the runner": the node, the stage function, the pause kind, the code, the three rules. With the owner's reason: "lets not work on resolve stage. current resolve is not intuitive. we will fix in future. keep resolve in backlog for now" |
| The plan's files and commands | `src/runner/stages/resolve.ts`; a resolve row in the commands table | Neither. `resolve_studio.py` is listed as not changed |
| Task `SR33` (the resolve stage function) | A task of wave 3 | Dropped, row kept |
| Tasks `SR11`, `SR12`, `SR13`, `SR14`, `SR15`, `SR20`, `SR21`, `SR36`, `SR63` | As first drafted | Reworded for the numbers above. `SR14` and `SR63` gain the walkthrough-wanted folder, with and without its trace file |
| The policy | Scope named no stages; no line on the walkthrough | Scope says the runner doesn't run resolve. One new line in the injection table: a made-up trace file lifts the block, and nothing in this unit stops that |
| ADR 0031 | "We will run the five stages"; rule 2 applied four stages' rules; rule 9 had no line on resolve | "four of the five stages"; rule 2 applies three; rule 9 says the route never goes to resolve. The title and the file's name are kept |

### R2. From E7: a helper may ask

| What | Was | Is now |
|---|---|---|
| AC-SR3.8 | "The runner shall never let a helper wait on a person inside a stage segment. A helper that would ask is called so that it stops instead, and the stage reports the outcome." | "The runner shall let no helper wait on a person inside a stage segment, with one exception: provisioning's own retry-or-stop page, which the intake helper serves when the approved intake's policy `on_subject_unreachable` is `ask`. The runner passes the helper no flag about asking. WHILE that page waits, the 600-second cap on provisioning applies. IF nobody answers within the cap, THEN the helper's process group shall be ended, the intake stage shall end `failed` with `helper_unavailable`, the runner shall release the lock, and a later resume shall try provisioning again." |
| AC-SR3.7 | Every human step uses a pause kind | The same, "with the one exception AC-SR3.8 names" |
| `intake_form.py` | One new flag, `provision --no-ask` | Not changed |
| Helper files this unit changes (C1) | Three | Two: `stage_contract.py` and `schemas/stage-contract.json` |
| Task `SR32` (the flag) | A task of wave 3 | Dropped, row kept |
| Task `SR31` (the intake stage function) | Three folder states and a failed provision | The same, plus: no flag about asking is passed, and a stand-in that waits as the page does is ended at its cap |
| The policy, rows 4, 5 and 6 | No helper waited on a person | Reworded for the exception |
| The policy, row 15 | Did not exist | New: a helper waits on a person while the runner holds the lock. Allowed in this one case, bounded at ten minutes. Its gaps: no other run can start in that runs folder during the wait; the wait shows as a live runner, not as a pause; a "retry" makes the helper try the device boot once more |
| ADR 0031, rule 3 | One pause for every human step | The same, with the one exception and its bound |
| The spec's risks and deferred list | No line on a helper's wait | One new risk (the lock is held during the wait). One new deferred item (a pause kind for the retry page) |

### R3. From E10 and H2: both engines are built, LangGraph the default

| What | Was | Is now |
|---|---|---|
| Engines built | One, LangGraph | Two: LangGraph, and the plain loop under `src/adapters/plain-loop/` |
| How ADR 0031 records the engine | "Its first form is LangGraph" | LangGraph is the owner's choice and the default. It says plainly that the sheet's recommendation was the plain loop unless fan-out came next, and that the owner also chose to build the plain loop |
| AC-SR12.1 to AC-SR12.8 | Did not exist | New group. A wrong engine name is refused; a stage runs at most once in an advance; no name means `langgraph`; both engines pass one shared suite; the plain loop keeps no checkpoint and writes no file; a run may change engine at a pause, both ways; with `plain` the LangGraph adapter is not loaded; a result names the engine |
| AC-SR3.1 and the AC-SR4 group | Read as holding for "the runner" | Say they hold for an engine that keeps a checkpoint |
| The command seam (DR-SR8) | No engine option | `--engine langgraph` or `--engine plain` on `start` and `resume`; `engine` in `RunOptions`; `engine` in every result but `refused` |
| The spec's §8 | Said what an engine may not do | Also says the three steps every engine follows |
| Chaos points (DR-SR7) | For the one engine | Points 1 to 3 for both; points 4 and 5 for LangGraph |
| Fitness functions | Twelve | Thirteen. FF-31.13 is new: both engines pass the shared suite, and an engine change at a pause has the same effects. FF-31.1 also checks that the root loads the LangGraph adapter only in its own branch |
| The spec's features table | 23 rows | 24. F24 is new: the plain loop as a second engine. Seven are still declined |
| Task `SR37` | Did not exist | New, in wave 3: the shared engine suite and the plain loop |
| Tasks `SR44`, `SR54`, `SR56`, `SR61`, `SR63` | As first drafted | `SR44`: the LangGraph engine must pass `SR37`'s suite. `SR54`: `--engine`. `SR56` and `SR61`: run for both engines. `SR63`: a run resumed under the other engine, both ways |
| The plan's design choices | Nine | Thirteen. Choice 3 is rewritten; 10 to 13 are new |
| The plan's adapter folders | Three | Four |
| The policy, rows 10 and 16 | Row 10 had no line on the plain engine; row 16 did not exist | Row 10: with `plain`, the LangGraph adapter isn't loaded. Row 16, new: choosing the engine grants nothing |
| ADR 0031, rule 4 and its consequences | One engine | Two engines; "two engines to keep" is a stated cost |

### R4. The numbers, old against new

| Number | Was | Is now |
|---|---|---|
| Live criteria | 81 | 89: one dropped, nine added |
| Live tasks | 47 | 46: two dropped, one added |
| Wave sizes | 8, 7, 8, 8, 8, 8 | 8, 7, 7, 8, 8, 8 |
| Fitness functions | 12 | 13 |
| Stages the runner runs | 5 | 4 |
| New pause kinds | 2 | 1 |
| New reason codes | 6 | 5 |
| Stages with rules applied | 4 | 3 |
| New check functions | 11 | 10 |
| Helper files changed | 3 | 2 |
| Engines | 1 | 2 |
| Policy rows | 14 | 16 |
| Clarify defaults in the spec | 10 | 17: three changed by the owner, seven new |

### R5. New defaults taken while revising

Each follows from an answer above. The owner was shown the seven one by one and confirmed them with one answer.

| Id | Question | Default taken | Why | The owner's answer, 2026-12-20 |
|---|---|---|---|---|
| N1 (`CQ-SR11`) | Which engine runs when the command names none, and how does a caller pick one? | `langgraph`. A caller picks with `--engine`, or with `engine` in the seam's options. A result names the engine that ran | LangGraph was the owner's H2 answer | "Confirm all" |
| N2 (`CQ-SR12`) | Where do the plain loop's tasks go? | Wave 3, as `SR37`, with the shared suite, before any package is installed | The suite is proven on the simpler engine, and LangGraph's engine starts against a suite that exists | "Confirm all" |
| N3 (`CQ-SR13`) | May a run change engine between advances? Is LangGraph loaded when `plain` is asked for? | Yes, both ways. No, it isn't loaded | Both engines route by the files, and a stale checkpoint is thrown away. Not loading it is what makes the plain loop a fallback | "Confirm all" |
| N4 (`CQ-SR14`) | May a stage run twice in one advance? | No. A failed stage the route names again ends the advance | With two engines this needs to be one stated rule. It was implied before | "Confirm all" |
| N5 (`CQ-SR15`) | What does a retry page nobody answers write? | `helper_unavailable`, class infra, exit 4, as for any helper past its cap. No `paused` row. `status` shows a live runner | The owner's option said failed, helper stopped, lock freed. No new code is added for it | "Confirm all" |
| N6 (`CQ-SR16`) | What is the blocked reason for a missing walkthrough? | `walkthrough_needed`, exit 2 | The owner's option said "blocked with a reason that names the walkthrough" | "Confirm all" |
| N7 (`CQ-SR17`) | Does the eval cut point move, now that the last helper change is in wave 2? | No. It stays "after wave 3" | Those were the owner's words on C1. Wave 3 changes no helper | "Confirm all" |

### R6. What the revisions did not change

The packages and their versions (P1 to P5). The `package.json` text (D1). The note proposed for ADR 0021 (A1, A2). The card's place in the events file (A3). The answers E1, E2, E4, E5, E6, E8 and E9. The order against track A, step 2 (X1). No file was renamed or moved.

### R7. After the build: the sixth change to DR-SR3 (2026-12-20)

**The owner accepted the sixth change to DR-SR3 on screen on 2026-12-20 ("Accept the change"),** asked by the session that drives the waves, after waves 2, 3 and 5 of the build found the point. It is not part of the text the owner confirmed above; it was accepted on its own, after wave 6.

| What | Was | Is now |
|---|---|---|
| Changes to the first-cut rules (DR-SR3) | Five | Six. The new row: `replay.exit.*` and `report.exit.*` are checked for a claimed `done` only, because a replay or report that failed on a helper fault, or was stopped, has no full log or verdict, and its own reason must stand |
| `schemas/stage-contract.json` | The three exit rules of replay and the three of report were checked for every claimed outcome | Each of the six carries `"claimed": "done"`, the field intake's exit rules already carry. No other rule changed |
| `stage_contract.py` | | One more selftest case, seen failing on the old table. No check function changed |
| A replay or report that was stopped, or whose helper could not run | Recorded as `exit_check_failed`, class `contract` | Recorded with its own reason: `run_stopped` (AC-SR7.3) or `helper_unavailable` (AC-SR5.1) |
| The helpers' folder (C1) | Changed in wave 2 only | Changed again by this commit. The owner's one eval version is cut after it |

The spec's risk table still says "DR-SR3 lists five changes found by reading". It was left, since the accepted text changes nothing else in the spec. Row A6 and R1 above count the first draft and its revision, and are unchanged. The task list's [record of the change](ldatm-stage-runner.tasks.md#after-wave-6-the-sixth-change-to-dr-sr3-2026-12-20) has the tests.
