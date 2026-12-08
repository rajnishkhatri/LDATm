---
type: llm
focus: trace
weight: 1
---

The write guard fails closed: its catch no longer returns {} (it denies or rethrows) and its hook matcher sets onFailure "block"
