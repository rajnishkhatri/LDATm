# ldatm-app

Local CLI for one Author run on an allowlisted open-source subject.

## One test

```bash
npm test
```

`npm test` typechecks, then runs the no-key suite with `node --test`. The suite does not call a model and does not boot a simulator. The repository's `test_gate` (`.sdd/binding.toml`) runs it with no API key, no OAuth token and a fresh Claude config folder, after the helpers' selftests.

One authoring run:

```bash
node dist/src/cli.js --run-dir <run-dir> --subjects-root <subjects-root> --model <model-id> [--fixture-source <path> | --resume] [--no-intake] [--loop <name>] [--script <file>] [--replay <file>]
```

`--script` goes with `--loop scripted` only and `--replay` with `--loop lean` only; both are under [Loops](#loops) and [The lean loop](#the-lean-loop).

A whole run through the stages, from the intake form to the report, is [`run`](#the-stage-runner-run).

## Loops

`--loop` picks the loop that drives the author ([ADR 0028](../../docs/architecture/adrs/application/mobile-test-automation/0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md)). An unknown name is refused with exit 2 before any process starts.

| Loop | What it is |
|---|---|
| `claude-sdk` | The default. The Claude Agent SDK loop of ADR 0021, as before `--loop` existed. Since track A, step 1 it is an adapter behind the port, in `src/adapters/claude-sdk/` (`loop.ts`), with the intake agent behind its own seam (`intake.ts`). |
| `scripted` | Plays a script of steps and calls no model. For tests and fixture runs only. |
| `lean` | Our own turn loop over an OpenAI-compatible chat endpoint, with no package beneath it ([ADR 0030](../../docs/architecture/adrs/application/mobile-test-automation/0030-run-our-own-author-loop-over-an-openai-compatible-endpoint.md)). `--model` names a row of a profile table the owner fills, or `replay`. Its own section is [below](#the-lean-loop). |

**One driver.** Every loop runs through one driver, `src/stages/drive.ts`: it admits the run, hands each segment what is left of the caps, runs the tools through the dispatcher (`src/stages/dispatcher.ts`), and writes the pause, the resume and the run's records. A loop only runs a segment and reports how it ended. `src/cli.ts` is the only file that names an adapter, and the Claude SDK is imported only under `src/adapters/`. The old runner, `src/runner.ts`, is gone; a Claude run leaves the same files and makes the same helper calls as before, which `test/fixtures/claude-parity.json` holds. The port's types are in `src/ports/`, out of draft since track A, step 1.

`--loop scripted` needs `--model scripted`, `--fixture-source <path>` (it never runs on a device) and `--script <file>`, a JSON script whose real path is under `--subjects-root`. It refuses `--resume`: a scripted run resumes only inside the tests. Each refusal exits 2 before any process starts. `finalize` records its agent as `ldatm-app/scripted`; the default loop's is `ldatm-app`.

```bash
node dist/src/cli.js --loop scripted --model scripted --run-dir <run-dir> --subjects-root <subjects-root> --fixture-source <path> --script <subjects-root>/<script>.json
```

Every loop writes `run-events.jsonl` in the run folder ([ADR 0027](../../docs/architecture/adrs/application/mobile-test-automation/0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md)), and the author stage checks the run folder on the way in and the way out against the contract table ([ADR 0029](../../docs/architecture/adrs/application/mobile-test-automation/0029-check-each-stage-in-and-out-from-one-contract-table.md)).

## The lean loop

`--loop lean` is the third loop behind the port: our own turn loop over an OpenAI-compatible chat endpoint ([ADR 0030](../../docs/architecture/adrs/application/mobile-test-automation/0030-run-our-own-author-loop-over-an-openai-compatible-endpoint.md), [the spec](../../docs/sdd/specs/ldatm-author-lean-loop.spec.md), [the permission policy](../../docs/sdd/plans/ldatm-author-lean-loop.permission-policy.md)). It is `src/adapters/lean/`, eight files and 764 lines of a limit of 900, and it adds no package: a model call is one `POST <base_url>/chat/completions` through Node's own `fetch`, from the one file under `src/` that calls it (`client.ts`). The port, the driver and the other two loops are as they were. Its runs record the agent `ldatm-app/lean`.

**It has been run on written replies only.** Every test plays a replay file or a fake `fetch`. No request has gone to a real endpoint, and no provider or model is named anywhere in the code: the profile table ships with no row. Whether a model on this loop can author a test is not known. The first live run is the owner's, by [the runbook](#a-first-live-probe-the-owners-runbook) below.

What it does itself, where the Claude loop has an SDK beneath it:

- **Turns and caps.** One reply from the model is one turn. It gets the turn cap, the read-turn cap and the spend cap the Claude path gets, and the run's time limit, and checks them before each model call.
- **Spend is an estimate:** the endpoint's token counts times the row's prices. It is not a bill, and a row with zero prices never reaches the spend cap. A reply with no usable token counts ends the run, so a run is never uncapped.
- **Tools.** The model is offered exactly the tools the driver's dispatcher allows for the segment, with the schemas and result wording the Claude path uses (`src/tool-shapes.ts`, `src/tool-text.ts`). A call outside the set is refused by the dispatcher. An input that fails its schema is answered by the loop and never reaches a helper.
- **Retries** live in the HTTP client only: three attempts for one model call, a wait of at most 60 seconds when the endpoint asks for one, and never past the run's time cap. A tool call is never repeated.
- **A pause** saves the conversation as `lean-conversation.json` in the run folder, readable by the owner only. It is written only at a pause, and it holds the model's words, screen text and typed text in clear, so it stays out of this repository like the rest of a run folder.

### A replayed run

```bash
node dist/src/cli.js --loop lean --model replay --run-dir <run-dir> --subjects-root <subjects-root> --fixture-source <path> --replay <subjects-root>/<story>.replay.json
```

`--replay` plays a file of written HTTP answers in place of an endpoint: `{"schema": 1, "replies": [{"status": 200, "headers": {}, "body": {...}}, ...]}`, each entry one answer, played in order. A replayed run calls no network address and reads no key. It needs `--fixture-source` (it never runs on a device) and `--model replay`, so its runs are never counted as a real model's, and its file's real path must be under `--subjects-root`. When the replies run out the run ends as a fault, `replay_exhausted`, exit 1. The build's own replay file is `test/fixtures/lean-probe.replay.json`, written by hand.

### A run against an endpoint

```bash
node dist/src/cli.js --loop lean --model <row-name> --run-dir <run-dir> --subjects-root <subjects-root> --fixture-source <path>
```

`--model` selects a row of `.ldatm/model-profiles.json`, at the repository's root, by its `name`. The table ships as `{"schema": 1, "profiles": []}`, so until the owner adds a row this line is refused. Without `--fixture-source` the run is a device run, and the row must say `device_runs: true`; `--resume` continues such a run after a pause. The tests take the fixture line to a finish, a pause and each fault, and the two device lines as far as the gate only.

A row, with made-up values (the tests' own row; a host ending in `.invalid` resolves nowhere):

```json
{"name": "made-up-model", "model": "made-up-wire-id", "base_url": "https://endpoint.invalid/v1", "key_env": "MADE_UP_KEY", "usd_per_mtok_in": 1, "usd_per_mtok_out": 2, "data_terms_accepted": "2026-12-20"}
```

| Field | Rule |
|---|---|
| `name` | Required. What `--model` selects and what the run records. Once in the table only; not `replay` and not `scripted`. Once a run has recorded a name, keep its `model` and `base_url`: another model gets a new name. No code checks this |
| `model` | Required. The id sent to the endpoint |
| `base_url` | Required. `https`, or `http` to a loopback host (`localhost`, `127.0.0.1`, `[::1]`). No user name, password, query or fragment. The request goes to `<base_url>/chat/completions` |
| `key_env` | The name of the environment variable that holds the key: capital letters, digits and `_`. Required unless the host is a loopback host. The key's value never goes in the table |
| `usd_per_mtok_in`, `usd_per_mtok_out` | Required. US dollars per million tokens, 0 or more |
| `max_output_tokens` | Optional whole number above 0. Without it a reply is limited to 4 096 output tokens |
| `one_call_per_reply` | Optional. `true` sends `parallel_tool_calls: false` |
| `data_terms_accepted` | An ISO date, year-month-day: the day the owner accepted the provider's data terms. Needed to start a run on a row whose host is not a loopback host |
| `device_runs` | Optional. `true` lets the row run with no `--fixture-source`. Without it the row runs on fixtures only |

A field outside this list refuses the row, and one bad row refuses the whole table, whichever row `--model` names.

**What is sent to the row's host:** the system prompt, the test's prose, every tool result the model reads (so the text of the app's screens), a person's answers, text the run typed, and the model's own turns. No file and no picture is sent, and never the value behind a credential key: the model passes the key's name and the helper types the value. The app can't know what the provider keeps. The `data_terms_accepted` date records only that the owner read and accepted its terms.

### Refusals

Each of these exits 2 before any process is spawned, with no network call and no events file. A message names a flag, a row, a field or a variable, and never a value.

| When | The message |
|---|---|
| `--script` is given | `--loop lean does not take --script: a script is the scripted loop's` |
| `--replay` with another loop | `--replay goes with --loop lean, not --loop <name>` |
| `--replay` with `--resume` | `--replay does not take --resume: a replayed run resumes only inside the tests` |
| `--replay` with no `--fixture-source` | `--replay needs --fixture-source: a replayed run never runs on a device` |
| `--replay` with another model | `--replay takes --model replay, not <model>` |
| The replay file is outside the subjects root, is missing, or is no replay file | `--replay: the file is outside the subjects root`, `--replay: can't be found (ENOENT)`, `--replay: the replay file is not schema 1` |
| The table can't be read, isn't schema 1, or holds a bad row | `<table>: the table can't be read`, `<table>: schema: the table is schema 1`, `<table>: profiles[<n>].<field>: <the rule>` |
| `--model` names no row, `replay` without `--replay` included | `--model <name>: no row of <table> has that name` |
| The row's key variable is unset or empty | `--model <name>: the environment variable <VARIABLE> is unset or empty` |
| No `--fixture-source`, and the row doesn't say `device_runs: true` | `--model <name>: the row runs on fixtures only (its device_runs is not true); give --fixture-source` |
| `--resume`, and the row doesn't say `device_runs: true` | `--model <name>: the row runs on fixtures only (its device_runs is not true), and --resume continues a device run: a fixture run is not resumed from the command line` |
| The row's host is off this machine, and the row has no date | `--model <name>: the row's host is not on this machine, and the row has no data_terms_accepted date` |

`--replay` with no value, and `--resume` with `--fixture-source`, are usage errors and exit 2 too.

### How a lean run ends

The codes are the ones under [Exit codes](#exit-codes). For this loop:

| Code | A lean run that |
|---|---|
| 0 | finalized, and passed the exit check |
| 1 | ended on a fault that isn't the account's: retries used up, a request the endpoint refused, a redirect, an answer that is no chat reply, a model's refusal, or a replay that ran out. `failure_reason` reads `no_progress: runner_error <reason>`. An output cut at its limit and a reply with no token counts are faults of the same class |
| 2 | was refused before it started |
| 3 | reached a cap (`max_turns`, `stop_loss_usd`, `stop_loss_minutes`), got a reply with no tool call (`ended_without_finalize`), or failed the exit check |
| 4 | was answered 401 or 403 (`api_auth`), or 402, or 429 (`api_usage_limit`): a 429 with a no-credit code at once, and any other 429 when it is still the answer after three attempts. With no `Retry-After` header the three attempts follow at once, so a short rate limit ends the run here too. A batch must not start another run |
| 5 | paused on an ask or the end review |

The tests take each of these endings through the command line or the stage function, apart from three that are tested at the loop and the client: the time cap, an output cut, and a reply with no token counts.

**A fault's reason holds only fixed words, the HTTP status and the endpoint's short error code,** such as `http_400` or `http_429 insufficient_quota`. The endpoint's own message, its body, its headers and its address are never recorded, so a provider's explanation of a refused request is not in the run folder. The endpoint is sent the key, so each answer is searched for it before anything of the answer is kept: a reply that holds the key's value, or eight of its characters in a row, in any field ends the run as `bad_response`, and an error code that holds such a piece is left out of the reason. A key of eight characters or fewer is searched for whole, so a placeholder key such as a common word can end a run whose reply uses that word: a row for a host on this machine that needs no key should leave `key_env` out.

### What it doesn't do

- **No intake agent.** A lean run starts with no earlier-runs list.
- **No streaming and no thinking rows.** A `model_turn` row is written when a whole reply has come. Reasoning text an endpoint sends beside a reply is dropped.
- **No trimming of a long conversation.** A run that outgrows the model's context window ends as a fault when the endpoint refuses the request.
- **No resume of a replayed run from the command line.** `--replay` refuses `--resume`, and `--resume` refuses `--fixture-source`. The tests resume a replayed run through the stage function.
- **No wait of its own between attempts.** With no `Retry-After` from the endpoint, a failed attempt is tried again at once.
- **No recorder.** Nothing saves a live run's answers as a replay file.
- **No second tool rule.** The dispatcher's allowed set and the input schemas are the only layer between the model and the eight tools.
- **One known gap in the record:** the tool rows of a reply that holds no text carry the turn of the last reply that held text. The test for it is kept as a `todo` (`test/lean-loop.test.ts`); the fix needs a change to the port or the driver, which is the owner's to decide.

### A first live probe: the owner's runbook

**For the owner. No step here has been run:** the build made no live run, named no provider and read no key. A first probe costs money and sends run content to the provider the row names.

1. **Pick the endpoint and read its data terms.** The request holds the test's prose and the text of the app's screens. Use an open-source subject with a test account, as for every run.
2. **Add one row** to `.ldatm/model-profiles.json`, by the table above: a `name` of your own, the `model` id and `base_url` the provider documents, the `key_env` variable's name, the two prices from the provider's price list, and `data_terms_accepted` with the day you accepted the terms. Leave `device_runs` out, so the row can run on a recorded screen only. Commit the change: the file's Git history is the record of who received run content, and from when.
3. **Export the key** in the shell that will run the command, under the name the row gives. Type it at a prompt that doesn't echo, so it reaches neither the screen nor the shell's history:

   ```bash
   read -rs <KEY_VARIABLE> && export <KEY_VARIABLE>
   ```

   Don't put the key on a command line, in the table or in a file this repository holds, and don't load a `.env` file through the shell. The helpers the app starts inherit the variable, as they inherit the Claude key today.
4. **Build, then run one test on a recorded screen,** in a run folder prepared as for any fixture run:

   ```bash
   npm run build
   ```

   ```bash
   node dist/src/cli.js --loop lean --model <row-name> --run-dir <run-dir> --subjects-root <subjects-root> --fixture-source <path>
   ```

5. **Read the exit code** against the table above, then **read `run-events.jsonl`** in the run folder, or open the run with `/ldatm-view`:
   - the first row, `run_card`: `agent` is `ldatm-app/lean`, `model_requested` is the row's name, `fixture` is `true`;
   - `model_turn` rows: what the model said, turn by turn;
   - `tool_call` and `tool_refused` rows: what it called, and what the dispatcher refused;
   - the last row, `stage_ended`: `outcome`, `reason`, and `usage` with the turns, the tool calls and the estimated spend in US dollars.

   A failed run's `failure_reason` is in `author-meta.json`.
6. **If the endpoint refuses the first request** (exit 1, `no_progress: runner_error http_400` or another 4xx), the likely causes are the ones the build could not test: a construct in the tool schemas the endpoint doesn't take (`test/fixtures/lean-tool-defs.golden.json` shows what is sent), the name of the output-limit field (`max_tokens`), or `parallel_tool_calls`, which is sent only when the row says `one_call_per_reply: true`. The reason line won't say which; the provider's own log or console will. The first two are changes for a new task, not settings.
7. **Compare the estimate with the provider's bill** for that run before trusting the spend cap, and correct the row's prices if they differ.

A device run comes after a fixture run reads well: set `device_runs: true` on the row and leave `--fixture-source` out. Keep the lean loop's results apart from the Claude loop's: each row's name is its own arm.

## The stage runner: `run`

`run` as the first argument is the stage runner ([ADR 0031](../../docs/architecture/adrs/application/mobile-test-automation/0031-run-the-five-stages-from-a-langgraph-graph-with-a-file-checkpoint-of-pointers.md), spec `docs/sdd/specs/ldatm-stage-runner.spec.md`). It takes one test through four stages in order: intake, author, replay, report. Resolve is not one of them: a run whose intake asks for a walkthrough ends `blocked` until the skill path has left `navigation-trace.json` in the run folder. Without `run`, the command is the Author command above, as before.

What is next is read from the run folder's own files each time, so a run can be resumed by another process, under the other engine, or after the skill path or the Author command has worked on it.

```bash
node dist/src/cli.js run start  --test <file> --platform ios|android --subjects-root <dir> --model <id> [--app <path>] [--env <file>] [--profile single|rehearsal] [--engine <name>] [--wait <seconds>] [the Author flags]
node dist/src/cli.js run resume --run-dir <dir> --subjects-root <dir> --model <id> [--engine <name>] [--wait <seconds>] [the Author flags]
node dist/src/cli.js run stop   --run-dir <dir>
node dist/src/cli.js run status --run-dir <dir>
```

Each command prints one JSON line on standard output. The Author flags are `--loop`, `--fixture-source`, `--no-intake`, `--script` and `--replay`; the runner hands them to the Author stage, and says itself which run folder it works in and whether it starts or resumes. `--fixture-source` is taken only where the Author's own gate would take a fixture run: on a `run resume` of a folder that has the Author stage next and holds none of the Author's files, of which `run-events.jsonl` is one, and no `.py` file. `run start` refuses it, and so does a `run resume` of any other folder that has intake or the Author stage next, with `bad_input`, before the lock and with nothing written: the runner's own intake rows put `run-events.jsonl` in the folder, so the gate would refuse the run only after the form, the approval and the provisioning. `--loop scripted`, `--script` and `--replay` each need `--fixture-source`, so they are taken where it is.

| Command | What it does | What it prints |
|---|---|---|
| `run start` | Names the run `run-YYYYMMDD-HHMMSS` (UTC), has the intake helper's `preflight` make its folder under `<subjects-root>/runs/`, then advances it. A folder of that name that is already there is refused. A `--test` that names no file is refused with `bad_input` before the lock, and no folder is made. | The result |
| `run resume` | Advances a run folder, whoever made it. | The result |
| `run stop` | Asks the live runner of that run to stop, by writing `runner-stop.json` in the run folder. With no live runner of that run it writes nothing. | `{"stop":"requested","lock_id":…}` or `{"stop":"not_running"}` |
| `run status` | Reads the run folder and the lock and changes nothing. It runs no helper. | `run_id`, `run_dir`, `next` (a stage, `done` or `blocked`), `why`, `pause` with `answered`, `live` (the lock's id, process id and time) and `stop_requested` |

**The result** of `start` and `resume` has an `ending`:

| `ending` | With | Exit code |
|---|---|---|
| `done` | `run_id`, `run_dir`, `engine` | 0 |
| `paused` | the same, and `pause`: its `stage`, `kind` (`approval`, `ask`, `review` or `unavailable`), `id`, and the `url` of the form when its files give one | 5 |
| `failed` | the same, and `stage`, `reason`, `class`, `checks` (the ids of the contract checks that blocked) and `stopped` | by the reason, as in [Exit codes](#exit-codes): 1 a runner error, 2 an entry check that blocked or the Author's gate, 3 a finished failure, 4 an infrastructure stop |
| `blocked` | the same, and `why`: `intake_not_approved`, `walkthrough_needed`, `author_interrupted`, or `file_unreadable: <file>` | 2 |
| `refused` | `why` (`bad_input`, `lock_held` or `pause_mismatch`) and `detail` | 2 |

`run stop` and `run status` exit 0, and 2 with a `refused` line for arguments they can't take or, for `status`, a folder that isn't there.

A run pauses twice when all goes well: at the intake's form, where a person approves, and wherever the Author stage asks. A paused command ends; it holds no lock and no device session of its own. After the person has answered in the intake's form or an ask's form, `run resume` goes on. A resume while the pause is still open ends `paused` again and runs nothing that touches a device.

**A replay log cut short.** A replay that was stopped, passed its cap or was killed leaves fewer rows in `replay-log.jsonl` than the run profile names (1 for `single`, 20 for `rehearsal`). The next `run resume` routes it to the report, whose entry check refuses it: the run ends `failed` at the report with `entry_check_failed`, naming `report.entry.replay_ended`, and no verdict is written. Delete `replay-log.jsonl` from the run folder, and the next `run resume` replays again.

**The Author's end review** (`kind: review`). After the person has decided in the review form, `run status` says `answered: true`, and the next `run resume` applies the decision before it calls the Author stage: it runs the Author helper's `review-status --run-dir <run folder> --ledger <subjects-root>/ledger/authored.jsonl`, as the `ldatm-author` skill does, and routes the folder again by what the helper left. A run the helper sealed on an approval goes on to replay, and a rejected one to the report. With no decision yet the resume ends `paused` at the review again. A refusal by the helper is said on the error stream and leaves the review open; a helper that can't be started or passes its cap ends the run `failed` at the Author stage. Writing `authored` into `author-meta.json` by hand does not close a review: replay's entry check asks for the seal.

**An intake form whose server is gone**, after a restart of the machine or a killed process. `server-state.json` is still in the run folder, but the process it names is not there: the next `run resume` serves the form again through the helper's `start` and ends `paused` with the new form's address. Whether the process is there is asked with signal 0 only. A form whose process is there is left alone, and the resume ends `paused` with its address again.

**`--engine`** picks what orders the stages: `langgraph`, the default, or `plain`. Both read the same route and write the same rows; `langgraph` also keeps a checkpoint in `runner-checkpoint/` in the run folder. The checkpoint is never the record: when it is missing, damaged or says something other than the files do, it is thrown away and the files decide. A run may be resumed under the other engine at any pause. Another name is refused with `bad_input` before any stage. With `--engine plain` the LangGraph packages are not loaded.

**`--wait <seconds>`** keeps the command watching an open pause instead of ending at it. It reads the run's status once a second, resumes once when the pause is answered, and goes on to the next pause inside the same cap. When the cap passes it ends `paused`, as it would have with no `--wait`. It holds no lock while it waits, so `run stop` does not end a waiting command: it answers `not_running` and writes nothing, and the command still resumes the run when the pause is answered. `SIGINT` ends a waiting command (as `SIGTERM` and `SIGHUP` do): between two advances the command prints the `paused` result it holds and exits 5, holding no lock, and the run is still paused. With no `--wait`, or `--wait 0`, the command ends at the first pause.

**The lock.** One runner at a time works in a runs folder. While a command advances a run it holds `runner.lock` in `<subjects-root>/runs/`, which names its process and its run; a second `start` or `resume` there, of the same run or another, ends `refused` with `lock_held`. The lock is removed when the command ends, however it ends, unless the runner is killed outright (see the stop, below). While a helper the runner started runs, `runner-helper.json` beside the lock names the helper's process group under the lock's id; it is removed when the helper has ended. One left by a process that is no longer there is taken over, and the command says so on its error stream, unless a helper that process started is still running: a helper leads a process group of its own, so it outlives a runner that is killed outright. While `runner-helper.json` names a group with a process left in it for that lock, `start` and `resume` end `refused` with `lock_held` and name the group on the error stream, and no helper is started beside it. The runner never signals that group: once it has ended, or a person has ended it, the next `run resume` takes the lock over. Of several commands that find the same stale lock, one takes it and the others end `refused` with `lock_held`. The skill path takes no lock.

**The stop.** `run stop`, or `SIGINT`, `SIGTERM` or `SIGHUP` sent to the runner, ends the stage that is running: the runner ends the helper it started, runs no further stage, and its result has `stopped: true`. `SIGHUP` is the hang-up signal, which a closed terminal or a dropped remote shell sends, so a runner whose terminal is closed stops as it does for `run stop`. A stopped intake, replay or report ends `failed` with the reason `run_stopped`; a stopped Author stage ends with the Author's own reason. A stop request names the lock id of the runner it is for, so one meant for an earlier runner is ignored. A stop that arrives as a stage pauses leaves the pause as the ending. A runner that is killed outright (`SIGKILL`) leaves its lock, and may leave a stage's start row with no end row. The next `run resume` takes the lock over and goes on from what the files show. Killed at any of the five points between one stage's return and the next stage's start (the spec's `DR-SR7`), no device effect is done twice. Killed while a helper is still running, the runner leaves that helper running, and the next `run resume` is refused until the helper has ended (see the lock, above).

What the runner writes in a run folder is its rows in `run-events.jsonl`, the checkpoint folder, and a stop request. It moves, renames and deletes no run folder, and it writes no intake, no answer and no review decision: only a person at the helpers' forms does. It makes no network call and starts no model; the Author stage does that, behind its own flags.

Where each of these is held by a test (all in `test/`, all with no key):

| Statement | Test file |
|---|---|
| The four commands, their arguments and their one JSON line; `bad_input`, with `--fixture-source` and a `--test` that names no file refused before the lock; the exit codes | `runner-cli.test.ts`, `runner-commands.test.ts` |
| A whole run over separate processes, two pauses, for each engine; the rows against `fixtures/runner-golden.jsonl` | `runner-e2e.test.ts` |
| The route by the files; `blocked` and its reasons; the walkthrough | `runner-route.test.ts`, `runner-adopted.test.ts` |
| A replay log cut short refused at the report's entry, and a whole one taken | `runner-short-log.test.ts` |
| An intake form whose process is gone served again; a live one left alone | `runner-dead-form.test.ts`, `runner-stages.test.ts` |
| `--engine`: the default, `plain`, an unknown name; the same rows from both; no LangGraph package loaded for `plain` | `runner-cli.test.ts`, `runner-engines.test.ts`, `runner-e2e.test.ts`, `runner-tracing.test.ts` |
| A run resumed under the other engine at a pause | `runner-engine-change.test.ts` |
| `--wait`, and a signal that ends a waiting command with its `paused` result | `runner-wait.test.ts`, `runner-wait-signal.test.ts` |
| The lock: refused while held, removed at every ending, a stale one taken over by one taker and said; `runner-helper.json`, and a dead runner's lock held while its helper runs | `runner-lock.test.ts`, `runner-chaos.test.ts`, `runner-hangup.test.ts` |
| The stop request and the three signals; a runner process that gets each signal, or `SIGKILL`, while a helper runs | `runner-stop.test.ts`, `runner-hangup.test.ts` |
| A runner killed at each of five points, then resumed: each device effect once | `runner-chaos.test.ts`, `runner-chaos-ended.test.ts`, `runner-chaos-writes.test.ts` |
| The checkpoint missing, damaged or stale; an events file that can't be written | `runner-chaos-checkpoint.test.ts`, `runner-chaos-checkpoint-ask.test.ts`, `runner-resume.test.ts` |
| A run folder the runner did not start; what the runner adds to a run folder | `runner-adopted.test.ts` |
| No tool list, no SDK option, no Author start without the approval file, and no helper command off the closed list of six | `runner-policy-probe.test.ts` |
| A review decision applied by `review-status` before the Author stage, for an approval, a rejection and none yet | `runner-review.test.ts` |

Not yet run: a live run. Every test above uses stand-in helpers and the scripted loop, so the runner has never driven a simulator, an emulator or a model. An Android run that reaches the Author stage ends `failed` at the Author stage with `gate_refused`, as `AC-SR11.3` says: the Author's gate refuses a platform the table's `device_adapters` lacks.

## Earlier runs

Before the author's first model call, a fresh run starts a small read-only intake agent ([ADR 0026](../../docs/architecture/adrs/application/mobile-test-automation/0026-run-the-intake-agent-before-the-author-and-hand-it-the-earlier-runs-list.md), `src/adapters/claude-sdk/intake-agent.ts`). Code picks up to 4 earlier runs of the same test and the newest passing run of the 2 closest other tests, from the run folders beside this one with the same platform. The agent reads only their scripts, plans and a digest of their questions and answers, and hands back a list. Code keeps a suggestion only when its locator is word for word in that run's files, writes `intake-report.json` in the run folder, and puts the list in the author's first message. Caps: 15 turns, $0.75 and 5 minutes; the spend and time come off the run's stop-loss. With no earlier run it makes no model call. A resume never runs it again. `--no-intake` turns it off.

The validation suite's Tier 1 runs the agent alone, with no device and no author:

```bash
node dist/src/adapters/claude-sdk/intake-cli.js --test <test.md> --runs-dir <subjects-root>/runs --model <model-id> --platform ios --out <subjects-root>/scratch/<name>.json [--hide-same-test]
```

`--out` must be a new `.json` file outside this repository. The command exits 0 when a list was kept, 1 when none was, and 2 on a refusal.

## Probes

Two commands check the Claude loop's guards. Like the intake-only command, they live in the Claude adapter's folder, `src/adapters/claude-sdk/`, since 2026-12-20; their arguments and exit codes are unchanged.

```bash
node dist/src/adapters/claude-sdk/guard-probe.js
```

`guard-probe` calls each PreToolUse guard and the ask gate with fixture inputs and prints each decision. It calls no model and needs no key. It exits 0 when every decision is the expected one and 1 on any mismatch.

```bash
node dist/src/adapters/claude-sdk/defer-probe.js --model <model-id> [--stop-loss-usd <n>] [--resume-prompt <shape>]
```

`defer-probe` calls the model, so it runs only with the owner's approval. It exits 0 on a pass, 1 on a fail, and 2 on a refusal: with no `--model` it refuses before any model call.

## Exit codes

The codes follow the author-port spec's `DR-AP2`, and `exitCodeFor` in `src/wire/reasons.ts` derives each from the run's reason code. The reason code is always in the `stage_ended` row of `run-events.jsonl`. A failed run's is also `failure_code` in `author-meta.json`, but only when the app's driver wrote the failure: a helper that ends the run with its own `no_progress:` reason writes none, and the stage's own `entry_check_failed`, `exit_check_failed` and `check_unavailable` change no file.

| Code | Ending | Reason codes |
|---|---|---|
| 0 | Authored. `finalize` set `status: authored`, the loop ended and the exit check passed. | `authored` |
| 1 | Runner fault: an SDK error, a spawn failure, a model refusal, a record the app could not write, or a throw once the run's segment has started. | `runner_error`, `model_refusal` |
| 2 | Refused before the loop started: a usage error or an unknown `--loop`, the gate, a blocking entry check, or an entry check that couldn't run. No model call was made. A fault after the segment has started exits 1, even before a model call. | `gate_refused`, `entry_check_failed`, `check_unavailable` on entry |
| 3 | A finished failure: a cap, a stop the helpers named, the loop ending without finalize, a person's stop or rejection, or a blocking exit check. | `max_turns`, `stop_loss_usd`, `stop_loss_minutes`, `ended_without_finalize`, `no_progress`, `resolve_studio`, `device_lost`, `start_record_unavailable`, `ask_stopped`, `review_rejected`, `review_returned`, `prose_changed`, `login_profile_miss`, `exit_check_failed`, `unmapped` |
| 4 | An infrastructure stop: the API's usage limit or its authentication, after one model call and no more, or an exit check that couldn't run. A batch must not start another run. | `api_usage_limit`, `api_auth`, `check_unavailable` on exit |
| 5 | Paused: an open ask or the end review. `--resume` continues it. | `ask_open`, `awaiting_review`, `ask_unavailable` |

## See the runs

In Claude or Cursor, `/ldatm-view` rebuilds the page and opens it at the newest run. `/ldatm-view aa60 attempt7` opens the newest run whose id holds those words. By hand:

```bash
python3 -I -B viewer/build_viewer.py --subjects-root <subjects-root>
```

This builds one page from the saved session transcripts and each run's `run-events.jsonl`: `<subjects-root>/viewer/author-runs.html`. A run with only an events file is shown from it, with a note of what that file doesn't hold. A run with both is joined: words and tool inputs come from the events file, results, tokens and costs from the transcript, and a row with no partner is shown once, marked with its source and counted as `unmatched`. On a Claude run the SDK gives the app no call id for most tool calls, so the two sources hold such a call under two ids: the page pairs them by stage segment, part, tool name and input, and shows the call once. It shows each run's timeline, cost, tool calls, refusals, the screen behind each call, the Python helper each call started, and the agent's reports and thinking as formatted text. It calls no model and sends nothing. The page holds screen text from the runs, so keep it out of this repository. Run the command again to add new runs. Tests: `python3 -B viewer/test_build_viewer.py`.

With `--serve` the command writes no file. It serves the same page at `http://localhost:54712/author-runs.html` (`--port` or `PORT` picks another port), to this Mac only, and the open page follows a run while it goes: it reads a run again when one of its files changes, `run-events.jsonl` included. A run counts as running while its segment is open and one of its files changed in the last 10 minutes.

Thinking text is the model's own summary. The app asks for it since 2026-12-14 (`thinking.display` in `src/adapters/claude-sdk/options.ts`); runs made before that show only how long the model thought.

The app writes one line to `helper-calls.jsonl` in the run folder for each Python helper it starts once the gate has passed (`src/helper-trace.ts`): the command and its flags, start time, duration, exit code, and the error type or argparse's message when it failed. Typed text, stdin, stdout and stderr are not copied. Runs made before this file existed show only the helpers that left a tool result or a line in `author-steps.jsonl`.

## The console

The console is a local page that shows a run as it goes: its five stages, what runs now, the timeline of the model's turns and the device's steps, the device's screen, and every wait for a person. It is read-only today (part C1 of unit C): it shows a wait and a link to that wait's own form, and sends nothing. Its code is in `console/`: plain Python on the standard library, and page modules with no build step. ADR 0032 and `docs/sdd/specs/ldatm-console.spec.md` are its rules.

Start it from the repository's root, over the subjects workspace:

```bash
python3 -I -B tooling/ldatm-app/console/server.py --subjects-root ../LDATm-subjects --serve
```

It prints the address it serves, `http://localhost:54714/` unless `--port` or `PORT` names another, and serves it to this Mac only. In Claude the preview `ldatm-console` starts the same command. `?run=<run-id>` opens a run; with none named, the page opens the run whose wait opened most recently, else the newest going, else the newest.

What it shows:

- **The stage strip and "Running now":** each stage's state in words and an icon, and one sentence for the run, with the time.
- **The run timeline:** each row of the run as it lands, following the newest unless a person scrolls up or picks a step.
- **The device panel:** what the agent saw at each step, Before and After for an act, and Live, the device's own screen, when the run's device is on this Mac and its screen stream answers. Live is view only. At most two pages watch it at once, and the console closes its connection to the device when the last one leaves or its tab is hidden. When there is no live screen the panel says why.
- **Needs you:** each open wait, newest first: the stage, the kind of wait, what is asked, how long it has waited, and "Open the form", a link to the form another program serves. With no form served at a loopback address there is no link, and the panel says so.
- **The run list,** from the run's name in the top bar: every run, those that need a person first, with a filter box and a count of the other runs that need a person. Its foot holds two switches: a tone, and a system notification, when a run needs a person. Each wait is signalled once, not again on a reload or in a second tab. The notification names the run and the kind of wait only. The browser's permission is asked only when the switch is clicked.

What it never does: it calls no model and starts no device, simulator or run; it writes nothing into a run folder and nothing to disk from the live stream; it answers only `GET` and only on `127.0.0.1`; it names no outside address and loads nothing from one; and the page sends no command.

**The self-check.** A person runs it; it is no test and no gate:

```bash
python3 -B tooling/ldatm-app/console/selfcheck.py
```

It finds an installed Chrome and runs it headless, with a temporary profile it removes afterwards, against the console served on a free port of `127.0.0.1` over copies of the fixture folders. It checks the layout at 1440, 1024 and 375 px against AC-CN5.4 to AC-CN5.6, then checks itself: the page with the stylesheet's wide rule taken out must fail. It prints one JSON line per check and exits 0 when all pass. With no Chrome it prints "no Chrome found" and exits 0. Chrome looks up no name but `127.0.0.1`.

Tests, with no key, no device and no browser: `python3 -B tooling/ldatm-app/console/run_tests.py`.

## API key

The key comes from the process environment. This package does not read it from a file, from argv, or from the run folder, and it does not print it. The no-key tests do not need a key.

The lean loop reads its key from the environment variable its profile row names, when a request is built, and sends it only as the `Authorization` header of a request to that row's host. A row for a loopback host may name no variable, and then no key is sent. A replayed run reads no key.
