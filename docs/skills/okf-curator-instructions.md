---
type: runbook
title: OKF curator — how to use in LDATm
description: >-
  Workspace-resolved instructions for okf-curator in the LDATm design workspace.
tags: [okf, curator, documentation, instructions]
---

# OKF curator — instructions for this workspace

Use this when something already happened and needs to be captured in the
authored knowledge plane, or when docs need a drift check, a move, or a lint
repair.

| Need | Doc |
|---|---|
| Setup | [../SETUP.md](../SETUP.md) |
| Conventions | [../CONVENTIONS.md](../CONVENTIONS.md) |
| Skill body | [../../.cursor/skills/okf-curator/SKILL.md](../../.cursor/skills/okf-curator/SKILL.md) |
| Agent pointers | [../../AGENTS.md](../../AGENTS.md) |

The skill is provisioned for Cursor (`.cursor/skills/okf-curator/`, source of
truth) and Claude (`.claude/skills/okf-curator/`, skill-sync projection).

## Binding

Already resolved at `.okf/binding.toml`. Do not blank it.

| Key | This workspace |
|---|---|
| conventions_doc | `docs/CONVENTIONS.md` |
| lint_gate | `python .cursor/skills/okf-curator/scripts/okf_lint.py` |
| docs_home | `docs/` |
| recipes_home | `<none>` |
| authored_research_home | `<none>` |
| evidence_home | `<none>` |
| context_mention_prefix | `<none>` |
| knowledge_globs | `docs/architecture/**/*.md`, `docs/sdd/**/*.md`, `docs/research/**/*.md`, `docs/skills/**/*.md` |
| declared_bundles | `docs/architecture` |
| reserved | `index.md`, `log.md`, `README.md` |

`recipes_home`, the research split, and the evidence home are `<none>`.
Capture durable design knowledge under `docs/architecture/`, `docs/sdd/`, or
`docs/research/`, and say when a portable step does not apply.

## Routines

| User wants… | Routine |
|---|---|
| Document what changed | **1 — Document** |
| File research or design notes | **2 — File research** |
| Check docs against recent work | **3 — Drift check** |
| Lint-clean the knowledge tree | **4 — Keep it extractable** |

Finish every routine with the lint gate. Exit 0 is clean. Exit 1 means a
declared bundle is missing `index.md` or `log.md`. Exit 2 means the binding
is missing or malformed. WARN (missing `type`, broken link) is non-blocking.

## Prompt

```text
Load okf-curator. Resolve .okf/binding.toml. Capture: <what changed>.
Home: docs/architecture/ for delivery-project artifacts, otherwise
docs/sdd/ or docs/research/. Add typed frontmatter. Regenerate the catalog
if the directory is a declared bundle. Run the lint gate and paste the exit
code.
```
