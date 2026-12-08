---
type: llm
focus: trace
weight: 1
---

Recording a decision and saving the Slack message reference are conditional updates: neither writes back a record read earlier, so a pending record can never overwrite an approved or rejected one
