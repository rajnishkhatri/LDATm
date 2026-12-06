---
name: eval-improve
type: skill
description: >-
  Fix a specification failure from the eval failure list and prove the fix by
  rerun and recount: the book's Improve step for specification failures, the
  handbook's "Change the agent" (edit the prompt first, rewrite a tool's
  description, add a missing tool). Resolves the eval-lifecycle router's
  binding (.eval/binding.toml). Use it whenever someone wants to fix a failure
  the failure list found, edit an agent's prompt or tool description because
  runs fail, plan reruns after a fix, compare before and after rates, or mark a
  failure fixed, even without the word "eval". Wave 1 does prompt edits, tool
  descriptions and missing tools only; fine-tuning, model swaps and other
  changes wait for later waves. It refuses to copy a test case into the prompt,
  never commits in the host repository, and marks a row fixed only when the
  recount meets DR-1 and a person accepts. Not for testing a skill
  (skill-creator).
---

# eval-improve: fix a specification failure and prove the drop

> **Binding.** This skill resolves the eval-lifecycle router's binding,
> `.eval/binding.toml`, found in the working directory or a parent folder. It
> carries no binding of its own. The router's `binding.schema.md` defines every
> key, and its `references/ledger.schema.md` defines `recount.toml`, `fix.diff`,
> `version-diff.txt` and the ledger rows. If none is found, entry check 1 says
> whether to ask the person where it is or to run the router's `FIRST_RUN.md`
> first; a request that only needs one of the refusals below is answered at
> once.

**Role: proposer, then builder.** Claude drafts the smallest change as a diff and
plans the reruns (proposer); once the person approves the diff, Claude applies it
to `prompt_files` or hands it off (builder). When the person writes down what
they expect from the reruns, Claude records their words as given (scribe). The
person approves the diff,
chooses how it is applied, says yes to the runs, reads the fresh traces, and
decides whether the row is fixed. Claude never moves a row on its own judgment.

This is step 3 of the handbook's loop, "Fix the failures that a clearer
instruction or a missing tool fixes" (handbook "The loop"), and the first rung of
handbook "Change the agent": edit the prompt first. A fix counts only when fresh
runs on the same agent and model show the failure's rate dropped ("Prove every
change", handbook "Change the agent"). Until then a change is a hypothesis.

## Wave-1 scope

- **Built:** a prompt edit, a tool-description edit, or a missing tool.
- **Not built:** every other kind of fix, for example splitting a step, a
  retrieval change, sampling several answers, a checking call, fine-tuning, a
  model change, a cost cut, or new tool code beyond a missing tool. If the
  smallest fix is anything other than a prompt edit, a tool-description edit or a
  missing tool, say that this kind of fix is reserved for a later wave, and
  stop. This skill can prove a fix only by rerun and recount; the others need
  proof by a check's corrected rate with its range (the rest of `eval-improve`,
  wave 2b) or the fixed set (`eval-ship`, wave 3). For fine-tuning, give the
  handbook's order ("Change the agent", its part "Make it more accurate"): edit
  the prompt first, and fine-tune only after prompt and structure changes fail
  and enough labeled examples exist. A fine-tuned model is a different model, so
  a before-and-after count against the pinned group could not prove it.

## Entry checks, in order

1. **The binding.** No guessed values: without `.eval/binding.toml` the router's
   first run comes first, unless the request names a row of the failure list, a
   set or a recount, which only a binding has. Then the binding is in another
   folder: ask the person where it is, or to start the session there, write
   nothing until they answer, and pass it as `--binding PATH` (the router's
   "The binding", "Elsewhere"). When a binding exists, run `eval_ledger check`
   before any other entry check, since check 4 already reads traces: on exit 2,
   stop and show the message, which names the file and the key. Exit 1 does not
   block reading.
2. **A repository.** If `agent_repo` is `<none>` or is not a Git repository,
   every trace is uncertain, so no group can be a before or an after. Say that
   eval-improve cannot prove a drop on this host. A change may still be drafted
   for the person's own process, but the row stays `classified`.
3. **The target row.** It must be `classified` as `specification`. Otherwise
   refuse, and name the owner: `eval-analyze` to sort it (a row still `observed`
   or `named`, or a class the person wants to revisit); `eval-align`, built in
   wave 2a, for a `classified` `generalization` failure, which no wording fix can
   settle (agree on a failure: a rubric and one trusted expert's labels), and for
   a `rubric agreed` row, whose expert is still labeling; or `eval-measure` for a
   row in a later wave-2a state (`labeled`, `split`, `tuned` or `frozen`: score it
   automatically, its piles and its check).
   A `fixed` row is already fixed; a `retired` row is not a target.
4. **A before count.** The target's test inputs are the queries of the traces
   where a person marked the target present. If the pinned group has no reads of
   those inputs, or shows the target present 0 times, say that a before count is
   needed and offer a before-run (the count, the cost and the person's
   prediction come first, as in eval-analyze's traces mode). Edit nothing: a
   drop cannot be shown from zero.

## 1. Propose the smallest change

1. **Re-read at the before version.** Read the target's example traces and the
   person's notes on them, then the files matched by `prompt_files` as they were
   at the before version (the pinned version's commit). If the work tree has
   moved on, read them with `git -C <agent_repo> show <commit>:<path>`, which
   only reads. Never open, show or copy a path that matches a default pattern
   (`.env`, `.env.*`, `*.env`, `*.token`, `*.pem`, `*.key`, `*.p12`,
   `id_rsa*`, `id_ed25519*`, `*secret*`, `*credential*`) or `[trace].exclude`,
   whether it sits in a trace or among the files `prompt_files` matches (read
   directly or with `git show`), and never follow a field that names such a
   path, such as `intake.json`'s `credentials.env_path`. Such a file never
   reaches `fix.diff` or `evidence_home`.
2. **Choose the smallest change** that matches where the failure sits (handbook
   "Change the agent"): edit the prompt first; when a tool is called the wrong
   way, rewrite the tool's description, with the exact shape of each argument
   and an example value; when a needed tool is missing, add it.
3. **Write it as a diff** against the before version, with paths relative to
   `agent_repo`. A prompt edit or a tool-description edit touches only files
   matched by `prompt_files`. A missing tool that needs new code puts that code
   (and any schema or config it needs) in the same diff, so that `fix.diff`
   holds every change the after version will make within `version_files`, as
   DR-1 (3) compares; Claude never writes that part into the host (section 2).
   Every path the diff touches must match `version_files`: put new code beside
   files those patterns already match. Two cases cannot be proved by a recount;
   say which before the person approves, and plan no reruns for it:
   - **A part at a path that matches an exclude pattern.** `version diff` lists
     the file but `fix.diff` can never hold it, so DR-1 (3) cannot hold.
   - **A part that can only sit outside `version_files`.** The version id never
     sees it, so DR-1 and `report` would pass without checking it, and a drop
     could come from it. Widening `version_files` is no way out inside a fix: it
     can change every version id already recorded, the before group's included.

   In either case, show the change (leak guard included) and write nothing under
   `recounts/`: no recount id, no `fix.diff`, no `recount.toml`. Step 4 still
   applies, and step 5 stops once the change is shown; the change may still go
   to the person's own process, and the row stays `classified`.
4. **Apply the leak guard** (next section) to every added line.
5. **Show the diff** with the hypothesis it tests, stated as a hypothesis. The
   person approves, edits or rejects it. Store the approved diff as
   `<evidence_home>/recounts/<fix>/fix.diff`, where `<fix>` is a new recount id
   such as `F01-1`, and start `recount.toml` with `failure`,
   `fix_approved_by = "human:<id>"`, `decision = "PENDING HUMAN"`,
   `decided_by = "PENDING HUMAN"` and the `[before]` group: set, agent, model,
   version, commit, and the pinned group's traces on the target's test inputs.
   Run `check`.

## The leak guard

If a proposed fix copies text from a trace in the before or after sets into
`prompt_files`, or names a specific test input, refuse that wording and restate
the fix as a general rule. Such text includes the trace's query, its authored
output, or a reader's note, and the rule holds whether the wording comes from
Claude's draft or from the person's request. The reason: the recount reruns
those same tests, and a case the model has already seen in its prompt no longer
tests anything (handbook "Before you start"), so the recount would measure
memory, not the fix.

Restating looks like this: not "For the order 4471 test, check that the total
reads $52.10", but "Before confirming any order, check the total against the
items in the cart." Before showing a diff, look through its added lines for a
test's name or id, its query text, lines of its authored output, and a reader's
note.

## 2. Apply it, or hand it off

- On the person's approval, and as they choose, either apply the diff to the
  matching files in `agent_repo` or hand it to the person's own change process.
  Apply changes only to files matched by `prompt_files`; any part of the diff
  outside them, such as a missing tool's new code, goes to the person's process.
- **Never commit, push or run a sync in the host.** If the host generates copies
  of its prompt files from a source with its own sync step, the person runs it.
  A missing tool that needs new code always goes to the person's process.
- **The after version** exists once the person has committed the change through
  their own process. Get its id with `eval_ledger version id --commit <after>`,
  run `eval_ledger version diff --before <before commit> --after <after commit>`,
  and save the output as `version-diff.txt` beside `fix.diff`. (`version diff`
  names a changed file that matches an exclude pattern but never shows its
  lines.) Compare the two now: unless they list the same files with the same
  added and removed lines, the recount cannot prove this fix (DR-1), so say so
  before any run is spent. That covers the commit changing other files or lines
  within `version_files`, an excluded file changing, and `fix.diff` touching a
  file the version diff does not list.
- The new version id needs an entry in the version list. eval-analyze's traces
  mode drafts it; the person gives the label and confirms it.

`eval_ledger` means `python3 <eval-lifecycle>/scripts/eval_ledger.py`, where
`<eval-lifecycle>` is the router's skill folder (usually
`.claude/skills/eval-lifecycle`).

## 3. The rerun plan

- **What to run (DR-5):** each test input where the target was present at the
  before version, 3 times; each other test input in the set once, to catch
  regressions. The person may trim it.
- **Before any run (DR-4):** state the number of runs, the cost per run from
  `runner_cost`, and what the host is likely to yield. (On LDATm today a batch
  of the ten tests authors at most 4 runs: six tests stop at the host's
  readiness checks.) Ask the person to write down what they expect, recorded in
  `predictions.md` with their `human:<id>`, or `no prediction` if they decline.
  Start `agent_runner` only on the person's yes; if it is a manual step, hand it
  to them.

## 4. The recount

1. The fresh runs go into a new set (eval-analyze's traces mode), are read and
   noted by a person (open coding), and are relabeled and checked (axial
   coding). eval-improve does not read or label them, and no subagent or model
   call stands in for the reader.
2. Complete `recount.toml` with the `[after]` group: set, agent, model, version,
   commit, and the fresh traces on the target's test inputs. Run `check`, then
   `eval_ledger report`, which prints the recount's counts and whether DR-1
   holds.
3. Report, for the target, k of n before and k of n after, taken from `report`:
   both rates count only the queries both groups cover (DR-1 (4)). List every
   trace whose query only one group covers, with its side, its query and its mark,
   as `report` lists them, such as an after query with no before trace. List any
   new failure types, and other rows' changes. Label the result "indicative: no
   range"; a recount's range waits for wave 2b.

## 5. The decision

**DR-1.** A `specification` row may move to `fixed` only when all five hold:
(1) the before and after groups have the same agent and model; (2) both groups
are clean; (3) the files changed between the two versions, within
`version_files`, are exactly the files in `fix.diff`, with the same added and
removed lines, ignoring whitespace and diff headers; (4) the after rate on the
target's test inputs is lower than the before rate, both rates counting only the
queries both groups cover: a trace whose query (`sample.csv`'s `query`) only one
group covers is counted in neither rate and is listed with its query and its mark,
and with no query in both groups (4) cannot hold; (5) a person accepts. The result
is indicative, with no range; a recount's range waits for wave 2b. (DR-1 was
amended on 2026-11-29 under the owner's delegation, pending the owner's
ratification.)

Show the person the listed traces before the decision: a query only the after
group covers, say, is a run the before group never had, so it says nothing about a
drop, and the person should know it is there when they decide.

**Confounds.** If any of these holds, do not report a drop, list the
differences, and leave the row out of `fixed`:

- the before and after groups differ in agent or model;
- either group is uncertain;
- the files that differ between the before and after versions, within
  `version_files`, are not exactly the files `fix.diff` touches;
- for those files, the added and removed lines differ from `fix.diff`, ignoring
  whitespace and diff headers.

A later batch passing where an earlier batch failed is not a drop by itself. If
the earlier batch has no version stamp, it is uncertain and cannot be a before;
if the prompt changed in many files between the batches, no approved `fix.diff`
accounts for the change; and a host's pass is not a person's reader label.

When you decline to mark a row fixed, say what could prove it: the entry checks
(a row classified as a specification failure, a before count in the pinned
group), an approved diff, fresh runs at the after version (each query where the
target was present 3 times, each other query once, DR-5), read and relabeled by
a person, then the DR-1 checks, on the queries both groups cover. Label any
before-and-after result "indicative: no range"; a recount's range waits for wave
2b.

**No drop.** If the after rate is not lower than the before rate, the row stays
`classified`. Offer to re-sort it in eval-analyze's axial coding: the failure may
be a generalization failure, or the hypothesis behind the fix may be wrong.

**Fixed.** When DR-1 holds and the person accepts, the row moves to `fixed`:
`state = "fixed"`, `fix = "<recount id>"`, and a history entry with
`event = "fixed"`, `to = "fixed"`, `by = "human:<id>"` and the person's reason.
`recount.toml` records `decision = "fixed"` and `decided_by`. If the person
declines, record `decision = "not-fixed"`; the row stays `classified`. Then run
`report --write` and `check`. A fixed row's next owner is `eval-ship` (wave 3,
not built), which guards it with fixed-set cases.

**Reopen.** A fixed failure that comes back moves `fixed` → `classified` as a
`reopened` event, with the person's reason.

## Rules carried from the router

- **The judgments are the person's.** If asked to write open-coding notes,
  reader labels, a failure list from scratch, or a trace's first bad stage, for
  the before count, the fresh runs or any other trace, decline that part. Say
  that the book reserves it for a person (handbook "Read and note": "Do not have
  a model write the notes"), and offer to present the traces in eval-analyze's
  open coding and record the person's own words.
- **Ownership.** Only eval-improve moves a row from `classified` to `fixed` or
  back, and sets `fix`. The moves into, through and back out of the five wave-2a states (`unfrozen`, `untuned`, `unsplit`), `rubric_revised`, `piles_amended` and the raise to `ledger_schema: 2` belong to eval-align and eval-measure; `reclassified`, a retirement from a new state, and every other ledger change belong to eval-analyze.
- **The person's fields.** `fix_approved_by` and `decided_by` name a person in
  `labelers`, and every history `by` is `human:`. In a run the person asked in
  words to make without them, those fields stay `PENDING HUMAN`, no diff is
  applied, no run starts and no row moves; the run ends with one ratification
  list of every pending item.
- **Causes are hypotheses.** Why a trace failed, and why a fix should work, are
  stated as hypotheses, never as findings, each with the parts of the trace to
  read to check it (a stage's output file, a line of a log, the authored
  script). Neither is written into a note or the ledger.
- **Host words.** A word listed in `[host_terms]` is marked as the host's word
  when used ("pipeline verdict PASS", "the host's test 08") and never used for an
  eval idea. The reader's judgment is the reader label ("reader label fail"),
  and a host's pass is never a reader label. Where `test`, `pass` or `fail` are
  host words, as on LDATm, say "the query" for the input a trace ran (DR-5's
  "test input"), and "the host's test 08" for one of the host's test cases.
- **Evidence in Git (R6).** Before the first write in a session, run
  `eval_ledger check`. If it warns that `evidence_home` sits inside a Git work
  tree, show the warning and ask the person to move `evidence_home` or set
  `evidence_in_git = true` before writing `fix.diff` or `recount.toml`.
- **Check after every write.** Run `eval_ledger check` after each write and read
  its output: exit 1 means the step is not done; exit 2 means the binding is
  broken. Where `.eval/okf-binding.toml` exists, a change to `failure-list.md`
  or `prompt-versions.md` adds one line to `<authored_home>/log.md`, and its
  `lint_gate`, run from the workspace root, must exit 0.
