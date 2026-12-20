---
type: architecture
title: ADR 0029 — Check each stage on the way in and on the way out, from one contract table
description: 'Accepted 2026-12-19 by the owner; agent-drafted for the foundation spec the same day. One table says what each of the five stages reads and what it must leave. One checker beside the schemas applies it from outside the stage, reads and never repairs. Entry checks block; an exit check blocks only when the next stage could not work or would be unsafe; a new check on shape warns first. A stage ends with a typed outcome and a reason code from a closed list. The foundation applies the table to the author stage only.'
tags: [architecture, mobile-test-automation, adr, arch-decide, ldatm, author, stage-contracts, fitness-functions, evals]
---

# ADR 0029. Check each stage on the way in and on the way out, from one contract table

## Status

**Accepted — 2026-12-19, by the owner.** Asked "Do you accept the foundation's spec, plan, tasks and ADRs 0027, 0028 and 0029?", the owner answered "Accept all". Agent-drafted for [the foundation's spec](../../../../sdd/specs/ldatm-author-port.spec.md) and filed Proposed the same day.

- Carries the owner's request of 2026-12-19: every stage gets a check on its input and one on its output (schema, rules and guards), tied to fitness functions. The scope is the one the owner picked as T8-d: parts 1 to 4 and 7 of the brainstorm's §10.19 are taken, and parts 5, 6, 8 and 9 are not now.
- This is one ADR for the pattern. A single check is a row in the table, not an ADR of its own.
- The foundation applies the table to the author stage. Applying it to all five stages belongs to the stage runner, which waits behind [ADR 0021](0021-run-the-author-stage-in-a-local-agent-sdk-app-beside-the-skill-path.md)'s hold.
- It extends the signed list of failure prefixes in AC-AA2.2 by reference, through the spec. It changes no rule of ADR 0022 to ADR 0026.

## Context

**The pattern exists at the two ends and is missing in the middle.** `schema_check.py` knows three kinds, `intake`, `navigation-trace` and `verdict`. Each has a schema with a version field, rules beyond the schema, and bad examples its self-test must refuse. The author stage writes seven files and the replay writes one, and none has a schema. Their rules live in the helpers' code.

**Nothing looks at a stage from outside.** Each helper checks itself, so nobody sees a stage that ends without leaving its file. Of the 70 runs with no verdict, 26 stopped in the author stage, and the app's own runs ended as `ended_without_finalize` 15 times.

**A stage's inputs and outputs are stated in four places:** the lifecycle skill's table, each helper's own code, the app's gate, and the next stage's entry code. A shape change has to be made in all four.

**`author-meta.json` has six writers and no schema.** It holds about 35 fields and four statuses. Its `failure_reason` is a coded prefix followed by free text, so a failure can't be counted by cause without parsing sentences. On the app's failure path it has no agent and no model.

**A wrong check costs a paid run.** That is the force against checking everything: the step file has 11 row kinds, six modules read it back as working state, and its shape still changes from run to run.

**Options considered.**

| Option | For | Against |
|---|---|---|
| A. Leave it: each helper checks itself | Nothing to build, and nothing new that can refuse wrongly | The unsorted runs stay unsorted. Four places to change |
| **B. One table and one checker beside the schemas, called from outside the stage; shape checks warn first** | One truth for the app, the later runner and the skill path. The run that ends without its file is named | Any new file in the helpers' folder is a new version for the evals. A second process for each check, about 50 ms |
| C. The table and the checks in TypeScript, with a validator library | Typed checks in the app's own language | A second set of schemas to keep equal to the Python ones. The skill path can't call it. A new package |
| D. Schemas for every file, step rows and replay rows included, blocking from the first day | The most caught, the earliest | Wrong refusals on a file whose shape still changes. Each one wastes a paid run |
| E. The contract as prose only, in the lifecycle skill | Free | Nothing applies it |

**Trade-off matrix.** Weights 1 to 3, scores 0 to 3, higher is better.

| Factor | Weight | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|---:|
| Verifiability: a stage that ends badly is named, with a coded reason | 3 | 0 | 3 | 3 | 3 | 1 |
| Reliability: no paid run is lost to a wrong refusal (3 is safest) | 3 | 3 | 2 | 2 | 0 | 3 |
| One truth for the app, the runner and the skill path | 3 | 1 | 3 | 0 | 3 | 1 |
| Evolvability: a shape change is made in one place | 2 | 0 | 3 | 1 | 2 | 1 |
| Few new versions for the evals (3 is fewest) | 1 | 3 | 1 | 3 | 1 | 3 |
| Build cost (3 is cheapest) | 1 | 3 | 2 | 1 | 0 | 3 |
| **Weighted total** | | **18** | **33** | **21** | **23** | **23** |

## Decision

We will write each stage's contract once, in a table beside the schemas, and apply it from outside the stage through one checker (option B).

**The technical reason** is that a contract stated in four places is kept in none, and a check that a stage runs on itself can't see the stage fail to finish. **The business reason** is cost: 70 runs can't be sorted today, and each paid run that ends without a reason is money spent on something nobody can learn from.

1. **One table for all five stages:** `schemas/stage-contract.json`, in the Python helpers' folder. For each stage it lists the entry rules and the exit rules.
2. **Each rule has** an id, a layer (schema, rule or guard), a level (block or warn), and the file and schema kind it reads.
3. **One checker, `stage_contract.py`, beside the schemas.** The app calls it as it calls the gate's check today. The later runner and a skill step call the same one. No second validator is written in TypeScript.
4. **A check is a pure function over the run folder's files.** It reads. It never repairs and never writes.
5. **Entry checks block.** A refused entry stops the stage before any model call or device call.
6. **An exit check blocks only when the next stage couldn't work or would be unsafe.** The first blocking rules are: the meta file is missing or isn't an object, the status isn't on the list, an authored run has no script or its seal doesn't verify, a paused run has no single open ask or review, and the files contradict what the loop reported.
7. **A new check on shape warns first.** Its result is recorded, and the run goes on. It starts to block when the tally over real runs shows no false alarm. Each change of level is a dated note in this ADR.
8. **A blocked exit means the stage isn't done, whatever it reported.** The outcome is `failed` with the reason `exit_check_failed`. No file is changed: the stage row and the exit code carry the block, and the tally and any later stage's entry run the same check again. The owner chose this on 2026-12-19 over writing the block into the meta file.
9. **A resume is an entry.** The author's entry check has a resume mode, whose inputs are the pause state and the answer.
10. **`author-meta.json` gets a schema kind, `author-meta`,** in `schema_check.py`: the known fields and a closed list of statuses. It gains no version field yet, because the helpers' rows are still open as T7-c.
11. **A stage ends with a typed outcome:** `done`, `paused`, or `failed` with a reason code. The codes are a closed list in the table, and each failed code has a class: `infra`, `cap`, `agent`, `person`, `data`, `contract` or `runner`.
12. **The pipeline owns the reason lists, as tags.** The failure list, the notes and the labels stay the owner's.
13. **A failed run's code is derived from its stored reason.** One map in the table turns a `failure_reason` prefix into a code, so the code and the reason can't disagree and old runs can be counted. The app writes `failure_code`, `agent` and `model` on its failure path. The Python writers change when the helpers next change.
14. **A check's result goes into the stage row by its id.** The value that failed is left out.
15. **A checker that can't run is its own reason,** `check_unavailable`, classed as infrastructure. It is never reported as a broken contract.
16. **Every rule has a good example that passes and a bad example it refuses.** A new rule is added when a real run shows a broken contract, and not on a guess.
17. **Not now:** a schema for step rows, a schema for replay rows, a run-time check for files outside the contract, and a validator library in TypeScript.

## Consequences

**Good.**

- A run that ends without its file, or with a status nobody knows, is named at the moment it happens.
- Failures can be counted by cause and by class, for old runs too.
- The app's own list of author files goes: the gate reads the table.

**Costs and limits.**

- **The evals' version id moves.** The eval binding's `version_files` holds the whole helpers' folder, so `stage-contract.json`, `stage_contract.py`, the new schema and the tally each start a new version for every path, the skill path included. The task list lands them together, and the owner cuts one eval version for the foundation.
- A blocked exit leaves `author-meta.json` saying `authored`. Someone who reads only that file is misled (risk R5 of [the risk report](../../../risk/mobile-test-automation/ldatm-author-port-risk-report.md), accepted at 4). The first blocking rules are ones the replay would refuse anyway.
- Each check is a child process of about 50 ms. An author run has two.
- Two lists stay hand-kept: the lifecycle skill's prose table and the eval binding's file list.
- Skill-path runs get no `failure_code` in the file until the Python writers change. The checker and the tally derive it meanwhile.
- The app's list of reason codes is typed in TypeScript and also held in the table. FF-29.5 keeps the two equal.

**What the losing options would have given.** D would catch shape drift in the step file early, and comes back when that file stops changing. C would give typed checks inside the runner. A and E cost nothing and leave the 70 runs where they are.

## Compliance

Each check runs in the no-key tier, names this ADR in its title, and is seen failing on a bad example before it is trusted. The Python ones run in the helpers' selftests, which CI already runs.

| Id | What it holds | Kind | Level |
|---|---|---|---|
| FF-29.1 | Every rule id in the table has a good example that passes and a bad example it refuses, matched by id (rule 16) | Fixture, Python selftest | Blocks |
| FF-29.2 | All five stages have an entry list and an exit list, and what one stage must leave is what the next requires: both sides name the same file and schema kind (rules 1, 2) | Reads the table | Blocks |
| FF-29.3 | A refused entry makes no model call and no device call (rule 5) | Fixture | Blocks |
| FF-29.4 | A blocked exit gives `failed` with `exit_check_failed` and exit code 3, and every other file in the run folder has the same hash before and after (rules 4, 8) | Fixture | Blocks |
| FF-29.5 | The app's reason codes and classes equal the table's, and every way the runner can end maps to exactly one code (rules 11, 13) | Fixture | Blocks |
| FF-29.6 | The `author-meta` kind passes one good example for each status and refuses an unknown status and a wrong type (rule 10) | Fixture, Python selftest | Blocks |
| FF-29.7 | A checker that can't be spawned, or that prints something other than its result, gives `check_unavailable`: on entry the loop doesn't start, and on exit no file changes (rule 15) | Fixture | Blocks |
| FF-29.8 | In resume mode a valid pause state passes and a folder with author output and no pause state is refused; a fresh start on a used folder warns (rule 9) | Fixture, Python selftest | Blocks |
| FF-29.M1 | The tally reports, for each agent, model and platform: each check's share of warns and blocks, the share of ends classed as infrastructure, and the author's outcomes apart from the replay's | Monitor | Reports |

**Manual, with who and when.**

- Moving a check from warn to block (rule 7): the owner, on the tally's numbers, with a dated note here.
- Adding a rule after a real failure (rule 16): whoever reads the run for the failure list proposes it, and the owner accepts it.
- Reading the governance table before a check blocks: the owner, at TASKS-OK.

**Not written yet, with what brings each.** "Every stage enters the graph only through the wrapper", and "stop at every stage boundary and resume, with no device step twice": the stage runner. Entry and exit checks applied to the other four stages: the same.

## Notes

- **Author:** agent-drafted, 2026-12-19. **Approver:** the owner, 2026-12-19: "Accept all".
- **Source:** §10.19 and §10.20 of [the brainstorm](../../../../research/mobile-test-automation-ldatm-model-neutral-orchestrator-brainstorm.md), and the owner's answers in its §11.3: the table lives with the schemas, and the pipeline owns the reason lists as tags.
- **Measured on this Mac (brainstorm §10.19):** one schema check as its own process took 52 ms, the median of 15.
- **Levels at filing.** The shape rules that start at warn are listed in the spec, with the first blocking rules of rule 6.
- **Approval thresholds:** "not now", as in ADR 0027's note.
