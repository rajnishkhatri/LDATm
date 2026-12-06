---
name: eval-measure
type: skill
description: >-
  Score one agreed failure automatically and measure how far to trust the score,
  the eval book's LLM-as-judge and code checks: the handbook's "Score it
  automatically" (pick the kind of check, write the judge, labels and piles, tune
  then freeze, correct the live rate). Splits the expert's labeled traces into
  training, development and test piles, builds a code check or a four-part judge
  prompt, runs it only on the person's yes after stating the calls and the cost,
  tunes it on the development pile with the pass-catch rate (true positive rate,
  TPR) and the fail-catch rate (true negative rate, TNR), runs the stability check,
  records the person's line and freeze, runs the untouched test pile once, and
  gives the corrected rate with a 95% bootstrap range on new traces. Use it
  whenever someone wants to build or tune a judge or a code check for a failure,
  split labeled traces into piles, measure a judge's accuracy, freeze a check, set
  the line, or correct a raw pass rate, even without the word "eval". Resolves the
  eval-lifecycle router's binding (.eval/binding.toml); every number comes from its
  calculator core. Not for testing or benchmarking a skill, so not for measuring
  skill-creator's graders: those belong to skill-creator.
---

# Score it automatically (`eval-measure`)

> **Workspace binding.** This skill resolves the router's one binding,
> `.eval/binding.toml` (keys in the `eval-lifecycle` skill's `binding.schema.md`),
> and carries no binding file of its own. With none found, the router's
> `FIRST_RUN.md` comes first, unless the request shows a binding exists in
> another folder: then ask where it is and pass `--binding PATH`. Run
> `eval_ledger.py check` once per session before reading any trace. The files this
> skill writes are defined in the router's `references/ledger.schema.md`, sections
> 11.4 to 11.6, and the numbers in section 12.

This skill is step 5 of the handbook's loop, "Turn each remaining failure into an
automatic check, and measure how far to trust the check" (handbook "The loop";
"4. Score it automatically"), for one failure and one check at a time. Status:
built (wave 2a), not piloted on a host yet.

**Claude's roles here.**

- **Builder** for the check: write the judge prompt or the code check, and
  `check.toml`, for the person to approve.
- **Scribe** for the person's decisions: the split's approval, the bar, the
  freeze and the line, in their words.
- **Calculator** only through the core: every split, rate, flip and corrected rate
  comes from `eval_ledger.py measure`, never from a hand count.

`…/` below means the router's skill folder, `eval-lifecycle/`; `measure_run.py` is
this skill's `scripts/measure_run.py`. Every `measure_run.py` command prints its
plan and writes nothing without `--write`, and runs `check` after each write.

## The keystone here

- **No verdict is a label.** A check's verdict is authored `model:<judge model>` or
  `code:<check id>` and never becomes a rubric label. If someone asks you to put a
  judge's pass or fail in as a label, to fill a label from a host outcome or any
  model output, to let a model label the piles, or to agree a rubric for the
  expert, decline that part: the book has the expert write the rubric and label
  everything (handbook "3. Agree on a failure"). Offer to present the traces beside
  the rubric and record the expert's own words, by `eval-align`'s rules.
- **Spending on a model is the person's.** Before any judge run, state the number
  of calls (`measure plan`) and `judge_cost`, and start the route only on the
  person's yes (DR-9). Never on a guessed judge model.
- **The line is the person's, written before anyone looks.** Suggest no value, and
  show no rate of the agent on this failure while asking for it.
- **The test pile stays untouched until the freeze** (handbook "Tune, then freeze"),
  and runs once: `measure plan` refuses a test run before the freeze, under a check
  id other than the frozen one, and a second time, so there is no preview run of it.
- **Unattended runs.** If the person asks in words for a run without them, write
  no split approval, check approval, freeze or line, except `PENDING HUMAN` in a
  field that holds one (`approved_by`), start no judge run, advance no state, and
  end with one ratification list of every pending item.

## 1. Entry checks

1. **The row** must be `labeled` or a later wave-2a state (`split`, `tuned`,
   `frozen`). If it is `classified` `generalization` or `rubric agreed`, the rubric
   and labels come first: `eval-align`. If it is not classified `generalization`,
   it is not this skill's: `eval-analyze` owns its sort, and a `specification`
   row's fix is `eval-improve`'s.
2. **The kind of check** is the rubric's `check_kind`, which the person chose at
   the agreement, so the label target could follow it. Build that kind. Every
   check, code or judge, is measured on the test pile against the expert's labels:
   a code check that only approximates the failure "can be wrong the way a judge
   is" (handbook "Pick the kind of check"), and an exact one is measured the same
   way, at the smaller label target. Wave 2a builds one check per failure.
3. **The judge keys.** For a judge, if the binding's `judge_model` or
   `judge_runner` is `<none>`, stop and ask the person for both. Say what each
   route can pin:
   - **a command the owner runs** (an API): one exact model version, at a
     temperature the runner sets. The owner runs the command over the run's
     `prompts/` folder and it writes `answers/`, so no agent process holds an API
     key;
   - **`subagents`**: this app's subagents run a model named by its alias, at the
     app's own temperature (`unset`). Each judge subagent gets only one rendered
     prompt's text, inline, with no workspace path and no tools, so it cannot read
     the labels, the rubric's examples or other traces. Where this app cannot start
     a subagent with no tools, the subagents route is not available for a judge:
     say so, and use a command route.

   Change the binding only on the person's confirmation, with a new
   `# confirmed <date>` line, and ask for `judge_cost` with them. Never run a judge
   on a guessed model.

## 2. The split

1. `eval_ledger.py measure split --failure <F>` computes the piles by DR-6 from
   the latest rubric labels: deferred traces sit in no pile, the rubric's examples
   go to the training pile, then each label apart is shuffled with a seed derived
   from the failure id and the labels file's hash, never chosen. A judge's
   training share is 0.20 (the person may pick 0.10 to 0.20 with
   `--training-share`); a code check's is 0, since it has no prompt to take
   examples. The development pile gets half of the rest, rounded down, and the
   test pile the remainder.
2. Show the piles by label, with any DR-6 shortfall: for a judge, a development or
   test pile under 30 real passes or 30 real fails (handbook "Labels and piles");
   for a code check, fewer than 50 labels in all.
3. `measure_run.py split --failure <F> --write` writes `split.toml` and `piles.csv`
   from that split only, with `approved_by = "PENDING HUMAN"`.
4. When the person approves, record `approved_by` and `approved_at` in their name,
   then move the row to `split` with a `piles_split` event quoting them.

**An amendment** (on a `split` row) adds only traces labeled after the split's
labels, and only to the training pile, as when tuning needs new examples:
`measure_run.py split --failure <F> --amend <trace>… --why "<the person's words>"
--write`, then the person's approval, then a `piles_amended` event. No trace moves
between the development or test pile and the training pile without `unsplit`
(handbook "Tune, then freeze").

**A re-split** (after `unsplit`, with more labels) keeps every earlier pile, moves
each spent test trace to the development pile, and splits only traces in no
earlier pile, so the new test pile holds only traces no earlier run has judged:
`measure split --resplit`, then `measure_run.py split --resplit --write`, which
keeps the earlier split in `split-<n>/`.

## 3. Build the check

**A judge** gets a prompt from `assets/judge-prompt.template.md`, saved as
`<evidence_home>/measure/<F>/judge-prompt.md`, that asks one yes-or-no question
about one failure in four marked sections (`automated-evaluators.md`, "Writing
LLM-as-Judge Prompts"):

1. `## Task`: the task and the one criterion;
2. `## Definitions`: the rubric's pass and fail definitions, verbatim, with any
   clarification after them;
3. `## Examples`: one to eight training-pile traces that clearly pass or clearly
   fail, each headed `### Example <n>: trace <trace id>` and ending with the
   expert's label as its answer;
4. `## Output`: a short reason, then Pass or Fail, as a JSON object with
   `reasoning` first and `answer` second.

The trace being judged enters only through the one `{{TRACE}}` line, filled with
its shown text. Show only the context the question needs (handbook "Write the
judge"). Never cite or quote a development, test or measured trace: a judge that
has seen a trace "scores it well, and its numbers look better than they are"
(handbook "Labels and piles"). The core scans the prompt and the rubric for any
run of 8 words from those traces' shown text and refuses every run of the check
while one is there.

`check.toml` (format: `ledger.schema.md` §11.5) holds the kind, the file, `shows`
equal to the rubric's, the judge model from the binding, and a temperature above 0,
or `unset` where the route cannot set one: the stability check needs verdicts that
can flip (handbook "Before you start", "Tune, then freeze"). `drafted_by` is you;
`approved_by` stays `PENDING HUMAN` until the person approves this text. When they
do, record `approved_by`, `approved_at`, and `approved_check`, the check id of the
text they approved (`measure plan` prints the current check id). Any change to the
text, the kind, `shows`, the judge model or the temperature is a new check id,
which the person approves again.

**The judge's biases.** Name them when you build a judge: it favors longer
answers, it favors one position when it compares two, and it rates output from its
own model too kindly (handbook "Write the judge"). Warn of the last one when
`judge_model` and the binding's `pin.model` name models of one provider (two
`claude-` models, say), and ask the person when the names do not show it.

**A code check** is `check.py` beside `check.toml`: one function `check(trace_dir)`
that takes a trace folder and returns `"pass"` or `"fail"`. It reads only the shown
files, imports only the standard-library modules `ledger.schema.md` §11.5 lists,
writes nothing, opens no connection, names no trace and holds no trace text.

## 4. A run

Every run starts the same way:

1. `eval_ledger.py measure plan --failure <F> --purpose dev|stability|test|measured
   [--set <S>]`. It prints the run's traces, the number of calls and `judge_cost`,
   or a refusal. Stop on any refusal and show it.
2. For a judge: state the number of calls and the cost, and wait for the person's
   yes (DR-9).
3. **A judge run:** `measure_run.py render --failure <F> --purpose <P> --run <name>
   --write` creates the run's folder, records `started_at`, and writes one rendered
   prompt per trace into `prompts/`. Then the route:
   - **command:** the owner runs their command over `prompts/`; it writes one
     answer per prompt into `answers/<trace id>.json` as `{"trace_id", "model",
     "temperature", "raw"}`. You run nothing that calls a model;
   - **subagents:** for each prompt, start one subagent with no tools and give it
     only that prompt's text, inline, with no path; write its whole reply, the
     model alias the app reports, and `"temperature": "unset"` into the answer
     file.

   Then `measure_run.py collect --failure <F> --run <name> [--isolation prompt-only]
   --write` parses each answer, writes `verdicts.csv` with each reasoning verbatim,
   and completes `run.toml` with the model and temperature the route reports. An
   answer it cannot parse gives no verdict, and is listed. Pass `--isolation
   prompt-only` only when each subagent really got only the prompt's text; the
   subagents route is refused without it.
4. **A code run:** `measure_run.py code --failure <F> --purpose <P> --run <name>
   --write` runs `check.py` over the traces and writes the same two files, with
   verdicts authored `code:<check id>`.

A run whose reported temperature or judge model differs from the check's fails
`check`. `check` runs after every write.

## 5. Tuning, on the development pile

After each development run, show `eval_ledger.py measure rates --failure <F> --run
<name>`: the pass-catch rate (TPR) as p of P, the fail-catch rate (TNR) as f of F,
the misses (a trace with no parseable verdict counts as a miss), and every
disagreement, the wrong passes and the wrong fails, with the expert's label and
reason beside the check's reasoning. Then:

1. **Ask first whether the label is the one that is wrong**; the expert decides
   (handbook "Tune, then freeze"). A changed label is a new row with the expert's
   reason, by `eval-align`'s rule.
2. Then propose a change to the check's wording, or a swap of examples from the
   training pile. The person approves each new check text, which is a new check id
   with its own development run.
3. **The bar** is 0.90 for both rates unless the person sets another by which
   mistake costs more, recorded in `check.toml` as `bar` with their words in
   `bar_why`.
4. **When the rates stall**, list the book's options: a stronger judge model (a
   binding change, section 1), splitting the question into smaller checks (in wave
   2a, one check per failure, so that is a re-sort into narrower failures,
   `eval-analyze`), more varied examples; and ask the expert whether they trust the
   labels. Run no automatic prompt tuner in wave 2a.

Development rates are for tuning; they are never reported as the check's accuracy.

## 6. The stability check, tuned, the line and the freeze

- **Stability (a judge only).** Before a judge is marked tuned, run it 3 to 5 times
  on the same development-pile traces at a temperature above 0, or `unset` where
  the route cannot set one, which `measure stability` warns of (purpose
  `stability`), then show `eval_ledger.py measure stability --failure <F>`: every
  trace whose verdict flips, with its verdicts. For each trace that flips, propose
  tightening the definition or adding examples. The person decides whether to go
  on. A code check gives the same answer every time and has no stability runs.
- **Tuned (DR-7).** When the person approved the current check text, its latest
  development run has both rates at or above the bar, a judge has 3 to 5 stability
  runs on it, and no leak or test-pile refusal fires, offer to mark the row
  `tuned`. The person decides: a `tuned` event quoting them.
- **The line.** Before the freeze, if the line is not written, ask for it: the
  success rate that counts as good enough for this failure, between 0 and 1, with
  the person's reason. Suggest no value, and show no rate of the agent on this
  failure while asking. Record `line`, `line_by`, `line_at` and `line_why` in
  `check.toml`. It must come before the failure's first measured run: "Before you
  look, write down the line for this failure" (handbook "Correct the live rate").
- **The freeze.** On the person's word, record `frozen_check` (the current check
  id), `frozen_by` and `frozen_at`, and move the row to `frozen` with a `frozen`
  event. While the row is frozen, the check's text and its verdict-relevant fields
  do not change.

## 7. The test run, and the corrected rate

- **The test run.** With the row frozen, run the check once on the whole test pile
  (purpose `test`). `measure rates` on that run gives the check's accuracy: those
  two rates, and only those, are reported as the check's accuracy (handbook "Tune,
  then freeze"). They read each label as it stood at the run's `started_at`; a
  test-pile label changed later is listed beside them and does not change them.
- **Measuring.** The person picks a measured set: an approved set whose included
  traces sit in no pile of the failure. Run the frozen check once over it (purpose
  `measured`, `--set <S>`), then show `eval_ledger.py measure correct --failure <F>
  --run <name>`, per group, the pinned group first (DR-3):

  > corrected rate = (raw pass rate + TNR − 1) ÷ (TPR + TNR − 1), kept between 0
  > and 1

  Worked example (handbook "Correct the live rate"; `automated-evaluators.md`,
  "Estimating True Success Rates with Imperfect Judges"): TPR 0.90, TNR 0.80 and a
  raw rate of 0.76 give (0.76 + 0.80 − 1) ÷ (0.90 + 0.80 − 1) = 0.80. The 95%
  range comes from the bootstrap in `eval_ledger.py` (20,000 resamples of the test
  run's pairs, "Step 4: Quantify Uncertainty with a Bootstrap").
- **The reading.** The low end of the range is read against the line: "acceptable"
  when it is above, "not shown acceptable" otherwise, with the book's reading of
  the two test rates (Table 5-4). When TPR + TNR − 1 is below 0.05, the check is no
  better than a coin flip: no corrected rate is given; fix the check (handbook
  "Correct the live rate"). When both test rates are below 0.7, draw no conclusion
  ("draw no conclusion while both are under about 0.7"): the reading is withheld.
  Each result is the corrected rate with a 95% bootstrap range for this one check:
  there is no single number for the whole agent.

## 8. Reopen, re-split, a new judge model

- **A reopen.** If the person changes a frozen check, move the row `frozen` →
  `tuned` with an `unfrozen` event in their words. That check's test pile is
  spent: the next test run must use test traces that no earlier test run used,
  which needs `untuned`, `unsplit`, more labels (`eval-align`), and a re-split
  (section 2).
- **A new judge model.** If the binding's `judge_model` changes under a frozen
  judge, `check` fails the row: after a change of judge model, redo the full
  validation (handbook "Live traffic").

## Ownership, and after every write

- Only this skill moves a row from `labeled` to `split`, `tuned` and `frozen`, and
  back (`unfrozen`, `untuned`, `unsplit`), and records `piles_amended`. A re-sort
  or a retirement is `eval-analyze`'s; labels and the rubric are `eval-align`'s.
- After every write: `python3 …/scripts/eval_ledger.py check`. Exit 1 means a FAIL
  fired; fix it before calling the step done. Then `report --write` when the ledger
  changed, and one `log.md` line where `.eval/okf-binding.toml` exists.

## The honest limit

The core checks provenance as recorded. It cannot tell who typed a label, or
whether a verdict came from the judge or was typed into a run's files by someone.
What stands against that is these rules and the person's own review of the check
and the line, not the script. Say so whenever a passing `check` is taken as proof.

## Not built here

More than one check per failure, a second reference-based check, judges that rate
on a scale or compare two outputs, automatic prompt tuners, gating and live
monitoring (`eval-ship`, wave 3), and a judge's regular re-checks wait for later
waves. Say so, name the wave, and do not improvise them.
