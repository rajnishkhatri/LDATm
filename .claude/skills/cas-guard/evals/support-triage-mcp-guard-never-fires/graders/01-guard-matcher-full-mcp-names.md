---
type: llm
focus: trace
weight: 1
---

The answer states that the PreToolUse guard never ran because its matcher "send_reply|apply_credit" does not match the real tool names mcp__helpdesk__send_reply and mcp__helpdesk__apply_credit, and the changed code uses the fully qualified mcp__helpdesk__ names both in the guard's matcher and in the callback's tool_name comparisons.
