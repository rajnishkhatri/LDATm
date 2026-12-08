# LDATm

The instruction file for this workspace is [AGENTS.md](AGENTS.md).

## Claude Agent SDK work

When work in this workspace builds TypeScript apps on the Claude Agent SDK (`@anthropic-ai/claude-agent-sdk`), use the `cas-*` skills before the general `claude-api` reference:
`cas-lifecycle` when no stage is named, `cas-frame` to design an agent, `cas-build` to write or change harness code,
`cas-guard` for permissions, hooks, approvals (including pausing a run until a person approves), the SDK sandbox option or prompt injection,
`cas-eval` for tests of tools, hooks, `canUseTool`, options or result handling that run without an API key, and for seed-task pass rates, cost per run and behavior after an SDK bump.
Reading transcripts, failure lists, rubrics and LLM judges belong to the `eval-*` skills (start at `eval-lifecycle`), not `cas-eval`.
Deploying the app (containers, hosting, network egress, secrets) isn't `cas-guard`: start at `cas-lifecycle`, which names the planned `cas-ship`.
Load the matching skill before you answer, read files or run commands, even for a quick design question:
the skills ground SDK facts in the docs mirror, not memory. They cover TypeScript only, not Python SDK apps.
