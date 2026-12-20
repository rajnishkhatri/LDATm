---
type: plan
title: 'Permission policy: the lean loop behind the Author port'
description: >-
  Approved by the owner on 2026-12-20. The permission policy table for the lean loop, the
  first Author loop that is not built on the Claude Agent SDK: our own loop
  over an OpenAI-compatible endpoint. One row per capability, with the
  mechanism, what it guarantees and its gap, then what an instruction hidden
  in untrusted text could make the loop do. No code for it exists. The Claude
  path's policy and the scripted loop's policy are not changed.
tags: [sdd, plan, mobile-test-automation, ldatm, author, permissions, model-neutral]
---

# Permission policy: the lean loop behind the Author port

**Approval: approved by the owner on 2026-12-20,** in their words: "Approve the policy" (item S5 of [the approval sheet](ldatm-author-lean-loop.approval-sheet.md)). Agent-drafted the same day with [the lean loop's spec](../specs/ldatm-author-lean-loop.spec.md). The table is as it was when the owner was asked. No code for it exists yet, so nothing here has been run.

**Scope.** The lean loop of [ADR 0030](../../architecture/adrs/application/mobile-test-automation/0030-run-our-own-author-loop-over-an-openai-compatible-endpoint.md): the adapter under `src/adapters/lean/`, its HTTP client, its state store, and the `lean` branch of the composition root.

**The Claude path and the scripted loop are not in this table.** Their policies are [the approved table of 2026-12-08](ldatm-author-agent.permission-policy.md) with the rows later specs added, and [the scripted loop's approved table](ldatm-author-port.permission-policy.md). This unit changes neither. It moves the tool input shapes and the wording of tool results out of `tools-sdk.ts` into shared files, and what the Claude path registers with the SDK stays the same.

**This loop has no SDK beneath it.** On the Claude path the SDK's permission mode, its empty built-in tool list and the closed-set guard sit under the dispatcher. Here the dispatcher's allowed set and the strict input schemas are the only layer. Every row below is written with that in mind.

## What the code will enforce, at the strength of its weakest row

**The lean loop can act on a device only through the eight tools and the helpers' own refusals, and it sends everything the model reads to whichever endpoint the owner's profile row names.** It has no shell, no file tool and no web tool. It writes one file. Its spend cap is an estimate. From the command line it runs on a recorded screen only, unless a row says it may run on a device.

## The policy table

| # | Capability | Decision | Mechanism | Guarantee | Gap / note |
|---|---|---|---|---|---|
| 1 | Calling a network address | allow, one address | The address comes only from the selected profile row. One source file calls `fetch` (FF-30.3). Redirects are refused. `https`, or `http` to a loopback host | The app calls no host that a row the owner wrote doesn't name. A refused start calls nothing (FF-30.8) | The app can't know who answers at that address. A wrong row sends run content to the wrong place; the table is in Git and each change is the owner's to review |
| 2 | Sending run content to a provider | allow, with the owner's dated acceptance | A row for a host off this machine needs `data_terms_accepted`. The request holds only the conversation and the tool definitions (AC-LL3.4) | Nothing is sent without a row. No file or picture is sent | The conversation holds the test's prose, screen text, typed text and a person's answers. What the provider keeps, and for how long, is outside the app |
| 3 | The provider's key | allow, in one header | Read from the environment variable the row names, when a request is built | It is in no events row, log line, fault reason, saved conversation, replay file or command line (FF-30.5) | It is in the process environment, and the helpers the app starts inherit that environment, as they inherit the Claude key today. Not changed here (spec §11) |
| 4 | The eight tools | allow, the segment's set only | The dispatcher's allowed set. The model is offered only that set. A call outside it reaches the dispatcher and is refused there. Inputs are checked against strict schemas before dispatch | A read segment can call `ask` and `read_answer` and nothing else. A field outside a tool's shape never reaches a helper | One layer, where the Claude path has the SDK beneath it |
| 5 | Acting on a device (`act`) | allow on a fixture; on a device only when the row says so | The composition root refuses a run with no `--fixture-source` unless the row has `device_runs: true` (AC-LL1.4). The helpers' own refusals are unchanged | From the command line, a row without the flag reaches no device | Code that calls the stage function directly skips the root's check. Only tests do |
| 6 | Typing a credential | allow by key name only | Unchanged: the model passes a key's name in `text_env`, and the helper types the value | The value isn't in a tool result, so it isn't in a request | The lean loop adds no check of its own; it relies on today's helper rule |
| 7 | Asking a person, and the end review | a person decides | Unchanged: the driver's pause and the helper's ask store. The loop saves the conversation and returns | The model can't answer its own question: an answer binds only through the helper | The person sees the question as the helper shows it, as on every loop |
| 8 | Writing files | deny, apart from one | The adapter opens no file. The root's store writes `lean-conversation.json` in the run folder, owner-readable only | The conformance suite's check that an adapter leaves the run folder empty passes with a memory store | The file holds screen text and typed text in clear. A paused run's folder already holds the page sources |
| 9 | Reading files | allow, four kinds | The profile table, the two resume prompts, a replay file under the subjects root, the saved conversation | The loop reads nothing else. A saved conversation whose hash isn't the token's is refused | — |
| 10 | A shell, file tools, the web, running code | deny | None is offered to the model, and the dispatcher knows no such name | Removed: the model can't call what isn't there | — |
| 11 | Spending | allow, under three caps | A turn count, a time limit, and a spend estimate from the endpoint's token counts and the row's prices. Checked before each model call. A reply with no token counts ends the run | The run stops before the next call once a cap is reached | The spend can pass its cap by one reply. It is an estimate, not a bill, and a row with zero prices never reaches it |
| 12 | Retrying | allow, bounded | One layer, in the HTTP client: three attempts, a capped wait, never past the deadline. A tool call is never repeated | A failing endpoint can't hold a run past its time cap or make a device act twice | A model request that timed out after the provider handled it is paid for twice |
| 13 | Replay mode | allow, fixture only | `--replay` needs `--fixture-source` and the model `replay`, and refuses `--resume` | No network call and no key (AC-LL9.5) | — |
| 14 | An intake agent, sub-agents | none | The root hands the lean loop no intake agent. The loop starts nothing | — | — |

## Prompt-injection exposure

This is the workspace's method, one line per untrusted channel. It is not an SDK rule.

**The untrusted channels:** the text of the app's screens, in tool results; a person's free-text answers; the endpoint's reply, which decides every tool call; the endpoint's error bodies and headers; a replay file; and a saved conversation on disk.

| Capability | What a hidden instruction could make the loop do | What bounds it |
|---|---|---|
| `act` (tap, type, scroll) | Tap or type anywhere in the app under test | The same as on the Claude path: the helpers' refusals, the subject apps and test accounts only, and no device at all on a fixture run |
| `write_plan`, `stamp`, `finalize` | Write a wrong test into the run folder | The exit checks and the end review by a person |
| `ask` | Put misleading words in front of a person | The person sees the whole question. An answer binds only through the helper's checks |
| The network | Nothing new. No tool takes an address, and the address comes from the row | Rule 1. A redirect is refused, so an endpoint can't forward the key |
| The key | Nothing. No tool reads the environment, and the key is in no text the model is sent | Row 3 |
| Spend | Keep the model calling tools | The three caps |
| Run content leaving the machine | Nothing new. It goes to the row's host by design, and a hidden instruction can't add a second recipient | Rows 1 and 2 |
| **The endpoint itself as the attacker** | Send any tool calls it likes, so drive the app under test as it chooses, within the eight tools | Rows 4 and 5. This is why a row is fixture-only by default and why a row is the owner's decision |
| An error body or a `Retry-After` header | Put text into a fault reason, or ask for a long wait | The reason is built from the status and a short code only. The wait is capped |
| A saved conversation changed on disk | Resume the model from a false history | The hash in the token must match. A person with access to the run folder could change both; that is outside this policy |

## What has and hasn't been verified

**Nothing in the table has been run,** because none of its code exists. The spec's fitness functions FF-30.1 to FF-30.8 are the checks the build will write.

**What was run, on today's code, to tell what is already there from what this unit will add:**

```
Policy table: approved by the owner, 2026-12-20 ("Approve the policy")
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0 (today's code; no lean code exists)
Anti-patterns: cas_ap_check.mjs --mirror docs/reference/claude-agent-sdk tooling/ldatm-app → exit 0; 0 findings, 3 info, 86 files; in my code: none written; pre-existing: 3 info lines (loop.ts:250, stream.ts:67, claude-run.ts:134)
Guard checker: cas_guard_check.mjs --mirror docs/reference/claude-agent-sdk tooling/ldatm-app → exit 0; 86 files, 0 errors, 0 warnings; in my code: none written; suppressed: none
Version gates hit: none. The lean loop uses no SDK feature
Probe: not written; live run: not run: no provider is named, and this unit makes no live run
Status: NOT complete: the table is approved, and nothing it describes is built, so no probe and no run exist
```

**What stays unverified after the build, by design:** every row's behaviour against a real endpoint. The build uses a faked `fetch` and a replay file.

### What the build ran, 2026-12-20

**Added by the build's last wave (task `LL64`). The approval line at the top and the table are not changed.** The lines above this heading describe the day the owner approved the table, when no code existed. The code now exists, on six stacked commits ending at wave 6's, and the table's rows were run as tests with no key, no device and no network call. Every `fetch` in a test is a fake, and each end-to-end test also counts zero calls of Node's own `fetch`. The test files are under `tooling/ldatm-app/test/`.

**The tests behind each row.** A title is cut to the part before its first colon.

| # | Row | What was run |
|---|---|---|
| 1 | Calling a network address | `import-rules.test.ts`, "ADR 0030 FF-30.3": one file under `src/` calls `fetch`. `cli-loop.test.ts`, "ADR 0030 FF-30.8": a refused start calls nothing. `lean-client.test.ts`, "LL25 AC-LL2.8": a redirect isn't followed. `lean-profiles.test.ts`, "LL23 AC-LL1.2": an `http` address to a host off this machine, and an address with a query, are refused |
| 2 | Sending run content to a provider | `cli-loop.test.ts`, "ADR 0030 FF-30.8": a row for a host off this machine with no date is refused. `lean-client.test.ts`, "LL25 AC-LL2.9, AC-LL3.4, DR-LL3": the request body holds exactly the listed fields |
| 3 | The provider's key | `lean-secrets.test.ts`, "ADR 0030 FF-30.5": twelve runs, and the key's value is in no file, log line or helper argument. `lean-client.test.ts`, "LL25 AC-LL3.1" and "LL25 AC-LL2.11, AC-LL3.1": one header, and no fault reason |
| 4 | The eight tools | `lean-loop.test.ts`, "LL32 AC-LL5.1" and "LL32 AC-LL5.2": a name outside the set goes to the dispatcher, and a bad input reaches no helper. `lean-tool-defs.test.ts`, "LL30 AC-LL5.4": what is offered. `lean-pause.test.ts`, "LL43 AC-LL6.6, AC-LL7.2": a read segment is offered only its allowed names |
| 5 | Acting on a device | `cli-loop.test.ts`, "ADR 0030 FF-30.8": with no `--fixture-source`, a row without `device_runs: true` is refused. "LL51 (AC-LL1.7, AC-LL1.9)": a row with it reaches the gate |
| 6 | Typing a credential | Nothing new. The lean loop adds no check of its own, as the row says. "ADR 0030 FF-30.5" shows the model's own key reaches no helper argument; the value behind a `text_env` key is the helpers' rule, and no test of this unit exercises it |
| 7 | Asking a person, and the end review | `e2e-lean.test.ts`, "ADR 0030 FF-30.2": a pause on an ask, the answer bound through the helper, a resume in a new call. `lean-pause.test.ts`, "LL41 AC-LL6.4" (three tests): an ask and a finalize that awaits review |
| 8 | Writing files | `lean-pause.test.ts`, "LL40 AC-LL6.7" (three tests): one file, mode `0600`, by a temporary file and a rename. `conformance.test.ts`, "ADR 0030 FF-30.1": the run folder stays empty over a memory store. `e2e-lean.test.ts`, "ADR 0030 FF-30.2": the run folder holds no file the contract table doesn't list |
| 9 | Reading files | `lean-pause.test.ts`, "LL40 DR-LL4, AC-LL6.2" and "LL42 AC-LL6.1, AC-LL6.2": a saved conversation whose hash isn't the token's is refused. `cli-loop.test.ts`, "ADR 0030 FF-30.8": a replay file outside the subjects root is refused. `lean-pause.test.ts`, "LL42 plan §1, choice 8": the two prompt files |
| 10 | A shell, file tools, the web, running code | `e2e-lean.test.ts`, "ADR 0030 FF-30.2": the story calls a made-up name, `open_shell`, and the dispatcher refuses it and writes the refusal row. `lean-tool-defs.test.ts`, "LL30": a name with no shared shape has no definition |
| 11 | Spending | `lean-loop.test.ts`, "LL33 AC-LL4.1" to "LL33 AC-LL4.11", eight tests: each cap, cancel, and a reply with no token counts. `e2e-lean.test.ts`, "LL54 (AC-LL9.6, AC-LL4.11)" and "LL54 (AC-LL9.6, AC-LL4.2)": the spend cap over two segments and the turn cap, through the stage |
| 12 | Retrying | `lean-client.test.ts`, "LL25 AC-LL2.3, AC-LL2.10", "LL25 AC-LL2.3" (two tests) and "LL25 AC-LL2.10": three attempts, the capped wait, never past the deadline. `lean-loop.test.ts`, "LL32 AC-LL5.5, AC-LL5.6, AC-LL5.8": a tool call runs once |
| 13 | Replay mode | `cli-loop.test.ts`, "ADR 0030 FF-30.8": `--replay` without `--fixture-source`, with `--resume`, or with another model is refused. `e2e-lean.test.ts`, "ADR 0030 FF-30.2": no variable of the environment is read, and the real `fetch` is called zero times |
| 14 | An intake agent, sub-agents | `cli-loop.test.ts`, "LL51 (AC-LL1.7, AC-LL1.8)": the run leaves no intake report, and its first request holds the system prompt and one message |

**Gaps the build found in a row's own words.** None changes a decision; each is for the owner or the review.

- **Row 12.** With no `Retry-After` from the endpoint, the three attempts follow one another with no wait. The row says "a capped wait", which is the wait an endpoint asks for.
- **Row 5.** A device row's start, and its `--resume`, are tested as far as the gate only. No lean run has reached a device.
- **Row 7.** A lean run that pauses in fixture mode can't be resumed from the command line. The tests resume it through the stage function.
- **Row 9.** The saved conversation's messages are checked by its hash, not one by one.

**The record, in the form the guard skill asks for:**

```
Policy table: approved by the owner, 2026-12-20 ("Approve the policy"); not changed since
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0
Anti-patterns: cas_ap_check.mjs --mirror docs/reference/claude-agent-sdk tooling/ldatm-app → exit 0; 0 findings, 3 info, 0 stale rules, 113 files; in the lean loop's code: none; pre-existing: the same 3 info lines (adapters/claude-sdk/loop.ts:227, adapters/claude-sdk/stream.ts:67, test/support/claude-run.ts:134)
Guard checker: cas_guard_check.mjs --mirror docs/reference/claude-agent-sdk tooling/ldatm-app → exit 0; 113 files, 0 errors, 0 warnings; in the lean loop's code: none; suppressed: none
Version gates hit: none. The lean loop uses no SDK feature; the installed SDK is 0.3.337, as before
Probe: the no-key tests above, in test_gate → exit 0; 444 app tests, 443 pass, 1 todo (the parked case of AC-LL7.4, which is no policy row); live run: not run: no provider is named, no key was read, and the build makes no live run
Status: provisional: no request has gone to a real endpoint, so every row is proven against a fake fetch or a replay file only
```

**The two checkers read SDK options, hooks and permission settings.** The lean loop has none of those, so "0 findings" says the unit broke nothing on the Claude path. It says nothing about the lean loop's own rules: the tests above are what hold them.

**What a first live run would add,** and only the owner can start it: that a real endpoint accepts the request, that the spend estimate is close to a bill, and that the fault table reads a real provider's errors as written. The runbook is in [the app's README](../../../tooling/ldatm-app/README.md#a-first-live-probe-the-owners-runbook).
