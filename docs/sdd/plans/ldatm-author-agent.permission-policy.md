---
type: plan
title: 'Permission policy: ldatm-author-agent (AA43)'
description: >-
  The AA43 permission policy table for the Author app in tooling/ldatm-app: one
  row per capability, each tool's prompt-injection exposure and its decision,
  the approval status, and what has and hasn't been verified.
tags: [sdd, plan, mobile-test-automation, ldatm, agent-sdk, author, permissions]
---

# Permission policy: `ldatm-author-agent` (AA43)

**Approval:** approved by the owner on 2026-12-08, quoted below. The approval chose option 1 for `act`: a `text_env` secret is typed only into a secure text field. This line is the record. The `PERMISSION_APPROVAL` constant that `65cdb30` put in `src/options.ts` asserted an approval nobody quoted, so it was removed. `options.test` accepts only "NOT approved" or this form.

**Status:** provisional. The eight Wave 4b fixture runs (AA91–AA98, 2026-12-08, `claude-sonnet-5`) called `query()` live. Every tool call in their session transcripts names one of the six tools, and none drew a guard deny. So nothing live has shown the CLI turning a guard throw into a block, or a deny reaching the model. AA04's confirmation of the key and the account it bills is not recorded in this repository. The offline probe and the no-key tests pass. The approved `text_env` guard on `act` is built (AC-AA8.4, task AA45).

**What the code enforces.** The model can call only the six `mcp__ldatm__*` tools; every other tool is removed or denied in every mode. A listed secret is typed only into a field the latest observe of the step lists as a secure text field (AC-AA8.4). Inside `act`, an instruction in observed page text can still steer any other tap, type or scroll on the subject app, destructive ones included (the `act` row).

Scope: `tooling/ldatm-app`, `@anthropic-ai/claude-agent-sdk` 0.3.337 (bundled Claude Code 2.1.337), options built by `authorOptions` in `src/options.ts`. Mirror pages are under `docs/reference/claude-agent-sdk/`. Written 2026-12-08 after the code review of `65cdb30`.

## Policy table

| Capability | Decision | Mechanism | Guarantee | Gap / note | Mirror |
|---|---|---|---|---|---|
| `mcp__ldatm__observe`: spawn `author_observe_act.py observe` for one `step_index`, append one `author-steps.jsonl` line, return that record | allow | `allowedTools` entry under `dontAsk`; the guard passes the name; the handler accepts only `step_index` | runs without asking; any other field is refused before a spawn | its result carries page-source text, the untrusted channel | permissions.md#dont-ask-mode-dontask |
| `mcp__ldatm__act`: one tap, type or scroll on a candidate at a rung | allow | as above; the handler checks fields, rung, gesture, that `text` and `text_env` are not both set, that `text_env` is in `credentials.keys_present`, and that a `text_env` candidate is a `XCUIElementTypeSecureTextField` in the latest observe of its step (AC-AA8.4); the helper refuses literal text that is, or contains, a credentials value | one gesture per call; a secret value never passes through the model or argv, and is typed only into a secure text field | nothing narrows a destructive tap; `destructiveHint: true` is advisory only. The secure-field check trusts the observe row's `type`, which comes from the subject app's page source | custom-tools.md#create-a-custom-tool |
| `mcp__ldatm__write_plan`: write the plan file in the run folder | allow | as above; `writePlan` checks the strict step shape, no selector, and no credential-screen step while a login profile is set; spawns nothing | writes only the run folder's plan | the plan's content is the model's | permissions.md#dont-ask-mode-dontask |
| `mcp__ldatm__stamp`: spawn `author_stamp.py stamp`, with the intake's login profile | allow | as above; takes no fields | writes the replay script from the written plan, and first a draft `author-meta.json` (`script_path` from the intake's test file name, `status` `draft`) when the run folder has none (AC-AA4.6, `CQ-AA17`, 2026-12-08) | inherits whatever the plan says | permissions.md#dont-ask-mode-dontask |
| `mcp__ldatm__lint`: spawn `author_stamp.py lint` | allow | as above; takes no fields | reads the stamped plan; `readOnlyHint: true` | none | permissions.md#dont-ask-mode-dontask |
| `mcp__ldatm__finalize`: spawn `author_observe_act.py finalize --agent ldatm-app --model <id>` | allow | as above; takes no fields; the flags are fixed | writes the clocks and `author-meta.json`; a stamp that doesn't match the script and the IR doesn't become authored | the model can call it early | permissions.md#dont-ask-mode-dontask |
| Every built-in tool (Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch, Agent, Skill, ToolSearch, TodoWrite and the rest) | deny | `tools: []`; `disallowedTools` names 12 of them by bare name as a second layer | removed from Claude's context | `tools: []` is the removal; `REMOVED_BUILTINS` is not a complete list | custom-tools.md#configure-allowed-tools, permissions.md#allow-and-deny-rules |
| Any other tool name: another server's tool, an extra or renamed `mcp__ldatm__*` | deny | `PreToolUse` closed-set guard with no matcher and `onFailure: "block"`; `dontAsk` denies anything not pre-approved | denied in every mode; a guard that throws or times out blocks the call | the guard checks names only, not arguments | hooks.md#block-the-action-when-a-callback-fails, hooks.md#hook-timeout, permissions.md#how-permissions-are-evaluated |
| Human approval | none | `dontAsk`, no `canUseTool` | every call that would prompt is denied | the plan adds no human gate | permissions.md#dont-ask-mode-dontask |
| Subagents | deny | `Agent` removed; no `agents` option | none can start | none | permissions.md#allow-and-deny-rules |
| Shell sandbox | none | not set | no shell exists, since Bash is removed | the helpers the handlers spawn (Python, Appium) run on the host, unsandboxed, with the host's environment; isolating them is `cas-ship`'s | typescript.md#sandboxsettings |
| Tool search | off | `tools: []` removes `ToolSearch`, so the six schemas load upfront | the six are visible from the first turn | if `tools: []` is relaxed, tool search defers the six and the guard denies `ToolSearch`; the server sets no `alwaysLoad` | tool-search.md#configure-tool-search |
| Secrets (AC-AA8) | allow, by key name only | `text_env` must be in `credentials.keys_present` and name a secure text field from the latest observe of the step (AC-AA8.4); the helper reads the value from `credentials.env_path` in its own process | the model never sees a secret value; no secret goes on argv; a secure text field masks it on screen and in page source | the subject app still receives the value when the form is submitted, which is the point of typing it | secure-deployment.md#the-proxy-pattern |
| Rules from settings files | none loaded | `settingSources: []`, `strictMcpConfig: true`, `plugins: []`, `skills: []` | no project, user or local allow rules, hooks, MCP servers or plugins | endpoint-managed settings and `~/.claude.json` still load; a managed `allowManagedPermissionRulesOnly` drops the six allow rules, so every call is denied (fails closed) | claude-code-features.md#control-filesystem-settings-with-settingsources, claude-code-features.md#what-settingsources-does-not-control |
| Host environment | inherited | `env` spreads `process.env` and sets `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` | the model can't read it, since no tool reads the environment | the CLI and the helpers see every host variable; an inherited `CLAUDE_AGENT_SDK_MCP_NO_PREFIX` renames the six, so every call is denied (fails closed) | claude-code-features.md#what-settingsources-does-not-control |

## Prompt-injection exposure

This per-capability analysis is this workspace's method, from the `cas-guard` skill; the mirror's threat model is secure-deployment.md#threat-model. A system-prompt sentence is not recorded as a mitigation anywhere below.

The untrusted channel is the subject app's screen: observe returns page-source text, including anything another user of the subject app put there (a post, a comment, a name). The three parts of an exfiltration path are all present:
- the agent reads that text;
- it can use something valuable: the listed secrets, by key name, and the subject app's test accounts;
- it has a way out: typing into a field of the subject app, which may send the value to the app's server, or show it on screen, where the next observe hands it to the model and the transcript.

The code narrows the second part (the model never sees a value). With AC-AA8.4 it also narrows the third part for secrets: a secure text field masks what is typed, so neither the screen nor the next observe shows it back. It removes none of the three, and destructive taps stay open.

| Tool | Exposure: what an instruction in observed text could make the agent do | Decision (approved 2026-12-08) |
|---|---|---|
| `mcp__ldatm__observe` | It is the channel. It can't write or send by itself. | allow. The narrowing belongs on `act`. |
| `mcp__ldatm__act` | Type a listed secret (`text_env`) into a field that sends it to the subject app's server or shows it on screen; or tap something that posts, deletes or changes account data in the subject app. | allow, narrowed by the handler and helper checks above, plus a guard on `act` that accepts `text_env` only on a candidate the observe record marks as a secure text field (option 1, approved; AC-AA8.4, built in task AA45). Destructive taps stay allowed. |
| `mcp__ldatm__write_plan` | Shape the plan's steps (wrong targets, extra steps) so the replay script does something other than the test prose. Integrity, not exfiltration: the plan holds no secret value and no selector. | allow, narrowed by the plan schema. Replay and the report grade the outcome. |
| `mcp__ldatm__stamp` | Nothing of its own: it takes no fields and stamps whatever plan was written, so it carries `write_plan`'s exposure. | allow. |
| `mcp__ldatm__lint` | Nothing: read-only, no fields. | allow. |
| `mcp__ldatm__finalize` | End the run early. Integrity, not exfiltration. | allow. A stamp that doesn't match the script and the IR doesn't become authored, and the report grades the rest. |

## The intake agent (ADR 0026)

Added 2026-12-15. A second, smaller agent runs before the author in the same app ([ADR 0026](../../architecture/adrs/application/mobile-test-automation/0026-run-the-intake-agent-before-the-author-and-hand-it-the-earlier-runs-list.md)). Its options are built by `intakeOptions` in `src/intake-agent.ts`.

| Capability | Decision | Mechanism | Guarantee | Gap / note |
|---|---|---|---|---|
| `mcp__ldatm_intake__read_run_file`: read one file of an earlier run | allow | `allowedTools` under `dontAsk`; the input is an enum of the names code picked | reads only a run's script, `author-plan.json` and a digest of its asks; no screen, log, transcript or `.env` file is ever picked; `readOnlyHint: true` | the files were written by agents that read screen text, so they can carry text from the subject app |
| `mcp__ldatm_intake__submit_list`: hand back the list | allow | as above; Zod input schema | code keeps a locator only when it is in the named run's files, and sets each run's verdict and each earlier answer itself | none |
| Every built-in tool, any other tool name, subagents | deny | `tools: []`, the 12 bare-name `disallowedTools`, a closed-set `PreToolUse` guard with `onFailure: "block"` | as for the author | as for the author |

**Prompt-injection exposure.** The untrusted channel is the earlier runs' files. An instruction planted there could make the agent suggest wrong items for a step. It has no way out of the app: it can't write, send or run anything. Its list reaches the author's first message inside `earlier_runs` tags marked as data, and the author confirms each item on the live screen, so the worst case is a misleading suggestion, which the end review shows. This is integrity, not exfiltration: the files hold no secret value.

**Approval.** The owner approved the design on 2026-12-15 ("Yes, build it"), after being shown that the agent "can only read the files code picked" and "can't write files, run commands or use the web". The full `cas-guard` review of this agent has not been done.

## Verification

- Offline probe: `node tooling/ldatm-app/dist/src/adapters/claude-sdk/guard-probe.js`, after `npm --prefix tooling/ldatm-app run build`. It calls the PreToolUse hook the options register, not an exported copy, with all six allowed names, a denied `Bash`, an altered `mcp__ldatm__observe_extra`, and an allowed name with no input, which must throw.
- No-key tests: `options.test` checks the same decisions through the registered hook, that the hook is the closed-set guard, and that this table has both rows for each of the six tools. `tools.test` checks AC-AA8.4: a key name on a plain field, a missing candidate, a step with no observe, a missing jsonl, a later plain row after a secure one, or a line that isn't JSON spawns nothing; a secure field spawns once with `--text-env`; `text` on a plain field still spawns.
- Live run: the Wave 4b fixture runs never asked for a seventh tool, so they don't show the deny path. Still to run, once AA04 is recorded: one `query()` with `authorOptions` should show a `Bash` request denied with the guard's reason; `observe` run once; no call to a seventh name served.

## Approval

Approved by the owner on 2026-12-08, in the code-review session for `65cdb30`. The owner had been shown this table and three choices for `act`:
1. a guard that accepts `text_env` only on a secure text field;
2. an observe that redacts credentials values from page source;
3. accepting the gap for the MVP.

The owner answered:

> approve with option 1

**Building option 1.** The owner-approved replan of 2026-12-08 made option 1 spec criterion AC-AA8.4 (`CQ-AA14`) and board task AA45. Each observe row already carries the element's `type` (`ladder_index.candidate_table`). So `act` looks up the candidate in the latest observe row for the step, the row the helper itself uses, and requires `XCUIElementTypeSecureTextField`. That is app code only. Android needs nothing, because the gate refuses every platform but iOS before a tool runs (AC-AA1.2, AC-AA1.4). An earlier version of this section said Android needed a `ladder_index.py` change; that was wrong. Task AA45 built it on 2026-12-08: `secureFieldRefusal` in `tooling/ldatm-app/src/tools.ts`, called after the key-name check, and tested in `tools.test`. A line in `author-steps.jsonl` that isn't JSON refuses, so an earlier secure row can't stand in for an unreadable later one.
