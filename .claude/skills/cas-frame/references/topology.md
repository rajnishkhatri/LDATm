# Framing reference: ladder, SDK choice, topology, loop shape

Read this while filling in a brief. Every SDK claim cites the docs mirror at
`{{sdk_docs_mirror}}` as `mirror:<page>.md#<heading-slug>`. Open the cited
heading before relying on a detail; the mirror outranks this file.

Method guidance (not SDK facts) comes from Anthropic's "Building effective
agents" (the complexity ladder and workflow patterns) and "Claude Code best
practices" (the five pre-run questions). Those are named where used.

## 1. The complexity ladder: stop at the lowest rung that works

Climb only when the rung below is shown to fall short. Each rung adds cost,
latency and new ways to fail.

| Rung | Use it when | What it is |
|---|---|---|
| **1. Single model call** | One input maps to one output, and the model needs no tools or only one tool call you can make yourself | One Client SDK request, optionally with structured output. No loop |
| **2. Workflow** (code-orchestrated) | The steps are known ahead of time and code can decide what runs next | A fixed pattern, named below. Code owns control flow; the model fills in each step |
| **3. Agent** | The steps aren't knowable ahead of time: the model must choose tools, read results, and decide when it's done | An agent loop: the model plans its own steps and calls tools until it stops (mirror:agent-loop.md#the-loop-at-a-glance) |

Workflow patterns to name in the verdict (pick one, or say which mix):

- **Prompt chaining**: step N's output is step N+1's input; code can gate between steps.
- **Routing**: classify the input, then send it to one specialized handler.
- **Parallelization**: independent sub-tasks run at once (sectioning), or the same task runs several times and the results are compared (voting).
- **Orchestrator-workers**: a central step splits work it can't predict ahead of time and hands it to workers.
- **Evaluator-optimizer**: one step drafts, another grades against criteria, loop until it passes or a cap hits.

**Stop rule (spec F-8).** If rung 1 or a named workflow is enough, recommend
that and stop: name the option (a Client SDK call, or plain code driving a few
calls), say why the agent rung isn't needed, and ask the human. Go on to agent
design only if the human overrides, and record the override in the brief.

Signals that the agent rung is justified:
- The path depends on what the model finds (files, search results, tool errors).
- Recovery needs judgment: retry differently, try another tool, ask a human.
- The task is open-ended enough that writing the control flow by hand would mean writing the agent.

Signals that it isn't:
- You can write the steps as a numbered list today, and they don't change per input.
- A wrong intermediate step is cheap to detect with code (a schema, a test, an exit code).
- Latency or cost budgets can't absorb an unknown number of turns.

## 2. Which Claude product (spec FR-2)

The mirror's comparison table is the authority:
mirror:overview.md#compare-the-agent-sdk-to-other-claude-tools. In short:

| Choice | Fits when | Typical brief signal |
|---|---|---|
| **Agent SDK** | You embed Claude Code's agent (built-in tools, permissions, sessions, hooks) in your own TypeScript process that you operate | "Our service needs an agent that reads files / runs commands / calls our tools" |
| **Claude Code CLI** | Interactive development or one-off tasks in a terminal | "A developer runs this by hand now and then" |
| **Client SDK** | You call the Claude API directly and write the tool loop yourself (or use its tool runner) | Rung 1, or a workflow where code owns every step |
| **Managed Agents** | Anthropic hosts the agent harness, configured through the Claude API. Sessions run in an Anthropic-managed cloud sandbox or in a self-hosted sandbox on your own infrastructure | "We don't want to run the agent process ourselves" |

Record the choice **and the reason** in the brief, citing the comparison
heading. If the answer is not the Agent SDK, `cas-build` doesn't apply: say so
in the brief's hand-off.

## 3. Topology: who decides what happens next (G1)

Every topology must say which steps **code controls** and which the **model
decides**. That split is what makes cost, failure and testing predictable.

| Topology | Code controls | Model decides | Cite |
|---|---|---|---|
| **Single loop**: one `query()` call runs to a result | Options, tools, caps, when to start, what to do with the result | Which tools to call, in what order, when it's done | mirror:agent-loop.md#the-loop-at-a-glance |
| **Code-orchestrated pipeline** of `query()` calls | The sequence of steps, the data passed between them, retries, gating | Only the work inside each step | mirror:structured-outputs.md#type-safe-schemas-with-zod-and-pydantic (each step boundary is a schema, spec BD-4) |
| **Orchestrator with subagents** | Which subagents exist, their prompts, tools, and caps on depth, concurrency and spend | When to delegate, to which subagent, how many at once | mirror:subagents.md#benefits-of-using-subagents, mirror:subagents.md#cap-subagent-depth-concurrency-and-spend |

Guidance:
- Prefer a **pipeline** when the order of steps is fixed and each step's output
  can be checked by a schema. Failures stay local to one step.
- Use **subagents** to keep context separate or to run independent work in
  parallel, not to get smarter answers. The mirror lists their benefits:
  context isolation, parallelization, specialized instructions, tool
  restrictions (mirror:subagents.md#benefits-of-using-subagents).
- Claude decides on its own when and how many subagents to spawn, and
  subagents can spawn their own, so a subagent topology must set caps
  (mirror:subagents.md#cap-subagent-depth-concurrency-and-spend). Put the
  intended caps in the brief's Budgets section. A note at the top of that
  section names the SDK release the caps need (on earlier releases some are
  missing or default differently). Compare it with the app's installed
  version before recommending caps, and if the app is older, make the upgrade
  part of the brief.
- The spend cap covers subagents too: their spend counts toward the total
  (mirror:agent-loop.md#turns-and-budget).

## 4. Loop shape: how the app talks to the loop

| Loop shape | Fits when | What it implies | Cite |
|---|---|---|---|
| **One-shot `query()`** | A single task: one prompt in, one result out (for example a serverless function) | To follow up later, start a new call that resumes the session | mirror:streaming-vs-single-mode.md#choose-single-shot-or-streaming-input |
| **Streaming-input session** | The app holds a conversation: a chat UI, images on a message, interrupting a response, switching model or permission mode mid-session | The prompt is an async iterable of user messages; the session stays open | mirror:streaming-vs-single-mode.md#choose-single-shot-or-streaming-input, mirror:streaming-vs-single-mode.md#send-more-than-one-message-to-a-session |
| **Long-running work with resume** | The work outlives one process, or must recover from a cap, crash or restart | Capture `session_id` and resume by ID; plan what happens after `error_max_turns` or `error_max_budget_usd` | mirror:sessions.md#choose-an-approach, mirror:sessions.md#resume-by-id |

A UI that shows text as it's generated also needs streaming **output**, which
is separate from streaming input (mirror:streaming-output.md#enable-streaming-output).
Note it in the brief so `cas-build` turns it on.

## 5. Budgets (they are requirements, not afterthoughts)

- **`maxTurns`** and **`maxBudgetUsd`**: both are off when unset
  (mirror:configuration.md#limit-turns-and-spend). A run that hits one ends
  with `error_max_turns` or `error_max_budget_usd`
  (mirror:agent-loop.md#turns-and-budget).
- Spend can pass the budget cap by up to one response's cost plus running
  subagents' spend, so leave headroom (mirror:agent-loop.md#budget-headroom).
- **Latency target**: state it per run (p50 and worst acceptable). A loop with
  an unknown number of turns needs a turn cap that fits the latency target.
- For subagent topologies, also state the intended depth and concurrency caps
  (mirror:subagents.md#cap-subagent-depth-concurrency-and-spend).

Derive the numbers from the job, not from habit: estimate the turns a good
run needs, add headroom, and say what happens when the cap hits (resume,
escalate to a human, or fail).

## 6. The five pre-run answers

From "Claude Code best practices": before anything runs unattended, answer:

1. **What does done look like?** Observable, checkable.
2. **How does it check itself?** A test, a schema, an exit code, a grader.
3. **What may it touch?** Files, tools, networks, accounts. Everything else is off limits.
4. **What stops it?** Caps, a deadline, a human interrupt, a hook.
5. **Who signs off?** The person or check that accepts the result.

Answers 3 and 4 become `cas-build`'s permission baseline and caps; answer 2
becomes seed eval tasks with graders.

## 7. Seed eval tasks

Write at least 5, drawn from real cases where you can (support tickets, past
failures, the hard examples someone already complains about). Each needs:
an input, an expected outcome, and a grader type.

| Grader type | Use it when | Example |
|---|---|---|
| **code-based** | The outcome is checkable by a program: a file exists, a test passes, an exit code, a string match | "`npm test` exits 0" |
| **structured-output check** | The agent returns data against a schema; grade fields | "`structured_output.severity` is `high`" |
| **LLM judge** | Only judgment can tell (tone, completeness). Use as the last resort, one dimension per judge, with an "unknown" option | "Does the summary mention every failing check? yes / no / unknown" |

Prefer the most robust grader that works: code first, then schema checks, then
a judge. Grade the outcome, not the path the agent took. Every success
criterion must map to at least one seed task.

The result message already carries efficiency signals for free (`subtype`,
`num_turns`, `total_cost_usd`, `session_id`; mirror:agent-loop.md#handle-the-result).
They say how a run went, not whether the answer was right, so they don't
replace graders.
