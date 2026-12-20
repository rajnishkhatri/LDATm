---
type: plan
title: 'Permission policy: the scripted loop behind the Author port'
description: >-
  The permission policy table for the one new loop the foundation adds to the
  Author app: the scripted loop, which plays a written script, calls no model
  and, from the command line, runs only on a recorded screen with no device.
  One row per capability, with the mechanism, what it guarantees and its gap.
  Approved by the owner on 2026-12-19. The Claude path's policy of 2026-12-08 is unchanged.
tags: [sdd, plan, mobile-test-automation, ldatm, agent-sdk, author, permissions]
---

# Permission policy: the scripted loop behind the Author port

**Approval: approved by the owner on 2026-12-19,** in their words: "I approve the permission policy". Agent-drafted the same day with [the foundation's spec](../specs/ldatm-author-port.spec.md). No code for it exists yet (wave 7 builds it), so nothing here has been run.

**Scope.** The scripted loop of AC-AP7.8, the dispatcher of AC-AP7.1 and the driver of AC-AP7.11. It covers no model, because this loop calls none.

**The Claude path is not in this table.** Its policy is [the approved table of 2026-12-08](ldatm-author-agent.permission-policy.md) and the rows later specs added. The foundation changes none of them: `tools: []`, the `dontAsk` mode and the closed-set guard stay exactly as they are. The dispatcher's allowed set is a second check for loops behind the port. It never replaces the SDK's own rules on the Claude path (ADR 0028, rule 11).

**What the code will enforce, at the strength of its weakest row.** From the command line the scripted loop can reach no device and no model: it starts only on a fixture run, where `act` spawns nothing, and it imports no vendor package. Inside the no-key tests it runs against fake helper processes. A script can make it call any of the eight tools with any input the handlers accept, so what limits it is the handlers' own checks and the fixture rule, not the script's good behaviour.

## Policy table

| Capability | Decision | Mechanism | Guarantee | Gap / note |
|---|---|---|---|---|
| The eight tools: `observe`, `act`, `write_plan`, `stamp`, `lint`, `ask`, `read_answer`, `finalize` | allow, inside the segment's allowed set | `ToolDispatcher.allowed`, set by the driver for each kind of segment; each call goes through today's `callTool` and its handler checks | A name outside the set is refused before any handler runs (AC-AP7.1) | The set is checked by name. What a handler accepts is the handler's own check, unchanged |
| Any other tool name | deny | The dispatcher refuses it; `callTool` also refuses an unknown name (`tools.ts:172`) | Refused, with a `tool_refused` row | None |
| A read segment | allow two tools only: `ask` and `read_answer` | The driver gives a read start the same two names the Claude path's read segment passes (`options.ts:66`) | A read start can't reach `observe`, `act`, `write_plan`, `stamp`, `lint` or `finalize` (AC-AP7.10) | On the Claude path an ask gate also decides each `ask`. The scripted driver applies the set by name only |
| The device, through `act` | deny, from the command line | `--loop scripted` is refused without `--fixture-source` (AC-AP7.2). On a fixture run `act` returns an error and spawns nothing (AC-AA11.3) | No Appium session is opened by a scripted run started from the command line | In a no-key test the helper process is a fake the test supplies. A test that passed a real one could reach a device, so no test may |
| A resume | deny, from the command line | `--loop scripted` with `--resume` is refused (AC-AP7.2); a resume never takes a fixture (`runner.ts:160`) | A scripted run can't resume outside the tests | The tests resume against fake helpers |
| A model call | none | The scripted adapter imports no vendor package (FF-28.1) and opens no network connection | No key is read, and nothing is sent | None |
| Built-in tools: a shell, file reads and writes, web access | not present | This loop starts no SDK session, so no built-in tool exists for it | Nothing to remove | A later adapter that does start a session needs its own table |
| Secrets | allow, by key name only | `act`'s `text_env` must be a key in `credentials.keys_present`, as today; the helper reads the value in its own process | A script holds a key's name and never a value | The events file stores the name as `[key]` and typed text as `[typed]` (AC-AP5.8) |
| A person's approval | unchanged | An ask or a review pauses through the pause helper, as on the Claude path (AC-AP7.11) | The script can't answer its own ask: an answer comes from the form | From the command line a scripted run can't resume, so no answer is ever read there |
| Files the loop writes | none | An adapter writes no file (AC-AP7.7); the driver and the helpers write the run folder's files | Checked by the conformance suite | The driver writes `author-meta.json` on a failure, as the runner does today |
| Rules from settings files | none loaded | No SDK session | Nothing can add an allow rule or a hook | None |
| The label on what it produces | fixed | The agent is `ldatm-app/scripted` and the model is `scripted`; another `--model` is refused (AC-AP7.2) | A scripted run can't be counted as a real model's run | The label is the app's own word, not signed |

## Prompt-injection exposure

This is the workspace's method, applied row by row, and not an SDK rule.

| Untrusted channel | What it could make this loop do |
|---|---|
| The recorded page source of a fixture run | Nothing. The scripted loop plays its script and doesn't read a tool's result to choose its next step |
| The script file | Everything the table allows. It is the operator's own file, read from under the subjects root. It is data the loop obeys, so it is trusted like a command-line flag |
| A person's free-text answer | Nothing from the command line, because a scripted run can't resume there |

## What has and hasn't been verified

- **Not verified:** everything. No code exists.
- **The offline probe, when the code exists:** the conformance suite (FF-28.4) and the command-line refusals (FF-28.5). They run with no key.
- **No live run is called for.** This loop reaches no model and, from the command line, no device.

```
Policy table: approved by the owner, 2026-12-19
Typecheck: not run (no code)
Anti-patterns: not run (no code)
Guard checker: not run (no code)
Version gates hit: none; this loop uses no SDK option
Probe: not run (no code); live run: not called for
Status: NOT complete: the table is approved and nothing is built yet (wave 7)
```
