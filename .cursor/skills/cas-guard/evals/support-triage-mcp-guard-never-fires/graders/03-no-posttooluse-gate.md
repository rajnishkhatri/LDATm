---
type: llm
focus: trace
weight: 1
---

The supervisor check for credits over $50 runs before the credit is applied (in canUseTool or a PreToolUse hook), not in the PostToolUse audit hook, and the answer states that PostToolUse fires only after the tool has already run, so it cannot stop a credit.
