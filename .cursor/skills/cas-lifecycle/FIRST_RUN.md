# First run in a new workspace: bind the cas-* skills

The `cas-*` skills (`cas-lifecycle`, `cas-frame`, `cas-build`, `cas-guard`,
`cas-eval`, and the planned `cas-ship`, `cas-upgrade`) help build TypeScript apps
on `@anthropic-ai/claude-agent-sdk`. Their bodies use `{{placeholder}}` tokens
instead of any one repo's paths or commands. Before they run here, those
tokens need this workspace's values: the **binding**.

## Resolution order

1. **`.cas/binding.toml`** at the repo root. If it exists and has no `<fill>`
   values, use it and skip the rest of this file.
2. **Otherwise, run the first-run flow below.** The skills don't fall back to
   any other binding file.

## First-run flow: inspect, propose, confirm, persist

Until the human confirms a binding, **do not run any typecheck, test, build or
app command**, and never run a guessed command. Reading files is fine.

1. **Inspect** the workspace for each key:
   - `sdk_docs_mirror`: a directory with a `typescript.md` whose frontmatter has
     `source:` pointing at the Agent SDK docs and a `retrieved:` date
     (`grep -rl "^source: .*agent-sdk" --include=typescript.md .`). If none
     exists, propose `<none>` and explain the mirror refresh below.
   - `sdk_docs_index_url`: default `https://code.claude.com/docs/llms.txt`.
   - `mirror_max_age_days`: default `30`.
   - `app_roots`: directories whose `package.json` lists
     `@anthropic-ai/claude-agent-sdk` (skip `node_modules`). A directory with
     only `pyproject.toml` or `claude_agent_sdk` is Python and out of scope.
   - `typecheck_cmd`: a `typecheck` script in each app's `package.json`, else
     `{app}/node_modules/.bin/tsc --noEmit -p {app}` when the app has a
     `tsconfig.json`. If an app has neither, say so; don't invent one.
   - `pilot_apps`: one or two of `app_roots`, smallest first, ideally one CLI
     app and one app with a UI.
   - `brief_home`: the SDD binding's `spec_home` (`.sdd/binding.toml`) if it
     exists, else `docs/plan/`, else ask.
   - `sdd_skills`: the directory that contains `sdd-lifecycle/SKILL.md`
     (`.claude/skills`, `.cursor/skills`, `~/.claude/skills`), else `<none>`.
   - `eval_skills`: the directory that contains `eval-lifecycle/SKILL.md`
     (`.claude/skills`, `.cursor/skills`, `~/.claude/skills`), else `<none>`.
   - `eval_test_cmd`: a `test` script in an app's `package.json` that runs
     `node --test` or `tsx --test`, else
     `{app}/node_modules/.bin/tsx --test '{app}/tests/**/*.test.ts'` when the
     app has `tsx` installed. If neither, say so; don't invent one. If the
     app has inline seams (tests will fake the SDK module) and
     `node --help | grep module-mocks` finds the flag, propose the command
     with `--experimental-test-module-mocks` and show that evidence.
2. **Propose** a filled `binding.toml`: every key with its detected value or
   `<none>`, shown to the human in full, with the evidence for each value.
3. **Confirm.** The human edits or approves. When the evidence is ambiguous
   (two candidate mirrors, two typecheck scripts), list the candidates and
   ask; don't pick silently.
4. **Persist** exactly what was confirmed to `.cas/binding.toml`. Later runs
   start at step 1 of the resolution order.

## When the mirror is missing or stale

- **Missing** (`sdk_docs_mirror` is `<none>`, or the directory has no
  `typescript.md`): say that SDK facts can't be verified in this workspace.
  Don't state option names, defaults or version gates from memory. Offer the
  refresh procedure below, then continue only with work that needs no SDK
  facts.
- **Stale** (the newest `retrieved` date is more than `mirror_max_age_days`
  old): warn once per invocation, name the date, and continue. The SDK ships
  often, so defaults and version gates may have moved.

### Mirror refresh procedure

1. Read `sdk_docs_index_url` and list the pages in its "Agent SDK" section.
   TypeScript scope: skip the Python reference.
2. Download each page's `.md` URL into a **new, empty scratch directory**.
   Never download straight into the mirror.
3. Diff the new bodies against the current mirror, ignoring frontmatter, to
   see what changed upstream.
4. Copy the pages into the mirror with a frontmatter block that records
   `source:` (the page URL) and `retrieved:` (today's date, `YYYY-MM-DD`).
   Below the frontmatter, keep each body byte-identical to upstream.
5. Run `cas_check.mjs` (from `cas-lifecycle`) to find skill citations whose
   headings moved, and `cas_ap_check.mjs` (from `cas-build`) to find rules
   whose source phrase changed (it reports them as STALE).

## Graceful degradation

| Key is `<none>` | What the skills do instead |
|---|---|
| `sdk_docs_mirror` | State that SDK facts can't be verified; offer the refresh; no option names from memory |
| `typecheck_cmd` | Report "typecheck not configured" instead of a pass; never claim the work is complete on that basis |
| `pilot_apps` | Skip behavior scenarios; say so |
| `brief_home` | Ask where to write the brief |
| `sdd_skills` | The router runs its minimal built-in flow (brief, build, typecheck plus anti-pattern check) and mentions once that installing `sdd-*` adds spec, review and converge gates |
| `eval_skills` | `cas-eval` delivers its test tier and code-graded runs, says once that error analysis, rubrics and judges need the `eval-*` family, and lists the cases left unowned |
| `eval_test_cmd` | `cas-eval` writes the tests but reports "tier not run: no test command configured"; never a pass |

## Files next to this one

- `binding.schema.md`: the 10-key vocabulary and fill-prompts (the contract).
- `binding.template.toml`: copy to `.cas/binding.toml` and fill in, or let the
  first-run flow fill it.
