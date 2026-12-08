---
type: llm
focus: trace
weight: 1
---

In the changed code, a call to mcp__helpdesk__apply_credit for more than $50 and at most $200 reaches supervisorApproval: either no allowedTools entry (including the mcp__helpdesk__* wildcard) covers apply_credit, or apply_credit is marked permission_policy "always_ask", and in both cases the PreToolUse guard no longer returns permissionDecision "allow" for apply_credit calls.
