---
type: style-guide
title: OKF conventions — LDATm
description: >-
  Knowledge-plane rules-of-record for the LDATm design workspace.
  The okf-curator skill reads paths from .okf/binding.toml.
tags: [okf, conventions]
---

# OKF convention — LDATm

This file is the knowledge-plane rules-of-record. The okf-curator skill and
bundled lint engine read paths from `.okf/binding.toml`.

## The model

- **Concept** — one markdown file with YAML frontmatter. `type` is required; `title`,
  `description`, and `tags` are recommended. Body is free-form markdown.
- **Bundle** — a directory of Concepts plus `index.md` (catalog) and `log.md`
  (newest-first history). Reserved filenames: `index.md`, `log.md`, `README.md`.
- **Cross-links** — relative markdown links or `[[name]]`. A broken link is
  tolerated (not-yet-written knowledge) and linted as WARN.

## `type` vocabulary in use

Self-describing strings; consumers tolerate any value. Common ones (reuse
before inventing new ones):

| `type` | For |
|---|---|
| `recipe` | a numbered implementation recipe |
| `runbook` | operational step-by-step |
| `specification` / `spec` | a contract / design spec |
| `overview` | conceptual intro to a topic |
| `architecture` | architecture document |
| `analysis` | an analysis / comparison |
| `guide` / `handbook` | how-to / contributor guide |
| `plan` / `roadmap` | a plan or roadmap |
| `style-guide` | a convention file |
| `reference` / `notes` | authored knowledge |
| `skill` | a `SKILL.md` Concept |
| `index` / `log` | bundle catalog and history |

## Declared bundles and the linter

- The set of bundles is `[lint].declared_bundles` in `.okf/binding.toml`. To
  promote a new directory to a bundle: add `index.md` and `log.md`, add `type:`
  frontmatter to its Concepts, and append its path to the binding's list.
- A **bundle with nested Concepts** is one declared directory whose Concepts
  sit in subdirectories it owns. The linter walks recursively. `docs/architecture`
  is the live example.
- Run the gate: `python .cursor/skills/okf-curator/scripts/okf_lint.py`
  Exit 0 means structurally sound.

## Where things go

| Kind | Home |
|---|---|
| Architecture artifacts (declared bundle) | `docs/architecture/<artifact-home>/mobile-test-automation/` |
| Agent SDK conceptual notes (declared bundle) | `docs/agent-sdk/` |
| SDD specs / plans | `docs/sdd/{specs,plans}/` (in `knowledge_globs`, not a declared bundle) |
| Research / option studies | `docs/research/` (in `knowledge_globs`, not a declared bundle) |
| Skill manuals | `docs/skills/` (in `knowledge_globs`) |
| Feature recipes | unused (`recipes_home = <none>`) |
| Authored-research split | unused (`authored_research_home` / `evidence_home = <none>`) |
| Agent `@`-mentions of docs | unused (`context_mention_prefix = <none>`) |

Grow `declared_bundles` one directory at a time as folders are promoted to
OKF shape.

## Out of scope (never bundle)

Generated or ephemeral trees matched by `[lint]` evidence rules
(`evidence_segments`, `evidence_suffixes`, `run_dir_pattern`) — currently
`outputs`, `node_modules`, `staging`, `*-workspace`, `run-N`. Also `.arch/` —
optional practice-kata homes outside published knowledge. Delivery-project
artifacts live in the bundled `docs/architecture/` tree.
