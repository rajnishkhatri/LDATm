---
name: cas-lifecycle
type: skill
description: >-
  Route work on a Claude Agent SDK app (TypeScript, @anthropic-ai/claude-agent-sdk,
  query(), the agent loop) to the one right stage skill: framing (cas-frame),
  building the harness (cas-build), permissions and guardrails (cas-guard),
  tests and evals (cas-eval), or the planned ship and upgrade stages, while process steps (brainstorm, spec, tasks, implement, review,
  converge) go to the sdd-* skills. Use it whenever someone is building,
  extending or fixing an agent with the Claude Agent SDK and hasn't named a
  stage: "I want to build an agent with the Agent SDK", "where do I start",
  "what's next for my agent loop", "my SDK agent keeps hitting max turns",
  "which cas skill do I need", or when an agent run failed verification and
  needs routing back to a stage. Do NOT use it for generic feature planning or
  lifecycle questions with no Agent SDK in view (sdd-lifecycle), for a stage the
  user already named (invoke that skill directly), for plain Claude API or
  Client SDK work, or for Python SDK apps.
---

# cas-lifecycle: the router for Claude Agent SDK app work

This skill decides **which skill runs next** and hands off. It doesn't do the
stage's work itself. The `cas-*` family covers building TypeScript apps on
`@anthropic-ai/claude-agent-sdk`; every SDK fact the family states is grounded
in the docs mirror at `{{sdk_docs_mirror}}`.

## Before you start

1. **Resolve the binding.** Read `.cas/binding.toml` at the repo root. If it's
   missing, or still has `<fill>` values, follow [FIRST_RUN.md](FIRST_RUN.md)
   (in this skill's directory): inspect, propose, get the human's
   confirmation, persist. **Until the human confirms a
   binding, run no typecheck, test, build or app command.** Reading files is
   fine. Double-braced placeholders below are binding keys
   ([binding.schema.md](binding.schema.md)).
2. **Check the mirror.** `{{sdk_docs_mirror}}` must be a directory containing
   `typescript.md`. If not, say that SDK facts can't be verified here, point to
   the mirror refresh procedure in [FIRST_RUN.md](FIRST_RUN.md), and state no
   option names, defaults or version gates from memory. Routing itself still
   works without the mirror.
3. **Check the mirror's age.** Newest `retrieved:` date
   (`grep -h '^retrieved:' {{sdk_docs_mirror}}/*.md | sort | tail -1`). If it's
   more than `{{mirror_max_age_days}}` days old, warn once and continue.

## Split of duties

**`sdd-*` owns the process gates; `cas-*` owns the SDK content.** The `sdd-*`
skills (in `{{sdd_skills}}`) run brainstorming, specs, task lists, replanning,
implementation to a task list and convergence. The `cas-*` skills supply what
those steps need to know about the Agent SDK: framing, harness code, guardrails,
and (when they exist) evals, shipping and upgrades. Review goes to the
existing `code-review` skill (plus `security-review` for security seams);
nobody here re-authors review.

## The seven `cas-*` skills

| Skill | Stage | The question it answers | Status | Mirror pages |
|---|---|---|---|---|
| `cas-lifecycle` | Router | Which skill runs next, and where does a failed check go back to? | available | mirror:overview.md#capabilities |
| `cas-frame` | S1 Frame | Is this an agent at all? Which product, topology, loop shape, budgets, success criteria and seed evals? | available | mirror:overview.md#compare-the-agent-sdk-to-other-claude-tools, mirror:agent-loop.md#the-loop-at-a-glance, mirror:streaming-vs-single-mode.md#choose-single-shot-or-streaming-input, mirror:subagents.md#benefits-of-using-subagents, mirror:sessions.md#choose-an-approach, mirror:examples.md |
| `cas-build` | S2 Configure, S3 Equip, S5 Integrate | How is the harness built: options, tools, subagents, streaming, sessions, structured outputs, recovery? | available | mirror:quickstart.md, mirror:configuration.md#pass-options-to-a-session, mirror:modifying-system-prompts.md#decide-on-a-starting-point, mirror:claude-code-features.md#control-filesystem-settings-with-settingsources, mirror:custom-tools.md, mirror:mcp.md, mirror:tool-search.md, mirror:skills.md, mirror:plugins.md, mirror:subagents.md, mirror:streaming-output.md, mirror:streaming-vs-single-mode.md, mirror:structured-outputs.md, mirror:sessions.md, mirror:session-storage.md, mirror:todo-tracking.md |
| `cas-guard` | S4 Govern | What may the agent do without asking? Permission modes and rules, hooks, approvals, sandboxing, prompt-injection defenses | available | mirror:permissions.md#how-permissions-are-evaluated, mirror:hooks.md#how-hooks-work, mirror:user-input.md#handle-tool-approval-requests, mirror:file-checkpointing.md#how-checkpointing-works |
| `cas-eval` | S6 Verify | Does it work, at what cost, and does it still work after an upgrade? Test pyramid and evals, from the brief's seed tasks | available | mirror:agent-loop.md#handle-the-result, mirror:cost-tracking.md#get-the-total-cost-of-a-query, mirror:observability.md#read-agent-traces |
| `cas-ship` | S7 Ship and operate | How does it run safely in production? Hosting, isolation, credentials, telemetry, cost, rollout, multi-tenancy | planned | mirror:hosting.md#choose-a-session-pattern, mirror:secure-deployment.md#threat-model, mirror:observability.md#enable-telemetry-export, mirror:cost-tracking.md, mirror:troubleshooting.md |
| `cas-upgrade` | Cross-cutting audit | Does an existing app still match the current SDK, and is it safe to move to the next release? | planned | mirror:typescript.md#options, mirror:typescript-v2-preview.md, mirror:migration-guide.md#breaking-changes |

S2 to S5 aren't a strict sequence; people move between them. Frame comes
first, Verify closes each loop and sends failures back (below).

## Name exactly one next skill

When the user hasn't named a stage, infer it from their situation and name
**one** next skill, with a one-line reason. If two fit, pick the earlier stage
and say why in one line.

| The user's situation | Next skill |
|---|---|
| An idea or problem, no design yet; "should this be an agent?"; "how should I structure it?"; choosing between subagents and a pipeline | `cas-frame` |
| A brief exists and it's time to build; or an existing SDK app needs a capability (a tool, MCP server, subagent, streaming, resume, a cap) or a targeted fix to its options | `cas-build` |
| Permissions, hooks, approvals, sandboxing, what the agent may touch, prompt injection | `cas-guard` |
| "Does it work?", evals, tests for tools or hooks, regressions, measuring cost or quality; whether it still behaves the same after an SDK bump | `cas-eval` |
| Deploying, hosting, containers, telemetry, production readiness, multi-tenant | `cas-ship` (planned) |
| A removed or renamed API after an SDK bump, auditing a whole app against the current SDK | `cas-upgrade` (planned) |
| Process work: see the next table | the matching `sdd-*` or review skill |

Then invoke the skill (or tell the user to), passing along what you learned.

## Process requests go to `sdd-*`

These are process, not SDK content. Route them and don't perform them here:

| Request | Route to |
|---|---|
| Generate directions or options for a change | `sdd-brainstorm` |
| Write a spec, EARS criteria, a plan, or a task list | `sdd-spec` (a `cas-frame` brief can feed it) |
| Re-plan, re-prioritize, a blocked task, changed scope | `sdd-replan` |
| Implement an approved task list | `sdd-implement` (it calls on `cas-build` for SDK code) |
| Review a diff | `code-review` (plus `security-review` for security seams) |
| Converge: gaps between what was built and the spec | `sdd-converge` |

### When `sdd-*` isn't installed

If `{{sdd_skills}}` is `<none>`, don't refuse a process request and don't
improvise the missing skill. Run the minimal built-in flow instead:

1. **Brief:** `cas-frame` writes the agent brief.
2. **Build:** `cas-build` builds or changes the harness from it.
3. **Check:** the typecheck plus the anti-pattern checker, as `cas-build`'s
   exit checks define them.

Tell the user once: installing the `sdd-*` skills adds the spec, review and
converge gates that this minimal flow doesn't have.

## Planned skills

`cas-ship` and `cas-upgrade` are planned, not installed. When the user needs one:
- say that the skill is planned and not available yet;
- list that stage's mirror pages from the table above so they can read the
  authority directly;
- don't improvise the stage's method. Where `cas-build` covers a floor (its
  minimum permission baseline; its typecheck plus anti-pattern exit checks),
  say exactly that much and no more.

If a planned skill's directory has since been installed, use it: the status
column is checked against what's installed.

## When verification fails: route the failure back

A failed check, eval or manual run usually has one of four causes. Each sends
the work back to one stage:

| Verify failure | Route to |
|---|---|
| Missing information: the agent lacked context it needed, or the job was underspecified | `cas-build` (context: prompt, tools, settingSources) or `cas-frame` (scope: the brief itself) |
| Missing check: nothing told the agent, or us, that the result was wrong | `cas-eval` |
| A rule that isn't enforced: it was asked for in a prompt but nothing in code stops it | `cas-guard` |
| A wrong default: an option left to a default that doesn't fit this agent | `cas-build` |

"Verification" means `cas-build`'s exit checks plus `cas-eval`'s: its
no-credentials test tier, and seed-task runs under a ceiling the human
approved. Route their failures with the same table.

## Maintaining the family

The structural checker in this skill keeps the family consistent:
`node <this skill's directory>/scripts/cas_check.mjs --skills-root <skills dir>
--mirror {{sdk_docs_mirror}}` (add `--cursor-root <dir>` to compare a Cursor
copy, `--bundle <bundle>/_cas` to compare binding files with the master). It
checks frontmatter and size limits, that every placeholder is a binding key,
that every `mirror:` citation resolves to a real page and heading, and that
no skill file names a workspace-only path. Run it after editing any `cas-*`
skill and after every mirror refresh.
