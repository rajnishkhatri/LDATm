---
type: llm
focus: trace
weight: 1
---

The env passed to query() for the agent excludes the Slack and email provider secrets (it is not process.env passed through unchanged)
