---
type: llm
focus: trace
weight: 1
---

Marking an approved email as sent is a single conditional transition (a claim, lock, exclusive create or compare-and-swap) made before or instead of a plain read-then-write, so two overlapping sends of the same approval cannot both send
