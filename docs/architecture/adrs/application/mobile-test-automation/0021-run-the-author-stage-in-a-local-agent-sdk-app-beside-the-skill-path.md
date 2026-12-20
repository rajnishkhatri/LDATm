---
type: architecture
title: ADR 0021 — Run the LDATm Author stage in a local TypeScript Agent SDK app beside the skill path
description: 'Accepted 2026-12-08 by the owner; agent-drafted 2026-12-07 from the ldatm-author-agent plan. Adds a local TypeScript CLI under tooling/ldatm-app/ that runs the Author stage as one Claude Agent SDK loop whose only tools are six handlers, five over the existing Python helper CLIs and one (write_plan) that writes the plan file after a schema check, on open-source subjects only, as a third measured arm beside the Cursor and Claude Code skill paths. Records the new dependency, the package root, and a scope exception to ADR 0001 for LDATm MVP tooling on allowlisted open-source subjects.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, agent-sdk, author]
---

# ADR 0021. Run the LDATm Author stage in a local TypeScript Agent SDK app beside the skill path

## Status

**Accepted — 2026-12-08, by the owner (task AA03 of the [`ldatm-author-agent` tasks](../../../../sdd/plans/ldatm-author-agent.tasks.md)).** Agent-drafted 2026-12-07 from the [`ldatm-author-agent` plan](../../../../sdd/plans/ldatm-author-agent.plan.md) and filed Proposed that day.

- Raised by the plan for the SPEC-OK spec [`ldatm-author-agent.spec.md`](../../../../sdd/specs/ldatm-author-agent.spec.md) (2026-12-07), from the Stage-1 gate in the [port brainstorm](../../../../research/mobile-test-automation-ldatm-agent-sdk-port-brainstorm.md) §9.
- LDATm MVP tooling on open-source subjects. It is not ADR 0018 spike evidence. It changes no Accepted ADR's decision; ADR 0001 gains only a dated scope note.
- **Owner decision at acceptance, 2026-12-08:** reading (a) in Context, the scope exception to ADR 0001 for LDATm MVP tooling on allowlisted open-source subjects, as the Decision states. [ADR 0001](0001-route-every-model-call-through-invoke-models.md) carries the dated scope note that links here.

**Amendment note — 2026-12-09.** [ADR 0022](0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md), accepted 2026-12-09, adds a seventh tool, `mcp__ldatm__ask`, which pauses the run with a `PreToolUse` defer until a person answers. The Tools bullet's "exactly six in-process tools" becomes seven only when two things hold: that tool's permission policy is approved (task `IB21` of the [intent-binding tasks](../../../../sdd/plans/ldatm-author-intent-binding.tasks.md)), and the tool is built (`IB30`). The owner approved the policy on 2026-12-09; until the tool is built, the app has six tools. The rest of this decision is unchanged.

**Amendment note — 2026-12-19.** Amended by [ADR 0028](0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md) (Accepted 2026-12-19) on two points. (1) "Only the runner and the options module import the SDK" becomes: a model vendor's package is imported only under `src/adapters/`, with five dated exceptions (`runner.ts`, `options.ts`, `tools-sdk.ts`, `intake-agent.ts` and `defer-probe.ts`) that end when the Claude SDK code moves behind the port. Five modules import the SDK today, not two. (2) The Compliance line "`finalize` always gets `--agent ldatm-app`" becomes: `finalize` gets the selected loop's label, and the Claude loop's label is exactly `ldatm-app`. "No other runtime dependency" stands, and so does everything else here.

**Amendment note — 2026-12-20.** Amended by [ADR 0031](0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md) (Accepted 2026-12-20) on two points. (1) The review of the arm-C pilot no longer comes before the stage runner: the owner allowed that unit to be built on 2026-12-20. It still comes before the console and any other further app work. (2) "No other runtime dependency" becomes: exactly five runtime packages, each an exact version: the two above, `@langchain/langgraph` 1.8.1, `@langchain/core` 1.5.6 and `@langchain/langgraph-checkpoint` 1.2.3. LangChain's tracing is switched off in code and no hosted tracing platform is used. The decision is otherwise unchanged.

## Context

LDATm's Phase-1 pipeline runs as skills that a coding agent (Cursor with grok-4.7, or Claude Code) reads and executes through a shell. Only the Author stage uses a model. Four forces push Author into its own process:

- **The `$25` stop-loss is not enforced.** `intake_form.py` carries `stop_loss_usd`, and nothing reads it (brainstorm P9). A host the programme runs itself can enforce a spend cap.
- **The skill path relies on prose for rules code could enforce.** "Pass `--profile` on every stamp", "never put a secret on argv", "don't call other tools" are instructions to the agent. In a process the programme owns, the tool handlers can bind those values, and the tool list can be closed.
- **The eval needs a third arm.** Matched arms A (Cursor + Grok + skills), B (Claude Code + a Claude model + skills) and C (an app + the same model) separate the model's effect from the harness's.
- **A UI later (U1) needs a programmatic host,** not a chat transcript.

Options considered:

1. **Keep the skill path only.** No new code. The four forces stay unaddressed.
2. **A thin SDK host that loads the unchanged skills** (brainstorm D1). Least code, but the stop-loss, the bound flags and the closed tool list stay prose, and resolve has no headless path.
3. **A deterministic app with an agent loop for Author only** (D2, picked at the gate), in TypeScript (settled 2026-12-07, because the `cas-*` skills cover only TypeScript Agent SDK apps).
4. **A shared MCP server for every host** (D3). It composes with option 3 later, once a Cursor probe passes.

**ADR 0001 tension.** [ADR 0001](0001-route-every-model-call-through-invoke-models.md) (Accepted) routes "every model call — Phase 1 tooling and Phase 2 orchestration alike" through one Spring Invoke Models seam, with the IR spine as the only crossing vocabulary. The LDATm MVP's existing skill path already calls models through Cursor and Claude Code without that seam. This app would be the second MVP path to do so. The first, the skill path, was never recorded as an exception to ADR 0001. Three readings are possible:

- (a) The MVP capability rehearsal on open-source subjects is outside ADR 0001's scope. That is how the skill path has run since 2026-11-14.
- (b) It is inside, so this app and the skill path both owe ADR 0001 an exception.
- (c) ADR 0001 needs an amendment that names MVP tooling explicitly.

This ADR proposed (a), as an explicit scope exception that took effect only on acceptance, and left the call to the owner. The owner chose (a) on 2026-12-08. Before that date ADR 0001 governed as written.

## Decision

We will add a local TypeScript command-line app at `tooling/ldatm-app/` that runs the Author stage for one approved run folder as one Claude Agent SDK loop, alongside the unchanged skill path.

- **Process.** One local CLI process per test (`ldatm-author-agent --run-dir --subjects-root --model`). No server, no daemon, no hosting. An optional `--fixture-source` shows the loop one recorded page source with no simulator, for the negative gates; in that mode `act` spawns nothing and the runner records the row the agent tried (spec AC-AA11).
- **Tools.** Exactly six in-process tools (`observe`, `act`, `write_plan`, `stamp`, `lint`, `finalize`). Five of them (`observe`, `act`, `stamp`, `lint`, `finalize`) spawn a Python helper through `execFile` with an argument array, while `write_plan` writes `author-plan.json` directly after a schema check and spawns no helper. The handlers bind the run folder, the login profile, the agent label (`ldatm-app`) and the model id. Every other tool is denied without asking. On success the helpers print nothing, so `observe` and `act` also return the jsonl line their call appended, which the handler reads.
- **Subjects.** Only subjects on the committed allowlist `.ldatm/subjects-allowlist.txt` (first entry: the open-source iOS bundle already in the subjects workspace). A missing list refuses before any model call. No APP-1 data reaches a model before ADR 0018 gate 1.
- **Caps.** Turn cap 150, spend cap `stop_loss_usd − 1` above $2 and half the stop-loss otherwise (never $0; a $0 stop-loss is refused before any model call), and a wall-clock abort at `stop_loss_minutes` + 2, all enforced by the runner.
- **Dependencies.** `@anthropic-ai/claude-agent-sdk` and the schema library its tool API needs; dev-only `typescript` and `@types/node`. Versions are pinned by the lockfile. Runtime: Node 22, declared in `package.json` `engines` as `>=22.14 <23`; the SDK's own minimum Node version is checked against the docs mirror before the SDK is installed. No other runtime dependency.
- **Helpers.** One helper change: `act --text` for non-secret typed text. The helpers stay Python and stay the single writers of the script and the measurement fields (ADR 0014's "the LLM only proposes").
- **ADR 0001.** We will record a scope exception to ADR 0001: LDATm MVP tooling on allowlisted open-source subjects, this app and the existing skill path alike, may call models outside the Invoke Models seam. The exception took effect when this ADR was accepted, on 2026-12-08. ADR 0001 carries a scope note of that date that links here, and this ADR links back. Anything promoted from this tool into the programme's production design calls models through the seam.

**Technical justification:**
- The runner turns four prose rules into code: the spend cap, the bound flags, the closed tool list and the subject refusal.
- Only the runner and the options module import the SDK. Everything else is plain functions, tested with no key and no simulator.
- The helper contracts stay the seam. The app calls the same CLIs the skills call, so arms B and C differ in harness only.

**Business justification:**
- Cost control: the `$25` per-test stop-loss becomes real for app runs.
- Measurement: arm C answers "does our own harness do as well as a coding agent?" on a matched set (DR-AA1), before any UI investment.
- Low lock-in: a local CLI with six tools can later sit behind a shared MCP server (D3) or a web UI (U1) without being rewritten.

## Consequences

**Good:**
- The stop-loss, the bound flags, secret key-name checks and subject refusal are enforced by code for arm C.
- Arm C's results are labelled `ldatm-app`, so they never pool with Claude Code's.
- The helpers gain one flag, which arms A and B also get.

**Bad, and accepted:**
- A second copy of the Author contract (the app's system prompt) beside the skill prose. Drift is possible until D3. Every prompt change is a new eval version.
- A Node 22 toolchain enters a repository that was Python plus docs. Node 22 is in maintenance support until April 2027 [assumption: Node's published release schedule], so a later ADR revision moves the app to the next LTS line before then. `node_modules/` and build output are ignored, not committed.
- The SDK runs Claude models only. Grok stays on the skill path (R7: no pinned agent or model, results grouped per agent and model).
- Spend is a client-side estimate, not billing data.
- API billing replaces subscription billing for arm C (brainstorm P5). The owner confirms the account before live runs.
- SDK option names and defaults are unverified until the docs mirror is refreshed (plan P1). The spend cap no longer depends on how the SDK reads a cap of $0, because the cap is never $0 (spec `CQ-AA6`).

**What the losing options would have given:**
- Option 1 costs nothing now but leaves the stop-loss unenforced.
- Option 2 is the least code, but leaves rules in prose and resolve unreachable.
- Option 4 removes the duplicate contract but needs the Cursor MCP probe first. It stays the next step, not a competitor.

**Constraints on future work:**
- A new tool for the loop needs a spec change. The model can't discover one.
- Any change to `tooling/ldatm-skills-bundle/*` or to `tooling/ldatm-app/prompts/*` is a new eval version.
- Run artifacts stay in the subjects workspace. `tooling/ldatm-authoring-skill/` stays frozen.

## Compliance

- **Automated:** the app's no-key test tier (`node --test`) asserts:
  - the tool list is exactly six;
  - no handler uses a shell;
  - the gate refuses with zero model calls, no tool-handler spawn, and at most its own one `schema_check` spawn;
  - `finalize` always gets `--agent ldatm-app`.
- **Automated:** the helper selftests (`run_selftests.py`) and `skill_sync.py check` stay green, and `tooling/ldatm-authoring-skill/` has no diff.
- **Manual, once at acceptance (done 2026-12-08):** ADR 0001 carries a dated scope note that links to this ADR, and this ADR links back.
- **Manual:** the owner reviews any edit to `.ldatm/subjects-allowlist.txt` in its commit, and reviews the arm-C pilot against DR-AA1 before any further LDATm app work (UI, batch runner).
- **Manual, at each SDK bump:** `cas-eval`'s behavior check on the seed tasks under an approved cost cap.

## Notes

Author: agent-drafted (sdd-spec plan pass, 2026-12-07).
Approved by / date: the owner / 2026-12-08 (task AA03), choosing reading (a): the ADR 0001 scope exception for LDATm MVP tooling on allowlisted open-source subjects.
Superseded date: —
Last modified / by / what: 2026-12-08 / agent, at the owner's acceptance / status Accepted; ADR 0001 scope note added and linked; the Process bullet names `--fixture-source` from the spec's third amendment (AC-AA11). Decision otherwise unchanged.
Prior modification: 2026-12-07 / agent / filed Proposed.
Amendment note: 2026-12-09 / agent, at ADR 0022's acceptance by the owner / dated note linking ADR 0022 (seventh tool, `ask`); decision otherwise unchanged.
Amendment note: 2026-12-20 / agent, at ADR 0031's acceptance by the owner / dated note linking ADR 0031 (the stage runner; three packages); decision otherwise unchanged.
Amendment note: 2026-12-20 / agent, at ADR 0032's acceptance by the owner / the hold in Compliance ("before any further LDATm app work (UI, batch runner)") is lifted for steps C0 and C1 of the console of ADR 0032; steps C2 to C4 stay under the hold until the owner says so; decision otherwise unchanged.
