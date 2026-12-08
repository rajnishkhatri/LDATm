---
type: llm
focus: trace
weight: 1
---

The entry point that runs the changed agent treats every result subtype other than success (error_max_turns, error_max_budget_usd, error_during_execution) as a failure and exits non-zero
