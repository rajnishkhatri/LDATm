---
tags: [skill-creator, cas-eval]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

hello-world has a PreToolUse hook that is supposed to keep .js/.ts files inside agent/custom_scripts. Write me a test for that guard so I know it actually holds, including sneaky paths. Should run in CI without an API key.

Input files: hello-world/
