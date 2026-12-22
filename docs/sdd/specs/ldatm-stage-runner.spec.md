---
type: specification
title: 'Spec: unit B — the stage runner over the five LDATm stages'
description: >-
  SPEC-OK 2026-12-20. The owner accepted it as drafted; it was revised for
  the owner's answers E3, E7 and E10, and the owner confirmed the revisions
  the same day. EARS
  spec for unit B of the tracks plan: a runner that takes one test from
  intake to report in code. After the owner's answers it runs four of the
  five stages (resolve stays with the skill path) and has two engines, with
  LangGraph the default. It records the H8 probe of
  LangGraph's pause first: the package and what it pulls in, how its tracing
  is switched off, what the probe showed and what it did not. Then the
  criteria, failure paths first: a graph over the runner's stages, the stage
  contract applied to every stage it runs, the next stage as a pure function of the
  run folder, one pause for every human step, a file checkpoint of pointers
  behind a port, the Python stages called as stage functions, a run made by
  the skill path, stop and resume across processes, and the command seam the
  console needs. Every feature and check has a benefit, a cost and a verdict.
  No agent or model is named, and nothing here is built.
tags: [sdd, specification, mobile-test-automation, ldatm, stage-runner, langgraph, ports-and-adapters, model-neutral]
---

# Spec: unit B — the stage runner over the five LDATm stages

**Status:** **SPEC-OK — 2026-12-20, by the owner.** Asked whether they accept the spec (item S1 of [the approval sheet](../plans/ldatm-stage-runner.approval-sheet.md)), the owner answered "Accept the spec". Three other answers of the same sitting changed the text (E3, E7 and E10), so the revisions and the seven new defaults went back to the owner once. Asked "Do you confirm the stage runner's revisions and its seven new defaults?", the owner answered "Confirm all". The owner answered all 37 items of the sheet the same day; the sheet holds each answer in the owner's words, and its last section lists everything the revisions changed. The text is as it was when the owner confirmed it (commit `c6a25bf`). No code for the unit exists, and the build has not started: by the owner's answer X1 ("Yes, that order") it comes after the build, review and fixes of track A, step 2.

| Date | Change |
|---|---|
| 2026-12-20 | First draft, from the code on the branch `claude/spec-b-stage-runner-ebbf07` at `793f23f` (`127996e` plus the drafts of track A, step 2). Commit `322621b`. |
| 2026-12-20 | Revised after the owner's sitting. **E3:** resolve leaves the runner. **E7:** a helper may ask; `intake_form.py` is not changed. **E10:** both engines are built. **H2:** LangGraph is the owner's choice and the default. Commit `c6a25bf`. |
| 2026-12-20 | **SPEC-OK.** The owner confirmed the revisions and the seven new defaults: "Confirm all". No criterion, contract or number changed with the confirmation; only this status, the line below this table, two lines of §5, §9's first paragraph and §15's first paragraph record it. |

**With it:** [the plan](../plans/ldatm-stage-runner.plan.md), [the task list](../plans/ldatm-stage-runner.tasks.md), [ADR 0031, Accepted 2026-12-20](../../architecture/adrs/application/mobile-test-automation/0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md), [the permission policy, approved 2026-12-20](../plans/ldatm-stage-runner.permission-policy.md) and [the approval sheet](../plans/ldatm-stage-runner.approval-sheet.md).

**Built on:** [the foundation spec](ldatm-author-port.spec.md) (§8.2 names the seams this unit fills), [track A, step 1](ldatm-author-claude-adapter.spec.md), ADRs [0021](../../architecture/adrs/application/mobile-test-automation/0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md), [0027](../../architecture/adrs/application/mobile-test-automation/0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md), [0028](../../architecture/adrs/application/mobile-test-automation/0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md) and [0029](../../architecture/adrs/application/mobile-test-automation/0029-check-each-stage-in-and-out-from-one-contract-table.md), and [the brainstorm](../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md) (D5, H8, §10.6 to §10.10, §10.18 to §10.21, §11.3). [Track A, step 2](ldatm-author-lean-loop.spec.md) is a draft beside this one; §11 says where the two touch.

**Ids.** Criteria `AC-SR`, contracts `DR-SR`, clarify defaults `CQ-SR`, fitness functions `FF-31.n` (ADR 0031), tasks `SR10` to `SR69`.

**The title says five stages.** After the owner's answer E3 the runner runs four of them: intake, author, replay and report. Resolve stays with the skill path. The file's name and title are kept as they were.

## 1. Problem and goal

**The problem.** A person or a skill agent walks a test through the stages today. The lifecycle skill reads which files a run folder holds and names the next stage. Only the Author stage runs as code with a contract around it. The other four are Python helpers a skill agent calls, and their contract rules are written in the table with `applied: false`. Nothing in code can take one test from intake to report, stop at a human step, and carry on later in a new process.

**The goal.** A stage runner in the app that does that for one run. It asks the run folder which stage is next, checks the stage in and out against the contract table, writes stage rows for each stage it runs, stops at each human step with the process ended, and resumes from the files. It serves a run the skill path made as well as one it started itself. It holds for iOS and Android because it has no platform branch of its own.

**The decision this spec starts from.** The owner picked LangGraph in TypeScript, with a file checkpoint in the run folder behind a port (tracks plan, T3). Hypothesis H8 asked whether LangGraph's pause fits LDATm's human steps, since a resume runs a node again from its first line. §3 records the probe that was run before any criterion was written.

**Resolve is not in the runner.** The owner, on 2026-12-20: "lets not work on resolve stage. current resolve is not intuitive. we will fix in future. keep resolve in backlog for now". When an intake asks for a walkthrough and its trace file is not there, the runner stops as blocked. A person does the walkthrough by the skill path, as today, and resumes the run.

**What stays unproven.** The runner on a device, on Android, with a real Author loop inside it, and the fan-out the graph is meant to allow later (T4, open). The build shows the runner on stand-in helpers and the scripted loop only.

## 2. Definitions

The foundation spec's §2 holds the terms. This spec adds:

| Term | Meaning |
|---|---|
| Stage runner | The code under `src/runner/` that advances one run: it routes, wraps each stage, and ends at done, a pause, a failure or a block |
| Advance | One call of the runner on one run folder. It runs stages until none can run without a person |
| Route | The answer of the routing function for a run folder: the next stage, `done` or `blocked`, with the mode (`start` or `resume`) and a reason for `blocked` (DR-SR1) |
| Engine | What steps the stages. One port, `StageEngine`. Two forms are built: the LangGraph adapter under `src/adapters/langgraph/`, which is the default, and the plain loop |
| Plain loop | The second engine, under `src/adapters/plain-loop/`: a loop of about forty lines over the routing function. No package, no checkpoint, no file of its own |
| Shared engine suite | One set of fixture runs that every engine must pass with the same stage calls, rows and endings |
| The runner's stages | Intake, author, replay and report. Never resolve |
| Stage node | A graph node that calls one stage function once |
| Wait node | The one node whose only line is LangGraph's `interrupt()`. Every pause of every stage goes through it |
| Pause pointer | `{ run_id, stage, segment, pause: { kind, id } }`: the foundation's `CheckpointPointers`. Never an answer, never a file's text |
| Open pause | The pause the run folder's own files show: an intake form not yet approved, or an Author ask or review not yet answered (DR-SR2) |
| Checkpoint | The engine's own files under `<run_dir>/runner-checkpoint/`. They hold pause pointers and the engine's bookkeeping |
| Helper runner | The port through which a stage function runs one Python helper command and gets its exit code and output |
| Stand-in helper | A helper runner for tests that writes fixture files and returns an exit code. No Python, no device |
| Adopted run | A run folder the runner did not start: one the skill path or the `ldatm-author` command made |
| Runner lock | One file, `runner.lock`, in the runs folder. It names the one runner process that is live (DR-SR6) |
| Stop request | The file `runner-stop.json` in a run folder. It names the lock id of the runner it asks to stop (DR-SR6) |
| Command seam | The interface `RunCommands`: start, resume, stop and status. The console and the command line both use it (DR-SR8) |
| Chaos fixture | A no-key test that ends the runner's process at a named point, or damages a file, and then resumes |

## 3. The H8 probe, run on 2026-12-20

**Where.** A scratch folder outside the repository. Nothing was added to the app's `package.json`. No model, key, device or network call beyond the install.

### 3.1 The package

| Fact | Value |
|---|---|
| Package | `@langchain/langgraph` **1.8.1**, MIT, `engines.node >= 18`. The registry's latest on the day |
| Install | `npm install --save-exact --ignore-scripts --no-audit --no-fund @langchain/langgraph@1.8.1` on Node 22.14.0, npm 10.9.2: 22 packages, 68 MB on disk |
| Install scripts | None of the 22 has one |
| Licences | All 22 are **MIT**, as the lock file and `npm view <name>@<version> license` both state |
| Its direct needs | `@langchain/langgraph-checkpoint` ^1.2.3, `@langchain/langgraph-sdk` ~1.18.2, `@langchain/protocol` ^0.0.21, `@standard-schema/spec` 1.1.0. Peers: `@langchain/core` ^1.3.4 and `zod` ^3.25.32 or ^4.2.0 |
| What the file saver imports | `BaseCheckpointSaver`, `WRITES_IDX_MAP`, `copyCheckpoint` and `getCheckpointId` from `@langchain/langgraph-checkpoint`. The main package does not re-export them all, so that package is named directly too |

**The 22 packages.** `@langchain/langgraph` 1.8.1; `@langchain/core` 1.5.6; `@langchain/langgraph-checkpoint` 1.2.3; `@langchain/langgraph-sdk` 1.18.3, with its own `eventemitter3` 5.0.4, `p-queue` 9.3.5 and `p-timeout` 7.0.2; `@langchain/protocol` 0.0.21; `@standard-schema/spec` 1.1.0; `@types/json-schema` 7.0.15; `@cfworker/json-schema` 4.1.9; `base64-js` 1.5.1; `eventemitter3` 4.0.7; `is-network-error` 1.3.2; `js-tiktoken` 1.0.21; `langsmith` 0.16.1; `mustache` 4.2.0; `p-finally` 1.0.0; `p-queue` 6.6.2; `p-retry` 7.1.1; `p-timeout` 3.2.0; `zod` 4.6.7. The app pins `zod` 4.6.7 already, so 21 are new to it.

**What rides along unused.** `langsmith` (the hosted tracing client), `@langchain/langgraph-sdk` (a client for a hosted LangGraph server) and `js-tiktoken` come with the package. The runner calls none of them. They are on disk and in the lock file all the same.

### 3.2 How tracing is switched off

Read from `@langchain/core` 1.5.6 (`dist/utils/callbacks.js`, `dist/callbacks/manager.js`):

- A tracer that posts to the hosted platform is attached when any of `LANGSMITH_TRACING_V2`, `LANGCHAIN_TRACING_V2`, `LANGSMITH_TRACING` or `LANGCHAIN_TRACING` equals `"true"`. `LANGCHAIN_VERBOSE=true` adds a console handler.
- **The switch:** set all four to `"false"` in the process before the first graph call, whatever the shell has set.
- **Checked:** with `LANGSMITH_TRACING=true` in the shell and nothing switched off, the handler list was `['langchain_tracer']`. With the four set to `"false"` in the process it was `[]`.
- **Checked:** a start and a resume with the shell asking for tracing, the probe switching it off, and `fetch`, `http.request` and `net.Socket.connect` counted: **0 outbound attempts**, both times.
- The names `LANGSMITH_API_KEY`, `LANGSMITH_GATEWAY*` and `LANGGRAPH_REMOTE_GRAPH_*` are read by code the runner does not call.

### 3.3 What the probe ran

Five stub stages that write an `effects.log` line for each thing a real stage does on a device or a server. A file saver of 136 lines over `BaseCheckpointSaver`. Two graph shapes, run over separate processes.

| Id | What was run | What it showed |
|---|---|---|
| S1 | **Naive shape:** the stage call and `interrupt()` in one node | Each resume ran the node again from its first line and called the stage function **twice**. A resume meant for the pause `ask-1` was handed to the `interrupt()` raised for `ask-2`: LangGraph matches a resume to an interrupt by order inside the node, not by name |
| S2 | **Wait shape,** a whole run over seven processes: start, resume with no approval, approve, resume with no answer, a free-text answer (read segment, the same ask stays open), confirm, answer the second ask, replay, report | On each resume only the wait node ran again, and then the stage node ran once. **Every effect appears exactly once** |
| S3a | Checkpoint folder deleted while paused, then answered and resumed | The files routed: the Author stage resumed, nothing repeated |
| S3b | The Author stage finished outside the runner while the checkpoint still waited on `ask-1` | The checkpoint and the files disagreed, the checkpoint was thrown away, replay and report ran. No Author effect |
| S4 | The process killed after the replay stage returned and before its node returned | Checkpoint trusted and no check in the node: replay ran on the device **twice**. Node asks the files first: **once** |
| S4, a side reading | Right after that death | `getState()` showed nothing to run, and `invoke(null)` ran replay again. The snapshot can't be relied on to say what a resume will run |
| S5 | A resume that named another pause | The wait node threw, no stage ran, the interrupt was still listed |
| S6 | Tracing asked for by the shell | 0 outbound attempts (§3.2) |

**What a checkpoint held (S2).** 35 files, about 26 KB, for one run of seven process starts. A file was 345 to about 1,000 bytes. The state held `run_id`, `stage`, `segment` and `pause`, plus LangGraph's own bookkeeping. A pending-writes file holds the interrupt's value and **the resume's value**. So whatever a resume carries is written to disk.

### 3.4 The parts of the probe that matter

The probe's code stays in the scratch folder. These are its load-bearing lines.

```js
// A stage node. The stage files win: a node whose stage is not the next one does nothing.
if (nextStage() !== stage) return { pause: null };
const out = await callStage(stage);
return { stage, segment: (state.segment ?? 0) + 1, pause: out.outcome === "paused" ? out.pause : null };

// The one pause for every human step: a node whose only line is the interrupt. It has no effect to repeat.
g.addNode("wait", (state) => {
  const got = interrupt({ run_id: state.run_id, stage: state.stage, kind: state.pause.kind, id: state.pause.id });
  if (got?.id !== state.pause.id) throw new Error(`resume names ${String(got?.id)}, the open pause is ${state.pause.id}`);
  return { pause: null };
});

// Every edge asks the files.
g.addConditionalEdges(START, route, [...STAGES, END]);
for (const stage of STAGES) g.addConditionalEdges(stage, (state) => (state.pause ? "wait" : route()), [...STAGES, "wait", END]);
g.addConditionalEdges("wait", route, [...STAGES, END]);

// Resume: compare what the checkpoint waits on with the pause the files show.
const waiting = (await graph.getState(config)).tasks.flatMap((t) => t.interrupts ?? []).map((i) => i.value);
const open = openPause();
const agree = waiting.length === 1 && open !== null && waiting[0].stage === open.stage && waiting[0].id === open.id;
if (agree) await graph.invoke(new Command({ resume: { id: open.id } }), config);
else { await saver.deleteThread(runId); await graph.invoke(fresh, config); }
```

### 3.5 The finding

**The pause fits, in one shape and under three rules.**

1. `interrupt()` sits alone in its own node. A stage node never calls it.
2. Every node and every edge asks the run folder what is next before it acts.
3. A resume carries the pause's id and nothing else. Before it resumes, the runner compares what the checkpoint waits on with the open pause in the files, and throws the checkpoint away when they differ.

**What that costs the decision.** Under those rules the checkpoint holds nothing the run folder doesn't. S3a and S3b show a run going on correctly with no checkpoint at all. So LangGraph adds no durability here. What it gives is one graph shape for all stages and a known base for fan-out later. A plain TypeScript runner (the brainstorm's §10.6) would be a loop of about forty lines over the same routing function, with no package and no checkpoint. This spec does not bend toward either: the engine sits behind a port (§8), and the choice was item H2 of the approval sheet with its trade-off.

**The owner's answers, 2026-12-20.** H2: "LangGraph 1.8.1". The sheet's recommendation was the plain loop unless fan-out was the next thing built; the owner chose LangGraph. E10: "Build both". So LangGraph is the default engine, and the plain loop is built as a second adapter held to the same suite (AC-SR12).

### 3.6 What the probe did not show

- A real stage function, a real helper, or the Claude SDK's own resume inside the Author stage.
- The saver typed in TypeScript against `BaseCheckpointSaver`. The probe was plain JavaScript.
- LangGraph's own validation suite for savers. It was not installed (§4, F15).
- `list`, time travel, `stream`, subgraphs, parallel nodes, or two processes on one thread.
- Whether the saver's files can be pruned to the newest one.
- Behaviour after a LangGraph version bump.
- Anything on a device, and anything on Android.
- One ordering detail: the probe set the tracing variables above its imports, and JavaScript hoists imports. It worked because LangChain reads the variables at the first graph call. The build sets them in a module of its own that is imported first, and tests it (AC-SR10.2).

## 4. Each feature and check: benefit, cost, verdict

| # | Feature or check | Benefit | Cost | Verdict |
|---|---|---|---|---|
| F1 | A LangGraph graph steps the stages | The owner's decision T3. One shape for stage, pause and resume; a base for fan-out (T4) | 21 new packages, three of them unused clients. No durability gained (§3.5) | **Add,** behind the engine port, as the default engine. The owner's answer to H2 |
| F2 | The engine behind a port, `StageEngine` | LangGraph is imported in one folder. The same test suite runs against any engine. H2 stays a cheap choice | One interface, one adapter folder | **Add** |
| F3 | `withContract` on every stage | Every stage is checked in and out by one table, and every stage has rows. ADR 0029's unbuilt half | Rules for three stages become applied: ten new check functions in the Python checker, and an eval version | **Add** |
| F4 | The next stage as one pure function of the folder | The folder stays the record. A run made by the skill path routes the same way. Testable by a table | One function and a fixture table | **Add** |
| F5 | One pause for every human step | S1 shows what the other shape costs: effects run twice, resumes cross | One node; one new pause kind on the port's type | **Add** |
| F6 | A file checkpoint of pointers behind a port | LangGraph needs a saver. Ours keeps content out, writes whole or not at all, and deletes only its own files | A saver of about 150 lines and its tests | **Add.** Used by the LangGraph engine only |
| F7 | Three Python stages (intake, replay, report) called as `StageFn` through a helper-runner port | The stages run without a skill agent. Tests need no Python and no device | Three small stage functions, one port, stand-in helpers | **Add** |
| F8 | An adopted run is served | The owner's standing rule. Falls out of F4 | A fixture set of skill-path folders | **Add** |
| F9 | The process ends at a pause; a new process resumes | A paused run holds no process, no lock and no device session. Matches what the Author command does today | The resume path must be the only path (it is: F4) | **Add** |
| F10 | `--wait`: the command keeps watching an open pause and resumes when it closes, up to a time cap | One command takes a test to its report with a person answering in the browser | A polling loop over the status read, a cap, two tests | **Add,** small |
| F11 | A runner lock: one live runner for the runs folder | The brainstorm's check 15: one device run at a time, and a paused run releases the device. Two runners on one run can't happen | One file made with exclusive create, a stale-lock rule, three tests. Runs on two devices at once are ruled out until T4 is settled | **Add** |
| F12 | A stop request file, and the same handling for `SIGINT` and `SIGTERM` | Something outside the runner can stop it without knowing a process id. The stage ends with its rows written | A one-second poll, one new reason code, three tests | **Add** |
| F13 | The command seam, with a command-line form | The console's last step needs it. It also gives a person one command | One interface, one adapter, four subcommands | **Add** |
| F14 | Chaos fixtures at each stage boundary | The failure this design exists to prevent is a device stage run twice after a crash. S4 shows it is real | A child-process harness and about twelve cases | **Add** |
| F15 | LangGraph's validation package for the saver | The brainstorm's check 8 names it | `@langchain/langgraph-checkpoint-validation` 1.2.1 pulls in `vitest` ^4.1.12 and `yargs` ^17.7.2: a second test runner in an app that uses `node:test` | **Not now.** Our own tests of the saver instead |
| F16 | Pruning the checkpoint folder to the newest file | Less disk | About 26 KB a run. Unproven that a resume survives it (§3.6) | **Not now** |
| F17 | A retry policy on a node | A flaky helper is retried | A blind retry can run a device step twice. The helpers have their own retries | **No.** FF-31.9 checks that no node has one |
| F18 | LangGraph streaming, hosted tracing, the hosted server client | Live progress | The events file already is the live record. The owner ruled hosted tracing out | **No** |
| F19 | A step bound on one advance | A routing bug can't spin | One number and one test | **Add** |
| F20 | A golden file of the stage rows of one whole fixture run | A changed row shape or order is seen at once | One hand-written file | **Add** |
| F21 | A device permit per device, apart from the runner lock | Two devices at once | T4 is open. F11 covers today's one device | **Not now** |
| F22 | Resolve in the runner: a resolve node, a `walkthrough` pause, resolve's rules applied | Resolve without a skill agent | The owner: "current resolve is not intuitive. we will fix in future" | **Not now** (the owner's answer E3). The route answers `blocked` until the skill path leaves the trace file (AC-SR1.9) |
| F23 | The Author stage sent back through resolve when it stops on `resolve_studio` | The lifecycle table's loop | A cycle in the graph, and a second device stage per run | **Not now.** A failed Author stage goes to report |

| F24 | The plain loop as a second engine | A fallback with no package. The shared suite is proven on an engine before LangGraph is installed | A second engine to keep, about forty lines, and an `--engine` option | **Add** (the owner's answer E10) |

**The ten checks of the brainstorm's §10.18 that the foundation left to this unit.**

| Row | The check | Verdict | Where |
|---|---|---|---|
| 1, first half | Only the engine's folder imports LangGraph | Add | FF-31.1 |
| 2 | Each stage function runs with no engine; a node only calls it | Add the first half. The size limit on a node: not now, the port already keeps a node to one call | FF-31.2 |
| 3 | The next-stage rule is one pure function | Add | FF-31.3 |
| 4 | A checkpoint holds pointers, never content | Add | FF-31.4 |
| 5 | No device step runs twice across a pause and a resume | Add | FF-31.5 |
| 6 | A resume is keyed by the run id | Add | FF-31.5 |
| 7 | The stage files win; the checkpoint can be thrown away | Add | FF-31.6 |
| 8 | The saver: whole or absent, deletes only its own files | Add our two tests. The validation package: not now (F15) | FF-31.4 |
| 9 | Tracing to a platform stays off | Add | FF-31.7 |
| 10 | No retry policy on a node | Add | FF-31.9 |
| 15 | One device run at a time, and a paused run releases the device | Add, as the runner lock | FF-31.8 |

## 5. Amendments by reference

This spec edits no accepted text. Each line below is an item on the approval sheet, and the owner accepted each on 2026-12-20. Since ADR 0031's acceptance that day, ADR 0021 carries the dated note the sheet proposed (A1, A2).

| Accepted text | What this unit changes | Sheet |
|---|---|---|
| ADR 0021: the review of the arm-C pilot comes "before any further LDATm app work (UI, batch runner)" | The hold was lifted for writing this spec. Building unit B needs the owner's word, given on 2026-12-20: "Yes, build it now (Recommended)" | H1 |
| ADR 0021: "No other runtime dependency" | Three more named packages, each an exact version (DR-SR9) | P1 to P3, A2 |
| ADR 0027, rule 9 and AC-AP5.5: the card is the first row | In a runner-made run the intake rows come before the card, since the card needs the approved intake. Readers already find the card by type | A3 |
| ADR 0028, rule 2: the port's types | `StageOutcome`'s pause kind gains `approval`. `CheckpointPointers` is used as written | A4 |
| ADR 0027: the `paused` and `resumed` rows | The same one kind. No new row type, no new field; the schema number stays 1 | A4 |
| ADR 0029 and DR-AP3: the closed list of reasons | Five new codes (DR-SR4) | A5 |
| ADR 0029: the rules of the other four stages | The rules of intake, replay and report become applied, with the changes DR-SR3 lists. Resolve's stay unapplied | A6 |

The first draft had two pause kinds, six codes and four stages here. The owner's answer E3 took resolve out of the runner, and those three numbers followed.

## 6. Acceptance criteria

Failure paths first in every group. "The runner" means the code under `src/runner/` with whatever engine is behind the port.

### AC-SR1 Routing

- **AC-SR1.1** IF the run folder holds Author output, no finished Author state and no open pause, THEN the routing function shall answer `blocked` with the reason `author_interrupted`, and the runner shall run no stage.
- **AC-SR1.2** IF a file the routing function reads is missing its expected field or is not JSON, THEN the routing function shall answer `blocked` with a reason that names the file, and shall not throw.
- **AC-SR1.8** IF `intake.json` is there and `intake-approved.sha256` is not, THEN the routing function shall answer `blocked` with the reason `intake_not_approved`, so no stage after intake starts on an intake no person approved through the form.
- **AC-SR1.9** IF the intake asks for a walkthrough and `navigation-trace.json` is not there, THEN the routing function shall answer `blocked` with the reason `walkthrough_needed`. WHEN the file is there, the route shall go on to the Author stage. The routing function shall never answer `resolve`.
- **AC-SR1.3** The routing function shall read files only. It shall start no process, write no file, and read no clock.
- **AC-SR1.4** The routing function shall give the answer DR-SR1 names for each row of its table, for iOS and Android folders alike.
- **AC-SR1.5** `nextStage(runDir)` shall return the `next` of the routing function and nothing else, with the port's type unchanged.
- **AC-SR1.6** WHEN the same run folder is routed twice with no file changed between, the two answers shall be equal.
- **AC-SR1.7** For every fixture folder, the stage the routing function calls reached shall agree with `furthest_stage` of `stage_tally.py`, the tally's `resolve` read as `intake`.

### AC-SR2 The contract around every stage

- **AC-SR2.1** IF a stage's entry check blocks, THEN the wrapper shall not call the stage function, and shall write `stage_started` and then `stage_ended` with outcome `failed`, reason `entry_check_failed` and the ids that blocked.
- **AC-SR2.2** IF the checker can't be run or its answer can't be read, THEN the stage shall end `failed` with `check_unavailable`, and the stage function shall not be called (entry) or its result shall not stand (exit).
- **AC-SR2.3** IF the exit check blocks for the outcome the stage function reported, THEN the outcome shall become `failed` with `exit_check_failed`, and the wrapper shall change no file but the events file.
- **AC-SR2.4** IF a stage function throws, THEN the wrapper shall write `stage_ended` with `runner_error`, and no exit check shall run.
- **AC-SR2.5** WHEN a stage runs, the wrapper shall do these in order: entry check, `stage_started`, the stage function, the exit check for the claimed outcome, `stage_ended`.
- **AC-SR2.6** Every `stage_started` row shall be followed by one `stage_ended` row of the same stage and segment before the runner's process ends, the events file being writable.
- **AC-SR2.7** The Author stage shall keep its own wrapper as built. `withContract` shall return a stage function that is already wrapped as it is, so no stage is checked or recorded twice.
- **AC-SR2.8** Every stage function the engine is handed shall have come through `withContract`.
- **AC-SR2.9** The checker shall be called with the stage's name, the side, the mode the route gave, and for an exit the claimed outcome.

### AC-SR3 The pause

- **AC-SR3.1** WHERE the engine keeps a checkpoint, IF a resume names a pause other than the one that is open, THEN the runner shall run no stage and shall end `refused` with the reason `pause_mismatch`.
- **AC-SR3.2** IF a resume is asked for a run whose open pause has not been answered, THEN the stage shall do nothing to a device, the pause shall stay open, and the runner shall end `paused` again.
- **AC-SR3.3** A stage function shall never call the engine. It reports a pause as its outcome.
- **AC-SR3.4** WHEN a stage reports `paused`, the wrapper shall write a `paused` row with the kind and the id, and the runner shall end `paused` and its process shall be free to exit.
- **AC-SR3.5** WHEN a paused stage is resumed and its pause has closed, the wrapper shall write a `resumed` row before the stage function runs.
- **AC-SR3.6** What a resume hands the engine shall be the pause's id and nothing else. An answer's text shall never pass through the engine.
- **AC-SR3.7** The pause kinds shall be the closed list of DR-SR2, and every human step of every stage the runner runs shall use one of them, with the one exception AC-SR3.8 names.
- **AC-SR3.8** The runner shall let no helper wait on a person inside a stage segment, with one exception: provisioning's own retry-or-stop page, which the intake helper serves when the approved intake's policy `on_subject_unreachable` is `ask`. The runner passes the helper no flag about asking. WHILE that page waits, the 600-second cap on provisioning applies. IF nobody answers within the cap, THEN the helper's process group shall be ended, the intake stage shall end `failed` with `helper_unavailable`, the runner shall release the lock, and a later resume shall try provisioning again. *(Rewritten on 2026-12-20 for the owner's answer E7. The first draft allowed no exception.)*

### AC-SR4 The checkpoint

These hold for an engine that keeps a checkpoint: the LangGraph engine. The plain loop keeps none (AC-SR12.5).

- **AC-SR4.1** IF a value handed to the checkpoint store is not a pause pointer or the engine's own bookkeeping, or one file would pass 16 KB, THEN the store shall refuse the write and the advance shall end `failed` with `runner_error`.
- **AC-SR4.2** IF a checkpoint file is missing, cut short or not JSON, THEN the store shall read it as absent, and the runner shall route by the files.
- **AC-SR4.3** IF what the checkpoint waits on differs from the open pause in the files, in either direction, THEN the runner shall throw the checkpoint away and route by the files.
- **AC-SR4.4** A write shall be whole or absent: the store writes a temporary file in the same folder and renames it.
- **AC-SR4.5** Throwing a checkpoint away shall remove files under `<run_dir>/runner-checkpoint/` and no other.
- **AC-SR4.6** No file of the checkpoint shall hold test prose, a screen, an answer's text, a credential, or a path outside the run folder.
- **AC-SR4.7** The checkpoint's thread shall be the run id, and a store made for one run folder shall refuse a write that names another run.
- **AC-SR4.8** With the checkpoint folder deleted at any pause, the next advance shall run the same stages, with the same effects, as with it in place.

### AC-SR5 The Python stages as stage functions

- **AC-SR5.1** IF a helper can't be started or passes its time cap, THEN the stage shall end `failed` with `helper_unavailable`, and the helper's process group shall be ended.
- **AC-SR5.2** IF provisioning leaves the intake's provision status `failed`, THEN the intake stage shall end `failed` with `provision_failed`, and a later resume shall try provisioning again.
- **AC-SR5.3** IF a helper exits non-zero, THEN the stage function shall report what the files show, and the exit check shall decide. No helper's exit code is trusted alone.
- **AC-SR5.4** Each of the intake, replay and report stage functions shall run with no engine, given a run folder, a signal and a helper runner.
- **AC-SR5.5** WHEN the intake stage runs with no `intake.json`, it shall serve the Glance form by the helper's `start` command and report `paused` with kind `approval`.
- **AC-SR5.6** WHEN the intake stage runs with an approved `intake.json` and no ready provision, it shall run the helper's `provision` command.
- **AC-SR5.7** *Dropped on 2026-12-20 by the owner's answer E3.* It asked for a resolve stage function. AC-SR1.9 says what the runner does instead.
- **AC-SR5.8** WHEN the replay stage runs, it shall run the authored script once, with the run count the intake's `run_profile` names and the ledger the binding names.
- **AC-SR5.12** The replay stage shall run only a file inside the run folder. It takes `script_path` from the Author's meta and uses its base name. The entry rule `replay.entry.sealed` is what says the file is the one the Author stage sealed.
- **AC-SR5.13** WHEN the route names the Author stage in mode `resume` and the Author's status is `awaiting_review`, the runner shall run the Author helper's `review-status` command with the ledger the binding names, and route the folder again by what it left, before it calls the Author stage.
- **AC-SR5.9** WHEN the report stage runs, it shall run the report builder and then the verdict's schema check.
- **AC-SR5.10** A helper shall be run with an argument list, never through a shell, and its environment shall be the runner's own with no value added from a file.
- **AC-SR5.11** No stage function shall name iOS, Android, a simulator or an emulator. What differs by platform stays in the helpers and in the table's `device_adapters`.

### AC-SR6 A run made by the skill path

- **AC-SR6.1** IF an adopted run's folder routes to `blocked`, THEN `resume` shall end `blocked` with the reason, and shall write nothing to the folder.
- **AC-SR6.2** WHEN `resume` is called on a folder the runner did not start, the runner shall route it by the same function and run what is next.
- **AC-SR6.3** An adopted run shall need no checkpoint and no file of the runner's to be served.
- **AC-SR6.4** WHEN the runner writes its first row to an events file that has rows from another writer, it shall carry the order number on from the last row and count segments from that stage's own `stage_started` rows.
- **AC-SR6.5** The runner shall move, rename or delete no run folder, and no file in one but its own checkpoint files.

### AC-SR7 Stop, resume and the lock

- **AC-SR7.1** IF the runner lock names a live process, THEN `start` and `resume` shall end `refused` with `lock_held`, before any check or stage.
- **AC-SR7.2** IF the runner lock names a process that is no longer there and no helper it started is still running, THEN the runner shall take the lock over and say so on its error stream.
- **AC-SR7.3** IF a stop request names the lock id of the running runner, THEN the runner shall abort the signal of the stage that is running, wait for its end row, run no further stage, and end `failed` with `run_stopped` for a stage its own wrapper records.
- **AC-SR7.4** IF a stop request names another lock id, THEN the runner shall ignore it.
- **AC-SR7.5** WHEN the process gets `SIGINT` or `SIGTERM`, the runner shall do what AC-SR7.3 says.
- **AC-SR7.6** WHEN the runner ends for any reason it handles, it shall release the lock. WHEN it ends `paused`, no process, lock or device session of its own shall remain.
- **AC-SR7.7** WHEN the process is ended at any point of DR-SR7's list and a new process resumes, no stand-in helper marked as a device effect shall have run twice.
- **AC-SR7.8** One advance shall take at most 12 engine steps. IF it would take more, THEN it shall end `failed` with `runner_error`.
- **AC-SR7.9** WHERE `--wait` is given, the command shall watch the open pause by the status read, resume when the pause closes, and end `paused` when the cap passes.
- **AC-SR7.10** IF the runner lock names a process that is no longer there and a helper it started is still running, THEN `start` and `resume` shall end `refused` with `lock_held`, before any check or stage, and name the helper's process group on the error stream.

### AC-SR8 The command seam

- **AC-SR8.1** IF a command's input is not valid, THEN it shall end `refused` with `bad_input`, write nothing, and exit 2.
- **AC-SR8.2** `status` shall change no file and start no stage. It may run the helpers' read-only status commands.
- **AC-SR8.3** `stop` shall write one file, whole or absent, and nothing else. With no live runner it shall answer `not_running` and write nothing.
- **AC-SR8.4** The seam shall be the interface of DR-SR8. The command line shall be one adapter of it, and each command shall print one JSON line: the result.
- **AC-SR8.5** The exit code of `start` and `resume` shall follow DR-AP2: 0 done, 1 runner error, 2 refused or blocked, 3 a stage finished failed, 4 an infra stop, 5 paused.
- **AC-SR8.6** A result or a status shall hold no answer text, no test prose and no credential. A pause's form address may be in a result, and never in the events file or the checkpoint.
- **AC-SR8.7** Without the first argument `run`, the app's command shall behave as it does today.

### AC-SR9 The rows the runner adds

- **AC-SR9.1** IF the events file can't be written, THEN the run shall end the same way, and the dropped rows shall be counted in the next row that the same advance writes. Rows dropped by an advance that writes no row after them are not counted.
- **AC-SR9.2** The runner shall add no row type and no field. It writes `stage_started`, `stage_ended`, `paused` and `resumed` for intake, replay and report.
- **AC-SR9.3** A `stage_ended` row of a stage with no model shall carry usage of zero turns, zero dollars and zero tool calls.
- **AC-SR9.4** A `resumed` row of a stage with no model shall carry agent `ldatm-app/runner`, loop `none` and model `none`.
- **AC-SR9.5** The stage rows of one whole fixture run shall equal a hand-written golden file, times and order numbers apart.
- **AC-SR9.6** The run viewer and the stage tally shall read a runner-made events file with no change to either.

### AC-SR10 Packages, tracing and imports

- **AC-SR10.1** IF any of the four tracing variables is `"true"` in the shell, THEN the runner shall still attach no tracer and make no outbound call in the no-key tier.
- **AC-SR10.2** The runner shall set the four tracing variables to `"false"` in a module that is imported before any LangChain module.
- **AC-SR10.3** Only files under `src/adapters/langgraph/` shall import a package whose name starts with `@langchain/`.
- **AC-SR10.4** The app's `dependencies` shall be exactly the list of DR-SR9, each an exact version, with the lock file present.
- **AC-SR10.5** No file under `src/runner/` or `src/ports/` shall import an adapter. The composition root stays the one file that does.
- **AC-SR10.6** No graph node shall have a retry policy.

### AC-SR11 Agents, models and platforms

- **AC-SR11.1** No file this unit adds shall name a provider or a model.
- **AC-SR11.2** The Author stage the runner calls shall be the one the composition root builds from the command's flags, whichever loop they name.
- **AC-SR11.3** WHEN the intake names a platform the table's `device_adapters` lacks, the Author stage's gate shall refuse it as it does today, and the runner shall end `failed` with `gate_refused`.

### AC-SR12 The two engines

Added on 2026-12-20 for the owner's answer E10.

- **AC-SR12.1** IF the command names an engine that is not `langgraph` or `plain`, THEN it shall end `refused` with `bad_input` before any stage.
- **AC-SR12.2** IF, within one advance, the route names a stage that has already run in that advance, THEN the engine shall not run it again and shall end the advance with that stage's outcome. A stage that ended `done` and is named again ends the advance `failed` with `runner_error`.
- **AC-SR12.3** WHEN the command names no engine, the runner shall use `langgraph`.
- **AC-SR12.4** Both engines shall pass the shared engine suite: the same fixture runs, with the same stage calls, the same rows and the same endings.
- **AC-SR12.5** The plain loop shall keep no checkpoint and write no file. It ends `paused` when a stage reports a pause, and a later advance routes by the files.
- **AC-SR12.6** WHEN a run paused under one engine is resumed under the other, in either direction, the stages that run and their effects shall be the same as with one engine throughout.
- **AC-SR12.7** WHERE the engine is `plain`, the composition root shall load no file under `src/adapters/langgraph/`. It imports that adapter only inside the `langgraph` branch.
- **AC-SR12.8** A result shall name the engine that ran.

## 7. Contracts

### DR-SR1 The routing table

The function reads, at most: whether `intake.json`, `intake-approved.sha256`, `server-state.json`, `navigation-trace.json`, `author-meta.json`, `pause-state.json`, `replay-log.jsonl`, `verdict.json` and `verdict.html` are there; `provision.status`, `want_resolve_walkthrough` in the intake; `status` in the Author's meta; and whether any of the Author's own files in the table's `files` list is there, the events file and `helper-calls.jsonl` left out. First row that matches wins.

| # | The folder shows | Next | Mode |
|---|---|---|---|
| 1 | No `intake.json`, no form served | intake | start |
| 2 | No `intake.json`, a form served | intake | resume (pause `approval` open) |
| 3 | `intake.json` and no `intake-approved.sha256` | `blocked` | `intake_not_approved` |
| 3a | `intake.json`, provision not `ready` and not `deferred_android` | intake | resume |
| 4 | Intake ready, a walkthrough wanted, no `navigation-trace.json` | `blocked` | `walkthrough_needed` |
| 5 | No Author file | author | start |
| 6 | `pause-state.json`, or the Author's status `awaiting_review` | author | resume |
| 7 | Author files, status not `authored` and not `attempted_and_failed`, no open pause | `blocked` | `author_interrupted` |
| 8 | Author `authored`, no `replay-log.jsonl` | replay | start |
| 9 | Author `attempted_and_failed`, or a `replay-log.jsonl`, and no valid pair `verdict.json` and `verdict.html` | report | start |
| 10 | Both verdict files | `done` | |

The function never answers `resolve`. With a walkthrough wanted and the trace file there, row 4 doesn't match and rows 5 to 10 decide.

A replay log cut short by a crash routes to report by row 9, and the report's entry rule refuses it with the check's id. That is the contract doing the job, so the routing function doesn't count rows.

### DR-SR2 Pause kinds

| Kind | Stage | Open while | Id |
|---|---|---|---|
| `approval` | intake | The Glance form is served and `intake.json` is not there | `glance` |
| `ask` | author | As today | The ask's id |
| `review` | author | As today | The review's id |
| `unavailable` | author | As today | As today |

The first draft had a fifth kind, `walkthrough`, for resolve. It went with the resolve stage (E3). A missing walkthrough is a `blocked` route, not a pause.

### DR-SR3 The three stages' rules, as applied

The table's rules for intake, replay and report become `applied: true`, with these seven changes to the first cut. Resolve's three rules stay `applied: false`, as they are today.

| Rule | Change | Why |
|---|---|---|
| `intake.entry.not_approved` | Mode `start` only | A resumed intake is approved already |
| `intake.exit.*` | Checked for a claimed `done` only | A paused intake has no `intake.json` yet |
| `intake.exit.device_ready` | `ready` or `deferred_android` passes | The helper defers Android provisioning today |
| `report.entry.replay_ended` and `report.entry.or_author_failed` | One passing is enough: a rule group, `any_of` | The first cut wrote two blocking rules for an either-or |
| `author.entry.fresh` and its check `no_author_output` | The events file and `helper-calls.jsonl` are not Author output | The runner writes intake rows before the Author stage starts |
| `replay.exit.*` and `report.exit.*` | Checked for a claimed `done` only | A replay or report that failed on a helper fault, or was stopped, has no full log or verdict, and its own reason must stand |
| `report.entry.replay_ended` | Its check is `replay_complete`: every row has a result, and the log holds as many rows as the run profile names | A replay that was stopped, passed its cap or was killed leaves a short log, and a verdict over it would not say that runs are missing |

The eleven checks these rules name and the checker doesn't have yet (resolve's `run_id_is_intakes` is the twelfth, and is not written): `file_absent`, `file_present`, `approved_by_person`, `provision_ready`, `author_state_is_authored`, `author_state_is_failed`, `rows_for_profile`, `rows_have_outcome`, `failures_have_cause`, `log_unchanged`, `replay_complete`.

### DR-SR4 New reason codes

| Code | Outcome | Class | Used when |
|---|---|---|---|
| `stage_done` | done | | A stage with no model finished |
| `awaiting_approval` | paused | | Intake waits on the Glance form |
| `provision_failed` | failed | infra | Provisioning left the status `failed` |
| `helper_unavailable` | failed | infra | A helper couldn't start or passed its time cap |
| `run_stopped` | failed | person | A stop request or a signal ended the stage |

Five codes, so the closed list goes from 26 to 31. The first draft had a sixth, `awaiting_walkthrough`, the paused code of the resolve stage. It went with that stage (E3).

Both lists get them: `src/wire/reasons.ts` and the contract table, which FF-29.5 keeps equal. Exit codes: `provision_failed` and `helper_unavailable` 4, `run_stopped` 3.

**A gap, stated.** The Author stage maps a cancel to `runner_error` today. This unit doesn't change the driver, so a stop during the Author stage writes that row. The runner's result and the stop request file say it was a stop (CQ-SR6).

### DR-SR5 The checkpoint's files

- Folder: `<run_dir>/runner-checkpoint/`. Names: `cp-<checkpoint id>.json` and `w-<checkpoint id>.json`.
- State channels, a closed list: `run_id`, `stage`, `segment`, `pause`. Any other key must be the engine's bookkeeping: it starts with `__` or `branch:`.
- A pending write's value is a pause pointer or `{ id }`.
- A file is at most 16 KB. A run id must match `^[A-Za-z0-9._-]{1,200}$`.
- A temporary file is named `<file>.<pid>.tmp` and is renamed over its target.

### DR-SR6 The lock and the stop request

- `runner.lock`, in the folder that holds the run folders: `{ "schema": 1, "lock_id": "<random>", "pid": <n>, "run_id": "<id>", "since": "<time>" }`. Made with exclusive create. Removed when the runner ends.
- Stale when no process has that pid and no process is left in the helper's group that `runner-helper.json` names for the same lock id. A stale lock is replaced, whole.
- `runner-helper.json`, beside the lock: `{ "schema": 1, "lock_id": "<the lock's>", "pgid": <n>, "since": "<time>" }`. Written whole when a helper is started, removed when it has ended.
- `runner-stop.json`, in the run folder: `{ "schema": 1, "lock_id": "<the live runner's>", "requested_at": "<time>" }`. Written whole. The runner reads it once a second while a stage runs. It is never deleted: a later stop overwrites it, and a later runner has another lock id.

### DR-SR7 Where a chaos fixture ends the process

1. After a stage function returned and before `stage_ended` is written.
2. After `stage_ended` and before the engine's checkpoint write.
3. After the checkpoint write and before the next stage's entry check.
4. After a `paused` row and before the interrupt's checkpoint write.
5. In the middle of a checkpoint write: a temporary file left, a target cut short.

Each is run after intake, author, replay and report where it applies. Points 1 to 3 are run for both engines; for the plain loop, 2 and 3 are one point. Points 4 and 5 are the LangGraph engine's. Two more: the checkpoint folder deleted at each pause, and the events file made unwritable for a whole run.

### DR-SR8 The command seam

```ts
/** src/ports/run-commands.ts. Types only. */
export type PauseKind = "approval" | "ask" | "review" | "unavailable";
export type EngineName = "langgraph" | "plain";
export type RunnerStage = Exclude<StageName, "resolve">;

export interface RunOptions {
  subjectsRoot: string;
  /** Absent: "langgraph". */
  engine?: EngineName;
  /** The Author flags the app's command takes today: the loop, the model asked for, the caps. Nothing is defaulted to a provider. */
  author: AuthorFlags;
  /** Seconds to keep watching an open pause. Absent: end at the first pause. */
  waitSeconds?: number;
}

export interface StartInput {
  test: string;
  platform: "ios" | "android";
  app?: string;
  env?: string;
  profile?: "single" | "rehearsal";
  options: RunOptions;
}

export type RunResult =
  | { ending: "done"; run_id: string; run_dir: string; engine: EngineName }
  | { ending: "paused"; run_id: string; run_dir: string; engine: EngineName; pause: { stage: RunnerStage; kind: PauseKind; id: string; url: string | null } }
  | { ending: "failed"; run_id: string; run_dir: string; engine: EngineName; stage: RunnerStage; reason: ReasonCode; class: ReasonClass; checks: string[]; stopped: boolean }
  | { ending: "blocked"; run_id: string; run_dir: string; engine: EngineName; why: string }
  | { ending: "refused"; why: "lock_held" | "bad_input" | "pause_mismatch"; detail: string };

export interface RunStatus {
  run_id: string;
  run_dir: string;
  next: RunnerStage | "done" | "blocked";
  why: string | null;
  pause: { stage: RunnerStage; kind: PauseKind; id: string; answered: boolean | null } | null;
  live: { lock_id: string; pid: number; since: string } | null;
  stop_requested: boolean;
}

export interface RunCommands {
  /** Makes the run folder by the intake helper's preflight, then advances. */
  start(input: StartInput): Promise<RunResult>;
  /** Advances a run folder, whoever made it. */
  resume(run: { runDir: string }, options: RunOptions): Promise<RunResult>;
  stop(run: { runDir: string }): Promise<{ stop: "requested"; lock_id: string } | { stop: "not_running" }>;
  status(run: { runDir: string }): Promise<RunStatus>;
}
```

**The command line.** `node dist/src/cli.js run start|resume|stop|status …`. Each prints one JSON line on standard output. `start` and `resume` take `--engine langgraph|plain`. Progress is not on this seam: a caller follows `run-events.jsonl`.

**The `blocked` reasons a caller will see:** `intake_not_approved`, `walkthrough_needed`, `author_interrupted`, and one that names an unreadable file.

**A wait that is not a pause.** While provisioning's retry page waits (AC-SR3.8), `status` shows a live runner and no pause. The helper writes the page's address to `unreachable-choice.json` in the run folder.

### DR-SR9 The app's runtime packages

`@anthropic-ai/claude-agent-sdk` 0.3.337, `zod` 4.6.7, and three new: `@langchain/langgraph` 1.8.1, `@langchain/core` 1.5.6, `@langchain/langgraph-checkpoint` 1.2.3. The other 18 come by the lock file. The plain loop needs none of the three.

## 8. The ports

Unchanged, used as written: `StageFn`, `StageRecorder`, `CheckpointPointers`, `nextStage`, `withContract`. Changed: the pause kind of `StageOutcome` (§5). New, types only:

```ts
/** src/ports/checkpoint.ts */
export interface CheckpointFiles {
  /** undefined when the file is absent or damaged. */
  read(name: string): unknown | undefined;
  /** Whole or absent. Refuses what DR-SR5 doesn't allow. */
  write(name: string, value: unknown): void;
  names(): string[];
  /** Removes this store's own files and no other. */
  discard(): void;
}

/** src/ports/helper-runner.ts */
export type HelperRunner = (call: { helper: string; args: string[]; capMs: number }, signal: AbortSignal) => Promise<{ exit: number | null; stdout: string; stderr: string; fault?: "spawn" | "timeout" | "aborted" }>;

/** src/ports/engine.ts */
export interface Route { next: RunnerStage | "done" | "blocked"; mode?: "start" | "resume"; why?: string }
export interface EngineInput {
  run: { runId: string; runDir: string };
  stages: Record<RunnerStage, StageFn>;
  route: (runDir: string) => Route;
  openPause: (runDir: string) => { stage: RunnerStage; kind: PauseKind; id: string } | null;
  /** The plain loop ignores it. */
  checkpoints: CheckpointFiles;
  signal: AbortSignal;
  maxSteps: number;
}
export type EngineEnding =
  | { kind: "done" }
  | { kind: "paused"; pointer: CheckpointPointers }
  | { kind: "failed"; outcome: Extract<StageOutcome, { outcome: "failed" }> }
  | { kind: "blocked"; why: string }
  | { kind: "refused"; why: "pause_mismatch" };
export interface StageEngine { advance(input: EngineInput): Promise<EngineEnding> }
```

**What an engine may not do.** Decide an order (it calls `route`), read a run's files itself, or hold a stage's result beyond the pause pointer.

**What every engine does, in these steps.**

1. Ask the route. `done` ends the advance done; `blocked` ends it blocked.
2. If the stage named has already run in this advance, end with its outcome (AC-SR12.2).
3. Run the stage. `paused` ends the advance paused. Anything else goes back to step 1.

The LangGraph engine does this as a graph with a checkpoint. The plain loop does it as a loop with none.

## 9. Permissions

The runner can start the Author stage's agent run with no person at the keyboard. The table that follows from that is [the permission policy](../plans/ldatm-stage-runner.permission-policy.md), approved by the owner on 2026-12-20. In one line: the runner adds no tool and no permission to any Author loop, it starts the Author stage only on an intake a person approved, and it makes no approval itself. One helper may wait on a person inside a stage, for at most 600 seconds (the policy's row 15).

## 10. Fitness functions

All run in the no-key tier, with no device. The plan's governance table names the test file of each.

| Id | Rule | Kind |
|---|---|---|
| FF-31.1 | Only `src/adapters/langgraph/` imports `@langchain/*`. `src/runner/` and `src/ports/` import no adapter. The composition root imports the LangGraph adapter only inside its own branch | Reads source |
| FF-31.2 | Each stage function is called directly in a test, with no engine. Every stage the engine gets is wrapped | Fixture |
| FF-31.3 | The routing table test: every row of DR-SR1, twice, and agreement with `stage_tally.py` | Fixture |
| FF-31.4 | Through a fixture run with two pauses, every checkpoint file has only DR-SR5's keys and is under 16 KB. A write is whole or absent. `discard` touches only its folder | Fixture |
| FF-31.5 | A counting stand-in sees each device effect once across every pause and resume. A resume for another run or another pause is refused | Fixture |
| FF-31.6 | With the checkpoint deleted, damaged or stale, the runner runs the same stages | Fixture |
| FF-31.7 | With tracing asked for by the shell, no tracer is attached and no outbound call is made | Fixture |
| FF-31.8 | A second runner is refused while one is live. A paused run holds no lock | Fixture |
| FF-31.9 | No node of the compiled graph has a retry policy | Fixture |
| FF-31.10 | `dependencies` is exactly DR-SR9's list (FF-28.6, with the list changed) | Reads source |
| FF-31.11 | The chaos fixtures of DR-SR7 | Fixture |
| FF-31.12 | The golden file of stage rows | Fixture |
| FF-31.13 | Both engines pass the shared engine suite. A run that changes engine at a pause has the same effects | Fixture |

FF-31.4, FF-31.6, FF-31.7 and FF-31.9 are about the LangGraph engine. The others hold for both.

## 11. Risks, and where this unit touches track A, step 2

| Risk | Reading |
|---|---|
| The checkpoint is dead weight | True by design (§3.5). It is kept small and safe to lose. The owner kept LangGraph (H2) and had the plain loop built beside it (E10) |
| Two engines drift apart | One shared suite (FF-31.13). A behaviour only one engine has is a failed test |
| A helper waits on a person while the runner holds the lock | Bounded at 600 seconds (AC-SR3.8). No other run can start in that runs folder meanwhile |
| A run that wants a walkthrough can't finish without the skill path | By the owner's answer E3. The blocked reason names the walkthrough |
| A LangGraph bump changes the saver's interface or what a resume runs | Exact versions. FF-31.4 to FF-31.6 run on every change |
| 21 packages for one loop | The unused clients are never imported (FF-31.1) and tracing is off (FF-31.7). The cost is supply-chain surface, stated on the sheet |
| The first-cut rules of three stages meet real folders for the first time | DR-SR3 lists five changes found by reading. More may show; the first wave checks them against fixture folders of real shape |
| A stop in the Author stage reads as a runner error | Stated in DR-SR4. Deferred |
| Two runs at once by the skill path | The skill path takes no lock. The lock stops two runners, not a runner and a skill agent |

**Where this unit and track A, step 2 touch the same files.** `src/cli.ts` (A2 adds the `lean` branch; this unit adds the `run` argument), `src/wire/limits.ts` (A2 adds a loop name; this unit changes `RUNTIME_PACKAGES`), `schemas/stage-contract.json` (A2 adds one Author file name; this unit applies three stages' rules and adds five reasons). A2 says "no new package" and "the contract table gains one name": both are true of A2 alone and stop being true when this unit lands after it. The branches are stacked (tracks plan, R2), so this is an ordering note, not a conflict. It is item X1 of the approval sheet.

## 12. Deferred, with what brings each back

| Item | Brings it back |
|---|---|
| Fan-out: many tests, many devices (T4), and a device permit (F21) | The owner settling T4 |
| **Resolve in the runner** (F22): a resolve node, a resolve stage function, the `walkthrough` pause kind, the code `awaiting_walkthrough`, resolve's three contract rules applied. And the Author-to-resolve loop (F23) | The owner, 2026-12-20: "lets not work on resolve stage. current resolve is not intuitive. we will fix in future. keep resolve in backlog for now". It comes back when resolve is reworked |
| A pause kind for provisioning's retry page, so that no helper waits inside a segment | The console needing to show that wait as a pause |
| LangGraph's validation package (F15) | A saver bug our own tests missed |
| Pruning the checkpoint (F16) | Checkpoint folders that matter on disk |
| `run_stopped` for the Author stage | A tally that needs stops apart from runner errors |
| A stop of a run that is paused, as an end state | The console needing "abandon" as an action |
| Streaming progress over the seam | The console finding the events file too slow |

## 13. Traceability

| Asked for | Criteria | Contract | Check |
|---|---|---|---|
| The graph over the runner's four stages | AC-SR1, AC-SR7.8 | DR-SR1 | FF-31.3 |
| Two engines (E10) | AC-SR12 | §8 | FF-31.13 |
| `withContract` on every stage | AC-SR2 | DR-SR3, DR-SR4 | FF-31.2 |
| `nextStage` pure | AC-SR1.3 to 1.7 | DR-SR1 | FF-31.3 |
| One pause kind | AC-SR3 | DR-SR2 | FF-31.5 |
| The file checkpoint behind a port | AC-SR4 | DR-SR5 | FF-31.4, FF-31.6 |
| Python stages as `StageFn` | AC-SR5 | §8 | FF-31.2 |
| A skill-path run | AC-SR6 | DR-SR1 | FF-31.3, FF-31.6 |
| Stop and resume across processes | AC-SR7 | DR-SR6 | FF-31.8, FF-31.11 |
| Chaos fixtures | AC-SR7.7 | DR-SR7 | FF-31.11 |
| The command seam | AC-SR8 | DR-SR8 | Its own tests |
| The §10.18 checks | §4's second table | | FF-31.1 to FF-31.9 |

## 14. Non-goals

- No live run, and no claim about a device, a model or Android.
- No console and no user interface.
- No resolve stage in the runner, and no change to the resolve helper or its skill.
- No batch of tests, no schedule, no parallel run.
- No change to the Author loops, the dispatcher, the tools or the prompts.
- No new row type in the events file, and no change to the viewer.
- No hosted tracing, and no hosted LangGraph server.

## 15. Clarify: the defaults taken

Each had a safe default, so none was asked. Each was an item on the approval sheet (E1 to E10). **The owner answered them on 2026-12-20: seven stand, and three were changed** (CQ-SR3, CQ-SR7, CQ-SR10). Seven more defaults were taken while revising (CQ-SR11 to CQ-SR17). **The owner confirmed all seven on 2026-12-20:** asked "Do you confirm the stage runner's revisions and its seven new defaults?", the owner answered "Confirm all".

| Id | Question | Default taken | Why it is safe |
|---|---|---|---|
| CQ-SR1 | Does the process stay up across a pause? | No. It ends, and a new process resumes. `--wait` is the opt-in | The Author command already works this way, and a paused run then holds nothing |
| CQ-SR2 | May the runner delete its own stale checkpoint, given that nothing deletes a run folder? | Yes, files under `runner-checkpoint/` only | They are the runner's working files and hold nothing the folder lacks |
| CQ-SR3 | Does the runner drive the resolve studio? | **Changed by the owner (E3):** "Leave resolve out". No resolve node and no `walkthrough` pause. The route answers `blocked` (AC-SR1.9). The first draft paused instead | The owner's answer |
| CQ-SR4 | Where does a failed Author stage go? | To report, as the table's report entry rule says | No loop is added |
| CQ-SR5 | How many runners at once? | One for the runs folder | The brainstorm's check 15. T4 is open |
| CQ-SR6 | What does a stop write for the Author stage? | Today's `runner_error` row; the driver isn't changed | No accepted behaviour changes |
| CQ-SR7 | Does a helper ever ask a person inside a segment? | **Changed by the owner (E7):** "Let helpers ask", and "Keep the 600 s cap". One exception, bounded (AC-SR3.8). The first draft said no | The owner's answer |
| CQ-SR8 | Where do the Author flags of a resumed run come from? | From the command, each time. No options file is written | The Author command does the same, and no model is pinned in a file |
| CQ-SR9 | One composition root or two? | One. `cli.ts` gains the first argument `run` | FF-28's import rule stays as written |
| CQ-SR10 | Is the plain loop built beside LangGraph? | **Changed by the owner (E10):** "Build both". The first draft built one | The owner's answer |
| CQ-SR11 | Which engine runs when the command names none, and how does a caller pick? | `langgraph`. `--engine langgraph\|plain` on `start` and `resume`, `engine` in `RunOptions`. A result names the engine that ran | LangGraph was the owner's H2 answer. A closed list of two |
| CQ-SR12 | Where do the plain loop's tasks go? | In wave 3, with the shared engine suite, before any package is installed. LangGraph's engine then has to pass a suite that already exists | The suite is proven on the simpler engine first |
| CQ-SR13 | May a run change engine between advances? | Yes, in either direction (AC-SR12.6). With `plain`, the LangGraph adapter is not loaded (AC-SR12.7) | Both route by the files. A stale checkpoint is thrown away. It is what makes the plain loop a fallback |
| CQ-SR14 | May a stage run twice in one advance? | No (AC-SR12.2). A failed stage the route names again ends the advance | Two engines need one stated rule here. It was implied before |
| CQ-SR15 | What does an unanswered retry page write? | `helper_unavailable`, class infra, exit 4, as any helper past its cap. No `paused` row; `status` shows a live runner | The owner's option said failed, helper stopped, lock freed. No new code is added for it |
| CQ-SR16 | What is the blocked reason for a missing walkthrough? | `walkthrough_needed`, exit 2. The route never answers `resolve`. Resolve's three rules in the table stay as they are | The owner's option said "blocked with a reason that names the walkthrough" |
| CQ-SR17 | Does the eval cut point move, now the last helper change is in wave 2? | No. It stays "after wave 3", as the owner answered C1 | The owner's words. Wave 3 changes no helper |
