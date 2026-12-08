# cas skills — install and binding for LDATm

Use this after the `cas-*` skills are in the LDATm workspace. It covers two steps: putting the same skills on Cursor and Claude Code, then binding them to this workspace.

The skills build TypeScript apps on `@anthropic-ai/claude-agent-sdk`. They do not replace `ldatm-lifecycle` (the pipeline), `sdd-lifecycle` (a code change), or `eval-lifecycle` (transcripts, failure lists, rubrics, and judges).

Copied 2026-12-07 from the Agent SDK demos repository's `.claude/skills/cas-*`. Edit a skill here, then re-provision. Do not edit only `.cursor/skills/` or only `.claude/skills/`.

## 1. What is installed

Five skills. `cas-ship` and `cas-upgrade` are not built, so they are not in the bundle. The router names them as planned.

| Skill | What you ask it for |
|---|---|
| `cas-lifecycle` | Which skill runs next, and where a failed check goes back to |
| `cas-frame` | Whether this is an agent, and the brief (product, topology, loop, budgets) |
| `cas-build` | The harness: options, tools, subagents, streaming, sessions |
| `cas-guard` | What the agent may do without asking |
| `cas-eval` | Tests and seed-task runs for an Agent SDK app |

`_cas/` holds the binding masters (`binding.schema.md`, `binding.template.toml`, `FIRST_RUN.md`, `binding.reference.toml`). It is not a skill and skill-sync does not project it. `binding.reference.toml` is the demos repository's values. Do not copy it into this workspace.

Canonical source: `tooling/cas-skills-bundle/`.

## 2. Install on Cursor and Claude Code

From the LDATm workspace root:

```bash
python3 tooling/skill-sync/skill_sync.py fix
python3 tooling/skill-sync/skill_sync.py check
```

`fix` mirrors every family in the manifest, not only `cas`. It writes the bundle's skill files and deletes anything in those projections that is not in the bundle. `check` prints one `OK` line per family that matches. The cas line looks like:

```text
OK cas (<n> file-pairs / 2 projections)
```

Exit 0 means no family drifted. A `DRIFT` line exits 2.

| Surface | Folder | Who loads it |
|---|---|---|
| Cursor | `.cursor/skills/cas-*` | Cursor |
| Claude Code | `.claude/skills/cas-*` | Claude Code |

The two projections are copies of the five skill directories. Skills register at session start. After `fix`, open a new session before relying on the catalog.

## 3. Routing pointer

Claude Code's built-in `claude-api` skill takes prompts that name Claude or `@anthropic-ai` unless the project's `CLAUDE.md` says to use `cas-*` first. This workspace's `CLAUDE.md` has that pointer. Keep it. The skill list and the last two lines match the install runbook; the opening sentence is scoped to Agent SDK work in this design repo.

## 4. Bind the workspace

Installing the skills does not write `.cas/binding.toml`. No skill states SDK option names, defaults, or version gates until that file exists and you have confirmed every key. The file belongs at the workspace root, next to `.sdd/`, `.arch/`, `.okf/`, and `.eval/`.

Open the LDATm design folder as the workspace root. In a new session, load `cas-lifecycle`. The skill follows `FIRST_RUN.md`: it inspects, proposes each key with the file it found it in, and writes the binding only after you confirm. If you stop partway, it writes nothing.

The blank form is `cas-lifecycle/binding.template.toml`. Every key is explained in `cas-lifecycle/binding.schema.md`.

Inspection of this workspace on 2026-12-07, for that proposal:

- No `typescript.md` anywhere, so `sdk_docs_mirror` is `<none>`. `docs/agent-sdk/` is a separate digest and is not the mirror. Until a mirror exists, the skills still route and still refuse to state SDK facts from memory. The refresh steps are in `FIRST_RUN.md`.
- `sdk_docs_index_url` stays `https://code.claude.com/docs/llms.txt`. `mirror_max_age_days` stays `30`.
- No application `package.json` depends on `@anthropic-ai/claude-agent-sdk`. The only matches are eval fixtures under `tooling/cas-skills-bundle/cas-guard/evals/**/files/`. Those are not apps. `app_roots` and `pilot_apps` stay empty, and `typecheck_cmd` and `eval_test_cmd` stay unset.
- `brief_home` follows `.sdd/binding.toml`: `spec_home` is `docs/sdd/specs/`.
- `sdd-lifecycle/SKILL.md` and `eval-lifecycle/SKILL.md` are both in `.claude/skills/` (and in `.cursor/skills/`). `sdd_skills` and `eval_skills` are `.claude/skills`.

## 5. After the binding

`cas-lifecycle` says what is next. With no SDK app in this repo, that is `cas-frame` when you start one.

When a mirror and a confirmed `.cas/binding.toml` both exist, the structural checker is:

```bash
node .claude/skills/cas-lifecycle/scripts/cas_check.mjs --skills-root .claude/skills --mirror <sdk_docs_mirror> --bundle tooling/cas-skills-bundle/_cas --binding .cas/binding.toml --cursor-root .cursor/skills
```

Without a mirror the checker exits 2. Do not point it at `_cas/binding.reference.toml`.
