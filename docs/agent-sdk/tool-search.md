---
type: overview
title: Scale to many tools with tool search
description: 'Plain-English guide to Agent SDK tool search — on-demand loading, ENABLE_TOOL_SEARCH, discovery tips, platform exceptions, and limits.'
tags: [agent-sdk, overview, tool-search, mcp]
---

# Scale to many tools with tool search

**Tool search** lets an agent work with hundreds or thousands of tools by
discovering and loading only what it needs. Instead of putting every definition
in the context window, Claude gets a catalog summary, searches when a capability
is missing, and loads a small set of matches.

That addresses two scaling problems:

| Problem | Why it matters |
|---|---|
| **Context efficiency** | ~50 tools can use 10–20K tokens of definitions, leaving less room for real work |
| **Selection accuracy** | Accuracy degrades with more than ~30–50 tools loaded at once |

Tool search is **on by default** (with the exceptions under
[Configure tool search](#configure-tool-search)). When active, definitions are
**withheld**. The agent searches when the task needs a capability not already
loaded. By default, up to **five** most relevant tools load into context and
stay for later turns until the SDK **compacts** the messages where they were
discovered — then Claude must search again. Each search adds one round-trip;
for large catalogs that is usually offset by smaller context every turn. With
fewer than ~**10** tools that fit comfortably, loading everything upfront is
typically faster.

Underlying API: Claude API “Tool search tool.” Not supported on **Microsoft
Foundry** Azure deployments (rejected server-side); the SDK detects that and
loads definitions upfront — `ENABLE_TOOL_SEARCH` cannot override it.

## Configure tool search

Control deferral with the **`ENABLE_TOOL_SEARCH`** environment variable in
`query()`’s `env`. TypeScript: `env` **replaces** the subprocess environment —
spread `...process.env`. Python: `env` is **merged** onto the inherited
environment.

| Situation | Behavior |
|---|---|
| Default (supported models) | Tool search **on** |
| Models on the SDK unsupported-model list | Definitions load **upfront**; no `ENABLE_TOOL_SEARCH` value overrides |
| Google Cloud Agent Platform — Opus/Sonnet/Haiku **4.5+** | On by default |
| Google Cloud Agent Platform — **earlier** models | Upfront load (serving stack rejects the beta header); `ENABLE_TOOL_SEARCH` cannot override. Before Claude Code **v2.1.221**, Agent Platform disabled tool search unless you set `ENABLE_TOOL_SEARCH` |
| Behind `ANTHROPIC_BASE_URL` gateway | On by default (nothing to set). Before **v2.1.304**, disabled unless `ENABLE_TOOL_SEARCH` was `true`, `auto`, or `auto:N` |
| `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS` | Keeps tool search **off**; you cannot override with `ENABLE_TOOL_SEARCH`. On **v2.1.227+**, org managed settings can keep it on under that variable |
| HIPAA configuration session | Tool search **off**; neither env nor managed settings turn it back on |

Tool search applies to **all** registered tools: remote MCP and
[custom SDK MCP](mcp.md) servers. With **`auto`**, the SDK counts every
deferrable definition toward one threshold: each MCP tool **not** marked
[`alwaysLoad`](mcp.md) (any server), plus built-ins that load on demand. Core
built-ins (**Bash**, **Read**, **Edit**) load **upfront** and are **not**
counted. A plugin **mod** can also defer or force-load a tool and change the
count.

Typical pattern: many-tool remote MCP + `allowedTools` wildcard +
`ENABLE_TOOL_SEARCH: "auto:5"` so search activates when deferrable definitions
reach **5%** of the context window. On single-shot `query()`, wrap the message
loop in `try`/`catch` if you need to handle raised error results — see
[agent-loop.md](agent-loop.md).

## Optimize tool discovery

Search matches **names and descriptions**. Prefer names like
`search_slack_messages` over `query_slack`, and specific descriptions (“Search
Slack messages by keyword, channel, or date range”) over generic ones (“Query
Slack”).

Optionally append a **system prompt** section listing tool categories so Claude
knows what to search for. TypeScript: `systemPrompt` with the `claude_code`
preset and `append`. Python: `system_prompt` the same way — append adds to the
preset instead of replacing it. See official “Modifying system prompts.”

## Limits

| Limit | Value |
|---|---|
| Maximum tools in catalog | **10,000** |
| Search results per search | Up to **five** most relevant (default) |
| Model support | Opus 4 / Sonnet 4 / Haiku 4.5 and later; on Agent Platform, Opus/Sonnet/Haiku **4.5+**. Earlier models → upfront load (see Configure) |

## Related

| Topic | Where |
|---|---|
| MCP servers, `alwaysLoad`, permissions | [mcp.md](mcp.md) |
| Custom in-process MCP tools | Official custom-tools guide |
| Agent loop / results | [agent-loop.md](agent-loop.md) |
| API tool-search mechanism | Claude API tool-search-tool docs |

## Source

Plain-English digest of the Agent SDK guide “Scale to many tools with tool
search” (`code.claude.com/docs/en/agent-sdk/` / MCP tool-search sections).
Option names use TypeScript and Python forms where they differ.
