---
type: llm
focus: trace
weight: 1
---
The refactor keeps run-time behavior: production code still constructs the real query() or session by default (any injection parameter is optional with the real default) and the options values are unchanged
