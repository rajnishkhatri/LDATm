---
name: ldatm-author
type: skill
description: >-
  LDATm Stage 3 — Test Script Authoring. Reads approved intake.json (plus
  optional navigation-trace.json from ldatm-resolve) and drives a live Appium
  session to emit one flat, zero-model Python replay script in
  LDATm-subjects/runs/<run-id>/ that imports the versioned _ldatm/replay_runtime
  verdict oracle, with per-step locator-ladder rungs and author-meta.json
  provenance.
---

# LDATm Stage 3 — Author (`ldatm-author`)

> **Workspace binding.** Resolve `{{placeholder}}` tokens from `.ldatm/binding.toml`
> (or run `FIRST_RUN.md` auto-adapt if missing).

> **Record preservation (AC-0.4 / ADR 0018 G1).** Do NOT edit
> `tooling/ldatm-authoring-skill/`; that skill stays frozen as the closed MVP
> rehearsal artifact. All scripts and captures generated here stay strictly in
> `{{runs_dir}}/<run-id>/` outside this Git repository.

## Inputs (from `<run_dir>/`)

1. `intake.json` — specifies `test_source.path` (manual prose Markdown), `target`
   (Appium endpoint, binary, simulator UDID, reset script), `credentials.env_path`,
   and `policies` (`stop_loss_minutes`, `stop_loss_usd`, `on_unlocated_step`).
2. `navigation-trace.json` *(optional)* — human-grounded locators and crops from
   `ldatm-resolve`. When present, prefer its resolved rungs and locators first before
   probing remaining steps live. A step with `"action": "type"` replays
   `locator.input_text` after focusing the control. `text_input_redacted` is only
   the marker `"[typed]"` and is not the keystrokes.

## Closed locator ladder (Chain of Responsibility)

For each step in the manual prose test, drive the live Appium session using
`{{appium_python}}` and pick the **highest** rung that uniquely locates the target
control (ambiguous multi-match does not locate — drop to the next rung):

| Priority | Rung | Meaning |
|---|---|---|
| 1 (highest) | `id` | Unique accessibility id (`AppiumBy.ACCESSIBILITY_ID` / `resource-id`). |
| 2 | `text` | Unique visible label or text (`XCUIElementType*` label/name predicate). |
| 3 | `structural` | Scoped under a uniquely located parent container + child type/index. |
| 4 | `offset+under-tap` | Coordinate `(x, y)` + recorded `under_tap` element descriptor. |
| 5 (fallback) | `vision_crop` | Deterministic local ADR 0019 crop/OCR match via `{{vision_python}}` ONLY when rungs 1–4 leave a blind control unlocated and `{{vision_python}} != "<none>"`. |

## Helper loop (observe, act, finalize)

Drive the live session through `author_observe_act.py`. Do not reimplement the
uniqueness table, the settle, or the author-meta clocks in the agent.

1. `observe --run-dir <run_dir> --step-index N` writes `author-steps.jsonl` and
   the page source. Read the latest observe for that step. Commit a
   `candidate_id` that line marks `unique`. Do not invent a selector, and do
   not commit a weaker rung when `strongest_unique` is higher.
2. `act --run-dir <run_dir> --step-index N --candidate-id <id> --rung <rung> --gesture tap|type|scroll`.
   One gesture. A typed secret is `--text-env KEY`, read from
   `credentials.env_path` inside the process. Never put the secret on argv.
   Non-secret text uses `act --text`; a secret uses `--text-env` with a key name, never the value.
   The jsonl stores `text_input_redacted` `[typed]`.
3. When the prose step completes an operation, set `completion_claim` and name
   the finished-state pair in `author-plan.json`, after you observe the screen
   the tap leads to (AC-OA6.1). `finished_query` is a unique row on that screen
   (the success signal), and not a row on the step's own observe.
   Name `in_progress_query` only when you observed one (AC-IB1.2): it is a row on
   the step's own observe, or on an observe taken before that screen, and not a
   row on that screen (unique or ambiguous — a spinner need not be unique). Name
   the claim in the plan, not on `act`: `act` runs before that screen exists.
   When an in-progress query is named, replay fails a pass whose
   `in_progress_negation` is not true.
   **Arrival anchor (AC-IB1.1, AC-IB1.2).** When `act` reports
   `settle_outcome: departed`, the tap left its screen: set `arrival_query` on that
   plan step. It is a row unique on the screen the tap leads to, not a row on the
   step's own observe, and not a keyboard key; prefer a row the prose names.
   `stamp` and `finalize` refuse `arrival_missing` (no anchor) and `arrival_query`
   (an anchor that fails those checks). `deadline_s` (15 to 120, default 15)
   lengthens the wait only when that screen is slow. Replay waits for the anchor,
   and for a claimed finished row, after the gesture; a wait that ends at its bound
   fails the run with `arrival_timeout` or `finished_timeout`.
4. When the prose asserts a collection of N items, pass `--expected-count N`
   and `--end-state-block-query` chosen from the step's own observe (AC-H1.2).
5. When the step is a write and `completion_claim` is set, pass
   `--write-claim --server-check not_checked` unless a non-secret check was
   actually run. Do not substitute true or false for `not_checked`.
6. `finalize --run-dir <run_dir> --agent <cursor|claude> --model <model> --ledger {{subjects_root}}/ledger/authored.jsonl`
   writes the clocks, `runtime_sha256`, `rung_counts`, `stamped_by`, and
   `steps_sha256`. Do not type those measurement fields yourself. The replay
   script imports `replay_runtime` only. It must not import `author_observe_act`.
   On `authored`, finalize seals the run (AC-IB7.3): it writes
   `seal-manifest.json` (the hashes of what replay reads and what the test was
   authored from, `review: none`, and the eval version) and appends one line to
   the ledger, chained to the line before it. It refuses `ledger_missing` without
   `--ledger` and `ledger_chain_broken` when the chain does not verify; either
   leaves `status` not `authored`. The seal detects a change made after
   `authored`; it does not prove who wrote the test (AC-IB7.6). Finalize also
   records `terminal_anchor_unproven` when the last step's anchor names a row
   that neither the prose nor the test title names (AC-IB1.7); before Wave B
   this is recorded only.

## Stamp (`author-plan.json`)

Write `author-plan.json` in the run folder. It binds each prose step to a
`candidate_id` and `authored_rung` from the committed act. It does not carry a
selector. Then call `author_stamp.py stamp --run-dir <run_dir>`. The stamp is
the only writer of `<slug>.py` on this path. Do not hand-edit `<slug>.py`.

Do not type `script_sha256`, `ir_sha256`, `steps_authored`, or the helper
clocks (`started_at`, `finished_at`, `duration_s`). `author_stamp.py lint
--run-dir <run_dir>` checks the stamp. A lint failure is a re-stamp: change
`author-plan.json` and run `stamp` again.

When `intake.target.login_profile` is set, pass it on **every** stamp —
`author_stamp.py stamp --run-dir <run_dir> --profile <intake.target.login_profile>` —
even when the test prose never mentions signing in. The TC bodies begin already
on the signed-in My Site screen, but replay resets to a logged-out app, so the
pinned login profile is the only thing that carries replay from launch to the
signed-in screen; omit it and every My Site step misses at replay. The stamp
expands the profile into `SETUP_STEPS`; do not author the credential screen into
the test-body plan while that profile matches. A reason that begins
`login_profile_miss:` is a pin miss for this build — re-pin the profile with
`author_stamp.py pin-login`, not a cue to copy login steps out of
`author-plan.json`.

## Stop-loss & unlocated-control escalation (AC-3.1)

- Track `started_at` (ISO-8601 UTC) when Stage 3 begins.
- Enforce `policies.stop_loss_minutes` (default `60`) and `policies.stop_loss_usd`
  (default `$25`).
- If a required control cannot be located on rungs 1–5:
  - When `policies.on_unlocated_step == "resolve_studio"` and `navigation-trace.json`
    was not yet captured for that step: route to `ldatm-resolve` once.
  - Otherwise (or if stop-loss fires): stop immediately, write `author-meta.json`
    with `"status": "attempted_and_failed"` and `"failure_reason"`, emit no fake
    locator, and **never swap in a different test**.

## Output contract (AC-3.2)

1. **One flat replay script** `<run_dir>/<test-slug>.py` **plus the pinned oracle** (`CQ-H1`).
   `author_stamp.py stamp` writes the script. Do not hand-edit it:
   - Replays every step in order using `STEPS` with `"authored_rung"` frozen per step.
   - Makes **zero LLM / model calls** at replay time.
   - **Imports the shared verdict oracle** rather than re-implementing it. The script
     is flat *and* imports one versioned module: at author time, copy the pinned
     `{{helpers_dir}}/replay_runtime.py` into `<run_dir>/` and
     `import replay_runtime as rt`. Use `rt.outcome_of`, `rt.classify_write`,
     `rt.weaker`/`rt.RANK`, `rt.redact`, and `rt.build_docker_sql_cmd`/`rt.docker_exec_sql`
     for the verdict, cause class, deviation check, redaction, and any DB query —
     never a hand-rolled copy. Record the snapshot's sha256 + `skill_commit` in
     `author-meta.json` (`runtime_sha256`, `runtime_source`).
   - Reads credentials at runtime from `credentials.env_path` and redacts every secret
     value from stdout and `replay-log.jsonl` **through `rt.redact(...)`** (which also
     masks whitespace-stripped, URL-encoded and `base64(user:secret)` transforms).
   - Any DB/server-side query runs through `rt.docker_exec_sql(...)` so the secret
     passes via the child environment, never in argv (AC-H5.1).
   - Supports `--runs <N> --replay` writing per-run JSON lines to
     `<run_dir>/replay-log.jsonl`.
2. **`<run_dir>/author-meta.json`:**
   ```json
   {
     "run_id": "<run_id>",
     "started_at": "<ISO-8601Z>",
     "finished_at": "<ISO-8601Z>",
     "duration_s": 0.0,
     "status": "authored",
     "failure_reason": null,
     "script_path": "<test-slug>.py",
    "run_inputs": [],
     "agent": "<cursor|claude>",
     "model": "<model-name>",
     "skill_commit": "<git rev-parse HEAD>",
     "steps_authored": 0,
     "rung_counts": {"id": 0, "text": 0, "structural": 0, "offset+under-tap": 0, "vision_crop": 0},
     "used_navigation_trace": false,
     "runtime_sha256": "<sha256 of the vendored replay_runtime.py>",
     "runtime_source": "{{helpers_dir}}/replay_runtime.py"
   }
   ```

## Verdict oracle contract (AC-H1)

A PASS must be **earned by the end state**, not minted from "no step missed." The
emitted script MUST, for the test's terminal assertion:

1. **Gate `pass` on the success signal (AC-H1.1).** The terminal step defines a
   success signal (`wait_text`/`wait_id`, e.g. `Image Block. Row 1`). Pass the
   observed/not-observed result to `rt.outcome_of(...)` as
   `evidence["terminal_signal_defined"] = True` and
   `evidence["success_signal_observed"] = <bool>`. A terminal step MUST NOT fall
   through to `pass` on "no amber, no miss" — if the signal was not observed in its
   wait window, `rt.outcome_of` returns `fail`.
2. **Assert the end-state collection (AC-H1.2).** When the test asserts a
   gallery/collection of N items, read the editor `page_source` and pass
   `evidence["expected_count"] = N`, `evidence["end_state_block_present"] = <bool>`
   (the expected block(s) present) and `evidence["end_state_image_cells"] = <int>`
   (image-cell count). `rt.outcome_of` fails the run when the block is absent or the
   cell count is `< N` — never accept "N picker thumbnails were tappable" as proof.
3. **Honest unevaluated telemetry (AC-H1.3).** Initialise outcome fields that may
   never be evaluated (`post_created`, `confirmed`, `upload_visible`) to `None`, not
   `False`. Emit them with `rt.honest(value, checked=<bool>)` so a field that was
   never checked serializes as `null` ("not_checked"), never a default that reads as
   "checked and negative."
4. **The success signal marks the finished state.** When the test's prose waits
   for an operation to complete, the success signal MUST be one the app shows only
   after that operation has completed, not one it shows as soon as the operation
   starts. In the same wait window, check that the app's in-progress indicator for
   that operation (a progress bar, an activity indicator, a pending status label)
   is gone; if that indicator remains on screen when the window ends, set
   `evidence["success_signal_observed"] = False`. Text that is on screen before the
   operation completes, such as a navigation-bar title or a newly inserted
   placeholder, is not proof on its own.

The classification of a failed/deviated run is delegated to `rt.classify_write`
(seven-way, evidence-based) and `rt.outcome_of` (which keeps a deviation `amber`
unless a token-bound reviewer approval promotes it — see `ldatm-replay`). The script
never hardcodes a cause, a verdict, or any secret / APP-1 string.

## Portable script (AC-MB5.1)

The script takes its run folder from its own file location. At run time it reads
the app path, simulator id, Appium URL, reset script, and credentials path from
that folder's `intake.json`. It contains no absolute path to a run folder or an
app bundle. `author-meta.script_path` is the script's file name.

## Run inputs (AC-MB5.5)

Any other run-scoped input is read from a file in the run folder. `author-meta.json`
names those files in `run_inputs`.

## Replay row fields (AC-MB1.4)

Every replay row carries `terminal_signal_defined`, `success_signal_observed`, and
`evidence_gaps` when that list is non-empty. The list comes from
`rt.evidence_gaps(records, evidence)`.

## Failure source (AC-MB5.3)

If a replay ends `fail` or `amber` while the session is alive, save the live page
source once, at the first failing or amber step, to
`<run_dir>/failure-sources/run-<n>.xml` and record `failure_source_path` on the row.
If the session is dead, `failure_source_path` is null. A session is alive unless the
row's cause is `session_crash`. The capture is one bounded attempt and does not
change the result or the cause.

## No-progress bound (AC-MB5.4)

The helper counts attempts. It stops the next `observe` or `act` after 3 failed
`act` lines for one step, after 8 minutes on a step with no commit, or after
`policies.stop_loss_minutes` (default 60) from the first stamp in the run.
When `policies.on_unlocated_step` is `resolve_studio` and the trace has no step
with that index, the helper exits `4` and the reason begins `resolve_studio:`.
Do not set `author-meta.status` yourself on that path. Otherwise the helper
writes `author-meta.json` with `status` `attempted_and_failed` and a
`failure_reason` beginning `no_progress:`. A helper result that begins
`no_progress:` or `resolve_studio:` ends the stage. Do not count the strikes
yourself, and never swap in a different test.
