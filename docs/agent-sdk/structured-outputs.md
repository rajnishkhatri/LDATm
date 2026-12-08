---
type: overview
title: Get structured output from Agent SDK agents
description: 'Plain-English guide to Agent SDK structured outputs — JSON Schema / Zod / Pydantic, StructuredOutput tool calls, validation retries, error handling, and tips.'
tags: [agent-sdk, overview, structured-outputs]
---

# Get structured output from Agent SDK agents

**Structured outputs** define the exact shape of data you want back from an
agent. The agent can use any tools it needs; you still get **validated JSON**
matching your schema at the end. Define a JSON Schema (or Zod / Pydantic), pass
it on `query()`, and the SDK validates the result — re-prompting on mismatch.
If validation never succeeds within the retry limit, you get an **error**
instead of structured data.

Agents default to free-form text (fine for chat). Structured outputs give typed
data you can pass to app logic, a database, or UI — for example a recipe search
that returns fields you bind directly, instead of parsing prose.

## Quick start

Pass a schema via `outputFormat` (TypeScript) or `output_format` (Python). When
the agent finishes, the **result** message includes `structured_output` with
validated data matching your schema.

```text
outputFormat / output_format:
  type: "json_schema"
  schema: <JSON Schema object>
```

Example task shape: research a company → return name, year founded,
headquarters as structured fields.

## Type-safe schemas (Zod / Pydantic)

Prefer Zod (TypeScript) or Pydantic (Python) over hand-written JSON Schema:
they generate the schema and parse into a typed object (autocomplete, type
checks). Example: a `FeaturePlan` with summary, steps (each with complexity),
and risks — then use `plan.summary` / `plan.steps` with full typing.

The SDK validates against **JSON Schema draft-07**. Schemas that declare a
newer draft are rejected. Zod defaults to draft 2020-12 — pass
`target: "draft-7"` when converting (`z.toJSONSchema(schema, { target: "draft-7" })`).
Pydantic: `.model_json_schema()`.

## Output format configuration

| Field | Value |
|---|---|
| `type` | `"json_schema"` |
| `schema` | JSON Schema object (from Zod / Pydantic or hand-written) |

Supported features include basic types (`object`, `array`, `string`, `number`,
`boolean`, `null`), `enum`, `const`, `required`, nested objects, and `$ref`.
See the Claude API structured-outputs page for the full limitation list.

| Behavior | Detail |
|---|---|
| Invalid schema at startup | Run **fails** with an error naming the problem. Before **v2.1.205**, invalid schemas were **silently ignored** and the agent returned unstructured text |
| `format` keyword (e.g. `"email"`) | Accepted as an **annotation only** — **not** enforced by the SDK validator. Before **v2.1.205**, any schema containing `format` was treated as **invalid** |

## Multi-step example (TODO tracking)

Structured output works after multi-turn tool use: e.g. Grep for `TODO`s, Bash
for `git blame`, then one structured response. Mark fields like `author` /
`date` **optional** when blame may be missing — the agent fills what it can
and omits the rest.

## Recognize the `StructuredOutput` tool call

When `outputFormat` / `output_format` is set, the message stream includes a
tool named **`StructuredOutput`** that you did **not** define. Claude Code
adds it; the agent calls it to return its answer. The system **init** message
lists it in `tools`. Each attempt is typically:

1. A `tool_use` block named `StructuredOutput` whose **input** is the object
   the agent produced for your schema.
2. A `tool_result` reading `Structured output provided successfully` — or
   `is_error: true` on mismatch, after which the agent may call
   `StructuredOutput` **again** (several calls per query are normal).

**Read validated data from `structured_output` on the result message**, not
from a `tool_use` block. If your UI logs tool calls, **skip** ones named
`StructuredOutput` so the mechanism does not look like a user-chosen step.
`tool_result` has no tool name — match `tool_use_id` to skipped call `id`s.

With [partial streaming](streaming-output.md) enabled, schema JSON can appear
as unvalidated `input_json_delta` chunks on that tool call; only the validated
value lands on `ResultMessage.structured_output`.

## Error handling

Generation can fail when the schema is too complex, the task is ambiguous, or
retries are exhausted fixing validation errors. It can also fail **without** a
validation miss: a **model fallback** can retract an already-completed output
mid-stream; if nothing replaces it, the run ends with the same class of error.
Inspect the error result’s **`errors`** list to tell those causes apart before
debugging the schema.

A `success` **subtype** alone is not enough. Treat the run as a failure when:

| Check | Meaning |
|---|---|
| `is_error` is true on the result | e.g. final API error or refusal — **do not** use `structured_output` on that result |
| `structured_output` is absent | See official troubleshooting: “structured_output is None but the result says success” |

### Tips to avoid errors

- **Keep schemas focused** — deep nests with many required fields are harder;
  start simple, add complexity later.
- **Match schema to task** — if some info may be missing, make those fields
  optional.
- **Use clear prompts** — ambiguous asks make valid output harder.

## Related

| Topic | Where |
|---|---|
| Partial streaming + StructuredOutput deltas | [streaming-output.md](streaming-output.md) |
| Agent loop / result messages | [agent-loop.md](agent-loop.md) |
| Custom tools before returning structured data | Official custom-tools guide |
| API structured outputs (no agent tools) | Claude API structured-outputs docs |
| JSON Schema language | json-schema.org |

## Source

Plain-English digest of the Agent SDK guide “Get structured output from agents”
(`code.claude.com/docs/en/agent-sdk/structured-outputs`). Option names use
TypeScript and Python forms where they differ.
