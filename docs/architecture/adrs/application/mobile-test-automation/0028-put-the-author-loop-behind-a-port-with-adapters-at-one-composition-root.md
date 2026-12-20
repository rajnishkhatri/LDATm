---
type: architecture
title: ADR 0028 — Put the Author loop behind a port, with adapters named only at one composition root
description: 'Accepted 2026-12-19 by the owner; agent-drafted for the foundation spec the same day. The Author loop gets one port (AuthorLoop, with ToolDispatcher, TraceSink and ResumeToken), folders for ports, adapters and stages with import rules over them, one composition root that picks the loop by a setting, a scripted adapter, and one conformance suite every adapter must pass. The interface is a draft until the Claude SDK code passes that suite in track A. Amends ADR 0021 on two points and ADR 0026 on one.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, author, agent-sdk, ports-and-adapters, model-neutral]
---

# ADR 0028. Put the Author loop behind a port, with adapters named only at one composition root

## Status

**Accepted — 2026-12-19, by the owner.** Asked "Do you accept the foundation's spec, plan, tasks and ADRs 0027, 0028 and 0029?", the owner answered "Accept all". Agent-drafted for [the foundation's spec](../../../../sdd/specs/ldatm-author-port.spec.md) and filed Proposed the same day.

- Follows the owner's picks of 2026-12-19: T1-a (the port), O-1a (the foundation first: interfaces, a scripted adapter and the conformance suite now, the Claude SDK code's move later), and "widen it, mark it draft" from [the risk pass](../../../risk/mobile-test-automation/ldatm-author-port-risk-report.md).
- **Amends [ADR 0021](0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md) on two points.** (1) Its sentence "Only the runner and the options module import the SDK" becomes rule 4 below: a vendor package is imported only under `src/adapters/`, with five dated exceptions. Five modules import the SDK today, not two. (2) Its Compliance line "`finalize` always gets `--agent ldatm-app`" becomes rule 10: `finalize` gets the loop's label, and the Claude loop's label is exactly `ldatm-app`.
- **Amends [ADR 0026](0026-run-the-intake-agent-before-the-author-and-hand-it-the-earlier-runs-list.md) on one point.** AC-26.6 starts the author with no list when the intake agent fails. Rule 8 below adds one case: when the intake agent ends on a usage-limit or an auth fault, the author loop isn't started.
- ADR 0021's "No other runtime dependency" stands. This ADR adds no package.
- ADR 0021 and ADR 0026 each carry an amendment note of 2026-12-19 that links here.
- When the owner accepts this ADR, a dated amendment note goes under the Status of ADR 0021 and of ADR 0026, as ADR 0024 and ADR 0025 did for the ADRs they amend.

**Amendment note — 2026-12-20.** Recorded at the close of track A, step 1 ([its spec](../../../../sdd/specs/ldatm-author-claude-adapter.spec.md), §4.1), on the owner's acceptance.

- **Rule 2: the port is out of draft.** The Claude SDK adapter, in `src/adapters/claude-sdk/`, passes the conformance suite with a faked `query()` for each scenario, and fails it when wrapped by each of the three broken adapters (FF-28.12). The files under `src/ports/` no longer say the port is a draft, `stage.ts` included. From this date a change to the port's types is an amendment to this ADR.
- **Rule 14: no dated exception is left.** `runner.ts` is deleted, and `src/stages/drive.ts` is the one driver of both loops (FF-28.10). `options.ts`, `tools-sdk.ts`, `intake-agent.ts` and `defer-probe.ts` moved into `src/adapters/claude-sdk/`, with `guard-probe.ts`, `intake-cli.ts` and `transcript-spend.ts`. FF-28.1 keeps checking that a listed exception is not stale, over an empty list.
- **Rule 1: one seam type beside the port.** `IntakeAgent`, in `src/ports/intake-agent.ts`, is the intake agent as the driver calls it. The composition root hands the Claude adapter's implementation to the driver.
- **Ten changes while the port was a draft**, where the step's plan had six. The plan's six: the spend can be missing (`usage.usdMissing`), a log reference (`logRef`), the call that paused (`open.callId` and `open.callName`), the `IntakeAgent` seam, the dispatcher's ask reading (`askState`), and the helper's result on a tool result (`ToolResult.helper`). The owner added a seventh, the paused call's input (`open.input`, "Add open.input"), and accepted three more ("Accept the three port fields"): `stopped.unsuccessful`, `ToolResult.fault`, and a stop signal on the dispatcher's `call`.

## Context

**Model choice is made inside the Author loop.** The owner picks the agent and the model at run time, and wants other models reachable through ports and adapters. Today the loop is the Claude Agent SDK's `query()`, called from a 1,056-line runner that also holds the gate, the caps, the pause and the resume.

**What the code already has [verified].**

- The tool handlers import no SDK (`tools.ts:1-6`), and `callTool` refuses an unknown name (`tools.ts:148`, `:173`).
- The runner lets a test swap the model call, the helper process, the clock and the timer (`RunPorts`, `runner.ts:89-99`), and it has a fixture mode with no device.
- Five modules import the SDK: `runner.ts`, `options.ts`, `tools-sdk.ts`, `intake-agent.ts` and `defer-probe.ts`.
- `src/` is flat: no folder says what is a port and what is an adapter, so no rule can be read from the tree.

**What a port has to carry, from the code.** The turn and spend caps are SDK options today, so each adapter must report usage. Which tools a segment may call is set in SDK options and must move to the dispatcher. A pause stores the SDK's session id and the deferred call in a file a Python helper writes. The runner also has a third way to start a segment: a read-only one, on a paused session, with no device.

**The forces.**

- The arm-C pilot hasn't run. Moving the paid path's 1,056 lines before it runs risks the one path that works.
- The evals, the console and the stage runner need the events file and the stage outcome sooner than they need a second model.
- An interface written before real code sits behind it may be wrong. The risk pass scored that at 9 and found three gaps in the first sketch.

**Options considered.**

| Option | For | Against |
|---|---|---|
| A. No port: write a second loop beside the first (T1-b) | The Claude path isn't touched | Two copies of the gate, the caps, the pause and the trace. A third model is a third copy |
| **B. The port's interfaces, a scripted adapter and a conformance suite now; the Claude SDK code moves behind it in track A** | The contract is proven with no key before anything depends on it. The paid path is untouched until the pilot has run | The interface isn't yet proven by real code. Two drivers exist until track A |
| C. The port and the whole move of the Claude SDK code now (O-1b) | The interface is proven by real code at once | Three to five days on the paid path, before the pilot. The events file and the exit check wait behind it |
| D. One tool seam for every host instead: the helpers as an MCP server (T5-a) | Any agent host could use the tools | It opens the tools, not the loop. Model choice stays where it is |
| E. A vendor-neutral agent framework as the port (a LangGraph agent graph, or another vendor's agent SDK) | Someone else maintains the loop | A new runtime dependency, against ADR 0021. The port would have the framework's shape. Nothing here can vouch for it yet |

**Trade-off matrix.** Weights 1 to 3, scores 0 to 3, higher is better.

| Factor | Weight | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|---:|
| Replaceability: a second model touches one adapter folder and the selector | 3 | 0 | 2 | 3 | 1 | 2 |
| Verifiability: the contract is proven with no key and no device | 3 | 1 | 3 | 3 | 2 | 1 |
| Safety of the paid path now (3 is untouched) | 3 | 3 | 3 | 1 | 2 | 1 |
| Reproducibility: each loop has its own label and pins | 2 | 1 | 3 | 3 | 2 | 2 |
| Time until the contracts others wait for exist | 2 | 2 | 3 | 1 | 1 | 1 |
| Build cost (3 is cheapest) | 1 | 2 | 2 | 0 | 1 | 0 |
| **Weighted total** | | **20** | **38** | **29** | **22** | **18** |

## Decision

We will put the Author loop behind one port, name adapters only at one composition root, and prove the port with a scripted adapter and a conformance suite before the Claude SDK code moves behind it (option B).

**The technical reason** is that the owner chooses the model at run time, and a choice that needs a second copy of the gate, the caps and the pause isn't a choice anyone can afford twice. **The business reason** is strategic position and time: other models become one folder each, and the pieces three other tracks wait for arrive without first moving the path that costs money to test.

1. **One port for the loop: `AuthorLoop`.** It runs one segment and returns an outcome. Beside it sit `ToolDispatcher` (the tools a segment may call), `TraceSink` (where an adapter puts model rows, per ADR 0027) and `ResumeToken` (what a pause leaves for a resume). The spec holds their shapes.
2. **The interface is a draft** until the Claude SDK adapter passes the conformance suite in track A. Until then it may change without superseding this ADR. After that, a change to it is an amendment.
3. **Folders are the components.** `src/ports/`, `src/adapters/<name>/`, `src/stages/` and `src/wire/` (the row types, the reason codes, the limits).
4. **A vendor package is imported only under `src/adapters/`.** That covers a model vendor's SDK and any provider's client.
5. **Ports and wire types import nothing but each other and Node's own modules.** The stage folder imports no adapter and no vendor package.
6. **One composition root.** `src/cli.ts` is the only file in `src/` that imports from `src/adapters/`. A `--loop` setting picks the loop. There is no plug-in registry.
7. **Vendor words stay in the adapter.** A session id, a vendor's error code and a deferred call live in the token's opaque part or inside the adapter. What crosses the port is a fault class.
8. **Fault classes: `usage_limit`, `auth`, `refusal`, `retries_exhausted`, `other`.** A `usage_limit`, `auth` or `refusal` fault is never retried. Retries live in one layer, inside an adapter, and the driver has none. After a `usage_limit` or an `auth` fault, no further loop starts in that run.
9. **Admission stays outside every adapter.** The gate, the entry check and the caps are the driver's. A segment gets what is left of each cap, not the full cap.
10. **The label comes from the loop.** Each adapter has one label, which reaches `author-meta.json` and the run card. The Claude loop's label stays exactly `ldatm-app`, so arm C's group is unbroken. The scripted loop's is `ldatm-app/scripted`, with the model `scripted`.
11. **The dispatcher holds the allowed set** for a loop behind the port, and refuses any other name. On the Claude path the SDK's own tool rules stay as well. One never replaces the other.
12. **A scripted adapter**, which plays a written script and calls no model. From the command line it starts only on a fixture run, so it can never drive a device.
13. **One conformance suite**, a function that takes an adapter's factory. Every adapter passes it before it is selectable.
14. **Dated exceptions, 2026-12-19.** Until track A, `runner.ts`, `options.ts`, `tools-sdk.ts`, `intake-agent.ts` and `defer-probe.ts` import the SDK outside `src/adapters/`, and `runner.ts` stays the driver of the Claude path. Each ends with the track A task that moves it.
15. **The app's runtime packages stay the two of ADR 0021,** each pinned to an exact version.

## Consequences

**Good.**

- A second model is one adapter folder and one line in the selector. The gate, the caps, the checks and the trace are not copied.
- The contract has a no-key proof: a scripted run through the port, the dispatcher, the events writer and the exit check.
- The import rules hold from the first day for every new file.

**Costs and limits.**

- **Two drivers exist until track A:** `runner.ts` for the Claude path, and a small new one over the port. The owner declined the shared test that would have compared them (risk R3, accepted at 6). What limits the drift is that one stage function wraps both, so the stage rows, the exit check and the outcome are one piece of code.
- The five exceptions are the whole real path, so until track A the import rules guard only new code (risk R14).
- A Python helper writes the pause state from fixed flags. The Claude adapter's token will need that helper to store a token it doesn't read. That change belongs to track A, and the owner chose not to make it now.
- Track A moves `tools-sdk.ts`, which the eval binding names by its exact path. The owner updates the binding in the same change (T9-b).
- The label rule changes a line of `tools.ts`, which is one of the files in the evals' version id.

**What the losing options would have given.** C would prove the interface with real code now. A would leave the Claude path entirely alone. D would open the tools to any host, and stays open as T5-b, after the first non-Claude loop. E would hand the loop's upkeep to a framework, and comes back only with its own ADR.

## Compliance

Each check runs in the no-key tier, names this ADR in its title, and is seen failing on a bad example before it is trusted.

| Id | What it holds | Kind | Level |
|---|---|---|---|
| FF-28.1 | A vendor package is imported only under `src/adapters/`, apart from the five listed exceptions. An exception whose file no longer imports one fails the check (rules 4, 14) | Reads source | Blocks |
| FF-28.2 | `src/ports/` and `src/wire/` import only each other and Node's own modules (rule 5) | Reads source | Blocks |
| FF-28.3 | Only `src/cli.ts` imports from `src/adapters/`, and `src/stages/` imports no adapter and no vendor package (rules 5, 6) | Reads source | Blocks |
| FF-28.4 | The conformance suite passes for the scripted adapter, and fails for each of three broken adapters: one that calls a tool outside the allowed set, one that retries a usage-limit fault, and one that throws where it should return a fault (rules 8, 11, 13) | Fixture | Blocks |
| FF-28.5 | From the command line the scripted loop is refused without a fixture, with `--resume`, or with a model other than `scripted`, and no helper is spawned (rule 12) | Fixture | Blocks |
| FF-28.6 | `package.json` lists exactly ADR 0021's two runtime packages, each as an exact version, and the lock file is present (rule 15) | Reads source | Blocks |
| FF-28.7 | The classifier maps the recorded event of 2026-12-15 to `usage_limit`, and maps a changed wording, the same text under another code and a context-length error to `other`. A usage-limit or auth fault ends the run after one model call, and when the intake agent ends on one the author makes none (rule 8) | Fixture | Blocks |
| FF-28.8 | `finalize` gets the loop's label, and the Claude loop's label is exactly `ldatm-app` (rule 10). It replaces ADR 0021's check of the fixed flag | Fixture | Blocks |
| FF-28.9 | One scripted run goes end to end through the stage function, the port, the dispatcher, the events writer and the real contract checker: a pause, a resume in a new call, a finish, and a typed outcome of `done` (rules 1, 9, 13) | Fixture | Blocks |

**Manual, with who and when.**

- Whether another model does the Author job as well: the matched-set run (H9), by the owner, after track A's probe.
- Which provider may receive run files, and its data terms: the owner, when track A's probe starts.
- The owner's review of the arm-C pilot before the runner or the console is built (ADR 0021).
- A behaviour check at each SDK bump (ADR 0021, unchanged).

**Not written yet, with what brings each.** A check that nothing outside the device ports names a device or a platform (ADR 0020's rule): track A, when a second adapter gives it something to read. A count of device calls across a pause and a resume: the stage runner.

## Notes

- **Author:** agent-drafted, 2026-12-19. **Approver:** the owner, 2026-12-19: "Accept all".
- **Source:** §4.3, §5, §10.1 and §11.1 of [the brainstorm](../../../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md); the patterns are Adapter, Strategy, Memento for the token and Decorator for a traced dispatcher.
- **The rules are read with the compiler the app already has.** No rules library is added: §10.20 of the brainstorm marks TSArch "not now".
- **Approval thresholds:** "not now", as in ADR 0027's note.
