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

## API key

The key comes from the process environment. This package does not read it from a file, from argv, or from the run folder, and it does not print it. The no-key tests do not need a key.
