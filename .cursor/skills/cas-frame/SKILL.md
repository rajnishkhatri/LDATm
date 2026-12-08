---
name: cas-frame
type: skill
description: >-
  Frame a Claude Agent SDK (TypeScript) app before any code: decide whether the
  problem needs an agent at all (complexity ladder: single call, workflow, or
  agent), which Claude product fits (Agent SDK, Claude Code CLI, Client SDK,
  Managed Agents), the topology (one query() loop, a code-orchestrated
  pipeline, or an orchestrator with subagents), the loop shape (one-shot,
  streaming-input session, long-running with resume), budgets (maxTurns,
  maxBudgetUsd, latency), human-in-the-loop points and seed eval tasks, then
  write an agent brief. Use it whenever someone asks "should this be an
  agent?", "how should I structure my agent?", "subagents or a pipeline?",
  wants an agent brief or design for an @anthropic-ai/claude-agent-sdk app, or
  starts a new SDK agent without a design, even if they don't say "brief". Do
  NOT use it to write code (cas-build), for generic option brainstorming with
  no agent in view (sdd-brainstorm), or to write EARS specs and task lists
  (sdd-spec).
---

# cas-frame: from a problem to an agent brief

This skill turns a problem into an **agent brief**: whether an agent is needed
at all, and if so its shape, limits and how it will be judged. It writes one
markdown file and **no application code**. `cas-build` turns the brief into a
harness; with the `sdd-*` skills installed, `sdd-spec` turns its success
criteria into a spec.

Why a brief first: the costly mistakes in agent apps are framing mistakes (an
agent where a single call would do, a free-running loop where code should
orchestrate, no caps, no way to tell if it worked). They're cheap to fix in a
page of text and expensive to fix in a running system.

## Before you start

Do these in order. They protect against guessed commands and remembered SDK
facts, which drift quickly (the SDK ships often, and defaults have changed).

1. **Resolve the binding.** Read `.cas/binding.toml` at the repo root. If it's
   missing, or still has `<fill>` values, follow [FIRST_RUN.md](FIRST_RUN.md)
   (in this skill's directory): inspect, propose, get the human's
   confirmation, persist. **Until the human confirms a
   binding, run no typecheck, test, build or app command.** Reading files is
   fine. Every double-braced placeholder below is a binding key
   ([binding.schema.md](binding.schema.md)).
2. **Check the mirror.** `{{sdk_docs_mirror}}` must be a directory containing
   `typescript.md`. If it isn't, tell the user that SDK facts can't be verified
   here, point them to the mirror refresh procedure in
   [FIRST_RUN.md](FIRST_RUN.md), and don't state option names, defaults or
   version gates from memory. You can still do the parts of framing that need
   no SDK facts (the job, the ladder verdict, success criteria, seed tasks)
   and mark every SDK-dependent section "unverified: mirror missing".
3. **Check the mirror's age.** Find the newest `retrieved:` date
   (`grep -h '^retrieved:' {{sdk_docs_mirror}}/*.md | sort | tail -1`). If it
   is more than `{{mirror_max_age_days}}` days old, warn once ("the SDK docs
   mirror was retrieved on <date>; SDK details may have moved") and continue.
4. **Check the target is TypeScript.** If the work is for an existing app,
   its `package.json` must depend on `@anthropic-ai/claude-agent-sdk`. If the
   app is Python (a `pyproject.toml`, `claude_agent_sdk` imports), say that
   the `cas-*` family covers TypeScript only, and stop. For a new app, confirm
   it will be TypeScript before going on.

## The rule that doesn't bend: no application code

Write the brief and nothing else. Don't create or edit source files,
`package.json`, configs or tests, even "just a sketch", even if it would be
quick. Code samples belong to `cas-build`, after the brief is agreed. If the
user asks for code in the same breath, finish the brief and hand off.

## Workflow

Read [references/topology.md](references/topology.md) once before step 2; it
holds the ladder, the product comparison, the topologies, loop shapes,
budget rules and grader types with their mirror citations.

### 1. Understand the job

Read what already exists (the request, docs, the app if there is one). Write
down the job in the user's words: who triggers a run, what they get back,
what they do with it. Ask only for what you can't find. One good question
beats five.

### 2. Climb the complexity ladder, and be willing to stop

Decide the lowest rung that works: **single model call**, a **named
workflow** (prompt chaining, routing, parallelization, orchestrator-workers,
evaluator-optimizer), or an **agent**. Write the reasoning, using the signals
in topology.md §1.

**If a single call or a workflow is enough, recommend that and stop.** Name
what to build instead (a Client SDK call; plain code driving a few calls) and
why the agent rung isn't needed, then ask the human. Do not go on to topology,
loop shape or agent budgets unless the human overrides. If they don't
override, write a short brief: job, verdict, SDK choice, success criteria,
seed eval tasks and open risks, with every agent-only section saying
"n/a: verdict is <rung>". If they override, record who and why under the
verdict and continue.

This stop matters because "you don't need an agent" is often the most
valuable thing framing can say, and it is the answer people least expect.

### 3. Choose the product

Pick Agent SDK, Claude Code CLI, Client SDK or Managed Agents, with a reason,
citing mirror:overview.md#compare-the-agent-sdk-to-other-claude-tools. If the
answer isn't the Agent SDK, say in the hand-off that `cas-build` doesn't apply.

### 4. Choose topology and loop shape

- **Topology**: single loop, code-orchestrated pipeline of `query()` calls,
  or orchestrator with subagents. Fill in the table of which steps code
  controls and which the model decides. That split is the point of this
  section.
- **Loop shape**: one-shot `query()`, streaming-input session, or
  long-running work with resume. Note separately whether a UI needs streaming
  output.
- Each choice cites at least one mirror heading (topology.md §3 and §4 list
  them). Open the cited heading and check it says what you claim.

### 5. Human-in-the-loop, success criteria, budgets, pre-run answers

- **Human-in-the-loop points**: where a person sees, decides, and what
  happens if nobody answers.
- **Success criteria**: write each one as a single EARS statement ("WHEN
  <trigger>, the agent shall <observable outcome>", "IF <failure>, THEN the
  agent shall ..."). One behavior per criterion, observable, no "should" or
  "appropriately". Keep one subject throughout, restate rather than cite
  another criterion's ID, and put every threshold's value in the criterion
  (an unsettled one goes under Open risks). This lets `sdd-spec` adopt them
  without rewording.
- **Budgets**: `maxTurns`, `maxBudgetUsd` and a latency target, each with
  the reason for the number and what happens when it's hit. Spend can pass
  the budget by one response, plus whatever subagents still running spend
  before they stop, so leave headroom (mirror:agent-loop.md#budget-headroom).
  Subagent topologies also state depth and concurrency caps
  (mirror:subagents.md#cap-subagent-depth-concurrency-and-spend). Those caps
  are version-gated: check the installed SDK version in the app's
  `package.json` (or lockfile) against the gate note on that section before
  you recommend them, and if it's older, say the brief needs an upgrade.
- **The five pre-run answers**: what done looks like, how it checks itself,
  what it may touch, what stops it, who signs off.

### 6. Seed eval tasks

At least **5** tasks, each with an input, an expected outcome and a grader
type (code-based, structured-output check, or LLM judge as the last resort).
Map every success criterion to at least one task. Prefer real inputs (past
failures, tickets) over invented ones. These are the first evals
`cas-eval` will run.

### 7. Write the brief

Copy [references/brief-template.md](references/brief-template.md) to
`{{brief_home}}<name>.brief.md`, where `<name>` is a short kebab-case name for
the agent. Keep every heading and the frontmatter (`type: specification`,
tags including `agent-brief`): other skills and doc linters rely on them. If
the workspace has an OKF lint gate (`.okf/binding.toml` → `lint_gate`) and
`{{brief_home}}` is one of its bundles, run it and fix any new warning.

### 8. Hand off

Tell the user, in a few lines:
- the verdict and the topology / loop shape chosen (or the non-agent
  recommendation);
- where the brief is;
- the next step: `cas-build` to build the harness from the brief, and, where
  `{{sdd_skills}}` isn't `<none>`, `sdd-spec` to turn the success criteria into
  a spec first if this is production work;
- open risks the human should decide on.

## What good looks like

A reviewer should be able to read the brief and answer: why an agent (or why
not), what it may touch, what stops it, how we'll know it worked, and what it
costs at most. If any of those needs a conversation to answer, the brief isn't
done.
