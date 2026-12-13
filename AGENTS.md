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
| eval-* | Where the authoring agent fails, and the next step for each failure |
| cas-* | TypeScript apps on the Claude Agent SDK. Start at `cas-lifecycle`. The routing paragraph is in `CLAUDE.md` |
| ldatm-authoring | Capability-rehearsal authoring; falls with the LDATm MVP rehearsal |
| ldatm-view | Rebuild and open the local page of Author app runs: timeline, cost, tool calls and Python helpers |
| ldatm-* | Phase-1 mobile test-automation pipeline (OSS subjects, internal-browser Glance HITL) |

Regenerate projections from sources:

```bash
python3 tooling/skill-sync/skill_sync.py fix
python3 tooling/skill-sync/skill_sync.py check
```

Do not mount `tooling/sdd-roles/kernel/corpus/catalog-projections/claude-code/hooks/hooks.json` into `.claude/settings.json`.

Human setup: `docs/SETUP.md`.

## Terminology

Prose in this workspace uses LDATm wording. New artifacts adopt these terms; era codenames (o1–o7, "the spine", shapes A–E) appear only when citing the records that define them. This is a wording convention only — no status change: everything under "Status of record" keeps its recorded standing (ADR 0018 compliance rule G1).

- **LDATm** — the programme name; prefer it in prose over "the mobile-test-automation programme". The `mobile-test-automation` slug stays in file paths, bindings and the ADR home until a rename is recorded.
- **LDATm MVP** / **capability rehearsal** — the pre–gate-1 proof on open-source subjects (`docs/research/mobile-test-automation-mvp-locator-vision-brainstorm.md`). Not "the spike": the spike remains ADR 0018's chartered bank-app experiments E1–E8.
- **Authoring arm** — skill-prose-driven test authoring, portable across Claude and Cursor coding agents.
- **Locator ladder** — the id → text → structural → offset+under-tap resolution order at replay.
- **Vision tiers** — ADR 0019's OCR and icon tiers, the deterministic local fallback for blind controls.
- **Subjects workspace** — `~/Documents/LDATm-subjects/` (outside this repository, no Git remote; ADR 0018 G3).

## Status of record

ADR 0018 is Proposed (revision 3, 2026-11-14, pre–gate 1). The spine spec is signed off. ADRs 0001–0010 and 0012–0015 are Accepted. ADRs 0011, 0016, and 0017 are Proposed. ADRs 0019 and 0020 are Proposed registered candidates — ADR 0019 for experiment E6, ADR 0020 for the Appium arm of experiment E4; they are not evidence, build nothing, and fall with ADR 0018 (marked "not pursued" if it is rejected or lapses). ADR 0021 is Accepted (2026-12-08): the Author stage may run in a local TypeScript Agent SDK app beside the skill path, and LDATm MVP tooling on allowlisted open-source subjects may call models outside ADR 0001's Invoke Models seam. It is not ADR 0018 spike evidence. The Python draft spec `docs/sdd/specs/o7-python-vision-pipeline.spec.md` is on hold. Ledger: `docs/sdd/PROPOSED-RETIREMENT-LEDGER.md`.

Do not start the ADR 0018 spike, and do not send any manual-test text, screenshot, UI tree, log, or authored flow of the app to a model or coding agent, until the owner has authorised the spike (gate 1) and answered ADR 0018 input Q4 with a named approver. Q1, Q4 and Q8 are now asked at gate 1 (Q4's answer is still required only before experiments E4, E5 and E8). No bank name, app name, environment name, person's name, or list of switched-off app protections is written into this repository; those live in the location the owner names at gate 1.
