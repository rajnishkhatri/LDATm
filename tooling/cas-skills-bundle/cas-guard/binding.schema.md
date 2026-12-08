# cas-* workspace-binding schema

> The **contract** that makes the `cas-*` skills (Claude Agent SDK, TypeScript)
> portable. Skill bodies use `{{placeholder}}` tokens instead of one repo's
> paths or commands. A per-workspace binding resolves them at run time. This
> file is the single source of that vocabulary: each key, what it abstracts,
> the home workspace's reference value, and the question a new workspace
> answers on first run.
>
> Every `cas-*` skill carries a byte-identical copy of this file, so each skill
> works on its own. The master copy lives in the install bundle under `_cas/`.

## Resolution order (how a skill fills these at run time)

1. `.cas/binding.toml` at the workspace root (written only after a human
   confirmed it), when it has no `<fill>` values.
2. Otherwise, run the **first-run flow** in [FIRST_RUN.md](FIRST_RUN.md):
   inspect, propose, confirm, persist. Never run a typecheck, test or app
   command that was guessed and not confirmed.

The skills read nothing else. The bundle's `_cas/binding.reference.toml` holds
the home workspace's own values: a worked example for the first-run flow, and
the fallback the home workspace's own verification scripts use when no
`.cas/binding.toml` exists. A skill never falls back to it.

A value of `<none>` means the workspace has no analog. The skill skips the
step that needs it and says so, instead of inventing a path or command.

## The vocabulary (10 keys)

| Key (`{{placeholder}}`) | Abstracts | This-workspace reference value | First-run fill-prompt |
|---|---|---|---|
| `sdk_docs_mirror` | The directory of verbatim upstream Agent SDK doc pages, each with `source` and `retrieved` frontmatter. The only authority for SDK facts. | `docs/reference/agent-sdk` | "Which directory holds the verbatim Agent SDK doc pages, with `source` and `retrieved` frontmatter?" |
| `sdk_docs_index_url` | The upstream docs index that a mirror refresh downloads from. | `https://code.claude.com/docs/llms.txt` | "Which docs index should a mirror refresh read?" |
| `mirror_max_age_days` | How many days after the newest `retrieved` date the skills warn that the mirror may be stale. | `30` | "After how many days should the skills warn that the mirror is stale?" |
| `app_roots` | The TypeScript app directories in scope that depend on `@anthropic-ai/claude-agent-sdk`. | `["ask-user-question-previews", "email-agent", "excel-demo", "hello-world", "hello-world-v2", "resume-generator", "simple-chatapp"]` | "Which directories are TypeScript apps that use `@anthropic-ai/claude-agent-sdk`?" |
| `typecheck_cmd` | The command that typechecks one app. `{app}` is replaced with the app root. | `{app}/node_modules/.bin/tsc --noEmit -p {app}` | "What command typechecks one app? Use `{app}` for its root." |
| `pilot_apps` | Apps that behavior scenarios run against, as disposable copies, primary first. | `["hello-world", "simple-chatapp"]` | "Which apps should the behavior scenarios run against (as disposable copies)?" |
| `brief_home` | Where `cas-frame` writes agent briefs. Defaults to the SDD `spec_home` when one exists. | `docs/plan/` | "Where should agent briefs be written? The default is your SDD spec home." |
| `sdd_skills` | Where the `sdd-*` process skills are installed, or `<none>`. With `<none>` the router runs its minimal built-in flow. | `.claude/skills` | "Where are the `sdd-*` skills installed? Use `<none>` if they aren't." |
| `eval_skills` | Where the `eval-*` skills are installed, or `<none>`. With `<none>`, `cas-eval` still delivers its test tier and code-graded runs, and names what needs `eval-*`. | `.claude/skills` | "Where are the `eval-*` skills installed? Use `<none>` if they aren't." |
| `eval_test_cmd` | The command that runs one app's deterministic tier (`node:test` files). `{app}` is replaced with the app root. | `{app}/node_modules/.bin/tsx --experimental-test-module-mocks --test '{app}/tests/**/*.test.ts'` | "What command runs one app's `node:test` files? Use `{app}` for its root." |

## Rules for adding a key

A new stage skill (`cas-guard`, `cas-eval`, `cas-ship`, `cas-upgrade`) may add
keys. Each added key needs a row here with a fill-prompt and a reference value,
a line in `binding.template.toml`, and an inspect marker in `FIRST_RUN.md`.
Then copy the three files into every `cas-*` skill again; the structural
checker fails until the copies match.

## Values that must never appear in skill bodies

The values of `sdk_docs_mirror` and of each `app_roots` entry exist only in one
workspace. Skill bodies and reference files refer to them only through
`{{sdk_docs_mirror}}` and `{{app_roots}}`. The structural checker enforces this.
