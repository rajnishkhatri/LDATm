---
type: architecture
title: ADR 0030 — Run our own Author loop over an OpenAI-compatible endpoint, and let a provider receive run content only through a profile row the owner fills
description: 'Accepted 2026-12-20 by the owner; agent-drafted and filed Proposed the same day. The first non-Claude Author loop is our own turn loop behind the Author port, over an OpenAI-compatible chat endpoint through Node''s fetch, with no new package. It counts turns, estimates spend, checks tool inputs and keeps a paused conversation itself. No provider or model is in the code: each is a row of a profile table the owner fills, and a row for a host off this machine needs the date the owner accepted that provider''s data terms. The build proves the loop on written responses only. Whether a non-Claude model can author a test stays unproven.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, author, ports-and-adapters, model-neutral, fitness-functions]
---

# ADR 0030. Run our own Author loop over an OpenAI-compatible endpoint, and let a provider receive run content only through a profile row the owner fills

## Status

**Accepted — 2026-12-20, by the owner.** Asked whether they accept ADR 0030 (item S4 of [the approval sheet](../../../../sdd/plans/ldatm-author-lean-loop.approval-sheet.md)), the owner answered "Accept ADR 0030". Agent-drafted for [the lean loop's spec](../../../../sdd/specs/ldatm-author-lean-loop.spec.md) and filed Proposed the same day. No rule changed between Proposed and Accepted.

- The owner's answers of the same day that the rules rest on, in the owner's words: the profile table lives "In this repository" (rule 6); a row runs on "Fixtures only by default" and a host off this machine needs the data-terms date, "Yes, require the date" (rule 7); a reply with no token counts: "End the run" (rule 3); a paused conversation is "One file in the run folder" (rule 5); new packages: "Confirm: none".
- That a non-Claude model can author a test (H9), that a real endpoint accepts the request, and that the spend estimate is close to a bill stay unproven. The owner answered "Acknowledged" to each.

- It carries the owner's pick T2-f of 2026-12-19: the first non-Claude adapter is "the lean loop of §10: our own loop over an OpenAI-compatible endpoint, no library, probed on one test in fixture mode".
- It builds on [ADR 0028](0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md) and changes none of its rules. The port's types stay as they are. The list of loops gains one name.
- It builds on [ADR 0027](0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md) (the run folder is the record) and [ADR 0029](0029-check-each-stage-in-and-out-from-one-contract-table.md) (the contract table lists every file a stage may leave).
- It names no provider and no model.

## Context

**One model family can author a test today.** The Author loop sits behind a port, and two loops are behind it: the Claude Agent SDK loop, and a scripted loop that calls no model. Nothing has shown the port is enough for a different model, and the hypothesis that a non-Claude model can do the Author job (H9 of [the brainstorm](../../../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md)) can't be probed.

**The SDK does work that a second loop has to get from somewhere:** the turn loop, the turn and spend caps, the list of tools the model is offered, input checks, the paused session, retries.

**A second provider is also a second recipient of run content.** A model can only author a test if it reads the test's prose and the app's screens. Today one provider receives that. The foundation's spec deferred this to track A's probe (its §12): a non-Claude loop, and a new provider receiving run files, with the owner naming the provider and accepting its data terms.

**The choices considered:**

| Choice | What it gives | Why it wasn't taken |
|---|---|---|
| An agent framework package that speaks to many providers | Loop, tools, retries and many providers, ready-made | A new runtime package, against FF-28.6. Its loop, its pause model and its trace would need mapping onto the port, and its updates would move under us |
| A translating proxy in front of the Claude SDK loop | No new loop code at all | A second process to run and trust. The SDK would believe it is talking to Claude, so its Claude-specific behaviour would be applied to another model, and a failure couldn't be told apart from the model's |
| A second vendor's own agent SDK | That vendor's best path | Pins one provider, which the owner has ruled out |
| **Our own loop over an OpenAI-compatible endpoint** | No package. Many hosted and local providers answer this shape. Every line of the loop is ours to read | We keep the loop's code, and we get no vendor's features: no streaming, no context trimming, no thinking text |

## Decision

We will run the first non-Claude Author loop as our own turn loop, in one adapter folder behind the Author port, over an OpenAI-compatible chat endpoint, with no new package. These rules hold:

1. **One more adapter, and nothing else moves.** The lean loop is `src/adapters/lean/`, loop name `lean`, label `ldatm-app/lean`. The port, the driver and the other two loops don't change.
2. **One file calls the network.** The app's only `fetch` is in the lean adapter's HTTP client, behind a model client seam. The loop knows nothing of HTTP.
3. **What the SDK did, the loop does itself, and says so.** It counts turns. It estimates spend from the token counts the endpoint reports and a price in the profile row, and reports its spend as `estimated`. A reply with no token counts ends the run, so a run is never uncapped. Retries live in one layer.
4. **The dispatcher's allowed set is the only tool rule.** The model is offered exactly the tools the dispatcher allows for the segment, and a call outside it is refused by the dispatcher. Inputs are checked with the same strict schemas the Claude path uses, from one shared copy.
5. **A pause is a saved conversation in the run folder.** The adapter saves it through a store the composition root hands it and opens no file itself. The pause token holds a file name and a hash, never the conversation.
6. **No provider or model is in the code.** Each is a row of `.ldatm/model-profiles.json`, which the owner fills. The table ships empty. A row's name is what the run records, so each provider and model is its own arm and is never counted with another's.
7. **A provider receives run content only through a row the owner wrote.** A row for a host that isn't on this machine needs the date the owner accepted that provider's data terms, an `https` address, and the name of the environment variable that holds its key. A row runs on fixtures only unless it says it may run on a device.
8. **The key stays in the environment and one header.** It is never written to a row, a log, a file, a command line or an error.
9. **The loop names no device and no platform.** It reaches a device only through the eight tools, so it holds for iOS simulators and Android emulators alike.
10. **The build proves the loop on written responses.** The fixture-mode probe plays a replay file. No endpoint is called, no key is read, and no claim is made about any model.

**Why:**

- **The owner's rule: no pinned agent or model.** The model has to be a run-time choice. A loop of our own over a common wire shape gives that with the least machinery.
- **No package.** ADR 0028 holds the app to two runtime packages. Node's own `fetch` is enough for one request shape.
- **Cost and time.** The estimate is about six build sessions for the whole unit, with two leftovers of the step before it. A framework would be quicker to start and slower to fit to the port, the pause rules and the events file.
- **What we can see.** Every decision the loop makes is in a few hundred lines we wrote, which matters when the question being asked is whether the port or the model is at fault.

### What it means that a new provider receives run content

**What is sent to the endpoint a row names:** the system prompt, the test's prose, each tool result the model reads (which holds the text of the app's screens), a person's answers to the run's questions, text the run typed into a field, and the model's own turns.

**What is never sent:** the value behind a credential key (the model passes a key's name, and the helper types the value), pictures, files, and anything else in the run folder.

**What the app can't know:** how long the provider keeps what it receives, whether it trains on it, and who can read it there. Those are the provider's terms. The app records only that the owner read and accepted them, as a date in the row.

**What limits the exposure today:** the subjects are open-source apps with test accounts, by standing rule. A row is fixture-only until the owner says otherwise. A loopback host sends nothing off the machine.

**One row is one decision by the owner, not one ADR.** Adding a provider is a reviewed change to one file in Git. Its history is the record of who received run content, and from when.

## Consequences

**Good:**

- A second model family can be tried by filling one row and exporting one variable.
- The port is exercised by a loop that shares nothing with the SDK, so the conformance suite stops being a test of one vendor and a fake.
- Both model loops read tool inputs and word tool results from one copy.

**Bad, and accepted with this ADR:**

- **We own a loop.** Retries, timeouts, parsing and caps are ours to fix.
- **The spend cap is an estimate.** It follows the endpoint's token counts and the row's prices, not a bill. A stale price makes it wrong. The turn cap and the time cap don't depend on prices.
- **No context trimming.** A long run on a small context window ends as a fault. The SDK trims; this loop doesn't.
- **No streaming and no thinking text.** The console's live view of words as they come will need a later change to the trace sink, which is an amendment to ADR 0028.
- **One more file in the run folder holds screen text in clear,** for a paused run.
- **"OpenAI-compatible" is not one thing.** Providers differ in small ways. The differences show only when a provider is named, and are added to the row as data.
- **A new eval version follows,** because the tool shapes and the result wording move out of a file the eval binding names, and the contract table gains a name.

**What the losing choices would have given:** a framework, ready-made streaming and trimming; a proxy, no new loop. Both were passed over for the package rule and for knowing whose behaviour a failure is.

**Constraints on later work:**

- A third wire shape is a second model client behind the same seam, not a second loop.
- A provider is added as a row, never as code.
- Results from the lean loop are never pooled with the Claude loop's.
- Whether a non-Claude model can author a test (H9) is still open after this unit. It needs the owner's live probe with a named provider.

## Compliance

Fitness functions, each a test with a bad example. They are specified in [the spec's §9](../../../../sdd/specs/ldatm-author-lean-loop.spec.md) and built in wave 4 and wave 5 of [the task list](../../../../sdd/plans/ldatm-author-lean-loop.tasks.md). None exists yet.

| Id | Rule it holds | Check |
|---|---|---|
| FF-30.1 | 1, 3, 4, 5 | The port's conformance suite passes for the lean adapter and fails for each of three broken wrappers |
| FF-30.2 | 10 | One lean run goes end to end from a replay file and ends `done`; without its finalize it ends `failed` |
| FF-30.3 | 2 | Exactly one source file under `src/` calls `fetch`, and it is in the lean adapter |
| FF-30.4 | 1 | The lean folder imports no vendor package and no other adapter |
| FF-30.5 | 8 | A planted key value is in no file of the run folder and no log line, across a finish, a pause and each fault |
| FF-30.6 | 9 | No file of the lean folder names a device or a platform outside a comment |
| FF-30.7 | — | The lean folder stays within a line limit, as a tripwire |
| FF-30.8 | 6, 7 | A start with no row, or a refused row, calls no `fetch` |

FF-28.6 (two runtime packages) and FF-28.1 to FF-28.3 (the import rules) keep holding rules 1 and 2 from ADR 0028's side.

**By review, not by test:** that a row's data-terms date is true, and that a row's name never changes its meaning. The owner reviews each change to the profile table.

### Note, 2026-12-20: the fitness functions as built

**Added by the build's last wave (task `LL61`). The status above and the ten rules of the decision are not changed by it.** The sentence above, "None exists yet", was true when the owner accepted this ADR. All eight are now built, in waves 4 and 5 of [the task list](../../../../sdd/plans/ldatm-author-lean-loop.tasks.md). Each id is in the title of exactly one test under `tooling/ldatm-app/`, and `test_gate` runs each with no key, no device and no network call.

| Id | Test file | Test title |
|---|---|---|
| FF-30.1 | `test/conformance.test.ts` | ADR 0030 FF-30.1: the conformance suite passes for the lean adapter in all eight scenarios, with a new adapter object for the resume, and fails for each of the three broken wrappers around it |
| FF-30.2 | `test/e2e-lean.test.ts` | ADR 0030 FF-30.2: the fixture-mode probe: one lean run from a replay file goes end to end through the command line, the stage, the port, the dispatcher, the events writer and the real checker: a pause, a resume in a new call, a finish, and the outcome done |
| FF-30.3 | `test/import-rules.test.ts` | ADR 0030 FF-30.3: exactly one source file under src/ calls fetch, and it is src/adapters/lean/client.ts; none imports one of Node's network modules |
| FF-30.4 | `test/import-rules.test.ts` | ADR 0030 FF-30.4: no file under src/adapters/lean/ imports a vendor package or another adapter |
| FF-30.5 | `test/lean-secrets.test.ts` | ADR 0030 FF-30.5 (AC-LL3.1, AC-LL3.5, AC-LL2.11): the key's value is in no file of the run folder and no log line, across a finish, a pause and each fault class, with the value in every error body |
| FF-30.6 | `test/import-rules.test.ts` | ADR 0030 FF-30.6: no file under src/adapters/lean/ holds a word of DEVICE_WORDS outside a comment |
| FF-30.7 | `test/import-rules.test.ts` | ADR 0030 FF-30.7: the source files under src/adapters/lean/ hold no more than LEAN_ADAPTER_MAX_LINES lines together |
| FF-30.8 | `test/cli-loop.test.ts` | ADR 0030 FF-30.8 (AC-LL1.1 to AC-LL1.6, DR-LL6): every refused start of --loop lean exits 2 with zero spawns, zero fetch calls and no events file |

**Where a test differs from the table above,** for a reader who checks one against the other:

- **FF-30.2, "without its finalize it ends `failed`".** The titled test holds the story that ends `done`. Two more tests in the same file hold the failing halves, and they end differently. The story whose finalize leaves the script out ends `failed` with `exit_check_failed`, exit 3. The story with its finalize reply taken out of the replay file ends `failed` with `runner_error`, exit 1: the replay runs out, and the loop never claims the run was authored. Their titles start `LL53 (AC-LL9.3)` and `LL53 (AC-LL9.1, AC-LL9.3)`.
- **FF-30.3 goes one step past its rule.** It also fails when any file under `src/` imports one of Node's network modules. It finds a call of `fetch` by that name only: a call through another name, such as `const f = fetch; f(url)`, is not found.
- **FF-30.7's limit is 900 lines.** It was 700 when this ADR was accepted, and the owner raised `LEAN_ADAPTER_MAX_LINES` the same day, during the build ("Raise it to 900 (Recommended)"). The folder holds 710 lines.
- **FF-30.6 reads whole words,** in any letter case, and splits a name at capitals, digits and underscores. A word in a comment passes.

**What no fitness function holds.** No request has gone to a real endpoint: every test plays a replay file or a fake `fetch`. And one case of the spec's AC-LL7.4 is parked as a `todo` test in `test/lean-loop.test.ts`: the tool rows of a reply that holds no text carry the turn of the last reply that held text. Fixing it needs a change to the port or the driver, which rule 1 rules out for this unit, so it is the owner's.

## Notes

Author: agent-drafted, 2026-12-20, for the owner's sitting.
Approved by / date: the owner, 2026-12-20 ("Accept ADR 0030").
Superseded date: —
Last modified / by / what: 2026-12-20, agent: the status set to Accepted with the owner's words. No rule changed.
