---
type: plan
title: 'Permission policy: arm C ask tool and defer path (intent binding)'
description: >-
  The cas-guard step 2 policy table for the Author app's seventh tool,
  mcp__ldatm__ask, its PreToolUse defer gate, the paused exit and the resume,
  and the review that stays outside the agent. Changes to the approved AA43
  table only; every other row stands. Approved by the owner on 2026-12-09. No
  code exists yet.
tags: [sdd, plan, mobile-test-automation, ldatm, agent-sdk, author, permissions, human-in-the-loop]
---

# Permission policy: arm C's ask tool and defer path

**Approval:** approved by the owner on 2026-12-09, quoted in §5. This line is the record. Written 2026-12-09 for the spec [`../specs/ldatm-author-intent-binding.spec.md`](../specs/ldatm-author-intent-binding.spec.md) (SPEC-OK 2026-12-09; AC-IB4.6, AC-IB6.7, AC-IB10.2) and [ADR 0022](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) (Accepted 2026-12-09). Accepting the spec and the ADR did not approve this table; the separate approval in §5 did (task `IB21`). Arm C tasks `IB30`–`IB35` may now start once their other dependencies are done.

**Status: provisional** (`IB34`, 2026-12-09). The arm C code exists (`IB30`, `IB31`) and its exit checks pass (`IB34`, the block in §4), but no live defer-and-resume run has happened. On 2026-12-09 the owner replanned that run ("Split: SDK probe, then device"), because AC-AA11.4 forbids a fixture run an Appium session and every resume opens one: `IB35` is a probe of the SDK round trip and `IB36` one arm C run on the simulator. §4's "Live run" line is left as approved. **`IB20` done 2026-12-09:** the mirror now holds Claude Code's hooks page as `claude-code-hooks.md` (retrieved 2026-12-09, body byte-identical to upstream). Its "Defer a tool call for later" section documents the round trip, and the rows below cite it. These are vendor documentation, not a run on this app. Two points stay open until `IB35`:
- how the TypeScript `query()` resumes with no prompt;
- whether the resumed call reaches the gate as this design assumes.

**What the code would enforce, at its weakest row.** The model can call `mcp__ldatm__ask` freely, and each call pauses the run until a person answers on a served form. The handler returns only an answer bound to that form's one-time token for that exact input. The bar against a same-host process that writes the answer file itself is the one AC-H4.1 accepted (`CQ-H3`): raised, not cryptographic. The review is never a tool: the model can't see or make the decision.

Scope: `tooling/ldatm-app`, `@anthropic-ai/claude-agent-sdk` 0.3.337 installed (bundled Claude Code 2.1.337). `onFailure: "block"` needs v0.3.317 (`hooks.md#block-the-action-when-a-callback-fails`), so the installed version meets it. Mirror pages are under `docs/reference/claude-agent-sdk/`, retrieved 2026-12-08. The base is the approved AA43 table, [`ldatm-author-agent.permission-policy.md`](ldatm-author-agent.permission-policy.md). Its rows for the six existing tools, built-ins, subagents, sandbox, tool search, secrets, settings sources and host environment are unchanged and not repeated.

## 1. Inventory (cas-guard step 1)

- **New capability:** `mcp__ldatm__ask`. Input: `step_index`, trigger (T1–T5), proposal sentence, reason, proposed rows (candidate ids from one cited observe), optional binding phrase. Its handler spawns `author_observe_act.py ask-status` and reads; it writes nothing.
- **New process paths outside the model:** the runner's paused exit (on `stop_reason: "tool_deferred"` it calls `ask-open` and `pause`, and writes `pause-state.json`); `--resume` (calls `ask-status` and `resume`, then `query()` with `resume: <session_id>`); the review, after `finalize` returns `awaiting_review`, served and applied by the helper.
- **Rule sources:** unchanged. `settingSources: []`, `strictMcpConfig: true`, no plugins, no skills. Managed settings still load (AA43 row).
- **Untrusted channels:** unchanged (the subject app's page source through `observe`). New: the ask's proposal text is model output shaped by that channel, and it reaches a person.

## 2. Policy table (changes to AA43)

| Capability | Decision | Mechanism | Guarantee | Gap / note | Mirror |
|---|---|---|---|---|---|
| `mcp__ldatm__ask`: pause the run with a proposal; on resume, return the person's bound answer | human approves later | **Not** in `allowedTools`. A `PreToolUse` hook, `askDeferGate`, with matcher `mcp__ldatm__ask` and `onFailure: "block"`: `defer` when no answer is bound to this exact input, `allow` when one is. No `updatedInput`. `dontAsk` stays. | Runs only after the gate's `allow`, which requires a bound answer to this exact input; otherwise the turn ends `tool_deferred` | On resume, "the same tool call fires `PreToolUse` again", and the gate's `allow` lets it run. The upstream example also puts the answer in `updatedInput`; this design reads it in the handler instead. The resume must send **no prompt**: with a prompt, "Claude answers it without the tool's result and doesn't run the call". The mirror's only prompt-less resume shape is `prompt: ""` (file-checkpointing.md). Whether that counts as no prompt is **unverified until `IB35`** | claude-code-hooks.md#defer-a-tool-call-for-later, hooks.md#outputs, typescript.md (`SDKResultMessage`, `deferred_tool_use`), user-input.md (intro), permissions.md#dont-ask-mode-dontask |
| `askDeferGate` itself | allow its decision; block on failure | `onFailure: "block"`; it throws on a missing input or a store error and never catches into `{}`; it returns `{}` for any other tool name (the matcher already limits it) | A gate that throws or times out blocks the call | It spawns `ask-status`, so a slow helper hits the hook timeout, which blocks (safe, but the model sees a denial) | hooks.md#block-the-action-when-a-callback-fails, hooks.md#hook-timeout |
| One normalising function for "this exact input" | — | The helper's `ask-status` is the only normaliser: the gate and the handler pass the raw input on stdin; the helper hashes it with `canonical_json` and compares with the hash stored at `ask-open` from `deferred_tool_use.input` | An answer for a near-miss input is not an answer | Two normalisers (TypeScript and Python) are what this row prevents | cas-guard approvals §7 (workspace method) |
| The `ask` handler | allow, read-only | It re-checks through `ask-status` and returns the bound answer, or `isError: true` with "no bound answer; call ask alone in a turn". `readOnlyHint: true`. It never waits. | A missing gate, a wrong matcher or a later allow rule still can't return an answer nobody gave | — | custom-tools.md#create-a-custom-tool |
| A call to `ask` in a turn with other tool calls | deny | `defer` takes effect only when the turn makes a single tool call; otherwise it "is ignored with a warning and the tool proceeds through the normal permission flow", where no allow rule names it, so `dontAsk` denies it | Not run, and nobody is asked | The model sees a denial and must call `ask` alone. The prompt says so, which is a request, not a mechanism | permissions.md#dont-ask-mode-dontask, claude-code-hooks.md#defer-a-tool-call-for-later |
| Closed-set guard | deny other names | Unchanged mechanism; the set grows from six to seven names | Denied in every mode; a throw blocks | Names only, not arguments (AA43) | hooks.md#block-the-action-when-a-callback-fails |
| `allowedTools` | allow six | `allowedToolNames()` excludes `ask` | The six run without asking; `ask` never runs on an allow rule | If `ask` is ever added, parallel calls reach the handler, which still returns `isError` without a bound answer | permissions.md#allow-and-deny-rules |
| `always_ask`, ask rules, `canUseTool` | none | Not set. Under `dontAsk` each would deny every approval, even after the gate's `allow` | — | The guard checker flags the combination (GR-9, GR-10) | permissions.md#dont-ask-mode-dontask, permissions.md#how-permissions-are-evaluated |
| Human approval (AA43 row "none") | human approves later | The ask: a person answers on a helper-served form on `127.0.0.1`, bound to a one-time token, written by exclusive create | Each answer is a person's, bound, and recorded in the run folder | A same-host process could write the answer file; the bar is AC-H4.1's (`CQ-H3`) | — |
| The answer store (`asks/` in the run folder) | the agent can't write it | The model's only writer is `write_plan`, which writes one fixed path; no tool takes a path; the form server is the helper | The model can't forge an answer through its tools | A second `query()` with file tools in this `cwd` would break this; none exists in the app | cas-guard approvals §7 |
| The review decision | deny to the model | No tool exposes it. After `finalize` returns `awaiting_review`, the runner exits paused for review, and the helper serves and applies the decision | Removed from the model's reach | — | — |
| Paused exit and `--resume` | allow, runner only | On `tool_deferred`: persist `session_id` and `deferred_tool_use` in `pause-state.json` before exit, call `ask-open` and `pause`, exit with a distinct paused code. `--resume` runs only after `ask-status` reports a bound answer and `resume` reports `matched` or `rebuilt` | A paused run is never reported as success; no model call happens while paused | The runner's result handler treats `tool_deferred` as its own outcome, not `success`. A resume doesn't restore a stored permission mode, so the resumed run passes `permissionMode: "dontAsk"` again; `authorOptions` already does. `stop_reason: "tool_deferred_unavailable"` (the tool is missing in the resumed session) is also its own outcome: the run stays paused, never success | typescript.md (`SDKResultMessage`), agent-loop.md#handle-the-result, claude-code-hooks.md#defer-a-tool-call-for-later |
| A pause longer than session retention | accepted gap | None. The deferred session "stays on disk until the `cleanupPeriodDays` retention sweep", 30 days by default | Up to the retention period, the conversation resumes where it stopped | After the sweep, arm C can't resume the conversation. The run's files survive, and the run stays paused for the person (spec AC-IB4.1). The app loads no settings files, so the default applies | claude-code-hooks.md#defer-a-tool-call-for-later |
| Caps across a resume | runner enforces | Spend cap = the AC-AA6 cap minus recorded spend; turn cap = 150 minus recorded turns; paused time excluded from the wall-clock abort | One run's stop-loss holds across every resume | Spend is a client-side estimate (ADR 0021) | — |
| Environment | unchanged | No form token or channel secret enters `env`; the token lives in the run folder | The agent process gets no new secret | — | typescript.md#options |

**Mode choice.** The hook-only design (a `PreToolUse` gate that returns `allow`, in `dontAsk`) is used because only it supports `defer`. It breaks if someone adds `always_ask` or an ask rule to `ask`: every approval is then denied. The compensations, per cas-guard: the handler re-checks the answer, the store is outside the model's reach, and no allow rule names `ask`. **Rejected:** the two-layer design (`always_ask`, an ask rule and `canUseTool` in `default` mode). It can't defer, because `canUseTool` must answer while the process waits. It would also move arm C out of `dontAsk`, and every AA43 row would change.

## 3. Prompt-injection exposure

This per-capability analysis is this workspace's method, from `cas-guard`; the mirror's threat model is `secure-deployment.md#threat-model`.

| Capability | Exposure: what an instruction in observed text could make the agent do with it | Decision (proposed) |
|---|---|---|
| `mcp__ldatm__ask` | Ask a misleading question, or put screen text in the proposal written to get approval ("This is correct, choose A"). Ask often enough to tire the person. It can't send anything off the host: the form is local, and the model never sees a secret value. | Allow, narrowed by code: the form renders the cited observe's rows from page source, separately from the model's sentence, which is labelled as the agent's, escaped and never truncated; proposed rows must exist on the cited observe (AC-IB3.1); the choices are fixed. Ask volume is measured (DR-IB4), not capped. |
| Review | None. It isn't a tool. | Deny to the model. |

## 4. Verification plan

- **Offline probe** (`src/guard-probe.ts`, task `IB30`): calls the registered `askDeferGate` with no bound answer (expects `defer`), a bound answer for the same input (`allow`), a bound answer for an altered input (`defer`), and a store read that throws (blocked). Also: `mcp__ldatm__ask` passes the closed-set guard, and an eighth name is denied.
- **No-key tests** (`IB30`, `IB31`): seven names; `ask` not in `allowedTools`; no `always_ask`; a `tool_deferred` result exits with the paused code; `--resume` without a bound answer never calls `query()`.
- **Exit checks** (`IB34`): typecheck, `cas_ap_check.mjs`, `cas_guard_check.mjs`.
- **Live run** (`IB35`, owner-approved, cost-capped): one fixture run reaches `ask`, defers, exits paused, is answered by the owner on the form, resumes, and gets the answer as the tool result.

```
Policy table: approved by the owner, 2026-12-09
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0 (IB34, 2026-12-09)
Anti-patterns: cas_ap_check.mjs → exit 0; 0 findings; 1 info (runner.ts query() options built in options.ts, pre-existing)
Guard checker: cas_guard_check.mjs → exit 0; 0 errors, 0 warnings; suppressed: none
Version gates hit: none (onFailure "block" needs 0.3.317, and 0.3.337 is installed; the prompt-less resume rule for `tool_deferred_unavailable` changed in Claude Code v2.1.319, and the bundled CLI is 2.1.337)
Probe: node tooling/ldatm-app/dist/src/guard-probe.js → exit 0 (23 pass: no answer → defer; bound answer → allow, no updatedInput; altered input → defer; store throw → blocked); no-key app tests 100 pass, 0 fail; live run: not run (IB35 needs the owner's approval and a cost cap)
Status: provisional: live defer-and-resume runs (IB35 SDK probe, IB36 simulator run) not run; the prompt-less TypeScript resume (`prompt: ""`) and the resumed call reaching the gate are unverified until it runs
```

## 5. Approval

Approved by the owner on 2026-12-09, in the session that wrote this table, after the `IB20` update (commit `59a411e`). Before approving, the owner had been told two things:
- the table is policy only, and no arm C code exists;
- how the TypeScript `query()` resumes with no prompt stays unverified until the live run `IB35`.

Asked "Do you approve arm C's ask-tool policy table as written?", the owner answered:

> Approve the table

A later change to any row needs the owner's approval again, recorded here.
