# Handoff — spec and ADRs: the model-neutral Author port, the LangGraph stage runner, its stage checks and the lightweight run trace

**Date:** 2026-12-19. **This is SDD Stages 2–4 (spec, clarify, plan, tasks) plus ADRs, not implementation.**

Start by loading `sdd-spec`. Then load:
- `cas-lifecycle` before any question about the Agent SDK app, as the CLAUDE.md rule says. It routes to `cas-build` for the port refactor, `cas-guard` for the pause and permission paths, and `cas-eval` for the no-key tests.
- `arch-risk` on the port design before the spec's acceptance criteria are written. The brainstorm's gate asks for this.
- `arch-decide` for each ADR, with its trade-off matrix, and `arch-validate` for the governance table of §10.18 to §10.20.
- `eval-lifecycle` before proposing any change to the eval binding.
- `okf-curator` before touching any doc under `docs/`.

**Governance (unchanged).**
- OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, and no app data to a model before gate 1. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**.
- Do not print `.env`, credential values or the API key, and never put a secret on argv. Never load a `.env` file through a shell (`.`, `source`, `set -a`): parse it in Python and print names only.
- Do not write run artifacts, page source, transcripts or captures into this Git repository.
- Do not mount `tooling/sdd-roles/kernel/corpus/catalog-projections/claude-code/hooks/hooks.json` into `.claude/settings.json`.
- The owner picks the agent and the model at run time. Nothing pins either, and results are grouped by agent, model and platform, never pooled.
- Designs cover both iOS simulators and Android emulators. Platform stays behind the device ports.
- Never approve a Glance, an ask, a review, an ADR or a policy table on the owner's behalf.
- The owner's two conditions of 2026-12-19 bind every item: "We need to ensure that still we do the trade off", and "Add the feature only if it is having a clear benefit than the cost we end up paying." Each ADR and each check states what it buys and what it costs, and "not now" is an answer.
- Commit, push or open a PR only when the owner asks.

**Repository state at handoff.**
- Branch `author-aa60-attempts-5-6-record`.
- Committed together on 2026-12-19, in the commit after `a344802`:
  - `docs/research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md`: the first brainstorm, much extended since `a344802` (§10.5 to §10.20, and the gate);
  - `docs/research/mobile-test-automation-ldatm-console-frontend-brainstorm.md`: the frontend brainstorm, new;
  - this handoff.
- Edited after that commit, and not yet committed: the first brainstorm's §11.2 (the order), its §10.21 (the run folder and the evals) with the gate's T9 line, and this handoff's account of both.
- Uncommitted, and left that way on purpose: `tooling/ldatm-app/prototype/`, the throwaway console prototype, and its preview entry in `.claude/launch.json`.
- `python3 tooling/skill-sync/skill_sync.py check` exits 0, and `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` reports 0 warnings and 0 failures.
- No code of the pipeline was changed in the brainstorm session, and no package was installed.

## 1. What is decided, and what is not

The source is [the first brainstorm](../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md). **Read §1, §7 to §11 (§11.2 is the order) and §10.17 to §10.21 in full before writing anything.** Its gate (§11) is open: a bare "yes" picks nothing there, and the track ids below are how the owner picks.

**The corrected framing (§1).** "Orchestrator" covered three separate problems:
1. Model choice is made inside the Author loop, so what opens other models is a port at that loop.
2. Stage orchestration is chaining the five stages as code, with durable pauses.
3. The intake-to-author gap is a policy gap, not lost state.

**Decided by the owner on 2026-12-19.**

| Decision | Where |
|---|---|
| LangGraph is the stage runner | §10.6, §10.8 |
| The runner is written in TypeScript, in the Author app | §10.9 |
| The checkpointer is files in the run folder, behind LangGraph's `BaseCheckpointSaver` as the port | §10.10 |
| No LangSmith or Langfuse for now. Traces stay local, in the run folder. Any library's own tracing is switched off | §10.5, §10.9 |
| Tracing takes the lightweight approach: one event file per run, with a run card and stage rows. `agenticframework`'s practices are taken, not its code | §10.17 |
| The current scope is what applies now: the usage-limit stop, the port with the Claude SDK adapter behind it, and a fixture-mode probe of the lean loop | §11.1 |
| Every stage of the runner gets a check on the way in and one on the way out: schema, rules and guards. The owner asked for it, and for it to be tied to fitness functions | §10.19 |
| Anything pulled in sits behind a port, as one adapter | Throughout |
| The frontend console has its own brainstorm, and its picks come later | [The frontend brainstorm](../../research/mobile-test-automation-ldatm-console-frontend-brainstorm.md) |

**Not picked yet.** Ask for these by id (§3 below).

| Track | Question | Recommended in the brainstorm |
|---|---|---|
| T0 | Stop cleanly on the account's usage limit | T0-a |
| T1 | The Author port | T1-a: the port first, with the Claude SDK adapter and the import rule, no behaviour change |
| T2 | The first non-Claude adapter | T2-f: the lean loop of our own (§10) |
| T3 | When the runner starts | The design is picked. The timing against the arm-C pilot review is not |
| T4 | Intake-to-author policy | T4-c: neither change for now |
| T5 | One tool seam for every host | T5-b: later, after T2 |
| T7 | The trace for evals | T7-b's design is picked. T7-a (a read-only stage tally over old runs) and T7-c (added fields on the helpers' rows) are open |
| T8 | Governance through ADRs and fitness functions | The owner proposed it and asked for a review. The reviews (§10.18 to §10.20) recommend T8-a, T8-b, T8-d, T8-e and T8-f. T8-d, the stage checks, is the owner's own request; its scope is §10.19's trade-off table |
| T9 | The run folder and the evals (§10.21) | Recorded at the owner's request, which was not a pick. T9-a, T9-b and T9-c are recommended, and each is a sentence in a spec or an ADR. T9-d is the owner's call. T9-e belongs to the eval thread |

**One thing reads two ways until you see the dates.** §10's lean proposal says "no LangGraph" and "no new runtime dependency". The owner's later decision brings LangGraph in for the stage runner only. For the Author loop, §10's lean loop (T2-f) is still the recommendation, and T2 is unpicked.

**A hold that only the owner can lift.** ADR 0021's Compliance section has the owner review the arm-C pilot against DR-AA1 "before any further LDATm app work (UI, batch runner)". The pilot (task AA70) hasn't run. Writing the spec doesn't break the hold. Building the runner would.

## 2. What to produce

**The order (brainstorm §11.2; proposed, and the owner picks it by id).** The owner asked on 2026-12-19 for a quick item list to spec and build first: the structure, the skeleton and whatever else is infrastructure, with everything designed, so that both brainstorms can be built on top. The proposal is one small foundation, items F1 to F7, and then three tracks: other models, the stage runner and the console. If the owner picks O-1a, the first thread specs the foundation only. Its spec designs the port's move and the runner's seams as interfaces, and builds neither. Items 4 and 5 below then shrink to what the foundation needs, and the rest waits for the owner's word.

1. **The picks, first.** Put §3's questions to the owner and record each answer by id in the brainstorm's gate. Then set the brainstorm's status line to say the gate is closed, and with which ids.
2. **A risk storm** (`arch-risk`) on the port design, before the acceptance criteria.
3. **The first spec**, working name `docs/sdd/specs/ldatm-author-port.spec.md`, in EARS with a clarify pass. Under O-1a it is the foundation, and its waves follow F1 to F7 in §11.2. It covers what the picks allow of:
   - the usage-limit stop (D0);
   - the `AuthorLoop` port, `ToolDispatcher`, `TraceSink` and `ResumeToken`, with the Claude SDK adapter behind them and no behaviour change (D1, §5, §10.1);
   - the scripted adapter and the port's conformance suite;
   - the run events file: the run card, the stage rows for the author stage with a coded reason, and the model rows (§10.8, §10.17);
   - the fixture-mode probe of the first non-Claude loop, if T2 is picked.
   - from §10.21, with no new item: the tally (F3) splits runs the way the eval binding does; the skeleton's part (F4) lists the app files that the eval binding names by path, as files that don't move without the owner updating the binding; and the run card's part (F5) says how the card's agent, model and platform reach the evals.

   It amends earlier specs by reference. It doesn't rewrite a signed spec.
4. **A second spec for the stage runner**, or a second part of the same one. Ask the owner which (§3). It covers:
   - the graph over the five stages, and one pause for every human step (§10.7);
   - the file checkpointer (§10.10);
   - stage rows for all five stages;
   - the stage contracts: one contract table, and one wrapper that runs the entry check, the stage and the exit check (§10.19). Only the parts §10.19 marks "Take" go in. The others are listed as deferred, with what would bring each back.

   One part of §10.19 doesn't wait for the runner: the author stage's exit check and the schema for `author-meta.json` belong with the run card, in the first spec.
5. **The ADRs**, each Proposed until the owner accepts it, from `.cursor/skills/arch-decide/references/adr-template.md`, in `docs/architecture/adrs/application/mobile-test-automation/`. The next free number is 0027. `arch-decide` settles the count. At least these decisions are owed one:
   - the Author port (a new abstraction);
   - LangGraph as the stage runner, with its packages. ADR 0021 says "No other runtime dependency", so this one amends it. It may also take the checkpointer;
   - the run events file and the lightweight trace;
   - stage contracts as a pattern: one ADR, in which a single check is a row and not an ADR of its own;
   - a new model provider receiving run files, if T2 is picked.

   Each ADR runs `arch-decide`'s trade-off matrix and records the options that lost. Read ADRs 0021 to 0026 before drafting.

   **Every ADR's Compliance section names its fitness functions** (§10.18), and each check names its ADR.
6. **A plan and a task list** per `sdd-spec`, in waves. Each fitness function is a task, and each is seen failing on a bad example before it is trusted. Suggested order, from §11.2: the gate; the usage-limit stop; the tally; the folder skeleton; the event file with the run card; the stage contract table with the author stage's exit check; the port's interfaces with a scripted adapter and one scripted run end to end. After the foundation: the port's move and the probe, then the runner behind the pilot hold.
7. **A permission policy table** for any new loop, following `cas-guard`. Mark it **NOT approved** until the owner approves it.
8. **A governance table** per `arch-validate`: every check, the ADR it enforces, its kind (reads source, fixture, monitor or run-time check), its threshold, whether it blocks or warns, and what stays manual.
9. **An account of every decision handed over.** Each row of §1's "Decided" table and each "Take" row of §10.19 and §10.20 ends as written, merged into a named ADR, or deferred with what would unlock it. A dropped one is a defect.

## 3. Clarify-pass items (ask the owner; don't assume)

| Id | Question | Leaning |
|---|---|---|
| O-1 | The first spec: the foundation, F1 to F7 (O-1a); the foundation plus the whole port move (O-1b); or the port first, as before (O-1c)? | O-1a |
| O-2 | The first track after the foundation: other models (O-2a), the stage runner (O-2b) or the read-only console (O-2c)? | O-2a |
| O-3 | ADR 0021's hold: does it cover the foundation? Do the runner and the console wait for the pilot review (O-3a), or does the owner lift the hold now (O-3b)? | O-3a. Only the owner can read the hold |
| T0, T1, T2, T4, T5 | The five unpicked tracks, by id | T0-a, T1-a, T2-f, T4-c, T5-b |
| T3 timing | Does the runner start before the arm-C pilot review, or after it? Starting before means the owner lifts ADR 0021's hold in so many words | After, as ADR 0021 says |
| T7-a | Write the read-only stage tally over the existing runs now? | Yes: it changes nothing in the pipeline |
| T7-c | Add a schema version and an order number to the helpers' rows? | When the helpers next change, because a helper change is a new version for the evals |
| T8-a, T8-b | ADRs with fitness functions for every port, runner and trace decision (T8-a), and the app's no-key tier in CI and as the binding's `test_gate` (T8-b)? | Both |
| T8-d | The stage checks as §10.19 scopes them: parts 1 to 4 and 7 taken, parts 5, 6, 8 and 9 not now? Which exit checks block from the first day, and which start by warning? | As scoped. Entry checks block. An exit check blocks only when the next stage can't work or would be unsafe |
| T8-e | The id chain from brainstorm to check: the convention now, and the lint when the first ADR with checks is accepted? | Yes |
| T8-f | The practices §10.20 marks "Take"? | Yes |
| T9-a, T9-b, T9-c | The run-folder rule in the foundation's first ADR (T9-a), the spec line for any change that moves an app file the eval binding names (T9-b), and the rule that nothing moves, renames or deletes a run folder (T9-c)? | All three. Each is a sentence |
| T9-d | Run the report stage on the app's ended runs, so the evals can read them before the runner exists? It makes no model call and needs no device, and 17 of the 25 app runs meet its entry condition | Ask after the tally gives the count, and probe on a copy first. Their group would read `unknown`, and an approved set lists them as `unfinished` |
| Contract table | Where does the stage contract table live: with the schemas in the Python helpers, called by the runner, or in the runner? Does a new file in the helpers' folder count as a new version for the evals? | With the schemas, so the skill path can use it too |
| One spec or two | Is the runner in the same spec as the foundation, or its own? | Its own, and later: it is a separate track, and it waits on the hold. The foundation's spec only writes down the runner's seams |
| Usage limit | Has the account's API usage limit been raised or confirmed? D0's first act is the owner's | Ask |
| Provider | Which non-Claude provider does the probe call, and does the owner accept its data terms for allowlisted open-source subjects? | The owner names it at run time |
| The model's words | May the event file hold the model's own turns? §10.8's rule 3 keeps content out unless the run folder already holds it, and a person reading for the failure list needs the turns | The model's words go in; copies of screens and page sources stay as references |
| The skill path | The skill path has no app process. Who writes the run card there, and how do the agent and model reach it at intake? | The intake helper, with both passed in |
| Reason lists | Who owns the closed list of reason codes for each stage? | The pipeline owns the lists as tags. The failure list stays the person's |
| Eval binding | How do the run card's agent, model and platform reach the evals? The binding's `file:json.path` reads one JSON document, so it can't point at a row of the JSONL events file. Either the report copies the card's fields into `verdict.json`, or the card is also a JSON file and the binding's `pin` keys point at it | The report copies them: the binding and the 266 old runs stay as they are. Any binding change is the owner's, key by key, in the subjects workspace |

## 4. Facts already checked (cite them; don't re-derive)

**The port (§7, hypotheses H1 to H6).**
- The tool handlers are SDK-free: `tools.ts:1-6`, and `callTool` at `tools.ts:148`. The dispatcher refuses unknown names (`tools.ts:173`).
- The SDK is imported by four modules, all of which move into the adapter: the runner (`runner.ts:6`), the options module, `tools-sdk.ts` and `intake-agent.ts:4`.
- Only the wall-clock cap is runner code. The turn and spend caps are SDK options, and the spend figure is the SDK's (`options.ts:232`, `runner.ts:336`). Each adapter has to report usage.
- Which tools a segment may call is set in SDK options (`options.ts:196`, `:213`) and has to move into the dispatcher.
- The pause state stores the SDK's session and the deferred call (`runner.ts:503-509`). It needs an opaque token that the adapter owns.
- The run viewer reads the SDK's transcript, whose shapes the SDK doesn't document (`build_viewer.py:10`, `:25`). It needs `TraceSink` and a second reader.

**Still to probe.**
- H8: whether LangGraph's pause fits the ask and read flow. A resumed node runs again from its first line. One fixture run that pauses on an ask and resumes settles it.
- H9: whether a non-Claude model can do the Author job with this prompt and these tools. One test on recorded screens, with no device.

**The app today (§2, P9).** Of the app's 25 runs, none has a `verdict.json`. The newest ended on the account's API usage limit in both loops.

**The runner's rules (§10.6, §10.7, §10.9, §10.10).**
- Each stage is one function from a run folder to an outcome. The next-stage rule is one pure function over the run folder's files.
- A checkpoint holds pointers, never content. A node does nothing to the device before its pause resolves. A resume is keyed by the run id.
- Only the runner's own module imports LangGraph. The runner switches LangSmith tracing off itself.
- When a checkpoint and the stage files disagree, the stage files win.

**The trace (§10.17).**
- 70 of 336 run folders have no verdict, and all 25 runs of the app are among them. The author stage's `failure_reason` is a sentence in 247 of 247 cases.
- The step rows share only `phase`: no schema version, no order number, no run id. The step file is also working state, which six modules read back, so fields can be added but its shape can't change freely.
- Writing one row takes about 0.1 milliseconds. A look at the device takes a median of 5.2 seconds.
- Rows are written in line. No background thread and no sidecar writes them.

**Governance (§10.18).**
- No gate runs the app's tests by itself: `.sdd/binding.toml` has `test_gate = "<none>"`, and the CI workflow runs only the Python selftests and the rules-model check.
- Fifteen of the runner's decisions can be held by a check that reads source or runs a fixture. Five things can't, and stay manual.

**Stage checks (§10.19).**
- `schema_check.py` knows three kinds: `intake`, `navigation-trace` and `verdict`. Each has a schema, rules beyond the schema, and bad examples its self-test refuses.
- The author stage's seven files and the replay log have no schema. Their rules are in the helpers' code.
- Nothing checks a stage from outside, so a stage that ends without its file is seen by nobody. Of the 70 runs with no verdict, 26 stopped in the author stage.
- One schema check as its own process took 52 ms on this Mac.

**The second pass over the `arch-*` skills (§10.20).**
- Reliability and reproducibility have written measures in the characteristics worksheet (its §5.4 and §5.1). The checks come from those.
- The app pins exact package versions and commits its lock file.
- The app has 6,295 test lines for 5,189 source lines. The checks of §10.18 to §10.20 would add about 300 to 1,100 **[estimate]**.
- The skills' own research found no verified evidence for fitness functions written by an agent, so each check is proven by a bad example it refuses.

**The run folder and the evals (§10.21).**
- The run folder is the record because the stages route by which files exist (`.claude/skills/ldatm-lifecycle/SKILL.md:34-40`), each stage checks its input, the verdict needs no model, and every reader derives from it. No ADR states the rule; a phrase search found none.
- The evals read each `run-*` folder as one trace, by the eval binding in the subjects workspace, and write nothing into it. A folder with no `verdict.json` is `unfinished` and isn't read: 70 of 336, and all 25 app runs are among them.
- 228 of the 266 verdicts have no replay log, so the evals do read failed author runs. What they can't read is a run that nobody took to the report stage.
- The app's failure path writes only `status` and `failure_reason` into `author-meta.json` (`meta.ts:4`), and the report falls back to `unknown` for the agent and the model (`report_build.py:88-89`).
- The eval binding's `version_files` and `prompt_files` name `tooling/ldatm-app/src/tools.ts`, `tools-sdk.ts` and `plan-schema.ts` by exact path, and `tooling/ldatm-app/prompts/*`. The ledger skips a pattern that matches nothing (`eval_ledger.py:1785-1795`), so a moved file drops out of the version id without a word.
- No eval script names `author-steps.jsonl` or the app's session files. The evals' group has no platform; every run so far is iOS.

## 5. Not in scope

- **The frontend console.** It has its own brainstorm and its own gate (G0 to G9), and the owner said those picks and that spec come later.
- **The console prototype** in `tooling/ldatm-app/prototype/`. It is throwaway. Delete it and its preview entry only when the owner says.
- **Running anything live:** the arm-C pilot (AA70), a simulator, Appium, the launcher or a model.
- **Android tooling.** Nothing Android is installed on this Mac.
- **A hosted trace platform, and reaching the console from another device.** Both are parked.
- **The evals' reading form and the eval binding.** A view of the author's steps on the form belongs to the eval thread (§10.21, row 6). Each change to the binding is the owner's.
- **What §10.19 and §10.20 mark "not now":** schemas for step rows and replay rows, a validator library in TypeScript, TSArch, a size limit on the existing helpers, complexity metrics, a written approval-thresholds file, and checks that run against a live system.

**One flag for the owner, outside this spec.** The booted simulator's screen and control ports answered on this Mac's network address, with the macOS firewall off (frontend brainstorm, §11.13). The guard is the owner's choice. It must be closed before any gate-1 subject runs.

## 6. Done when

- The owner's picks are recorded by id in the brainstorm's gate, and its status line says the gate is closed.
- The spec or specs, the ADRs (Proposed), the plan and the tasks exist, and `sdd-spec`'s spec↔plan↔tasks cross-check passes.
- Every ADR's Compliance section lists its fitness functions, every fitness function names its ADR, and the governance table reconciles the two.
- Every ADR shows its trade-off matrix and the options that lost.
- Every decision handed over is accounted for as written, merged or deferred (§2, item 9).
- The clarify items in §3 are answered by the owner, or still listed as open in the spec.
- Any policy table is written and marked approved or **NOT approved**.
- A 2–4 line entry goes in `docs/architecture/log.md`.
- `python3 tooling/skill-sync/skill_sync.py check` exits 0, and `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` reports 0 warnings and 0 failures.
- The owner has been asked to accept the specs and the ADRs.

## 7. Do not

- Write code, change the app, the helpers, the viewer or the CI workflow, or install a package. LangGraph's packages wait for their ADR and the owner's yes.
- Run the simulator, Appium, the launcher or a model, or send run files to a provider the owner hasn't named.
- Treat a recommendation in the brainstorm as a pick. Only the owner's ids pick.
- Add a check or a feature without saying what it buys and what it costs. If the benefit isn't clearly larger, list it as deferred.
- Inject a fault into a live device run. Chaos tests run in fixtures only.
- Edit a signed spec's text. Amend by reference from the new spec.
- Change `.sdd/binding.toml` or the eval binding without the owner confirming each key.
- Approve an ADR, a policy table or a review on the owner's behalf.
- Treat a vendor's claim as evidence without saying it is a vendor's claim.
- Commit unless the owner asks.

## 8. Fresh session start (paste this)

> Read `docs/sdd/plans/ldatm-model-neutral-author.handoff.md`, then §1, §7 to §11 (§11.2 is the order) and §10.17 to §10.21 of `docs/research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md`. Load `sdd-spec`, with `cas-lifecycle` for the Agent SDK app, `arch-risk` before the acceptance criteria, and `arch-decide` and `arch-validate` for the ADRs and their fitness functions. First ask the owner for the open picks in the handoff's §3, by id, starting with the order (O-1 to O-3), and record them in the brainstorm's gate. Then, if the owner picks O-1a, write the spec for the foundation (F1 to F7 in the brainstorm's §11.2), the ADRs (Proposed) with a trade-off matrix and a Compliance section that names each check, the plan and the tasks. Add a check or a feature only when its benefit clearly exceeds its cost, and say both. Write no code, install nothing, run nothing live, and commit only when the owner asks.
