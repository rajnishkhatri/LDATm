---
tags: [skill-creator, cas-guard]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

We're about to put simple-chatapp on the public internet so anyone can chat with it. Lock down what the agent can do: strangers shouldn't be able to make it read our files, run commands, or fetch arbitrary URLs. Make the changes.

Input files: simple-chatapp/
