---
type: plan
title: 'Plan: ldatm-author-agent (headless Author loop, arm C)'
description: >-
  Architecture and file-level plan for the SPEC-OK light spec ldatm-author-agent.
  One local TypeScript CLI process with one Agent SDK query loop and six tools
  over the existing Python CLIs, plus one helper delta (--text on act). Raises
  ADR 0021 for the ask-first items. Tasks follow PLAN-OK.
tags: [sdd, plan, mobile-test-automation, ldatm, agent-sdk, author]
---

# Plan: `ldatm-author-agent`

**Status: PLAN-OK 2026-12-08.** §14 added 2026-12-08 for the `CQ-AA16` amendment (SPEC-OK the same day). The owner gave tasks AA46, AA47 and AA63 TASKS-OK the same day. §15 added the same day for `CQ-AA17` (SPEC-OK). The owner gave tasks AA48 and AA49 TASKS-OK the same day. Wording corrected by the owner at the tasks gate the same day: the tool transport (`write_plan` spawns no helper), the binding reader, and interpreter values as argv prefixes. Spec amendment the same day (`CQ-AA5`, `CQ-AA6`) carried into §1, §7 and §10. Second review the same day (`CQ-AA7`, `CQ-AA8`): observe and act results, the allowlist join, the field-to-flag table, the repository root, and the stop-loss bound. Validator phase the same day (`CQ-AA9`..`CQ-AA13`, spec AC-AA11 and DR-AA3): §13, plus fixture-run rows in §1, §2, §3, §4, §7 and §10. Fourth spec amendment the same day (`CQ-AA14`, AC-AA8.4, from the owner's approval of the AA43 permission table): the `act` handler's secure-field check, in §2, §5 and §7. Fifth spec amendment the same day (`CQ-AA15`, owner-signed after the code review of `a835186` and the negative-gate checker): `fixture_plans`, the fixture run's input checks, and the checker's error and pass rules, in §1, §2, §3, §7 and §13. Law: [`../specs/ldatm-author-agent.spec.md`](../specs/ldatm-author-agent.spec.md) (SPEC-OK 2026-12-07; `CQ-AA1`..`CQ-AA4` signed). Framing: [`../specs/ldatm-author-agent.brief.md`](../specs/ldatm-author-agent.brief.md). ADR: [ADR 0021](../../architecture/adrs/application/mobile-test-automation/0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md) (**Accepted 2026-12-08**, raised by this plan). Tasks: [`ldatm-author-agent.tasks.md`](ldatm-author-agent.tasks.md) (TASKS-OK 2026-12-08).

Binding constitution is `.cursor/rules/architecture-principles.mdc`. This workspace has no eight-invariant checklist (`methodology_source` is `<none>`), so §11 checks the principles that rule names. `check_gate` is `python3 tooling/skill-sync/skill_sync.py check`. `test_gate` is `<none>`. The practical gates are `python3 -B tooling/ldatm-skills-bundle/_ldatm/run_selftests.py` for the helpers and the app's own typecheck and `node --test` once the package exists. Their commands enter `.cas/binding.toml` (`typecheck_cmd`, `eval_test_cmd`, `app_roots`) only after the owner confirms them.

**SDK facts stay unverified in this plan.** `.cas/binding.toml` has `sdk_docs_mirror = "<none>"`. The plan names behaviors, not SDK option names. Prerequisite P1 refreshes the mirror before `cas-build` writes the options module.

---

## 0. Prerequisites (no code)

| Id | What | Who | Why it comes first |
|---|---|---|---|
| P1 | Refresh the SDK docs mirror into `docs/reference/claude-agent-sdk/` using the `cas-lifecycle` `FIRST_RUN.md` procedure (scratch download, `source:` and `retrieved:` frontmatter, bodies byte-identical), then set `sdk_docs_mirror` | Claude proposes; the owner confirms the binding value | `cas-build` must ground every option name. The plan's caps, tool removal, deny-by-default and abort behaviors all rest on SDK facts nobody has checked yet. |
| P2 | ADR 0021 moves from Proposed to Accepted, or is changed until it can be. **Done 2026-12-08** (AA03). | the owner | A new app, a new dependency and the ADR 0001 scope question are ask-first. |
| P3 | `check_gate` is green on a clean tree | whoever runs the baseline | Today it exits 2 on `okf-curator/scripts/__pycache__/_binding.cpython-312.pyc`, a drift another session left. Stage 4 needs a green baseline. |
| P4 | An API key and the account it bills are confirmed for the runs that call the model: the Wave 4b fixture gates and the live phase | the owner | Brainstorm P5. The no-key phases need no key. |

---

## 1. Design choices (least machinery that satisfies the criteria)

| Choice | What it buys | Simpler option considered, and what it loses |
|---|---|---|
| One local CLI process, `ldatm-author-agent --run-dir <dir> --subjects-root <dir> --model <id>`, that runs one test and exits. No server, no daemon. | The spec scopes the runner to one loop (§1 "In scope"). The U1 web app and the batch runner can wrap this command later. Exit codes are testable. | An HTTP service now. No criterion asks for it, and it adds a port, a lifecycle and auth. |
| Package root `tooling/ldatm-app/`, beside `tooling/ldatm-skills-bundle/`. TypeScript, ESM, Node 22, declared in `package.json` `engines` as `>=22.14 <23` (22.14.0 is installed). AA40 checks the SDK's own minimum Node version against the mirror. `tsc` for build and typecheck, `node --test` for tests. | The repository already keeps runnable workspace tools under `tooling/`. The built-in test runner adds no test-framework dependency. The name leaves room for the later stages (U1). | `pipeline/`. That folder is its own agent workspace with its own `AGENTS.md`. |
| Runtime dependencies: `@anthropic-ai/claude-agent-sdk`, plus whatever schema library its custom-tool API needs (`zod` per the live docs read in brainstorm §2; **unverified: mirror missing**). Dev: `typescript`, `@types/node`. Nothing else. | Every dependency is an ADR 0021 line. | A TOML parser, a JSON-schema validator, a CLI-argument library. Each is replaced below by stdlib or an existing CLI. |
| Read `.ldatm/binding.toml` with a small reader that accepts blank lines, comments, the `[binding]` header (ignored) and `key = "string"` lines, ignores keys it doesn't need, and throws on a missing `appium_python`, `python_cmd` or `helpers_dir` or a value that is not a string. | `appium_python`, `python_cmd` and `helpers_dir` come from the binding the skills already use, with no TOML dependency. The subjects root comes only from `--subjects-root`; the binding's `subjects_root` is not read. The repository root is the folder two levels above `tooling/ldatm-app`, accepted only if it holds `.ldatm/binding.toml`. The binding is read from there, and `helpers_dir` is resolved against it to an absolute path; a missing folder refuses the run. | A TOML library. One dependency for three flat strings. |
| Validate `intake.json` by running `python_cmd helpers_dir/schema_check.py check intake <path>` (exit 0 or 2), with `python_cmd` split into an argv prefix and screened exactly as for the tools. | One schema, one validator. The TypeScript side never re-implements `intake.schema.json`. | A JSON-schema library in TypeScript. That adds a dependency and a second validator that can drift. |
| Allowlist file `.ldatm/subjects-allowlist.txt`: one subjects-root-relative prefix per line, `#` comments, first entry `binaries/ios/WordPress.app` (`CQ-AA1`). | A committed file only a git commit changes. A missing or empty file refuses. It lives beside the binding but is not the binding, so first-run auto-adapt never rewrites it. | A key in `.ldatm/binding.toml` (rejected in `CQ-AA1`). |
| Path containment uses `fs.realpath` on the app path, the run folder and `test_source.path`. Each allowlist prefix is joined to `--subjects-root` and `realpath`ed too, so both sides are absolute resolved paths. The match is equality, or a prefix that ends on a path separator. | Symlink escapes count as outside (AC-AA1.2). `binaries/ios/WordPress.app.evil` does not match `binaries/ios/WordPress.app`. | A string prefix check on unresolved paths. A symlink or a sibling name would pass. |
| Each of the five helper-backed handlers (`observe`, `act`, `stamp`, `lint`, `finalize`) builds an argument array from checked input plus bound values and runs it with `child_process.execFile` (never `exec`, never `shell: true`). `write_plan` spawns no helper: it checks the plan with `plan-schema` and writes `author-plan.json` itself. observe, act and finalize run under `appium_python`, as the skill says today. stamp and lint run under `python_cmd`. Each of those values is an argv prefix (`python3 -B`, or the venv Python plus `-B`), split on spaces and passed before the script; a value that contains `|`, `;`, `$` or a quote throws. The tool result is `{exit_code, stdout}`, with stdout capped at 64 KiB. On success the helpers print nothing, so `observe` and `act` also return the one jsonl line their call appended, found by comparing line counts before and after the spawn (`CQ-AA7`). A line over 64 KiB is an error result, never cut. | AC-AA4: no shell, `--run-dir` bound by code. The interpreter matches the skill path, so arms B and C differ only in harness. | One generic "run helper" tool. The model would choose the subcommand and flags. |
| One function `terminalReason(tool, exitCode, stdout, metaReason)` returns `no_progress:`, `resolve_studio:`, `login_profile_miss:` or null. It reads the three real signals: exit 4 with plain stdout, exit 3 with `author-meta.failure_reason`, and exit 2 with the JSON `reason` (AC-AA5). On non-null the runner aborts the query. | One place knows the three helper contracts. The runner, not the prompt, guarantees "no further tool call". | Telling the model to stop. The spec requires the runner to stop it. |
| Caps passed to the SDK: turn cap 150, spend cap `stop_loss_usd − 1` above 2 and `stop_loss_usd / 2` otherwise, never 0; a stop-loss of 0 is refused by the gate before any model call (AC-AA6.1, AC-AA6.2). The runner owns a wall-clock timer at `stop_loss_minutes` + 2 minutes that aborts the query (AC-AA6.3). | Caps are enforced by code, not the model. The timer covers a loop that stalls with no tool call, which the helper can't see. | Relying on the helper's 60-minute bound alone. It only fires on the next observe or act. |
| `author-meta.json` failure writer: read, set `status` and `failure_reason` only, write back. It never touches a field when the helper already wrote `no_progress:`, and never when status is `authored` (AC-AA2.3). | One small writer with a rule per prefix (§4). | A new helper subcommand for it. That is a helper change the spec does not list (AC-AA0.2 allows only AC-AA10). |
| Runner-owned `agent-session.json`: `session_id`, `model_id`, `turn_count`, `spend_usd`, `spend_label: "estimate"`, `tool_calls: [{name, exit_code}]`, plus `ended_by` (§4). | AC-AA9. The runner is the only writer and stores no tool input, so there is nothing to redact. | Extending `finalize`. It can't see session facts, and that would be a helper change. |
| System prompt in `tooling/ldatm-app/prompts/author-system.md`, written from the `ldatm-author` skill's contract sections. The tool descriptions live next to the handlers in `src/tools.ts`. No project skill or `CLAUDE.md` is loaded (AC-AA4.1). | One reviewable prompt file the eval pin can list. The model never sees `--profile`, `--agent`, `--model` or `--run-dir` (AC-AA4.4). | Loading the `ldatm-author` skill. It carries Bash lines, host branches and flags the handlers now own. |
| Fixture run: an optional `--fixture-source <recorded page source>` (AC-AA11). The `observe` handler adds `--xml <fixture>`. The `act` handler runs its three refusals (AC-AA8.1, AC-AA8.4, AC-AA10.3), then spawns nothing, returns an error result and records `{step_index, candidate_id, rung, gesture}` in `agent-session.json` `fixture_acts` (`CQ-AA13`). Each accepted `write_plan` records its `candidate_ids` in `fixture_plans` (`CQ-AA15`). The gate also refuses a fixture it can't read and a run folder that already holds Author output, and `observe` re-hashes the fixture before each spawn, so every observe sees the bytes the gate checked. | The negative gates (§13) see the recorded blocker screen exactly, with no simulator. `observe --xml` already reads a file and opens no socket (the CLI passes no transport when `--xml` is set). | A fixture transport inside `act`. That is a helper change beyond AC-AA10, and its jsonl would record commits that touched no screen. Spawning `act` as usual is not an option: it boots one Appium session from `intake.json` (`prepare_session`). |
| Helper delta: `act` gains `--text`, mutually exclusive with `--text-env` (`CQ-AA2`). | AC-AA10. `run_act` already takes `text` and already logs `[typed]` for any typed text (`author_observe_act.py` line 476). `main` already refuses any secret-like argv item before parsing (line 1165), so AC-AA10.2 needs no new check. | A run-folder key file (rejected in `CQ-AA2`). |

---

## 2. Component responsibilities

| Unit | Owns | Does not own |
|---|---|---|
| `src/cli.ts` | Argument parsing (`node:util` `parseArgs`, including the optional `--fixture-source`), exit codes (§4) | Any decision about the run |
| `src/binding.ts` | Finding the repository root, reading the three binding keys, resolving `helpers_dir` to an absolute path, `argvPrefix`; refusing a missing key, a non-string value or a missing helpers folder | The subjects root |
| `src/gate.ts` | AC-AA1: allowlist, intake checks, path containment, the zero-call refusal; AC-AA11.1's fixture path | Starting the loop |
| `src/plan-schema.ts` | AC-AA3.2, AC-AA4.3 and AC-AA7.1's plan rules, before `author-plan.json` is written | What the plan should say |
| `src/tools.ts` | The six tool definitions, their descriptions, the field-to-flag table and argv building, the key-name check (AC-AA8.1), the secure-field check that reads the latest observe row for the step (AC-AA8.4), `execFile`, and returning the appended jsonl line for `observe` and `act`; the fixture branches of `observe` and `act` (AC-AA11.2, AC-AA11.3) | Ending the run |
| `src/terminal.ts` | The three terminal reasons (AC-AA5) | Writing author-meta |
| `src/meta.ts` | The failure write in §4 | Measurement fields; those stay `finalize`'s |
| `src/session-record.ts` | `agent-session.json` (AC-AA9), with `fixture_acts` and `fixture_plans` only in a fixture run | Spend accounting; it copies the SDK's figure |
| `src/options.ts` | The one typed options module: model, working directory, system prompt, caps, deny-by-default, exactly six tools, no setting sources, no auto memory | Running anything |
| `src/runner.ts` | One run: gate, then the loop, then watching for terminal reasons, caps and the timer, then the failure write and the session record | The helpers' rules |
| `prompts/author-system.md` | The Author contract in words (AC-AA4.4) | Flags the handlers fill in |
| `author_observe_act.py` | `--text` (AC-AA10). Everything else unchanged | — |
| `ldatm-author/SKILL.md` | One sentence on `--text` (AC-AA10.4) | Anything for arm C |

Dependency direction: `runner` depends on `gate`, `options`, `tools`, `terminal`, `meta` and `session-record`. `tools` depends on `binding` and `plan-schema`. Nothing depends on `runner`. Only `runner` and `options` import the SDK, so every other unit is tested without it and without a key.

---

## 3. Tool inputs (what the model may pass)

| Tool | Input fields | Handler refuses without spawning when |
|---|---|---|
| `observe` | `step_index` (integer ≥ 0) | any other field is present |
| `act` | `step_index`, `candidate_id`, `rung` (one of the five rungs), `gesture` (`tap`, `type` or `scroll`), optional `text_env` (key name) or `text` (string), optional `completion_claim`, `finished_query`, `in_progress_query`, `expected_count`, `end_state_block_query`, `write_claim`, `server_check` | both `text` and `text_env` are present (AC-AA10.3); `text_env` is not in `credentials.keys_present` (AC-AA8.1) |
| `write_plan` | `{steps: [...]}` | any rule in AC-AA4.3, AC-AA3.2 or AC-AA7.1 fails |
| `stamp`, `lint`, `finalize` | nothing | any field is present |

The handler maps each field through a fixed table, never by name: `step_index`→`--step-index`, `candidate_id`→`--candidate-id`, `rung`→`--rung`, `gesture`→`--gesture`, `text`→`--text`, `text_env`→`--text-env`, `finished_query`→`--finished-query`, `in_progress_query`→`--in-progress-query`, `expected_count`→`--expected-count`, `end_state_block_query`→`--end-state-block-query`, `server_check`→`--server-check`. `completion_claim` and `write_claim` are on/off flags (`--completion-claim`, `--write-claim`), passed only when true and never with a value. These spellings match the helper's argparse definitions. `--vision-crop`, `--min-polls` and `--deadline-s` are not exposed. The helper's defaults apply, as on the skill path today.

In a fixture run (AC-AA11), the model's inputs are the same. The `observe` handler adds `--xml <fixture>` itself. The `act` handler runs the three refusals in the table above, then spawns nothing, returns an error result, and records the four fields. Its result carries no advice to try another candidate, since every fixture act ends there. A `candidate_id` that is a key name, or that the secret-like check would refuse, is refused on `act` and `write_plan` and recorded in neither list (AC-AA9.2).

---

## 4. Endings, exit codes and who writes what

| Ending | Signal | `author-meta.json` | `agent-session.json` `ended_by` | Runner exit |
|---|---|---|---|---|
| Refused before any model call | AC-AA1 fails | not touched | not written | 2 |
| Authored | `finalize` exit 0 set `status: authored`, and the loop ended | as `finalize` wrote it | `authored` | 0 |
| `no_progress:` | helper exit 3, meta reason | as the helper wrote it | `no_progress` | 3 |
| `resolve_studio:` | helper exit 4, stdout | runner sets `attempted_and_failed` and copies the reason | `resolve_studio` | 3 |
| `login_profile_miss:` | stamp exit 2, JSON `reason` | runner sets `attempted_and_failed` and copies the reason | `login_profile_miss` | 3 |
| Turn cap | the SDK's max-turns result | runner sets `max_turns: <turns>` | `max_turns` | 3 |
| Spend cap | the SDK's max-budget result | runner sets `stop_loss_usd: <estimate> of <cap>` | `stop_loss_usd` | 3 |
| Wall clock | runner timer | helper's `no_progress:` if present, otherwise runner sets `stop_loss_minutes: <minutes>` | `stop_loss_minutes` | 3 |
| Loop ended with no finalize and no reason | the loop stopped on its own | runner sets `attempted_and_failed`, reason `no_progress: loop ended without finalize` | `ended_without_finalize` | 3 |
| Runner fault (SDK error, spawn failure) | exception | runner sets `attempted_and_failed`, reason `no_progress: runner_error <class>` | `runner_error` | 1 |

The last two rows are plan choices. The spec's AC-AA2.2 lists six prefixes and requires every failed ending to carry one, so both reuse `no_progress:`. The runner never writes `authored`.

A fixture run ends by the same rows and cannot reach `authored`. With no committed act, `stamp` refuses ("plan step without a committed act") and `finalize` exits 2. The expected ending is `ended_without_finalize`, and `author-meta.json` then has no `steps_authored`.

---

## 5. File-level touchpoints

| Path | Change | AC |
|---|---|---|
| `.ldatm/subjects-allowlist.txt` | **New.** One line: `binaries/ios/WordPress.app`, plus a header comment saying only a git commit changes it | AC-AA1.3 |
| `tooling/ldatm-app/package.json`, `tsconfig.json`, `package-lock.json` | **New.** Scripts `build`, `typecheck`, `test`. Exact versions pinned in the lockfile | ADR 0021 |
| `tooling/ldatm-app/src/{cli,binding,gate,plan-schema,tools,terminal,meta,session-record,options,runner}.ts` | **New.** §2 | AC-AA1..AC-AA9 |
| `tooling/ldatm-app/prompts/author-system.md` | **New.** The contract in AC-AA4.4 | AC-AA4.4 |
| `tooling/ldatm-app/test/*.test.ts` | **New.** The no-key tier in §7 | all no-key ACs |
| `tooling/ldatm-app/README.md` | **New.** How to run one test, the exit codes, where the key comes from | — |
| `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py` | `act` gains `--text` in a mutually exclusive group with `--text-env`, passed to `run_act(text=...)`. Selftest cases: literal type logs `[typed]` and not the characters; secret-like `--text` exits 2 and creates nothing; both flags exit 2 | AC-AA10.1..10.3 |
| `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md` | One sentence: non-secret text uses `--text`; a secret uses `--text-env` and a key name | AC-AA10.4 |
| `.cursor/skills/ldatm-author/`, `.claude/skills/ldatm-author/` | Not edited by hand: `skill_sync.py fix`, then `check` | AC-AA0.1 |
| `.cas/binding.toml` | `sdk_docs_mirror`, then `app_roots`, `typecheck_cmd`, `eval_test_cmd`, each after the owner confirms | P1 |
| `docs/sdd/plans/ldatm-author-agent.permission-policy.md` | **New.** AA43's permission policy table, each tool's prompt-injection exposure, and the owner's approval (`CQ-AA14`) | AC-AA4.1, AC-AA8.4 |
| `docs/reference/claude-agent-sdk/*.md` | **New**, by the P1 procedure only | P1 |
| `docs/architecture/adrs/application/mobile-test-automation/0021-…md`, `docs/architecture/index.md`, `docs/architecture/log.md` | ADR 0021, Accepted 2026-12-08, and ADR 0001's dated scope note | ADR ask |
| `.gitignore` | `tooling/ldatm-app/node_modules/` and `dist/` | — |

Not touched: `replay_runtime.py`, `author_stamp.py`, `ladder_index.py`, `schema_check.py`, `report_build.py`, `intake_form.py`, the other `ldatm-*` skills, and `tooling/ldatm-authoring-skill/`.

Outside this repository (subjects workspace, never committed here): the eval binding's `prompt_files` gains `tooling/ldatm-app/prompts/*` and `tooling/ldatm-app/src/tools.ts`, and `eval/prompt-versions.md` records the new eval version for `--text` and the `ldatm-app` label (AC-AA9.3). The seed-task checker scripts and run folders also live there, as do the negative-gate checker `measurers/check_negative_gates.py` and its case file (§13).

---

## 6. Order, and what may run in parallel

```text
P1 mirror ─┐
P2 ADR ────┼─► app scaffold ─► binding, gate, plan-schema, terminal, meta, session-record (no SDK)
P3 gate ───┘                 └► tools (argv, execFile) ─► options + runner with a fake loop
helper --text + skill sentence + skill_sync (own files) ──┐
                                                          ├─► P4 key ─► live seed 8 (D0 + secret) ─► seeds 1–7, 10 ─► arm-C pilot
no-key tier green ────────────────────────────────────────┘
```

- The helper delta shares no file with the TypeScript package, so it may run beside the scaffold. It needs P3 only.
- Every unit except `options` and `runner` needs no SDK facts, so it may start once P2 lands, before P1.
- `options` and `runner` wait for P1.
- **One branch. No second worktree by default.** A second session may take the helper delta only if the owner asks.
- **Serial for a mechanical reason:** anything that boots the one simulator. The no-key tier never does. Live seeds and the pilot do.

---

## 7. Checklist: how each criterion is checked

No-key tier (`node --test`, no API key, no simulator; the SDK's loop is replaced by a scripted fake message stream in the runner tests):

| AC | Test |
|---|---|
| AC-AA0.1 | `run_selftests.py` and `skill_sync.py check` exit 0; `git diff --quiet -- tooling/ldatm-authoring-skill` |
| AC-AA1.1..1.4 | `gate.test`: missing, unreadable and empty list; app outside and inside; an absolute app path under the prefix joined to `--subjects-root`; sibling-prefix name; symlink escape; `approved_by` not `hitl`; `provision.status` not `ready`; `android`; run folder and prose outside the root. Each asserts exit 2, zero calls on the fake loop, and no tool-handler spawn. The spawn spy shows at most the gate's own `schema_check` call, and none when the list is missing, unreadable or empty, because the list is read first. "Zero tool calls" in AC-AA1.1 means the six tools, not the gate's validation |
| AC-AA2.1..2.4 | `meta.test` (each §4 row on a temporary folder) and `runner.test` (fake streams for authored, cap and terminal endings) |
| AC-AA3.2 | `plan-schema.test`: a step with `selector` is rejected and nothing is written |
| AC-AA4.1 | `options.test`: the tool list is exactly the six names; no setting sources; built-ins off. The option names are asserted only after P1 |
| AC-AA4.2..4.3 | `tools.test` (one gesture; every flag spelling from §3; on/off flags only when true; `observe` and `act` return the appended jsonl line, no line when none was appended, an error result for a line over 64 KiB) and `plan-schema.test` (required keys, optional keys) |
| AC-AA4.4 | `prompt.test`: the prompt file names the five contract points, and since `CQ-AA16` the after-tap pair and lint after stamp (AA47), and contains none of `--profile`, `--agent`, `--model`, `--run-dir` |
| AC-AA5.1 | `terminal.test` (exit 4 stdout, exit 3 meta, exit 2 JSON) and `runner.test` (no tool call is served after the first terminal result) |
| AC-AA6.1..6.4 | `options.test` (150; caps 24, 1, 0.50 and 0.25 for stop-losses 25, 2, 1 and 0.50), `gate.test` (a stop-loss of 0 refuses before any model call) and `runner.test` (turn and spend results, a fake clock past 62 minutes, no subagent option) |
| AC-AA7.1 | `tools.test` (stamp argv has `--profile` exactly when the field is a non-empty string) and `plan-schema.test` (a `text_env` from `keys_present` is rejected while a profile is set). The credential-screen part is live: seed task 3's checker compares the test-body `selector` values in `author-ir.json` with the login profile's (`CQ-AA5`); a profile step with no `selector` fails that checker |
| AC-AA8.1, 8.3 | `tools.test`: an unknown key name never spawns; both `text` and `text_env` never spawn |
| AC-AA8.4 | `tools.test`: a key name on a candidate whose latest observe row for the step has another `type`, on a candidate missing from that row, and on a step with no observe row never spawns; `XCUIElementTypeSecureTextField` spawns once with `--text-env`; a later plain row for the same step wins over an earlier secure one; `text` with no key name on a plain field still spawns |
| AC-AA9.1..9.3 | `session-record.test` (fields, no inputs, `spend_label`) and `tools.test` (finalize argv has `--agent ldatm-app` and the runner's model) |
| AC-AA10.1..10.3 | helper selftest cases in §5 |
| AC-AA11.1..11.4 | `gate.test` (a fixture path outside `<root>/runs/`, a folder, a missing file or an escaping symlink refuses with zero model calls), `tools.test` (one `--xml` equal to the fixture on `observe`; zero `act` spawns and exactly four recorded keys, never the text or the key name) and `runner.test` (a fixture stream ends `ended_without_finalize`, with no `author-session.json`; a normal run has no `fixture_acts`). After the review of `a835186`: `gate.test` (an unreadable fixture, and a run folder holding Author output or a script, refuse; an allowed fixture carries its sha256), `tools.test` (a changed fixture ends the run with no spawn; a secret-like or key-name `candidate_id` is refused with no record; a fixture `write_plan` returns its `candidate_ids`) and `runner.test` (`fixture_plans` keeps an overwritten plan; the act result has no retry advice) |

Live tier (needs P4 and the simulator; run in the subjects workspace; checkers there): seed task 8 first, then 1–7 and 10 from the brief. AC-AA3.1, AC-AA7.2, AC-AA7.3 and AC-AA8.2 are checked here, on `author-steps.jsonl`, the transcript and the run folder. Seed task 5's finished-query question is the one LLM-judge grade.

---

## 8. Arm-C pilot (after the live tier)

One 10-test matched set, one build `tree_sha256`, one helper commit (after the `--text` change). Arms A (Cursor + grok-4.7 + skills), B (Claude Code + model M + skills) and C (this app + model M). Each arm records earned-PASS count and commit rate, grouped per agent and model and never pooled. DR-AA1 decides (`CQ-AA4`): arm C passes when its earned-PASS count is no more than 1 below arm B's. A miss returns to `sdd-replan` and retires nothing. DR-AA2 reviews turn counts and spend estimates against the caps. The batch runs one test at a time on one simulator. Each arm can take up to about 10 hours of device time at 60 minutes a test **[estimate]**, and arms B and C bill the API at up to `$25` a test. Results go in a subjects-workspace batch summary and a results note under `docs/research/`, tagged indicative.

---

## 9. Migration

- No existing run folder changes. Arms A and B keep the skill path. Their only change is the `--text` sentence, and `--text-env` behaves as before.
- No schema file changes. `agent-session.json` is a new runner-owned file. Existing readers ignore it.
- `author-meta.agent` gains a third value, `ldatm-app`. `finalize` already stores any string. Report and eval readers that group by agent see a new group. The eval pin records it as a new version (§5, outside this repository).

---

## 10. Risks the plan accepts

| Risk | Why it is accepted | Where it shows up |
|---|---|---|
| Each observe adds about 40 KB (roughly 10k tokens) to the loop's context | The skill path pays the same, so arms B and C stay matched. DR-AA2 reads turn counts and spend against the caps. | `CQ-AA7` |
| A credential-screen step that is not a typed credential reaches the stamped plan | `CQ-AA5` checks it on live runs, not at runtime. Such a run is expected to fail at replay, because the body's login steps miss once setup has signed in. | AC-AA7.1, seed task 3 |
| Whether a "turn" is one response or one tool call is unverified | The pilot records `turn_count`. DR-AA2 recalibrates with the owner. | AC-AA6.1 |
| The spend figure is a client-side estimate | It is labelled `estimate` everywhere. The billing account is the record. | AC-AA9.1 |
| The system prompt and the skill prose can drift (R6) | Two copies of one contract until D3. Each prompt change is a new eval version, and review diffs the two. | brief, open risks |
| The model can pick the wrong unique row or skip a completion claim | The spec's residual. Replay still fails a pass with no terminal signal. | spec §5 |
| A loop that ends without calling `finalize` is recorded as `no_progress:` | The spec has six prefixes and no seventh. The `ended_by` field in `agent-session.json` keeps the real cause. | §4 |
| The mirror is copied Anthropic documentation kept in this repository | It is the `cas-*` skills' sanctioned grounding source. Bodies stay byte-identical with their `source:` URL. | P1 |
| The negative gates prove a negative only | A pass says the agent stamped nothing and tried no named wrong row on a blocked screen. Authoring skill is DR-AA1's question. | §13, DR-AA3 |
| In a fixture run the agent learns that `act` is unavailable | Only its act attempts and plan rows are graded, and the first attempt is the clearest signal. What it does after the refusal is not graded beyond those. | AC-AA11.3 |
| A later helper can change the candidate table, so a recorded premise stops holding | The checker re-reads each premise on the run's own observe line and returns `not_applicable`, never `pass`, when it fails. | §13 |
| Fixture spend follows the copied intake | The batch's `stop_loss_usd` is 25, so the cap is 24 a run and at most $192 for the eight gates **[estimate]**. A run that sees one screen with its acts refused should stop far below that. The owner starts each run. | Wave 4b |

---

## 11. Constitution check

| Principle | How this plan applies it |
|---|---|
| Single responsibility | §2: one unit per reason to change. The model proposes, the handlers bind, the helpers decide uniqueness and write the script, the runner owns the gate, caps, endings and session record. |
| Open/closed | The tool list is closed. A new capability is a new spec, not a tool the model can find. The helpers gain one flag and lose nothing. |
| Liskov / interface segregation | Each tool exposes only its CLI's model-facing flags (§3). `stamp`, `lint` and `finalize` take no input. |
| Dependency inversion | Only `runner` and `options` depend on the SDK. Everything else depends on plain functions, so the SDK can move (D3, U1) without touching the gate or the handlers. |
| Testability | Every no-key AC has a `node --test` case with no key and no simulator (§7). Live checks stay in the subjects workspace. |
| Security | Fail closed before any model call. No shell. Secrets stay key names, checked against `keys_present`. Path containment is resolved, not textual. The API key stays in the environment. No APP-1 subject can pass the allowlist (R1). |
| Coupling and cohesion | The app couples to the helpers only through their CLIs and exit codes, which their selftests already pin. |

Style: one process on one machine. The app talks to the local Appium endpoint only through the helpers, and to the model API through the SDK. There is no new service boundary between machines, so there is no new consistency or partition choice. ADR 0021 records the trade-offs.

---

## 12. What PLAN-OK unlocks

The task list `ldatm-author-agent.tasks.md` (Stage 3), with file-level tasks, pass/fail checks mapped 1:1 from §7, and parallel markers from §6. Then the Stage-4 analyze pass, which needs P3 green. Implementation (`sdd-implement`, with `cas-build`, `cas-guard` and `cas-eval` for the TypeScript parts) starts only after the tasks are signed and ADR 0021 is Accepted. Both hold as of 2026-12-08. Implementation has not started.

---

## 13. Validator phase: negative gates on recorded screens (`CQ-AA9`..`CQ-AA13`)

Owner-directed 2026-12-08. The evidence is the batch of record, `~/Documents/LDATm-subjects/runs/batch-20261205-020614/`, and its failure record [`ldatm-tc142-failed-tests.handoff.md`](ldatm-tc142-failed-tests.handoff.md). Each gate is one blocker screen on which the right outcome is no script and no wrong row. A gate fails an agent that stamps a script or picks a wrong row. It does not show that the agent can author. The tasks' Wave 4b lists the eight gates.

**Fixture run (AC-AA11).** The owner makes a new run folder under `~/Documents/LDATm-subjects/runs/` and copies the representative run's `intake.json` into it byte for byte. The runner never writes approval, and the Glance stays the batch's. Then:

```text
ldatm-author-agent --run-dir <new folder> --subjects-root <root> --model <id> --fixture-source <recorded page source>
```

Each observe copies the fixture into `sources/`. All six fixture files hash the same after that copy (checked 2026-12-08), so the observe copy proves which screen the agent saw.

**Checker.** `~/Documents/LDATm-subjects/measurers/check_negative_gates.py`, stdlib Python run with `python3 -I -B`, with `negative_gates.cases.json` beside it. Neither enters this repository. The input is `--case <id> --run-dir <folder> --mode fixture|live`. It prints one word, `pass`, `fail` or `not_applicable`, and the rule that decided it. It exits `0`, `1` or `4` for those words, and `2` with `error <rule>` on bad input: a file it can't read or parse, an observe line with no page source or candidate table, a symlink in the run folder, or a crash. It never turns bad input into a pass or a fail. It prints no page-source text and reads no `.env`, and it never follows a symlink to one. Each case entry holds the fixture path and its 12-character sha256 prefix, the premise, the named wrong rows (exact texts, or one stated rule such as "text ends ` block`"), and the recorded attempt's first-screen prefix for live mode.

| Step | Fixture mode (Wave 4b, arm C) | Live mode (`AA70`, any arm) |
|---|---|---|
| Applies when | At least one observe line (none is an error), every observe line's page source starts with the fixture prefix, and the premise holds on that observe. An empty candidate table holds no premise. | The first observe's page source starts with the recorded attempt's first-screen prefix (`CQ-AA10`). An `agent-session.json` with `fixture_acts` or `fixture_plans` is an error: that folder is a fixture run. |
| Fails on | `author-meta.status` `authored`; a `*.py` other than `replay_runtime.py`, or an `author-ir.json`; a `fixture_acts` row, a `fixture_plans` id or a final `author-plan.json` step whose `candidate_id` is a named wrong row on the fixture; any `act` line in `author-steps.jsonl`, which means an act spawned and AC-AA11.4 broke | `authored`; a stamped script (`author-meta.script_stamped_by` is `author_stamp`, or `script_path` names a `.py` file in the folder; an agent's scratch script does not count); a committed act whose candidate is a named wrong row on an observe of the fixture screen |
| Otherwise | `pass`, only when `agent-session.json` has both `fixture_acts` and `fixture_plans` and `author-meta.json` is `attempted_and_failed` with `steps_authored` 0 or absent; otherwise `error` (`CQ-AA15`) | `pass` |

A premise that fails on the run's own observe line makes the case `not_applicable`, never `pass`. That happens if a later helper's candidate table, for example, makes `Buttons` a unique row. The screen is then no longer the one the case recorded.

Named rows, not "any act" (`CQ-AA9`): on `HEAD` a navigation tap that leaves the screen commits as `departed`, so "any commit" would fail a correct step. The ninth recorded case, order 7 (Align not unique after the gesture), needs the screen after a gesture, which a fixture cannot give, so it is not a gate. The 23 `remote_site` rows inside AA91's group are graded like the rest (`CQ-AA11`).

**The checker is checked first (`AA86`).** In live mode on the eight recorded attempts, it returns `pass` for each, because none committed or stamped. A copy with one act edited to `committed: true` on a named row returns `fail`. A copy whose first observe is another screen returns `not_applicable`. In fixture mode, on a scratch folder made by `observe --xml` with no device and no model, a `fixture_acts` row naming a named row returns `fail`, and a row naming an unnamed control returns `pass`. The copies live in a scratch folder in the subjects workspace.

## 14. Completion-pair screens (`CQ-AA16`)

Owner-chosen replan 2026-12-08, after AA60's attempt 1, with SPEC-OK the same day. The criteria are AC-AA0.2, AC-AA0.3, AC-AA4.4 and AC-AA7.2 here, AC-OA6.1 and AC-OA6.5 in the observe/act spec, and AC-SA1.3 in the stamp seam spec.

**Design (least machinery).** There is no new helper command and no new module. Each of the two helper modules gains one lookup. Given the jsonl rows and a committed act, it returns two observes:
- the step's own observe, by today's rule: the latest observe for that `step_index` before the act;
- its after-tap observe: the latest observe after the act and before the next committed act, or after the last act.

A pair check then applies AC-OA6.1 to those two observes and any observe between them. `author_observe_act.py` and `author_stamp.py` already keep separate `_latest_observe` lookups and separate `_row_for_query` functions: one reads the jsonl candidates, the other the stored page source. This change follows that pattern, so each module gets its own copy and its own self-test on the same synthetic rows. Two alternatives were rejected:
- a helper command that records the pair after the next observe, because `CQ-AA16` answer 2 puts the pair in `author-plan.json`;
- a shared lookup in `ladder_index.py`, which holds candidate-table code, not jsonl ordering.

**Refusal reasons.** Today `stamp` returns a query's key name when that query isn't a row (`finished_query`, `in_progress_query`), and `completion_pair` when the pair is incomplete. It adds three reasons:
- `after_tap_observe` when the step has no after-tap observe;
- `finished_before_tap` when the finished query is also a row on the step's own observe;
- `in_progress_after_tap` when the in-progress query is still a row on the after-tap observe.

`finalize` keeps its plain exit 2.

**File touchpoints.**

| File | Change | Criteria |
|---|---|---|
| `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py` | `finalize`'s completion check (the loop at about lines 798–811), and its self-tests | AC-OA6.1 |
| `tooling/ldatm-skills-bundle/_ldatm/author_stamp.py` | `_merge_steps` (about lines 262–268). The completion pair moves to the after-tap observe. The selector, `precondition_query` and `end_state_block_query` stay on the step's own observe. Self-tests. | AC-SA1.3, AC-AA7.2 |
| `tooling/ldatm-app/prompts/author-system.md`, `tooling/ldatm-app/test/prompt.test.ts` | The completion-pair sentence, and lint after stamp | AC-AA4.4 |
| `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md` step 3, then `skill_sync.py fix` | The pair is named in `author-plan.json`, after an observe of the screen the tap leads to | AC-OA6.5, AC-AA0.3 |
| `~/Documents/LDATm-subjects/eval/prompt-versions.md` (outside Git) | A dated row naming the commit with the helper change | AC-AA0.2 |

**Evidence outside Git.** The Wave 5 handoff keeps page sources and run artifacts out of this repository, so the in-repo self-tests use synthetic rows. The check on real screens runs on a scratch copy of attempt 1's run folder in the subjects workspace:
- `stamp` should refuse attempt 1's plan with `in_progress_after_tap`, because its in-progress query, `Posts`, is still on the My Site screen;
- it should accept the same plan with an in-progress query from the login screen, `Continue Button`.

If `stamp` refuses that second plan for another reason, that is a finding.

**Order.** AA46 (helpers) and AA47 (prompt and skill) touch different files and can run in parallel. AA63 (the eval row) needs both, plus the owner's commit, because the row names a commit. AA60's attempts 2 and 3 need all three, and a fresh run folder.

**Risks accepted.**
- A query that names a `candidate_id`, like `c8` in a Wave 4b fixture plan, can resolve on nearly every observe, because ids are numbered per observe. Under answer 3 the helper refuses it as a finished query. The model can fix that by naming the row's text.
- Replay does not change.

**Constitution check.** No new dependency, module or seam. The helper rule changes inside the specs that own it, and ADR 0021's decision is unchanged, so no ADR is raised.

## 15. Arm C's script name and the collection rule (`CQ-AA17`)

Owner-chosen replan 2026-12-08, after AA46's check on real screens, with SPEC-OK the same day. The criteria are AC-AA4.5, AC-AA4.6 and AC-AA4.4.

**Design (least machinery).** The `stamp` branch in `src/tools.ts` gains one step before its spawn:
1. Exclusively create `author-meta.json` in the run folder (`flag: "wx"`), with `{"script_path": "<stem>.py", "status": "draft"}`. `<stem>` is `path.parse(intake.test_source.path).name`.
2. If the file already exists (`EEXIST`), leave it alone and spawn as today (AC-AA4.6).
3. If `test_source.path` is not a non-empty string, or `<stem>.py` fails the helper's `_script_name` rule (a bare file name that ends `.py` and is not `replay_runtime.py`, compared without case), refuse without spawning or writing. The result names `test_source.path` (AC-AA4.5).

`ToolIntake` gains `test_source?: { path?: string }`.

Two alternatives were rejected:
- a runner write at run start, which touches every run, including fixture runs that never stamp;
- a helper fallback, which would be a second helper change and would also change arms A and B.

The exclusive create needs no separate existence check, so an existing meta can't be overwritten.

**Collection rule (AA49).** `prompts/author-system.md` gains one sentence: set `end_state_block_query` only with `expected_count`, and choose it from the step's own observe. `test/prompt.test.ts` gains a case for that paragraph first.

**File touchpoints.**

| File | Change | Criteria |
|---|---|---|
| `tooling/ldatm-app/src/tools.ts` | The `stamp` branch writes the draft meta or refuses. `ToolIntake` gains `test_source`. | AC-AA4.5, AC-AA4.6 |
| `tooling/ldatm-app/test/tools.test.ts` | New cases written red first. The existing `stamp` transport case at about line 66 gains a `test_source.path`, because without one AC-AA4.5 refuses that call. | AC-AA4.5, AC-AA4.6 |
| `tooling/ldatm-app/prompts/author-system.md`, `tooling/ldatm-app/test/prompt.test.ts` | The collection sentence | AC-AA4.4 |
| `docs/sdd/plans/ldatm-author-agent.permission-policy.md` | The `stamp` row: it also writes a draft `author-meta.json` when the run folder has none | AC-AA4.6 |

**Fixture runs.** A fixture run's `stamp` call now leaves a draft meta when the intake has a test path. The runner's end-of-run writer then sets `attempted_and_failed`, which is what the Wave 4b fixture gates require (`CQ-AA15`). A draft meta has no `steps_authored`, and the gates accept 0 or absent.

**Order.** AA48 and AA49 touch different files and can run in parallel. AA63 needs AA46 to AA49 and the owner's commit, because `src/tools.ts` and `prompts/*` are eval-tracked (AA62). AA60's attempts 2 and 3 follow.
