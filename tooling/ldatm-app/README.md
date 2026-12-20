# ldatm-app

Local CLI for one Author run on an allowlisted open-source subject.

## One test

```bash
npm test
```

`npm test` typechecks, then runs the no-key suite with `node --test`. The suite does not call a model and does not boot a simulator. The repository's `test_gate` (`.sdd/binding.toml`) runs it with no API key, no OAuth token and a fresh Claude config folder, after the helpers' selftests.

One authoring run:

```bash
node dist/src/cli.js --run-dir <run-dir> --subjects-root <subjects-root> --model <model-id> [--fixture-source <path> | --resume] [--no-intake] [--loop <name>]
```

## Loops

`--loop` picks the loop that drives the author ([ADR 0028](../../docs/architecture/adrs/application/mobile-test-automation/0028-put-the-author-loop-behind-a-port-with-adapters-at-one-composition-root.md)). An unknown name is refused with exit 2 before any process starts.

| Loop | What it is |
|---|---|
| `claude-sdk` | The default. The Claude Agent SDK loop of ADR 0021, as before `--loop` existed. Since track A, step 1 it is an adapter behind the port, in `src/adapters/claude-sdk/` (`loop.ts`), with the intake agent behind its own seam (`intake.ts`). |
| `scripted` | Plays a script of steps and calls no model. For tests and fixture runs only. |

**One driver.** Both loops run through one driver, `src/stages/drive.ts`: it admits the run, hands each segment what is left of the caps, runs the tools through the dispatcher (`src/stages/dispatcher.ts`), and writes the pause, the resume and the run's records. A loop only runs a segment and reports how it ended. `src/cli.ts` is the only file that names an adapter, and the Claude SDK is imported only under `src/adapters/`. The old runner, `src/runner.ts`, is gone; a Claude run leaves the same files and makes the same helper calls as before, which `test/fixtures/claude-parity.json` holds. The port's types are in `src/ports/`, out of draft since track A, step 1.

`--loop scripted` needs `--model scripted`, `--fixture-source <path>` (it never runs on a device) and `--script <file>`, a JSON script whose real path is under `--subjects-root`. It refuses `--resume`: a scripted run resumes only inside the tests. Each refusal exits 2 before any process starts. `finalize` records its agent as `ldatm-app/scripted`; the default loop's is `ldatm-app`.

```bash
node dist/src/cli.js --loop scripted --model scripted --run-dir <run-dir> --subjects-root <subjects-root> --fixture-source <path> --script <subjects-root>/<script>.json
```

Either loop writes `run-events.jsonl` in the run folder ([ADR 0027](../../docs/architecture/adrs/application/mobile-test-automation/0027-keep-the-run-folder-as-the-record-and-write-one-run-events-file.md)), and the author stage checks the run folder on the way in and the way out against the contract table ([ADR 0029](../../docs/architecture/adrs/application/mobile-test-automation/0029-check-each-stage-in-and-out-from-one-contract-table.md)).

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

## API key

The key comes from the process environment. This package does not read it from a file, from argv, or from the run folder, and it does not print it. The no-key tests do not need a key.
