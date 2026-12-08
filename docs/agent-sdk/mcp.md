---
type: overview
title: Connect to external tools with MCP in the Agent SDK
description: 'Plain-English guide to Agent SDK MCP — transports, startup waits, allowedTools naming, tool search, auth, status/errors, and troubleshooting.'
tags: [agent-sdk, overview, mcp]
---

# Connect to external tools with MCP in the Agent SDK

The **Model Context Protocol (MCP)** connects AI agents to external tools and
data (databases, Slack, GitHub, docs, …) without writing every tool yourself.
Servers can be local processes, HTTP/SSE remotes, or in-process SDK MCP
servers.

This page is Agent SDK configuration. To load MCP servers into the Claude Code
CLI for every project, see official MCP installation scopes.

## Add an MCP server

Configure servers in code on `query()` (`mcpServers` / `mcp_servers`), or in
`.mcp.json` at the project root when the **project** setting source is enabled
(default `query()` options include it; if you set `settingSources` /
`setting_sources` yourself, include `"project"`).

```text
# In code (shape)
mcpServers / mcp_servers:
  <name>: { type, command|url, args?, env?, headers?, ... }

# Or project file
.mcp.json  → loaded via settingSources including "project"
```

### Connection timing

Servers start connecting when the session starts. The **first turn** waits for
some of them so Claude can use their tools immediately. Servers still connecting
show **`pending`** in the init message and keep connecting in the background;
Claude can use them once they connect.

**Named servers.** Listing any of a server’s tools (e.g.
`mcp__github__list_issues` or `mcp__github__*`) in `allowedTools` or a
`permissions.allow` rule, or targeting the server from an `mcp_tool` hook,
**names** that server for first-turn wait. Before **v2.1.284**, naming had no
effect on that wait.

**Tune the wait.** Set `CLAUDE_CODE_MCP_STARTUP_WAIT_MS` in `env` (e.g.
`"5000"`). Requires Claude Code **v2.1.274+**. Applies to stdio/HTTP/SSE still
connecting from options, plugins, or settings. `0` skips that wait, except:

| Always waits (even if you set `0`) | Cap |
|---|---|
| `permissionPromptToolName` server | up to `MCP_TIMEOUT` |
| In-process SDK server | up to `MCP_TIMEOUT` per connect attempt |
| Still-connecting **named** server | at least **2 seconds** (values below 2000 do not shorten it) |

**Make startup itself wait** (before the init message):

| Setting | Effect |
|---|---|
| `MCP_CONNECTION_NONBLOCKING=0` | Startup waits for the whole batch (default cap **5s**; override with `MCP_CONNECT_TIMEOUT_MS`). Pending servers keep connecting after the cap |
| `alwaysLoad: true` on a server config | Startup waits up to the same cap for that server’s tools at **full schema** (exempt from tool-search deferral). A remote with a **cached** tool list can supply tools without connecting |

Init reports each server’s status at the moment it is sent.

## Allow MCP tools

MCP tools need **explicit** permission. Without it, Claude may see tools but
cannot call them.

### Naming

Full name: `mcp__<server-name>__<tool-name>`. `<server-name>` is the key under
`mcpServers`; `.` and spaces become `_`. Plugin-provided servers use a
plugin-scoped name starting with `plugin_`. Use full names (or wildcards) in
`allowedTools` and MCP permission rules.

### Prefer `allowedTools` over broad permission modes

| Approach | Effect on MCP |
|---|---|
| `allowedTools` with `mcp__server__*` | Auto-approves exactly that server’s tools |
| `permissionMode: "acceptEdits"` | Does **not** auto-approve MCP (only file edits / filesystem Bash) |
| `permissionMode: "bypassPermissions"` | Auto-approves MCP but disables most other safety prompts — broader than needed |

Wildcards let you allow a whole server without listing every tool. See
[user-input.md](user-input.md) / official permissions for the full evaluation
order.

### Discover tools

Check server docs, or inspect the init message’s `tools` array for names
starting with `mcp__`. After the first-turn wait for `options.mcpServers`, init
lists tools from servers that have connected (plus cached remote tool lists).
Absent tools → that server has not connected yet; see Error handling.

## Transport types

| Docs give you… | Use |
|---|---|
| A command (`npx …`) | **stdio** — local process, stdin/stdout |
| A URL | **HTTP** or **SSE** — remote / cloud |
| Tools in your app code | **SDK MCP server** — in-process (see custom-tools guide) |

In JSON configs, `"streamable-http"` is an alias for `"http"`. SDK types for
in-code config typically declare `"http"` only — use `"http"` in code. An SDK
MCP server registered via initialize begins connecting when Claude Code
processes that request.

## MCP tool search

Large MCP tool sets can consume a lot of context. **Tool search** (on by
default) withholds definitions and loads only what Claude needs per turn.
`alwaysLoad: true` exempts a server from deferral (see Connection timing).
Full config, `ENABLE_TOOL_SEARCH`, discovery tips, and limits:
[tool-search.md](tool-search.md).

## Authentication

Pass credentials via the server’s `env` (API keys, tokens) or, for HTTP/SSE,
`headers`.

### OAuth2

The MCP spec supports OAuth 2.1. The **SDK does not** open a browser or run an
interactive OAuth flow. On an auth challenge with no token:

| Status | Meaning |
|---|---|
| `needs-auth` | No usable sign-in — pass a token in `headers`, or sign in via interactive Claude Code on the same machine first |
| `failed` with credential-store errors | Couldn’t read the store (see official troubleshooting). Before **v2.1.307**, a locked Mac keychain could surface as `needs-auth` instead |

The agent run **continues without** that server’s tools. Init may still show
`pending` when emitted. Confirm with `mcpServerStatus()` (TS) or
`get_mcp_status()` (Python). Complete OAuth in your app and pass the access
token in `headers`.

## Status and error handling

Init (`subtype: "init"`) includes each server’s status:
`"pending"` | `"connected"` | `"failed"` | `"needs-auth"` | `"disabled"`.

**Do not treat `pending` alone as failure.** It can mean still connecting,
cached tools with connect-on-first-use, or deadline expiry (then `pending` or
`failed` depending on timing). Detect unusable servers with **`failed`** or
**`needs-auth`**.

After `"connected"`, a remote can move back to `"pending"` while reconnecting
(visible on later status polls). After **five** failed reconnect attempts →
`"failed"` or `"needs-auth"`. A failed HTTP/SSE server may still return to
`"connected"` via background retries. Manual retry: `reconnectMcpServer()` /
`reconnect_mcp_server()`.

## Troubleshooting

| Symptom | Check |
|---|---|
| `"failed"` at init | Missing `env`/headers; package not installed / not on `PATH`; bad DB URL; remote unreachable / firewall |
| Tools visible but unused | Grant permission with `allowedTools` (full `mcp__…` names or wildcards) |
| Tool missing from SDK MCP server (TS) | Input schema not convertible to JSON Schema → tool omitted; process warning `CLAUDE_SDK_MCP_TOOL_SCHEMA_UNCONVERTIBLE`. Before SDK **v0.3.286**, one bad schema failed the whole listing with no warning |
| Slow / timed-out connect | Default connect timeout **30s**; raise `MCP_TIMEOUT`. Tool-call duration: `MCP_TOOL_TIMEOUT`. TS SDK MCP: `timeout` on `createSdkMcpServer()`. Also: lighter server, pre-warm, check server logs |
| Huge tool output | Same MCP output limits as Claude Code: successful non-image results over **~25k tokens** (or **50k chars** unless `anthropic/maxResultSizeChars`) are saved to a file and replaced with a path message. Tune with `MAX_MCP_OUTPUT_TOKENS` |

## Related

| Topic | Where |
|---|---|
| Tool search / large catalogs | [tool-search.md](tool-search.md) |
| Permissions / `canUseTool` | [user-input.md](user-input.md) |
| Hooks including MCP | [claude-code-features.md](claude-code-features.md) |
| Custom in-process tools | Official custom-tools guide |
| Setting sources / `.mcp.json` | [claude-code-features.md](claude-code-features.md) |
| MCP server directory | Official Anthropic / MCP catalogs |

## Source

Plain-English digest of the Agent SDK guide “Connect to external tools with
MCP” (`code.claude.com/docs/en/agent-sdk/mcp`). Option names use TypeScript and
Python forms where they differ.
