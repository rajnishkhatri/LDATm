---
type: plan
title: 'Permission policy: the stage runner'
description: >-
  Approved by the owner on 2026-12-20. The owner approved the first draft;
  rows 4, 5, 6 and 10 were then revised and rows 15 and 16 added for the
  owner's answers E3, E7 and E10, and the owner confirmed the revised table
  the same day. Nothing it describes is built. The
  permission policy table for the stage runner, which
  can start the Author stage's agent run with no person at the keyboard. One
  row per capability, with the mechanism, what it guarantees and its gap,
  then what an instruction hidden in untrusted text could make the runner do.
  The runner adds no tool and no permission to any Author loop and makes no
  approval itself. No code for it exists. The Author loops' own policies are
  not changed.
tags: [sdd, plan, mobile-test-automation, ldatm, stage-runner, permissions]
---

# Permission policy: the stage runner

**Approval: approved by the owner on 2026-12-20,** by two answers. To the first draft the owner answered "Approve the policy" ([the approval sheet](ldatm-stage-runner.approval-sheet.md), S5). Three other answers of the same sitting changed the table: E7 lets a helper wait on a person inside a stage, E3 takes resolve out of the runner, and E10 adds a second engine. So the revised table went back to the owner once, with its two gaps named (a made-up trace file lifts the walkthrough block; no other run can start in that runs folder while the retry page waits). Asked "Do you confirm the stage runner's revisions and its seven new defaults?", the owner answered "Confirm all". The table is as it was when the owner confirmed it (commit `c6a25bf`). No code for it exists, so nothing here has been run.

**What changed after the sitting:** rows 4, 5, 6 and 10 are revised, rows 15 and 16 are new, and the injection table has one new line (the walkthrough block). Rows 1 to 3, 7 to 9 and 11 to 14 are as the owner approved them.

**Scope.** The runner of [ADR 0031, Accepted 2026-12-20](../../architecture/adrs/application/mobile-test-automation/0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md): the code under `src/runner/`, its four adapters (the helper runner, the checkpoint files, the LangGraph engine, the plain loop), and the `run` argument of the composition root. It runs intake, author, replay and report. It does not run resolve.

**The Author loops are not in this table.** What a model may do inside the Author stage is set by [the approved table of 2026-12-08](ldatm-author-agent.permission-policy.md) with the rows later specs added, [the scripted loop's approved table](ldatm-author-port.permission-policy.md), and [the lean loop's draft table](ldatm-author-lean-loop.permission-policy.md). The runner changes none of them. It calls no option of the Claude Agent SDK, so this table cites no SDK page.

**What is new.** Until now a person or a skill agent typed the command that started the Author stage. With the runner, the Author stage starts by itself once the intake stage is done. This table is about that step and about what the runner itself may touch.

## What the code will enforce, at the strength of its weakest row

**The runner starts an agent run only in a run folder that holds an intake a person approved through the Glance form, and it gives that run nothing the Author command doesn't give it today.** It makes no approval and writes no answer. It runs six helper commands and no other. Its weakest row is row 2: for a run the skill path made, whether the approved intake was edited afterwards is a warning at the Author stage's entry, not a block, as it is today. One helper can wait on a person inside a stage with the runner's lock held, for at most ten minutes (row 15).

## The policy table

| # | Capability | Decision | Mechanism | Guarantee | Gap / note |
|---|---|---|---|---|---|
| 1 | Starting the Author stage with no person present | allow, after a person's approval | The routing function answers `blocked` while `intake.json` has no `intake-approved.sha256` beside it (AC-SR1.8). The intake stage's exit rules `person_approved` and `approved_hash` block (DR-SR3). The form's server, not the runner, writes both files | No Author stage starts in a folder with no approval record. For a run the runner started, the approval's hash is checked before the Author stage | The approval is a click on a local page. Anyone at the machine can click it |
| 2 | Starting the Author stage on an adopted run | allow, with today's check | The Author stage's own entry rules, unchanged: the intake must be valid (block), and its approval hash is checked at level `warn` | The same as when a person types the Author command today | An intake edited after approval starts the Author stage with a warning. Raising that rule to a block is ADR 0029's to change, and is not proposed here |
| 3 | The tools and permissions of the Author's loop | no change | The runner calls the stage function the composition root builds from the command's flags. It holds no SDK option, no tool list and no permission mode of its own | The card's tool list is the loop's own (task `SR65`) | — |
| 4 | Approving, answering, reviewing | a person decides | The runner writes four kinds of file: events rows, its checkpoint, its lock, a stop request. It writes no `intake.json`, no answer and no review decision. A resume carries a pause's id only (AC-SR3.6) | The runner can't close a pause or click a helper's page. Only a person at the helpers' forms can | — |
| 5 | Nobody answers | the run stays paused | The process ends at a pause. `--wait` ends at its cap. The one wait that is not a pause is row 15's, and its cap ends it | A paused run spends nothing and holds no device session of the runner's | The form's own server process stays up until it is answered, as today |
| 6 | Running helper commands | allow, six commands | A closed list in code: `preflight`, `start` and `provision` of the intake helper, `review-status` of the Author's helper, the replay script, the report builder with its schema check. Argument lists, never a shell (AC-SR5.10). `provision` is given no flag about asking; the resolve helper is not on the list | No other program is started by the runner's own code | The helpers inherit the runner's environment, as they inherit the Author command's today |
| 7 | Which script replay runs | allow, the sealed one | The base name of the Author meta's `script_path`, inside the run folder (AC-SR5.12). The replay entry rule `sealed` blocks | A meta that names a file outside the run folder runs nothing | A person with access to the run folder can change the script and the seal together. That is outside this policy |
| 8 | Acting on a device | allow, through three stages | Provisioning (intake), the Author's `act`, replay. Each only after row 1. The runner has no device code | One runner at a time for a runs folder (FF-31.8) | The skill path takes no lock, so a skill agent and the runner can meet on one device |
| 9 | Spending | no change, and no second start | The Author stage's own caps. The runner has no retry (FF-31.9). The routing function never answers "author, start" for a folder that holds Author files (DR-SR1, rows 5 to 7) | One run folder gets at most one Author start from the runner. A failed Author stage goes to report | Each resume of a paused Author stage is a segment under the caps as they work today |
| 10 | The network | deny | The runner makes no network call. LangChain's tracing is switched off in code (FF-31.7) | No outbound call in the no-key tier, with tracing asked for by the shell | Three packages that can call the network are installed and never imported by the runner: the hosted-tracing client, the hosted-server client, and LangChain's core. A compromised version of any of the 21 would run in the process that holds the model key. With `--engine plain` the LangGraph adapter is not loaded at all (AC-SR12.7) |
| 11 | Keys | no change | The runner reads no key and no `.env` file. The Author stage reads what it reads today | No key is in a result, a status, the checkpoint or a row the runner writes (AC-SR8.6, AC-SR4.6) | The key is in the process environment, as today |
| 12 | Writing and deleting files | allow, its own four kinds | Row 4's list. It deletes only files under `runner-checkpoint/` (AC-SR4.5) | No run folder is moved, renamed or deleted | — |
| 13 | Stopping a process | allow, its own | The runner ends the process group of a helper it started. `stop` writes a file and signals nothing | It never signals a process by an id read from a file | — |
| 14 | Sub-agents, model calls by the graph | none | No node calls a model. Only the Author stage does, behind its own port | — | — |
| 15 | **A helper waits on a person while the runner holds the lock** (new, for the owner's answer E7) | allow, one case | Only provisioning's own retry-or-stop page, and only when the intake a person approved has the policy `on_subject_unreachable: ask`. The runner's cap on `provision` is 600 seconds, the wait included. At the cap the helper's process group is ended, the intake stage ends `failed`, and the lock is released (AC-SR3.8). A stop request ends it sooner | The wait is at most ten minutes. The runner clicks nothing: "Retry boot once" and "Stop" are a person's, behind the page's own token | No other run can start in that runs folder during the wait. The wait is not a pause: there is no `paused` row, and `status` shows a live runner. A "retry" makes the helper try the device boot once more, with nobody having looked at the run since the approval. The page is on the local machine, like the Glance form |
| 16 | **Choosing the engine** (new, for the owner's answer E10) | allow, by the caller | `--engine`, a closed list of two; absent means `langgraph` (AC-SR12.1, 12.3) | Neither engine has a tool, a model call or a permission of its own, and both pass one suite (FF-31.13) | — |

## Prompt-injection exposure

This is the workspace's method, one line per untrusted channel. It is not an SDK rule.

**The untrusted channels:** every file in a run folder, since helpers write them from the app's screens and a person's free text; the events file; an adopted run's whole folder; the helpers' printed output.

| Capability | What hidden text could make the runner do | What bounds it |
|---|---|---|
| Routing | Send the run to a later stage by a forged status field | The next stage's entry check. A forged `authored` with no seal is refused at replay's entry |
| Starting the Author stage | Nothing by text alone: the approval file must be there | Row 1. A forged approval file needs write access to the run folder |
| The walkthrough block | Be lifted by a made-up `navigation-trace.json`, so the Author stage starts on a trace no person made | Nothing in this unit: resolve's rules are not applied (the owner's answer E3). It needs write access to the run folder, and the Author stage's end review by a person still stands |
| Replay | Name another script | Row 7 |
| Helper commands | Add an argument | Arguments are built from the run folder's path and three closed values (the platform, the profile, the run count). No file's text becomes an argument, apart from the script's base name |
| The checkpoint | Nothing. It holds four pointer fields, and a wrong pointer is thrown away when the files disagree | DR-SR5, AC-SR4.3 |
| A result or a status line | Carry a form's address the helper wrote | The address is read from the helper's own state file and is shown, not followed |
| A person at a form | Be shown misleading words by a model's ask | The Author policies' own row. The runner shows nothing itself |

**The fix in each case is a check or a removed capability, never wording in a prompt.** The runner has no prompt.

## What has and hasn't been verified

**Nothing in the table has been run,** because none of its code exists. The spec's fitness functions FF-31.1 to FF-31.13 and the tasks `SR31` (row 15's cap, on a stand-in) and `SR65` are the checks the build will write. `SR65` is the offline probe: three cases, each with a bad example.

**What was run, on today's code, to tell what is already there from what this unit will add:**

```
Policy table: approved by the owner, 2026-12-20 ("Approve the policy" to the first draft; "Confirm all" to the revised rows 4, 5, 6, 10, 15 and 16)
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0 (today's code; no runner code exists)
Anti-patterns: cas_ap_check.mjs --mirror docs/reference/claude-agent-sdk tooling/ldatm-app → exit 0; 0 findings, 3 info, 86 files; in my code: none written; pre-existing: 3 info lines (loop.ts:250, stream.ts:67, claude-run.ts:134)
Guard checker: cas_guard_check.mjs --mirror docs/reference/claude-agent-sdk tooling/ldatm-app → exit 0; 86 files, 0 errors, 0 warnings; in my code: none written; suppressed: none
Version gates hit: none. The runner uses no SDK feature. Installed SDK: 0.3.337
Probe: not written (task SR65); live run: not run: this unit makes no live run
Status: NOT complete: the table is approved, and nothing it describes is built, so no probe and no run exist
```

**What stays unverified after the build, by design:** the runner starting a real Author loop on a device, and row 15's real page. The build uses the scripted loop and stand-in helpers.
