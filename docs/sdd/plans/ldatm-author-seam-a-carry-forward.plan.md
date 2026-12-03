---
type: plan
title: 'Plan: ldatm-author Seam A stamp and hash-pinned login / carry-forward'
description: >-
  Architecture and file-level plan for the SPEC-OK light spec
  ldatm-author-seam-a-carry-forward. Least machinery that satisfies AC-SA0..AC-SA6.
  No ADR. Tasks are in the sibling tasks file.
tags: [sdd, plan, mobile-test-automation, ldatm-skills, authoring, measurement]
---

# Plan: Seam A stamp + carry-forward

**Status: PLAN-OK 2026-12-03.** Law: [`../specs/ldatm-author-seam-a-carry-forward.spec.md`](../specs/ldatm-author-seam-a-carry-forward.spec.md) (SPEC-OK the same day; `CQ-SA1`..`CQ-SA5` signed). Handoff: [`ldatm-author-seam-a-carry-forward.handoff.md`](ldatm-author-seam-a-carry-forward.handoff.md). Tasks: [`ldatm-author-seam-a-carry-forward.tasks.md`](ldatm-author-seam-a-carry-forward.tasks.md).

Binding constitution is `.cursor/rules/architecture-principles.mdc`. This workspace has no separate eight-invariant checklist (`methodology_source` is `<none>`). The check below uses the principles that rule names: single responsibility, dependency inversion, open/closed, testability, security, maintainability. `check_gate` is `python3 tooling/skill-sync/skill_sync.py check`. `test_gate` is `<none>`; the practical regression gate remains `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py`.

No ADR. The stamp template emits the gesture loop into the flat file. `replay_runtime.py` gains no step walker. A task that cannot meet the criteria without that walker stops and an ADR is raised. Dir-D5 and Dir-D6 stay off the board.

---

## 1. Design choices (least machinery that satisfies the criteria)

| Choice | What it buys | Simpler option considered, and what it loses |
|---|---|---|
| Two modules, as the spec's G1. `author_stamp.py` owns merge, emit, lint, and `pin-login`. `author_carry.py` owns the pin check and the copy. No third schema module. | One writer of `<slug>.py` on the author path, and one writer of `carried_from`. | A schema package beside the two commands. Another file to import, and no criterion asks for it. |
| Stamp merges in memory, writes `author-ir.json`, then emits from that object. Locator payloads are re-derived with `ladder_index` from the stored page source. The plan cannot supply them. | CQ-SA1. `candidate_table` keeps its current row. The structural dict is computed at stamp time, where `structural_locator` already lives. | Trusting a selector string in `author-plan.json`. That reopens the invented-selector path AC-OA4 closed. |
| The gesture loop is one string template inside `author_stamp.py`, copied into every flat script. The script imports `appium` and `replay_runtime`. It does not import `author_stamp` or `author_observe_act`. | CQ-H1 and AC-SA0.4. Replay stays the flat file plus the oracle that already ships. OA61's hand-emitted resolvers stop being the authoring path. | Moving the loop into `replay_runtime`. That is Dir-D5 and needs an ADR relating ADR 0016 and ADR 0020. |
| `finalize` keeps every existing refusal and adds the stamp gate. `stamped_by` stays `author_observe_act`. Stamp writes `script_stamped_by` = `author_stamp`. | AC-SA0.2 and AC-SA2.1. Helper clocks and the observe/act stamp stay the helper's. The script stamp is a different key, so the two writers do not share a field. | Replacing `stamped_by` with `author_stamp`. The observe/act selftest and AC-OA2.4 would change meaning. |
| Carry computes the three pins from source files. A source meta hash is checked only when that key is already present. A script with no `ir_sha256` is eligible. | CQ-SA3 and CQ-SA5. OA61 scripts can be adopted. A debug rebuild does not change the lookup. | Requiring `ir_sha256` or `tree_sha256` before copy. The first refuses the reuse this package exists to make honest. The second refuses every debug rebuild. |
| Login profile is a JSON file the caller names under the subjects root. `ir_sha256` is the sha256 of the canonical `steps` array. `login_profile_sha256` is the sha256 of the profile file. | AC-SA5. The file can contain its own `ir_sha256`. The whole-file hash is a different field. | Hashing the whole file into `ir_sha256`. The field would have to hash a document that includes itself. |
| `measure_authoring` grows fields. `report_build.authoring_window` is not edited. | AC-SA0.3 and AC-SA6. The carried window stays the report's definition. | Teaching the report a second clock. Phase sums would become an official number AC-SA6.3 forbids. |
| Official batch driver stays in the subjects workspace. The in-repo proof is the selftest on temporary folders. | AC-SA6.4. This repository gains no run artifact. | Copying the driver here. The next batch would commit screenshots and page source. |

No new library. Stamp and carry import the standard library plus `ladder_index` and `schema_check`. They do not import `author_observe_act`, `urllib`, or `appium`. `finalize` may import `author_stamp.lint_text`. That arrow points from the session helper to the stamp, and it does not point back.

---

## 2. Component responsibilities

Single responsibility: each module owns one reason to change.

| Module | Owns | Does not own |
|---|---|---|
| `author_stamp.py` (new) | Merge of plan + jsonl + stored XML; `author-ir.json`; the flat-script template; `lint`; `pin-login` | Which row the prose means; session boot; the verdict; whether a prior script may be copied |
| `author_carry.py` (new) | Exact pin check; copy of script bytes and `replay_runtime.py`; `carried_from` | Emitting a script from an IR; calling `finalize`; writing `verdict.json` |
| `author_observe_act.py` | Existing observe, act, settle, breaker. `finalize` success path revised. `measure_authoring` identity fields | Selector strings; the template |
| `ladder_index.py` | `candidate_table`, `structural_locator` | Stamp policy |
| `schema_check.py` | `_looks_secret`, already imported by the observe helper | A new schema file |
| `replay_runtime.py` | The oracle surface named in AC-SA0.4 | A step walker |
| `report_build.py` | `authoring_window`, unchanged | Stamp hashes |
| `ldatm-author` skill prose | Write `author-plan.json`, call `stamp`, re-stamp on lint failure, pass the login profile when the prose signs in | Counting strikes or typing helper clocks |

Dependency direction: stamp and carry depend on `ladder_index` and `schema_check`. `finalize` depends on `author_stamp.lint_text`. The oracle depends on none of them. Carry does not depend on stamp. A carried script is bytes, not an IR.

Open/closed: a run with no `author-ir.json` fails `finalize` closed. Existing observe, act, settle, breaker, and session tests stay. The current finalize happy path, which sets `authored` with no stamp, is the path AC-SA2.1 revises. That one fixture changes. `authoring_window` stays.

---

## 3. Record shapes (writers named)

All run-folder artifacts and the login profile live under a subjects root. None are committed here. Canonical JSON is `json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"`.

**`author-plan.json`** — written by the model. One object, key `steps`, an array. Each step has `step_index`, `prose`, `candidate_id`, `authored_rung`, and the optional fields `precondition_query`, `text`, `text_env`, `completion_claim`, `finished_query`, `in_progress_query`, `expected_count`, `end_state_block_query`, `write_claim`, `server_check`. No selector payload, no gesture, no settle numbers. A type step carries `text` or `text_env`, not both, and not neither (AC-SA1.4).

**`author-ir.json`** — written only by `stamp`, and only after AC-SA1 passes. `steps` is the merged array. Each step copies the plan's semantic fields, then adds `gesture`, `match_count`, `min_polls`, `deadline_s` from the committed act, and `selector` from `ladder_index` or, for `vision_crop`, the path already on the act line. `setup_steps` is the expanded profile steps, or `[]`. `ir_sha256` in author-meta is the sha256 of this file's bytes. An empty `steps` array is a refusal and writes nothing: zero committed acts never become a script.

Selector objects the stamp may write:

| Rung | Payload | Source |
|---|---|---|
| `id` | `{"kind":"id","node_id":...}` | Re-derived row, and that rung is `unique` |
| `text` | `{"kind":"text","text":...}` | Re-derived row, and that rung is `unique` |
| `structural` | `{"kind":"structural","parent_id","parent_type","child_type","index"}` | `structural_locator` on the element `candidate_table` numbered with that `candidate_id` |
| `offset+under-tap` | `{"kind":"offset+under-tap","bounds":{x,y,width,height}}` | Re-derived row |
| `vision_crop` | `{"kind":"vision_crop","path":...}` | The act line's `vision_crop` |

The element match re-runs `candidate_table` on the observe's `page_source_path`. The plan's `candidate_id` must equal a row that the committed act also names, and the rung must be `unique` and no weaker than `strongest_unique`. A stored page source that cannot recover the payload refuses.

**`<slug>.py`** — written only by `stamp` on the author path, or copied byte-for-byte by `carry`. The file name is the bare `author-meta.script_path` (`flow.py`, not a path). Stamp refuses when that value is missing, absolute, or contains a separator, and when it is `replay_runtime.py`. The template:

- sets the run folder from `Path(__file__).resolve().parent`
- reads `intake.json` at run time for the app path, simulator id, Appium URL, reset script, and credentials path
- contains no absolute run-folder path and no `target.app_path` literal
- defines `SETUP_STEPS` and `STEPS`
- resolves only the authored rung's payload, then performs that gesture
- on a set `precondition_query`, fails the replay when that row is absent, and does not skip the step or take an else branch
- reads a `text_env` value from the credentials file inside the process and never from a literal the profile stored
- calls `replay_runtime.outcome_of`, `evidence_gaps`, `redact`, `honest`, and `classify_write`
- writes `setup_steps` and `steps` on the replay row
- saves one failure-source page to `failure-sources/run-<n>.xml` when the session is alive at the first fail or amber (AC-MB5.3)
- calls `docker_exec_sql` for a DB query and does not open a database for `server_check` `not_checked`
- accepts `--runs` and `--replay`

The template is generic. It does not embed a subject-specific publish or trash flow. A server check that is the string `not_checked` stays that string on the evidence. A secret-like descriptor never reaches the template because stamp already refused.

**`author-meta.json` keys this package adds.** Stamp writes `script_path` (the bare name), `script_stamped_by` = `author_stamp`, `script_sha256`, `ir_sha256`, and `login_profile_sha256` (`null` when no profile). Stamp does not set `status`, clocks, `steps_authored`, or `stamped_by`. `finalize` on success keeps `stamped_by` = `author_observe_act`, sets `status` `authored`, and sets `steps_authored` to the number of steps in `author-ir.json`. A caller-supplied `steps_authored` is overwritten. If `carried_from` is already set, `finalize` exits 2 before any write and leaves the file bytes unchanged.

**Login profile** — written only by `pin-login`, outside the git checkout and under the subjects root the caller names. Default root when `--subjects-root` is omitted: `~/Documents/LDATm-subjects`. Selftests pass a temporary root. The file holds `steps`, `runtime_sha256` (sha256 of the bundle `replay_runtime.py`, computed by the command), `tree_sha256` (the caller names the build), and `ir_sha256` (sha256 of the canonical `steps` array). A type step needs `text_env` and must not also carry `text`. No credential value is written. `login_profile_sha256` on the run meta is the sha256 of this file.

**`carried_from`** — written only by `carry`, as an object `{source_run_id, prose_sha256, runtime_sha256, script_sha256}`. `carry_build_tree_sha256` is copied from the target intake's `target.build.tree_sha256`, or `null` when the intake has none. The rest of author-meta is the source meta plus those two fields.

Exit status for stamp, lint, pin-login, and the revised finalize. Carry uses the same numbers and also prints the result code in §4.

| Exit | When |
|---|---|
| 0 | Success |
| 2 | Contract refusal: bad plan, lint, login pin miss, pin-login destination, finalize stamp gate, carried meta frozen |

Stdout for `stamp`, `lint`, and `pin-login` is one JSON object and nothing else: `{"result":"ok"}` or `{"result":"refused","reason":"..."}`. A login pin miss uses a reason that begins `login_profile_miss:`. The object contains no credential value, env file contents, or page-source text.

---

## 4. Carry result codes (first match wins)

`author_carry.py carry --source <run> --target <run>`. The only mode is exact. `--mode exact` is that mode. Any other `--mode` is unknown.

| Order | Condition | `result` |
|---|---|---|
| 1 | `--mode` is present and is not `exact` | `pin_miss` |
| 2 | Target intake is missing, or `provision.status` is not `ready` | `target_not_ready` |
| 3 | Target run id equals the source run id, either run folder is missing, `test_source.kind` is not `prose`, or the prose file, the source script, or the source `replay_runtime.py` is missing. The source script means exactly one `*.py` other than `replay_runtime.py` | `pin_miss` |
| 4 | Target contains any `*.py` | `target_occupied` |
| 5 | Source `verdict.json` is missing or `verdict` is not `PASS` | `not_green` |
| 6 | Source `provenance.script_portable` is not `true` | `not_portable` |
| 7 | Target prose sha256 differs from the source prose sha256, or source meta already has `runtime_sha256` or `script_sha256` and that value differs from the source file | `hash_mismatch` |
| 8 | Otherwise | `hit` |

A hit copies the source script bytes and the source `replay_runtime.py` bytes, and writes author-meta as §3 describes. It does not copy intake, `.env`, `replay-log.jsonl`, `verdict.json`, or page source. It does not call `finalize` and does not write a verdict.

Stdout is one JSON object. A hit is `{"result":"hit","source_run_id":"<id>"}`. A refusal is `{"result":"<code>"}`. Neither object contains credential values, env file contents, or selector text.

These three mappings are plan choices. The spec requires a refusal and one of the seven names; it does not assign same-run, a missing pin file, or an unknown mode to a name. `pin_miss` is that name. A source meta hash is consulted only when the key exists, so a green script with no `script_sha256` and no IR still hits when the prose, runtime file, and script file pins match (AC-SA4.5).

---

## 5. Measurement

`measure_authoring` still returns the AC-OA7.2 fields. It adds `window_status`, `script_sha256`, `ir_sha256`, `login_profile_sha256`, `script_produced_by`, and `carry_pin_complete`.

Phase fields stay null and `phases_status` stays `not_recorded` when the jsonl is missing, unreadable, or its sha256 differs from `steps_sha256`. The new identity fields are still filled from files that exist. A missing file yields `null`, never `0`.

`window_status` is `verdict.json`'s `authoring_window.status` when that object exists, otherwise `null`. `official_seconds` stays the window's `seconds` only when `window_status` is `ok`. A `carried` window keeps null seconds.

`script_produced_by` is `carry` when `carried_from` is present, including a string. It is `stamp` when `carried_from` is absent and `script_stamped_by` is `author_stamp`, `script_sha256` matches `<slug>.py`, and `ir_sha256` matches `author-ir.json`. Otherwise it is `unknown`. Carry wins when both a copied stamp and `carried_from` are present, so a carried stamped script is not counted as a fresh stamp in DR-SA1. That precedence is a plan choice; the spec names both conditions and does not order them.

`carry_pin_complete` is true only when `carried_from` is an object and its three hashes match the target prose bytes, the target's vendored runtime, and the target script. A hand-written string stays a carried window and yields `carry_pin_complete` false.

`informal_copy` stays `null` unless the caller passes a set of earlier script hashes. Then it is true when `carried_from` is absent and the script hash is in that set, otherwise false.

The subjects-workspace driver, written after this lands on a clean tree, calls `measure_authoring` and records each `carry` stdout object. It reports the seven carry counts, login profile hit / miss / absent, and the split of `window_status` `ok` versus `carried`. It is not copied into this repository. A results note that states a figure cites that driver's sha256 and tags the figure indicative.

---

## 6. File-level touchpoints

Paths under `tooling/ldatm-skills-bundle/` unless noted.

| Path | Change | AC |
|---|---|---|
| `_ldatm/author_stamp.py` | **New.** `stamp`, `lint`, `pin-login`, `lint_text`. Selftest on temporary folders and the studio fixture XML. No socket. | AC-SA1, AC-SA2.3, AC-SA2.4, AC-SA2.5, AC-SA5 |
| `_ldatm/author_carry.py` | **New.** `carry` and the §4 table. Selftest on temporary folders. | AC-SA4 |
| `_ldatm/author_observe_act.py` | `finalize` requires the stamp, refuses a frozen `carried_from`, sets `steps_authored` from the IR, and calls `lint_text`. `measure_authoring` gains §5. The old happy-path fixture that expected `authored` without a stamp is replaced. Observe, act, settle, breaker, and session cases stay. | AC-SA0.2, AC-SA2.1, AC-SA2.2, AC-SA6 |
| `_ldatm/run_selftests.py` | `HELPERS` and the PASS line gain `author_stamp.py` and `author_carry.py`. | AC-SA0.1 |
| `ldatm-author/SKILL.md` | Write `author-plan.json`, call `author_stamp.py stamp`, treat lint failure as a re-stamp, do not hand-edit `<slug>.py`, do not type `script_sha256`, `ir_sha256`, `steps_authored`, or the helper clocks. Keep the AC-OA6 checklist and the `no_progress:` / `resolve_studio:` stop. When the prose signs in, pass the profile and do not put the credential screen in the test-body plan while that profile matches. | AC-SA3, AC-SA5.4 |
| `.cursor/skills/ldatm-author/` and `.claude/skills/ldatm-author/` | Not edited by hand. `python3 tooling/skill-sync/skill_sync.py fix` then `check`. | AC-SA0.1 |

`replay_runtime.py`, `report_build.py`, `ladder_index.py`, and `schema_check.py` are not edited. `tooling/ldatm-authoring-skill/` is not a touchpoint. No schema file is added. No file under `batch-20261203-164918` or `batch-20261128-201141` is rewritten.

---

## 7. Order, and what may run in parallel

```text
author_stamp.py ─────────────► finalize revision + measure_authoring
author_carry.py (own file) ──► may proceed beside the stamp
both done ──► ldatm-author skill prose + skill_sync
merged to a clean tree ──► subjects driver and a fresh batch (not a file in this repository)
```

Carry shares no file with the stamp, so those two modules may proceed at the same time. Finalize and the measure fields share `author_observe_act.py` and wait until `lint_text` exists. Skill prose waits until the selftest calls the real subcommands, so the checklist names real arguments. The batch waits on a committed skill tree. A live run from a half-edited checkout would stamp `skill_tree.dirty` and could not enter DR-SA1.

**One branch. No second worktree in the default plan.** Device work starts only after the helpers are on the clean tree. A second session may take `author_carry.py` only if the owner asks for it. It must not take `author_observe_act.py`.

**Serial for a mechanical reason:** anything that boots the one simulator. The selftests do not. The fresh batch does.

---

## 8. Migration

Existing run folders stay valid. They have no `author-ir.json`. `finalize` on those folders exits 2 and does not set `authored`. `measure_authoring` returns `script_produced_by` `unknown` and null hashes. `authoring_window` is unchanged, so a historical `carried_from` string still yields `carried` with null seconds.

The observe/act finalize selftest that plants a jsonl and expects `status` `authored` is updated. The replacement plants an IR, a script, and matching stamp hashes, and still asserts `stamped_by`, the helper clocks, `steps_sha256`, and the runtime copy. Observe, act, settle, breaker, and session assertions stay as they are.

OA61 folders are not rewritten. Carry may adopt one later, into a new run, when the pins match.

No backfill of `carried_from`. No new gap code.

---

## 9. Risks the plan accepts

| Risk | Why it is accepted | Where it shows up |
|---|---|---|
| The model binds a unique row to the wrong prose step | The table proves the row was unique. It does not prove it is the control the prose named. | Spec §5 residual |
| The model supplies non-secret `text` that is not what was typed | The jsonl stores only `[typed]`. | Spec §5 residual |
| An agent rewrites `<slug>.py` and `script_sha256` together | Byte identity catches an edit that forgets the hash. Lint still refuses a forbidden import, a missing `outcome_of`, and a secret-like literal. A signature would be a new mechanism. | CQ-SA2 |
| A hand-written `carried_from` string still yields a carried window | AC-MB4.1 stays. `carry_pin_complete` records that the object is absent. | AC-SA6.2 |
| The template is a large string, and a bug is fixed by editing the stamp and re-stamping | That is the signed repair. A one-off patch in one script would recreate the OA61 emit path. | CQ-SA2 |
| `script_produced_by` prefers `carry` over `stamp` | A copied stamp must not inflate DR-SA1. The carry stdout counts remain the hit ledger. | §5 |
| Same-run, a missing pin file, and an unknown mode share `pin_miss` | The spec's seven names have no eighth code. The condition is still a refusal that writes nothing. | §4 |
| Login `ir_sha256` hashes the steps array | The profile file also stores that hash, so it cannot be the hash of the whole file. The whole file is `login_profile_sha256`. | §3 |
| Emitted scripts still import Appium | The flat file is the runner. The oracle is not. | AC-SA0.4 |

---

## 10. Constitution check

| Principle | How this plan applies it |
|---|---|
| Single responsibility | §2. The model, the stamp, the carry command, and the oracle change for different reasons. |
| Dependency inversion | Stamp and carry depend on `ladder_index` and the secret check. The oracle depends on neither. Finalize depends on lint, and the stamp does not depend on the session helper. |
| Open/closed | The authoring window and the existing gap codes stay. The new finalize rule is an added gate in front of the old success write. |
| Testability | Temporary folders, fixture XML, no simulator in `run_selftests.py`. The batch is the only live proof, and it stays outside this repository. |
| Security | Secret-like IR and profile literals refuse. `text_env` is a key name. Stamp does not read `credentials.env_path`. The profile lives outside git. No new human gate, so the Glance token binding is untouched. |
| Maintainability | One template, one carry table, skill copies generated by `skill_sync`. Two stamp keys (`stamped_by`, `script_stamped_by`) so the writers do not overwrite each other. |

Interface segregation shows up as separate subcommands. A caller that only lints does not merge. A caller that only carries does not stamp. A caller that finalizes does not open a session.

No style change: this stays one process on one machine. The emitted script talks to Appium on localhost, as today's flat scripts already do. No new service boundary, so there is no new consistency or partition choice.

---

## 11. What PLAN-OK unlocks

The task list [`ldatm-author-seam-a-carry-forward.tasks.md`](ldatm-author-seam-a-carry-forward.tasks.md) is the Stage-3 breakdown. Ids `SA10`–`SA90`. Implementation starts after that list is signed and the Stage-4 analyze pass is clean. Both are recorded in the task file. Implementation has not started.
