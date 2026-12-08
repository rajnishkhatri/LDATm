# Recovery: result subtypes, resume, idempotency

Step 4 of `cas-build`. Every agent run ends with a result message, and its
`subtype` is the primary way to tell how it ended
(mirror:agent-loop.md#handle-the-result). Citations point into
`{{sdk_docs_mirror}}`.

## Branch on every subtype (G3)

The result type has exactly these subtypes (mirror:typescript.md#sdkresultmessage):

| Subtype | What happened | `result` present? | What the app should do |
|---|---|---|---|
| `success` | The loop finished normally | Yes | Still check `is_error` and `stop_reason` (a refusal ends with `stop_reason === "refusal"`). For structured output, also check `structured_output` (io-state.md §3) |
| `error_max_turns` | Hit `maxTurns` before finishing | No | Resume with a higher cap if the brief allows, or escalate. Don't silently retry from scratch |
| `error_max_budget_usd` | Hit `maxBudgetUsd` before finishing | No | Stop and report spend. In a streaming session the budget keeps accumulating, so later messages end the same way |
| `error_during_execution` | An error interrupted the loop, for example a cancelled request or a session crash | No | Log `errors`; after a crash the cost fields may be zeroed and the process exits; resume from the persisted `session_id` if the work matters |
| `error_max_structured_output_retries` | No valid structured output within the retry limit | No | Decide explicitly per step: simplify the schema, retry once, or escalate (io-state.md §3) |

All subtypes carry `total_cost_usd`, `usage`, `num_turns` and `session_id`, so
cost tracking and resume work after errors too
(mirror:agent-loop.md#handle-the-result).

```typescript
import type { SDKResultMessage } from "@anthropic-ai/claude-agent-sdk";

export function handleResult(message: SDKResultMessage, store: RunStore): Outcome {
  store.saveSession(message.session_id, message.total_cost_usd);   // persist first, always
  switch (message.subtype) {
    case "success":
      if (message.is_error) return { kind: "failed", reason: "error on final request" };
      if (message.stop_reason === "refusal") return { kind: "refused" };
      return { kind: "done", text: message.result };
    case "error_max_turns":
      return { kind: "resumable", reason: "turn cap", sessionId: message.session_id };
    case "error_max_budget_usd":
      return { kind: "stopped", reason: "budget cap", spentUsd: message.total_cost_usd };
    case "error_during_execution":
      return { kind: "failed", reason: message.errors?.join("; ") ?? "execution error", sessionId: message.session_id };
    case "error_max_structured_output_retries":
      return { kind: "failed", reason: "no valid structured output" };
    default: {
      const unhandled: never = message;   // compile error if the SDK adds a subtype
      return { kind: "failed", reason: `unhandled result ${(unhandled as SDKResultMessage).subtype}` };
    }
  }
}
```

The `never` check turns a new subtype in a future SDK release into a type
error instead of a silent fall-through. Keep it.

## Errors that are thrown, not yielded

- A **single-shot** `query()` yields the error result, then throws. Wrap the
  loop in `try` and handle the result you already received; the throw is
  intentional (mirror:agent-loop.md#handle-the-result).
- In a **streaming-input** session the session stays alive after an error
  result (except after a crash), but the TypeScript loop throws when the last
  response ends in an error result
  (mirror:configuration.md#limit-turns-and-spend).
- A process or connection failure may yield **no** result message at all, so
  the `try`/`catch` must cope with a missing result.

```typescript
let last: SDKResultMessage | undefined;
try {
  for await (const message of query({ prompt, options })) {
    if (message.type === "system" && message.subtype === "init") store.saveSession(message.session_id, 0);
    if (message.type === "result") last = message;
  }
} catch (error) {
  if (!last) return { kind: "failed", reason: `no result: ${String(error)}` };
}
return last ? handleResult(last, store) : { kind: "failed", reason: "no result message" };
```

## Resume (when the loop shape needs it)

- Persist `session_id` on the first message that carries it and on every
  result (mirror:sessions.md#capture-the-session-id).
- Resume with `resume: <id>`. Typical reasons: following up, recovering from
  a cap with a higher limit, restarting the process
  (mirror:sessions.md#resume-by-id).
- Budgets don't carry over: `maxBudgetUsd` counts the call's own spend, and
  totals restored from a resumed session don't count (mirror:typescript.md#options).
  If the brief caps the whole job, set each call's `maxBudgetUsd` to what's left.
- Cost totals do carry over: a resumed call's `total_cost_usd` already includes
  the session's earlier spend, so read the latest result for the session total.
  Summing results across resumes double-counts; sum only independent calls
  (mirror:cost-tracking.md#accumulate-costs-across-multiple-calls).
- After a crash, cost totals on the final result may be zeroed; the mirror
  shows how to recover them (mirror:cost-tracking.md#recover-totals-after-a-session-crash).

## Idempotency: a loop can call a tool twice

The model may call a tool again after a timeout, after a resume, or because
it wasn't sure the first call worked. Plan for it:

- Set `idempotentHint` truthfully on every tool
  (mirror:custom-tools.md#add-tool-annotations).
- Make side-effecting tools idempotent: take an idempotency key (an order ID,
  a request ID) and return the earlier result if the key was already used.
- Where a side effect can't be made idempotent (sending an email, charging a
  card), make the tool check for an earlier effect first and say so in its
  result, and mark it `destructiveHint: true`. The approval policy for such
  tools belongs to `cas-guard`.

## Rewinding file changes

For agents that edit files, file checkpointing can restore earlier states
(mirror:file-checkpointing.md#how-checkpointing-works). Turn it on only when
the brief needs rewind; it is not a substitute for version control.

## Checklist for step 4

- [ ] One result handler, with a `case` for each of the five subtypes and a
      `never` default.
- [ ] `session_id` persisted before the subtype is handled.
- [ ] `try`/`catch` around the loop that copes with a thrown error and with a
      missing result.
- [ ] Every side-effecting tool is idempotent or checks for an earlier effect.
