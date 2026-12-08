---
type: overview
title: Stream Agent SDK responses in real-time
description: 'Plain-English guide to partial message streaming — StreamEvent / text deltas, tool-call streaming, message flow, cut-off streams, UI patterns, and structured-output limits.'
tags: [agent-sdk, overview, streaming-output]
---

# Stream Agent SDK responses in real-time

By default the Agent SDK yields a complete `AssistantMessage` for each
non-empty content block (text or tool call) **after** Claude finishes that
block. To get incremental updates as text and tool calls are generated, enable
**partial message streaming**.

This is **streaming output** (token/tool deltas). For sending multiple user
messages into one open session, see [streaming-input.md](streaming-input.md).

## Enable streaming output

Set `include_partial_messages` (Python) or `includePartialMessages`
(TypeScript) to `true`. The SDK then yields stream events **in addition to**
the usual `AssistantMessage` and `ResultMessage` objects.

Your handler should:

1. Distinguish stream events from other message types.
2. Read the raw `event` field and check its type.
3. For text UI, look for `content_block_delta` where `delta.type` is
   `text_delta` and append those chunks yourself (events are **not**
   pre-accumulated text).

Nested checks: stream wrapper → `content_block_delta` → `text_delta`.

## StreamEvent reference

| SDK | Type |
|---|---|
| **Python** | `StreamEvent` (from `claude_agent_sdk.types`) |
| **TypeScript** | `SDKPartialAssistantMessage` with `type: "stream_event"` |

Both wrap **raw Claude API** streaming events. Accumulate text deltas in your
app. `parent_tool_use_id` is always `None` / `null` on these events — stream
events are for the **main session only**; subagent token deltas are **not**
forwarded. Attribute subagent output via **complete** messages that carry
`parent_tool_use_id` (see [subagents.md](subagents.md)).

Claude Code sets `user_message_uuid` on the turn’s first non-ping stream event
(and again when the answered user message changes). The **Python**
`StreamEvent` does **not** expose that field.

Common API event types live in the Claude API streaming docs (`message_start`,
`content_block_start` / `delta` / `stop`, `message_delta`, `message_stop`,
etc.).

## Message flow

Claude Code emits an `AssistantMessage` as each non-empty content block
**completes**. A response with text plus a tool call yields **two**
`AssistantMessage`s — each carries only its own block; both share the same
message ID (`message.message.id` in TypeScript, `message.message_id` in
Python).

With partial messages on, each `AssistantMessage` arrives **before** that
block’s `content_block_stop`. Typical order mixes stream events with complete
blocks, then a `ResultMessage`.

Without partial messages you still get `SystemMessage` (init),
`AssistantMessage` (complete blocks), `ResultMessage`, and compact-boundary
notices (`SDKCompactBoundaryMessage` in TS; `SystemMessage` subtype
`"compact_boundary"` in Python) — but **no** stream events. See
[agent-loop.md](agent-loop.md).

## Handle a stream that’s cut off

If a stream is cut mid-message, you still receive that message’s
`message_stop` before the turn ends (interrupted turn, dropped connection, or
fallback to a non-streaming request).

| Event | On a cut stream |
|---|---|
| `content_block_stop` | Arrives for the open block **unless** it is a tool call. If `message_stop` arrives while a tool-call block is still open, treat that call’s input as **incomplete** |
| `message_delta` | Arrives when you **interrupt** the turn; may be **missing** after a drop or non-streaming fallback — don’t wait for it on a cut message |

Before Claude Code **v2.1.290**, a cut stream could end the turn **without**
`message_stop`, so a UI driven only by stream events could stay “in progress.”
TypeScript Agent SDK bundles that CLI from **v0.3.290**; Python from
**v0.2.164**. If a reply sticks as in-progress after the turn ends, upgrade
the SDK.

## Stream tool calls

Tool calls stream incrementally too:

| Event | Meaning |
|---|---|
| `content_block_start` | Tool begins |
| `content_block_delta` + `input_json_delta` | JSON input chunks |
| `content_block_stop` | Tool call complete |

Accumulate `input_json_delta` chunks to show or validate partial tool input.

## Build a streaming UI

Combine text and tool streaming: keep an `in_tool` (or similar) flag so you can
show status like `[Using Read...]` while a tool runs, stream text when not in
a tool, and show a “done” cue when the tool block stops. Useful for chat UIs
during multi-step agent work.

## Known limitations

- **Structured output:** with partial messages on, JSON streams as unvalidated
  `input_json_delta` on the StructuredOutput tool call; only the validated
  value lands on `ResultMessage.structured_output`. See
  [structured-outputs.md](structured-outputs.md).

## Related

| Topic | Where |
|---|---|
| Multi-message input, images, `interrupt()` | [streaming-input.md](streaming-input.md) |
| Typed JSON / Zod / Pydantic schemas | [structured-outputs.md](structured-outputs.md) |
| Turns, message types, results | [agent-loop.md](agent-loop.md) |
| Tool permissions / HITL | [user-input.md](user-input.md) |
| Subagent message attribution | [sessions.md](sessions.md) |

## Source

Plain-English digest of the Agent SDK guide “Stream responses in real-time”
(`code.claude.com/docs/en/agent-sdk/` streaming-output page). Option names use
TypeScript and Python forms where they differ.
