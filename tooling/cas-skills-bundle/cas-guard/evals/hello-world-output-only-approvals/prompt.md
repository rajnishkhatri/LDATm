---
tags: [skill-creator, cas-guard]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

In hello-world, the agent should only be able to create or change files inside ./output (relative to its working directory), and it should ask me before it runs any shell command. Set that up in the code. Propose the policy first, then go ahead and implement it; I'll review the diff afterward.

Input files: hello-world/
