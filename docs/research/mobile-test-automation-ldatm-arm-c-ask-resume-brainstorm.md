---
type: analysis
title: 'SDD Stage 1 — Brainstorm: how arm C waits for a person and hands back the answer (IB35 blocked resume)'
description: >-
  Stage-1 brainstorm for IB35's blocked resume. Arm C pauses on mcp__ldatm__ask
  with a PreToolUse defer, and that half works. No resume shape tried on SDK
  0.3.337 / Claude Code 2.1.337 runs the paused call: a string prompt closes it
  unrun, and a message stream replays it before the in-process server connects.
  Eight directions, one recommendation (keep defer for the pause, resume with a
  fixed runner prompt that has the model call ask again), and the one probe
  that confirms or kills it.
tags: [mobile-test-automation, sdd-brainstorm, ldatm-app, agent-sdk, defer, hitl, intent-binding]
date: 2026-12-09
status: Stage-1 gate open. Brainstorm only; the owner picks, and the session that owns IB35 replans and implements. External research added the same day (§10) refines the recommendation to D3a-skip.
---

# SDD Stage 1 — Brainstorm: arm C's ask, after the pause (IB35)

**Stage:** SDD Stage 1 (brainstorm). Read-only: no model, simulator, Appium or probe was run for this note.
**Target:** arm C, the Agent SDK app in `tooling/ldatm-app`. Task row `IB35` in [`ldatm-author-intent-binding.tasks.md`](../sdd/plans/ldatm-author-intent-binding.tasks.md) (line 82). `IB36` (line 83) waits on it.
**Installed versions:** `@anthropic-ai/claude-agent-sdk` 0.3.337, bundled Claude Code 2.1.337 (`tooling/ldatm-app/node_modules/@anthropic-ai/claude-agent-sdk/package.json`).
**Mirror:** `docs/reference/claude-agent-sdk/`, newest `retrieved:` 2026-12-09 (within the 30-day limit in `.cas/binding.toml`).

> Honesty tags: **[mirror]** stated in the docs mirror, cited `page:line`; **[types]** stated in the installed SDK's `sdk.d.ts` (not the mirror; cited `sdk.d.ts:line`, path `tooling/ldatm-app/node_modules/@anthropic-ai/claude-agent-sdk/sdk.d.ts`); **[repo]** checked in this repository; **[IB35]** observed in IB35's three owner-approved runs, as recorded on the board (tasks line 82); **[estimate]** a judgement; **[needs-probe]** only a live run can settle it.

---

## 1. The problem as posed, and the corrected framing

**As posed:** arm C's `ask` pauses a run with a `PreToolUse` hook that returns `defer`. No resume tried so far runs the paused call. How should arm C wait for a person's answer and then hand it to the model, bound to the exact question?

**Corrected framing (from §2).** The posed problem has two halves, and only one is broken:

1. **Pausing** works: the first segment ends `tool_deferred` with `deferred_tool_use` naming `mcp__ldatm__ask`, and the gate saw the same input [IB35].
2. **Releasing** is broken at one edge only: *who carries the held call back to the tool.* With `defer`, Claude Code does it on resume (it "replays" the pending call). That replay is what fails: with a string prompt the call is closed unrun, and with a message stream the replay runs before the in-process server is connected [IB35].

So the real question is narrower than "how do we pause and resume": **where does the held call live while the run is paused, and who forwards it once the answer is bound?** Three places are possible (§3): a live promise in the process, the SDK transcript (today's design), or our own store with the model's call closed. The binding requirement ("only an answer bound to this exact input reaches the model") is already enforced by our code on both sides of that edge: the gate and the handler each ask the helper, which keys an ask by the sha256 of the input's `canonical_json` (`author_observe_act.py:1359-1360`; policy row "One normalising function", policy line 38). That part doesn't depend on how the call gets back.

---

## 2. Premise audit

| # | Premise | Status | Evidence |
|---|---|---|---|
| P1 | The pause half works: `defer` ends the turn `tool_deferred`, and `deferred_tool_use` names the ask call | **verified** | [IB35] runs 1–3; gate `tools-sdk.ts:111-140`; result field typescript.md:1909, 2005 |
| P2 | `prompt: ""` reaches Claude Code as a prompt, so the replayed call is closed unrun | **verified** | [IB35] run 1 (transcript held an empty user message; the call was closed with the "doesn't want to take this action" rejection although the gate returned `allow`). Matches claude-code-hooks.md:2225: with a prompt, "Claude answers it without the tool's result and doesn't run the call" |
| P3 | A message-stream resume replays the call before the in-process `ldatm` server is connected | **verified (effect)**, **needs-probe (cause)** | [IB35] runs 2–3: `tool_deferred_unavailable` before the gate fired, exit 1. The probe recorded no `system`/`init` message, so we don't know the server's status or the ordering: `liveLoop` yields only the session id and the result (`runner.ts:592-601`) |
| P4 | "The first turn waits for in-process servers" (mcp.md) covers the replay | **refuted** | mcp.md:161 says an in-process server makes the first turn wait "until the server connects and lists its tools", and mcp.md:181 says that wait applies whatever `CLAUDE_CODE_MCP_STARTUP_WAIT_MS` is. Runs 2–3 had that wait and still failed, so the replay isn't governed by the first-turn wait. The mirror says nothing about when the replay happens relative to MCP startup |
| P5 | An HTTP server "with a cached tool list" connects on its first tool call | **verified (text)**, **unverifiable (when a cache exists)** | mcp.md:158. The definition of the cache is on Claude Code's `mcp.md#server-status-detail`, which the mirror doesn't hold |
| P6 | `claude -p --resume <id>` with no prompt is the documented round trip | **verified, narrower than posed** | claude-code-hooks.md:1467 (no prompt needed when resuming a deferred call) and 2204. The documented example is a built-in tool (`AskUserQuestion`) with a permission host. For an MCP tool the page says only "make the tool available and resume again" (claude-code-hooks.md:2239) |
| P7 | A resumed result carries the saved `total_cost_usd`; `maxBudgetUsd` counts new spend; `num_turns` counts per segment | **verified** | [IB35]; typescript.md:1965 ("A call that resumes a session also counts the totals restored"). The runner already takes the `max` (`runner.ts:264-266`) |
| P8 | Arms A and B already have a working ask path that pauses and resumes without any SDK feature | **verified** | `ask wait` returns `pending` within a bounded slice (`author_observe_act.py:1505-1518`); AC-IB4.7 (spec line 137): end the chat turn paused, then call again on the person's next message |
| P9 | On an early replay, the SDK callback hooks (the gate) are registered | **needs-probe** | Not in the mirror. If the replay also beats hook registration, `ask` goes to the plain permission flow, where `dontAsk` denies it (no allow rule: `options.ts:43-45`, permissions.md:298). Safe, but still broken |
| P10 | `alwaysLoad: true` makes startup wait for an in-process server | **refuted for in-process** | [types] On `createSdkMcpServer` it's applied as per-tool `_meta` (`sdk.d.ts:694-700`); the wire config `McpSdkServerConfig` has no such field (`sdk.d.ts:1343-1360`). The "blocks startup until the server is connected (capped at 5s)" side effect is documented only on the stdio, SSE and HTTP configs (`sdk.d.ts:1339, 1500, 1516`) |
| P11 | `setMcpServers()` could connect the server during the resume | **refuted for this failure** | [IB35] run 3 held the input stream open and the process still exited 1 at `tool_deferred_unavailable`; there's no live session left to call it on. typescript.md:732 |
| P12 | Arm C's committed `--resume` uses the broken shape | **verified** | `runner.ts:190-193` sends `prompt: ""` on a resume. The board says it "must not be used" (tasks line 15); nothing in code stops it (see D0) |

No numbered invariants exist in the constitution (`.cursor/rules/architecture-principles.mdc` is a general design-principles file). The directions are checked against the owner's standing rules instead: **nothing is pinned to one agent or model** (a capability only one agent has gets dropped, not pinned), and **this is the exploration phase** (highest-signal levers first). Also against the signed spec: no timeout on an ask (AC-IB4.1, line 131), a pause closes Appium (AC-IB4.3, line 133), caps span resumes and no model call happens while paused (AC-IB4.5, line 135), a paused test in a batch is parked and the device released (AC-IB4.8, line 138), and ADR 0014's rule that code, not the model, decides trust.

---

## 3. Your state machine, mapped

The owner's sketch (running → paused → resumed → running, with an interceptor, a queue of held calls and a controller that releases one) is the right shape for the runner. Every direction below fits it. They differ in **where the held call lives in `paused`** and **who carries it along the `resumed → tool` edge**:

| Where the held call lives while `paused` | Who forwards it on release | Directions | Survives the process exiting? |
|---|---|---|---|
| **H1. A live promise** in the gate, the handler or `canUseTool` | The interceptor itself returns `allow` (or the handler returns) when the controller releases | D7 | No |
| **H2. The SDK transcript** (`defer`) | Claude Code replays the pending call on resume | D1, D2, D4, D6 (today's design) | Yes, but the replay is the broken edge |
| **H3. Our own store** (`asks/` + `pause-state.json`), with the model's call closed | The model calls `ask` again; the interceptor matches it to the released item by input sha256 | **D3a**, D3b | Yes |

The "queue" in the sketch already exists: `pause-state.json` holds exactly one open ask (AC-IB4.3), which matches `defer`'s one-call-per-turn rule (claude-code-hooks.md:2194-2197). The "controller" is the runner's `--resume` plus the helper's `ask-status` and `resume` (`runner.ts:457-524`).

The sketch needs a few more edges to match the signed spec. With H3 as the storage (the recommendation):

```mermaid
stateDiagram-v2
  [*] --> running
  running --> running: allowed call runs (six tools; ask with a bound answer)
  running --> paused: ask with no bound answer, gate returns defer; runner opens the form, closes Appium, exits 5
  paused --> paused: --resume with no bound answer (no model call, AC-IB4.1)
  paused --> blocked: screen still wrong after rebuild (resume_blocked, AC-IB4.2)
  paused --> ended: answer C (ask_stopped, AC-IB3.3)
  paused --> resumed: answer bound, screen matched or rebuilt (AC-IB4.4)
  resumed --> running: runner prompt; model calls ask again with the same input; gate allows; handler returns the bound answer
  resumed --> paused: the new call's input differs, so no answer is bound to it (Q3)
  running --> paused_review: finalize reports awaiting_review (AC-IB6.7)
```

Only one edge changes from today's design: `resumed → running`. Instead of "Claude Code replays the held call", it becomes "the model re-issues the call and code matches it". Everything else the runner and helper already do.

---

## 4. Directions

### D0 — Make `--resume` refuse until the replan lands (do regardless)

`runner.ts:190-193` still sends `prompt: ""`. A resumed real run would get its ask closed as rejected, then continue with no answer. Downstream checks would catch a binding nobody confirmed (`stamp` refuses `binding_unconfirmed`, AC-IB3.2, spec line 118), but the session would be spent. The board's "must not be used" is a sentence, not a mechanism.

- **Change:** `parseArgs` refuses `--resume` with exit 2 and a pointer to the replan. Tiny; no ADR; no policy row changes (the row already says resume is unverified).
- **Owner:** the session that holds the uncommitted `runner.ts` edits. This note edits nothing.

### High-probability directions (follow existing repo patterns)

#### D3a — Keep `defer` for the pause; resume with a fixed runner prompt; the model calls `ask` again (**recommended**)

Pause exactly as today. On `--resume`, send an ordinary string prompt written by the runner, for example: *"A person has answered the ask you made in your last turn (tool_use_id `toolu_…`). Call `ask` again, alone in your turn, with exactly the same input. Then observe before you act."* Claude Code closes the replayed call unrun, as it did in run 1. The model calls `ask` again, the gate finds the bound answer and returns `allow`, and the handler returns the answer as the tool result.

- **Pattern it follows:** arms A and B's own protocol (AC-IB4.7): the tool returns `pending`, the turn ends, and on the next message the agent calls again. `ask wait` (`author_observe_act.py:1505-1518`) and `ask-status` are built.
- **Evidence for:**
  - A string-prompt resume connects the in-process server and fires the gate [IB35 run 1], so the edge that broke in runs 2–3 isn't used.
  - "With a prompt, the call isn't run and Claude answers the prompt" is documented (claude-code-hooks.md:2225) and observed [IB35 run 1]. D3a builds on that behavior instead of fighting it.
  - The binding is already code-enforced on the second call. The gate allows only an input whose canonical sha256 matches an answered ask (`tools-sdk.ts:126-128`). The handler re-checks (policy line 39). `ask-status` is idempotent: it reads the same answer and appends no second line (selftest, `author_observe_act.py:4134-4137`).
  - The signed spec text survives. AC-IB4.6 (spec line 136) still holds: `defer` with no bound answer, `allow` with one, `tool_deferred` handled as paused, the same `session_id` resumed. AC-IB4.4's "the tool result carries it" holds through the second call.
  - The ordinary prompt can also tell the model what changed while it was paused (a new Appium session; the screen was matched or rebuilt). The silent replay can't.
- **Evidence against:**
  - It depends on the model copying its own earlier input exactly. A near-miss input (a reworded `proposal`, reordered `rows`) has no bound answer, so the gate defers again. That opens a second ask for nearly the same question, which is safe but costs the person's attention. `canonical_json` normalizes key order, not text.
  - It costs one extra model turn per resume. That turn is cache-cold anyway (ADR 0022 line 72).
  - It keeps a dependency on `defer`, a Claude Code–specific feature (owner rule: agent-specific capabilities get dropped, not pinned). Arm C is Claude-only by construction (ADR 0021), so this pins nothing new.
- **Does it avoid the broken replay?** Yes. The replay still happens and is closed unrun. Nothing relies on it.
- **How it fails, and whether it fails safe:**
  - The model doesn't call again → the run ends `ended_without_finalize`, or a plan with no binding is refused at `stamp` (AC-IB3.2). Safe.
  - The model calls with a different input → the gate defers → the run pauses on a new ask. Safe.
  - A future Claude Code version does run the replayed call → the handler returns the answer, and the model may also call again → `ask-status` is idempotent. Safe.
  - The resume prompt is runner text, not model or screen text. If it quoted the deferred input, model-written text (which may carry screen text) would be promoted to a user message. So the prompt names the earlier call by `tool_use_id` and doesn't quote it (policy §3 row for `ask`, line 60).
- **What it changes:**
  - **Spec:** no change to the signed text.
  - **ADR 0021:** none.
  - **ADR 0022:** a dated note. Line 85's "provisional until a live defer-and-resume run passes" names the resume shape, and the Consequences record one model turn per resume.
  - **Policy table:**
    - Row "mcp__ldatm__ask" (line 36): "the resume must send no prompt" becomes "the resume sends one fixed runner prompt; the replayed call is closed unrun; the model calls again; the gate and the handler release only the bound answer".
    - Row "Paused exit and --resume" (line 47): the prompt text is fixed and quotes no model or screen text.
    - A new row, "a call after resume whose input differs from the answered ask", with Q3's decision.
    - The owner re-approves the changed rows.
  - **Tasks:** `IB31`'s resume shape, and `IB35`'s pass/fail cell (it names "with no prompt").
- **Cheapest probe:** §6. About $0.01–0.02 [estimate, from runs 1–3].

#### D3b — Own the pause entirely: no `defer`; the gate denies and stops the loop

Replace `defer` with `deny` + `continue: false`. A `PreToolUse` `continue: false` alone doesn't block the call, so it must also return `permissionDecision: "deny"` (claude-code-hooks.md:1121). The loop then stops before the next model call, with `terminal_reason` presumably `hook_stopped` (typescript.md:1970). The gate records the denied input for the runner, the runner opens the ask and pauses, and the resume is D3a's prompt.

- **Pattern it follows:** the same arms A/B protocol, with no SDK-specific pause at all.
- **Evidence for:** every primitive is ordinary: deny, `continue: false`, a resume with a prompt (sessions.md:218-223). It drops two of `defer`'s conditions: `-p` only, and one tool call per turn (claude-code-hooks.md:2194-2197; policy row line 40). It's the most agent-neutral form, so the same protocol could later run on any host.
- **Evidence against:**
  - The `terminal_reason` for a `continue: false` from a `PreToolUse` callback isn't stated for this case [needs-probe].
  - The runner can't read the input from `deferred_tool_use` anymore. It must take it from the gate's own `tool_input` and `tool_use_id`, which is a new in-process seam.
  - `continue: false` stops the whole agent; the cas-guard skill warns against it for single-call blocking. Here that is the intent, but the checker may flag it.
- **Avoids the broken replay?** Yes. Nothing is held in the transcript.
- **Fails:** a misread result is treated as `ended_without_finalize` or a runner error, never success. Safe.
- **What it changes:**
  - **Spec:** AC-IB4.6's text changes ("MUST return `defer`", "`stop_reason: tool_deferred`"), so the owner re-signs it.
  - **ADR 0022:** an amendment (line 58, "Arm C pauses through a `PreToolUse` hook that returns `defer`"; line 67).
  - **ADR 0021:** its dated note mentions `defer` (line 18).
  - **Policy table:** rows at lines 36, 40, 47 and 48 rewritten.
- **Cheapest probe:** like §6's, with a stop gate in place of the defer gate. About $0.01–0.02, plus a few hours to write the stop gate and capture the input.

#### D5 — Set arm C's ask aside; arms A and B are the only ask channel

Arm C goes back to six tools. A run that needs an ask fails closed: it ends with a named reason such as `ask_unavailable_arm_c`, or such tests are routed to arms A and B.

- **Pattern it follows:** the owner's rule on agent-specific capabilities (drop, don't pin), and the AA43 policy's "Human approval: none".
- **Evidence for:** zero cost and zero risk. Arms A and B's path is built (P8).
- **Evidence against:**
  - Arm C loses every test that needs an ask, which biases any A/B/C comparison toward easy tests.
  - Wave B's arm C work (`IB30`–`IB34`, commit `4a931d9`) is parked.
  - ADR 0022's choice (c), "one form on every arm" (line 33), is weakened.
- **Avoids the broken replay?** Yes, by not resuming.
- **Fails:** safe by construction.
- **What it changes:**
  - **Spec:** AC-IB4.6 and AC-IB10.2's seventh tool are withdrawn or deferred, so the owner re-signs.
  - **ADR 0022:** its arm C clause is amended.
  - **ADR 0021:** the dated note (line 18) says the tool list stays at six.
  - **Policy table:** parked and marked superseded.
- **Probe:** none.

### Exploratory directions (different integration or architecture)

#### D1 — Host `ask` (or the whole `ldatm` server) as a stdio MCP server; resume with an empty stream

- **Evidence for:**
  - A stdio server in `options.mcpServers` makes the first turn wait "until the server connects or fails" (mcp.md:160).
  - [types] `alwaysLoad: true` on a stdio config "blocks startup until the server is connected (capped at the standard 5s connect timeout)" (`sdk.d.ts:1504-1517`).
  - `mcpServersDelivery: 'argv'` puts stdio servers on the command line at launch instead of in the `initialize` request read over stdin (`sdk.d.ts:2145-2163`). That may matter if the replay runs before `initialize` is processed.
  - `MCP_CONNECTION_NONBLOCKING=0` makes startup wait for the whole connection batch (mcp.md:188).
- **Evidence against:**
  - None of these is documented to make the deferred replay wait. P4 shows the first-turn wait doesn't govern it.
  - If the replay also beats the SDK hook registration (P9), the gate doesn't fire and `dontAsk` denies the call.
  - A stdio `ask` runs in another process, so it can't share the runner's `ToolHost` (stop flag, fault handling). Moving all seven tools breaks the runner's `onResult` and abort wiring.
  - The probe's in-memory answer store can't cross processes; it would need a file.
- **Avoids the broken replay?** Only if the replay waits for stdio startup [needs-probe].
- **Fails:** `tool_deferred_unavailable` → the runner's existing `repause` keeps the run paused (`runner.ts:317-319, 442-453`). Safe.
- **What it changes:**
  - **ADR 0021:** "Exactly six in-process tools" (line 49) changes, so it needs an amendment.
  - **Policy table:** a new capability row for a process that Claude Code launches with an `env`.
  - **Spec:** text unchanged.
- **Cheapest probe:** a stdio stand-in `ask` reading a temp answer file, with `alwaysLoad: true`, `argv` delivery and an empty-stream resume. About $0.01, plus half a day to build [estimate].

#### D2 — A helper-run local HTTP MCP server, relying on a cached tool list

- **Evidence for:** "HTTP or SSE server with a cached tool list: No wait. The first turn starts with the cached tools, and the server connects on its first tool call" (mcp.md:158; also mcp.md:189 and 252). If segment 1 leaves a cache, the replayed call might count as the "first tool call" and connect on demand.
- **Evidence against:**
  - When a cache exists is defined off-mirror (P5). It may also depend on settings that `settingSources: []` turns off [needs-probe].
  - A server that must be up at resume is a new local network surface on `127.0.0.1`. It needs a token header, and the helper today serves forms, not MCP. A Python MCP server would likely be a new dependency (Ask-first, so an ADR at spec time).
- **Avoids the broken replay?** Possibly, if the cache counts for the replay [needs-probe].
- **Fails:** same `repause` path. Safe. A local process that reaches the endpoint could read an answer (read-only); it couldn't forge one (policy line 44's bar).
- **What it changes:**
  - **ADR 0021:** an amendment.
  - **Policy table:** new rows for the server, its auth header and its lifetime.
  - **ADR 0022:** line 67, "holds no process", holds only if the server starts at resume.
- **Cheapest probe:** first refresh the mirror with Claude Code's `mcp.md` (free) to learn the cache rule. Then about $0.01, plus a day to build.

#### D4 — Resume through the CLI: `claude -p --resume <id>` with no prompt

- **Evidence for:** it's the documented form (claude-code-hooks.md:1467, 2204), and it sidesteps the SDK turning `prompt: ""` into a message (P2).
- **Evidence against:**
  - A bare CLI run has no in-process tools or TypeScript callbacks. The tools must become stdio (`--mcp-config`) and the gate a command hook loaded from a settings file (the app loads none: `settingSources: []`), so D4 includes D1.
  - It also needs `--permission-mode dontAsk` passed again (claude-code-hooks.md:2231), plus the allowed tools, denied tools and `tools: []` translated to flags. That makes two launch paths that can drift, which cas-build's checker can't see.
  - The documented example uses a built-in tool and a permission host (P6), so the MCP-tool replay timing is as unknown as in D1.
- **Avoids the broken replay?** Only if the CLI's replay waits for stdio servers [needs-probe].
- **Fails:** mostly safe. A bare `-p` run with no permission host denies calls that would prompt (typescript.md:2318). But drift in the flags is a silent policy change.
- **What it changes:**
  - **ADR 0021:** arm C resumes outside the SDK, so it needs an amendment.
  - **Policy table:** gains a settings-file source and command hooks.
- **Cheapest probe:** about $0.01, plus one to two days to build [estimate].

#### D6 — Mirror levers on today's in-process design

| Lever | Verdict | Why |
|---|---|---|
| `CLAUDE_CODE_MCP_STARTUP_WAIT_MS` | likely dead | It governs the first-turn wait (mcp.md:174-181), and in-process servers already get the longest wait regardless (mcp.md:181). Runs 2–3 failed anyway (P4) |
| `alwaysLoad` on `createSdkMcpServer` | dead | It's per-tool `_meta`, not a startup gate, for in-process servers (P10) |
| `setMcpServers()` mid-resume | dead | The process exits 1 at `tool_deferred_unavailable` even with the stream open (P11) |
| Wait for `initializationResult()` before the replay | dead | The SDK can't delay Claude Code's own replay. In run 3 the stream was open and the replay still ran early |
| `MCP_CONNECTION_NONBLOCKING=0` (+ `MCP_CONNECT_TIMEOUT_MS`) | **one live side-bet** | "Startup waits for the whole connection batch" before the init message (mcp.md:184-188). Whether in-process servers are in that batch, and whether the replay comes after startup, isn't documented [needs-probe] |

- **Avoids the broken replay?** Only if that one lever orders the replay after the in-process connect.
- **Fails:** `repause`. Safe.
- **What it changes:**
  - **Spec and ADRs:** nothing.
  - **Policy table:** one `env` row, marked "undocumented for in-process servers".
  - **Risk if it works:** it rests on undocumented startup timing, which can change between Claude Code releases. It would also be the fourth attempt at the same replay edge.
- **Cheapest probe:** an empty-stream resume with the variable in `env`, recording the init message. About $0.005–0.01, and about 30 minutes of probe code.

#### D7 — The owner's state machine, literally: hold the call in-process for a bounded slice, then pause

The gate polls `ask-status` and returns `allow` the moment an answer is bound, within a bounded slice. That's arms A/B's `ask wait` slice (AC-IB4.7) inside the interceptor. If the slice ends unanswered, the run falls through to the pause (D3a or D3b).

- **Evidence for:**
  - A `PreToolUse` callback can wait: the default timeout is 600 s, settable with `timeout` on its matcher (hooks.md:231, 825).
  - A timeout blocks the call, which is fail-safe (hooks.md:829).
  - `canUseTool` "can stay pending indefinitely" (user-input.md:20), but `dontAsk` skips it (permissions.md:64), so the hook is the place.
  - A quick answer means no resume, no Appium rebuild and no cache-cold turn.
- **Evidence against:** it can't be the only mechanism.
  - The spec forbids a timeout on an ask (AC-IB4.1).
  - ADR 0022 line 24 rejects holding a process for a long wait: it "pins the device and outlives Appium's idle timeout".
  - A batch must park the test and release the device (AC-IB4.8).
  - Held time would also have to come off the wall-clock stop-loss (AC-IB4.5).
- **Avoids the broken replay?** Yes for answers inside the slice. Others need D3.
- **Fails:** a timed-out slice blocks the call, and the model sees "the hook didn't respond". Safe.
- **What it changes:**
  - **Policy table:** a row for the gate's timeout.
  - **Spec:** AC-IB4.5's accounting of held time.
- **Timing:** later; it's an optimization on top of D3. Probe after D3 passes.

---

## 5. Hypotheses for the lead (D3a), checked against the repo and mirror

| Hypothesis | Check | Result |
|---|---|---|
| H-a. A string-prompt resume has the in-process server connected and the gate registered | [IB35] run 1: the gate fired and returned `allow` on the replay | **holds** (one run) |
| H-b. A string-prompt resume closes the replayed call unrun and lets the model answer the prompt | claude-code-hooks.md:2225; [IB35] run 1 | **holds** |
| H-c. A second `ask` call with the same input is allowed and gets the answer, with no new code in the gate or handler | `tools-sdk.ts:126-128` (allow on `answered`/`stopped`); handler re-check, policy line 39; `ask-status` keyed by canonical sha256, `author_observe_act.py:1359-1360` | **holds in code**; the live call is §6's probe |
| H-d. A duplicate run of the handler is harmless | `ask-status` reads the same answer and appends no second line (`author_observe_act.py:4134-4137`); `readOnlyHint`/`idempotentHint` true (`tools-sdk.ts:187`) | **holds** |
| H-e. An answer can't reach the model for a different question | The gate and the handler both key on the helper's one normaliser; a near-miss defers | **holds by construction** (safe *because* only the helper normalises) |
| H-f. The runner keeps its pause code unchanged | `openAsk` still reads `deferred_tool_use` (`runner.ts:423-439`); only the resume prompt at `runner.ts:193` changes | **holds** |
| H-g. The model copies its own earlier input exactly when told to | Not checkable offline | **needs-probe** (§6 records it) |

---

## 6. Recommendation and the one probe

> **Refined by §10 (external research, 2026-12-09).** The recommendation becomes D3a-skip, and the probe below gains one `env` line and one extra record. The text of this section is kept as first written.

**Recommended: D3a**, with **D0** done regardless. It's the smallest change that removes the broken edge. It keeps the signed spec text and the runner's pause code, reuses the gate, handler and helper unchanged, and fails safe on every path in §4. D3b is the fallback if D3a's probe fails. D3b is also the better long-term shape if the owner prefers no Claude Code–specific pause at all (Q2).

**The probe (the single cheapest one that confirms or kills D3a):** one more `defer-probe` run with a fourth `--resume-prompt` shape, `recall`:

- **Prompt:** the shape is a fixed string. It names the deferred call's `tool_use_id` and says to call `ask` again, alone, with exactly the same input, then reply as the system prompt says. It doesn't quote the input.
- **Probe changes (no-key tests first):**
  - Record `tool_use_id` on each gate call, so the replay (the deferred id) and the second call (a new id) can be told apart.
  - Record the `system`/`init` message's `mcp_servers` status for each segment. This settles P3's cause for free.
  - Change the system prompt's "if ask returns an error, reply ERROR". Today the rejected replay ends the probe before the model reads the resume prompt, which is what run 1 did.
- **Pass:**
  - The first segment defers, as before.
  - In segment 2, the gate sees the deferred id and `allow`s it, and the call isn't run.
  - The gate sees a **new** id with the **same canonical input** and `allow`s it.
  - The handler runs exactly once, on the new id.
  - The final text carries the nonce, the session id is the same, and spend is under the cap.
- **Kill:**
  - The resume exits 1.
  - Or the model never calls `ask` again.
  - Or its second call's input differs from the deferred one.
- **Cost:** one run, about $0.01–0.02 [estimate: run 1 cost about $0.012 for both segments; runs 2–3 cost about $0.005 for the first segment]. Keep the $0.50 cap. The owner picks the model at run time. It needs the owner's approval, as IB35's earlier runs did.
- **Optional side-bet in the same approval:** D6's `MCP_CONNECTION_NONBLOCKING=0` with `empty-stream`, about $0.005–0.01 (Q1-B).

---

## 7. Dependency structure

- **Do regardless:** D0 (a refusal in `parseArgs`; no ADR).
- **Sequenced:** the D3a probe comes first. If it passes, the session that owns IB35 replans `IB31`/`IB35`, the owner re-approves the changed policy rows, and then `IB36` runs on the simulator. If it fails, run the D3b probe (same cost). If both fail, take D5.
- **Deferred behind D3:** D7, the bounded hold. It's an optimization and needs the pause path to exist.
- **Parked:** D1, D2 and D4. Each costs half a day to two days and still depends on undocumented replay timing. Reopen only if D3a/D3b and D6 all fail and the owner still wants arm C to ask.
- **Cost axes:** every probe here costs cents. The load-bearing costs are the owner's approvals (the probe, the policy rows, and a spec re-sign under D3b or D5) and `IB36`'s simulator time.

---

## 8. Questions for the owner

- **Q1 (probe).**
  - **Q1-A:** approve the D3a `recall` probe (one run, about $0.01–0.02, cap $0.50, model of your choice).
  - **Q1-B:** the same, plus D6's `MCP_CONNECTION_NONBLOCKING=0` side-bet (about $0.03 in all).
  - **Q1-C:** no probe; take D5.
- **Q2 (shape if D3a passes).**
  - **Q2-A:** keep `defer` for the pause (D3a: smallest change, signed spec text kept).
  - **Q2-B:** move to D3b (no `defer`; the same protocol as arms A and B; AC-IB4.6 re-signed).
- **Q3 (a second call with a different input).**
  - **Q3-A:** pause on a new ask (today's gate; safe, but costs the person a second form).
  - **Q3-B:** deny once with "call ask with exactly your earlier input", then pause on a second miss.
- **Q4 (the bounded hold, D7).**
  - **Q4-A:** park it until D3 has passed `IB36`.
  - **Q4-B:** include it in the replan, with a slice length you name.
- **Q5 (D0).** Make `--resume` refuse now, in the session that owns `runner.ts`, until the replan lands: yes or no.

---

## 9. Constraints for the spec stage

- Whatever is picked, the policy table is re-approved before any arm C code changes (cas-guard step 2). The guard and anti-pattern checkers and the typecheck run before and after (IB34's exit checks).
- The resume prompt is runner text only. It quotes no model-written or screen-derived text.
- The binding stays code-enforced: one normaliser (the helper), and the gate and the handler both re-check. No answer travels in a prompt.
- A failed resume is never success: `tool_deferred_unavailable`, a stop and a missing second call all end paused or failed (policy line 47).
- No probe transcripts are copied anywhere. They hold the user's account context.

---

## 10. External evidence (added 2026-12-09)

Source: [`mobile-test-automation-ldatm-arm-c-ask-resume-external-research.md`](mobile-test-automation-ldatm-arm-c-ask-resume-external-research.md). It covers the Claude docs and changelogs, upstream issues, other agent frameworks, durable workflows, MCP and the Messages API. No model or probe was run. These claims were checked locally, against the installed SDK and binary:
- the installed `sdk.mjs` passes `--await-initialize` on arm C's resumes and closes stdin at once on a stream that yields nothing;
- the bundled 2.1.337 binary contains `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME` and its `resume_deferred_call_not_run` event.

**What it changes:**

- **A documented skip switch.** `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME=1` makes a resume skip the pending call; per the env-vars page, "Claude can still repeat the call". It needs Claude Code 2.1.328 or later. Pass it through the SDK `env` option, because a settings `env` block ignores it.
  - With it, D3a stops relying on a race and becomes **D3a-skip**: pause with `defer` as today, then resume with the fixed runner prompt and this variable set.
  - It removes three dependencies: the race between the prompt and the replay (claude-code #113608), the in-process server's connect timing (TS #370), and the replayed-call-without-hook bug class (TS #552).
- **Both IB35 failures are open upstream issues with no TypeScript fix:**
  - claude-code #97196, #113608 and #113925 cover the empty prompt;
  - TS #370 and Python #1226 cover the in-process replay.
  
  The only merged fix (Python PR #1602: `--await-initialize` plus held-open stdin) was never tested with an in-process tool. Arm C's run 3 already had both parts and still failed, so the community workaround is used up on this stack.
- **No surveyed framework uses H3 as its main mechanism.** LangGraph, OpenAI Agents, Pydantic AI, ADK, Vercel, Microsoft Agent Framework and Mastra all hold the call in framework state (H2), keyed by an id the framework minted.
  - The closest protocol precedent is MCP's multi-round-trip requests (spec 2026-07-28). The client retries the original request with state that binds the principal, an expiry and a digest of the request's parameters, and the server enforces single use.
  - The helper's `canonical_json` sha256 plus the token-bound form already covers the digest and the principal. Still open: whether an answer is single use per pause, and whether the form shows exactly the input that is hashed (PSD2 dynamic linking, OWASP ASI09).
- **The main open risk is the closing text.** No doc says which tool result Claude Code writes for a skipped call. If it is the cancelled refusal ("doesn't want to take this action right now", what run 1 got), the model may read the person as having said no. That makes D3b a co-lead for the long term: with D3b, the runner writes the closing text itself as the deny reason.

**Directions, re-scored:**

| Direction | Change |
|---|---|
| D0 | Strengthened: a prompted resume is a race, so a lucky pass could hide the defect |
| D3a | **Becomes D3a-skip and stays the lead** |
| D3b | Raised to co-lead for the long term: the runner writes the closing text, and `defer`'s single-call limit (TS #474) goes away |
| D1 | Strengthened as the only H2 path with a TypeScript success report (stdio, auto-dev #11); still needs an ADR 0021 amendment |
| D2 | Weakened |
| D6 `MCP_CONNECTION_NONBLOCKING=0` | Weakened |
| D4, D5, D7 | Unchanged |
| D8 (new) | A host-supplied `tool_result` on resume. Parked: undocumented, and it skips the handler's re-check |

**Guards to carry into the replan:**
- Never add a custom executable or spawn function without `extraArgs: {"await-initialize": null}` (TS #552).
- Leave `CLAUDE_CODE_DROP_UNAVAILABLE_DEFERRED_TOOL` unset, because `repause` depends on the exit-1 path.
- Re-run the probe after any SDK bump. TS 0.3.340 announces a move to MCP SDK v2 that changes `createSdkMcpServer().instance`.

**The probe, revised.** The §6 `recall` run plus `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME: "1"` in the resume segment's `env`, and one more record: the text of the tool result that closes the deferred id, read locally and copied nowhere. Cost is unchanged, about $0.01–0.02 with a $0.50 cap, and it needs the owner's approval.
- **Pass:**
  - segment 2 has no gate call on the deferred id;
  - one new id has the same canonical sha256, the gate allows it and the handler runs once;
  - the nonce comes back on the same session.
- **Outcomes that send you elsewhere:**
  - The gate still sees the deferred id: read the run as plain D3a; it is safe either way.
  - The model doesn't re-issue and the closing text is the refusal: run the D3b probe.
  - The input differs: Q3, where the evidence favors Q3-B.
  - The resume exits 1: D5 moves up.

---

## 11. PoC result: the skip switch (2026-12-09)

**What ran.** A standalone PoC (`ib35-skip-poc.mjs`, kept outside Git in the session group's shared notes folder under `poc/`). It reuses the app's compiled `authorOptions`, `askDeferGate`, the ask shape and IB35's synthetic input; the only stand-ins are the handler and the store. Its no-key selftest passes 4 of 4. Two live runs, owner-approved ("Skip and control arms", `claude-sonnet-5-5`, $0.50 cap each), cost about $0.027 in all. No transcript was copied.

| | skip arm: §10's probe | control arm: same prompt, no switch |
|---|---|---|
| Segment 1 | defers, as in IB35 | defers |
| Gate on the deferred id at resume | **none**: the replay was skipped | `allow`, and the replay **ran** |
| Model's new call | same canonical input, gate `allow`, handler runs once | same input, `allow`; the handler ran a second time |
| Text that closes the deferred call | "[Tool call interrupted: the session ended before this call's result was recorded, so its outcome is unknown. Check whether it took effect before relying on it or running it again.]" (`is_error`) | the answer, because the replay ran |
| Result | nonce on the same session, **PASS** | nonce on the same session; the handler ran twice, so `handler-once` fails |

**Reading:**
- **D3a-skip is confirmed once on 0.3.337 / 2.1.337.** The switch is honored through the SDK `env` option. The model calls `ask` again on the fixed runner prompt with the same input, and only the bound answer comes back.
- **The closing text is not the refusal.** §10's main open risk is retired for this version.
- **The control arm confirms the race (claude-code #113608).** With a prompt and no switch, IB35 run 1 got the refusal, and this run got the replay plus a second call. The switch is what makes the resume deterministic.

**Still open:**
- n = 1 per arm; a 3–5× repeat of the skip arm costs about $0.05–0.08.
- The closing text is undocumented wording. Re-run after any SDK bump.
- The real `ask-status` path and the device remain `IB36`'s.

The PoC's README and `run-skip.json` / `run-control.json` sit beside the script.

**Repeat (owner: "Yes, repeat 4×").** Four more skip-arm runs on the same model and cap. **Five of five pass, with identical behavior every time:**
- the gate never saw the deferred id;
- the model's new call had the same canonical input and was allowed;
- the handler ran once;
- `ldatm` was connected at init;
- the closing text was the same neutral "interrupted" error.

The skip arm cost $0.0592 over five runs, or $0.0700 for all live runs including the control. Still open: one model only, and the closing text is undocumented wording (re-run after any SDK bump). The real `ask-status` path and the device remain `IB36`'s.

**Implemented (2026-12-09, D3a-skip).** The owner approved the policy change ("Approve the change (Recommended)") and asked for the fix.
- **Code:** `authorOptions` sets `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME=1` on resume only. `--resume` sends the runner's `recallPrompt` (this PoC's text), and refuses a pause state with no well-formed deferred ask id.
- **Probe:** `defer-probe.ts` gains the default `recall` shape.
- **Mirror:** Claude Code's env-vars page is now in the mirror as `claude-code-env-vars.md`.
- **Checks:** typecheck exit 0, 117 of 117 no-key tests, both checkers exit 0. The live `defer-probe.js` run (recall, `claude-sonnet-5-5`) passed 11 of 11.
- **Still to do:** nothing is committed. The board, the status line, the log and the eval pin are the parent session's, per the handoff note `ib35-fix-handoff.md` in the session group's shared notes folder. IB36 (the simulator run) is next.
