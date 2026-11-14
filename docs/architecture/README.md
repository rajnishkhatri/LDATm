# Architecture artifacts — LDATm

Stage artifacts produced by the `arch-*` skill family for
**mobile-test-automation**, kept in this published `docs/` tree.

## Layout

The folder structure mirrors the arch binding homes. The per-target root in
`.arch/binding.toml` is:

```toml
[roots]
mobile-test-automation = "docs/architecture/"
```

| Binding key | Path here | Stage |
|---|---|---|
| `worksheet_home` | `worksheets/mobile-test-automation/` | 1 (characteristics), 3 (style decision) |
| `component_home` | `components/mobile-test-automation/` | 2 (logical components), 6 (diagram set) |
| `adr_home` | `adrs/application/mobile-test-automation/` | 4 (ADRs) |
| `risk_home` | `risk/mobile-test-automation/` | 5 (risk report) |

Presentations live under `presentations/mobile-test-automation/`. The o7
explainers live under `explainers/`.

## OKF shape

This directory is the declared OKF bundle. The catalog is [index.md](index.md).
The history is [log.md](log.md). Conventions are in
[../CONVENTIONS.md](../CONVENTIONS.md).

```bash
python .cursor/skills/okf-curator/scripts/okf_lint.py
```

Every new stage artifact needs `type` frontmatter (`type: architecture`, plus
`title`, `description`, `tags`) or the gate warns.

Upstream research for this target lives in `docs/research/`.
