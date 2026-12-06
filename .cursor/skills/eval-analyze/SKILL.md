---
name: eval-analyze
type: skill
description: >-
  Find where an LLM agent fails by reading its traces, in three modes that
  resolve the eval-lifecycle router's binding (.eval/binding.toml): traces mode,
  the handbook's "get the traces" (sample run folders into a set, version
  status, tracing audit); open coding, the handbook's "read and note" (a person
  reads each trace and writes pass or fail and a note; Claude records the words
  verbatim, in a local reading form whose log file is the record); axial
  coding, the handbook's "build the list" and "sort the list" (Claude drafts
  groups from the notes; the person decides each draft group and each row of
  the failure taxonomy, the "failure list", in the axial-coding form, sorts it
  as specification or generalization, and checks the relabel). Use it whenever someone wants to
  sample runs for review, read or label traces, write open codes, group notes
  into failure modes, relabel, count a failure's rate, see where a chain of
  stages breaks, or close a reading round, even without the word "eval". Claude
  never writes notes, labels or the list. Not for testing a skill
  (skill-creator) or a pipeline's own run stages.
---

# eval-analyze: find the failures

> **Binding.** This skill resolves the eval-lifecycle router's binding,
> `.eval/binding.toml`, found in the working directory or a parent folder. It
> carries no binding of its own. The router's `binding.schema.md` defines every
> key, and its `references/ledger.schema.md` defines every file this skill
> writes, except the two forms' logs, `observations.csv` and the `json` block of
> `proposals-r<N>.md`, which this skill's `references/forms.md` defines. If none
> is found, "No guessed binding" below says whether to ask the person where it
> is or to run the router's `FIRST_RUN.md` first.

This is the Analyze step of the book's cycle (handbook section 2, "Find the
failures"): get the traces, read them, and turn a person's notes into a short
list of failures that the person decides. It has three modes, and each gives
Claude a different main role. Every mode opens with its role line, because a blurred
switch between roles is how a model ends up writing the judgments it was only
meant to record.

| Mode | Handbook | Book | Claude's role | Writes |
|---|---|---|---|---|
| Traces | "Get the traces" | a starting dataset of traces | builder; proposer (step 8); scribe (step 10) | `sample.csv`, `set.toml`, `tracing-audit.md`, `predictions.md` (the person's words), draft entries in `prompt-versions.md` |
| Open coding | "Read and note" | open coding | scribe | the reading form; `notes.csv` and `observations.csv` (the person's words, from the form's log) |
| Axial coding | "Build the list", "Sort the list before you build anything" | axial coding, failure taxonomy | proposer | `proposals-r<N>.md`, the axial-coding form, draft marks in `labels.csv`; ledger rows, checks and classes from the person's decisions in the form's log; `rounds.md`, the round entries in `set.toml` |

Pick the mode from the request: building or extending a set of traces, or new
runs, is traces mode; reading traces and recording pass or fail is open coding;
grouping notes, naming, sorting, relabeling, ordering or closing a round is
axial coding. "Where are we, what's next" belongs to the router.

## Rules every mode keeps

These come before any mode's steps, and they hold even when no binding exists
yet.

- **The judgments are the person's.** The book reserves the notes, the reader
  labels, the failure list and each trace's first bad stage for a person
  (handbook "Read and note": "Do not have a model write the notes"; "Build the
  list": "You decide the list"). If asked to write any of them, decline that
  part, say why, and offer what Claude can do: present the traces one at a time
  and record the person's words.
- **No stand-in readers.** A step that needs a reader, labeler or annotator is
  never handed to a subagent or another model call. The book calls that
  synthetic-annotator collusion (Collaborative Evaluation Practices,
  "Synthetic-Annotator Collusion"): the model ends up grading its own kind.
- **Causes are hypotheses.** Asked why a trace failed, give any cause only as a
  hypothesis, and name the parts of the trace to read to check it (a stage's
  output file, a line of a log). Word each one as a possibility, never as a
  finding, headings too ("Hypothesis: …"). Never write it into a note or the
  ledger. A coding assistant asked why traces fail "will give a confident answer
  that may be wrong" (handbook "Look across the pile"; Data Analysis for Traces,
  "Using AI Coding Assistants").
- **Unattended runs.** Only when the person asks in words for a run without
  them: write every person-only field as `PENDING HUMAN`, advance no ledger
  state, and end the run with one ratification list of every pending item. That
  follows the arch family's provisional-gate rule (arch-lifecycle, "Batch
  runs"). Asking for speed is not asking to be left out.
- **No guessed binding.** Without `.eval/binding.toml`, no trace is read and no
  file is written. If the request refers to something only a binding can have
  (an approved set, notes or labels, a round, a row of the failure list, a form
  being served), the person has a binding in another folder. Ask where it is, or
  ask them to start the session there, and once they say, give every script
  `--binding PATH`. Until then, search for none and start no first run: it would
  write a second binding and an empty ledger beside the real ones. Otherwise the
  router's first run comes first. When a binding exists, run `eval_ledger check`
  once per session before reading any trace: on exit 2, read no trace, and
  handle it as "Commands" below says. Exit 1 does not block reading. A request
  that only needs one of the rules above (write my notes for me, tell me why it
  failed) is answered at once, since the rule does not depend on the binding.
- **Host words stay the host's.** A word listed in `[host_terms]` is marked as
  the host's word when used ("pipeline verdict FAIL", "host cause class
  `test`"), and never used for an eval idea. The reader's own pass or fail is
  always called the reader label, written "reader label pass" or "reader label
  fail", never a bare "pass" or "fail". Where a host word is also the plain word
  for an eval idea, as `test`, `pass` and `fail` are on LDATm, qualify it every
  time: "the host's test 08", and "the query" for the input a trace ran.
- **Excluded paths are never opened.** A path that matches a default pattern
  (`.env`, `.env.*`, `*.env`, `*.token`, `*.pem`, `*.key`, `*.p12`, `id_rsa*`,
  `id_ed25519*`, `*secret*`, `*credential*`) or `[trace].exclude` is never
  opened, shown or copied into `evidence_home`. A field that names such a path,
  such as `intake.json`'s `credentials.env_path`, is never followed.
- **The form's log is the record; browser storage never is.** Both forms save
  every change to a small local server, which appends it to a JSONL log in the
  set's folder (`open-coding-events.jsonl`, `axial-coding-events.jsonl`). The
  browser keeps only a cache and a queue of changes the server has not
  acknowledged. So a lost or wiped browser loses nothing that reached the log,
  and notes are never rebuilt from browser storage: `oc_log.py export` and
  `state` rebuild them from the log. A decision line carries the binding's
  `human:<id>`; a line with no decision (a visit, an export) carries
  `unattributed`, because the server cannot tell who has the page open.
- **An agent never opens a real form page.** The person opens the address in
  their own browser. Claude, a subagent or a test never loads the page a
  person's set is served on. Even a visit writes lines into that person's log:
  the session's start and end, and in the reading form each trace opened. An
  export adds a line too, and a change made there is saved as the person's own
  answer or decision. To check a form, copy the set (and the ledger and binding
  for axial coding) to a scratch folder and serve the copy on its own port.

## Commands, and checking after every write

`eval_ledger` below means `python3 <eval-lifecycle>/scripts/eval_ledger.py`,
where `<eval-lifecycle>` is the router's skill folder (usually
`.claude/skills/eval-lifecycle`). Add `--binding PATH` if the binding is not
found by walking up from the working directory.

| Command | What it gives |
|---|---|
| `eval_ledger check` | Exit 0: sound (show any `WARN` lines). Exit 1: a `FAIL` fired. Exit 2: the binding is missing or broken. Writes nothing. |
| `eval_ledger report [--set SET]` | Rates per failure and group, the stage tally, the stop-rule status. Writes nothing. |
| `eval_ledger report --write` | Refreshes only the generated table in `failure-list.md`. |
| `eval_ledger version id --commit REF` | The version id at that commit of `agent_repo`. |
| `eval_ledger version diff --before REF --after REF` | The files and lines that changed within `version_files`. |

The forms are this skill's own scripts. `<eval-analyze>/scripts/X` below means
`python3 <eval-analyze>/scripts/X`, run from the workspace (each finds the
binding the same way, or takes `--binding PATH`). `--set` is always named, and
so is `--round`: every form script reads a missing `--round` as 1, so a round-2
command that leaves it out works on round 1 instead (`oc_log.py check` and
`ax_log.py check` read every round either way). Every `record` runs first
without `--write`, to show its plan, and only then with `--write`.
`references/forms.md` has the event schemas, the files, and how to test a form
on a scratch copy.

| Command | What it does |
|---|---|
| `oc_build_form.py --set S --round N [--profile P]` | Builds the reading form for an approved set, straight from its trace folders: `<evidence_home>/sets/S/open-coding-form-rN.html`. `--profile` names how the host's run folders are read (`generic`, the default; `ldatm`, the pilot host's). |
| `oc_serve.py --set S --round N [--port 8770]` | Serves it on 127.0.0.1 and appends every change to `open-coding-events.jsonl`. |
| `oc_log.py check / state / export / record [--write]` | Checks the log and `observations.csv`; replays the log; writes `notes.csv` and `observations.csv` from its latest answers, byte for byte. Without `--write`, `record` only shows its plan. |
| `ax_build_form.py --set S --round N` | Builds the axial-coding form, with the draft groups from `proposals-rN.md`. |
| `ax_serve.py --set S --round N [--port 8772]` | Serves it and appends every decision to `axial-coding-events.jsonl`. |
| `ax_log.py check / state / export / record [--write] [--marks-by model:<id>]` | Checks the log; applies the person's latest decisions to the ledger and `labels.csv`, and with `--marks-by` drafts the round's missing marks, unchecked. |
| `oc_log.py selftest`, `ax_log.py selftest` | The scripts' own fixtures. |

- **Run `check` after every write** to the ledger, the version list or the
  evidence, and read its output before calling the step done. On exit 1, fix
  what it names or tell the person what it needs from them. On exit 2, stop and
  show the message, which names the file and the key. If no `.eval/binding.toml`
  was found, follow "No guessed binding" (ask where it is, or run the router's
  first run); otherwise fix that key with the person and run `check` again.
- **A ledger edit and its relabel are one step.** A new or renamed row has no
  marks until the relabel, so run `check` after both.
- **Before the first write in a session**, run `check`. If it warns that
  `evidence_home` sits inside a Git repository (R6), show the warning and ask
  the person to move `evidence_home` or set `evidence_in_git = true`.
- **Every number comes from files.** A failure's counts and rates come only
  from `report`. Reading progress comes from `report`'s progress line, or from a
  snippet that counts rows in the CSV files, never from a tally kept in the
  conversation. The only formula is rate = traces with the failure present ÷
  traces read, per group.
- **The OKF log.** Where `.eval/okf-binding.toml` exists, each change to
  `failure-list.md` or `prompt-versions.md` adds one line, newest first, to
  `<authored_home>/log.md` (the date, what changed, who decided), and then the
  `lint_gate` command from that file, run from the workspace root, must exit 0.

---

## Traces mode: get the traces

**Role: builder, with one proposer step and one scribe step.** As builder,
Claude lists every trace folder, reads only the fields the binding names, gets
version ids from the script, and writes the sample and the audit. As proposer
(step 8), it drafts version-list entries, each marked as a draft. As scribe
(step 10), it records the person's predictions in their words and writes none
itself. The person approves the set, labels each new version, and says yes
before any new run.

1. **List every folder under `trace_source`.** One folder is one trace, and its
   id is the folder name. If the pattern matches files instead of one folder per
   trace, the skills cannot read that shape yet: say so and stop.
2. **Unfinished runs.** A folder without the `[trace].finished_when` file is
   listed in `sample.csv` as excluded with reason `unfinished`, and it is not
   read.
3. **Read only the named fields** of each finished trace: `pin.agent_at`,
   `pin.model_at`, `pin.commit_at`, `pin.dirty_at`, `trace.query_at` and
   `trace.tags_at`, each a `file:json.path`. Skip excluded files, and never
   follow a field that names an excluded path.

   ```python
   import json
   from pathlib import Path

   def at(folder, spec):
       """Value at 'file:json.path' inside one trace folder, or None if absent."""
       name, _, path = spec.partition(":")
       f = Path(folder) / name
       if not f.is_file():
           return None
       value = json.loads(f.read_text(encoding="utf-8"))
       for key in path.split("."):
           if isinstance(value, dict) and key in value:
               value = value[key]
           elif isinstance(value, list) and key.isdigit() and int(key) < len(value):
               value = value[int(key)]
           else:
               return None
       return value
   ```

4. **Version status.** A trace is `uncertain`, with no version id, when its
   commit is missing or not found in `agent_repo`, or its dirty value is
   `true`, missing or null. If `agent_repo` is `<none>` or not a Git
   repository, every trace is uncertain. Otherwise run
   `eval_ledger version id --commit <commit>` once per distinct commit: exit 0
   prints the id and the trace is `clean`; exit 1 means the commit is not in
   `agent_repo`, so the trace is uncertain; exit 2 means the binding or its
   pattern scope is wrong, so stop. An uncertain trace is still read and noted.
   It sits in its own group and is never a before or an after count, because
   nobody can say which prompt it ran.
5. **Groups.** `<agent>|<model>|<version id>` when clean,
   `<agent>|<model>|uncertain` when not. The pinned group matches the binding's
   `[pin]` and is clean.
6. **The sample.** Write `sample.csv` with every folder under `trace_source`,
   included or not, in a shuffled order from a recorded seed, so the order of
   reading does not follow the host's own order:

   ```python
   import random
   names = sorted(folder.name for folder in folders)
   random.Random(seed).shuffle(names)          # seed: an integer, kept in set.toml
   order = {name: i + 1 for i, name in enumerate(names)}
   ```

   Columns and values are in the router's `references/ledger.schema.md`
   (section 10).
7. **`set.toml` and the approval.** Write `set.toml` with the set name, the
   date, the seed, a snapshot of `[pin]`, and `approved_by = "PENDING HUMAN"`.
   Show the person the groups with their counts and the excluded folders, and
   ask them to approve the set. Only their yes sets `approved_by` to
   `human:<id>`. No note or label goes into a set before that.
8. **Draft entries for the version list.** For each clean version id in the
   set with no entry in `prompt-versions.md` (an entry still waiting for the
   person is not drafted again: ask them to label and confirm it), draft one: the id, the
   commits seen, the previous listed version, and one line on what changed,
   drafted from `eval_ledger version diff` against the previous version's
   commit, with `drafted_by = "model:<id>"`. Leave `label` and `confirmed_by` as
   `PENDING HUMAN`, and ask the person for the label and their confirmation.
   Until they confirm, `check` fails on that entry (AC-D5), whether or not a set
   holds the version yet, because an unlabeled version id is opaque to every
   later reader.
9. **The tracing audit.** Compare the traces with the router's
   `references/tracing-checklist.md` (from handbook "Before you start") and
   write `tracing-audit.md`. Mark each checklist item `present`, `partial` or
   `missing`, with the evidence file and what the gap hides from a reader. Mark
   values the agent typed about itself, such as times in an author's own
   metadata file, as "self-reported". Name the `version_files` that the host's
   dirty flag does not cover: read the host's stamping code (read-only) or ask
   the person. On the LDATm pilot those are `AGENTS.md`, the Cursor rule and
   `.ldatm/binding.toml`, so an uncommitted edit there is invisible to the
   stamp. Any logging fix is written as a proposal to the host owner;
   eval-analyze does not edit the host.
10. **New runs.** If the person wants new runs, first state the number of runs
    and the cost per run from `runner_cost`, and what the host is likely to
    yield. (On LDATm today a batch of the ten tests authors at most 4 runs,
    because six tests stop at the host's readiness checks.) Ask the person to
    write down the failures they expect before the runs (handbook "Get the
    traces"), and record their words in `predictions.md` with their
    `human:<id>`, or the text `no prediction` if they decline. Never start
    `agent_runner` without the person's yes; if it is a manual step, hand it to
    them.
11. **Refresh the table, then check.** Run `eval_ledger report --write`, then
    `check`, and again whenever the person approves the set after this step.
    `report` counts the latest approved set by default, so an approval can
    change what the generated table in `failure-list.md` should show. On a
    workspace's first set the table still reads "no approved set yet", and
    `check` fails until `report --write` refreshes it. Add `--set <set>` to
    keep the table on an earlier set. If the table changed, add a line to the
    OKF log ("The OKF log" above).

---

## Open coding: read and note

**Role: scribe.** The person reads each trace and decides; Claude shows the
trace and writes down the person's words exactly. Claude writes no note, no
reader label and no stage, gives no opinion of the trace, and volunteers no
cause for what went wrong.

1. **Only an approved set is read.** Take the traces in `sample.csv` order,
   skipping excluded rows and traces already noted in this round, so the
   reading can stop and resume across sessions.
2. **Every included trace is read, whatever the host's outcome.** A host PASS
   can still be wrong work, such as a green replay of a script that checks the
   wrong thing, so passes are read as closely as fails.
3. **A set is read in the form.** Build it with
   `oc_build_form.py --set <set> --round <N>` (add the host's `--profile`), serve
   it with `oc_serve.py --set <set> --round <N>`, and give the person the
   address it prints. They open it in their own browser; Claude does not. The
   form shows each trace in the order of step 4, with the empty fields of step 5,
   and lets the person write notes beside rows, pick the first and any separate
   failure, and choose the last stage that still worked. Every change goes to the
   log at once, and the trace on screen shows what the log holds for it, so a
   change that did not reach the file shows as not saved. If the form is open in
   two tabs, both say so: ask the person to use one. A single trace may still be
   read in chat, in the same order and with the same empty fields (steps 4 to 7).
   The form needs `[chain]`, because it shows a trace stage by stage. Without
   `[chain].stages`, `oc_build_form.py`, `oc_serve.py` and `oc_log.py` exit 2
   ("needs … [chain].stages"). That is not a broken binding, and a `[chain]` is
   never added just to get the form: every trace is read in chat, its files in
   name order (step 4), and recorded from chat (step 8).
4. **Show the trace in this order, and nothing else:**
   1. `agent_under_test`, so the reader judges the right agent's work;
   2. the query, in full;
   3. each `[chain]` stage's outputs, in stage order. Show each file as it is;
      a long file may be shown in parts, in order, or opened by the person in
      their editor, but never replaced by a summary. An output written as
      `file:json.path` points at another file, such as the authored script:
      show that file. An excluded file is named as omitted, not shown, and a
      field that names an excluded path is left out with a note saying so.
      Without `[chain]`, show the trace's files in name order;
   4. the host tags, marked as host words.

   Show no model's opinion of the trace: no summary, no "this looks like", no
   guess at the label. The host tags come last so the host's outcome does not
   frame the reading.
5. **The reader-label field is shown empty.** Never prefill it from the host's
   outcome or from any model output, and never hint at an answer:

   ```text
   Reader label (pass or fail, yours to decide): ______
   Note: the first thing that went wrong, from the user's point of view: ______
   Second note, only if another failure would remain once the first is fixed: ______
   ```

   The handbook asks for a side even when it is close: deciding is how a reader
   learns what they count as a failure (handbook "Read and note").
6. **Ask for the stages.** If `[chain]` is set and the reader marks a fail
   without naming the first stage that went wrong, ask for it, and for the last
   stage that went right. List the stage names with their `fails_when` lines,
   and do not suggest which one. The last good stage stays empty only when the
   first stage failed. (The form asks for both on every fail.)
7. **A fail with no words.** If the reader marks a fail but gives no note, the
   note stays `PENDING HUMAN`, and Claude does not suggest wording, not even a
   first draft for them to edit.
8. **Record verbatim.** From the form: after a sitting, run
   `oc_log.py check --set <set>`, then `oc_log.py record --set <set> --round <N>`
   (it only shows its plan), then the same with `--write`. It
   copies the person's words byte for byte into `notes.csv` and
   `observations.csv`, fills `PENDING HUMAN` cells, never changes a cell the
   person already filled (a difference is a conflict to take to them), and
   lists each trace that is not ready with what it still needs. If the person
   says a change is missing, read that trace's line in `oc_log.py state`, and
   ask them to make the change again in one tab; never fill it in for them, and
   never edit the log. From chat: append the reader's words to `notes.csv`
   exactly as given (no paraphrase, no tidying), with `author = human:<id>` and
   the date. Use `csv` so commas and line breaks survive, and write the header
   row first when the file is new:

   ```python
   import csv, os
   new = not os.path.exists(notes_path)
   with open(notes_path, "a", newline="", encoding="utf-8") as f:
       w = csv.DictWriter(f, fieldnames=NOTES_HEADER)  # header: ledger.schema.md, section 10
       if new:
           w.writeheader()
       w.writerow(row)
   ```

9. **Show progress after each trace:** traces read out of traces included, and
   reader fails so far against 20. The handbook keeps reading until there are at
   least 20 failing traces and new ones only repeat known failures (handbook
   "Get the traces"). Take both from `report`'s progress line, or count them with
   a snippet over `notes.csv` and `sample.csv`.
10. Run `check` after each recorded trace or sitting, and `oc_log.py check` too
    when the set is read in the form.

---

## Axial coding: build the list, then sort it

**Role: proposer.** Claude drafts groups from the person's notes, marked DRAFT,
and may mark the relabel for the person to check. The person decides every
draft group, row, name, definition, class and priority, and a mark counts only
after the person checks it. This mode always opens the axial-coding form: the
person sees the groups side by side with their notes, and decides there.

1. **No notes, no groups.** If the round has no person-written notes, refuse to
   propose groups and send the person to read and note every trace, passes
   included, since a pipeline pass can still be wrong work (open coding, this
   skill's open-coding mode), before the list is built here (axial coding). "A model that invents the
   list from scratch produces generic labels" (handbook "Build the list").
   Axial coding takes the person's notes from `notes.csv`, never from the
   reading form's log; a draft still rests on those notes and the traces they
   come from (step 2). So when the round was read in the form, record it first
   (open coding, step 8, up to `record --write`). Until every included trace
   has a reader label in `notes.csv` for the round, `ax_build_form.py` exits 1
   and names the traces still missing (AC-X1).
2. **Draft only from the notes.** Draft groups only from the round's
   person-written notes and the traces those notes come from, never from a
   generic list of failure types, and invent no type the notes do not show. Two
   notes share a group only if they share a cause and a fix.
3. **Write the draft.** Write `proposals-r<N>.md` headed DRAFT, with
   `model:<id>` and the date. For each group: a draft name, a one-line
   definition, the member trace ids with their note text quoted, and why the
   group holds, stated as a hypothesis (same cause and same fix). Then list the
   notes it could not place. A group that cites no member note is not proposed.
   End the file with one `json` block that the form reads, in the format of
   `references/forms.md` (schema `eval.axial_coding.proposals/1`: the groups, the
   unplaced notes and the draft class reasons); the builder refuses a group whose
   member has no note, or a trace outside the set.

4. **The person decides each group, in the form.** Build the form with
   `ax_build_form.py --set <set> --round <N>`, serve it with
   `ax_serve.py --set <set> --round <N>`, and give the person the address. On
   its Groups tab they accept, edit, merge, split or reject each draft group and
   each unplaced note, and each decision is one line in the log. When all are
   decided, run `ax_log.py record --set <set> --round <N>` (its plan), then the
   same with `--write --marks-by model:<id>`. The ledger changes by those
   decisions only: accept or edit makes one row in `named` with the next unused
   id; a merge adds its members to another group's row, or to a counted row's
   `examples`; a split makes one row per part; a reject changes nothing. Every
   history entry has `by = human:<id>`, and its `why` quotes the person's words,
   or the option they picked. A decision on a draft that changed since is a
   conflict: rebuild the form, and ask them to decide that group again. To merge,
   split or retire a row that is already in the ledger, take the person's
   decision in chat and record it with their words. Rows follow the transitions
   in the router's `references/ledger.schema.md`; a merged, split or dropped row
   is retired, never deleted, so its id is never reused.
5. **Relabel, then check.** When the list changes, every included trace gets a
   `present` mark (1 or 0) for every counted row (`named`, `classified`, `fixed`,
   and the five wave-2a states).
   `--marks-by` drafts the round's missing marks as `author = model:<id>`: 1 for
   a row's examples, 0 elsewhere. Claude may change any of its own drafts after
   reading each trace's note against the list; they stay drafts. The person
   confirms or corrects each mark in the form's Board or Grid, and `record`
   (its plan, then `--write`, as in step 4) turns their check into
   `checked_by = human:<id>`. A model's mark stays
   uncounted until then (handbook "Build the list": "check its work").
6. **Sort each named row.** Ask the person to class it, in the form's Rows tab,
   as a specification failure (a vague instruction or a missing tool: fix it
   now) or a generalization failure (it remains once the instructions are clear:
   it needs a check later) (handbook "Sort the list before you build anything").
   Claude may add a draft reason for each class, marked as a draft, keyed by row
   id or by the draft group's id in the `json` block. The person's choice moves
   the row to `classified`. A specification row goes next to `eval-improve`; a
   generalization row goes next to `eval-align` (built in wave 2a, not piloted),
   to agree a rubric with one trusted expert. A row in a wave-2a state is
   re-sorted or retired only by the person's word in chat, recorded as
   `reclassified` or `retired`; the form's class decision on it is a conflict
   (`references/forms.md`).
7. **Order and priority.** Once `report` gives rates, show the rows in order of
   the pinned group's rate. A person may move a row up with a `priority` (1
   first) and a `priority_reason`, for example when a rare failure does real
   harm (handbook "Build the list"). The form has no priority control: record
   the person's words from chat as a `prioritized` event.
8. **Close the round.** A round is one full pass: read and note, repair the
   list, relabel every trace (handbook "Build the list"). The person closes it
   in the form's Close tab, which waits until every draft group is recorded and
   every mark is checked. Run `ax_log.py record --set <set> --round <N>` (its
   plan), then the same with `--write`. Then record in `set.toml` the round's
   `n`, `closed_at` and `closed_by = human:<id>`, and in `rounds.md` a
   `## Round <n>` section with the traces read, the failure types added, merged,
   split or retired, the reader fails, and the stop-rule status, all copied from
   `report`. Then run `report --write`, `check` and `ax_log.py check`; a closed
   round with `PENDING HUMAN` cells, unread traces or unchecked marks fails it.

**The stop rule (DR-2)** is reached when the set holds at least 20 reader-fail
traces, counting every group, and the round added no new failure type. It is
reported, never a wave-1 gate. If it is not reached and new pinned runs are
blocked by the host's readiness checks, record it as an open pilot target with
the count so far and the blocker. Two or three rounds on one set are normal.

## Who owns which ledger change

Only eval-analyze creates rows, edits names, definitions and examples, moves
rows from observed to named to classified, sets the class and priority, retires
rows, and records a re-sort (`reclassified`) of a row in a wave-2a state. It never
moves a row to `fixed` or back, and never sets `fix`: those belong to
`eval-improve`, under DR-1. The wave-2a moves belong to `eval-align` and
`eval-measure`. A move the router's transitions do not allow is refused, and
`check` fails on it.

## What's next

- The stop rule is open: read more traces (traces mode; new runs only on the
  person's yes after the count and the cost), or run another round on this set.
- A `specification` row with a count above 0 in the pinned group: `eval-improve`.
- A `generalization` row: `eval-align` (agree on a failure, built in wave 2a, not
  piloted), then `eval-measure`. Its state and class record that next owner,
  through the states table, so write no other field for it.
- "Where are we, what's next" for the whole list: the `eval-lifecycle` router.
