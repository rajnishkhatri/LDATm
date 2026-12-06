# Ledger schema (`ledger_schema: 1` and `2`), the version list, and the evidence files

The data contract of the eval-* family. `eval-analyze`, `eval-improve`,
`eval-align` and `eval-measure` write these files, and `scripts/eval_ledger.py
check` holds them to this page. ADR 0001 ("the failure list is the ledger")
records why the failure list doubles as the per-failure ledger: the router's main
question, "what's next for each failure", needs state that survives between
sessions, and some of that state (a sort decision, a harm-based priority, a merge)
has no other file it could be read from. ADR 0002 records why the calculator core
refuses what the keystone forbids.

Sections 1 to 10 hold for both schema numbers. Schema 2 (wave 2a) adds five
states for a row classified `generalization`, and the files of sections 11 to 13.

## Contents

1. The ledger file
2. Rows
3. States, next step and owner
4. Transitions
5. History entries
6. Ownership
7. Authors and the person-only fields
8. Counts are derived
9. The version list and the version id
10. Evidence files
11. Wave-2a files and their formats
12. The numbers, computed by the calculator core
13. What `check` holds in wave 2a
14. The honest limit

---

## 1. The ledger file

`<authored_home>/failure-list.md` is one OKF Concept:

- **Frontmatter:** `type: failure-taxonomy` and `ledger_schema: 1` or
  `ledger_schema: 2`, plus the usual `title`, `description` and `tags`.
- **Rows:** exactly one fenced `toml` block, holding only `[[failure]]` rows.
  `tomllib` parses it; no other package is needed.
- **Counts:** one generated table between `<!-- eval_ledger:report:begin -->` and
  `<!-- eval_ledger:report:end -->`. Only `eval_ledger.py report --write` writes
  between the markers.

**The schema number.** A schema-1 ledger MUST hold only wave-1 states. Before the
first wave-2a state is written into a ledger, `eval-align` MUST raise its
frontmatter to `ledger_schema: 2`, with one `log.md` line where the OKF log
applies. A schema-1 ledger stays valid: nothing migrates it. Any other number
fails `check`.

The empty ledger that the first run creates:

````markdown
---
type: failure-taxonomy
ledger_schema: 1
title: 'Failure list'
description: 'The failure list for this workspace: one row per failure, with its state, class and history; the states table gives each row its next owner.'
tags: [llm-eval, failure-taxonomy]
---

# Failure list

A person decides every row. Counts come only from `eval_ledger.py report`.

```toml
# [[failure]] rows. Format: eval-lifecycle references/ledger.schema.md
```

<!-- eval_ledger:report:begin -->
<!-- eval_ledger:report:end -->
````

After writing it, run `eval_ledger.py report --write` to fill the table, then
`eval_ledger.py check`.

## 2. Rows

Each `[[failure]]` row carries these fields, and no others. An unknown field,
such as `count` or `rate`, fails `check`, because counts are derived (section 8).
Schema 2 adds no row field: the rubric, the labels, the split, the check and the
runs live in their own files (section 11).

| Field | Value | Rule |
|---|---|---|
| `id` | `F01`, `F02`, … | Required and unique. Ids run from `F01` with no gap. A row is retired, never deleted, so an id is never reused. |
| `name` | text | The person's name for the failure. Required from `named` on. |
| `definition` | one line | Required from `named` on. |
| `examples` | list of trace ids | At least one from `named` on. Each example must sit in a set and carry `present = 1` for this failure in its latest round. |
| `state` | `observed`, `named`, `classified`, `fixed`, `retired`; in schema 2 also `rubric agreed`, `labeled`, `split`, `tuned`, `frozen` | Required. `gated` and `monitored` stay reserved for wave 3. |
| `class` | `""`, `specification`, `generalization` | `""` while `observed` or `named`; set from `classified` on; `specification` in `fixed`; `generalization` in each of the five wave-2a states. |
| `priority` | integer, 0 or more | `0` means "order by rate". A row above 0 is moved up by a person: rows with a priority come first, 1 before 2, then the rest by the pinned group's rate. |
| `priority_reason` | text | Required when `priority` is above 0, for example a rare failure that does real harm. |
| `retired_into` | list of ids | Only on a retired row: the rows it was merged or split into. Each must exist. |
| `retired_reason` | text | Only on a retired row: why. Required when `retired_into` is empty (a drop). |
| `fix` | a recount id | The folder name under `<evidence_home>/recounts/`. Required in `fixed`; when set, the folder must exist. |
| `drafted_by` | an author | Required. Who drafted the row's text: `model:<id>` or `human:<id>`. |
| `history` | `[[failure.history]]` entries | At least one (section 5). |

Example:

```toml
[[failure]]
id = "F01"
name = "Undo step left unverified"
definition = "The authored script performs an undo or redo but never checks that the editor state changed back."
examples = ["run-20261118-121627-08-undo-redo-in-editor"]
state = "classified"
class = "specification"
priority = 0
priority_reason = ""
retired_into = []
retired_reason = ""
fix = ""
drafted_by = "model:claude-opus-5-5"

[[failure.history]]
at = 2026-12-01
event = "created"
to = "named"
by = "human:owner"
why = "Groups the round-1 notes on unverified undo and redo steps."

[[failure.history]]
at = 2026-12-02
event = "classified"
to = "classified"
by = "human:owner"
why = "The author skill never says to verify an undo; a clearer instruction should fix it."
```

## 3. States, next step and owner

| State | Class | Next step | Owner (wave) |
|---|---|---|---|
| `observed` | — | name it, define it, pick example traces | `eval-analyze`, axial coding (1) |
| `named` | — | sort it: specification or generalization | `eval-analyze`, axial coding (1) |
| `classified` | `specification` | fix it and prove the drop | `eval-improve` (1) |
| `classified` | `generalization` | write and agree a rubric | `eval-align` (2a) |
| `rubric agreed` | `generalization` | the expert labels traces, to the target for the rubric's kind of check | `eval-align` (2a) |
| `labeled` | `generalization` | split the piles | `eval-measure` (2a) |
| `split` | `generalization` | build the check and tune it on the development pile | `eval-measure` (2a) |
| `tuned` | `generalization` | write the line if it is missing, then freeze the check | `eval-measure` (2a) |
| `frozen` | `generalization` | one run on the test pile, then the corrected rate on a measured set; later, gate it | `eval-measure` (2a); then `eval-ship` (3, not built) |
| `fixed` | `specification` | guard it with fixed-set cases | `eval-ship` (3, not built) |
| `retired` | any | none; it was merged, split or dropped | — |

`gated` and `monitored` are named in ADR 0001 and stay reserved for wave 3. The
validator rejects them; each wave that adds a state bumps `ledger_schema` and
extends the validator.

## 4. Transitions

A row is created in `observed` or `named`. The wave-1 transitions are:

- observed → named
- named → classified
- classified → fixed (`specification` only, and only under DR-1)
- fixed → classified (a reopen, with a `why`)
- observed, named or classified → retired

The new ones (schema 2) are listed below. Each MUST be recorded as a history event
whose `by` is a listed person and whose `why` holds that person's words.

- classified (`generalization`) → rubric agreed: event `rubric_agreed`
- rubric agreed → labeled: event `labeled`
- labeled → split: event `piles_split`
- split → tuned: event `tuned`
- tuned → frozen: event `frozen`
- frozen → tuned: event `unfrozen`. The check changes, and its test pile is spent (AC-M15).
- tuned → split: event `untuned`; split → labeled: event `unsplit`
- rubric agreed, labeled, split, tuned or frozen → classified: event `reclassified`, a re-sort that may change the class
- rubric agreed, labeled, split, tuned or frozen → retired: event `retired`

A revision of the rubric is a `rubric_revised` event, and an amendment of the split
is a `piles_amended` event on a `split` row (DR-6). Neither changes the state.

A rename, redefinition, merge, split or priority move MUST be recorded as a history event. Every event's `by` MUST be `human:`.

A merged, split or dropped row stays in the file in state `retired`, with
`retired_into` (the target ids) or a `retired_reason`. No other row ever reuses
its id.

**DR-1, when a row may move to `fixed`.** When a recount exists for a
`specification` row: It may move to `fixed` only when all five hold: (1) the
before and after groups have the same agent and model; (2) both groups are clean;
(3) the files changed between the two versions, within `version_files`, are
exactly the files in `fix.diff`, with the same added and removed lines, ignoring
whitespace and diff headers; (4) the after rate on the target's test inputs is
lower than the before rate, both rates counting only the queries both groups
cover: a trace whose query (`sample.csv`'s `query`) only one group covers is
counted in neither rate and is listed with its query and its mark, and with no
query in both groups (4) cannot hold; (5) a person accepts. The result is
indicative, with no range; a recount's range waits for wave 2b. Amended
2026-11-29 under the owner's delegation (S3-A): proposed, pending the owner's
ratification and task 2A-18.

## 5. History entries

Each `[[failure.history]]` entry has five fields, all required:

| Field | Value |
|---|---|
| `at` | a date (`2026-12-01`) or a date and time; a wave-2a event needs a UTC date and time, `2026-12-01T10:00:00Z` |
| `event` | one of the events below |
| `to` | the row's state after the event |
| `by` | `human:<id>`, with `<id>` in `labelers` |
| `why` | the person's reason, in their words |

| Event | Moves the state | Use it for |
|---|---|---|
| `created` | (new) → `observed` or `named` | the first entry of every row, and only there |
| `named` | `observed` → `named` | giving an observed row its name, definition and examples |
| `classified` | `named` → `classified` | the sort: specification or generalization |
| `fixed` | `classified` → `fixed` | a recount that meets DR-1, accepted by a person |
| `reopened` | `fixed` → `classified` | a fixed failure that came back |
| `retired` | `observed`, `named`, `classified`, or a wave-2a state → `retired` | a merge, a split or a drop |
| `renamed` | no change | a new name |
| `redefined` | no change | a new definition |
| `examples` | no change | examples added or removed |
| `prioritized` | no change | a priority move, with `priority_reason` |
| `resorted` | no change (stays `classified`) | a class changed after a person re-sorts the row |
| `merged` | no change | on the row that absorbed others |
| `split` | no change | on a row created by a split, or one that kept part of a split row |
| `rubric_agreed` | `classified` (`generalization`) → `rubric agreed` | the expert agrees the rubric (schema 2) |
| `labeled` | `rubric agreed` → `labeled` | the expert says the labeling is enough |
| `piles_split` | `labeled` → `split` | the person approves the split |
| `tuned` | `split` → `tuned` | the person decides the check is tuned (DR-7) |
| `frozen` | `tuned` → `frozen` | the person freezes the check |
| `unfrozen` | `frozen` → `tuned` | the person changes a frozen check; its test pile is spent |
| `untuned` | `tuned` → `split` | back to tuning, for new check text |
| `unsplit` | `split` → `labeled` | back to labeling, before a re-split |
| `reclassified` | a wave-2a state → `classified` | a re-sort, which may change the class |
| `rubric_revised` | no change (a wave-2a state) | the expert revised the rubric |
| `piles_amended` | no change (`split`) | the person approved an amendment of the split |

The event that enters `split` is `piles_split`, because the event `split` already
means a split row. `check` replays the history: the first entry is `created`, each
later `to` is either the current state or a legal transition from it, and the last
`to` equals `state`.

## 6. Ownership

Only `eval-analyze` creates rows, edits names, definitions and examples, moves
rows from observed to classified, sets the class and priority, and retires rows.
Only `eval-improve` moves a row from classified to fixed or back, and sets `fix`.

In schema 2:

- Only `eval-align` MUST move a row from `classified` (`generalization`) to
  `rubric agreed` and on to `labeled`, and record `rubric_revised`. It also raises
  the ledger to `ledger_schema: 2` before its first wave-2a write (section 1).
- Only `eval-measure` MUST move a row from `labeled` to `split`, `tuned` and
  `frozen`, and back again (`unfrozen`, `untuned`, `unsplit`), and record
  `piles_amended`.
- `reclassified`, and a retirement from a new state, belong to `eval-analyze`,
  which owns the sort and the list.
- `eval-improve`'s moves do not change.

Each skill writes `state` and the history only for its own transitions, as the
ADR 0001 amendment records.

## 7. Authors and the person-only fields

**Authors.** Every note row, label row, ledger history entry and approval carries
an author. It is either `human:<id>`, with `<id>` listed in `labelers`, or
`model:<model-id>`. A `human:` id that is not in `labelers` fails `check`. A
check's verdicts carry `model:<judge_model>` or `code:<check id>`, and a verdict
is never a label.

**Person-only fields.** These fields MUST carry a `human:` author:

- in notes: `reader_label`, `note`, `second_note`, `first_bad_stage`, `last_good_stage`
- `predictions.md`
- every ledger history entry's `by`
- `set.toml`'s `approved_by` and each round's `closed_by`
- `recount.toml`'s `fix_approved_by` and `decided_by`
- `labels.csv`'s `checked_by`

In wave 2a, these fields MUST also carry a listed `human:` author:

- the rubric's `expert` and `agreed_by`;
- every rubric label's `author`, which MUST be the rubric's expert;
- `split.toml`'s `approved_by`, and each split amendment's `approved_by`;
- `check.toml`'s `approved_by`, `frozen_by` and `line_by`;
- every ledger history `by` for the new events.

A model may author only: sample and audit rows, proposals marked DRAFT, label marks that a person then checks, version-list entries that a person then labels and confirms, and fix drafts that a person then approves. In wave 2a, a model may also author: a rubric draft until the expert agrees it; the check's text (a prompt or code) for the person to approve; the split the core computes, for the person to approve; and verdicts, which are never labels.

**`PENDING HUMAN`.** When the person asks in words for a run without them, every
person-only field is written as the exact text `PENDING HUMAN`, no ledger state
advances, and the run ends with one ratification list of every pending item. A
notes row whose person-only fields are all `PENDING HUMAN` or empty may carry a
model author; any other value in a person-only field needs a listed person.
`check` WARNs on `PENDING HUMAN` cells in an open round, with a count, and FAILs
on them in a closed round. A run without the person closes no round, so its
`PENDING HUMAN` cells stay in an open round until a person closes it. A
version-list entry whose `confirmed_by` is still `PENDING HUMAN` fails `check`
(section 9). In wave 2a, such a run writes no rubric label, rubric agreement,
split approval, check approval, freeze or line, except as `PENDING HUMAN` in a
field that holds one, starts no judge run, and advances no state. A rubric label
is never `PENDING HUMAN`: it is a row the expert gives, or no row.

## 8. Counts are derived

No count or rate is typed into the ledger. The only numbers in `failure-list.md`
sit in the generated block that `eval_ledger.py report --write` writes.

**The formula (the wave-1 one).** For each failure and each group:

> rate = traces with the failure present ÷ traces read

Worked example: in round 1 the pinned group has 4 traces read. A person checked
`F01` present on 1 of them and absent on 3. The pinned rate of `F01` is
1 ÷ 4 = 0.25. The uncertain group has 10 traces read, with `F01` present on 3:
its rate is 3 ÷ 10 = 0.30, shown beside the pinned rate with its n, never
compared with it as a before or an after.

The wave-2a numbers (the two rates, the corrected rate and its range) are in
section 12.

**What `report` counts.**

- **Set and round.** By default, the latest approved set in name order (`--set`
  picks another). Counts come from the latest round in that set that has a checked
  label; the stage tally comes from the latest round that has notes.
- **Checked labels only.** A mark counts once `checked_by` names a listed person.
  `present` is the number of traces in the group with a checked `present = 1` for
  the failure; `read` is the number of traces in the group whose mark for that
  failure is checked. In a complete round every trace read has a checked mark, so
  `read` is the number of traces read. Unchecked marks are reported as waiting.
- **Groups.** A group is the traces that share agent, model, version id and
  version status, written `<agent>|<model>|<version id>` when clean and
  `<agent>|<model>|uncertain` when not. The pinned group matches the set's `[pin]`
  and is clean.
- **Which counts compare (DR-3).** Only clean groups are compared across versions,
  and the pinned group comes first. Other groups are shown beside it with their n.
  An uncertain group is never a before or an after.
- **Order (AC-X7).** Rows with a priority come first (1 before 2), then the rest by
  the pinned group's rate, highest first, then by id.
- **Rows counted.** Rows in `named`, `classified` or `fixed`, and in schema 2 also
  rows in `rubric agreed`, `labeled`, `split`, `tuned` and `frozen`. A row in any
  of the five new states MUST count as a `classified` row does: every relabel
  marks it for every included trace (AC-X5), the axial-coding form shows it
  (AC-X10), and `report` counts its rate and checks its examples. A class decision
  sent from the form on such a row MUST be listed as a conflict and left alone, so
  no form file changes; the row's re-sort is the person's decision in chat,
  recorded as `reclassified` (AC-L12). Observed rows have no definition to mark
  against, and retired rows are listed apart.
- **Stage tally (only with `[chain]`).** For the latest round: the number of
  reader-fail traces for each pair of last good stage and first bad stage; for each
  stage, the number of traces that passed it without failing there (an optional
  stage counts only for traces whose folder holds one of its output files); and
  the number of whole-chain reader passes. The most frequent pair is labeled
  "where to start reading, not who is at fault".
- **Stop rule (DR-2).** Reached when the set holds at least 20 reader-fail traces,
  counting every group, and the round added no new failure type. A failure type is
  new in a round when it has marks in that round and none in an earlier round of
  the set, or in a set before it in name order. So the first set's round 1 adds
  every type it marks, and a later set adds only the types no earlier set marked.
  The stop rule is reported, never a gate.
- **Recounts.** For each recount: the target's k of n before and after, on the
  queries both groups cover (DR-1 (4)); every trace whose query only one group
  covers, listed with its side, its query and its mark; whether DR-1 holds; and
  the label "indicative: no range (a recount's range waits for wave 2b)".
- **Wave-2a rows.** For each row in a wave-2a state, from files only: the rubric
  labels (passes, fails, defers, and labels changed); the piles, by label; for
  each check id, its latest development rates, its stability flips, and, once it
  has a test run, its test rates with the test-pile labels changed since that run
  listed beside them; and for each measured run, `measure correct`'s lines.

**The generated block.** First the wave-1 table: columns `id`, `name`, `state`,
`class`, `group`, `present`, `read`, `rate`; one line per counted row and group,
in the order above, with the pinned group marked `(pinned)`. A line above the
table names the set and round it was computed from. While some row is in a
wave-2a state, the block also holds one table of checks, with these columns: id,
kind, check id, test TPR, test TNR, measured set, group, raw rate, corrected rate,
range, line, reading. It has one line per measured run and group of each frozen
check, and one line for every other wave-2a row. While no row is in a wave-2a
state, the block is byte for byte what wave 1's `report --write` writes. `check`
fails when the block differs from a fresh `report`.

## 9. The version list and the version id

**The id.** A version id MUST be the first 12 hex digits of the SHA-256 of the lines `<path> <blob-id>\n`. The lines cover every file tracked at the commit whose path matches a `version_files` pattern, sorted by path in code-point order. Patterns are matched case-sensitively with `fnmatch`, where `*` also matches `/`. Only `eval_ledger.py version id` computes it.

Two commits that differ only outside `version_files` give the same id, so a
docs-only commit keeps the pinned group whole, and a helper change splits it.

**Version status.** A trace is `uncertain`, with no version id, when its commit
(`pin.commit_at`) is missing or not found in `agent_repo`, or its `pin.dirty_at`
value is `true`, missing or null. Otherwise its id is computed at that commit and
its status is `clean`. An uncertain trace is read and noted, sits in its own
group, and is never used as a before or an after count.

**The list.** `<authored_home>/prompt-versions.md` MUST be an OKF Concept with `type: reference` and `version_list_schema: 1`. It MUST hold one fenced `toml` block of `[[version]]` entries, each with: `id`, `label` (unique), `commits`, `previous`, `changed` (one line), `drafted_by`, and `confirmed_by` (`human:`).

```toml
[[version]]
id = "61eec3d65291"
label = "<the person's label>"
commits = ["b5035bc", "d5d4d7c"]
previous = ""
changed = "<one line on what changed, drafted from eval_ledger.py version diff>"
drafted_by = "model:<model-id>"
confirmed_by = "human:<id>"
```

- `previous` is `""` or the id of another entry.
- Traces mode drafts an entry (the commits seen, the previous listed version, and
  one line drafted from `version diff`); the person gives the label and confirms
  it. Until then `label` and `confirmed_by` read `PENDING HUMAN`, such an entry
  does not count as listed, and `check` fails on it (AC-D5: `confirmed_by` is
  `human:`) until the person labels and confirms it. A `model:` in
  `confirmed_by` fails too.
- `check` fails when a clean trace in an approved set, or a recount's before or
  after group, has a version id with no confirmed entry (AC-D1).
- The first run creates the list empty: the frontmatter, and a `toml` block with
  no entries.

## 10. Evidence files

All under `evidence_home`. A file there whose name or path matches an exclude
pattern (the defaults or `trace.exclude`) fails `check`.

| File | Holds | Written by |
|---|---|---|
| `sets/<set>/set.toml` | Seed, pin snapshot, `approved_by`, and each round's number, `closed_at` and `closed_by` | traces mode; a person approves. Each round's entry: axial-coding mode, when a person closes the round |
| `sets/<set>/sample.csv` | One row per trace under `trace_source` | traces mode |
| `sets/<set>/tracing-audit.md` | The tracing checklist compared with what the traces hold | traces mode |
| `sets/<set>/predictions.md` | The person's expected failures, written before new runs | a person, recorded by the skill |
| `sets/<set>/notes.csv` | One row per trace and round | a person, recorded by open-coding mode |
| `sets/<set>/observations.csv` | One row per observation the reader wrote while reading: `trace_id`, `round`, `stage`, `anchor`, `text`, `picked`, `author`, `at` (AC-N7) | a person, recorded by open-coding mode |
| `sets/<set>/open-coding-events.jsonl` | The reading form's session log, one JSON object per line, appended and never rewritten: each session's start and end, each trace opened, each saved answer with the reader's words verbatim, and each export (AC-N8). Lines with no decision are `unattributed` (AC-N12) | the form's local server, from the person's input |
| `sets/<set>/proposals-r<N>.md` | Groups drafted by a model, headed DRAFT, and one `json` block with the draft groups, the notes not placed and the draft class reasons (AC-X14) | axial-coding mode |
| `sets/<set>/axial-coding-events.jsonl` | The axial-coding form's decision log, one JSON object per line, appended and never rewritten: each session's start and end; each saved decision on a row's wording, a row's class, a trace's mark, a draft group or the round's close, with the person's words verbatim; and each export (AC-X9, AC-X14). Lines with no decision are `unattributed` (AC-N12) | the form's local server, from the person's input |
| `sets/<set>/labels.csv` | One row per trace, round and failure | axial-coding mode; a person checks |
| `sets/<set>/rounds.md` | One section per round | axial-coding mode |
| `recounts/<fix>/fix.diff` | The approved change | `eval-improve`; a person approves |
| `recounts/<fix>/version-diff.txt` | What `eval_ledger.py version diff` printed between the before and after commits | `eval-improve` |
| `recounts/<fix>/recount.toml` | Target, `fix_approved_by`, before and after sets and groups, `decision`, `decided_by` | `eval-improve`; a person approves the fix and decides |
| `align/<F>/rubric-labels.csv` | The expert's rubric labels for one failure (section 11) | the expert, recorded verbatim by `eval-align` |
| `measure/<F>/split.toml`, `piles.csv` | The split and the piles (section 11, DR-6) | `measure_run.py split --write`, from the core's computation; the person approves |
| `measure/<F>/check.toml` | The check's fields, the bar, the approval, the freeze and the line | `eval-measure` drafts it; the person approves it, freezes it and writes the line |
| `measure/<F>/judge-prompt.md` or `check.py` | The judge prompt in four sections, or the code check | `eval-measure`, as builder; the person approves |
| `measure/<F>/runs/<run>/run.toml`, `verdicts.csv`, `prompts/`, `answers/` | One run of the check | `measure_run.py render`, the route, `measure_run.py collect`; or `measure_run.py code` |

The rubric itself, `<authored_home>/rubric-<F>.md`, sits beside the ledger. The
judge prompt, the code check and the runs sit under `evidence_home`, not
`authored_home`, because they quote trace text (R6).

`eval_ledger.py check` does not read `observations.csv`, the two logs or the
`json` block. `oc_log.py check` holds the reading form's log and
`observations.csv` to their formats, `ax_log.py check` the axial-coding form's
log, and `ax_build_form.py` refuses a `json` block with a group that cites no
note or names a trace outside the set. Those formats, and the built form pages
and `.record-backups/` that the forms keep in a set's folder, are in
eval-analyze's `references/forms.md`.

**`sample.csv`**

```text
trace_id,order,included,exclude_reason,agent,model,commit,version,version_status,group,host_tags,query
```

- `trace_id`: the folder name; unique.
- `order`: the shuffled position, a unique integer from 1; the shuffle's seed is in
  `set.toml`.
- `included`: `1` or `0`. An excluded row gives `exclude_reason` (`unfinished` for a
  folder without `trace.finished_when`); an included row leaves it empty.
- `agent`, `model`, `commit`: read from `pin.agent_at`, `pin.model_at`,
  `pin.commit_at`. Required on included rows (`unknown` when the trace does not
  record one).
- `version`, `version_status`: `clean` with a 12-hex id, or `uncertain` with no id.
- `group`: `<agent>|<model>|<version>` when clean, `<agent>|<model>|uncertain` when
  not; empty on excluded rows.
- `host_tags`: the `trace.tags_at` values as `field=value` pairs joined by `; `.
  Host words, never eval labels.
- `query`: the value at `trace.query_at`. DR-1 (4) compares a recount's before and
  after traces by it.

**`notes.csv`**

```text
trace_id,round,reader_label,note,second_note,first_bad_stage,last_good_stage,author,at
```

- One row per included trace and round. A reader who revises a label within the
  round changes that row.
- `reader_label`: `pass`, `fail` or `PENDING HUMAN`. It is the reader's judgment of
  the work of `agent_under_test`, never the host's outcome.
- `note`: the reader's words, verbatim. Required on a fail: when the reader gives no
  words, it stays `PENDING HUMAN`. `second_note` is optional.
- `first_bad_stage`, `last_good_stage`: stage names from `chain.stages`, or
  `PENDING HUMAN`. With `[chain]`, a fail needs a first bad stage. The last good
  stage comes before the first bad stage, and is empty only when the first stage
  failed. On a pass both are empty. Without `[chain]` both stay empty.
- `author`: `human:<id>`, or `model:<id>` only when every person-only field in the
  row is `PENDING HUMAN` or empty.
- `at`: a date or a date and time.

**`labels.csv`**

```text
trace_id,round,failure_id,present,author,checked_by
```

- One row per included trace, round and failure in a counted state (section 8).
- `present`: `1` or `0`. `author`: who made the mark, `human:` or `model:`.
- `checked_by`: empty, `PENDING HUMAN`, or a listed `human:`. A mark counts only once
  `checked_by` names a person; a person's own mark is checked by naming them.
- A relabel mark (`present`) is not a rubric label (section 11).

**`set.toml`**

```toml
set = "set-01"                 # the folder name
created_at = 2026-12-01
seed = 20261201
approved_by = "PENDING HUMAN"  # becomes "human:<id>" when the person approves

[pin]                          # a snapshot of the binding's [pin] when the set was built
agent = "cursor"
model = "grok-4.7"
version = "61eec3d65291"

[[round]]
n = 1
closed_at = 2026-12-03         # closed_at and closed_by are set together
closed_by = "human:<id>"
```

- No note or label is recorded in a set before `approved_by` names a person.
- A round is closed when its `[[round]]` entry has `closed_at` and `closed_by`.
  Neither is ever `PENDING HUMAN`: a run without the person leaves the round open
  and lists its close for ratification. A closed round must be complete: every
  included trace has a note row with a pass or fail; no `PENDING HUMAN` cell is
  left; every fail has a note (and a first bad stage, with `[chain]`); the marks
  form a full grid of traces by failures, each checked by a person; and
  `rounds.md` has a `## Round <n>` section that records the stop-rule status. The
  grid's failures are every row marked in the round, and every row whose history
  is in a counted state both before the day the round closed and at the end of
  that day. Dates carry no time, so an event on the closing day may come before or
  after the close: a row named that day, or retired (merged or split) that day, is
  in that round's grid only if the round marks it.

**`rounds.md`**: one `## Round <n>` section per closed round, recording the traces
read; the failure types added, merged, split or retired; the reader fails; and the
stop-rule status, copied from `report`.

**`predictions.md`**: frontmatter with `author: human:<id>` (or `PENDING HUMAN`) and
`at:`, then the person's expected failures in their words, or the text
`no prediction` when they decline. It is written before new runs, so it goes in
the folder of the set those runs will form (or in the recount's folder); a set
folder that holds only `predictions.md` is a planned set, and `check` asks
nothing more of it until its `set.toml` or `sample.csv` appears.

**`proposals-r<N>.md`**: headed `DRAFT`, with `model:<id>` and the date. For each
group: a draft name, a one-line definition, the member trace ids with their note
text quoted, and why the group holds, stated as a hypothesis (same cause and same
fix). Then the notes it could not place. It ends with one `json` block, which the
axial-coding form reads.

**`recount.toml`**

```toml
failure = "F01"
fix_approved_by = "human:<id>"
decision = "fixed"            # "fixed", "not-fixed", or "PENDING HUMAN" until decided
decided_by = "human:<id>"

[before]
set = "set-01"
agent = "cursor"
model = "grok-4.7"
version = "61eec3d65291"
commit = "b5035bc"
traces = ["<trace id>"]       # the before group's traces on the target's test inputs

[after]
set = "set-02"
agent = "cursor"
model = "grok-4.7"
version = "<new id>"
commit = "<new commit>"
traces = ["<trace id>"]       # the fresh runs on the same test inputs
```

`eval-improve` writes it in stages, and only for a change a recount can prove
(`eval-improve` step 3 names the two cases it cannot). Once the person approves the diff: `fix.diff`,
and `recount.toml` with `failure`, `fix_approved_by`, `[before]`, and `decision`
and `decided_by` as `PENDING HUMAN`. Once the after version is committed:
`version-diff.txt`. Once the fresh runs are read and relabeled: `[after]`. Then the
person decides. `check` accepts a recount without `[after]` or
`version-diff.txt` while its row is not `fixed`; a `fixed` row needs all of it,
and DR-1 must hold.

The before and after rates come from each trace's checked marks for `failure` in
its set's latest round, counting only the traces whose `query` the other group
also covers (DR-1 (4)). `fix.diff` is a unified diff with paths relative to
`agent_repo`. `version-diff.txt` is the output of `eval_ledger.py version diff`
saved as is. `version diff` names a changed file that matches an exclude pattern
but never shows its lines; such a file still counts as changed, so DR-1 (3)
cannot hold for it.

## 11. Wave-2a files and their formats

Every wave-2a record carries a UTC date and time, written `YYYY-MM-DDTHH:MM:SSZ`
(a TOML date-time, or that text in a CSV cell). The refusals order events within
one day, which dates alone cannot do.

### 11.1 Terms the files share

- **Check id:** the first 12 hex digits of the SHA-256 of five lines, each ending in
  `\n` and encoded as UTF-8, in this order:
  - `file=` and the SHA-256 hex of the check's text file (`judge-prompt.md` or `check.py`), exactly as stored;
  - `kind=` and `code` or `judge`;
  - `shows=` and `json.dumps(shows, separators=(",", ":"), ensure_ascii=False)`;
  - `judge_model=` and the judge model, or nothing for a code check;
  - `temperature=` and `repr(float(temperature))`, the word `unset`, or nothing for a code check.

  A change to any of them gives a new check id. Only the calculator core computes
  it, as only `eval_ledger.py version id` computes a version id.
- **Shown text:** the parts of a trace that the rubric's `shows` names, in that
  order. Each entry is a file or a `file:json.path` value inside the trace folder.
  A file is read as UTF-8 text, and a `file:json.path` value is written as
  `json.dumps(value, ensure_ascii=False, indent=2)`; each part is preceded by the
  line `--- <entry> ---`. The core joins the parts with one newline, after removing
  each part's trailing newlines, and ends the text with one newline. It is what the
  expert sees when labeling and what the check is given, and `check.toml`'s `shows`
  must equal the rubric's. One function in the calculator core builds it:
  `measure_run.py render` calls that function to fill `{{TRACE}}`, and the leak scan
  reads its output, so the scan checks exactly what the judge sees. An excluded
  path is never read.
- **Words** of a text: the text normalized to Unicode NFC and split on whitespace,
  as `unicodedata.normalize("NFC", text).split()`. Words compare exactly, keeping
  case and punctuation. A run of 8 words is 8 consecutive words; a text of fewer
  than 8 words is one run of all its words.
- **Judged traces** of a failure: the traces of its development pile, its test pile
  and its measured runs.
- **The latest label** of a trace: its last row in `rubric-labels.csv`. The label
  as it stood at a time t is its latest row with an `at` earlier than t.

### 11.2 The rubric: `<authored_home>/rubric-<F>.md`

An OKF Concept with `type: rubric` and `rubric_schema: 1` in its frontmatter, plus
`title`, `description` and `tags`, holding exactly one fenced `toml` block:

```toml
failure = "F06"
expert = "human:owner"
pass_definition = "<the expert's words: what a trace without the failure looks like>"
fail_definition = "<the expert's words: what a trace with it looks like>"
rules = ["<a decision rule for a borderline case>"]
shows = ["input.txt", "response.txt"]    # what the expert sees and the check is given
check_kind = "judge"                     # or "code"; decided with the agreement
drafted_by = "model:claude-opus-5-5"
agreed_by = "human:owner"          # "PENDING HUMAN" until the expert agrees
agreed_at = 2026-12-01T10:00:00Z   # "" until the expert agrees

[[example]]
trace = "a0-20261201-0412"
set = "set-01"
label = "fail"
why = "<the expert's words>"
```

- A draft is headed DRAFT, with `drafted_by = "model:<id>"` and
  `agreed_by = "PENDING HUMAN"`. `expert` may stay `PENDING HUMAN` only while
  `agreed_by` does.
- `expert` is a person listed in `labelers`. `agreed_by` is `PENDING HUMAN` or the
  expert; never a model and never another person.
- `shows` is a non-empty list of files or `file:json.path` values inside the trace
  folder, none of them an excluded path. `check_kind` is `code` or `judge`.
- There is at least one `pass` example and one `fail` example. Each names an
  included trace of an approved set (`set`), and its `why` holds the expert's words.
- Once agreed, each example has the expert's contract row in `rubric-labels.csv`,
  appended at the agreement, and its label equals the expert's latest label for
  that trace.
- A revision changes the file in place, is agreed again (`agreed_at`), and is
  recorded as a `rubric_revised` history event quoting the expert.

### 11.3 The rubric labels: `<evidence_home>/align/<F>/rubric-labels.csv`

```text
trace_id,set,failure_id,label,reason,author,at
```

This is the label record's contract. A later labeling form writes the same rows to
the same file.

- `trace_id` and `set`: an included trace of an approved set, and that set.
- `failure_id`: the folder's failure.
- `label`: `pass`, `fail` or `defer`. `pass` means the failure is absent. A defer
  gets no pass or fail and sits in no pile.
- `reason`: the expert's words, required on every `fail`.
- `author`: the rubric's expert, `human:<id>`. Any other author fails `check`, and
  every `measure` subcommand that reads labels exits 1 naming the row.
- `at`: a UTC date and time. Rows are only ever appended, the moment the expert
  answers, so the times never go back; a trace's latest row is its label, and a
  changed label is a new row with the expert's reason.

### 11.4 The split: `<evidence_home>/measure/<F>/split.toml` and `piles.csv`

```toml
failure = "F06"
labels_sha256 = "<the SHA-256 hex of rubric-labels.csv as the split read it>"
seed = 1736219042                       # derived by DR-6 from the failure id and labels_sha256
training_share = 0.20                   # 0 for a code check
labels_through = 2026-12-02T09:14:00Z   # the latest label row the split used
approved_by = "human:owner"             # "PENDING HUMAN" until approved
approved_at = 2026-12-02T09:20:00Z      # "" until approved

[[amendment]]                           # zero or more; each adds new traces to the training pile only
at = 2026-12-03T11:02:00Z
traces = ["a0-20261203-0101"]
approved_by = "human:owner"
why = "<the person's words>"
```

```text
trace_id,set,pile,label_at_split,added_by
```

`pile` is `training`, `development` or `test`; `added_by` is `split`,
`amendment-<n>` or `resplit-<n>`. A re-split rewrites both files under DR-6's rule
and keeps the earlier ones in `split-<n>/` beside them, so `check` can tell which
traces an earlier test pile spent. `labels_sha256` must match the start of the
current `rubric-labels.csv` (rows are only appended), and `check` recomputes the
split from those rows.

**DR-6, the pile split** (the row is `labeled`). **The first split.** Take every
trace whose latest rubric label is `pass` or `fail`; deferred traces go in no pile.
Put the rubric's examples in the training pile. Then, for each label apart, passes
first, shuffle that label's trace ids, sorted in code-point order, with one
`random.Random(seed)`. The `seed` is the first 8 hex digits of the SHA-256 of
`<failure id>|<the SHA-256 hex of rubric-labels.csv as the split read it>`, read as
an integer; it is recorded, never chosen. From that label's n traces, the training
pile gets max(e, the share × n, rounded half up), where e is that label's examples
already there. The share is 0.20 for a judge unless the person picks 0.10 to 0.20.
For a code check the share is 0, so a code check splits about 0/50/50: a
deliberate departure from the book's shares, because a code check has no prompt to
take examples. The development pile gets half of the rest, rounded down, and the
test pile the remainder. **An amendment** (AC-M7) adds only traces labeled after
the split's labels, and only to the training pile. It is one `[[amendment]]` entry in
`split.toml` (its time, its traces, `approved_by` and the person's words), with a
`piles_amended` event, and `check` recomputes the disjointness, the labels and the
leak scan. **A re-split**, after `unsplit`, keeps every trace in its earlier pile,
except that each trace of an earlier test pile moves to the development pile. Only
traces in no earlier pile are shuffled and split as above, so the new test pile
holds only traces that no earlier run has judged. **WARN,** for a judge, when the
development or the test pile holds fewer than 30 real passes or 30 real fails
(handbook "Labels and piles"); for a code check, when the labels number fewer than
50 in all.

How the core applies it: the examples whose latest label is that label go first;
the shuffle covers that label's other traces (the sorted list, shuffled in place by
the one `random.Random(seed)`, passes before fails); the first of them fill the
training pile up to its count, the next go to the development pile, and the rest
to the test pile. `piles.csv` lists training, then development, then test, each in
code-point order of the trace id.

### 11.5 The check: `<evidence_home>/measure/<F>/check.toml`

```toml
failure = "F06"
kind = "judge"                      # or "code"
file = "judge-prompt.md"            # or "check.py"
shows = ["input.txt", "response.txt"]          # equal to the rubric's
judge_model = "<the binding's judge_model>"   # judge only
temperature = 1.0                   # judge only: above 0, or "unset" where the route cannot set it
bar = 0.90
bar_why = ""                        # the person's words when they set another bar
drafted_by = "model:claude-opus-5-5"
approved_by = "human:owner"         # "PENDING HUMAN" until the person approves the text
approved_at = 2026-12-02T10:00:00Z
approved_check = "<12 hex>"         # the check id the person approved
frozen_check = ""                   # the check id, set at the freeze
frozen_by = ""
frozen_at = ""
line = ""                           # a number between 0 and 1, written before the first measured run
line_by = ""
line_at = ""
line_why = ""
```

- `kind` equals the rubric's `check_kind`, and `shows` equals the rubric's.
- A judge check's temperature is above 0, or `unset` where the route cannot set
  one. A code check leaves `judge_model` and `temperature` empty.
- `approved_check` names the check id whose text the person approved. The person
  approves each new check text, so a new check id needs a new approval.
- The freeze fields (`frozen_check`, `frozen_by`, `frozen_at`) are set together, and
  so are the line's (`line`, `line_by`, `line_at`, `line_why`). While the row is
  `frozen`, `frozen_check` equals the current check id: the check's text and its
  verdict-relevant fields do not change.

**`judge-prompt.md`:** four sections, `## Task`, `## Definitions`, `## Examples` and
`## Output`, in that order, and no other `##` heading.

- `## Task`: the task and the one criterion, one yes-or-no question about one
  failure.
- `## Definitions`: the rubric's pass and fail definitions, verbatim, with any
  added clarification after them.
- `## Examples`: one to eight training-pile traces that clearly pass or clearly
  fail. Each example starts with a line `### Example <n>: trace <trace id>` and ends
  with its answer, `{"reasoning": "…", "answer": "Pass"}`, whose answer is the
  expert's label.
- `## Output`: a short reason and then Pass or Fail, as a JSON object with
  `reasoning` first and `answer` second.
- The trace being judged enters through one `{{TRACE}}` line, filled with its
  shown text. The template is `eval-measure/assets/judge-prompt.template.md`.

**`check.py`:** one function, `check(trace_dir)`, that takes a trace folder (a
`pathlib.Path`) and returns `"pass"` or `"fail"`. It reads only the shown files,
imports only these standard-library modules: `json`, `re`, `pathlib`,
`unicodedata`, `string`, `math`, `collections`, `itertools`, `functools`,
`datetime`, `csv`, `textwrap`, `difflib`, `fnmatch`, `typing`, `dataclasses`,
`enum`, `statistics`, `decimal`, `fractions`; writes nothing; and opens no
connection. It names no trace and holds no trace text.

### 11.6 A run: `<evidence_home>/measure/<F>/runs/<run>/`

```toml
# run.toml
run = "dev-03"                      # the folder name: lowercase letters, digits and hyphens
purpose = "dev"                     # dev, stability, test or measured
check = "<12 hex>"
kind = "judge"
judge_model = "<as the route reports it>"   # "" for a code check
temperature = 1.0                   # must equal the check's: a number above 0, or "unset"; "" for code
route = "<the binding's judge_runner>"      # "code" for a code check
isolation = "prompt-only"           # subagents route: one rendered prompt's text, no path, no tools
measured_set = ""                   # the approved set, for purpose = measured
started_at = 2026-12-02T10:05:00Z   # when render or code created this folder
collected_at = 2026-12-02T10:31:00Z # "" until collect (or code) completes the run
author = "model:<judge_model>"      # or "code:<check id>"; "" until collected
```

```text
verdicts.csv: trace_id,set,verdict,reasoning
```

- A run exists from the moment `render` or `code` creates its folder, collected or
  not.
- `verdict` is `pass`, `fail` or empty (no parseable answer, listed by `collect`).
  An empty verdict counts as a miss in the two rates and in the bootstrap's pairs,
  and is left out of a measured run's m.
- For a judge, `prompts/<trace id>.txt` holds each rendered prompt, and the route
  writes `answers/<trace id>.json` as `{"trace_id": "…", "model": "<as reported>",
  "temperature": 1.0, "raw": "<the model's whole reply>"}`. `collect` reads the
  `reasoning` and `answer` from `raw`, and writes each reasoning verbatim.
- On the subagents route (`judge_runner = "subagents"`), each judge subagent gets
  only one rendered prompt's text, inline, with no workspace path and no tools, and
  the run records `isolation = "prompt-only"`. On a command route the owner runs
  the command, and `isolation` is `""`.

## 12. The numbers, computed by the calculator core

Every wave-2a number comes from `scripts/eval_measure.py`, which `eval_ledger.py`
loads by its path: through `report`, and through `eval_ledger.py measure labels`,
`split`, `plan`, `rates`, `stability` and `correct`. No skill types one or works
one out by hand. A seventh subcommand, `measure shown --failure F --trace T`,
prints no number: it prints the expert's view of one trace while labeling,
`agent_under_test` and the trace's shown text from the core's one shown-text
function, so the expert sees exactly what a judge's `{{TRACE}}` is given.

- **The two rates** (handbook "Tune, then freeze"), read on one run against each
  trace's rubric label (its latest label for a development or stability run, and
  the label as it stood at the run's `started_at` for a test run):
  - the **pass-catch rate** (true positive rate, TPR): the real passes the check
    passed ÷ the real passes, printed as p of P;
  - the **fail-catch rate** (true negative rate, TNR): the real fails the check
    failed ÷ the real fails, printed as f of F.

  A trace with no parseable verdict counts as a miss: it is in its label's total,
  and never in the count the check got right. A run with no real passes, or no
  real fails, prints "no rate: no real passes in this run" (or fails) for that side.
  For a test run, the labels changed since `started_at` are listed beside the
  rates, which do not change with them.
- **The line:** the success rate that counts as good enough for the failure, the
  share of traces free of it, between 0 and 1. The person writes it before the
  failure's first measured run.
- **The raw rate**, per group of a measured run, the pinned group first: k of m,
  where m counts the traces with a parseable verdict and k the passes among them.
- **The corrected rate:** (raw pass rate + TNR − 1) ÷ (TPR + TNR − 1), kept between
  0 and 1, with the test run's two rates. Worked example: TPR 0.90, TNR 0.80 and a
  raw rate of 0.76 give (0.76 + 0.80 − 1) ÷ (0.90 + 0.80 − 1) = 0.80.
- **The coin flip:** when TPR + TNR − 1 on the test run is below 0.05, no corrected
  rate is printed: the check is no better than a coin flip; do not correct, fix the
  check.
- **The 95% range** (`automated-evaluators.md`, "Step 4: Quantify Uncertainty with
  a Bootstrap"): 20,000 resamples of the test run's (label, verdict) pairs, a miss
  included as a pair the check got wrong, each as large as the test run, drawn with
  replacement with `random.Random(seed).randrange`; in each, TPR and TNR are
  recomputed, the resample is skipped if it holds no real pass or no real fail or
  its TPR + TNR − 1 is below 0.05, and otherwise the correction is applied to the
  fixed raw rate and kept between 0 and 1. The range is the 2.5th and 97.5th
  percentiles of the kept values, with linear interpolation between order
  statistics. `seed` is the first 8 hex digits of the SHA-256 of
  `<check id>|<measured set>`, read as an integer. The count of kept resamples is
  printed, and no range is given when none was kept.
- **The reading:** "acceptable: the low end L is above the line" when L is above
  the line, and "not shown acceptable: the low end L is at or below the line"
  otherwise, with the book's reading of the two test rates where a row of
  `automated-evaluators.md`'s Table 5-4 applies. When both test rates are below 0.7
  the reading is withheld: "unreliable: improve the check before drawing
  conclusions". The result is labeled "corrected rate with a 95% bootstrap range"
  for this one check: there is no single number for the whole agent.
- **The stability check:** 3 to 5 runs of a judge on the same development-pile
  traces under one check id, at a temperature above 0 (or `unset`, with a WARN);
  every trace whose verdict differs between runs is listed. A code check has no
  stability runs.

**DR-7, when a check may be marked tuned** (the row is `split`). All hold for the
current check id: the person approved its text; it has a development run, and its
latest one gives both rates at or above the person's bar; for a judge, 3 to 5
stability runs exist on it; and no leak-scan or test-pile refusal fires. Then the
person decides. From `tuned` on, `check` requires the runs to exist, and WARNs
when the latest development run is below the bar.

**DR-8, reading the corrected rate.** Refuse when TPR + TNR − 1 is below 0.05.
Otherwise compute the corrected rate and its range, and read the low end against
the line, withholding the reading when both test rates are below 0.7. A line
written at or after the first measured run is refused.

**DR-9, judge runs.** A run starts only on the person's yes, after `eval-measure`
states the number of calls and `judge_cost`. There are as many development runs as
tuning needs, each batch approved; 3 to 5 stability runs on one check id; exactly
one test run for each frozen check id; and one measured run for each measured set.

## 13. What `check` holds in wave 2a

`check` reads every rubric, label file, split, check and run, and exits 1 on any
of the following (AC-V8):

- **Schema 2:** a wave-2a state in a schema-1 ledger; a wave-2a state whose class is
  not `generalization`; a transition section 4 does not allow; or a requirement of
  the list below missing.
- **The binding:** a `kind = "judge"` check while `judge_model` or `judge_runner` is
  `<none>`.
- **The rubric:** its format; no `shows` or `check_kind`; an `expert` or `agreed_by`
  that is not a listed person; an example outside an approved set, or with no
  contract row; an example whose label differs from the expert's latest label.
- **A rubric label:** not the expert's; a value other than `pass`, `fail` or
  `defer`; a `fail` with no reason; a `failure_id` that is not its folder's; a
  trace that is not an included trace of an approved set.
- **The piles:** a trace in two piles; a pile trace whose latest label is not
  `pass` or `fail`; a rubric example in the development or test pile; a test pile
  already spent by another check id; an amendment that adds a trace to a pile
  other than training, or a trace labeled before the split; a re-split that moves a
  trace out of its earlier pile, other than a spent test trace into the
  development pile.
- **The check:** the judge prompt's four sections, its definitions or examples; the
  code check's rules; a run of 8 words from a judged trace's shown text in the
  check's text or the rubric, outside every training trace's shown text; a `shows`
  or a kind that differs from the rubric's; a judge check at temperature 0.
- **A run:** a test-pile trace in a run before the freeze, under another check id,
  or in a second test run; a set of stability runs that breaks its conditions; a
  measured trace that sits in a pile; a judge model or a temperature other than
  the check's; a subagent run whose `isolation` is not `prompt-only`.
- **The line:** missing, or written at or after the failure's first measured run,
  once a measured run exists.
- **A new judge model:** a frozen judge check whose `judge_model` differs from the
  binding's.
- **A recount:** DR-1 as amended.

**Required by state.** Each new state carries what the states before it need,
plus its own:

- **from `rubric agreed`:** `rubric-<F>.md` exists and parses; its `agreed_by` is the rubric's expert; it names `shows` and `check_kind`; and every example has the expert's contract row in `rubric-labels.csv` (AC-A5);
- **from `labeled`:** `rubric-labels.csv` holds at least one `pass` and one `fail` by the expert;
- **from `split`:** `split.toml` carries a person's `approved_by`, and `piles.csv` holds the split;
- **from `tuned`:** `check.toml` carries a person's `approved_by`, and the current check id has at least one development run and, for a judge, 3 to 5 stability runs (DR-7);
- **in `frozen`:** `frozen_check` equals the current check id.

`check` WARNs, and still exits 0 (AC-V9), when: for a judge, the development or
the test pile holds fewer than 30 real passes or fewer than 30 real fails, or for a
code check the labels number fewer than 50 in all; a run holds traces with no
parseable verdict, with their count; a tuned or frozen check's latest development
run on its check id is below the bar; a frozen judge check's stability runs show
flips; a run's temperature is `unset`; a test-pile label changed after that pile's
test run.

`check`, every `measure` subcommand, `eval_measure.py` and `report` without
`--write` write nothing.

## 14. The honest limit

`eval_ledger.py` checks provenance as recorded. It cannot tell who typed a value:
a note a model wrote and marked `human:` would pass `check`. In wave 2a it cannot
tell who typed a label, or whether a verdict came from the judge or was typed by
someone. What stands against that is the skills' role rules and the person's own
review when closing each round and approving each check, not the script.
