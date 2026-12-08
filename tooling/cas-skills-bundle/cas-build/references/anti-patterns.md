# Anti-patterns AP-1 to AP-8

The rules `scripts/cas_ap_check.mjs` enforces, in readable form. Each one is
drift that has shown up in real SDK apps: code that once worked, or looked
like it worked, and no longer matches the current SDK docs. Citations point
into `{{sdk_docs_mirror}}`; the checker prints each rule's citation as
`page:line`, resolved from the mirror at run time.

Run it: `node <cas-build>/scripts/cas_ap_check.mjs --mirror {{sdk_docs_mirror}} <app-root>`
(or let it read `sdk_docs_mirror` from `.cas/binding.toml`). Exit 0 means clean,
1 means findings, 2 means it couldn't verify: no mirror, a rule whose source
phrase changed upstream (reported as `STALE`), no `.ts`/`.tsx`/`.js`/`.jsx`
file to scan, or an error inside the checker.

## AP-1

**Wrong:** `allowedTools` used as a whitelist, with no `permissionMode:
"dontAsk"`, `tools` or `disallowedTools`.

```typescript
options: { allowedTools: ["Read", "Grep"] }            // other tools fall through to the permission mode
```

**Why:** `allowedTools` pre-approves the listed tools; it does not restrict
Claude to them. Unlisted tools fall through to `permissionMode` and
`canUseTool` (mirror:typescript.md#options). What happens then depends on the
mode, and the default mode has changed between releases
(mirror:permissions.md#permission-modes).

**Right:** pair it with `dontAsk`, so a call that would prompt is denied (calls
that need no approval, such as read-only Bash commands and `Agent`, still
run), or remove tools from context with `tools` / `disallowedTools`
(mirror:permissions.md#allow-and-deny-rules, mirror:custom-tools.md#configure-allowed-tools).

```typescript
options: { permissionMode: "dontAsk", allowedTools: ["Read", "Grep"] }
```

## AP-2

**Wrong:** a `PreToolUse` hook that returns `continue: false` to block one call.
The checker flags it only where it can tell the callback is a `PreToolUse`
one: written inside a `PreToolUse:` entry, a named function that such an
entry lists, a function whose parameters name `PreToolUseHookInput`, or a
standalone `HookCallback`. `continue: false` in a `Stop` hook is fine.

```typescript
return { continue: false, stopReason: "no .env edits" };   // stops the whole agent
```

**Why:** `continue` decides whether the agent keeps running after the hook;
the per-call decision lives in `hookSpecificOutput.permissionDecision`
(mirror:hooks.md#callback-functions).

**Right:** deny the call and tell Claude what to do instead
(mirror:hooks.md#add-context-and-block-a-tool):

```typescript
return {
  hookSpecificOutput: {
    hookEventName: "PreToolUse",
    permissionDecision: "deny",
    permissionDecisionReason: "Edits to .env are not allowed. Edit config/app.json instead.",
  },
};
```

A guard that throws, or returns nothing, counts as failed: the call then goes
to the normal permission flow, as if the guard weren't there. To block the
call instead, set `onFailure: "block"` on the matcher, which requires
TypeScript Agent SDK v0.3.317 or later
(mirror:hooks.md#block-the-action-when-a-callback-fails).

## AP-3

**Wrong:** importing `unstable_v2_createSession`, `unstable_v2_resumeSession`
or `unstable_v2_prompt`.

**Why:** the V2 session API was removed from the TypeScript SDK
(mirror:typescript-v2-preview.md#typescript-sdk-v2-session-api-removed).

**Right:** `query()` with an `AsyncIterable<SDKUserMessage>` for multi-turn
sessions, and `options.resume` to continue a saved one (io-state.md §2, §4;
mirror:streaming-vs-single-mode.md#send-more-than-one-message-to-a-session).

## AP-4

**Wrong:** an option key that isn't in the current `Options` table, such as
`appendSystemPrompt`, or `outputStyle` (which the table marks "Not an
`Options` field").

**Why:** unknown keys are ignored or rejected, so the behavior you meant never
happens. The checker reads the valid keys from the mirror's `Options` table at
run time, so the list stays current when the mirror is refreshed
(mirror:typescript.md#options).

**Right:** `systemPrompt: { type: "preset", preset: "claude_code", append: "..." }`
instead of `appendSystemPrompt`
(mirror:modifying-system-prompts.md#append-to-the-claude_code-preset); output
styles through settings.

## AP-5

**Wrong:** (a) a `'TodoWrite'` string in a file that never sets
`CLAUDE_CODE_ENABLE_TASKS` to `0`; (b) `'Skill'` inside `allowedTools`.

**Why:** (a) where task tracking is available, Claude Code provides the four
Task tools, and `TodoWrite` only with `CLAUDE_CODE_ENABLE_TASKS=0`. Task
tracking itself is on by default only on Claude Opus 4.7, Claude Sonnet 4.6,
Claude Haiku 4.5 and earlier models; on other models a session has neither
until it opts in (mirror:todo-tracking.md#model-availability). (b) the
`skills` option adds enabled skills to `allowedTools` itself
(mirror:skills.md#set-up-skills-in-a-session); the installed SDK's
`sdk.d.ts` also marks `'Skill'` in `allowedTools` as deprecated.

**Right:** (a) use and render the Task tools, and on a newer model opt in by
naming one of them in `allowedTools`, listing them in `tools`, or setting
`CLAUDE_CODE_ENABLE_TODO_TOOLS=1` in `env`
(mirror:todo-tracking.md#model-availability); or set
`CLAUDE_CODE_ENABLE_TASKS=0` on purpose to get `TodoWrite`. (b)
`skills: ["name"]` (and `"Skill"` in `tools` only if you pass an explicit
`tools` list).

Known false positive: a UI that switches on the tool name `'TodoWrite'` to
render old transcripts gets flagged too. That branch is dead unless the
opt-out is set, so either set it or handle the Task tools instead.

## AP-6

**Wrong:** `maxTurns` or `maxBudgetUsd` not set.

**Why:** both caps are off when unset (mirror:configuration.md#limit-turns-and-spend),
so a confused loop runs and spends without bound, and subagent spend counts
toward the same total (mirror:agent-loop.md#turns-and-budget).

**Right:** set both from the brief's Budgets, with headroom
(mirror:agent-loop.md#budget-headroom), and handle `error_max_turns` and
`error_max_budget_usd` (recovery.md).

## AP-7

**Wrong:** `settingSources` left out.

**Why:** omitting it makes `query()` read the same user, project and local
settings, CLAUDE.md files and `.claude/` skills, agents and commands as the
CLI (mirror:claude-code-features.md#control-filesystem-settings-with-settingsources).
The agent's behavior then depends on whichever machine runs it.

**Right:** `settingSources: []`, and list sources (`["project"]`) only when
the agent should load them on purpose. `[]` still isn't full isolation:
`~/.claude.json` is always read and auto memory still loads, so for evals and
reproducible runs also set `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` in `env`
(mirror:claude-code-features.md#control-filesystem-settings-with-settingsources).

## AP-8

**Wrong:** an options object that leaves out `model`, `cwd`, `systemPrompt`
or `permissionMode`, or sets none of `allowedTools`, `tools` and
`disallowedTools`. (`maxTurns`, `maxBudgetUsd` and `settingSources` are AP-6
and AP-7.)

**Why:** each one falls back to something outside the code: `model` to the
CLI's default, `cwd` to `process.cwd()`, `systemPrompt` to a minimal prompt
(mirror:typescript.md#options), and `permissionMode` to whatever the settings
files say, else `default` (mirror:permissions.md#permission-modes). The
agent's behavior then depends on how and where it's launched, and someone
reading the options module can't tell what the agent may do.

**Right:** set all of them in the options module (harness.md). To choose the
minimal default prompt on purpose, write `systemPrompt: undefined` so the
choice is visible.

Known false positive: under `exactOptionalPropertyTypes`, `systemPrompt:
undefined` doesn't typecheck, so an app that wants the minimal prompt has to
omit the key and gets flagged. Say so in the report rather than picking a
different prompt to satisfy the checker.

## How the checker finds options objects

It works on tokens (comments, strings, template literals and regex literals
are skipped) and reads **top-level keys only**. It treats these as options:

1. `query({ ..., options: { ... } })`, where `query` is imported from the SDK;
   also `options: name` or `options: this.name`, where the name resolves to
   its nearest enclosing declaration and that is an object literal.
2. `const x: Options = { ... }`, `{ ... } satisfies Options`, and the object
   a function returns when its declared return type is `Options`, where
   `Options` is imported from the SDK.

Keys resolve in JavaScript order: a later key or spread overrides an earlier
one. Spreads (`...x`) are followed when `x` is an object literal in the same
file. A spread the checker can't see may supply or override any key, so:
- the missing-key checks (AP-1's mode check, AP-6, AP-7, AP-8) are skipped,
  with an `info` line;
- a visible unsafe value is still flagged, unless an unseen spread **after**
  it could override it.

A spread whose name could hold more than one object is treated as unseen. An
`Options`-typed object used only as the spread base of another options object
is judged through that object, not on its own.

Not seen at all: options built by a helper in another file, options reached
through `require()` or a dynamic `import()`, and options passed in through a
wrapper function's parameters. Give the options
module the `: Options =` or `satisfies Options` form (harness.md) so the
checker can read it where it is defined.
