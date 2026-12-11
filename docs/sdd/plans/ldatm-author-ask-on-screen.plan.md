---
type: plan
title: 'Plan: try the likeliest item, lock what works, ask on the screen only when blocked, and derive the views'
description: >-
  Architecture and file-level plan for the SPEC-OK spec ldatm-author-ask-on-screen,
  in six waves. Wave 1 lands the run-time rules whole, as a pure helper module that
  mirrors the executable model rules.py and is checked against it trace by trace,
  then wires it into observe, act, stamp, route, finalize and the app. Wave 2 adds
  the on-screen ask form with screenshots and the lost device. Wave 3 adds the
  device ask and the wrong_tap answer. Wave 4 adds the start record's checks, the
  three derived views and the fingerprint. Wave 5 adds the assist and setup-row
  limits and the fragile rung. Wave 6 adds the locator memory and the reject per
  lock. Proposes ADR 0023. PLAN-OK 2026-12-10.
tags: [sdd, plan, mobile-test-automation, ldatm, author, human-in-the-loop]
---

# Plan: try first, lock what works, ask on the screen, derive the views

**Status: PLAN-OK 2026-12-10** by the owner, who answered "Approve as recommended": the five questions of §14 take their recommended answers. Agent-drafted the same day. Law: [`../specs/ldatm-author-ask-on-screen.spec.md`](../specs/ldatm-author-ask-on-screen.spec.md) (SPEC-OK 2026-12-10). Normative model of the run-time rules: [`../specs/ldatm-author-ask-on-screen.rules/`](../specs/ldatm-author-ask-on-screen.rules/rules.py) (`rules.py`, `tables.py`, `tests.py`, `explore.py`). The spec amends by reference [`../specs/ldatm-author-intent-binding.spec.md`](../specs/ldatm-author-intent-binding.spec.md), whose plan is [`ldatm-author-intent-binding.plan.md`](ldatm-author-intent-binding.plan.md). Arm C policy: [`ldatm-author-intent-binding.permission-policy.md`](ldatm-author-intent-binding.permission-policy.md). ADR: [`ADR 0022`](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) (Accepted); §12 proposes ADR 0023.

The binding constitution is `.cursor/rules/architecture-principles.mdc`. `methodology_source` is `<none>`, so §15 checks that rule's principles. `check_gate` is `python3 tooling/skill-sync/skill_sync.py check`. `test_gate` is `<none>`. The practical gates are the helper selftests (`run_selftests.py`), the rules conformance check (§4), and the app's no-key tests (`npm run typecheck` and `npm test` in `tooling/ldatm-app/`).

Paths are under `tooling/ldatm-skills-bundle/_ldatm/` unless noted. App paths are under `tooling/ldatm-app/`. Line numbers were read on 2026-12-10 at commit `a9ebdc7`; they drift, so each one names its function too.

Nothing in this plan touches `tooling/ldatm-authoring-skill/`, the replay script's template, the replay functions of `replay_runtime.py`, the seal's file list or `enforce_breaker` (AC-AS11.3).

---

## 1. Design choices (least machinery that satisfies the criteria)

| Choice | What it buys | Simpler option considered, and what it loses |
|---|---|---|
| **The helper mirrors `rules.py`; a conformance check proves it, trace by trace.** A new pure module, `author_walk.py`, holds the run-time rules. Its functions carry the model's names (`refusal`, `next_move`, `do_act`, `observe`, `evaluate_arrival`, `return_check`, `cause_of`, `offered`, `answer`, `evaluate_finalize`), and its tables keep the model's order and names (`GUARDS`, `ASK_REFUSALS`, `LATCHES`, `CAUSES`, `ANSWERS`). A checker, `conformance.py`, sits beside `explore.py` in the rules folder. It takes call sequences from `explore.explore` over the 28 tests of `tests.py`, drives `rules.py` and `author_walk.py` with each, and compares them after every call (§4). | "`rules.py` first, then the helper" becomes a test that fails. A rule change edits `rules.py`; `conformance.py` then fails until the helper follows. The check also covers the order of the 22 refusals and the interplay of latches, which is where the prose rounds kept failing. The helper keeps real-world detail the model leaves out: per-act `expect`, the `stay` checks, the steady-screen wait and alert naming. | **(a) The helper imports `rules.py` through an adapter from real observes to the model's state.** `rules.py` is not in the projected skill bundle, so the helper would need a vendored copy. The model's abstractions do not fit real runs: `expect` is per prose step, not per act; `stay` "works" when the abstract screen is unchanged; the rebuild is simulated by `replay_screen` from `test['taps']`. An adapter would have to bend real facts into those shapes. **(c) Selftests generated from Tables R1 to R5 alone.** Less code, but a table row tests one guard in isolation. The twenty gaps `explore.py` found were in how rows interact, and row tests would not catch them. |
| **The walk's state is a fold over `author-steps.jsonl`.** `author_walk.fold(rows, start, memory)` rebuilds the latches, locks, failed trials, probes, notes and settled words from the log's lines. Every change is a field on the line that shows it (AC-AS1.5, AC-AS6.1). | One source of truth, append-only, as `stamp` already needs (AC-AS8.1 rebuilds locks "from `author-steps.jsonl` and the answered asks alone"). Resume, a crash and a second process read the same state. The conformance check exercises the fold too, because it writes lines and reads decisions back. | A `walk-state.json` written per call: two sources that can disagree after a crash, and `stamp` would still need the fold. |
| **One detour function.** `author_walk.step_acts(rows)` returns the steps' acts (§2 of the spec). `stamp` and the helper call it (AC-AS8.8). The app keeps a hand copy in `arrivalReason` (`plan-schema.ts`), and a no-key app test compares the two on one log by running the helper's function through `python3 -B -c` with the helper folder on `sys.path`. | The spec's "one function" holds in Python. The TypeScript copy is checked, not trusted. No new CLI subcommand. | A helper subcommand that `writePlan` spawns: one more spawn per `write_plan`, and AC-AA4's lead says `write_plan` spawns no CLI. |
| **The word table is a pure function beside the floor.** `word_table(prose_text)` goes in `author_stamp.py`, next to `named_targets` (line 333) and `prose_steps` (line 351). It marks own and arrival words, don't-tap words and conflicting words. A new subcommand, `start-record`, writes `author-start-prose.txt` and `author-start.json` once and never overwrites them. `run_observe` calls the same function when no start record exists, before any fetch. The app's runner calls `start-record` before its first model call. | The floor and the table stay in one module, so the dependency direction holds (the helper imports `author_stamp`, never the reverse). Arms A and B get the record even when the skill forgets the call, and arm C gets it before any model call (AC-AS12.4). | The agent supplies the table: `CQ-AS25` says code derives it and nobody edits it. |
| **The refusal's next move travels with the refusal.** The helper appends one `refusal` line holding `next` (the model's move name) and prints the move's sentence. The app returns both and drops its fixed advice sentence (`run` in `tools-sdk.ts`, line 235). | The move sentences live in one place, the helper. AC-AS10.5 holds with no TypeScript table. | A sentence table in the app: a third copy of Table R1's last column. |
| **Free text on stdin.** `act --free-text -` reads one JSON object `{reason, instruction}`. The app sends it through `spawn`'s existing `input` (`tools.ts`, line 430). | AC-OA3.5's argv check stays unchanged (AC-AS10.4(c)). The path already exists for `ask-status --input -`. | Free text on argv: the signed check refuses any secret-looking argument, so a long `reason` could refuse a whole act. |
| **Screenshots are plain PNG files; the form draws markers as boxes over the image.** `AppiumTransport` gains `screenshot(session_id)`. `author_forms.py` places one absolutely positioned box per candidate over the `<img>`, scaled from the row's bounds and the PNG's size read from its header. | No image library, so no new dependency. The picture is the real screenshot (AC-AS7.2, AC-AS7.5). | Drawing into the PNG: needs Pillow. A drawn mock-up: AC-AS7.2 forbids it. |
| **The rebuild inside an observe reuses `_rebuild`** (line 1745), with the AC-AS6.12 checks moved ahead of the reset, and `_rebuild_items` (line 1703) reading steps' acts. | One rebuild path for `resume` and `observe`. Today `_rebuild` runs the reset script before `_replay_item` finds `rebuild_text_unknown`; the reorder fixes both callers at once. | A second rebuild for the observe path: two copies of the reset and setup order. |
| **The views and the fingerprint are a new module, `author_views.py`.** `stamp` calls it after it writes the IR (lazy import, as the helper already does for `author_forms`). `review_status` calls it after a decision. It uses `canonical_bytes` (`author_stamp.py`, line 143). | A view that fails is listed `unavailable` and never refuses `stamp` (AC-AS13.1, AC-AS13.4). Stamp's refusal logic stays apart from a projection nothing reads. | Writing the views inside `stamp`: a view bug could then change `stamp`'s exit code, which AC-AS13.4 forbids. |
| **The locator memory is a new module, `author_memory.py`**, over one append-only file per app: `<subjects_root>/locator-memory/<app id>.jsonl`. Each line is appended under an exclusive lock file and flushed, as `ledger_append` does (`replay_runtime.py`, line 588). | The only cross-run file outside the run folder gets its own selftests (concurrency, partial lines, secrets). `subjects_root` is outside Git, so no run artifact reaches the repository. | Reading earlier runs' `author-ir.json` files: AC-AS8.10 forbids it. Keeping it in the ledger: mixes provenance with hints. |
| **One `ask` tool, two forms.** The registered raw shape becomes the superset of both forms' fields. `authorSchemas.ask` becomes a union of two strict objects, which `askDeferGate` parses. | Still seven tools, so ADR 0021's count and the closed-set guard stay. The SDK strips no field either form uses. | A second ask tool: an eighth name, a new policy row and an ADR change. |

No new third-party dependency. No edit under `tooling/ldatm-authoring-skill/`.

---

## 2. Component responsibilities

| Module | Owns | Does not own |
|---|---|---|
| `author_walk.py` (new, leaf) | The run-time rules of Tables R1 to R5: the fold, the refusal order, next moves, judging a trial or probe, the arrival check, the return check's decision, `cause_of`, `offered`, answer effects, finalize coverage, `step_acts`, the decision-form shape check (AC-AS6.2). `CONFIDENCE_MIN` and `TRIAL_CAP`. One selftest per table row. | Files, the device, XML, forms. It imports no sibling module. |
| `author_stamp.py` | `word_table`, the don't-tap clause rule, `word_view` (each word's candidates on one observe, with kind, `tappable` and avoided rows); in `stamp`: steps' acts only, the `locks` list, `prose_ref_mismatch`, `binding_ref` as optional, the assist and login-profile limits (Wave 5), the call to `author_views` | Run-time decisions; the device |
| `author_observe_act.py` | The CLI and the device: `start-record`, observe (screenshot, steady-screen wait, word view, judging, return check, rebuild), act (new fields, stdin free text, refusal lines), `route_steps`, `finalize`, `ask-open`, `ask-status`, `pause`, `resume`, `review-status`. It calls `author_walk` for every rule. | The rules themselves; rendering; the memory file's format |
| `author_forms.py` | The decision form (picture, markers, one line per candidate, answers, steps to reproduce, word table) and its answer check; the review form's per-lock rows, keep or reject per lock, and the word table | Deciding causes or offered answers (it renders what `author_walk` returns) |
| `author_views.py` (new) | `author-main-flow.json`, `author-setup-arrival.json`, `author-locator-map.json`, `main_flow_sha256`, the shape check | Any input to a later step (AC-AS13.4) |
| `author_memory.py` (new) | Reading hits (AC-AS9.2), appending `kept` and `rejected` lines (AC-AS9.3, AC-AS9.6), the secret skip (AC-AS9.4) | Deciding rank (that is `author_walk`'s `memory_first` and `memory_rejected`) |
| `replay_runtime.py`, `report_build.py`, `schemas/` | Unchanged | — |
| `ldatm-author/SKILL.md` (bundle) | The try, probe and ask rules of AC-AS10.2, in prose | Enforcement |
| `tooling/ldatm-app/` | The `act` and `ask` shapes, the stdin free text, the refusal text, the gate's denials, `start-record` before the first model call, `arrivalReason`'s detour copy, the device-lost exit, the prompt | Device state; rules |
| `docs/sdd/specs/ldatm-author-ask-on-screen.rules/conformance.py` (new, ask-first, §12) | Driving `rules.py` and `author_walk.py` with the same call sequences and reporting the first difference | Any rule |

---

## 3. Data shapes

Run artifacts stay in the run folder (`~/Documents/LDATm-subjects/runs/<run>/`) and never go into Git. The memory lives under `<subjects_root>/locator-memory/`, where `subjects_root` is the run folder's grandparent. The §11 fixture copies live under `~/Documents/LDATm-subjects/fixtures/ask-on-screen-aa60/`, outside Git.

**Start record (Wave 1).** `author-start-prose.txt`: a byte copy of the prose file. `author-start.json`: `{prose_path, prose_sha256, written_at, word_table: [{prose_ref: "1" … "E", text, targets: [{word, normalised, position, role: "own"|"arrival", dont_tap, conflicting}]}]}`. `position` is the target's index in the table, the number `typed_word` records.

**Observe line, new fields.**
- Wave 1: `words`, one entry per named target no lock covers: `{prose_ref, word, role, dont_tap, conflicting, candidates: [{candidate_id, kind, tappable}], avoided: [candidate_id]}` (AC-AS1.3, AC-AS10.1(t)); `latches`, the set ones: `{judge_pending, off_path, arrival_pending: [[n, w]], ask_due: [[n, w, cause]] | "device"}`; `row_set_sha256`, the sha256 of the sorted row identities (type, name, label), which the screen-changed and return checks compare. Event fields, on the line that shows the event: `trial_result`, `trial_outcome`, `probe_result` with `match_count`, `lock` (list), `lock_withdrawn`, `act_line`, `settled`, `arrival_pending_set`, `ask_due_set`, `off_path_set`, `return_check`, `rebuild`, `rebuild_detail`, `judge_wait_s`, `judge_deadline_hit`.
- Wave 2: `screenshot` (`sources/observe-NNNN.png` or null) and `screenshot_reason` (such as `screen_moving`).
- Wave 6: `memory`: `"unavailable"`, or hits `[{prose_ref, word, candidate_id, source_run, build, build_differs}]`.

**Act line, new fields (Wave 1).** Exactly one of `prose_ref` (an integer from 1) and `helper` (`dismiss`, `unplanned_screen`, `wait`, `probe`, `return`); `probe_for` and `confidence` with a probe; `expect`, `confidence`, `reason`, `instruction` with `prose_ref`; `reason_withheld` or `instruction_withheld: "secret_like"` when withheld; `typed_word` (a position, never the text); `settled`; `trial_for` (the word the act is a trial for, or absent). A probe keeps `probe: true` (AC-IB5.4).

**Lock entry** (in an observe line's `lock` list, Wave 1): `{prose_ref, word, row_identity, source: "trial"|"probe"|"shown", act_line, confidence, rank, reason, instruction, untried, memory_record, rejected_record}`. For `shown`, `row_identity` is a list. `rank` is `memory`, `instruction` or `agent`, derived by code (AC-AS2.7).

**Refusal line (Wave 1).** `{phase: "refusal", started_at, step_index, cause, prose_ref | helper, word, candidate_id, next, pending: [[n, w]] (for arrival_pending), failing: [{prose_ref, word, observe_path}] (for uncertain_step), ask_due_set}`. It is no breaker strike: `enforce_breaker` already skips any phase but `observe` and `act` (line 296).

**Ask record, decision form (Wave 2).** `{phase: "ask", form: "decision", ask_id, observe_path, step_index, token_sha256, input_sha256, opened_at, late, decisions: [{phrase, prose_ref, step_index, rows, pick, reasoning, confidence, cause, trigger, cited_observe_path}]}`. `cited_observe_path` is set only for a word a probe found conflicting (AC-AS6.2(f)). The signed form's record is unchanged.

**`ask_answer` record, decision form (Wave 2).** `{phase: "ask_answer", ask_id, answered_at, token_sha256, note, answers: [{position, answer: "pick"|"typed"|"note"|"wrong_tap"|"go_on"|"back"|"stop", row, typed}], lock_withdrawn}`. An answer that picks or types a row is the person's lock (AC-AS1.5).

**Resume record (Wave 2).** `anchor` is a row query or `{row_set: <observe_path>}` (AC-AS6.11(b)).

**IR (`author-ir.json`, Wave 1).** A top-level `locks` list, written only when a lock exists, sorted by prose step then word, one record per lock: `{prose_ref, word, row_identity, source, evidence, confidence, locked_at, tree_sha256}`. `evidence` names lines in `author-steps.jsonl`: `{act_line, observe_line}`, `{probe_line, observe_line, probed_row, found_rows}`, `{observe_line}` for `shown`, or `{ask_id, token_sha256, decision}`. No `reason` or `instruction` text (AC-AS8.1). A run with no lock and no detour writes the same IR and script bytes as before (AC-AS11.3(e), (f)).

**Review records.** `review_decision` gains `rejected_locks` (Wave 6). Review items gain, per lock, the fields AC-AS8.3 lists (Wave 2), and `multi_action` and `t2_answered` on helper items (Wave 5).

**Locator memory line (Wave 6).** `{app_id, platform, build, word, row_identity, source, confidence, from_memory, run_id, seal_manifest_sha256, status: "kept"|"rejected", locked_at}`. `seal_manifest_sha256` is null on a rejected run.

**`author-meta.json`, new keys.** `confidence_min` (Wave 1); `failure_reason` values `prose_changed`, `start_record_unavailable` (Wave 1) and `no_progress: device_lost` (Wave 2); `unavailable: [{name, reason}]`, `views`, `main_flow_sha256`, `main_flow_reason` (Wave 4); `memory_write_failed`, `memory_skipped` (Wave 6).

**Views (Wave 4).** `author-main-flow.json`: `{platform, main_flow_sha256, rows}`, each row with AC-AS13.5's keys in its order. `author-setup-arrival.json`: `{rows}`, each row `{row, state, walked, gesture, selector, detail}`. `author-locator-map.json`: `{names: {<word>: [{step, selector, rung, source, fragile, asserted_by, replayed}]}}`. All three sit in the run folder, outside the seal.

---

## 4. How `rules.py` and the helper stay one

**The procedure for a run-time rule change** (spec §4.0, §14):
1. Edit `rules.py` (a spec amendment, so the owner signs it).
2. Run `tables.py` into the spec's §4.0, and `explore.py` until it is clean.
3. Run `conformance.py`. It now fails on the traces the change affects.
4. Change `author_walk.py`, and its row selftest, until `conformance.py` passes.

**What `conformance.py` does.**
- For each test in `tests.py`, it runs `explore.explore(test)` (`explore.py`, line 152) and takes, through `explore.trace`, the shortest call sequence that reaches each refusal cause, each ask cause, each answer, and each end (sealed, review, stopped, `uncertain_step`).
- It replays each sequence on both sides. On the helper's side it writes the lines a real run would write: observe lines whose `words` and `row_set_sha256` come from the abstract screen, and act, refusal, ask and answer lines from the calls. Device facts come from the model: the screen a tap leads to, and whether a rebuild lands on the start screen.
- After each call it compares the refusal cause and next move, the set latches with their causes, the locks with their sources, the failed rows, and `finalize`'s outcome. It also checks that the helper's `GUARDS`, `ASK_REFUSALS`, `LATCHES`, `CAUSES` and `ANSWERS` names and order equal the model's.
- It exits 1 at the first difference and prints that trace.

**The mapping it relies on.** An act's `expect` is its prose step's `expect`. A `stay` act's settle outcome is `present`, and its check passes when the abstract screen is unchanged. A screen's row identities are its rows' ids, so "the screen changed" means the same thing on both sides. If two abstract screens of one test have the same rows, the check stops with an error rather than compare them.

**Selftests per row.** `author_walk.py selftest` holds one named case per row of Tables R1 (22), R2 (3), R3 (4), R4 (11) and R5 (7). A meta-check fails when a table name has no case. Three R1 rows are not reachable in the model's search (`step_unnamed`, `stay_unchecked`, `probe_limit`, spec §8); their selftests build the state directly.

---

## 5. Waves

| Wave | §14 step | Ends in, offline | Criteria it proves |
|---|---|---|---|
| 1 | 1, with the word table (from 3) and the rebuild after a failed return check (from 6) | `run_selftests.py`, `conformance.py`, the app's no-key tests, and the §11 fixture reaching `awaiting_review` with zero asks | Tables R1 to R5 (pure); AC-AS1.1 to AC-AS1.9; AC-AS2.1, AC-AS2.2, AC-AS2.4 to AC-AS2.14 (AC-AS2.3 and AC-AS2.8(a)(b) as pure rows); AC-AS3.1 to AC-AS3.5; AC-AS4.1, AC-AS4.2, AC-AS4.4; AC-AS6.1; AC-AS6.5(a)(b); AC-AS6.12; AC-AS8.1, AC-AS8.2, AC-AS8.3 (item counts), AC-AS8.4, AC-AS8.5, AC-AS8.8 to AC-AS8.11; AC-AS10.1(a) to (f) and (s), (t) without memory; AC-AS10.2 (all but (h) and the ask parts of (l)); AC-AS10.4; AC-AS10.5; AC-AS11.1; AC-AS12.1, AC-AS12.2, AC-AS12.4, AC-AS12.5 |
| 2 | 2 | Form and ask selftests with fake transports; the app's ask tests; owner re-approval of the policy rows first | AC-AS5.1, AC-AS5.2; AC-AS6.2 to AC-AS6.4, AC-AS6.5(c) to (f), AC-AS6.6 to AC-AS6.11, AC-AS6.14; AC-AS7.1 to AC-AS7.7; AC-AS8.3 (what each lock shows); AC-AS10.1(g) to (r); AC-AS10.2(h) and (l); AC-AS10.3; AC-AS10.6; AC-AS10.7; AC-AS12.6 |
| 3 | 6 (rest) | Selftests and a §11 fixture variant: a failed return check, a device ask, `back`, a passing resume check | AC-AS6.13; Table R5 `back` and `wrong_tap` end to end; AC-AS8.3 (R3 for a device ask and a `wrong_tap` answer) |
| 4 | 3 (rest) | View and stamp selftests | AC-AS12.3; AC-AS13.1 to AC-AS13.8 |
| 5 | 4 | Stamp and review selftests | AC-AS14.1 to AC-AS14.3; AC-AS8.7 |
| 6 | 5 | Memory and review selftests under a fake `subjects_root` | AC-AS9.1 to AC-AS9.6; AC-AS2.3 and AC-AS2.8(a)(b) with the real store; AC-AS8.6; AC-AS10.1(t) memory hits |

Every wave's gate also proves AC-AS11.2(a) (every existing selftest and no-key test passes, or changes in the same task with the criterion it now follows) and AC-AS11.3 (no change to the breaker counting, the seal's file list, the template or the replay functions; a run with no lock and no detour stamps the same bytes). AC-AS11.2(b) is proved in Wave 1 and kept in every later gate.

**Why this order differs from §14.**
- **The pure rules land whole in Wave 1.** `rules.py` is one state machine, and its conformance check cannot be split by table row. The memory rows (`memory_first`, `memory_rejected`) and the answer effects (`back`, `wrong_tap`, `note`) are pure code over injected inputs, so they are tested in Wave 1 and wired to I/O later.
- **The word table and the start record move into Wave 1.** Every observe lists the word table (AC-AS1.3), and Table R1 row 2 reads it. AC-AS12.1 and AC-AS12.2 come with it: they are a few lines in the same code.
- **The rebuild after a failed return check moves into Wave 1.** The return check is in Wave 1, and without the rebuild a failed check would need a made-up stub. `_rebuild` already exists; Wave 1 must change `_rebuild_items` for detours anyway (AC-AS8.8).
- **Recovery (§14 step 6) moves to third.** AA60 attempt 5 (§11) needs the walk, the form, the device ask and `wrong_tap`. The views, the assists and the memory do not change that run's outcome. This follows the exploration phase's rule: the most signal first.

---

## 6. Wave 1 — the rules, the walk and the tool shapes

**Rules core.**
1. `author_walk.py` (new): the fold, `GUARDS` in Table R1's order, `next_move`, `refusal`, `ASK_REFUSALS`, `do_act`, `observe` (judging), `evaluate_arrival`, `return_check` (the decision; the device work stays in the helper), `LATCHES`, `CAUSES`, `cause_of`, `offered`, `ANSWERS`, `answer`, `evaluate_finalize`, `step_acts`. Row selftests (§4). Mirrors `rules.py` lines 366 to 868.
2. `conformance.py` (new, in the rules folder, ask-first, §12).
3. `run_selftests.py`: `HELPERS` (line 12) gains `author_walk.py`.

**Word table and start record.**
4. `author_stamp.py`: `word_table`, the don't-tap clause rule (§2 of the spec), and `word_view`. `word_view` reads candidates with `rows_matching` (line 424) and `page_rows` (line 385), and the kind from the element type and its container, as `alert_nodes` (line 401) walks containers.
5. `author_observe_act.py`: a `start-record` subcommand in `main` (line 2421). `run_observe` (line 145) writes the record first when it is missing. An unwritable record ends the run `start_record_unavailable` (AC-AS12.2).

**Observe and act.**
6. `run_observe`: after the read, computes `row_set_sha256` and the word view; folds the log; when a trial or probe waits, re-reads until the screen is steady or the act's `deadline_s` passes (AC-AS2.14); judges through `author_walk.observe`; while `off_path` is set, runs the return check and, when it fails, the rebuild in the same call (AC-AS4.2); appends one line.
7. `run_act` (line 438): takes `prose_ref`, `helper`, `probe_for`, `expect`, `confidence`, and `reason` and `instruction` from stdin (`--free-text -`). It refuses `free_text_credential` through `_matches_env_value` (line 672), and withholds secret-like text by `_looks_secret`. It reads the act's observe (the last observe line), not the latest observe at its index (line 538). It asks `author_walk.refusal` before the gesture, and on a refusal appends one `refusal` line and prints `next` with its sentence. A probe keeps `probe: true` (line 516).
8. `_rebuild` and `_rebuild_items`: the AC-AS6.12 checks (literal text no plan holds; a selector kind other than `id`, `text` or `offset+under-tap`) run before the reset script; steps' acts only.

**Route, finalize, stamp and review.**
9. Steps' acts only (AC-AS8.8), through `author_walk.step_acts`, in: `_accepted_ir` (line 811), `_arrival_reasons` (line 843), `_step_spans` (line 899, keeping a probe apart from a failed trial and a return tap), `_terminal_anchor_rows` (line 1117), `finalize` (line 1156), `pause` (line 1595), `_resume_anchor` (line 1625) and `_rebuild_items` (line 1703). `enforce_breaker`, `measure_authoring` (line 2247) and both `_observes_after_act` copies stay as built.
10. `route_steps` (line 1015): C2 per prose step entry, covered by a lock, a don't-tap word or a typed word (AC-AS8.2); the `dont_tap` condition (AC-AS8.5); no C3 failure for a detour (the probe check at line 1086 goes); only signed-form A or B answers resolve C3 (AC-AS8.11); the `_reusable_bindings` call (line 1039) and the function (line 939) are removed (AC-AS8.10).
11. `finalize`: `prose_changed` first (AC-AS12.1); then `stale_observe` and `arrival_pending` from Table R1; then `uncertain_step` with one appended refusal line naming each open word and its observe (AC-AS6.5(a)), where today `_refused` (line 838) appends nothing; `confidence_min` in the meta.
12. `_review_items` (line 1862): one R3 per lock; one R3 per answered ask with no standing lock; one R2 per helper step and per probe with its return taps; no item for a failed trial; one R2 per prose step and word whose failed trials end with no lock (`CQ-AS93`). The reuse R3 loop goes.
13. `author_stamp.py` `stamp` (line 1494): `step_acts` in place of the inline probe filter (line 1532), before `_index_conflict` (line 1536); `_merge_steps` (line 607, read at line 626) and `_assist_limits` (line 694, read at line 710) read the act's observe, not `_latest_observe` by index; `prose_ref_mismatch` (AC-AS8.4); the `locks` list (AC-AS8.1); `_bindings` (line 505) accepts a decision answered with a row.

**App, prompt and skill.**
14. `src/tools-sdk.ts`: `toolShapes.act` (line 60) gains `prose_ref`, `helper`, `probe_for`, `expect`, `confidence`, `reason` and `instruction`; `run` (line 205) returns the refusal's next move and drops the fixed advice at line 235 for a refusal line.
15. `src/tools.ts`: `ACT_VALUES` (line 97) gains the new argv fields; `act` (line 224) checks exactly one of `prose_ref` and `helper`, and sends `reason` and `instruction` as one JSON object on stdin through `runLogged` (line 386); `TOOL_DESCRIPTIONS` (line 80) for `act` states the try and probe rules.
16. `src/plan-schema.ts`: `arrivalReason` (line 176) uses a hand copy of `step_acts` in place of the probe test at line 189. A no-key test runs the helper's `step_acts` on the same log and compares.
17. `src/runner.ts`: `runAuthor` (line 152) spawns `start-record` after the gate and before the prompt (line 195); a failure ends the run before any model call with `start_record_unavailable`. `src/terminal.ts`: `terminalReason` (line 4) ends the run on `prose_changed` and `start_record_unavailable`.
18. `prompts/author-system.md` and `ldatm-author/SKILL.md` ("Prose steps and targets", "When to ask", "Helper refusals that mean ask or stop"): the rules of AC-AS10.2 that Wave 1 enforces. Then `python3 tooling/skill-sync/skill_sync.py` to project.

**Proof.** In Git: selftests built on synthetic AA60-like screens (`AA60_SIGN_IN_XML`, `AA60_SITE_XML` in `author_stamp.py`, `_POSTS_XML` at line 4252 of `author_observe_act.py`), with the keyboard's "Continue" key and the three "Log In" rows added, as IB16 did: synthetic, not copied from run folders. Outside Git: a stdlib checker in `~/Documents/LDATm-subjects/measurers/` replays attempt 4's recorded screens (`run-20261209-231531-aa60-seed8-attempt4`) and the Posts screen (`run-20261205-150333/sources/observe-0007.xml`) through a scripted transport, with a scripted agent and no model. It expects what §11 lists: step 3's tap writes no lock; "Continue" locks with source `trial`; the "Log In" rows are refused `dont_tap`; "My Site" is `arrival_pending` under `E`, then locks with source `probe`; one return tap clears `off_path`; zero asks and zero pauses before `finalize`; a review with R3 twice, one R2 and one R4. It also checks that the largest recorded observe line stays under 64 KiB. It prints no page text and reads no `.env`.

---

## 7. Wave 2 — the on-screen ask, screenshots and a lost device

Ask-first: before the arm C code of this wave, the owner re-approves the arm C policy rows (spec §3.1 AC-IB4.6, `CQ-AS94`; §12).

1. `AppiumTransport` (line 2303) gains `screenshot(session_id)`. `run_observe` reads the source, captures, reads again, retries once, and otherwise records `screenshot: null` with a reason (AC-AS10.3).
2. AC-AS5: `run_observe` and `run_act` open a new session once when the device does not answer, never repeat an act, then end `no_progress: device_lost` with exit 3 and no `pause-state.json`.
3. `ask_open` (line 1371) and `ask_status_input` (line 1484): accept the decision form with `step_index` 0 (today lines 1392 and 1504 refuse below 1); Table R2 refusals with exit 2; `author_walk`'s shape check (AC-AS6.2); the late check against the live screen (AC-AS6.4), or exit 3 on a lost device (AC-AS5.2); code writes each decision's cause and trigger and the record's `late`; the same input after a later act opens a new ask (AC-AS6.10).
4. `_ask_state` (line 1436): writes the decision answers; any stop ends `ask_stopped: <lowest step_index>` (AC-AS6.7).
5. `_resume_anchor` and `resume` (lines 1625 and 1784): read the decisions, not top-level `rows` (line 1639); compare row sets when no row is planned; never record `matched` unchecked (today line 1819 does when the anchor is None).
6. `author_forms.py`: a decision renderer beside `render_ask_html` (line 301), and a decision answer check beside `ask_answer_reason` (line 193), offering exactly `author_walk.offered`. Steps to reproduce come from records. The review form (`render_review_html`, line 333) shows per lock what AC-AS8.3 lists, and both forms show the word table (AC-AS12.6). `_review_request` (line 1926) reads decisions.
7. App: `toolShapes.ask` (line 83) becomes the superset; `authorSchemas.ask` a strict union; `askDeferGate` (line 122) denies Table R2 refusals with the move, where it now throws (line 147); `askShapeRefusal` (`tools.ts`, line 171) names the decision and field; `openAsk` (`runner.ts`, line 425) ends exit 3 without rewriting `failure_reason` when `ask-open` exits 3 with `no_progress: device_lost`, where it now returns `runner_error ask_open` (line 437). The `ask` description in `TOOL_DESCRIPTIONS` and the prompt state AC-AS10.2(h) and the ask parts of (l).

**Proof.** Form selftests with a fake screenshot and fake session; ask selftests over every row of Tables R2, R4 and R5 at the form level; app no-key tests of AC-AS10.1, AC-AS10.6 and AC-AS10.7.

---

## 8. Wave 3 — the device ask and `wrong_tap`

1. The device's decision on the form: the detour's start screenshot, `back` and stop only (AC-AS6.13(a) to (c)).
2. `resume` after `back`: the return check against the detour's start observe, no rebuild; a pass clears the device's `ask_due` and `off_path` (AC-AS6.13(d)).
3. `wrong_tap`: the answer's effects from `author_walk.answer` (the lock becomes a failed trial, the act a detour, `off_path` set from its observe), with `lock_withdrawn` on the `ask_answer` record. `stamp` drops that act by `act_line` (AC-AS8.8).
4. Review items: one R3 for an answered device ask and one for a `wrong_tap` answer.

**Proof.** Selftests, and a §11 fixture variant in the outside-Git checker: a return tap that misses, a rebuild that cannot run (steps 2 and 4 type literal text), the device ask, `back`, and an act accepted after the resume check passes.

---

## 9. Wave 4 — the start record's checks, the views and the fingerprint

1. `author_views.py` (new): the three views, the shape check, `main_flow_sha256` and `main_flow_reason`. A failed view leaves no partial file (write to a temporary name, then rename) and is listed `unavailable`.
2. `stamp` calls it after writing the IR; `review_status` (line 2010) after applying a decision.
3. AC-AS12.3: a stopped run lists each missing record or view as `unavailable` with a reason.
4. `lint` (line 1462) stays as it is: AC-AS13.2(a)'s recompute is a MAY, and not taking it keeps (b) true.
5. `run_selftests.py` gains `author_views.py`.

**Proof.** View selftests for each field order, each null reason, each `asserted_by` string; a fingerprint that a new `step_index`, a helper step, an assist or a setup row does not change, and a new selector does; deleting the views changes no later result.

---

## 10. Wave 5 — assists, setup rows and the fragile rung

1. `_assist_limits` (`author_stamp.py`, line 694): refuses an assist for an alert or sheet with more than one action, and for a helper step at whose `step_index` a T2 ask was answered (AC-AS14.1).
2. `_profile_expansion` (line 1335): a profile row that carries `kind` refuses `login_profile_miss: kind` (AC-AS14.2).
3. `_review_items` marks helper items `multi_action` and `t2_answered`; `assist_offered` (`author_forms.py`, line 240) offers no assist choice for them. `assist_item` in `replay_runtime.py` is not changed.
4. AC-AS8.7: a step on the fragile rung raises R4 `fragile_rung`; the locator map marks it fragile.

**Proof.** Stamp and review selftests of the AC-AS14 and AC-AS8.7 rows of the spec's §6.

---

## 11. Wave 6 — the locator memory and the reject per lock

1. `author_memory.py` (new): `read_hits` and `append`, the lock file, the secret skip, the rules of AC-AS9.2 (matching, ambiguous, newest, fragile rows never a hit).
2. `run_observe` reads hits for unsettled own words and records `memory` on the line; `author_walk`'s `memory_first` and `memory_rejected` rows use them; the trial lock records `memory_record` and `rejected_record`.
3. Seal (`finalize`'s no-review path and `review_status`'s approve path) appends `kept` lines for the kept locks; a rejection appends `rejected` lines. A write failure is `memory_write_failed`; the outcome stands.
4. Review: keep or reject per lock (`_item_choices`, line 326; `review_answer_reason`, line 213); `rejected_locks` on `review_decision`.
5. `run_selftests.py` gains `author_memory.py`.

**Proof.** Memory selftests under a temporary `subjects_root`, two processes appending at once, a partial last line, another platform's record, an older `kept` under a newer `rejected`; review selftests of AC-AS8.6.

---

## 12. Ask-first seams

| Seam | Wave | Who approves | Where recorded |
|---|---|---|---|
| PLAN-OK, then TASKS-OK, before any code | all | owner | this plan's status line; the tasks file's |
| A new file, `conformance.py`, in the signed spec's rules folder. It changes no rule. | 1 | owner | this plan; the spec's change log is not edited |
| ADR 0023, proposed (below) | 1 | owner, Accepted before Wave 1 code | the ADR's status |
| The helper beyond its signed scope: a device rebuild inside `observe`, a `start-record` subcommand, `act` reading stdin | 1 | owner, at PLAN-OK | this plan |
| A new prompt, skill and tool-description text: a new eval version (AC-AA0.2's rule); the eval binding's file list lacks `tools-sdk.ts` and `plan-schema.ts` (spec §8) | 1, 2 | owner | the subjects workspace's eval records |
| Arm C policy rows `mcp__ldatm__ask`, its input line and the threat row's "the choices are fixed", with the four code changes of spec §3.1 AC-IB4.6 (`CQ-AS94`) | 2, before arm C code | owner, quoted | the policy file |
| A new store outside the run folder and outside Git: `<subjects_root>/locator-memory/` | 6 | owner, with ADR 0023 | the ADR |
| AA60 attempt 5, a live run | after 3 | owner asks | the Author board, AA60 |

No seam for the replay template, the replay runtime or the verdict: this spec changes none of them (AC-AS11.3).

**ADR proposal (text only; no ADR file is written).** ADR 0023, "Resolve prose targets by trying the likeliest item under an executable rules model, ask on the screen only when blocked, and remember reviewed locks per app". It amends ADR 0022's "bind prose intent through a person" in three ways:
- code may lock a named target when a trial, a probe or an arrival screen confirms it, and every such lock goes to the review;
- the run-time rules have a normative executable model, and the helper is checked against it;
- a per-app store outside Git ranks later trials and never covers a word.

It keeps ADR 0022's seal, review gate and pause, and ADR 0021's seven tools.

---

## 13. Risks

| Risk | Mitigation |
|---|---|
| **The helper grows past easy reading.** `author_observe_act.py` is 5,320 lines, about half of it selftests. | The rules go to `author_walk.py`, the views and the memory to their own modules; the helper only wires. Each wave's gate reports the line count of each module, with no limit. |
| **The app's `arrivalReason` drifts from the helper's `step_acts`.** | One no-key test runs both on one log; the copy changes in the same task as the helper. |
| **The model's search is bounded** (spec §8): 28 small tests, at most 6 to 8 acts, three R1 rows unreachable. | The conformance check inherits the bound, so the row selftests cover the three rows, and the §11 fixture covers real screens. A test added to `tests.py` is a cheap way to cover a new case. |
| **The model is more abstract than a run.** It has no per-act `expect`, no `stay` checks, no steady-screen wait, no alert naming, and screens that equal by name. | Those parts are helper code with their own selftests. The conformance mapping (§4) is written down, and it stops on two abstract screens with the same rows. |
| **`conformance.py` runs slowly**, because `explore.explore` may visit up to 300,000 states per test. | It keeps only the shortest traces. If the gate is too slow, it reads a trace list exported once from `explore.py`, refreshed whenever `rules.py` changes. |
| **An observe line passes 64 KiB** with the `words` listing. | Rows are named by candidate id (AC-AS1.5(c)); the outside-Git checker measures the largest recorded observe. |
| **A rebuild inside an observe takes minutes** (the reset script may run 300 s) and counts against the stage cap. | AC-AS6.12's checks come first, so a rebuild that cannot run never resets. The breaker's counting is unchanged by design (AC-AS11.3). |
| **Screenshots slow every observe**, and a moving screen gives no picture. | Two reads and one retry, then `screenshot: null` with a reason; the form then shows choices without a picture (AC-AS7.2). |
| **The gate's union parse misreads an input** that fits both forms. | The two strict objects share only `observe_path` and `step_index`; the decision form requires `decisions`, the signed form `proposal`. |
| **Parallel runs append to one memory file.** | One exclusive lock file per append, as `ledger_append` does; a selftest appends from two processes. |

---

## 14. Owner answers at PLAN-OK, 2026-12-10

The owner took every recommended answer below ("Approve as recommended").

1. **Where does `conformance.py` live?** Recommended: in the spec's rules folder, beside `explore.py`, because it imports `rules.py`, `tests.py` and `explore.py` as `run1.py` does, and it changes no rule. The other way is a new `tooling/` folder that imports the rules folder by path.
2. **When may AA60 attempt 5 run?** Recommended: after Wave 3. Waves 4 to 6 do not change that run's outcome. If Wave 6 is not built by then, attempt 5's sealed locks are not remembered, and the seed runs (AA61) start with no memory.
3. **Where do the tasks go?** Recommended: a new file, `ldatm-author-ask-on-screen.tasks.md`, with ids `AS10` onward, linked from the intent-binding board and from the Author board's AA60 row. The intent-binding tasks file is TASKS-OK and stays closed.
4. **ADR 0023: file it now or with Wave 6?** Recommended: draft it with the tasks, and accept it before Wave 1 code, because code-confirmed locks land in Wave 1. The memory store lands later under the same ADR.
5. **One eval version or one per wave?** Recommended: one at Wave 3's gate, before attempt 5, because nothing runs live before then. The owner also extends the eval binding's file list to `tools-sdk.ts` and `plan-schema.ts` (spec §8).

---

## 15. Constitution check

- **Single responsibility:** `author_walk` decides, the helper does the device and the files, the forms render and bind, the views project, the memory stores. §2 holds each line.
- **Dependency direction:** `author_walk` imports no sibling; `author_stamp` and `author_observe_act` import it. `author_observe_act` may import `author_stamp`, `author_forms`, `author_views`, `author_memory` and `replay_runtime`; none of them imports `author_observe_act`. `author_stamp` imports `author_views` lazily, inside `stamp`. The app reaches the helpers only through CLIs and, in one no-key test, through `python3 -c`.
- **Open/closed:** new act and ask fields are additive; the signed ask form stays accepted; a run with no lock and no detour stamps the same bytes; replay and the seal are closed to this change.
- **Testability:** every rule is a pure function with a row selftest, and the whole is checked against the model. The device parts use fake transports. The live-only facts (screenshot timing, a real rebuild, the arm C resume after a decision-form ask) are named, and wait for AA60 attempt 5.
- **Security:** free text never travels on argv; a credential value in it refuses the act and is written nowhere; a secret-like text is recorded as `[withheld]`; the memory skips any record that holds a secret; the forms stay on `127.0.0.1` with one-time tokens; no run artifact enters Git.
- **Maintainability:** three new helper modules, each justified in §1; no new dependency; one place for each rule, with the model as its reference.

No CRITICAL finding is known at drafting. Stage 4's analyze goes in the tasks file.
