---
type: overview
title: Subagents in the Agent SDK
description: 'Plain-English guide to Agent SDK subagents — programmatic agents, inheritance, background vs wait, detect/resume, tool restrictions, depth/concurrency/spend caps, and troubleshooting.'
tags: [agent-sdk, overview, subagents]
---

# Subagents in the Agent SDK

**Subagents** are separate agent instances the main agent can spawn for focused
subtasks. Use them to isolate context, run work in parallel, and apply
specialized instructions without bloating the main prompt.

Session continuity (continue / resume / fork of the **parent** conversation) is
in [sessions.md](sessions.md). This page is the subagent surface itself.

## Three ways to create them

| Approach | How |
|---|---|
| **Programmatic** (recommended for SDK apps) | `agents` on `query()` / `ClaudeAgentOptions` — Claude invokes via the **Agent** tool |
| **Filesystem** | Markdown under `.claude/agents/` (and user `~/.claude/agents/`) |
| **Built-in** | Claude can call **general-purpose** via Agent with no definition from you |

Programmatic agents **override** filesystem agents with the same name. In
Python, multi-word `AgentDefinition` fields stay **camelCase** on the wire
(`disallowedTools`, `mcpServers`, …).

## Benefits

| Benefit | Meaning |
|---|---|
| **Context isolation** | Own conversation (fresh unless fork). Intermediate tool I/O stays inside; parent gets a **final report** (may summarize further) |
| **Parallelization** | Several subagents at once — wall time ≈ slowest, not sum |
| **Specialized instructions** | Per-agent system prompt / expertise without noise in the parent |
| **Tool restrictions** | Limit tools (e.g. doc reviewer: `Read` + `Grep` only) |

## Background vs wait

By default a spawn is **background**: Agent result `status: "async_launched"`;
the report arrives on a later turn. Claude **waits** when the next action needs
the report → `status: "completed"`.

| Control | Effect |
|---|---|
| Prompt (“run X and wait”) | Claude blocks on that agent |
| `background: true` in the definition | Keep that agent in the background |

## What subagents inherit

Unless the subagent is a **fork**, context starts **fresh** — no parent history —
but is not empty: Agent tool **prompt string**, agent system prompt, tools
(inherited or listed), usually project CLAUDE.md (unless `omitClaudeMd`). Put
paths, errors, and decisions **in that prompt**. It does **not** get parent
conversation, parent tool results, or parent system prompt.

With **`SendMessage`**, a non-fork subagent’s first turn includes a roster of
other named agents in the session. Forks inherit parent conversation instead
and do **not** get that list. Extended thinking config is inherited from the
main session.

To keep subagent output **verbatim** in the user-facing reply, instruct the
**parent** prompt / `systemPrompt` to preserve it.

**Harness scan (v2.1.210+)** of the final message before the parent reads it:
control-tag imitation (e.g. `<system-reminder>`) is neutralized in place;
permission-config mentions stay as written; `Human:` / `Assistant:` turn
markers get a backslash before the colon. Control-tag / permission matches
prepend a `[harness: …]` line. API errors that end a subagent early are **not**
delivered as its result — see official “API errors in subagents.”

| | Non-fork | Fork |
|---|---|---|
| History | Starts fresh | Inherits parent conversation |
| Handoff | Agent prompt string only | Parent conversation, not a blank slate |

Deny forks with an `Agent(fork)` deny rule if you do not want Claude starting
them. From **v2.1.302**, Claude can start forks via `subagent_type: "fork"`
with nothing configured.

## Invoke

- **Automatic** — Claude matches the task to each agent’s **description**; write
  clear, specific descriptions.
- **Explicit** — name the agent in the prompt (“Use the code-reviewer agent…”).
- **Dynamic** — build `agents` at runtime (e.g. stricter security reviewer +
  stronger model).

## Detect invocation

Claude uses the **Agent** tool. Watch `tool_use` where `name` is `"Agent"`
(also match `"Task"` for older CLIs / init tool lists — before **v2.1.63**,
blocks used `"Task"`). Subagent messages carry `parent_tool_use_id`. In
TypeScript (**SDK ≥ 0.3.292**), assistant/user messages from a subagent also
carry `agent_id` (task id; stable across resume). Python: blocks on
`message.content`. TypeScript: `message.message.content`.

## Resume a subagent

A resumed subagent keeps full prior history. At `maxTurns`, output may be marked
**partial**.

1. Capture parent `session_id` from the first query’s messages.
2. Parse `agentId: <id>` from the Agent tool result text (Explore/Plan may omit
   it — prefer **general-purpose** or a **custom** agent).
3. Second `query()` with `resume` / `resume` of that session plus a prompt that
   includes the agent ID. Pass the same custom `agents` definition on both
   calls.

Transcripts live in separate files and persist independently of the main
conversation (compaction / `cleanupPeriodDays` — see Claude Code resume docs).
Store mirroring of subagent files: [session-store.md](session-store.md).

## Tool restrictions

| Setup | Effect |
|---|---|
| Omit `tools` | Every tool available to subagents |
| List `tools` | Only those names |
| `memory` enabled | Also gets Read, Write, Edit |
| Read-only example | `["Read", "Grep", "Glob"]` |

Listing a tool does **not** pre-approve it — permissions still apply
([user-input.md](user-input.md)). **`AskUserQuestion` is not available** in
Agent-tool subagents.

## Cap depth, concurrency, and spend

Needs TypeScript SDK **≥ 0.3.219** / Python **≥ 0.2.127** (Claude Code
**≥ 2.1.219**). Subagents make their own API requests (count toward
`total_cost_usd`) and can spawn further subagents.

| Cap | How |
|---|---|
| Nesting depth | Env via `env` (see official env-vars / turns-and-budget) |
| Concurrent subagents | Env; at limit → `tool_result` “Concurrent subagent limit reached” |
| Spend | `maxBudgetUsd` / `max_budget_usd` on the query → `error_max_budget_usd` |

TypeScript `env` **replaces** the subprocess environment — spread
`process.env`. Python **merges**. Example shape: nesting off, at most five
concurrent, stop around a $5 budget.

**Opus 5** delegates more readily — set these caps. With the `claude_code`
preset on Opus 5, Claude Code adds a system-prompt line not to call Agent unless
asked; custom / empty system prompts do not get that line — add the Opus 5
delegation instruction yourself. Steering alone is not enough; enforce limits.

## Scale beyond a few agents

A few delegated tasks per turn → subagents. **Dozens to hundreds** → **Workflow**
tool (orchestration script outside conversation context). TypeScript Agent SDK
**≥ 0.3.149**; include `Workflow` in `allowedTools` to auto-approve. See
official dynamic-workflows docs and
[claude-code-features.md](claude-code-features.md).

## Troubleshooting

| Issue | Fix |
|---|---|
| Claude won’t delegate | Name the agent in the prompt; sharpen `description` |
| Filesystem agents missing | Watcher only covers dirs that existed at session start — new `.claude/agents/` needs restart; invalid YAML / duplicate name; `--disable-slash-commands` skips watching; `add_dirs` / `additionalDirectories` load but don’t watch (restart); programmatic same name wins |

## Related

| Topic | Where |
|---|---|
| Parent sessions / mid-run limits | [sessions.md](sessions.md) |
| HITL / AskUserQuestion | [user-input.md](user-input.md) |
| Features / workflows / choosing | [claude-code-features.md](claude-code-features.md) |
| Partial stream attribution | [streaming-output.md](streaming-output.md) |
| Subagent transcript mirror | [session-store.md](session-store.md) |

## Source

Plain-English digest of the Agent SDK guide “Subagents in the SDK”
(`code.claude.com/docs/en/agent-sdk/subagents`). Option names use TypeScript and
Python forms where they differ.
