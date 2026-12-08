# Harness: the options module

Step 1 of `cas-build`. One typed **options module per agent**: the single place
that builds the SDK `Options` object for that agent. Everything else in the
app imports it. Citations point into `{{sdk_docs_mirror}}`; open the heading
before relying on a detail.

## Why one module

- Every option the agent runs with is visible in one diff, so reviews catch
  drift (a dropped cap, a new tool) instead of hunting through call sites.
- The anti-pattern checker (`scripts/cas_ap_check.mjs`) reads options objects
  typed as the SDK's `Options`. A module it can see is a module it can check.
- Tests and evals can build the exact options production uses.

## Shape

Type the object with the SDK's exported `Options` type, either
`const x: Options = { ... }` or `{ ... } satisfies Options`. Both forms are
what the checker looks for. Per-request values (a user's `cwd`, a `resume`
ID) come in as factory arguments, so the object stays a literal:

```typescript
// <app>/src/agents/<agent-name>.options.ts
import type { Options } from "@anthropic-ai/claude-agent-sdk";

export interface ReviewerRun {
  cwd: string;          // workspace this run may touch
  resume?: string;      // session_id from a previous run, if continuing
}

export function reviewerOptions(run: ReviewerRun): Options {
  const options = {
    model: "<model alias or full ID>",                 // pin it; see "model" below
    cwd: run.cwd,
    settingSources: [],                                 // load no user/project/local settings
    systemPrompt: {
      type: "preset",
      preset: "claude_code",
      append: "You review pull requests. Report findings; never edit files.",
    },
    maxTurns: 12,                                       // from the brief's Budgets
    maxBudgetUsd: 0.75,                                 // from the brief's Budgets, with headroom
    permissionMode: "dontAsk",                          // calls that would prompt are denied, not prompted
    allowedTools: ["Read", "Grep", "Glob"],             // pre-approved
    disallowedTools: ["Bash", "Write", "Edit"],         // removed from context
    env: { ...process.env },                            // env REPLACES the subprocess env; keep PATH
    resume: run.resume,
  } satisfies Options;
  return options;
}
```

Call it where the loop starts: `query({ prompt, options: reviewerOptions(run) })`.

## The keys `cas-build` always sets (spec BD-2)

Set each one **explicitly**, even when you'd pick the default. An omitted key
silently takes a default that can change between SDK releases.

| Key | What to decide | Mirror |
|---|---|---|
| `model` | Pin an alias or a full model name. Without it the session starts on Claude Code's default model, which can change under you. Consider `fallbackModel` for overload; in TypeScript a fallback equal to `model` throws at startup | mirror:configuration.md#choose-a-model |
| `cwd` | The directory the agent works in. It also decides which project settings, hooks and skills load and which project stored sessions belong to. There is no setter: a new `cwd` means a new session. `additionalDirectories` grants file access elsewhere | mirror:configuration.md#set-the-working-directory |
| `settingSources` | Omitting it is **not** "no settings": `query()` then reads the same user, project and local settings, CLAUDE.md files and `.claude/` skills, agents and commands as the CLI. Pass `[]` for reproducible runs and evals, plus `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` in `env`, because `~/.claude.json` and auto memory load even with `[]`; pass `["project"]` only when the agent should pick up the project's CLAUDE.md, skills and hooks | mirror:claude-code-features.md#control-filesystem-settings-with-settingsources |
| `systemPrompt` | Choose the form deliberately (next section) | mirror:modifying-system-prompts.md#decide-on-a-starting-point |
| `maxTurns` | From the brief. Note `0` means **no limit**, the same as unset | mirror:configuration.md#limit-turns-and-spend |
| `maxBudgetUsd` | From the brief, with headroom: spend can pass the cap by up to one response plus running subagents. `0` is rejected at startup | mirror:agent-loop.md#budget-headroom, mirror:configuration.md#limit-turns-and-spend |
| `permissionMode` | Usually `"dontAsk"` for unattended agents: any call that would prompt is denied instead, while calls that need no approval still run. Omitted, the session starts in `default`, or in `permissions.defaultMode` from settings (Claude Code v2.1.302 or later) | mirror:permissions.md#permission-modes, mirror:permissions.md#available-modes |
| Tool rules | `allowedTools` pre-approves; it does **not** restrict. Restrict with `tools` (availability) or bare-name `disallowedTools`; `dontAsk` denies only calls that would prompt | mirror:custom-tools.md#configure-allowed-tools, mirror:typescript.md#options |

Also set when relevant:
- `env`: replaces the subprocess environment, so spread `process.env` to keep
  `PATH` and friends (mirror:typescript.md#options). Subagent caps go here
  (see tools.md).
- `includePartialMessages`, `outputFormat`, `resume`, `persistSession`: see
  io-state.md.
- `agents`, `mcpServers`, `skills`: see tools.md.
- Multi-tenant hosts: `settingSources: []` alone isn't isolation. The mirror
  says to run each tenant in its own filesystem and also set
  `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` in `env`
  (mirror:claude-code-features.md#control-filesystem-settings-with-settingsources).
  The full hosting story belongs to `cas-ship` (planned).

## System prompt forms

| Form | Use it for | Notes |
|---|---|---|
| `{ type: "preset", preset: "claude_code" }` | A coding tool where a human watches and steers, and Claude Code's defaults fit | Includes Claude Code's tool guidance and safety rules |
| `{ type: "preset", preset: "claude_code", append: "..." }` | The same, plus product rules (standards, output format, domain context) | Lowest-risk customization: nothing is removed (mirror:modifying-system-prompts.md#append-to-the-claude_code-preset) |
| A custom string (or `{ type: "custom", prompt }`) | A different surface, identity or permission model, or a non-coding agent | You replace the tool guidance and safety instructions yourself (mirror:modifying-system-prompts.md#custom-system-prompts). The `{ type: "custom" }` object form has a version gate: check the `systemPrompt` row (mirror:typescript.md#options) against the installed SDK |
| `undefined`, written out | A thin tool-calling loop with no persona, all behavior in the user prompt | The minimal default prompt (mirror:typescript.md#options). Write the key rather than leaving it out, so the choice is visible (AP-8) |

There is no `appendSystemPrompt` option; older code used one. The `append`
field of the preset form replaces it (anti-pattern AP-4).

Write the prompt at the right altitude: the role, the goal, the constraints
the agent can't discover by reading the workspace, and a few canonical
examples. Long lists of edge-case rules make agents brittle; add an
instruction only for a failure you have actually seen.

## Budgets and the result

Caps only help if the app handles what happens when they hit. A run that
reaches `maxTurns` or `maxBudgetUsd` ends with the `error_max_turns` or
`error_max_budget_usd` result subtype; single-shot calls also throw after
yielding that result (mirror:configuration.md#limit-turns-and-spend). The
result handler is step 4 (recovery.md).

## Version gates

Some options and fields carry "Requires ... v0.3.x" or "Requires Claude Code
v2.1.x" notes in the mirror. Before you use one, compare it with the installed
SDK (`node_modules/@anthropic-ai/claude-agent-sdk/package.json`: `version`, and
`claudeCodeVersion` for the bundled Claude Code). If the installed version is
lower, say so before recommending it: name the gate, the installed version and
the mirror page. To find a key's gate, search its row or section, for example
`grep -n "Requires" {{sdk_docs_mirror}}/typescript.md | grep -i "<key>"`.

## Brownfield: options built inline

If an existing app builds options inline inside `query({ ... })` and the
requested change touches them, propose extracting an options module and
**ask before doing it**. If the human says no, make the change inline and
keep the same rules.
