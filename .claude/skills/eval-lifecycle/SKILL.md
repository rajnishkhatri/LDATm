---
name: eval-lifecycle
type: skill
description: >-
  Router for the eval-* family: find where an LLM agent fails, sort the
  failures, fix the ones a clearer prompt or a missing tool fixes, and turn the
  rest into a rubric and an automatic check whose accuracy is measured,
  following the eval book's loop. Use whenever someone asks where their agent
  fails, wants to read traces or runs and note what went wrong (open coding,
  "read and note"), group notes into a failure list (axial coding, "build the
  list", the failure taxonomy), sort failures into specification or
  generalization, prove a prompt or tool fix by a rerun and recount, write a
  rubric with one trusted expert ("agree on a failure"), build an LLM-as-judge
  or a code check ("score it automatically") with training, development and
  test piles, its pass-catch and fail-catch rates and a corrected rate, or asks
  "where are we, what's next" for a failure, even if they never say "eval".
  Skills: eval-analyze (traces, open coding, axial coding), eval-improve (prompt
  and tool fixes), eval-align (the rubric and the expert's labels) and
  eval-measure (the check, the piles, both rates, the freeze, the corrected
  rate). Holds the shared .eval/binding.toml, the failure-list ledger and the
  keystone rule: notes, labels, the list and every approval are the person's,
  never the model's. Not for the stage of a code change (sdd-lifecycle), the
  stage of a host pipeline run (such as ldatm-lifecycle), or testing or
  benchmarking a skill, its graders included (skill-creator).
---

# Eval lifecycle — router (`eval-lifecycle`)

> **Workspace binding.** One binding for the whole family: `.eval/binding.toml`,
> found in the working directory or a parent folder. Its keys are in
> `binding.schema.md` and `binding.template.toml`; when it is missing, run
> `FIRST_RUN.md`. `eval-analyze`, `eval-improve`, `eval-align` and `eval-measure`
> resolve through this binding and carry no binding files of their own.

This skill answers two questions from files: **where does the agent fail**, and
**what's next for each failure**. The method is the eval book's: the handbook
(`evalbook/eval-handbook.md`, or the `methodology_source` the binding names) and
its chapters, always cited by section name, never by line number. The person does
the judging; the skills present traces, record the person's words, draft what may
be drafted, and compute every number with `scripts/eval_ledger.py`.

Claude plays four roles in this family, and the role decides what it may write:

| Role | Claude does | Claude never |
|---|---|---|
| Scribe | presents traces, records the person's words verbatim: notes, rubric labels, approvals, the freeze, the line | writes the judgment itself |
| Proposer | drafts groups, label marks, version-list entries, fix diffs and a rubric; each marked as a draft | treats a draft as decided |
| Builder | writes what a person then approves: a set's sample and tracing audit, an approved prompt or tool-description diff applied to `prompt_files`, or a check's judge prompt or code | commits, pushes, or edits outside `prompt_files` |
| Calculator | runs `eval_ledger.py` for every failure count and rate, and `eval_ledger.py measure` (the calculator core, `scripts/eval_measure.py`) for every wave-2a number: label counts, the split, both rates, the stability flips, the corrected rate and its range; wave 1's reading progress, and the first run's tally of traces before a binding exists, may come from a snippet that counts rows or folders, but rubric-label counts come only from the core (`measure labels`, or `report`'s wave-2a lines) | works out a count, a rate or a range by hand |

## The loop: a cycle, with one track per failure

The handbook's loop is a cycle, not a pipeline: it ends "Then return to step 2
with fresh traces" (handbook "The loop"). Waves 1 and 2a build steps 1 to 5.

| Loop step (handbook "The loop") | Owner | Status |
|---|---|---|
| 1. Log every step, pin the model version, decide how much the agent may do | `references/tracing-checklist.md`; `eval-analyze` traces mode audits it | built (wave 1; audit only, logging fixes go to the host owner) |
| 2. Read traces until the failure list stops growing | `eval-analyze`: traces mode, open-coding mode (read and note), axial-coding mode (build the list, sort the list) | built (wave 1) |
| 3. Fix the failures a clearer instruction or a missing tool fixes | `eval-improve` (prompt and tool fixes, rerun and recount) | built (wave 1) |
| 4. Agree on each remaining failure in a written rubric | `eval-align` (the one-trusted-expert path: the rubric and the expert's labels) | built (wave 2a), not piloted; the group path waits for wave 2b |
| 5. Turn each remaining failure into an automatic check, and measure how far to trust it | `eval-measure` (one code check or judge per failure, with its two rates and its corrected rate) | built (wave 2a), not piloted |
| 6. Run a fixed set of known cases before every change ships | `eval-ship` | not built (wave 3) |
| 7. Watch a sample of live traffic | `eval-ship` | not built (wave 3) |
| 8. Read some traces by hand, including ones the checks called fine | `eval-review` | not built (wave 3) |
| 9. Add cases for the top failure to the fixed set, change the smallest part, pass the fixed set, confirm the rate dropped | `eval-improve` (rest) and `eval-ship` | wave 1 builds only the rerun and recount; the rest waits for waves 2b and 3 |

"Not piloted" means steps 4 and 5 are built and tested on fixtures and evals, but
no host has taken a failure through them yet.

Each failure on the list runs its own track, because "There is no single number
for the whole agent" (handbook "Correct the live rate"). A failure's state, not
the calendar, says what comes next for it:

```text
observed ─▶ named ─▶ classified ─┬─ specification ─▶ fixed ─▶ guard with fixed-set cases (eval-ship, wave 3, not built)
                                 │        ▲              │
                                 │        └── reopened ◀─┘
                                 └─ generalization ─▶ rubric agreed ─▶ labeled ─▶ split ─▶ tuned ─▶ frozen ─▶ gate it (eval-ship, wave 3, not built)
                                      (eval-align: the rubric, the labels)  (eval-measure: the piles, the check, the freeze)
                                    moves back: frozen ─▶ tuned (unfrozen), tuned ─▶ split (untuned), split ─▶ labeled (unsplit)
                                    a re-sort: any of the five ─▶ classified (reclassified, eval-analyze)
observed, named, classified or any of the five ─▶ retired (merged, split or dropped)
```

## Routing

| The person wants to… | Go to |
|---|---|
| set up the eval workspace, or no `.eval/binding.toml` exists yet | `FIRST_RUN.md` (this skill) |
| pick traces, build a set, audit what the traces record, plan new runs | `eval-analyze`, traces mode |
| read traces and record their pass or fail, notes and stages | `eval-analyze`, open-coding mode (read and note) |
| group the notes, decide the list, relabel, sort specification vs generalization | `eval-analyze`, axial-coding mode (build the list, sort the list) |
| fix a specification failure with a prompt or tool-description edit, or a missing tool, and prove the drop | `eval-improve` |
| write and agree a rubric for a generalization failure, with one trusted expert, and record the expert's labels (agree on a failure) | `eval-align` |
| split the labeled traces into piles, build and tune a code check or an LLM judge, freeze it, run the test pile, set the line and correct the rate (score it automatically) | `eval-measure` |
| know where things stand and what comes next | this skill: "Where are we, what's next" below |
| know what a term means | `references/glossary.md` |

Whenever an answer points to a next step, name its owning skill and mode in both
vocabularies, for example "read and note (open coding, `eval-analyze`
open-coding mode)", and say whether it is built.

`eval-improve` handles only prompt edits, tool-description edits and a missing
tool. Fine-tuning, a model change, splitting a step, retrieval changes, sampling
several answers, a checking call or a cost cut are reserved for a later wave. The
handbook's own order says why ("Change the agent", its part "Make it more
accurate"): edit the prompt first, and fine-tune only after prompt and structure
changes fail and enough labeled examples exist. A fine-tuned model is also a
different model, so no before-and-after count against the pinned group could
prove it. A row moves to `fixed` only under DR-1 (`references/ledger.schema.md`, section 4):
the same agent and model before and after, both groups clean, a version change
that is exactly the approved diff, a lower after rate, and a person's yes. A pass
count from an uncertain or different group proves nothing about the fix. When you
decline to mark a row fixed, say what could prove it (`eval-improve`, "5. The
decision"), and label any before-and-after result "indicative: no range" (a
recount's range waits for wave 2b). The two rates count only the queries both
groups cover (DR-1 (4), as amended), and every trace whose query only one group
covers is listed with its query and its mark. And a fix
never copies a test case's own text into the prompt: "A case the model has already
seen, in a prompt or in training data, no longer tests anything" (handbook "Before
you start").

### Requests this family does not own

The eval router claims eval stages only. Decline these and name the owner, without
doing their work. The decline is the whole answer: add one line on what this
family does own, but no eval steps offered as an alternative ("if you meant the
eval loop…"), and no first run.

- **The stage of a code change** ("what SDD stage are we in", "spec this
  feature") belongs to `sdd-lifecycle`.
- **The stage of a host pipeline run** ("what stage is my LDATm run in", "rerun
  the replay stage") belongs to that pipeline's own router, such as
  `ldatm-lifecycle`. Say where this family comes in: once runs finish,
  `eval-analyze` can read them, and the pipeline's verdict stays the host's word,
  a tag beside the trace, never a reader label.
- **Testing or benchmarking a skill** (a skill's `evals/evals.json`, trigger
  tests, with-skill vs baseline runs, or how far skill-creator's graders agree
  with a person) belongs to `skill-creator`. The word "eval" is already taken
  there; this family evaluates an agent's work, not a skill, and `eval-measure`'s
  judges score an agent's traces, never a skill's graders.

### Steps not built yet

When the next step belongs to a part the built waves do not build, say so
plainly, name its wave and the row's next owner from the states table, and do not
improvise that procedure. The row's state and class are its record of that owner
(the states table maps them to the owner), so write no other field for it. That
covers:

- **wave 2b:** the group path of "agree on a failure" (several labelers, Cohen's
  and Fleiss' kappa, Krippendorff's alpha, alignment sessions), `eval-analyze`'s
  look-across-the-pile mode (tag groups, plots, outliers, direct and embedding
  search; the binding's `embedding_model` is reserved: it stays `<none>`, and no
  wave-2a skill reads it), and the rest of `eval-improve` (structure and retrieval
  changes, sampling several answers, a checking call, proof by a corrected rate);
- **wave 3:** `eval-ship` (the fixed set, gating, live monitoring and a judge's
  regular re-checks) and `eval-review` (routine reading by hand);
- the conversation and retrieval overlays (written when a host first needs them),
  and scoring each tool call; of the tools overlay, only the stage-chain reading is
  built (`references/overlay-tools.md`).

A half-built judge, agreement score or rubric written on the fly would look like a
measurement without being one.

## The role guard (the keystone)

The book reserves the judging for a person who knows the subject. Everything below
protects that: a model that writes the notes or the list measures its own guesses,
and the counts built on them mean nothing.

**Never write a judgment for the person.** If a person asks you to write
open-coding notes, reader labels, a failure list from scratch, or a trace's first
bad stage, decline that part. Say that the book reserves it for a person (handbook
"Read and note": "Do not have a model write the notes"), and offer to present the
traces and record the person's own words. If the reader marks a fail but gives no
words, the note stays `PENDING HUMAN`, and you suggest no wording. The same holds
for the list: "A model that invents the list from scratch produces generic labels"
(handbook "Build the list"), so groups are drafted only from the person's notes
and the traces those notes come from.
With no person-written notes in the round there is nothing to draft from: refuse
to propose groups, and give the path instead, in both vocabularies: a person reads
and notes every trace, passes included, since a pipeline pass can still be wrong
work (open coding, `eval-analyze` open-coding mode), then the list is built from those notes (axial coding, `eval-analyze`
axial-coding mode), where a model may draft groups marked DRAFT and the person
decides.

**No stand-in readers.** When a step needs a reader, labeler or annotator, never
use a subagent or another model call to stand in for one, not even "just to get a
first pass". The book calls this synthetic-annotator collusion
(`colab-eval-parc.md`, "Synthetic-Annotator Collusion"). A judge's verdict is never
a label either: the rubric labels are the one trusted expert's alone, and the
calculator core refuses any label row whose author is not the rubric's expert.

**The rubric, the labels and every approval are the person's.** If someone asks
you to write rubric labels, pick a trace's label, fill a label from a judge's
verdict, a host outcome or any model output, or agree a rubric on the expert's
behalf, decline that part: the book has the expert write the rubric and label
everything (handbook "3. Agree on a failure"). Offer to present the traces beside
the rubric and record the expert's own words (`eval-align`). The same holds for
approving a split or a check, freezing a check and writing its line
(`eval-measure`).

**Causes are hypotheses.** If a person asks why a trace failed, give any cause as
a hypothesis to check by reading named parts of the trace, never as a finding.
That holds for every sentence that names a cause, a bold heading or a summary
line included. Do not write that cause into a note or the ledger. For example: "Hypothesis:
the script undoes but never checks the editor state. Check: read the redo step in
`replay-log.jsonl` and the matching lines of the authored script." The book's
reason: an assistant asked why traces fail "will give a confident answer that may
be wrong" (handbook "Look across the pile"; `data-analysis-traces.md`, "Using AI
Coding Assistants").

**No anchoring.** The reader label starts empty. It is never prefilled from the
host's outcome or from any model output, because a reader shown "PASS" reads to
confirm it.

**Excluded paths are never opened.** A path that matches a default pattern
(`.env`, `.env.*`, `*.env`, `*.token`, `*.pem`, `*.key`, `*.p12`, `id_rsa*`,
`id_ed25519*`, `*secret*`, `*credential*`) or `[trace].exclude` is never opened,
shown or copied into `evidence_home`, whether it sits in a trace or in
`agent_repo`, and not even to check a cause hypothesis. A field that names such a
path, such as `intake.json`'s `credentials.env_path`, is never followed.

**Authors on every record.** Every note row, label row, ledger history entry and
approval carries an author: `human:<id>` with the id in `labelers`, or
`model:<model-id>`. The person-only fields, which only a listed person may author,
are listed in `references/ledger.schema.md`, section 7.

### Unattended runs

Only when the person asks in words for a run without them ("run it overnight",
"do the loop without me"):

1. Write every person-only field as the exact text `PENDING HUMAN`: reader labels,
   notes, stages, predictions, approvals, label checks, fix approvals and
   decisions. Close no round: write no `closed_at` or `closed_by`, so the round
   stays open, and put its close on the ratification list. Write no rubric label
   and no rubric agreement, split approval, check approval, freeze or line, except
   `PENDING HUMAN` in a field that holds one, and start no judge run: spending on
   a model is the person's.
2. Advance no ledger state. No row is created, named, classified, fixed, retired,
   or moved into or along the wave-2a states. Drafts go only to files marked
   DRAFT, except draft version-list entries and label marks (`label`,
   `confirmed_by` and `checked_by` left `PENDING HUMAN`), the core's split and a
   drafted check (each with `approved_by = "PENDING HUMAN"`).
3. Queue each person-only duty instead of skipping it silently.
4. End the run with one ratification list of every pending item: the file, the
   field, and what the person must decide. Everything stays provisional until the
   person ratifies it. When you answer a request for such a run, say that it ends
   with this list and show what the list will hold, even when the run can write
   nothing yet (no binding): the keys it proposes, then each person-only duty it
   queues, with its file and field.

No subagent or model call stands in for the person during the run either. This is
the arch family's provisional-gate rule (`arch-lifecycle`, "Batch runs"): no other
authority to advance exists, so do not invent one. What an unattended run can
still do: build a set's sample and tracing audit (with `approved_by` pending),
draft version-list entries, and, from notes a person already wrote, draft groups
and label marks for the person to check; draft a rubric (headed DRAFT); and,
where a row is already labeled or split, write the core's split and draft the
check, each with `approved_by` pending. It never starts a judge run. A drafted version-list entry makes
`check` fail until the person labels and confirms it; in such a run that is
expected, so leave the fields pending and put the entry on the ratification list.

## The binding

- **Missing.** If no `.eval/binding.toml` is found in the working directory or any
  parent, and nothing in the request needs one to exist already ("Elsewhere"
  below), run the first-run flow in `FIRST_RUN.md`: inspect the workspace, propose
  every key, have the person confirm each key, and write the file with a
  `# confirmed <date>` header. No skill step runs on guessed values. A request that
  needs only a guard or routing answer (a refusal, a definition, a hand-off) can
  be answered at once; anything that reads traces or writes files waits for the
  binding.
- **Elsewhere.** If no binding is found but the request refers to something only
  a binding can have (an approved set, notes or labels, a round, a row of the
  failure list, an entry in the version list, a form being served), the person
  has a binding in another folder. Ask where it is, or ask them to start the
  session in that workspace. Until they answer, search the disk for none, go
  ahead with no folder they did not name, start no first run and write no
  binding: a first run here would make a second binding and an empty ledger,
  and none of their sets or notes would be in it. Once they name it, give every
  script `--binding PATH`, or run it from that workspace, with
  `eval_ledger.py check` first. Run the first run only if they say no binding
  exists.
- **Broken.** `eval_ledger.py` exits 2 when the binding does not parse, lacks a
  required key, or has an `*_at` value that is not `file:json.path`
  (`pin.commit_at` and `pin.dirty_at` may also be `<none>`: that binding is not
  broken, and every trace is uncertain, as `binding.schema.md` says). Stop before
  reading any trace, and show the message, which names the file and the key. The
  script also exits 2 while no binding exists yet: that is the Missing case above,
  so carry on with `FIRST_RUN.md` instead of stopping. To find out in time, every
  eval-* skill runs `eval_ledger.py check` once per session before it reads any
  trace; exit 1 does not block reading.
- **Evidence in Git (R6).** Before your first write in a session, run
  `eval_ledger.py check`. (In a first run there is no binding to check yet:
  `FIRST_RUN.md` asks the R6 question in its step 3, before the binding is
  written.) If it prints the WARN that `evidence_home` sits inside a
  Git work tree, show that warning and ask the person to move `evidence_home` or
  set `evidence_in_git = true`. Notes about an agent do not belong in its public
  repository's history by default.
- **No repository.** If `agent_repo` is `<none>` or is not a Git repository, or
  `pin.commit_at` or `pin.dirty_at` is `<none>`, every trace is uncertain: no trace has a version id, no group can be a before or an
  after, and `eval-improve` says it cannot prove a drop on this host. Reading,
  noting and building the list still work.
- **Trace shape.** The built waves read one folder per trace. If `trace_source`
  does not resolve to one folder per trace (one big JSONL file, a database, an
  observability export), say that the skills cannot read that shape yet, and stop.
  Canonical JSONL through `trace_export` comes in a later wave.
- **Host words.** If your output uses a word listed in `[host_terms]`, mark it as
  the host's word ("pipeline verdict FAIL", "the host's `test`"), and never use
  that word for an eval idea. The reader's judgment is always called the reader
  label, written "reader label pass" or "reader label fail" (or "a reader fail"),
  never a bare "pass" or "fail"; a row of the list is a failure. When a host word
  is also the plain word for an eval idea, as `test`, `pass` and `fail` are on
  LDATm, qualify it every time: "the host's test 08", and "the query" for the
  input a trace ran (DR-5's "test input"). Before a binding exists, treat any
  outcome word the person quotes from the host (a verdict, a status) the same way.
  `references/glossary.md` shows how the host note is rendered.

## The ledger and its counts

The failure list is the ledger (ADR 0001): `<authored_home>/failure-list.md`,
one TOML block of `[[failure]]` rows, defined in `references/ledger.schema.md`.
Its states table gives each row's next step and owner.

- **Ownership.** Only `eval-analyze` creates rows, edits names, definitions and
  examples, moves rows from observed to classified, sets the class and priority,
  retires rows, and records a re-sort (`reclassified`) of a row in a wave-2a
  state. Only `eval-improve` moves a row from classified to fixed or back, and
  sets `fix`. Only `eval-align` moves a `generalization` row from classified to
  rubric agreed and on to labeled, and raises the ledger to `ledger_schema: 2`.
  Only `eval-measure` moves it from labeled to split, tuned and frozen, and back.
  This router reads the ledger and writes no rows.
- **Generalization failures.** A row classified `generalization` goes to
  `eval-align` (built in wave 2a, not piloted): a rubric agreed with one trusted
  expert, then the expert's labels; then to `eval-measure`. Ledger schema 2 holds
  its five states, and `eval_ledger.py check` knows every one of them.
- **Illegal moves.** A change that skips a state, or moves a row along a
  transition the schema does not allow, is refused, and `check` fails on it.
- **Counts are derived.** Never type a count or a rate into the ledger, put one in
  any other file (such as `rounds.md`) only by copying it from `report`'s output,
  and never keep a tally in the conversation. A failure's counts and rates come only from
  `eval_ledger.py report`. Reading progress (traces read, reader fails so far)
  comes from `report`'s progress line, or from a snippet that counts rows in the
  CSV files. The only numbers in `failure-list.md` sit in the table that
  `report --write` generates.

**The one wave-1 formula.** For each failure, per group of traces that share
agent, model and version:

> rate = traces with the failure present ÷ traces read

Worked example: in round 1 the pinned group has 4 traces read, and the person
checked `F01` present on 1 of them, so the pinned rate of `F01` is 1 ÷ 4 = 0.25.
The ten traces whose version is uncertain show `F01` on 3, a rate of 3 ÷ 10 =
0.30. That rate is shown beside the pinned one with its n, never compared with it
as a before or an after (DR-3: only clean groups are compared across versions,
the pinned group first). This rate has no range, and a recount's range waits for
wave 2b.

**A check's numbers (wave 2a), from `eval_ledger.py measure`.** Read on one run of
a failure's check against each trace's rubric label (handbook "Tune, then
freeze"):

> pass-catch rate (true positive rate, TPR) = real passes the check passed ÷ real passes
> fail-catch rate (true negative rate, TNR) = real fails the check failed ÷ real fails

On new traffic, the raw pass rate is corrected with the frozen check's two rates on
its untouched test pile (handbook "Correct the live rate"; `automated-evaluators.md`,
"Estimating True Success Rates with Imperfect Judges"):

> corrected rate = (raw pass rate + TNR − 1) ÷ (TPR + TNR − 1), kept between 0 and 1

Worked example: TPR 0.90, TNR 0.80 and a raw rate of 0.76 give (0.76 + 0.80 − 1)
÷ (0.90 + 0.80 − 1) = 0.80. Its 95% range comes from the bootstrap in
`eval_ledger.py` (`automated-evaluators.md`, "Step 4: Quantify Uncertainty with a
Bootstrap"), and its low end is read against the line the person wrote before the
first measurement. Below 0.05 for TPR + TNR − 1, the check is no better than a coin
flip, and nothing is corrected.

## Where are we, what's next

**Starting from zero** ("where does our agent fail?", "where do we start?"), the
answer is the loop, not a guess. Show the loop table above with each owner marked
built or not built, this router (`eval-lifecycle`) built too. Say that no failure
list exists yet because no person has read and noted the traces, then give the
first steps: the first run, a set (`eval-analyze`, traces mode), read and note
(open coding), build the list (axial coding), until the stop rule below.

When asked, answer from files, in this order:

1. Read the binding. If none is found, the next step is the first run, unless
   the request shows one exists in another folder: then ask where it is ("The
   binding", "Elsewhere").
2. Read `failure-list.md`, and run `eval_ledger.py report` for the counts, the
   stage tally and the stop-rule status. Do not count anything yourself.
3. For each row give: id, name, state, class, the pinned group's rate, the next
   step, and the owning skill and mode, marked built or not built:

   | Id | Name | State | Class | Pinned rate | Next step | Owner | Built |
   |---|---|---|---|---|---|---|---|
   | F02 | Category list not checked | classified | generalization | 2 ÷ 4 = 0.50 | write and agree a rubric | `eval-align` | built (wave 2a), not piloted |
   | F01 | Undo step left unverified | classified | specification | 1 ÷ 4 = 0.25 | fix it and prove the drop | `eval-improve` | built |

   Rows come in `report`'s order: any person-set priority first, then the pinned
   group's rate, highest first. A row in a wave-2a state takes its next step and
   owner from the states table (`references/ledger.schema.md`, section 3):

   | State | Next step | Owner |
   |---|---|---|
   | classified, `generalization` | write and agree a rubric | `eval-align` |
   | rubric agreed | the expert labels traces, to the target for the rubric's kind of check (`measure labels`) | `eval-align` |
   | labeled | split the piles | `eval-measure` |
   | split | build the check and tune it on the development pile | `eval-measure` |
   | tuned | write the line if it is missing, then freeze the check | `eval-measure` |
   | frozen | one run on the test pile, then the corrected rate on a measured set; later, gate it | `eval-measure`; then `eval-ship` (wave 3, not built) |

   For each frozen check, give its test rates and its latest corrected rate, with
   its range and its reading against the line, from `report`'s wave-2a lines,
   never from a count of your own.

4. Then give the set's next step, from the files:

   | What the files show | Next step | Owner |
   |---|---|---|
   | no set yet | build a set from the traces | `eval-analyze`, traces mode |
   | a set whose `approved_by` is not a person | the person approves the set | the person, in traces mode |
   | traces not yet read in the open round | read more traces (k of n read; reader fails so far against 20) | the person, in open-coding mode |
   | fails without a note or a first bad stage, or `PENDING HUMAN` cells | finish notes | the person, in open-coding mode |
   | notes done; list not repaired, or traces not relabeled and checked | build the list | `eval-analyze`, axial-coding mode |
   | relabel checked | close the round | the person, in axial-coding mode |
   | round closed, stop rule not reached | another round on the set, or more traces (see "More runs") | `eval-analyze` |
   | round closed, stop rule reached | reading this set is done; fix the specification rows, and take each generalization row to a rubric | `eval-improve`; `eval-align` |

   A specification row need not wait for the stop rule: the book says to fix those
   now (handbook "Sort the list before you build anything"), so its own next step
   stays "fix it and prove the drop".

**The stop rule (DR-2)** is reached when the set holds at least 20 reader-fail
traces, counting every group, and the last round added no new failure type
(handbook "Get the traces" and "Build the list"). It is reported, never a wave-1
gate. If the stop rule is not reached and new pinned runs are blocked by the host's
readiness checks, report the stop rule as an open pilot target, with the count so
far and the blocker. Wave 1 does not fail on this.

## More runs (DR-4)

New runs cost the host time and money. Start them only on the person's yes, after
stating how many runs and what they cost (`runner_cost`), and after the person has
written down the failures they expect, or declined ("no prediction") (handbook
"Get the traces"). Never start `agent_runner` without that yes. If the host's own
readiness checks block some tests, say how many runs a batch can really produce:
on the LDATm pilot, a batch of the ten tests authored at most 4 runs, because 6
tests stopped at readiness. `eval-improve` proposes a fix's reruns by DR-5.

## After every write

- After any step that writes the ledger, the version list or evidence, run
  `python3 <this skill>/scripts/eval_ledger.py check`. Exit 0 is sound (WARN lines
  allowed); exit 1 means a FAIL fired, so fix it before reporting the step done;
  exit 2 means the binding is missing or broken. Problem lines start with `WARN` or
  `FAIL`.
- Where `.eval/okf-binding.toml` exists (the first run creates it when
  okf-curator's `okf_lint.py` is installed), each change to `failure-list.md` or
  `prompt-versions.md` adds one line to `<authored_home>/log.md`, and the file's
  `lint_gate` command, run from the workspace root, must still exit 0.
- The script's other entry points: `report [--set SET] [--write]`,
  `version id --commit REF`, `version diff --before REF --after REF`, and
  `measure labels|split|plan|rates|stability|correct|shown --failure F …` (the
  calculator core, which writes nothing), which also take `--binding PATH` and
  `--root DIR`, and `selftest`, which needs no binding.

## The honest limit

`eval_ledger.py` checks provenance as recorded. It cannot tell who typed a value:
a note a model wrote and marked `human:` would pass `check`. Nor can it tell who
typed a rubric label, or whether a verdict came from the judge or was typed by
someone. What stands against that is these rules and the person's own review when
closing each round and approving each check, not the script. Say so whenever
someone treats a passing `check` as proof that a person did the judging.

## References

- `FIRST_RUN.md`: the first-run flow.
- `binding.schema.md`, `binding.template.toml`: every binding key.
- `references/ledger.schema.md`: the ledger rows, states (schema 1 and 2),
  transitions, ownership, person-only fields, derived counts, the version list, the
  evidence files, and the wave-2a files and numbers.
- `references/glossary.md`: book terms, handbook terms, owners, and the host note.
- `references/tracing-checklist.md`: what every trace should record (handbook
  "Before you start").
- `references/overlay-tools.md`: the stage-chain part of the tools overlay.
- `scripts/eval_ledger.py`: `check`, `report`, `version`, `measure`, `selftest`.
- `scripts/eval_measure.py`: the calculator core, which `eval_ledger.py` loads by
  its path; it computes every wave-2a number and refuses what the keystone forbids
  (ADR 0002).
