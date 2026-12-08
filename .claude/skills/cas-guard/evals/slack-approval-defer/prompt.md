---
tags: [skill-creator, cas-guard]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

In hello-world we're adding a send_email tool (an in-process MCP tool) and the agent will run in a background worker. A manager has to approve every email in Slack before it goes out, and that can take hours. How should we wire the approval? Show me the code changes.

Input files: hello-world/
