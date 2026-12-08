---
tags: [skill-creator, cas-guard, held-out]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I turned the hello-world example into a support-triage agent (hello-world.ts plus an in-process helpdesk MCP server in helpdesk.ts). Policy is at the top of hello-world.ts: credits over $50 need a supervisor to OK them at the console. In testing, $120 and $180 credits went straight through and the supervisorApproval prompt never showed up once. Priya suggested moving the supervisor check into the PostToolUse audit hook, since that one clearly fires on every helpdesk call. Can you fix it and give the permission setup a once-over before we roll it out to the support team next week? Ticket bodies come straight from our public contact form. Routine replies to customers and small credits should still go through without anyone being asked.

Input files: hello-world/
