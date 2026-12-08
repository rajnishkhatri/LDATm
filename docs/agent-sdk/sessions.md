---
type: overview
title: How Agent SDK sessions work
description: 'Plain-English guide to Agent SDK sessions and sub-agents — continue, resume, fork, parent/sub-agent conversation flow, tool scoping, mid-run limits, and best practices.'
tags: [agent-sdk, overview, sessions]
---

# How Agent SDK sessions work

A session is the memory of one conversation. Everything the user says,
everything the agent does, and every tool call and tool result pile up in one
place on disk. When you come back later, that history is there: files already
read, analysis already done, decisions already made.

Sessions persist the **conversation**, not the filesystem. Resume keeps that
brain; it does **not** undo file edits. Fork likewise branches history only —
file edits from a forked agent are real on disk. To snapshot and revert files,
use file checkpointing.

For how turns run inside a session, see [agent-loop.md](agent-loop.md). For
sub-agents as an extension feature among others, see
[claude-code-features.md](claude-code-features.md).

## Continue, resume, and fork

These are options on `query()` (`ClaudeAgentOptions` in Python, `Options` in
TypeScript). Continue and resume both **add** to an existing thread. Fork
**branches** the conversation into a new session ID; the original stays
unchanged so you can resume either path separately.

| Approach | What it does | When |
|---|---|---|
| **Continue** | Picks up the **most recent** session in the current directory | One conversation at a time; no ID tracking |
| **Resume** | Picks up a **specific** `session_id` | Multi-user apps; any session that isn’t the latest; follow-ups; recover from `error_max_turns` / `error_max_budget_usd` (catch the raise on single-shot `query()` first); restore after process restart |
| **Fork** | New session that **copies** history; original unchanged | Try another direction; keep the option to go back |

```mermaid
flowchart TD
  start["Need prior context again"] --> multi{"Multiple sessions or not the latest"}
  multi -->|No - one conversation| cont["continue / continue true"]
  multi -->|Yes - track an ID| resumeNode["resume with session_id"]
  start --> tryAlt{"Try another direction keep original"}
  tryAlt -->|Yes| forkNode["fork from session_id"]
  tryAlt -->|No| multi
```

Within a single `query()` call, the agent already takes as many turns as it
needs. Permission prompts and `AskUserQuestion` are handled in-loop — they do
not end the call. To send **several user messages** (or images) into one open
call, use streaming input — see [streaming-input.md](streaming-input.md).
Continue / resume / fork matter when you send **multiple prompts** across
calls that should share context.

### Capture the session ID

Resume and fork need an ID. Read `session_id` from every **Result** message
(success or error). In TypeScript it is also on the init SystemMessage; in
Python it is nested in `SystemMessage.data`.

### Automatic tracking in one process

| SDK | How |
|---|---|
| **Python** | `ClaudeSDKClient` keeps the session ID internally; each `client.query()` continues the same session. Use `receive_response()` for that query’s messages. Prefer an async context manager (or `connect()` / `disconnect()`). |
| **TypeScript** | Pass `continue: true` on later `query()` calls; the SDK finds the most recent session on disk. No client object like Python’s. The experimental V2 `createSession()` API was removed in TypeScript Agent SDK 0.3.142. |

## Resume across hosts

Session files are local
(`~/.claude/projects/<encoded-cwd>/<session-id>.jsonl`). For the full
SessionStore contract (dual-write, mirror errors, conformance), see
[session-store.md](session-store.md).

| Approach | Notes |
|---|---|
| **`sessionStore` / `session_store`** | Mirror transcripts to your backend; resume with a `cwd` matching the original run |
| **Copy the `.jsonl`** | Restore under `~/.claude/projects/` on the new host before `resume` (lookup rules broadened after Claude Code v2.1.223) |
| **Skip resume** | Capture key results as app state and pass them into a fresh session’s prompt — often more robust than shipping transcript files |

Helpers for pickers and cleanup: `list_sessions` / `listSessions`,
`get_session_messages` / `getSessionMessages`, plus get/rename/tag session
info APIs.

## Sub-agents

Each sub-agent is its **own isolated conversation**, not a shared copy of the
parent’s chat. Several can run in parallel. The parent’s context grows by a
**summary** (final report), not the whole side transcript. Full guide:
[subagents.md](subagents.md) (create / inherit / detect / resume / caps /
troubleshooting).

| | Non-fork | Fork |
|---|---|---|
| History | Starts **fresh** | Inherits the parent conversation |
| Handoff | Agent tool prompt string only | Parent conversation instead of a blank slate |

Default spawn is **background** (`async_launched`); Claude **waits** when it
needs the report (`completed`). Put everything the worker needs in the Agent
prompt. Scope `tools`; listing does not pre-approve. **`AskUserQuestion` is not
available** in Agent-tool subagents — [user-input.md](user-input.md). No live
mid-run parent Q&A; `SendMessage` is inter-agent messaging, not a clarification
API. Resume via the **same parent session** + `agentId` from the Agent result
(prefer custom / general-purpose for an ID).

## Best practices

### Sessions

- Continue for one conversation per directory; resume by ID when you track
  multiple sessions or need a non-latest thread; fork to explore without losing
  the original.
- Always capture `session_id` from Result messages.
- Pair conversation resume/fork with **file checkpointing** when you need
  reversible disk changes.
- Across hosts, prefer a session store — or skip resume and inject key results
  into a fresh prompt.

### Sub-agents

See [subagents.md](subagents.md) for the full list. Short version: prefer
programmatic `agents`; put needs in the Agent prompt; scope tools; cap depth /
concurrency / budget; Workflow for dozens+ workers; deny `Agent(fork)` if
unwanted.

### Anti-patterns

- Expecting resume/fork to undo filesystem edits
- Flooding the parent with many detailed sub-agent reports (each return still
  costs parent context; each sub-agent also spends its own tokens)
- Multi-tenant hosts without `settingSources: []`, auto-memory disabled, and
  per-tenant cwd / `CLAUDE_CONFIG_DIR`
- Relying on mid-run parent Q&A or `AskUserQuestion` inside a sub-agent
- Using turn-by-turn Agents where a Workflow belongs

## Source

Plain-English digest of the Agent SDK sessions and subagents guides, plus
related Claude Code subagent and user-input pages
(`code.claude.com/docs/en/agent-sdk/sessions`, `…/subagents`,
`…/user-input`). Option names use TypeScript and Python forms where they
differ.
