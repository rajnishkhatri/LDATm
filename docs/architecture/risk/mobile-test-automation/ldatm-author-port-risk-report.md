---
type: architecture
title: Risk assessment — the LDATm Author app foundation (F1 to F7)
description: 'Stage-5 (arch-risk) pass of 2026-12-19 on the design of the Author app foundation, before its acceptance criteria were written: the input diagram, three blind lenses, a median-merged register of 29 risks (15 high before mitigation), the owner''s answer on each priced mitigation, and what stays high: the evals'' version id, the two drivers, and LangGraph''s checkpointer, which nothing here can vouch for.'
tags: [architecture, mobile-test-automation, arch-risk, ldatm, author, agent-sdk]
---

# Risk assessment — the LDATm Author app foundation (F1 to F7)

- **Target:** the design that [the foundation's spec](../../../sdd/specs/ldatm-author-port.spec.md) writes down: items F1 to F7 of [the brainstorm's §11.2](../../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md), and the three seams it designs and doesn't build.
- **Date:** 2026-12-19. **Stage:** 5 (`arch-risk`), run before the spec's acceptance criteria, as the brainstorm's gate asks.
- **Status:** complete for this pass. Phase 1 (blind scoring) and phase 2 (merge) were run by the agent. Phase 3 (mitigation) was put to the owner the same day, and §6 records each answer.
- **Relation to [the programme's risk report](risk-report.md):** that report scores the whole pipeline by criterion and domain. This one scores a single design, so it is its own file and changes no cell there.
- **Method:** impact 1 to 3, then likelihood 1 to 3; the risk is the product. Bands: 1 to 2 low, 3 to 4 medium, 6 to 9 high. An unsure likelihood scores 3. A technology the scorer can't vouch for scores 9, and the scorer names it.

**Three things stay high after this pass. They are listed first because the owner should see them before anything else.**

| Risk | Stands at | Why it stays |
|---|---|---|
| R1. The evals' version id doesn't cover the app's behaviour code | 6, down from 9 | The owner routed the binding change to the eval thread. Until then the run card's commit is the only pin |
| R3. Two drivers run the Author stage until track A | 6 | The owner left the shared test out. The risk is accepted for now |
| R4. LangGraph's checkpointer | 9, by the rule | Nothing in this repository can vouch for it. The H8 probe in the runner's thread is what moves it |

## 1. What was scored

The lenses scored this design. A solid line is a call during a run. A dotted line is a read, or something that runs at build time.

```mermaid
flowchart LR
  subgraph CI["CI and the SDD binding (F1)"]
    G1["no-key tier: npm test<br/>and the Python selftests"]
  end
  subgraph APP["Author app process (TypeScript)"]
    CLI["cli.ts: composition root (F4)<br/>--loop claude-sdk or scripted"]
    ST["stages/author.ts (F6)<br/>entry check, run, exit check<br/>typed stage outcome"]
    LEG["adapters/claude-sdk/legacy-run.ts<br/>thin shim over runner.ts"]
    RUN["runner.ts: today's Claude SDK path<br/>dated exception"]
    DRV["stages/drive.ts: driver over AuthorLoop (F7)"]
    PORT["ports: AuthorLoop, ToolDispatcher,<br/>TraceSink, ResumeToken (F7, draft)"]
    SCR["adapters/scripted (F7)"]
    EVW["adapters/events-file: the one writer (F5)"]
    FC["fault classes (F2)"]
  end
  subgraph HELP["Python helpers (standard library only)"]
    CT["stage-contract.json and stage_contract.py (F6)"]
    SC["schema_check.py with the author-meta kind (F6)"]
    TL["stage_tally.py, read only (F3)"]
    DEV["author_observe_act.py and the rest<br/>Appium, the device"]
  end
  subgraph RF["Run folder: the record"]
    EV["run-events.jsonl (new)"]
    META["author-meta.json"]
    OLD["author-steps.jsonl, helper-calls.jsonl,<br/>pause-state.json, the script, the seal"]
  end
  CLI --> ST
  CLI --> LEG --> RUN
  CLI --> SCR
  ST --> DRV --> PORT
  SCR --> PORT
  RUN --> FC
  ST -->|"spawn, no shell"| CT --> SC
  ST --> EVW --> EV
  RUN -->|tools| DEV --> OLD
  RUN --> META
  TL -.reads.-> RF
  TL -.reads.-> CT
  G1 -.runs.-> APP
  G1 -.runs.-> HELP
```

**What changed on this diagram after the lenses scored it.** Three things, each from a mitigation in §6:

1. The stage function no longer calls `runner.ts` directly. The composition root hands it a run function, and for the Claude path that function is a thin shim in `adapters/claude-sdk/`. The stage folder then imports no vendor code.
2. The port is wider, and marked draft (R2).
3. A blocked exit check writes nothing into `author-meta.json` (R5).

No service level is on the diagram because no edge crosses to a hosted service except the model API, which the Claude path reaches as it does today.

## 2. The lenses

Three subagents scored one input sheet, each with read-only access to the code it cites. None saw another's scores.

| Lens | Looked for |
|---|---|
| O. Operations and reliability | What breaks, stalls or misleads during a run or a batch |
| S. Security, data and evidence | What leaks, what can't be trusted afterwards, what the evals misread |
| I. Implementation and evolvability | What the next track has to undo, and what the tests don't prove |

**What three lenses of one model are worth.** They cover three different questions. They are not three independent votes, and their agreement is not evidence. That is why §6 went to the owner.

## 3. The register

Scores are impact × likelihood. A dash means the lens saw no real risk there. "Agreed" is the median where two or three lenses scored the same risk, and the single score where one did.

| Id | Item | Risk | Criterion | O | S | I | Agreed |
|---|---|---|---|---|---|---|---|
| R1 | Evals | The version id hashes the helpers, the prompts and three app files. It leaves out `runner.ts`, `options.ts` and every new folder, so a change to the model call, the caps or the outcome mapping keeps the same version | Reproducibility | – | 3×3 | 3×3 | **9** |
| R2 | F7 | The port as first sketched can't carry what `runner.ts` already does: a read-only segment, three kinds of pause, and resume fields the driver itself reads. A Python helper writes the pause state from fixed flags | Evolvability | 2×3 | – | 3×3 | **9** |
| R3 | F7 | The new driver and `runner.ts` drift. The conformance suite proves only the scripted adapter, so a green build says little about real runs | Verifiability | 2×3 | – | 3×3 | **6** |
| R4 | Designed seams | LangGraph's `BaseCheckpointSaver` with a file saver: what it serializes, how a half-written checkpoint behaves, and whether the TypeScript package matches the Python one | Evolvability, Reliability, Security | 3×3 | 3×3 | 3×3 | **9** |
| R5 | F6 | A blocked exit check makes the outcome failed while `author-meta.json` still says `authored`. Two records disagree | Auditability | 2×3 | 3×2 | 3×2 | **6** |
| R6 | F2 | The classifier matches API text that nothing documents. A miss counts an infrastructure failure as the agent's. A too-wide match does the reverse | Verifiability | 2×3 | 2×3 | 1×3 | **6** |
| R7 | F6, F3 | `failure_code` can disagree with the `failure_reason` another writer stored first. Failures written by the Python path have no agent, model or code, so grouping drops them, and every skill-path run would warn | Verifiability | 1×3 | 2×3 | 2×3 | **6** |
| R8 | Evals | Each new file under the helpers' folder moves the version id for every path, with nothing to announce it | Verifiability | – | 2×3 | – | **6** |
| R9 | F5 | Model rows would hold tool-call inputs word for word. The session record drops them today so that typed text is never stored | Security & privacy | – | 2×3 | – | **6** |
| R10 | F7 | A scripted run that pauses and resumes could reach the live helper, because a resume takes no fixture today | Security & privacy | – | 2×3 | 2×2 | **6** |
| R11 | F7 | Scripted runs land beside real runs with a real model id, so a tally grouped by model pools them | Verifiability | – | 2×3 | – | **6** |
| R12 | F6 | The entry check runs again on a resume. If the table only describes a fresh start it refuses, and a paused, paid run is stranded | Reliability | 2×3 | – | – | **6** |
| R13 | F6 | The contract table becomes one more hand-kept list of stage files | Evolvability | – | – | 2×3 | **6** |
| R14 | F4 | The five dated exceptions are the whole real path, so the import rules check nothing that runs today, and nothing ends an exception | Evolvability | – | – | 2×3 | **6** |
| R15 | F5 | The closed list of row types has no place for things that exist: the intake agent's loop, the read segment, a review pause | Evolvability | – | – | 2×3 | **6** |
| R16 | F5 | `seq` continues across processes. A torn last line, or a dropped-row count that dies with the process, hides a gap | Auditability | 2×2 | 2×2 | 2×2 | 4 |
| R17 | F5 | The run card records what was asked for, not what was enforced or served | Auditability | – | 2×2 | – | 4 |
| R18 | F6 | A wrong rule blocks the exit of a good paid run, with no way to check again | Reliability | 2×2 | – | – | 4 |
| R19 | F6 | The checker's own failure (no `python3`, a spawn error) reads as a contract failure | Verifiability | 2×2 | – | – | 4 |
| R20 | F2 | A usage limit reached after a person has answered ends the stage as failed and discards the answer | Reliability | 2×2 | – | – | 4 |
| R21 | F2 | Exit codes are a second closed list, shared with the helpers by habit, and a new code has to be taught to every reader | Interoperability | 2×2 | – | 2×2 | 4 |
| R22 | F7 | A paused Claude run needs the SDK's transcript, which sits outside the run folder | Reliability | – | – | 2×2 | 4 |
| R23 | F7 | The end-to-end test tempts someone to copy a real run's page source into Git | Security & privacy | – | 2×2 | – | 4 |
| R24 | F7 | Nothing locks a run folder, so a double resume runs two sessions on one device | Reliability | 3×1 | – | – | 3 |
| R25 | F7 | The dispatcher's allowed set could be read as making the SDK's own tool rules unnecessary | Security & privacy | – | 3×1 | – | 3 |
| R26 | F5 | A crash or a full disk loses the `stage_ended` row | Auditability | 2×2 | – | – | 4 |
| R27 | F1 | A CI step that fails on the npm registry reads as a test failure | Verifiability | 1×2 | – | – | 2 |
| R28 | F6 | `author-meta.json` is written in place, so a crash can truncate it | Reliability | 2×1 | – | – | 2 |
| R29 | F2 | The reason text of an API error is the assistant message's own text | Auditability | – | 1×2 | – | 2 |

Fifteen risks are high (R1 to R15), eleven are medium and three are low.

## 4. The matrix

Each cell holds the highest agreed product for that criterion and that part of the design, before mitigation and after it. A key follows the table.

| Criterion | Gate and tally (F1, F3) | Stop (F2) | Skeleton and port (F4, F7) | Events file (F5) | Contracts (F6) | Eval coupling | Designed seams | Sum |
|---|---|---|---|---|---|---|---|---|
| Reproducibility | – | – | – | – | – | 9 → 6 | – | 9 → 6 |
| Security & privacy | – | – | 6 → 2 | 6 → 2 | – | – | 9 = 9 | 21 → 13 |
| Verifiability | 2 = 2 | 6 → 4 | 6 = 6 | – | 6 → 4 | 6 → 2 | – | 26 → 18 |
| Evolvability | – | – | 9 → 4 | 6 → 2 | 6 → 4 | – | 9 = 9 | 30 → 19 |
| Reliability & recoverability | – | 4 = 4 | 4 = 4 | – | 6 → 2 | – | 9 = 9 | 23 → 19 |
| Auditability | – | – | – | 4 = 4 | 6 → 4 | – | – | 10 → 8 |
| Interoperability | – | 4 → 2 | – | – | – | – | – | 4 → 2 |
| **Sum** | 2 = 2 | 14 → 10 | 25 → 16 | 16 → 8 | 24 → 14 | 15 → 8 | 27 = 27 | 123 → 85 |

**Key.** `a → b`: the mitigations in §6 moved the cell from a to b. `a = a`: unchanged. This is the first assessment of this design, so there is no marker against an earlier one.

**What the sums say.** Evolvability carries the most risk, and the port is where it sits. That fits the foundation's purpose: it fixes contracts before the code that will live behind them exists. The designed seams column doesn't move, because nothing in it is built or checked here.

## 5. The merge: where the lenses agreed, and where they didn't

No second round was run, so there is no "final position" for a lens. Each disagreement below was settled by the median, or by the rule the note names, and then shown to the owner in §6.

| Risk | What happened | Settled as |
|---|---|---|
| R1 | Two lenses found it independently and both scored 9. The operations lens skipped it as "not run time" | 9 |
| R4 | All three scored 9 only because the rule forces it. The security lens wrote that its honest score would be about 4 | 9, by the rule |
| R5 | All three reached 6, by different routes: one saw impact 2 and likelihood 3 (the design says outright that files are left alone), two saw impact 3 and likelihood 2 (blocks should be rare, but the disagreement is on the field that matters most). The product is the same, and both readings are kept | 6 |
| R6 | 6, 6 and 3. The implementation lens scored only the under-match, which falls back to today's behaviour. The security lens scored the over-match, which is new | 6, the median |
| R7 | 3, 6 and 6. The operations lens saw only the warning noise | 6, the median |
| R2 | 6 and 9. The 9 came with line citations into `runner.ts` for each gap. Two scores have no single median, so the facilitator proposed the higher one because it carried the evidence | 9 |
| R3 | 6 and 9. The facilitator proposed 6: the Claude path keeps its own 219 tests in the foundation, so the harm is false confidence for track A, not a broken run | 6 |
| R8 to R15 | Found by one lens each. A single lens with a concrete code citation is the case a storm exists for, so each stands at its score | As scored |

**Three facts the lenses corrected.** Each is carried into the spec.

- Five modules import the Claude SDK today, not four: `defer-probe.ts` is the fifth.
- The SDK's assistant-message error code is a documented, fixed list (mirror `typescript.md`, `SDKAssistantMessageError`). Only the API's text is undocumented. So the classifier can start from the code.
- `failure_reason` is a coded prefix plus free text, not a bare sentence, so a reason code can be derived from what old runs already hold.

## 6. Mitigations, and the owner's answers

Each was priced and put to the owner on 2026-12-19. The owner answered by choosing an option. A mitigation the owner left unticked is out of the spec, and its risk is accepted for now.

| Risk | Mitigation offered | Cost **[estimate]** | The owner's answer | After |
|---|---|---|---|---|
| R2 | Widen the port: three ways to start a segment (first, resume, read), a pause kind, and a token split into fields the driver reads and one string only the adapter reads. Mark the port draft until the Claude adapter passes the conformance suite | About 40 lines and 2 hours in F7 | **Accepted.** The owner chose "Widen it, mark it draft" over changing the Python helper now and over keeping the first sketch | 2×2 = 4 |
| R5 | Derive a blocked exit and change no file: the stage row and the exit code carry it, and the tally and any later stage's entry run the same check again | None beyond the design | **Accepted.** The owner chose "Derive it, change no file" over writing the block into the meta file and over warn-only | 2×2 = 4 |
| R18 | The same answer gives the way back from a wrong block: fix the table, then run the check again on the untouched files | None | Accepted with R5 | 2×1 = 2 |
| R1 | The run card records the commit and a dirty flag, so every new run can be split later. The gap is listed as open for the eval thread | None in the foundation | **Routed.** The owner chose "Card pins it, eval thread decides" over a binding change drafted now | 2×3 = 6 |
| R8 | The spec names the waves that add files under the helpers' folder, and the owner cuts one eval version for the foundation | One owner gate in the task list | Accepted with R1 | 2×1 = 2 |
| R6 | Classify by the SDK's documented error code first. Match the API's text only for the one case seen on 2026-12-15, when the code was `unknown`. Everything else stays today's `runner_error` | About the size of the text-only version | **Accepted** | 2×2 = 4 |
| R9 | A tool-call row stores typed text as `[typed]` and a key name as `[key]`. A refused call's row holds the refusal and the names of its fields. A tool's result is never copied: the row points at the helper's own record | About 40 lines with R11 | **Accepted** | 2×1 = 2 |
| R11 | Scripted runs carry the label `ldatm-app/scripted` and the model `scripted`, and the tally counts them apart | With R9 | **Accepted** | 2×1 = 2 |
| R12 | The author's entry check has a resume mode | About 60 lines with R7, R15 and R14 | **Accepted** | 2×1 = 2 |
| R7 | `failure_code` is derived from the stored reason's prefix by one map, so the two can't disagree. The tally prints runs with no agent or model as their own group | With R12 | **Accepted** | 2×2 = 4 |
| R15, R16 | Readers skip and count a row they can't parse or whose type they don't know. A model row says which loop it came from. The writer gives out `seq` before it writes, so a dropped row leaves a gap that can be seen | With R12 | **Accepted** | 2×1 = 2 |
| R14 | Each exception to an import rule names the task that ends it, and the rule fails on an exception that is no longer needed | With R12 | **Accepted** | 2×2 = 4 |
| R3 | One test that plays the same pause, resume and finish through both loops and compares the stage rows and exit codes | About 60 lines | **Not accepted.** The owner left it unticked | 6, accepted for now |

**Settled by the design, at no added cost.** These needed no decision, because each follows from a rule that already exists.

| Risk | What settles it | After |
|---|---|---|
| R10 | From the command line the scripted loop starts only with `--fixture-source`, and a resume never takes one (`runner.ts:160`). So a scripted run can't resume there, and in fixture mode `act` spawns nothing (AC-AA11.3) | 2×1 = 2 |
| R13 | The app's gate and the tally read the table, which removes two of the lists. The lifecycle skill's prose and the eval binding stay hand-kept | 2×2 = 4 |
| R19 | A checker that can't run ends the stage with its own reason, `check_unavailable`, classed as infrastructure | 2×1 = 2 |
| R21 | Exit codes are one table in the spec and one constant in the code. Every code that exists keeps its meaning | 2×1 = 2 |
| R23 | Test fixtures are written by hand. The standing rule already keeps run artifacts out of this repository | 2×1 = 2 |
| R4 | The foundation writes no LangGraph-shaped interface. It records the rules a checkpoint must keep, in the pipeline's own terms. The H8 probe and the runner's ADR come first | 9, held |

## 7. Accepted as they stand

| Risk | Stands at | What would bring a mitigation |
|---|---|---|
| R3. Two drivers | 6 | Track A's spec, which ends the second driver. Until then the stage function wraps both paths, so the stage rows, the exit check and the outcome are one piece of code |
| R1. The version id | 6 | The eval thread. The binding is the owner's, key by key |
| R4. The checkpointer | 9 | The H8 probe, in the runner's thread, behind ADR 0021's hold |
| R17. The card is a claim | 4 | Track A: the Claude adapter can report the model the API served |
| R20. A usage limit after an answer | 4 | The stage runner, which can leave a run paused. The foundation ends the stage as failed, with its own reason |
| R22. The transcript outside the run folder | 4 | Track A. ADR 0027 names it as the one outside store a paused Claude run needs |
| R26. A lost end row | 4 | The tally counts "started, no end row" as its own group |
| R24. No run-folder lock | 3 | The stage runner's device permit |
| R25, R27, R28, R29 | 3 or 2 | None planned |

## 8. What this pass didn't do

- It scored one design, not the running app. No run, device or model was used.
- It didn't storm the stage runner. §10.20 of the brainstorm asks for a reliability pass on the runner, and that belongs to the runner's thread.
- It re-ran no lens after the merge, so it can't show whether a lens would have moved.

Re-run this pass when track A's spec is drafted: R2, R3 and R17 all turn on the Claude adapter.
