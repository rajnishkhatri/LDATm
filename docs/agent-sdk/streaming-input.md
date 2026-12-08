---
type: overview
title: Send messages to a running Agent SDK session
description: 'Plain-English guide to streaming input — multi-message sessions, images, reading each result, interrupts, and when to use streaming vs single-shot query().'
tags: [agent-sdk, overview, streaming-input]
---

# Send messages to a running Agent SDK session

**Streaming input** keeps one Agent SDK session open so your app can send more
than one message while it runs. You can attach images, interrupt a response to
redirect Claude, and change model or permission mode mid-session. Choose it for
a conversation with Claude (chat UI, long interactive loop).

A **single-shot** call passes one prompt string to `query()`. The call ends
after Claude answers. That fits one task (for example a serverless function).
To follow up after single-shot ends, start a new call that **resumes** the
session — see [sessions.md](sessions.md).

| Need | Use |
|---|---|
| One prompt, one answer | Single-shot `query(prompt: string)` |
| Several user messages in one open session | Streaming input |
| Attach images on a follow-up | Streaming input |
| Stop mid-response and redirect | Streaming input + `interrupt()` |
| Switch model / permission mode while running | Streaming input + mid-session config APIs |

## Send more than one message

**TypeScript.** Write an async generator that yields `SDKUserMessage` objects
and pass it as the `prompt` of `query()`. Have the generator wait between
yields for the next message from your user.

**Python.** Open a `ClaudeSDKClient` and pass each message to `client.query()`.
Pass a string for text. To attach an image, pass an async generator that yields
user message dicts.

To have Claude answer each message in its **own** response, wait for the
previous response’s **result** before sending the next:

| SDK | How to wait |
|---|---|
| **TypeScript** | Generator awaits a promise; resolve it in your `for await` loop over `query()` when the result message arrives |
| **Python** | Call `client.query()` with the next message after your `receive_response()` loop ends |

A message you send **during tool calls** reaches Claude after those tool calls
finish. Claude then answers it and your earlier message in **one** response. If
the turn ends first, Claude starts a new turn for it. See turns and budget in
[agent-loop.md](agent-loop.md).

## Send a follow-up with an image

Typical pattern: send a text question, then a follow-up whose content includes
an image (for example a local PNG), and print Claude’s response to each. Expect
result subtypes such as `success` for each finished response. If Claude did not
see the image, check the Agent SDK troubleshooting note for “Image could not be
processed.”

## Feed messages from a chat UI (TypeScript)

Drive the prompt generator through a queue:

| Helper | Role |
|---|---|
| `pushMessage()` | Input handler calls this for each user message |
| `closeInput()` | Handler calls this when the user closes the chat |
| `userMessages()` | Async generator passed as `prompt` to `query()` |

`pushMessage()` appends to an array; the generator reads from it. When the
array is empty, the generator waits until a message arrives or the chat
closes. Messages pushed during a response can share one response. To choose
when Claude reads a message pushed mid-response, set the message’s `priority`
field on `SDKUserMessage`.

## Read each response

Claude ends each response with a **result** message.

| SDK | How you read |
|---|---|
| **TypeScript** | `for await` over `query()` yields each response’s messages in order. The loop ends after the last response’s result, once your generator has returned. Set a `uuid` on each outbound message and read the result’s `user_message_uuids` to match answers to prompts |
| **Python** | Start a `receive_response()` loop per response — each loop stops after the next `ResultMessage`. The client keeps conversation context across messages |

The result’s `subtype` reports how the response ended (`success`,
`error_during_execution`, and others — see [agent-loop.md](agent-loop.md)).

If the **last** response is an error result:

| SDK | Behavior |
|---|---|
| **TypeScript** | The loop yields that result then **throws**. Wrap in `try`/`catch`. To keep going, start a new `query()` that resumes the session. While the generator still has messages, an error result for an **earlier** response does not throw |
| **Python** | `receive_response()` on `ClaudeSDKClient` yields the error result **without** raising |

## Interrupt Claude’s response

To stop a response partway and keep the session open, call `interrupt()` on the
object that runs the session:

| SDK | How |
|---|---|
| **TypeScript** | Pass an async generator as `prompt`, keep the `Query` object from `query()`, call `interrupt()` on it |
| **Python** | Call `interrupt()` on `ClaudeSDKClient`. If a `receive_response()` loop is reading, that loop ends at the interrupted response’s `ResultMessage`. Send the next message after that result |

When you interrupt during a response, that response ends with
`error_during_execution`. Messages you sent before the interrupt that Claude
had **not** read yet still reach Claude once the interrupted response ends.

Example shape: ask for a long essay → `interrupt()` after a few seconds → send
a second message on the same session after the interrupted result. Expect
Response 1 → `error_during_execution`, Response 2 → `success`.

For interrupt vs pending `canUseTool` / hooks, see
[claude-code-features.md](claude-code-features.md) (slow tools / streaming) and
[user-input.md](user-input.md).

## Related

| Topic | Where |
|---|---|
| Stream tokens / tool calls as they happen | [streaming-output.md](streaming-output.md) |
| Permission prompts and `AskUserQuestion` | [user-input.md](user-input.md); [claude-code-features.md](claude-code-features.md) |
| Mid-session model / permission mode | Official configuration guide; TS `Query` / Python `ClaudeSDKClient` |
| Resume, continue, fork after a call ends | [sessions.md](sessions.md) |
| External transcript mirror | [session-store.md](session-store.md) |

## Source

Plain-English digest of the Agent SDK guide “Send messages to a running agent”
(`code.claude.com/docs/en/agent-sdk/streaming-vs-single-mode` and related
pages). Option names use TypeScript and Python forms where they differ.
