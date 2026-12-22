# The console's fixtures

Everything here is made up and was written by hand. Nothing was copied from a run folder or from the subjects
workspace, and no test reads either. The model names, the agent names, the paths and the token files' values are
stand-ins.

## `runs/`: eighteen run folders

One folder for each row of the plan's section 3 (`docs/sdd/plans/ldatm-console.plan.md`). Each holds the files a run
folder of that kind holds: the events file where an app run wrote one, the step file, the intake, the Author's meta
and pause files, the forms' files, the replay log and the verdict.

| Folder | What it is |
|---|---|
| `app-author-running` | An app run in the middle of the Author stage: thinking, three turns, a refused call, four device steps |
| `app-ask-open` | An app run stopped at a question, its form served |
| `app-ask-answered` | The same question answered over three turns: free text, asked again, confirmed. The run went on |
| `app-review-open` | An app run stopped for a review of three items |
| `app-pass` | A finished run with a verdict of pass |
| `app-failed-cap` | The Author stage reached its limit of turns |
| `app-infra` | The device stopped answering |
| `app-crashed` | The runner stopped on an error |
| `app-refused` | The Author stage's entry check refused the folder. No model call was made |
| `app-replay-failed` | Authored, then step 3 of 6 failed in replay. A verdict of fail |
| `skill-path-authored` | A skill-path run: no events file, a walkthrough, an authored script, a replay log |
| `skill-path-ask-open` | A skill-path run stopped at a signed question |
| `android-author-running` | An Android run in the Author stage. Its intake defers provisioning |
| `intake-waiting` | Only the intake form's state file and its token: the intake waits for approval |
| `damaged` | An events file with a row of an unknown type, a row of an unknown schema and a cut last line; a step that names a screen which isn't there |
| `runner-made` | A run the stage runner made: intake rows before the run card, and rows for replay and report |
| `walkthrough-needed` | An approved intake that wants a walkthrough, and no trace |
| `retry-waiting` | Provisioning failed and the retry-or-stop page was offered |

No picture is committed. `tests/pictures.py` makes each folder's screens, one colour each, in the temporary copy a
test works on: `python3 -B tests/pictures.py <folder name> <the copy>`. The damaged folder gets none on purpose.

A test never works on these folders themselves. `tests/bench.py` copies them (`Copies`, `copy_of`).

## `golden/`: the rows each folder must give

One file for each folder: the console rows of the spec's DR-CN4 that the projection must give for it, in order, when
every page's address answers. Each was written by hand from the fixture folder, DR-CN3, DR-CN4, DR-CN5 and the plan's
section 4. None was printed from the code. `tests/test_golden.py` compares them (FF-32.9) and never writes one.

When the projection and a golden file differ, read the difference and decide by the spec which side is wrong.

## `samples/`

Sample command outputs for the ports notice. See its own README.
