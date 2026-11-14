---
type: reference
title: 'Proposed retirement ledger — o1–o6 and the Java spine era (NOT IN FORCE)'
description: >-
  Status ledger for the reset proposed by ADR 0018 (Proposed, revision 3, gated
  on a spike). Lists what governs today, which artifact families would be
  retired or revised if ADR 0018 is accepted, what happens if it is rejected or
  lapses, and the material worth carrying forward under any outcome. Nothing
  listed here is retired.
tags: [sdd, retirement, mobile-test-automation, proposed]
---

# Proposed retirement ledger — `o1`–`o6` and the Java spine era

**Not in force.** [ADR 0018](../architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md) is **Proposed** (revision 3, 2026-11-14). It defers the choice of programme shape to a spike of eight experiments. [ADR 0019](../architecture/adrs/application/mobile-test-automation/0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md) and [ADR 0020](../architecture/adrs/application/mobile-test-automation/0020-use-appium-3-behind-a-narrow-device-driver-port.md) are **Proposed registered candidates** (for experiment E6 and the Appium arm of experiment E4 respectively) that build nothing and fall with ADR 0018. This ledger records what would change if ADR 0018 is accepted. It retires nothing by itself.

## 1. What governs today

| Artifact | Status of record |
|---|---|
| Spine spec, `docs/sdd/specs/mobile-test-automation-spine.spec.md` | Signed off |
| Spine plan and ASH-Capture spec and plan | Approved |
| ADRs 0001–0010 and 0012–0015 | Accepted |
| ADRs 0011, 0016, 0017 and the Java o7 interpreter spec | Proposed / draft |
| ADR 0018 | Proposed, gated on the spike (revision 3) |
| ADRs 0019 and 0020 | Proposed registered candidates (E6; the Appium arm of E4). Not evidence; build nothing; fall with ADR 0018 |
| Python draft spec, [`specs/o7-python-vision-pipeline.spec.md`](specs/o7-python-vision-pipeline.spec.md) | Draft, on hold. It describes shape D of ADR 0018 |

ADR 0018 sets an interim hold on implementation work that takes effect only once the owner authorises the spike. Before that, and during it, ask the owner before starting implementation work on any of these designs. The reviews that led here are [`docs/research/mobile-test-automation-critical-review.md`](../research/mobile-test-automation-critical-review.md), [`docs/research/mobile-test-automation-adr-0018-review.md`](../research/mobile-test-automation-adr-0018-review.md) (revision 1) and [`docs/research/mobile-test-automation-adr-0018-0019-0020-review.md`](../research/mobile-test-automation-adr-0018-0019-0020-review.md) (the three-ADR review that drove revision 3).

**Line citations.** Pointer notes added on 2026-11-13 put two lines at the top of nine older files (three specs, two plans, the six-way comparison, and ADRs 0011, 0016 and 0017 below their Status heading). Citations into those files written before that date read two lines low. Citations in the adversarial review and in this ledger use the current numbering. If the notes are removed, the offset reverses.

## 2. What would change if ADR 0018 is accepted

The disposition depends on the programme shape the spike selects (A adopt a runner, B thin Python interpreter, C stay on Perfecto, D shape B plus staged parts). ADR 0018's Consequences table decides it per ADR.

| Artifact family | Files | Proposed disposition |
|---|---|---|
| Option evaluations `O1`–`O6` | `docs/research/mobile-test-automation-poc-arb-comparison.md`, `docs/research/mobile-test-automation-poc-brainstorm.md`, `docs/mobile-test-automation-six-way-comparison.html` | Historical provenance. ADR 0018 scores its options afresh. The six-way matrix is kept as evidence: it placed the Maestro option within two points of its winner. |
| Java shared spine (`o1`) | `docs/sdd/specs/mobile-test-automation-spine.spec.md`, `docs/sdd/plans/mobile-test-automation-spine.{plan,tasks,AGENTS,binding}.*`, `docs/sdd/plans/spine-repo/*` | Retired under shapes A, B and D. Under shape C the spine service is not built, and what remains of this family is revised at the gate. |
| Java `ASH-Capture` subsystem | `docs/sdd/specs/mobile-test-automation-ash-capture.spec.md`, `docs/sdd/plans/mobile-test-automation-ash-capture.{plan,tasks}.md` | Retired under shapes A to D. |
| Java `o7` interpreter spec, ADRs 0016 and 0017 | `docs/sdd/specs/mobile-test-automation-o7-interpreter.spec.md` and the two ADR files | Stay Proposed and are marked "not pursued". The ADR rules have no Withdrawn status. |
| ADR 0011 | The evidence-store ADR | Follows ADR 0012: stays open if audit requires tamper-evident lineage, otherwise marked "not pursued". |
| Accepted ADRs 0001–0010, 0012–0015 | `docs/architecture/adrs/application/mobile-test-automation/0001*`..`0015*` | Superseded or carried forward one by one, per ADR 0018's Consequences table. |
| July 2026 diagram set and mocks | `docs/mobile-test-automation-diagrams/*`, `docs/architecture/presentations/mobile-test-automation/*`, `docs/research/mocks/{o1-spine,o7-spine}/*` | Frozen as historical. |

## 3. If ADR 0018 is rejected or lapses

ADR 0018 revision 3 splits the lapse rule into two owner-set dates (register entry 10): a **gate 1 date** (the review computes 2026-12-11, twenty working days from 2026-11-16) by which gate 1 must be recorded, and a **day 0 date** by which day 0 must be reached once gate 1 is recorded. ADR 0018 lapses if either is missed. On rejection or lapse:

- the status in section 1 governs, and ADR 0018 stays Proposed with a dated "not pursued" note;
- ADRs 0019 and 0020 are marked "not pursued" alongside ADR 0018 (any surviving part of ADR 0019 — the frame-diff settle primitive — moves to the shape-B replay spec);
- the Python draft spec is closed as not pursued;
- the pointer notes (the nine files above and the spine-repo `README.md`) and the "reset is proposed" paragraph in the root `AGENTS.md` are removed.

Raw spike evidence is **not** deleted on acceptance of ADR 0018 alone: ADRs 0019 and 0020 are decided after it on the same evidence, so the results, measurements and authored tests are kept until all three ADRs have each been accepted, rejected or marked not pursued (ADR 0018 Status; review finding K5).

## 4. Carry forward under any outcome

These are independent of language and device platform. Do not lose them in a reset.

| Material | Where |
|---|---|
| The gated top-3 characteristics: reproducibility, security and privacy, verifiability | `docs/architecture/worksheets/mobile-test-automation/characteristics-worksheet.md` section 7 |
| Stakeholder facts behind earlier risk acceptances (incumbent vendor, mock data only, internal network, in-bank model hosting) | `docs/architecture/risk/mobile-test-automation/risk-report.md:774-777` |
| The wrong-repair risk register: silent wrong repair, non-reproducible verdict, un-audited change, injection, repair masking a real regression, over-trust of the UI tree, memory poisoning, stable false green | `docs/research/mobile-test-automation-poc-brainstorm.md:526-535` |
| The fixed failure taxonomy, including data-precondition and timing classes | `docs/sdd/specs/mobile-test-automation-o7-interpreter.spec.md:127` |
| The week-0 access track: device pool, vault and model-gateway credentials | `docs/sdd/plans/mobile-test-automation-ash-capture.plan.md:207` |
| Screening of untrusted content and credential isolation | ADRs 0009 and 0013 |
| Strengths of the Python draft that the adversarial review said to keep: per-platform locators, the wider step vocabulary, synchronisation rules, the live uniqueness probe, the binary gate, repair by pull request | `docs/research/mobile-test-automation-adr-0018-review.md` section 2 |
| The open demand-side questions: suite size, eligible share, who signs off a release | ADR 0018, owner inputs Q1, Q2 and Q4–Q8 |
