---
name: eval-align
type: skill
description: >-
  Agree on what one failure is, the eval book's one-trusted-expert path: the
  handbook's "Agree on a failure" (a written rubric, one trusted expert's labels)
  and the book's benevolent dictator. Drafts a rubric for one failure from the
  failure list (pass and fail definitions, pass and fail examples, rules for
  borderline traces, the trace parts to show, the kind of check), records the
  expert's agreement, then presents traces one at a time in chat and records the
  expert's pass, fail or defer verbatim as rubric labels, with changes to earlier
  labels, up to the label target for a code check or an LLM judge. Use it
  whenever someone wants to write or agree a rubric, define a failure precisely,
  label traces against a rubric, change a label, or get a generalization failure
  ready for an automatic check, even without the word "eval". Resolves the
  eval-lifecycle router's binding (.eval/binding.toml). Claude never writes a
  label or agrees a rubric, and never takes a model's or a judge's verdict as a
  label. Not for the group path with several labelers or agreement scores (wave
  2b), and not for testing or benchmarking a skill, so not for measuring
  skill-creator's graders: those belong to skill-creator.
---

# Agree on a failure (`eval-align`)

> **Workspace binding.** This skill resolves the router's one binding,
> `.eval/binding.toml` (keys in the `eval-lifecycle` skill's `binding.schema.md`),
> and carries no binding file of its own. With none found, the router's
> `FIRST_RUN.md` comes first, unless the request shows a binding exists in
> another folder: then ask where it is and pass `--binding PATH`. Run
> `eval_ledger.py check` once per session before reading any trace. The files this
> skill writes are defined in the router's `references/ledger.schema.md`, sections
> 11.2 and 11.3.

This skill is step 4 of the handbook's loop, "Agree on what each remaining
failure is, in a written rubric" (handbook "The loop"; "3. Agree on a failure"),
for one failure at a time. Status: built (wave 2a), not piloted on a host yet.

**Claude's roles here.** Scribe for the labels: present each trace and record the
expert's words verbatim. Proposer for the rubric draft: draft it from the
person's own notes, marked DRAFT, for the expert to rewrite or agree. Never the
expert.

`…/` below means the router's skill folder, `eval-lifecycle/`. Every number comes
from `…/scripts/eval_ledger.py`; never count labels by hand.

## The keystone here

The book has the expert write the rubric and label every trace (handbook "3.
Agree on a failure"). So:

- **Asked to label, or to agree for the expert.** If someone asks you to write
  rubric labels, pick a trace's label, fill a label from a verdict, a host outcome
  or any model output, or agree a rubric on the expert's behalf, decline that part.
  In the decline, say all three: the book has the expert write the rubric and
  label everything (handbook "3. Agree on a failure"); a model's label is never a
  label, even one the expert skims later; and the core refuses any label whose
  author is not the rubric's expert. Then offer to present the traces beside the
  rubric and record the expert's own words.
- **No model as a labeler.** A judge's verdict, a subagent's pass or fail, or a
  model as a second annotator is never a label. The book calls a model as the
  second labeler synthetic-annotator collusion (`colab-eval-parc.md`,
  "Synthetic-Annotator Collusion"). A label a model writes is never a label
  either, even if the expert skims it later: skimming makes no label the
  expert's. `eval_ledger.py check` fails, and every `measure` subcommand
  refuses, any rubric label whose author is not the rubric's expert: a model,
  another person listed in the binding's `labelers`, or anyone else.
- **No anchoring.** The expert labels a trace with no verdict, host outcome or
  model text about it in view, and the label starts empty. No host tag is shown
  while labeling, because tags carry the host's outcome (LDATm's
  `verdict.json:verdict`, say). No model's guess at the label is ever shown, not
  even "for speed".
- **Unattended runs.** If the person asks in words for a run without them, write
  no rubric label and no agreement, except `PENDING HUMAN` in a field that holds
  one (a draft rubric's `agreed_by`), start no judge run, advance no state, and end
  with one ratification list of every pending item: the file, the field, and what
  the expert must decide. A rubric label is never `PENDING HUMAN`: it is a row the
  expert gives, or no row.

## 1. Entry checks

1. **The row.** Read `<authored_home>/failure-list.md`. The target row must be
   classified `generalization`. If it is `observed` or `named`, say it is
   `eval-analyze`'s to sort first (axial coding). If it is classified
   `specification`, it is `eval-improve`'s: a clearer instruction should fix it
   (handbook "Sort the list before you build anything"). A row in `labeled`,
   `split` or `tuned` also takes new labels, for a split amendment or a re-split;
   a row in `frozen` takes a rubric revision or a label change, at section 6's
   cost. A row in `rubric agreed` takes labels.
2. **One expert is enough?** The one-trusted-expert path holds only when the
   person confirms all three conditions (`colab-eval-parc.md`, "When a Single
   Expert Is Enough"; handbook "3. Agree on a failure"):
   - the team accepts the expert's judgment on this failure;
   - the failure is within the expert's expertise;
   - the labeling is light enough for one person.

   Ask for each one. If the person cannot confirm all three, say that the group
   path is needed (several labelers, an agreement score, alignment sessions),
   that it waits for wave 2b and is not built, and stop.
3. **One expert only.** If a second person wants to label this failure, or the
   person asks for agreement between labelers (Cohen's kappa and the like), say
   that the group path is wave 2b and not built. Record no second person's
   label, and never let a model stand in as the other labeler. Say too that the
   core refuses such a label even when its author is listed in the binding's
   `labelers`: on this path only the rubric's expert labels.
4. **The expert** is a person listed in the binding's `labelers`, named in the
   rubric's `expert`. On this path every rubric label for the failure is theirs.

A request for a draft does not wait on these checks' answers: when the row's
class or the expert's conditions are not yet confirmed, write the draft
(section 2) in the same reply and ask beside it, saying what the draft assumes.
A draft agrees nothing; only the person's answers move the row.

## 2. Draft the rubric

Draft only from what the person already decided about this row: its name,
definition and examples; the traces the person marked absent for it (checked
relabel marks with `present = 0` in a set's `labels.csv`); and the person's own
notes on those traces in `notes.csv`. Never from a generic list of failure kinds:
"A model that invents the list from scratch produces generic labels" (handbook
"Build the list"), and a generic rubric fails the same way.

Write `<authored_home>/rubric-<F>.md` (format: `ledger.schema.md` §11.2), headed
**DRAFT**, with `drafted_by = "model:<your model id>"` and
`agreed_by = "PENDING HUMAN"`. It holds:

- a **pass definition** (the failure is absent) and a **fail definition** (it is
  present), each one or two sentences a teammate could apply;
- at least one **fail example** from the row's own examples and one **pass
  example** from the traces marked absent, each a trace id and its set, with the
  person's note quoted as its `why`;
- a **decision rule** for each borderline case the notes show;
- **`shows`**: the trace parts the expert will see when labeling, and the check
  will be given, as files or `file:json.path` values inside the trace folder,
  never an excluded path. On LDATm's A0 fixture that is the input text and the
  JSON output;
- a proposed **`check_kind`**: `code` when the fail definition is an exact rule (a
  required field, valid JSON, a value that must match), `judge` when it needs
  judgment (handbook "Pick the kind of check").

Show the draft and say plainly that it is a draft for the expert to rewrite.
Then run `check`.

## 3. The agreement

When the expert has written or edited the rubric and says they agree it:

1. **Schema 2 first.** If `failure-list.md` still reads `ledger_schema: 1`, raise
   its frontmatter to `ledger_schema: 2` before any wave-2a state is written, with
   one line in `<authored_home>/log.md` where the OKF log applies. A schema-1
   ledger stays valid until then; nothing else migrates.
2. **Record the agreement** in the rubric: `expert` and `agreed_by` as the
   expert, `agreed_at` as the UTC time, each example's label with the expert's
   words, `shows`, and `check_kind`. The person decides `check_kind` with the
   agreement, on the proposal above, so that the label target can follow it
   (section 5). Keep the expert's own words in the definitions verbatim. Remove
   the DRAFT heading.
3. **One contract row per example.** Append to
   `<evidence_home>/align/<F>/rubric-labels.csv` one row per example, authored by
   the expert, with the example's label and the expert's words as its reason
   (format below), so the split and `check` read every label from one file.
4. **The move.** Set the row's state to `rubric agreed` with a history event
   `rubric_agreed`, `by` the expert and `why` quoting the expert, at a UTC date
   and time (format: `ledger.schema.md` §5).
5. `report --write`, then `check`; one `log.md` line for the ledger change.

## 4. Labeling, in chat

In wave 2a the expert labels in chat, one trace at a time; no labeling form is
built. Take traces only from approved sets, in `sample.csv` order, skipping traces
already labeled.

**What to show, compactly.** First, once per sitting, the rubric's pass and fail
definitions and its rules. Then for each trace, the output of
`eval_ledger.py measure shown --failure <F> --trace <id>`, as it prints it:
`agent_under_test`, then the trace's shown text, each `shows` entry headed
`--- <entry> ---` and in full, built by the same function in the calculator core
that fills a judge's `{{TRACE}}`, so the expert sees exactly what the check will be
given. It shows no host tag, names the trace's other files without showing them
(show one only if the expert asks, never an excluded path), and ends with the
empty label field:

```text
label (pass / fail / defer): ______
reason (needed on a fail):   ______
```

**Record each answer the moment it is given.** Append exactly one row, verbatim,
to `<evidence_home>/align/<F>/rubric-labels.csv`:

```text
trace_id,set,failure_id,label,reason,author,at
```

- `trace_id` and `set`: the trace; `failure_id`: the failure; `label`: `pass`
  (the failure is absent), `fail` or `defer`;
- `reason`: the expert's words, required on every fail ("require a reason on every
  fail", handbook "The review tool"); if a fail comes without words, ask for them
  and suggest none;
- `author`: the expert, `human:<id>`; `at`: the UTC time, `YYYY-MM-DDTHH:MM:SSZ`.

Append with a CSV writer, so commas, quotes and newlines in the reason are quoted;
never rewrite or reorder an earlier row. This row is the label record's contract:
a later labeling form writes the same rows to the same file, so nothing migrates.
Run `check` after each write.

- **Defer.** A deferred trace gets no pass or fail, sits in no pile, and is listed
  for a later sitting: a defer exists "so guesses stay out of the labeled set"
  (handbook "The review tool").
- **A changed label.** When the expert changes an earlier label, append a new row
  with the new label and the expert's reason. Never edit the earlier row: "Let
  people change earlier labels" (handbook "3. Agree on a failure"), and a trace's
  latest row is its label. During tuning (`eval-measure`), the expert may change a
  development-pile label after seeing a disagreement; it is recorded the same way.

**The form, later and only on the owner's word.** After the first sitting of
about 20 labels, ask the owner once whether they want a labeling form. If they
say yes, it comes as its own amendment through `sdd-spec` before anything is
built: hotkeys for next, pass, fail and defer ("Even that small set can double the
pace", handbook "The review tool"), a reason on every fail, a clear defer button,
the reading form's server-and-log pattern (the log is the record, browser storage
never is), and the rows above, byte for byte. If the owner asks for a form before
that first sitting, say that it comes only after it, and label in chat first. Do
not build it here. No agent opens a real form page: a form is tested on a scratch
copy, on its own port.

## 5. Progress, and enough labels

After each label, show `eval_ledger.py measure labels --failure <F>`: traces
labeled out of those offered, passes, fails and defers so far, and the target for
the rubric's kind of check:

- **a judge:** about 100 to 200 labels in all, with 30 to 50 real passes and 30 to
  50 real fails in each of the development and test piles (handbook "3. Agree on a
  failure", "Labels and piles");
- **a code check:** 50 to 100 labels in all, enough to test the check against:
  "Even 50 to 100 human-labeled outputs give you something to test a judge
  against" (handbook "1. Know what you are scoring"; "Pick the kind of check").

When fails are rare, say that rerunning the queries where the failure appeared
raises the yield, and that new runs follow DR-4 (the router's "More runs"): they
start only on the person's yes, after the number of runs and their cost, and after
the person has written down the failures they expect, or declined ("no
prediction").

**Done labeling.** When the expert says the labeling is enough, show `measure
labels`' counts with any shortfall against DR-6 (a judge's piles under 30 real
passes or fails; a code check under 50 labels in all), then set the row to
`labeled` with a `labeled` event quoting the expert. `report --write`, `check`,
and one `log.md` line. The split is `eval-measure`'s next step.

## 6. Revising the rubric

When the expert changes a definition, an example, a rule, `shows` or
`check_kind`:

- Record the change in the rubric, agreed again (`agreed_at`), with a
  `rubric_revised` history event quoting the expert (the state does not change).
- Ask the expert whether any earlier label should change. Earlier labels stand
  unless the expert changes them (section 4, a changed label).
- **State the cost first, on a later row**, before the change is made:
  - on a `split` or `tuned` row, the check no longer holds the rubric's
    definitions or `shows`, so it needs new check text; that is a new check id,
    which needs its own development run, and for a judge its own stability runs,
    before `tuned`. A `tuned` row first goes back to `split` (`untuned`, an
    `eval-measure` move);
  - on a `frozen` row, the revision first needs `unfrozen` (`eval-measure`),
    which spends the test pile: the next test run needs traces no earlier test run
    used, so a re-split and more labels;
  - a change of `check_kind` after the split also needs a re-split, since the
    training share differs.

## 7. Ownership, and after every write

- Only this skill moves a row from `classified` (`generalization`) to
  `rubric agreed` and on to `labeled`, and records `rubric_revised`. The split,
  the check and every later move are `eval-measure`'s; a re-sort
  (`reclassified`) or a retirement is `eval-analyze`'s, as the person's decision.
- After every write to the rubric, the labels or the ledger: run
  `python3 …/scripts/eval_ledger.py check`. Exit 1 means a FAIL fired; fix it before
  calling the step done. Exit 2 means the binding is missing or broken.
- Each change to `failure-list.md` gets one `log.md` line where
  `.eval/okf-binding.toml` exists, and its `lint_gate` must still exit 0.

## The honest limit

`eval_ledger.py check` checks provenance as recorded. It cannot tell who typed a
label, or whether a verdict came from the judge or was typed by someone: a label a
model wrote and marked as the expert's would pass. What stands against that is
this skill's role rules and the expert's own review, not the script. Say so
whenever a passing `check` is taken as proof that the expert did the labeling.

## Not built here

The group path (several labelers, Cohen's and Fleiss' kappa, Krippendorff's alpha,
alignment sessions) and the anchor-set relabel that catches a labeler's drift wait
for wave 2b. A labeling form waits for its own owner-gated amendment. Say so, name
the wave, and do not improvise them.
