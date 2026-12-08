---
type: overview
title: How the Agent SDK agent loop works
description: 'Plain-English walkthrough of the Claude Agent SDK loop — turns, messages, tools, permissions, context window, compaction, sessions, and results — with Mermaid diagrams of the cycle and a four-turn example.'
tags: [agent-sdk, overview, agent-loop]
---

# How the Agent SDK agent loop works

The Agent SDK embeds Claude Code’s autonomous agent loop in your own
application. Both the TypeScript and Python SDKs bundle a native Claude Code
binary for most installs. You send a prompt; Claude decides; tools run;
results come back; that repeats until Claude answers in words only. Your code
watches the stream and sets the limits. It does not step the loop by hand.

## Who does what

| Piece | Job |
|---|---|
| Your app | Sends the prompt, reads messages, sets tools, spend, and approval rules |
| The SDK | Runs the loop, executes tools, sends results back to Claude |
| Claude | Reads the conversation and decides the next text or tool call |
| Tools | Read files, run commands, search, or call outside services |
| Hooks | Sit in your app, outside Claude’s memory, and can block or change a tool call before it runs |

Claude chooses the action. The SDK carries it out. Your app decides what is allowed.

```mermaid
flowchart TD
  A["Your prompt"] --> B["Claude reads the conversation"]
  B --> C{"Needs a tool?"}
  C -->|Yes| D["SDK runs the tool"]
  D --> E["Result returns to Claude"]
  E --> B
  C -->|No| F["Claude answers in words"]
  F --> G["Result: text, cost, session id"]

  classDef start fill:#e8f1ff,stroke:#3b6ea5,color:#1a1a1a
  classDef decide fill:#fff4d6,stroke:#a67c00,color:#1a1a1a
  classDef action fill:#e9f7ef,stroke:#2f6b45,color:#1a1a1a
  classDef endn fill:#f3e8ff,stroke:#6b4ea2,color:#1a1a1a

  class A start
  class B,C decide
  class D,E action
  class F,G endn
```

One pass through “Claude replies, and tools run if asked” is a **turn**. Turns
keep going inside the SDK. Your code only sees the stream and the final result.

A short question such as “what files are here?” might take two or three turns.
A large refactor can chain dozens of tool calls across many turns as Claude
adjusts after each result.

## Example: “Fix the failing tests in auth.ts”

```mermaid
sequenceDiagram
  autonumber
  participant App as Your app
  participant SDK as SDK loop
  participant Claude as Claude
  participant Tools as Tools

  App->>SDK: Fix the failing tests
  SDK-->>App: System init

  rect rgb(232, 241, 255)
    note over Claude,Tools: Turn 1
    Claude->>Tools: Bash — npm test
    Tools-->>Claude: 3 failures
    SDK-->>App: Assistant + User messages
  end

  rect rgb(233, 247, 239)
    note over Claude,Tools: Turn 2
    Claude->>Tools: Read auth.ts + auth.test.ts
    Tools-->>Claude: File contents
    SDK-->>App: Assistant + User messages
  end

  rect rgb(255, 244, 214)
    note over Claude,Tools: Turn 3
    Claude->>Tools: Edit auth.ts
    Claude->>Tools: Bash — npm test
    Tools-->>Claude: All 3 pass
    SDK-->>App: Assistant + User messages
  end

  rect rgb(243, 232, 255)
    note over Claude,App: Final turn
    Claude-->>SDK: Text only — Fixed, all tests pass
    SDK-->>App: Assistant + Result
  end
```

Four turns total: three with tools, one text-only finish. Cap with
`maxTurns` / `max_turns` or `maxBudgetUsd` / `max_budget_usd` if you need a
hard stop.

`maxTurns` counts those tool turns **and** the final text turn. Set it to 2 on
the story above and the loop stops before the edit. You then get an error
result (`error_max_turns`) and no final write-up. The budget cap covers
subagents; their spend counts toward the total.

### Budget headroom

The cap is checked after a reply arrives, because the price comes back with
that reply. The reply that crosses the cap still finishes. Subagents already
running can spend a little more before they stop. Set the cap with room for
one more reply.

With streaming input, a message still waiting when `maxTurns` hits does not
join that last model call. It starts a new turn, and the turn count starts
over. The budget does not — it keeps adding up for the whole conversation
until a `/clear`.

## What you see in the stream

| Message | Plain meaning |
|---|---|
| System, `init` | The session has started. Id and metadata are here. |
| Assistant | One block of Claude’s reply: a sentence or a tool request. Blocks from the same reply share an id. |
| User | The tool result, sent back to Claude. Also any text you send in mid-loop. |
| Stream event | Live text and tool-input chunks, only if you turn partial messages on. |
| Result | The loop is over: final text, token use, cost, turn count, session id. |

Partial streaming details (deltas, cut-off streams, tool JSON chunks):
[streaming-output.md](streaming-output.md).

A startup hook can speak before `init`. After compaction you get
`compact_boundary`. A few status notes (such as `prompt_suggestion`) can
arrive after the result, so read the stream until it ends.

### How you check message types

- **Python:** `isinstance(message, ResultMessage)` against classes from
  `claude_agent_sdk`.
- **TypeScript:** check `message.type` (for example `message.type === "result"`).
  Assistant and User messages wrap the raw API message in `.message`, so
  content blocks are at `message.message.content`.

### Handle the result

On the result, read the **subtype** first. The final text (`result`) is
present when the run succeeded. Guard for:

| Subtype | Meaning |
|---|---|
| success (or equivalent) | Task finished; read `result` for the final text |
| `error_max_turns` | Hit the turn limit |
| `error_max_budget_usd` | Hit the spend limit |
| `error_during_execution` | Session crashed; cost fields may be zero and `stop_reason` may be null |

Cost, usage, turn count, and session id are still on the non-crash endings, so
you can resume after a limit. In Python, `total_cost_usd`, `usage`, and
`model_usage` are optional — check they are not `None` before reading.

`stop_reason` says why the last model reply ended: `end_turn` (finished),
`max_tokens` (output cut off), or `refusal` (declined). `usage` is the main
loop only. `modelUsage` / `model_usage` is the whole tree, including
subagents.

## Tools

Without tools, Claude can only respond with text. With tools it can read
files, run commands, search code, and call outside services.

Built-in tools match Claude Code. Beyond those you can:

- Connect external services with MCP servers
- Define custom tools with custom handlers
- Load project skills via setting sources

### Permissions

Claude may ask for a tool. You decide if it runs.

- `allowedTools` / `allowed_tools` — auto-approves names you list. Others can
  still be requested; those go through the permission mode.
- `disallowedTools` / `disallowed_tools` — blocks names even if something else
  would allow them.
- Permission mode:
  - `default` — ask your app before a tool runs (pair with a callback for UIs)
  - `acceptEdits` — fits an agent editing files on a dev machine
  - `bypassPermissions` — fits CI, a container, or another isolated environment

A rule like `Bash(npm *)` can auto-approve one family of commands. A denied
call comes back to Claude as the tool result. Claude usually tries another
path or says it cannot continue.

### Parallel tool execution

In one turn, read-only tools (Read, Glob, Grep, and read-only MCP tools) can
run together. Edit, Write, and Bash run one after another so they do not
clash. A custom tool is sequential unless you mark it read-only
(`readOnlyHint` in its annotations).

## Effort and model

- **Effort** trades latency and token cost for reasoning depth within each
  response. Use lower effort for simple, well-scoped tasks (list files, one
  grep). Set it on the session, or override it per subagent.
- **Model** is chosen with the top-level `model` option.

## What fills the context window

The window is everything Claude can see. It does **not** clear between turns.
Each turn adds to it:

- the system prompt and tool definitions
- `CLAUDE.md` and project rules
- every prior reply
- every tool input and every tool output

The stable prefix (system prompt, tool list, `CLAUDE.md`) is prompt-cached, so
repeating it costs less. A big file read or a noisy command can add thousands
of tokens in one turn. A long session grows because those outputs stay in the
history.

### Automatic compaction

When the conversation approaches the auto-compact window, the SDK summarizes
older turns and keeps the recent ones. You see `compact_boundary`. The summary
can drop an instruction that lived only in the first prompt. Rules you need
every time belong in `CLAUDE.md`, which is loaded again on each request.

You can also:

- Put summarization instructions in `CLAUDE.md` for the compactor to follow
- Use a PreCompact hook to archive the full transcript first
- Send `/compact` as a prompt to compact on demand

### Keep context efficient

- Hand a subtask to a subagent. The parent keeps the subagent’s final answer,
  not the whole side transcript.
- Give each subagent only the tools it needs. Every tool definition takes space.
- Leave MCP tool search on so big tool schemas load when needed.
- Use low effort for routine work.

## Sessions and continuity

Save `session_id` from the result (and, in TypeScript, from the init system
message). Resume restores the prior reads, analysis, and actions. Fork starts
a branch and leaves the original session as it was.

For a fresh container or serverless host, pass a `sessionStore` /
`session_store` adapter so another host can resume. The local process still
writes a copy to disk first. In Python, `ClaudeSDKClient` keeps the session id
across calls.

## Hooks

Hooks fire in your process: before a tool, after a tool, at the end, and at
other points. They do not use Claude’s context. A PreToolUse hook can reject a
call; Claude then sees the rejection instead of a real result.

## Production defaults worth setting

| Control | Why |
|---|---|
| `maxBudgetUsd` / `max_budget_usd` | Cap open-ended prompts |
| `maxTurns` / `max_turns` | Hard stop on long chains |
| `allowedTools` + a clear permission mode | Autopilot only what you mean to allow |
| Lower `effort` for routine agents | Cut cost and latency |
| Subagents for isolated subtasks | Keep the main context lean |

## Source

Plain-English digest of the Agent SDK “How the agent loop works” conceptual
page (message lifecycle, tool execution, context window, and architecture).
SDK option names above use both TypeScript and Python forms where they differ.
