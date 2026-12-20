---
type: plan
title: 'Plan: track A, step 2 — the lean loop behind the Author port'
description: >-
  PLAN-OK 2026-12-20. The plan for the spec ldatm-author-lean-loop: the
  design choices, the files, the data shapes the spec leaves open, six build
  waves for an unattended build, the governance table of fitness functions
  FF-30.1 to FF-30.8, and the seams that need the owner. The lean adapter is
  a new folder under src/adapters/, one new name in the list of loops and one
  new branch in the composition root. The driver and the port don't change.
  The first wave fixes open readings 1 and 10 of step 1.
tags: [sdd, plan, mobile-test-automation, ldatm, author, ports-and-adapters, model-neutral]
---

# Plan: track A, step 2 — the lean loop behind the Author port

**Status:** **PLAN-OK — 2026-12-20, by the owner.** Asked whether they accept the plan (item S2 of [the approval sheet](ldatm-author-lean-loop.approval-sheet.md)), the owner answered "Accept the plan". Agent-drafted the same day from [the spec](../specs/ldatm-author-lean-loop.spec.md), SPEC-OK 2026-12-20. The owner changed no default, so nothing below changed with the answers. The build has not started.

**With it:** [the task list](ldatm-author-lean-loop.tasks.md), [ADR 0030, Accepted 2026-12-20](../../architecture/adrs/application/mobile-test-automation/0030-run-our-own-author-loop-over-an-openai-compatible-endpoint.md), [the permission policy, approved 2026-12-20](ldatm-author-lean-loop.permission-policy.md).

**Where the build starts.** The spec was written against the branch `spec-track-a-claude-loop` at `127996e`, which holds step 1 and is not merged. The tracks plan builds this unit on a branch cut from `main` once step 1 is merged there (rule R1). The first build task re-grounds every path below (rule R9).

## 1. Design choices (least machinery that satisfies the criteria)

| # | Choice | The simpler thing, and why it wasn't taken |
|---|---|---|
| 1 | **One new folder, `src/adapters/lean/`, and no change to `drive.ts` or `src/ports/`.** The driver already drives any `AuthorLoop`, adds spend for a loop whose spend isn't `reported`, and defers an `ask` for a loop that has no gate of its own | Nothing simpler exists. Step 1's plan said step 2 would be "a new folder, one line in `LOOP_NAMES` and one in `cli.ts`"; this plan holds it to that |
| 2 | **A model client seam inside the folder, with one real form** (the HTTP client). The loop takes a client; the client takes a `fetch` | Calling `fetch` from the loop. Rejected (G1): every loop test would fake HTTP, and the loop would know status codes |
| 3 | **Replay is a stand-in for `fetch`, not a second client.** It plays written HTTP answers | A replay client beside the HTTP client. Rejected: the probe would then skip the request builder and the response parser |
| 4 | **One copy of the tool shapes and of the result wording,** in neutral files that both model loops import (`CQ-LL6`) | A copy in the lean folder. Rejected: about 250 more lines, and two places to change when a tool changes |
| 5 | **Strict input checks with the zod schemas the Claude path already has.** zod is one of the two runtime packages | A hand-written JSON Schema checker. Rejected: new code for a solved problem |
| 6 | **The saved conversation goes through a two-operation store the root hands in.** The file store is in the lean folder and built in `cli.ts` | The adapter writing the file itself. Rejected: the conformance suite checks that an adapter leaves the run folder empty, and that check should stand as written |
| 7 | **Saved only at a pause.** One file, overwritten at the next pause | Saving after every turn, for crash recovery. Rejected: no loop recovers a crashed segment today |
| 8 | **The Claude path's two resume prompts, unchanged,** filled by a loader in the lean folder | New prompt files. Rejected: a second set to keep in step |
| 9 | **No streaming, no trimming, no recorder, no intake agent** (spec §3, L17 to L20) | — |
| 10 | **Reading 1 is fixed in the viewer** by a second pairing pass (`CQ-LL8`) | Carrying the SDK's id through the Claude adapter. Rejected: it changes SDK options that AC-CA6.1 holds equal to today's |

## 2. Components and files

### 2.1 `src/`

| File | New or changed | What it holds |
|---|---|---|
| `src/tool-shapes.ts` | New (moved text) | The zod input shapes and strict schemas, moved from `adapters/claude-sdk/tools-sdk.ts`. Imports zod only |
| `src/tool-text.ts` | New (moved text) | The wording of a tool's result for a model, with the refusal advice, moved from the same file. Takes a helper result, gives text |
| `src/typed-redaction.ts` | New (moved text) | `redactTyped`, moved from `adapters/claude-sdk/loop.ts` |
| `src/adapters/claude-sdk/tools-sdk.ts` | Changed | Imports the two modules above. What it registers with the SDK is the same |
| `src/adapters/claude-sdk/loop.ts` | Changed | Imports `redactTyped` |
| `src/adapters/lean/loop.ts` | New | The `AuthorLoop`: the turn loop, caps, tool calls, pause, resume, read, model rows |
| `src/adapters/lean/client.ts` | New | The model client type, and the HTTP client. The only file that calls `fetch` |
| `src/adapters/lean/faults.ts` | New | DR-LL1 as a table and a function; the retry rule; the fault reason line |
| `src/adapters/lean/profiles.ts` | New | Reads and checks `.ldatm/model-profiles.json` (DR-LL2) |
| `src/adapters/lean/tool-defs.ts` | New | Builds the tool definitions from the allowed names, `TOOL_DESCRIPTIONS` and the shared shapes |
| `src/adapters/lean/state.ts` | New | The state store type, a file store, and the saved conversation's shape and hash (DR-LL4) |
| `src/adapters/lean/replay.ts` | New | The replay stand-in for `fetch` (DR-LL5) |
| `src/adapters/lean/prompts.ts` | New | Fills the two resume prompt files with a call id |
| `src/wire/limits.ts` | Changed | `LOOP_NAMES` gains `lean`; the numbers of DR-LL7; `DEVICE_WORDS` |
| `src/args.ts` | Changed | The `--replay` flag |
| `src/cli.ts` | Changed | The `lean` branch of the composition root, its refusals, and its label in the list of labels |

**Not changed:** `src/ports/*`, `src/stages/*`, `src/tools.ts`, `src/plan-schema.ts`, `prompts/*`, `src/adapters/scripted/*`, `src/adapters/events-file/*`, `package.json`, the lock file.

### 2.2 `test/`

| File | What it tests |
|---|---|
| `test/tool-shapes.test.ts` | The moved shapes are the ones `tools-sdk.ts` registers; the strict schemas refuse an extra field |
| `test/lean-profiles.test.ts` | DR-LL2 row by row, with a bad example of each rule |
| `test/lean-faults.test.ts` | DR-LL1 row by row |
| `test/lean-client.test.ts` | The request's shape; retries; timeouts; redirects; the size cap; the key never in a fault |
| `test/lean-tool-defs.test.ts` | The definitions for a full set and for a read segment's set, against a golden file |
| `test/lean-loop.test.ts` | AC-LL4, AC-LL5 and AC-LL7 with a scripted model client |
| `test/lean-pause.test.ts` | AC-LL6 with a memory store and a file store in a temporary folder |
| `test/conformance.test.ts` | Gains FF-30.1: the suite over the lean adapter and its three broken wrappers |
| `test/cli-loop.test.ts` | Gains AC-LL1's refusals and FF-30.8 |
| `test/e2e-lean.test.ts` | FF-30.2, AC-LL9 |
| `test/import-rules.test.ts` | Gains FF-30.3, FF-30.4, FF-30.6, FF-30.7 |
| `test/lean-secrets.test.ts` | FF-30.5 |
| `test/stage-claude-model-rows.test.ts` | AC-LL10.4 (reading 10) |
| `test/support/lean-scenarios.ts` | The conformance scenarios as endpoint answers |
| `test/fixtures/lean-probe.replay.json`, `lean-tool-defs.golden.json` | Written by hand; hold no run's text |

### 2.3 Outside the app

| File | Change | Whose |
|---|---|---|
| `tooling/ldatm-app/viewer/build_viewer.py`, `test_build_viewer.py` | The second pairing pass and its cases (reading 1) | The build's |
| `.ldatm/model-profiles.json` | New, with the exact text on the approval sheet | The owner's; created only to the accepted text |
| `tooling/ldatm-skills-bundle/_ldatm/schemas/stage-contract.json` | One name added to the author stage's `files`, and the skill copies synced | A helpers data file; only if `CQ-LL7` stands |
| The subjects workspace's `.eval/binding.toml` | Three paths added to each of two lines | The owner's; exact text on the approval sheet |
| `tooling/ldatm-app/README.md` | How to run the lean loop, fill a row, and run the probe | The build's |
| `docs/architecture/log.md`, `index.md`, ADR 0030's Compliance section | The record of what was built | The build's, apart from ADR text the owner accepts |

## 3. Data shapes the spec leaves to the plan

### 3.1 The model client

```ts
type ChatMessage =
  | { role: "system" | "user"; content: string }
  | { role: "assistant"; content: string; toolCalls: ToolCall[] }
  | { role: "tool"; toolCallId: string; content: string };
type ToolCall = { id: string; name: string; argumentsText: string };
type ToolDef = { name: string; description: string; parameters: Record<string, unknown> };
type ChatReply =
  | { ok: true; text: string; toolCalls: ToolCall[]; finish: string; usage?: { input: number; output: number } }
  | { ok: false; class: FaultClass; reason: string };
interface ModelClient {
  chat(input: { messages: ChatMessage[]; tools: ToolDef[]; deadline: number; signal: AbortSignal }): Promise<ChatReply>;
}
```

The HTTP client is built from a profile row, a `fetch`, an environment map, a clock and a sleep. All five are handed in, so tests use fakes for each. `chat` never throws.

### 3.2 The loop, in steps

1. **Start.** `first`: the conversation is the system prompt and the first message. `resume` or `read`: check the token's label, load and check the saved conversation, add the prompt.
2. **Before each model call:** the signal, the deadline, the turn cap, the spend cap, in that order. Any of them ends the segment (AC-LL4.1 to AC-LL4.5).
3. **Call the client.** If the signal or the deadline fired while the call was out, the segment ends as cancelled or on the time cap, whatever the client returned. Otherwise a fault ends the segment with that class. A reply with no token counts ends it (AC-LL4.6). Otherwise count the turn and add to the spend.
4. **Write the model row** when the reply holds text, redacted, with the finish reason. Tell the sink the turn first, so tool rows carry it. *(Re-ground how step 1's fix `CAF3` sets the turn for tool rows, and do the same.)*
5. **No tool call:** end `ended_without_finalize`.
6. **Each tool call, in order:** stop if the deadline or the signal has fired. Parse the arguments. A known name is checked against its strict schema; a failure is answered without dispatch. Otherwise call the dispatcher with the loop's own call id. Word the result with the shared function and add it to the conversation.
   - `fault` on the result: end as a fault.
   - `paused` on the result: answer the rest as not run, save, end `paused`.
   - `finalize` ok: end `finalized`.
7. **Back to 2.**

Everything in `run` is inside one `try`. A throw becomes a fault of class `other` with the turns counted so far.

### 3.3 The state store

```ts
interface LeanStateStore { save(text: string): void; load(): string | undefined }
```

One conversation per run, so no name is passed. The file store writes `<runDir>/lean-conversation.json` by a temporary file and a rename, mode `0600`. The memory store is a closure over one string, and the conformance factory shares one between the two adapter objects of the pause scenario.

### 3.4 The call id

`lean-<eight hex digits, new for each call of run>-<n>`. No counter is saved, and two segments can't give the same id.

### 3.5 The composition root's `lean` branch

In `cli.ts`, beside `scripted()`:

1. `--replay` given: check AC-LL1.6, read the replay file, build the stand-in, use a built-in profile named `replay` with zero prices and no key.
2. Otherwise: read the table, find the row, check AC-LL1.1 to AC-LL1.5.
3. Build the HTTP client, the file store and the adapter. Call the same `drive` entry the scripted branch calls, with `loopName: "lean"`, no `intake`, and `pauses: { labels: LOOP_LABELS, unlabelled: false, recall: "ask" }`. `callsModel` is set to what the driver means by it, which `LL10` reads: a live-mode run calls a model, and a replayed run doesn't.

The refusals return before step 3, so no client exists when one fires (FF-30.8).

### 3.6 The conformance factory

`test/support/lean-scenarios.ts` maps each of the suite's eight scenarios to a list of endpoint answers and gives a lean adapter over the HTTP client on a fake `fetch`, with a memory store. `fault_usage_limit` is a 402, `fault_auth` a 401, `fault_refusal` a reply with a refusal; each comes after one `observe` call, so the suite sees that `observe` ran once and wasn't repeated. `stall` is a `fetch` that never answers until aborted.

### 3.7 The viewer's second pass (reading 1)

In `join_events`, after the join by id:

1. Collect the events calls with no transcript partner and the transcript calls with no events partner.
2. Group both by joined segment, part, and tool name with the `mcp__ldatm__` prefix taken off.
3. In each group, walk both lists in order. A pair is made when the inputs are equal after the events file's redaction is applied to the transcript's input: an `act`'s `text` becomes `[typed]`, and its `text_env` becomes `[key]`.
4. A pair is shown once, with the transcript's result and the events row's input. What is left is counted `unmatched`, as today.

### 3.8 The reading-10 test

A faked `query()` (the `QueryFn` shape, typed with the SDK's own message types, as `test/support/world.ts` does) sends two assistant messages with text, one with a thinking block, and a tool use between them. The run goes through the author stage and the real events writer into a temporary folder. The test reads the file back and applies the FF-27.2, FF-27.3 and FF-27.5 checks to the `model_turn` and `thinking` rows. It is a fake `query()`, so no model, no key and no cost.

## 4. The design, in one picture

```
cli.ts (composition root)
  ├─ --loop claude-sdk → adapters/claude-sdk/   ─┐
  ├─ --loop scripted   → adapters/scripted/      ├─→ stages/drive.ts → ports (AuthorLoop,
  └─ --loop lean       → adapters/lean/          ─┘      ToolDispatcher, TraceSink)
        loop.ts ── ModelClient ── client.ts ── fetch ──→ the endpoint a profile row names
           │                          └── or replay.ts (written answers, no network)
           ├── state.ts store ──→ <run>/lean-conversation.json   (at a pause only)
           ├── tool-defs.ts ◄── src/tool-shapes.ts ──► adapters/claude-sdk/tools-sdk.ts
           └── src/tool-text.ts (one wording for both model loops)

Tools: loop → dispatcher (allowed set, rows) → tools.ts → Python helpers → device or fixture
```

## 5. Waves

Each wave is one unattended session, ends with a gate task, and is green before the next starts. Every check runs with no key and no device.

| Wave | What lands | Owner's seam in the wave |
|---|---|---|
| 0 | The owner's sitting: the approval sheet's answers. **Done 2026-12-20:** all 26 answered, no default changed | All |
| 1 | Re-grounding and the baseline; reading 1 in the viewer; reading 10's test | None |
| 2 | The shared tool modules and the redaction move, with step 1's parity record green; `limits.ts` numbers; the profile reader and the empty table; the fault table; the HTTP client; the replay stand-in | `tools-sdk.ts` changes (`CQ-LL6`); `.ldatm/model-profiles.json` to the accepted text |
| 3 | The tool definitions and their golden file; the loop without pause: turns, caps, tool calls, model rows, faults | None |
| 4 | The state store; pause, resume and read; the conformance suite over the lean adapter (FF-30.1) | None |
| 5 | `--replay`; the composition root's `lean` branch and its refusals; the contract table's one name; the fixture-mode probe (FF-30.2); FF-30.3 to FF-30.8 | The contract table (`CQ-LL7`) |
| 6 | The README; ADR 0030's Compliance filled in; the governance table reconciled; the eval binding's lines; the live-probe runbook; the hand-over | The eval binding's exact text; one eval version, cut by the owner after the run |

**After wave 6:** one code review session over the whole track (Stage 7), then one fix session (rule R8 of the tracks plan).

## 6. The governance table

| Id | What it checks | Kind | Wave | Blocks |
|---|---|---|---|---|
| FF-30.1 | The conformance suite passes for the lean adapter and fails for its three broken wrappers | Fixture | 4 | Yes |
| FF-30.2 | The fixture-mode probe ends `done`; without finalize, `failed` | Fixture | 5 | Yes |
| FF-30.3 | One source file calls `fetch`, under `src/adapters/lean/` | Reads source | 5 | Yes |
| FF-30.4 | The lean folder imports no vendor package and no other adapter | Reads source | 5 | Yes |
| FF-30.5 | A planted key value is in no file of the run folder and no log line | Fixture | 5 | Yes |
| FF-30.6 | No word of `DEVICE_WORDS` in the lean folder outside a comment | Reads source | 5 | Yes |
| FF-30.7 | The lean folder is within `LEAN_ADAPTER_MAX_LINES` | Reads source | 5 | Yes |
| FF-30.8 | A refused start calls no `fetch` | Fixture | 5 | Yes |
| FF-27.2, FF-27.3, FF-27.5 | Now also over the Claude adapter's model rows (reading 10) and a lean run's file | Fixture | 1, 5 | Yes |
| FF-28.1 to FF-28.3, FF-28.6 | Unchanged, and must stay green | Reads source | every wave | Yes |

## 7. Ask-first seams

| Seam | Why it needs the owner | Task |
|---|---|---|
| `tools-sdk.ts` changes | The eval binding names it | Wave 2, only if `CQ-LL6` stands |
| `.ldatm/model-profiles.json` | A new owner's file | Wave 2, to the accepted text |
| The stage contract table | A helpers data file; it starts an eval version | Wave 5, only if `CQ-LL7` stands |
| The eval binding's two lines | The subjects workspace's file | Wave 6, to the accepted text |
| One eval version | `version_files` changes | The owner cuts it after the run |
| ADR 0030 | Only the owner accepts an ADR | The sitting |
| The permission policy | Only the owner approves it | The sitting |
| A profile row, a key, a live run | A provider is named and data leaves the machine | Not in this plan |

## 8. Risks

The spec's §10 holds them. Two belong to the build itself:

- **The move in wave 2 changes what Claude reads.** Step 1's parity record holds the text of every tool result handed to the model, and the tool tests hold the registered shapes. Both must pass with import changes only. The move lands before any lean code, in its own tasks.
- **The plan names an API that isn't there.** The Stage-4 record lists what was probed. The first build task probes again.

## 9. Constitution check

- **Single responsibility:** the loop decides turns and caps; the client speaks HTTP; the dispatcher allows and records tools; the store keeps a paused conversation; the root decides which loop runs.
- **Dependency direction:** the lean folder depends on ports, wire and the neutral modules. Nothing but `cli.ts` knows it. It imports no other adapter.
- **Open/closed:** a third model family with another wire shape is a second client behind the same seam, and needs no change to the loop.
- **Liskov:** three adapters pass one suite.
- **Testability:** every check runs with no key, no network and no device. Time, sleep, `fetch` and the environment are handed in.
- **Security:** one file calls the network. The key lives in the environment and in one header. The policy table states what is sent and where.
- **Maintainability:** no package is added. The folder has a line limit as a tripwire.
- **Simplicity (A1):** no streaming, trimming, recorder or intake agent. The new abstraction, the model client, is the G1 case and is argued in §1, choice 2.

No CRITICAL finding is known at drafting. The Stage-4 record is in [the task list](ldatm-author-lean-loop.tasks.md).
