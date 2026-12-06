# Tracing checklist

What every trace should record before anyone measures anything, from handbook
"Before you start", plus the three prompt rules in handbook "1. Know what you are
scoring". "Logs are cheap to keep and painful to rebuild": a reader can only judge
what the trace shows, and a count can only split by what the trace records.

`eval-analyze` traces mode compares each new set with this list and writes
`<evidence_home>/sets/<set>/tracing-audit.md` (format below). The audit reports
gaps; it fixes none. Any logging fix is proposed to the host owner, and
`eval-analyze` does not edit the host.

## The items

| # | Item | Source | What a gap hides from a reader |
|---|---|---|---|
| C1 | The request: the input of every trace (`trace.query_at`) | "Before you start" | what the agent was asked to do, so no judgment is possible |
| C2 | Each model call: what it was sent, and what it answered with its reasoning | "Before you start" | why the agent did what it did; the first bad step inside the agent's own work |
| C3 | Each tool call: its arguments, its reply and its errors | "Before you start" | whether a failure came from the call, the tool or the use of its result |
| C4 | What was retrieved (only if the agent retrieves) | "Before you start" | whether a wrong answer came from the lookup or from the answer step |
| C5 | The final answer or output | "Before you start" | the outcome the user saw |
| C6 | For each step: how long it took, and the tokens in and out | "Before you start" | slow or costly steps; any cost split later |
| C7 | For each request: the time, the session and user ids, and the tags to split by (kind of user, channel) | "Before you start" | every breakdown by user, channel or time |
| C8 | The prompt version, in every trace | "Before you start" | a prompt edit, a model change and a shift in the data look the same |
| C9 | The exact model version, in every trace | "Before you start" | which model produced the trace |
| C10 | The model version is pinned: an exact version, not a floating name, for the agent and every judge | "Before you start" | a provider change overnight, read as a change in the agent |
| C11 | Repeats: temperature 0, or each case run several times, with a failure that comes and goes rerun and counted | "Before you start" | whether one trace is the agent's usual path or one unlucky draw |
| C12 | The host's dirty flag covers every `version_files` pattern | binding `pin.dirty_at`; spec AC-T6 | an uncommitted edit to an uncovered file: two runs with the same commit stamp may have read different files |
| C13 | The autonomy decision is in the agent's prompt: whether it asks or picks the likely meaning, whether it confirms before an action that cannot be undone, which tools it may call and which argument values are in bounds | "1. Know what you are scoring" | whether asking, or acting without asking, was a failure |
| C14 | Each prompt is a template in its own file, under version control, with a tag or hash for every version | "1. Know what you are scoring" | which prompt a trace ran; a fix that cannot be diffed or proven |
| C15 | A cap on the number of steps an agent loop may take, and a timeout | "1. Know what you are scoring" | runaway loops read as slow successes or silent failures |

Three more rules from "Before you start" are not trace properties, so the audit
does not mark them; every eval-* skill follows them instead:

- Keep the labeled sets apart: "a fixed-set case may not sit in any prompt or in
  the fine-tuning data". "A case the model has already seen, in a prompt or in
  training data, no longer tests anything." (`eval-improve` refuses a fix that
  copies a test case into the prompt for this reason.)
- People who know the subject do the labeling, never people or models with no
  context on the application.
- Logs come first, before any check exists.

## How to audit a set

1. Read only the files that the binding and this list point to, in a few traces of
   each group, and, for C13 to C15, the files in `agent_repo` that hold the
   agent's prompt and set-up, at the commit of each clean group (the pinned group
   at least), with `git -C <agent_repo> show <commit>:<path>`, which only reads;
   never the work tree, and never an excluded path (`binding.schema.md`,
   `trace.exclude`).
2. Mark each item **present**, **partial** (recorded in some traces, or only part
   of it), or **missing**, and name the evidence file: a file in the trace
   folder, or, for C13 to C15 (rules about the agent's prompt and set-up, not
   about one trace), the file in `agent_repo` that shows it, written
   `<commit>:<path>`; mark it **partial** when the clean groups' versions differ
   on it, and say that an uncertain group cannot be tied to a version. Every
   item keeps its row. An item that does not apply to the agent's shape (for
   example C4 for an agent that does not retrieve) is marked **present**, since
   the traces lack nothing they should hold, with `.eval/binding.toml`
   (`agent_shape`) as the evidence file and "nothing: does not apply, <why>" as
   what the gap hides.
3. Mark as **self-reported** any value the agent typed itself rather than the host
   recording it, such as times or a status the agent wrote into its own metadata
   file. A self-reported value tells you what the agent claimed, not what
   happened.
4. For C12, list every `version_files` pattern that the host's dirty flag does not
   cover. On the LDATm pilot the flag covers only the `ldatm` skill paths, so it
   misses `AGENTS.md`, `.cursor/rules/architecture-principles.mdc` and
   `.ldatm/binding.toml`.
5. Write what each gap hides from a reader, in the words of the table above where
   they fit.
6. List the logging fixes as proposals for the host owner. Do not make them.

## `tracing-audit.md`

```markdown
# Tracing audit: <set>

Compared with the eval-lifecycle tracing checklist on <date>, by model:<id>.
Traces looked at: <trace ids>.

| # | Item | Status | Evidence file | Self-reported | What the gap hides from a reader |
|---|---|---|---|---|---|
| C1 | The request | present | intake.json (test_source.path) | no | — |
| C6 | Step times and tokens | partial | author-meta.json (duration_s) | yes | no token counts; the author time is the agent's own claim |
| C4 | What was retrieved | present | .eval/binding.toml (agent_shape) | no | nothing: does not apply, the agent does not retrieve |

## Dirty-flag coverage (C12)

The host's dirty flag (`<pin.dirty_at>`) does not cover: <version_files patterns>.

## Proposed logging fixes (for the host owner)

- <fix>, which would close <item>.
```
