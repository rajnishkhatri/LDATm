# Agent SDK — bundle index

OKF bundle. Each entry is a typed Concept. See the convention in [CONVENTIONS.md](../CONVENTIONS.md).

- [How the Agent SDK agent loop works](agent-loop.md) — Plain-English walkthrough of the Claude Agent SDK loop — turns, messages, tools, permissions, context window, compaction, sessions, and results — with Mermaid diagrams of the cycle and a four-turn example.
- [Claude Code features in the Agent SDK](claude-code-features.md) — Plain-English map of Claude Code features the Agent SDK can load — settingSources, memory, rules, skills, hooks, other extension points, and how slow tool calls stay in sync — each concept once.
- [Connect to external tools with MCP in the Agent SDK](mcp.md) — Plain-English guide to Agent SDK MCP — transports, startup waits, allowedTools naming, tool search, auth, status/errors, and troubleshooting.
- [Plugins in the Agent SDK](plugins.md) — Plain-English guide to Agent SDK plugins — local path loading, reloadPlugins / addPlugins, namespaced skills, verification, structure, and troubleshooting.
- [Persist Agent SDK sessions to external storage](session-store.md) — Plain-English guide to SessionStore — storage types, the SessionStore contract, dual-write outcomes, best-effort mirroring, resume across hosts, and caveats.
- [How Agent SDK sessions work](sessions.md) — Plain-English guide to Agent SDK sessions and sub-agents — continue, resume, fork, parent/sub-agent conversation flow, tool scoping, mid-run limits, and best practices.
- [Extend Agent SDK agents with skills](skills.md) — Plain-English guide to Agent SDK skills — filesystem discovery, the skills option, /name commands, /compact and /clear, authoring SKILL.md, allowlists, and troubleshooting.
- [Send messages to a running Agent SDK session](streaming-input.md) — Plain-English guide to streaming input — multi-message sessions, images, reading each result, interrupts, and when to use streaming vs single-shot query().
- [Stream Agent SDK responses in real-time](streaming-output.md) — Plain-English guide to partial message streaming — StreamEvent / text deltas, tool-call streaming, message flow, cut-off streams, UI patterns, and structured-output limits.
- [Get structured output from Agent SDK agents](structured-outputs.md) — Plain-English guide to Agent SDK structured outputs — JSON Schema / Zod / Pydantic, StructuredOutput tool calls, validation retries, error handling, and tips.
- [Subagents in the Agent SDK](subagents.md) — Plain-English guide to Agent SDK subagents — programmatic agents, inheritance, background vs wait, detect/resume, tool restrictions, depth/concurrency/spend caps, and troubleshooting.
- [Modifying system prompts in the Agent SDK](system-prompts.md) — Plain-English guide to Agent SDK system prompts — minimal default vs claude_code preset vs custom, CLAUDE.md, output styles, append, caching, mid-session updates, and conversation reminders.
- [Scale to many tools with tool search](tool-search.md) — Plain-English guide to Agent SDK tool search — on-demand loading, ENABLE_TOOL_SEARCH, discovery tips, platform exceptions, and limits.
- [Handle approvals and user input in the Agent SDK](user-input.md) — Plain-English guide to canUseTool HITL — tool approval, AskUserQuestion, response shapes, defer+resume, and when to use streaming input or custom tools instead.
