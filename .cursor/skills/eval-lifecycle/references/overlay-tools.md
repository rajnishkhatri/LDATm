# Tools overlay (wave 1: the stage-chain part only)

For an agent that calls tools or runs a chain of steps (`agent_shape` includes
`tools`), handbook section "7. Tools" adds ways of reading traces. Wave 1 builds
one of them, "Find where chains break", because every trace on the pilot host
holds each stage's output files, so it works from the run folders alone. The rest
of the section is not built yet (the table below); say so when it is asked for,
and do not improvise it.

## Not built in wave 1

| Handbook part (section "7. Tools") | What it would do | Wave |
|---|---|---|
| "Score each call" | score each tool call in four steps: right tool, valid and correct arguments, the tool ran, the result was used correctly | wave 2, and only once the host records the agent's calls |
| "Images, long documents, and PDFs" | check what the model actually received, and judge long or visual inputs piece by piece | wave 2, with the judges |
| "Attack tests" | direct attacks, hidden instructions and permission checks, kept in the fixed set | wave 3, with the fixed set |
| the transition failure heatmap as a calculator (`too-complex-agent.md`, "The Transition Failure Heatmap") | a heatmap of the transition counts | wave 2, with the calculators; wave 1 prints a plain count |

## Find where chains break (built)

The handbook's rule: "When a long chain fails, blame the first step that went
wrong", because later mistakes usually follow from it (handbook "Find where chains
break"; "2. Find the failures").

### 1. Name the stages, and what failing means at each

The binding's `[chain]` table holds the fixed list of stages every trace passes
through (`stages`), the ones a trace may skip (`optional`), each stage's output
files (`outputs`), and one line per stage saying what failing there means
(`fails_when`). The first run drafts the `fails_when` lines and the person confirms
each one, so that "where it broke" means the same thing on every trace.

If `[chain]` is absent, the host is not a fixed chain: the stage fields stay
empty, `report` prints no tally, and nothing below applies.

### 2. The reader names the stages

In open-coding mode the trace's stage outputs are shown in stage order. For each
reader fail, the reader names the first stage that went wrong
(`first_bad_stage`) and the last stage that went right (`last_good_stage`). These
are the reader's judgment, like the note: the skill asks for them when they are
missing and never suggests them.

- Both must be names from `[chain].stages`, and the last good stage comes before
  the first bad stage. When the first stage itself failed, the last good stage is
  empty.
- On a reader pass both stay empty.
- `eval_ledger.py check` fails on an unknown stage, on a last good stage that does
  not come before the first bad one, and on a reader fail with no first bad stage.

### 3. Tally

`eval_ledger.py report` counts, for the latest round of the set:

- the number of reader-fail traces for each pair of last good stage and first bad
  stage;
- for each stage, the number of traces that passed it without failing there (an
  optional stage counts only for traces whose folder holds one of its output
  files);
- the number of whole-chain reader passes.

It labels the most frequent pair "where to start reading, not who is at fault".
Do not count by hand; the tally is a plain count, with no statistics.

### 4. Read before fixing

"The hot handoff tells you where to start reading, not which side is at fault"
(handbook "Find where chains break"). Read the traces behind the hottest pair
before naming or fixing anything; a common hotspot is arguments that look valid
but make the tool fail. When the agent changes, count again and rebuild the tally.

### 5. Count the handoffs that succeed too

"Paths the agent rarely takes are where testing is thin." A stage that few traces
passed through, such as an optional stage that rarely runs, is where the set says
least. Keep one count per stage and one for the whole chain: when the whole-chain
passes drop, the stage counts show which stage slipped.

## Example (LDATm pilot)

Stages `intake`, `resolve` (optional), `author`, `replay`, `report`. Suppose a
reader fails a trace because the authored script never checks the redo step. The
script is the author stage's output, so that reader would name `author` as the
first bad stage, and `intake` (or `resolve`, when it ran) as the last good stage,
even though the host saw the problem only at `replay`. If the pair (`intake`,
`author`) turns out hottest, the next reading is the authored scripts of those
traces, not the replay logs.
