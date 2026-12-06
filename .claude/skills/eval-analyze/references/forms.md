# The two forms: the reading form and the axial-coding form

Read this when you build, serve or record a form, test one, or map a form's log
to another tool. `SKILL.md` says when each form is used. The spec criteria are
AC-N8 to AC-N12 (the reading form) and AC-X9 to AC-X14 (the axial-coding form)
of `docs/plan/eval-lifecycle-wave1.spec.md` in the skills' source.

## Contents

1. What lives where
2. The reading form (open coding)
3. The axial-coding form
4. The logs: one line per change, never edited
5. Who a line names
6. Testing a form without touching a person's log
7. Sending a log to another tool later

## 1. What lives where

| File | In | Written by |
|---|---|---|
| `scripts/oc_build_form.py`, `scripts/reading/` | this skill | — (it writes the reading page) |
| `scripts/oc_serve.py`, `scripts/oc_log.py` | this skill | — |
| `scripts/ax_build_form.py`, `scripts/ax_serve.py`, `scripts/ax_log.py` | this skill | — |
| `assets/oc_form.src.html`, `assets/ax_form.src.html` | this skill | — (the pages' code) |
| `<evidence_home>/sets/<set>/open-coding-form-r<N>.html` | the set | `oc_build_form.py` |
| `…/open-coding-events.jsonl` | the set | `oc_serve.py`, from the person's input |
| `…/notes.csv`, `…/observations.csv` | the set | `oc_log.py record`, the person's words byte for byte |
| `…/proposals-r<N>.md` | the set | Claude, headed DRAFT, with one `json` block |
| `…/axial-coding-form-r<N>.html` | the set | `ax_build_form.py` |
| `…/axial-coding-events.jsonl` | the set | `ax_serve.py`, from the person's input |
| `…/labels.csv`, `<authored_home>/failure-list.md` | set, authored home | `ax_log.py record`, the person's decisions; draft marks by `--marks-by model:<id>` |
| `…/.record-backups/<stamp>/` | the set | each `record --write`, before it writes |

Every script uses the Python standard library only, and finds the binding by
walking up from the working directory to `.eval/binding.toml` (or `--binding`).
`--set` is always named: no script guesses a set. Name `--round` too: every
script reads a missing `--round` as 1. Only `check` reads every round of its
log, whatever `--round` says.

## 2. The reading form (open coding)

**Build.** `oc_build_form.py --set <set> --round <N> [--profile generic|ldatm]`
reads `sample.csv` (included traces only, in its order), each trace's folder
under `trace_source`, and `prompt-versions.md` for each clean version's label.
It needs `[chain].stages`, and so do `oc_serve.py` and `oc_log.py`: on a
binding without `[chain]` all three exit 2, and the set is read in chat
(`SKILL.md`, open coding, step 3). It writes four data blocks into
`assets/oc_form.src.html`:

- `data`: for each trace, `agent_under_test`, the query in full, each `[chain]`
  stage's outputs in stage order, then the host tags (AC-N3). An excluded file
  is named as omitted, never opened, and a field that names an excluded path is
  left out with a marker.
- `repeats`: one fingerprint per part of each authored script, so a part
  already shown in an earlier trace is marked "same as trace N". The
  fingerprint uses `ast.dump`, which changes between Python versions: build a
  set's pages with one interpreter.
- `walkthrough`: the profile's plain-English layer. Values from the trace's
  files only; the builder refuses words that judge a trace ("Worked",
  "FAILED", "root cause", "headline").
- `profile`: the stage names and each stage's one-line role.

**Profiles.** A profile is how the host's run folders are read.

- `generic` (the default) shows each `[chain.outputs]` file as the binding
  names it. A `.json` file becomes a table of every field; each line of a
  `.jsonl` file becomes a table of its fields, linked to the script lines that
  name each field; a `file:json.path` output that names a Python script is shown
  in parts, cut at each top-level function, with a table of a top-level `STEPS`
  list when it has one. Every raw file is on the page too, folded.
- `ldatm` is the wave-1 pilot host's profile (an agent turning prose WordPress
  iOS tests into Appium scripts). It adds intake, walkthrough and replay tables,
  the replay's screenshot (scaled with macOS `sips` when it is there), and a
  walkthrough of the test's steps. When a saved script has no top-level `STEPS`
  list, its step rows say so; they never say "No script was saved".

A new host gets a profile of its own only when the generic page is not
readable enough: add `scripts/reading/profile_<host>.py` with the same five
methods, and name it in `reading/__init__.py`.

**Serve.** `oc_serve.py --set <set> --round <N> [--port 8770] [--helper PATH]`
listens on 127.0.0.1 only. `--helper` loads a workspace's own module with
`sim_status()` and `launch_app()` for the page's "open the app" button (the
pilot's is `eval/spikes/reading-page/serve_layout3.py`); without it the button
offers the command to copy.

| Endpoint | What it gives |
|---|---|
| `GET /api/oc/state` | The log's latest answer per trace, with its line and time; the log's line count; the traces that already have a `notes.csv` row this round |
| `POST /api/oc/events` | Appends events. Each reply names the answers it saved, so the page can show what the log holds for the trace on screen (AC-N8) |
| `GET /api/oc/export` | The export JSON, built from the log on disk (AC-N10) |

**The page.**

- **The save chip.** It says whether the last change reached the file.
- **"On disk for this trace".** In the side panel, it says what the log holds for the trace on screen: the label, the notes, the first pick and the last stage that still worked. A change that has not reached the file is marked in red.
- **A server that does not answer.** The changes wait in a queue in the browser and are sent when it answers again (AC-N9).
- **Two tabs.** Each tab keeps its own queue and says that another tab is open. A queue left by a closed tab is sent by the next tab that opens. A tab that comes back into view with nothing unsent reads the log again (AC-N11).

**Record.** `oc_log.py record --set <set> --round <N>` shows its plan;
`--write` applies it. It does four things:

- It appends a `notes.csv` row for each ready trace, and each typed observation.
- It fills `PENDING HUMAN` cells.
- It never changes a cell the person already filled: a difference is a conflict, and that trace is left alone.
- It runs `eval_ledger.py check` and its own observations check afterwards.

A trace that is not ready is listed with what it still needs: no pass or fail, "later", or a fail still missing a piece.

## 3. The axial-coding form

**Build.** `ax_build_form.py --set <set> --round <N>` embeds the notes verbatim,
each trace's group, the pinned flag and the host's pipeline verdict (a host
word), and from `proposals-r<N>.md` the draft groups, the unplaced notes and
the draft class reasons. It reads the notes from `notes.csv`, never from the
reading form's log, and exits 1, naming the traces, until every included trace
has a reader label there for the round (AC-X1). After a reading in the form,
run `oc_log.py record --write` first. Rows, marks and decisions are read live from the
server, so the page never holds a stale ledger. It refuses a draft group whose
member has no note (AC-X2), a member outside the set, or a draft not marked
`model:<id>`.

**The `json` block of `proposals-r<N>.md`** (schema `eval.axial_coding.proposals/1`):

```json
{"schema": "eval.axial_coding.proposals/1", "drafted_by": "model:<id>",
 "groups": [{"id": "P1", "name": "…", "definition": "…", "members": ["<trace id>", "…"], "why": "the hypothesis"}],
 "unplaced": [{"id": "U13", "trace_id": "<trace id>", "name": "a draft name, or empty", "definition": "", "why": ""}],
 "reasons": {"P1": {"specification": "…", "generalization": "…"}, "F02": {"specification": "…", "generalization": "…"}}}
```

A block with no `"groups"` key is read as draft class reasons only, keyed by row
id (the pilot's format). Reasons keyed by a draft group's id show for the row
the group was recorded as.

**The tabs.** Guide; Groups (only when the draft holds groups); Board; Grid;
Rows; Close. A round rail on every tab counts the groups decided, the marks
checked, the wording and the classes, and whether the close is ready. The quiet
layout of AC-X12 holds: one line per card that opens in place, settled checked
cards, a Grid with no state word per cell and a pinned header, and draft reasons
for both classes folded behind one control.

**Group decisions (AC-X14).** One `group_decided` line per change, keyed by the
draft group, with `seen.draft_sha256`, the hash of the draft the person saw:

| Decision | Data | `record` |
|---|---|---|
| `accept` | — (the draft's name, definition and members) | one new row in `named`, `drafted_by` the draft's model |
| `edit` | `name`, `definition`, `members` | one new row with the person's text; `drafted_by` the person when the text differs |
| `merge` | `into`: another draft group, or a counted row | its members join that group's row, or the counted row's `examples`, with an `examples` entry |
| `split` | `parts`: two or more `{name, definition, members}` | one new row per part, each with `created` and `split` entries |
| `reject` | — | no change |

`record` applies group decisions only when every draft group and unplaced note
has one. New ids then follow the draft's order, after the ledger's last id, so
the same log always yields the same rows. Each history entry's `why` reads
`In the axial-coding form, draft group P1 (<set> round <N>): "<the person's words>"`,
or the option picked, and that marker is how a second run knows the group is
recorded. These are conflicts, and while one stands no group decision is
applied:

- a decision on a changed draft;
- a merge into a rejected or split group;
- a loop of merges;
- a reject of a group already recorded.

`--marks-by model:<id>` drafts every missing mark of the round, for every
counted row: 1 for the row's examples, 0 elsewhere, unchecked. It also redrafts
to 1 an unchecked 0 that a merge has turned into an example. A 0 that the person
checked is left alone, and listed, so they can check it again.

The other decisions are as before (AC-X11): `row_worded`, `row_sorted`,
`mark_checked` and `round_close`. Each carries `seen`, and a value changed
outside the form since is a conflict. A class already in the files counts as
recorded, also on a row that has since been fixed.

**A row in a wave-2a state** (`rubric agreed`, `labeled`, `split`, `tuned` or
`frozen`, ledger schema 2) counts as a classified row does: the form shows it, the
relabel marks it for every included trace (`--marks-by` drafts its missing marks),
and a person's checked mark on it is recorded. Its class is not the form's to
change. A `row_sorted` decision sent for it is listed as a conflict ("re-sorted
only in chat") and changes nothing, so no form file changes. Its re-sort is the
person's decision in chat, recorded with their words as a `reclassified` event (the
row goes back to `classified`, and its class may change), and its retirement as a
`retired` event.

## 4. The logs: one line per change, never edited

Both logs are JSONL in the set's folder. Only the server appends to them, under
a lock, with an fsync before it answers. No line is edited or removed. A resent
`(session_id, seq)` pair is acknowledged and not written again, whichever tab
sends it.

| Field | Meaning |
|---|---|
| `schema` | `eval.open_coding.event/2` or `eval.axial_coding.event/2` (`/1` lines are the pilot's, before F2 and F3) |
| `event_id`, `ts` | A random id and the server's time (UTC) |
| `client_ts` | The browser's time when the change was made |
| `session_id`, `seq` | One page load, and the change's number within it |
| `event` | Reading: `session_started`, `trace_opened`, `answer_saved`, `exported`, `session_ended`. Axial: `session_started`, `row_worded`, `row_sorted`, `mark_checked`, `group_decided`, `round_close`, `exported`, `session_ended` |
| `set`, `round` | The set and round the page was built for |
| `sample_sha256` / `labels_sha256` | The hash of `sample.csv` / `labels.csv` when the line was written |
| `trace_id` | Reading form: the trace, for `trace_opened` and `answer_saved` |
| `author` | See section 5 |
| `data` | The change: a trace's whole answer, verbatim (`answer_saved`), or the item's whole decision, verbatim, with the person's reason |

The latest decision line for an item is its current decision; diffing two lines
for one item shows each edit.

## 5. Who a line names

The server cannot tell who has a page open. A decision line names the binding's
person (`labelers[0]`), because only a person decides in the form. A line with
no decision (a session's start or end, a trace opened, an export) names
`unattributed` (AC-N12). `check` fails a `model:` author on any line, a person
on a `/2` line with no decision, and `unattributed` on a decision. `/1` lines
keep the person's id, as the pilot wrote them.

## 6. Testing a form without touching a person's log

Never load the page a person's set is served on. A visit writes
`session_started` and `session_ended` lines into their log, the reading form
adds a `trace_opened` line for each trace shown, an export adds an `exported`
line, and a change is saved as a decision line in the person's name (section 5).
To test:

1. Make a scratch workspace: a `.eval/binding.toml` copy whose `evidence_home`
   and `authored_home` point into the scratch folder. `trace_source` may still
   name the real trace folders, which the builder only reads.
2. Copy the set's files (and for axial coding the ledger, `prompt-versions.md`
   and `log.md`) into it, or make a test set there.
3. Build and serve the copy on its own port, away from the person's ports.
4. Run `oc_log.py selftest` and `ax_log.py selftest` for the fixtures that need
   no browser.

## 7. Sending a log to another tool later

Wave 1 sends nothing anywhere (`monitor_surface` is reserved). The fields map
without loss:

- **OpenTelemetry log record.**
  - `ts` becomes `timeUnixNano`, and `event` the event name.
  - `set`, `round`, `trace_id`, `author`, `session_id` and `seq` become attributes.
  - `data` becomes the body.
  - `session_id` can be hashed to a trace id, so that one sitting is one trace.
- **An annotation tool** with scores and comments:
  - each latest `answer_saved` becomes a `reader_label` score on its trace;
  - each observation becomes a comment, with its stage and anchor;
  - `first` and `separate` say which comments are the failure notes;
  - `human:` and `unattributed` stay apart from any model's labels.
