# I/O and state: streaming, structured step contracts, sessions

Step 3 of `cas-build`. Which parts apply depends on the brief's **loop shape**
and **topology**. Citations point into `{{sdk_docs_mirror}}`.

| Brief says | Do this | Section |
|---|---|---|
| A UI shows text as it's generated | `includePartialMessages: true` and render `stream_event` text deltas | §1 |
| Loop shape: streaming-input session | Prompt is an `AsyncIterable<SDKUserMessage>` | §2 |
| Topology: code-orchestrated pipeline | A Zod schema at every step boundary, through `outputFormat` | §3 |
| Loop shape: long-running with resume | Persist `session_id`; resume by ID | §4 |

## 1. Streaming output to a UI

Set `includePartialMessages: true` in the options module. The SDK then also
yields `stream_event` messages carrying raw API events. Render text from
`content_block_delta` events whose `delta.type` is `text_delta`
(mirror:streaming-output.md#enable-streaming-output):

```typescript
for await (const message of query({ prompt, options })) {
  if (message.type === "stream_event") {
    const event = message.event;
    if (event.type === "content_block_delta" && event.delta.type === "text_delta") {
      ui.appendText(event.delta.text);        // stream text as it arrives
    }
  } else if (message.type === "result") {
    handleResult(message);                     // recovery.md
  }
}
```

For tool-progress indicators ("Using Read..."), follow the mirror's UI pattern
(mirror:streaming-output.md#build-a-streaming-ui), and read its known
limitations before promising anything to users
(mirror:streaming-output.md#known-limitations). Keep rendering out of the
options module: the module sets the flag; the message loop renders.

## 2. Streaming input (a session that receives more than one message)

Pass an `AsyncIterable<SDKUserMessage>` as `prompt`. A queue that the UI
pushes into and a generator that yields from it is the mirror's pattern
(mirror:streaming-vs-single-mode.md#feed-messages-from-a-chat-interface-in-typescript):

```typescript
import type { SDKUserMessage } from "@anthropic-ai/claude-agent-sdk";

const pending: string[] = [];
let wake: (() => void) | null = null;
let closed = false;

export function pushMessage(text: string) { pending.push(text); wake?.(); }
export function closeInput() { closed = true; wake?.(); }

async function* userMessages(): AsyncGenerator<SDKUserMessage> {
  while (true) {
    const text = pending.shift();
    if (text !== undefined) {
      yield { type: "user", message: { role: "user", content: text }, parent_tool_use_id: null };
    } else if (closed) {
      return;
    } else {
      await new Promise<void>((resolve) => (wake = resolve));
      wake = null;
    }
  }
}

const q = query({ prompt: userMessages(), options });
```

Don't cast a hand-rolled queue to `any` to get past the type checker: yield
real `SDKUserMessage` objects so the types guard the shape. Streaming input
is also what lets you interrupt a response
(mirror:streaming-vs-single-mode.md#interrupt-claudes-response).

Two behaviors to design for (mirror:configuration.md#limit-turns-and-spend):
- The session **stays alive** after a cap result, and the max-turns count
  starts over for the next message; the **budget accumulates** across
  messages.
- In TypeScript, the `for await` loop throws when the last response ends in an
  error result. Wrap it in `try` if the session must continue.

## 3. Structured outputs as step contracts (pipelines, G2)

In a code-orchestrated pipeline, each step's output is the next step's input.
Make every boundary a **Zod schema** passed through `outputFormat`, and parse
the result before the next step runs
(mirror:structured-outputs.md#type-safe-schemas-with-zod-and-pydantic):

```typescript
import { z } from "zod";

export const TriageResult = z.object({
  severity: z.enum(["low", "medium", "high"]),
  component: z.string(),
  summary: z.string(),
});
export type TriageResult = z.infer<typeof TriageResult>;

// The SDK validates JSON Schema draft-07; Zod 4 targets 2020-12 by default.
const triageSchema = z.toJSONSchema(TriageResult, { target: "draft-7" });

export async function triage(ticket: string): Promise<TriageResult> {
  const options = { /* ...harness keys */ outputFormat: { type: "json_schema", schema: triageSchema } } satisfies Options;
  for await (const message of query({ prompt: ticket, options })) {
    if (message.type !== "result") continue;
    switch (message.subtype) {
      case "success": {
        if (message.is_error || message.structured_output === undefined)
          throw new StepError("triage", "no usable structured output", message.session_id);
        const parsed = TriageResult.safeParse(message.structured_output);
        if (!parsed.success) throw new StepError("triage", parsed.error.message, message.session_id);
        return parsed.data;
      }
      case "error_max_structured_output_retries":
        // Every attempt failed validation (or a fallback retracted the output).
        // Decide explicitly: simplify the schema, retry the step once, or escalate.
        throw new StepError("triage", "structured output retries exhausted", message.session_id);
      default:
        throw new StepError("triage", message.subtype, message.session_id);   // recovery.md
    }
  }
  throw new StepError("triage", "no result message", undefined);
}
```

The mirror's failure rules (mirror:structured-outputs.md#error-handling):
- `error_max_structured_output_retries` means no valid output remained.
- A `success` subtype **alone** doesn't mean an answer: treat `is_error: true`
  or a missing `structured_output` as failure too.

`z.toJSONSchema` is a Zod 4 API. If the installed SDK's peer is Zod 3, use
that major's JSON Schema converter and keep the draft-07 target.

The mechanism is a tool: setting `outputFormat` adds a `StructuredOutput` tool
to the session, which the system init message lists in `tools`
(mirror:structured-outputs.md#recognize-the-structuredoutput-tool-call). Read
the data from `structured_output` on the result, not from the `tool_use`
block, and leave `StructuredOutput` calls out of any tool-call log or UI. The
mirror doesn't say how a restricted `tools` list interacts with it; if a step
sets `tools`, check the init message for `StructuredOutput` on the first run
and fail the step clearly if it's missing.

## 4. Sessions and state

| Need | Use | Mirror |
|---|---|---|
| One task, no follow-up | Nothing extra | mirror:sessions.md#choose-an-approach |
| Return to a specific past session (multi-user, after a restart, after a cap) | Capture `session_id`, pass it as `resume` | mirror:sessions.md#resume-by-id |
| Pick up the most recent session in this `cwd` | `continue: true` | mirror:sessions.md#continue-resume-and-fork |
| Try an alternative without losing the original | Fork (`forkSession: true` with `resume`) | mirror:sessions.md#continue-resume-and-fork |
| Nothing written to disk | `persistSession: false` | mirror:sessions.md#choose-an-approach |
| Resume on another host | A `sessionStore` adapter | mirror:session-storage.md#the-sessionstore-interface |

Capture the ID from the result message's `session_id`, which every result
carries, success or error; in TypeScript the init system message carries it
earlier (mirror:sessions.md#capture-the-session-id). Persist it **as soon as
you see it**, before handling the subtype, so a crash or a cap still leaves
something to resume.

Keep durable state outside the model: a progress file or database row the
agent updates, and the session ID next to it. A resumed agent should be able
to read where it was without replaying its whole history.

## 5. Task tracking

The task-tracking tools are on by default only on Claude Opus 4.7, Sonnet 4.6,
Haiku 4.5 and earlier models (SDK v0.3.268 and later). On any other model,
including IDs Claude Code doesn't recognize, the session has none of them until
you opt in: name one in `allowedTools`, list them in `tools`, or set
`CLAUDE_CODE_ENABLE_TODO_TOOLS=1` in `env` (spread `...process.env`, since
`env` replaces the subprocess environment). Where they're available, the four
Task tools are the default and `TodoWrite` replaces them only when you set
`CLAUDE_CODE_ENABLE_TASKS=0` (mirror:todo-tracking.md#model-availability).
Render the Task tools in a UI; don't build new code around `TodoWrite`
(anti-pattern AP-5).
