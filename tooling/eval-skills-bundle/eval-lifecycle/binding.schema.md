# `.eval/binding.toml` schema

One binding for the whole eval-* family, kept by this router. `eval-analyze`,
`eval-improve`, `eval-align` and `eval-measure` resolve through it and carry no
binding files of their own.

## How the binding resolves

1. `eval_ledger.py` takes `--binding PATH` first. Without it, the script and every
   skill look for `.eval/binding.toml` in the working directory, then in each
   parent folder.
2. The folder that holds `.eval/` is the **workspace**. A relative path in the
   binding resolves against it.
3. If no binding is found, the router runs the first-run flow in `FIRST_RUN.md`:
   inspect the workspace, propose every key below, have the person confirm each
   key, and write the file with a `# confirmed <date>` header. No skill step runs
   on guessed values, because every count and every guard depends on these keys.
   The exception is a request that refers to something only a binding can have,
   such as an approved set or a row of the failure list. The binding is then in
   another folder: the skill asks the person where, passes it as
   `--binding PATH` (step 1), and writes no second binding.

The binding is a flat `[binding]` table plus four small tables: `[pin]`,
`[trace]`, `[chain]` and `[host_terms]`. In the table below, a bare name such as
`agent_repo` is a key of `[binding]`, and a dotted name such as `pin.agent` is the
key `agent` of the table `[pin]`. `binding.template.toml` lists every key.

## Rules that apply to several keys

- **`<none>` switches a seam off.** The steps that depend on that key are skipped,
  and the skill says which step it skipped and why.
- **Reserved keys.** `trace_export`, `ci_gate`, `monitor_surface` and
  `embedding_model` belong to later waves. They are accepted as `<none>` or left
  out, and no wave-2a skill reads them.
- **The judge keys (wave 2a).** `judge_model`, `judge_runner` and `judge_cost`
  are live. The first run writes all three as `<none>` without asking, and
  `eval-measure` asks for them the first time a failure needs a judge. A
  `kind = "judge"` check makes `eval_ledger.py check` fail while `judge_model` or
  `judge_runner` is `<none>`, and no judge runs on a guessed model. The binding
  changes only on the person's confirmation, with a new `# confirmed <date>`
  line.
- **The two routes to a judge, and what each can pin.**
  - **A command the owner runs** (an API route): it runs one exact model
    version, at a temperature the runner sets. The owner runs the command over a
    run's `prompts/` folder, and it writes the run's `answers/` folder, so no
    agent process holds an API key.
  - **`subagents`**: this app's subagents run a model named by its alias, at the
    app's own temperature, so a run records `temperature = "unset"`. Each judge
    subagent gets only one rendered prompt's text, with no workspace path and no
    tools, so it cannot read the labels, the rubric's examples or other traces;
    the run records `isolation = "prompt-only"`. Where this app cannot start such
    a subagent, the subagents route is not available for a judge.
- **`file:json.path`.** Every `*_at` value names a file inside the trace folder
  and a dotted path into its JSON, such as `verdict.json:provenance.agent`. A
  value of any other shape makes `eval_ledger.py` exit 2, naming the file and the
  key. `pin.commit_at` and `pin.dirty_at` may also be `<none>`.
- **`agent_repo = <none>` makes every trace uncertain.** With no Git repository
  there is no version id, so no trace is clean, no group can be a before or an
  after, and `eval-improve` says it cannot prove a drop on this host. The same
  holds when `agent_repo` is not a Git repository, or when `pin.commit_at` or
  `pin.dirty_at` is `<none>`.
- **Evidence stays out of Git (R6).** `evidence_home` should sit outside any Git
  work tree, because notes and labels about a public repository's agent do not
  belong in that repository's history. If it resolves inside one and
  `evidence_in_git` is not `true`, `eval_ledger.py check` prints a WARN naming the
  repository root. The router shows that warning before its first write in a
  session and asks the person to move `evidence_home` or set
  `evidence_in_git = true`.
- **Scope of the version files.** Every file matched by `prompt_files` must also
  be matched by a `version_files` pattern. A prompt file outside the version scope
  could change without changing the version id. `eval_ledger.py version` exits 2,
  naming the file, when this does not hold.
- **Patterns.** `prompt_files`, `version_files` and `trace.exclude` are matched
  case-sensitively with Python's `fnmatch`, where `*` also matches `/`.
  `prompt_files` and `version_files` are relative to `agent_repo`.

## Keys

| Key | Meaning | Default | Required | First-run question |
|---|---|---|---|---|
| `methodology_source` | Where the eval book is on disk, so a cited section can be opened. Skills cite it by section name only. | `<none>` | no | Is the eval book on this machine? If so, where? |
| `agent_under_test` | One line saying what a reader judges on each trace: which agent, doing what. It heads every trace that open coding shows. | none: the person writes it | yes | In one line, what does a reader judge on each trace: which agent, doing what? |
| `agent_shape` | One or more of `single`, `chat`, `retrieval`, `tools`, `multimodal`. It selects the overlays; wave 1 builds only the stage-chain part of the tools overlay. | `["tools"]` | yes | Which of these describe the agent: a single call, a chat, a lookup (retrieval), tool calls or a chain of steps, images or documents? |
| `trace_source` | A glob that matches one folder per trace. A trace's id is its folder name. The built waves read no other shape. | none: the person gives it | yes | Where are the traces? Give a pattern that matches one folder per run. |
| `trace_export` | A command that writes canonical JSONL. Reserved for a later wave. | `<none>` | no (reserved) | Not asked in wave 2a; written as `<none>`. |
| `agent_runner` | How new runs happen: a command, or a manual step a person takes. A skill never starts it without the person's yes. | none: the person describes it (`<none>` if no new runs can be made) | yes; `<none>` allowed | How are new runs made, and who approves them? |
| `runner_cost` | The cost or time limit per run, as the host states it. A skill states it before proposing runs. | `<none>` | no | What does one run cost in time or money, as the host states it? |
| `agent_repo` | The Git repository that holds the files the agent reads. `version id` and `version diff` run only `git ls-tree` and `git diff` there. `<none>` makes every trace uncertain. | `<none>` | yes; `<none>` allowed | Which Git repository holds the agent's prompts, tools and config? |
| `prompt_files` | Patterns, relative to `agent_repo`, for the prose the agent reads. `eval-improve` may edit only these files. | `[]` | yes when `agent_repo` is a repository; at least one pattern | Which files are the prose the agent reads: skills, agent notes, always-on rules? |
| `version_files` | Patterns for every file whose change makes two runs not comparable: `prompt_files` plus tool code, schemas and config. The version id is computed over these files. | `[]` | yes when `agent_repo` is a repository; at least one pattern | Which files, if changed, make two runs not comparable? Start from the prompt files and add tool code, schemas and config. |
| `authored_home` | The folder that holds `failure-list.md` (the ledger), `prompt-versions.md` (the version list), `index.md` and `log.md`. | `eval` | yes | Where should the failure list and the version list live? |
| `evidence_home` | The folder for sets, notes, labels and recounts. Keep it outside any Git repository (R6). | `eval/evidence` | yes | Where should sets, notes, labels and recounts live? It should sit outside any Git repository. |
| `evidence_in_git` | The R6 override: `true` silences the warning when `evidence_home` sits inside a Git work tree. | `false` | no | Should evidence be allowed inside a Git repository? (Default: no.) |
| `labelers` | The person ids allowed as `human:` authors, written `human:<id>`. Every person-only field must name one of them. | `[]` | yes; at least one | Who reads and labels traces? Give each person a short id. |
| `adr_home` | Where decision records go, as in the other skill families. | `<none>` | no | Does this workspace keep decision records? If so, where? |
| `breadth_read_tool` | The read-only tool used to sweep many files, as in the other families. | `explore subagent` | no | Which read-only tool should sweep many files? |
| `judge_model` | The pinned judge model, as exactly as the route can pin it. Live from wave 2a. A frozen judge check whose model differs from this key fails `check`: a new judge model needs the full validation again. | `<none>` | no; needed before any judge check exists | Not asked at the first run; written as `<none>`. When `eval-measure` first needs a judge: which judge model, as exactly as your route can pin it? |
| `judge_runner` | How judge calls happen: `subagents` for this app's subagents, or the command the owner runs over a run's `prompts/` folder that writes its `answers/` folder. A skill never starts it without the person's yes. | `<none>` | no; needed before any judge check exists | Not asked at the first run; written as `<none>`. When `eval-measure` first needs a judge: should judge calls go through a command you run, or this app's subagents? |
| `judge_cost` | The cost or limit per judge call, as the route states it. `eval-measure` states it, with the number of calls, before every judge run. | `<none>` | no | Not asked at the first run; written as `<none>`. When `eval-measure` first needs a judge: what does one judge call cost, as your route states it? |
| `embedding_model` | Reserved for wave 2b's look-across-the-pile mode. | `<none>` | no (reserved) | Not asked in wave 2a; written as `<none>`. |
| `ci_gate` | The command that runs the fixed set before a change ships. Reserved for wave 3. | `<none>` | no (reserved) | Not asked in wave 2a; written as `<none>`. |
| `monitor_surface` | Where live traffic is sampled and watched. Reserved for wave 3. | `<none>` | no (reserved) | Not asked in wave 2a; written as `<none>`. |
| `pin.agent` | The pinned agent: the one whose traces are counted first. | none: the person picks it | yes | Which agent do you pin? (The skill shows how many traces each agent has.) |
| `pin.model` | The exact pinned model version. A prompt fix is proven only against the same model. | none: the person picks it | yes | Which exact model version do you pin? |
| `pin.version` | The pinned version id: 12 hex digits, computed by `eval_ledger.py version id --commit <ref>` at the pinned commit. | `<none>` until computed | yes when `agent_repo` is a repository | At which commit of `agent_repo` is the pinned version? The skill computes the id from it. |
| `pin.agent_at` | Where a trace records its agent, as `file:json.path`. | none: found by inspecting a trace | yes | Where does a trace record which agent ran? |
| `pin.model_at` | Where a trace records its model, as `file:json.path`. | none: found by inspecting a trace | yes | Where does a trace record which model ran? |
| `pin.commit_at` | Where a trace records the commit of `agent_repo` it ran from, as `file:json.path`. `<none>` makes every trace uncertain. | `<none>` | yes; `<none>` allowed | Where does a trace record the commit of the agent's files? |
| `pin.dirty_at` | Where a trace records the host's dirty flag, as `file:json.path`. A value of `true`, missing or null makes that trace uncertain; `<none>` makes every trace uncertain. | `<none>` | yes; `<none>` allowed | Where does a trace record whether the agent's files had uncommitted changes? |
| `trace.query_at` | Where the request is, as `file:json.path`. Open coding shows it second, after `agent_under_test`. | none: found by inspecting a trace | yes | Where does a trace record the request it was given? |
| `trace.finished_when` | The file whose presence marks a finished trace. A folder without it is listed as `unfinished` and not read. | none: found by inspecting a trace | yes | Which file appears only when a run has finished? |
| `trace.tags_at` | The host fields shown as tags, each as `file:json.path`. They are host words, never eval labels. | `[]` | no | Which host fields should be shown beside each trace as tags? |
| `trace.exclude` | Extra patterns for paths that are never opened, added to the default list (`.env`, `.env.*`, `*.env`, `*.token`, `*.pem`, `*.key`, `*.p12`, `id_rsa*`, `id_ed25519*`, `*secret*`, `*credential*`). | `[]` | no | Are there other files or folders that must never be opened, such as a password store? |
| `chain.stages` | The fixed list of stages every trace passes through, in order. Leave the whole `[chain]` table out when the host is not a fixed chain; then the stage fields stay empty and `report` prints no tally. | `[chain]` left out | yes when `[chain]` is present | Does every run pass through the same stages in the same order? Which ones? |
| `chain.optional` | The stages a trace may skip. | `[]` | no | Which stages may a run skip? |
| `chain.outputs` | Each stage's output files: a table from stage to a list of file names or `file:json.path` values. Open coding shows them in stage order. | none: found by inspecting a trace | yes when `[chain]` is present; one entry per stage | Which files does each stage write? |
| `chain.fails_when` | What failing means at each stage: a table from stage to one line. The skill drafts the lines; the person confirms each one at first run. | none: drafted, then confirmed | yes when `[chain]` is present; one line per stage | For each stage, what does failing there mean? (The skill drafts a line for you to confirm or rewrite.) |
| `host_terms` | Words the host already uses, each with its host meaning. Skills mark them as the host's words and never use them for eval ideas. | `{}` | no | Which words does the host already use with its own meaning, such as "test", "pass" or "verdict"? |
