# LDATm

LDATm (LLM Driven Automation Testing for mobile) is the design workspace for the mobile-test-automation programme: research, ADRs, specs, plans, and workflow skills.

Open this folder as the Cursor or Claude workspace root.

## Workflow skills

Provisioned for Cursor (`.cursor/skills/`) and Claude (`.claude/skills/`, `.claude/agents/`).

| Family | Use |
|---|---|
| sdd-* | Spec-driven development lifecycle |
| arch-* | Architecture workflow |
| okf-curator | Knowledge-plane curation |
| sdp-* | Resilience-pattern clinic |
| sdd-roles | Claude role cards (nine agents) plus the kernel card |
| generating-architecture-diagrams | C4 diagrams (IR → D2 → lint) |

Regenerate projections from sources:

```bash
python3 tooling/skill-sync/skill_sync.py fix
python3 tooling/skill-sync/skill_sync.py check
```

Do not mount `tooling/sdd-roles/kernel/corpus/catalog-projections/claude-code/hooks/hooks.json` into `.claude/settings.json`.

Human setup: `docs/SETUP.md`.

## Status of record

ADR 0018 is Proposed. The spine spec is signed off. ADRs 0001–0010 and 0012–0015 are Accepted. ADRs 0011, 0016, and 0017 are Proposed. ADRs 0019 and 0020 are Proposed and take effect only if ADR 0018 gate 2 selects that shape. The Python draft spec `docs/sdd/specs/o7-python-vision-pipeline.spec.md` is on hold. Ledger: `docs/sdd/PROPOSED-RETIREMENT-LEDGER.md`.

Do not start the ADR 0018 spike, and do not send an application screenshot, UI tree, or log to a model, until the owner has authorised the spike and answered ADR 0018 input Q4.
