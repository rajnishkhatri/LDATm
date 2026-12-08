---
type: overview
title: Modifying system prompts in the Agent SDK
description: 'Plain-English guide to Agent SDK system prompts — minimal default vs claude_code preset vs custom, CLAUDE.md, output styles, append, caching, mid-session updates, and conversation reminders.'
tags: [agent-sdk, overview, system-prompts]
---

# Modifying system prompts in the Agent SDK

A **system prompt** is the initial instruction set that shapes Claude’s
behavior for the conversation. Start from the **`claude_code` preset** for
CLI/IDE-like coding with a human watching. Write your **own** prompt when the
surface, identity, or permission model differs.

## Three starting points

| Starting point | What you get |
|---|---|
| **Minimal default** | No `systemPrompt` / `system_prompt` set — tool calling covered; **omits** the rest of the `claude_code` preset (including its security/safety text). Differs from `claude -p`, which uses the full Claude Code prompt. Migrating from CLI → set the preset |
| **`claude_code` preset** | Same system prompt as the Claude Code CLI (tools + security/safety). TS: `systemPrompt: { type: "preset", preset: "claude_code" }`. Python: `system_prompt={"type": "preset", "preset": "claude_code"}`. Optional **`append`** adds your text at the end |
| **Custom string** | Only what you provide. Python can also use `{"type": "file", "path": "..."}` for large prompts (avoids OS argv length limits — “Argument list too long” on Linux) |

## Decide on a starting point

Use the preset when the agent is a **coding agent in a repo** with a human
watching and steering. Prefer a custom prompt when:

| Divergence | Example |
|---|---|
| **Different surface** | Chat UI, structured-output consumer, non-coding automation (not a human reading a terminal). Unattended **coding** CI (lint fix, diff review) can still fit the preset |
| **Different identity** | Support bot, data assistant — own name/scope/persona, not “Claude Code” |
| **Different permission model** | Fully autonomous or narrow resources; preset assumes human-in-the-loop + full toolset |
| **Non-coding tasks** | Research/content/ops — coding guidance competes with what you need |

## Customize agent behavior

| Method | Where it lands |
|---|---|
| **`append` / custom prompt** | Changes the **system prompt** directly |
| **Output style** | Changes per-response role/tone/format instructions |
| **`CLAUDE.md`** | Injected as **conversation** project context — system prompt unchanged; works with any prompt config |
| Skills / hooks / permissions | Outside the system prompt — see [claude-code-features.md](claude-code-features.md), [user-input.md](user-input.md) |

### CLAUDE.md (SDK loading)

Loads when matching **setting sources** are enabled (`project` → cwd
`CLAUDE.md` / `.claude/CLAUDE.md`; `user` → `~/.claude/CLAUDE.md`). Default
`query()` enables both. Empty `settingSources` / `setting_sources` → **not**
loaded. Controlled by setting sources, **not** by whether you use the
`claude_code` preset.

### Output styles

Markdown files under `~/.claude/output-styles/` (user) or
`.claude/output-styles/` (project). Frontmatter + prompt body. Set
`keep-coding-instructions: true` to keep Claude Code’s software-engineering
instructions under a custom style (only meaningful on the **full** system
prompt; `CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT=0` selects full prompt on any model).

Activate via CLI `/output-style` (Claude Code **≥ 2.1.269**), settings
`outputStyle`, or SDK `settings` / inline settings — **not** a top-level Options
field. Requires `settingSources` including `user` and/or `project`.

### Append to the preset

`append` on the preset object adds your instructions while keeping built-ins.

### Prompt caching across users/machines

The preset embeds the **auto memory path** (absolute under
`~/.claude/projects/…`), so fleets often miss shared cache. Set
`excludeDynamicSections: true` / `"exclude_dynamic_sections": True` on the
**preset** object to move that dynamic context into the first user message —
static preset + append can then share a cache. Requires TS SDK **≥ 0.2.98** /
Python **≥ 0.1.58**. Ignored on a custom prompt (use the TypeScript array
boundary below instead). Tradeoff: auto-memory guidance in a user message may
weigh slightly less than in the system prompt.

### Cache the static part of a custom prompt (TypeScript)

Pass `systemPrompt` as a **string array** with
`SYSTEM_PROMPT_DYNAMIC_BOUNDARY` between static and per-request parts → two
blocks, each with its own cache breakpoint. Marker removed before Claude sees
it; first marker wins if repeated; no marker → joined as one block. Not in
Python SDK. CLI: a line containing only `__SYSTEM_PROMPT_DYNAMIC_BOUNDARY__`
(Claude Code **≥ 2.1.275**).

## Change the prompt of an existing session

By default, a new `append` or custom prompt on **resume** / **continue** does
**not** apply until **compaction** (or a new session) — Claude Code records the
prompt on the first request and reuses it.

### Update mid-session without changing `systemPrompt`

| Approach | How |
|---|---|
| Next user message | Include the new instructions in the next message |
| Hook | Return `additionalContext` from `UserPromptSubmit` or `PostToolUse` as a factual statement |

### Iterate on wording (`snapshot: false`)

On the object form of the system prompt, `snapshot: false` rebuilds every
request (preset or custom). Requires TS **≥ 0.3.257** / Python **≥ 0.2.153**.
Keep recording **on** in production — off means resume sees new text next turn
but loses prompt-cache reuse (and may lose preserved thinking). Bare mode
(`/`--bare` / `CLAUDE_CODE_SIMPLE=1`) keeps recording off unless
`snapshot: true`. Default recording of append/custom needs Claude Code
**≥ 2.1.265**. Before **v2.1.268**, sessions without feature flags (Bedrock,
Agent Platform, Foundry) rebuilt every request and `snapshot` had no effect.

## Context Claude Code adds outside the system prompt

**System reminders** are conversation text (not the system prompt). Most still
arrive with a custom `systemPrompt`. Notable ones: CLAUDE.md from setting
sources; active output style; commit/PR attribution; hook `additionalContext`;
available skills/subagents; task-list nudges; file-changed notes.

Claude Code introduces CLAUDE.md as overriding default behavior. With a
**custom** system prompt, add a sentence explaining what a system reminder is
(the preset has one; your string replaces it).

### Turn off context your agent replaces

| Knob | Effect |
|---|---|
| Empty attribution keys + `includeGitInstructions: false` | Drop Co-Authored-By / PR footer and built-in git commit workflow text (git instructions live in Bash tool description — still reach Claude under a custom prompt unless disabled) |
| `CLAUDE_CODE_DISABLE_ATTACHMENTS` | @ file mentions as plain text; subagent list / background task notifications still arrive |
| `CLAUDE_CODE_DISABLE_FILE_MENTIONS=1` (**≥ 2.1.299**) | Mentions become paths + “read with file tools”; PreToolUse sees each read |

Pass settings via `settings`; env via `env` (TS: spread `process.env`).

### See what Claude received

The SDK stream does **not** include system reminders. Log raw requests with
`OTEL_LOG_RAW_API_BODIES=file:<dir>` or a gateway on `ANTHROPIC_BASE_URL`. Look
for `<system-reminder>` in user messages (or system-role messages on some
models).

## Compare and combine

| Method | Touches system prompt? | Typical use |
|---|---|---|
| CLAUDE.md | No — conversation context | Project facts; team via git |
| Output style | Response instructions | Role/tone/format persona |
| Preset + `append` | Yes | Coding agent + session extras |
| Custom prompt | Replaces entirely | Different product surface |

Compose: persistent output style or CLAUDE.md for long-lived behavior; `append`
for session-specific focus without editing saved files.

## Related

| Topic | Where |
|---|---|
| settingSources / memory / rules / skills | [claude-code-features.md](claude-code-features.md) |
| Sessions resume/continue | [sessions.md](sessions.md) |
| Subagent prompts | [subagents.md](subagents.md) |
| Permissions | [user-input.md](user-input.md) |

## Source

Plain-English digest of the Agent SDK guide “Modifying system prompts”
(`code.claude.com/docs/en/agent-sdk/modifying-system-prompts`). Option names use
TypeScript and Python forms where they differ.
