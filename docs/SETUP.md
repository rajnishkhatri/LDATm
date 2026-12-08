---
type: runbook
title: Skill setup — LDATm
description: >-
  Setup for the LDATm workflow skills on Cursor and Claude Code.
tags: [skills, setup, skill-sync]
---

# Skill setup — LDATm

Use this after cloning the LDATm design workspace. Skills are already
committed. Re-provision projections and verify bindings.

Human index: [skills/README.md](skills/README.md)

| How-to | File |
|---|---|
| SDD | [skills/sdd-lifecycle-instructions.md](skills/sdd-lifecycle-instructions.md) |
| Architecture | [skills/arch-lifecycle-instructions.md](skills/arch-lifecycle-instructions.md) |
| Roles | [skills/sdd-roles-instructions.md](skills/sdd-roles-instructions.md) |
| OKF | [skills/okf-curator-instructions.md](skills/okf-curator-instructions.md) |
| Eval | [../tooling/eval-skills-bundle/README.md](../tooling/eval-skills-bundle/README.md) |
| Agent SDK (`cas-*`) | [../tooling/cas-skills-bundle/README.md](../tooling/cas-skills-bundle/README.md) |
| Diagrams | [skills/diagram-skill-instructions.md](skills/diagram-skill-instructions.md) |
| Operator manual | [skills/sdd-usage-guide.md](skills/sdd-usage-guide.md) |

## 1. Prerequisites

| Need | Why |
|---|---|
| Python 3.11+ | skill-sync (`tomllib`), okf lint |
| `d2`, `rsvg-convert` (`brew install d2 librsvg`) | architecture diagram render |
| Pillow (`python3 -m pip install Pillow`) | diagram grayscale proof |

## 2. Open this folder

Open the LDATm design folder as the Cursor or Claude Code workspace root.

## 3. Provision projections

From the design-repo root:

```bash
python3 tooling/skill-sync/skill_sync.py fix
python3 tooling/skill-sync/skill_sync.py check
```

With no drift and no user-scope collision the summary is `SUMMARY: 11 families, 0 drifted, 0 shadow -> exit 0`. A `DRIFT` line exits 2. A `SHADOW` line is advisory and stays on exit 0. `check` looks for shadows only in `~/.claude/skills/`.

| Family | Source of truth | Projections |
|---|---|---|
| sdd-* (6) | `tooling/sdd-skills-bundle/` | `.cursor/skills/`, `.claude/skills/` |
| arch-* (7) | `.cursor/skills/arch-*/` | `.claude/skills/` |
| sdp-* (2) | `.cursor/skills/sdp-*/` | `.claude/skills/` |
| okf-curator | `.cursor/skills/okf-curator/` | `.claude/skills/` |
| diagrams | `docs/skills/generating-architecture-diagrams/` | `.cursor/skills/`, `.claude/skills/` |
| role cards | `tooling/sdd-roles/.../claude-code/agents/` | `.claude/agents/` |
| sdd-roles card | `tooling/sdd-roles/.../claude-code/skills/sdd-roles/` | `.claude/skills/sdd-roles/` |
| ldatm-authoring | `tooling/ldatm-authoring-skill/` | `.cursor/skills/ldatm-authoring/`, `.claude/skills/ldatm-authoring/` |
| ldatm-* (6) | `tooling/ldatm-skills-bundle/` | `.cursor/skills/`, `.claude/skills/` |
| eval-* (5) | `tooling/eval-skills-bundle/` | `.cursor/skills/`, `.claude/skills/` |
| cas-* (5) | `tooling/cas-skills-bundle/` | `.cursor/skills/`, `.claude/skills/` |

Do not copy the conveyor `hooks.json` into `.claude/settings.json`.

## 4. Bindings

- `.sdd/binding.toml` — sdd-*
- `.arch/binding.toml` — arch-* (`mobile-test-automation` → `docs/architecture/`)
- `.okf/binding.toml` — okf-curator
- `.eval/binding.toml` — eval-* (written by the first run, not by skill-sync; see the eval README above)
- `.cas/binding.toml` — cas-* (written by the first run, not by skill-sync; see the cas README above). This repo has no Agent SDK docs mirror yet.

## 5. Fresh session

Skills register at session start. After `fix` / `check`, open a new session
before relying on the catalog.

Optional lint:

```bash
python .cursor/skills/okf-curator/scripts/okf_lint.py
```
