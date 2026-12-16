# ldatm-app

Local CLI for one Author run on an allowlisted open-source subject.

## One test

```bash
npm test
```

`npm test` typechecks, then runs the no-key suite with `node --test`. The suite does not call a model and does not boot a simulator. One placeholder test is present until the later units land.

One authoring run, once the CLI is wired:

```bash
node dist/src/cli.js --run-dir <run-dir> --subjects-root <subjects-root> --model <model-id> [--no-intake]
```

## Earlier runs

Before the author's first model call, a fresh run starts a small read-only intake agent ([ADR 0026](../../docs/architecture/adrs/application/mobile-test-automation/0026-run-the-intake-agent-before-the-author-and-hand-it-the-earlier-runs-list.md), `src/intake-agent.ts`). Code picks up to 4 earlier runs of the same test and the newest passing run of the 2 closest other tests, from the run folders beside this one with the same platform. The agent reads only their scripts, plans and a digest of their questions and answers, and hands back a list. Code keeps a suggestion only when its locator is word for word in that run's files, writes `intake-report.json` in the run folder, and puts the list in the author's first message. Caps: 15 turns, $0.75 and 5 minutes; the spend and time come off the run's stop-loss. With no earlier run it makes no model call. A resume never runs it again. `--no-intake` turns it off.

The validation suite's Tier 1 runs the agent alone, with no device and no author:

```bash
node dist/src/intake-cli.js --test <test.md> --runs-dir <subjects-root>/runs --model <model-id> --platform ios --out <subjects-root>/scratch/<name>.json [--hide-same-test]
```

`--out` must be a new `.json` file outside this repository. The command exits 0 when a list was kept, 1 when none was, and 2 on a refusal.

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

This builds one page from the saved session transcripts: `<subjects-root>/viewer/author-runs.html`. It shows each run's timeline, cost, tool calls, refusals, the screen behind each call, the Python helper each call started, and the agent's reports and thinking as formatted text. It calls no model and sends nothing. The page holds screen text from the runs, so keep it out of this repository. Run the command again to add new runs. Tests: `python3 -B viewer/test_build_viewer.py`.

With `--serve` the command writes no file. It serves the same page at `http://localhost:54712/author-runs.html` (`--port` or `PORT` picks another port), to this Mac only, and the open page follows a run while it goes: it reads a run again when one of its files changes. A run counts as running while its segment is open and one of its files changed in the last 10 minutes.

Thinking text is the model's own summary. The app asks for it since 2026-12-14 (`thinking.display` in `src/options.ts`); runs made before that show only how long the model thought.

The app writes one line to `helper-calls.jsonl` in the run folder for each Python helper it starts once the gate has passed (`src/helper-trace.ts`): the command and its flags, start time, duration, exit code, and the error type or argparse's message when it failed. Typed text, stdin, stdout and stderr are not copied. Runs made before this file existed show only the helpers that left a tool result or a line in `author-steps.jsonl`.

## API key

The key comes from the process environment. This package does not read it from a file, from argv, or from the run folder, and it does not print it. The no-key tests do not need a key.
