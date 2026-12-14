# ldatm-app

Local CLI for one Author run on an allowlisted open-source subject.

## One test

```bash
npm test
```

`npm test` typechecks, then runs the no-key suite with `node --test`. The suite does not call a model and does not boot a simulator. One placeholder test is present until the later units land.

One authoring run, once the CLI is wired:

```bash
node dist/src/cli.js --run-dir <run-dir> --subjects-root <subjects-root> --model <model-id>
```

## Exit codes

| Code | Ending |
|---|---|
| 0 | Authored. `finalize` set `status: authored` and the loop ended. |
| 1 | Runner fault (SDK error or spawn failure). |
| 2 | Refused before any model call. |
| 3 | The run stopped: `no_progress:`, `resolve_studio:`, `login_profile_miss:`, the turn cap, the spend cap, the wall-clock timer, or the loop ended without finalize. |

## See the runs

In Claude or Cursor, `/ldatm-view` rebuilds the page and opens it at the newest run. `/ldatm-view aa60 attempt7` opens the newest run whose id holds those words. By hand:

```bash
python3 -I -B viewer/build_viewer.py --subjects-root <subjects-root>
```

This builds one page from the saved session transcripts: `<subjects-root>/viewer/author-runs.html`. It shows each run's timeline, cost, tool calls, refusals, the screen behind each call and the Python helper each call started. It calls no model and sends nothing. The page holds screen text from the runs, so keep it out of this repository. Run the command again to add new runs. Tests: `python3 -B viewer/test_build_viewer.py`.

The app writes one line to `helper-calls.jsonl` in the run folder for each Python helper it starts once the gate has passed (`src/helper-trace.ts`): the command and its flags, start time, duration, exit code, and the error type or argparse's message when it failed. Typed text, stdin, stdout and stderr are not copied. Runs made before this file existed show only the helpers that left a tool result or a line in `author-steps.jsonl`.

## API key

The key comes from the process environment. This package does not read it from a file, from argv, or from the run folder, and it does not print it. The no-key tests do not need a key.
