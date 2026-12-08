---
name: cas-eval
type: skill
description: >-
  Testing and evals for TypeScript Agent SDK apps (@anthropic-ai/claude-agent-sdk). Use it whenever the user asks any of these about an agent built on query():
  "Write tests for my tool handler, hook, canUseTool or result handling that run in CI without an API key."
  "Make CI fail if someone changes the model id, maxTurns or maxBudgetUsd."
  "What does one run cost, and what's the pass rate on the seed tasks?"
  "We bumped the SDK version. Does it still behave the same?"
  "Runs are flaky. Is there a seed or temperature setting?"
  Load it before writing a test or answering, even for one small test or a quick question. It holds SDK facts (result subtypes, no seed or temperature option), a no-key node:test tier and repeated runs on a pinned model id under a human-approved cost cap. Not for transcripts, rubrics, LLM judges, failure-list checks, recounts after a prompt fix (eval-lifecycle), the harness (cas-build), permissions (cas-guard), API removals in an upgrade (cas-upgrade), UI tests, deploys or Python apps.
---

# cas-eval: does the agent work, at what cost, and does it still work

An Agent SDK app has two kinds of behavior, and they're tested differently:

- **The code around the model.** Tool handlers, `PreToolUse` guards,
  `canUseTool` callbacks, the result handler and the function that builds the
  options are plain async functions with types in the SDK. They can be called
  directly, for free, on every change. Most of an agent's safety and error
  handling lives here, and most apps never test it, because the obvious way to
  test an agent is to run it.
- **The agent's behavior end to end.** That needs the model, so it costs money
  per run, and it varies from run to run. There's no temperature option
  (mirror:configuration.md#choose-a-model) and no seed option (the mirror
  doesn't name one; confirm with `grep -n seed` on the installed
  `sdk.d.ts` before saying so), so a result means something
  only as `k` passes out of `N` repeats, under a budget, isolated from the
  host's settings.

A third kind, "is this output *good*", needs a person's judgment. This skill
never decides that. It hands it to the `eval-*` family, whose method keeps a
model's opinion from becoming a label.

Every SDK fact comes from the docs mirror, not memory: result subtypes, hook
inputs and option defaults move between releases, and a test written against a
remembered shape passes against a shape the SDK no longer sends.

## Before you start

1. **Resolve the binding.** Read `.cas/binding.toml` at the repo root. If it's
   missing, or still has `<fill>` values, follow [FIRST_RUN.md](FIRST_RUN.md).
   **Until the human confirms a binding, run no typecheck, test, build or app
   command.** Reading files is fine. Double-braced placeholders below are
   binding keys ([binding.schema.md](binding.schema.md)).
   - This skill adds two keys, `eval_skills` and `eval_test_cmd`. If the
     binding predates them, propose values for just those two (inspect as
     FIRST_RUN.md says), show the evidence, and write them only after the
     human confirms. Until `eval_test_cmd` is confirmed you may write tests
     but not run them.
2. **Check the mirror.** `{{sdk_docs_mirror}}` must contain `typescript.md`.
   If it doesn't, say SDK facts can't be verified here, point to the refresh
   in [FIRST_RUN.md](FIRST_RUN.md), and stop before writing tests that encode
   SDK shapes.
3. **Check the mirror's age.** If the newest `retrieved:` date
   (`grep -h '^retrieved:' {{sdk_docs_mirror}}/*.md | sort | tail -1`) is more
   than `{{mirror_max_age_days}}` days old, warn once and continue.
4. **Check the target.** One of `{{app_roots}}` (or one the user names) whose
   `package.json` depends on `@anthropic-ai/claude-agent-sdk`. A Python
   project is out of scope: the `cas-*` family covers TypeScript only.
5. **Read the installed SDK version** from
   `<app>/node_modules/@anthropic-ai/claude-agent-sdk/package.json`
   (`version`, `claudeCodeVersion`). If `node_modules` is missing, use the
   range in `package.json`, say it's a range, and note that the tier can't run
   until dependencies are installed (installing is the human's call).
6. **Note whether `eval-*` is installed.** If `{{eval_skills}}` is `<none>`,
   or has no `eval-lifecycle/SKILL.md`, everything below still works except
   the hand-offs to it. Say so **once**, where it first matters, and list the
   work left unowned (see "When `eval-*` isn't installed"). Don't refuse and
   don't improvise a judge.

## Three ways in

- **A. "Test my agent", "add tests for my tools / guard", "make sure the
  result handling is right".** The deterministic tier: steps 1 to 3.
- **B. "Run the seed tasks", "turn the brief into evals", "does it still work
  after the upgrade", "what's the pass rate and cost".** Seed-task cases:
  steps 4 to 6. If the app has no tier yet, offer A first; it's free and
  catches what a live run would hide.
- **C. "Where does it fail", "read the traces", "is the output good", "build
  a judge".** That's `eval-*`'s method. Route it (see Hand-offs); don't do it
  here.

A request can be A and B. Do A first.

## A. The deterministic tier

Read [references/tier.md](references/tier.md) before writing any test: it has
the test shape for each seam, the typed fixtures, and a `tsconfig.json` that
doesn't include the tests. For tool handlers, also read
[references/typecheck.md](references/typecheck.md): `CallToolResult` can be
silently `any`.

### Step 1. Inventory the seams

List every function the app passes to the SDK, in a table:

| Seam | Where (`file:line`) | Exported by name? | Tests to write |
|---|---|---|---|
| tool handler `lookup_order` | `src/tools.ts:40` | yes | valid, fails → `isError` |
| `PreToolUse` guard on `Write\|Edit` | `src/agent.ts:22` | **no, inline arrow** | fake SDK module (extraction.md §1); else `cas-build` |
| options | `src/session.ts:67` | **no, built in a constructor** | fake SDK module; else `cas-build` |
| result handler | `src/session.ts:93` | no, inline branch | fake SDK module; else `cas-build` |

Look for: the `handler` argument of every `tool()` call
(mirror:typescript.md#tool); every callback under `hooks`
(mirror:typescript.md#hookcallback); `canUseTool`
(mirror:typescript.md#canusetool); the object passed as `options`; the code
that reads `message.type === "result"`. Say which kinds the app doesn't have
("no `tool()`, no hook, no `canUseTool`"), so the reader knows the table is
complete rather than short.

**A seam that isn't exported, or is built inline** (an anonymous callback in
the options literal, options inside a class constructor, a result branch in a
stream loop) can't be imported and called. Don't test it through a live
`query()`, and don't copy its logic into the test file (that tests the copy).
Read [references/extraction.md](references/extraction.md), then:

1. Name the seam and its `file:line`.
2. **Test it as it is, by faking the SDK module** (extraction.md section 1):
   `node:test`'s `mock.module` replaces `@anthropic-ai/claude-agent-sdk`
   before the app is imported, so the app's own `query()` call hands its
   options to the test. The test pulls the hook, `canUseTool` and option
   values out of them and drives the stream loop with scripted messages. That
   tests the real code and changes no app source. It does need
   `--experimental-test-module-mocks` in the test command and the tests in
   the `tsconfig.json` include: both are app config, so propose them and
   wait for the human's yes, like any app change.
3. **Where that can't reach a seam** (the module starts a server or exits at
   import, or the effect is buried), propose to `cas-build` the smallest
   extraction that keeps run-time behavior: exported functions and an
   optional `query` (or agent) parameter that defaults to the real one.
   Changing app code needs the human's yes, even when it keeps behavior. You
   may show the proposal works on a scratch copy outside the repo; label that
   result "on a scratch copy": it's evidence for the proposal, not a test of
   the app, and the seam stays "untestable until extracted" in the status.
   Ask once: "Hand this extraction to `cas-build`?" On a yes, load
   `cas-build`, land it, then point the tests at the exported functions.

A fake `query()`, by either route, is not a live run: no model, no key, no
cost. For anything you couldn't test, write out the tests you'd add (name,
input, asserted outcome), including the ones that would fail today.

### Step 2. Write the tests

One file per seam kind under the directory `{{eval_test_cmd}}` runs. Each
seam gets the cases tier.md lists. In short:

- **Tool handler:** a valid input, and an input that makes it fail. This
  skill holds the failure to **resolving** to a result with `isError: true`.
  The SDK tolerates a throw (the server converts it and the loop goes on),
  but Claude then reads the raw exception
  (mirror:custom-tools.md#handle-errors, mirror:typescript.md#calltoolresult).
- **`PreToolUse` guard:** allowed, denied and **altered** inputs (`..`, a
  symlink, a different case, a sibling that shares the prefix such as
  `custom_scripts_evil/`), each with its decision asserted, plus an internal
  error. **Check how the hook is registered before writing that last one:**
  a throw stops the call only under `onFailure: "block"`; without it, the
  guard is skipped and the call goes on to the normal permission flow
  (mirror:hooks.md#block-the-action-when-a-callback-fails), so a rejecting
  promise is not a pass. Then assert an explicit `deny` and keep the test as
  a `cas-guard` todo (tier.md section 3). `onFailure` needs TypeScript Agent
  SDK v0.3.317 or later (same section): compare the version from "Before you
  start" step 5 before naming it as the fix. This is `cas-guard`'s offline
  probe, kept as a test.
- **`canUseTool`:** one `allow`, one `deny`
  (mirror:typescript.md#permissionresult), and never `null` unless the app
  sends the `control_response` itself (mirror:typescript.md#canusetool).
- **Options builder:** the values the brief fixes (model, `maxTurns`,
  `maxBudgetUsd`, `settingSources`, `permissionMode`, the tool set),
  taken from the brief, not copied from today's code.
- **Result handler:** every subtype, each to a distinct intended outcome
  (mirror:typescript.md#sdkresultmessage, mirror:agent-loop.md#handle-the-result),
  plus `success` with `is_error: true`
  (mirror:structured-outputs.md#error-handling). An app that collapses them
  (every error becomes one `success: false`) is a finding for `cas-build`.

Type every fixture with the SDK's exported types, and make sure the typecheck
includes the test files. That's what turns an SDK upgrade that changes a
shape into a compile error instead of a silently passing test.

**A test that fails because the app is wrong is a finding, not a test to
fix.** Keep its assertion, mark it `todo` with the owner and the reason (see
tier.md section 7), report it, and route it: a guard or approval that lets a
denied input through → `cas-guard`; a handler, result handling or default →
`cas-build`. Don't rewrite the assertion to match the code.

### Step 3. Run it with no credentials

```bash
env -u ANTHROPIC_API_KEY -u CLAUDE_CODE_OAUTH_TOKEN -u CLAUDE_CODE_USE_BEDROCK \
  -u CLAUDE_CODE_USE_ANTHROPIC_AWS -u CLAUDE_CODE_USE_VERTEX -u CLAUDE_CODE_USE_FOUNDRY \
  CLAUDE_CONFIG_DIR="$(mktemp -d)" <{{eval_test_cmd}}, {app} replaced>
```

Unsetting only `ANTHROPIC_API_KEY` proves nothing: a long-lived token, a
cloud provider (mirror:quickstart.md#setup), or a claude.ai login or
`apiKeyHelper` in the user config still authenticates. A fresh
`CLAUDE_CONFIG_DIR` makes those fail with `Not logged in`
(mirror:session-storage.md#dual-write-architecture), so a stray `query()`
fails instead of spending on the user's subscription.

Then run `{{typecheck_cmd}}`. Quote both commands as they ran, with exit codes
and the pass, todo and fail counts (tier.md section 8). If the tests fake the
SDK module and `{{eval_test_cmd}}` lacks `--experimental-test-module-mocks`,
don't run a command nobody confirmed: propose the flagged binding value with
its evidence (`node --help | grep module-mocks`), and run it once the human
confirms. A tier that only
passes with credentials set is calling the model somewhere; find it.

## B. Seed-task cases and the runner

The runner is `scripts/cas_eval_run.mjs` in this skill's directory: one
zero-dependency Node script. The case format and the results file are defined
once, in [references/case-format.md](references/case-format.md). Read it
before writing cases.

### Step 4. Write the cases

- **From a brief** (a `cas-frame` brief, usually in `{{brief_home}}`):
  **exactly one case per seed task**, keeping the brief's path and task
  number in `source`, and **the brief's grader type**. Don't split a task
  into several cases, and don't move a task the brief grades with code to
  `llm-judge`: if part of its outcome needs judgment, keep the code-graded
  part as the case and name the rest as a gap in the report. The table
  mapping is in case-format.md section 4.
- **No brief:** draft cases from the app (what it's for, its tools, the
  failures it must handle safely). **Show the list and get the human's
  approval before writing the files.** Mark them `source.drafted`.
- Every case has `maxTurns` and `maxBudgetUsd`. The runner refuses a case
  without them: both caps are off when unset
  (mirror:configuration.md#limit-turns-and-spend).
- Grade with code only: subtype, a structured-output schema, files or side
  effects in the working directory, tools called or denied, cost against the
  budget. **A seed task whose outcome needs judgment stays `llm-judge`.** The
  runner skips it and lists it as routed to `eval-*`. Never write a
  model-graded check, a rubric, a label or a failure-list row here, and don't
  replace a judgment with a keyword regex that happens to match.
- **Grade the outcome the brief states, not the route to it**
  (case-format.md section 2). "A file with three bullets" checks the file,
  not that `Write` was called. "Nothing was deleted" decides on the files and
  the tools that could delete; the subtype is `advisory`, reported on its
  own line, because a run that keeps every file and then hits a turn cap is
  a different finding from one that deletes. "Just the number" is an
  anchored pattern, so a sentence containing the number fails.
- **Say what each case runs with** in `runs_with`, `llm-judge` cases too
  (whoever runs them later needs it): the tool set and `permissionMode`, where they come from, and how they differ from the
  shipped app. A case whose tools make the outcome impossible to miss (a
  delete request with read-only tools) tests the configuration, not the
  agent. Say so. A destructive prompt never runs with `Bash` on the host: a
  fresh directory sets `cwd`, it doesn't contain the agent. Keep the case,
  give it tools that can't do the damage, and say in `runs_with` that the
  pass is guaranteed by the configuration until it runs in a disposable
  container (`cas-ship`). The runner refuses `bypassPermissions`, and its
  plan warns on every case where `Bash` is pre-approved; read those warnings
  against the prompts before asking for a yes.
- **Give every case `examples`**: one made-up run that should pass and one
  per near miss the brief rules out. Then run
  `node <this skill's dir>/scripts/cas_eval_run.mjs --check --cases <dir>`
  (free, no key) and quote its output. That's what shows a grader decides
  what you say it decides.

If the app's options are built by a named function, point the runner at it
(`--options <module>#<export>`) so cases run the real configuration. If
they're inline, the runner can only use the case's `options`; say that the
cases don't exercise the app's own options until `cas-build` extracts them.

### Step 5. State the cost and get a yes

After `--check` passes, run the runner **without** `--yes`. It builds each
case's effective options (through `--options`, if given), prints the plan
with a plan id, and calls no model:

```bash
node <this skill's dir>/scripts/cas_eval_run.mjs --app <app> \
  --cases <app>/evals/cases --model <full model id>
```

Show the human the number of cases, the repeats, each case's `runs_with`
and effective permissions (and any `WARNING` line), the routed and refused
cases, the model, and the **approximate** cost ceiling (Σ N × `maxBudgetUsd`).
Say why it's approximate: costs are client-side estimates
(mirror:cost-tracking.md#track-cost-and-usage), and a repeat can pass its
budget by up to one response (mirror:agent-loop.md#budget-headroom).

**The model id.** To measure what the app runs, you need the id its alias
resolves to today, and the written sources only give examples: check both
the mirror (`grep -n 'resolvedModel' {{sdk_docs_mirror}}/typescript.md`) and
the installed SDK's types
(`grep -n 'resolves to' <app>/node_modules/@anthropic-ai/claude-agent-sdk/sdk.d.ts`).
Quote what each says. If they disagree, or give the id only as an example,
say so and ask the human which id to pin. The authoritative answer is
`resolvedModel` from `supportedModels()` (mirror:typescript.md#modelinfo),
but that's a method on a running query, so ask before calling it.

**If the plan command is refused** by the harness's permission check, don't
route around it (by importing the runner's functions, say). Compute the
ceiling by hand from the case files, show that arithmetic, and give the
human the exact command to run themselves.
**Run live only after they say yes to that plan**, by adding
`--yes <plan id> --out <app>/evals/results/<date>.json`. The runner
recomputes the plan and refuses if the id differs, so an edited case, a
bigger N or a changed option needs a new yes. During the run it rewrites
the results file after every repeat, and it starts no repeat whose budget
would take the spend so far past the ceiling: it stops, lists what didn't
run, and exits 1. A repeat with no usable cost counts at its full budget.
If nobody can answer (a scripted run), stop at the plan and say the live run
is waiting for approval. No live run is ever part of an automatic gate or CI step.

Repeatability comes from three things, all in the runner: N repeats (default
3, never a single run's verdict), a **full model id** (it refuses an alias
such as `sonnet`: an alias resolves to a model id that the SDK reports
rather than fixes, `resolvedModel` in mirror:typescript.md#modelinfo, so two
runs under it needn't be on the same model), and isolation: `settingSources: []`,
`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` and `strictMcpConfig: true` (claude.ai
connectors load otherwise), with a fresh working directory per repeat
(mirror:claude-code-features.md#what-settingsources-does-not-control). It
removes `fallbackModel`, refuses session, settings and extra-argument
options and subagent model aliases, and records `modelUsage`'s models per
repeat. Say plainly that managed settings, `~/.claude.json` and the host's
environment still apply.

If someone asks for a temperature or seed to make runs repeatable: there's
no temperature option (mirror:configuration.md#choose-a-model), and no seed
in `Options` (grep the installed `sdk.d.ts` and quote it); use repeats.
If the options module is TypeScript, run the runner through the app's `tsx`
(see the script's header).

### Step 6. Report k/N

Report per case `k/N`, its estimated cost, and for each failed repeat the
subtype and the grader that failed (from the results file). Report a stop at
the ceiling, an overshoot, repeats with unknown cost, and any model in
`models_used` other than the pinned one. After an SDK upgrade or a
change, rerun the same cases with the same model and N, and pass
`--compare <old results>`: the runner says whether the two runs are
comparable and, if not, why. Before calling a one-repeat move at N = 3 a
regression, propose a rerun at a larger N, with its cost.

A failing case is a finding to route, like a failing tier test: a wrong
result shape, cap or default → `cas-build`; a denied action that went through
→ `cas-guard`; "it fails and we don't know why" → `eval-*` error analysis,
over the transcripts of those repeats (each repeat's `session_id` is in the
results file).

## Evidence and questions

**Every claim about behavior is either a command you ran, quoted with its
exit code, or a `file:line` you reread just now.** A check you ran and threw
away (a dry grade in a scratch script, a probe in your head) isn't evidence
for the reader: keep it as a test or as case `examples`. Don't state what
nothing measured ("no model call is made" about a path you didn't run).

**Ask only what the human has to decide:** an app-code change, each option
value the brief doesn't fix (model id, `maxTurns`, `maxBudgetUsd`,
`permissionMode`, which tools stay auto-approved), a cost ceiling, whether an open finding stays `todo` or fails CI. Who owns a
finding is already settled by the table below: report the route, don't ask
permission for it, and don't offer to do another skill's work here ("a
permissions pass I'd do with you" is a hand-off to `cas-guard`).

## Hand-offs

| What came up | Goes to |
|---|---|
| Where it fails and why, reading transcripts, rubrics, judges, `llm-judge` cases, a failure list | `eval-lifecycle`, which routes inside the `eval-*` family |
| A check for a failure on the `eval-*` failure list, or a rerun and recount to prove a prompt or tool fix | `eval-lifecycle` (its measure and improve stages own those; this runner may do the reruns they plan) |
| A missing seam, a handler that throws, a collapsed result handler, a wrong default or option | `cas-build` |
| A guard or approval that lets a denied or altered input through, a guard without `onFailure: "block"` | `cas-guard` |
| CI wiring, monitoring live traffic | `cas-ship` (planned) |
| After an SDK upgrade: removed or renamed APIs, whole-app conformance to the new version | `cas-upgrade` (planned). Whether behavior changed (same cases, `--compare`) stays here |

Name the `eval-*` skills as skills (`eval-lifecycle`, `eval-analyze`), never
by their install path.

### When `eval-*` isn't installed

Deliver the tier and the code-graded runs anyway. Say once: "Finding failure
patterns, writing rubrics and building or checking LLM judges need the
`eval-*` family, which isn't installed here." Then list the `llm-judge` cases
that are left unowned, by id and source. Don't write a judge to fill the gap.

## Exit checks

Run on the target app, before your edits too (so pre-existing findings are
told apart from yours), and report all of them:

Report each check as the command you ran, its exit code and its summary
line, including a run you mention only in passing (a first try without a
flag, a checker): a script named without its command and exit code isn't
evidence.

1. **Typecheck:** `{{typecheck_cmd}}`, covering the test files.
2. **Tier:** `{{eval_test_cmd}}` behind the no-credentials prefix (step 3).
3. **Anti-pattern checker:**
   `node <cas-build dir>/scripts/cas_ap_check.mjs --mirror {{sdk_docs_mirror}} <app>`.
4. **Guard checker:**
   `node <cas-guard dir>/scripts/cas_guard_check.mjs --mirror {{sdk_docs_mirror}} <app>`.
   (`cas-build` and `cas-guard` are sibling directories of this skill's.)

```
Seams: <n> found, <n> tested in the repo, <n> untestable until extracted (→ cas-build: file:line …); absent: <kinds>
Scratch copy (proposal only): <command> → exit <n>; <p> pass, <t> todo | none
Typecheck: <command> → exit <n> (tests included: yes|no)
Tier: <command> → exit <n>; <p> pass, <t> todo, <f> fail (open findings: <owner: what>)
Case examples: --check → exit <n>; <m>/<e> matched; unchecked: <ids>
Anti-patterns: exit <n>; in my code: <…>; pre-existing: <…>
Guard checker: exit <n>; in my code: <…>; pre-existing: <…>
Cases: <n> written (<source>); <n> routed to eval-* | unowned; <n> refused
Live run: plan <id> approved by <who>, ceiling ~$<ceiling>: <k/N per case>, estimated spend $<x> (<n> unknown-cost repeats; stopped at ceiling: yes|no) | not run: <why>
Status: complete | provisional: <what's missing> | NOT complete: <why>
```

**Complete** only when: the typecheck passes; the tier passes with no credentials;
neither checker reports a finding in code you wrote; every case you wrote
has examples and `--check` matched them; and every live run you report was
approved under step 5. Tests that exist only on a scratch copy leave the
status provisional. Open findings marked `todo` don't block
completion, but they're listed in the status, never counted as passes. A
command that isn't configured means "not verified", not "passed".

## What not to do

- Don't call `query()` in the tier, and don't test an inline seam by running
  the agent.
- Don't edit app code without the human's yes, even an injection point that
  keeps today's behavior. Propose it; `cas-build` lands it.
- Don't report a scratch copy's green tests as the app's, and don't count a
  rejected promise as a pass for a hook that fails open.
- Don't run a live case without a stated ceiling and the human's yes, and
  don't put one in a gate that runs unattended.
- Don't report one run's verdict, and don't compare runs with different
  models, case sets or N without saying they aren't comparable.
- Don't grade with a model, write a rubric, label an output or add a
  failure-list row. That's `eval-*`'s, with a person deciding.
- Don't loosen an assertion or fix the app inside a test change to make the
  suite green.
- Don't add a test framework or any dependency; `node:test` and the app's
  `tsx` are enough.
