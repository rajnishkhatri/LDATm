---
type: overview
title: Extend Agent SDK agents with skills
description: 'Plain-English guide to Agent SDK skills — filesystem discovery, the skills option, /name commands, /compact and /clear, authoring SKILL.md, allowlists, and troubleshooting.'
tags: [agent-sdk, overview, skills]
---

# Extend Agent SDK agents with skills

**Skills** extend Claude with specialized capabilities packaged as
`SKILL.md` files (instructions, description, optional resources). Claude
invokes them when relevant, or you dispatch `/<name>` yourself. Conceptual
authoring lives in the official Agent Skills overview; this page is the **SDK
session** surface. Unlike subagents (`agents` option), skills are **filesystem
only** — no programmatic register API.

## How skills work with the SDK

| Aspect | Behavior |
|---|---|
| **Artifact** | Directory with `SKILL.md`, e.g. `.claude/skills/<name>/SKILL.md` |
| **Load path** | Governed by `settingSources` / `setting_sources` |
| **Discovery** | Metadata at startup; full body when Claude invokes the skill |
| **Model-invoked** | Claude chooses when relevant |
| **User-invoked** | Prompt starting with `/<name>` — see Commands |
| **Scope** | `skills` option: omit (default = discovered + Skill tool), `"all"`, name list, or `[]` |

Default `query()` loads user + project sources, so skills under
`~/.claude/skills/`, `<cwd>/.claude/skills/`, and `.claude/skills/` in parents
up to the repo root are available. Project source also covers
`additionalDirectories` / `add_dirs` (`--add-dir`). Explicit
`settingSources` must include `"project"` / `"user"` (or use `plugins`) to keep
those skills.

## Control with the `skills` option

| Value | Effect |
|---|---|
| *(omit)* | Discovered skills enabled; Skill tool available (CLI-like) |
| `"all"` | Every discovered skill |
| `["name", …]` | Only those exact names |
| `[]` | Claude can invoke none via Skill tool |

Enabling skills adds them to `allowedTools` automatically. If you also pass an
explicit `tools` list, include **`"Skill"`**. Restricting the list does **not**
block `/<name>` dispatch or subagents.

### Confirm skills loaded

Init system message (`subtype: "init"`) has a **`skills`** array: user-invocable
skills with `description` or `when_to_use` frontmatter, plus bundled Claude Code
skills. Skills with `user-invocable: false` still load for Claude but **omit**
from this array (and from `slash_commands`). The array lists the same names
whether or not they appear in your `skills` allowlist.

### Name list rules

| Kind | How to list |
|---|---|
| Your skill | Directory name |
| Plugin skill | `plugin:skill` |
| Clash under `add_dirs` (**≥ 2.1.309**) | Prefixed name — e.g. `verify` then `web:verify` if `../api` and `../web` both have `verify` |

Exact names only. Invalid entries (empty, parentheses/commas/control chars,
whitespace padding, wildcards like `*` or `:*`) → `query()` **rejects before
start**. Unlisted skills: model does not see them; Skill tool rejects; files
still reachable via Read/Bash.

## Commands in Agent SDK sessions

A **command** is anything you run by sending `/<name>` in a prompt:

| Backing | Examples |
|---|---|
| Built-in | `/compact` — process logic |
| Bundled skill | `/code-review` |
| Your skill | `/security-check` from `.claude/skills/…` |
| Legacy custom command | Flat `.claude/commands/*.md` (skills are the successor) |

Discover via init **`slash_commands`** (no interactive-only commands like
`/theme`). MCP prompts can also appear as commands.

### Dispatch

Start the prompt with `/<name>`. Dispatch does **not** depend on the `skills`
option — a user-invocable skill runs even if omitted from the list. Unknown
`/<name>`: sent as an ordinary message with a note (model turn). Before
**v2.1.274**, unknown returned `Unknown command` with no model turn.
Unavailable built-in (e.g. `/theme`) → result text that it isn’t available,
no model turn.

### `/compact`

Summarizes older history; needs enough prior messages. Look for
`compact_boundary`. If nothing to summarize → success result with text like
`Not enough messages to compact`, no boundary. Use streaming input or resume —
not a fresh empty one-shot.

### `/clear`

Empties conversation context for later prompts; prior transcript stays on disk
(resume by session ID). Useful in streaming input. For one-shot, start a fresh
`query()` instead.

## Create skills

Directory + `SKILL.md` (YAML frontmatter + Markdown). **`description`** drives
when Claude auto-invokes.

| Level | Path |
|---|---|
| Project | `.claude/skills/` |
| Personal | `~/.claude/skills/` |

`.claude/commands/` still works; same name as a skill → see official “Resolve
skills that share a name.” A `.claude/commands/` file named like a **bundled**
skill (e.g. `code-review`) **shadows** the bundled one; `slash_commands` lists
the name once.

### Pre-approve tools

Skill `allowed-tools` frontmatter and/or query `allowedTools` /
`allowed_tools`. Ignored if org
`allowManagedPermissionRulesOnly`. Lists **pre-approve**, not hard-restrict —
see [user-input.md](user-input.md).

## Troubleshooting

| Issue | Check |
|---|---|
| Skills not found | `settingSources` includes user/project; `cwd` at/below tree with `.claude/skills/` in same repo |
| Not used | Name in `skills` list (else Skill tool: not in allowlist); sharpen `description`; or dispatch `/name` |
| Invalid skill name | Exact-name rules above; TS throws before process start (check since SDK **0.3.221**) |

Authoring depth (frontmatter, `$ARGUMENTS`, `!`command inject, plugin
namespacing): official Claude Code skills guide.

## Related

| Topic | Where |
|---|---|
| Plugins (local load, namespaced skills) | [plugins.md](plugins.md) |
| Features map / choosing | [claude-code-features.md](claude-code-features.md) |
| settingSources | [claude-code-features.md](claude-code-features.md) |
| Subagents (programmatic) | [subagents.md](subagents.md) |
| Permissions | [user-input.md](user-input.md) |
| Streaming input / multi-prompt | [streaming-input.md](streaming-input.md) |
| Compaction in the loop | [agent-loop.md](agent-loop.md) |

## Source

Plain-English digest of the Agent SDK guide “Extend agents with skills”
(`code.claude.com/docs/en/agent-sdk/skills`). Option names use TypeScript and
Python forms where they differ.
