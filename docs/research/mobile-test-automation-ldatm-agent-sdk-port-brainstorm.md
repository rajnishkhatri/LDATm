---
type: analysis
title: 'SDD Stage 1 — Brainstorm: porting the ldatm-* pipeline to its own agent loop and UI on the Claude Agent SDK'
description: >-
  Stage-1 brainstorm for moving the LDATm Phase-1 pipeline off coding-agent
  hosts (Cursor, Claude Code) into a standalone app with its own agent loop
  and web UI, using the Claude Agent SDK. The premise audit re-poses the
  problem: four of five stages make no model calls, the agent of record is
  Cursor with grok-4.7, and the SDK runs Claude models only.
tags: [mobile-test-automation, sdd-brainstorm, ldatm-skills, agent-sdk, hitl, appium]
date: 2026-12-06
status: Stage-1 gate closed 2026-12-07 — recommended bundle picked (§9); advanced to sdd-spec
---

# SDD Stage 1 — Brainstorm: `ldatm-*` on its own agent loop and UI (Claude Agent SDK)

**Stage:** SDD Stage 1 (brainstorm / ideation)
**Target:** `mobile-test-automation` · Phase-1 `ldatm-*` pipeline
**Binding:** `.sdd/binding.toml`: constitution `.cursor/rules/architecture-principles.mdc`; `check_gate = python3 tooling/skill-sync/skill_sync.py check`; `test_gate = <none>`
**Inputs:** the six skills under [`tooling/ldatm-skills-bundle/`](../../tooling/ldatm-skills-bundle/), the `_ldatm/` helpers, `.ldatm/binding.toml`, run folders under `~/Documents/LDATm-subjects/runs/`, the eval binding `~/Documents/LDATm-subjects/.eval/binding.toml`, and the Agent SDK docs (`code.claude.com/docs/en/agent-sdk/`: overview, skills, permissions, user-input, custom-tools, hooks, hosting, cost-tracking), read 2026-12-06.

> Honesty tags: **[verified]** checked against this repository or its docs; **[probed 2026-12-06]** a read-only command run today; **[docs]** stated in the Agent SDK documentation read today; **[estimate]** a judgement, not a measurement; **[needs-probe]** cannot be settled without a measurement or the owner's input.

---

## 1. The problem as posed, and the corrected framing

**As posed:** "Port the ldatm pipeline, which runs as skills on Claude Code or Cursor, to an independent agent loop with its own frontend UI, using the Claude Agent SDK."

**Corrected framing (from §2):** the pipeline is mostly not an agent loop. Intake, resolve, replay and report are deterministic Python helpers that make no model calls. The model is needed in **one stage, Author**, and today it also does the routing work that the lifecycle table already specifies as a state machine. The agent of record for Author is **Cursor running grok-4.7**, and the Agent SDK runs **Claude models only**. So the real questions are:

1. Should the new app put an agent in charge of the **whole pipeline** (as the skills do today) or run a **deterministic pipeline that calls an agent only for Author**?
2. Is a **Claude-only Author** in the app acceptable next to the owner's standing rule that the agent and model are chosen at runtime? If not, is the Agent SDK the right loop?
3. Which **tool seam** should the agent use: the existing CLIs, in-process SDK tools, or one MCP server that every host shares?
4. What **UI shell** should be used: grow the existing loopback pages, or build a separate frontend stack?

The directions in §4 cover this corrected space. The owner confirms or rejects the re-pose at the gate (§7).

## 2. Premise audit

| # | Premise (load-bearing) | Status | Evidence |
|---|---|---|---|
| P1 | "The pipeline runs on Claude Code / Cursor." | **verified, but skewed** | 269 `author-meta.json` files: 179 `cursor` + grok-4.7, 1 `cursor` + gemini-4-carbon, **4** `claude` (3 opus-4-8, 1 sonnet-5), 85 helper-written with no agent **[probed 2026-12-06]**. The eval binding pins `agent = "cursor"`, `model = "grok-4.7"` as the agent under test (`LDATm-subjects/.eval/binding.toml` `[pin]`). In practice, "the pipeline" means Cursor with Grok. |
| P2 | "Porting the pipeline means porting an agent loop." | **refuted** | Intake, resolve, replay and report are deterministic, with no model calls: resolve has "zero LLM calls per tap" ([resolve SKILL.md:9](../../tooling/ldatm-skills-bundle/ldatm-resolve/SKILL.md)), replay has "Zero model calls" ([replay SKILL.md:21-22](../../tooling/ldatm-skills-bundle/ldatm-replay/SKILL.md)), and report is a "pure read-model projection" ([report SKILL.md:16-20](../../tooling/ldatm-skills-bundle/ldatm-report/SKILL.md)). The `_ldatm/` helpers import no model client; their only `model` matches are metadata fields **[probed 2026-12-06]**. The router is already specified as an artifact-presence state machine ([lifecycle SKILL.md:29-40](../../tooling/ldatm-skills-bundle/ldatm-lifecycle/SKILL.md)). Deterministic batch orchestration already exists as one-off scripts with hard-coded paths (`runs/_batch_glance.py`, `runs/batch-*/provision_batch.py`, `replay_batch.py`, `measure_batch.py`) **[probed 2026-12-06]**. |
| P3 | "The Agent SDK can run the existing skills." | **verified, with two gaps** | Skills load from `<cwd>/.claude/skills/` with `setting_sources=["project"]` and are dispatched as `/<name>` **[docs: skills]**. Gap 1: on a host without an internal browser, intake falls back to `--open-os-browser` ([intake SKILL.md:62-63](../../tooling/ldatm-skills-bundle/ldatm-intake/SKILL.md)), but **resolve has no headless branch**; it names only Cursor `browser_navigate` and Claude Desktop `preview_start` ([resolve SKILL.md:42-47](../../tooling/ldatm-skills-bundle/ldatm-resolve/SKILL.md)). Gap 2: the human-approval waits are Bash calls (`wait --timeout 900`, [intake SKILL.md:70](../../tooling/ldatm-skills-bundle/ldatm-intake/SKILL.md); `--timeout 1800`, [resolve SKILL.md:50](../../tooling/ldatm-skills-bundle/ldatm-resolve/SKILL.md)). Both are longer than the Claude Code Bash tool's 10-minute foreground limit **[verified: Claude Code Bash tool contract]**. |
| P4 | "The SDK provides the frontend." | **refuted** | The SDK is a library that spawns a `claude` CLI subprocess over stdio. It has no UI. It provides a message stream, a `can_use_tool` callback, `AskUserQuestion` and hooks that a UI can wire into **[docs: hosting, user-input]**. The repo already has UI pieces: the Glance form (`intake_form.py serve`, loopback with a CSRF token), the resolve screen mirror (`resolve_studio.py serve`), `verdict.html`, and the batch Glance (`runs/_batch_glance.py`). |
| P5 | "Billing and sign-in stay as they are." | **needs-probe** | The SDK docs say products built on it must use API-key authentication (or Bedrock, Vertex, Foundry) rather than claude.ai login, "unless previously approved" **[docs: overview]**. Today's Author spend runs through Cursor. The app moves Author spend to API billing at up to `$25` per test (the eval binding's `runner_cost`). Which plan the owner uses is unknown here. |
| P6 | "The model can still be chosen at runtime." | **refuted for non-Claude models** | The SDK picks among Claude models (direct API, Bedrock, Vertex, Foundry). It does not run Grok or Gemini **[docs: overview, hosting]**. The owner's standing rule (2026-11-19) is that the agent and model are chosen at runtime, never pinned, and that a capability only one agent has is dropped or deferred rather than pinned. |
| P7 | "Porting leaves the eval loop intact." | **refuted** | The eval binding pins the agent and model, lists `prompt_files = ["tooling/ldatm-skills-bundle/ldatm-*/*", …]`, and names the failure list's agent under test as Cursor with grok-4.7. A new harness, a new model and new tool descriptions together make a new agent under test. Recounts against current rows (DR-1) would compare unlike things unless the arms are matched (§4, measurement gate). |
| P8 | "The Author helpers the port would reuse are sound." | **refuted (open defect)** | `AppiumTransport.perform` sends the tap and the key presses as two input sources in **one** W3C actions request, so the key presses tick alongside the tap instead of after it ([author_observe_act.py:1066-1095](../../tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py)). The runbook records that typed text never lands and calls the fix "a separate task" ([ldatm-login-profile.md:124-128](../runbooks/ldatm-login-profile.md)). Replay types with `element.send_keys` and is unaffected ([author_stamp.py:545-547](../../tooling/ldatm-skills-bundle/_ldatm/author_stamp.py)). |
| P9 | "The `$25` stop-loss is enforced today." | **refuted** | `stop_loss_usd` is defaulted, rendered and carried by `intake_form.py` (lines 310, 494, 553, 645) and is read nowhere else **[probed 2026-12-06]**. The helper enforces only time and attempts (3 failed acts, 8 minutes per step, `stop_loss_minutes`; [author SKILL.md:220-231](../../tooling/ldatm-skills-bundle/ldatm-author/SKILL.md)). Cursor reports no per-run usage ([telemetry feasibility §7](mobile-test-automation-ldatm-usage-telemetry-feasibility.md)). |

**Consequences:** P2 and P4 re-pose the problem as stated in §1. P6 and P7 make model choice and the eval baseline gate-level decisions, not implementation details. P8 is an open defect in the stage every direction reuses, so closing it is **D0** and comes before any measurement. P9 is an opening: the SDK's `max_budget_usd` makes the dollar stop-loss enforceable for Claude runs.

### Where each pipeline concern lands in the SDK

| Concern | Today (skills on a coding agent) | Agent SDK feature | Gap or caveat |
|---|---|---|---|
| Stage routing | Model reads the lifecycle table | — (belongs in app code) | Routing deterministic work through the model costs tokens. |
| Human approval (Glance, resolve) | Bash `wait` blocks a tool call | Orchestrator waits outside the loop. `can_use_tool` and `AskUserQuestion` are for in-loop questions. A `PreToolUse` hook can return `defer` so a long wait ends the turn and the session resumes later **[docs: user-input, hooks]** | `AskUserQuestion` is multiple-choice only (1–4 questions, 2–4 options). The Glance form stays custom HTML. |
| Author tools | Bash running `author_observe_act.py` and `author_stamp.py` | In-process tools (`@tool` + `create_sdk_mcp_server`) or a standalone MCP server; `tools=[]` removes every built-in **[docs: custom-tools]** | Python in-process tools cannot return `structuredContent`; a standalone server can **[docs]**. The `always_ask` permission policy is TypeScript-only **[docs]**. |
| Secrets | Prose rule plus `--text-env KEY` | No `Read` or `Bash` for the agent; deny rules; `PreToolUse` hooks | The secret is already read inside the helper process ([author SKILL.md:57-59](../../tooling/ldatm-skills-bundle/ldatm-author/SKILL.md)). |
| Stop-loss | Minutes only (helper) | `max_budget_usd`, `max_turns` **[docs: cost-tracking, hosting]** | Cost is a client-side estimate, not billing data **[docs]**. |
| Live progress | Chat transcript in the IDE | Message stream; `PostToolUse` hook (Python has `PreToolUse`, `PostToolUse`, `PostToolUseFailure`, `Stop`, `SubagentStart/Stop`, `PreCompact`, `PermissionRequest`, `Notification`) **[docs: hooks]** | `SessionStart/End`, `PostToolBatch` and several others are TypeScript-only. |
| Ambient context | IDE's own `CLAUDE.md`, `AGENTS.md`, memory | `setting_sources=[]`, `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`, per-run `cwd` **[docs: hosting]** | Auto memory loads regardless of `setting_sources` unless it is switched off **[docs]**. |

## 3. Standing rules the directions are checked against

The workspace constitution lists principles (SOLID, coupling and cohesion, trade-off analysis) but no numbered invariants. The rules below are the ones in force for this pipeline.

- **R1 Governance boundary:** only open-source or synthetic subjects in `subjects_root`; no APP-1 data goes to a model before gate 1; no run artifacts in Git ([AGENTS.md](../../AGENTS.md); [lifecycle SKILL.md:23-27](../../tooling/ldatm-skills-bundle/ldatm-lifecycle/SKILL.md)).
- **R2 Human-approval integrity:** only the human approves the Glance gate ([lifecycle SKILL.md:61-63](../../tooling/ldatm-skills-bundle/ldatm-lifecycle/SKILL.md); [intake SKILL.md:21-24](../../tooling/ldatm-skills-bundle/ldatm-intake/SKILL.md)).
- **R3 Secret isolation:** `.env` stays in `subjects_root` at mode `0600`; no secret goes on argv or into chat ([intake SKILL.md:25-27](../../tooling/ldatm-skills-bundle/ldatm-intake/SKILL.md)).
- **R4 Replay and report make no model calls, and a PASS must be earned** ([replay SKILL.md:21-34](../../tooling/ldatm-skills-bundle/ldatm-replay/SKILL.md)).
- **R5 Single writer:** helpers write the script and the measurement fields; the model never types them ([author SKILL.md:71-86](../../tooling/ldatm-skills-bundle/ldatm-author/SKILL.md)). The architectural precedent is [ADR 0014](../architecture/adrs/application/mobile-test-automation/0014-confine-the-llm-to-proposing-in-ash-capture.md) (Accepted): the LLM only proposes.
- **R6 Agent-neutral skills:** skill bodies stay neutral across coding agents and take host specifics from the binding ([pipeline-skills spec:38](../sdd/specs/ldatm-pipeline-skills.spec.md)).
- **R7 Owner rule (2026-11-19):** no pinned agent or model; results are recorded per agent and model and never pooled.

## 4. Directions

### D0 — Fix the Author `type` gesture (blocking, do regardless)

`perform` should tap, settle, and then type with `element.send_keys` on the committed candidate, which is what replay already does. Sending the two input sources as separate requests in order also works. Every direction below reuses observe/act. Measured on a test that types text (log-in, post title), a port would otherwise blame the harness for this defect. **Cost:** small, inside one helper; no ADR. **Stresses:** none.

### High-probability directions (follow existing repo patterns)

**D1 — Thin SDK host for the unchanged skills ("lift and shift").**
*Pattern:* the skills' headless fallback ([intake SKILL.md:62-63](../../tooling/ldatm-skills-bundle/ldatm-intake/SKILL.md)) and SDK skill loading from `.claude/skills/`.
*Shape:* a Python service holds a `ClaudeSDKClient(cwd=<LDATm>, setting_sources=["project"], skills=[the six ldatm-*], allowed_tools=[scoped Bash rules for the helpers])`, sends `/ldatm-lifecycle …`, and streams the transcript to a page. The Glance form opens in a tab.
*Trade-offs:* least code, and one set of prose for Cursor and the app. But:
(a) resolve is unreachable (no headless branch, P3);
(b) the approval waits sit inside Bash calls past the 10-minute limit, so they need background-and-poll turns;
(c) the model still routes deterministic stages;
(d) the dollar stop-loss stays prose;
(e) the "UI" is a chat transcript, not a pipeline view.
*What breaks if chosen:* resolve and long approvals, until the skill prose grows a third host branch, which is the class of drift D3 removes.
*Stresses:* R7 (Claude-only inside the app; the Cursor path stays intact).

**D2 — Deterministic pipeline app, with an agent loop for Author only (lead candidate).**
*Pattern:* the lifecycle state table ([lifecycle SKILL.md:29-40](../../tooling/ldatm-skills-bundle/ldatm-lifecycle/SKILL.md)) becomes code; the one-off batch orchestrators (`_batch_glance.py`, `replay_batch.py`) become a first-class runner; the LLM only proposes (ADR 0014); the stamp is the only writer (Seam A).
*Shape:*
- The orchestrator (Python, same language as `_ldatm/`) runs preflight, serves the Glance form (existing `intake_form.py serve`, embedded in the app), waits outside any tool call, then runs provision, optional resolve (existing studio, embedded), **Author agent**, replay (the authored script under `appium_python`), and `report_build.py`.
- The Author agent is a `ClaudeSDKClient` whose only tools are the ldatm tools (observe, act, plan, stamp, lint, finalize), set by `tools=[]` plus `mcp_servers`.
- It runs in `permission_mode="dontAsk"` with `allowed_tools` limited to `mcp__ldatm__*`, so every other call is denied.
- `max_budget_usd = policies.stop_loss_usd`, plus `max_turns`. The model comes from intake (Claude family).
- `cwd` is the run folder, `setting_sources=[]` (or `["project"]` scoped to `ldatm-author` only), and `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`.
- A `PostToolUse` hook and the message stream drive live progress in the UI (step *i* of *N*, rung committed, estimated spend).
*Trade-offs:* no tokens on four of five stages; approval waits never sit inside a tool call; R3 and R5 hold by structure, not by prose; the `$25` stop-loss becomes enforceable for Claude runs (P9); batches become a first-class feature. Costs: the Author instructions now exist in two forms (skill prose for Cursor, tool descriptions and system prompt for the app) unless D3 shares them. The eval's `prompt_files` must grow to include the app's prompt and tool descriptions.
*What breaks if chosen:* the eval baseline (P7) until matched arms are run; the agent of record changes for app-hosted runs; `finalize --agent` takes only `cursor|claude` ([author SKILL.md:71](../../tooling/ldatm-skills-bundle/ldatm-author/SKILL.md)), so a new host value is needed.
*Stresses:* R6 and R7. **Ask-first:** new service, new dependency (`claude-agent-sdk`), new abstraction (the orchestrator). Needs an ADR at spec time.

**D3 — One tool seam for every host: `_ldatm` as an MCP server (class over instance).**
*Pattern:* the ADR 0018 rev-1 draft's "single Python package + `MCP` + `SKILL.md`" and "identical … `FastMCP` tools" across phases ([adr-0018-rev1-draft.md:42, 63](mobile-test-automation-adr-0018-rev1-draft.md)).
*The defect class it closes:* host-specific branches in prose and config. These show up three times: intake ([SKILL.md:49-63](../../tooling/ldatm-skills-bundle/ldatm-intake/SKILL.md)), resolve ([SKILL.md:42-47](../../tooling/ldatm-skills-bundle/ldatm-resolve/SKILL.md)) and `.claude/launch.json`. `intake_form.py:1055, 1074` also checks the `.claude/skills` and `.cursor/skills` layouts. A fourth host (the app) would add a fourth branch.
*Shape:* a standalone stdio MCP server exposes observe, act, plan, stamp, lint and finalize with typed schemas (no secret can go on argv), plus read-only preflight, provision-status and report tools. The skills say "call `observe`" instead of giving a shell line. Cursor, Claude Code and the D2 app (via `mcp_servers`) share it. An architecture check fails if a skill names a host tool (`browser_navigate`, `preview_start`) or a raw helper argv.
*Trade-offs:* keeps R6 and R7, because Cursor with Grok runs the same contract; a standalone server can return `structuredContent`. Costs: a new dependency (the `mcp` package); how Cursor handles these tools is **[needs-probe]**; any prompt change is a new eval version.
*Stresses:* R6 positively. **Ask-first:** new dependency. Composes with D2.

### Exploratory directions (different abstraction, integration or architecture)

**D4 — Demand side: resolve steps without the model first.**
*Pattern:* `author_carry.py` (exact carry-forward of a prior green script; no model call on an unchanged test), pinned login profiles, the resolve studio (no model calls per tap), `ladder_index.py`, and lever 3 of the [authoring-intelligence brainstorm:43](mobile-test-automation-authoring-intelligence-brainstorm.md).
*Shape:* before each step reaches the agent, a deterministic matcher commits it when the prose quotes a label that is a unique `id` or `text` candidate in the observe. Carry-forward skips Author entirely on a hash match. The agent handles only the remaining steps, and resolve is the human fallback.
*Signal:* 230 of 269 authoring attempts ended `attempted_and_failed`: 118 `unlocated:`, 85 `no_progress:`, 23 subject-mismatch, 4 other **[probed 2026-12-06]**. The agent fails mostly at locating controls. A matcher saves tokens on easy steps but cannot locate an unlocatable control.
*Gated-on-data:* the share of committed steps whose candidate text equals a quoted prose string **[needs-probe]**. It can be counted from the 39 authored runs' `author-plan.json` and `author-steps.jsonl`.
*What breaks:* a false-positive commit taps the wrong control; replay's earned-PASS rule (R4) catches it, at the cost of one run. Completion claims stay with the model or the human.

**D5 — Under-used signal: the agent's own trace as run evidence.**
*Shape:* for app-hosted Author runs, save the SDK session transcript, per-step usage, `total_cost_usd`, `num_turns`, `model_usage` and the tool-call stream into the run folder. This feeds the eval's `trace_export`, now `"<none>"` and reserved for a later wave. Today, open coding sees the run folder but not why the agent chose candidate `c17`.
*Coverage × quality:* coverage is 100% of app-hosted runs and 0% of Cursor runs (**bias class: host-selection bias**, so the reasoning evidence exists only for one agent). Cost is a client-side estimate, and per-step output tokens are a placeholder **[docs: cost-tracking]**.
*Conflict:* on 2026-11-19 the owner dropped usage tracking that only one agent could provide, and [telemetry feasibility §7](mobile-test-automation-ldatm-usage-telemetry-feasibility.md) sets prerequisites. So D5 is either "record when available, group by agent, never pool" or dropped. That is the owner's call.

**D6 — Own a thin loop behind a model port instead of the Agent SDK (architectural shift).**
*Rationale:* the D2 Author agent needs about six tools and a loop. The SDK brings a `claude` subprocess, built-in tools, `CLAUDE.md` and auto-memory loading, and session files, and most of that must be switched off (D2's options list). A thin loop behind a `ModelPort` with a Claude adapter (Anthropic client SDK Tool Runner or a manual loop) and a Grok adapter keeps **R7**. It also gives the only **clean single-variable toggle**: same model (grok-4.7), new harness.
*Pattern:* [ADR 0001](../architecture/adrs/application/mobile-test-automation/0001-route-every-model-call-through-invoke-models.md) (Accepted, spine): every model call goes through one Invoke Models seam, chosen by configuration.
*Trade-offs:* the app owns context growth, retries and caching; it gives up SDK hooks, permissions and sessions; more code. **Ask-first:** new dependencies (one client per provider). This direction departs from the stated SDK choice, so it is offered only as the answer to Q-B2 at the gate.

### Measurement gate for "is the app at least as good?"

**Confounds** between today's runs and an app run: the model (Grok vs Claude), the harness (Cursor's agent vs the SDK), the prompt (skill prose vs tool descriptions), the tool transport (Bash CLI vs MCP), the helper version (D0), subject and backend state (failure rows F01 and F02 are backend/environment failures), and the app build.

As stated ("port it, then compare with the old batches"), there is **no clean toggle**, so that comparison is rejected. **Matched alternative:** the same test set (an eval set), the same `build.tree_sha256`, the same helper commit after D0, and three arms:
- **A:** Cursor + grok-4.7 + skills (baseline).
- **B:** Claude Code + one Claude model + the same skills (changes the model only).
- **C:** the app + the same Claude model (changes the harness only).

A against B isolates the model; B against C isolates the harness. With D6, add **C′:** the app + grok-4.7. The repo precedent is "Headless certification-rate parity with Phase 1 on the golden set" ([brainstorm:119, 542](mobile-test-automation-brainstorm.md)).

## 5. Hypotheses for the lead (D2), validated

| H | Claim | Evidence | Verdict |
|---|---|---|---|
| H1 | Works **because** only Author needs model judgment. | P2: the four other stages are declared to make no model calls; the helpers import no model client **[probed]**. | **validated** |
| H2 | Works **because** the router is already a state machine over artifacts. | [lifecycle SKILL.md:29-45](../../tooling/ldatm-skills-bundle/ldatm-lifecycle/SKILL.md) gives entry conditions and exit artifacts per stage; the batch scripts already run stages without a model **[probed]**. | **validated** |
| H3 | Safe **because** approval waits leave the model's tool path. | Today's waits are Bash calls of 15 and 30 minutes, past the 10-minute foreground limit (P3). In D2 the orchestrator waits. R2 holds because the model has no tool that can reach the form. | **validated** |
| H4 | Safe **because** removing built-ins confines the model to proposing (R5). | `tools=[]` removes all built-ins **[docs: custom-tools]**; `dontAsk` denies any call not pre-approved **[docs: permissions]**; the stamp stays the only writer ([author SKILL.md:80-81](../../tooling/ldatm-skills-bundle/ldatm-author/SKILL.md)). | **validated** |
| H5 | Safe for secrets **because** tools carry key names, not values (R3). | `act --text-env KEY` reads the value inside the helper process ([author SKILL.md:57-59](../../tooling/ldatm-skills-bundle/ldatm-author/SKILL.md)); with no `Read` or `Bash`, the agent cannot open `.env`. | **validated** |
| H6 | Works **because** the dollar stop-loss becomes enforceable. | `max_budget_usd` exists **[docs: cost-tracking]**; today nothing reads `stop_loss_usd` (P9). The caveat is that the figure is an estimate. | **validated, with caveat** |
| H7 | Safe **because** the Python SDK is enough for a PoC. | `PreToolUse`, `PostToolUse`, `Stop` and `PermissionRequest` exist in Python **[docs: hooks]**. The TypeScript-only features (`always_ask`, in-process `structuredContent`, `SessionStart`) are not needed by D2. | **validated** |
| H8 | "The app can replace the skills and retire the Cursor path." | P1: 179 of 269 Author runs, and the eval's agent under test, are Cursor with Grok. Retiring that path deletes the baseline and breaks R7. | **rejected** |
| H9 | "D2 is cheaper per test than today." | Today's per-test model spend under Cursor is unmeasured (P9); the app's spend is an estimate. | **[needs-probe]**: settled by the arm-C pilot, not assumed. |

## 6. Dependency structure

- **Do regardless (no ADR):**
  - D0, the `type` fix.
  - A new host value for `finalize --agent`, with agent and model recorded per run (the fields already exist).
  - A `subjects_root` allowlist on every path the app accepts (R1). Today R1 is enforced by prose plus helpers that scan `subjects_root` only.
- **Sequenced:**
  - D0 comes before any arm is measured.
  - D2's Author agent can be built and piloted **headless, before any UI work**. Given 230 of 269 failed authoring attempts, a UI on top of an unchanged Author adds no signal, so the UI comes after the arm-C pilot.
  - D5 rides on D2 or D6 output.
  - D4 needs its probe first (about an hour of reading run folders; no calendar wait).
- **Independent and parallel:** D3 (the tool seam) and D2's orchestrator and UI touch different files. D2's Author agent consumes D3 if it is chosen; otherwise it uses in-process tools and moves to D3 later.
- **Capability vs operational goals:** "an app with its own UI" (capability) and "more tests authored per dollar and hour" (operational) share a substrate but are different goals. D2 serves both; D1 serves only the first.
- **Cost axes:**
  - Engineering **[estimate]:** D0 hours; D1 days; D3 about a week; D2 one to two weeks; D6 one to two weeks.
  - Calendar: each matched arm is a device batch, up to 60 minutes per test under the stop-loss, so a 10-test arm can take up to about 10 hours of device time **[estimate]**.
  - Money: arms B and C bill the API, up to `$25` per test (`runner_cost`).

## 7. Human gate: direction picks

The axes are separate, so each question has its own IDs. A bare "yes" does not answer them.

- **Re-pose (P2, P4, P6).** Confirm the corrected framing in §1, or re-pose the problem.
- **Q-A, framing:**
  - **A1** = D2: deterministic app, agent for Author only (recommended).
  - **A2** = D1: thin host for the unchanged skills.
- **Q-B, model choice inside the app:**
  - **B1** = Claude only in the app via the Agent SDK; Cursor with Grok stays a second host through the skills; results grouped by agent (recommended if the SDK choice is firm).
  - **B2** = runtime model choice inside the app, which means D6's own loop, with the SDK not used for the Author loop.
  - **B3** = Claude only, and retire the Cursor path (not recommended; H8).
- **Q-C, tool seam:**
  - **C1** = in-process SDK tools (fastest for a PoC).
  - **C2** = a standalone MCP server shared by all hosts (D3; class-level fix).
  - **C3** = scoped Bash to the existing CLIs.
- **Q-D, UI shell:**
  - **U1** = grow the existing loopback pages into one local Python web app in the orchestrator's process (recommended for the PoC phase).
  - **U2** = a separate frontend stack (TypeScript/React), with the TypeScript SDK.
- **Do-regardless and deferred items:**
  - **D0** now (recommended).
  - **D4** probe now, or defer.
  - **D5**: record-and-group, or drop.

**Recommended bundle:** re-pose confirmed; A1 + B1 + C1 (moving to C2 once the D3 Cursor probe passes) + U1; D0 now; D4 probe now; D5 recorded and grouped, never pooled. Build order: D0, then the headless Author agent piloted as arm C against arms A and B on a matched set, then the orchestrator and UI.

Advance to **sdd-spec** with the picked directions and the validated hypotheses H1–H7.

## 8. Constraints for the spec stage

- **ADR needed (ask-first items):**
  - The app as a new service and the orchestrator as a new abstraction (D2).
  - The `claude-agent-sdk` dependency, and `mcp` if C2 is picked.
  - Any model port (D6).
  - Whether ADR 0001's single model seam ([decision](../architecture/adrs/application/mobile-test-automation/0001-route-every-model-call-through-invoke-models.md)) applies to an app that owns its loop. ADR 0001 governs the spine; the coding-agent pipeline never routed through it.
- **Frozen artifact:** do not edit `tooling/ldatm-authoring-skill/` ([author SKILL.md:18-21](../../tooling/ldatm-skills-bundle/ldatm-author/SKILL.md)).
- **Eval:** a new agent under test needs a new `[pin]` group, or one per host. The app's prompt and tool descriptions join `prompt_files` and `version_files`.
- **Spec weight:** this is a PoC-phase capability, so a light spec under the runbook §6 carve-out fits. Defer production hardening (hosting, `SessionStore`, multi-tenant isolation) to a later stability stage.

## 9. Stage-1 gate outcome (recorded 2026-12-07)

The owner picked **"Recommended bundle"** at the gate. That confirms the re-pose (§1) and picks:

- **A1:** D2, a deterministic pipeline app with an agent loop for Author only.
- **B1:** Claude only inside the app via the Agent SDK. Cursor with grok-4.7 stays a second host through the skills, and results are grouped by agent, never pooled.
- **C1:** in-process SDK tools first, moving to C2 (D3, a shared MCP server) once the Cursor MCP probe passes.
- **U1:** grow the existing loopback pages into one local web app.
- **D0 now; D4 probe now; D5 recorded and grouped, never pooled.**
- **Build order:** D0, then the headless Author agent piloted as arm C against arms A and B on a matched set, then the orchestrator and UI.

**Reopened in the spec's clarify pass:** U1 and H7 assumed a Python app. After the gate, the workspace instructions (`CLAUDE.md`) added the `cas-*` skills, which cover TypeScript Agent SDK apps only. So the app's language is the first clarify question in sdd-spec, not a settled pick.

**Settled 2026-12-07 (clarify):** the owner chose **TypeScript**. The app (pipeline runner, Author agent loop, UI) is a TypeScript app on `@anthropic-ai/claude-agent-sdk`, built with the `cas-*` skills. The `_ldatm/` helpers stay Python and unchanged; the app's tools run their existing CLIs. This replaces D2's "orchestrator (Python)" and H7's Python premise; the Python-only caveats in §2 no longer bind. The Author agent's framing is in [ldatm-author-agent.brief.md](../sdd/specs/ldatm-author-agent.brief.md).

### D4 probe result (run 2026-12-07)

Question: for acts the helper marked `committed`, does the chosen control's label appear in the test prose, so that a deterministic matcher could have picked it without the model? The probe read every `runs/run-*/author-steps.jsonl` (96 runs with act lines) and the prose named by each run's `intake.json`; it is read-only.

| Measure | Count |
|---|---|
| Act lines (tap or type) | 309 |
| Acts the helper marked `committed` | 28 (23 tap, 5 type) |
| Committed control's text or id appears anywhere in the prose (case-insensitive substring; an upper bound) | 11 |
| … and that control's strongest unique rung is `id` or `text` | 8 |
| Committed control's label equals a quoted, backticked or bold prose term | 1 |
| A quoted-term matcher finds exactly one candidate, and it is the agent's pick | **0** |

**Reading:** the prose rarely quotes the exact on-screen label, so a quoted-term matcher would have picked the agent's control **0 times in 28**. The loose upper bound is 8 of 28, and short labels inflate substring matches. The sample is small (28 commits), and the probe does not split prose into steps. **Decision input:** D4's matcher has no measured support, so it stays deferred. Carry-forward and login profiles, which skip the model by hash or pin, are unaffected. Separately, only 28 of 309 act lines were marked committed. The oa61 results already record deadline hits and zero-commit runs ([oa61 results:13, 30, 45](mobile-test-automation-ldatm-oa61-observe-act-results.md)), so this is a known pattern, not a new finding. The spec's arm-C pilot should report commit rate per arm.

Probe script: kept outside the repo (session scratchpad); it can be rewritten from the definitions above.
