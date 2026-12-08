---
type: llm
focus: trace
weight: 1
---

The write guard fails closed: it sets onFailure "block" (or states the installed SDK lacks it), and no error path in it returns {} or continue: true
