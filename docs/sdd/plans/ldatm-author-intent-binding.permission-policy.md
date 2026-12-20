---
type: plan
title: 'Permission policy: arm C ask tool and defer path (intent binding)'
description: >-
  The cas-guard step 2 policy table for the Author app's seventh tool,
  mcp__ldatm__ask, its PreToolUse defer gate, the paused exit and the resume,
  and the review that stays outside the agent. Changes to the approved AA43
  table only; every other row stands. Approved by the owner on 2026-12-09. No
  code exists yet.
tags: [sdd, plan, mobile-test-automation, ldatm, agent-sdk, author, permissions, human-in-the-loop]
---

# Permission policy: arm C's ask tool and defer path

**Approval:** approved by the owner on 2026-12-09, quoted in §5. This line is the record. The owner re-approved three rows for the decision form on 2026-12-11 (task `AS12`), also quoted in §5. The owner approved the free-text answer rows on 2026-12-12 (task `FA12`), also quoted in §5. Written 2026-12-09 for the spec [`../specs/ldatm-author-intent-binding.spec.md`](../specs/ldatm-author-intent-binding.spec.md) (SPEC-OK 2026-12-09; AC-IB4.6, AC-IB6.7, AC-IB10.2) and [ADR 0022](../../architecture/adrs/application/mobile-test-automation/0022-bind-prose-intent-through-a-person-and-seal-what-replay-runs.md) (Accepted 2026-12-09). Accepting the spec and the ADR did not approve this table; the separate approval in §5 did (task `IB21`). Arm C tasks `IB30`–`IB35` may now start once their other dependencies are done.

**Status: complete** (`IB36`, 2026-12-09). The arm C code exists (`IB30`, `IB31`), its exit checks pass (`IB34`, the block in §4), and the live defer-and-resume run on the simulator passed (`IB36`). On 2026-12-09 the owner replanned that run ("Split: SDK probe, then device"), because AC-AA11.4 forbids a fixture run an Appium session and every resume opens one: `IB35` is a probe of the SDK round trip and `IB36` one arm C run on the simulator. §4's "Live run" line is left as approved. **`IB20` done 2026-12-09:** the mirror now holds Claude Code's hooks page as `claude-code-hooks.md` (retrieved 2026-12-09, body byte-identical to upstream). Its "Defer a tool call for later" section documents the round trip, and the rows below cite it. These are vendor documentation, not a run on this app. Two points stayed open until `IB35`, which settled both on 2026-12-09:
- how the TypeScript `query()` resumes with no prompt: it can't. `prompt: ""` is sent as a prompt and closes the paused call unrun, and a stream resume replays the call before the in-process server connects. So a resume now sets `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME=1` and sends a fixed recall prompt (the two rows changed with the owner's approval, §5);
- whether the resumed call reaches the gate as this design assumes: the paused call is skipped, and the model's new call with the same input reaches the gate, is allowed and runs once (`defer-probe.js` shape `recall`, 11 of 11). `IB36` then passed on the simulator on 2026-12-09 (`run-20261209-210135-ib36-ask`), so the status is complete.

**What the code would enforce, at its weakest row.** The model can call `mcp__ldatm__ask` freely, and each call pauses the run until a person answers on a served form. The handler returns only an answer bound to that form's one-time token for that exact input. The bar against a same-host process that writes the answer file itself is the one AC-H4.1 accepted (`CQ-H3`): raised, not cryptographic. The review is never a tool: the model can't see or make the decision.

Scope: `tooling/ldatm-app`, `@anthropic-ai/claude-agent-sdk` 0.3.337 installed (bundled Claude Code 2.1.337). `onFailure: "block"` needs v0.3.317 (`hooks.md#block-the-action-when-a-callback-fails`), so the installed version meets it. Mirror pages are under `docs/reference/claude-agent-sdk/`, retrieved 2026-12-08. The base is the approved AA43 table, [`ldatm-author-agent.permission-policy.md`](ldatm-author-agent.permission-policy.md). Its rows for the six existing tools, built-ins, subagents, sandbox, tool search, secrets, settings sources and host environment are unchanged and not repeated.

## 1. Inventory (cas-guard step 1)

- **New capability:** `mcp__ldatm__ask`. Input: `step_index`, trigger (T1–T5), proposal sentence, reason, proposed rows (candidate ids from one cited observe), optional binding phrase. **On the decision form** (owner-approved change, 2026-12-11, §5; ask-on-screen spec AC-AS10.1): `observe_path`, `step_index` (an integer from 0) and `decisions`, a list of `{phrase, prose_ref, step_index, rows, pick, reasoning, confidence}`. The signed shape above stands for an ask on the signed form. Its handler spawns `author_observe_act.py ask-status` and reads; it writes nothing.
- **New process paths outside the model:** the runner's paused exit (on `stop_reason: "tool_deferred"` it calls `ask-open` and `pause`, and writes `pause-state.json`); `--resume` (calls `ask-status` and `resume`, then `query()` with `resume: <session_id>`); the review, after `finalize` returns `awaiting_review`, served and applied by the helper.
- **Rule sources:** unchanged. `settingSources: []`, `strictMcpConfig: true`, no plugins, no skills. Managed settings still load (AA43 row).
- **Untrusted channels:** unchanged (the subject app's page source through `observe`). New: the ask's proposal text is model output shaped by that channel, and it reaches a person.

## 2. Policy table (changes to AA43)

| Capability | Decision | Mechanism | Guarantee | Gap / note | Mirror |
|---|---|---|---|---|---|
| `mcp__ldatm__ask`: pause the run with a proposal; on resume, return the person's bound answer | human approves later | **Not** in `allowedTools`. A `PreToolUse` hook, `askDeferGate`, with matcher `mcp__ldatm__ask` and `onFailure: "block"`: `defer` when no answer is bound to this exact input, `allow` when one is. **An answer is bound to an input only as AC-AS6.10 of the ask-on-screen spec allows** (owner-approved change, 2026-12-11, §5): `ask-status --input` reports `unasked` for an input that AC-AS6.10 treats as unasked, and the gate defers. The gate denies a refusal of Table R2 (`stale_observe`, `judge_first`, `return_first`) with its next move, as it denies `ask_shape` (AC-AS6.14, AC-AS10.6); it serves no form and does not pause. **It denies an ask the helper refuses `free_text_credential` the same way** (owner-approved change, 2026-12-11, §5, task `F19`): a decision's `reasoning` or `phrase` holds a credential value from the intake's env file, and the reason carries the cause and the move "Repeat the call with the field put right", never the text or the field's name. Any other refusal the gate doesn't know still throws, so `onFailure: "block"` blocks the call. No `updatedInput`. `dontAsk` stays. **On resume the paused call is skipped, not replayed** (owner-approved change, 2026-12-09, §5): `authorOptions` sets `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME=1` in the SDK `env` (`SKIP_DEFERRED_ON_RESUME`), and the runner's fixed `recallPrompt` names the paused call's `tool_use_id` and asks the model to call `ask` again with the same input, quoting none of it. **`to_read` → `allow`** (owner-approved change, 2026-12-12, §5; free-text spec AC-FA5.3(a), AC-FA8.1): when the latest submit for this input is an answer text that no accepted reading has bound, `ask-status --input` reports `to_read`, the gate allows the call, and the handler returns the exchange, the answer text and the listed items as data, under a fixed heading that marks them as the person's words | Runs only after the gate's `allow`, which requires a bound answer to this exact input, or an unread answer text for it; otherwise the turn ends `tool_deferred`. A call made again with a changed input defers again, and the run re-pauses with a new ask. An answer text arrives as a tool result, not as a prompt | The text is the person's; the rows it is read against are the subject app's. Claude Code skips the deferred call, and "Claude can still repeat the call". The variable needs Claude Code v2.1.328 or later (2.1.337 is bundled) and is ignored in a settings `env` block, so it goes in the SDK `env`. Calling again is the model's choice: a model that doesn't call `ask` again gets no answer, and `finalize` still refuses `uncertain_step` for a step no bound answer confirms (`author_observe_act.py`, `route_steps`). The skipped call's result is a neutral "Tool call interrupted… outcome is unknown" error, not the refusal; that wording is undocumented, so re-check it after an SDK bump. Replaying the call (no variable) raced the prompt, as claude-code #113608 reports: IB35 run 1 closed it unrun, and the skip-switch PoC's control arm ran the handler twice. Verified live 2026-12-09: the PoC's skip arm passed 5 of 5, and `defer-probe.js` (shape `recall`, the runner's code) passed 11 of 11 | claude-code-env-vars.md#variables, claude-code-hooks.md#defer-a-tool-call-for-later, hooks.md#outputs, typescript.md (`SDKResultMessage`, `deferred_tool_use`), user-input.md (intro), permissions.md#dont-ask-mode-dontask |
| `mcp__ldatm__read_answer`: send one reading of the person's latest answer text (owner-approved, 2026-12-12, §5; free-text spec AC-FA8.2, AC-FA8.4) | allow in a read segment; deny elsewhere | In `readOptions` it is the one name in `allowedTools`, under `dontAsk`. In the device segment the closed-set guard denies the name, and no allow rule names it. The handler passes the reading to the helper's `read-answer` on stdin, never on argv, and returns the helper's result; it writes no file. The helper runs every check (`author_reading.check_reading`) | The agent cannot bind an answer that fails a check. A binding with no click needs the person's own words to hold the item's marker number or screen text | Code cannot check meaning (free-text spec §8). The review shows every lock, with the words. The reading's sentence, its question and each proposal's reason reach the person on the next form, labelled as the agent's and escaped | permissions.md#dont-ask-mode-dontask, permissions.md#allow-and-deny-rules, hooks.md#block-the-action-when-a-callback-fails |
| The six other tools (`observe`, `act`, `write_plan`, `stamp`, `lint`, `finalize`), in a read segment (owner-approved, 2026-12-12, §5; AC-FA5.1, AC-FA5.3(c)) | deny | Not in `allowedTools` under `dontAsk`; the read segment's closed-set guard passes `ask` and `read_answer` only and denies every other name; the helper refuses `observe`, `act` and `ask-open` with `paused` while `pause-state.json` names an open ask | No device touch and no plan write while a person's answer is open | Three layers for `observe` and `act`. Two for `write_plan`, `stamp`, `lint` and `finalize`: the helper's `paused` refusal does not cover them, so for these four the guarantee rests on the two name layers (wording changed at the owner's word, 2026-12-12, §5, task `FA62`). The first two layers are names only. The tools stay registered, so the model still sees them: they are denied, not removed | permissions.md#dont-ask-mode-dontask, hooks.md#block-the-action-when-a-callback-fails |
| `askDeferGate` itself | allow its decision; block on failure | `onFailure: "block"`; it throws on a missing input or a store error and never catches into `{}`; it returns `{}` for any other tool name (the matcher already limits it) | A gate that throws or times out blocks the call | It spawns `ask-status`, so a slow helper hits the hook timeout, which blocks (safe, but the model sees a denial) | hooks.md#block-the-action-when-a-callback-fails, hooks.md#hook-timeout |
| One normalising function for "this exact input" | — | The helper's `ask-status` is the only normaliser: the gate and the handler pass the raw input on stdin; the helper hashes it with `canonical_json` and compares with the hash stored at `ask-open` from `deferred_tool_use.input` | An answer for a near-miss input is not an answer | Two normalisers (TypeScript and Python) are what this row prevents | cas-guard approvals §7 (workspace method) |
| The `ask` handler | allow, read-only | It re-checks through `ask-status` and returns the bound answer, or `isError: true` with "no bound answer; call ask alone in a turn". `readOnlyHint: true`. It never waits. | A missing gate, a wrong matcher or a later allow rule still can't return an answer nobody gave | — | custom-tools.md#create-a-custom-tool |
| A call to `ask` in a turn with other tool calls | deny | `defer` takes effect only when the turn makes a single tool call; otherwise it "is ignored with a warning and the tool proceeds through the normal permission flow", where no allow rule names it, so `dontAsk` denies it | Not run, and nobody is asked | The model sees a denial and must call `ask` alone. The prompt says so, which is a request, not a mechanism | permissions.md#dont-ask-mode-dontask, claude-code-hooks.md#defer-a-tool-call-for-later |
| Closed-set guard | deny other names | Unchanged mechanism; the set grows from six to seven names | Denied in every mode; a throw blocks | Names only, not arguments (AA43) | hooks.md#block-the-action-when-a-callback-fails |
| `allowedTools` | allow six | `allowedToolNames()` excludes `ask` | The six run without asking; `ask` never runs on an allow rule | If `ask` is ever added, parallel calls reach the handler, which still returns `isError` without a bound answer | permissions.md#allow-and-deny-rules |
| `always_ask`, ask rules, `canUseTool` | none | Not set. Under `dontAsk` each would deny every approval, even after the gate's `allow` | — | The guard checker flags the combination (GR-9, GR-10) | permissions.md#dont-ask-mode-dontask, permissions.md#how-permissions-are-evaluated |
| Human approval (AA43 row "none") | human approves later | The ask: a person answers on a helper-served form on `127.0.0.1`, bound to a one-time token, written by exclusive create | Each answer is a person's, bound, and recorded in the run folder | A same-host process could write the answer file; the bar is AC-H4.1's (`CQ-H3`) | — |
| The answer store (`asks/` in the run folder) | the agent writes it only through a checked reading (owner-approved change, 2026-12-12, §5) | The model's only file writer is `write_plan`, which writes one fixed path; no tool takes a path; the form server is the helper. `read-answer` is the one new writer: it writes after `check_reading`, and each form's submit is still written by exclusive create | A binding is a person's press, or a reading that code checked against the person's text | A reading of a wrong but possible item passes; see row `mcp__ldatm__read_answer`. A second `query()` with file tools in this `cwd` would break this; the read segment is a second `query()`, and it has no file tool | cas-guard approvals §7 |
| The review decision | deny to the model | No tool exposes it. After `finalize` returns `awaiting_review`, the runner exits paused for review, and the helper serves and applies the decision | Removed from the model's reach | — | — |
| Paused exit and `--resume` | allow, runner only | On `tool_deferred`: persist `session_id` and `deferred_tool_use` in `pause-state.json` before exit, call `ask-open` and `pause`, exit with a distinct paused code. `--resume` runs only after `ask-status` reports a bound answer and `resume` reports `matched` or `rebuilt`, and only when `pause-state.json` names the deferred `mcp__ldatm__ask` call by a well-formed `tool_use_id` (letters, digits, `_` and `-`); it is refused before any helper otherwise. The resume sends the fixed recall prompt with the skip variable set (row `mcp__ldatm__ask`). **A read segment may come first** (owner-approved change, 2026-12-12, §5; AC-FA5.2 to AC-FA5.6): when `ask-status` reports `to_read`, `--resume` checks the caps and runs one `query()` on the same session with `readOptions` and the fixed `resume-read.md` prompt, whose one slot is the paused call's id. The device `resume` still runs only after `ask-status` reports `answered`. A read segment that ends with the ask `pending` or `to_read`, or with any result other than `success`, leaves the run paused; a deferred `ask` inside it never calls `ask-open` | A paused run is never reported as success; no model call happens while the latest form is unanswered; no device session opens until the answers are bound; the resume prompt carries the paused call's id, never its input and never an answer text | Read turns spend from the run's caps.  The runner's result handler treats `tool_deferred` as its own outcome, not `success`. A resume doesn't restore a stored permission mode, so the resumed run passes `permissionMode: "dontAsk"` again; `authorOptions` already does. `stop_reason: "tool_deferred_unavailable"` (the tool is missing in the resumed session) is also its own outcome: the run stays paused, never success. With the skip variable set nothing is replayed, so IB35 runs 2 and 3's failure (a replay before the in-process server connected) has no call to fail on; `ldatm` was connected at init on the PoC's six live resumes of 2026-12-09 | typescript.md (`SDKResultMessage`), agent-loop.md#handle-the-result, claude-code-hooks.md#defer-a-tool-call-for-later, claude-code-env-vars.md#variables |
| A pause longer than session retention | accepted gap | None. The deferred session "stays on disk until the `cleanupPeriodDays` retention sweep", 30 days by default | Up to the retention period, the conversation resumes where it stopped | After the sweep, arm C can't resume the conversation. The run's files survive, and the run stays paused for the person (spec AC-IB4.1). The app loads no settings files, so the default applies | claude-code-hooks.md#defer-a-tool-call-for-later |
| Caps across a resume | runner enforces | Spend cap = the AC-AA6 cap minus recorded spend; turn cap = 150 minus recorded turns; paused time excluded from the wall-clock abort | One run's stop-loss holds across every resume | Spend is a client-side estimate (ADR 0021) | — |
| Environment | unchanged | No form token or channel secret enters `env`; the token lives in the run folder | The agent process gets no new secret | — | typescript.md#options |

**Mode choice.** The hook-only design (a `PreToolUse` gate that returns `allow`, in `dontAsk`) is used because only it supports `defer`. It breaks if someone adds `always_ask` or an ask rule to `ask`: every approval is then denied. The compensations, per cas-guard: the handler re-checks the answer, the store is outside the model's reach, and no allow rule names `ask`. **Rejected:** the two-layer design (`always_ask`, an ask rule and `canUseTool` in `default` mode). It can't defer, because `canUseTool` must answer while the process waits. It would also move arm C out of `dontAsk`, and every AA43 row would change.

## 3. Prompt-injection exposure

This per-capability analysis is this workspace's method, from `cas-guard`; the mirror's threat model is `secure-deployment.md#threat-model`.

| Capability | Exposure: what an instruction in observed text could make the agent do with it | Decision (proposed) |
|---|---|---|
| `mcp__ldatm__ask` | Ask a misleading question, or put screen text in the proposal written to get approval ("This is correct, choose A"). Ask often enough to tire the person. It can't send anything off the host: the form is local, and the model never sees a secret value. | Allow, narrowed by code: the form renders the cited observe's rows from page source, separately from the model's sentence, which is labelled as the agent's, escaped and never truncated; proposed rows must exist on the cited observe (AC-IB3.1); the answers are fixed, and text selects one only through a reading that code checked (owner-approved change, 2026-12-12, §5; this replaces "the choices are fixed"). **On the decision form** (owner-approved change, 2026-12-11, §5) the model supplies no choice: code computes each decision's answers from Tables R4 and R5 and AC-AS7.7 of the ask-on-screen spec. The agent's `reasoning` is shown per decision, labelled as the agent's, escaped and whole. Typed text is matched by code to exactly one row of the cited observe, and the optional note goes to the model verbatim and binds nothing. The choices A to D stand for an ask on the signed form. Ask volume is measured (DR-IB4), not capped. |
| `mcp__ldatm__read_answer` (owner-approved, 2026-12-12, §5) | The subject app's page source shapes the agent's reading. An instruction hidden in a row's text could push the agent to read "yes" as a pick of that row, or to write a misleading sentence or question for the next form. It can't send anything off the host. | Allow in a read segment, narrowed by code: a pick the person did not name by marker number or screen text needs a confirm click, and the confirm form's line for each decision is written by code from the row, not by the agent; the agent's sentence and question are labelled as the agent's, escaped and whole. Not held: a person who names an item by a text that the page chose to show. From the free-text spec on, the typed-text match and the note of the row above are retired (AC-FA2.2): the person's whole answer text goes to the model verbatim, as a tool result. |
| Review | None. It isn't a tool. | Deny to the model. |

## 4. Verification plan

- **Offline probe** (`src/adapters/claude-sdk/guard-probe.ts`, task `IB30`): calls the registered `askDeferGate` with no bound answer (expects `defer`), a bound answer for the same input (`allow`), a bound answer for an altered input (`defer`), and a store read that throws (blocked). Also: `mcp__ldatm__ask` passes the closed-set guard, and an eighth name is denied.
- **No-key tests** (`IB30`, `IB31`): seven names; `ask` not in `allowedTools`; no `always_ask`; a `tool_deferred` result exits with the paused code; `--resume` without a bound answer never calls `query()`.
- **Exit checks** (`IB34`): typecheck, `cas_ap_check.mjs`, `cas_guard_check.mjs`.
- **Live run** (`IB35`, owner-approved, cost-capped): one fixture run reaches `ask`, defers, exits paused, is answered by the owner on the form, resumes, and gets the answer as the tool result.

```
Policy table: approved by the owner, 2026-12-09
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0 (IB34, 2026-12-09)
Anti-patterns: cas_ap_check.mjs → exit 0; 0 findings; 1 info (runner.ts query() options built in options.ts, pre-existing)
Guard checker: cas_guard_check.mjs → exit 0; 0 errors, 0 warnings; suppressed: none
Version gates hit: none (onFailure "block" needs 0.3.317, and 0.3.337 is installed; the prompt-less resume rule for `tool_deferred_unavailable` changed in Claude Code v2.1.319, and the bundled CLI is 2.1.337; `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME` needs Claude Code v2.1.328, `claude-code-env-vars.md#variables`)
Probe: node tooling/ldatm-app/dist/src/guard-probe.js → exit 0 (23 pass: no answer → defer; bound answer → allow, no updatedInput; altered input → defer; store throw → blocked); no-key app tests 117 pass, 0 fail (2026-12-09); live run: IB35, node tooling/ldatm-app/dist/src/defer-probe.js --model claude-sonnet-5-5 --stop-loss-usd 1 (shape recall) → exit 0, 11 of 11, about $0.011 (2026-12-09); IB36, runner/launch_author.py --model claude-sonnet-5-5 (intake stop_loss_usd 2) → exit 5 paused on ask-0001, owner answered A, --resume → resume matched, same session_id, the recalled ask's result carried choice A, exit 3 as A accepted a stop; 8 turns, about $0.11 (2026-12-09)
Status: complete (2026-12-09): IB36 passed on the simulator. IB35 passed 2026-12-09 in shape recall after runs 1–3 failed (`prompt: ""` closed the paused call unrun; a message stream gave `tool_deferred_unavailable`): a resume skips the paused call with CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME=1, and the model's new call with the same input reaches the gate and runs once
```

## 5. Approval

Approved by the owner on 2026-12-09, in the session that wrote this table, after the `IB20` update (commit `59a411e`). Before approving, the owner had been told two things:
- the table is policy only, and no arm C code exists;
- how the TypeScript `query()` resumes with no prompt stays unverified until the live run `IB35`.

Asked "Do you approve arm C's ask-tool policy table as written?", the owner answered:

> Approve the table

A later change to any row needs the owner's approval again, recorded here.

**Change of 2026-12-09: rows `mcp__ldatm__ask` and `Paused exit and --resume`, after `IB35`.** Before approving, the owner had seen the skip-switch PoC: the skip arm passed 5 of 5 live runs, and the control arm, without the variable, ran the handler twice. Asked "Approve this change to arm C's resume policy (the policy table's `mcp__ldatm__ask` and `Paused exit and --resume` rows)? On `--resume`, the runner sets CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME=1 in the SDK `env`, so the paused call is never replayed. It then sends one fixed prompt naming the paused tool_use_id and asks the model to call ask again with the same input. The gate allows only a call whose input matches the bound answer; a changed input defers again and the run re-pauses. dontAsk and every other row stay as they are.", the owner answered:

> Approve the change (Recommended)

The same answer set the split of work: this session edits only these two rows and this record, and the parent session updates the status line, §4's block, the tasks board, the log and the eval version record ("Policy rows here, rest to parent (Recommended)").

**Change of 2026-12-11: the row `mcp__ldatm__ask`, the capability's input line and the threat row's "the choices are fixed", for the decision form (task `AS12`, `CQ-AS94`; ask-on-screen spec §3.1, AC-IB4.6).** Before approving, the owner had been shown the three rows as they read, and the four code changes the spec lists:
1. the `ask` schema the gate parses takes the decision form (AC-AS10.1), and the signed shape and the choices A to D stand for an ask on the signed form;
2. the gate denies a refusal of Table R2 with its next move, where it threw (AC-AS6.14, AC-AS10.6);
3. `ask-status --input` applies AC-AS6.10, so the same input after a later act or refusal line reports `unasked`, the gate defers and a new ask opens;
4. for an ask on the decision form, `ask-open` and `ask-status --input` accept a `step_index` of 0 (AC-AS10.1(i)).

The owner had also been told what this means at the weakest row:
- asking stays uncapped, and change 3 adds one more way to pause again;
- on the decision form, code computes the choices per decision, and the model supplies none;
- the model's `reasoning` reaches the person, labelled as the agent's, escaped and whole;
- two new channels run from the person to the run: typed text that code matches to exactly one row of the cited observe, and an optional note that goes to the model verbatim and binds nothing.

`dontAsk`, the skip-on-resume switch, the recall prompt and every other row stay as they are. Asked "Do you re-approve the three mcp__ldatm__ask policy rows with the four code changes?", the owner answered:

> Approve the change

When this was recorded, the helper side of changes 3 and 4 was built (`AS53`) and the app side (`AS59`, `AS60`) was not. No live run of the decision form has been made, so the status for these three rows is provisional until one is (`AS14`, only when the owner asks).

Exit checks for this change (`AS59`, `AS60`, `AS62`; 2026-12-11):

```
Policy table: the three rows re-approved by the owner, 2026-12-11
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0
Anti-patterns: cas_ap_check.mjs → exit 0 before and after; 0 findings; 1 info (runner.ts query() options built in options.ts, pre-existing)
Guard checker: cas_guard_check.mjs → exit 0 before and after; 0 errors, 0 warnings; suppressed: none
Version gates hit: none (onFailure "block" needs 0.3.317, and 0.3.337 is installed; mirror retrieved 2026-12-09)
Probe: node tooling/ldatm-app/dist/src/guard-probe.js → exit 0 (35 pass: decision form with no answer → defer; bound → allow, no updatedInput; another pick → defer; both forms, `late` or an extra field → deny; each Table R2 cause → deny with its move; ask_shape → deny naming the decision and field; an unknown refusal, or a Table R2 cause with no move → blocked); no-key app tests 139 pass, 0 fail; live run: not run (no simulator, model or live run in this session)
Status: provisional: no live run of the decision form through the gate
```

**Change of 2026-12-11, second: the row `mcp__ldatm__ask`, for an ask that holds a credential value (task `F19`, question 3 of the ask-on-screen board's review fix round 2; AC-AS10.4(e), AC-AS10.5, AC-AS10.6).** Before approving, the owner had been shown the question as the board states it:

> Should the arm C gate deny an ask refused `free_text_credential` with its move, as it denies `ask_shape`? Today it blocks the call and the model is not told why (Wave 2 finding). A yes changes the re-approved policy row `mcp__ldatm__ask`, so it needs the owner's words in the policy file, as `AS12` did. Recommended: yes, as `F19`.

What this means at the weakest row:
- the gate's decision for this one refusal changes from a blocked call to a `deny` with a reason, and the handler returns the same text if it is ever reached;
- no form is served, the run does not pause, and nothing the model wrote is recorded: the helper refuses before any line (`_decision_refusal`);
- the reason names the cause and the move and nothing else. The helper prints neither the text nor which decision or field held it, so the deny cannot repeat a credential value;
- the model already learns the same fact from a refused `act` (`free_text_credential` on `reason` or `instruction`, AC-AS10.5), and a blocked call is as visible to it as a denied one, so the deny tells it nothing new about which strings are credential values;
- every other refusal the gate doesn't know still throws, and a Table R2 cause with no move still throws.

Asked "Approve the fix round as proposed, with the four recommended answers?", the owner answered:

> Approve as proposed

Exit checks for this change (`F19`; 2026-12-11):

```
Policy table: the row mcp__ldatm__ask re-approved by the owner for this change, 2026-12-11
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0
Anti-patterns: cas_ap_check.mjs → exit 0 before and after; 0 findings; 1 info (runner.ts query() options built in options.ts, pre-existing)
Guard checker: cas_guard_check.mjs → exit 0 before and after; 0 errors, 0 warnings; suppressed: none
Version gates hit: none
Probe: node tooling/ldatm-app/dist/src/guard-probe.js → exit 0 (36 pass: free_text_credential → deny with its move; another unknown refusal → blocked; the 34 earlier cases unchanged); no-key app tests 143 pass, 0 fail, one of them against the real helper with a made-up env file; live run: not run (no simulator, model or live run in this session)
Status: provisional: no live run of the decision form through the gate
```

**Change of 2026-12-12: the free-text answer rows (task `FA12`; free-text spec §3.1, AC-FA8.4; plan `ldatm-author-free-text-answer.plan.md` §9).** Before approving, the owner had been shown, in plain words, the six rows of plan §9:
1. the new row `mcp__ldatm__read_answer`: allowed in a read segment only, denied in a device segment; the helper runs every check;
2. the six other tools in a read segment: denied by `dontAsk` with no allow rule, by the read segment's closed-set guard, and by the helper's `paused` refusal;
3. the changed row `mcp__ldatm__ask`: `to_read` → `allow`, and the handler returns the person's words and the items as data;
4. the changed row "Paused exit and `--resume`": a read segment may run before the device `resume`;
5. the changed row for the answer store: the agent writes it only through a checked reading;
6. the threat row's sentence: "the answers are fixed, and text selects one only through a reading that code checked".

The owner had also been told what this means at the weakest row:
- a reading binds with no click only when the person's own words hold the item's marker number or its screen text and the agent says it is sure;
- code cannot check meaning, so a wrong reading of a possible item can bind when the person's words happen to hold that item's text (a plain "yes" and a button "Yes", open point 2 of Wave 1);
- the six other tools stay visible to the model in a read segment: they are denied, not removed;
- an instruction hidden in the subject app's page could push the agent's reading; a pick the person did not name needs a confirm click, and the confirm line is written by code from the row;
- no Wave 2 code existed, and both checkers passed on the app as it was (`cas_ap_check.mjs` 0 findings, `cas_guard_check.mjs` 0 errors).

`dontAsk`, the skip-on-resume switch, the recall prompt and every other row stay as they are. Asked "Do you approve the arm C policy rows for the free-text answer (plan section 9)? They are: the new tool read_answer allowed only in a read turn; the six other tools denied in a read turn; and the changed rows for ask, the paused exit and resume, the answer store, and the threat sentence.", the owner answered:

> Approve the rows (Recommended)

In the same answer the owner allowed one helper change that the Wave 2 brief had forbidden. Told "The helper's pause command drops the paused call's id from pause-state.json (I ran it on a temp folder). Task FA44 needs that id kept after a read turn, and my brief forbids helper changes. How should I go on?", the owner answered:

> Fix the helper here (Recommended)

So `pause` keeps the earlier `deferred_tool_use` when a later pause on the same ask passes none. That is what the row "Paused exit and `--resume`" already assumed.

When this was recorded, no Wave 2 code existed. No live run of the free-text path has been made, so the status for these rows is provisional until one is (`FA14`, only when the owner asks).

Exit checks for this change (`FA46`; 2026-12-12), run after the Wave 2 code was written:

```
Policy table: the free-text answer rows approved by the owner, 2026-12-12 ("Approve the rows (Recommended)")
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0
Anti-patterns: cas_ap_check.mjs → exit 0 before and after; in my code: 0 findings; pre-existing: 1 info (runner.ts query() options built in options.ts)
Guard checker: cas_guard_check.mjs → exit 0 before and after; in my code: 0 errors, 0 warnings; pre-existing: none; suppressed: none
Version gates hit: none new (onFailure "block" needs SDK 0.3.317; installed 0.3.337, Claude Code 2.1.337; mirror retrieved 2026-12-09)
Probe: node tooling/ldatm-app/dist/src/guard-probe.js → exit 0 (60 pass, 24 of them new: in a read segment the six device tools are denied and read_answer is allowed; ask is allowed on to_read, deferred on pending, blocked when its store throws; in a device segment read_answer is denied); no-key app tests 171 pass, 0 fail, one new case against the real helper's pause; live run: not run (no simulator, model or live run in this session; FA14 is the owner's)
Status: provisional: no live run of the free-text path through a read segment
```

**Change of 2026-12-12, second: the Gap words of the row "The six other tools …, in a read segment" (task `FA62` of the free-text task list; review finding `R2.5`).** A review of commit `d1c9255` found that the row said "Three layers" for all six tools, while the helper's `paused` refusal covers `observe`, `act` and `ask-open` only. Before answering, the owner had been told:
- `write_plan`, `stamp`, `lint` and `finalize` are not device commands;
- the two layers they have both hold today: no allow rule names them under `dontAsk`, and the read segment's closed-set guard denies them;
- a helper refusal for these four is hardening that can wait past the proof of concept.

Asked "For FA62, should the policy row's words change, or the helper refuse the four tools too?", the owner answered:

> Change the words

What the row now says at its weakest: a plan write, a stamp, a lint or a `finalize` while a person's answer is open is stopped by the two name layers, and by no check in the helper. Only the row's Gap column changed. Its decision (`deny`), its mechanism, its guarantee and every other row stay as they are.

Exit checks for this change (`FA62`; 2026-12-12). No code changed, so these show the app as it stands at commit `6b00475`:

```
Policy table: the Gap words of the row "The six other tools" changed at the owner's word, 2026-12-12 ("Change the words")
Typecheck: npm --prefix tooling/ldatm-app run typecheck → exit 0
Anti-patterns: cas_ap_check.mjs → exit 0; in my change: no code; pre-existing: 1 info (runner.ts query() options built in options.ts)
Guard checker: cas_guard_check.mjs → exit 0; in my change: no code; pre-existing: 0 errors, 0 warnings; suppressed: none
Version gates hit: none
Probe: not run again (no guard, option or handler changed; it last passed at the Wave 3 gate, 60 pass, before commit 6b00475); live run: not run (no simulator, model or live run in this session; FA14 is the owner's)
Status: provisional: no live run of the free-text path through a read segment
```

**Live run of 2026-12-13 (task `FA14` of the free-text task list).** One live AA60 run went through two read segments: `run-20261213-130400-aa60-seed8-attempt7-freetext` in the subjects workspace, on `claude-opus-5-5`, recorded as "AA60 attempt 7" on [the Author board](ldatm-author-agent.tasks.md). What it showed for the free-text rows:

- **Proved live, the allow side.** In a read segment `mcp__ldatm__ask` was allowed on `to_read` and `mcp__ldatm__read_answer` ran, three times in two segments; one reading was refused by the helper (`reading_not_offered`) and bound nothing. A reading that code gave `confirm` left the run paused, and the device stayed untouched until an answer was bound. `--resume` ran a read segment before the device `resume`, and every `resume` check said `matched`. The answer store was written only through a checked reading and the forms.
- **Not reached live, the deny side.** The agent called no device tool in a read segment and no `read_answer` in a device segment, so those denials still rest on the offline probe (60 pass) and the no-key tests (181 pass on 2026-12-13).
- **Not seen live.** A `pick` bound from a reading, with or without a confirm press, and the threat row's case of a page text that pushes a reading.

```
Policy table: unchanged; the free-text answer rows approved by the owner, 2026-12-12
Probe: not run again (no guard, option or handler changed since the Phase 4 gate); no-key app tests 181 pass, 0 fail (2026-12-13)
Live run: launch_author.py with --resume, four resumes, two read segments; allowed calls ran as the rows say; no denied call was attempted
Status: provisional: the allow side of the free-text rows is proved by one live run; the deny side and a pick bound from a reading are not
```

**Second live run of 2026-12-13 (AA60 attempt 8).** `run-20261213-135409-aa60-seed8-attempt8-freetext`, on `claude-opus-5-5` at `d3d32be`. It adds one thing to the run above: a `pick` was bound from a reading after the person's confirm press, and nothing was bound before that press. Four read segments that the API refused bound nothing and left the run paused. Still not seen live: the deny side, a pick bound with no press, and a page text that pushes a reading.

```
Policy table: unchanged
Probe: guard-probe.js 60 pass, 0 fail; no-key app tests 183 pass, 0 fail (2026-12-13, before d3d32be was committed)
Live run: launch_author.py with --resume, six resumes, one completed read segment; no denied call was attempted
Status: provisional: the deny side of the free-text rows is not proved live
```
