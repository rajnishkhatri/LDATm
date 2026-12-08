# Policy: inventory, the table, and what each mechanism guarantees

Read this in steps 1 to 3. Every behavior below is from the mirror; open the
cited section before relying on it, and check its version notes against the
installed SDK.

## Contents
1. Inventory checklist
2. The policy table
3. Mechanism catalog
4. Choosing the permission mode
5. Rules that come from outside the code
6. Subagents

## 1. Inventory checklist

Work through the code (the options module, every `query()` call, every
`AgentDefinition`, every `createSdkMcpServer()`) and the brief.

| Question | Where to look |
|---|---|
| Which built-in tools can the session reach? | `tools` (an array, or the `claude_code` preset; mirror:typescript.md#options); with no `tools`, assume the full default set |
| Which tools are removed? | bare names in `disallowedTools`, `always_deny` policies |
| Which MCP tools exist? | `mcpServers`; names are `mcp__<server>__<tool>` (mirror:mcp.md#tool-naming-convention) |
| What does each custom tool do to the outside world? | its handler: does it send, write, delete, pay, publish? its `annotations` |
| Can Bash run, and is a sandbox on? | `tools`, `disallowedTools`, `sandbox` |
| Which paths may be written? | the brief's "may touch"; `cwd`, `additionalDirectories` |
| Which hosts may be reached, and by what? | `WebFetch`, `WebSearch`, Bash network, MCP servers that call APIs |
| Where do approvals happen today? | `canUseTool`, `permissionPromptToolName`, `permissionPrompts`, `PermissionRequest` hooks |
| What guards exist? | `hooks.PreToolUse` matchers, their callbacks, `onFailure` |
| What rules load from files? | `settingSources` (section 5) |
| Who are the subagents, and in which mode will each actually run? | `agents` (section 6) |
| What untrusted content does the agent read? | see [injection.md](injection.md) |

## 2. The policy table

One row per capability. Keep rows concrete ("send email to any address", not
"email"). Template:

```markdown
| Capability | Decision | Mechanism | Guarantee | Gap / note | Mirror |
|---|---|---|---|---|---|
| Bash | deny | not in `tools` | removed from Claude's context | none | permissions.md#allow-and-deny-rules |
| Write/Edit under ./output | allow | `allowedTools: ["Write","Edit"]` + guard on path | guard denies other paths in every mode | guard checks the path as written, no symlinks | hooks.md#add-context-and-block-a-tool |
| mcp__email__send | human approves | `always_ask` + `canUseTool` | a person decides each call | needs SDK ≥ v0.3.301 | typescript.md#mcpservertoolpolicy |
| WebFetch docs.example.com | allow | guard checks URL host | other hosts denied in every mode | sandbox network does not cover WebFetch | typescript.md#sandboxnetworkconfig |
| Rules from .claude/settings.json | none loaded | `settingSources: []` | no project allow rules or hooks | managed settings still load | claude-code-features.md#control-filesystem-settings-with-settingsources |
```

Decisions: `allow` · `deny` · `human approves` · `human approves later`
(defer). When nobody answers an approval, say what happens: deny, wait, or
time out to deny.

## 3. Mechanism catalog

| Mechanism | What it guarantees | What it doesn't | Source |
|---|---|---|---|
| Leave out of `tools` | The built-in tool isn't offered | Nothing about MCP tools | typescript.md#options |
| `disallowedTools: ["Bash"]` (bare name) | Tool definition removed from the request | — | permissions.md#allow-and-deny-rules |
| `disallowedTools: ["Bash(rm *)"]` (scoped) | Matching calls denied in every mode, `bypassPermissions` included | Matches the command as written: `/bin/rm` and other spellings fall through | permissions.md#allow-and-deny-rules |
| `disallowedTools: ["Edit(//secrets/**)"]` | Claude's file tools and shell redirection (`tee`, `>`) can't write there | A script Claude runs can still write there; use the sandbox | permissions.md#path-patterns-in-rules |
| `Write(path)`, `NotebookEdit(path)` rules | **Nothing**: they match no call; write every file-path rule as `Edit(path)` | — | permissions.md#path-patterns-in-rules |
| `disallowedTools: ["mcp__*"]` / `["*"]` | Globs work in deny rules | Unanchored globs in **allow** rules are ignored | permissions.md#allow-and-deny-rules |
| `permission_policy: "always_deny"` | Tool removed in every mode, `bypassPermissions` included | Needs SDK v0.3.301 for the list, Claude Code v2.1.324 for removal | typescript.md#permission_policy-values |
| `allowedTools` | Listed calls are pre-approved | **Doesn't restrict anything else**, and doesn't constrain `bypassPermissions` | permissions.md#allow-and-deny-rules |
| `permissionMode: "dontAsk"` | Every call that would prompt is denied | Calls that need no approval still run (reads in the working directories, read-only Bash, `Agent`), and so do calls an allow rule or a hook approved; also denies `AskUserQuestion` and `always_ask` tools, even after a hook `allow` | permissions.md#dont-ask-mode-dontask |
| `PreToolUse` guard + `onFailure: "block"` | Denies by argument, in every mode; a crash blocks too | Runs only for matched tool names; checks only what it reads | hooks.md#block-the-action-when-a-callback-fails |
| `sandbox` | OS-level limits on what Bash and its children write and connect to | Not `WebFetch`; `excludedCommands` run unsandboxed; same kernel | typescript.md#sandboxsettings |
| `canUseTool` | A person or your code decides calls nothing earlier settled | Never sees calls an allow rule, `acceptEdits` or `bypassPermissions` approved; skipped in `dontAsk` | permissions.md#how-permissions-are-evaluated |
| `permission_policy: "always_ask"` | No allow rule approves the call; it goes to the callback | Denied in `dontAsk`; `auto`, `plan` and `bypassPermissions` can approve it first in listed cases | typescript.md#permission-modes-that-can-approve-an-always_ask-call |
| `enableFileCheckpointing` | Write/Edit/NotebookEdit changes can be rewound | Bash changes, subagent edits and directory operations aren't | file-checkpointing.md#limitations |

**Critical-path removals** (`rm -rf ~` and similar) aren't approved by allow
rules or hook `allow`, but the check "can miss some commands": treat it as a
backstop, not your policy (mirror:permissions.md#dont-ask-mode-dontask).

## 4. Choosing the permission mode

| The policy has… | Mode | Why |
|---|---|---|
| No `human approves` rows | `dontAsk` + explicit `allowedTools` | Each would-be prompt becomes a denial; headless-safe |
| `human approves` rows, a person on hand | `default` + `canUseTool` | Calls that need approval reach the callback |
| `human approves later` rows | `default` + a `defer` guard (see [approvals.md](approvals.md)) | The process can exit and resume |
| `human approves` rows enforced only by a `PreToolUse` hook (waiting or `defer`), no `always_ask` tool, no ask rule | `dontAsk` + explicit `allowedTools`, or `default` | A hook `allow` runs in `dontAsk`; everything else is denied (see [approvals.md](approvals.md) section 2) |
| A planning-only phase | `plan` | Edits reach the callback even when allowed; check the auto-mode classifier note (mirror:permissions.md#plan-mode-plan) |
| `auto` | Only if the human accepts a model classifier deciding | A classifier is not a deterministic guarantee; it needs supported models (mirror:permissions.md#auto-mode-auto) |
| `bypassPermissions` | Don't introduce it | See SKILL.md step 3 |

`acceptEdits` auto-approves file edits and `mkdir`, `touch`, `rm`, `rmdir`,
`mv`, `cp` and `sed` inside the working directories
(mirror:permissions.md#accept-edits-mode-acceptedits): that is a decision to
let the agent delete files there without asking. Put it in the table if you
use it.

If you set `canUseTool` with `bypassPermissions`, or alongside bare-name
`allowedTools` entries, the SDK emits a `CLAUDE_SDK_CAN_USE_TOOL_SHADOWED`
process warning; listen for it in development
(mirror:permissions.md#how-permissions-are-evaluated).

## 5. Rules that come from outside the code

- Omitting `settingSources` loads user, project and local settings, the same
  as the CLI. Their allow, deny and ask rules, and their hooks, join your
  policy (mirror:permissions.md#allow-and-deny-rules,
  mirror:hooks.md#how-hooks-work).
- `settingSources: []` stops those, but endpoint-managed policy still loads,
  and so does `~/.claude.json` (mirror:claude-code-features.md#control-filesystem-settings-with-settingsources).
- A `canUseTool` "always allow" that echoes a `localSettings` suggestion
  writes a rule to `.claude/settings.local.json`
  (mirror:user-input.md#respond-to-tool-requests). That rule then applies to
  later sessions whenever the `local` source loads. Record it in the table, or
  don't offer "always".

Record the chosen `settingSources` in the table's last row, so a reader knows
whether files can widen the policy.

## 6. Subagents

- A subagent inherits `plan`, `acceptEdits`, `auto` or `bypassPermissions` from
  the main session. Under a `default` or `dontAsk` main session it runs in the
  mode you set, but Claude Code never applies a `"bypassPermissions"` value
  there (mirror:permissions.md#available-modes).
- A subagent's `tools` default to every tool available to subagents; set them
  explicitly, and use its `disallowedTools` for MCP patterns
  (mirror:typescript.md#agentdefinition).
- Hooks fire inside subagents too; `agent_id` and `agent_type` identify them
  (mirror:hooks.md#inputs).
- Edits a subagent makes aren't tracked by checkpointing.

Give each subagent its own row group in the table.
