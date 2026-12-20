---
type: specification
title: 'Spec: track A, step 2 — the lean loop, our own Author loop over an OpenAI-compatible endpoint'
description: >-
  SPEC-OK 2026-12-20. EARS spec for unit A2 of the tracks plan: the first
  non-Claude Author loop, which the owner picked as T2-f. It is one more
  adapter behind the Author port, under src/adapters/lean/. It runs its own
  turn loop over an OpenAI-compatible chat endpoint through Node's fetch, with
  no new package. It counts turns, estimates spend from token counts and a
  price table, keeps a paused conversation in one file in the run folder, and
  offers the model only the tools the dispatcher allows for the segment. It
  writes model rows to the events file, passes the port's conformance suite,
  and is shown end to end on one test in fixture mode from a replay file, with
  no provider, no key and no device. Its first wave fixes open readings 1 and
  10 of the step before it. No provider or model is named, and the port's
  types don't change.
tags: [sdd, specification, mobile-test-automation, ldatm, author, ports-and-adapters, model-neutral, evals]
---

# Spec: track A, step 2 — the lean loop, our own Author loop over an OpenAI-compatible endpoint

**Status:** **SPEC-OK — 2026-12-20, by the owner.** Asked whether they accept the spec (item S1 of [the approval sheet](../plans/ldatm-author-lean-loop.approval-sheet.md)), the owner answered "Accept the spec". The owner answered all 26 items of the sheet the same day and changed no default; the sheet holds each answer in the owner's words. Agent-drafted on 2026-12-20. No code for it exists, and the build has not started.

| Date | Change |
|---|---|
| 2026-12-20 | First draft, from the code on the branch `spec-track-a-claude-loop` at `127996e`. |
| 2026-12-20 | SPEC-OK by the owner: "Accept the spec". The clarify defaults of §14 each carry the owner's answer. No default was changed, so no criterion, contract or number changed. |

**With it:** [the plan](../plans/ldatm-author-lean-loop.plan.md), [the task list](../plans/ldatm-author-lean-loop.tasks.md), [ADR 0030, Accepted 2026-12-20](../../architecture/adrs/application/mobile-test-automation/0030-run-our-own-author-loop-over-an-openai-compatible-endpoint.md), [the permission policy, approved 2026-12-20](../plans/ldatm-author-lean-loop.permission-policy.md) and [the approval sheet](../plans/ldatm-author-lean-loop.approval-sheet.md).

**Built on:** [the foundation spec](ldatm-author-port.spec.md) (the port), [track A, step 1](ldatm-author-claude-adapter.spec.md) (the Claude adapter and the one driver), ADRs [0027](../../architecture/adrs/application/mobile-test-automation/0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md), [0028](../../architecture/adrs/application/mobile-test-automation/0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md) and [0029](../../architecture/adrs/application/mobile-test-automation/0029-check-each-stage-in-and-out-from-one-contract-table.md), and [the brainstorm's §10](../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md).

**Ids.** Criteria `AC-LL`, contracts `DR-LL`, clarify defaults `CQ-LL`, fitness functions `FF-30.n` (ADR 0030), tasks `LL10` to `LL69`.

## 1. Problem and goal

**The problem.** Only one model family can author a test today. The foundation put the Author loop behind a port, and step 1 moved the Claude Agent SDK loop behind it. The second loop behind the port is still the scripted one, which calls no model. So nothing has shown that the port is enough for a model that isn't Claude, and hypothesis H9 (a non-Claude model can do the Author job) can't be probed at all.

**What the SDK does today that a loop of our own must do itself.** The turn loop, the turn cap and the spend cap, the list of tools offered to the model, input checks on each tool call, the paused session and its resume, retries, and the session transcript. These are hypotheses H3, H4 and H5 of the brainstorm.

**The goal.** One more adapter, the lean loop, that does those things in our own code over an OpenAI-compatible endpoint, with no new package. It is proven with no key and no device: unit tests on a faked `fetch`, the port's conformance suite, and one test run end to end in fixture mode from a replay file. A run with a real provider is the owner's, after the build, and is not part of this unit.

**Two leftovers of step 1 go first.** The owner picked open readings 1 and 10 for this unit's first wave (tracks plan, Q4). Reading 1: on a live Claude run most tool calls show twice in the run viewer. Reading 10: no FF-27 test runs the Claude adapter's model rows through the events file.

**What stays unproven.** That any non-Claude model can author a test (H9). The build shows the loop on written responses only.

## 2. Definitions

The foundation spec's §2 and step 1's §2 hold the terms. This spec adds:

| Term | Meaning |
|---|---|
| Lean loop | The adapter under `src/adapters/lean/` that implements `AuthorLoop` with its own turn loop. Loop name `lean`, label `ldatm-app/lean` |
| Endpoint | An HTTP server that answers `POST <base_url>/chat/completions` in the OpenAI chat-completions shape, with tool calls |
| Model client | The seam inside the lean adapter with one operation: send the conversation and the tool definitions, get one reply or one fault. The loop knows nothing of HTTP |
| HTTP client | The model client's one real form: it builds the request, calls `fetch`, retries, and classes errors |
| Profile | One row of the profile table `.ldatm/model-profiles.json`: what `--model` selects, and where and how that model is called (DR-LL2). The owner fills it. The build ships an empty table |
| Loopback host | `localhost`, `127.0.0.1` or `[::1]` |
| Replay file | A written list of endpoint responses, played in order by a stand-in for `fetch`. No network and no key (DR-LL5) |
| Fixture-mode probe | One end-to-end run of the lean loop on one test with `--fixture-source` and a replay file, through the stage, the port, the dispatcher, the events writer and the real contract checker |
| Live mode | The lean loop with the HTTP client on the real `fetch`. Reachable only with a profile row. Never run in this build |
| Saved conversation | The message list of a paused run, in `lean-conversation.json` in the run folder (DR-LL4) |
| State store | The small object the composition root hands the adapter to save and load the saved conversation. The adapter itself opens no file |
| Estimated spend | Token counts the endpoint reports, times the profile's prices. It is not a bill |
| Shared tool modules | `src/tool-shapes.ts` and `src/tool-text.ts`: the tool input shapes and the wording of a tool's result, moved out of the Claude adapter so both model loops use one copy |

## 3. What is in, and why: benefit, cost and verdict

Sizes are estimates. None was measured.

| # | Item | What it buys | What it costs | Verdict |
|---|---|---|---|---|
| L1 | The lean adapter: turn loop, caps, tools, pause and resume, model rows | The first proof the port holds for a non-Claude model, and the thing H9 is probed with | About 400 lines of our own loop code to keep. No vendor fixes it for us | In (owner's pick T2-f) |
| L2 | The model client seam, with the HTTP client behind it | Loop tests use plain objects, with no HTTP in them. A later wire format (another API shape) is a second client, not a second loop | One more type and one more file. Rejected simpler thing: `fetch` called from inside the loop, which puts HTTP fakes into every loop test (G1) | In |
| L3 | The profile table, shipped empty | No provider or model is pinned in code. Prices, the endpoint and the key's variable name are data the owner changes without a build | One new owner's file, and one more way a run can be refused | In |
| L4 | Spend estimated from token counts and the profile's prices; a reply with no token counts ends the run | The spend cap binds without an SDK (H3). A provider that reports nothing can't run uncapped | The estimate ignores cache discounts, so it reads high. A provider that reports no usage can't be used until a later change | In. The fail-closed choice is `CQ-LL4` |
| L5 | The tools offered to the model come from the dispatcher's allowed set for the segment, and nothing else decides (H4) | One tool rule for every loop. A read segment offers two tools, because the dispatcher allows two | None beyond L1 | In |
| L6 | Shared tool modules: the zod input shapes and the result wording move from `adapters/claude-sdk/tools-sdk.ts` to two neutral files, and both loops import them | The second model gets the same parameter schemas and the same refusal words as Claude, from one copy that can't drift. The lean loop checks inputs with the same strict schemas | It edits `tools-sdk.ts`, a file the eval binding names, so a new eval version follows, and two binding lines change. Rejected: a hand-written copy of the schemas and wording in the lean folder with a test that compares them (about 250 more lines and a second place to change) | In. The owner accepted the move and the binding text on 2026-12-20 (`CQ-LL6`) |
| L7 | The saved conversation in the run folder, written through a store the root hands in | Pause and resume with no SDK session (H5). The run folder stays the whole record of a paused run (ADR 0027). The adapter opens no file, so the conformance suite's check stands as written | One more file in the run folder that holds what the model saw, in clear. One new name in the stage contract table, which is a helpers change and so an eval version | In (`CQ-LL3`, `CQ-LL7`) |
| L8 | The resume and read prompts of the Claude path, used unchanged | No second set of prompts to keep in step. The same pause story for both models | The files are worded for a model that has a tool-call id; the lean loop gives its own id | In |
| L9 | A replay stand-in for `fetch`, and `--replay` on the command line for fixture runs | The fixture-mode probe of the owner's pick, with no provider and no key. The request builder and the response parser are inside the probe | One flag, one file format, about 40 lines | In |
| L10 | The conformance suite run against the lean adapter | The same eight scenarios the other two adapters pass. The port's promises are checked, not assumed | Scenario fakes for the endpoint, about half a day | In |
| L11 | Fitness functions FF-30.1 to FF-30.8 (§9) | Each rule of ADR 0030 has a test with a bad example | Eight short tests | In, one by one in §9 |
| L12 | Network safety in the HTTP client: redirects refused, a response size cap, a `Retry-After` cap, `https` unless loopback | A hostile or broken endpoint can't get the key sent elsewhere, fill memory, or stall a run | About 20 lines and four numbers in `limits.ts` | In |
| L13 | Reading 1: the run viewer pairs a lone events call with a lone transcript call (AC-LL10.1) | A live Claude run stops showing most tool calls twice | A second pass in `build_viewer.py` and its tests. No eval version: the viewer isn't in the binding | In (owner's pick Q4) |
| L14 | Reading 10: one test runs the Claude adapter's model rows through the stage and the events writer (AC-LL10.4) | FF-27.2, FF-27.3 and FF-27.5 cover the rows that only a Claude run writes | One test file with a faked `query()` | In (owner's pick Q4) |
| L15 | A check that no file under `src/adapters/lean/` names a device or a platform (FF-30.6) | The loop holds for iOS and Android by construction. ADR 0028 left this check "not written yet" for the second adapter | One test and a word list | In |
| L16 | Typed-text redaction moves from the Claude adapter's `loop.ts` to a neutral file both loops import | One redaction rule for model rows, in one place | A small move in a file the binding doesn't name | In |
| L17 | A recorder that saves a live run's responses as a replay file | A live probe could be replayed later for free | Nothing to record until a provider is named, and a new write of provider text to disk | Out for now (`CQ-LL9`) |
| L18 | Streaming responses | Words appear as they come, which the console's live view wants | A second response parser, and the trace sink would have to change, which amends ADR 0028 | Out. Named for the console thread |
| L19 | Trimming or summarising a long conversation | Long runs on a small context window | Real design work. A cut can drop what the model needs | Out. A context-length error ends the run as a fault (§10, R4) |
| L20 | An intake agent on the lean loop | Candidates from earlier runs for the second model | A second model-driven segment and its own prompt | Out. The root hands no intake agent, as for the scripted loop |
| L21 | Matching each replayed request against a recorded request | Would catch a replay file that has drifted from the prompts | Every prompt change breaks every replay file | Out |

## 4. Amendments by reference

### 4.1 What this spec reads or extends in accepted documents

No accepted document's text is edited. The owner confirmed each line below on 2026-12-20, through the approval sheet's items S1, C3, C8, E1, E2 and F2.

| Accepted text | How this spec reads or extends it | Why |
|---|---|---|
| Foundation spec, AC-AP7.7: "An adapter MUST write no file" | Read, for the lean adapter, as "the adapter opens no file itself". It saves the conversation through the state store the composition root hands it. The file store writes one file in the run folder (`CQ-LL3`) | The brainstorm's §10 puts the saved messages "beside `pause-state.json`". Step 1 read the same line for the SDK's transcript (`CQ-CA4`) |
| ADR 0028, the list of loops (`LOOP_NAMES`, the labels) | Gains `lean` and `ldatm-app/lean` | A new adapter is a new arm with its own label (H7) |
| ADR 0028, "runtime packages stay exactly two" (FF-28.6) | Unchanged. The lean loop adds none | The owner's pick: no library |
| ADR 0028, the port's types | Unchanged. If the build finds it needs a change, it stops and parks the task (tracks plan, R7) | The port is out of draft, so a change is an amendment the owner must accept |
| ADR 0029, the stage contract table, the author stage's `files` | Gains `lean-conversation.json` (`CQ-LL7`) | The table lists every file the author stage may leave |
| Eval binding, `prompt_files` and `version_files` | Gain the two shared tool modules and the lean adapter's tool definitions file (exact text on the approval sheet) | They hold what a model is shown |
| Step 1's spec, AC-CA10 and DR-CA4: the viewer joins a tool call by its call id, and a row with no partner is shown and counted | Extended: a call with no partner by id may be paired by segment, part, name and input (AC-LL10.1). One of step 1's viewer tests changes two assertions (AC-LL10.3) | The owner's pick Q4. Step 1 listed this as open reading 1 and left the choice of fix to the owner (`CQ-LL8`) |
| Step 1's spec, AC-CA6.1 (the Claude path's SDK options equal today's) | Unchanged. Moving the shapes and the wording changes where `tools-sdk.ts` gets them from, not what it registers | Held by step 1's own tests, which must pass unchanged |

### 4.2 What this spec does not touch

- The Claude path's permission policy, SDK options, hooks and prompts.
- The scripted loop.
- The Python helpers' code. One data file beside them gains one name (`CQ-LL7`).
- The device side: Appium, the simulator, the page source. The lean loop reaches a device only through the same eight tools.
- Open decisions T4, T7-c, T8-e and T9-d. Nothing here builds on them.
- Step 1's other ten open readings and its fix round's leftovers. They stay carried (§11).

## 5. Acceptance criteria

EARS notation. In each group the failure paths come first.

### AC-LL1 — The composition root: when the lean loop may start

- **AC-LL1.1 (IF, unknown model).** IF `--loop lean` is given without `--replay` and `--model` names no row of the profile table, THEN the app MUST exit 2 before any process is spawned and before any network call, and its message MUST name the model and the table's path.
- **AC-LL1.2 (IF, bad table).** IF the profile table can't be read, isn't schema 1, or holds a row that breaks DR-LL2, THEN the app MUST exit 2 in the same way, naming the row and the field. One bad row refuses the whole table.
- **AC-LL1.3 (IF, no key).** IF the selected row names `key_env` and that environment variable is unset or empty, THEN the app MUST exit 2 in the same way. The message names the variable and never a value.
- **AC-LL1.4 (IF, device run not allowed).** IF the run has no `--fixture-source` and the selected row's `device_runs` isn't `true`, THEN the app MUST exit 2 in the same way.
- **AC-LL1.5 (IF, data terms).** IF the selected row's host isn't a loopback host and the row has no `data_terms_accepted` date, THEN the app MUST exit 2 in the same way.
- **AC-LL1.6 (IF, replay misuse).** IF `--replay` is given without `--fixture-source`, or with `--resume`, or with a `--model` other than `replay`, or with a loop other than `lean`, or its file is outside the subjects root or isn't a replay file (DR-LL5), THEN the app MUST exit 2 in the same way. `--script` with `--loop lean` is refused too.
- **AC-LL1.7 (WHEN, composition).** WHEN `--loop lean` passes these checks, the composition root MUST build the lean adapter with: the HTTP client on the real `fetch`, or on the replay stand-in when `--replay` is given; a file state store on the run folder; no intake agent; pause rules that take a pause written under any known loop label and recall the `ask` call; and the same turn, read-turn and spend caps the Claude path gets.
- **AC-LL1.8 (Ubiquitous, run card).** A lean run's card MUST carry the label `ldatm-app/lean`, the model as `--model` gave it, and the eight registered tools.
- **AC-LL1.9 (Ubiquitous, nothing else moves).** With no `--loop`, the loop MUST stay `claude-sdk`. Every test of the Claude path and of the scripted loop that passes before this unit MUST pass unchanged after it, apart from the import paths L6 and L16 move.

### AC-LL2 — The model client over HTTP

- **AC-LL2.1 (IF, sign-in fault).** IF the endpoint answers 401 or 403, THEN the client MUST return a fault of class `auth` and MUST NOT retry.
- **AC-LL2.2 (IF, out of quota).** IF the endpoint answers 402, or 429 with an error code on the quota list of DR-LL1, THEN the client MUST return a fault of class `usage_limit` and MUST NOT retry.
- **AC-LL2.3 (IF, passing fault).** IF the endpoint answers any other 429, 408, or 5xx, or the connection fails, or one attempt times out, THEN the client MUST try again, up to `LEAN_ATTEMPTS` attempts in all. It waits for `Retry-After` when the endpoint sends one, no longer than `LEAN_RETRY_AFTER_MAX_MS`, and never past the segment's deadline. When the attempts are used up it MUST return `usage_limit` if the last answer was 429, and `retries_exhausted` otherwise.
- **AC-LL2.4 (IF, request refused).** IF the endpoint answers any other 4xx, THEN the client MUST return a fault of class `other` and MUST NOT retry.
- **AC-LL2.5 (IF, bad reply).** IF a 2xx body is larger than `LEAN_MAX_RESPONSE_BYTES`, isn't JSON, or holds no `choices[0].message`, THEN the client MUST return a fault of class `other`, reason `bad_response`, and MUST NOT retry.
- **AC-LL2.6 (IF, model refusal).** IF the message carries a `refusal` text or the finish reason is `content_filter`, THEN the client MUST return a fault of class `refusal` and MUST NOT retry.
- **AC-LL2.7 (IF, output cut).** IF the finish reason is `length`, THEN the client MUST return a fault of class `other`, reason `output_cut`. No tool call of that reply runs, because its arguments may be cut short.
- **AC-LL2.8 (IF, redirect).** IF the endpoint answers with a redirect, THEN the client MUST NOT follow it, and MUST return a fault of class `other`, reason `redirect`.
- **AC-LL2.9 (Ubiquitous, one request shape).** A model call MUST be one `POST <base_url>/chat/completions` with the body of DR-LL3, sent through Node's own `fetch`. Exactly one source file under `src/` calls `fetch` (FF-30.3).
- **AC-LL2.10 (Ubiquitous, one retry layer).** Retries MUST happen in the HTTP client and nowhere else in the lean adapter. One attempt MUST end after `LEAN_ATTEMPT_TIMEOUT_MS`, or at the segment's deadline if that is sooner.
- **AC-LL2.11 (Ubiquitous, fault wording).** A fault's reason MUST be built only from fixed words, the HTTP status, and the endpoint's error code when the code matches `^[A-Za-z0-9_.-]{1,64}$`. It MUST never hold the endpoint's message, a body, a header or a URL.

### AC-LL3 — Secrets, and what leaves the machine

- **AC-LL3.1 (Ubiquitous, the key).** The key MUST be read from the environment variable the profile row names, when a request is built. It MUST be sent only as the `Authorization` header of a request to that row's host. It MUST never appear in an events row, the app's log, a fault reason, the saved conversation, a replay file, a helper's arguments or an error (FF-30.5).
- **AC-LL3.2 (Ubiquitous, no file for the key).** The lean adapter MUST read no file to find a key. The owner exports the variable.
- **AC-LL3.3 (Ubiquitous, the address).** A row's `base_url` MUST be `https`, or `http` to a loopback host. It MUST hold no user name, password, query or fragment.
- **AC-LL3.4 (Ubiquitous, what is sent).** A request MUST hold only: the model's wire id, the system prompt, the conversation (the first message, the model's own turns, tool results, and the resume and read prompts), the tool definitions, and the fields of DR-LL3. No file, picture or other content of the run folder is sent.
- **AC-LL3.5 (Ubiquitous, no new path for a secret).** The lean loop MUST add no way for the value behind a `text_env` key to reach a request. It passes key names to the dispatcher and gets back what the helper returns, as every loop does.

### AC-LL4 — Turns and caps, with no SDK to count them (H3)

- **AC-LL4.1 (IF, no budget).** IF `caps.usd` is 0 or less when a segment starts, THEN the loop MUST end it `stopped: stop_loss_usd` with no model call.
- **AC-LL4.2 (IF, turn cap).** IF the segment's turns have reached `caps.turns`, THEN the loop MUST end it `stopped: max_turns` before another model call.
- **AC-LL4.3 (IF, spend cap).** IF the segment's estimated spend has reached `caps.usd`, THEN the loop MUST end it `stopped: stop_loss_usd` before another model call. The caps are checked before each model call, so the spend can pass the cap by one reply at most.
- **AC-LL4.4 (IF, time cap).** IF the segment has run for `caps.ms`, THEN the loop MUST abort a request in flight, MUST dispatch no further tool call, and MUST end it `stopped: stop_loss_minutes`, whatever the aborted request returned.
- **AC-LL4.5 (IF, cancel).** IF `cancel(runId)` is called or the segment's signal aborts, THEN the loop MUST end the segment `stopped: cancelled`, whatever an aborted request returned. A second cancel MUST do nothing.
- **AC-LL4.6 (IF, no token counts).** IF a reply holds no usable token counts (missing, not whole numbers, or negative), THEN the loop MUST end the segment as a fault of class `other`, reason `usage_missing`, with `usdMissing` set in its usage. It MUST NOT go on uncapped.
- **AC-LL4.7 (IF, anything unexpected).** IF anything inside `run` throws, THEN the loop MUST return a fault of class `other` with the turns that ran. `run` MUST never throw.
- **AC-LL4.8 (WHEN, a reply with no tool call).** WHEN a reply holds no tool call, the loop MUST end the segment `stopped: ended_without_finalize`.
- **AC-LL4.9 (WHEN, finalize).** WHEN the dispatcher's result for `finalize` is ok, the loop MUST end the segment `finalized` with no further model call. Later tool calls of the same reply don't run.
- **AC-LL4.10 (Ubiquitous, a turn).** One reply from the model is one turn.
- **AC-LL4.11 (Ubiquitous, the estimate).** A segment's spend MUST be the sum, over its replies, of input tokens times the row's input price plus output tokens times its output price. `capabilities().spend` MUST be `estimated`, so the driver adds each segment's spend to the run's.
- **AC-LL4.12 (Ubiquitous, output bound).** Each request MUST carry an output-token limit: the row's `max_output_tokens`, or `LEAN_MAX_OUTPUT_TOKENS`.

### AC-LL5 — Tools, with no SDK to hold the list (H4)

- **AC-LL5.1 (IF, a tool the segment may not call).** IF the model calls a name outside the segment's allowed set, THEN the loop MUST hand the call to the dispatcher, which refuses it and writes the refusal row. The loop MUST keep no allow list of its own.
- **AC-LL5.2 (IF, bad input).** IF a call's arguments aren't a JSON object, or fail that tool's strict schema, THEN the loop MUST NOT dispatch it. The model gets a result that names the tool and the first field at fault. No helper is spawned.
- **AC-LL5.3 (IF, the dispatcher reports a fault).** IF a tool result carries the dispatcher's `fault`, THEN the loop MUST end the segment as a fault of class `other`, as the scripted loop does.
- **AC-LL5.4 (Ubiquitous, what the model is offered).** The tool definitions in a request MUST be exactly the dispatcher's allowed names for that segment, each with its text from `TOOL_DESCRIPTIONS` and the JSON Schema of its shared input shape.
- **AC-LL5.5 (Ubiquitous, one at a time).** The tool calls of one reply MUST run one at a time, in the order given. Where the row allows the flag, the request asks the endpoint for one call per reply.
- **AC-LL5.6 (Ubiquitous, result wording).** The text the model gets for a tool result MUST come from the shared wording function, so the same helper result gives the same words on both model loops. The fixed words the lean loop itself gives the model (for a paused call, a call not run, and a refused input) MUST live in the same file, `src/tool-text.ts`, so every word a model reads from a tool is in a file the eval binding names.
- **AC-LL5.7 (Ubiquitous, call ids).** The id the loop gives the dispatcher for a call MUST be the loop's own, match `^[A-Za-z0-9_-]{1,128}$`, and be different for every call of a run. The endpoint's id is used only to pair a result with its call inside the conversation. It never reaches a helper.
- **AC-LL5.8 (Ubiquitous, no repeat).** The loop MUST never send a tool call to the dispatcher twice. A retry repeats a model request only.

### AC-LL6 — Pause, resume and read, with no SDK session (H5)

- **AC-LL6.1 (IF, another loop's token).** IF a resume or read start carries a token whose `adapter` isn't `ldatm-app/lean`, THEN the loop MUST return a fault of class `other` with no model call.
- **AC-LL6.2 (IF, no saved conversation).** IF the saved conversation is missing, can't be read, isn't schema 1, or its hash isn't the one in the token, THEN the loop MUST return a fault of class `other` with no model call.
- **AC-LL6.3 (IF, the save fails).** IF the store can't save the conversation at a pause, THEN the loop MUST return a fault of class `other`, reason `state_write`. It MUST NOT report a pause it can't resume.
- **AC-LL6.4 (WHEN, a tool result says paused).** WHEN the dispatcher's result carries `paused`, the loop MUST: answer that call in the conversation with fixed words that name the loop's call id; answer every later call of the same reply as not run; save the conversation; and return `paused` with that kind and a token whose `opaque` is the file's name and the saved text's hash.
- **AC-LL6.5 (WHEN, resume).** WHEN a segment starts as `resume`, the loop MUST load and check the saved conversation, add the recall prompt filled with the paused call's id as the next message, and go on. The person's answer reaches the model as the `ask` tool's result, never as a prompt.
- **AC-LL6.6 (WHEN, read).** WHEN a segment starts as `read`, the loop MUST load and check the saved conversation, add the read prompt, and run with the dispatcher's allowed set for that segment. It MUST save the conversation only if the segment ends paused, and then return the new `opaque`. A read segment that ends any other way leaves the saved conversation as it was.
- **AC-LL6.7 (Ubiquitous, the store).** The adapter MUST save and load only through the state store it was handed. The file store MUST write exactly one file, `lean-conversation.json` in the run folder, by a temporary file and a rename, readable by the owner only.
- **AC-LL6.8 (Ubiquitous, a new process).** A pause MUST be resumable by a new adapter object in a new process, from the token and the store alone.
- **AC-LL6.9 (Ubiquitous, the token).** The token's `opaque` MUST hold no text of the conversation. It is passed to a helper as an argument and written into `agent-session.json`.

### AC-LL7 — Model rows

- **AC-LL7.1 (IF, the sink fails).** IF the trace sink throws, THEN the loop MUST end the segment as a fault with the turns that ran.
- **AC-LL7.2 (WHEN, the model says something).** WHEN a reply holds text, the loop MUST write one `model_turn` row with the part (`author`, or `read` on a read segment), the turn, the text and the reply's finish reason.
- **AC-LL7.3 (Ubiquitous, typed text).** Text the run typed through `act` MUST appear in a model row as `[typed]`, by the same rule as the Claude path, from one shared function.
- **AC-LL7.4 (Ubiquitous, tool rows).** Every tool row of a reply MUST carry that reply's turn, whether or not the reply held text.
- **AC-LL7.5 (Ubiquitous, no thinking rows).** The lean loop MUST write no `thinking` row, and `capabilities().thinking` MUST be `false`. Reasoning text an endpoint may send beside the reply is dropped.
- **AC-LL7.6 (Ubiquitous, the events rules).** FF-27.2, FF-27.3 and FF-27.5 MUST hold for the events file of a lean run.

### AC-LL8 — The port

- **AC-LL8.1 (Ubiquitous, conformance).** The port's conformance suite MUST pass for the lean adapter in all eight scenarios, with a new adapter object for the resume, and MUST fail for each of the three broken wrappers around it (FF-30.1).
- **AC-LL8.2 (Ubiquitous, what it reports).** `capabilities()` MUST return `pause: true`, `read: true`, `thinking: false`, `spend: "estimated"`.
- **AC-LL8.3 (Ubiquitous, no port change).** No file under `src/ports/` changes in this unit.
- **AC-LL8.4 (Ubiquitous, the import rules).** The lean adapter MUST import nothing from another adapter's folder, and nothing outside `src/cli.ts` imports it (FF-28.3, unchanged). The vendor SDK is not imported under `src/adapters/lean/` (FF-30.4).

### AC-LL9 — The fixture-mode probe

- **AC-LL9.1 (IF, the replay runs out).** IF the loop asks for a reply and the replay file has none left, THEN the stand-in MUST answer so that the client returns a fault of class `other`, reason `replay_exhausted`.
- **AC-LL9.2 (Ubiquitous, the probe).** One test MUST run the lean loop on one test's fixture end to end, with a replay file and no key: through the author stage, the port, the dispatcher, the events writer and the real contract checker. The story is a pause, a resume in a new call, and a finish with the outcome `done` (FF-30.2).
- **AC-LL9.3 (Ubiquitous, the probe can fail).** The same story with finalize left out MUST end `failed` with `exit_check_failed`.
- **AC-LL9.4 (Ubiquitous, the run folder).** After the probe, the run folder MUST hold no file the stage contract table doesn't list.
- **AC-LL9.5 (Ubiquitous, no network).** With `--replay`, the app MUST make no network call and read no key.
- **AC-LL9.6 (Ubiquitous, the caps through the stage).** A second story MUST show the turn cap and the spend cap ending a lean run through the stage, with the spend of two segments added.

### AC-LL10 — The first wave: readings 1 and 10 of step 1

- **AC-LL10.1 (WHEN, a lone pair).** WHEN the run viewer joins an events file with an SDK transcript, and a tool call in the events file and a tool use in the transcript have no partner by id, the viewer MUST show them as one call if they are in the same segment and part, have the same tool name once the `mcp__ldatm__` prefix is taken off, and have the same input once the events file's redaction is applied to the transcript's input. Pairs are made in order.
- **AC-LL10.2 (IF, no such partner).** IF a call has no partner by that rule, THEN the viewer MUST show it once and count it under `unmatched`, as today.
- **AC-LL10.3 (Ubiquitous, nothing else in the viewer changes).** Calls already joined by id MUST be shown as today. The viewer's existing tests MUST pass unchanged, apart from one: `test_ca61_with_both_sources_…` records today's double showing of an `act` call under two ids. Its assertions on that pair and on the count change to the new rule, and no other assertion does.
- **AC-LL10.4 (Ubiquitous, the Claude adapter's model rows).** One test MUST run the Claude adapter with a faked `query()` that sends assistant text and thinking, through the author stage and the real events writer, and MUST check the `model_turn` and `thinking` rows it leaves against FF-27.2, FF-27.3 and FF-27.5, with their part and turn. The test MUST fail on a bad example of each rule.

### AC-LL11 — Boundaries

- **AC-LL11.1 (Ubiquitous, both platforms).** A file under `src/adapters/lean/` MUST NOT name a device, a platform or a device driver outside a comment (FF-30.6).
- **AC-LL11.2 (Ubiquitous, no pin).** A file this unit adds MUST NOT name a provider or a model, apart from the words `replay` and `scripted`, and the wire shape's own name, OpenAI-compatible. The profile table ships with no row.
- **AC-LL11.3 (Ubiquitous, no new package).** `package.json` and the lock file MUST be unchanged (FF-28.6).
- **AC-LL11.4 (Ubiquitous, size).** The source files under `src/adapters/lean/` MUST hold no more than `LEAN_ADAPTER_MAX_LINES` lines together (FF-30.7).
- **AC-LL11.5 (Ubiquitous, no live run in a gate).** A test or gate of this unit MUST NOT call a network address, read a key, or start a device.

## 6. Contracts

### DR-LL1 — From an HTTP answer to a fault class

| Answer | Class | Retry | Reason line |
|---|---|---|---|
| 401, 403 | `auth` | no | `http_<status>` and the code |
| 402 | `usage_limit` | no | same |
| 429 with a code on the quota list | `usage_limit` | no | same |
| 429, any other | `usage_limit` when attempts run out | yes | same |
| 408, 5xx | `retries_exhausted` when attempts run out | yes | same |
| Connection failure, attempt timeout | `retries_exhausted` when attempts run out | yes | `network` or `timeout` |
| Redirect | `other` | no | `redirect` |
| Any other 4xx | `other` | no | `http_<status>` and the code |
| 2xx, body too large, not JSON, or no message | `other` | no | `bad_response` |
| 2xx with a refusal, or finish `content_filter` | `refusal` | no | `refusal` |
| 2xx with finish `length` | `other` | no | `output_cut` |

The quota list is a constant in the lean adapter: the error codes that mean "no credit left" in the OpenAI error shape. It is data and can grow when a provider is named.

**What the driver does with each class is unchanged.** `usage_limit` and `auth` end the run `api_stop`, exit 4. `retries_exhausted` ends it `runner_error`, exit 1. That a provider outage is classed as a runner error is carried, not changed here (§11).

### DR-LL2 — The profile table

`.ldatm/model-profiles.json`. Shipped as `{"schema": 1, "profiles": []}`.

| Field | Rule |
|---|---|
| `name` | Required. What `--model` selects and what the run records. Unique in the table. Not `replay` and not `scripted` |
| `model` | Required. The id sent to the endpoint |
| `base_url` | Required. AC-LL3.3 |
| `key_env` | The name of an environment variable. Required unless the host is a loopback host. Matches `^[A-Z][A-Z0-9_]*$` |
| `usd_per_mtok_in`, `usd_per_mtok_out` | Required. Numbers, 0 or more: US dollars per million tokens |
| `max_output_tokens` | Optional whole number above 0 |
| `one_call_per_reply` | Optional. `true` sends `parallel_tool_calls: false` |
| `data_terms_accepted` | An ISO date. Required unless the host is a loopback host (AC-LL1.5) |
| `device_runs` | Optional. `true` lets the row run against a device. Default: fixture runs only |

A field outside this list refuses the row. **A name's meaning must not change:** once a run has recorded a name, the row keeps its `model` and `base_url`, and a different model gets a new name. No code checks this. The table is in Git, so its history shows a change.

### DR-LL3 — The request

`POST <base_url>/chat/completions`, `Content-Type: application/json`, `Authorization: Bearer <key>` when the row has `key_env`, redirects refused.

Body: `model`, `messages`, `tools` (each `{"type": "function", "function": {name, description, parameters}}`), `max_tokens`, `stream: false`, and `parallel_tool_calls: false` when the row asks for it. Nothing else. No sampling field is sent, so the endpoint's defaults apply.

Messages use four roles: `system` (the system prompt, once, first), `user` (the first message, and each resume or read prompt), `assistant` (the model's reply, with its `tool_calls`), and `tool` (one per tool call, with the call's `tool_call_id`).

Read from the reply: `choices[0].message.content`, `.tool_calls[].id`, `.function.name`, `.function.arguments`, `.refusal`, `choices[0].finish_reason`, `usage.prompt_tokens`, `usage.completion_tokens`, and on an error `error.code` or `error.type`.

### DR-LL4 — The saved conversation

`lean-conversation.json`: `{"schema": 1, "label": "ldatm-app/lean", "model": <name>, "messages": [...], "paused_call": {"id": <loop's call id>, "name": "ask"}}`.

It holds what the model was sent and what it said, in clear, so it holds screen text and typed text. It holds no key. It is written only at a pause and never deleted by the loop. The token's `opaque` is `lean-conversation.json#<sha256 of the file's text>`.

### DR-LL5 — The replay file

`{"schema": 1, "replies": [{"status": 200, "headers": {}, "body": {...}}, ...]}`. Each entry is one HTTP answer, played in order. The file must be under the subjects root when given on the command line. The build's own replay files are written by hand, sit under `test/fixtures/`, and hold no text from any run.

### DR-LL6 — Refusals at the root

Every refusal of AC-LL1.1 to AC-LL1.6 exits 2 with the outcome `gate_refused`, spawns no process, makes no network call and writes no events file, as the scripted loop's refusals do (FF-28.5).

### DR-LL7 — Numbers

In `src/wire/limits.ts`. The values are first guesses. The owner accepted them on 2026-12-20 (`CQ-LL10`). The same day, during the build, the owner raised `LEAN_ADAPTER_MAX_LINES` from 700 to 900; no other number changed.

| Name | Value | What it bounds |
|---|---|---|
| `LEAN_ATTEMPTS` | 3 | Attempts for one model call |
| `LEAN_ATTEMPT_TIMEOUT_MS` | 120 000 | One attempt |
| `LEAN_RETRY_AFTER_MAX_MS` | 60 000 | The longest wait an endpoint can ask for |
| `LEAN_MAX_RESPONSE_BYTES` | 4 194 304 | One reply's body |
| `LEAN_MAX_OUTPUT_TOKENS` | 4 096 | One reply, when the row gives no number |
| `LEAN_ADAPTER_MAX_LINES` | 900. Accepted as 700; raised by the owner, 2026-12-20: "Raise it to 900 (Recommended)" | The lean adapter's source, all files together |
| `DEVICE_WORDS` | a list | The words FF-30.6 looks for |

The brainstorm's §10 guessed about 300 lines for the loop and said to stay under 400. That guess left out the profile table, the state store, the replay stand-in and the tool definitions, so the limit here was 700 for the whole folder when the owner accepted the numbers. **Owner, 2026-12-20, during the build:** asked "The lean loop's folder is at 576 of its 700 lines, and wave 4 (the state store, the prompts loader, pause, resume and read) is likely to need 200 to 260 more. What should the limit be?", the owner answered "Raise it to 900 (Recommended)". The limit is 900 for the whole folder. It is a tripwire, not a target.

## 7. The port

**No type under `src/ports/` changes.** The lean adapter implements `AuthorLoop` as it stands. It uses `SegmentInput.modelId` as the profile name, `ToolResult.helper` for the result wording, `ToolResult.paused` and `ToolResult.fault` as the scripted loop does, and `ResumeToken.opaque` for the saved conversation's reference.

**What the state store is, and why it isn't a port.** It has two operations, save and load by name. It is defined in the lean adapter's folder and built by the composition root. Only one adapter needs it, so it stays out of `src/ports/` (A1). If a second adapter needs it, promoting it is an amendment to ADR 0028.

## 8. Permission policy

[The policy table](../plans/ldatm-author-lean-loop.permission-policy.md) was **approved by the owner on 2026-12-20** ("Approve the policy"). It adds one loop's rows. The Claude path's approved policy and the scripted loop's approved policy are not changed. In one line, at the strength of its weakest row: the lean loop can reach a device only through the eight tools and their helpers' own refusals, and it sends what the model sees to whichever endpoint the owner's profile row names.

## 9. Fitness functions

Each is a test with a bad example. Ids belong to ADR 0030.

| Id | Rule | Benefit | Cost | Verdict |
|---|---|---|---|---|
| FF-30.1 | The conformance suite passes for the lean adapter and fails for each of the three broken wrappers | The port's promises hold for the third adapter | Scenario fakes | In |
| FF-30.2 | The fixture-mode probe: one lean run end to end from a replay file ends `done`; without finalize it ends `failed` | The whole path is exercised with no key | One replay file by hand | In |
| FF-30.3 | Exactly one source file under `src/` calls `fetch`, and it is under `src/adapters/lean/` | Every network call the app makes is in one place to review | One test, in the shape of FF-27.1 | In |
| FF-30.4 | No file under `src/adapters/lean/` imports a vendor package or another adapter | The lean loop can't lean on the SDK by accident | Mostly FF-28.1 and FF-28.3 already; one added case | In |
| FF-30.5 | A planted key value appears in no file of the run folder and in no captured log line, across a finish, a pause and each fault | The key can't leak into the record | One test with a marker string | In |
| FF-30.6 | No file under `src/adapters/lean/` holds a word of `DEVICE_WORDS` outside a comment | Both platforms, by construction | One test and a list | In |
| FF-30.7 | The lean adapter's source is within `LEAN_ADAPTER_MAX_LINES` | A tripwire: "lean" stays true or someone decides otherwise | One test. A limit can be gamed by long lines | In, as a tripwire |
| FF-30.8 | With no profile row, or a refused row, no `fetch` is called | A refusal costs nothing and sends nothing | One test over AC-LL1's cases | In |
| — | A generated-schema golden file for the tool definitions | A change in what the model is offered shows in a diff | One fixture file to refresh on purpose | In, as part of FF-30.2's wave |
| — | A test that the two model loops word the same helper result the same way | Would guard a second copy | With L6 there is one function, so the test would compare a thing with itself | Out. In only if the owner picks the hand-written copy (`CQ-LL6`) |

FF-28.6 (two runtime packages), FF-28.1 to FF-28.3 (imports) and FF-27.1 to FF-27.6 (the events file) stay as they are and must keep passing.

## 10. Risks

| # | Risk | What limits it |
|---|---|---|
| R1 | A real endpoint refuses a construct in the generated JSON Schemas (a strict union, a tuple) | Not seen until a provider is named. It ends as a fault of class `other` with the status and code. A fix is a change in the definitions file, behind the golden file |
| R2 | "OpenAI-compatible" differs between providers: the output-limit field's name, whether `parallel_tool_calls` is known, how a refusal is sent | The profile row carries the two flags known today. Anything else is found in the owner's live probe and added as data |
| R3 | A model on this loop authors worse than Claude, or can't form tool calls | That is what H9's probe is for. The build doesn't claim otherwise |
| R4 | A long run outgrows the model's context window. The SDK compacts; the lean loop doesn't | The endpoint answers 400 and the run ends as a fault. The turn cap bounds the growth. Trimming is deferred (L19) |
| R5 | The saved conversation holds screen text in clear in the run folder | The run folder already holds the page sources (`sources/`). The file is owner-readable only, and nothing from a run folder enters this repository |
| R6 | Moving the shapes and wording out of `tools-sdk.ts` changes the Claude path by accident | Step 1's parity tests and the tool tests must pass unchanged. The move is its own task, done before any lean code |
| R7 | The estimate is wrong: prices in the row are stale, or the endpoint's token counts differ from its bill | The turn cap and the time cap don't depend on prices. The policy table says the spend cap is an estimate |
| R8 | A hostile or broken endpoint sends tool calls of its own choosing | It can call only what the dispatcher allows, with inputs the strict schemas pass, and the helpers' refusals still apply. See the policy table's exposure section |
| R9 | The viewer's new pairing joins two calls that aren't the same call | It pairs only on the same segment, part, name and input, in order, and only calls that have no partner by id |
| R10 | The build's first session finds the branch has moved under these documents | Rule R9 of the tracks plan: the first task re-grounds every path and API the plan names |

## 11. Deferred and carried

| Item | Where it goes |
|---|---|
| A run against a named provider, on a fixture and then on a device | The owner's, after the build. The task list's last wave leaves a short runbook |
| H9: a matched set of runs across models | After a provider is named. Never pooled with Claude's arm (H7) |
| A recorder for replay files (L17) | With the first live probe |
| Streaming (L18) | The console thread. It needs a trace sink change, so an ADR 0028 amendment |
| Conversation trimming (L19) | When a run first ends on a context-length error |
| An intake agent on a non-Claude model (L20) | Not asked for |
| A provider outage ends `runner_error`, exit 1, where `infra` would read better | Carried. It changes the accepted reason table |
| A tool call refused for its input shape leaves no events row, on either model loop | Carried. The Claude path behaves the same way today |
| The helpers the app starts inherit the app's environment, so a model key in it reaches them, as the Claude key does today | Carried. Taking the variable out of the environment once it is read is a small change, not asked for here |
| Step 1's open readings 2 to 9, 11 and 12, and its fix round's leftovers (3(b), 6, nits 7 to 14) | Carried as they stand in step 1's task list |
| The device-word check for the folders outside `src/adapters/lean/` | Carried. This unit writes it for the new folder only |
| Prompt caching, pictures, a proxy in front of several providers, a shared tool server (T5-b) | Not asked for |

## 12. Traceability

| Source | Criteria | Tasks |
|---|---|---|
| Owner's pick T2-f: the lean loop of §10, no library | AC-LL2, AC-LL4 to AC-LL8, AC-LL11.3 | `LL20`–`LL49` |
| "probed on one test in fixture mode" | AC-LL9 | `LL50`–`LL59` |
| Tracks plan Q4: readings 1 and 10 first | AC-LL10 | `LL10`–`LL19` |
| H3: caps without an SDK | AC-LL4 | `LL33`, `LL54` |
| H4: the allowed set lives in the dispatcher | AC-LL5.1, AC-LL5.4 | `LL30`, `LL32` |
| H5: an opaque, adapter-owned pause token | AC-LL6 | `LL40`–`LL43` |
| H7: a new adapter is a new arm | AC-LL1.8, DR-LL2 | `LL51` |
| The owner's rule: no pinned agent or model | AC-LL11.2, DR-LL2 | `LL23`, the gates |
| The owner's rule: both platforms | AC-LL11.1 | `LL55` |
| Never print a secret | AC-LL3, AC-LL2.11 | `LL24`, `LL25`, `LL56` |
| ADR 0028: retries in one layer; fault classes | AC-LL2, DR-LL1 | `LL24`, `LL25` |
| ADR 0027: the run folder is the record | AC-LL6.7, AC-LL7 | `LL40`, `LL34` |
| ADR 0029: the contract table lists every file | AC-LL9.4 | `LL52` |

## 13. Non-goals

- Naming, calling or evaluating any provider or model.
- Changing the port, the driver's rules, the Claude path's behaviour or the scripted loop.
- Any console, viewer feature or report beyond reading 1.
- Making the lean loop the default.

## 14. Clarify

**No question was left without a safe default.** Each default below was taken so the documents could be finished. The owner answered each on 2026-12-20, on [the approval sheet](../plans/ldatm-author-lean-loop.approval-sheet.md), and changed none. The owner's words follow each one.

- **`CQ-LL1`. The name.** Loop `lean`, label `ldatm-app/lean`, folder `src/adapters/lean/`. **Owner, 2026-12-20:** "Keep 'lean'".
- **`CQ-LL2`. Where the profile table lives.** `.ldatm/model-profiles.json` in this repository, shipped empty. The other place is the subjects workspace, which has no review history for it. **Owner, 2026-12-20:** "In this repository".
- **`CQ-LL3`. Where a paused conversation lives.** One file in the run folder, written through a store, with AC-AP7.7 read as "the adapter opens no file itself". The other place is a folder outside the run folder, which splits a paused run's record in two. **Owner, 2026-12-20:** "One file in the run folder".
- **`CQ-LL4`. A reply with no token counts.** The run ends as a fault. The other choice estimates from the text's length and goes on. **Owner, 2026-12-20:** "End the run".
- **`CQ-LL5`. Device runs.** A profile row runs on fixtures only unless it says `device_runs: true`. **Owner, 2026-12-20:** "Fixtures only by default".
- **`CQ-LL6`. One copy of the tool shapes and result wording.** They move to two neutral files that both loops import, which edits `tools-sdk.ts` and starts an eval version. The other choice is a hand-written copy in the lean folder with a comparing test, which edits no Claude file. **Owner, 2026-12-20:** "Accept the move".
- **`CQ-LL7`. The contract table.** `lean-conversation.json` is added to the author stage's `files`. The other choice leaves the table alone and lets the lean probe's folder check allow that one name. **Owner, 2026-12-20:** "Accept the new name".
- **`CQ-LL8`. Reading 1 is fixed in the viewer.** The other way takes the SDK's id inside the Claude adapter, which changes the SDK options that AC-CA6.1 holds equal to today's and touches the approved Claude policy. **Owner, 2026-12-20:** "In the viewer".
- **`CQ-LL9`. No recorder now.** **Owner, 2026-12-20:** "No recorder now".
- **`CQ-LL10`. The numbers of DR-LL7.** **Owner, 2026-12-20:** "Accept the numbers". **Owner, 2026-12-20, later, during the build of wave 4:** asked what the folder's line limit should be, with the folder at 576 of its 700 lines: "Raise it to 900 (Recommended)". `LEAN_ADAPTER_MAX_LINES` is 900. The other numbers stand as accepted.
- **`CQ-LL11`. With `--replay`, the model must be `replay`.** So a replayed run is never counted with a real model's runs. **Owner, 2026-12-20:** "Yes, always 'replay'".
- **`CQ-LL12`. Data terms.** A row for a host that isn't on this machine needs the date the owner accepted that provider's terms. The app can't check the terms themselves. **Owner, 2026-12-20:** "Yes, require the date".
