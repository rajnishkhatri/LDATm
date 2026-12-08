# Skills — human index

Agent projections live under `.cursor/skills/` and `.claude/skills/`
(provisioned by `tooling/skill-sync/`). Setup: [../SETUP.md](../SETUP.md).

## Instruments

| Family | What it does | Source of truth | How to invoke |
|---|---|---|---|
| **sdd-\*** (6) | Spec-driven development lifecycle | `tooling/sdd-skills-bundle/` | `sdd-lifecycle`; [sdd-lifecycle-instructions.md](sdd-lifecycle-instructions.md); manual: [sdd-usage-guide.md](sdd-usage-guide.md) |
| **arch-\*** (7) | Architecture workflow | `.cursor/skills/arch-*/` | `arch-lifecycle`; [arch-lifecycle-instructions.md](arch-lifecycle-instructions.md) |
| **sdp-\*** (2) | Resilience-pattern clinic | `.cursor/skills/sdp-*/` | `sdp-lifecycle` |
| **sdd-roles** | Role cards + conveyor kernel | `tooling/sdd-roles/` | Claude: `.claude/agents/`; [sdd-roles-instructions.md](sdd-roles-instructions.md) |
| **diagrams** | C4 IR → D2 → linted SVG | `docs/skills/generating-architecture-diagrams/` | [diagram-skill-instructions.md](diagram-skill-instructions.md) |
| **okf-curator** | Knowledge-plane curation + lint | `.cursor/skills/okf-curator/` | [okf-curator-instructions.md](okf-curator-instructions.md) |
| **ldatm-authoring** | Capability-rehearsal authoring; falls with the LDATm MVP rehearsal | `tooling/ldatm-authoring-skill/` | `ldatm-authoring` |
| **ldatm-\*** (6) | Phase-1 mobile test pipeline | `tooling/ldatm-skills-bundle/` | `ldatm-lifecycle` |
| **eval-\*** (5) | Where the authoring agent fails, and what comes next | `tooling/eval-skills-bundle/` | `eval-lifecycle`; [../../tooling/eval-skills-bundle/README.md](../../tooling/eval-skills-bundle/README.md) |
| **cas-\*** (5) | TypeScript Claude Agent SDK apps: frame, harness, permissions, tests | `tooling/cas-skills-bundle/` | `cas-lifecycle`; [../../tooling/cas-skills-bundle/README.md](../../tooling/cas-skills-bundle/README.md) |

## Workspace machinery

| Tool | Path | Role |
|---|---|---|
| **skill-sync** | `tooling/skill-sync/` | Provision projections and the drift guard |

```bash
python3 tooling/skill-sync/skill_sync.py fix
python3 tooling/skill-sync/skill_sync.py check
```
