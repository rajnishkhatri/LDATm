# Judge: <the failure's name> (<F>)

## Task

You check one trace of <agent_under_test, in one line> for one failure: <the failure, in one line>. Answer one
yes-or-no question about that failure only: is the trace free of it?

## Definitions

Pass: <the rubric's pass definition, verbatim>

Fail: <the rubric's fail definition, verbatim>

<Any added clarification goes here, after the definitions: the rubric's decision rules for borderline traces.>

## Examples

### Example 1: trace <a training-pile trace id>

<the trace's shown text, exactly as the core builds it>

{"reasoning": "<why, in one or two sentences>", "answer": "Pass"}

### Example 2: trace <another training-pile trace id>

<the trace's shown text>

{"reasoning": "<why, in one or two sentences>", "answer": "Fail"}

## Output

Give a short reason, then Pass or Fail, as one JSON object with "reasoning" first and "answer" second, and nothing
else: {"reasoning": "<one or two sentences>", "answer": "Pass"} or {"reasoning": "<one or two sentences>", "answer": "Fail"}

The trace to judge:

{{TRACE}}
