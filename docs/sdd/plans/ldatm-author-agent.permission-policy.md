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

**Approval:** NOT approved. The owner has not approved this table. No session record quotes an approval, and the `PERMISSION_APPROVAL` constant that `65cdb30` put in `src/options.ts` asserted one nobody quoted, so it was removed. To approve, replace this line with "approved by the owner on <date>, quoted below." and quote the approval under [Approval](#approval). `options.test` accepts only those two forms.

**Status:** provisional. The offline probe and the no-key tests pass. No live `query()` has run, because AA04's API key is not approved yet. So nothing has shown the CLI turning a guard throw into a block, or a deny reaching the model.

**What the code enforces.** The model can call only the six `mcp__ldatm__*` tools; every other tool is removed or denied in every mode. Inside `act`, though, an instruction in observed page text can steer any tap, type or scroll on the subject app, including typing a listed secret into a field the agent picks (the `act` and secrets rows).

Scope: `tooling/ldatm-app`, `@anthropic-ai/claude-agent-sdk` 0.3.337 (bundled Claude Code 2.1.337), options built by `authorOptions` in `src/options.ts`. Mirror pages are under `docs/reference/claude-agent-sdk/`. Written 2026-12-08 after the code review of `65cdb30`.

## Policy table

| Capability | Decision | Mechanism | Guarantee | Gap / note | Mirror |
|---|---|---|---|---|---|
| `mcp__ldatm__observe`: spawn `author_observe_act.py observe` for one `step_index`, append one `author-steps.jsonl` line, return that record | allow | `allowedTools` entry under `dontAsk`; the guard passes the name; the handler accepts only `step_index` | runs without asking; any other field is refused before a spawn | its result carries page-source text, the untrusted channel | permissions.md#dont-ask-mode-dontask |
| `mcp__ldatm__act`: one tap, type or scroll on a candidate at a rung | allow | as above; the handler checks fields, rung, gesture, that `text` and `text_env` are not both set, and that `text_env` is in `credentials.keys_present`; the helper refuses literal text that is, or contains, a credentials value | one gesture per call; a secret value never passes through the model or argv | nothing narrows which candidate gets a secret or a destructive tap; `destructiveHint: true` is advisory only | custom-tools.md#create-a-custom-tool |
| `mcp__ldatm__write_plan`: write the plan file in the run folder | allow | as above; `writePlan` checks the strict step shape, no selector, and no credential-screen step while a login profile is set; spawns nothing | writes only the run folder's plan | the plan's content is the model's | permissions.md#dont-ask-mode-dontask |
| `mcp__ldatm__stamp`: spawn `author_stamp.py stamp`, with the intake's login profile | allow | as above; takes no fields | writes the replay script from the written plan | inherits whatever the plan says | permissions.md#dont-ask-mode-dontask |
| `mcp__ldatm__lint`: spawn `author_stamp.py lint` | allow | as above; takes no fields | reads the stamped plan; `readOnlyHint: true` | none | permissions.md#dont-ask-mode-dontask |
| `mcp__ldatm__finalize`: spawn `author_observe_act.py finalize --agent ldatm-app --model <id>` | allow | as above; takes no fields; the flags are fixed | writes the clocks and `author-meta.json`; a stamp that doesn't match the script and the IR doesn't become authored | the model can call it early | permissions.md#dont-ask-mode-dontask |
| Every built-in tool (Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch, Agent, Skill, ToolSearch, TodoWrite and the rest) | deny | `tools: []`; `disallowedTools` names 12 of them by bare name as a second layer | removed from Claude's context | `tools: []` is the removal; `REMOVED_BUILTINS` is not a complete list | custom-tools.md#configure-allowed-tools, permissions.md#allow-and-deny-rules |
| Any other tool name: another server's tool, an extra or renamed `mcp__ldatm__*` | deny | `PreToolUse` closed-set guard with no matcher and `onFailure: "block"`; `dontAsk` denies anything not pre-approved | denied in every mode; a guard that throws or times out blocks the call | the guard checks names only, not arguments | hooks.md#block-the-action-when-a-callback-fails, hooks.md#hook-timeout, permissions.md#how-permissions-are-evaluated |
| Human approval | none | `dontAsk`, no `canUseTool` | every call that would prompt is denied | the plan adds no human gate | permissions.md#dont-ask-mode-dontask |
| Subagents | deny | `Agent` removed; no `agents` option | none can start | none | permissions.md#allow-and-deny-rules |
| Shell sandbox | none | not set | no shell exists, since Bash is removed | the helpers the handlers spawn (Python, Appium) run on the host, unsandboxed, with the host's environment; isolating them is `cas-ship`'s | typescript.md#sandboxsettings |
| Tool search | off | `tools: []` removes `ToolSearch`, so the six schemas load upfront | the six are visible from the first turn | if `tools: []` is relaxed, tool search defers the six and the guard denies `ToolSearch`; the server sets no `alwaysLoad` | tool-search.md#configure-tool-search |
| Secrets (AC-AA8) | allow, by key name only | `text_env` must be in `credentials.keys_present`; the helper reads the value from `credentials.env_path` in its own process | the model never sees a secret value; no secret goes on argv | the value lands in whatever field `act` names; if that field echoes it, the next observe returns it to the model and the transcript | secure-deployment.md#the-proxy-pattern |
| Rules from settings files | none loaded | `settingSources: []`, `strictMcpConfig: true`, `plugins: []`, `skills: []` | no project, user or local allow rules, hooks, MCP servers or plugins | endpoint-managed settings and `~/.claude.json` still load; a managed `allowManagedPermissionRulesOnly` drops the six allow rules, so every call is denied (fails closed) | claude-code-features.md#control-filesystem-settings-with-settingsources, claude-code-features.md#what-settingsources-does-not-control |
| Host environment | inherited | `env` spreads `process.env` and sets `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` | the model can't read it, since no tool reads the environment | the CLI and the helpers see every host variable; an inherited `CLAUDE_AGENT_SDK_MCP_NO_PREFIX` renames the six, so every call is denied (fails closed) | claude-code-features.md#what-settingsources-does-not-control |

## Prompt-injection exposure

This per-capability analysis is this workspace's method, from the `cas-guard` skill; the mirror's threat model is secure-deployment.md#threat-model. A system-prompt sentence is not recorded as a mitigation anywhere below.

The untrusted channel is the subject app's screen: observe returns page-source text, including anything another user of the subject app put there (a post, a comment, a name). The three parts of an exfiltration path are all present:
- the agent reads that text;
- it can use something valuable: the listed secrets, by key name, and the subject app's test accounts;
- it has a way out: typing into a field of the subject app, which may send the value to the app's server, or show it on screen, where the next observe hands it to the model and the transcript.

The policy today narrows the second part (the model never sees a value) and removes none of the three.

| Tool | Exposure: what an instruction in observed text could make the agent do | Decision (proposed; the owner decides) |
|---|---|---|
| `mcp__ldatm__observe` | It is the channel. It can't write or send by itself. | allow. The narrowing belongs on `act`. |
| `mcp__ldatm__act` | Type a listed secret (`text_env`) into a field that sends it to the subject app's server or shows it on screen; or tap something that posts, deletes or changes account data in the subject app. | allow, narrowed by the handler and helper checks above. Open: nothing ties `text_env` to a credential field. Proposed: a guard on `act` that accepts `text_env` only on a candidate the observe record marks as a secure text field, or an observe that redacts credentials values from page source before returning it. |
| `mcp__ldatm__write_plan` | Shape the plan's steps (wrong targets, extra steps) so the replay script does something other than the test prose. Integrity, not exfiltration: the plan holds no secret value and no selector. | allow, narrowed by the plan schema. Replay and the report grade the outcome. |
| `mcp__ldatm__stamp` | Nothing of its own: it takes no fields and stamps whatever plan was written, so it carries `write_plan`'s exposure. | allow. |
| `mcp__ldatm__lint` | Nothing: read-only, no fields. | allow. |
| `mcp__ldatm__finalize` | End the run early. Integrity, not exfiltration. | allow. A stamp that doesn't match the script and the IR doesn't become authored, and the report grades the rest. |

## Verification

- Offline probe: `node tooling/ldatm-app/dist/src/guard-probe.js`, after `npm --prefix tooling/ldatm-app run build`. It calls the PreToolUse hook the options register, not an exported copy, with all six allowed names, a denied `Bash`, an altered `mcp__ldatm__observe_extra`, and an allowed name with no input, which must throw.
- No-key tests: `options.test` checks the same decisions through the registered hook, that the hook is the closed-set guard, and that this table has both rows for each of the six tools.
- Live run: not run. When AA04's key is approved, one `query()` with `authorOptions` should show: a `Bash` request denied with the guard's reason; `observe` run once; no call to a seventh name served.

## Approval

Not given. The owner approves by quoting the approval here with its date and changing the **Approval** line at the top.
