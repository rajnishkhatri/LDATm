---
type: overview
title: Claude Code features in the Agent SDK
description: 'Plain-English map of Claude Code features the Agent SDK can load — settingSources, memory, rules, skills, hooks, other extension points, and how slow tool calls stay in sync — each concept once.'
tags: [agent-sdk, overview, claude-code-features]
---

# Claude Code features in the Agent SDK

The Agent SDK can load the same on-disk Claude Code features the CLI uses.
`settingSources` / `setting_sources` chooses which filesystem layers load.
For how the agent loop itself turns, see [agent-loop.md](agent-loop.md).

## settingSources

Exact type (TypeScript and Python):

```typescript
type SettingSource = "user" | "project" | "local";
```

```python
SettingSource = Literal["user", "project", "local"]
```

| Member | Loads | From |
|---|---|---|
| `"user"` | User settings, `CLAUDE.md`, rules, skills, commands, subagents | `~/.claude/` |
| `"project"` | Project settings/hooks, `CLAUDE.md`, rules, skills, commands, subagents | `<cwd>/.claude/` for `settings.json` (no parent walk); `CLAUDE.md`/rules walk parents; skills/commands/agents walk up to repo root (+ `additionalDirectories` / `add_dirs`) |
| `"local"` | Local overrides and local memory files | `<cwd>/.claude/settings.local.json`; `CLAUDE.local.md` in cwd and parents |

- Omit the option → same as `["user", "project", "local"]`.
- `[]` → skip those three filesystem sources.
- Doc example: `["user", "project"]` (skip local).
- `cwd` is where project inputs are sought.

Still read even with `[]`: managed policy, `~/.claude.json`, auto memory (unless disabled), and related host inputs. For multi-tenant isolation: separate filesystem, `settingSources: []`, `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`, per-tenant `CLAUDE_CONFIG_DIR` and `cwd`.

When more than one settings file loads, merge precedence is **local > project > user**.

## Memory

### CLAUDE.md (authored instructions)

You write markdown instructions Claude should see every session: build commands, conventions, architecture, “always do X.” Locations include managed policy, `~/.claude/CLAUDE.md`, project `CLAUDE.md` / `.claude/CLAUDE.md`, and `CLAUDE.local.md`. Levels are additive; conflicting lines are not hard-ranked — say precedence in the more specific file, or inject context with SDK `systemPrompt` options instead.

### Auto memory (Claude’s notes)

Auto memory is Claude writing its own notes across sessions — not CLAUDE.md. Typical note kinds: user preferences, feedback/corrections, project facts it cannot derive from code, and external references.

| Detail | Value |
|---|---|
| Default path | `~/.claude/projects/<project-key>/memory/` |
| Index | `MEMORY.md` (first ~200 lines / 25KB load at session start) |
| Topics | Separate markdown files Claude creates; read on demand |
| Project key | Derived from the **git repo** — worktrees and subdirs share one folder |

Disable with `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` or `autoMemoryEnabled: false` in settings. Auto memory loads into the system prompt **even when** `settingSources` is `[]`, so multi-tenant hosts must disable it explicitly.

## Rules (`.claude/rules/`)

Hand-authored topic markdown under project `.claude/rules/` or user `~/.claude/rules/`. Name by topic (`testing.md`); nest folders if needed. All `.md` files are discovered recursively.

Optional YAML frontmatter — Claude reads only **`paths`** (glob list or comma-separated string):

```markdown
---
paths:
  - "src/api/**/*.ts"
---
# API rules
```

- No `paths` → loads at session start (same job as project CLAUDE.md, modular).
- With `paths` → loads when Claude Read/Write/Edit (or a read-like Bash) hits a matching file.

The SDK does not auto-create rules. You author them (or ask Claude / use `/init` flows). Rules are **guidance**, not enforcement.

## Skills

On-demand specialized knowledge and workflows as filesystem artifacts: `.claude/skills/<name>/SKILL.md`. Descriptions load at startup; full body loads when relevant or when invoked as `/name`. No programmatic register API — create files on disk.

Control with the `skills` option: `"all"`, a name list, or `[]`. If you also pass a `tools` list, include `"Skill"`. Discovered via `settingSources`; omitting `skills` matches CLI behavior for discovered user/project skills. Full SDK guide (commands, allowlists, `/compact`, troubleshooting): [skills.md](skills.md).

## Hooks

Hooks run at fixed lifecycle points and can **enforce** behavior (unlike rules/skills).

Two lanes, both can run:

| Lane | Where | Form |
|---|---|---|
| Filesystem | `hooks` in `settings.json` (user/project/local) | `command`, `http`, `mcp_tool`, `prompt`, `agent` |
| Programmatic | `hooks` on `query()` / `ClaudeAgentOptions` | Callbacks in your process |

Common events: `PreToolUse`, `PostToolUse`, `PostToolUseFailure`, `Stop`, `PermissionRequest`, `Notification`, `PreCompact`, subagent start/stop. TypeScript adds more (e.g. `SessionStart`, `SessionEnd`, `TeammateIdle`, `TaskCompleted`). Matchers filter by tool name or event-specific fields.

For `PreToolUse`: return `{}` to defer to normal permissions; return `permissionDecision: "deny"` (with a reason) to block; return `"defer"` to end the turn for later resume (see [Slow tool calls](#slow-tool-calls)). Hook `{ async: true }` / `async_: True` is for fire-and-forget side effects only — it does not gate the tool.

## Other extension points

Each concept once; contrast is against hooks (must-run), rules (guidance), and skills (on-demand workflows).

| Mechanism | What it does | Differs how |
|---|---|---|
| **CLAUDE.md** | Always-on project brief | One main file vs modular rules; not on-demand like skills; not enforced like hooks |
| **Output styles** | Session-wide role, tone, response format | About *how* Claude talks, not project facts or workflows — see [system-prompts.md](system-prompts.md) |
| **Slash commands** (`.claude/commands/`) | Single-file `/name` prompts | Lighter cousin of skills — see [skills.md](skills.md) |
| **Subagents** | Isolated workers; return a summary | Context isolation, not always-on text or event scripts |
| **Dynamic workflows** | Script that orchestrates many subagents → one result | Scale beyond one skill or one subagent |
| **MCP servers** | External tools and data | Real tool access; skills teach how to use them; hooks can call them — see [mcp.md](mcp.md) |
| **Permissions / `allowedTools` / `disallowedTools`** | Hard allow/deny of tools | Enforcement like hooks; not advice |
| **System prompt options** | Inject/append context from SDK code | Like CLAUDE.md but programmatic — see [system-prompts.md](system-prompts.md) |
| **Code intelligence** | LSP jump-to-def and live diagnostics | Navigation aid, not instructions |
| **Plugins / marketplaces** | Bundle and distribute skills, agents, hooks, MCP | Packaging layer — see [plugins.md](plugins.md) |
| **AGENTS.md** | Alternate project instruction file | Same job as CLAUDE.md for multi-agent repos |
| **Cross-session messaging** | Pass findings between your sessions | Coordination |
| **Artifacts** | Publish session output as a private web page | Presentation |
| **Custom SDK tools** | Tools you register in your app | App-owned capabilities |

## Choosing the right feature

Ask three questions, then pick once:

1. **Must it always happen?** → hook or permissions (enforcement). Guidance alone is not enough.
2. **Should Claude always know it?** → CLAUDE.md (global project facts) or a rule (modular / path-gated).
3. **Is it a repeatable task or reference?** → skill (full workflow) or slash command (single prompt).

```mermaid
flowchart TD
  start["Need to steer Claude"] --> q1{"1. Must it always happen"}
  q1 -->|Yes| enforce{"Access control or event"}
  enforce -->|"Allow or deny tools"| perms["Permissions / allowedTools"]
  enforce -->|"Lint, block, log, notify"| hook["Hook"]

  q1 -->|No| q2{"2. Should Claude always know it"}
  q2 -->|Yes| know{"Scope"}
  know -->|Whole project| claudeMd["CLAUDE.md"]
  know -->|"One topic, every session"| ruleAll["Rule without paths"]
  know -->|"Only matching files"| rulePath["Rule with paths"]
  know -->|"Voice or tone this session"| outStyle["Output style"]

  q2 -->|No| q3{"3. Repeatable task or reference"}
  q3 -->|"Multi-step or reference"| skillNode["Skill"]
  q3 -->|"One short slash-name prompt"| cmd["Slash command"]
  q3 -->|"Heavy side work"| sub["Subagent"]
  q3 -->|"Many workers from a script"| dynFlow["Dynamic workflow"]

  short1["Shortcut: same correction twice"] --> claudeMd
  short1 -->|"Must never happen"| hook
  short2["Shortcut: same checklist thrice"] --> skillNode
  short3["Shortcut: only when editing a path"] --> rulePath
  short4["Shortcut: be shorter this session"] --> outStyle
  short5["Shortcut: flood of file reads"] --> sub
```

| If you need… | Use | Criteria |
|---|---|---|
| Project facts every session (“use pnpm”, build cmds) | **CLAUDE.md** | Always-on · conversational guidance · whole project |
| Same guidance, but only in one area of the tree | **Rule** with `paths` | Path-gated · always-on for matching files · guidance |
| Topic split of CLAUDE.md (no path filter) | **Rule** without `paths` | Always-on · modular · still guidance |
| Role, tone, or response format for this session | **Output style** | Session-wide · about *how* it talks · switchable |
| Multi-step playbook or reference loaded when relevant | **Skill** | On-demand · Claude or `/name` · may reason |
| One short `/name` prompt, no skill folder | **Slash command** | On-demand · lighter than a skill |
| Lint, block, log, or notify on every matching event | **Hook** | Event-driven · deterministic · zero context unless it returns text |
| Hard allow/deny of tools | **Permissions / allowedTools** | Access control · like hooks, not prose |
| Heavy side work without flooding the main chat | **Subagent** | Isolated context · returns a summary |
| Many workers coordinated by a script | **Dynamic workflow** | Scale beyond one subagent |

Decision shortcuts:

- Same correction twice → CLAUDE.md or a rule; if it *must* never happen → hook.
- Same pasted checklist thrice → skill (or slash command if one shot).
- “Only when editing `src/api/**`” → path-scoped rule, not more CLAUDE.md.
- “Be shorter / explain more this session” → output style, not CLAUDE.md.
- Flood of file reads you won’t reuse → subagent, not the main loop.

## Slow tool calls

Default sync model: Claude requests a tool → the SDK runs it → the **next model step waits** for the result. In one turn, read-only tools (Read, Glob, Grep, read-only MCP) may run in parallel; Edit, Write, and Bash run sequentially.

| Pattern | Behavior |
|---|---|
| Blocking approval | `canUseTool` stays pending; the process waits until you return |
| Defer + resume | `PreToolUse` returns `permissionDecision: "defer"` → result `stop_reason: "tool_deferred"` → keep `session_id` → `resume` later to approve/deny |
| Background Bash | `run_in_background` → Claude gets a “still running” result and the turn continues; unattended/SDK background Bash defaults ~30 minutes (up to ~2 hours) |
| `backgroundTasks()` (TS) | Move a waiting Bash or subagent to the background (like Ctrl+B); notifications when done |
| `interrupt()` (streaming) | Stop the current query mid-stream |
| Async hook output | Side effects only; does **not** gate or modify the tool |

Use **defer + resume** when the wait must outlive the process (long human approval, external API). Use **background Bash** for long shell work inside the session. Normal tool handlers still block the next agent step until they return.

## Source

Plain-English digest of Agent SDK / Claude Code docs on filesystem features, memory, rules, skills, hooks, extension points, and slow-tool synchronization (`code.claude.com/docs/en/agent-sdk/` and related Claude Code pages). Option names use TypeScript and Python forms where they differ.
