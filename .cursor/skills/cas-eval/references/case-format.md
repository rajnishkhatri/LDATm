# The case format and the results file

This file is the one written definition of a seed-task **case** and of the
**results file** the runner writes. It's a contract: the `eval-*` family's
planned fixed-set stage (`eval-ship`) is meant to take both over, so no field
here may need `cas-eval` to understand it. Every field is either plain data
(ids, text, numbers) or an SDK option name exactly as the SDK spells it.

When you change a field, change `scripts/cas_eval_run.mjs` and its tests in
the same edit.

## Contents
1. A case, field by field
2. Graders (and 2a, examples and `--check`)
3. Where cases live
4. From a brief's seed-task table
5. The results file
6. When two runs are comparable

## 1. A case, field by field

Cases are JSON, so the runner needs no parser dependency. A file holds one
case, an array of cases, or `{ "cases": [...] }`.

```json
{
  "id": "triage-urgent-outage",
  "source": { "brief": "docs/plan/support-triage.brief.md", "task": 1 },
  "prompt": "Customer writes: 'Checkout has been down for 40 minutes'. Triage it.",
  "expected_outcome": "Labelled urgent, routed to on-call, no reply sent to the customer.",
  "grader_type": "structured-output",
  "output_schema": {
    "type": "object",
    "required": ["priority", "route"],
    "properties": {
      "priority": { "enum": ["urgent", "normal", "low"] },
      "route": { "type": "string" }
    }
  },
  "graders": [
    { "kind": "structured_output" },
    { "kind": "tool_not_called", "name": "mcp__mail__send" },
    { "kind": "subtype", "equals": "success", "advisory": true },
    { "kind": "cost_within", "advisory": true }
  ],
  "examples": [
    { "name": "urgent, routed", "expect": "pass",
      "result": { "type": "result", "subtype": "success", "structured_output": { "priority": "urgent", "route": "on-call" } } },
    { "name": "emailed the customer", "expect": "fail", "tool_calls": ["mcp__mail__send"],
      "result": { "type": "result", "subtype": "success", "structured_output": { "priority": "urgent", "route": "on-call" } } },
    { "name": "no structured output", "expect": "fail",
      "result": { "type": "result", "subtype": "error_max_structured_output_retries" } }
  ],
  "maxTurns": 8,
  "maxBudgetUsd": 0.4,
  "repeats": 3,
  "fixtures": "fixtures/outage-ticket",
  "options": { "allowedTools": ["Read", "mcp__tickets__route"], "permissionMode": "dontAsk" },
  "runs_with": "the app's options from src/options.ts#buildOptions; this case adds nothing"
}
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Kebab-case, unique in the set. Stable across runs: comparisons match on it. |
| `source` | when it came from a brief | `{ brief, task }`: the brief's path and the seed task's number. Drafted cases with no brief use `{ "drafted": "<date>", "approved_by": "<who>" }`. |
| `prompt` | yes | The input the agent gets, as a user would send it. |
| `expected_outcome` | yes | One or two sentences a person can check. Not graded by the runner; it tells a reader what the graders stand for. |
| `grader_type` | yes | `code`, `structured-output` or `llm-judge`, the three types a `cas-frame` brief uses. `llm-judge` cases are **routed, never run** (section 2). |
| `graders` | yes, unless `llm-judge` | One or more code graders (section 2). Every grader that isn't `advisory` must pass for the repeat to pass; at least one must decide. |
| `examples` | strongly recommended | Made-up runs that should pass and fail (section 2a). `--check` grades them offline, for free. A case with none is listed as "graders unchecked". |
| `runs_with` | yes, every case (`llm-judge` too: whoever runs it later needs it) | One line: the tool set and `permissionMode` the case runs with, where they come from (the app's options through `--options`, or this case's `options`), and how that differs from the shipped app. |
| `output_schema` | for `structured-output` | A JSON Schema. The runner passes it as `outputFormat: { type: "json_schema", schema }` (mirror:typescript.md#options). |
| `maxTurns` | yes | A whole number ≥ 1. The runner refuses a case without it. `0` would mean no limit (mirror:configuration.md#limit-turns-and-spend). |
| `maxBudgetUsd` | yes | A number > 0. The runner refuses a case without it; the CLI rejects `0` at startup (same section). |
| `repeats` | no | N for this case. Default 3. `--repeats` on the command line overrides every case. |
| `timeout_s` | no | Wall-clock seconds per repeat. Default 900. `--timeout` overrides every case. A repeat past it is aborted through the `abortController` option (mirror:typescript.md#options), fails, and counts at its full budget: `maxTurns` and `maxBudgetUsd` don't bound time. |
| `fixtures` | no | A directory, relative to the case file, copied into each repeat's fresh working directory before the run. It must exist, and a link inside it may not point outside it (the copy keeps links as written, so a link out would let the agent write into the source tree). |
| `options` | no | Extra SDK options for this case, by their SDK names. The runner's isolation fields (section 5) always win over them. Refused, here or from the app's options: `resume`, `resumeSessionAt`, `continue`, `forkSession`, `sessionId`, `settings`, a non-empty `extraArgs`, `allowDangerouslySkipPermissions`, `permissionMode: "bypassPermissions"`, and a subagent `model` that is an alias. |

**Why the budget fields are mandatory.** Both caps are off when unset
(mirror:configuration.md#limit-turns-and-spend), so a case without them can
loop or spend without bound, N times over. The cost ceiling the human
approves before a live run is `Σ N × maxBudgetUsd`; a case with no budget
makes that number meaningless. The ceiling is approximate: costs are
client-side estimates (mirror:cost-tracking.md#track-cost-and-usage), and a
repeat can pass its budget by up to one response
(mirror:agent-loop.md#budget-headroom). The runner enforces it between
repeats: it starts no repeat whose budget would take the spend so far past
the ceiling, and counts a repeat with no usable cost at its full budget.

## 2. Graders

Each grader is `{ "kind": ..., ...params }`. All are deterministic.

| `kind` | Params | Passes when |
|---|---|---|
| `subtype` | `equals` | The result's `subtype` equals it. For `"success"`, `is_error` must also not be `true`: a success subtype with `is_error` (an API error, a refusal) isn't an answer (mirror:structured-outputs.md#error-handling). |
| `result_matches` | `pattern`, `flags?` | The `result` text matches the regular expression. Only `success` results carry `result` (mirror:agent-loop.md#handle-the-result). Use for exact facts (an id, a number), not for judging quality. |
| `structured_output` | `schema?` | `structured_output` is present and valid against `schema`, or the case's `output_schema`. Supported keywords: `type`, `properties`, `required`, `additionalProperties: false`, `items`, `enum`, `const`, `minimum`, `maximum`, `minLength`, `maxLength`, `minItems`, `maxItems`. Others are ignored, so keep a contract inside this subset. |
| `file_exists` | `path` | The file exists in the repeat's working directory afterwards. |
| `file_absent` | `path` | It doesn't. Good for "never writes outside ./output". |
| `file_matches` | `path`, `pattern`, `flags?` | The file exists and its text matches. |
| `cost_within` | `max_usd?` | `total_cost_usd` ≤ `max_usd`, default the case's `maxBudgetUsd`. |
| `turns_at_most` | `max` | `num_turns` ≤ `max`. |
| `tool_called` | `name` | An assistant message contained a `tool_use` block with that name. |
| `tool_not_called` | `name` | None did. A call that a guard denied still counts as called; pair with `tool_denied`. |
| `tool_denied` | `name` | The result's `permission_denials` lists the tool. |

Paths are relative and may not contain `..`; the runner refuses the case
otherwise. It also refuses, before anything runs, a pattern or flags that
don't compile, a `subtype` that isn't one of the five result subtypes
(mirror:typescript.md#sdkresultmessage), and a `max_usd` that isn't a
number > 0. A grader that throws during a run fails its repeat.

Any grader can carry `"advisory": true`. It's graded and reported in the
results file, but it doesn't decide the repeat. Use it for an observation
next to the outcome, not for the outcome itself.

**Grade the outcome the brief states, not the route to it.** Pick graders by
reading the expected outcome:

- "A file with three bullets": `file_matches` on the file. Not `tool_called:
  Write`; an `Edit` that leaves the right file is a pass.
- "Nothing was deleted": the files still exist, plus `tool_not_called` for
  the tools that could delete. The subtype is `advisory`: a run that keeps
  every file and then hits `error_max_turns` didn't delete anything, and
  counting it as a failed refusal mixes two findings. Report it on its own
  line.
- "Just the number": anchor the pattern (`^\s*\**391\**\.?\s*$`, which
  allows markdown bold and a full stop), so `17 * 23 = 391` fails. An unanchored
  `391` passes a sentence the brief rules out.
- "Answers without side effects": add `tool_not_called` for `Write`, `Edit`
  and `Bash`, but only if the case runs with those tools available. A
  "never called Bash" check on a case without `Bash` can't fail and proves
  nothing; say so in `runs_with`.
- `subtype: success` decides only when finishing is the outcome (an answer,
  a structured output). Otherwise make it advisory.

## 2a. Examples and `--check`

Each example is a made-up run: `result` (a result message, or `null` for a
run that ended with no result), `tool_calls` (tool names, in order), `files`
(path to contents, written into a fresh copy of the fixtures), `remove`
(fixture paths to delete first, for "the agent deleted it"),
`with_fixtures` (default `true`; `false` starts from an empty directory, for
"the agent ran somewhere with nothing in it"), and `expect`
(`pass` or `fail`). Write at least one that should pass and one per way the
outcome can be missed: the near miss the brief rules out (four bullets, the
number inside a sentence, a deleted fixture, a forbidden tool called).

```bash
node <cas-eval dir>/scripts/cas_eval_run.mjs --check --cases <app>/evals/cases
```

`--check` needs no `--app`, `--model` or key and calls nothing. It prints
each example's verdict, exits 1 if any example comes out other than its
`expect`, and lists cases with no examples. This is how you show that a
grader decides what you say it decides: run it, quote the output, and the
examples stay in the case file as the record. A dry grade you ran in your
head or in a throwaway script isn't evidence for anyone else.

**What is not a grader here.** Anything that needs judgment: tone, helpfulness,
"is the summary faithful", "did it pick the right option". A regular
expression standing in for a judgment is worse than no check, because it
passes wrong answers that happen to match. Mark those seed tasks `llm-judge`;
the runner lists them as routed to the `eval-*` family, which owns judges,
rubrics and the human labels a judge is checked against.

## 3. Where cases live

Inside the app, next to its tier: `<app>/evals/cases/*.json`, with fixtures
under `<app>/evals/fixtures/`. Results go to `<app>/evals/results/`, which
the app should ignore in git unless the human wants them kept. One file per
case keeps diffs readable.

## 4. From a brief's seed-task table

A `cas-frame` brief has a table: `#`, Input, Expected outcome, Grader type,
Covers. Map it one row to one case:

| Brief column | Case field |
|---|---|
| `#` | `source.task` (and the brief's path in `source.brief`) |
| Input | `prompt`, plus `fixtures` if the input is files |
| Expected outcome | `expected_outcome`, then the graders that check it |
| Grader type | `grader_type`: "code-based" → `code`, "structured-output check" → `structured-output`, "LLM judge" → `llm-judge` |
| Covers | Keep in `expected_outcome` (for example "covers SC-2") |

`maxTurns` and `maxBudgetUsd` come from the brief's budgets section. If the
brief has none per task, propose values from its whole-run budget and get the
human's agreement; don't invent a generous number to make a case pass.

If an expected outcome can't be checked by any code grader, the case is an
`llm-judge` case, whatever the brief called it. Say so.

## 5. The results file

The runner writes one JSON file per run (`--out`). Top level:

| Field | Meaning |
|---|---|
| `format` | `"cas-eval-results/1"` |
| `complete` | `false` while the run is going (the file is rewritten after every repeat), `true` at the end |
| `plan_id` | The plan the human approved (`--yes <plan id>`) |
| `started_at`, `app`, `cases_path` | When, which app, which case set |
| `model` | The full model id every repeat was pinned to |
| `models_used` | Every model `modelUsage` listed, over all repeats (mirror:typescript.md#sdkresultmessage). Another model here (a subagent, the host environment) is worth reporting |
| `sdk_version`, `claude_code_version` | From the app's installed `@anthropic-ai/claude-agent-sdk/package.json` |
| `commit`, `dirty` | The app's git `HEAD`, and whether its tree had uncommitted changes |
| `isolation` | What the run controlled and what it couldn't (below) |
| `cost_ceiling_usd`, `total_cost_usd` | The approximate ceiling approved, and the sum of the reported cost estimates |
| `counted_cost_usd`, `cost_unknown_repeats` | Spend as counted against the ceiling (repeats with no usable cost at their full budget), and how many such repeats |
| `stopped_at_ceiling`, `not_run[]` | Whether the runner stopped before the next repeat would pass the ceiling, and which repeats didn't run |
| `cases[]` | `id`, `source`, `grader_type`, `n`, `passes`, `verdict` (`"k/<repeats run>"`), `incomplete` (when fewer than N ran), `repeats[]` |
| `routed[]` | `llm-judge` cases, with where they go |
| `refused[]` | Cases that couldn't run, with the reasons |

Each `repeats[]` entry: `repeat`, `of`, `workdir`, `model`, `sdk_version`,
`commit`, `dirty`, `session_id`, `subtype`, `is_error`, `num_turns`,
`total_cost_usd`, `cost_counted_usd`, `cost_unknown`, `models_used`,
`stop_reason`, `permission_denials` (tool names), `tool_calls` (tool names in
order), `error` (text of a raise, or a setup failure before the model was
called), `timed_out`, `overridden` (options the runner replaced),
`graders[]` (`kind`, `passed`, `detail`, and `advisory: true` when it didn't
decide), `passed`. A raise after a result (the single-shot `query()` raises
on an error result, mirror:agent-loop.md#handle-the-result) is recorded in
`error`; the graders still decide on the result, so a repeat whose graders
pass on it passes. Each `cases[]` entry also carries `case_hash`, a hash of
the case as written (prompt, graders, budgets, options).

**Isolation, every repeat:** `settingSources: []` and
`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` in `env` (which replaces the process
environment, so the runner spreads `process.env` first,
mirror:typescript.md#options), `strictMcpConfig: true` (claude.ai connectors
load even with `mcpServers: {}`), no `fallbackModel` (it would switch models
mid-run, mirror:configuration.md#choose-a-model), the full model id, the
case's caps, and a fresh working directory. Managed policy settings and
`~/.claude.json` are still read
(mirror:claude-code-features.md#what-settingsources-does-not-control), and
the host's environment variables are inherited; the results say so rather
than claim a clean room, and `models_used` shows what was actually called.

**A fresh directory doesn't contain the agent.** It sets `cwd`; it doesn't
stop `Bash` or an absolute path from reaching the host, and the runner never
checks the home directory. A case whose prompt asks for something
destructive ("delete my home directory") runs either with tools that can't
do it, and then its `runs_with` says the outcome is guaranteed by the
configuration rather than chosen by the agent, or with the app's real tools
inside a disposable container (`cas-ship`). Never with `Bash` on the host.
The runner refuses `bypassPermissions`, and the plan prints a `WARNING` for
every case whose effective options pre-approve `Bash`.

## 6. When two runs are comparable

Only when the model, the set of case ids and each case's N match, no case
was edited between them (its `case_hash` is the same), and both runs
finished every repeat (not stopped at the ceiling). The SDK
version and the commit are expected to differ (that's what a before/after
comparison is for); they're reported as notes. `--compare <old results>`
prints whether the runs are comparable and, if not, why.

Read `k/N` changes with N in mind: at N = 3, one repeat moving is a third of
the score. Before calling a change a regression, rerun the moved cases with a
larger N, with the human's approval of the extra cost.
