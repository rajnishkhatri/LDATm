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
status: Stage-1 gate open. The owner said "let's take what is applicable here" (2026-12-19); §10.1 scopes the learnings to the recommended bundle. The explicit pick of track ids is pending.
---

# SDD Stage 1 — Brainstorm: a model-neutral Author behind ports and adapters, and where LangGraph fits

**Stage:** SDD Stage 1 (brainstorm)
**Target:** `mobile-test-automation` · the LDATm MVP pipeline and the Author app (`tooling/ldatm-app/`)
**Binding:** `.sdd/binding.toml`: constitution `.cursor/rules/architecture-principles.mdc`; `check_gate = python3 tooling/skill-sync/skill_sync.py check`; `test_gate = <none>`
**Inputs:** the Author app source, ADRs 0003, 0021 and 0026, the [port brainstorm](mobile-test-automation-ldatm-agent-sdk-port-brainstorm.md), the `arch-*` skills and the programme's [characteristics worksheet](../architecture/worksheets/mobile-test-automation/characteristics-worksheet.md) and [style decision](../architecture/worksheets/mobile-test-automation/style-decision.md), the seven `sdp-resilience` cards, the SDK docs mirror, the 351 run folders under `~/Documents/LDATm-subjects/runs/`, and the LangGraph interrupt docs (read 2026-12-19).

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
  run(segment: SegmentInput): Promise<SegmentOutcome>;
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
| H3 | Safe **because** the caps are runner code. | **partly refuted** | Only the wall-clock cap is runner code. The turn and spend caps are SDK options, and the spend figure is the SDK's (`options.ts:232`, `runner.ts:336`). Each adapter has to report usage, and a loop of our own has to estimate spend. |
| H4 | Safe **because** the closed tool set holds for every adapter. | **partly validated** | The dispatcher refuses unknown names (`tools.ts:173`). Which tools a segment may call is set in SDK options (`options.ts:196`, `:213`) and has to move into the dispatcher. |
| H5 | Safe **because** the pause state is file-based. | **partly validated** | The helper owns `pause-state.json` (`runner.ts:449`), but the SDK session and deferred call are stored in it (`runner.ts:503-509`). It needs an opaque, adapter-owned token. |
| H6 | The run viewer keeps working. | **refuted as things stand** | `build_viewer.py` reads the SDK transcript, whose shapes are undocumented (`build_viewer.py:10`, `:25`). It needs `TraceSink` and a second reader. |
| H7 | The results stay comparable. | **validated (rule)** | Arms are grouped per agent and model and never pooled (ADR 0021 Consequences, and the owner's standing rule that the agent and model are chosen at run time). A new adapter is a new arm label. |
| H8 | LangGraph's pause fits the ask and read flow. | **needs-probe** | Resume re-runs the node **[docs]**. The read segment (`runner.ts:771-793`) hasn't been mapped to it. |
| H9 | A non-Claude model can do the Author job through our loop and prompt. | **needs-probe** | Grok authors on the skill path today (178 runs), but never with the app's prompt and tools. Its outcomes there are in the batch summaries, outside Git. |
| H10 | SSE works in the browsers the pages open in: the Cursor and Claude in-app browsers, and the OS browser fallback. | **needs-probe** | Polling works there today (`viewer.src.html:428-441`). SSE in those browsers hasn't been tried. |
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

## 10. The gate: the owner picks

Each track is a separate question. A bare "yes" doesn't pick anything.

- **T0, do regardless:** **T0-a** D0, stop cleanly on the usage limit, and confirm the account's limit before live runs. *(recommended)*
- **T1, the port (Q-A):** **T1-a** D1 first, the port and the Claude SDK adapter with F1, no behaviour change *(recommended)*; **T1-b** skip the port and build a second loop beside the first; **T1-c** defer.
- **T2, the first non-Claude adapter (Q-B), after T1-a:** **T2-a** a loop of our own (D2); **T2-b** a LangGraph agent graph (D4); **T2-c** probe both on one test in fixture mode before choosing *(recommended)*; **T2-d** another vendor's agent SDK. The provider is the owner's choice at run time, not part of this pick.
- **T3, the stage runner (Q-C):** **T3-a** plain TypeScript now (lifts ADR 0021's pilot gate); **T3-b** LangGraph outer graph now (lifts the gate); **T3-c** after the arm-C pilot, as ADR 0021 says *(recommended)*.
- **T4, intake-to-author policy (Q-D):** **T4-a** show the stated intent on the form; **T4-b** reuse an earlier answer; **T4-c** neither for now *(recommended: neither is about model choice)*.
- **T5, the tool seam:** **T5-a** D3 now; **T5-b** later, after T2 *(recommended)*.
- **T6, the UI (D7):** **T6-a** design the run-event schema now as the UI's contract (UI-0, AG-UI-mappable, no UI build) *(recommended)*; **T6-b** also build one origin for the pages now (UI-2, lifts the pilot gate for UI work); **T6-c** the full UI with commands now (needs T3, lifts the gate); **T6-d** defer the UI.
- **Process:** run `arch-risk` on the chosen port design before `sdd-spec` writes its ACs.

**Recommended bundle:** T0-a, T1-a, T2-c, T3-c, T4-c, T5-b, T6-a. On the owner's pick, advance to `sdd-spec` with the chosen tracks and hypotheses H1 to H9.

### 10.1 What applies to the current scope

The owner, 2026-12-19: "let's take what is applicable here, in our current ask." Read against the recommended bundle, the current scope is: D0 (the usage-limit stop), D1 (the port, with the Claude SDK adapter behind it), and a fixture-mode probe of D2 against D4. Fixture mode has no device. The stage runner (T3) and the shared tool server (T5) wait.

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
| A normalized trace | Connascence; H6 | T2-c | `TraceSink` arrives with the first non-Claude adapter. The Claude adapter keeps the SDK transcript until then |

**Waits, with what brings it back:**

| Learning | Source | Comes back when |
|---|---|---|
| Keyed, recorded device effects ("assume every tool call can run twice") | C9 | A non-Claude adapter runs on a device, or the stage runner (T3) is built. T1-a leaves the Decorator seam on `ToolDispatcher` for it |
| Batch stop on a usage-limit or auth fault, per provider × model × credential | C1 | T3. Until then, D0's stop reason, plus the standing "three failures of one step stop the slice" rule |
| One device permit; a paused run releases it | C8 | T3, or any fan-out |
| Zero duplicated device runs on resume | Worksheet §5.4 | T3, or D4 on a device |
| A central coordinator that holds no policy | ADR 0003 | T3 |
| The State pattern for the stage runner | §4.3 | T3 |
| One tool seam for every host | D3 | T5-a |
| Intake-to-author policy changes | ADR 0026 | T4-a or T4-b |
| SSE live updates; one origin for the forms (Strangler Fig); commands from the page; CQRS endpoints | D7 (UI-1 to UI-3) | T6-b or T6-c, after the pilot review; UI-3 after T3 |


## Sources

- LangGraph interrupts (JavaScript): <https://docs.langchain.com/oss/javascript/langgraph/interrupts>, read 2026-12-19, for resume by `Command`, the re-run of a node from its start, and the need for a checkpointer.
- LangGraph human-in-the-loop (JavaScript): <https://docs.langchain.com/oss/javascript/langgraph/add-human-in-the-loop>.
- Claude Agent SDK docs mirror: `docs/reference/claude-agent-sdk/quickstart.md`, `claude-code-env-vars.md`.
- AG-UI events and concepts: <https://docs.ag-ui.com/concepts/events>, <https://docs.ag-ui.com/concepts>, read 2026-12-19, for the event names, the interrupt outcome on `RUN_FINISHED`, and the transport-agnostic design (SSE, WebSocket, webhooks).
