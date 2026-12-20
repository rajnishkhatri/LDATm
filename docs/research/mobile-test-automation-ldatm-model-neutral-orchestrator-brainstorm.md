---
type: analysis
title: 'SDD Stage 1 — Brainstorm: a model-neutral Author behind ports and adapters, and where a LangGraph orchestrator fits'
description: >-
  Stage-1 brainstorm for wrapping the LDATm stages in a LangGraph
  orchestrator. The owner's driver is model choice: the Author app runs on the
  Claude Agent SDK, which runs Claude models only. The premise audit finds that
  the model lock sits inside the Author loop, not between stages, and that the
  intake-to-author gap is a policy gap, not lost state. So the lead direction is
  an Author port with swappable adapters, checked against the programme's own
  arch-* worksheets and the sdp-* resilience cards. The stage orchestrator,
  LangGraph or plain code, is a separate track, and so is a pipeline UI (D7),
  which is one more driving adapter on the same use cases.
tags: [mobile-test-automation, sdd-brainstorm, ldatm, agent-sdk, langgraph, ports-and-adapters, arch-characteristics, sdp-resilience, frontend-integration]
date: 2026-12-19
status: Stage-1 gate closed by the owner on 2026-12-19, by id (§11.3). The order is O-1a, O-2a, O-3a. The tracks are T0-a, T1-a, T2-f, T5-b, T7-a, T8-a, T8-b, T8-d as §10.19 scopes it, T8-f, T9-a, T9-b and T9-c. Picked earlier the same day - LangGraph as the stage runner, in TypeScript; a file checkpointer behind a port; local traces; the lightweight trace of §10.17. Left open by the owner - T4, T7-c and T8-e. Decided later - T9-d, after the tally's count, and the probe's provider, at run time. The first spec is the foundation, F1 to F7 of §11.2, at docs/sdd/specs/ldatm-author-port.spec.md.
---

# SDD Stage 1 — Brainstorm: a model-neutral Author behind ports and adapters, and where LangGraph fits

**Stage:** SDD Stage 1 (brainstorm)
**Target:** `mobile-test-automation` · the LDATm MVP pipeline and the Author app (`tooling/ldatm-app/`)
**Binding:** `.sdd/binding.toml`: constitution `.cursor/rules/architecture-principles.mdc`; `check_gate = python3 tooling/skill-sync/skill_sync.py check`; `test_gate = <none>`
**Inputs:** the Author app source, ADRs 0003, 0021 and 0026, the [port brainstorm](mobile-test-automation-ldatm-agent-sdk-port-brainstorm.md), the `arch-*` skills and the programme's [characteristics worksheet](../architecture/worksheets/mobile-test-automation/characteristics-worksheet.md) and [style decision](../architecture/worksheets/mobile-test-automation/style-decision.md), the seven `sdp-resilience` cards, the owner's `agenticframework` workspace (read-only, 2026-12-19), the SDK docs mirror, the 351 run folders under `~/Documents/LDATm-subjects/runs/`, and the LangGraph interrupt docs (read 2026-12-19).

> Honesty tags: **[verified]** checked in this repository today; **[probed 2026-12-19]** a read-only command over the run folders today; **[docs]** stated in a vendor's documentation; **[estimate]** a judgement, not a measurement; **[needs-probe]** cannot be settled without a trial or the owner's answer.

---

## 1. The problem as posed, and the corrected framing

**As posed (the owner, by voice, 2026-12-19):** wrap the Claude Agent SDK agents (the intake agent and the author) and the Claude and Cursor skills (replay and the later stages) in LangGraph, so that LangGraph manages the state between stages. The owner added three things during the session:

- The worst state gap is between intake and authoring.
- The driver is model choice. In the owner's words, "Cloud SDK allows only the cloud models. If we need to branch out for other models, we do need this capability." ("Cloud" is the speech recognizer's spelling of Claude.)
- The design wanted is ports and adapters, so that a different agent SDK or a different model API can be plugged in later.

**Corrected framing (from §2):** the word "orchestrator" covers three separate problems:

1. **Model choice is made inside the Author loop.** The Claude Agent SDK runs its own agent loop and chooses the model inside it. A graph around the stages changes no model. What opens up other models is a **port at the Author loop**: the Claude SDK becomes one adapter, and a model-neutral loop becomes another. This is the owner's actual driver.
2. **Stage orchestration** means chaining intake → [resolve] → author → replay → report as code, with durable pauses. The lifecycle table already specifies it, and the port brainstorm planned it as the next build after the arm-C pilot. LangGraph is one way to build it. It is not needed for problem 1.
3. **The intake-to-author gap is a policy gap, not lost state.** The handoff runs through files that are sealed and checked. What the author misses are things a rule withholds, and no state framework changes a rule.

So the questions for the gate are:

- **Q-A.** Where does the port sit, and what crosses it?
- **Q-B.** Which non-Claude adapter comes first: a LangGraph agent graph, a thin multi-provider loop of our own, or another agent SDK?
- **Q-C.** Should the stage runner be built now, and if so in plain TypeScript or in LangGraph?
- **Q-D.** Which intake-to-author policy gap should close, if any?

## 2. Premise audit

| # | Premise | Status | Evidence |
|---|---|---|---|
| P1 | "The Claude Agent SDK runs the intake agent and the author." | **verified** | Both are SDK loops in one process: `intake-agent.ts:4` and `runner.ts:6` import the SDK. The intake *agent* is not the intake *stage*. The stage (preflight, the Glance form, provisioning) is the Python `intake_form.py` and makes no model call. The agent runs inside the Author app after the form is approved ([ADR 0026](../architecture/adrs/application/mobile-test-automation/0026-run-the-intake-agent-before-the-author-and-hand-it-the-earlier-runs-list.md) decision 1). **[verified]** |
| P2 | "Claude and Cursor skills run replay and the later stages." | **verified, with a correction** | They do, but those stages have no agent work. Replay makes "zero model calls" (`ldatm-replay` SKILL.md), and report is "a pure read-model projection" (`ldatm-report` SKILL.md). The skill is prose that tells a coding agent which Python helper to run. An orchestrator can call the helpers directly. The port brainstorm reached the same finding (P2, [port brainstorm §2](mobile-test-automation-ldatm-agent-sdk-port-brainstorm.md)). **[verified]** |
| P3 | "The SDK app doesn't use the helpers, skills and tools." | **partly refuted** | Five of the app's tools run the same Python helper CLIs that the skills run (ADR 0021 Decision, Tools). The app loads no skill by design: `settingSources: []` and `skills: []` (`options.ts:223`, `options.ts:254`). Its system prompt is a second copy of the Author contract, a drift ADR 0021 accepted. It doesn't run `intake_form.py`, `resolve_studio.py`, `replay_runtime.py` or `report_build.py`, because it runs only the Author stage. **[verified]** |
| P4 | "State gets lost between intake and authoring." | **refuted as lost data; verified as policy gaps** | The handoff is a set of files. `intake.json` is sealed by `intake-approved.sha256` and read by the gate (`gate.ts:43`) and by the runner (`runner.ts:190`). ADR 0026 adds `intake-report.json`, whose checked list goes into the author's first message (`runner.ts:252`). What the author still misses is withheld by rules: (a) the owner doesn't see the intake agent's stated intent before the author starts (ADR 0026, accepted cost); (b) the author must still ask before a helper step even when an earlier answer exists ("reusing a person's answer is a separate decision", ADR 0026); (c) when the intake agent fails, the author starts with no list (AC-26.6). The newest run hit (c): `run-20261215-…-run8-intake` recorded `intake: api_error; 0 candidates`. **[verified, probed 2026-12-19]** |
| P5 | "We are tied to Claude models." | **partly refuted** | The pipeline isn't tied: 178 of the recorded author runs are `cursor` + `grok-4.7` on the skill path, and 1 is `cursor` + `gemini-4-carbon` **[probed 2026-12-19]**. The **app** is tied: the SDK's provider options are Anthropic, Amazon Bedrock, Google Cloud and Microsoft Foundry, all Claude models (mirror `quickstart.md:120-125`). So the lock is on the **code-enforced harness** (spend cap, closed tool set, guards, the reasons for ADR 0021), not on the pipeline. A non-Claude model can author today, but only under prose rules. **[verified]** |
| P6 | "A LangGraph orchestrator lets us branch out to other models." | **refuted as stated** | A stage graph doesn't change the model that the Author loop calls (P5). What changes it is a second Author loop. LangGraph *can* be that loop: a model node over a chat-model client from any provider, plus a tool node (direction D4). **[verified by reasoning over P5; LangGraph's own provider list is not checked here: needs-probe]** |
| P7 | "There is no orchestrator today." | **refuted** | The lifecycle skill specifies the router as a state machine that routes by which artifacts exist (`ldatm-lifecycle` SKILL.md, "Stage ownership & artifact state machine"). The port brainstorm picked "the lifecycle state table becomes code; the one-off batch orchestrators become a first-class runner" (D2), with the build order "the headless Author agent piloted as arm C …, then the orchestrator and UI" ([port brainstorm §9](mobile-test-automation-ldatm-agent-sdk-port-brainstorm.md)). One-off batch scripts exist: `runs/_batch_glance.py`, `provision_batch.py`, `replay_batch.py`, `measure_batch.py` **[probed 2026-12-19]**. So the orchestrator is planned and not built. |
| P8 | "We can build an orchestrator now." | **gated** | ADR 0021 Compliance: "the owner … reviews the arm-C pilot against DR-AA1 before any further LDATm app work (UI, batch runner)". The pilot (task AA70) hasn't run: no results note exists under `docs/research/` **[verified]**. The owner can lift this gate, but has to say so. |
| P9 | "The Author app works end to end today." | **refuted, and a live defect** | Of the app's 25 runs, 2 are authored and replayed, 17 ended `attempted_and_failed`, and 6 are paused. None has a `verdict.json`, so the report stage has never run on an app run. The newest run (2026-12-15) ended on an API error in both the intake agent and the author (`no_progress: runner_error SDKResult`). The app's own code records what it was: "API Error: 400 You have reached your specified API usage limits" (`api-error.ts:5-6`), which is why commit `f593a94` now logs the API's text. So the run hit the account's spend limit, and the app reported it as a generic runner fault. **[verified, probed 2026-12-19]** → **D0**. |
| P10 | "The pipeline has no frontend." | **partly refuted** | It has six pages and no single UI. Each runs as its own stdlib server on 127.0.0.1: the intake Glance form (`intake_form.py`, a token per serve at `intake_form.py:709-710`), the ask and review forms (`author_forms.py:6-7`, token at `:129`), the resolve studio (constant-time token check at `resolve_studio.py:619`), the static `verdict.html`, and the run viewer (`build_viewer.py --serve`, Host check at `build_viewer.py:685-686`). The viewer's page short-polls `changes?since=` (`viewer.src.html:428-441`). The shell around them is the coding agent's chat plus the IDE's browser: a paused run hands the person a form URL (lifecycle rule 5). Earlier picks: the port brainstorm recommended growing these pages into one local web app (U1), in TypeScript since 2026-12-07; on 2026-12-14 the owner chose to grow `/ldatm-view` (formatted reports, thinking, live updates). ADR 0021 holds further "UI" work until the arm-C pilot review (P8). **[verified]** |

## 3. What the `arch-*` material says applies here

The owner asked which principles from the `arch-*` skills apply. The programme already ran the architect workflow for its production design (the Phase-2 spine). Those worksheets bind the production path, not the MVP tooling, which runs under ADR 0021's scope exception. But their characteristics, measures and declined options transfer directly.

| Source | What it says | What it means for this idea |
|---|---|---|
| Characteristics worksheet §5.3, **Evolvability / Replaceability** (driving, outside the top 3) | "The reasoning engine can be replaced … without modifying the IR, the validation pipeline, or the certification gates." Measure: "a provider swap touches only the model-boundary adapter — files changed outside it = 0". Caveat: "files changed" can be gamed, so pair it with "the golden-set parity run". | The owner's driver is already a named, measurable characteristic. Adopt the measure as written: adding a non-Claude adapter changes no file outside the adapter, and a matched-set parity run (DR-AA1's shape) shows that behaviour didn't move. |
| Characteristics worksheet §7, **top 3**: Reproducibility, Security & Privacy, Verifiability | Replay "consumes only committed code"; nothing lands without objective gates. | Whatever orchestrates must keep replay and report free of models, and keep the gates (lint, finalize, the replay verdict) the same for every adapter. A new provider gets run files, screens included, so the allowlist and the pre-gate-1 rule in `AGENTS.md` apply to it as they do to Claude. |
| Characteristics worksheet §5.4, **Reliability & Recoverability** | "An interrupted batch resumes with zero duplicated device runs and zero lost conversions." | This is the acceptance measure for any stage orchestrator. It is also the main hazard of LangGraph's resume, which re-runs a node from its start **[docs]**: a node that taps the device before it pauses would tap again. |
| Style decision §5, the **declined microkernel**, and fitness function **F1** (`style-decision.md:369`, `:453`) | The gate declined a plug-in registry as "machinery unwarranted by one week-3 adapter" and chose dependency injection plus fitness functions. F1: "No type outside the model-boundary adapter references a provider SDK." | Do ports and adapters **without** a plug-in registry: one interface, implementations chosen by configuration (`--loop claude-sdk`), and an architecture test that fails when any module outside an adapter imports `@anthropic-ai/claude-agent-sdk` or a provider client. The microkernel antipatterns the worksheet names, **Volatile Core** and **Plug-In Dependencies**, are the ones to watch. |
| [ADR 0003](../architecture/adrs/application/mobile-test-automation/0003-coordinate-conversion-with-central-orchestration.md), **central orchestration** (Accepted) | One central coordinator rather than choreography; the coordinator holds no certification policy. | A stage runner fits as one central coordinator in-process. It must not hold policy: the gates stay in the helpers, as ADR 0014's "the LLM only proposes" already requires. |
| `arch-components`, **coupling and connascence** | Name the connascence that crosses a boundary; an intermediary that doesn't cut efferent coupling isn't a win. | Today `pause-state.json` carries the SDK's `session_id` and `deferred_tool_use` (`runner.ts:503-509`), and the viewer parses the SDK's undocumented transcript lines (`build_viewer.py:10`, `:25`). That is connascence of meaning across what would be the port. The port should carry an opaque resume token and a normalized trace instead. |
| `arch-lifecycle` laws (`references/laws.md`) | "Everything … is a trade-off"; "Why is more important than how"; decisions sit on a spectrum. Corollary 1: reuse needs abstraction *and* low volatility. | Agent SDKs and LangGraph are volatile: the app pins SDK `0.3.337` in `package.json` because it changes often. Put the abstraction on our side (the port), where volatility is low, and keep each vendor in one adapter. |
| `arch-decide` | A decision is architectural when every option has a significant trade-off. | The port (D1) and the stage runner's framework (D5) qualify and need ADRs. The choice of the first non-Claude provider is made by the owner at run time, under the standing rule that the agent and model are never pinned. It isn't an ADR. |
| `arch-risk`, `arch-validate` | Risk-storm a design after a major iteration; wire fitness functions from each ADR's Compliance section. | Run `arch-risk` on the port design before building it. F1 becomes the first compliance test. |

## 4. What the `sdp-*` resilience cards say

The `sdp-*` family is a clinic for resilience patterns: seven cards in `sdp-resilience` (C1, C2, C7 to C11), each with a section on LLM provider APIs. The other categories its router lists (messaging, data, traffic, coordination) are reserved and not built, so the skills hold no catalog of classic design patterns. §4.3 names those from the standard literature instead.

The clinic's rule is to name the failure before the pattern, and to confirm the metric before tuning. Its coordination rule runs through every card: "The breaker decides **whether to call**. Timeouts decide **how long to wait**. Retries … decide **whether to try again**. Fallbacks decide **what the user gets**."

### 4.1 Card by card

| Card | What it says about LLM and agent calls | Where LDATm stands today | What the port and runner must do |
|---|---|---|---|
| **Idempotency C9** | "Assume every tool call can run twice": key each one by run id and step id, keep the orchestration loop replayable, and keep its effects separate. A refusal is HTTP 200 and is not retried. | Partial precedents. The ask is keyed by its input's sha256 (`runner.ts:503`), and the helper's `resume` checks the screen and rebuilds it when it moved (`runner.ts:825-831`; lifecycle rule 6). A device `act` carries no key. | **The most important card for D4 and D5.** LangGraph re-runs a node on resume **[docs]**, so delivery is at least once. `ToolDispatcher` stamps each call with the run id and the adapter's tool-call id and records the result. A repeated `act` gets the recorded result and doesn't tap again. This makes the worksheet's "zero duplicated device runs" enforceable. |
| **RetryBackoff C2** | Retry 5xx, 529 and overloaded errors, honouring `retry-after`. Never retry a spend-cap or usage-limit error, a 400, or an auth error. Don't retry a refusal unchanged on the same model. Keep retries in one layer. Put a model-tier fallback in orchestration, after retries run out. | The app has no retry of its own; the SDK retries inside. The newest run's error was a 400 usage limit (`api-error.ts:5-6`), a class that is never retried. | Retries live inside each adapter, in one layer. The runner never retries a model call; `--resume` is an operator's act, not a retry. If LangGraph is chosen, its node retry policy stays off for model nodes. The outcome names the fault class (§5), so the runner can act on it. |
| **TimeoutsDeadlines C7** | Set a per-attempt timeout on time to first token, plus one total deadline that propagates across hops. SDK defaults are 10 minutes: "two retries × 600 s is a 30-minute hang". | The total deadline already propagates: the stop-loss minutes are one budget, and the intake agent's time comes off it (AC-26.7). The app sets no per-attempt timeout of its own: `options.ts` has no timeout option. | `SegmentInput.caps.ms` is the **remaining** deadline, never a fresh timer per stage. Each adapter sets a per-attempt timeout and streams where it can. Human waits (Glance, ask, review) stay outside every timer, as the pause already does. |
| **CircuitBreaker C1** | One breaker per provider × model × credential. A spend-cap error opens "with no timer" and pages a human. Confirm the metric before adding a breaker. | One test runs at a time on one simulator, so there is no traffic to count. The standing rule "three failures of one step stop the slice" (`mobile-test-automation-mvp-rehearsal.handoff.md:38`) is a breaker written in prose. | No breaker library at PoC scale, because no metric could drive it. The stage runner gets a batch rule instead: a usage-limit or auth fault stops the batch and tells the owner, instead of failing every remaining test on the same exhausted credential (D0). |
| **Bulkhead C8** | Partition per provider × model × credential, size from hold time, and pair every semaphore with a walk-away timeout. | The device is the real compartment: one simulator, one test at a time. A paused test closes its Appium session and releases the device (lifecycle rule 6). | If D5 fans out (parallel branches or batches), the device is a one-permit semaphore. Model-only work such as the intake agent may run beside it. A paused run never holds the device permit. |
| **GracefulDegradation C11** | Class each dependency as hard or soft. Never stub a completion. Use "a cheaper algorithm, not a cheaper truth". A guardrail fails closed; it isn't a fallback. | The intake agent is soft and already fails silent (AC-26.6), and `--no-intake` is its kill switch. The author's model is hard: a failed run ends `attempted_and_failed`, never with a made-up script. The gates fail closed: lint, finalize, the replay verdict, and ADR 0024's checks on a free-text reading. | Keep the classes for every adapter. A cheaper model may stand in for the intake agent. A fallback for the **author** is a different arm: it is chosen at run start and labelled, never switched mid-run, because arms are never pooled. Every adapter meets the same fail-closed gates. |
| **LoadShedding C10** | Admit work before the expensive call, drop doomed work by its remaining deadline, and shed batch work first. | Already in place: the gate refuses before any model call (exit 2), and a resumed segment with no budget left never calls the model (`runner.ts:822`). | Keep admission in the runner, before any adapter is called, so it holds for all of them. Little else applies at PoC scale. |

### 4.2 Who decides what, once there are adapters

The coordination rule, with each decision in one layer:

| Decision | Cards | Layer |
|---|---|---|
| Whether to call at all | C1, C10 | Stage runner: admission before each segment; stop the batch on a usage-limit or auth fault |
| How long to wait | C7 | Adapter: per-attempt timeout. Runner: one remaining-deadline budget passed down |
| Whether to try again | C2 | Adapter only, through its SDK or client. Never the runner, never a node retry on a model node |
| Whether trying again is safe | C9 | `ToolDispatcher`: device effects keyed and recorded |
| What the person gets | C11 | Runner: `attempted_and_failed` with its reason, or a run without the soft intake list. Never a stub |
| How much runs at once | C8 | Stage runner: one device permit |

### 4.3 Design patterns the port uses (from the standard literature, not the sdp cards)

| Pattern | Source | Where it lands |
|---|---|---|
| Ports and Adapters (Hexagonal) | Cockburn (2005) | `AuthorLoop` is a driving port; each vendor's loop is an adapter |
| Adapter | Gamma et al., *Design Patterns* (1994) | Each vendor loop wrapped to `AuthorLoop`; each provider API wrapped to `ModelClient` |
| Anti-Corruption Layer | Evans, *Domain-Driven Design* (2003) | Vendor vocabulary (session ids, stop reasons, error codes) is translated in the adapter, so `pause-state.json` and the viewer never hold it |
| Strategy | Gamma et al. | A run setting (`--loop`) picks the adapter; the runner doesn't change |
| Memento | Gamma et al. | `ResumeToken`: the adapter's saved state, opaque to the runner |
| Decorator | Gamma et al. | Caps, tracing and the idempotency record wrap `ToolDispatcher` without changing the handlers |
| State | Gamma et al. | The stage runner (D5): each stage a state, entered by which artifacts exist, as the lifecycle table reads |
| Open/Closed | Meyer (1988); Martin, SOLID | A new adapter is added without editing the runner or the tools. Fitness function F1 (§3) is the test that keeps it closed |

### 4.4 A working example of these patterns: the owner's `agenticframework` workspace

The owner pointed at `~/Code/agenticframework` (outside this repository; read-only on 2026-12-19, branch `fix/governance-four-pillar-hardening`). It is a Python LangGraph ReAct agent with a Next.js frontend, and it already runs most of what §3 to §6 propose. It is a hosted, multi-user chat product, and LDATm is a local, single-user run console, so the patterns transfer and the product parts (sign-in, cloud hosting, a credentialed backend-for-frontend) do not. File names below are in that workspace **[verified there]**.

| What it does | Where | What LDATm takes from it |
|---|---|---|
| **One runtime port.** `AgentRuntime` has three methods: `run` yields a stream of canonical `DomainEvent`s, `cancel` is idempotent, `get_state` returns the thread's state. One `Protocol` per ports module. | `agent_ui_adapter/ports/agent_runtime.py` | `AuthorLoop.run` should **yield the event stream** instead of writing to a separate `TraceSink`: one output serves the viewer, the UI and the tests. Add `cancel` for the stop command (D7). |
| **A scripted adapter and a conformance suite.** `MockRuntime` replays a list of events and can fail after N, so everything above the port is tested with no LangGraph, no model and no I/O. | `agent_ui_adapter/adapters/runtime/mock_runtime.py` | A scripted `AuthorLoop` adapter in T1-a, plus one conformance suite that every adapter must pass. It is the no-key tier for the port, and the check that the port isn't shaped like the Claude SDK. |
| **Domain events inside, AG-UI only at the wire.** 14 frozen domain events, each with a required `trace_id`. A pure translator maps them to AG-UI and refuses an event without a `trace_id`. | `agent_ui_adapter/wire/domain_events.py`, `translators/domain_to_ag_ui.py` | D7's "our own schema that maps to AG-UI" is this design, already working. Keep AG-UI out of the port and translate at the edge. Give every event the run id. |
| **A person's answer reuses the tool-call pattern.** Approval is a registered tool; the answer comes back as a tool result; no new event type. | `tests/architecture/test_agent_ui_adapter_layer.py` (T7) | LDATm's `ask` is already a tool, so the same wire shape fits. |
| **The effect runs only after the pause resolves.** The shell-approval gate runs the command "strictly after the interrupt resolves, so a node re-execution on resume … is naturally idempotent". The interrupt function is injected, so the gate is tested with a scripted resume. | `orchestration/shell_approval_gate.py` | The cheapest answer to the re-run hazard of D4 and D5 (C9): in any LangGraph node, nothing touches the device before `interrupt()`. It narrows H8 but doesn't settle it, because LDATm's ask comes after earlier taps in the same run. |
| **LangGraph is confined to one layer.** Only `orchestration/` may import `langgraph`; nodes are thin wrappers of 10 to 15 lines "so the framework-swap fallback" stays possible; tests enforce the import rules. | `AGENTS.md` invariants 3, 4 and 6; `orchestration/AGENTS.md`; `tests/architecture/` | If LangGraph enters LDATm (T2-b or T3-b), it lives in one adapter folder, and F1 covers it like any vendor SDK. |
| **Model choice by tier, behind one service.** A registry of model profiles (Anthropic, OpenAI, DeepSeek, GLM, Fireworks) over LiteLLM. The router picks by tier and never by name. | `services/llm_config.py`, `services/llm_providers/` | This is the `ModelClient` port of D2, working in Python. LiteLLM is a Python library, so it suggests a further option, T2-e below. |
| **A composition root, and a two-file swap rule.** Only the composition root names adapters. A substrate swap "must touch exactly two files": the new adapter and the selector. One test fails a change that touches both a service and the adapter ring. | `docs/style-guides/STYLE_GUIDE_FRONTEND.md` rules F1 and F3; `tests/architecture/test_mphase2_swap_radius.py` | The acceptance test for T1-a and the worksheet's "files changed outside the adapter = 0": adding the second adapter touches the adapter folder and the selector only. |
| **SSE transport built for reconnects.** A per-thread buffer replays events after `Last-Event-ID`, a heartbeat comment goes out every 15 seconds, and a bounded queue makes a fast producer wait. | `agent_ui_adapter/transport/resumption.py`, `heartbeat.py`, `backpressure.py` | For UI-1. LDATm's cursor is simpler, because the run folder's files are the durable log, so no buffer is needed. The heartbeat is worth copying: a run can sit silent for minutes while it waits on the device or a person. |
| **The frontend mirrors the backend ring.** Browser, backend-for-frontend and middleware each use the same five folders: `ports/`, `adapters/`, `wire/`, `translators/`, `transport/`. SDK imports are allowed only in `adapters/`. | `STYLE_GUIDE_FRONTEND.md` §1 and invariants F-R1 to F-R9 | Use the same five names inside `tooling/ldatm-app/` so one vocabulary covers both workspaces. Next.js, CopilotKit and the credentialed middleware are more than a local run console needs (D7 keeps server-rendered pages). |
| **Decisions leave a trail.** A test fails when a trigger path changes with no new ADR. | `tests/architecture/test_adr_ratchet.py` | Optional later; LDATm's ADR discipline is manual today. |

**A further adapter option this suggests (T2-e).** Build the non-Claude Author loop in Python, on the stack the owner already runs (LangGraph and LiteLLM), as an adapter in its own process. For it: the helpers are Python, the owner knows the stack, and LiteLLM already covers the providers. Against it: the port then crosses a process boundary, and the tool handlers that bind the run's flags are TypeScript (`tools.ts`), so the Python loop must call them through the shared tool server (D3) or the rules get written twice. So T2-e pulls T5-a forward.

### 4.5 What to reuse from `agenticframework`, direction by direction

The owner asked what the directions of §6 can take from that workspace, where "we already have some solutions". Each row says how the reuse would happen:

- **Code:** the module could be used nearly as it is. This applies only on LDATm's Python side, or under T2-e.
- **Port:** the design is rewritten in TypeScript inside `tooling/ldatm-app/`.
- **Pattern:** only the idea carries over.

Copying code between the two repositories is the owner's call. The parts tied to the hosted product stay behind: WorkOS sign-in, Langfuse and Mem0 adapters, the Cloud Run middleware, and the trust kernel's signed identity.

| Direction | Take from `agenticframework` | How | Notes |
|---|---|---|---|
| **D0** usage-limit stop | The mock providers of its testing guide: an error provider that always fails, and the failure-mode matrix (`research/tdd_agentic_systems_prompt.md`, Patterns 6 and 11). The frontend port's rule that a stream "ALWAYS terminates with a `run_completed` or `run_error` event", with a closed `error_type` list (`frontend/lib/ports/agent_runtime_client.ts`). | Pattern | Test the usage-limit stop with a scripted failing provider, no key. The closed error list is the `fault.class` of §5. |
| **D1** the Author port | `AgentRuntime` (`agent_ui_adapter/ports/agent_runtime.py`); `MockRuntime`; the composition root as the only file that names adapters; the import-rule test that parses source files without running them (`tests/architecture/test_dependency_rules.py`, with the rules in one shared table); the swap-radius test. | Port | This is most of T1-a's design, already proven. The five folder names (`ports/`, `adapters/`, `wire/`, `translators/`, `transport/`) carry over as they are. |
| **D2** a loop of our own | `ModelProfile` (`services/base_config.py`): the provider's model id, a tier, the context window, `cost_per_1k_input` and `cost_per_1k_output`, and capability flags such as `supports_temperature`. The registry and tier lookup (`services/llm_config.py`). The `provider: "direct"` escape for a model LiteLLM can't serve (`services/llm_providers/`). The usage record of each model call: tokens in, tokens out, cost, latency (`services/eval_capture.py`). | Port, or Code under T2-e | The price fields settle H3: spend is tokens times the profile's prices. The capability flags and the direct escape are evidence for D2's risk: that file records one model that rejects a `temperature` parameter and one whose tool loop fails through LiteLLM. So `ModelClient` needs per-model flags from the start. |
| **D3** the shared tool seam | The tool registry that hands out each tool's JSON schema, and the "virtual tool" for a person's approval, whose executor raises an error if anything runs it on the server, so a misconfigured runtime "fails loud, not silently auto-approves" (`services/tools/hitl.py`). | Pattern | The same rule as LDATm's "never approve on the person's behalf". Its three approval bands (auto, ask, deny, with a shadow mode that only records; `orchestration/shell_approval_gate.py`) are a model for a later permission policy, not for the current scope. |
| **D4** LangGraph as an Author adapter, and **T2-e** | The LangGraph runtime adapter, which turns the graph's event stream into domain events and lets no LangGraph type past its boundary; its mapping table is in the file's header (`agent_ui_adapter/adapters/runtime/langgraph_runtime.py`, 895 lines). The effect-after-interrupt rule (§4.4). The optional SQLite checkpointer dependency (`pyproject.toml`). | Code under T2-e; Port under T2-b | Under T2-e this is the largest reuse: the adapter, the model registry and the checkpointer already work together. Under T2-b (LangGraph in TypeScript) only the mapping and the rule carry over. |
| **D5** the stage runner | The checkpointer wrapper that counts saves and restores (`orchestration/checkpointer_wrapper.py`), a Decorator like the one §4.3 names. The rule that graph nodes are thin and hold no domain logic. | Pattern | Only matters for T3-b. One caution from the same workspace: its single graph file, `orchestration/react_loop.py`, is 4,397 lines, so plan how a graph file splits before it grows. |
| **D6** safer skill path | The deterministic-first guardrail: regex rules run first, and a model judge is optional and off in CI (`services/guardrails.py`). | Pattern | Matches LDATm's "landmarks by code, then text, then screenshot, then ask" order. Nothing new to build. |
| **D7** the UI | The SSE transport modules, which use only the standard library: replay after `Last-Event-ID`, a 15-second heartbeat, a bounded queue (`agent_ui_adapter/transport/`). The domain-event-to-AG-UI translator. The frontend port's `streamRun` and idempotent `cancel`, and its pause: aborting the stream leaves the checkpoint, and a new `streamRun` resumes. | Pattern for the Python pages; Port for a TypeScript shell | LDATm's viewer server is threaded standard-library Python (`build_viewer.py`), and those modules are asyncio, so they are a design to follow, not a drop-in. |
| Prompts, across all adapters | Prompts as files, rendered through one service that logs every render (`services/prompt_service.py`). | Pattern | LDATm already keeps prompts as files with slots (`prompts/*.md`). The lesson is the single render point, so every adapter gets the same text (§9, prompt drift). |
| Tests, across all directions | The testing guide's record-and-replay fixture: record a provider's responses once, then replay them with no key (Pattern 5). The consumer-driven contract test (Pattern 4). | Pattern | Record-and-replay lets the T2-c probe run in the no-key tier after one recorded session. The contract test is the conformance suite of §4.4. |
| Later, not now | The hash chain for a tamper-evident trace (`services/governance/hash_chain.py`), and the test that fails a structural change with no new ADR. | Pattern | The hash chain is what LDATm's ADR 0012 describes; the owner deferred that kind of hardening for the PoC phase. |

**What this changes in the picks.** The reuse is largest if the non-Claude loop is Python (T2-e), because the LangGraph adapter, the model registry and the checkpointer exist and work together. The cost is the one named in §4.4: the tool handlers are TypeScript, so T2-e needs the shared tool server (T5-a) first. If the loop stays in TypeScript (T2-a or T2-b), the reuse is design only, and it is still most of T1-a.

## 5. What the port has to carry, from the code

Every place where the Author app depends on the Claude SDK today **[verified]**:

| Concern | Today, in the Claude SDK path | Evidence | What the port has to say |
|---|---|---|---|
| Agent loop and model | `query()` | `runner.ts:6` | `AuthorLoop.run(segment)`: one segment of one run |
| Tool handlers | `callTool(name, input, ctx)` is plain TypeScript and imports no SDK | `tools.ts:1-6`, `tools.ts:148` | Already neutral. Every adapter calls the same dispatcher. |
| Tool descriptions | One table | `tools.ts:96` | Shared. Each adapter maps it to its own schema form. |
| Closed tool set | The dispatcher refuses any name outside its eight (`tools.ts:173`). The SDK's `allowedTools`, `dontAsk` and a PreToolUse guard decide which of the eight a segment may call. | `options.ts:196`, `:213`, `:234` | Move the per-segment set into the dispatcher, so it holds for every adapter (class over instance). |
| Turn and spend caps | SDK `maxTurns` and `maxBudgetUsd`; spend read from the SDK's `total_cost_usd` | `options.ts:232`, `runner.ts:336`, `runner.ts:412` | Each adapter reports usage. An adapter of our own estimates spend from token counts and a price table, which is still "a client-side estimate" as ADR 0021 already says of the SDK figure. |
| Wall-clock cap | Runner code | ADR 0021 Decision, Caps | Unchanged |
| Ask pause and resume | PreToolUse `defer`; `pause-state.json` holds the SDK session and the deferred call; resume re-enters the SDK session | `runner.ts:503-509`, `runner.ts:311`, `runner.ts:648` | An opaque, adapter-owned resume token. The helper keeps owning `pause-state.json` (`runner.ts:449`). |
| Trace for the run viewer | The SDK transcript `<session_id>.jsonl`, whose line shapes the SDK doesn't document | `build_viewer.py:10`, `:25` | One normalized event file that every adapter writes. `helper-calls.jsonl` is already SDK-free. |
| Thinking | `thinking: {type: "adaptive", display: "summarized"}` | `options.ts:228` | An optional capability, not a requirement |
| Intake agent | A second SDK loop with two tools | `intake-agent.ts:4`, `:28-31` | The same port, a second use. Model-neutral intake comes free once the port exists. |

**Shape (illustrative, not a spec):**

```ts
// Driving port: one segment of one run (first segment, read segment, or resume).
interface AuthorLoop {
  readonly label: string;                       // recorded as the run's agent, e.g. "ldatm-app/claude-sdk"
  capabilities(): { pauseResume: boolean; thinking: boolean; spend: "reported" | "estimated" };
  run(segment: SegmentInput): Promise<SegmentOutcome>;   // or an async stream of run events that ends in the outcome (§4.4)
  cancel(runId: string): Promise<void>;                  // idempotent, for the UI's stop command (§4.4, D7)
}

interface SegmentInput {
  runDir: string; modelId: string; systemPrompt: string;
  start: { firstMessage: string } | { resume: ResumeToken };
  caps: { turns: number; usd: number; ms: number };
  tools: ToolDispatcher;    // callTool plus the segment's allowed set; the same for every adapter
  trace: TraceSink;         // normalized events for the viewer
}

type SegmentOutcome =
  | { kind: "finalized" } | { kind: "paused"; resume: ResumeToken }
  | { kind: "stopped"; reason: string }
  | { kind: "fault"; class: "usage_limit" | "auth" | "refusal" | "retries_exhausted" | "other"; reason: string };
// The fault class follows the sdp cards (§4): the runner stops a batch on usage_limit or auth, never retries a model call.
// Every outcome also carries usage: { turns, usd, ms }.
type ResumeToken = { adapter: string; opaque: string };   // the SDK session and deferred call, or a saved message log
```

**Two levels of adapter.** An `AuthorLoop` adapter is one of two kinds:

- an **agent SDK that owns its loop**: the Claude Agent SDK, a LangGraph agent graph, or another vendor's agent SDK;
- **a loop of our own**, which has a second, smaller port, `ModelClient`: one chat call with tools. Its adapters are provider APIs.

You can't swap only the model *under* the Claude Agent SDK. Its provider options are all Claude. Pointing `ANTHROPIC_BASE_URL` at a translating gateway is documented only for routing through a proxy (mirror `claude-code-env-vars.md:142`), not for running other vendors' models: not recommended, **[needs-probe]** at best.

## 6. Directions

### D0. Stop cleanly on the account's usage limit (do it regardless)

The newest live run died on the account's API usage limit, in both loops (P9). By RetryBackoff C2 and CircuitBreaker C1 (§4), that class is never retried and stops a batch until a person acts. Two small acts:

- The owner raises or confirms the API usage limit before any further live run, the arm-C pilot (AA70) included.
- The app maps a usage-limit or auth error to a stop reason of its own (for example `api_usage_limit:`) instead of `no_progress: runner_error`, so a batch stops and says why. The same classification later becomes part of the port's outcome (§5).

**Cost:** an hour **[estimate]**. **ADR:** none.

### D1. The Author port, with today's SDK path moved behind it (high probability)

- **Pattern followed:** ADR 0020's "Appium 3 behind a narrow device-driver port", and ADR 0021's choice to keep the helper CLIs as the seam so that arms differ by harness only. `tools.ts` is already SDK-free (§5).
- **What it is:** extract `AuthorLoop`, `ToolDispatcher`, `TraceSink` and `ResumeToken`. Move `query()`, `tools-sdk.ts` and the SDK half of `options.ts` into `adapters/claude-sdk/`. Add fitness function F1 as a no-key test: no module outside `adapters/` imports a vendor SDK. No behaviour changes.
- **Trade-offs:** `runner.ts` is 1,056 lines and its pause and resume paths are intricate (`runner.ts:717-850`). The 20 no-key test files pin today's behaviour, which is what makes the refactor safe. The port gives no new capability on its own.
- **What breaks if chosen:** nothing, if the tests stay green. The risk is a port shaped like the SDK (a leaky abstraction). Designing D2 or D4 alongside it is the check on that.
- **Stresses:** Maintainability (one more layer). It is a new abstraction (Ask-first), so it **needs an ADR**.

### D2. A loop of our own over a `ModelClient` port (high probability)

- **Pattern followed:** the runner already owns the wall-clock cap, the spend record and the pause file. A loop of our own extends that ownership to the turn loop.
- **What it is:** a plain tool loop: call the model with the tools, run the tool calls through `ToolDispatcher`, repeat until `finalize` or a cap. The pause state is the message list, saved as JSON beside `pause-state.json`. The first `ModelClient` adapter is one non-Claude provider's API. The owner picks which at run time.
- **Trade-offs:** pause and resume become simple, since our own message list is the state. In exchange the app has to estimate spend, handle each provider's tool-call format, and give up SDK features (summarized thinking, prompt caching unless the provider has its own, hooks). A library could do the provider mapping (a multi-provider client, or LangChain's chat models), but that is a new dependency. **[needs-probe]** for which one.
- **What breaks if chosen:** the viewer, until `TraceSink` exists (§5). The eval versions too: same prompt file, new loop, so it is a new arm label, grouped and never pooled.
- **Stresses:** Verifiability. A weaker model under the same gates fails more, which is the measurement working, not a defect. It is a new dependency if a library is used, so it **needs an ADR**.

### D3. One tool seam for every host: `_ldatm` as an MCP server (high probability)

- **Pattern followed:** the port brainstorm's D3 ("class over instance"). It is still open, pending a Cursor MCP probe.
- **What it is:** the tool dispatcher becomes a local MCP server. Any loop can use the same closed tool set: the Claude SDK, LangGraph, a loop of our own, Cursor with Grok, or Claude Code.
- **Trade-offs:** this is the only direction that also gives the **skill path** (where non-Claude models already run, P5) the code-enforced tool rules. But the ask pause is an SDK hook, not an MCP feature, so pausing stays each loop's own job. It adds a process boundary.
- **Stresses:** Interoperability (the gain) and Reliability (a server to keep up). It is a new service (Ask-first), so it **needs an ADR**.

### D4. LangGraph as the model-neutral Author adapter (exploratory: the owner's tool, applied at the loop)

- **What it is:** an `AuthorLoop` adapter built as a LangGraph agent graph: a model node using any provider's chat model, a tool node over `ToolDispatcher`, and the ask in a node of its own that calls `interrupt()`. Resume passes the bound answer back with `Command`, and a checkpointer holds the messages **[docs]**.
- **Works because:** LangGraph's interrupt plus checkpointer is exactly a model-neutral durable pause, which is the hardest part of D2 to hand-build well.
- **Trade-offs:** on resume, a node runs again from its start **[docs]**, so nothing with a device effect may sit before `interrupt()` in the same node (worksheet §5.4, and Idempotency C9 in §4). The checkpointer is a second store beside `pause-state.json`, so the run folder must stay the source of truth. LangGraph and LangChain are a heavy, fast-moving dependency (laws Corollary 1). The free-text read segment (`runner.ts:771-793`) maps to a resumed graph step, but nobody has tried it. **[needs-probe]**
- **Stresses:** Reproducibility only if the graph leaks into replay; it mustn't. It is a new dependency, so it **needs an ADR**.

### D5. A stage runner: LangGraph as the outer graph, or plain TypeScript (exploratory: the original proposal)

- **D5-a, LangGraph outer graph:** the nodes are preflight and Glance → provision → [resolve] → intake agent → author (through `AuthorLoop`) → replay → report. The state is small: the run folder, ids, each stage's status and short reasons, never transcripts. `interrupt()` handles the Glance approval, an ask, and the end review.
- **D5-b, plain TypeScript runner:** the lifecycle table as code, which was the port brainstorm's plan. It routes by which artifacts exist, the run folder is the checkpoint, and it needs no dependency.
- **Trade-offs:** D5-a gives a picture of the graph, retries, and fan-out for batches later. But routing by artifacts already gives idempotent re-entry, and the run folder is already a durable checkpoint, so LangGraph adds a second store and the re-run hazard of D4. D5-b is less machinery and follows ADR 0003's central coordinator.
- **Gate:** both are the "batch runner" work that ADR 0021 holds until the owner reviews the arm-C pilot (P8). Neither is needed for model choice (P6).
- **Stresses:** Reliability (worksheet §5.4, zero duplicated device runs; Idempotency C9 and Bulkhead C8 in §4). New abstraction; D5-a also a new dependency. **Needs an ADR.**

### D6. Make the existing non-Claude path safer instead of building a new loop (exploratory: the demand side)

- **What it is:** non-Claude authoring already exists (arm A, Cursor with grok-4.7, P5). Move the rules ADR 0021 built the app to enforce into the helpers, or into D3's server: a turn cap counted from `author-steps.jsonl`, the wall-clock cap from the start stamp, the closed tool set. Then the skill path gets them whatever model it runs. In parallel, the intake list (ADR 0026) and the locator memory already cut how much any model has to do. Growing them lowers the stakes of the model choice.
- **Trade-offs:** no new loop, no new dependency. But Cursor's spend can't be measured (a 2026-11-19 feasibility check found token tracking works for Claude Code only), so the spend cap stays prose there, and there is still no programmatic host for a UI.
- **Stresses:** Security (the rules in helpers have to be bypass-proof against a shell-capable agent). **ADR:** probably not; it is a helper change and an eval version.

### D7. A pipeline UI, and how its frontend talks to the backend (the owner's addition, 2026-12-19)

**Frame.** In ports and adapters, a UI is one more **driving adapter**, beside the CLI and the coding agent's skills. It calls the application's use cases, never a vendor SDK or a helper directly.

- **Commands:** start a run (test, subject, loop, model), approve intake, answer an ask, decide a review, resume, stop.
- **Queries:** list runs, a run's timeline, a run's verdict, live events since a cursor.

The CLI and the skills keep calling the same helpers, so arms A and B keep working. Every page must still run on its own from the skill path.

**Rules any UI keeps** (from today's code and specs):

- Only a person submits a form: no agent click, CDP click or synthetic POST (lifecycle rule 4, AC-0.3).
- Every submit carries the token minted when its page was served, checked in constant time (`resolve_studio.py:619`).
- The server binds to 127.0.0.1 and checks the Host header, so a web page can't reach it by pointing a name at the loopback address (`build_viewer.py:685-686`). A command endpoint that can start a paid run needs the same token and Host check as a form.
- An answer binds only through code checks (ADR 0024), and the helpers stay the only writers of the run folder (ADR 0014; ADR 0021, Helpers).
- The pages hold screens and prompts, so nothing served leaves this Mac or enters Git.

**Integration patterns, with trade-offs** (general literature, applied here):

| Concern | Options | Recommendation and its cost |
|---|---|---|
| Reads and writes | **CQRS**: queries come from projections over the run folder's append-only files, and commands go through narrow endpoints that call the runner and helpers. Or a CRUD API over a database. | CQRS over the files. `report_build.py` is already "a pure read-model projection" (`ldatm-report` SKILL.md), and the viewer is another. A database would be a second source of truth beside the run folder (§9). Cost: a projection lags a write by one refresh. |
| Live updates | Short polling (today), **Server-Sent Events**, WebSocket | SSE for a run's event stream, resuming from the cursor the viewer already uses for `changes?since=`, so a reconnect picks up where it left off. Commands stay plain POSTs: they are rare and discrete, so a two-way WebSocket buys nothing. Polling stays as the fallback. **[needs-probe: H10]** |
| Event vocabulary | Our own schema, or **AG-UI** | One run-event schema: the `TraceSink` of §5, shared by the viewer, the UI and every adapter. Shape it to map onto AG-UI: `RUN_STARTED`, `RUN_FINISHED` and `RUN_ERROR`; `STEP_STARTED` and `STEP_FINISHED` for stages; `TOOL_CALL_*`; `STATE_SNAPSHOT` and `STATE_DELTA`; and a `RUN_FINISHED` with an interrupt outcome for a pause **[docs]**. Device screens, helper calls and verdicts become custom events. Adopting AG-UI outright buys ready clients (CopilotKit, which the owner's other workspace uses), but it is chat-centred and young. A mappable schema keeps that door open. |
| The person's forms | (a) Keep the five one-shot servers and link to them from a shell. (b) **Strangler Fig** (Fowler): one local origin that routes to the existing renderers and checks, moving pages under it one at a time. (c) Rebuild the forms in the new frontend, posting to the helpers' checks. | (b). (a) can't embed the forms: the Glance form sends `X-Frame-Options: SAMEORIGIN` (`intake_form.py:734`), and a server on another port is another origin. (c) would copy detailed form specs (AC-AS7, AC-IB3.5, AC-FA9.2) for no gain now. **[needs-probe: H11]** |
| Rendering | Server-rendered HTML with small scripts, as today, or a single-page app (React, Next.js) | Server-rendered first, grown from `/ldatm-view`, as the owner picked on 2026-12-14. Move to a single-page app when the interaction outgrows it; that is a new dependency and an ADR. |
| Backend-for-frontend | A separate BFF service, or the app server's own query side | No separate BFF: one person, one UI. The app server's query side does the job. |
| Host and language | The Python pages, or the TypeScript app | The TypeScript app hosts the shell and the event stream (settled 2026-12-07). The Python helpers keep rendering and checking the forms behind it. Two runtimes, which is already the case. |

**Steps, and what each needs:**

- **UI-0, the event contract:** design `TraceSink` as the UI's event schema. It needs only T1-a or T2, and builds nothing extra.
- **UI-1, live read side:** SSE in `/ldatm-view`, over UI-0's events.
- **UI-2, one origin for the forms:** Strangler step 1. Independent of the port.
- **UI-3, commands:** start, resume and stop runs from the page. Needs the stage runner (T3), because "start a run" chains stages.

**Stresses:** Security. A loopback server that can start paid runs is a new target; the token and Host checks are the control, and the stop-loss still caps spend. **ADRs:** the use-case API (a new abstraction), and a frontend framework if one is adopted.

## 7. Lead direction and hypotheses

**Lead:** D1 (the port), then **one** non-Claude adapter, D2 or D4, chosen by a small probe on one test. The stage runner (D5) is a separate track, behind the pilot gate.

| # | Hypothesis | Status | Evidence |
|---|---|---|---|
| H1 | Works **because** the tool handlers are already SDK-free. | **validated** | `tools.ts:1-6` imports only Node, `binding.js` and `plan-schema.js`; `callTool` at `tools.ts:148`. |
| H2 | Works **because** the SDK is confined to a few modules. | **validated, with a correction** | ADR 0021 said "only the runner and the options module import the SDK". Today `tools-sdk.ts` and `intake-agent.ts:4` do too. That is still four modules, all of which move into the adapter. |
| H3 | Safe **because** the caps are runner code. | **partly refuted** | Only the wall-clock cap is runner code. The turn and spend caps are SDK options, and the spend figure is the SDK's (`options.ts:232`, `runner.ts:336`). Each adapter has to report usage, and a loop of our own has to estimate spend. The owner's other workspace does this with per-model price fields (§4.5, D2). |
| H4 | Safe **because** the closed tool set holds for every adapter. | **partly validated** | The dispatcher refuses unknown names (`tools.ts:173`). Which tools a segment may call is set in SDK options (`options.ts:196`, `:213`) and has to move into the dispatcher. |
| H5 | Safe **because** the pause state is file-based. | **partly validated** | The helper owns `pause-state.json` (`runner.ts:449`), but the SDK session and deferred call are stored in it (`runner.ts:503-509`). It needs an opaque, adapter-owned token. |
| H6 | The run viewer keeps working. | **refuted as things stand** | `build_viewer.py` reads the SDK transcript, whose shapes are undocumented (`build_viewer.py:10`, `:25`). It needs `TraceSink` and a second reader. |
| H7 | The results stay comparable. | **validated (rule)** | Arms are grouped per agent and model and never pooled (ADR 0021 Consequences, and the owner's standing rule that the agent and model are chosen at run time). A new adapter is a new arm label. |
| H8 | LangGraph's pause fits the ask and read flow. | **needs-probe** | Resume re-runs the node **[docs]**. The read segment (`runner.ts:771-793`) hasn't been mapped to it. The owner's other workspace handles the re-run by running the effect only after the interrupt resolves (§4.4), which shows the pattern works but not that LDATm's ask fits it. |
| H9 | A non-Claude model can do the Author job through our loop and prompt. | **needs-probe** | Grok authors on the skill path today (178 runs), but never with the app's prompt and tools. Its outcomes there are in the batch summaries, outside Git. |
| H10 | SSE works in the browsers the pages open in: the Cursor and Claude in-app browsers, and the OS browser fallback. | **partly verified** | **[probed 2026-12-19]** In the Claude desktop app's browser pane, a throwaway loopback server pushed events 0.7 s apart and the page got each one as it was sent (at 50, 735 and 1,440 ms), so nothing buffered them. After the server closed the stream, the page reconnected by itself and resumed from the next event through `Last-Event-ID`. Cursor's in-app browser and the OS browser are not tried. Polling works in all of them today (`viewer.src.html:428-441`). |
| H11 | One origin can host the Python forms without weakening their checks. | **needs-probe** | Each form mints its own token and checks it (`intake_form.py:709-710`, `resolve_studio.py:619`). A proxy must pass the token through and keep the Host check, which today accepts only `localhost` and `127.0.0.1` (`build_viewer.py:686`). |

## 8. Dependencies and costs

- **Do regardless:** D0.
- **Sequenced:** D1 → (D2 or D4) → `TraceSink` and the viewer's second reader → an arm-D run on a matched set, compared against arm C (DR-AA1's shape, the parity half of the §3 measure).
- **Independent and parallel:** D3. It can replace the in-process dispatcher later without changing the port.
- **A different goal on the same code:** D5. It is an operational deliverable and doesn't serve model choice. If D4 wins the probe, D5-a reuses the dependency. If it loses, D5-b needs none.
- **Independent rule decisions (Q-D):** show the stated intent before the author starts (ADR 0026's option A, which needs a model call before approval, a rule change), or reuse an earlier answer instead of asking again. Both change rules under ADRs 0022 and 0026, not the plumbing.
- **The UI (D7):** UI-0 rides on T1-a or T2. UI-2 is independent. UI-1 needs UI-0. UI-3 needs the stage runner (T3). Command-side UI work is held by ADR 0021 until the pilot review, as the runner is.
- **Engineering time [estimate]:** D0 an hour; D1 3 to 5 days; D2 or D4 1 to 2 weeks each; D3 about a week; D5-b 3 to 5 days, D5-a about a week; UI-0 within T1-a; UI-1 2 to 3 days; UI-2 about a week; UI-3 about a week after T3.
- **Calendar time:** the load-bearing wait is the matched-set comparison. AA70's plan budgets up to about 10 hours of device time per arm.
- **ADRs:** D1 (new abstraction); D2 and D4 (new dependency, and a new model provider receiving run files, which before gate 1 is allowed only on allowlisted open-source subjects); D3 (new service); D5 (new abstraction, and for D5-a a new dependency). ADR 0001's scope exception already covers "LDATm MVP tooling on allowlisted open-source subjects" (ADR 0021 Decision), so a new loop inside this app needs no further exception.

## 9. Risks to carry into the spec

- **Lowest common denominator.** SDK-only features (summarized thinking, the PreToolUse defer, prompt caching, hooks) become optional capabilities, not port requirements. The runner refuses a run profile that an adapter's `capabilities()` can't serve.
- **Two orchestrators fighting.** No LangGraph inside the Claude SDK adapter, and one loop per segment.
- **Stacked retries (C2).** A provider SDK retries by default. A LangGraph node retry policy or a runner retry on top would multiply calls and spend. Retries live in one layer: the adapter.
- **Repeated device effects (C9).** Any resume that re-runs code (LangGraph's node re-run, an SDK session resume) must find a recorded `act` and not tap again.
- **Hybrid agents.** Running LangGraph-native agents beside Claude SDK agents means two tool wrappings unless D3 lands, two trace formats unless `TraceSink` lands, and prompts tuned on Claude that may do worse on other models. Each new adapter needs its own matched-set run before its results count.
- **A local server that spends money.** Once the UI can start or resume runs (UI-3), a missed token or Host check lets any web page open in the browser start a paid run. Every command endpoint gets the forms' checks, and a no-key test asserts it.
- **Two stores.** The run folder stays the source of truth. A checkpointer is derived from it and can be thrown away.
- **Prompt drift.** One system prompt file and one table of tool descriptions serve every adapter. A model-specific change is a new eval version.
- **Volatile Core.** The port should change rarely. If every new adapter changes it, the port is wrong (the style decision's microkernel antipattern).

## 10. A lean proposal, with what each pick buys and what it costs

The owner, 2026-12-19: propose a solution that uses `agenticframework` and keeps the best part of it; keep the system lean and simple; and for anything picked, from there or from the other directions, say what we get and what we pay.

**The proposal in short.** Keep the Author app in TypeScript. Give it the shape of the `agenticframework` adapter ring, but only the three folders it needs today. Add one second loop of about 300 lines **[estimate]** that speaks the OpenAI-compatible chat format with Node's built-in `fetch`. That adds no dependency: no LangGraph, no LangChain, no Python agent process, and no UI build yet.

**Why that wire format.** `agenticframework` already took this road. Its direct clients for GLM and Fireworks post to the provider's OpenAI-compatible `/chat/completions` endpoint (`services/llm_providers/glm_direct.py:87`; `fireworks_direct.py:9` calls it "identical"). They are 191 and 49 lines. The GLM client exists because the library in between sent a tool-message array that the provider's validator rejected, "failing every multi-turn case" (`glm_direct.py:3-6`). For a tool loop, the plain client was the fix there. **[verified there]**

### 10.1 What we pick

| # | Pick | Taken from | What we get | What we pay |
|---|---|---|---|---|
| 1 | One port, `AuthorLoop`: `run` yields the run's events and ends in an outcome; `cancel` is idempotent | `agenticframework`'s `AgentRuntime` | The model becomes an adapter choice. One output serves the viewer, a later UI and the tests | A refactor of `runner.ts` (1,056 lines), 3 to 5 days **[estimate]**, with no new capability by itself. The risk is a port shaped like the Claude SDK |
| 2 | Three folders now: `ports/`, `adapters/`, `wire/` (the event types). `translators/` and `transport/` wait for the UI | The five-folder ring | One vocabulary across both workspaces, and no empty layers | Import paths change once now and twice more later |
| 3 | `cli.ts` is the composition root; `--loop` picks the adapter | Its composition roots; rule F3 | A second adapter touches the adapter folder and the selector, nothing else | One more flag. Each adapter must write its own arm label, or results would pool |
| 4 | An import-rule test: no vendor SDK or provider client outside `adapters/` | Its `test_dependency_rules.py` | The port stays closed, for the price of one test | The test has to be written for TypeScript; one more thing to keep green |
| 5 | A scripted adapter and one conformance suite | Its `MockRuntime` | No-key tests for everything above the port, and proof the port isn't SDK-shaped | About a day **[estimate]**; the suite changes whenever the port does |
| 6 | The second adapter: our own loop over OpenAI-compatible `/chat/completions`, with `fetch` | Its direct provider clients | Most non-Claude providers through one small adapter and no dependency. Full control of the tool messages. A simple pause: the message list saved as a file | We own what an SDK gave us: one retry layer, a per-attempt timeout, tool-call parsing, and the error classes of §4. No summarized thinking. Prompt caching only where a provider does it by itself. "Compatible" endpoints differ in details. It is a new eval arm |
| 7 | One model-profile table: model id, base URL, the name of the key's environment variable, prices, capability flags | Its `ModelProfile` | A spend estimate for the stop-loss. Each model's quirks in one file. A new model is one row | Prices go stale and are updated by hand. The figure is an estimate, as the SDK's already is |
| 8 | Record a provider's responses once, replay them with no key | Its testing guide, Pattern 5 | The probe's reruns are free and run in the no-key tier | A recording goes stale when the prompt changes. It holds screen text, so it stays in the subjects workspace |
| 9 | The usage-limit stop (D0) | sdp cards C1 and C2 | A batch stops and says why | About an hour **[estimate]** |
| 10 | The rule "nothing touches the device before a pause resolves", written down, with no code | Its shell-approval gate | Ready on the day LangGraph or a stage runner arrives | Nothing now |

### 10.2 What we leave out, and what that costs

| Left out | What it would give | What it would cost | It comes back when |
|---|---|---|---|
| LangGraph, as the agent or as the stage runner | A durable pause and checkpoint, a picture of the graph, parallel branches | Two heavy, fast-moving dependencies; a second state store beside the run folder; the re-run-on-resume hazard; one more framework to learn in the app | A stage runner needs parallel branches or batches, or a second agent with a different shape appears |
| A Python agent process on LangGraph and LiteLLM (T2-e) | The most code reused from `agenticframework` | A process boundary on the port; the shared tool server first; two agent stacks to keep | The owner wants that reuse more than a small app |
| LiteLLM as a library | Wide provider coverage in one call | A Python dependency in a TypeScript app, and a layer that has already mangled one provider's tool messages | A wanted provider has no OpenAI-compatible endpoint. Then run LiteLLM as a local proxy and point the same adapter's base URL at it: a settings change, not code **[needs-probe]** |
| The shared tool server (D3) | One tool seam for every host | A new service | A second process needs the tools |
| The AG-UI translator, the SSE transport and the UI | A live console | More code and a larger attack surface on this Mac | UI-1 starts (D7) |
| The trust kernel, signed identity, hash chain, and model-judged guardrails | Audit-grade evidence | Complexity the PoC phase deferred | The production-ready stage |
| Posting traces to a hosted platform (LangSmith, Langfuse or another) | Hosted dashboards and sharing | Screens and UI text leave this Mac; a second process; redaction rules | The owner chooses a platform. It is then one export adapter that reads the event file (§10.5) |
| Pointing the Claude SDK at a translating gateway | No new code at all | The mirror documents `ANTHROPIC_BASE_URL` only for "a proxy or gateway" (`claude-code-env-vars.md:142`), not for other vendors' models. The SDK would price the run as Claude, so the stop-loss would be wrong, and Claude-only features could fail without notice | Never as the plan. At most a one-day trial, with a spend limit set on the provider's side |

### 10.3 Four whole solutions, side by side

| | S1: gateway only | **S2: lean ring and our own loop (proposed)** | S3: Python LangGraph and LiteLLM adapter | S4: LangGraph throughout |
|---|---|---|---|---|
| New code **[estimate]** | Settings only | The port refactor, plus about 300 lines and tests | The port refactor, a process bridge, and the tool server | The port refactor, an agent graph, and a stage graph |
| New dependencies | A proxy to run | None | LangGraph, LangChain and LiteLLM in Python; an MCP server | LangGraph and LangChain in the app |
| Processes per run | 2 | 1 | 2 or 3 | 1 |
| Models reached | Whatever the proxy translates | Any OpenAI-compatible endpoint; others through a proxy | Whatever LiteLLM maps, plus direct clients | Whatever LangChain's chat models cover |
| Code-enforced caps and tool rules | Kept, but the spend figure is wrong | Kept; spend from the profile table | Kept only through the tool server | Kept |
| Pause and resume | The SDK's | A saved message list | LangGraph's checkpointer | LangGraph's checkpointer |
| Reuse from `agenticframework` | None | Its design: port, ring, tests, profiles | Its design and its code | Its design |
| Main risk | Unsupported use; silent failures | We own the loop's edge cases | The most moving parts | Two frameworks before any result |

**Why S2.** It is the smallest design that makes the model a real choice and keeps every rule the app enforces in code. It takes the best part of `agenticframework`, which is its discipline (one port, adapters at the edge, tests that hold the boundary, models as data), and leaves its machinery. S3 reuses more code and costs the most moving parts. S4 buys durability the run folder already gives. S1 is cheap and unsafe for the stop-loss.

**How we know it stays lean.**

- `package.json` gains no runtime dependency, so ADR 0021's "No other runtime dependency" still holds, and only the port needs an ADR.
- The second adapter stays under about 400 lines. If it grows past that, the port or the loop is wrong.
- A new model is one profile row. A new provider is a row, or one small adapter.

**What is still unknown.** Whether a non-Claude model can do the Author job with this prompt and these tools (H9). And whether the chosen provider's endpoint accepts our multi-turn tool messages as they are; `agenticframework` met one that needed a direct client. Both are settled by the probe: one test, recorded screens, no device.

### 10.4 Fit for a mobile-testing pipeline

The owner, 2026-12-19: the best fit has to be judged for this pipeline, which tests mobile apps and must accommodate emulators, simulators, real devices and Appium (heard as "APM"), in the backend and in the frontend.

**Two things vary, and they stay apart.** One is who decides the next step: the model and its loop, behind `AuthorLoop`. The other is what gets driven: the device target, behind the Python helpers and Appium ([ADR 0020](../architecture/adrs/application/mobile-test-automation/0020-use-appium-3-behind-a-narrow-device-driver-port.md), a narrow `DeviceDriver` port). A loop adapter never knows the device, and a device change never touches a loop.

| Device target | Today | Where it varies |
|---|---|---|
| iOS simulator | The only target: the app's gate refuses any other platform (`gate.ts:166`) | Helpers, the XCUITest driver, `.ldatm/binding.toml` |
| Android emulator | Deferred: the helper answers `deferred_android` (`author_observe_act.py:1959`) | Helpers, the UiAutomator2 driver, the gate's platform check |
| Real device | Not in the MVP | Driver capabilities and signing, in the helpers |
| Device-cloud hub | Named in ADR 0020 as the incumbent hub | A remote Appium address in the binding. ADR 0020 warns that behaviour and settings "are not guaranteed to match between laptop and hub" |

**Backend: what the device side means for the lean proposal.**

| Fact of this pipeline | What it means |
|---|---|
| The author's model reads text, not pictures: tool results carry no image, and the system prompt names no screenshot **[verified: `tools.ts`, `tools-sdk.ts`, `prompts/author-system.md`]**. Screens are saved for people. | The second adapter needs no vision model, so cheaper text models qualify. If the vision tiers of ADR 0019 ever send images to a model, providers differ on images in tool messages, and the profile gets a flag then. |
| The true state is on the phone. A pause closes the Appium session, and a resume checks the screen and rebuilds it when it moved (lifecycle rule 6; `runner.ts:825-831`). | No framework can checkpoint a device. Any resume has to re-verify the screen, so a saved message list plus that check is the whole pause. This is the strongest reason the graph checkpointer of S3 and S4 buys little here. |
| The device is slow, single and stateful. | One device permit (C8). The model's per-attempt timeout sits in the adapter and device time sits in the helper, both under one run deadline (C7). Deadlines come from the binding, because a hub is slower than a local simulator. |
| Replay is model-free, and it is where device breadth matters most: the rehearsal profile is 20 fresh installs. | The lean proposal doesn't touch replay. Emulators, real devices and a hub are a separate track in the helpers and ADR 0020. |
| Screens and UI text go to whichever provider the loop calls. | Each new provider is under the allowlist and the pre-gate-1 rule, as Claude is. |

**Frontend: what "best experience" means for mobile testing.** The person needs to see the phone. The parts exist: the resolve studio mirrors the live screen and takes taps, the ask forms draw the screen with numbered markers, and the viewer shows the screen behind each call. So the console is device-first:

- a device pane with the latest screen and the tapped element marked;
- the step timeline beside it;
- the ask panel when the run pauses;
- a target picker, which the intake form already fills from the list of simulators.

This is where LDATm differs from `agenticframework`, whose frontend is chat-first. Its ring carries over and its screens don't.

**What that adds to the picks:**

| Addition | What we get | What we pay |
|---|---|---|
| Device events in `wire/` from the start: target, session opened and closed, screen observed (a file reference and size), act performed (target, ladder rung, coordinates), settle | The viewer and a later UI are device-aware with no rework. AG-UI has no device vocabulary, so these are our own events, which is one more reason to keep our own schema | A few more event types in T1-a |
| Pictures travel by reference: the stream carries a path, and the loopback server serves the file | A small, fast stream; screens stay on this Mac | One more endpoint, with the same token and Host checks |
| Per-step screenshots, not live video | Lean: the helpers already save them | No motion between steps. Live video is driver-specific and would sit behind the device port later |
| A rule and a test: no adapter imports or names a device or platform | Android, real devices and a hub arrive without touching a loop | One more import rule |

**Fit, in one line.** S2 fits a mobile pipeline because it leaves the device side alone: the loop adapters change who decides, Appium and the helpers keep deciding how the device is driven, and the run folder stays the one record of both.

### 10.5 Tracing: the black box, the phase logger and the governance triangle

The owner, 2026-12-19: for tracing, does it make sense to use the phase logger, the black box and the rest of the governance triangle from `agenticframework`? The owner then added that the external trace platform is only where traces get posted, that LDATm already has a viewer for its traces and can use that, and that this is an exploration of how `agenticframework` does it.

**How `agenticframework` traces a run [verified there].**

1. **The local file is the record.** Graph nodes call `black_box.record(...)`, which appends to `cache/black_box_recordings/<workflow_id>/trace.jsonl` (`services/governance/black_box.py`; calls throughout `orchestration/react_loop.py`). Each row has an event type from a fixed list (task started, step planned, step executed, tool called, model selected, error occurred, guardrail checked, task completed) and a schema version.
2. **Reasons are a second log.** `phase_logger.phase(...)` wraps each phase and writes its start, end, outcome and duration to `phases.jsonl`. Routing decisions go to `decisions.jsonl` with their alternatives, rationale and confidence (`services/governance/phase_logger.py`).
3. **Rows are chained.** Each row's hash covers the row and the previous hash, so an edit or a reorder breaks the chain. The file's own header says what that is worth: it "detects accidental damage and naive edits, not an adversary" (`services/governance/hash_chain.py`).
4. **The platform is a sink, fed by a relay.** A sidecar tails the local files, remembers its byte offset for each run, and posts each event through a `TelemetryExporter` port. Poison events go to a dead-letter file, details are redacted before they leave, and the exporter must never raise, so telemetry can't stop a run (`middleware/sidecars/black_box_to_telemetry.py`; `middleware/ports/telemetry_exporter.py`). The adapter behind that port is Langfuse. LangSmith is named only in `pyproject.toml` and one test CLI.
5. **The triangle** is four pillars: governance and identity (a registry of signed agent facts), recording (the black box) and reasoning (the phase logger). A carrier gate checks that each phase left the records it owes, in a warn-only mode for now (`governanaceTriangle/05_black_box_explanation.md`; `services/governance/carrier_gate.py`).

**What LDATm already has.** The run folder is already a local-first record, and the viewer reads it:

- `author-steps.jsonl` holds one row for each observe, act, ask, answer, pause, resume and refusal. An act row already carries its `confidence`, `reason`, `expect` and `settle_outcome` **[probed 2026-12-19, the seventh AA61 run]**. That is a black box and a reasoning log for the device steps in one file.
- `helper-calls.jsonl` holds one row for each helper process, and `replay-log.jsonl` is the recorder of the replay stage.
- The gap is the model's turns. They exist only in the Claude SDK's transcript, whose line shapes the SDK doesn't document (`build_viewer.py:25`). The event stream of pick 1 closes that gap.

**What to take, and what each costs:**

| From the triangle | Take it? | What we get | What we pay |
|---|---|---|---|
| The black box's shape: one append-only event file per run, a fixed list of event types, a schema version on every row | **Yes, as the shape of pick 1's event file** | A vendor-neutral record of model turns that the existing viewer reads for every adapter | Nothing beyond pick 1: it is the same file. The viewer gains a second reader |
| The local file as the record, the platform as an optional sink behind a port | **Yes, as a rule now; no adapter is built** (the owner's decision below) | The viewer stays the main tool, and a platform can be added later as one adapter, without touching a loop | Two small rules now, listed below. No code |
| Phase boundaries with outcome and duration | **Yes, as stage events in the same file** | Stage times for the author's segments, pauses and resumes, which the report already wants (`report_build.py:447`) | A few event types |
| A separate decisions log with alternatives and rationale | **No** | Little that is new: the act row already records confidence and reason, and the observe row holds the candidates | A second file to keep in step with the first |
| The hash chain | **Not now** | Evidence that a trace wasn't damaged or naively edited | A single-writer rule across the TypeScript app and the Python helpers, or a lock. This is what ADR 0012 describes for production, and the owner deferred that hardening for the PoC |
| Signed agent identity and the facts registry | **No** | Proof of which agent acted | A registry and signing, for one local agent whose label and model are already written in `author-meta.json` |
| The carrier gate | **Later** | A check that every stage left the records it owes: "never a silent skip" | A spec of required records per stage. It fits beside lint and finalize once the event file is stable |
| The relay sidecar, redaction and the compliance bundle | **No** | Hosted dashboards and audit exports | A second process, a third-party data flow, and redaction rules. Only worth it once a platform is chosen |

**The owner's decisions, 2026-12-19.**

- LangSmith and Langfuse are not being considered for now. Traces stay on this Mac, in the run folder, and `/ldatm-view` is the tool for reading them.
- The design stays ports and adapters, so that posting to some other system later is easy to add.

**How the design keeps that door open, at no cost now.** A later platform is one **driven adapter** behind a small export port (call it `TraceExporter`), built the way `agenticframework` built its relay:

- It **reads the run's event file** and posts from there. It never sits inside a run, so a slow or failing platform can't slow or fail a run.
- It keeps its own cursor into the file, so it can stop and catch up.
- **Redaction lives in the adapter**, because what may leave this Mac depends on where it goes.
- Adding it touches the new adapter and the selector, nothing else: the same swap rule as the loop adapters (§4.4).

Two rules make this true from the start, and they are all that is paid now:

1. **Every event row stands alone.** It carries the run id, a schema version and a timestamp, so a reader needs nothing from the app's memory.
2. **Pictures travel by reference** (§10.4). Exporting events then doesn't export screens unless an adapter chooses to send them.

A neutral wire format for that adapter is its own choice when the time comes. The programme's characteristics worksheet already names OpenTelemetry for the production design (`characteristics-worksheet.md`, the Observability row). Mapping the event file onto it is **[needs-probe]**, and it isn't part of the current scope.

**Reuse level.** These modules don't drop in. `black_box.py` and `phase_logger.py` import pydantic, and LDATm's helpers use only the standard library **[verified: no helper imports pydantic]**. The event file's writer in the lean proposal is the TypeScript app. So this is the pattern, in about 50 lines of TypeScript **[estimate]**. `hash_chain.py` uses only the standard library and could be copied for the Python side on the day the chain is wanted.

A closer check of the mechanism, with what the evals and the failure list need from it, is in §10.17.

### 10.6 The stage runner: LangGraph or plain code

The owner, 2026-12-19: analyse LangGraph against plain code as the stage runner (D5-a against D5-b).

**What the runner has to do, from the lifecycle rules** (`ldatm-lifecycle/SKILL.md`, the stage table and rules 2 to 6):

| Need | How it is met today |
|---|---|
| Run five stages in a line, one of them optional, with three early exits (deferred platform, a paused run, a policy interrupt) | The stage table: each stage has an entry condition and an exit file |
| Wait for a person for minutes or days, across process exits: the intake approval, an ask, a review | `pause-state.json` and the form. The pause closes the Appium session |
| Come back after a crash without repeating a device run | The exit files: a stage whose file exists isn't run again |
| Resume a paused author | `resume` checks the screen and rebuilds it when it moved. The phone holds the true state |
| Keep one device busy with one run, and park a paused test in a batch | Rule 6 |
| Start stages that are separate programs: Python helpers and the TypeScript app | A child process for each |

**Side by side:**

| Question | LangGraph (TypeScript) | Plain TypeScript |
|---|---|---|
| Sequence and branches | A graph of nodes and edges | A function from the run folder's files to the next stage, about 150 to 250 lines **[estimate]** |
| A pause for a person | `interrupt()`, which needs a checkpointer. A SQLite one exists for TypeScript **[web: the package exists; its current version wasn't settled]** | Already there: `pause-state.json`, and the runner exits |
| Where a run's progress lives | In the checkpoint store **and** in the run folder. The two can disagree, and the viewer, replay, report and evals all read the run folder | In the run folder only |
| Resume | The node runs again from its first line **[docs]**. Any device work before the `interrupt()` would repeat, so each node needs the effect-after-interrupt shape of §4.4 | The stage's file exists or it doesn't. Nothing repeats |
| Retries and timeouts | Built in, per node | Written by hand, a few lines per stage (C2, C7) |
| Many devices at once, later | Built-in fan-out | A queue and one permit per device, written by hand (C8) |
| A picture of the flow | Built in | The stage strip in the viewer |
| Dependencies | The LangGraph packages and the checkpoint package. ADR 0021 says the app has "No other runtime dependency" | None |
| The skill path (Cursor or Claude running `ldatm-lifecycle`) | Still routes by files, so there are two routers to keep in step | One rule, used by both |
| Testing | Graph tests with a scripted resume | The next-stage function is pure, so every combination of files can be checked exhaustively |

**Reading.** LangGraph's main gifts are a durable checkpoint, a pause, and a way back in. The pipeline already has all three, in the run folder, and they are tied to the one thing a framework can't checkpoint: the phone. So LangGraph would mostly add a second copy of the state and a re-run rule to design around. What it would add that is new (retries, fan-out, a picture) is small for five stages in a line on one device.

**Where LangGraph would start to win:**

- many devices in parallel, with batches that fan out and join;
- stage flows that loop, such as author, replay, repair and replay again;
- several agent stages that pass working state between them in memory;
- the owner wanting LangGraph's own studio and time-travel tools for this pipeline.

**The owner's decision, 2026-12-19: LangGraph is the stage runner** (see §10.8). The proposal below was plain code now; it is kept for the record. Its two rules still apply, because they are what makes each stage a thin graph node:

1. Each stage is one function, from a run folder to an outcome. A LangGraph node would call the same function.
2. The next-stage rule is one pure function over the run folder's files. A graph's conditional edge would call it too.

With those, a move to LangGraph later is a new file that wires existing functions, and nothing in a stage changes. Either choice is "batch runner" work, which ADR 0021 holds until the owner reviews the arm-C pilot, so T3-c still stands unless the owner lifts that gate. H8 stays **needs-probe**: nobody has run the ask and read flow under `interrupt()`.

### 10.7 If the runner is LangGraph: one pause for every human step

The owner, 2026-12-19, leans to LangGraph for the stage runner, for the long run and for scale, and reads it as a light refactor that wraps the stages. Later the same day the owner settled it: "we are going with LangGraph" (§10.8). The owner also asked how checkpointers and interrupts would streamline the ask form and the other steps where a person and the model meet.

**How an ask works today, in the Claude SDK path** (`runner.ts:363-364`, `:396-404`, `:502-524`; `options.ts:75-79`, `:245-246`):

1. The model calls the `ask` tool. A permission hook defers the call, and the SDK ends the run with `tool_deferred`.
2. The app writes the call's input to a file, and the helper `ask-open` serves the form and writes `pause-state.json` with the SDK's session id.
3. The process exits with the paused exit code. The Appium session is closed.
4. After the person answers, `--resume` reopens the SDK session, tells it to skip the deferred call, and asks the model to make the call again. The gate allows it only when the input matches the answer bound to it.

Each of those steps leans on something only the Claude SDK has: the defer decision, the session id, the skip setting. The intake approval, the review form and the resolve studio each pause in a way of their own.

**What an interrupt and a checkpointer would make uniform:**

| Human step | Today | With `interrupt()` in the runner |
|---|---|---|
| Intake approval | A form server blocks until the click | The intake node interrupts with the form's address; the click resumes the run |
| An ask from the author | The four steps above, Claude SDK only | The author node gets `paused` from `AuthorLoop` and interrupts with the ask's id and address. Every loop adapter pauses the same way |
| The end review | `author-meta.json` says `awaiting_review` | The same interrupt, with a different kind |
| A policy interrupt (subject unreachable, an unlocated step) | Lifecycle rules | The same interrupt |
| A new human step later | New pause code each time | One `interrupt()` call |

**What that buys in the long run:**

- **One list of what is waiting on a person**, across every run and device, because every pause has the same shape. The console shows it as an inbox, and AG-UI already has an outcome for an interrupted run.
- **Parked runs don't hold a device.** A paused run is a saved thread; the runner moves on to the next test (lifecycle rule 6, without writing a queue by hand).
- **Rules about waiting live in one place**: a reminder, an expiry, who may answer.
- **A non-Claude loop gets a simple ask.** The loop saves its messages and returns `paused`. It needs no defer, no session id and no skip setting.

**What it does not change:**

- Inside the Claude SDK adapter, the defer and resume steps stay, because the SDK owns that loop. They sit behind `ResumeToken`, where the runner doesn't see them.
- The helper still owns the form and checks the answer against the exact input, and only a person may submit it.
- The phone's state isn't in any checkpoint. Every resume still checks the screen.

**Three rules that keep this safe:**

1. **The checkpoint holds pointers, never content**: the run folder's path, the stage, the ask's id. The run folder stays the one record.
2. **A node does nothing to the device before its `interrupt()`**, because a resumed node starts again at its first line. The author node's first act on resume is to read the run folder and continue the paused loop.
3. **Resume is keyed by the run id as the thread id**, so an answer can't land on another run.

H8 is still **needs-probe** and is now the first thing to test if the owner picks T3-b: one fixture run that pauses on an ask and resumes under `interrupt()`.

### 10.8 Capturing a run end to end: stage boundaries outside, model turns inside

The owner, 2026-12-19: "we are going with LangGraph" for the stage runner, and the capture has to be end to end, covering the outside of the pipeline (the stages) and the inside (the model's turns).

**The owner's list of what LangGraph gives, checked:**

| Benefit as the owner put it | Holds? | What to add |
|---|---|---|
| The pipeline is organised as a graph a developer can run and see in Studio | Yes **[not checked this session: Studio]** | It shows stages and the state between them. It doesn't show the phone |
| Checkpointers and state management, which can sit in Postgres or another store | Yes **[web: a Postgres checkpointer package exists for JavaScript, and so does a SQLite one]** | A checkpointer saves one run's graph state, per thread. Memory across runs is a different part, the Store **[web]**. LDATm's memory across runs is the intake agent's list of earlier runs, read from run folders (ADR 0026) |
| Replay from a checkpoint: go back to an earlier stage and resume from there | Yes, for the graph's state **[web: the persistence page lists time travel; its details weren't read]** | It can't rewind the phone. Going back to a device stage needs the app reset first. It is cheapest for the stages with no device |
| Control over each stage's input and output, which helps the failure list and evals | Yes | Plain functions give the same boundaries. LangGraph makes them uniform and saved |
| A failed run can restart from the stage that failed | Yes | The exit files already allow this. The checkpoint makes it one call |

**The gap this leaves.** A checkpoint is taken between nodes. It says nothing about what happened inside one, and the author stage is where most of a run's time, spend and failures are. Three files cover the inside today **[verified 2026-12-19]**:

| Inside the author stage | Recorded by | Limit |
|---|---|---|
| Model turns, thinking, tool calls | The Claude SDK's own transcript | The SDK's undocumented format, outside the run folder, and only for the Claude loop (`build_viewer.py:10`, `:25`) |
| Each helper process | `helper-calls.jsonl`, from a wrapper in the app (`helper-trace.ts`) | None |
| Each observe, act, ask, pause, resume | `author-steps.jsonl`, from the helpers | None |

LDATm has no sidecar. The sidecar is `agenticframework`'s relay to a hosted platform (§10.5).

**The end-to-end design: one event file per run, written at two levels.**

| Level | Who writes | Events |
|---|---|---|
| Outside: the stages | The stage runner, around every node | stage started, stage ended (outcome, reason, duration), paused for a person (kind, id), resumed, run ended |
| Inside: the model | The loop adapter. The Claude adapter translates SDK messages as they arrive; other loops write the format directly | model turn (tokens, spend), thinking, tool call, tool result or refusal |
| Inside: the device | The helpers, as today | Unchanged: `author-steps.jsonl`, `helper-calls.jsonl`, `replay-log.jsonl`. The event file points to them and doesn't copy them |

Every row carries the same keys, which is what joins the two levels:

| Key | What it is | LangGraph's name for it |
|---|---|---|
| `run_id` | The run folder's name | The thread id |
| `stage` | intake, resolve, author, replay or report | The node |
| `segment` | Which stretch of a stage, counting pauses | A resume of the node |
| `step_index` | The device step, where there is one | None: this is ours |
| `seq`, `at`, `schema` | Order, time, schema version | None |

**Who is the record.** The run folder is. The LangGraph checkpoint holds pointers only (§10.7, rule 1), so it is the runner's bookmark, not a second trace. A reader that wants a run end to end reads the run folder and never the checkpoint store.

**What each reader gets from it:**

- **The viewer:** a stage strip from the outside events, and the timeline it has today from the inside events, for any loop.
- **Evals:** each failure can be placed at a stage first, then at a turn or step inside it. The eval binding already names the five stages and each one's output files.
- **A rerun:** the runner restarts at the failed stage from its checkpoint, and the stage's own files say what was done inside it.

**Rules:**

1. One writer per file. The runner and the loop adapter both append to the event file from the app's process; the helpers keep their own files.
2. A row that can't be written is dropped and counted. Tracing never stops or changes a run (`helper-trace.ts` works this way now).
3. No content that the run folder doesn't already hold, and pictures by reference (§10.5).
4. The Claude SDK's transcript stays where it is as a fallback for old runs. New runs don't depend on it.

**What is still open:**

- H8: the ask flow under `interrupt()` hasn't been run.
- LangGraph adds packages to the app, and ADR 0021 says "No other runtime dependency". That needs an ADR at spec time.
- ~~Whether the checkpointer is SQLite or Postgres.~~ **Decided by the owner, 2026-12-19: files in the run folder for now, behind a port** (§10.10).
- ~~Whether the runner is TypeScript or Python.~~ **Decided by the owner, 2026-12-19: TypeScript** (§10.9), after first parking it.

### 10.9 The runner's language: TypeScript, with Python compared

The owner, 2026-12-19: "let's finalize the TypeScript option for the runner", and then asked for a quick comparison with Python.

**What was checked [npm registry, 2026-12-19]:**

| Package | Version | Needs | Note |
|---|---|---|---|
| `@langchain/langgraph` | 1.8.1, MIT | Node 18 or later; `zod` 3.25 or 4.2 and later | The app has Node 22.14 and `zod` 4.6.7, so both fit |
| `@langchain/core` | 1.5.6 | Node 20 or later | It pulls in the `langsmith` client, `js-tiktoken` and three small packages |
| `@langchain/langgraph-checkpoint-sqlite` | 1.1.1 | `better-sqlite3` 12.10 or later | `better-sqlite3` is a native module. Its 12.x line lists Node 22 as supported |

Nothing was installed. Whether the native module loads on this Mac, and whether a pause and a resume work end to end, are **[needs-probe]**.

**The two options, for this pipeline:**

| Question | TypeScript runner, inside the author app | Python runner, beside the helpers |
|---|---|---|
| The author stage, the only stage that pauses mid-way, streams and has adapters | In the same process as `AuthorLoop`. The typed outcome and the resume token pass straight to `interrupt()`, and a stop command is a function call | Across a process boundary: the runner starts the app's CLI and reads its exit code (5 means paused, `runner.ts:36`) and files. This is how arm C is launched today |
| The other stages (intake form, resolve, replay, report) | Child processes, through the app's traced `execFile` (`helper-trace.ts`), as it calls helpers now | Still child processes, or imports. The 15 helpers are command-line programs |
| Who writes the run's event file | One process: the runner and the loop adapter | Two processes, so two files or a lock |
| The SQLite checkpoint | A native module to install and keep building | In Python's standard library. Nothing native |
| The app's rule of "No other runtime dependency" (ADR 0021) | Broken. It needs an ADR | Kept for the app. But the helpers use only the standard library and the Appium client **[verified]**, so the packages would go into a new environment of their own, as Appium's and the vision tools' already do (`.ldatm/binding.toml:9-10`) |
| LangGraph itself | A port of the Python original. The parts needed here (graph, interrupt, checkpointer) exist **[docs]** | The original, where new parts land first **[my understanding, not checked this session]** |
| Reuse from `agenticframework` | As patterns: it is Python (§4.5) | As code: its checkpointer wrapper and approval gate could be copied |
| Tests and checks | One stack: `tsc` and `node --test`, the import rule F1, the `cas-*` skills | A second stack for orchestration, beside the app's |
| The local server for the console | A second language beside the Python viewer, or the viewer's server moves | The runner and the viewer's server could be one Python process |

**Reading.** The four one-shot stages are easy to wrap from either language: each is a command that leaves a file. The author stage is the hard one, and it is TypeScript. Putting the runner in the same process gives it a typed pause, one event writer and a direct stop, where Python would get an exit code and a file. That is the case for TypeScript, and it holds.

**What TypeScript costs, to carry into the spec:**

1. **A native module** for the SQLite checkpoint. *Not needed for now: the owner chose a file-based checkpointer (§10.10). It comes back on the day the SQLite adapter is plugged in.*
2. **Less reuse as code** from `agenticframework`.
3. **An ADR** for the app's new packages.
4. **Tracing must stay off.** LangGraph's core package includes the LangSmith client. It sends traces when `LANGSMITH_TRACING` is set to true **[docs]**. The owner has said no hosted trace platform for now (§10.5), and traces hold screens and UI text. So the runner sets it to false itself and a test checks that, whatever the shell has set.
5. **One import rule:** only the runner's own module imports LangGraph, as F1 does for the model SDKs.

**When Python would be the better answer:** if the runner grew into the product's main service, with the console's server and several agent stages in Python, or if the native module proves hard to keep building. The two rules of §10.6 keep that move cheap: the stages are functions and the next-stage rule is one function, so a Python graph would wire the same commands.

**What the wider field shows [web, 2026-12-19; mostly vendor blogs and one platform report, so treat it as views, not measurement].** The owner asked why people are moving to TypeScript for agent pipelines.

- **The platform numbers.** GitHub's Octoverse report put TypeScript first by use in August 2025, ahead of Python, and it stayed first in the 2026 report. GitHub also says Python still leads AI and data-science work, and that one contributor can be counted under several languages, so this is growth, not proof of a switch.
- **The reasons people give:** one language for the agent loop, its tools, the server and the UI; agents being added to products that are already TypeScript; typed schemas at the model's boundary; and the skills web teams already have.
- **What argues the other way:** the machine-learning, retrieval and evaluation libraries are in Python, and the same sources often recommend a mix, with TypeScript for the product and orchestration and Python for the model-side work.
- **No independent survey** of language choice for agent orchestration turned up. One widely repeated figure, that most of one startup batch's agent companies use TypeScript, is second-hand.

For LDATm the reasons that carry over are the typed boundary (the app already checks every tool input with `zod`) and the vendor SDK the author already uses, which is TypeScript. LDATm is already the mix those sources recommend: TypeScript for the loop and now the runner, Python for the device work, replay and the report.

**Rust, for the record [web, 2026-12-19; the same caution about sources applies].** The owner asked why people use Rust for agent pipelines and whether that is a real trend.

- **Where it is real:** the layer under an agent. One vendor rewrote its coding-agent CLI from TypeScript to Rust in 2025 and gave its reasons: an install that needs no Node, lower memory use, and a tighter sandbox. GitHub's 2026 report has Rust's contributors growing fastest of the three languages, and says its figures don't show why.
- **Where it isn't:** the orchestration logic of a pipeline. Rust agent frameworks exist, and the sources that survey them call that ecosystem small and say that putting a whole agent stack into Rust is usually the worse choice. They recommend Rust for a long-lived runtime, a gateway or a control plane.
- **For LDATm: not a fit now.** A run's time goes to the phone and the model, seconds a step, so a faster runtime buys nothing. LangGraph comes in Python and TypeScript, so Rust would undo the runner decision. And it would be a third language beside the two the pipeline has. It would come back if the pipeline were ever shipped as one program to people without Node or Python, or grew into a service driving many devices for many teams.

### 10.10 The checkpointer: files in the run folder, behind a port

The owner, 2026-12-19: "for now, let's keep the file system" for the checkpointer's state, and "we'll go back to our port and adapter", so that another store can be plugged in later.

**The port already exists, and it is LangGraph's.** A graph is compiled with a checkpoint saver, and every saver extends one base class, `BaseCheckpointSaver`, from the small package `@langchain/langgraph-checkpoint` **[web: the reference and the package's type file]**. The SQLite and Postgres savers are adapters of that class. So LDATm doesn't write a port of its own over it: that would be a wrapper around a wrapper. It writes one adapter, and one place chooses the adapter.

| Part | What it is |
|---|---|
| The port | LangGraph's `BaseCheckpointSaver` |
| The adapter now | A file saver of our own, which writes into the run folder |
| Adapters later | LangGraph's SQLite or Postgres saver, with no change to the graph or the stages |
| Where one is chosen | The composition root that builds the graph, and nowhere else |
| The swap test | LangGraph publishes a package that validates any saver (`@langchain/langgraph-checkpoint-validation`, 1.2.1 **[npm]**). It runs against whichever adapter is plugged in, as a development dependency |

**What the file saver has to do [web: the base class's type file, version 1.0.2; check it against the version installed]:**

- Five methods: `getTuple`, `list`, `put`, `putWrites`, `deleteThread`.
- **Pending writes matter.** A pause is stored as a write, so `putWrites` and the order writes come back in are what make `interrupt()` and a resume work. This is the part to test hardest.
- About 150 to 250 lines **[estimate]**.

**What we get and what we pay:**

| | File saver in the run folder | LangGraph's SQLite saver |
|---|---|---|
| We get | One record: the checkpoint travels with the run folder. No native module, no database file | Code that LangGraph maintains, queries over many runs |
| We pay | The saver is our code. It has to follow LangGraph's checkpoint format when LangGraph changes | A native module to build, and a second store beside the run folder |

**Rules for the file saver:**

1. **It maps a thread to a run folder.** The thread id is the run id (§10.7, rule 3), and the composition root gives the saver the runs root.
2. **Pointers only** (§10.7, rule 1). The graph's state is small, so each checkpoint is a small JSON file.
3. **Each write is whole or absent**: written to a temporary file and renamed.
4. **`deleteThread` removes the saver's own files and nothing else.** It never touches a stage's files.
5. **When a checkpoint and the stage files disagree, the stage files win.** Each node asks the next-stage rule on entry (§10.6), so a stale checkpoint can't repeat a device run.

**What a swap takes, so it stays plug and play** (the owner, 2026-12-19: moving to SQLite or another database later should be minimal work):

1. Install the other saver's package.
2. Change the one line in the composition root that builds the saver.
3. Run the validation package and the pause-and-resume fixture against it.

Nothing in the graph, a stage, the event file or the viewer changes. Runs that are paused at the moment of a swap aren't lost: their stage files are still in their run folders, and rule 5 lets the runner pick each one up from those files with an empty checkpoint. Moving old checkpoints across is **[needs-probe]** and probably not needed.

Two habits keep it this cheap: no code outside the composition root names a saver, and nothing reads the checkpoint files directly except the saver. The viewer reads the event file for a run's progress, never the checkpoint.

**When to swap.** Many runs at once on several machines, or a need to query runs across folders, are reasons to plug in SQLite or Postgres. The validation package is what says the swap is safe.

**Still to probe:** the file saver passing the validation package, and one fixture run that pauses on an ask and resumes through it (H8).

### 10.11 The frontend: CopilotKit, as `agenticframework` has it

Moved to the [console frontend brainstorm](mobile-test-automation-ldatm-console-frontend-brainstorm.md), §11.10. In short: CopilotKit is listed in `agenticframework` but not used there. Only its headless mode would fit LDATm, so the console's UI kit sits behind a port.

### 10.12 Libraries comparable to CopilotKit, judged for this console

Moved to the [console frontend brainstorm](mobile-test-automation-ldatm-console-frontend-brainstorm.md), §11.11. In short: No surveyed library beats a small client of our own over the event stream. Deep Chat is the lean pick if a chat panel is wanted later.

### 10.13 Build the console ourselves, or lean on a library: the trade-off

Moved to the [console frontend brainstorm](mobile-test-automation-ldatm-console-frontend-brainstorm.md), §11.12. In short: Build the console ourselves, and bring in one small drawing library when the forms move in.

### 10.14 Showing the live simulator in the console

Moved to the [console frontend brainstorm](mobile-test-automation-ldatm-console-frontend-brainstorm.md), §11.13. In short: Appium's own stream shows the live simulator, view only. The device's ports answer on the network, which is a finding to close.

### 10.15 Both platforms: iOS simulators and Android emulators

Moved to the [console frontend brainstorm](mobile-test-automation-ldatm-console-frontend-brainstorm.md), §11.14. In short: The owner's rule: both iOS simulators and Android emulators. Platform stays behind the device ports.

### 10.16 A throwaway prototype of the console

Moved to the [console frontend brainstorm](mobile-test-automation-ldatm-console-frontend-brainstorm.md), §11.15. In short: A throwaway prototype of the console. The owner approved its layout.

**The owner approved this layout on 2026-12-19 and asked for a separate brainstorm for the frontend design.** It is the [console frontend brainstorm](mobile-test-automation-ldatm-console-frontend-brainstorm.md), which takes over track T6 and direction D7 from here. It holds the pages that exist today, the approved layout, the frontend directions and their gate, and the whole of this session's frontend research and discussion, including §10.11 to §10.16 above.

### 10.17 Tracing for evals and the failure list: `agenticframework`'s mechanism, checked in detail

The owner, 2026-12-19: the tracing was discussed only briefly, and it has to serve the evals and the failure list. `agenticframework` has a phase logger, agent facts with their policy, and a black box that captures a run end to end. Research how that works there, and check whether it makes sense to follow the same mechanism here "without adding too much of extra overhead".

**Short answer.** Follow its ideas, not its machinery. Three of its ideas close gaps that the evals have today, and they fit in one file:

1. **The black box** becomes the run events file of §10.8.
2. **The phase logger** becomes a start row and an end row for each stage in that same file, with a coded outcome.
3. **Agent facts and policy** become a run card: the first row of a run, saying who ran it and under what settings.

The rest is where the overhead is: three files in place of one, a hash chain, a signed registry, a relay. `agenticframework`'s own eval code doesn't read any of it. At run time a trace row costs about a tenth of a millisecond, so the cost that matters is code and rules to keep, not speed.

**The owner's decision, 2026-12-19.** "Let's go with that. Lightweight approach." And: take what fits this pipeline, use the best practices from `agenticframework`, and account for them here. So the lean version below is the direction, and the list of practices taken is in this section. It rules out copying the three files as they are (T7-e) and the hash chain and signed card for now (T7-d).

**What evals and the failure list need from a trace [verified: the eval binding in the subjects workspace; counts probed 2026-12-19].**

| The eval loop needs | Where it reads it today | Gap |
|---|---|---|
| One folder per trace, and a sign that it finished | The run folder; `finished_when = "verdict.json"` | A run that stopped before the report stage has no verdict. 70 of 336 run folders have none: 42 stopped after intake, 26 in the author stage, 2 in replay |
| Who ran it: the agent, the model, and the version of the prompts and tools | `verdict.json:provenance.agent` and `.model`; `intake.json:provision.skill_tree` | The same 70 runs. Four of them name an agent or model in `author-meta.json`, and 25 carry a model id in `agent-session.json` |
| The stage a failure belongs to: the first bad stage and the last good one | `[chain]`: five stages, and the files each one leaves | Worked out from which files exist. No row says "this stage ended, and this is how" |
| Tags to slice by | `verdict.json:verdict`, `verdict.json:cause_breakdown`, `author-meta.json:status` | Replay has seven coded causes. The author stage's `failure_reason` is a sentence in 247 of 247 cases |
| The inside of the author stage, to read | `author-steps.jsonl`, for the device steps | The model's turns are only in the Claude SDK's transcript (§10.8) |

All 25 runs of the app path are among the 70. The app runs the author stage only, so none of its runs has a verdict yet, and the eval binding can't group them by agent and model.

**What the pipeline records today [probed 2026-12-19: field names and counts only, no values].**

| File | Writer | How much | On every row |
|---|---|---|---|
| `author-steps.jsonl` | The Python helpers (`author_observe_act.py:900`, `:1125`) | 1,111 rows in 262 runs; 63 at most in one run | Only `phase`. No schema version, no order number, no run id. 943 rows have a start time |
| `helper-calls.jsonl` | The app's wrapper (`helper-trace.ts:8`) | 5 runs; a median of 55 rows | Start time, duration, script, command, exit code. No schema version |
| `replay-log.jsonl` | The replay runtime | 40 runs; a median of 1 row | One row per replay run, with `result` and `cause` |
| `agent-session.json` | The app | 25 runs | One summary per run: model id, turns, spend, `ended_by` |
| `verdict.json` | The report stage | 266 runs | A schema version, the run id, the verdict, the cause breakdown, stage durations, provenance |

Four things follow:

1. **The device side is already a good record.** An act row carries its confidence, reason, expectation and settle outcome. A refusal row carries a coded cause.
2. **The step file is working state as well as a trace.** The helpers and the app read it back (`author_stamp.py`, `author_views.py`, `author_walk.py`, `gate.ts`, `plan-schema.ts`, `tools.ts`). So fields can be added to its rows, but its shape can't be changed freely.
3. **The codes come in three vocabularies.** Replay has seven cause classes (`replay_runtime.py:66`). The author helpers have refusal causes, five seen. The app has `ended_by`, five values seen, and 15 of 25 runs say `ended_without_finalize`.
4. **Stage times exist only after the fact**, in `verdict.json:stage_durations_s`, and only for a run that reached the report stage.

**What a trace row costs at run time [measured 2026-12-19, on this Mac].**

| | Time |
|---|---|
| Append one 350-byte row, Python | 60 microseconds |
| Append one row, Node | 111 microseconds |
| Append one row with a hash chain, Python | 119 microseconds |
| One observe on the device, median of 489 | 5.2 seconds |
| One helper process, median of 266 | 1.0 second |

A row costs about one ten-thousandth of a helper call. Run time is not where the overhead is. The overhead is in code to keep, files to keep in step, and rules that two languages must both follow.

**How `agenticframework` records a run [verified there, 2026-12-19: read by a research agent; each line cited here was then opened and checked, and findings not checked are marked as the agent's].**

| Part | What it writes | The row | How it is called |
|---|---|---|---|
| Black box | `trace.jsonl`, one per run | An event id, the run's id, an event type from a closed list of 14, a time, a step number, and free-form `details`. Rows are hash-chained. A row has no schema version and no order number (`black_box.py:95-102`) | 37 explicit calls in the agent loop (`react_loop.py`) |
| Phase logger | `phases.jsonl`: a start row and an end row per phase. `decisions.jsonl`: one row per routing decision | Nine phases (`phase_logger.py:41-50`). The end row has an outcome and a duration (`:189-200`). The outcome is a free string | 10 `with phase(...)` blocks in the loop |
| Agent facts and policy | One signed card per agent | Id, name, owner, version, capabilities, policies, status, a valid-until date (`trust/models.py:37-56`). A policy is a name and free-form rules (`:27-34`). Signed with HMAC-SHA256 under a secret (`trust/signature.py:15-28`) | Checked once when a run starts. A failed check rejects the run |
| Carrier gate | A check that each phase left the records it owes | | "Warns only — never blocks" for now (`carrier_gate.py:18`) |
| Relay | Posts the rows to Langfuse, reading them from the files | | A poll of the files (the agent's finding) |
| Eval capture | One row per model call, in a log of its own | A schema version, a time, a task id, the model, the input, the response, tokens, cost, latency (`eval_capture.py:35-50`) | One call at each model call |

**What it costs there.**

- **Code:** 2,675 lines in the twelve files checked: the recorder, the phase logger, the hash chain, the carrier gate, two registries, the publisher, the relay, the trust models, the signing, the exporter port and the eval capture. Its test folder for this area holds 5,258 lines, which also covers its eval modules.
- **Each record:** lock the file, read the row count, read the last row's hash, hash the new row, write, flush, rewrite the row count (`hash_chain.py:136-162`). All of it happens in the calling thread.
- **Keys:** a secret for signing the cards.

**What its own code says about the limits.**

1. **Its evals don't read these records.** The eval pipeline (`meta/analysis.py`, `meta/run_eval.py`, `meta/judge.py`) reads the eval-capture log, and the judge scores against a failure taxonomy file with seven categories (`meta/judge.py:23`). None of the three files names the recordings. The eval rows carry a task id, which is not the trace's id, so joining the two takes a mapping (the agent's finding).
2. **The black box feeds failure analysis through scripts.** `scripts/harvest_tool_failures.py` walks the recordings and writes out cases for open coding. Its header says it "assigns NO codes — the human coder does that".
3. **A coded error class was added late.** The same header says "almost all on-disk recordings predate" it, so the category is recovered from the error text by pattern.
4. **Free-form fields drifted.** A comment in the recorder says three shapes of the final event coexist (`black_box.py:24-27`). The repository keeps a drift report on the event list, because its guide describes events the code doesn't write.
5. **Most policies are descriptions.** What is enforced is the signature check at the start of a run. The check before each tool call exists but isn't switched on in production (the agent's finding).
6. **The chain has no key.** Its file says it "detects accidental damage and naive edits, not an adversary" (`hash_chain.py:17-18`).
7. **The local file has no rotation, size limit or redaction** (the agent's finding). Redaction happens when rows are exported.

**Follow it or not, part by part.**

| Idea | In `agenticframework` | Here today | Follow? | What it costs here |
|---|---|---|---|---|
| One append-only event file per run, with a closed list of event types | `trace.jsonl`, 14 types, free-form details | No such file. Device steps are in the helpers' file, model turns in the SDK's transcript | **Yes:** the run events file of §10.8, with two changes. Every row carries a schema version, the run id and an order number. Every event type has fixed fields | The writer already in T1-a |
| Phase start and end, with outcome and duration | A second file. The outcome is a free string | Stage times only in the verdict, after the fact | **Yes, in the same file.** Five stages against nine phases. The outcome and the reason come from closed lists | A few event types, written in one place once the runner exists |
| A decisions log | A third file | An act row already carries its confidence, reason and expectation | **No** | Nothing |
| Agent facts and policy | A signed card, a registry, a secret | In pieces. The person's policies and approval are in `intake.json`, sealed by a hash when the author starts. The agent and model reach `author-meta.json` at the end (`report_build.py:88-89`). The app's own settings, such as the allowed tools and the turn and spend caps, are recorded nowhere | **The card, yes. The registry and the signature, no** | One function |
| One row per model call, for evals | A log of its own | The SDK's transcript | **Yes, as the model rows of the same file** | In T1-a's `TraceSink` |
| The hash chain | Without a key | None | **Not now.** [ADR 0012](../architecture/adrs/application/mobile-test-automation/0012-tamper-evident-lineage-hash-chain-anchored-in-immutable-storage.md) is the production answer, and it says anchoring is the half that carries the weight | Nothing now |
| The carrier gate | Warns only | Each stage's exit file, lint and finalize | **Later, as one test:** every stage that started has an end row | One test |
| The relay and the exporter | Langfuse | None | **No** (the owner's decision, §10.5) | Nothing |

**Best practices taken from `agenticframework`, and where each is accounted for.**

| Practice | In `agenticframework` | Here |
|---|---|---|
| The local file is the record. An export may leave rows out; the record never does | Its audit skill: "Curate volume, never truth" | Already the rule: the run folder is the record (§10.5, §10.8) |
| Tracing never stops or changes a run | The exporter port: an implementation "MUST swallow failures silently" (`telemetry_exporter.py:7-10`) | Already done in `helper-trace.ts`, and rule 2 of §10.8. Here a dropped row is also counted |
| A closed list of event types | One list of 14 (`black_box.py:44-92`) | The event file's types are closed, and each type has fixed fields |
| Closed lists for outcomes and reasons from the first day | Learned late: outcome strings drifted, and the error class had to be recovered from text | The reason field, with a closed list per stage (T7-b) |
| A schema version on every row | Only on its eval rows and its final event, added so that coexisting shapes "are no longer ambiguous" (`black_box.py:24-27`) | On every row of the event file from the start. On the helpers' rows with T7-c |
| Who ran is recorded when the run starts | The first event names the agent, its version and its facts id (`react_loop.py:1336-1347`) | The run card |
| Each phase has a start, an end, an outcome and a duration | The phase logger's end row (`phase_logger.py:189-200`) | Stage rows |
| One row per model call for evals, with tokens, cost and time | Eval capture (`eval_capture.py:35-50`) | Model rows |
| Sensitive content stays out of the record: counts and keys, not content | Its memory events carry "never content" (`black_box.py:64`) | Already done: `helper-trace.ts` leaves out typed text and the process streams, and pictures travel by reference |
| An export reads the file with its own cursor, behind a port, and names no vendor SDK | The relay's header, which a test enforces (`black_box_to_telemetry.py:1-19`) | §10.5: the export adapter, built only when a platform is named |
| A new check starts by warning, and blocks only once it is trusted | The carrier gate "warns only — never blocks" (`carrier_gate.py:18`) | The completeness test starts as a report |
| Tools hand a person the data, never the codes | `harvest_tool_failures.py` "assigns NO codes" | The eval skills' own rule. Reason codes are tags, never labels |
| An unknown value is recorded as unknown, never made up | Its rule AP-6 (`AGENTS.md:113`) | Already done: the report writes "unknown" for a missing agent or model (`report_build.py:88-89`) |
| The guide stays in step with the event list | A drift report exists because its guide fell behind the code | One list of event types in code, which the docs and the tests both read |

**Questions the owner asked about the approach [on the call, 2026-12-19].**

- **Can the rows be written from a parallel thread, or by a sidecar?** They can, but it buys nothing here and it costs safety.
  - A row takes about 0.1 milliseconds to write in line, against seconds for a device step.
  - A background writer can lose rows when the process ends before its queue is empty. The app's process ends at every pause (`runner.ts:36`) and at every crash, and a crash is when the trace matters most.
  - `agenticframework` itself records in line, in the calling thread. Its sidecar doesn't record anything: it reads the files and posts them to a platform.
  - A separate writer process would earn its place only if two processes had to append to one file. The one-writer-per-file rule of §10.8 avoids that: the app writes the event file, and the helpers keep their own.
  - So rows are written in line, and the only sidecars are readers: the console's local server now, and an export adapter if a platform is ever named.
- **Can it be used out of the box from `agenticframework`?** No. It is Python with pydantic models, and the helpers here use only the standard library. Its recorder and phase logger are created inside its own graph builder (`react_loop.py:1126-1127`), not passed in, so they don't lift out cleanly. And the writer here is the TypeScript app. What carries over is the row shapes and the practices above (§10.5, Reuse level).

**What "policy" means here.** In this pipeline the rules are enforced in code: the gate, the closed set of tools, the helpers' checks, and the person's approval at intake. So nothing has to be enforced through a card. The card only records what was in force, so that a reader of the trace doesn't have to work it out.

**The lean version: one file, and a card as its first row.**

| Row | What it says | Who writes it |
|---|---|---|
| The run card | Who ran: the agent's label, the loop, the model id, the platform. With what: the commit and dirty flag of the prompts and tools, the allowed tools, the turn and spend caps, the stop-loss, the intake's policies and its seal. Not signed | The app, as a run's first row |
| Stage rows | A start row and an end row for each stage and each segment. The end row has an outcome from a closed list, a reason code, and a duration | The stage runner. Before the runner exists, the app writes them for the author stage |
| Model rows | Turn, thinking, tool call, tool result or refusal, with tokens, spend and time | The loop adapter (§10.8) |
| The helpers' rows | Unchanged files. Each row gains a schema version and an order number, as added fields | The helpers |

**One field for the reason, with a closed list per stage.** The three vocabularies stay. Replay keeps its seven cause classes. The author stage's list is the app's endings plus D0's fault classes. A sentence can sit beside the code, never in place of it. `agenticframework` shows what waiting costs: its old recordings had no code, and the category had to be guessed from text.

**What the evals get.**

| Today | With the lean version |
|---|---|
| 70 of 336 runs have no verdict, so they aren't finished traces | Every run has a card and a last stage row: where it stopped and why |
| The app's runs can't be grouped by agent and model | The card names both from a run's first second |
| The author stage's failure reason is a sentence in 247 of 247 cases | A code beside the sentence |
| The first bad stage is worked out from which files exist | The stage rows say where the run stopped. The reader still decides: the code is a tag, never a label |
| Model turns can be read only for the Claude loop | For every loop |

The eval binding would then name the card and the stage rows for its pin and its tags. That is a change to the binding, and the owner confirms each of its keys.

**A step that changes nothing in the pipeline.** The files already say which stage each old run reached. A small read-only script can give every existing run a derived stage row, so the eval reading gets the stage tally for old runs too. `gated-on-data: 336 runs`.

**Order, and what each step needs.**

| Step | What | Needs |
|---|---|---|
| 0 | The derived stage tally over the existing runs | Nothing |
| 1 | The run card, and the author stage's end row with a reason code, written by the app | Nothing new. It extends D0's named stop reason |
| 2 | Model rows | T1-a's `TraceSink` |
| 3 | Stage rows for all five stages | The stage runner (T3) |
| 4 | The completeness test | Step 3 |
| 5 | The hash chain and a signed card | Production hardening, under ADR 0012 |

**What it costs here [estimate].** One writer module and its types in TypeScript, about 100 to 150 lines, a test for the row shapes, and one script for step 0. That is against 2,675 lines there. The call sites are few because the stage runner and the loop adapter each write from one place, where `agenticframework` has 37 calls spread through its loop.

**Open points.**

- **The skill path has no app process.** There the intake helper would write the card. The agent and model would have to be passed in at intake, as they are passed to the author stage today **[needs-probe]**.
- **The model's own words.** §10.8's rule 3 keeps content out of the event file unless the run folder already holds it. The model's turns are not in the run folder today, and a person reading for the failure list needs them. The spec has to say which it is. A reading that fits both: the model's own words go in, and copies of screens and page sources stay as references.
- **A helper change is a new version for the evals.** The eval ledger's version id covers the helpers' files. So the added fields on the helpers' rows are best made when the helpers change for another reason.
- **Who owns the reason lists.** They are the pipeline's tags. The failure list stays the person's.

### 10.18 Decisions go in ADRs, and fitness functions check them: the stage runner

The owner, 2026-12-19: this workspace records every decision as an ADR through the SDD skills. The `arch-*` skills recommend fitness functions (heard as "arc functions") for validating architectural decisions. So the stage runner's decisions can be enforced through fitness functions. "First review it and see … if it makes sense."

**Short answer.** It makes sense, and it is already this workspace's method. Three things have to hold for it to enforce anything:

1. Each check names the ADR it enforces.
2. The checks run in a gate that nobody has to remember to run.
3. What a check can't cover is listed as manual, and not left out.

The second doesn't hold today.

**What the workspace's own method says [verified].**

| Source | What it says |
|---|---|
| `arch-decide` (`arch-decide/SKILL.md:63-64`; its template, `adr-template.md:33-36`) | Every ADR has a Compliance section: "how it will be governed — automatable fitness function or manual review" |
| `arch-validate` (`arch-validate/SKILL.md:47-59`) | Collect every ADR's Compliance section into one governance table: automated (the tool and the rule), manual (how often, and who), and ungoverned (flagged). "Fitness functions are checklists-for-computers", and developers must understand what each one is for before it is imposed |
| The style decision (`style-decision.md:433-437`) | "A fitness function is the *enforcement* of a decision, never a substitute for recording it." It records a real slip: a check that guarded a boundary no ADR owned. Its lesson: every fitness function names an owning ADR, and the two lists are reconciled before a handoff closes |
| ADR 0021, Compliance | The precedent in this app. Its no-key tests assert that the tool list is exactly six, that no handler uses a shell, and that the gate refuses with zero model calls (for example `options.test.ts:61`, `:128`) |

**The gap: nothing runs the app's tests by itself [verified].**

- The SDD binding has no test gate: `test_gate = "<none>"` (`.sdd/binding.toml:9`).
- The CI workflow has two steps, the Python helpers' selftests and the rules-model conformance check (`.github/workflows/ldatm-selftests.yml`). It doesn't run the app's `node --test` tier.
- So the checks ADR 0021 calls automated run only when a person or an agent runs `npm test`. By `arch-validate`'s own rule, a check with no live gate counts as ungoverned.
- The fix is one more CI step for the app's no-key tier, and the same command as the binding's `test_gate`. It needs no API key and no device. Both are the owner's changes.

**Which of the runner's decisions a check can hold.** A check either reads the source files or runs a fixture with no key and no device.

| # | Decision | Recorded in | The check | Kind |
|---|---|---|---|---|
| 1 | Only the runner's own module imports LangGraph. No vendor SDK or provider client outside `adapters/` | §10.9 rule 5; §10.1 pick 4 (F1) | An import rule over the source files | Reads source |
| 2 | Each stage is one function that runs without LangGraph; a node only calls it | §10.6 rule 1 | A test calls every stage function directly. A size limit on each node | Fixture; reads source |
| 3 | The next-stage rule is one pure function over the run folder's files | §10.6 rule 2 | A table test: for each set of stage files, the rule returns the stage the lifecycle table names | Fixture |
| 4 | A checkpoint holds pointers, never content | §10.7 rule 1; §10.10 rule 2 | A fixture run through a pause: every checkpoint file has only the allowed keys and stays under a size limit | Fixture |
| 5 | A node does nothing to the device before its pause resolves, and no device step runs twice on a resume | §10.7 rule 2; §9 | A scripted tool dispatcher counts calls across a pause and a resume | Fixture |
| 6 | A resume is keyed by the run id | §10.7 rule 3 | An answer for one run is refused for another | Fixture |
| 7 | When a checkpoint and the stage files disagree, the stage files win. The checkpoint can be thrown away | §10.10 rule 5; §9 | Delete or damage the checkpoint in a fixture run: the runner picks the same next stage | Fixture |
| 8 | The checkpointer sits behind LangGraph's `BaseCheckpointSaver`. A write is whole or absent. Deleting a thread touches only the saver's files | §10.10 | LangGraph's own validation package against the file saver, plus two tests of our own | Fixture |
| 9 | Tracing to a platform stays off | §10.9 rule 4; §10.5 | The runner switches it off at start whatever the shell has set, and the no-key tier makes no network call | Fixture |
| 10 | Retries live in one layer: no retry policy on a model node | §9 | A test reads the compiled graph's nodes | Fixture |
| 11 | One writer per file. Every row has a schema version, the run id and an order number. Event types are a closed list. Every started stage has an end row | §10.8 rule 1; §10.17 | An import rule, and a test over a fixture run's event file | Reads source; fixture |
| 12 | Tracing never stops or changes a run | §10.8 rule 2 | Make the event file unwritable in a fixture run: the run ends the same way, and the dropped rows are counted | Fixture |
| 13 | Nothing outside the device ports names a device or a platform | §10.4; §10.15 | An import rule and a word rule | Reads source |
| 14 | The app's runtime packages are exactly the ADR's list | ADR 0021, to be amended for LangGraph | Compare `package.json` with the list | Reads source |
| 15 | One device run at a time, and a paused run releases the device | §11.1 (C8) | Two fixture runs through the runner | Fixture |

**What a check can't hold.** These stay manual, and the ADR says so with who and when:

- Whether a non-Claude model does the Author job as well. That takes the matched-set run (H9).
- The owner's review of the arm-C pilot before further app work (ADR 0021).
- Which provider may receive run files, and its data terms. The owner names it.
- Whether LangGraph's pause fits the ask and read flow (H8). That is one probe before the spec's criteria are written. After it, rows 5 and 6 hold the result.
- A package bump. ADR 0021 already asks for a behaviour check at each SDK bump, and LangGraph's packages would get the same.

**Which checks carry weight.** The style decision separates checks that are "load-bearing, not confirmatory": they stand in for structure the design chose not to build. Four of the runner's are of that kind:

- **Row 1** is what keeps LangGraph replaceable, in place of a wrapper layer around it.
- **Row 4** is what keeps the run folder the only record, in place of a second store's design.
- **Row 5** is the only guard against a tap happening twice.
- **Row 9** is the only guard against screens leaving this Mac through a library's default.

These block from the first day. A noisy new check can start by warning, as `agenticframework`'s carrier gate does (§10.17).

**The tool.** `arch-validate` names TSArch for TypeScript **[not checked this session]**. The lean choice is the runner the app already has: `node --test`, with rules that read the source files' import lines. That adds no package, and it is how `agenticframework` does it in Python (§4.5). TSArch stays an option if the rules outgrow hand-written tests.

**Rules for doing it well.**

1. Every check names its ADR in its title, and every ADR's Compliance section lists its checks. The two lists are reconciled before a handoff closes.
2. The checks run in the no-key tier: no device, no model call, no network.
3. A check says in one line why it exists, so a failure tells the reader which decision is about to break.
4. A check for a deferred decision isn't written yet. It is listed as "later", so the governance table has no silent gap.
5. When an ADR is superseded, its checks go with it.

**Which ADRs would own them.** `arch-decide` settles the count. At least three decisions are owed an ADR: the Author port (row 1's second half, and the port's conformance suite); LangGraph as the stage runner with its packages (rows 1 to 3, 5, 6, 9, 10, 14, 15), which may also take the checkpointer (rows 4, 7, 8); and the run events file with the lightweight trace (rows 11, 12). Row 13 belongs to ADR 0020's device port.

**Cost [estimate].** Each check is 10 to 40 lines in the no-key tier. The fixture ones lean on the scripted adapter and scripted tool dispatcher that T1-a builds anyway (§10.1, pick 5). The gate is one CI step and one binding key.

### 10.19 A check on the way into each stage, and one on the way out

The owner, 2026-12-19, after §10.18. On the call, the first question was what the run-time equivalent of those build-time checks is. Then:

- "We want to have it for each stage of stage runner. Input, whether the input is valid as per schema. Output, whether the output is as per schema, as per rules, as per guards."
- Have it in the form of fitness functions (heard as "arc functions"), "so that … we have whole tie up from brainstorm to specs to ADR, ADR to arc function. Does it make sense to you?"
- "We need to ensure that still we do the trade off."
- "Add the feature only if it is having a clear benefit than the cost we end up paying."

**Short answer.** Yes to both, keeping one distinction. A run-time check and a fitness function do different jobs:

- A **run-time check** protects one run. It refuses a bad input or a bad output of that run.
- A **fitness function** protects the design. It fails the build when a stage has lost its check, or when a check no longer refuses what it should.

They tie together like this: each stage's contract is written once, the runner applies it on every run, and the fitness functions prove that it is applied. A count of the checks' results across real runs is a fitness function too, of the monitor kind. The skills' checklist names four families: "metrics, monitors, unit-test libraries, chaos engineering" (`intersections-checklist.md:20-22`).

**The three layers of a check, in the owner's words.**

| Layer | What it asks | An example in the pipeline today |
|---|---|---|
| Schema | Does the file have the right shape? | The `intake` schema: 12 required keys, a version field, and no unknown keys |
| Rules | Do the values agree with each other? | A verdict's pass, deviation, amber and fail counts add up to the runs executed (`schema_check.py:114-119`) |
| Guards | Is it safe and allowed to go on? | The app's path is on the allowlist and under the subjects root (`gate.ts:90-107`). Only an authored run replays (`author_stamp.py:1669-1675`). No secret-like text in a named field (`schema_check.py:146-157`) |

**What each stage checks today [verified].**

| Stage | On the way in | On the way out | Gap |
|---|---|---|---|
| Intake | A person fills the form, and the helper validates the file it builds (`intake_form.py:684`, `:1494`) | `intake.json` against the `intake` schema and its rules. The hash of the approved file is kept (`intake_form.py:54`) | None of substance |
| Resolve (optional) | The studio reads `intake.json` and uses it without a check (`resolve_studio.py:718`) | The trace is validated before it is kept (`resolve_studio.py:669`), and the skill runs the check as a step (`ldatm-resolve/SKILL.md:54`) | The way in |
| Author | In the app, the gate checks the intake's schema, the allowlist and the paths before any model call (`gate.ts:29-113`, `runner.ts:176-188`). The helper refuses with `intake_missing`, `intake_not_ready` or `deferred_android` (`author_observe_act.py:1951-1960`). A resume is refused when the pause state doesn't name the paused ask (`runner.ts:731-749`) | The stamp helper refuses a plan or a finish with a reason. None of the seven author files has a schema (`gate.ts:117-125`) | The way out: no schema, a sentence for a reason, and nothing notices a stage that ended without its file |
| Replay | The script refuses a run that isn't authored (`author_stamp.py:1669-1675`) | Rows in `replay-log.jsonl`. A failure's cause is one of seven classes (`replay_runtime.py:66`). No schema for a row | The way out is checked only later, by the report |
| Report | It treats `awaiting_review` and `attempted_and_failed` as not authored (`report_build.py:43`), and lists the gaps in the replay rows' evidence (`report_build.py:144-158`) | `verdict.json` against the `verdict` schema and its rules, or the report stops (`report_build.py:475-477`). The replay log's hash must be unchanged (`report_build.py:479-482`) | None of substance |

**Three findings.**

1. **The pattern is already here, at the two ends.** `schema_check` knows three kinds: `intake`, `navigation-trace` and `verdict` (`schema_check.py:8`). Each has a schema with a version field and no unknown keys, rules beyond the schema, and bad examples that its self-test must refuse (`schema_check.py:358` is one).
2. **The middle has rules but no schema.** The author stage writes seven files and the replay writes one. None has a schema. Their rules live in the helpers' code: acceptance-criterion ids appear on 127 lines of the stamp helper and 102 of the replay runtime.
3. **Nothing looks at a stage from outside.** Each helper checks itself. So nobody sees a stage that ends without writing its file. That is where the 70 runs with no verdict sit (§10.17): 26 of them stopped in the author stage, and the app's runs ended as `ended_without_finalize` 15 times.

**The design: one contract table and one wrapper.**

1. One table says, for each stage, what it reads and what it must leave: each file, its schema kind, its rules and its guards. The lifecycle skill's stage table is this table in prose today (`ldatm-lifecycle/SKILL.md:34-40`).
2. The runner wraps every stage the same way: the entry check, the stage function, the exit check. No stage enters the graph any other way.
3. A check is a pure function over the run folder's files. It reads, and it never repairs.
4. A failed entry check stops the stage before it touches the device or calls a model. ADR 0021's gate is the precedent.
5. A failed exit check means the stage isn't done, whatever it reported. The next-stage rule doesn't advance. The files stay as they are, for reading.
6. A resume is an entry. Its inputs are the pause state and the answer.
7. Each result goes into the stage's start row or end row in the event file (§10.17): the stage, the side, the layer, the check's id and the field's path. The value itself is left out, because it may be screen text.
8. The checks live with the schemas, in the Python helpers. The runner calls them as the app's gate does today (`gate.ts:44`). One home then serves the runner and the skill path. A second validator in TypeScript would be a second truth.

**The contract for each stage: a first cut for the spec.**

| Stage | Entry: holds before it starts | Exit: holds before the next stage |
|---|---|---|
| Intake | A new run id. The run folder holds no approved intake | `intake.json` passes the `intake` kind. A person approved it. The device is ready. The approved hash matches |
| Resolve | Intake's exit holds. A walkthrough was asked for, or the author escalated | `navigation-trace.json` passes its kind, and its run id is the intake's |
| Author | Intake's exit holds. The app's path is on the allowlist. The platform has a device adapter. The folder holds no author output, or it holds a valid pause state | One of three ends. **Authored:** the meta file names the status, the script, the agent and the model; the script exists; the seal is written. **Paused:** the pause state names one open ask or review. **Failed:** the meta file says so, with a reason from a closed list |
| Replay | The author's exit is "authored". The seal verifies | The log has the rows its run profile needs. Every row has an outcome. Every failure has one of the seven causes |
| Report | Replay's exit holds, or the author's exit is "failed" | `verdict.json` passes the `verdict` kind. The replay log is unchanged. The report page exists |

**The trade-offs, part by part.** By the owner's rule, a part is taken only when its benefit clearly exceeds its cost.

| # | Part | What it buys | What it costs | Verdict |
|---|---|---|---|---|
| 1 | Entry checks on all five stages | A refusal before any device time or model spend, with a coded reason | Close to nothing. They are the next-stage rule the runner needs anyway (§10.6) | Take |
| 2 | Exit checks where a schema exists: intake, trace, verdict | The same check, now applied from outside the stage | One call each | Take |
| 3 | "The stage ended and left its file", for every stage | It names the runs nobody can sort today | A few lines for each stage | Take. This is the check with the most value |
| 4 | A schema and rules for `author-meta.json` | The agent and model the evals group by are always there. Today the report falls back to "unknown" (`report_build.py:88-89`). The status and the reason come from closed lists | One schema, and a change to it whenever the file gains a field | Take |
| 5 | A schema for every row of the step file | Shape drift is caught early | High. There are 11 row kinds, six modules read the file back as working state, and the shape still changes from run to run. A wrong refusal wastes a paid run | Not now. Only the envelope of T7-c, and it only warns |
| 6 | A schema for replay rows | Little that is new: the report already lists the gaps and fails closed | A second place that says what a row is | Not now. The exit check counts the rows and reads the outcome and the cause |
| 7 | The guards that exist: the approved hash, the seal, the allowlist, secret-like text | Reuse | None | Take, by calling them |
| 8 | "No file outside the contract was written", on every run | It catches a stage writing where it shouldn't | False alarms from captures and temporary files | Not at run time. One fixture test covers it |
| 9 | A validator library in TypeScript | Typed checks in the runner's own language | A package, and two sets of schemas to keep the same | No |

**The time it takes [measured on this Mac].** One schema check as its own process took 52 ms (median of 15). The same check inside Python took 0.2 ms. Ten checks in a run is about half a second. One look at the device takes a median of 5.2 seconds (§10.17).

**Block or warn.** A wrong check costs a run, so the two sides start differently:

- Entry checks block from the first day. They refuse only what would fail later anyway.
- An exit check blocks when the next stage can't work without it or would be unsafe: the file is missing, the status isn't in the list, or the seal fails.
- A new exit check on shape starts by warning. Its result is recorded and the run goes on. It starts to block when the tally over real runs shows no false alarm. That tally is the T7-a script with one more column.

**How the fitness functions hold the run-time checks.**

| # | Fitness function | Kind |
|---|---|---|
| A | Every stage in the graph has an entry and an exit in the contract table, and the wrapper is the only way a node is added | Reads source |
| B | Every rule has a good example that passes and a bad example that it refuses, by the rule's id. `schema_check`'s self-test does this today | Fixture |
| C | A refused entry makes no model call and no device call | Fixture |
| D | What one stage must leave is what the next stage requires: both sides name the same schema kind | Reads the table |
| E | Stop the runner at every stage boundary and resume: no device step runs twice and no stage is lost. This is the worksheet's own measure of reliability (worksheet §5.4) | Fixture |
| F | Across real runs: the share of stage runs refused on the way in or on the way out, for each check, grouped by agent, model and platform | Monitor: the T7-a tally |

**The chain, from brainstorm to check.**

| Link | What carries it | Today |
|---|---|---|
| Brainstorm to spec | The handoff lists every decision. The spec accounts for each one as written, merged or deferred, as `arch-decide` asks of ADRs (`arch-decide/SKILL.md:35-40`) | By hand |
| Spec to code | A criterion's id appears in the refusal's text and in the test's title | Already the habit: ids on 24 lines of `schema_check.py`, 127 of the stamp helper and 102 of the replay runtime |
| Spec to ADR | The spec names the ADR that owns each structural rule | By hand |
| ADR to fitness function | The ADR's Compliance section lists each check by id, and the check's title names the ADR | Partly: 18 of the app's 219 test titles name an ADR |
| Fitness function to gate | The no-key tier runs in CI and as the binding's test gate (T8-b) | Missing (§10.18) |
| Run-time check to evals | The check's id is in the stage row, so a refusal can be counted and read | Missing. It arrives with §10.17's stage rows |

A small lint can hold the chain, as `okf_lint` holds the docs. It would check three things: every check id in an ADR has a test, every test that names an ADR is listed by that ADR, and every rule id in the contract table appears in a spec. The trade-off: about 80 lines of Python **[estimate]**, against the slip the style decision records, where a check arrived with no ADR to live in (§10.18). It is worth writing when the first ADR with checks is accepted. Before that it has nothing to read.

**What these checks can't tell.** A check can say the script is there and sealed. It can't say the script tests what the prose asks: replay and the evals judge that. And a check at a boundary sees nothing inside a stage. The author's own refusals during a run stay where they are, in the helpers.

**Open points for the spec.**

- Where the contract table lives, and whether a new file in the helpers' folder counts as a new version for the evals (§10.17).
- The skill path has no runner. A skill step can run the same check, as the resolve and report skills do today (`ldatm-report/SKILL.md:35`).
- The closed list of reasons for the author's "failed" end, which §10.17 also needs.
- Android. The author helper refuses an Android intake today with `deferred_android`. The contract says "the platform has a device adapter", so the rule stays the same when Android arrives.

### 10.20 A second pass over the `arch-*` skills: what else holds a decision in place, and what each costs

The owner, 2026-12-19: review the `arch-*` skills once more for other patterns and practices, around ADRs and fitness functions, that enforce the design's decisions, and add the ones that make the pipeline more robust and reliable without anyone having to remember. With two conditions: "We need to ensure that still we do the trade off", and "Add the feature only if it is having a clear benefit than the cost we end up paying."

**The filter.** The second condition is the skills' own first law: "Everything in software architecture is a trade-off" (`laws.md:7`). Its corollary says that when something looks free, its trade-off hasn't been found yet (`laws.md:14-16`). A check isn't free either. It costs lines to keep, time whenever the design changes, and a run whenever it refuses wrongly. So every practice below has a benefit, a cost and a verdict, and "not now" is a verdict.

All seven skills and their reference files were read: lifecycle, characteristics, components, style, decide, risk and validate.

**What is new, in short.** The owner asked on the call what this pass found that is new, for fitness functions, reliability, repeatability and maintainability. Against §10.18:

*Fitness functions*

- The skills name four kinds, and §10.18 used one. The two that matter here are **monitors** (a tally over real runs) and **chaos tests** (break something on purpose, in a fixture).
- Checks should come from the worksheet's measures. Reliability and repeatability already have written measures, so the list of checks has a source other than an agent's judgement.
- A check has to be seen failing once. The skills' own research found no verified evidence that checks written by an agent are sound.
- A check that is switched off needs a dated exception, and the risk score decides where checks go.

*Reliability*

- Nothing sees a stage that ends without its file. One exit check from outside the stage names the 70 runs nobody can sort today (§10.19).
- "Stop and resume at every boundary, with no device step twice" is the worksheet's own measure. It is one fixture test.
- An infrastructure failure must never count as a test failure or start a repair, and the loop caps belong in one place.

*Repeatability*

- The worksheet wants every verdict to carry complete pins. Once the runner exists, the pins have to include the runner's own packages. Today the report falls back to "unknown" for the agent and the model.
- The author's stability and the replay's repeatability are measured separately and never averaged.
- The share of failures classed as infrastructure is a trend of its own, because that exclusion can be gamed.
- The runner itself is cheap to make repeatable: its rule and its checks are pure, the tests don't read the clock, and one golden fixture pins the event rows.

*Maintainability*

- The worksheet folded maintainability into evolvability: "prompt/schema/agent changes must not cascade" (`characteristics-worksheet.md:70`, `:91`). Today a stage's inputs and outputs are stated in four places, so a shape change does cascade. One contract table ends that.
- The size sits in two helper files: 19,123 of the helpers' 36,400 lines. The runner mustn't add to them.
- The checks cost upkeep themselves. The app already has more test lines (6,295) than source lines (5,189), and §10.18 to §10.20 would add about 300 to 1,100 more **[estimate]**. So only the load-bearing checks block, and a check goes when its ADR goes.

**The practices.**

| # | Practice | Source | What it buys here | Cost | Verdict |
|---|---|---|---|---|---|
| 1 | Write an ADR only when every option has a real trade-off. Otherwise do it and note it | `arch-decide/SKILL.md:30-35`, `laws.md:29-32` | Few ADRs, each one meaningful. Stage contracts get one ADR as a pattern; a single check is a row in it | None | Take |
| 2 | Each ADR runs the trade-off matrix, weighted for this workspace, and records the options that lost | `arch-decide/SKILL.md:46-55`, `laws.md:34-46` | The trade-off is still done, and a later reader sees why | Half a page for each ADR | Take. It is the owner's first condition |
| 3 | State both reasons, the technical one and the business one. No business value means the decision itself is questioned | `arch-decide/SKILL.md:56-59` | It stops enforcement for its own sake | A paragraph | Take |
| 4 | Read the three to five newest Accepted ADRs before drafting. Here that is ADRs 0021 to 0026 | `arch-decide/SKILL.md:46-50` | A new ADR doesn't contradict a recent one. ADR 0021's "No other runtime dependency" is the live case | Reading time. The skills label the evidence for the number as medium: one study | Take |
| 5 | Mark a supersession on both ADRs | `arch-decide/SKILL.md:68-70` | ADR 0021 says what replaced its dependency rule | Two lines | Take |
| 6 | Every decision handed over is written, merged, or deferred with what would unlock it. A dropped one is a defect | `arch-decide/SKILL.md:35-45` | Nothing from this brainstorm is lost between threads | One table in the spec | Take |
| 7 | Every check names its ADR, and the two lists are reconciled | `style-decision.md:433-437` | No check without an owner | Counted in §10.18 | Taken |
| 8 | Checks come from the measures of the driving characteristics | `arch-characteristics/SKILL.md:50-54` | Reliability's measures are already written (worksheet §5.4). Each becomes a check: see the table below | None. The measures exist | Take |
| 9 | Each measure says how it can be gamed | `arch-characteristics/SKILL.md:50-54` | The worksheet's caveat: "A high overall completion rate can hide a subpopulation that always fails". So the tally is grouped, never pooled | None | Take. It is already the owner's rule |
| 10 | Four families of fitness function: metrics, monitors, unit-test libraries, chaos engineering | `intersections-checklist.md:20-22` | §10.18 had only tests. Monitors: the tally of check results over runs. Chaos: stop the runner at each boundary, damage a checkpoint, make the event file unwritable | Monitors: one column in the T7-a tally. Chaos: three fixture tests | Take, in fixtures only. No fault is ever injected into a live device run |
| 11 | Each check has a threshold and a place in CI | `intersections-checklist.md:23-24` | "Small" becomes a number: a node's size, a checkpoint's size | One constants file | Take |
| 12 | Consent: whoever lives under a check understands its purpose first | `arch-validate/SKILL.md:57-59` | The owner reads the governance table before a check blocks | Reading time | Take |
| 13 | A check must be able to fail: no test without an assertion | `intersections-checklist.md:29-31` | A check an agent wrote is proven by the bad example it refuses. The skills' own research found no verified evidence for agent-written fitness functions (`research-2026.md:84-87`) | One bad fixture for each rule | Take |
| 14 | A misalignment the owner accepts becomes a recorded, priced exception | `arch-validate/SKILL.md:73-74` | A check that is switched off, or set to warn, has a dated note in its ADR. No silent skip. The app's 20 test files have no skipped test today | One line in the ADR | Take |
| 15 | A failure found in use becomes a new checklist entry, and entries are automated over time | `arch-validate/SKILL.md:60-63` | This is the loop that adds robustness by itself. See below | One rule and one fixture for each failure | Take |
| 16 | Structure matches code: components are folders | `arch-validate/SKILL.md:84-85` | The adapters, the runner and the stage functions are folders, and §10.18's import rules read them | Nothing beyond §10.18's row 1 | Taken |
| 17 | Risk-storm one criterion at a time, and mitigate where the score is high | `arch-risk/SKILL.md:33-34` | Checks go where the risk scores 6 to 9, not everywhere. Storm reliability for the runner | One pass, with the owner as arbiter | Take. It is the trade-off done with numbers |
| 18 | Each mitigation is priced, and the owner accepts or rejects it. A rejected one gets a cheaper partial version | `arch-risk/SKILL.md:56-60` | The owner's second condition, as a method | None | Take |
| 19 | An unmitigated high risk in a live system comes before forward work | `arch-risk/SKILL.md:91-92` | D0, the usage-limit stop, stays first | None | Taken (T0) |
| 20 | Sign-off is item by item, never global | `arch-validate/SKILL.md:72-73` | The same as this gate's rule that a bare yes picks nothing | None | Taken |
| 21 | Written approval thresholds: which ADRs need a higher authority | `arch-decide/SKILL.md:81-84` | Little. One owner approves everything, and the standing rules already say what needs an explicit yes. The file doesn't exist here | A short file | Not now |
| 22 | A rules library: TSArch for TypeScript | `arch-validate/SKILL.md:49-50` | A nicer way to write import rules | A development package. Not checked this session | Not now (T8-c) |
| 23 | Team checklists for "done" and for a release | `arch-validate/SKILL.md:60-63` | Little, with one owner and no release process yet | A file to keep | Not now. Each handoff's "Done when" list does this job |
| 24 | Production governance: conformity, security and clean-up checks that run against the live system | `intersections-checklist.md:22-23` | Real value at gate 1 and after | A scheduled process, and something to watch it | Later, with production hardening |
| 25 | A hash-chained, signed record | ADR 0012; §10.17 | Evidence of tampering | Already deferred | Later |

**Reliability's measures, as checks.** The worksheet defines reliability and how to measure it (worksheet §5.4). Each measure maps to a check:

| Measure | Check | Where |
|---|---|---|
| An interrupted batch resumes with zero duplicated device runs and zero lost conversions | Stop at every stage boundary and resume, in a fixture: no device step runs twice and no stage is lost | §10.19, fitness function E; §10.18, rows 5 and 7 |
| Loop bounds are enforced in code | The caps are constants in one place, and a fixture run that never finishes stops at the cap. The app's turn cap is tested today (`options.test.ts:61`) | New: one test for the runner's own loop |
| No repair attempt is triggered by an infrastructure failure | A usage-limit error, an auth error or a dead device session ends the stage with an infrastructure reason. Nothing retries the author, and no test is marked as failing because of it | D0 (T0-a), and one fixture test |
| Completion is reported by group, not only in total | The tally is grouped by agent, model, platform and stage | T7-a |

**Repeatability's measures, as checks.** The worksheet calls it reproducibility: "Generation stability and execution repeatability are measured separately and never averaged together" (`characteristics-worksheet.md:129-147`).

| Measure | Check | Kind | Verdict |
|---|---|---|---|
| Every verdict carries complete pins | The run card names the agent, the model, the versions of the helpers and schemas, and the runner's packages. The author's exit check refuses a meta file with no agent or model (§10.19, part 4) | Run-time check | Take |
| Tool versions are pinned | Every package in the app's `package.json` is an exact version, and the lock file is committed. That is true today (`package.json:10-11`). The check keeps it true when LangGraph's packages arrive | Reads source | Take. About five lines |
| Execution repeatability: every one of K runs passes, with infrastructure failures left out and reported separately | It exists: the rehearsal profile, and the verdict's rule on three green runs in a row (`schema_check.py:131-133`) | Run-time rule | Taken |
| The infrastructure share is watched as its own trend | The tally has a column for the share of stage ends with an infrastructure reason | Monitor | Take. One column |
| The author's stability is reported, never assumed, and never averaged with the replay's | The tally keeps the author's outcomes and the replay's outcomes in separate columns, by agent, model and platform | Monitor | Take |
| The same run folder gives the same next stage, with or without a checkpoint | The next-stage rule in a table test; §10.18, row 7 | Fixture | Taken |
| The same fixture run gives the same event rows, apart from the times | One golden file for one small fixture run | Fixture | Take one. Its cost is an update on every deliberate change to a row. That is also its use: the viewer and the evals read those rows |
| The author writes the same script twice | None | None | No. The model isn't deterministic, and the worksheet asks only that the rate be reported |

**Maintainability.** The worksheet has no separate measure for it. Evolvability's measure stands in: a swap changes no file outside the adapter, with the caveat that coupling can hide in configuration (`characteristics-worksheet.md:167-180`).

| Concern | What was found | Check or practice | Verdict |
|---|---|---|---|
| A shape change cascades | A stage's inputs and outputs are stated in four places: the lifecycle skill's table, each helper's own code, the app's gate, and the next stage's entry code | One contract table. Fitness function D checks that the two sides of each boundary agree | Take (§10.19) |
| A swap touches more than the adapter | The worksheet's measure and its caveat | The import rule F1, the scripted adapter's conformance suite, and later the matched-set run | Taken (T1-a). The parity run waits (H9) |
| The big files grow | `author_observe_act.py` is 14,059 lines and `author_stamp.py` is 5,064. `runner.ts` is 1,056 of the app's 5,189 | The runner's nodes have a size limit (§10.18, row 2). New checks go into a new small file, not into the big helpers | Take |
| A size limit on the existing helpers | It would stop the growth | It would also block a fix that honestly needs lines. The stamp helper's own self-tests start at `author_stamp.py:2255`, so its size is partly tests | Not now as a gate. The sizes go into the governance table as numbers to watch |
| Complexity and cycle metrics | The skills' catalog lists them | A new tool to install and tune | Not now |
| The checks themselves rot | The app has 6,295 test lines for 5,189 source lines | A check names its ADR and goes when the ADR goes. Only load-bearing checks block. No skipped test without a dated note | Take |
| Numbers scattered across checks | Each check would carry its own limit | One constants file for every number a check uses | Take |

**The loop that adds robustness by itself (row 15).**

1. A run fails. Its stage row carries a coded reason (§10.17).
2. The owner reads it for the failure list, through `eval-analyze`. The list stays the owner's.
3. If the cause was a broken contract (a file that a stage should have refused, or should never have left), the contract table gets a rule, and the rule gets one bad fixture that it must refuse.
4. The rule's id goes into the ADR's Compliance section. From then on the gate holds it.

The stamp helper already grew this way: after one run stopped on a refusal that didn't say what to fix, its refusals were changed to name the step and the phrases (`author_stamp.py:600`).

The trade-off: each rule added is one more thing that can refuse wrongly. So a rule earns its place by a failure seen in a real run, not by a guess. A failure that was the model's judgement, and not a broken contract, goes to the evals (`eval-improve`), not to a check.

**What "automatically" really covers.** Three things run without anyone remembering: the gate (T8-b), the runner's wrapper (§10.19) and the tally. Everything else in the table is a habit, kept by the steps of `arch-decide`, `arch-risk` and `arch-validate`. The spec thread loads those skills, so the habits need no new tooling.

**New work this section adds, beyond §10.18 and §10.19.** Three chaos fixtures, one loop-bound test, one infrastructure-failure test, one golden file for the event rows, one check on the package pins, and three columns in the tally. Each test is 10 to 40 lines in the no-key tier **[estimate]**. With §10.18's 15 checks and §10.19's five, that is about 27 checks, or 300 to 1,100 lines.

**Not worth it now, in one place.** Rows 21 to 25 here, and from §10.19: schemas for step rows and replay rows, a validator library in TypeScript, and a run-time check for undeclared files. Each comes back when its cost drops or its benefit rises. Step-row schemas come back when the step file stops changing; production governance comes back at gate 1.

### 10.21 The run folder: what it holds, why it is the record, and how the evals read it

The owner, 2026-12-19, asked two questions and then said to add the answers here: "What is in the run folder and why is it the source of truth?" and "How does the evals pipeline use the run folder?" This section holds both answers in full, says what they add to §10.8, §10.10 and §10.17, and gives each follow-up a benefit, a cost and a verdict. The owner's "yes" was to recording this. It picks no id.

**Short answer.** A run folder is one directory for one run, `runs/<run-id>/` in the subjects workspace, and it holds every file that a stage wrote. It is the record because the pipeline keeps no other state: each stage decides what to do from the files in it, and every later result is computed from them. The evals treat each run folder as one trace and only read it. What they write goes to their own folder.

**What is in it [probed 2026-12-19: file names and counts over the 336 `run-*` folders, and the values of four fields named under Limits].**

| Stage | Files it leaves | Folders that have it |
|---|---|---|
| Intake | `preflight.json`, `intake.json`, `intake-approved.sha256`, `intake-report.json`, `intake-agent/` | `intake.json`: 336. `preflight.json`: 327. The approval hash: 17 |
| Resolve (optional) | `navigation-trace.json`, `resolve-frames/` | `navigation-trace.json`: 2 |
| Author | `author-steps.jsonl`, `author-plan.json`, `author-ir.json`, `author-session.json`, `agent-session.json`, `author-meta.json`, `sources/`, `helper-calls.jsonl`, and the script | `author-meta.json`: 290. `author-steps.jsonl`: 262. A script: 43 |
| Author, when paused | `asks/`, `pause-state.json`, `deferred-tool-use.json` | `asks/`: 14 |
| Replay | `replay-log.jsonl`, `replay_runtime.py` | 40 each |
| Report | `verdict.json`, `verdict.md`, `verdict.html` | 266 each |
| Set-up and launcher working files | `launch.log`, `launch.pid`, `tunnel-host.txt`, `stable-host.txt`, `backend.detail`, `reset-baseline.detail`, `glance-csrf.token` | Not counted. By their names they hold process ids, host names, logs and a form token. Who reads them wasn't checked here |

Three counts say how far the runs got:

- `author-meta.json` is in 290 folders. Its status is `authored` in 40, `attempted_and_failed` in 247 and `draft` in 3.
- A verdict is in 266 folders, and only 38 of those have a replay log. So 228 verdicts describe a run whose author stage failed. The report stage runs on a failed author stage too (`.claude/skills/ldatm-lifecycle/SKILL.md:40`).
- 70 folders have no verdict (§10.17). All 25 folders of the app path, the ones with `agent-session.json`, are among them: 17 say `attempted_and_failed`, 2 say `authored`, 3 say `draft`, and 3 have no `author-meta.json`.

**Why it is the record.** Five reasons, each from the code or from the workspace's rules:

1. **The stages route by it.** The lifecycle skill's table picks the next stage from which files exist (`.claude/skills/ldatm-lifecycle/SKILL.md:34-40`). An approved `intake.json` with no `author-meta.json` means author. A script with an incomplete `replay-log.jsonl` means replay. A complete log, or a recorded `attempted_and_failed`, with no `verdict.json` means report.
2. **Each stage's output is the next stage's input, and it is checked on the way in.** `intake.json` is checked against its schema (`schema_check.py:8`) and carries a person's approval, with its hash in `intake-approved.sha256` (`intake_form.py:54`). Replay refuses an assist that no sealed review approved, before any gesture (`author_stamp.py:1677`). §10.19 has the whole table.
3. **The verdict needs no model.** Replay makes no model call, and the report builder reads only the folder's files (`report_build.py:4`). So a verdict can be built again from the folder alone.
4. **Every reader derives from it.** The run viewer (`build_viewer.py:501`), the report builder, the evals' reading form (`profile_ldatm.py:29`) and the intake agent's look at earlier runs (`intake-runs.ts:112`, `intake-runs.ts:124`) all read these files. None keeps a copy that it treats as the truth.
5. **It is the only place the data lives.** The subjects workspace is outside this repository and has no Git remote (`AGENTS.md:45`, ADR 0018 G3). So there is no second copy to disagree with.

**Where it falls short as a record.**

- **The model's turns aren't in it.** They are in the Claude SDK's own transcript, in a shape the SDK doesn't document (§10.8; `build_viewer.py:25`). The run events file closes that gap (F5 in §11.2).
- **No ADR states the rule.** A search of `docs/architecture/adrs/` for "source of truth", "is the record" and "stage files win" found only ADR 0016's use of the phrase, which is about the test's IR and not about the run folder. A phrase search can miss a rule that is worded another way. Today the lifecycle skill's table enforces the rule, and this brainstorm and the console's brainstorm state it.
- **Working files sit beside the record's files, and nothing marks which is which.** F6's contract table would be the first list of what each stage must leave.
- **The runner's rules that lean on it are proposed, not built:** a checkpoint that holds pointers only (§10.7, rule 1), and stage files that win over a checkpoint (§10.10, rule 5).

**How the evals read it [verified 2026-12-19: the eval binding in the subjects workspace, and the eval family's scripts under `tooling/eval-skills-bundle/`].** The binding sets `trace_source` to `runs/run-*`. One folder is one trace, and the folder's name is its id (`tooling/eval-skills-bundle/eval-analyze/SKILL.md:187`).

| Step | What it reads from the folder | What it is for |
|---|---|---|
| Is the run finished? | Whether `verdict.json` exists (`trace.finished_when`) | A folder without it goes into the sample as excluded, with the reason `unfinished`, and it isn't read (`eval-analyze/SKILL.md:190`) |
| Who ran it, and on which version | `verdict.json:provenance.agent` and `.model`; `intake.json:provision.skill_tree.head` and `.dirty` | The group: agent, model and version id. A run with a missing or dirty commit is `uncertain` and sits in a group of its own (`eval-analyze/SKILL.md:219`, `eval-analyze/SKILL.md:229`) |
| Which test | `intake.json:test_source.path` | It ties the run to its test prose |
| Tags | `verdict.json:verdict`, `verdict.json:cause_breakdown`, `author-meta.json:status` | Slicing when a set is drawn |
| The stage outputs | `[chain].outputs`: `intake.json` and `preflight.json`; `navigation-trace.json`; `author-meta.json` and the script it names; `replay-log.jsonl`; `verdict.json` and `verdict.md` | The reading form that the owner reads and notes on, stage by stage, and the first bad stage of a failure |

Only the named fields are read (`eval-analyze/SKILL.md:193`). A path that matches an exclude pattern is never opened, and a field that names one, such as `intake.json`'s `credentials.env_path`, is never followed (`eval-analyze/SKILL.md:97`).

The reading form labels each file by who wrote it (`profile_ldatm.py:29-39`): the host, the agent's code, or "agent: self-reported". `author-meta.json` is self-reported, and so are the verdict's agent, model and skill commit, which the report copies from it (`report_build.py:88-90`).

**What the evals write, and where.**

- **For each set, under `eval/evidence/sets/<set>/`:** the sample, with every folder and the reason for each one left out; the tracing audit; the owner's notes, observations and labels; and the forms with their logs.
- **Under `eval/`:** the failure list and the list of prompt versions.
- **Into a run folder:** nothing. The form builder writes the form "and nothing else" (`oc_build_form.py:13`). The one copy the reading code makes is a resized screenshot, and it goes to a temporary folder (`oc_build_form.py:56`, `profile_ldatm.py:177`).

The sets name runs by folder name, and the ledger's check warns when a sampled trace can no longer be reached under `trace_source` (`eval_ledger.py:1066`). So a run folder that is moved, renamed or deleted breaks a set.

**Numbers today [probed 2026-12-19].**

- Of the 266 finished runs, 176 are in the binding's pinned group, 85 record the agent and the model as `unknown`, and 5 are in three other agent-and-model pairs. None of the 266 is an app run.
- Three approved sets exist. They include 19, 5 and 34 traces. The first two are read: 24 runs have the owner's notes, 14 with the reader label fail and 10 with pass. The third set's 34 traces have no notes yet. The third set leaves out 83 runs of one batch that record the agent and the model as `unknown`, by the owner's choice.
- Every run so far is iOS: `intake.json:target.platform` is `ios` in all 336.

**What this adds to §10.17.** §10.17 already has the 70 runs with no verdict, the self-reported agent and model, and the failure reason that is only a sentence. Reading the eval scripts adds seven things:

1. **"Unfinished" means that the report stage never ran. It doesn't mean that the author stage failed.** The evals do read failed author runs: 228 of the 266 verdicts have no replay log. What they can't read is a run that nobody took to the report stage, and that is every app run. For 17 of the 25 app runs the report stage's entry condition already holds: `attempted_and_failed` is recorded and `verdict.json` is missing (`.claude/skills/ldatm-lifecycle/SKILL.md:40`). The app isn't the router, so nobody ran it.
2. **The author's step files are in the folder, but no eval script names them.** The binding's `[chain].outputs.author` is `author-meta.json` and the script. A search of the eval bundle's scripts and skills for `author-steps`, `helper-calls`, `agent-session`, `author-session` and `pause-state` finds nothing. §10.17's table says where the device steps are. The reading form doesn't show them. So for a failed author run with no script, the form's author stage is `author-meta.json` alone, and the reader opens the folder or `/ldatm-view` for the rest.
3. **On the app path, a failed run doesn't record the agent or the model.** The report copies them from `author-meta.json` and falls back to `unknown` (`report_build.py:88-89`). The app's failure path writes only `status` and `failure_reason` there (`meta.ts:4`). So an app run that got a verdict today would land in the `unknown` group.
4. **The binding's `file:json.path` reads one JSON document** (`eval-analyze/SKILL.md:208`). It can't point at the first row of a JSONL events file. §10.17 says the binding "would then name the card and the stage rows". For the card, that needs a JSON file of its own, or a report that copies the card's fields into `verdict.json`.
5. **The evals' version id names three app files by their exact paths.** The binding's `version_files` and `prompt_files` list `tooling/ldatm-app/src/tools.ts`, `tools-sdk.ts` and `plan-schema.ts`, and `tooling/ldatm-app/prompts/*`. The ledger skips a pattern that matches nothing. Its one check is that a prompt file sits inside `version_files` (`eval_ledger.py:1785-1795`). So if F4's folder skeleton or the port's move puts one of those files somewhere else, it drops out of the version id and out of both lists at once, and nothing says so. A new adapter's prompt or tool text isn't in the lists either until the owner adds it. This is the caveat that the worksheet attaches to evolvability: coupling hidden in configuration (worksheet §5.3). Each foundation change to those files is also a new version for the evals, as it should be: runs before it and after it aren't counted together.
6. **"What each stage leaves" is written in four places, for four purposes.** The lifecycle skill's table routes by it (`.claude/skills/ldatm-lifecycle/SKILL.md:34-40`). `gate.ts:117-125` uses it to refuse a fixture run in a used folder. The eval binding's `[chain].outputs` uses it to find the first bad stage. The reading profile's `WHO` table uses it to label the files (`profile_ldatm.py:29-39`). They don't contradict each other today. The binding counts `preflight.json` under intake and leaves `verdict.html` out, and `gate.ts` lists seven author files where the binding lists two. Nothing ties them together. F6's contract table would be a fifth list unless the code reads it.
7. **The evals' group has no platform.** The group is agent, model and version id (`eval-analyze/SKILL.md:229`). The owner's rule also splits by platform. The field exists, `intake.json:target.platform` (`intake.schema.json:37-42`), and no eval key names it.

**What follows: a benefit, a cost and a verdict for each.** The owner's rule applies: the trade-off is done, and a thing is added only when its benefit clearly exceeds its cost.

| # | Item | Benefit | Cost | Verdict |
|---|---|---|---|---|
| 1 | The foundation's first ADR states the rule: the run folder is the record, and the checkpoint, the console's views and the evals' evidence are derived from it or point at it | Three designs lean on a rule that no ADR states. Its checks exist already: §10.18, rows 4 and 7 | One paragraph in an ADR that is being written anyway. No new check | **Take** |
| 2 | A change that moves or renames an app file that the eval binding names says so, and the owner updates the binding in the same change | A change to a tool description keeps changing the version id. A wrong version id makes a before-and-after count compare unlike prompts | One line in the spec for F4 and for the port's move, and one binding edit by the owner for each move. CI can't check it, because the binding is outside the repository | **Take** the spec line. **Not now:** a check that every `version_files` pattern matches a file. It would live in the eval family's ledger |
| 3 | The run card names the agent, the model and the platform, and the evals group by the card's values | The group is a recorded fact on both paths. It is needed before a second model's runs count, because groups are never pooled | The card is already F5. It can reach the evals in two ways. (a) The card is also a JSON file, and the binding's two `pin` keys point at it: a binding change that the owner confirms, and the 266 old runs have no value at the new place. (b) The report copies the card's fields into `verdict.json` and falls back to `author-meta.json`: the binding and the old runs stay as they are, and one helper changes | **Take** the card with F5 (T7-b). The spec picks (a) or (b). **(b) is recommended** |
| 4 | Run the report stage on the app's ended runs, so that the evals can read them before the runner exists | Up to 17 app runs become finished traces, with no model call and no device | It adds three files to old run folders. Their group reads `unknown` (finding 3). A set that is already approved lists them as `unfinished`. `needs-probe`: whether `report_build.py` accepts those folders | **Ask the owner**, after the tally (F3) gives the count, and probe on a copy first. The designed fix is the runner (track B), which runs the report stage after every author ending |
| 5 | A verdict for the other 45 runs that have none (§10.17 says where the 70 stopped) | They become readable too | It changes what a verdict means, and the verdict schema has 25 required keys | **Not now.** The tally counts them, and §10.17's last stage row says where each one stopped |
| 6 | A view of the author's steps on the evals' reading form | For the 247 failed author runs, the reader sees what the agent did without leaving the form | A change to the eval family's reading profile and its selftests, and a new look for a form that the owner has read 24 runs in | **Not here.** It belongs to the eval thread. `/ldatm-view` shows the steps today |
| 7 | A rule in the runner's spec: nothing moves, renames or deletes a run folder | The sets and the ledger name runs by folder | One sentence. A check would be one fixture test of about 10 lines **[estimate]** | **Take** the rule. **Not now** for the check: nothing that is proposed deletes a folder |
| 8 | The platform among the evals' tags | The owner's rule groups by agent, model and platform | One line in `trace.tags_at`, which the owner confirms. Making it part of the group is a change to the eval family | **Later**, with the first Android run. All 336 runs are iOS |
| 9 | The code reads F6's contract table | One list in the repository's code where there would be two: `gate.ts` and the runner's wrapper | None beyond F6. The lifecycle skill's table and the eval binding stay hand-kept, so a change to the contract table names both as files to update | **Take.** It is F6 as planned |

**What this changes in the foundation (§11.2).** Nothing is added to the item list. Four items gain a line each:

- **F3, the tally:** it splits runs the way the binding does, finished by `finished_when` and then by agent and model, so its counts and a set's sample agree. It also counts the ended app runs that meet the report stage's entry condition (row 4).
- **F4, the skeleton:** its spec lists the app files that the eval binding names, as files that don't move without the owner updating the binding (row 2).
- **F5, the run card:** its spec says how the card's agent, model and platform reach the evals, by (a) or by (b) (row 3).
- **The foundation's first ADR** states the run-folder rule (row 1).

**Limits.**

- The counts come from file names and from four fields: `author-meta.json:status`, `intake.json:target.platform`, and `verdict.json:provenance.agent` and `.model`. No other content of a run folder was read.
- The eval binding and the three sets were read, and nothing in them was changed. Each key of the binding is the owner's to confirm.
- Whether the report stage accepts an app run's folder wasn't run (row 4).
- "No ADR states the rule" rests on a phrase search.

## 11. The gate: the owner picks

**Closed on 2026-12-19.** The owner picked by id, and §11.3 is the record. The text from here to §11.2 is kept as it stood when the gate was open, so its "recommended" marks are the brainstorm's and not picks.

Each track is a separate question. A bare "yes" doesn't pick anything.

- **T0, do regardless:** **T0-a** D0, stop cleanly on the usage limit, and confirm the account's limit before live runs. *(recommended)*
- **T1, the port (Q-A):** **T1-a** D1 first, the port and the Claude SDK adapter with F1, no behaviour change *(recommended)*; **T1-b** skip the port and build a second loop beside the first; **T1-c** defer.
- **T2, the first non-Claude adapter (Q-B), after T1-a:** **T2-a** a loop of our own (D2); **T2-b** a LangGraph agent graph (D4); **T2-c** probe both on one test in fixture mode before choosing *(recommended; add T2-e to the probe if the owner wants the larger reuse of §4.5)*; **T2-d** another vendor's agent SDK; **T2-e** a Python loop on LangGraph and LiteLLM in its own process (§4.4; pulls T5-a forward). The provider is the owner's choice at run time, not part of this pick. **T2-f** the lean loop of §10: our own loop over an OpenAI-compatible endpoint, no library, probed on one test in fixture mode *(recommended after the owner's lean-and-simple ask; it replaces T2-c as the recommendation)*.
- **T3, the stage runner (Q-C):** **T3-a** plain TypeScript now (lifts ADR 0021's pilot gate); **T3-b** LangGraph outer graph now (lifts the gate); **T3-c** after the arm-C pilot, as ADR 0021 says *(recommended)*.
- **T4, intake-to-author policy (Q-D):** **T4-a** show the stated intent on the form; **T4-b** reuse an earlier answer; **T4-c** neither for now *(recommended: neither is about model choice)*.
- **T5, the tool seam:** **T5-a** D3 now; **T5-b** later, after T2 *(recommended)*.
- **T6, the UI (D7):** **T6-a** design the run-event schema now as the UI's contract (UI-0, AG-UI-mappable, no UI build) *(recommended)*; **T6-b** also build one origin for the pages now (UI-2, lifts the pilot gate for UI work); **T6-c** the full UI with commands now (needs T3, lifts the gate); **T6-d** defer the UI.
- **T7, the trace for evals (§10.17):** **T7-a** the derived stage tally over the existing runs, read only *(recommended; needs nothing)*; **T7-b** the run card and the author stage's coded end row, written by the app with T1-a *(recommended)*; **T7-c** also a schema version and an order number on the helpers' rows, when the helpers next change; **T7-d** also the hash chain and a signed card now; **T7-e** follow `agenticframework`'s three files as they are. T7-a, T7-b and T7-c can be picked together.
- **T8, governance (§10.18 to §10.20):** **T8-a** every port, runner and trace decision gets an ADR whose Compliance section names its checks, and each check is a task in the plan *(recommended; it is the workspace's method)*; **T8-b** also run the app's no-key tier in CI and set the binding's `test_gate` to it *(recommended)*; **T8-c** bring in TSArch for the rules; **T8-d** an entry check and an exit check on every stage of the runner, from one contract table, scoped by §10.19's trade-off table *(the owner asked for it on 2026-12-19; recommended as scoped there)*; **T8-e** the id chain from brainstorm to check: the convention now, and the lint when the first ADR with checks is accepted *(recommended)*; **T8-f** the practices marked "Take" in §10.20, among them the trade-off matrix in every ADR, the failure-to-check loop and the dated exception *(recommended)*. T8-a, T8-b, T8-d, T8-e and T8-f can be picked together.
- **T9, the run folder and the evals (§10.21):** **T9-a** the foundation's first ADR states that the run folder is the record, and that every other store is derived from it or points at it *(recommended)*; **T9-b** a change that moves an app file the eval binding names says so in its spec, and the owner updates the binding in the same change *(recommended)*; **T9-c** the runner's spec says that nothing moves, renames or deletes a run folder *(recommended)*; **T9-d** the report stage is run on the app's ended runs, so the evals can read them before the runner exists *(the owner's call, after the tally gives the count and a probe on a copy)*; **T9-e** a view of the author's steps on the evals' reading form *(not here: it belongs to the eval thread)*. T9-a, T9-b and T9-c can be picked together. How the run card's agent, model and platform reach the evals is a question for F5's spec (§10.21, row 3).
- **The order (§11.2):** which spec comes first (O-1), which track follows it (O-2), and ADR 0021's hold (O-3). *Recommended: O-1a, O-2a, O-3a: a small foundation first.*
- **Process:** run `arch-risk` on the chosen port design before `sdd-spec` writes its ACs. Each decision goes into an ADR through `arch-decide`, with its trade-off matrix, and `arch-validate` collects the ADRs' checks into one governance table (§10.18, §10.20).

**The owner has picked T3: LangGraph as the stage runner, written in TypeScript (2026-12-19, §10.8 and §10.9).** That is T3-b's design. The owner hasn't said whether it starts before the arm-C pilot review that ADR 0021 names, so that timing is still a question for the gate.

**The owner has picked the lightweight tracing approach (2026-12-19, §10.17):** one event file with a run card and stage rows, taking `agenticframework`'s practices and not its code. That is T7-b's design, and it rules out T7-d and T7-e. Still open in T7: whether the read-only stage tally (T7-a) is written now, and the added fields on the helpers' rows (T7-c).

**The owner asked for stage checks, tied to fitness functions (2026-12-19, §10.19 and §10.20).** Every stage of the runner gets an entry check and an exit check: schema, rules and guards. Two conditions from the owner bind every item: the trade-off is still done, and a feature is added only when its benefit clearly exceeds its cost. So the "not now" rows of §10.19 and §10.20 are part of the proposal. Still open in T8: which exit checks block from the first day, and T8-a, T8-b, T8-e and T8-f by id.

**The owner asked for the run folder and the evals' use of it to be recorded here (2026-12-19, §10.21).** That was a request to record, not a pick. The section adds no item to the foundation. It adds T9, whose three recommended ids each cost a sentence in a spec or an ADR, and it leaves two things to the owner: running the report stage on the app's ended runs (T9-d), and each change to the eval binding.

**Recommended bundle for the rest:** T0-a, T1-a, T2-f, T4-c, T5-b, T6-a, T7-a, T7-b, T8-a, T8-b, T8-d, T8-e, T8-f, T9-a, T9-b, T9-c. On the owner's pick, advance to `sdd-spec` with the chosen tracks and hypotheses H1 to H9. The spec thread starts from [the handoff](../sdd/plans/ldatm-model-neutral-author.handoff.md), which lists what is picked, what isn't, and what to ask first.

### 11.1 What applies to the current scope

The owner, 2026-12-19: "let's take what is applicable here, in our current ask." Read against the recommended bundle, the current scope is: D0 (the usage-limit stop), D1 (the port, with the Claude SDK adapter behind it), and a fixture-mode probe of the lean loop of §10 (first written as D2 against D4, before the owner asked for lean and simple). Fixture mode has no device. The stage runner (T3) and the shared tool server (T5) wait.

**Applies now:**

| Learning | Source | Track | What it becomes |
|---|---|---|---|
| Fault classes; never retry a usage-limit, auth or refusal error | C2, C1 | T0-a, T1-a | D0's stop reason now; the `fault.class` field of the port's outcome later |
| Retries in one layer, inside the adapter | C2 | T1-a, T2-c | The runner has no model retry. Each probe adapter sets exactly one retry layer, and LangGraph's node retry stays off for model nodes |
| One remaining deadline, passed down | C7 | T1-a | `caps.ms` is what is left of the stop-loss, as AC-26.7 already does for the intake agent |
| A per-attempt timeout | C7 | T2-c | Set in the loop-of-our-own adapter. The Claude adapter keeps the SDK's own timeout |
| Admission before any adapter | C10 | T1-a | The gate and the no-budget check stay in the runner, outside every adapter |
| Hard and soft dependencies; no stub; gates fail closed; a fallback author is a new arm | C11 | T1-a, T2-c | Lint, finalize, the replay verdict and ADR 0024's checks stay outside adapters. Each probe adapter gets its own arm label |
| Replaceability measure: no file changed outside the adapter, plus a parity run | Worksheet §5.3 | T1-a, T2-c | F1 as a no-key test in T1-a. The probe is a smoke check only; parity needs the matched set later |
| No plug-in registry; pick the adapter by configuration | Style decision, F1 | T1-a | A `--loop` setting; one interface |
| Opaque resume state; vendor words stay in the adapter | Connascence; Anti-Corruption Layer | T1-a | `ResumeToken`; `pause-state.json` stops holding SDK names directly |
| Adapter, Strategy, Memento, Decorator, Open/Closed | §4.3 | T1-a | The shape of `AuthorLoop`, `ToolDispatcher` and `ResumeToken` |
| The same gates and the pre-gate-1 data rule for every provider | Worksheet §7 top 3; `AGENTS.md` | T2-c | The probe runs on an allowlisted open-source subject. The owner names the provider and accepts its data terms |
| Risk-storm, then an ADR, before the spec's ACs | `arch-risk`, `arch-decide` | T1-a | One ADR for the port; one for the new dependency if the probe picks D4 or a library for D2 |
| One run-event schema that is also the UI's contract, mappable to AG-UI | D7 (UI-0) | T1-a, T2-c | `TraceSink`'s event types; no UI build |
| A scripted adapter and one conformance suite for every adapter | §4.4 | T1-a | The port's no-key tests |
| Record a provider's responses once, replay with no key | §4.5 | T2-c | The probe's repeat runs cost nothing |
| Per-model profile: prices and capability flags | §4.5 | T2-c | The spend estimate and the `ModelClient` settings |
| A composition root; a second adapter touches the adapter folder and the selector only | §4.4; worksheet §5.3 | T1-a, T2-c | The acceptance test for the port |
| Domain events inside, AG-UI only at the wire; the run id on every event | §4.4 | T1-a | The event types of UI-0 |
| Every event row stands alone (run id, schema version, timestamp); pictures by reference | §10.5 | T1-a | Keeps a later trace export to one adapter |
| A normalized trace | Connascence; H6 | T2-c | `TraceSink` arrives with the first non-Claude adapter. The Claude adapter keeps the SDK transcript until then |
| A run card as a run's first row; a coded reason on the author stage's end row | §10.17 | T7-b, with T1-a | Every run says who ran it, under what settings, and how it ended, even when it never reaches a verdict |
| The stage each existing run reached, as a derived row | §10.17 | T7-a | A read-only script over the run folders. No change to the pipeline |
| Each decision has an ADR, and each ADR names the checks that hold it | §10.18; `arch-decide`, `arch-validate` | T8-a | The Compliance section of every ADR the spec writes, and one task per check |
| The author stage ends with its file and a coded reason, checked from outside the stage; `author-meta.json` gets a schema | §10.19 | T8-d, with T7-b | The app is the author stage's process today, so this exit check ships with the run card |
| Do the trade-off, and add only what clearly pays | §10.20; the owner, 2026-12-19 | Every track | A benefit and a cost on each ADR and each check. "Not now" is recorded with what would bring it back |
| A failure seen in a real run becomes a rule with a bad fixture | §10.20, row 15 | T8-f | A step in the spec's task list for each contract failure the evals find |
| The run folder is the record, and every other store is derived from it | §10.21, row 1 | T9-a | One paragraph in the foundation's first ADR. Its checks are §10.18's rows 4 and 7 |
| The eval binding names three app files by their exact paths | §10.21, row 2 | T9-b | A line in the spec for F4 and for the port's move. The owner updates the binding with each move |
| The run card's agent, model and platform reach the evals | §10.21, row 3 | T7-b | F5's spec picks the way: the report copies them into `verdict.json` *(recommended)*, or the card is a JSON file that the binding names |
| Nothing moves, renames or deletes a run folder | §10.21, row 7 | T9-c | A sentence in the runner's spec. No check for now |

**Waits, with what brings it back:**

| Learning | Source | Comes back when |
|---|---|---|
| The report stage run on the app's ended runs, so the evals can read them | §10.21, row 4 | The owner says so, after the tally's count and a probe on a copy. Otherwise the runner (T3) does it for every run |
| A view of the author's steps on the evals' reading form | §10.21, row 6 | The eval thread takes it up |
| The platform among the evals' tags | §10.21, row 8 | The first Android run |
| Keyed, recorded device effects ("assume every tool call can run twice") | C9 | A non-Claude adapter runs on a device, or the stage runner (T3) is built. T1-a leaves the Decorator seam on `ToolDispatcher` for it |
| Batch stop on a usage-limit or auth fault, per provider × model × credential | C1 | T3. Until then, D0's stop reason, plus the standing "three failures of one step stop the slice" rule |
| One device permit; a paused run releases it | C8 | T3, or any fan-out |
| Zero duplicated device runs on resume | Worksheet §5.4 | T3, or D4 on a device |
| A central coordinator that holds no policy | ADR 0003 | T3 |
| The State pattern for the stage runner | §4.3 | T3 |
| One tool seam for every host | D3 | T5-a |
| Intake-to-author policy changes | ADR 0026 | T4-a or T4-b |
| SSE live updates; one origin for the forms (Strangler Fig); commands from the page; CQRS endpoints | D7 (UI-1 to UI-3) | T6-b or T6-c, after the pilot review; UI-3 after T3 |
| A trace export adapter for a hosted platform | §10.5 | The owner names a platform; not considered for now |
| Entry and exit checks on all five stages; the stop-and-resume fixture at every boundary | §10.19; worksheet §5.4 | T3: the runner's wrapper |
| Schemas for step rows and replay rows | §10.19 | The step file's shape stops changing; until then only T7-c's envelope, which warns |
| The lint over the id chain | §10.19 | The first ADR with checks is accepted |
| Stage rows for all five stages; the test that every started stage has an end row | §10.17 | T3 |
| The hash chain; a signed run card | §10.17; ADR 0012 | Production hardening, which the owner deferred for the PoC |
| The simulator's screen and control ports answer on the network, not on this Mac only | §10.14 | Before any gate-1 subject runs. The owner chooses the guard; the macOS firewall is the simple one |
| Reaching the console from another device (a phone or an iPad) over the network | §10.11 | **Parked in the backlog by the owner, 2026-12-19.** It ends the rule that pages are served to this Mac only, so it needs encryption and a real sign-in first. Until then the console's layout adapts to narrow and touch screens, which is styling only |


### 11.2 The order: a small foundation first, then both brainstorms on top

The owner, 2026-12-19, after the brainstorms were committed: work on this brainstorm starts next. "Let's figure out in term of order … which direction we should spec it out first. Rest of that we will take it later. We want to have a quick item list we spec it out and implement. We create the structure skeleton, whatever is required, as part of infra. Design everything, and then on top of that we can build both these brainstorm."

**Short answer.** Spec one small foundation first: D0, the gate, and the contracts that every later piece reads or writes. The same spec designs the port's move and the runner's seams, but it builds only the skeleton. The foundation adds no new capability by itself. Three tracks then build on it: other models, the stage runner, and the console.

**What both brainstorms stand on.** Read from both dependency maps, §8 here and §7 of the frontend brainstorm:

| Shared piece | Written by | Read by |
|---|---|---|
| The run events file (§10.8, §10.17) | The app now, the runner later | The evals, the run viewer, the tally, and the console, whose contract it is (T6-a) |
| The stage contract table (§10.19) | The spec | The runner's wrapper, the skill path and the fitness functions |
| A typed stage outcome: done, paused, or failed with a coded reason | Each stage function | The runner's edges, the exit checks and the console's stage strip |
| The gate (§10.18) | CI and the SDD binding | Every check in every track |

The Author port isn't in this table. Only the other-models track needs it. The runner calls the author stage as one function (§10.6) and doesn't care which loop runs inside. That is why the port's move comes after the foundation and not inside it.

**What the app has today [verified].** `src/` is flat: 21 files and no folders. The runner already lets a test swap the model call, the helper process, the clock and the timer (`RunPorts`, `runner.ts:89`), and it has a fixture mode with no device (`runner.ts:152-160`). So the skeleton extends seams that exist.

**The foundation: the quick item list, in build order.**

| # | Item | Why it is in the foundation | Size **[estimate]** | ADR |
|---|---|---|---|---|
| F1 | The gate: the app's no-key tests in CI and as the binding's `test_gate` (T8-b) | Every check after it is enforced without anyone remembering | A few lines. The owner's change | No |
| F2 | D0: stop cleanly on a usage-limit or auth error, with its own reason (T0-a) | Live runs are blocked on it, the pilot included | About an hour (§8) | No |
| F3 | The stage tally over the existing runs, read only (T7-a) | The "before" numbers. Later it gains the columns of §10.19 and §10.20 | One script | No |
| F4 | The folder skeleton and the composition root: folders for ports, adapters and stages, and the import rules over them | New code has a place, and the rules hold from the first day. The four modules that import the SDK today are listed as dated exceptions until they move | Small | With the port's ADR |
| F5 | The run events file: its schema, one writer, the run card, the author stage's rows and the model rows (T7-b) | It is the contract of the evals, the viewer and the console | 100 to 150 lines and a test (§10.17) | Yes |
| F6 | The stage contract table for all five stages, applied to the author stage: its exit check, the schema for `author-meta.json` and the typed stage outcome (T8-d, the part that applies now) | It names the runs nobody can sort today. The runner later applies the same table to every stage | One schema, one helper, and one bad fixture for each rule | Yes: stage contracts |
| F7 | The port's interfaces, a scripted adapter and the conformance suite. One scripted run goes end to end with no key and no device: through the port, the event writer and the exit check | It proves the contracts fit together before anything is built on them. It also gives the console real event files to build against, at no cost | About a day (§10.1) | Yes: the Author port |

**Added by §10.21, with no new item.** F3's tally splits runs the way the eval binding does, so its counts and a set's sample agree, and it counts the ended app runs that already meet the report stage's entry condition. F4's spec lists the app files that the eval binding names by path, as files that don't move without the owner updating the binding. F5's spec says how the card's agent, model and platform reach the evals. The foundation's first ADR states that the run folder is the record.

**Designed in the same spec, built later.** The spec writes these down as interfaces, so later work doesn't reshape the foundation:

- the move of the Claude SDK code behind the port, which is the rest of D1;
- the runner's wrapper and the checkpointer port (§10.7, §10.10, §10.19);
- what the console reads: the event rows, and the views over the run files (frontend brainstorm, §6).

**On top of the foundation: three tracks.**

| Track | Steps | Waits on |
|---|---|---|
| A. Other models | Move the Claude SDK code behind the port, then probe a non-Claude loop in fixture mode (T2) | The owner names a provider. The matched-set run comes later (H9) |
| B. The stage runner | The LangGraph graph over the five stages, the file checkpointer, and the wrapper that applies the contract table to every stage (T3) | Its ADR, which amends ADR 0021, and the owner's word on ADR 0021's hold |
| C. The console | The read-only console first (the frontend brainstorm's step 1), then answering a pause, then the forms, then start and stop | The frontend gate's picks. Start and stop wait on track B |

The tracks don't depend on each other, except that the console's last step needs the runner.

**The trade-offs.**

- The foundation shows a person nothing new, apart from F2's clean stop and F3's numbers. Its return is that tracks A, B and C each build on fixed contracts, and none has to reshape the app first.
- F7 writes the port's interfaces before the real SDK code sits behind them. They may have to change when that code moves. Two things limit the risk: the scripted adapter has to play a pause and a resume, and the H8 probe runs before the runner's criteria are written.
- The other order is the earlier bundle: all of D1 first (3 to 5 days, §8), with the trace riding on it. It proves the port sooner. It delays the event file and the exit check, which the evals, the runner and the console all need.

**Two things only the owner can say.**

- **The hold.** ADR 0021 has the owner review the arm-C pilot "before any further LDATm app work (UI, batch runner)". The foundation adds no UI and no runner, but it does change the app. Whether the hold covers it is the owner's reading. Tracks B and C are covered either way.
- **The pilot.** It needs F2 and a confirmed usage limit. Running it early is what lifts the hold for B and C.

**The picks.**

- **O-1, the first spec:** **O-1a** the foundation, F1 to F7, with the port's move and the runner's seams designed but not built *(recommended)*; **O-1b** the foundation plus the whole of D1; **O-1c** the earlier order, D1 first.
- **O-2, the first track after it:** **O-2a** other models *(recommended: it needs no hold lifted, and it is what this brainstorm set out to do)*; **O-2b** the stage runner; **O-2c** the read-only console.
- **O-3, the hold:** **O-3a** the foundation and track A go ahead, and B and C wait for the pilot review *(recommended)*; **O-3b** the owner lifts the hold now for B, for C or for both; **O-3c** everything waits for the pilot.

### 11.3 The owner's picks, 2026-12-19: the gate's record

The spec thread put the handoff's §3 to the owner on 2026-12-19, in four rounds of questions, each answered by choosing an id. Where a question listed several ids to tick, an id the owner left unticked is recorded as open, not as refused. Nothing below is a recommendation: each row is the owner's answer, or says that there is none.

**The order.**

| Id | Question | The owner's answer |
|---|---|---|
| O-1 | The first spec | **O-1a.** The foundation, F1 to F7. The port's move and the runner's seams are designed in it and not built |
| O-2 | The first track after the foundation | **O-2a.** Other models: the Claude SDK code moves behind the port, then a non-Claude loop is probed in fixture mode |
| O-3 | ADR 0021's hold | **O-3a.** The foundation and track A go ahead. The stage runner and the console wait for the owner's review of the arm-C pilot |

**The tracks.**

| Track | The owner's answer | What it means for the first spec |
|---|---|---|
| T0 | **T0-a** | F2 is in. The account's usage limit is not yet raised or confirmed (below) |
| T1 | **T1-a** | The port is the design. Under O-1a the foundation writes its interfaces, a scripted adapter and the conformance suite (F7). The SDK code's move is track A |
| T2 | **T2-f** | The lean loop of §10 is the first non-Claude adapter, in track A. The foundation builds none of it |
| T3 | The design was picked earlier (LangGraph, in TypeScript). **Timing: after the pilot review**, by O-3a | The runner is not built in the foundation. Its seams are written down as interfaces |
| T4 | **Open.** The question offered T4-c and the owner didn't tick it | No intake-to-author policy change is in the foundation |
| T5 | **T5-b** | The shared tool server is later, after T2 |
| T6 | Not asked here. It belongs to the frontend brainstorm's gate | The foundation writes down what the console reads, and builds no console |
| T7 | **T7-a.** T7-b's design was picked earlier. **T7-c is open:** the owner didn't tick it | F3 and F5 are in. The helpers' rows gain no field in the foundation |
| T8 | **T8-a, T8-b, T8-f.** **T8-d as §10.19 scopes it:** parts 1 to 4 and 7 are taken, and parts 5, 6, 8 and 9 are not now. Entry checks block. An exit check blocks only when the next stage can't work or would be unsafe. A new check on shape warns first. **T8-e is open:** the owner didn't tick it. T8-c (TSArch) wasn't asked, and §10.20 marks it "not now" | F1 and F6 are in. Every ADR names its checks and every check is a task. The id-chain lint isn't written |
| T9 | **T9-a, T9-b, T9-c.** **T9-d: decided later.** The owner is asked again once the tally gives the count, after a probe on a copy. T9-e isn't here: it belongs to the eval thread | Three sentences, in the foundation's first ADR and its spec |

**The clarify items.**

| Item | The owner's answer |
|---|---|
| Where the stage contract table lives | With the schemas, in the Python helpers' folder, so that the app, the later runner and the skill path call one check. A new file there starts a new eval version: the eval binding's `version_files` holds `tooling/ldatm-skills-bundle/*`, and the ledger matches it with `fnmatch`, whose `*` also matches `/` **[verified 2026-12-19: the binding's line 16, and `eval_ledger.py:1789`]** |
| The model's own words in the events file | They go in. Copies of screens and page sources stay as file references |
| How the run card's agent, model and platform reach the evals | Way (b) of §10.21: the report stage copies the card's fields into `verdict.json` and falls back to `author-meta.json`. The eval binding and the old runs stay as they are |
| Who writes the run card on the skill path | The intake helper, with the agent and the model passed in. It is designed in the first spec and built when the helpers next change |
| Who owns the reason lists | The pipeline owns them, as tags. The failure list, the notes and the labels stay the owner's |
| The account's API usage limit | Not yet raised or confirmed. The owner does it before any live run, the arm-C pilot included |
| The stage runner's spec | Its own spec, in a later thread, behind ADR 0021's hold |
| The probe's provider and its data terms | Not asked. The owner names the provider at run time, when track A's probe starts |

**What stays open after this gate.** T4, T7-c and T8-e have no pick. T9-d and the provider are decided later, as the rows above say. The first spec lists all five as open and builds on none of them.

**Asked again at the foundation's close, 2026-12-19 (`AP98` of [the tasks](../sdd/plans/ldatm-author-port.tasks.md)).** Asked by id whether the report stage should run on the app's ended runs, after a probe on a copy, the owner answered **"Not now" for T9-d**. No probe is made and the report stage is not run on those runs; T9-d stays open. Asked the same day about the account's usage limit (T0, `AP07`), the owner answered "Raised".

**Next.** `sdd-spec` writes the foundation's spec at `docs/sdd/specs/ldatm-author-port.spec.md`, with its ADRs, plan and tasks. Implementation starts only after the owner accepts them.

**After the gate, the same day: the risk round and the drafts.** Before the spec's criteria were written, three blind lenses scored the foundation's design, and the owner answered each priced mitigation by choosing an option. The whole record is in [the risk report](../architecture/risk/mobile-test-automation/ldatm-author-port-risk-report.md), §6.

| Question put to the owner | The owner's answer | What it does to the spec |
|---|---|---|
| The port's shape | "Widen it, mark it draft" | Three ways to start a segment, a pause kind, a token in two parts. The port is a draft until the Claude code passes the conformance suite |
| A blocked exit check | "Derive it, change no file" | The stage row and the exit code carry a block. No file in the run folder is rewritten |
| The evals' version id | "Card pins it, eval thread decides" | The run card records the commit. The binding isn't touched, and the gap goes to the eval thread |
| The small fixes | Three of four: "Classify by SDK error code", "Redact and label apart", "Resume, codes, readers" | Each is in the spec |
| The same small fixes | "One story, both loops" was left unticked | Out of the spec. Two drivers exist until track A, and that risk is accepted at 6 |

The drafts are [the spec](../sdd/specs/ldatm-author-port.spec.md), [ADR 0027](../architecture/adrs/application/mobile-test-automation/0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md), [ADR 0028](../architecture/adrs/application/mobile-test-automation/0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md), [ADR 0029](../architecture/adrs/application/mobile-test-automation/0029-check-each-stage-in-and-out-from-one-contract-table.md), [the plan](../sdd/plans/ldatm-author-port.plan.md), [the tasks](../sdd/plans/ldatm-author-port.tasks.md) and [the scripted loop's policy table](../sdd/plans/ldatm-author-port.permission-policy.md). At drafting none was accepted: the spec had nine drafting questions for the owner (`CQ-AP1` to `CQ-AP9`), the ADRs were Proposed, and the policy table was not approved.

**Accepted, the same day.** Asked "Do you accept the foundation's spec, plan, tasks and ADRs 0027, 0028 and 0029?", the owner answered "Accept all". The spec is SPEC-OK, the plan PLAN-OK and the tasks TASKS-OK. ADR 0027, ADR 0028 and ADR 0029 read Accepted, and ADR 0021 and ADR 0026 each carry a dated note that links to ADR 0028. The nine drafting questions stand as drafted: they were named beside the question, with `CQ-AP5` pointed out, and the owner changed none. The policy table wasn't part of the question and stays not approved. Also still the owner's: the CI workflow and the binding's test gate, one eval version, and the usage limit. Implementation is its own thread, and it starts at the task list's wave 1.


## Sources

- LangGraph interrupts (JavaScript): <https://docs.langchain.com/oss/javascript/langgraph/interrupts>, read 2026-12-19, for resume by `Command`, the re-run of a node from its start, and the need for a checkpointer.
- LangGraph human-in-the-loop (JavaScript): <https://docs.langchain.com/oss/javascript/langgraph/add-human-in-the-loop>.
- Claude Agent SDK docs mirror: `docs/reference/claude-agent-sdk/quickstart.md`, `claude-code-env-vars.md`.
- AG-UI events and concepts: <https://docs.ag-ui.com/concepts/events>, <https://docs.ag-ui.com/concepts>, read 2026-12-19, for the event names, the interrupt outcome on `RUN_FINISHED`, and the transport-agnostic design (SSE, WebSocket, webhooks).
- LangGraph's SQLite checkpointer for TypeScript: <https://reference.langchain.com/javascript/langchain-langgraph-checkpoint-sqlite/SqliteSaver> (read 2026-12-19 through a web search)
- LangGraph persistence, checkpointers and stores (JavaScript): <https://docs.langchain.com/oss/javascript/langgraph/persistence>, <https://docs.langchain.com/oss/javascript/langgraph/add-memory> (read 2026-12-19 through a web search)
- LangSmith tracing with LangGraph and how to switch it off: <https://docs.langchain.com/langsmith/trace-with-langgraph>, <https://docs.langchain.com/langsmith/serverless-environments> (read 2026-12-19 through a web search)
- npm registry entries for `@langchain/langgraph`, `@langchain/core`, `@langchain/langgraph-checkpoint-sqlite` and `better-sqlite3` (read 2026-12-19 with `npm view`)
- LangGraph's checkpoint base class and its validation package (JavaScript): <https://reference.langchain.com/javascript/langchain-langgraph-checkpoint/base/BaseCheckpointSaver>, <https://www.npmjs.com/package/@langchain/langgraph-checkpoint> (read 2026-12-19 through a web search and `npm view`)
- Language trends for agent work: GitHub Octoverse <https://github.blog/news-insights/octoverse/octoverse-a-new-developer-joins-github-every-second-as-ai-leads-typescript-to-1/>, <https://www.techrepublic.com/article/news-github-octoverse-2026-typescript-rust/>; views on TypeScript against Python for agents <https://blaxel.ai/blog/typescript-vs-python-ai-agents>, <https://ai.engineer/talks/a-song-of-types-and-agents> (read 2026-12-19 through a web search)
- Rust for agent work: <https://www.infoq.com/news/2025/06/codex-cli-rust-native-rewrite>, <https://agent-axiom.github.io/agent-arch/en/appendix/rust-agent-platforms/>, <https://encore.dev/articles/best-rust-framework-for-building-ai-agents> (read 2026-12-19 through a web search)
- CopilotKit: LangGraph TypeScript human-in-the-loop <https://docs.copilotkit.ai/langgraph-typescript/human-in-the-loop>, the interrupt hook <https://docs.copilotkit.ai/reference/v1/hooks/useLangGraphInterrupt>, telemetry <https://docs.copilotkit.ai/telemetry>, the project <https://github.com/CopilotKit/CopilotKit> (read 2026-12-19 through a web search)
- Libraries comparable to CopilotKit (research agent's survey, 2026-12-19): <https://docs.langchain.com/oss/javascript/langgraph/streaming>, <https://docs.langchain.com/oss/javascript/migrate/react-v2>, <https://docs.ag-ui.com/concepts/events>, <https://www.assistant-ui.com/docs/runtimes/langgraph/interrupts>, <https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol>, <https://deepchat.dev/docs/connect>; versions and licences from the npm registry
- Showing a live simulator (2026-12-19): <https://appium.github.io/appium-xcuitest-driver/10.28/guides/mjpeg>, <https://github.com/EvanBacon/serve-sim>, <https://www.npmjs.com/package/android-emulator-webrtc>, <https://raw.githubusercontent.com/appium/appium-uiautomator2-driver/HEAD/docs/mjpeg.md>; local probes of ports 9100 and 8100 and the installed driver's source
- Android live screen (2026-12-19): <https://github.com/NetrisTV/ws-scrcpy>, <https://discuss.appium.io/t/does-appium-uiautomator2-mjpeg-server-always-start-on-port-7810/33317>, <https://raw.githubusercontent.com/appium/appium-uiautomator2-driver/master/README.md>, <https://source.android.com/docs/devices/cuttlefish/webrtc>
- Tracing in `agenticframework`, read 2026-12-19 for §10.17 (a research agent's reading, with the cited lines checked): `services/governance/black_box.py`, `phase_logger.py`, `hash_chain.py`, `carrier_gate.py`, `agent_facts_registry.py`, `agent_facts_gcs_registry.py`, `black_box_publisher.py`; `trust/models.py`, `trust/signature.py`; `middleware/sidecars/black_box_to_telemetry.py`; `middleware/ports/telemetry_exporter.py`; `services/eval_capture.py`; `meta/judge.py`; `scripts/harvest_tool_failures.py`; `orchestration/react_loop.py`.
- For §10.17, in the subjects workspace: the eval binding, and field names and counts from the run folders (no values). The cost of a trace row was timed on this Mac with a throwaway script.
- For §10.18, read 2026-12-19: `.claude/skills/arch-decide/SKILL.md` and its ADR template, `.claude/skills/arch-validate/SKILL.md`, the style decision's fitness-function section, ADR 0021's Compliance section, `tooling/ldatm-app/test/options.test.ts`, `.github/workflows/ldatm-selftests.yml` and `.sdd/binding.toml`.
- For §10.19, read 2026-12-19: `_ldatm/schema_check.py` and its three schemas, `tooling/ldatm-app/src/gate.ts`, `runner.ts`, the entry and exit code of `intake_form.py`, `resolve_studio.py`, `author_observe_act.py`, `author_stamp.py`, `replay_runtime.py` and `report_build.py`, and the lifecycle skill's stage table. One timing probe of the schema check on this Mac.
- For §10.20, read 2026-12-19: all seven `arch-*` skills and their reference files (`laws.md`, `research-2026.md`, `intersections-checklist.md`, the ADR template, the characteristics catalog, `risk-storming.md`), and the worksheet's sections on reliability, reproducibility and evolvability. Line counts of the app and the helpers, and the app's `package.json`.
- For §10.21, read 2026-12-19: the lifecycle skill's stage table, `gate.ts`, `meta.ts`, `intake-runs.ts`, `build_viewer.py`, `report_build.py`, the intake schema, and the eval family's `eval-analyze/SKILL.md`, `oc_build_form.py`, `reading/profile_ldatm.py` and `eval_ledger.py` under `tooling/eval-skills-bundle/`. In the subjects workspace: the eval binding, the three sets' sample files and the row counts of their notes files, and file names, counts and four fields from the run folders (`author-meta.json:status`, `intake.json:target.platform`, and the verdict's agent and model).
