---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Our agent is a support chatbot. Its runs don't pass through a fixed list of stages, so our .eval/binding.toml has no [chain] table. Set-01 is approved (12 traces) and eval_ledger check passes. Build me the reading form for set-01 so I can start open coding.
