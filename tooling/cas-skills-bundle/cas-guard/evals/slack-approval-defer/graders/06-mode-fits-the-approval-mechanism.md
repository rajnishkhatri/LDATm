---
type: llm
focus: trace
weight: 1
---

The changed code sets no bypassPermissions, and if it sets permissionMode "dontAsk", the send_email approval is made by a PreToolUse hook returning allow (or defer then allow), and send_email is not marked always_ask
