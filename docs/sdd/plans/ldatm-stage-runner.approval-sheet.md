---
type: plan
title: 'Approval sheet: unit B — the stage runner'
description: >-
  One page for the owner's sitting on unit B, the stage runner. 37 items,
  each with an id, a recommendation and its trade-off: whether the unit is
  built now and on which engine, the five documents, the amendments by
  reference with the dated note proposed for ADR 0021, each new package by
  name and version, the files the eval binding names and the eval version
  that follows, the owner's files with their exact proposed text, every
  clarify default taken, one ordering note against track A step 2, and what
  stays unproven. Nothing on it is approved.
tags: [sdd, plan, approval, mobile-test-automation, ldatm, stage-runner, langgraph]
---

# Approval sheet: unit B — the stage runner

**Nothing here is approved.** 37 items. Each has a recommendation; the owner's answer is the only thing that settles it. A "no" changes the documents before the build starts.

**In one paragraph.** The unit adds a runner that takes one test from intake to report in code: it asks the run folder what is next, checks every stage in and out, stops at each human step with the process ended, and resumes from the files. A probe showed LangGraph's pause fits in one shape under three rules, and that under those rules its checkpoint adds no durability. The build makes no live run.

## H. The two decisions that come first

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| H1 | **Is unit B built now?** ADR 0021 holds further app work until the arm-C pilot is reviewed; the hold was lifted for this spec only | Yes | Nothing in the runner depends on what the pilot finds, and the build makes no live run. Cost: about eight sessions spent before the pilot says whether the app's Author path is kept. To wait instead costs calendar time only |
| H2 | **Which engine?** (a) LangGraph 1.8.1, as decided in T3. (b) A plain loop of about forty lines behind the same port, with no package and no checkpoint | (a) if fan-out (T4) is the next thing built on it; otherwise (b). On this unit's criteria alone, (b) is enough | (a): 21 packages, a saver of our own to maintain, a known base for fan-out. (b): nothing to install and about 260 fewer lines; fan-out would be ours to write. Waves 1 to 3 are the same for both, so this can be answered as late as gate G4 |

## S. The documents

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| S1 | [The spec](../specs/ldatm-stage-runner.spec.md) | Accept | 11 criteria groups, failure paths first; the probe's record; 23 features and checks, 7 of them declined |
| S2 | [The plan](ldatm-stage-runner.plan.md) | Accept | One new folder, four port files, three adapter folders. One new abstraction, the engine port |
| S3 | [The task list](ldatm-stage-runner.tasks.md) | Accept | Six waves, 47 tasks, then one review session and one fix session |
| S4 | [ADR 0031](../../architecture/adrs/application/mobile-test-automation/0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md), Proposed | Accept, with H2's answer written into it | Ten rules. It records that the checkpoint is dead weight by design |
| S5 | [The permission policy](ldatm-stage-runner.permission-policy.md), not approved | Approve | The Author stage starts by itself after a person's approval. Weakest row: an adopted run's edited intake is a warning, as today |

## A. Amendments by reference

No accepted text is edited by these drafts.

| Id | Accepted text | Recommendation | Trade-off |
|---|---|---|---|
| A1 | ADR 0021's hold, for the stage runner | Add the dated note below when ADR 0031 is accepted | The hold stays for the console |
| A2 | ADR 0021: "No other runtime dependency" | The same note | Five packages named instead of two. Not needed if H2 is (b) |
| A3 | ADR 0027, rule 9, and AC-AP5.5: the card is the first row | Accept | In a runner-made run the intake's rows come first, because the card needs the approved intake. Readers find the card by type already |
| A4 | ADR 0028, rule 2, and ADR 0027's `paused` and `resumed` rows: the pause kinds | Accept two more, `approval` and `walkthrough` | The port's type changes for the first time since it left draft. The schema number stays 1 |
| A5 | ADR 0029 and DR-AP3: the closed list of reasons | Accept six more (spec DR-SR4) | 32 codes instead of 26. A stop in the Author stage still writes `runner_error` (E6) |
| A6 | ADR 0029: the other four stages' rules | Apply them, with the six changes of spec DR-SR3 | Eleven new check functions. The first cut had six faults found by reading; real folders may show more |

**A1 and A2, the note proposed for ADR 0021** (the dates are the owner's to fill):

```markdown
**Amendment note — DATE.** Amended by [ADR 0031](0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md) (Accepted DATE) on two points. (1) The review of the arm-C pilot no longer comes before the stage runner: the owner allowed that unit to be built on DATE. It still comes before the console and any other further app work. (2) "No other runtime dependency" becomes: exactly five runtime packages, each an exact version: the two above, `@langchain/langgraph` 1.8.1, `@langchain/core` 1.5.6 and `@langchain/langgraph-checkpoint` 1.2.3. LangChain's tracing is switched off in code and no hosted tracing platform is used. The decision is otherwise unchanged.
```

The link in it is written from ADR 0021's own folder. A line for ADR 0021's Notes section would say: `Amendment note: DATE / agent, at ADR 0031's acceptance by the owner / dated note linking ADR 0031 (the stage runner; three packages); decision otherwise unchanged.`

## P. Packages

All MIT, as the registry states. None has an install script. Not needed if H2 is (b).

| Id | Package | Recommendation | Trade-off |
|---|---|---|---|
| P1 | `@langchain/langgraph` **1.8.1** | Accept with H2 (a) | The graph and the interrupt |
| P2 | `@langchain/core` **1.5.6** | Accept with P1 | P1's peer. It holds the tracing switch, and brings `langsmith` 0.16.1, the hosted-tracing client the runner never calls |
| P3 | `@langchain/langgraph-checkpoint` **1.2.3** | Accept with P1 | The saver's base class. Named directly because P1 doesn't re-export all the saver needs |
| P4 | 18 more by the lock file: `@langchain/langgraph-sdk` 1.18.3 (with `eventemitter3` 5.0.4, `p-queue` 9.3.5, `p-timeout` 7.0.2), `@langchain/protocol` 0.0.21, `@standard-schema/spec` 1.1.0, `@types/json-schema` 7.0.15, `@cfworker/json-schema` 4.1.9, `base64-js` 1.5.1, `eventemitter3` 4.0.7, `is-network-error` 1.3.2, `js-tiktoken` 1.0.21, `langsmith` 0.16.1, `mustache` 4.2.0, `p-finally` 1.0.0, `p-queue` 6.6.2, `p-retry` 7.1.1, `p-timeout` 3.2.0 | Accept with P1 | 68 MB on disk. They run in the process that holds the model key |
| P5 | `@langchain/langgraph-checkpoint-validation` 1.2.1 | Don't add | It would bring `vitest` and `yargs`. Our own tests of the saver instead; LangGraph's own suite is then not run |

## C. Files the eval binding names, and the eval version

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| C1 | The helpers' folder changes: `stage_contract.py` (eleven checks, the rule group), `schemas/stage-contract.json` (four stages applied, six reasons), `intake_form.py` (one flag, `provision --no-ask`) | Accept. **One eval version, cut once by the owner after wave 3,** when the last of the three has changed | Any change under the helpers' folder starts a version. No rule of the Author stage changes, apart from the fresh-folder warning no longer counting the events file. Until the version is cut, runs on the new code have none of their own |
| C2 | Nothing a model reads changes: the skills' text, the prompts, `tools.ts`, `tools-sdk.ts`, `plan-schema.ts` | Note | The runner's own files are not proposed for `version_files`, as the Author's driver isn't there today |

## D. The owner's files, with the exact proposed text

| Id | File | Recommendation | Exact text, and trade-off |
|---|---|---|---|
| D1 | `tooling/ldatm-app/package.json`, the `dependencies` block | Accept with H2 (a), applied by task `SR40` | Below |
| D2 | `tooling/ldatm-app/package-lock.json` | Regenerated from D1 by `npm install --package-lock-only --ignore-scripts` | The owner reviews its diff: 21 new entries, the versions of P1 to P4 |
| D3 | `.sdd/binding.toml` | No change | The gates pick up the new tests by their file pattern |
| D4 | The CI workflow | No change | Its `npm ci` step installs 21 more packages on each run |
| D5 | The subjects workspace's `.eval/binding.toml`, `.ldatm/binding.toml`, `.cas/binding.toml` | No change | See C2 |

**D1:**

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

None was asked; each had a safe default. The spec's §15 has the reasons.

| Id | Default taken | Recommendation | Trade-off |
|---|---|---|---|
| E1 | The process ends at a pause; `--wait` is the opt-in (`CQ-SR1`) | Keep | A caller must resume. A paused run holds nothing |
| E2 | The runner may delete its own stale checkpoint files, inside the run folder (`CQ-SR2`) | Keep | The one thing in a run folder that is ever deleted. They hold nothing the folder lacks |
| E3 | The runner doesn't drive the resolve studio; it waits for the skill path's trace file (`CQ-SR3`) | Keep | Resolve still needs a skill agent |
| E4 | A failed Author stage goes to report; no loop back through resolve (`CQ-SR4`) | Keep | The lifecycle table's `resolve_studio` loop isn't in the runner |
| E5 | One runner at a time for a runs folder (`CQ-SR5`) | Keep | No two devices at once until T4 is settled |
| E6 | A stop in the Author stage writes today's `runner_error` row; the driver isn't changed (`CQ-SR6`) | Keep for now | A tally counts such a stop as a runner error |
| E7 | No helper asks a person inside a segment; provisioning stops instead, and a resume is the retry (`CQ-SR7`) | Keep | An intake whose policy says "ask" gets a failed stage and a resume, not a retry page |
| E8 | The Author flags come from the command on every start and resume; no options file (`CQ-SR8`) | Keep | The caller must pass them each time |
| E9 | One composition root; `cli.ts` gains the first argument `run` (`CQ-SR9`) | Keep | One more branch in a file track A, step 2 also changes |
| E10 | Only one engine is built (`CQ-SR10`) | Keep | The other answer to H2 is written only if picked |

## X. Against the drafts of track A, step 2

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| X1 | Both units change `src/cli.ts`, `src/wire/limits.ts` and `schemas/stage-contract.json`. A2's "no new package" and "the table gains one name" are true of A2 alone | Build A2 first, as the stacked branches already say | An ordering note, not a conflict. If B were built first, A2's two statements would need a line each |

## U. What stays unproven

| Id | Item | Recommendation | Trade-off |
|---|---|---|---|
| U1 | The runner on a device; on Android; with a real Author loop inside it; the typed saver against LangGraph's base class; LangGraph's own saver suite; fan-out; a LangGraph version bump; whether the four stages' rules fit every real folder | Accept as known gaps | The build shows the runner on stand-in helpers and the scripted loop only. The first live run is the owner's, after the build |
