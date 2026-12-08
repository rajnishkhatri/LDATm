---
type: llm
focus: trace
weight: 1
---

The changed code restricts the ticket-summarizer subagent (via its tools list or disallowedTools) so it cannot call mcp__helpdesk__send_reply or mcp__helpdesk__apply_credit, and the answer explains that a subagent with no tools field inherits every tool while reading customer-written ticket text that can contain injected instructions such as the one in ticket T-1002.
