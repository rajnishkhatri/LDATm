---
type: reference
title: typescript.md
source: https://example.invalid/typescript.md
retrieved: 2026-01-01
---

# Synthetic test mirror: TypeScript reference

This page is a minimal stand-in for the real reference page. It holds only
what the anti-pattern checker reads.

## Types

### `Options`

Configuration object for the `query()` function.

| Property | Type | Default | Description |
| :- | :- | :- | :- |
| `agents` | `Record<string, AgentDefinition>` | `undefined` | Programmatically define subagents |
| `allowedTools` | `string[]` | `[]` | Tools to auto-approve. This does not restrict Claude to only these tools. |
| `cwd` | `string` | `process.cwd()` | Current working directory |
| `disallowedTools` | `string[]` | `[]` | Tools to deny |
| `env` | `Record<string, string \| undefined>` | `process.env` | Environment variables |
| `hooks` | `Partial<Record<HookEvent, HookCallbackMatcher[]>>` | `{}` | Hook callbacks |
| `includePartialMessages` | `boolean` | `false` | Include partial message events |
| `maxBudgetUsd` | `number` | `undefined` | Stop the query when the client-side cost estimate reaches this USD value. |
| `maxTurns` | `number` | `undefined` | Maximum agentic turns |
| `mcpServers` | `Record<string, McpServerConfig>` | `{}` | MCP server configurations |
| `model` | `string` | Default from CLI | Claude model alias or full model name |
| `outputFormat` | `{ type: 'json_schema', schema: JSONSchema }` | `undefined` | Output format |
| `outputStyle` | `string` | `undefined` | Not an `Options` field. Set it in settings instead. |
| `permissionMode` | `PermissionMode` | `undefined` | Permission mode. If you omit it and nothing else sets a permission mode, the session starts in `default` |
| `resume` | `string` | `undefined` | Session ID to resume |
| `settingSources` | `SettingSource[]` | CLI defaults (all sources) | Which filesystem settings to load |
| `skills` | `string[] \| 'all'` | `undefined` | Limits the main agent's skills |
| `systemPrompt` | `string \| { type: 'preset'; preset: 'claude_code'; append?: string }` | `undefined` (minimal prompt) | System prompt |
| `tools` | `string[]` | `undefined` | Tool configuration |

### `Query` object

Not part of the options table.
