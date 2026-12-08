---
type: overview
title: Plugins in the Agent SDK
description: 'Plain-English guide to Agent SDK plugins — local path loading, reloadPlugins / addPlugins, namespaced skills, verification, structure, and troubleshooting.'
tags: [agent-sdk, overview, plugins]
---

# Plugins in the Agent SDK

**Plugins** package shareable extensions for Claude Code. Through the Agent
SDK you load them from **local directories** into a session. A plugin can include:

| Component | Role |
|---|---|
| **Skills** | Claude invokes when relevant; dispatch as `/plugin-name:skill-name` |
| **Agents** | Specialized subagents |
| **Hooks** | Event handlers (tool use and other events) |
| **MCP servers** | External tools via MCP |

Full plugin authoring: official Plugins overview. Skills surface:
[skills.md](skills.md). Subagents: [subagents.md](subagents.md). MCP:
[mcp.md](mcp.md).

## Loading plugins

Pass local filesystem paths in options. **`type` must be `"local"`** — the only
value the SDK accepts. Marketplace / remote plugins: download first, then pass
the local directory. You can load **multiple** plugins from different locations.

### Path rules

| Form | Resolution |
|---|---|
| Relative | Relative to `cwd` (e.g. `"./plugins/my-plugin"`) |
| Absolute | Full path (e.g. `"/home/user/plugins/my-plugin"`) |

Point at the plugin **root** — parent of `skills/`, `agents/`, `hooks/`,
`commands/`, or `.claude-plugin/`. The SDK does **not** expand `~`; nonexistent
paths are **skipped** and the session continues — confirm via init’s plugins
list.

### Reload in a running session

| SDK | How |
|---|---|
| **TypeScript** | `reloadPlugins()` on the `Query` object — refreshes skills/commands/agents/hooks without a new session |
| **Python** | No equivalent method; send `/reload-plugins` as a prompt |

### Add plugins mid-session (TypeScript)

`reloadPlugins({ addPlugins: [{ type: "local", path }] })` with **absolute**
paths. Requires TypeScript Agent SDK **≥ 0.3.301**. After return, check the
session’s plugin path list; if missing or rejected, see official
“When reloadPlugins() doesn’t load the addPlugins folders.”

## Verifying installation

Successful plugins appear in the system **init** message. Check the `plugins`
list (and `plugin_errors` if something is missing).

## Use plugin skills

Skills are **namespaced** with the plugin name. Invoke directly:
`/plugin-name:skill-name`. CLI-installed plugins (e.g. `/plugin install …`) can
still be used if you pass their install path under `~/.claude/plugins/`.

## Plugin structure

Typically `.claude-plugin/plugin.json` (optional — Claude Code auto-discovers
from layout). Layout can include `skills/`, `agents/`, `hooks/`, `commands/`,
MCP config, etc. Flat Markdown under `commands/` still works; prefer `skills/`
for new plugins.

## Troubleshooting

| Issue | Checks |
|---|---|
| Plugin not in init `plugins` list | Read `plugin_errors`; path = plugin root; valid `plugin.json` if present; readable dir; path exists |
| Skills not appearing | Invoke as `/plugin-name:skill-name`; confirm namespaced entry in init `skills`; each skill is `skills/<name>/SKILL.md` |

## Related

| Topic | Where |
|---|---|
| Skills / `/name` dispatch | [skills.md](skills.md) |
| Subagents | [subagents.md](subagents.md) |
| MCP | [mcp.md](mcp.md) |
| Features map | [claude-code-features.md](claude-code-features.md) |
| Plugin authoring / manifest | Official Plugins overview and manifest reference |

## Source

Plain-English digest of the Agent SDK guide “Plugins in the SDK”
(`code.claude.com/docs/en/agent-sdk/plugins`). Option names use TypeScript and
Python forms where they differ.
