---
type: architecture
title: ADR 0027 — Keep the run folder as the record, and write one run events file per run
description: 'Accepted 2026-12-19 by the owner; agent-drafted for the foundation spec the same day. States for the first time that a run''s folder is its record and every other store is derived from it or points at it. Adds one append-only file per run, run-events.jsonl, with a run card, stage rows that carry a coded outcome, and model rows, written in line by one module. Tracing never stops a run. Nothing is sent to a hosted platform.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, author, trace, evals, run-folder]
---

# ADR 0027. Keep the run folder as the record, and write one run events file per run

## Status

**Accepted — 2026-12-19, by the owner.** Asked "Do you accept the foundation's spec, plan, tasks and ADRs 0027, 0028 and 0029?", the owner answered "Accept all". Agent-drafted for [the foundation's spec](../../../../sdd/specs/ldatm-author-port.spec.md) and filed Proposed the same day.

- Carries three of the owner's decisions of 2026-12-19: traces stay local, with no LangSmith or Langfuse; tracing is one event file per run with a run card and stage rows, taking `agenticframework`'s practices and not its code; and the run folder rule is written down (T9-a, T9-c).
- Changes no rule of [ADR 0021](0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md) to [ADR 0026](0026-run-the-intake-agent-before-the-author-and-hand-it-the-earlier-runs-list.md). The session record of AC-AA9 and the helpers' own files stay as they are.
- The reason codes on a stage row belong to [ADR 0029](0029-check-each-stage-in-and-out-from-one-contract-table.md). The sink that adapters write model rows through belongs to [ADR 0028](0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md).

## Context

**Nobody can sort the runs that stop early.** 70 of 336 run folders have no verdict, and all 25 runs of the Author app are among them. The evals read a folder only once it has `verdict.json`, so those runs are invisible to them. A run that fails in the author stage leaves `status` and a reason string, and on the app's failure path nothing says which agent or model ran it (`meta.ts:4`); the report then falls back to `unknown` (`report_build.py:88-89`).

**The run folder is already the record, but no ADR says so.** The stages route by which files exist, each stage checks its own input, the verdict needs no model, and every reader derives from the folder. A phrase search of the ADRs found no statement of the rule. Three later pieces would each be tempted to keep a second store: a stage runner's checkpoints, a console's state and a trace.

**What exists can't serve as the trace.**

- The step file's rows share only `phase`. They have no schema version, no order number and no run id, and six modules read the file back as working state, so its shape can't change freely.
- The run viewer reads the Claude SDK's own transcript, which sits outside the run folder and whose shapes the SDK doesn't document (`build_viewer.py:10`, `:25`). A second model provider would have no such file.
- The owner ruled out a hosted trace platform for now.

**Three readers are waiting for one contract:** the evals, the run viewer and the console of the frontend brainstorm.

**Options considered.**

| Option | For | Against |
|---|---|---|
| A. Leave it: the SDK transcript, the helpers' files and the session record | Nothing to build | The early-stopped runs stay unsorted. A second provider has no trace. The console has no contract |
| **B. One event file per run: a run card, stage rows and model rows, written in line by one module** | Every run says who ran it, under what settings and how it ended. One contract for three readers. About 150 lines | One more file to keep in step with the code. The model's words sit in a second place |
| C. `agenticframework`'s three files as they are, with its hash chain and a signed card (T7-d, T7-e) | Evidence of tampering. A proven design | Several times the size. Production hardening, which the owner deferred for the PoC |
| D. A hosted trace platform | Rich views for free | Screens and prompts leave this Mac. The owner said no for now |
| E. Add a schema version and an order number to the helpers' step rows, and read those (T7-c alone) | No new file | The step file is working state. It has no card and no stage outcome. Every helper change is a new version for the evals |

**Trade-off matrix.** Weights are 1 to 3 for this workspace, and scores are 0 to 3, higher being better. Security and privacy, reproducibility and verifiability carry the most weight because they are the worksheet's top three.

| Factor | Weight | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|---:|
| Verifiability: every run says who ran it and how it ended | 3 | 0 | 3 | 3 | 3 | 1 |
| Security and privacy: nothing leaves this Mac, and no new copy of a screen | 3 | 3 | 2 | 2 | 0 | 3 |
| Reproducibility: complete pins on every run | 3 | 1 | 3 | 3 | 2 | 1 |
| Evolvability: one contract for the evals, the viewer and the console | 2 | 0 | 3 | 2 | 1 | 1 |
| Reliability: tracing can't stop a run | 2 | 3 | 3 | 2 | 1 | 2 |
| Build cost (3 is cheapest) | 1 | 3 | 2 | 0 | 1 | 1 |
| **Weighted total** | | **21** | **38** | **32** | **20** | **22** |

## Decision

We will keep each run's folder as its record, and add one events file to it that every stage's process appends to through a single writer (option B).

**The technical reason** is that the folder already is the record in practice, and writing the rule down stops three later pieces from each adding a store of their own. **The business reason** is cost and time: about 150 lines and no paid service give the evals the 70 runs they can't read today, and give the console a contract to build against before the stage runner exists.

1. **The run folder is the record.** Every other store is derived from it or points at it. When a derived store and the folder disagree, the folder wins and the derived store can be thrown away.
2. **One named store sits outside it.** A paused run on the Claude path needs the SDK's session transcript to resume. `agent-session.json` points at it by session id. Nothing else outside the folder may be needed to continue or to judge a run.
3. **Nothing moves, renames or deletes a run folder.** The evals keep each trace by its path.
4. **One events file per run:** `run-events.jsonl` in the run folder, append-only.
5. **Every row stands alone.** It carries `schema`, `run_id`, `seq`, `at`, `type`, `stage` and `segment`. `schema` is 1. A change that removes or renames a field is a new schema number.
6. **The row types are a closed list of ten:** `run_card`, `stage_started`, `stage_ended`, `paused`, `resumed`, `model_turn`, `thinking`, `tool_call`, `tool_result`, `tool_refused`. Each type has fixed fields, which the spec lists.
7. **One writer.** One module in a process opens the file for writing. Rows are written in line: no background thread and no second process.
8. **Tracing never stops or changes a run.** The writer gives a row its `seq` before it writes, so a row that can't be written leaves a gap that can be seen. It counts the rows it drops, and the count goes on the stage's end row. No error from the writer reaches the caller.
9. **The run card is the first row.** It names the agent label, the loop, the model asked for, the platform, whether the run is a fixture run, the workspace's commit and dirty flag as the intake recorded them, the app's package versions, the allowed tools, the caps, and the intake's policies and approval hash. It isn't signed.
10. **Stage rows carry the outcome.** Each segment of a stage has a start row and an end row. The end row holds `done`, `paused` or `failed`, a reason code from ADR 0029's closed list, the duration, the usage, and the ids of the checks that failed or warned. It never holds a field's value, because a value may be screen text.
11. **Model rows hold the model's own words:** its text, its thinking summaries and the inputs of its tool calls. The owner chose this on 2026-12-19, because a person reading for the failure list needs the turns.
12. **What a model row leaves out.** Typed text is stored as `[typed]` and a key name as `[key]`, as AC-AA10.1 already does elsewhere. A tool's result is never copied: the row holds whether it succeeded, its size and a reference to the helper's own record. Screens and page sources are referenced by file name and never copied.
13. **Readers skip what they can't read.** A reader skips a line it can't parse and a row whose type it doesn't know, and counts both.
14. **Who writes.** The Author app writes the card and the author stage's rows. On the skill path the intake helper writes the card, with the agent and the model passed in; this is designed now and built when the helpers next change. The stage runner later writes stage rows for all five stages.
15. **How the card reaches the evals.** The report stage copies the card's agent, model and platform into `verdict.json` and falls back to `author-meta.json`. The eval binding and the old runs stay as they are. This too is built when the helpers next change.
16. **Nothing is exported.** No hosted trace platform is used, and a library's own tracing stays switched off.

## Consequences

**Good.**

- A run that never reaches a verdict still says who ran it, under what settings, and how it ended.
- The viewer and the console can be built against rows that every adapter writes the same way.
- A later export to a platform is one adapter over rows that already stand alone.

**Costs and limits.**

- **A dated exception, 2026-12-19.** Until the Claude SDK code moves behind the port (track A), a run on the Claude path gets the card and the stage rows and no model rows. The SDK's transcript stays the place to read its turns. The exception ends with track A's first task.
- The model's words now sit in the run folder in a second place. The folder is outside Git, and the redaction of rule 12 applies. A run on a gate-1 subject would need this looked at again.
- The card records what was asked for, not what was served. A model the API substituted would not show (risk R17 of [the risk report](../../../risk/mobile-test-automation/ldatm-author-port-risk-report.md)).
- A crash can lose an end row. The tally counts "started, no end row" as its own group.
- Rule 3 has no check. It is a sentence the runner's and the console's specs must repeat.
- Every change to a row's fields touches the golden file of FF-27.6. That is the file's purpose: the viewer and the evals read those rows.

**What the losing options would have given.** C would give tamper evidence, which matters at gate 1 and comes back with production hardening. D would give ready-made views. E would give an order number on the helpers' rows, which is still open as T7-c.

## Compliance

Each check runs in the no-key tier: no device, no model call and no network. Each names this ADR in its title, and is seen failing on a bad example before it is trusted.

| Id | What it holds | Kind | Level |
|---|---|---|---|
| FF-27.1 | Only the events-file adapter opens `run-events.jsonl` for writing (rule 7) | Reads source | Blocks |
| FF-27.2 | In a scripted run's file every row has the seven common fields, `seq` rises by one, the type is on the closed list, each type has exactly its fields, and the card is the first row (rules 5, 6, 9) | Fixture | Blocks |
| FF-27.3 | Every started stage segment has an end row, in each scripted story: a finish, a pause, a fault, a cap and a cancel (rule 10) | Fixture | Blocks |
| FF-27.4 | With the events file made unwritable, the run ends with the same outcome, the same exit code and the same other files, and the dropped rows are counted (rule 8) | Chaos, in a fixture | Blocks |
| FF-27.5 | A planted secret-like string typed in an `act` call never appears in the file; no `tool_result` row has a text field; a refused call's row has field names only (rule 12) | Fixture | Blocks |
| FF-27.6 | One scripted story gives the same rows as one golden file, apart from the times (rules 5, 6) | Fixture | Blocks |
| FF-27.7 | The writer continues `seq` in a new process, also after a torn last line; a reader skips and counts a torn line and an unknown type (rules 8, 13) | Fixture | Blocks |
| FF-27.M1 | The tally reports, for each agent, model and platform: runs with a card, runs with a start row and no end row, and dropped rows | Monitor | Reports |

**Manual, with who and when.**

- Rule 3, that nothing moves, renames or deletes a run folder: the owner, when reviewing the runner's and the console's specs.
- Rule 15, the copy into `verdict.json`: a task for the next helper change, and its check arrives with it.

**Not written yet.** A check that a library's tracing is switched off (rule 16) has nothing to read until a library with tracing is installed. It arrives with the stage runner's ADR.

## Notes

- **Author:** agent-drafted, 2026-12-19. **Approver:** the owner, 2026-12-19: "Accept all".
- **Source:** §10.5, §10.8, §10.17 and §10.21 of [the brainstorm](../../../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md), and the owner's picks in its §11.3.
- **Approval thresholds.** `arch-decide` asks whether some ADRs should go to a higher authority. §10.20 of the brainstorm marks that file "not now": one owner approves everything here.
- **Measured on this Mac (brainstorm §10.17):** writing one row takes about 0.1 milliseconds, against a median of 5.2 seconds for one look at the device.
