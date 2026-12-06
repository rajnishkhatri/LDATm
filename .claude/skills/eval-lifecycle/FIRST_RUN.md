# eval-* family — first run

Run this when no `.eval/binding.toml` is found in the working directory or any
parent folder, whichever eval-* skill was asked for. The binding decides which
traces are read, what a version is, who may sign a judgment, and where every file
goes, so no skill step runs on guessed values: inspect, propose, have the person
confirm each key, then write. If the person stops partway, write nothing.
If a binding exists but `eval_ledger.py` exits 2, do not run this flow: show the
message and fix the key it names with the person. Do not run it either when the
request refers to something only a binding can have (an approved set, notes, a
round, a row of the failure list, a form being served): the person's binding
is in another folder. Ask where it is, and use it with `--binding PATH` (the
router's "The binding", "Elsewhere"). Run this flow only if they say no binding
exists.

Read `binding.schema.md` first: it gives every key's meaning, default, whether it
is required, and the question to ask.

## 1. Inspect the workspace (read-only)

- **Never open an excluded path.** The default patterns are `.env`, `.env.*`,
  `*.env`, `*.token`, `*.pem`, `*.key`, `*.p12`, `id_rsa*`, `id_ed25519*`,
  `*secret*` and `*credential*`. Ask early whether other paths must stay closed (a
  password store, a secrets folder) and treat them the same. Never follow a field
  that names such a path, such as a `credentials.env_path` in a trace file.
- **Find the traces.** Look for a folder of run folders. Propose a `trace_source`
  glob that matches one folder per trace. If the traces are not one folder each
  (one large JSONL file, a database, an observability export), say that the
  skills cannot read that shape yet, and stop.
- **Open two or three finished traces, and one unfinished one if any.** Find:
  the file that appears only when a run finished (`trace.finished_when`); where the
  agent, the model, the commit of the agent's files and the dirty flag are recorded
  (`pin.agent_at`, `pin.model_at`, `pin.commit_at`, `pin.dirty_at`, each as
  `file:json.path`); where the request is (`trace.query_at`); which host fields
  read as outcomes or causes (`trace.tags_at`); and whether every run passes
  through the same stages, with the files each stage writes (`[chain]`).
- **Count before proposing the pin.** Read only the agent, model and commit fields
  across the trace folders, and show how many traces each agent and model has, and which
  commits they record.
- **Find the agent's repository.** Ask, or infer from paths the traces record,
  which Git repository holds the prose and code the agent reads (`agent_repo`).
  Use read-only Git only (such as `git ls-tree` and `git log`); never check out,
  commit or change anything there. Propose `prompt_files` (the prose the agent
  reads: skills, agent notes, always-on rules) and `version_files` (the prompt
  files plus tool code, schemas and config). Every prompt file must also match a
  version-files pattern.
- **Collect the host's words.** Note the words the host already uses with its own
  meaning (a verdict, a status, "test", "pass", "fail") for `[host_terms]`.
- **Check for okf-curator.** Look for `okf_lint.py` under okf-curator's `scripts/`
  in the workspace's `.claude/skills/` or `.cursor/skills/`, in the user's skills
  folder, or at a path the person gives.

## 2. Propose every key, with its evidence

Show one table: each key of `binding.schema.md`, the proposed value, and the
evidence for it (the file and field, and in how many trace folders it was found).
Where nothing was found, ask the key's first-run question instead of guessing.
Write the reserved keys (`trace_export`, `ci_gate`, `monitor_surface`,
`embedding_model`) as `<none>`: they need no question of their own, but they stay
in the table the person confirms, like every other key. Write the three judge keys
(`judge_model`, `judge_runner`, `judge_cost`) as `<none>` too, without asking:
they are asked only when `eval-measure` first needs a judge for a failure. Then
`eval-measure` stops and asks for `judge_model` and `judge_runner` together, says
what each route can pin (an API runs one exact model version at a temperature the
runner sets; this app's subagents run a model named by its alias, at the app's own
temperature, each given only one rendered prompt's text with no path and no
tools), asks for `judge_cost`, and changes the binding only on the person's
confirmation, with a new `# confirmed <date>` line. No judge runs on a guessed
model.

Draft `[chain].fails_when` yourself, one line per stage, from what each stage
writes and how the host records a failure there (for example, "author fails when
no script is written, or the script does not do what the request asks"). Mark the
lines as drafts: they become the binding's definitions only once the person has
confirmed or rewritten each one.

## 3. Confirm key by key

Go through the keys with the person, one at a time or in small related groups,
and record each answer as given. Ask in particular:

- who the readers are, with a short id for each (`labelers = ["human:<id>"]`);
- which agent and exact model to pin, after showing the counts from step 1;
- at which commit of `agent_repo` the pinned version sits;
- each `[chain].fails_when` line;
- the R6 check: if `evidence_home` resolves inside a Git work tree (a `.git` folder
  or file in it or any parent), say so, name the repository root, and ask the person
  to move `evidence_home` or set `evidence_in_git = true`. Notes and labels about an
  agent do not belong in its repository's history by default.

## 4. Write the binding

1. Copy `binding.template.toml` to `.eval/binding.toml` at the workspace root.
   The first line is the `# confirmed <date>` header, `# confirmed <YYYY-MM-DD>`
   with today's date. Fill every confirmed key. If the host is not a fixed chain of
   stages, leave the whole `[chain]` block out.
2. If `agent_repo` is a Git repository, compute the pinned version id:
   `python3 <this skill>/scripts/eval_ledger.py version id --commit <pinned commit>`.
   Show the 12-hex id, and write it into `pin.version` once the person confirms
   it. Until then `pin.version` stays `<none>`. If the script exits 2 because a
   prompt file falls outside `version_files`, fix the patterns with the person and
   run it again.
3. If `agent_repo` is `<none>` or not a repository, say what that means: every
   trace will be uncertain, and `eval-improve` cannot prove a drop on this host.

## 5. Create the homes

When the person has confirmed the binding:

1. Create `authored_home` and `evidence_home`.
2. Create the empty ledger, `<authored_home>/failure-list.md`, exactly as
   `references/ledger.schema.md` (section 1) shows it: no rows, and the two
   report markers.
3. Create the empty version list, `<authored_home>/prompt-versions.md`:

   ````markdown
   ---
   type: reference
   version_list_schema: 1
   title: 'Prompt versions'
   description: 'The labeled version ids of the agent under test: each id, its commits, what changed, and who confirmed it.'
   tags: [llm-eval, versions]
   ---

   # Prompt versions

   One entry per version id that a clean trace or a recount uses. The id is
   computed by `eval_ledger.py version id`; a person gives each entry its label
   and confirms it.

   ```toml
   # [[version]] entries. Format: eval-lifecycle references/ledger.schema.md, section 9
   ```
   ````

4. Where `okf_lint.py` is installed, create three more files, so the owner's lint
   keeps the authored files well-formed with a history:
   - `.eval/okf-binding.toml`:

     ```toml
     [binding]
     lint_gate       = "python3 <path to okf-curator>/scripts/okf_lint.py --binding .eval/okf-binding.toml --root ."
     docs_home       = "eval/"
     evidence_home   = "eval/evidence/"
     knowledge_globs = ["eval/*.md"]

     [lint]
     declared_bundles  = ["eval"]
     evidence_segments = ["evidence"]
     reserved          = ["index.md", "log.md", "README.md"]
     ```

     Use the workspace-relative forms of `authored_home` and `evidence_home` (the
     lint refuses absolute paths), and make `evidence_segments` the folder name of
     `evidence_home`, so that sets and notes are skipped. The `lint_gate` command
     runs from the workspace root. If `authored_home` sits outside the workspace,
     the lint cannot cover it: ask the person to move `authored_home` inside the
     workspace, and create these files once it is there.
   - `<authored_home>/index.md`, the bundle catalog:

     ```markdown
     # Eval workspace — bundle index

     OKF bundle of the eval-* skills' authored files. Each entry is a typed Concept. Evidence (sets, notes, labels, recounts) lives under `evidence/` and is not part of the bundle.

     - [Failure list](failure-list.md) — The failure list, which is also the ledger: one row per failure with its state, class, owner and history.
     - [Prompt versions](prompt-versions.md) — The labeled version ids of the agent under test, with their commits and what changed.
     ```

   - `<authored_home>/log.md`, the newest-first history:

     ```markdown
     ---
     type: log
     title: 'Eval workspace — bundle log'
     ---

     # Eval workspace — bundle log

     Chronological history, newest first (ISO-8601).

     - <YYYY-MM-DD> — Added reference — Prompt versions: empty version list, created by the eval-lifecycle first run.
     - <YYYY-MM-DD> — Added failure taxonomy — Failure list: empty ledger, created by the eval-lifecycle first run.
     ```

5. Fill the ledger's generated table and check everything:
   - `python3 <this skill>/scripts/eval_ledger.py report --write`
   - `python3 <this skill>/scripts/eval_ledger.py check`: it must exit 0. A WARN
     about evidence in Git means the R6 question in step 3 was skipped.
   - where `.eval/okf-binding.toml` exists: its `lint_gate` command, run from the
     workspace root, must exit 0.

## 6. List the pinned version

A clean trace counts only once its version id is in the list. Draft the entry for
`pin.version`: its id, the commits seen with it, `previous = ""`, and one line on
what it is (drafted from `eval_ledger.py version diff` against an earlier commit
when one is known), with `drafted_by = "model:<your model id>"`. The person gives
the label and confirms it (`confirmed_by = "human:<id>"`). Until they do, `check`
fails on the entry; the step is done once they confirm. Add a `log.md` line for
the change, then run `check` and the OKF lint again.

## 7. Hand over

Tell the person what was written and where, then name the next step:
`eval-analyze` traces mode, to build the first set from the traces.

Sibling skills carry no binding files of their own. If `eval-analyze`,
`eval-improve`, `eval-align` or `eval-measure` is asked for in a workspace with no
binding, run this flow before any of their steps.
