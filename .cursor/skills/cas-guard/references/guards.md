# Guards, the sandbox, and the guard checker's rules

Read this in step 4, and when the guard checker reports a finding.

## Contents
1. What makes a guard fail closed
2. Guard shapes (paths, hosts, arguments)
3. Bash: remove it, or sandbox it
4. Several hooks on one call; hooks after the call
5. The guard checker: rules GR-1 to GR-10
6. Suppressing a finding

## 1. What makes a guard fail closed

| Rule | Why | Source |
|---|---|---|
| Register with `onFailure: "block"` | Without it, a callback that throws or returns invalid output lets the call reach the normal permission flow | mirror:hooks.md#block-the-action-when-a-callback-fails |
| Let errors propagate | A callback that catches its error and returns `{}` isn't failing, so `"block"` never fires | same section |
| Return `{}` when there's no opinion | With `"block"`, a path with no `return` blocks | same section |
| Know the timeout | On `PreToolUse` a timed-out callback blocks the call; the default is 600 s | mirror:hooks.md#hook-timeout |
| Read `tool_input`, not the matcher | Matchers match tool names only | mirror:hooks.md#matcher-not-filtering-as-expected |
| Deny with a reason that says what to do instead | Claude reads `permissionDecisionReason` and adjusts; `systemMessage` is for the user | mirror:hooks.md#add-context-and-block-a-tool |
| Never `continue: false` for one call | It stops the whole agent | mirror:hooks.md#outputs |

`onFailure` needs TypeScript SDK v0.3.317. With `"block"` set, a query fails
at startup if the Claude Code it runs doesn't support the option. That's the
behavior you want: a guard that can't be honored stops the run.

## 2. Guard shapes

Shared helpers. Compare **real paths on both sides**: resolve the target
against the session's `cwd`, which every hook input carries
(mirror:hooks.md#inputs), follow symlinks, and resolve the allowed root the
same way. Comparing a lexical path on one side with a real path on the other
denies good writes wherever the working directory sits behind a symlink
(`/tmp` against `/private/tmp` on macOS), and comparing lexical paths only
lets a symlink inside the root point out of it.

```typescript
import { lstatSync, realpathSync } from "node:fs";
import { basename, dirname, isAbsolute, join, relative, resolve, sep } from "node:path";
import type { HookCallback, HookCallbackMatcher, HookJSONOutput } from "@anthropic-ai/claude-agent-sdk";

const deny = (reason: string): HookJSONOutput => ({
  hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: reason },
});

// Real path of p. For a path that doesn't exist yet: the real path of its
// nearest existing ancestor, plus the missing tail. A symlink whose target
// doesn't exist throws, because a write would follow it somewhere unchecked.
// The throw is a block under onFailure: "block".
export function canonical(p: string): string {
  try {
    return realpathSync(p);
  } catch (e) {
    if ((e as NodeJS.ErrnoException).code !== "ENOENT") throw e;
    let link = false;
    try { link = lstatSync(p).isSymbolicLink(); } catch { /* p itself doesn't exist */ }
    if (link) throw new Error(`${p} is a symlink to a missing target`);
    const parent = dirname(p);
    if (parent === p) throw e;
    return join(canonical(parent), basename(p));
  }
}

const within = (root: string, p: string) => {
  const rel = relative(root, p);
  return rel === "" || (rel !== ".." && !rel.startsWith(".." + sep) && !isAbsolute(rel));
};

// rootReal must already be canonical().
export function isInside(rootReal: string, cwd: string, p: unknown): boolean {
  if (typeof p !== "string" || p === "") return false;
  return within(rootReal, canonical(resolve(cwd, p)));
}
```

**Paths** (Write, Edit, NotebookEdit; NotebookEdit's field is `notebook_path`):

```typescript
const OUTPUT_ROOT = canonical(resolve(process.cwd(), "output")); // once, at startup

export const writeGuard: HookCallback = async (input) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  const ti = (input.tool_input ?? {}) as { file_path?: unknown; notebook_path?: unknown };
  const target = ti.file_path ?? ti.notebook_path;
  if (isInside(OUTPUT_ROOT, input.cwd, target)) return {};
  return deny(`Write only under ${OUTPUT_ROOT}. ${String(target)} is outside it.`);
};

export const writeGuardMatcher: HookCallbackMatcher = {
  matcher: "Write|Edit|NotebookEdit",
  hooks: [writeGuard],
  onFailure: "block",
};
// options: hooks: { PreToolUse: [writeGuardMatcher] }
```

What it still doesn't cover, for the table's Gap column: the check and the
write are separate moments, so a path swapped for a symlink in between isn't
caught. Only an OS boundary (the sandbox, or `cas-ship`'s isolation) closes
that.

**Reads and searches: allow roots, don't deny directories.** A denylist
(`/etc`, `~/.ssh`) misses spellings: `/ETC` on a case-insensitive disk,
`/private/etc`, a symlink, a Glob whose pattern is itself absolute
(`/**/etc/passwd`). An allowlist of roots fails closed on all of them. Glob
and Grep take `pattern` and an optional `path` (mirror:typescript.md#glob,
mirror:typescript.md#grep). A Glob pattern can be absolute or climb with
`../`, so check its literal prefix as well as `path`:

```typescript
const READ_ROOTS = [canonical(process.cwd())];
const literalPrefix = (pattern: string) => pattern.split(/[*?[{]/, 1)[0];

export const readGuard: HookCallback = async (input) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  const ti = (input.tool_input ?? {}) as { file_path?: unknown; path?: unknown; pattern?: unknown };
  const base = typeof ti.path === "string" && ti.path !== "" ? ti.path : input.cwd;
  const where: unknown[] = [ti.file_path ?? base];
  if (input.tool_name === "Glob" && typeof ti.pattern === "string") {
    where.push(resolve(input.cwd, base, literalPrefix(ti.pattern)));
  }
  const outside = where.filter((p) => !READ_ROOTS.some((r) => isInside(r, input.cwd, p)));
  return outside.length === 0 ? {} : deny(`Read and search only under ${READ_ROOTS.join(", ")}.`);
};
// { matcher: "Read|Glob|Grep", hooks: [readGuard], onFailure: "block" }
```

A Grep `pattern` is a regex over file contents, not a path, so only its
`path` is checked. Bash reads are outside this guard: see section 3.

**Hosts** (WebFetch). `new URL` throws on a malformed URL. Let it throw:
`onFailure: "block"` turns the throw into a block.

```typescript
const ALLOWED_HOSTS = new Set(["docs.example.com"]);

export const fetchGuard: HookCallback = async (input) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  const { url } = (input.tool_input ?? {}) as { url?: unknown };
  const host = new URL(String(url)).hostname; // throws → blocked
  return ALLOWED_HOSTS.has(host) ? {} : deny(`Fetch only from: ${[...ALLOWED_HOSTS].join(", ")}.`);
};
// { matcher: "WebFetch", hooks: [fetchGuard], onFailure: "block" }
```

**Arguments of a custom tool** (here, recipients of a send tool). Narrow
the capability even when a person also approves. The approver then sees only
calls that are already inside the policy.

```typescript
const ALLOWED_DOMAIN = "@example.com";

export const recipientGuard: HookCallback = async (input) => {
  if (input.hook_event_name !== "PreToolUse") return {};
  const { to } = (input.tool_input ?? {}) as { to?: unknown };
  const list = Array.isArray(to) ? to : [to];
  const outside = list.filter((a) => typeof a !== "string" || !a.toLowerCase().endsWith(ALLOWED_DOMAIN));
  return outside.length === 0 ? {} : deny(`Send only to ${ALLOWED_DOMAIN} addresses; not: ${outside.join(", ")}.`);
};
// { matcher: "mcp__email__send_email", hooks: [recipientGuard], onFailure: "block" }
```

Check the real tool and field names in the app's `tool()` definitions. MCP
tool names are `mcp__<server>__<tool>` (mirror:mcp.md#tool-naming-convention).

**Pre-approved tools never reach a guard in `canUseTool`.** Anything in
`allowedTools` is approved at step 5 and skips the callback
(mirror:permissions.md#how-permissions-are-evaluated). `WebFetch` or
`WebSearch` there is a network path nobody watches: a page or file the agent
reads can tell it to fetch a URL that carries data out. Either leave them off
`allowedTools`, or put a host guard (above) on them as a `PreToolUse` hook.

**Proving a guard.** Calling it with synthetic inputs is the offline probe of
step 7 in SKILL.md. It proves the guard's decisions, not what the permission
flow does after them.

## 3. Bash: remove it, or sandbox it

`Write|Edit` hooks and `Edit(...)` rules don't see what a Bash script writes
(mirror:hooks.md#how-hooks-work, mirror:permissions.md#path-patterns-in-rules).
Scoped Bash rules match the command as written
(mirror:permissions.md#allow-and-deny-rules). If the policy limits writes or
network, choose one of these:

1. **Remove Bash**: leave it out of `tools`, or `disallowedTools: ["Bash"]`.
   This is the simplest and strongest option.
2. **Sandbox it** (mirror:typescript.md#sandboxsettings):

```typescript
sandbox: {
  enabled: true,
  allowUnsandboxedCommands: false, // the model can't ask to leave the sandbox
  // failIfUnavailable: left at its default (true): no silent unsandboxed fallback
  filesystem: { allowWrite: ["./output"] },
  network: { allowedDomains: ["registry.npmjs.org"] },
},
```

What the sandbox does and doesn't do:
- `allowUnsandboxedCommands` defaults to `true`: the model can set
  `dangerouslyDisableSandbox`, and the call falls back to the permission
  system. Set it to `false` unless the policy has a row for that.
- `excludedCommands` run unsandboxed with no model involvement. Each entry is
  a policy row.
- `autoAllowBashIfSandboxed` defaults to `false` from v0.3.324. Under
  `dontAsk`, Bash calls then need an allow rule.
- The network list covers sandboxed commands, **not `WebFetch`**
  (mirror:typescript.md#sandboxnetworkconfig). Use a host guard for that.
- The proxy filters by hostname without TLS inspection. Domain fronting can
  get around it, and an allowed `allowUnixSockets` entry such as the Docker
  socket gives the host away. Stronger isolation is `cas-ship`'s
  (mirror:secure-deployment.md#sandbox-runtime).
- If the sandbox can't start, the query ends with `error_during_execution`
  (`sandbox_required_unavailable`). Handle it in the result handler
  `cas-build` writes.

## 4. Several hooks on one call; hooks after the call

- When several `PreToolUse` hooks decide, `deny` beats `defer`, which beats
  `ask`, which beats `allow` (mirror:hooks.md#outputs). One guard's deny is
  enough.
- A hook `allow` doesn't skip deny or ask rules, and doesn't approve a
  critical-path removal (mirror:permissions.md#how-permissions-are-evaluated).
- `PostToolUse` runs after the tool has run, so it can't block it. It can
  replace what Claude reads (`updatedToolOutput`). That's useful for redacting
  secrets, but it is not a boundary against what the tool already did
  (mirror:hooks.md#outputs).

## 5. The guard checker: rules GR-1 to GR-10

`scripts/cas_guard_check.mjs` works on tokens, not a type-checked AST. It
reads one file at a time, so a callback defined in another file, or built by
a factory function, isn't followed. GR-10 is the one rule that reads beyond
the TypeScript: it parses `.claude/settings.json` and `settings.local.json`
under the directories you pass. Each rule quotes a phrase from its mirror page; if the phrase
disappears upstream, the rule reports `STALE` and the run exits 2.

| Rule | Severity | Finds | Fix |
|---|---|---|---|
| GR-1 | error | `permissionMode: "bypassPermissions"` or `allowDangerouslySkipPermissions: true` | A mode from section 4 of [policy.md](policy.md), or a recorded reason |
| GR-2 | error | A `PreToolUse` matcher object with a callback that returns `"deny"` and no `onFailure: "block"` | Add `onFailure: "block"` (gate v0.3.317) |
| GR-3 | error | A function that returns a `"deny"` decision and also has a `catch` that returns `{}` or `continue: true` | Let the error propagate |
| GR-4 | error | `canUseTool` in an options object whose `permissionMode` is `"dontAsk"` (never called) or `"bypassPermissions"` (shadowed) | Pick the mode from the policy |
| GR-5 | error | `Write(` or `NotebookEdit(` path rules in `allowedTools` / `disallowedTools` | Write them as `Edit(` |
| GR-6 | error | `sandbox` with `enabled: true` and `allowUnsandboxedCommands` not `false`, or `failIfUnavailable: false` | Set `allowUnsandboxedCommands: false`; drop `failIfUnavailable: false` |
| GR-7 | warn | A path guard whose matcher names only file tools, while the file neither removes Bash nor enables a sandbox | Remove Bash or sandbox it (section 3) |
| GR-8 | warn | A `canUseTool` with no `"deny"` anywhere in it | A stub that approves everything isn't an approval |
| GR-9 | error | A `permission_policy: "always_ask"` in a file that sets `permissionMode: "dontAsk"` (denied even after a hook `allow`) | Drop one of the two; see approvals.md section 2 |
| GR-10 | warn | `dontAsk` in a file that loads project or local settings (`settingSources` unset or naming them) while a `.claude/settings*.json` under the scanned directory has `permissions.ask` rules | Remove the ask rule, or stop loading that source, or leave `dontAsk` |

Exit codes: 0 means clean (warnings allowed), 1 means one or more errors, and
2 means it couldn't verify (no mirror, a `STALE` rule, no TS or JS file, an
internal error).

## 6. Suppressing a finding

Put this comment directly above the flagged line:

```typescript
// cas-guard-allow GR-1: CI container with no network and a throwaway checkout (approved by J. Doe, 2026-12-07)
permissionMode: "bypassPermissions",
```

- The checker lists every suppression in its output.
- A `cas-guard-allow` comment with no reason is itself an error.
- Suppress only with the human's agreement, and add the reason to the policy
  table's Gap column.
