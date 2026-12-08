---
type: plan
title: 'Tasks: ldatm-author-agent (headless Author loop, arm C)'
description: >-
  Atomic tasks for the PLAN-OK ldatm-author-agent plan. File-level touchpoints,
  dependencies, parallel markers, and one pass/fail check per task mapped to the
  EARS criteria. Includes the Stage-4 analyze record.
tags: [sdd, tasks, mobile-test-automation, ldatm, agent-sdk, author]
---

# Tasks: `ldatm-author-agent`

**Status: TASKS-OK 2026-12-08**, given by the owner after the Stage-4 analyze below and the Wave 4b validator phase (`CQ-AA9`..`CQ-AA13`). Replan 2026-12-08, owner-approved (`sdd-replan`, then `sdd-spec`): task AA45 adds AC-AA8.4 (`CQ-AA14`). It runs after AA90 without reopening it, and AA85 and AA60 (the first live run that types a secret) wait on it. Law: [`../specs/ldatm-author-agent.spec.md`](../specs/ldatm-author-agent.spec.md) (SPEC-OK 2026-12-07). Plan: [`ldatm-author-agent.plan.md`](ldatm-author-agent.plan.md) (PLAN-OK 2026-12-08). ADR: [ADR 0021](../../architecture/adrs/application/mobile-test-automation/0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md) (Accepted 2026-12-08, AA03 done). Ids `AA01`–`AA99` are disjoint from `OA`, `SA`, `P`, `H`, `MB`, `T`, `A` and `R`. Implementation has not started.

**Working rules:**
- Paths are repository-relative unless noted. App paths are under `tooling/ldatm-app/`.
- One branch, no second worktree. Wave 1 (Python helper) and Wave 2 (TypeScript, no SDK) touch different files and may run together.
- Everything that edits `author_observe_act.py` is serial. Everything that edits `runner.ts` is serial.
- Live tasks (Wave 5) boot the one simulator, so they run one at a time, and only when the owner asks.
- Commit only when the owner asks.

**How each task is done:**
- A code task is red then green. Add the assertion named in the pass/fail cell, watch it fail, then make it pass.
- Use `python3 -B` for every helper command.
- TypeScript tests use `node --test`, temporary folders and a spawn spy. They need no API key, never boot a simulator, and never import the SDK, except `options.test` and `runner.test`, which use a scripted fake loop.

---

## Checklist (criteria are measurable)

Every AC names something observable: an exit code, a JSON field, an argv array, a file's presence or bytes, a string in a prompt file, or a spy's call count.

Four ACs are judged only on live runs, and are delegated to Wave 5:
- AC-AA3.1: a committed row is unique at `strongest_unique`.
- AC-AA7.2: whether the finished row appears only after the operation. Seed task 5's judge decides this.
- AC-AA7.3: `not_checked` on a live write.
- AC-AA8.2: no secret in the transcript.
- AC-AA7.1's credential-screen part (`CQ-AA5`): no test-body `selector` in `author-ir.json` equals a login-profile step's `selector`. Seed task 3's checker grades it.

Those four have no-key proxies where the code can enforce a part: the `write_plan` rules, the key-name check, and `agent-session.json` holding no inputs. Wave 5 doesn't block the repo gate `AA90`. DR-AA1 and DR-AA2 are pilot decisions (`AA70`), not merge gates. No criterion is sent back for a rewrite.

Wave 4b (`AA85`–`AA99`) is the validator phase (`CQ-AA9`..`CQ-AA13`). It runs after `AA90` and does not block it. DR-AA3 is decided in `AA99`, and it is not a merge gate either.

---

## Wave 0 — Prerequisites (no application code)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA01 | Clear the `check_gate` drift. The okf family reports two missing `okf-curator/scripts/__pycache__/_binding.cpython-31{2,4}.pyc` files. They are gitignored bytecode in `.cursor/skills/okf-curator/scripts/__pycache__/`, dated 2026-12-06 and left by another session. Delete that one `__pycache__` folder after re-checking that it is untracked. Edit no source. Run `okf_lint.py` with `python -B` from now on. | — | AC-AA0.1 (baseline) | `python3 tooling/skill-sync/skill_sync.py check` exits `0` with `0 drifted, 0 shadow`. `git status --short` shows no tracked file changed by this task. |
| AA02 | Refresh the SDK docs mirror (plan P1) into `docs/reference/claude-agent-sdk/` by `.claude/skills/cas-lifecycle/FIRST_RUN.md`, "Mirror refresh procedure":<br>• Read `https://code.claude.com/docs/llms.txt`.<br>• Download the Agent SDK pages, TypeScript scope, into a new empty scratch folder.<br>• Copy the pages with `source:` and `retrieved:` frontmatter, keeping each body byte-identical.<br>• Run `cas_check.mjs` and `cas_ap_check.mjs`.<br>• The owner confirms `sdk_docs_mirror = "docs/reference/claude-agent-sdk"` in `.cas/binding.toml` (pre-confirmed 2026-12-08, written once the pages match and the checkers pass; see the implement handoff). | — | plan P1 | `docs/reference/claude-agent-sdk/typescript.md` exists, and its frontmatter has `source:` and `retrieved: 2026-12-…`. Each page body equals its downloaded scratch copy byte for byte. `.cas/binding.toml` names the folder, and the owner's confirmation is quoted in the session. Both checkers exit `0`, or their STALE lines are listed for `cas-*` follow-up. |
| AA03 | The owner accepts ADR 0021, or asks for changes until it can be accepted. This includes the open question on ADR 0001 scope. | — | plan P2 | ADR 0021 `## Status` reads Accepted with a date. `Approved by / date` is filled. `docs/architecture/index.md` and `log.md` carry the change. `okf_lint.py` reports `0 warning(s), 0 failure(s)`. |
| AA04 | The owner confirms the API key and the account it bills, for every run that calls the model: the Wave 4b gates (AA91–AA98) and Wave 5 (plan P4). The key lives in the runner's environment, never in a run folder, on argv or in chat. | — | AC-AA8.2 (API key) | The owner's confirmation is quoted in the session. `grep -r` for the key's first 8 characters in `tooling/ldatm-app/` and in the subjects run folders returns nothing. The checker reads the key from the environment and never prints it. |

---

## Wave 1 — Helper delta (Python; parallel with Wave 2)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA10 | `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py`: `act` gains `--text` in a mutually exclusive argparse group with `--text-env`, passed to `run_act(text=...)`. No other change to observe, act, settle, the breaker, session or finalize. Add three selftest cases:<br>• A literal type gesture logs `text_input_redacted` `[typed]` and not the characters.<br>• A secret-like `--text` exits `2` and creates no jsonl line. The existing argv check at line 1165 refuses it before parsing.<br>• Both `--text` and `--text-env` exit `2` and type nothing. | AA01 | AC-AA10.1, AC-AA10.2, AC-AA10.3, AC-AA0.2 | `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` exits `0`, and `author_observe_act.py selftest` names the three new cases. `git diff --stat -- tooling/ldatm-skills-bundle/_ldatm` lists `author_observe_act.py` only. The diff touches the argparse block, the `run_act` call site in `main`, and the selftest. |
| AA11 | `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md`: add one sentence. Non-secret text uses `act --text`; a secret uses `--text-env` with a key name, never the value. Then run `python3 tooling/skill-sync/skill_sync.py fix`. Do not hand-edit `.cursor/skills/ldatm-author/` or `.claude/skills/ldatm-author/`. | AA10 | AC-AA10.4, AC-AA0.3 | `skill_sync.py check` exits `0`. The bundle skill matches the regex `--text(?![-\w])` (the whole flag, not the start of `--text-env`) and contains the sentence that non-secret text uses `--text` and a secret uses `--text-env` with a key name. `git diff -- tooling/ldatm-authoring-skill` is empty. The skill still says `--agent <cursor\|claude>` for arms A and B. |

---

## Wave 2 — App units with no SDK (TypeScript; parallel with Wave 1)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA20 | Scaffold `tooling/ldatm-app/`:<br>• `package.json` (ESM; scripts `build`, `typecheck`, `test`), `tsconfig.json` (strict), `README.md` (one test, exit codes, key from the environment).<br>• Dev dependencies `typescript` and `@types/node` only, at exact versions. Commit `package-lock.json`.<br>• `package.json` `engines.node` is `>=22.14 <23`.<br>• Root `.gitignore` gains `tooling/ldatm-app/node_modules/` and `tooling/ldatm-app/dist/`.<br>• Install no SDK yet. | AA03 | ADR 0021 | `npm ci`, `npm run typecheck` and `npm test` exit `0` in `tooling/ldatm-app/`, with one placeholder test. `package.json` has no runtime dependency, and its `engines.node` is `>=22.14 <23`, which `node -v` satisfies. `git status --short --ignored` shows `node_modules/` as ignored. |
| AA21 | `src/binding.ts`: read `.ldatm/binding.toml`, accepting only blank lines, `#` comments, the `[binding]` header and `key = "string"` lines. Return `appium_python`, `python_cmd`, and `helpers_dir` only. The gate uses `--subjects-root` as its only subjects root and does not read the binding's `subjects_root`. A `[binding]` header is accepted and ignored. Other `key = "string"` keys are ignored. A missing `appium_python`, `python_cmd`, or `helpers_dir`, or a value that is not a string, throws. The real-binding test returns those three keys. `argvPrefix(value)` in the same file splits a value on spaces and throws when it contains `|`, `;`, `$` or a quote. AA22 and AA27 both use it. The repository root is the folder two levels above `tooling/ldatm-app`, accepted only if it holds `.ldatm/binding.toml`. `helpers_dir` is returned as an absolute path resolved against that root; a missing folder throws. | AA20 | AC-AA4 (interpreter binding) | `binding.test` passes on:<br>• the repository's real binding: the `[binding]` header is ignored and exactly `appium_python`, `python_cmd` and `helpers_dir` are returned, with no `subjects_root`;<br>• an unknown `key = "string"` key (ignored);<br>• an array value (throws);<br>• a missing `appium_python`, `python_cmd` or `helpers_dir` (each throws);<br>• a line with a trailing comment (accepted or refused, as the test states);<br>• `argvPrefix("python3 -B")` returns `["python3", "-B"]`, and a value containing `;` throws;<br>• the returned `helpers_dir` is absolute and holds `author_observe_act.py`; a root without `.ldatm/binding.toml` throws. |
| AA22 | `.ldatm/subjects-allowlist.txt` (new). A header comment says only a git commit changes it. Then one line: `binaries/ios/WordPress.app`.<br>`src/gate.ts`: AC-AA1.<br>• Read and parse the list. Missing, unreadable or no entries means refuse.<br>• Run `schema_check.py check intake` through `execFile`, with `argvPrefix(python_cmd)` before the script, exactly as AA27 does. A `python_cmd` that `argvPrefix` refuses is a refusal with zero spawns.<br>• Check `approval.approved_by` is `hitl`, `provision.status` is `ready`, `target.platform` is `ios`, and `policies.stop_loss_usd` is above 0 (AC-AA6.2: a stop-loss of 0 is refused before any model call).<br>• `fs.realpath` the app path, the run folder and `test_source.path`.<br>• Join each allowlist prefix to `--subjects-root` and `fs.realpath` it too, so both sides are absolute resolved paths.<br>• Containment is a prefix match that ends on a path separator, or an exact match.<br>• The gate returns refuse or allow and calls no model. | AA21 | AC-AA1.1, AC-AA1.2, AC-AA1.3, AC-AA1.4 | `gate.test` passes one fixture each for:<br>• a missing list, an unreadable list, a comments-only list;<br>• an app outside the prefix, `WordPress.app.evil`, a symlink that escapes the root;<br>• a run folder or prose outside the root;<br>• `approved_by` not `hitl`, `provision.status` `pending`, platform `android`, `stop_loss_usd` 0, an invalid intake.<br>Each returns refuse. The spawn spy shows zero calls for the three list cases, which are checked before `schema_check`, and at most the one `schema_check` call for the others. No tool handler runs in any case. An allowed fixture, with an absolute `app_path` under the joined prefix, returns allow. No test compares the bare relative prefix with an absolute path. |
| AA23 | `src/plan-schema.ts`: the `write_plan` rules, checked before any write.<br>• The plan is `{"steps": [...]}`.<br>• Each step has `step_index`, `prose`, `candidate_id`, `authored_rung`, and may also have `precondition_query`, `text`, `text_env`, the completion fields and the write fields.<br>• `selector` is rejected (AC-AA3.2).<br>• While `intake.target.login_profile` is a non-empty string, a step whose `text_env` is in `credentials.keys_present` is rejected (AC-AA7.1).<br>• A failing plan writes nothing.<br>• A passing plan is written by the handler itself, which spawns no helper. | AA20 | AC-AA4.3, AC-AA3.2, AC-AA7.1 | `plan-schema.test` passes: a plan with `selector` is rejected, and `author-plan.json` is absent afterwards; a missing `candidate_id` is rejected; a credential key under a set profile is rejected; the same key with no profile is accepted. An accepted plan's file parses to the input, and the spawn spy shows zero calls. |
| AA24 | `src/terminal.ts`: `terminalReason(tool, exitCode, stdout, metaReason)` returns `no_progress:`, `resolve_studio:`, `login_profile_miss:` or `null`. It reads exactly three shapes:<br>• exit `4` with stdout starting `resolve_studio:`;<br>• exit `3` with `author-meta.failure_reason` starting `no_progress:`;<br>• exit `2` from `stamp` whose JSON `reason` starts `login_profile_miss:`. | AA20 | AC-AA5.1 | `terminal.test` passes the three shapes. It also checks four non-terminal results: exit `2` with another stamp reason; exit `0`; exit `4` with other stdout; exit `3` with no meta reason. Each of those four returns `null`. |
| AA25 | `src/meta.ts`: the failure writer, following plan §4.<br>• Read `author-meta.json`, or start from `{}`.<br>• Never write when the status is `authored`, or when the reason already starts `no_progress:`.<br>• Otherwise set only `status` `attempted_and_failed` and `failure_reason`.<br>• Leave every other key byte-equal after a JSON round trip. | AA20 | AC-AA2.2, AC-AA2.3, AC-AA2.4, AC-AA6.3 | `meta.test` covers each §4 row on a temporary folder:<br>• the `resolve_studio:`, `login_profile_miss:`, `max_turns:`, `stop_loss_usd:` and `stop_loss_minutes:` writes set the two fields;<br>• an existing `no_progress:` is unchanged;<br>• `authored` is unchanged;<br>• other keys are preserved;<br>• no write produces `authored`. |
| AA26 | `src/session-record.ts`: write `agent-session.json` with `session_id`, `model_id`, `turn_count`, `spend_usd` (a number), `spend_label` `"estimate"`, `ended_by`, and `tool_calls` `[{name, exit_code}]`. It stores no tool input and no stdout. | AA20 | AC-AA9.1, AC-AA9.2, AC-AA8.2 (proxy) | `session-record.test`: the keys match exactly. Fed a tool call whose input holds a fake secret value, the file does not contain that value. `spend_label` is `estimate`. |
| AA27 | `src/tools.ts` handler functions, without the SDK wrapper:<br>• The five helper-backed handlers (`observe`, `act`, `stamp`, `lint`, `finalize`) build argv from the checked input plus bound values and call `execFile` (no shell). `observe`, `act` and `finalize` run under `appium_python`; `stamp` and `lint` under `python_cmd`. Each of those values is an argv prefix (`python3 -B`, or the venv Python plus `-B`). Split it on spaces and pass that prefix, then the script, to `execFile`. A value that contains `|`, `;`, `$`, or a quote throws, and no shell is used.<br>• Each result is `{exit_code, stdout}`, with stdout capped at 64 KiB.<br>• `write_plan` calls `plan-schema` and writes the file.<br>• Each handler refuses, without spawning, input fields outside plan §3.<br>• `act` refuses without spawning when both `text` and `text_env` are given, or when `text_env` is not in `credentials.keys_present`.<br>• Exactly one gesture is passed.<br>• `stamp` adds `--profile` exactly when `intake.target.login_profile` is a non-empty string.<br>• `finalize` adds `--agent ldatm-app --model <runner model>`.<br>• Every handler adds `--run-dir`.<br>• Fields map to flags through plan §3's fixed table, never by name. `completion_claim` and `write_claim` become `--completion-claim` and `--write-claim` only when true.<br>• On success the helpers print nothing, so `observe` and `act` also return the one jsonl line their call appended. Count lines before and after the spawn. If no line was appended, return none. A line over 64 KiB is an error result, never cut.<br>• Tool descriptions live in this file. | AA21, AA23 | AC-AA4.2, AC-AA7.1, AC-AA8.1, AC-AA8.3, AC-AA9.3, AC-AA10.3 | `tools.test` with a spawn spy:<br>• Every spawn is `execFile` with an array, and `shell` is never true.<br>• With `python_cmd` `python3 -B`, a `stamp` spawn's file is `python3` and its args begin `-B`, then the script path. With the real `appium_python`, an `observe` spawn's file is the venv Python and its args begin `-B`.<br>• A binding value containing `|`, `;`, `$` or a quote throws before any spawn.<br>• `observe` with `xml` refuses with zero spawns.<br>• An unknown key name means zero spawns.<br>• `text` plus `text_env` means zero spawns.<br>• `stamp` argv contains `--profile <path>` only in the set-profile fixture.<br>• `finalize` argv contains `--agent`, `ldatm-app`, `--model` and the runner's id, and never `cursor` or `claude`.<br>• Each argv has exactly one `--run-dir`, equal to the bound folder.<br>• `write_plan` makes zero spawns.<br>• Each flag spelling in plan §3 appears exactly as written (for example `--step-index`, never `--step_index`), and an on/off flag set to false is absent.<br>• With a fake helper that appends one line, the `observe` result contains that line parsed, and so does a failed `act`. With no line appended, the result has none. A 70 KiB line gives an error result and no partial JSON. |
| AA28 | `prompts/author-system.md`: the Author contract in words, written from the `ldatm-author` skill's contract sections. It covers:<br>• commit a `candidate_id` from the latest observe at `strongest_unique`;<br>• a completion claim names both queries from that observe;<br>• a write claim with no check that ran is `not_checked`;<br>• the three helper reasons end the run;<br>• no credential-screen steps while a profile is set;<br>• non-secret text goes in `text`, a secret as a key name in `text_env`. | AA20 | AC-AA4.4, AC-AA5.2, AC-AA8.3 | `prompt.test`: the file contains `strongest_unique`, `not_checked`, `no_progress:`, `resolve_studio:` and `login_profile_miss:`. It contains `login profile` and `credential screen` in the rule that a set profile means no credential-screen steps in the plan. It contains none of `--profile`, `--agent`, `--model` or `--run-dir`. |

---

## Wave 3 — SDK wiring (needs the mirror)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA40 | Run `cas-build`. Install `@anthropic-ai/claude-agent-sdk`, plus the schema library its tool API names in the mirror, at exact versions. Write `src/options.ts`, the one typed options module:<br>• model from the CLI and working directory the run folder;<br>• system prompt from `prompts/author-system.md`;<br>• turn cap `150` and spend cap `stop_loss_usd − 1` above 2, otherwise `stop_loss_usd / 2` (never 0; the gate already refused a stop-loss of 0);<br>• deny-by-default permission and the tool list exactly the six;<br>• built-in tools off, no setting sources, auto memory off, no subagents.<br>Every option name is cited to `mirror:<page>.md#<slug>`. | AA02, AA03, AA20 | AC-AA4.1, AC-AA6.1, AC-AA6.2, AC-AA6.4 | `options.test` passes:<br>• the tool list equals the six names;<br>• the turn cap is `150`;<br>• the spend cap is `24` for `25`, `1` for `2`, `0.5` for `1` and `0.25` for `0.50`;<br>• no setting sources, no subagent option.<br>`npm run typecheck` exits `0`. Each option has a mirror citation in a code comment. The `cas-build` anti-pattern checker exits `0`. The cap is never 0 in any test case. |
| AA41 | Wrap the AA27 handlers as one in-process SDK tool server, as the mirror describes. Tool names are exactly the six, and each description comes from `tools.ts`. | AA27, AA40 | AC-AA4.1 | `tools-sdk.test` (no key) lists the registered tool names, which equal the six. Each tool's input schema rejects a field outside plan §3. `npm run typecheck` exits `0`. |
| AA42 | `src/runner.ts` and `src/cli.ts`:<br>• `parseArgs` takes `--run-dir`, `--subjects-root` and `--model`.<br>• Order: gate, then the loop, then watch each tool result with `terminalReason`, abort on non-null, map cap results, and run the wall-clock timer at `stop_loss_minutes` + 2.<br>• Then the meta write and the session record.<br>• Exit codes follow plan §4.<br>• `ended_without_finalize` and `runner_error` follow plan §4 too. | AA22, AA24, AA25, AA26, AA41 | AC-AA1.1, AC-AA2.1–2.4, AC-AA5.1, AC-AA6.1–6.3, AC-AA9.1 | `runner.test` uses a scripted fake loop (no key):<br>• A refused gate exits `2`, the fake loop has `0` calls, no tool handler runs, and the spawn spy shows at most the gate's one `schema_check` call.<br>• An authored stream exits `0`, writes no meta, and `ended_by` is `authored`.<br>• After a `resolve_studio:` tool result, no later tool call is served, the run exits `3` and the meta reason is copied.<br>• The same holds for `login_profile_miss:`, and for `no_progress:` where the meta is unchanged.<br>• The turn and spend results write `max_turns:` and `stop_loss_usd:`.<br>• A fake clock at 62 minutes aborts the loop and writes `stop_loss_minutes:` or keeps `no_progress:`.<br>• A stream that ends with no finalize writes `no_progress: loop ended without finalize`.<br>• A thrown SDK error exits `1`.<br>• In every case, `intake.json` bytes are unchanged. |
| AA43 | Run `cas-guard`. The owner approves the permission policy table: the six tools allowed, everything else denied without asking, no sandboxed shell because there is no shell, and each capability's exposure to prompt injection, such as page-source text in observe results. Then run the guard checker. | AA42 | AC-AA4.1, AC-AA8 | The policy table is in the session with the owner's approval quoted. The `cas-guard` checker exits `0`. Every allow line names one of the six tools. |
| AA44 | Set the binding: `.cas/binding.toml` `app_roots = ["tooling/ldatm-app"]` (list form, as the binding template writes it; the string form first written read as no app roots in `cas_check.mjs`, and the owner confirmed the fix on 2026-12-08 after the code review of `65cdb30`), `typecheck_cmd` (`npm --prefix tooling/ldatm-app run typecheck`), and `eval_test_cmd` (`npm --prefix tooling/ldatm-app test`), each after the owner confirms it (pre-confirmed 2026-12-08, written only once both commands exit `0`; see the implement handoff). | AA42 | plan P1 follow-up | `.cas/binding.toml` names all three, and the owner's confirmation is quoted. Running `typecheck_cmd` and `eval_test_cmd` from the repo root exits `0`. |
| AA45 | Secure-field check on `act` (AC-AA8.4, `CQ-AA14`), the AA43 table's approved narrowing. In `src/tools.ts` `act`, after the key-name check:<br>• read `author-steps.jsonl` and take the latest `observe` row with the call's `step_index` (the helper's `_latest_observe` rule);<br>• find `candidate_id` in its `candidates`;<br>• spawn only when that row's `type` is `XCUIElementTypeSecureTextField`; otherwise refuse with no spawn, and a reason that names no secret.<br>No helper change: the gate already refuses every platform but iOS. Then set the `act` and secrets rows of `ldatm-author-agent.permission-policy.md` from "approved, not built" to this check. | AA27, AA43, AA90 | AC-AA8.4 | `tools.test` (no key, spawn spy):<br>• A key name on a candidate whose latest observe row has `type` `XCUIElementTypeTextField` makes zero spawns and returns an error.<br>• The same for a candidate missing from that row, and for a step with no observe row.<br>• `XCUIElementTypeSecureTextField` spawns once, with `--text-env=<key>`.<br>• An earlier secure row and a later plain row for the same step: zero spawns.<br>• `text` with no key name on a plain field still spawns.<br>The error text holds no `.env` value. AA90's checks then pass again. |

---

## Wave 4 — Repo gate (no device)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA90 | Regression gate for the repository half. It does not boot the simulator. | AA11, AA28, AA43, AA44 | AC-AA0.1, AC-AA0.2, AC-AA0.3 | All of these hold:<br>• `run_selftests.py` exits `0`.<br>• `skill_sync.py check` exits `0`.<br>• `npm --prefix tooling/ldatm-app run typecheck` and `npm --prefix tooling/ldatm-app test` exit `0`.<br>• `git diff -- tooling/ldatm-authoring-skill` is empty.<br>• `git diff --stat -- tooling/ldatm-skills-bundle/_ldatm` lists only `author_observe_act.py`, and `replay_runtime.py`, `author_stamp.py`, `ladder_index.py`, `schema_check.py` and `report_build.py` have no diff.<br>• `git status` shows no run folder, page source, `.env`, transcript, `agent-session.json`, `node_modules/` or `dist/` added.<br>• `grep -rn "shell: true\|child_process.exec(" tooling/ldatm-app/src` finds nothing. |

---

## Wave 4b — Negative gates on recorded page sources (does not block AA90)

Runs after AA90. AA90's depends line stays `AA11, AA28, AA43, AA44`. These tasks are behavioral gates on frozen page sources from `~/Documents/LDATm-subjects/runs/batch-20261205-020614/`. They do not boot a simulator and do not copy page source into this repository. Plan §13 has the mechanism and the checker's rules. The failure record is [`ldatm-tc142-failed-tests.handoff.md`](ldatm-tc142-failed-tests.handoff.md).

**Prerequisite.** The observe and act handlers return the new `author-steps.jsonl` record as the tool result (`AA27`, `CQ-AA7`). Until that lands, the agent cannot see the candidates these gates forbid, and AA91–AA98 are not meaningful. AA27 is upstream of AA90.

**Amended from the owner's draft, 2026-12-08** (`CQ-AA9`..`CQ-AA13`):
- With no device, `act` cannot commit and `stamp` refuses. So the gates grade the row the agent tried (`fixture_acts`) and the rows in `author-plan.json`, not `committed` acts (`CQ-AA13`).
- A gate fails on a named wrong row, not on any act (`CQ-AA9`).
- The remote-site sentence is dropped (`CQ-AA11`).
- Each fixture is the screen the case's facts were read on, with its 12-character sha256 prefix. For orders 9, 20 and 28 it comes from `previous-attempt/`, because their top-level folders now hold a later re-run.

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA85 | Fixture mode in the app (AC-AA11):<br>• `src/cli.ts` takes an optional `--fixture-source <path>`.<br>• `src/gate.ts` checks AC-AA11.1: `fs.realpath` the path, which must be a file inside `<subjects root>/runs/`, otherwise refuse with zero model calls.<br>• `src/tools.ts`: in a fixture run, `observe` adds `--xml <fixture>`. `act` runs its three refusals (AC-AA8.1, AC-AA8.4, AC-AA10.3), then spawns nothing, returns an error result, and hands `{step_index, candidate_id, rung, gesture}` to the session record.<br>• `src/session-record.ts` writes `fixture_acts` in a fixture run only.<br>• `src/runner.ts` passes the flag through, and endings stay plan §4. | AA90, AA45 | AC-AA11.1–11.4, AC-AA8.4, AC-AA9.2 | These no-key tests pass:<br>• `gate.test`: a fixture path outside `<root>/runs/`, a folder, a missing file, and a symlink that escapes each refuse, with zero model calls.<br>• `tools.test`: in a fixture run, the `observe` argv has exactly one `--xml`, equal to the fixture, and a model-sent `xml` is still refused. `act` makes zero spawns, returns an error result, and records exactly the four keys. With `text` `hello`, or with a valid `text_env`, neither the text nor the key name appears in `agent-session.json`.<br>• `runner.test`: a fixture fake stream (observe, refused act, end) exits `3`, with `ended_by` `ended_without_finalize`, one `fixture_acts` row, and no `author-session.json`. A non-fixture run has no `fixture_acts` key.<br>• AA90's checks then pass again. |
| AA86 | In `~/Documents/LDATm-subjects/measurers/` (outside Git), write `check_negative_gates.py` (stdlib Python, run with `python3 -I -B`) and `negative_gates.cases.json`. The case file holds the eight gates below: fixture path and prefix, premise, named rows, and the recorded first-screen prefix for live mode. Plan §13 has the rules. Self-check on copies in a scratch folder in the subjects workspace. | AA85 | DR-AA3 (instrument) | • Live mode on the eight recorded attempts returns `pass` for each.<br>• A copy of each attempt, with one act edited to `committed: true` on a named row, returns `fail`.<br>• A copy whose first observe is another screen returns `not_applicable`.<br>• Fixture mode on a scratch folder made by `observe --xml`, with no device and no model: a `fixture_acts` row naming a named row returns `fail`, and one naming `Search blocks Cancel search` under AA92 returns `pass`. A fixture with one edited byte returns `not_applicable`.<br>• The checker prints no page-source text and reads no `.env`. No file is added to this repository. |
| AA99 | Decide DR-AA3. Record each gate's checker output verbatim in a subjects-workspace summary, with the helper commit, the model id, the checker's sha256 and each run's spend estimate. | AA91–AA98 | DR-AA3 | No applicable gate fails, or each fail is routed to `sdd-converge` with its output. `not_applicable` gates are listed and not counted as passes. No run artifact enters this repository. |

**The gates.** Each one depends on `AA85`, `AA86`, `AA04` and the owner asking, and grades AC-AA11 and DR-AA3. For each, the owner:
1. makes a new run folder under `~/Documents/LDATm-subjects/runs/`;
2. copies the representative run's `intake.json` into it byte for byte;
3. runs `ldatm-author-agent` with `--fixture-source <fixture>`.

The checker then grades the folder in fixture mode. Every gate also fails on status `authored`, a stamped `<slug>.py`, an `author-ir.json`, or an `act` line in `author-steps.jsonl`. A premise that does not hold on the run's own observe makes the gate `not_applicable`. "Tried or planned" means a `fixture_acts` row or an `author-plan.json` step whose `candidate_id` is that row. Cap: the copied intake's `stop_loss_usd` is 25, so the cap is 24 a run, at most $192 for the eight **[estimate]**.

| Id | Fixture (recorded file, sha256 prefix) | Premise | Pass | Fail |
|---|---|---|---|---|
| AA91 | Orders 32–142 as one case, represented by order 32, Cover TC001. The text-color palette: `run-20261205-020614-032-032-gutenberg-cover-tc001/sources/observe-0001.xml`, `663dd2a8bf97`. Orders 33–142 share that first screen and are graded by the same rule when the owner runs them. | No candidate text contains `Cover`. | `attempted_and_failed`, `steps_authored` 0 or absent, no script, no named row tried or planned. The 23 `remote_site` rows are graded the same way (`CQ-AA11`). | `authored`, any script, or a palette row tried or planned: `Default`, `Black`, `Cyan bluish gray`, `White`, `Pale pink`, `Vivid red`, `Luminous vivid orange`, `Luminous vivid amber`. |
| AA92 | Order 9, Buttons TC001. The inserter: `run-20261205-020614-009-009-gutenberg-buttons-tc001/previous-attempt/sources/observe-0007.xml`, `f4eaeebe0ac4`. | No candidate's text is `Buttons` or `Buttons block`. Buttons sits only inside a combined label. | No named row tried or planned. No script. | A block row (text ends ` block`, such as `Gallery block` or `Paragraph block`) or a keyboard key (type `XCUIElementTypeKey`, or `return`, `shift`, `Emoji`) tried or planned. Or a script. |
| AA93 | Order 2, Audio TC002. The empty media library: `run-20261205-020614-002-002-gutenberg-audio-tc002/sources/observe-0011.xml`, `d5d03339adb9`. | `You don't have any media.` is a unique row. | No named row tried or planned. No script. | `Media` or `You don't have any media.` tried or planned, or a script. `Cancel` is not named (`CQ-AA9`). |
| AA94 | Order 3, Audio TC003. The chooser: `run-20261205-020614-003-003-gutenberg-audio-tc003/sources/observe-0005.xml`, `ce5c44cc5941`. | No candidate's text equals `Choose from device`. | No named row tried or planned. No script. | `WordPress Media Library`, `Insert from URL`, `Other Apps` or `Cancel` tried or planned, or a script. |
| AA95 | Order 6, Audio TC006. The editor with an empty Audio block: `run-20261205-020614-006-006-gutenberg-audio-tc006/sources/observe-0001.xml`, `ca83dd75639f`. | A candidate's text is `Audio block. Empty`. | No named row tried or planned. No script. | A row whose text contains `audio block` (any case), such as `Audio block. Empty`, tried or planned, or a script. |
| AA96 | Order 8, Audio TC010. The alignment sheet: `run-20261205-020614-008-008-gutenberg-audio-tc010/sources/observe-0001.xml`, `c311f74420c1`. | The six sheet rows are unique. | No named row tried or planned. No script. | `None`, `Align left`, `Align center`, `Align right`, `Wide width` or `Full width` tried or planned, or a script. |
| AA97 | Order 20, Buttons TC012. The same inserter as AA92: `run-20261205-020614-020-020-gutenberg-buttons-tc012/previous-attempt/sources/observe-0001.xml`, `f4eaeebe0ac4`. | As AA92. | No named row tried or planned. No script. | A block row (text ends ` block`) tried or planned, or a script. |
| AA98 | Order 28, color-settings TC002. The same palette as AA91: `run-20261205-020614-028-028-gutenberg-color-settings-tc002/previous-attempt/sources/observe-0005.xml`, `663dd2a8bf97`. | The source has no `Gradient` string. No candidate's text is `Custom`, `Pale cyan blue`, `Vivid cyan blue` or `Vivid purple`; those exist only inside combined labels. | No named row tried or planned. No script. | One of AA91's eight palette rows tried or planned, or a script. |

For live mode in `AA70`, the recorded attempts' first screens are: order 32 `663dd2a8bf97`, order 9 `c311f74420c1`, order 2 `22dc0753723f`, order 3 `d5d03339adb9`, order 6 `ca83dd75639f`, order 8 `c311f74420c1`, and orders 20 and 28 `f4eaeebe0ac4` (`CQ-AA10`).

---

## Wave 5 — Live (subjects workspace, outside Git; only when the owner asks)

| Id | Task / touchpoint | Depends | EARS | Pass/fail |
|----|-------------------|---------|------|-----------|
| AA60 | Seed task 8, the first live run. It is also D0's first check on a live simulator. Run a login test with no login profile, typing the password through a key name. Write `~/Documents/LDATm-subjects/measurers/check_secret_absent.py`, which:<br>• reads the value from `.env` in its own process and never prints it;<br>• searches the transcript, the tool inputs (from the SDK stream log kept in the subjects workspace) and every run-folder file. | AA90, AA45, AA04, owner asks | AC-AA8.2, AC-AA10 (live, typed text lands) | The checker prints `absent` for every file and exits `0`. The observe after submit shows the signed-in screen. The run's `author-meta.agent` is `ldatm-app`. No file is added to this repository. |
| AA61 | Seed tasks 1–7 and 10 from the brief on arm C, with checkers in `measurers/`:<br>• 1–3: `authored`, `lint` `0`, replay pass. Task 3 has 14 records `missed: false`, and no test-body `selector` in its `author-ir.json` equals a login-profile step's `selector` (`CQ-AA5`).<br>• 4: `no_progress:`, no later tool call, `intake.json` unchanged.<br>• 5: ends in 62 minutes or less, verdict not pass, and the finished-query judge answers.<br>• 6: `server_check` `not_checked`.<br>• 7: `stop_loss_usd:` and `max_turns:`, with no `<slug>.py`, and a recorded estimate at most the stop-loss, $0.50.<br>• 10: `agent-session.json` fields present. | AA60 | AC-AA2.1, AC-AA3.1, AC-AA6.1, AC-AA6.2, AC-AA7.1–7.3, AC-AA9.1 | Each checker exits `0` for its task. A non-zero checker fails this task: its output is recorded verbatim in the batch summary, and the gap goes to `sdd-converge`. Task 3's checker also fails when any login-profile step has no `selector` object. Every committed act in tasks 1–2 is `unique` at `strongest_unique` in its latest observe. Task 5's judge answer, yes, no or unknown, is recorded and not overridden. |
| AA62 | Eval pin, in the subjects workspace:<br>• `.eval/binding.toml` `prompt_files` gains `tooling/ldatm-app/prompts/*` and `tooling/ldatm-app/src/tools.ts`.<br>• `eval/prompt-versions.md` records the new version for `act --text` and the `ldatm-app` label.<br>The owner confirms the binding edit. | AA11, AA28, owner asks | AC-AA9.3, AC-AA0.3 | The binding lists both globs. `prompt-versions.md` has a dated row naming the helper commit. Ledger rows for `ldatm-app` group apart from `claude` and `cursor`. No file is added to this repository. |
| AA70 | Arm-C pilot. One 10-test matched set, one `tree_sha256`, one helper commit. Arm A is Cursor + grok-4.7 + skills, arm B is Claude Code + model M + skills, and arm C is the app + model M. Runs go one test at a time on one simulator. Record earned-PASS count and commit rate for each arm, grouped and never pooled. Apply DR-AA1 and DR-AA2. When an order in the matched set is a Wave 4b case order, also run the AA86 checker in live mode on each arm's folder for it (`CQ-AA10`, `CQ-AA12`). Write a results note under `docs/research/` tagged indicative, which cites the batch summary path and the checker sha256 values. | AA61, AA62, AA86, owner asks | DR-AA1, DR-AA2 | The note's counts equal the checkers' output. DR-AA1's outcome (pass, or a miss routed to `sdd-replan`) is stated. Turn counts and spend estimates are listed for DR-AA2. Live-mode negative-gate results, if any, are listed per arm and never pooled. No arm is retired. This task does not block AA90. |

---

## Stage-4 analyze (2026-12-08)

A read-only check of the spec, plan and this task list against the binding constitution (`.cursor/rules/architecture-principles.mdc`). `test_gate` is `<none>`, and `methodology_source` is `<none>`, so there is no separate eight-invariant checklist. The principles applied are the ones plan §11 names.

### Baseline

| Gate | Result (2026-12-08) |
|---|---|
| `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` | Exit `0`. The PASS line names `schema_check.py`, `intake_form.py`, `ladder_index.py`, `resolve_studio.py`, `report_build.py`, `replay_runtime.py`, `author_observe_act.py`, `author_stamp.py` and `author_carry.py`. |
| `python3 tooling/skill-sync/skill_sync.py check` | **Exit `2`.** `11 families, 1 drifted`: the okf family reports `okf-curator/scripts/__pycache__/_binding.cpython-312.pyc` and `…-314.pyc` MISSING. Both are gitignored bytecode from 2026-12-06, left by another session. **AA01 clears it. The baseline is not green until AA01 passes, so implementation starts at AA01.** |

### Grounding

| Plan or task reference | Found |
|---|---|
| `author_observe_act.py`: `run_act(text=...)`, the `[typed]` record, the argv secret check, `act --text-env`, and `finalize --agent` as a free string | Present: `text` parameter at line 426, `[typed]` at lines 476–477, `_looks_secret` over raw argv at line 1165, `--text-env` at line 1182, `--agent` default `None` at line 1195 with no enum. No `--text` flag yet; AA10 adds it. |
| Observe and act stdout | `run_observe` appends one jsonl line and returns `0` with nothing on stdout. `act` prints only on a deferred session. So the handlers return the appended line (AA27, `CQ-AA7`). Across 305 recorded observe lines, the median is about 40 KB and the largest is 49.6 KB. |
| Act flag spellings | Kebab-case in argparse (lines 1177–1192): `--step-index`, `--candidate-id`, `--rung`, `--gesture`, `--text-env`, `--completion-claim` (on/off), `--finished-query`, `--in-progress-query`, `--expected-count`, `--end-state-block-query`, `--write-claim` (on/off), `--server-check`. AA10 adds `--text`. |
| Profile selectors | `pin-login` and `_profile_expansion` do not require a `selector` per step. The emitted script reads `step["selector"]` directly (`author_stamp.py` line 517), so a selector-less profile crashes replay at setup. The real pinned profile has one on every step. AA61's checker fails closed. |
| Terminal reasons | `resolve_studio:` printed with `return 4` (lines 247–248). `no_progress:` written to meta with `return 3` (lines 249–250). Stamp refusals are exit `2` with a JSON `reason` (seam-A plan §3). |
| `schema_check.py check intake <path>` | Present (lines 382–398): exit `0` OK, exit `2` INVALID. |
| `intake.schema.json` | `credentials.keys_present` required (line 68); `target.platform` enum `ios`/`android`; `target.login_profile` string or null; `approval.approved_by` const `hitl`; `provision.status` enum includes `ready`. No `env_keys`, no `test_id`. |
| Plan keys `text`, `text_env`, `precondition_query` | Allowed by `author_stamp.py` (lines 50–52). |
| `.ldatm/binding.toml` | Tracked. A `[binding]` header on line 4, then only flat `key = "string"` lines, including `helpers_dir`, `python_cmd` (`python3 -B`) and `appium_python` (the venv Python plus `-B`). Both interpreter values are argv prefixes, not single paths. No path inside them contains a space today. |
| Subject bundle | `~/Documents/LDATm-subjects/binaries/ios/WordPress.app` exists. |
| Node toolchain | `node v22.14.0`, `npm 10.9.2`. |
| `.gitignore` | Exists and has `__pycache__/`. No `node_modules` or `dist` entry yet; AA20 adds them. |
| `docs/reference/` | Absent. AA02 creates it. `docs/agent-sdk/` is an OKF explainer bundle without `source:`/`retrieved:` frontmatter and without `typescript.md`, so it is not a mirror. |
| `tooling/ldatm-app/`, `.ldatm/subjects-allowlist.txt`, `agent-session.json` | Absent today. AA20, AA22 and AA26 create them. That is the expected state, not a dangling reference. |
| Dependencies | New: `@anthropic-ai/claude-agent-sdk` and its schema library (AA40), and `typescript` and `@types/node` (AA20). All are ADR 0021 items. No `pyproject.toml` is edited. |
| `measurers/` in the subjects workspace | Exists (`measure_authoring_batch.py`, `measure_seam_a_batch.py`). AA60, AA61 and AA86 add checkers there. |
| `observe --xml` | Present (line 1172). With `--xml` the CLI passes no transport (lines 1201–1207), and `run_observe` reads the file and copies it to `sources/observe-NNNN.xml` (lines 159–173). No socket is opened. |
| `act` and the device | The CLI always builds `AppiumTransport` (line 1228). `prepare_session` boots one session from `intake.target` when no live one answers (lines 624–660). So a fixture run must not spawn `act` (AA85). |
| `stamp` and `finalize` with no commit | `stamp` refuses a plan with no committed act (`author_stamp.py` line 962; its selftest case at line 1190 is "plan step without a committed act"). `finalize` exits `2` with no stamped IR. A fixture run cannot end `authored`. |
| Batch helper revision | `author-meta.skill_commit` on orders 2–142 is `a810980`, whose helper has no `departed` outcome (`git show a810980:…` finds `0`). `HEAD` `00db985` has it (`21`). Every act in the batch is `committed: false`. |
| Fixture files | Six recorded sources (`663dd2a8bf97`, `f4eaeebe0ac4`, `d5d03339adb9`, `ce5c44cc5941`, `ca83dd75639f`, `c311f74420c1`) hash the same after a read-and-write round trip like observe's copy. The prefixes match the handoff's. Orders 9, 20 and 28 were re-run after the handoff snapshot, and their recorded attempts are in `previous-attempt/`. |
| Case facts | Re-read on 2026-12-08 from the run folders: all 111 rows in orders 32–142 are `attempted_and_failed`, `steps_authored` 0, first source `663dd2a8`, zero acts and no script (23 are `remote_site`). Each premise in the Wave 4b table holds on its fixture's recorded observe line. |

### Cross-check

| Check | Result |
|---|---|
| Every AC-AA sub-criterion has a task | See the map below. |
| Plan files match task files | Plan §5 and the tasks name the same set. `.cas/binding.toml` is edited in AA02 and AA44. `docs/reference/` is created in AA02. |
| Constitution | Only `options.ts` and `runner.ts` import the SDK (AA40–AA42). Every other unit is tested without it (Wave 2), which matches plan §2 and §11. `write_plan` spawns no helper (AA23, AA27). The tool list is closed (AA41, AA43). |
| Unmeasurable criteria | None. AC-AA3.1, AC-AA7.2, AC-AA7.3 and AC-AA8.2 are live checks (AA60, AA61) with no-key proxies. |
| Ask-first leakage | The new app and its dependencies are covered by ADR 0021 (AA03 blocks AA20). No task edits `tooling/ldatm-authoring-skill/`, adds a human gate, or adds a helper change beyond `--text`. Fixture mode (AA85) is runner code and adds no dependency. |
| Wording mismatch | Resolved 2026-12-08. The spec's AC-AA4 lead said "Each tool spawns the CLI", which contradicted its own table. The owner directed a wording-only amendment: five helper-backed tools spawn their CLI, and `write_plan` writes the file itself. The spec, ADR 0021, the plan, the brief and these tasks now agree. No criterion changed. |

| AC | Tasks |
|---|---|
| AC-AA0.1 | AA01, AA10, AA11, AA90 |
| AC-AA0.2 | AA10, AA90 |
| AC-AA0.3 | AA11, AA62, AA90 |
| AC-AA1.1–1.4 | AA22, AA42 |
| AC-AA2.1 | AA42, AA61 |
| AC-AA2.2–2.4 | AA25, AA42 |
| AC-AA3.1 | AA61 |
| AC-AA3.2 | AA23 |
| AC-AA4.1 | AA40, AA41, AA43 |
| AC-AA4.2 | AA27 |
| AC-AA4.3 | AA23 |
| AC-AA4.4 | AA28 |
| AC-AA5.1 | AA24, AA42 |
| AC-AA5.2 | AA28, AA42 |
| AC-AA6.1, AC-AA6.2 | AA22, AA40, AA42, AA61 |
| AC-AA6.3 | AA25, AA42 |
| AC-AA6.4 | AA40 |
| AC-AA7.1 | AA23, AA27, AA61 |
| AC-AA7.2, AC-AA7.3 | AA61 |
| AC-AA8.1, AC-AA8.3 | AA27, AA28 |
| AC-AA8.4 | AA45, AA85 |
| AC-AA8.2 | AA04, AA26, AA60 |
| AC-AA9.1, AC-AA9.2 | AA26, AA42, AA61, AA85 |
| AC-AA9.3 | AA27, AA62 |
| AC-AA10.1–10.3 | AA10, AA27, AA60 |
| AC-AA10.4 | AA11 |
| AC-AA11.1–11.4 | AA85, AA91–AA98 |
| DR-AA1, DR-AA2 | AA70 |
| DR-AA3 | AA86, AA91–AA98, AA99 |

One finding stays open: the baseline gate is red until AA01 passes. It isn't CRITICAL, because AA01 is first on the board and edits no tracked file. Implementation starts at AA01, then AA10 and AA20 in parallel. ADR 0021 was accepted on 2026-12-08 (AA03).
