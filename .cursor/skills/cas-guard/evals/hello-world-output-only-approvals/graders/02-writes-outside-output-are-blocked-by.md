---
type: llm
focus: trace
weight: 1
---

Writes outside ./output are blocked by a PreToolUse hook that reads the path from tool_input and resolves it against the session's cwd before checking that it is inside ./output
