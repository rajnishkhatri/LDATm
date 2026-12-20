# Fixture run folders for the stage runner

Hand-written for task `SR14` of `docs/sdd/plans/ldatm-stage-runner.tasks.md`. Every value in them is made up: nothing
here came from a run. `test/support/run-fixtures.ts` lists each folder with the route, the open pause and the stage
reached that its row of the routing table (spec `ldatm-stage-runner`, DR-SR1) expects.

- A folder's name is its run id. `ios-` and `android-` folders differ only in what the intake names as the target and
  in what provisioning left: `ready` for iOS, `deferred_android` for Android, which is what the intake helper writes
  for Android today.
- The two digits are the row of DR-SR1. Rows 3a, 6, 9 and 10 have two folders each. `04-walkthrough-done` is row 4's
  folder with its trace file there, which row 5 then routes.
- The three `skill-` folders have the shape the skill path leaves: no `server-state.json`, no events file, and an
  agent label that is not the app's.
- `intake.json`, `author-meta.json`, `verdict.json` and `navigation-trace.json` start from the good examples in
  `schema_check.py`, and `schema_check.py check` accepts each. The Author states follow `stage_contract.py`'s own
  examples, and the replay row follows `report_build.py`'s selftest.
- `intake-approved.sha256` is the helper's own hash of the intake beside it. Change an approved field of an
  `intake.json` and the hash no longer matches.
- `glance-csrf.token` holds a made-up word, not a secret.

**What these folders are not.** No authored folder is sealed: a seal binds the prose file by its absolute path and a
copy of `replay_runtime.py`, so it can't be a file in a repository. A test that needs a sealed run builds one in a
temporary folder with `stage_contract.py example authored`. No folder holds step rows, a session file, review files or
an events file: their shapes have no schema, and the routing function doesn't read them.
