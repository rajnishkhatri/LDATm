---
type: architecture
title: ADR 0031 — Run the five stages from a LangGraph graph, with the run folder deciding what is next and a file checkpoint that holds only pointers
description: 'Accepted 2026-12-20, by the owner. The owner accepted the first draft; it was then revised for the owner''s answers E3, E7 and E10, and the owner confirmed the revised text the same day. After those answers the runner runs four of the five stages (resolve stays with the skill path), one helper may wait on a person for at most 600 seconds, and two engines are built, LangGraph the default and the owner''s choice. A stage runner in the app takes one test from intake to report. The run folder decides what is next through one pure function; every stage runs through the contract wrapper; every human step is one pause held by one wait node; the engine sits behind a port and its first form is LangGraph 1.8.1 with a file checkpoint of pointers that is safe to lose. It would amend ADR 0021 on two points: the hold on further app work, and the list of runtime packages, which gains three exact versions. A probe showed the pause fits in one shape under three rules, and that the checkpoint then adds no durability; the plain loop is recorded as the other way.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, stage-runner, langgraph, ports-and-adapters, fitness-functions]
---

# ADR 0031. Run the five stages from a LangGraph graph, with the run folder deciding what is next and a file checkpoint that holds only pointers

## Status

**Accepted — 2026-12-20, by the owner.** Agent-drafted for [the stage runner's spec](../../../../sdd/specs/ldatm-stage-runner.spec.md) and filed Proposed the same day.

**How it was accepted.** Asked whether they accept ADR 0031 (item S4 of [the approval sheet](../../../../sdd/plans/ldatm-stage-runner.approval-sheet.md)), the owner first answered "walk me through proposed nodes, conditional nodes, full graph of langgraph stage runner". After a walk-through of the five stage nodes, the wait node and the route, the owner answered "Accept ADR 0031". Three other answers of the same sitting changed that text (E3, E7 and E10), so the revised text went back to the owner once. Asked "Do you confirm the stage runner's revisions and its seven new defaults?", the owner answered "Confirm all". The rules below are as they were when the owner confirmed them (commit `c6a25bf`); no rule changed between that and Accepted.

**The owner's answers the rules rest on,** each of 2026-12-20, in the owner's words:

- Rules 2 and 9, and four stages instead of five: "lets not work on resolve stage. current resolve is not intuitive. we will fix in future. keep resolve in backlog for now", and then "Leave resolve out (Recommended)". The other three stages' rules: "Apply them".
- Rule 3's exception: "Let helpers ask", and then "Keep the 600 s cap (Recommended)".
- Rule 4: "LangGraph 1.8.1", and "Build both".
- Rule 5, deleting a stale checkpoint: "Keep: it may delete them".
- Rule 6: "Accept 1.8.1", "Accept 1.5.6", "Accept 1.2.3", "Accept the 18", and "Leave it out (Recommended)" for the validation package.
- Rule 8: "Keep: the process ends", and "Keep: one at a time".
- Rule 10: "Keep: from the command", and "Keep: one root".
- Building the unit while ADR 0021's hold stands for the rest: "Yes, build it now (Recommended)". The note on ADR 0021: "Add the note", and "Accept the change".
- What stays unproven (the runner on a device, on Android, with a real Author loop inside it, and the rest of the sheet's item U1): "Acknowledged".

**The title says five stages.** After the owner's answer E3 the runner runs four: intake, author, replay and report. The file's name and title are kept as they were.

**The engine is the owner's choice.** Item H2 offered LangGraph 1.8.1 or a plain loop. The sheet's recommendation was the plain loop unless fan-out was the next thing built on it. The owner answered "LangGraph 1.8.1". To item E10 the owner answered "Build both": the plain loop is built too, as a second adapter held to the same suite.

- It carries the owner's decision T3 of 2026-12-19: LangGraph is the stage runner, in TypeScript, with a file checkpoint in the run folder behind a port.
- **It amends [ADR 0021](0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md) on two points:** the hold ("before any further LDATm app work (UI, batch runner)") and the package rule ("No other runtime dependency"). ADR 0021's decision text is not edited. It carries a dated note of 2026-12-20 that links here, word for word as [the approval sheet](../../../../sdd/plans/ldatm-stage-runner.approval-sheet.md) proposed it under A1 and A2.
- It builds on [ADR 0027](0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md), [ADR 0028](0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md) and [ADR 0029](0029-check-each-stage-in-and-out-from-one-contract-table.md), and amends each by reference on one point: the card's place in the events file, one more pause kind on the port's type, and five more reason codes with three stages' rules applied. The spec's §5 lists them.
- It names no provider and no model, and it is the same for iOS and Android.

## Context

A person or a skill agent walks a test through intake, resolve, author, replay and report today. Only the Author stage is code with a contract around it. The foundation left three seams for a runner: the stage function's shape, a routing function, and a contract wrapper. ADR 0029 wrote rules for the other four stages and applied none.

Four forces:

- **A human step can last hours.** The Glance form, an ask, the end review. A run must stop there with nothing held, and go on in a new process.
- **A device step must never run twice.** A second replay or a second tap after a crash changes the test's record.
- **The run folder is the record** (ADR 0027). A run made by the skill path must be served as well as one the runner started.
- **The owner wants a base for more than one test at a time** later (T4, still open).

**The alternatives.**

- **A LangGraph graph** with a checkpoint saver of our own. The owner's pick.
- **A plain TypeScript loop** over the routing function (the brainstorm's §10.6). No package, no checkpoint.
- **A workflow server** (a durable-execution product). It would add a server to a tool that runs on one laptop.
- **Keep the skill agent as the runner.** No code; and no way to run without an agent reading the lifecycle table.

**What the probe found (hypothesis H8, the spec's §3).** LangGraph's `interrupt()` re-runs its node from the first line on a resume, and matches a resume to an interrupt by order. With the stage call and the interrupt in one node, a stage function ran twice per resume and one pause's resume reached another pause. With the interrupt alone in its own node, every node and edge asking the run folder first, and a resume carrying only the pause's id, a whole run over seven processes had every effect exactly once. In that shape the checkpoint holds nothing the run folder doesn't: a run went on correctly with its checkpoint deleted.

| | LangGraph graph | Plain loop | Workflow server | Skill agent |
|---|---|---|---|---|
| New packages | 21 | 0 | Many, and a server | 0 |
| Durability beyond the run folder | None, under the three rules | None | Its own store, a second record | None |
| One shape for stage, pause, resume | Yes | Yes, ours | Yes | No |
| A base for fan-out later | A known one | We would write it | Yes | No |
| Code we own | A saver and a graph, about 300 lines | A loop, about 40 lines | Workers and a deployment | None |
| Risk of a device step run twice | Real if the checkpoint is trusted; closed by the rules | Closed by the routing function alone | Closed by its own rules, which we would learn | Open |
| Unused code that rides along | A hosted-tracing client and a hosted-server client | None | Much | None |

## Decision

We will run four of the five stages (intake, author, replay and report) from a stage runner in the app, under these rules. Resolve stays with the skill path until it is reworked; the owner: "current resolve is not intuitive. we will fix in future".

1. **The run folder decides what is next.** One pure function reads the folder and answers the next stage, `done` or `blocked`. Every node and every edge calls it. The engine never decides an order.
2. **Every stage the runner runs goes through the contract wrapper.** Entry check, start row, the stage, exit check, end row. The rules of intake, replay and report become applied; resolve's stay as they are. Each stage the runner runs writes stage rows.
3. **One pause for every human step.** A stage reports a pause as its outcome. One wait node holds the interrupt. A resume carries the pause's id and nothing else. **One exception, by the owner's answer E7:** provisioning's own retry-or-stop page may wait on a person inside the intake stage, for at most 600 seconds.
4. **The engine sits behind a port, and two are built.** LangGraph is the default and the owner's choice. A plain loop of about forty lines is the second. Both pass one shared suite, and a run may change engine between advances. Only `src/adapters/langgraph/` imports a `@langchain/` package, and that adapter is loaded only when its engine is asked for.
5. **The LangGraph engine's checkpoint holds pointers, never content.** A write is whole or absent. When the checkpoint and the stage files disagree, the stage files win and the checkpoint is thrown away. Deleting it changes nothing a run does.
6. **The app's runtime packages are five, each an exact version:** the two of ADR 0021, and `@langchain/langgraph` 1.8.1, `@langchain/core` 1.5.6 and `@langchain/langgraph-checkpoint` 1.2.3. The rest come by the lock file.
7. **Tracing is switched off in code** before the first graph call, whatever the shell has set. No hosted tracing platform and no hosted graph server is used. No node has a retry policy.
8. **The process ends at a pause.** One runner is live for a runs folder at a time. A stop is a file in the run folder, or a signal.
9. **The runner has no platform branch and names no model.** A run made by the skill path is routed by the same function. It never routes to resolve: a walkthrough that is wanted and not done is a `blocked` route, and the run goes on to the Author stage once the skill path has left the trace file.
10. **Something outside the runner starts and stops a run through one interface:** start, resume, stop, status.

**Why, technically.**

- Rules 1, 3 and 5 are what the probe showed to be needed. Each closes a failure that was seen: a stage run twice, a resume crossing pauses, a replay repeated after a crash.
- Rule 4 keeps the choice of engine to one folder. The checks are written against the port, so they hold for the plain loop too.
- Rule 2 finishes what ADR 0029 started: a stage that isn't checked can leave a folder the next stage misreads.

**Why, for the work.**

- The owner decided on LangGraph as the base for later fan-out, and nothing in the probe rules that out. The probe also showed that the plain loop meets this unit's criteria with no package, and the sheet said so. The owner kept LangGraph and had the plain loop built beside it.
- The first three build waves need no package. The plain loop and the shared suite are built there, so the suite exists before LangGraph is installed.

## Consequences

**Good.**

- One command takes a test from intake to report, stopping at each human step.
- Four stages are checked in and out by one table, and all four are in the events file.
- A fallback engine with no package, proven by the same suite.
- A crash at any stage boundary is recovered from the files, and the chaos fixtures show it.
- The console's last step has a seam to call.

**Bad, and accepted if this is accepted.**

- **21 new packages for no gain in durability.** Three of them are clients the runner never calls: `langsmith`, `@langchain/langgraph-sdk` and `js-tiktoken`. They are supply-chain surface in the process that also holds the model key.
- **A checkpoint that is dead weight by design.** It exists because LangGraph needs one. About 26 KB a run.
- **A saver of our own to keep working across LangGraph versions.** LangGraph's validation suite for savers is not used, because it would bring a second test runner.
- **The helpers' folder changes,** so an eval version starts.
- **One runner at a time** until T4 is settled.
- **Two engines to keep.** Every change to how an advance steps is made twice and tested once.
- **Resolve still needs a skill agent.** A run that wants a walkthrough stops as blocked until a person has done it by the skill path.
- **One wait on a person is not a pause.** While provisioning's retry page waits, the runner's process and its lock are held, for at most ten minutes, and the events file shows no `paused` row.

**What the other options give.** The plain loop is no longer a losing option: it is built as the second engine. On its own it would have been the same behaviour with no package and about 260 fewer lines, and no ready base for fan-out. A workflow server: real durability, which this design shows is not needed while the run folder is the record.

**What this constrains later.** Fan-out must keep rule 1: a parallel branch still asks its own run folder. A future engine must pass the same suite. A new human step must be a pause kind, never a helper that waits.

## Compliance

Fitness functions, each a test with a bad example, all with no key and no device. They are specified in [the spec's §10](../../../../sdd/specs/ldatm-stage-runner.spec.md) and placed in waves by [the plan's §6](../../../../sdd/plans/ldatm-stage-runner.plan.md). None exists yet.

| Id | Rule it holds | Check |
|---|---|---|
| FF-31.1 | 4 | Only `src/adapters/langgraph/` imports `@langchain/*`; the runner and the ports import no adapter |
| FF-31.2 | 2 | Each stage function runs with no engine; every stage the engine gets is wrapped |
| FF-31.3 | 1, 9 | The routing table test, each folder twice, and agreement with the stage tally |
| FF-31.4 | 5 | Checkpoint files hold only the allowed keys, stay under 16 KB, are whole or absent; discarding stays in its folder |
| FF-31.5 | 3 | Each device effect once across every pause and resume; a resume for another run or pause is refused |
| FF-31.6 | 5 | Checkpoint deleted, damaged or stale: the runner runs the same stages |
| FF-31.7 | 7 | With tracing asked for by the shell, no tracer is attached and no outbound call is made |
| FF-31.8 | 8 | A second runner is refused; a paused run holds no lock |
| FF-31.9 | 7 | No node of the compiled graph has a retry policy |
| FF-31.10 | 6 | `dependencies` is exactly the five names, each an exact version |
| FF-31.11 | 1, 5, 8 | The process ended at each of five points and resumed: no device effect twice |
| FF-31.12 | 2 | The stage rows of one whole fixture run equal a golden file |
| FF-31.13 | 4 | Both engines pass the shared suite; a run that changes engine at a pause has the same effects |

Rule 10 is held by the command tests of the task list, not by a fitness function. The exception in rule 3 is held by the intake stage's own test of the cap (task `SR31`), on a stand-in.

**By review, not by test:** each LangGraph version bump, by the owner, with FF-31.4 to FF-31.6 and FF-31.11 run before it is accepted. That the skill path takes no lock is ungoverned, and said so.

## Notes

Author: agent-drafted, 2026-12-20, for the owner's sitting.
Approved by / date: the owner, 2026-12-20 ("Accept ADR 0031" to the first draft; "Confirm all" to the revised text).
Superseded date: —
Last modified / by / what: 2026-12-20, first draft (commit `322621b`). 2026-12-20, agent, revised for the owner's answers H2, E3, E7 and E10; the status was unchanged (commit `c6a25bf`). 2026-12-20, agent: the status set to Accepted with the owner's words. No rule changed.
