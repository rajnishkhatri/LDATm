---
name: ldatm-view
type: skill
argument-hint: "[words from a run id]"
description: >-
  Rebuild the local page of LDATm Author app runs and open it: each run's
  timeline, cost, model turns and thinking, tool calls, the Python helper behind
  each call, refusals, pauses, and the phone screen the agent saw. In the Claude
  desktop app the page is live and follows a run while it goes. Use when someone
  types /ldatm-view, or asks to see, open, refresh, watch or visualize the author
  runs, a run's trace or timeline, its tool calls or helper calls, or what a run
  cost.
  Name a run with words from its id, such as "aa60 attempt7"; with none, the
  newest run opens. Calls no model itself and changes no run. Do NOT use to
  author a test (ldatm-author), for a replay verdict (ldatm-report), or to note
  why runs fail (eval-analyze).
---

# View the Author app's runs (`ldatm-view`)

The page has two forms. Served (step 2, desktop app), it is live: it follows a
run while it goes and needs no rebuild. The saved file is a snapshot, so rebuild
it each time: a run made since the last build is not in it.

Run words given with the command: $ARGUMENTS

## 1. Build

From the workspace root, with `{{python_cmd}}` and `{{subjects_root}}` from
`.ldatm/binding.toml`:

```bash
{{python_cmd}} tooling/ldatm-app/viewer/build_viewer.py --subjects-root "{{subjects_root}}" --run "<run words>"
```

Leave `--run` out when no run was named. If the binding file is missing, ask for
the subjects workspace path rather than guessing it.

It prints one JSON line. `out` is the page, `run` is the run to open, and `page`
is the address to open under the preview server. `page` changes with every
build, because a browser keeps showing its saved copy of an unchanged address.

With no run named, `run` is the newest run, which is the one to watch while the
Author app works.

If `run` is null, no run id holds all those words. The page was still built:
open it at the list of runs and say that nothing matched.

## 2. Open

- **Claude desktop app:** start the `ldatm-author-runs` entry of
  `.claude/launch.json` with the Browser pane's `preview_start`, go to
  `http://localhost:<port>/<page>` with the port `preview_start` gives (54712
  unless it was taken), and show the pane. The page says "Live" at the top right.
  If it says "Built" and a time, an older server answered: open the address of
  the one you started.
- **Anywhere else, or if that address doesn't load:** run `open "<out>"` on
  macOS, or give the person the path. This is the snapshot. It opens at the list
  of runs, so name the run to pick. For the live page, run the command in step 1
  with `--serve` in place of `--run` in the background and open the address it
  prints.

## 3. Report

Say in a line or two which run is open and how many runs the page holds. Mention
`without_transcript` or `screenshots_failed` only when it isn't 0. The person
came to look at the page, so don't describe it or analyze the run unless asked.

A run can also be read from the `run-events.jsonl` the Author app writes in its
run folder. A run that has that file and no SDK transcript is still listed, and
its page shows, from that file alone, its stages, model turns and thinking, tool
calls with their inputs, refusals, pauses and resumes. The page says once, at
the top of the run, what that file doesn't hold: a tool's result and the screen
it names, tokens, the model the API served, the cost of each turn, the prompt
sent and Claude Code's reminders. Its cost is the sum of its stage rows. A run
with both sources is joined: a turn's words and a call's input come from the
events file, and results, tokens and costs from the transcript. A turn or call
found in only one source is still shown and counted in the printed `unmatched`,
which is worth a mention only when it isn't 0.

## Keep it private

The page holds prompts and screen text from the runs. It stays in the subjects
workspace: don't copy it into this repository, publish it or send it anywhere.
