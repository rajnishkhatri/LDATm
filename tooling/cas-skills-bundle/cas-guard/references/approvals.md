# Approvals: when a person decides, and how

Read this in step 5.

## Contents
1. What deserves an approval
2. Which mechanism
3. `canUseTool`
4. `always_ask` for a custom tool
5. `defer`: approvals that outlive the process
6. Things that silently break approvals
7. The approval store and the tool handler

## 1. What deserves an approval

Ask a person only before actions that are **irreversible or visible outside
the app**: sending a message, paying, deleting data, publishing, changing
another system.

Routine calls should be allowed or denied by policy. An approval prompt that
fires all the time gets approved without being read, and then it protects
nothing. This rule is this workspace's method (the family's design notes cite
approval-fatigue evidence), not an SDK rule. Say that when you apply it.

For every approval row, the table states three things:
- what the person sees: the full input, not a summary written by the model;
- what they can decide: allow, allow with changes, or deny with a reason;
- what happens if nobody answers: deny after a timeout, or defer.

**What the person sees must be exactly what runs.** Show every field of the
input, every recipient and the whole body. If the channel can't show all of
it (a Slack block's length limit, a terminal), don't truncate: refuse to post
the request and deny the call with a reason that says why. Escape every field
for the channel's markup, not only the body: a subject with a newline or
markup can change what the approver thinks they're approving.

**Terminal prompts:** accept `y` and `yes` (case-insensitive) and treat
everything else as no; deny when there is no terminal; and put a deadline on
the question that denies when it passes. A prompt with no deadline pins the
process inside the callback.

## 2. Which mechanism

| Situation | Mechanism | Mode |
|---|---|---|
| A person is present while the agent runs (a UI, a terminal) | `canUseTool` | `default` |
| A custom tool must always be approved, whatever the allow rules say | `permission_policy: "always_ask"` + `destructiveHint: true` + `canUseTool` | `default` |
| The answer may take hours (Slack, email, a reviewer) | `PreToolUse` hook returning `defer`, then resume | `default`, or `dontAsk` if the hook alone approves (below) |
| Notify someone that an approval is waiting | `PermissionRequest` hook (mirror:user-input.md#detect-when-claude-needs-input) | any |
| No person at all | Not an approval: decide `allow` or `deny` in the policy | `dontAsk` |

**Approvals and `dontAsk`.** The mode decides by where the approval lives
(mirror:permissions.md#dont-ask-mode-dontask):
- `canUseTool`, an ask rule, or an `always_ask` tool: **denied** in `dontAsk`.
  The callback is never called. Use `default`.
- A `PreToolUse` hook that returns `allow` after the person says yes: **runs**
  in `dontAsk`. The mirror lists "a hook" among the approvals that run as
  normal in that mode. A `defer` gate is this case too, once it returns
  `allow` on resume.
- Still denied after a hook `allow`, in `dontAsk`: a tool marked
  `always_ask`, a recognized critical-path removal, a network-path read. A
  hook `allow` also doesn't skip deny and ask rules, so a matching ask rule
  sends the call to the callback, and `dontAsk` denies it
  (mirror:permissions.md#how-permissions-are-evaluated).

So a hook-only approval can run under `dontAsk`, which denies everything
else and suits a headless worker. Don't combine it with `always_ask` on the
same tool: pick one. `always_ask` plus `destructiveHint` needs `default` and a
callback; a hook gate in `dontAsk` needs neither. The guard checker flags the
combination (GR-9) and a settings ask rule under `dontAsk` (GR-10).

**Which of the two designs.** Both are correct; they fail differently.

| | Two layers: `always_ask` + ask rule + `canUseTool`, mode `default` | Hook only: `PreToolUse` gate returns `allow`, mode `dontAsk` |
|---|---|---|
| An allow rule added later for the tool | Can't approve it: `always_ask` beats allow rules | Approves it without the gate's say only if the gate is missing or its matcher is wrong |
| Other tools | Need `tools` narrowed, because `default` lets the no-approval calls run (reads, read-only Bash, `Agent`) | Denied unless pre-approved |
| Works with `defer` | No: `canUseTool` must answer while the process waits | Yes |
| Breaks if | Someone switches the mode to `dontAsk` (every approval then denied) | Someone adds `always_ask` or an ask rule (every approval then denied) |

Default to **two layers** when the decision comes back while the process
waits (a store lookup, a person at a terminal): an allow rule is then never
enough on its own. Use **hook only** when you need `defer`, and compensate:
the handler re-checks the approval (section 7), the store is outside the
agent's reach, and no allow rule names the tool. Whichever you pick, make the
trap loud: assert the mode at startup (`if (options.permissionMode !==
"default") throw …`) for the first, or keep the GR-9/GR-10 checks clean for
the second. Write the choice and the rejected design in the policy table,
describing the rejected one as it really is.

With `permissionPrompts: 'none'`, your callback isn't called either; only a
`PermissionRequest` hook can still decide
(mirror:permissions.md#how-permissions-are-evaluated).

## 3. `canUseTool`

The callback receives the tool name, its input, and `{ signal, suggestions }`.
It returns allow or deny (mirror:user-input.md#handle-tool-approval-requests,
mirror:typescript.md#canusetool):

```typescript
import type { CanUseTool } from "@anthropic-ai/claude-agent-sdk";

// askPerson is your UI; it must honor the AbortSignal and time out.
declare function askPerson(q: { tool: string; input: unknown; signal: AbortSignal }): Promise<
  { decision: "allow"; edited?: Record<string, unknown> } | { decision: "deny"; reason: string }
>;

export const approve: CanUseTool = async (toolName, input, { signal }) => {
  const answer = await askPerson({ tool: toolName, input, signal });
  if (answer.decision === "allow") {
    return { behavior: "allow", updatedInput: answer.edited ?? input };
  }
  return { behavior: "deny", message: `A person declined: ${answer.reason}` };
};
```

- Show the person the **whole input**. For Bash that means the command; for a
  send tool, every recipient and the body.
- A deny `message` goes to Claude, which may adjust. Make it say what to do
  instead.
- **"Always allow" persists.** Echoing a `localSettings` suggestion in
  `updatedPermissions` writes a rule to `.claude/settings.local.json`
  (mirror:user-input.md#respond-to-tool-requests). Offer it only if the policy
  table says so. Skip it for requests carrying `suppressAlwaysAllowRule`
  (v0.3.268).
- `AskUserQuestion` also arrives here. It isn't available in subagents
  (mirror:user-input.md#limitations).

## 4. `always_ask` for a custom tool

From the mirror's example (mirror:typescript.md#mcpservertoolpolicy). The list
needs SDK v0.3.301 and Claude Code v2.1.301; an older Claude Code ignores it.

```typescript
import { tool, createSdkMcpServer } from "@anthropic-ai/claude-agent-sdk";
import { z } from "zod";

const sendEmail = tool(
  "send_email",
  "Send an email",
  { to: z.array(z.string()), subject: z.string(), body: z.string() },
  async (args) => {
    /* … */
    return { content: [{ type: "text", text: "sent" }] };
  },
  { annotations: { destructiveHint: true } },
);
const email = createSdkMcpServer({ name: "email", tools: [sendEmail] });

// options:
mcpServers: {
  email: { ...email, tools: [{ name: "send_email", permission_policy: "always_ask" as const }] },
},
canUseTool: approve,
```

- Set `destructiveHint: true` explicitly. For `always_ask` calls, Claude Code
  reads an unset hint as `false`, and in `auto` or `plan` mode a classifier
  may then approve the call itself
  (mirror:typescript.md#permission-modes-that-can-approve-an-always_ask-call).
- In `bypassPermissions` inside a cloud session (`CLAUDE_CODE_REMOTE=true`),
  `always_ask` calls are approved without the callback. One more reason not
  to use that mode.
- **Below the gate**, there's no per-tool policy:
  - don't pre-approve the tool;
  - keep the session in `default` mode, so a call that needs approval reaches
    `canUseTool`;
  - add a guard that narrows its arguments.

  Say that this is weaker: any allow rule that matches the tool skips the
  callback.

## 5. `defer`: approvals that outlive the process

A `canUseTool` promise can stay pending indefinitely, which pins the process.
When the person may take longer than the process can wait, return `defer`
from a `PreToolUse` hook instead
(mirror:user-input.md, intro; mirror:hooks.md#outputs):

```typescript
import type { HookCallback } from "@anthropic-ai/claude-agent-sdk";

export const deferSend: HookCallback = async (input) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  return { hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "defer" } };
};
// { matcher: "mcp__email__send_email", hooks: [deferSend], onFailure: "block" }
```

What the mirror says happens:
- The turn ends with a result whose `stop_reason` is `"tool_deferred"`.
- `deferred_tool_use` carries the pending call's `id`, `name` and `input`.
- You surface it in your own UI, then **resume with the same `session_id`**
  (mirror:typescript.md#sdkresultmessage).

So the app must:
1. persist `session_id` and `deferred_tool_use` before the process exits;
2. show the person `deferred_tool_use.input` in full;
3. on their answer, resume the session.

**The full round trip** (how the hook learns the answer on resume) is on the
upstream hooks page, "Defer a tool call for later". That page isn't in this
mirror. Before writing the resume half, read it (`{{sdk_docs_index_url}}`
lists it) or refresh the mirror. **Don't guess the handshake.** Until then,
mark the policy row "resume step unverified against the mirror".

Don't pair `updatedInput` with `defer`: the modified input is dropped
(mirror:hooks.md#modified-input-not-applied).

Three more things the `defer` design must handle:
- **The resume is the step that sends.** Calling the gate with "approved"
  proves the decision, not that the resumed session runs the call. Until one
  resume has been run end to end, the row's status is provisional (SKILL.md
  step 7).
- **One deferred call per turn.** The upstream page says `defer` only takes
  effect when the turn makes a single tool call; otherwise the call goes on
  through the permission flow (denied under `dontAsk`, which is safe, but no
  one is asked). Asking the model in the prompt to send alone is a request,
  not a mechanism; record it as a Gap. This fact is upstream, not in the
  mirror.
- **Keep the approval channel's secrets out of the agent process.** The `env`
  option replaces the subprocess environment, and it defaults to
  `process.env` (mirror:typescript.md#options). A worker that holds a Slack
  token or a signing secret passes it to the agent unless `env` strips it.
  Pass an explicit environment without them.

## 6. Things that silently break approvals

| Symptom | Cause | Source |
|---|---|---|
| The callback never runs | `dontAsk`, `permissionPrompts: 'none'`, or an allow rule / `acceptEdits` / `bypassPermissions` approved the call first | permissions.md#how-permissions-are-evaluated |
| The callback runs for some calls of a tool but not others | A scoped allow rule matches some calls; or the calls need no approval at all (reads in the working directories) | permissions.md#allow-and-deny-rules |
| A `CLAUDE_SDK_CAN_USE_TOOL_SHADOWED` warning at startup | `bypassPermissions`, or bare-name `allowedTools` entries next to `canUseTool` | permissions.md#how-permissions-are-evaluated |
| An approved tool keeps running without asking in later sessions | An "always allow" suggestion was persisted to local settings | user-input.md#respond-to-tool-requests |
| Subagents prompt over and over | Each one asks for its own calls; use rules or hooks they inherit | hooks.md#subagent-permission-prompts-multiplying |

## 7. The approval store and the tool handler

The store that records decisions is part of the guard. Four faults recur in
approval stores, and each one sends or loses an approval with every guard
above working:

1. **Every transition is one conditional write.** `pending → approved`,
   `pending → rejected`, `approved → sending → sent` each happen only if the
   record still has the status you read. A read, then a write of the whole
   record, lets two clicks both see `pending`, and lets a late write (saving a
   Slack message id, say) put `pending` back over a decision. Never write a
   whole record you read earlier; update only the fields you own, under the
   same condition. With a file store, a per-record lock or an exclusive
   create (`wx`) is the condition; with a database, `UPDATE … WHERE status = ?`.
2. **Claim before you send.** The handler moves the record to `sending`, and
   only the call that made that change sends. Then `sent`, or back to
   `approved` if the provider fails before accepting. A crash between claim
   and send leaves a `sending` record: report it as needing attention rather
   than retrying blindly, and never leave it looking like `pending`.
3. **The handler re-checks and fails closed.** The tool handler looks up the
   approval again before it acts, and turns any store error into an
   `isError` result instead of throwing. Then a missing hook, a wrong matcher
   or a later allow rule still can't send something nobody approved.
4. **The agent can't write the store.** Keep it outside every directory the
   agent's file tools or Bash can write, or deny writes to its path in a
   `PreToolUse` guard. Check every entry point in the same app: another
   `query()` with `Write` in its `cwd` can approve the next run's requests.

Match approvals on the exact input, through **one** normalizing function used
by the gate, the handler and the store (trim surrounding whitespace,
normalize line endings, sort object keys before hashing). Never fuzzy-match:
an approval for a near miss is not an approval.
