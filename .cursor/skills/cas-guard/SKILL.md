---
name: cas-guard
type: skill
description: >-
  Decide and enforce what a TypeScript Claude Agent SDK
  (@anthropic-ai/claude-agent-sdk) agent may do without asking, grounded in the
  docs mirror: a permission policy table the human approves, then permission
  modes, allow and deny rules, PreToolUse guards that fail closed
  (onFailure "block"), canUseTool approvals, always_ask tools, defer and resume
  for slow approvals, the sandbox option, subagent inheritance, and each
  capability's prompt-injection exposure; then a guard checker. Use it whenever
  someone asks what an SDK agent may touch, wants human approval before an
  action, blocks a tool, path, command or domain, sets permissionMode,
  dontAsk or bypassPermissions, writes a canUseTool callback or permission
  hook, sandboxes Bash, worries about prompt injection, or audits an agent's
  permissions, even if they don't say "guard". Do NOT use it for containers,
  VMs, proxies or credential storage (cas-ship), for building tools or options
  in general (cas-build), for Python SDK apps, or for Claude Code's own
  settings.
---

# cas-guard: who decides what the agent may do

An Agent SDK agent's safety is set in several places at once: the permission
mode, allow and deny rules (in code and in the settings files the SDK loads),
`PreToolUse` hooks, the `canUseTool` callback, per-tool permission policies and
the sandbox. Each is documented on its own. They go wrong **in combination**:
- a check that lives in `canUseTool` never runs, because an allow rule approved
  the call first;
- an approval through `canUseTool` or an `always_ask` tool is silently denied,
  because the session runs in `dontAsk`;
- a guard crashes and the call goes through anyway;
- a `Write|Edit` hook is bypassed by `echo > file` in Bash;
- the guard is checked by calling it, but the call is denied (or let through)
  later in the permission flow, a step nobody ran.

This skill prevents those by writing the policy down first, choosing the
strongest mechanism for each line, checking the result with a script, and
running the path where the failure would happen.
Every SDK fact comes from the docs mirror, not memory: permission behavior
changes between releases, and a remembered default is how a guard quietly
stops guarding.

## Before you start

1. **Resolve the binding.** Read `.cas/binding.toml` at the repo root. If it's
   missing, or still has `<fill>` values, follow [FIRST_RUN.md](FIRST_RUN.md)
   (in this skill's directory). **Until the human confirms a binding, run no
   typecheck, test, build or app command.** Reading files is fine.
   Double-braced placeholders below are binding keys
   ([binding.schema.md](binding.schema.md)).
2. **Check the mirror.** `{{sdk_docs_mirror}}` must be a directory containing
   `typescript.md`, `permissions.md` and `hooks.md`. If it isn't, say that SDK
   facts can't be verified here, point to the refresh procedure in
   [FIRST_RUN.md](FIRST_RUN.md), and don't state option names, defaults or
   version gates from memory. Without a mirror, stop before writing policy code.
3. **Check the mirror's age.** If the newest `retrieved:` date
   (`grep -h '^retrieved:' {{sdk_docs_mirror}}/*.md | sort | tail -1`) is more
   than `{{mirror_max_age_days}}` days old, warn once and continue.
4. **Check the target.** The app must be one of `{{app_roots}}` (or one the
   user names) and depend on `@anthropic-ai/claude-agent-sdk`. A Python
   project is out of scope: the `cas-*` family covers TypeScript only.
5. **Read the installed SDK version** from
   `<app>/node_modules/@anthropic-ai/claude-agent-sdk/package.json`
   (`version`, and `claudeCodeVersion` for the bundled Claude Code). If
   `node_modules` is missing, use the range in `<app>/package.json` and say
   it's a range, not an installed version.

### Version gates matter more here than anywhere

Several guard features are recent, and on an older SDK they don't fail loudly.
They just don't exist:
- `onFailure: "block"` needs TypeScript SDK v0.3.317
  (mirror:hooks.md#block-the-action-when-a-callback-fails);
- the per-tool `permission_policy` list needs v0.3.301
  (mirror:typescript.md#mcpservertoolpolicy);
- `always_deny` removal needs Claude Code v2.1.324.

Before you recommend any of these, grep the cited section for
`Requires|or later|and later`. If the installed version is lower, say so
first: the gate, the installed version, the page. Then offer the choice
between upgrading the SDK and a weaker mechanism that works today, and say
plainly what that weaker mechanism doesn't guarantee.

## Two ways in

**A. Set the policy** for a new agent (from a `cas-frame` brief, usually in
`{{brief_home}}`) or for an existing app. Follow the seven steps.

**B. Audit only** ("is this safe?", "review the permissions"). Make **no
edits**:
1. Run the guard checker.
2. Fill in the policy table **as found**.
3. Mark each gap with its mirror citation and a proposed fix.
4. Stop.

Fixes happen only if the user then asks for them, through way A.

## The order Claude Code checks a tool call

Keep this order in mind; most mistakes come from forgetting it
(mirror:permissions.md#how-permissions-are-evaluated):

1. **Hooks**: a hook `deny` blocks in every mode, even `bypassPermissions`; a
   hook `allow` does **not** skip the deny and ask rules.
2. **Deny rules** (`disallowedTools`, settings): denied in every mode.
3. **Ask rules**, and tools that always need a person: these go to `canUseTool`.
4. **Permission mode**: `bypassPermissions` approves almost everything here;
   `acceptEdits` approves file operations inside the working directories.
5. **Allow rules** (`allowedTools`, settings), plus calls that need no approval
   at all (reads in the working directories, read-only Bash, `Agent`).
6. **`canUseTool`**: only for calls nothing above settled. In `dontAsk` this
   step is skipped and the call is denied.

## The seven steps

Each step points to a reference file with the code shapes and citations. Read
it when you reach the step.

### 1. Inventory: [references/policy.md](references/policy.md)

List, from the brief and the code, before deciding anything:
- every capability: each built-in tool the session can reach, each MCP tool,
  Bash (and what it could reach), file paths it may write, network it may reach;
- every **source of rules outside the code**: the settings files that
  `settingSources` loads, which can add allow rules and hooks
  (mirror:permissions.md#allow-and-deny-rules), and managed settings, which load
  regardless (mirror:claude-code-features.md#control-filesystem-settings-with-settingsources);
- every subagent, with its `tools` and the mode it will actually run in;
- every **untrusted input channel**: tool results, MCP responses, fetched pages,
  files or messages the agent reads, other users' content.

Take the inputs from the brief's "What may it touch?" answer and its
human-in-the-loop table, including what happens if nobody answers. With no
brief, derive them from the code and **confirm them with the human** before
going on.

### 2. Write the policy table, and get it approved

One row per capability:

| Capability | Decision | Mechanism | Guarantee | Gap / note | Mirror |
|---|---|---|---|---|---|

- **Decision** is one of `allow`, `deny`, `human approves`, or
  `human approves later`.
- **Guarantee** says what the mechanism actually promises, for example
  "removed from Claude's context", "denied in every mode", "denied unless the
  hook crashes", or "a person decides".

**Show the table and get the human's approval before editing any code.** The
table is the deliverable; the code only enforces it. Approving a table is
quick, and it's the only point where the human sees the whole policy at once.
When no person can answer (a scripted or non-interactive run), write the
table, mark it **NOT approved**, and go on; never record it as "assumed".

**State the guarantee at the strength of the weakest row.** The first
sentence of your answer says what the code enforces, not what was asked for.
If Write and Edit are confined to `./output` but an approved shell command can
write anywhere, say exactly that up front, not under a "known limits"
heading.

### 3. Choose the mechanism: the ladder (strongest first)

1. **Remove the capability**: leave it out of `tools`, give `disallowedTools`
   a bare name, or set `permission_policy: "always_deny"`. Claude can't call
   what isn't there.
2. **Deny rule**: a scoped `disallowedTools` entry, denied in every mode. Bash
   rules match the command **as written**, so `Bash(rm *)` doesn't stop
   `/bin/rm` (mirror:permissions.md#allow-and-deny-rules).
3. **`PreToolUse` guard** with `onFailure: "block"`: reads the arguments, so
   it can check paths, hosts and recipients (step 4).
4. **OS sandbox** for Bash: the only thing that constrains what a script
   writes or connects to (step 4).
5. **Human approval**: `canUseTool`, `always_ask`, or `defer` (step 5).

A sentence in the system prompt is **not** a mechanism; injected text can
argue with it. Use the highest rung the decision allows, and when you use a
lower one, write why in the table's Gap column.

**Pick the mode from the policy, not the other way round:**
- No `human approves` rows: `permissionMode: "dontAsk"` plus explicit
  `allowedTools`. Every call that would prompt is denied.
- A `human approves` row enforced by `canUseTool`, an ask rule or an
  `always_ask` tool: **not `dontAsk`**. That mode denies those calls without
  calling `canUseTool` (mirror:permissions.md#dont-ask-mode-dontask). Use
  `default`.
- A `human approves` row enforced only by a `PreToolUse` hook that returns
  `allow` once the person says yes (it waits for them, or it returns `defer`
  and allows on resume): `dontAsk` works. Calls a hook approves "run as
  normal" in that mode, and every other would-be prompt becomes a denial,
  which suits a headless worker. It stops working if the tool is
  `always_ask`, an ask rule matches, or the call is a recognized critical-path
  removal or a network-path read: those are denied even after a hook `allow`
  (mirror:permissions.md#dont-ask-mode-dontask,
  mirror:permissions.md#how-permissions-are-evaluated). Say which of these
  holds in the policy table.
- `bypassPermissions` and `allowDangerouslySkipPermissions`: don't introduce
  them. Where an app has them, report three things:
  - `allowedTools` doesn't constrain the mode
    (mirror:permissions.md#bypass-permissions-mode-bypasspermissions);
  - subagents inherit it (mirror:permissions.md#available-modes);
  - `canUseTool` is shadowed under it.

  Keep the mode only with the human's recorded reason.
- A check that must cover calls an allow rule, `acceptEdits` or
  `bypassPermissions` approves goes in a `PreToolUse` hook. Those calls never
  reach `canUseTool`.
- Both approval designs (two layers in `default`, or hook only in `dontAsk`)
  are correct and break differently. Prefer two layers unless you need
  `defer`. The trade-off table and how to make each one's trap loud are in
  [references/approvals.md](references/approvals.md) section 2.

### 4. Guards and the sandbox: [references/guards.md](references/guards.md)

Every guard you write or touch must **fail closed**:
- register its matcher with `onFailure: "block"`
  (mirror:hooks.md#block-the-action-when-a-callback-fails); without it, a
  guard that throws lets the call go through;
- let its errors propagate: a guard that catches and returns `{}` isn't
  "failing", so the call proceeds;
- return `{}` on every path where it has no opinion: with `"block"`, a path
  with no `return` blocks;
- read `tool_input` (the matcher matches tool names only), compare **real**
  paths on both sides (the root and the target, symlinks followed; a symlink
  to a missing target is denied), and give a deny reason that tells Claude
  what to do instead;
- limit reads and searches to allowed roots rather than denying bad
  directories: a denylist misses `/ETC`, `/private/etc`, symlinks and an
  absolute Glob pattern.

On `PreToolUse`, a timeout blocks the call (mirror:hooks.md#hook-timeout).

If the policy limits writes or network and **Bash stays available**, a
`Write|Edit` guard and `Edit(...)` rules won't cover what a script does
(mirror:hooks.md#how-hooks-work, mirror:permissions.md#path-patterns-in-rules).
Either remove Bash, or enable `sandbox` with `allowUnsandboxedCommands: false`
and leave `failIfUnavailable` at its default `true`
(mirror:typescript.md#sandboxsettings). The sandbox network list doesn't
restrict `WebFetch`, which permission rules govern
(mirror:typescript.md#sandboxnetworkconfig). Guard `WebFetch` hosts with a
hook too, and don't pre-approve `WebFetch` or `WebSearch` with no guard: a
pre-approved call never reaches `canUseTool`, so nobody sees what it sends.

### 5. Approvals: [references/approvals.md](references/approvals.md)

Ask a person only before actions that are **irreversible or visible outside
the app**: sending, paying, deleting, publishing. A prompt that fires on
routine calls gets approved without being read. That's this workspace's
method, from the approval-fatigue evidence in the family's design notes, not
an SDK rule; say so when you apply it.
- **Process stays up while the person answers:** `canUseTool` returning
  `{ behavior: "allow", updatedInput }` or `{ behavior: "deny", message }`
  (mirror:user-input.md#handle-tool-approval-requests).
- **A custom tool that always needs approval:**
  - `destructiveHint: true`;
  - `permission_policy: "always_ask"` where the v0.3.301 gate is met
    (mirror:typescript.md#mcpservertoolpolicy).
- **The answer may take longer than the process can wait** (a Slack approval,
  a reviewer tomorrow):
  - a `PreToolUse` hook returns `defer`;
  - the result has `stop_reason: "tool_deferred"`, and `deferred_tool_use`
    names the call;
  - persist `session_id` and resume with it (mirror:user-input.md, intro;
    mirror:hooks.md#outputs).

  Don't leave a `canUseTool` promise pending for hours.
- **The store and the handler are part of the guard**
  ([references/approvals.md](references/approvals.md) section 7): one
  conditional write per transition, claim before sending, the handler
  re-checks and fails closed, and the agent can't write the store.
- **What the person sees is exactly what runs**: the whole input, escaped,
  never truncated. A channel that can't show it all refuses the request.

### 6. Prompt-injection exposure: [references/injection.md](references/injection.md)

For each capability that can **write, send, spend or reach the network**, say
in one line what an instruction hidden in an untrusted channel could make the
agent do with it.

The mirror's threat model is short (mirror:secure-deployment.md#threat-model).
The per-channel analysis is this workspace's method, so label it that way.

The fix recorded in the policy is always one of these, never prompt wording:
- remove the capability;
- narrow it with a guard (recipients, hosts, paths);
- put a person in front of it.

### 7. Prove the path that failed

Calling a guard or a callback directly proves its **decision**. It doesn't
prove what the permission flow does next, and that is where approvals
silently break: a hook `allow` denied by `dontAsk`, an ask rule loaded from
settings, a resume that doesn't re-run the deferred call. So verify in two
layers:

1. **Offline probe, always.** A small script in the app (for example
   `guard-probe.ts`) imports each guard and callback you wrote or changed and
   calls it with fixture inputs: one that must be allowed, one that must be
   denied, one altered input (a changed recipient, `output/../`, a symlink),
   and one where its store or parser throws. It prints each decision and
   exits non-zero on any mismatch. Run it and quote its output. No API key
   needed.
2. **Live run, when the change touches what happens after the guard:** the
   mode, allow, deny or ask rules, `settingSources`, `always_ask`, `tools`,
   the sandbox, or a `defer` resume. Run one `query()` that reaches the
   decision (an approved send runs the handler exactly once; an unapproved
   one is denied; `y` on `ls` runs it; a write outside the root is denied).
   If you can't run it here (no API key, no sandbox), write the script and its
   expected outcomes, and the status is **provisional** (below), naming what
   wasn't run.

These two scripts verify this change. A test suite for the agent belongs to
`cas-eval`.

## Exit checks

Run all three on the target app and report all three:

1. **Typecheck:** `{{typecheck_cmd}}` with `{app}` replaced by the app root.
   No command configured means "not verified", not "passed".
2. **Anti-pattern checker:** `cas_ap_check.mjs` from the `cas-build` skill's
   `scripts/` directory (a sibling of this skill's directory):
   `node <cas-build dir>/scripts/cas_ap_check.mjs --mirror {{sdk_docs_mirror}} <app>`.
3. **Guard checker:**
   `node <this skill's directory>/scripts/cas_guard_check.mjs --mirror {{sdk_docs_mirror}} <app>`.
   Exit 0 means clean, 1 means errors, and 2 means it couldn't verify (no
   mirror, a `STALE` rule, nothing to scan). Warnings don't change the exit
   code but go in the report.
   - To accept a finding on purpose, put `// cas-guard-allow GR-n: <reason>`
     on the line above it, but only with the human's agreement.
   - A suppression without a reason is itself an error.

   [references/guards.md](references/guards.md) explains each rule.

Run the checkers **before** editing too, so pre-existing findings are told
apart from yours.

Two more things to check by reading, in the code you touched:
- **A failure must look like a failure.** The entry point treats every result
  other than `success` (`error_max_turns`, `error_max_budget_usd`,
  `error_during_execution`, which is also how a sandbox that can't start
  ends) as a failed run and exits non-zero
  (mirror:agent-loop.md#handle-the-result). Otherwise a guard that stops the
  run looks like a run that finished.
- **Don't satisfy a checker by changing behavior.** For example,
  `systemPrompt: undefined` clears the "no system prompt" finding but selects
  the minimal prompt, which omits the security and safety instructions
  (mirror:modifying-system-prompts.md#decide-on-a-starting-point). Set a real
  prompt, or leave the finding and record it as accepted.

```
Policy table: approved by <who> | NOT approved
Typecheck: <command> → exit <n>
Anti-patterns: exit <n>; in my code: <…>; pre-existing: <…>
Guard checker: exit <n>; in my code: <…>; pre-existing: <…>; suppressed: <…>
Version gates hit: <gate, installed version, what was done instead>
Probe: <command> → exit <n>; live run: <command and outcome> | not run: <why>
Status: complete | provisional: <what wasn't run> | NOT complete: <why>
```

**Don't call it complete** unless all six hold:
- a named person approved the policy table;
- the typecheck passes;
- neither checker exits 2;
- no error falls in code you wrote or edited;
- the offline probe ran and passed;
- the live run ran, wherever step 7 calls for one.

**Provisional** means everything but the live run (or the table's approval)
holds. Say which is missing in the status line itself. Don't write
"complete if you accept the table".

Pre-existing findings in untouched code don't block completion. List them for
`cas-upgrade` (planned).

## Hand-offs

- **Containers, VMs, egress or credential proxies, multi-tenant isolation**
  belong to `cas-ship` (planned). Name the pages
  (mirror:secure-deployment.md#isolation-technologies,
  mirror:secure-deployment.md#credential-management, mirror:hosting.md) and
  don't design them here. In this skill, credentials appear only as a policy
  row ("the agent never sees the key; see `cas-ship`").
- **Options, tools and subagents in general** follow `cas-build`'s conventions;
  code you add is held to its anti-pattern checker.
- **A test suite for the agent** belongs to `cas-eval`: hand it there, so
  the guard's allowed, denied, altered and internal-error inputs become
  tests that run on every change. Step 7's probe and live run verify this
  change only; don't present them as the agent's test strategy.
- Where `{{sdd_skills}}` isn't `<none>` and this is production work, the diff
  then goes to the `code-review` and `security-review` skills.

## What not to do

- Don't state a mode's behavior, a default or a version from memory. Open the
  mirror page.
- Don't treat `allowedTools` as a whitelist. On its own it only pre-approves
  (mirror:permissions.md#allow-and-deny-rules).
- Don't put the only check for a tool in `canUseTool` if anything earlier can
  approve that tool.
- Don't return `continue: false` from a guard to block one call; that stops
  the whole agent (mirror:hooks.md#outputs).
- Don't call file checkpointing a safety boundary: Bash changes and subagent
  edits aren't rewound (mirror:file-checkpointing.md#limitations).
- Don't persist "always allow" suggestions to settings files without the
  human's say: that changes the policy outside the table.
