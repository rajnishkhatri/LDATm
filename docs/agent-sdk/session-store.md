---
type: overview
title: Persist Agent SDK sessions to external storage
description: 'Plain-English guide to SessionStore — storage types, the SessionStore contract, dual-write outcomes, best-effort mirroring, resume across hosts, and caveats.'
tags: [agent-sdk, overview, session-store]
---

# Persist Agent SDK sessions to external storage

By default the SDK writes session transcripts as JSONL under
`~/.claude/projects/` on the local disk. That on-disk file is the subprocess’s
primary record for the run. A **SessionStore** adapter is an optional
out-of-process **mirror**: it receives the same batches so another host can
resume from a matching working directory against your object store, key-value
store, or database.

The store does **not** replace local writes. Attach one when replicas cannot
share a filesystem; leave it off when a single machine and its
`~/.claude/projects/` tree are enough. For how disk and `append()` relate under
failure, see [Best-effort mirror](#best-effort-mirror). For continue / resume /
fork without a custom store, see [sessions.md](sessions.md). For hosting
patterns, see the Agent SDK hosting docs.

## Why use a store

Use a SessionStore when the **next** process that must resume may not see the
machine (or container filesystem) that wrote the transcript.

| Need | Why a store helps |
|---|---|
| Multi-host / serverless / CI | Replicas and runners do not share `~/.claude/projects/` |
| Ephemeral containers | The external copy survives restart, scale-in, and redeploy |
| Compliance and audit | Retention, encryption, and access control live in *your* backend |
| Cross-host resume | `load` can rehydrate a temp config dir on a different host |

A store is unnecessary for a long-lived single host that only resumes locally.
`InMemorySessionStore` is enough to exercise the API in tests; production needs
an adapter against durable storage (see [Storage types](#storage-types)).

## Storage types

Local JSONL under `~/.claude/projects/` remains the default on-disk path. The
SDK package does **not** ship a database client or cloud SDK; you bring your
own (for example `pg` for Postgres) and inject it into an adapter.

| Storage | What it is | Where it comes from |
|---|---|---|
| **Local JSONL** | Default transcript files under `~/.claude/projects/` | Built into Claude Code / the SDK subprocess |
| **`InMemorySessionStore`** | In-process store for development and testing | **Only** SessionStore implementation shipped with the SDK |
| **S3** (object store) | Reference adapter — copy, don’t install | `examples/session-stores/` (TS) / `examples/session_stores/` (Python) |
| **Redis** (key-value) | Reference adapter — copy, don’t install | Same examples trees (TS and Python) |
| **Postgres** (relational, JSON rows) | Reference adapter — copy, don’t install | Same examples trees (TS and Python) |

The three reference adapters exist in **both** TypeScript and Python. Copy the
closest one, wire your pre-configured client, and adapt. There is no packaged
S3, Redis, or Postgres store to import from the SDK dependency itself.

Contract methods the adapters implement (see
[The SessionStore contract](#the-sessionstore-contract)):

| Kind | Methods |
|---|---|
| **Required** | `append`, `load` |
| **Optional** | `listSessions`, `listSessionSummaries`, `delete`, `listSubkeys` |

## The SessionStore contract

Every adapter must implement **`append`** and **`load`**. Implement the
optional methods when list/delete/subagent helpers should hit the store rather
than local files:

| Method | Role |
|---|---|
| `append` | Persist one batch of opaque transcript entries for a `SessionKey` |
| `load` | Return those entries in order for resume / helpers |
| `listSessions` | Enumerate sessions the store knows about |
| `listSessionSummaries` | One-call metadata for pickers and dashboards |
| `delete` | Remove a session’s stored transcript |
| `listSubkeys` | Discover sidecar paths (e.g. subagent files) under a session |

```mermaid
flowchart LR
  Q["query"] --> L["Local JSONL first"]
  L --> A["store.append"]
  R["resume or continue"] --> Load["store.load"]
  Load --> T["Temp config dir"]
  T --> Q2["subprocess runs"]
  Q2 --> Del["Temp dir deleted"]
```

**Keying.** `SessionKey` addresses one transcript: `projectKey` (stable,
filesystem-safe encoding of the working directory) + `sessionId` (UUID) +
optional `subpath` (opaque suffix for subagent or sidecar files, e.g.
`subagents/agent-<id>`). When `subpath` is undefined, the key is the main
transcript. Resume or continue from a **cwd matching the original run** so
`projectKey` lines up.

In TypeScript, if you set `CLAUDE_CODE_PROJECT_DIR_NAME` beside
`CLAUDE_CONFIG_DIR` in a query’s `env`, the SDK keys that query’s entries and
its resume/continue lookups by that name. Standalone helpers such as
`listSessions` / `deleteSession` read the **process** environment, so set the
same vars on the host too. Requires Agent SDK v0.3.234 or later.

**Entries.** Treat them as opaque JSON-safe values: persist in order; `load`
must return deep-equal entries (byte-equal serialization is not required). For
session summaries, fold with `foldSessionSummary` / `fold_session_summary` on
main-transcript batches only (skip any batch whose key has a `subpath`). Stamp
`mtime` at persist time; serialize concurrent appends for the same session
(transaction, CAS, or per-session lock).

## Quick start

The SDK ships `InMemorySessionStore` for development and testing. Attach the
store on `query()`, capture `session_id` from the Result message, then call
`query()` again with the **same store** plus `resume` so the SDK loads from the
store instead of the local filesystem.

## Write your own adapter

Implement `append` and `load` against your backend. Add the optional methods if
you want list/delete/subagent helpers to hit the store. Both SDK repos include
runnable reference adapters under `examples/session-stores/` (TypeScript) and
`examples/session_stores/` (Python) — copy the closest type, inject your
pre-configured client, adapt. Validate with the shipped **conformance suite**
(optional methods skip when unimplemented). Each factory call must return a
store with empty backing storage.

## Dual-write outcomes

Every mirrored run writes locally and then to the store. **Which copy remains
durable after the process exits** depends on how the run started:

| How the run started | What lasts |
|---|---|
| Fresh session, or resume when the store has nothing | Local transcript under the config dir outlives the run; the store gets a mirrored copy |
| Run **resumed from** the store | Local materialization is a temp config dir deleted at run end → **the store holds the only durable copy** |

Plan for that second row when you care about mirror gaps: after a store-backed
resume, a batch that never lands in the store has no surviving local file. See
[Best-effort mirror](#best-effort-mirror).

To avoid leaving a fresh-session transcript on local disk, set
`CLAUDE_CONFIG_DIR` to a private temp directory in `options.env` (TypeScript:
spread `process.env`). Auth under a temp config needs a long-lived
`CLAUDE_CODE_OAUTH_TOKEN`, `ANTHROPIC_API_KEY`, or copied config files —
claude.ai login / `apiKeyHelper` in the usual user `settings.json` alone fails
with Not logged in.

**Conflicts (SDK throws at startup if combined with a store):**

- `persistSession: false` (TypeScript) — turns off the local writes the mirror
  needs. Python has no equivalent.
- File checkpointing (`enableFileCheckpointing` /
  `enable_file_checkpointing`) — backups stay local-only; not mirrored.

## Resume from the store

With a store plus `resume` or `continue` / `continue_conversation`, the SDK
asks the store for a transcript **before** spawning the subprocess
(`resume` → that ID; continue → store’s newest). On hit, it materializes a
temporary config directory, runs with `CLAUDE_CONFIG_DIR` pointing there, then
deletes it — so the store is the durable copy on this path.

What gets seeded into the temp dir differs by language:

| SDK | Seeded from real config |
|---|---|
| **TypeScript** | Credentials, `.claude.json`, user `settings.json` (strips plugin marketplace keys and nested `CLAUDE_CONFIG_DIR` in `env`). Auth via `apiKeyHelper` in settings works when resuming from the store (with recent SDK versions). |
| **Python** | Credentials and `.claude.json` only — user-settings `apiKeyHelper` fails with Not logged in on store resume; managed/project settings still work. |

When the store has **nothing**:

| Option | Behavior |
|---|---|
| `resume` | Passes the ID through; subprocess resumes local transcript as without a store |
| TS `continue: true` | Starts a **fresh** session |
| Python `continue_conversation=True` | Continues from the newest **local** session |

## Caveats

| Topic | What docs say |
|---|---|
| **Mirror is best-effort** | Failure retries, `mirror_error`, and which copy survives are spelled out in [Best-effort mirror](#best-effort-mirror). |
| **`getSessionMessages` + store** | Returns the **post-compaction** chain the agent would see on resume, not raw JSONL. For full history, call `store.load(key)`. |
| **`forkSession` + store** | Rewrites `sessionId` and remaps message UUIDs under a new key — not a byte/`CopyObject` shortcut. |
| **Subagent transcripts** | Mirrored under `subpath: "subagents/agent-<id>"`. `listSubkeys` required for `listSubagents` and for resume to restore subagent files; without it only the main transcript is materialized. |
| **Retention** | SDK never deletes from your store. You own expiry/lifecycle. Local `cleanupPeriodDays` sweeps only local files; store-resumed runs have **no** local transcript left. |

## Supported surfaces

**TypeScript** — `sessionStore` on: `query()`, `startup()`, `listSessions()`,
`getSessionInfo()`, `getSessionMessages()`, `renameSession()`, `tagSession()`,
`deleteSession()`, `forkSession()`, `listSubagents()`,
`getSubagentMessages()`.

**Python** — `session_store` on `ClaudeAgentOptions` for `query()`. Store-backed
helpers: `list_sessions_from_store()`, `get_session_info_from_store()`,
`get_session_messages_from_store()`, `list_subagents_from_store()`,
`get_subagent_messages_from_store()`, `rename_session_via_store()`,
`tag_session_via_store()`, `delete_session_via_store()`,
`fork_session_via_store()`. Standalone `list_sessions()` etc. still read local
files. No Python `startup()`.

## Best-effort mirror

The SessionStore path is **best-effort**: local disk is the primary record for
the active run; the external store trails it and must not be treated as a
synchronous commit of every batch.

### Ordering

The Claude Code subprocess writes each batch to local JSONL **first**. Only
after that write does the SDK forward the same batch to `store.append()`. Disk
leads; the mirror follows. Your adapter should still persist batches in order
and serialize concurrent `append`s for one session (see
[The SessionStore contract](#the-sessionstore-contract)).

### When `append` fails

A failed `append` is retried up to **2 more times** (**3** attempts total).
Timeouts are **not** retried. Across retries the SDK dedupes by `entry.uuid`
(entries with no uuid are kept). If the batch still cannot be mirrored, the
SDK logs, emits `{ type: "system", subtype: "mirror_error" }`, **drops the
batch from the mirror path**, and the **query continues**. Watch for
`mirror_error` if you need to detect data loss on the store side.

### What that means in practice

- The **session run itself** does not stop because the mirror lagged or missed
  a batch.
- On a **fresh** session (or when the store had nothing to resume), the local
  transcript under the config dir remains the survivor; the store may be behind
  or missing that batch while the process keeps working.
- On a run **resumed from** the store, the local copy is temporary and is
  deleted at end of run — so a dropped mirror batch can leave **no** durable
  copy of those entries. That is the high-stakes case for monitoring
  `mirror_error`.

Which copy outlives the process is summarized under
[Dual-write outcomes](#dual-write-outcomes): fresh → local survives and the
store gets a copy; store-resume → store is the only durable copy.

## Source

Plain-English digest of the Agent SDK session-storage guide
(`code.claude.com/docs/en/agent-sdk/session-storage`). Option names use
TypeScript and Python forms where they differ.
