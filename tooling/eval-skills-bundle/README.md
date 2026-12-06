# Eval skills — install and binding for LDATm

Use this after the eval skills are in the LDATm workspace. It covers two steps: putting the same skills on Cursor and Claude Code, then binding them to this workspace so they can read LDATm run folders.

The skills judge the authoring agent's runs. They do not replace `ldatm-lifecycle` (the pipeline) or `sdd-lifecycle` (a code change).

## 1. What is installed

Five skills. `eval-ship` and `eval-review` are not built, so they are not in the bundle.

| Skill | What you ask it for |
|---|---|
| `eval-lifecycle` | Where the agent fails, and what comes next |
| `eval-analyze` | Get the traces, read and note, build and sort the failure list |
| `eval-improve` | Fix a vague instruction or a missing tool, then rerun and recount |
| `eval-align` | Agree a written rubric for one failure, with one expert's labels |
| `eval-measure` | Turn that rubric into a code check or a judge, and measure how far to trust it |

Canonical source: `tooling/eval-skills-bundle/`. Edit a skill there, then re-provision. Do not edit only `.cursor/skills/` or only `.claude/skills/`.

## 2. Install on Cursor and Claude Code

From the LDATm workspace root:

```bash
python3 tooling/skill-sync/skill_sync.py fix
python3 tooling/skill-sync/skill_sync.py check
```

`fix` mirrors the bundle onto both surfaces: it writes the bundle's files and deletes anything in those projections that is not in the bundle. `check` prints one `OK` line per family that matches. The eval line looks like:

```text
OK eval (<n> file-pairs / 2 projections)
```

Exit 0 means no family drifted. A `DRIFT` line exits 2. A `SHADOW <name>` line is advisory and does not change the exit code. The checker looks for that name only under `~/.claude/skills/`, and only against skill names projected under `.claude/skills/`. A same-named directory there shadows the Claude Code project skill. Move that user-scope copy aside. The checker does not read `~/.cursor/skills/`.

The summary line counts every family in `tooling/skill-sync/manifest.toml`. With this manifest, no drift, and no shadow, the line is:

```text
SUMMARY: 10 families, 0 drifted, 0 shadow -> exit 0
```

A shadow keeps exit 0 and changes the shadow count in that line.

| Surface | Folder | Who loads it |
|---|---|---|
| Cursor | `.cursor/skills/eval-*` | Cursor |
| Claude Code | `.claude/skills/eval-*` | Claude Code |

The two projections are copies of the bundle. When `check` is green they match it. Scripts in `eval-analyze` and `eval-measure` find `eval-lifecycle` as a sibling folder, so both surfaces need the whole family side by side. Skills register at session start. After `fix`, open a new session before relying on the catalog. A skill added during an open session may stay undiscovered until then.

## 3. Bind the workspace

Installing the skills does not write `.eval/binding.toml`. No skill reads a trace until that file exists and you have confirmed every key. The file belongs at the workspace root, next to this repo's other bindings (`.sdd/`, `.arch/`, `.okf/`).

Open the LDATm design folder as the Cursor or Claude Code workspace root. In a new session, load `eval-lifecycle` and ask it to run the first run (`FIRST_RUN.md` in the `eval-lifecycle` skill). The skill inspects the workspace, proposes each key with the file it found it in, and writes the binding only after you confirm. If you stop partway, it writes nothing.

The blank form is `eval-lifecycle/binding.template.toml`. Every key is explained in `eval-lifecycle/binding.schema.md`. Do not copy the template in by hand and fill it from memory. A malformed `file:json.path` makes `eval_ledger.py check` exit 2, and the message names the key.

You will be asked, in particular:

- where the run folders are (`trace_source`), one folder per run
- which file means a run finished (`trace.finished_when`)
- where a run records the agent, the model, the commit, and the dirty flag (`pin.*_at`, each as `file:json.path`)
- where the request text is (`trace.query_at`)
- which Git repository holds the prose and tool code the agent reads (`agent_repo`), and which of those files count as the prompt and as the version
- who may sign a note or a label (`labelers`, each `human:<id>`)
- where the failure list lives (`authored_home`) and where notes and labels live (`evidence_home`)
- the stage chain, if every run walks the same stages

LDATm's reading form knows this host when you pass `--profile ldatm`. The load check requires `[chain].stages` to include `intake`, `author`, and `replay`. The profile's error text also lists `resolve` and `report`. The form reads `intake.json`, `preflight.json` when that file is present, `navigation-trace.json`, `author-meta.json`, the authored script, `replay-log.jsonl`, and `verdict.json`. A binding whose chain fails that load check uses `--profile generic`. The profile leaves `credentials.env_path` unread.

On this host the words `test`, `pass`, `fail`, and `verdict` already belong to the pipeline. The first run records them under `[host_terms]`. A reader label is a separate judgment from the pipeline verdict.

These keys are written as `<none>` at the first run, without a question:

- `trace_export`, `embedding_model`, `ci_gate`, `monitor_surface` (later waves)
- `judge_model`, `judge_runner`, `judge_cost` (asked later, the first time `eval-measure` needs a judge)

The first run then creates the homes. It writes `<authored_home>/failure-list.md` (an empty ledger) and `<authored_home>/prompt-versions.md` (an empty version list). When okf-curator is installed it also writes `.eval/okf-binding.toml`, `<authored_home>/index.md`, and `<authored_home>/log.md`.

The blank template's `evidence_home` is `eval/evidence`, inside this repository. Keep `evidence_home` outside any Git work tree. If it sits inside one, `check` warns and still exits 0. Move the folder, or set `evidence_in_git = true` if you intend the notes to be committed.

After those homes exist, from the workspace root:

```bash
python3 tooling/eval-skills-bundle/eval-lifecycle/scripts/eval_ledger.py check
```

The same script is at `.claude/skills/eval-lifecycle/scripts/eval_ledger.py` and at `.cursor/skills/eval-lifecycle/scripts/eval_ledger.py`. Any of the three is valid once skill-sync `check` is green. The script resolves `.eval/binding.toml` by walking up from the working directory, so the chat's workspace root must be this repo (or a folder inside it).

Exit 2 means the binding is missing or malformed. The message names the key. A `file:json.path` value of the wrong shape is this exit. A path that names a file a run folder does not contain is not checked here.

Exit 1 means a rule failed. A missing `failure-list.md` or `prompt-versions.md` is this exit, so the command fails when the binding exists and the first run has not created those files yet. An empty ledger that is present, with an empty version list, does not by itself fail.

Exit 0 means no rule failed. A `WARN` line is still exit 0; read it. `pin.version` left as `<none>`, and evidence inside a Git work tree, are warnings.

## 4. After the binding

`eval-lifecycle` says what is next. The usual start on a new host is:

1. `eval-analyze`, traces mode: build a set from the run folders and audit what they record. You approve the set.
2. `eval-analyze`, open coding: you read each trace and write the reader label. The reading form is built with `--profile ldatm`.
3. `eval-analyze`, axial coding: group those notes into the failure list and sort each row.

A specification row then goes to `eval-improve`. A generalization row goes to `eval-align`, then `eval-measure`. New pipeline runs start only after you say yes, and only after the skill has stated how many runs and what they cost.
