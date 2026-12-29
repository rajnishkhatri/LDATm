---
type: analysis
title: 'SDD Stage 1 — Brainstorm: generated cases, faults and broken apps (property-based testing, fuzzing and Antithesis, for LDATm)'
description: >-
  Stage-1 brainstorm on what property-based testing, fuzz testing and
  Antithesis can teach the LDATm pipeline. It reviews the pipeline's agents,
  skills and tests as they stand on main, and finds an open defect on the way:
  the report misreads every row a stamped replay script writes. The lead
  direction is a simulated device that runs the real script and the real report
  under generated faults; its rival removes the defects by construction and
  tests with real rows. Section 10 records the whole of the research.
tags: [mobile-test-automation, sdd-brainstorm, ldatm, testing, property-based-testing, fuzzing, fault-injection, antithesis, replay, report]
date: 2026-12-25
status: Stage-1 gate answered. The owner picked BUNDLE-A on 2026-12-25; the spec is SPEC-OK the same day, kill criteria included. Nothing here is built.
---

# SDD Stage 1 — Brainstorm: generated cases, faults and broken apps

**Stage:** SDD Stage 1 (brainstorm)
**Target:** `mobile-test-automation` · how the LDATm pipeline is tested, and what its replay verdict is worth
**Binding:** `.sdd/binding.toml`: constitution `.cursor/rules/architecture-principles.mdc`; `test_gate` runs the helpers' selftests, the app's tests, the viewer's and the console's
**Read at:** `61f71b4` (`origin/main`, 2026-12-22). The main checkout sits on `author-aa60-attempts-5-6-record`, 70 commits behind, without tracks A2, B and C.
**Size chosen:** wide. Three generation passes and a separate critic, each in its own context.

> Honesty tags: **[verified]** checked in this repository today; **[probed]** a scratch script run today, read-only on the repository and the runs; **[read]** a web page or paper read by a research agent; **[snippet]** seen only in a search result; **[judgement]** an opinion, not a measurement; **[needs-probe]** open until someone tries it.

---

## 1. The problem as posed, and the corrected framing

**As posed [owner, 2026-12-25].** Review the pipeline's current state, agents and skills. Research property-based testing and "fuzzy testing" (read here as fuzz testing), and how Antithesis tackles testing. Then brainstorm what the pipeline can use, "incase if any direction, hypothesis makes sense".

That names techniques, not yet a problem. The repository supplies one.

**The conflict.** We need the pipeline to be right on inputs, faults and orderings that nobody listed. But every test it has runs cases its author listed, mostly through doubles the same author wrote. What falls outside the list is found by a live run, which costs device minutes, model money and an API key now capped until 2027-01-01, or by a review round.

**What any answer must explain:**

| Id | What must hold | Today |
|---|---|---|
| M1 | A replay's result and cause arrive unchanged at the verdict a person reads | Fails |
| M2 | Every replay leaves one logged outcome per run, whatever the driver does | Fails |
| M3 | Every outcome the pipeline says it can give can really occur | Fails |
| M4 | After a death, a pause or a second command at any moment, a run goes on or ends, and each device effect happens once | Holds for the listed points |
| M5 | A green replay is evidence about the app: the same script goes red when the app doesn't do what the test says | Partly; first measured today |
| M6 | A defect of these kinds is seen before a live run or a person pays for it | Often not: 25 of 51 recorded defects came from live runs |

## 2. Premise audit

| Premise | Status | Evidence |
|---|---|---|
| The pipeline's current state can be read from the open checkout | refuted | It is 70 commits behind `origin/main`. This review reads `61f71b4` |
| No property-based or fuzz library is in use | verified | No Hypothesis, fast-check or fuzzer in the helpers, the app or its packages. Two seeded random tests exist, both on pure functions (`viewer/test_build_viewer.py`, `console/tests/state.test.mjs`) |
| The project never generates cases | refuted | `explore.py` searches the run-time rules exhaustively over 32 small tests, and `conformance.py` compares the real helper with that model in about 19 s. `chaos-cases.ts` kills the stage runner for real at listed points |
| Real defects exist that generated cases could have found | verified | 51 recorded defects read; about 42 could have been found by a generator with a stated property and, often, a fake device **[judgement, in hindsight]** |
| The test doubles match what the real stages write | refuted | §4, D0 |
| The replay's seven causes and the amber result can all occur | refuted | §4, D0 |
| A green script is known to go red on a broken app | refuted | No planted app defect is on record. Today's probe is the first measurement (§4) |
| Random bytes or odd page sources would find bugs here | refuted | 233 distinct recorded pages, four readers, no disagreement. On 343 mutated pages they do differ; the smallest cases have an empty `x`, which no recorded page shows **[probed]** |
| Hosted Antithesis can run this pipeline | refuted | It runs x86-64 Linux containers with no internet; an iOS simulator needs macOS. The team plan is $2,999 a month **[read]** |
| Its open source tools can drive an iOS simulator | unverifiable | `bombadil-drivers` has an iOS driver, but is experimental, with one contributor. Not run here: `needs-probe` |
| Work of this kind can start now | verified | Replay calls no model, so neither offline tests nor simulator replays wait for the API key |

**On hindsight.** The rules search was clean on 2026-12-10, and later live runs still found dead ends in those rules. A search covers only what its model and its generator can say.

## 3. The pipeline as it stands

**Stages and skills.** `ldatm-lifecycle` routes `ldatm-intake` → `ldatm-resolve` (optional) → `ldatm-author` → `ldatm-replay` → `ldatm-report`. `ldatm-view` shows runs. The skills hold the instructions; sixteen stdlib-only Python helpers in `tooling/ldatm-skills-bundle/_ldatm/` (38,106 lines, selftests included) hold the rules.

**Agents.** Models sit in two places: the intake agent and the Author loop. The Author loop is behind a port with a Claude SDK adapter, a lean adapter for other models and a scripted one that calls no model. Replay and report call no model.

**The app.** `tooling/ldatm-app/` has 11,476 lines of TypeScript source, and now holds a stage runner (`run start`, `resume`, `status`, `stop`) and a read-only console. The first live run through it, on 2026-12-22, stopped on the API usage limit before any device step.

**How each part is tested:**

| Part | How | What it can't see |
|---|---|---|
| Run-time rules of the walk | Exhaustive model search, then the helper compared with the model | Rules the model lacks |
| Helpers | 16 selftests with hand-written cases, about 26 s | A shape no writer makes; faults not listed |
| Author loop | A conformance suite over the port, which must fail for three broken adapters | Device behaviour |
| Stage runner | Real `SIGKILL` at five kinds of point for six stage endings, "each device effect once" | Two deaths, a command racing another, a death inside most helpers; and the helpers are stand-ins |
| Stamped script | Hand-written pages and drivers inside `author_stamp.py` | Most driver errors |
| Authored tests | Human review of each run, and the seal | Whether the script would notice a broken app |

**The process skills.** `sdd-implement` asks for a red test first. Neither it nor `sdd-spec` asks for a property ("for any …"), or for a check to be broken on purpose. The `hardener` role card does ask for mutation and property tests, but the repository's only mutation tool is for Java (`tooling/sdd-roles/tools/mutate4java`). Reviewers already do it by hand: the stage runner's review broke the code 39 ways and the tests caught 35.

**Recorded defects.** 51 distinct ones, read from the results, task lists, handoffs and log:

| Found by | Count | | Class | Count |
|---|---|---|---|---|
| Live run | 25 | | Unexpected input | 12 |
| Code review | 19 | | State order | 9 |
| Other | 4 | | Round trip between stages | 9 |
| Selftest or mutation | 2 | | Wrong verdict or cause | 9 |
| Exhaustive search | 1 (it holds 20 gaps) | | Timing 5, device 2, model 2, app 2, process 1 | 12 |

The reviews of tracks A2, B and C confirmed 42 more: state order 8, malformed input 8, crash or restart 7, cross-boundary mismatch 6, checks that can't fail 5, concurrency 2, other 6.

## 4. D0: an open defect, ahead of every direction

The audit read the replay-to-report boundary from both sides. They don't agree, on `main` and on every track's branch.

| What | Writer | Reader | Effect |
|---|---|---|---|
| **D0-a. Cause** | The stamped script logs `cause` (`author_stamp.py:1698`) | The report reads `cause_class`, else `app` (`report_build.py:332`) | A failed run is counted against the app. Three recorded verdicts say `app: 1` where the log says `test`: `run-20261203-204043-01-create-blank-page`, `run-20261205-230959`, `run-20261206-115546` |
| **D0-b. Signal** | The stamped script logs neither `terminal_signal_defined` nor `success_signal_observed` | The report fails a pass that lacks them (`report_build.py:124`) | **A stamped replay that passes gets the verdict FAIL.** Shown on a scratch copy of `run-20261212-004558-aa60-seed8-attempt6`: log `pass`, verdict FAIL |
| **D0-c. Lost runs** | Only a dead session seen by a read or a lookup is caught. `element.click()` (`:1448`) and `build_driver` (`:1567`) are not guarded | The stage contract sees a short log | The script dies, that run has no row and the later runs never start. 39 of 86 fault cases **[probed]**. A stale element did this live to an earlier script on 2026-11-15 |
| **D0-d. Outcomes that can't occur** | `_hit_record` compares the authored rung with itself (`:1397`); nothing writes the dialog, phone, access, environment, network or data evidence | The replay skill promises amber and seven causes | A stamped script can't log amber, `data`, `infra`, `environment` or `runner`. With no evidence the cause falls through to `app` (`replay_runtime.py:343`) |

**A third reader, found while writing the spec.** The console reads only `cause` (`console/project.py:559`), so renaming the field in the script alone would break it.

**Why no test saw it.** The app's stand-in writes the row the *report* expects: `cause_class` and `terminal_signal_defined: true` (`test/support/stand-in-helpers.ts:122`). The report's own selftest does the same (`report_build.py:800`). `stage_contract.py:306` notes that both key names exist and accepts either. So each side passes against an invented other side.

**D0-a and D0-b are small fixes and should not wait for any pick below.** D0-c needs a rule for which cause each driver error gets. D0-d needs the owner: collect the evidence, or stop promising the outcome.

**The first broken-app measurement [probed].** Nine runs have a stamped plan. Each script was run over its own recorded screens with a fake device:

- Three runs lack the pages to do it. One older script and one with no finished check (`aa60-seed8-attempt8-freetext`) don't pass even on clean screens. That second one was approved and sealed; its live replay failed the same way, and this check would have said so first.
- Four pass on clean screens. One of them is an authored run, one a draft, and two were not authored in the end.
- On those four, a tap that does nothing is caught 36 of 36 times, and a finished row that never appears 4 of 4.
- **An error dialog over the last screen is caught 0 of 4 times.** Whether a real page source still lists the rows under an alert is `needs-probe`.
- **Correction, 2026-12-25, while writing the spec [probed].** One recorded page does hold a real error alert (`run-20261117-232639/probe-after-schedule.xml`). The rows under it are marked not visible, and the script could still see only 4 of the 69 labels there. So the 0 of 4 comes from made-up pages that kept the rows visible, and a green over a real alert looks less likely than this section says. It is one page.
- One generation pass, on `attempt6` alone, found two more that stay green: another site's title, and a screen emptied of all but the title row.
- Separately, 2 of 8 finished checks already held before their step acted. Both are the same test and its copy.

**A correction made on the way.** A first version of this probe reported two scripts blind to a missing row. The probe had removed the row from the wrong screen. The number above is from the corrected version.

**The critic added two more ways a pass turns into FAIL** once the names agree. A completion claim with no in-progress check is failed by `report_build.py:163`, although the replay skill exempts it. A script with login steps logs their definitions, not their results (`author_stamp.py:1644`), and the report grades those as incomplete. Of the nine recorded plans, two have the first shape and three others the second.

**It also tried the real client.** The pinned Appium client was pointed at a small local server. A dropped connection, a hang and a stopped server raised `ProtocolError`, `ReadTimeoutError` and `MaxRetryError`. The script's rule for a dead session recognises none of the three, so "39 of 86" is too low: with those errors, 290 of 383 cases leave no row. How often each happens live is `needs-probe`.

## 5. Directions

Three passes wrote nine cards. Merged, they give five directions. The sixth, D6, was added while the process skills were being read, so it had no pass of its own.

| Id | Direction | Covers | What we would see only if it is right | Breaks if chosen | Size **[judgement]** |
|---|---|---|---|---|---|
| **D1** | **A simulated world.** A fake device runs the real script and the real report under listed faults. Each fault's origin is known, so result *and* cause are compared with it | M1, M2, M3, M5, M6 | Wrong causes that remain after the row's shape is fixed | The owner must rule on some causes; the fault list is ours | About 300 to 400 lines, standard library |
| **D2** | **Remove the defect by construction.** One function writes the replay row and one reads it; one wrapper turns any exception into a row; every hand-written double loads rows made by the real script | M1, M2, part of M3, M6 | Shape and lost-row defects gone, with no per-fault work | The stamped template's pinned hash; old sealed rows must stay readable | About 400 lines |
| **D3** | **Random command sequences for the stage runner.** Start, resume, stop, approve, a second command, one or two deaths, with today's row checks after each | M4, M6 | Failures that need two deaths, or two commands at once | Rules are needed for a death during provision or replay; races may not repeat from a seed | About 300 to 400 lines of TypeScript |
| **D4** | **A faulty Appium in the middle.** A local proxy passes calls to the real server and delays, drops or alters some | M2, M5 on live screens, part of M4 | What the real driver raises, and whether a tap repeats when its reply is lost | Simulator time; results may not repeat exactly | About 400 lines, plus device time |
| **D5** | **Grade each authored script before it is sealed.** Run it over its own recorded screens; the clean copy must pass and planted app faults must turn it red; survivors go on the review page | M5 | Scripts that pass today and survive a broken screen | Some scripts called authored will score badly | About 300 lines; shares D1's fake device |
| **D6** | **Two lines in the process skills.** `sdd-spec`: a criterion on a boundary or a state rule is also written as "for any …". `sdd-implement`: a new check is broken once on purpose and seen to fail | M6 | Fewer checks that can't fail (5 of 42 in the last reviews) | A little time on each task | A few lines, with one skill evaluation |

**What each follows, and what it stresses.**

- **D1** follows `explore.py` (which outcomes were never reached) and `conformance.py` (first difference, with its trace). `_load_emitted` in `author_stamp.py` already loads a stamped script without a device. It stresses the rule that the model must not copy the code: its truth is the replay skill's written contract.
- **D2** follows the scroll code, whose one definition is copied into every stamped script (`author_stamp.py:1146`). It stresses the seal: scripts already sealed keep the old row, so the reader must accept both.
- **D3** follows `chaos.ts` and `rowFindings` in `chaos-cases.ts`. The stage runner's review is the reason to consider it: a lock fix passed its tests and five deliberate breaks, then failed with real processes in 1 round of 40.
- **D4** follows no file here. It stresses "a gesture is never repeated".
- **D5** follows `_selftest_must_fail` (`author_stamp.py:3638`), which does this for three hand-written pages.
- **D6** follows the `hardener` card.

**Parked: each answers a different problem.**

| Idea | The problem it does answer | Bring it back when |
|---|---|---|
| Explore the app itself with properties (Bombadil's iOS driver, or Kea's idea built for iOS) | Finding bugs in the app under test | The programme wants app bugs, not only replayed tests; the iOS driver has more than one maintainer |
| Reworded prose, pop-ups and wrong screens for the Author agent, scored over k runs | How reliable the model's authoring is | The API key works again (2027-01-01) and one live run has reached the device |
| Harmless events during a passing replay (rotate, background, dark mode, text size) | Which green scripts are fragile | A 20-run rehearsal exists for the current template. This is THOR's method and the best next use of the simulator |
| Byte-level fuzzing of pages and JSON | Crashes in parsers | A real page breaks a reader. Today's probe found nothing on real pages |
| Hosted Antithesis | Distributed systems in Linux containers | Not for this pipeline |

**Trade-off by practice, as the owner's rule asks:**

| Practice | What it buys here | Cost | Verdict |
|---|---|---|---|
| Property thinking: "what must hold for any case" | Finds D0 at once | A sentence per boundary | **Yes** (D1, D6) |
| Listing every fault at every kind of step | All the violation kinds of a run six times larger | A table | **Yes** (D1) |
| Never reached means failed | Amber and four causes can't hide | A short list | **Yes** (D1 or D2) |
| Planted known faults | Shows that a green result means something | Shares D1's device | **Yes** (D1), then D5 |
| Random generation with shrinking | Long command sequences | A library or a small loop | **Only for D3** |
| Hypothesis or fast-check as a dependency | Shrinking and statistics | The helpers' first package; a third for the app | **Not now.** D1's cases can be listed. Ask again if D3 is picked |
| Coverage-guided fuzzing, UI exploration, deterministic hypervisor | Little for this problem | High | **No** |

## 6. Head to head: D1 and D2

D1 is the leader, which means it was tested first. D2 is its best rival: it is the cheaper answer, and it would fail for a different reason. D1 fails if its fault list adds nothing. D2 fails if a well-formed row can still be wrong.

| | D1, a simulated world | D2, by construction |
|---|---|---|
| Works because | The fault's origin is known before the run, so a cause can be compared with something | The recorded boundary defects are mismatched shapes and missing rows, and one shared definition removes both |
| Safe because | It only tests: no model, no device, nothing on the replay path changes | The change is small, and old rows stay readable |
| Refuted if | With D2 in place, D1's cases show nothing that D2's own checks miss | With D2 in place, a fault still gives a wrong result or cause |

**The splitting check, run today by the critic [probed; re-run once, same numbers].** It patched a scratch copy of the helpers as D2 would, twice: a *lean* version and a more *generous* one. It then ran 383 cases through the real script and the real report: four script shapes, by fault, by driver call. Causes were judged by the replay skill's contract.

| | As it is today | D2, lean | D2, generous |
|---|---|---|---|
| Runs with no row | 290 | 0 | 0 |
| D2's own checks (rows from a plain script) | red | green | green |
| Cases still wrong that those checks pass | — | 203 | 73 |

The 73 are four kinds, not 73 separate bugs:

| Kind | Cases | Contract |
|---|---|---|
| The device agent died, and the client says only "unknown error": labelled `runner` | 62 | `session_crash` |
| An error dialog in the middle of the flow: labelled `test` | 5 | `app` |
| An error dialog over the last screen: green | 4 | not a pass |
| Database down, or Docker missing: labelled `app` and `runner` | 2 | `infra` |

**Reading it.** D2's refuter fired: a well-formed row can still name the wrong cause. D1's did not. But D2 did the repair, taking lost runs from 290 to 0, while D1 alone repairs nothing.

**D1 was cut on the evidence.** One case per script shape and fault, 64 in all, found every kind of violation that 383 found. So random generation, sampling and seeds were decoration, and D1 is now a table. That makes it easier to refute: one new kind of failure from a live run counts against the table.

**Part swap:**

| Part | Without it | So |
|---|---|---|
| D1: the real script and the real report | Back to invented rows, which is how D0 hid | Load-bearing |
| D1: a written truth for each fault | Nothing to compare a cause with | Load-bearing |
| D1: more than one script shape | The `infra` errors are missed | Load-bearing |
| D1: random generator | Same findings | Cut |
| D2: the wrapper and the shared row | 290 lost runs return | Load-bearing |
| D2: rows made by the real script, and the check on keys nobody writes | A renamed key hides again. It needs a script with login steps, or it misses one of the defects above | Protects; keep |
| D1's reach list and D2's | They are the same check | Keep one |

**Where the evidence is thin.** The critic wrote the patch, the fault list and the truth table. The form of the "device agent died" error is assumed, not seen live. A dead tap has no agreed cause: today it is `test` or `app` depending on the step. Neither direction touches M4.

## 7. Dependencies and order

1. **D0-a, D0-b and the two extra pass-to-FAIL cases.** Do these whatever is picked. Until then, no verdict on a stamped script can be read: a pass says FAIL and a failure blames the app.
2. **A ruling on causes** (Q2 and Q3 in §9). D0-c, D1 and D2 all need it.
3. **D2's wrapper and shared row**, which is also the lasting form of the D0 fix. Placing the row function in the stamped template, as the scroll code is, avoids re-pinning the login profiles.
4. **D1's table** checks step 3. It needs step 2.
5. **D5** reuses D1's fake device. It must follow it.
6. **D3** and **D6** depend on nothing here.
7. **D4** comes after D1 and one live run. It answers the two open questions D1 can't: what the driver raises, and what a page holds under an alert.

**What waits on the calendar, not on work.** Anything with a model waits for 2027-01-01. Steps 1 to 6 need no key and no simulator.

**No new package, service or stage** in D1, D2, D5 or D6. If D3 is to use fast-check, that is an ask-first item. A change to the seven causes changes a signed contract and needs an ADR.

## 8. What the directions touch

Each standing discipline, by direction:

| Discipline | D1 | D2 | D3 | D4 | D5 |
|---|---|---|---|---|---|
| Replay calls no model | Kept | Kept | Kept | Kept | Kept |
| The seal: a sealed run's files don't change | Not touched: works on copies | New scripts only; the reader accepts old rows | Not touched | The device address is sealed, so the proxy must take the same port | Runs before the seal |
| The runtime's hash, held by login profiles | Not touched | Changes if the wrapper goes in the runtime | Not touched | Not touched | Not touched |
| Recorded screens stay outside Git (ADR 0018, G3) | Uses made-up pages in the repository | Uses made-up pages | Not touched | Writes to the run folder | Reads recorded pages in the subjects workspace only |
| A gesture is never repeated | Checked | The wrapper must not retry | Checked for provision and replay | **At risk:** a lost reply after a tap | Not touched |
| A person approves the authored test | Not touched | Not touched | Uses a stand-in approval, never the real form | Not touched | Adds facts to the review page; the person still decides |

Recorded pages are shaped by the app under test, so they are untrusted when read again. D5 parses them as data and shows survivors by name; no model reads them.

## 9. The gate: the owner picks

**Answered 2026-12-25 [owner, by voice].** Asked for Bundle A, Bundle B or only the fixes, the owner said "Bundle A." By this section's table that carries Q2-test, Q3-shrink, Q4-later, Q5-report and Q6-yes. The owner was told the bundles set defaults for the smaller questions and changed none, but was not read each one. The kill criteria below were confirmed with the spec the same day (its CQ-RR5). Next: [the spec](../sdd/specs/ldatm-replay-row-and-fault-table.spec.md), drafted the same day.

One reply is enough: a bundle, or ids.

**Do regardless (not a question):** D0-a, D0-b and the two extra pass-to-FAIL cases, red test first.

**Q1. The main pick.** D1 and D2 side by side are in §6.

| Id | What it means |
|---|---|
| **BUNDLE-A** | D2's wrapper and shared row, then D1's table to check them. Q2-test, Q3-shrink, Q4-later, Q5-report, Q6-yes |
| **BUNDLE-B** | D2 only, with rows made by the real script. No fake world. Q2-test, Q3-shrink, Q4-no, Q5-no, Q6-yes |
| **Q1-none** | The D0 fixes, and nothing else |

**The side questions, for anyone who wants to mix:**

| Id | Question | Options |
|---|---|---|
| Q2 | Nothing shows why a step failed, as with a dead tap. What is the cause? | **Q2-test**, as the replay skill says today · **Q2-unknown**, a new value, needs an ADR · **Q2-app**, as the code does today |
| Q3 | Amber, `data`, `infra`, `environment` and `runner` can't occur in a stamped replay | **Q3-shrink**: keep the names, say in the skill which can occur now, and add `infra` and `runner` with D2 · **Q3-collect**: gather the dialog, server and device evidence now · **Q3-leave** |
| Q4 | D3, command sequences for the stage runner | **Q4-now** · **Q4-later**, after a live run has passed through the runner · **Q4-no** |
| Q5 | D5, grading authored scripts | **Q5-report**: show survivors, block nothing · **Q5-block**: refuse to seal · **Q5-no** |
| Q6 | D6, the two lines in the process skills | **Q6-yes** · **Q6-no** |

**Kill criteria.** Proposed here; the owner sets them for the direction picked.

| Direction | End it if | Decide by |
|---|---|---|
| D1 | After ten live replays with D2 in place, live runs have shown two kinds of failure the table lacks, and the table has caught none first. Or it passes 400 lines before its first result | 2027-01-22 |
| D2 alone | Any one of the first ten live replays loses a run or names a wrong cause | 2027-01-22 |

**To the spec, once picked:** the bet, its rival with the result in §6, and the criteria above. If the date passes with fewer than ten live replays, the decision rests on those there are, and says so.

## 10. The record: this session's research and probes

### 10.1 Property-based testing

A property test states a rule ("for any …"), generates inputs, and shrinks a failing one to a small example.

| Kind of property | Use it when | Fit here |
|---|---|---|
| Compare with a model or another implementation | A simpler reference exists | In use: `conformance.py`. Hughes's study of planted bugs in a small tree found this the strongest kind |
| Round trip | One side writes what another reads | D0-a and D0-b exactly. 9 recorded defects |
| Metamorphic: change the input, predict the change in output | No exact answer exists | A broken screen must turn green to red |
| Invariant after each step | Long sequences | The runner's event rows |
| Idempotence | Retry and resume | "Each device effect once" |
| Never crashes | A cheap first pass | D0-c |

- **Exhaustive or random?** Amazon's storage team uses both: exhaustive search on small concurrency pieces, random sequences on the real code. Microsoft's CCF team found exhaustive checking too slow for CI beyond small limits and added timed random runs. The shared lesson: exhaust the small model, then run random sequences of real code against it. **[read]**
- **How they fail.** The generator misses the interesting region; the property repeats the code; the check never runs. In the Jane Street interviews, 11 of 30 admitted not thinking enough about whether their tests were effective. Amazon had a cache-miss path that no test reached, caught by a reviewer. **[read]**
- **Do they pay?** One study of 40 projects reports that each property test killed about 50 times as many mutants as an average unit test, and that 76% of the mutants found fell in the first 20 inputs (abstract only). **[read]**
- **Models writing properties.** An Anthropic-affiliated study: of 50 sampled reports, 56% were valid bugs and 32% worth reporting, at about $10 for each valid one. A 2026 benchmark: 42% to 83% of planted bugs found, with overly narrow generators as a leading failure. A second agent that writes wrong code to beat the property raised correctness in one self-reported study. **[read]**
- **Kiro** turns EARS acceptance criteria into properties and asks, on a failure, whether the code, the test or the spec is wrong. No published bug or false-alarm rates were found. **[read, vendor]**
- **Tools.** Hypothesis 6.179.0 (MPL-2.0, one dependency, Python 3.11 or later). fast-check 5.0.1 (MIT, one dependency, Node 22.12 or later). A plain seeded loop loses shrinking, statistics and the failure store, but deleting steps one at a time recovers much of the shrinking for sequences. **[read; the last part is judgement backed by Amazon's report]**

### 10.2 Fuzz testing

- **Byte-level fuzzing** suits fast, narrow parsers. Across 41 Python projects in OSS-Fuzz, Python had the lowest bug rate and the longest time to find one (26.8 days, median). Atheris has Linux wheels only; on a Mac it is built from source. Jazzer.js is maintained again. **[read]**
- **Phone app fuzzers** mostly look for crashes. On 52 real Android crash bugs, six tools missed 18 altogether. Of 399 functional bugs, 66.7% needed a check specific to the app. Almost all are for Android; Fastbot for iOS is archived. No independent study of an iOS fuzzer was found. **[read]**
- **The closest precedent is THOR.** It adds events that should change nothing, such as pause and resume or rotation, to passing Android tests: 429 of 507 then failed, exposing 66 distinct problems at up to 1.38 times the run time. **[read]**
- **Grading tests by breaking the screen.** A web study mutated live pages: the existing suites on six apps caught 20% of the breaks. **[read]**
- **Locators.** In 61 broken Android tests, outdated locators were 76.5% of the causes. A locator method that always returns some element can pick the wrong one silently. **[read]**
- **Agents under faults.** Clear errors were reported 91.3% of the time, plausible wrong values 58.8%, and a prompt telling the agent to check each result didn't help. Pop-ups and interruptions cut phone agents' success by 8.6 to 32.9 points. **[read]**
- **False alarms are the main cost.** About 70% of crashes from machine-written fuzz harnesses were false in one large study. **[read]**

### 10.3 Antithesis: how they test

**The machine.** A whole system of containers runs inside one deterministic virtual machine. Time, scheduling and faults are controlled, so any moment can be replayed, and any moment can branch into many futures. The search is guided by code coverage, by rare states and by the checks themselves. Faults include delay, network splits, killed and paused processes, clock jumps and, since November 2026, disk faults. **[read, vendor]**

**The ideas that don't need the machine:**

| Idea | What it says | LDATm today |
|---|---|---|
| A check never reached has failed | Every check is declared up front; "never ran" is its own result, apart from pass and fail | Amber and four causes were never reachable, and nothing said so |
| `sometimes` checks | Claim that a situation *did* occur at least once: "an error dialog appeared" | Absent. `explore.py` prints refusal and ask causes never reached, which is the same idea |
| Keep a known bug planted | If the test system stops finding it, the test system is broken | The conformance suite's broken adapters do this. Replay has three hand-written must-fail fixtures |
| Break it to see the check fail | Three results: caught; the broken code never ran; it ran and nobody noticed | By hand, in reviews |
| Three check times | Always; eventually, once faults stop; and at the end | The runner checks at the end. Replay's bounded waits are "eventually" |
| Few, strong properties | Some large customers write under 50 | — |

**People and tools.** Antithesis hired Hypothesis's creator (November 2025) and another of its maintainers, and Quickstrom's author. It released Hegel (property tests for several languages, MIT) and Bombadil (UI property testing, MIT, v0.9.0). In September 2026 it described an agent writing 13 properties for a database; planted bugs then showed 11 of the 13 able to fail. **[read, vendor]**

**Limits, from others.** Jepsen found a TigerBeetle bug that four in-house fuzzers had missed, because the generator only made tidy data. NATS lost acknowledged writes in Jepsen's test although its maker had used Antithesis for about two years: only modelled faults are tested. No independent cost study was found. **[read]**

### 10.4 Today's probes

Scratch scripts, not kept in the repository. No simulator, no model, no key.

| Probe | Size | Result |
|---|---|---|
| Real stamped script, fake device, one fault per case, 14 driver calls | 110 cases; 86 after dropping 24 pairs a real driver wouldn't raise | 39 leave no row; no false pass |
| Every combination of nine evidence fields and four record shapes | 3,072 | The report changes 18 passes to fail and nearly every cause to `app` |
| The four readers of a page source, on recorded and mutated pages | 233 and 343 | 0 on recorded pages; 90 readings differ on mutated ones; the smallest cases have an empty `x` |
| Redaction of a secret after JSON encoding | 4,000 | A secret holding a quote, a backslash, a tab or a non-English letter survives. The stamped script calls redaction with an empty list of secrets (`author_stamp.py:1654`), so today it does nothing there. No leak was looked for or seen |
| Real scripts over their own recorded screens, with planted app faults | 4 scripts, 44 breaks | §4 |
| The critic's splitting check, on patched copies | 383 cases, three versions | §6 |
| The pinned Appium client against a local server | 8 faults, 3 calls | §4 |

**One bias to note.** The lens pass opened the scratch probes, so its agreement with §4 is not independent. The defect-history agent found D0-a without being told.

### 10.5 Not checked

- What a real Appium server and device agent send back for each real fault, and how often each happens. Only the client side was tried.
- Whether a page source lists the rows under an alert.
- Anything on Android. The subjects workspace now holds an Android SDK folder; it was not examined.
- `bombadil-drivers` was read about, not run.
- The test suites of the app and the console were not re-run; the counts are as recorded. The helpers' selftests and `conformance.py` were run and pass.
- Most web findings came through a summarising reader; numbers from papers were read in the papers' text where the research agents say so.

## Sources

Antithesis: [how it works](https://antithesis.com/docs/introduction/how_antithesis_works/), [assertions](https://antithesis.com/docs/product/writing_tests/assertions/), [sometimes assertions](https://antithesis.com/docs/best_practices/sometimes_assertions/), [is it working](https://antithesis.com/docs/best_practices/is_antithesis_working/), [test composer](https://antithesis.com/docs/product/writing_tests/test_templates/test_composer_reference/), [mutation testing](https://antithesis.com/blog/2026/mutation-testing/), [prerequisites](https://antithesis.com/docs/faq/prerequisites/), [pricing](https://antithesis.com/pricing/), [Bombadil](https://github.com/antithesishq/bombadil), [bombadil-drivers](https://github.com/antithesishq/bombadil-drivers), [Hegel](https://antithesis.com/blog/2026/hegel/).
Independent: [Jepsen on TigerBeetle](https://jepsen.io/analyses/tigerbeetle-0.16.11), [TigerBeetle's reply](https://tigerbeetle.com/blog/2025-06-06-fuzzer-blind-spots-meet-jepsen/), [Jepsen on NATS](https://jepsen.io/analyses/nats-2.12.1).
Property-based testing: [PBT in practice, ICSE 2024](https://cis.upenn.edu/~bcpierce/papers/icse24-pbt-in-practice), [Hughes, how to specify it](https://research.chalmers.se/publication/517894/file/517894_Fulltext.pdf), [ShardStore, SOSP 2021](https://jamesbornholt.com/papers/shardstore-sosp21.pdf), [CCF](https://arxiv.org/pdf/2406.17455), [mutation study](https://api.crossref.org/works/10.1145%2F3764068), [agentic PBT](https://arxiv.org/html/2510.09907v1), [PBT-Bench](https://arxiv.org/html/2605.15229v3), [PROBE](https://aclanthology.org/2026.findings-acl.683.pdf), [Kiro](https://kiro.dev/docs/specs/correctness/), [Hypothesis](https://hypothesis.readthedocs.io/en/latest/reference/api.html), [fast-check](https://fast-check.dev/docs/advanced/model-based-testing/).
Fuzzing and phones: [Python in OSS-Fuzz](https://arxiv.org/html/2602.05312v1), [Atheris](https://github.com/google/atheris), [Jazzer.js](https://github.com/CodeIntelligenceTesting/jazzer.js), [Themis](https://tingsu.github.io/files/fse21-themis.pdf), [functional bugs study](https://xyiheng.github.io//files/ISSTA_2023.pdf), [THOR](https://cs.au.dk/~amoeller/papers/thor/paper.pdf), [MAEWU](https://people.ece.ubc.ca/amesbah/resources/papers/icsme21.pdf), [broken GUI tests](https://iris.polito.it/retrieve/handle/11583/3009409/976328), [locator replication](https://arxiv.org/html/2505.16424v1), [Kea](https://tingsu.github.io/files/ASE24-Kea.pdf), [Fastbot iOS](https://github.com/bytedance/Fastbot_iOS), [loud and quiet faults](https://arxiv.org/abs/2610.10062), [D-GARA](https://arxiv.org/html/2511.16590v1), [false fuzz crashes](https://arxiv.org/html/2510.02185v1).
