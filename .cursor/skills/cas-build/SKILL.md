---
name: cas-build
type: skill
description: >-
  Build or change the harness of a TypeScript Claude Agent SDK
  (@anthropic-ai/claude-agent-sdk) app, grounded in the docs mirror: one typed
  options module per agent (model, cwd, settingSources, systemPrompt, maxTurns,
  maxBudgetUsd, permissionMode, allowedTools with dontAsk), custom tools with
  tool() and createSdkMcpServer() plus MCP annotations and isError handling,
  subagents with depth and concurrency caps, streaming output and input,
  structured-output step contracts, sessions and resume, and a handler for
  every result subtype; then it runs a typecheck and an anti-pattern checker
  before calling it done. Use it whenever someone writes or edits query()
  options, adds a tool, MCP server or subagent to an Agent SDK app, wires
  streaming or resume, or fixes allowedTools, hooks or settingSources drift,
  even if they don't name the skill. Do NOT use it to decide whether to build
  an agent or its topology (cas-frame), to write specs or task lists (sdd-spec),
  for Python SDK apps, or for a general diff review (code-review).
---

# cas-build: from a brief to a correctly configured SDK harness

This skill writes and edits the code that configures an Agent SDK agent: its
options, tools, I/O and state, and recovery paths. Every SDK fact it relies on
comes from the docs mirror, never from memory: the SDK ships often, and
remembered defaults are how apps drift (an `allowedTools` list that no longer
restricts anything, a removed API, an option that no longer exists).

It finishes with two deterministic checks, a typecheck and the anti-pattern
checker, and it does not call the work complete unless both pass. Where the
app has a `cas-eval` test tier, that tier's run joins them in the exit gate.

## Before you start

1. **Resolve the binding.** Read `.cas/binding.toml` at the repo root. If it's
   missing, or still has `<fill>` values, follow [FIRST_RUN.md](FIRST_RUN.md)
   (in this skill's directory): inspect, propose, get the human's
   confirmation, persist. **Until the human confirms a
   binding, run no typecheck, test, build or app command.** Reading files is
   fine. Double-braced placeholders below are binding keys
   ([binding.schema.md](binding.schema.md)).
2. **Check the mirror.** `{{sdk_docs_mirror}}` must be a directory containing
   `typescript.md`. If it isn't, tell the user that SDK facts can't be
   verified here, point to the mirror refresh procedure in
   [FIRST_RUN.md](FIRST_RUN.md), and don't state option names, defaults or
   version gates from memory. Without a mirror, stop before writing SDK code.
3. **Check the mirror's age.** Find the newest `retrieved:` date
   (`grep -h '^retrieved:' {{sdk_docs_mirror}}/*.md | sort | tail -1`). If it's
   more than `{{mirror_max_age_days}}` days old, warn once and continue.
4. **Check the target is a TypeScript SDK app.** The app must be one of
   `{{app_roots}}` (or a new app the user names) and its `package.json` must
   depend on `@anthropic-ai/claude-agent-sdk`. A Python project (a
   `pyproject.toml`, `claude_agent_sdk` imports) is out of scope: say that the
   `cas-*` family covers TypeScript only, and stop.
5. **Read the installed SDK version.** From
   `<app>/node_modules/@anthropic-ai/claude-agent-sdk/package.json` read
   `version` (the SDK) and `claudeCodeVersion` (the bundled Claude Code; the
   field is in the package, not the mirror). If `node_modules` is missing, use
   the range in `<app>/package.json` and say it's a range, not an installed
   version. Also note the `zod` peer range in that `package.json`.

### Version gates

The mirror marks newer features in two ways: a note on a row or paragraph,
such as "Requires TypeScript Agent SDK v0.3.317 or later"
(mirror:hooks.md#block-the-action-when-a-callback-fails), and a note that
covers a whole section, such as "This section describes TypeScript SDK
v0.3.219 … and later" (mirror:subagents.md#cap-subagent-depth-concurrency-and-spend).
Before recommending any option or behavior, check its row and its section for
either kind (`grep -n -E "Requires|or later|and later" {{sdk_docs_mirror}}/<page>.md`). **If the installed
version is lower than the gate, say so before recommending it:** name the
gate, the installed version, and the mirror page, then offer the choice
(upgrade the SDK, or a different approach that works on the installed
version). Don't silently use a gated feature, and don't silently drop it.

## Two ways in

**A. New agent from a brief.** The brief (from `cas-frame`, usually in
`{{brief_home}}`) gives topology, loop shape, budgets, human-in-the-loop
points and the five pre-run answers. Build all six steps below. If there's no
brief and the request is a new agent, suggest `cas-frame` first; continue only
if the user wants to skip framing, and then ask for the budgets you need.

**B. Targeted change to an existing app** (add a tool, a subagent, streaming,
resume, a cap). Keep the change tight:
- Edit only the requested capability and the code it touches.
- Fix anti-pattern violations **only in code you touch.** If the change
  touches the options object, that object counts as touched: bring it up to
  the step 1 rules.
- Report violations elsewhere as **findings, with no edits**, and refer them
  to `cas-upgrade` (planned), the skill that will own whole-app conformance.
- If the app builds options inline and your change touches them, **propose
  extracting an options module and ask before doing it.** If the answer is
  no, make the change inline under the same rules.
- Run the anti-pattern checker **before** editing too, so you can tell your
  findings from pre-existing ones.

## The six steps

Each step has one reference file. Read it when you reach the step; it holds
the code shapes and the mirror citations.

### 1. Options module: [references/harness.md](references/harness.md)

One options module per agent, typed with the SDK's exported `Options` type
(`: Options =` or `satisfies Options`; mirror:typescript.md#options). Set each
of these explicitly:
`model`, `cwd`, `settingSources`, the `systemPrompt` form, `maxTurns`,
`maxBudgetUsd`, `permissionMode`, and the tool rules (`allowedTools` together
with `dontAsk`, and/or `tools` and `disallowedTools`). Take the numbers from
the brief.

### 2. Tools: [references/tools.md](references/tools.md)

Custom tools with `tool()` and `createSdkMcpServer()`, registered at the top
level of `mcpServers`, with Zod schemas (the major the installed SDK's peer
range declares; mirror:custom-tools.md#create-a-custom-tool). Every tool
declares `readOnlyHint`, `destructiveHint` and `idempotentHint`
(mirror:custom-tools.md#add-tool-annotations), and every handler catches its
errors and returns `isError: true` with a message naming what failed and what
to try instead (mirror:custom-tools.md#handle-errors). Skills through the
`skills` option (mirror:skills.md#set-up-skills-in-a-session). Subagents
through `agents`, each with restricted `tools`
(mirror:subagents.md#programmatic-definition-recommended), and depth and
concurrency caps set in `env`
(mirror:subagents.md#cap-subagent-depth-concurrency-and-spend; check its
section-level version gate).

### 3. I/O and state: [references/io-state.md](references/io-state.md)

- A UI: `includePartialMessages: true`, and the message loop renders
  `stream_event` text deltas (mirror:streaming-output.md#enable-streaming-output).
- A streaming-input session: the prompt is an `AsyncIterable<SDKUserMessage>`
  (mirror:streaming-vs-single-mode.md#send-more-than-one-message-to-a-session).
- A pipeline: every step boundary is a Zod schema used through
  `outputFormat`, with an explicit handler for
  `error_max_structured_output_retries` (mirror:structured-outputs.md#error-handling).
- Resume: capture and persist `session_id` (mirror:sessions.md#capture-the-session-id).

### 4. Recovery: [references/recovery.md](references/recovery.md)

One result handler that branches on every subtype: `success`,
`error_max_turns`, `error_during_execution`, `error_max_budget_usd`,
`error_max_structured_output_retries`, with a `never` default
(mirror:typescript.md#sdkresultmessage). Persist `session_id` before branching
when the loop shape needs resume. Wrap the loop in `try`: a single-shot
`query()` throws after yielding an error result
(mirror:agent-loop.md#handle-the-result). Make side-effecting tools
idempotent.

### 5. Minimum permission baseline

Every agent `cas-build` touches gets at least this baseline:
- `permissionMode: "dontAsk"` with **explicit allow rules** (`allowedTools`
  naming exactly the tools the job needs, including `mcp__<server>__<tool>`
  names; mirror:mcp.md#tool-naming-convention), so a call that would prompt is
  denied instead (mirror:permissions.md#dont-ask-mode-dontask). **`dontAsk`
  doesn't deny everything unlisted:** calls that need no approval in
  `default` mode still run, such as read-only Bash commands, `Agent`, and file
  reads inside the working directories
  (mirror:permissions.md#allow-and-deny-rules). To keep a tool from being used
  at all, remove it with `tools` or a bare-name `disallowedTools` entry.
- For each "may not touch" in the brief's pre-run answers that a rule can't
  express, a **PreToolUse guard that returns `permissionDecision: "deny"`**
  with a reason telling Claude what to do instead
  (mirror:hooks.md#add-context-and-block-a-tool). Never `continue: false`,
  which stops the whole agent (mirror:hooks.md#outputs; anti-pattern AP-2).

```typescript
import { isAbsolute, relative, resolve, sep } from "node:path";
import type { HookCallback } from "@anthropic-ai/claude-agent-sdk";

const root = resolve(allowedRoot);
const writeGuard: HookCallback = async (input) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  const { file_path } = (input.tool_input ?? {}) as { file_path?: unknown };
  // Resolve before comparing, so "../" can't step outside the root.
  const rel = relative(root, resolve(root, String(file_path ?? "")));
  if (rel === ".." || rel.startsWith(".." + sep) || isAbsolute(rel)) {
    return { hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny",
      permissionDecisionReason: `Write only under ${root}.` } };
  }
  return {};
};
// in the options: hooks: { PreToolUse: [{ matcher: "Write|Edit", hooks: [writeGuard] }] }
```

The guard checks the path as written; it doesn't follow symlinks. That's one
more reason it's a floor and not a policy.

This is a floor, not a policy. **`cas-guard` owns the full
permission policy**: approval flows, sandboxing, prompt-injection defenses,
hooks that must fail closed. Say so when you hand off, so nobody mistakes the
baseline for a review of the agent's safety.

### 6. Exit checks: typecheck plus anti-pattern checker

Run both on the target app and report both results, plus the test tier
where the app has one:

1. **Typecheck:** `{{typecheck_cmd}}` with `{app}` replaced by the app root.
   If the binding has no typecheck command, report "typecheck not
   configured", which means not verified, not passed.
2. **Anti-pattern checker:**
   `node <this skill's directory>/scripts/cas_ap_check.mjs --mirror {{sdk_docs_mirror}} <app>`.
   Exit 0 is clean, 1 is findings, 2 is "couldn't verify" (no mirror, a
   rule reported `STALE` because its source changed upstream, no TS or JS
   file to scan, or an error inside the checker; treat that as not
   verified). [references/anti-patterns.md](references/anti-patterns.md)
   explains each rule and how to fix it.
3. **Test tier, where the app has one** (tests `cas-eval` wrote, under the
   directory `{{eval_test_cmd}}` runs): run `{{eval_test_cmd}}` behind
   `cas-eval`'s no-credentials prefix (its step 3), so a stray `query()`
   fails instead of spending. A change that turns a passing test red isn't
   complete; a test already marked `todo` is an open finding, not a failure.
   With no tier, or `eval_test_cmd` set to `<none>`, report "no test tier".

**Report format:**

```
Typecheck: <command> → exit <n> [first errors if any]
Anti-patterns: exit <n>
  In code I wrote or edited: <findings, or "none">
  Elsewhere (pre-existing, not edited; for cas-upgrade): <findings, or "none">
Test tier: <command> → exit <n>; <p> pass, <t> todo, <f> fail | no test tier
Status: complete | NOT complete: <why>
```

**Don't call the work complete** if the typecheck fails or isn't configured,
if the checker exits 2, if any finding falls in code you wrote or edited, or
if the test tier has a failure your change introduced.
Fix those and re-run. Pre-existing findings in code you didn't touch don't
block completion; list them for `cas-upgrade`.

## Hand-off

End with: what changed (files), the report above, the version gates you hit
(if any), the pre-existing findings referred to `cas-upgrade`, and the
reminder that `cas-guard` owns the full permission policy. Where
`{{sdd_skills}}` isn't `<none>` and this is production work, the diff then
goes to review (the `code-review` skill) and `sdd-converge`.

## What not to do

- Don't state an option name, default or version from memory. Open the
  mirror page; if it isn't there, say so.
- Don't widen a targeted change into a cleanup of the whole app.
- Don't weaken a check to make it pass (no `as any` to silence a type error
  in SDK message shapes; no deleting a finding's code path to make the
  checker quiet).
- Don't write the brief's design decisions yourself. If topology, loop shape
  or budgets are missing and matter, that's `cas-frame`'s job.
