---
type: overview
title: Handle approvals and user input in the Agent SDK
description: 'Plain-English guide to canUseTool HITL — tool approval, AskUserQuestion, response shapes, defer+resume, and when to use streaming input or custom tools instead.'
tags: [agent-sdk, overview, user-input, hitl]
---

# Handle approvals and user input in the Agent SDK

While working, Claude sometimes needs to check in: permission before a
destructive tool, or a clarifying choice (which database, which approach). Your
app surfaces those requests and returns the user’s decision so the loop can
continue.

Claude asks for user input in **two** situations. Both go through
`canUseTool` / `can_use_tool`, which **pauses execution until you return** —
unlike a normal conversation turn where Claude finishes and waits for your next
message:

| Situation | What fires |
|---|---|
| Tool needs approval | Claude calls a tool the permission flow has not already allowed or denied (e.g. `Bash`, `Write`) |
| Clarifying questions | Claude calls `AskUserQuestion` |

For clarifying questions, **Claude** generates the questions and options. You
present them and return selections. You **cannot** inject your own questions
into this flow — ask those in your app logic separately.

The callback may stay pending indefinitely. If the human may take longer than
your process should stay up, use a `PreToolUse` hook that returns
`permissionDecision: "defer"` instead of blocking in `canUseTool`, then exit
and [resume](sessions.md) from the persisted session. See also slow tools in
[claude-code-features.md](claude-code-features.md).

## Detect when Claude needs input

Pass `canUseTool` / `can_use_tool` in query options. It receives the tool name
and input.

1. **Tool approval** — check `tool_name` / `toolName` (e.g. `"Bash"`, `"Write"`).
2. **Clarifying question** — `toolName === "AskUserQuestion"`. If you restrict
   `tools`, **include** `AskUserQuestion` or Claude cannot ask.

An earlier permission step can allow or deny **before** your callback (deny
rules, permission mode, allow rules). Calls that never reach the callback (e.g.
reads inside the working directory) need a **`PreToolUse`** hook to inspect,
allow, deny, or modify. Use a **`PermissionRequest`** hook for external
notifications (Slack, email, push) while Claude waits.

In `dontAsk` mode (and some other configs), Claude Code may **not** call
`canUseTool` — see the official permissions evaluation order.

## Handle tool approval requests

Callback arguments: tool name, tool-specific `input`, and context (`signal` /
suggestions in TypeScript). Show the request to the user, then return allow or
deny. A minimal terminal flow can treat anything other than `y` as denial; a
richer UI can edit input, give feedback, or redirect Claude entirely.

### Respond to tool requests

| Response | Effect |
|---|---|
| **Approve** | Tool runs with Claude’s input unchanged (`updatedInput` / `updated_input` pass-through). Before v2.1.207, omiting `updatedInput` on allow could fail validation |
| **Approve with changes** | Return modified input (sanitize paths, add constraints) |
| **Approve and remember** | Echo a suggested permission rule so matching calls skip the prompt next time |
| **Reject** | Block; include a `message` Claude can see and adapt to |
| **Suggest alternative** | Block but steer Claude toward what the user wants |
| **Redirect entirely** | Use [streaming input](streaming-input.md) to send a completely new instruction |

## Handle clarifying questions (`AskUserQuestion`)

When Claude needs direction among multiple valid approaches, it calls
`AskUserQuestion`. Especially common in **`plan` mode** (explore → ask → plan).

### Steps

1. Pass `canUseTool` (and include `AskUserQuestion` in any restricted `tools`
   list).
2. Route when `toolName === "AskUserQuestion"`.
3. Parse `questions[]`: each has `question`, `header`, `options` (`label`,
   `description`, optional `preview`), and `multiSelect`.
4. Present in your UI (terminal, web form, mobile dialog).
5. Return `behavior: "allow"` with `updatedInput` / `updated_input` containing
   the original `questions` plus `answers`.

### Question format

| Field | Description |
|---|---|
| `question` | Full question text to display |
| `header` | Short label (max 12 characters) |
| `options` | 2–4 choices: `label`, `description`; TS may include `preview` |
| `multiSelect` | If true, user may pick multiple options |

**Option previews (TypeScript).** Set
`toolConfig.askUserQuestion.previewFormat` to `"markdown"` or `"html"` so
options may include a visual `preview`. Unset → no previews. Claude adds
previews when comparison helps (layouts, colors) and omits them for yes/no or
text-only choices. Check for `undefined` before rendering.

### Response format

| Field | Description |
|---|---|
| `questions` | Pass through the original array (required) |
| `answers` | Map each `question` text → selected option `label` |
| `response` | Optional freeform reply instead of structured answers |

- Multi-select: array of labels, or join with `", "`.
- Per-question free text / **Other**: put the user’s text in
  `answers[question]` — **not** the word `"Other"`.
- Top-level `response`: only when the user dismisses the card and types a
  general reply; Claude then sees `"The user responded: …"` instead of the
  per-question list.

### Limits

- **Subagents:** `AskUserQuestion` is **not** available in Agent-tool
  subagents — see [subagents.md](subagents.md).
- **Per call:** 1–4 questions, each with 2–4 options.

## Other ways to get user input

`canUseTool` + `AskUserQuestion` cover most approval and clarification cases.

| Need | Prefer |
|---|---|
| Interrupt mid-task, add context without waiting to be asked, chat during a long run | [Streaming input](streaming-input.md) |
| Forms, wizards, ticketing/approval platforms, domain-specific UIs beyond multiple choice | **Custom tools** (more work, full control) |

## Related

| Topic | Where |
|---|---|
| Permission modes and allow/deny rules | Official permissions guide; [agent-loop.md](agent-loop.md) |
| MCP tools (`mcp__…` names, `allowedTools`) | [mcp.md](mcp.md) |
| `PreToolUse` / `PermissionRequest` hooks | [claude-code-features.md](claude-code-features.md) |
| Multi-message chat and `interrupt()` | [streaming-input.md](streaming-input.md) |
| Subagent AskUserQuestion limits | [sessions.md](sessions.md) |
| Full `canUseTool` types | TypeScript / Python SDK references |

## Source

Plain-English digest of the Agent SDK guide “Handle approvals and user input”
(`code.claude.com/docs/en/agent-sdk/user-input`). Option names use TypeScript
and Python forms where they differ.
