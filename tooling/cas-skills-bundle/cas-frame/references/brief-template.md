---
type: specification
title: 'Agent brief: <name>'
description: '<one sentence: the job this agent does and for whom>'
tags: [agent-brief, cas, agent-sdk]
---

# Agent brief: <name>

> Copy this file to `{{brief_home}}<name>.brief.md` and replace every `<...>`.
> Keep the headings: `cas-build` and `sdd-spec` read them by name. Cite the
> docs mirror as `mirror:<page>.md#<heading-slug>` wherever a choice rests on
> an SDK fact. Delete this quote block when done.

**Status:** Draft (cas-frame). **Owner:** <who signs off>. **Date:** <YYYY-MM-DD>.
**Target app:** <app root, or "new app">. **Installed SDK:** <version, or "not installed yet">.

## Job to be done

<Who needs what, in their words. One paragraph. What triggers a run, what the
user gets back, and what they do with it.>

## Complexity-ladder verdict

**Verdict:** <single call | workflow: <pattern name> | agent>

**Reasoning:** <Why the rung below isn't enough, using the signals in the
ladder. If the verdict is below "agent", say what to build instead and stop
here unless the human overrides; record the override and who made it.>

## SDK choice

**Choice:** <Agent SDK | Claude Code CLI | Client SDK | Managed Agents>

**Reason:** <one or two sentences> (mirror:overview.md#compare-the-agent-sdk-to-other-claude-tools)

## Topology

**Topology:** <single loop | code-orchestrated pipeline of query() calls | orchestrator with subagents>

| Step or decision | Controlled by code or model | Why |
|---|---|---|
| <step> | <code / model> | <reason> |

**Citation:** <mirror:agent-loop.md#the-loop-at-a-glance, or the subagents or
structured-outputs heading the choice rests on>

## Loop shape

**Loop shape:** <one-shot query() | streaming-input session | long-running work with resume>

**Streaming output to a UI:** <yes / no>

**Citation:** <mirror:streaming-vs-single-mode.md#choose-single-shot-or-streaming-input,
or mirror:sessions.md#choose-an-approach for resume>

## Human-in-the-loop points

| Point | What the human sees | What they decide | What happens if nobody answers |
|---|---|---|---|
| <before X> | <...> | <approve / edit / reject> | <deny / wait / timeout> |

## Success criteria

Write each criterion as one EARS statement so `sdd-spec` can adopt it as-is.
Patterns: "The agent shall ..." (always) · "WHEN <trigger>, the agent shall
..." (event) · "WHILE <state>, the agent shall ..." (state) · "IF <unwanted
condition>, THEN the agent shall ..." (failure) · "WHERE <feature>, the agent
shall ..." (optional).

Three more rules keep a criterion liftable without rewording:
- **One subject.** Name the system the same way in every criterion and every
  clause ("the agent", or "the service" after a not-an-agent verdict). Don't
  switch to "the run" or "the app" partway through.
- **No references by ID.** Restate what another criterion says instead of
  writing "as in SC-3", because the IDs change when the spec adopts them.
- **Every value inline.** Give each threshold, limit or timeout its number in
  the criterion itself. If the number isn't settled, write the proposed value
  and list it under Open risks.

| ID | Criterion (EARS) | Checked by seed task(s) |
|---|---|---|
| SC-1 | WHEN <trigger>, the agent shall <observable outcome>. | 1, 2 |
| SC-2 | IF <failure condition>, THEN the agent shall <safe outcome>. | 3 |
| SC-3 | The agent shall <property that always holds>. | 4, 5 |

## Budgets

| Budget | Value | Why this number | When it's hit |
|---|---|---|---|
| `maxTurns` | <n> | <turns a good run needs, plus headroom> | <result `error_max_turns`: resume / escalate / fail> |
| `maxBudgetUsd` | <usd> | <cost of a good run, plus headroom (mirror:agent-loop.md#budget-headroom)> | <result `error_max_budget_usd`: ...> |
| Latency target | <p50 / worst acceptable> | <user expectation> | <...> |
| Subagent depth / concurrency | <n / n, or "no subagents"> | <...> | <...> |

## Five pre-run answers

1. **What does done look like?** <observable result>
2. **How does it check itself?** <test, schema, exit code, grader>
3. **What may it touch?** <files, tools, networks; everything else is off limits>
4. **What stops it?** <caps, deadline, interrupt, hook>
5. **Who signs off?** <person or check>

## Seed eval tasks

At least 5. Every success criterion maps to at least one task. Grader types:
code-based, structured-output check, LLM judge (last resort).

| # | Input | Expected outcome | Grader type | Covers |
|---|---|---|---|---|
| 1 | <realistic input> | <what must be true afterward> | code-based | SC-1 |
| 2 | <...> | <...> | structured-output check | SC-1 |
| 3 | <a failure or edge case> | <safe outcome> | code-based | SC-2 |
| 4 | <...> | <...> | LLM judge | SC-3 |
| 5 | <...> | <...> | code-based | SC-3 |

## Open risks

| Risk | Likelihood | What would show it | Mitigation or owner |
|---|---|---|---|
| <risk> | <low / med / high> | <signal> | <...> |

## Hand-off

- **Next:** `cas-build` builds the harness from this brief (Agent SDK only).
  With `sdd-*` installed, `sdd-spec` turns the success criteria into the spec.
- **Not decided here:** the full permission policy (`cas-guard`) and
  the eval harness (`cas-eval`).
