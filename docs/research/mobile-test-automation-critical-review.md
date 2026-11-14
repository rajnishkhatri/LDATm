---
type: analysis
title: Mobile test automation pipeline — critical review (2026-11-13)
description: >-
  Blunt assessment of the LLM-driven mobile test automation pipeline design as
  it stood on 2026-11-13: current state, the design in plain English, verified
  holes in the design, roadmap and reasoning, and a comparison with late-2026
  state of the art for native mobile test automation.
tags: [mobile-test-automation, o7, spine, review, state-of-the-art]
date: 2026-11-13
status: review — not a decision record
---

# Mobile Test Automation Pipeline: state, design, and what is wrong with it

**Date:** 2026-11-13
**Scope:** every `mobile-test-automation*` artifact in this workspace (research,
ADRs 0001–0017, specs, plans, risk report, worksheets, diagrams, mocks), plus
external research on native mobile test automation as of November 2026.
**Published page:** <https://claude.ai/artifact/JsbRPBh6NKs1aCnZsFCCz6> (private to the owner)

## 1. Verdict

**This is a carefully argued design for an auditable test runner, wrapped around
an idea nobody has tested.**

After 110 days there are about 18,600 lines of design documents and zero lines
of pipeline code. No real manual test has been ingested. No device session has
been opened. No LLM has converted a single test step. Every sample artifact in
the repository is hand-written.

The only work that is specified and task-planned in detail, the weeks 0 to 3
"spine", contains no LLM by design. The part that carries the whole business
case, an LLM turning a vague manual step into a working step on a real device,
has no spec, no task, and no measurement.

The central architectural call is sound and matches where the field landed: let
the LLM author, replay deterministically, fail loudly. It is also not new.
Existing tools already do most of it, and the design as written cannot run its
own reference test on a real banking app.

Three findings matter more than the rest.

1. **The core bet is unmeasured.** Conversion yield on real legacy tests is the
   only number that decides whether this project should exist. The first
   measurement was scheduled for weeks 8 to 14 and none of the planned spikes
   measures it.
2. **The runner cannot execute a real banking flow yet.** It has no model for
   test data, app install and reset, login and step-up authentication,
   conditional steps, or waiting. The reference test sends real money each time
   it runs.
3. **The decision trail does not hold up.** The scoring matrix that picked the
   direction has wrong arithmetic in every copy, the currently proposed design
   was never scored against its rivals, and the direction flipped three times in
   ten days without one experiment.

## 2. Current state

The workspace is a design repository. The code is meant to live in a separate
repository that does not exist yet.

| Piece | Status | What it means |
|---|---|---|
| Weeks 0–3 "spine" (ingestion, screening, evidence store, replay plumbing) | Signed off | Spec, plan and a 43-task board are approved. No task has started. Implementation is deferred until a toolchain is installed. |
| Screen discovery ("ASH capture": an LLM proposes taps, a deterministic executor explores the app) | Spec and plan approved | About 50 task rows, none started. Depends on spine modules that are not built. |
| "O7" interpreter (run the committed JSON test directly, no generated Java) | Proposed | ADR 0016 and ADR 0017 are Proposed. The spec is a draft awaiting sign-off. No plan or tasks. |
| "O1" code generation (LLM writes Appium Java, engineer reviews) | Baseline, still live | The approved parent design. `docs/mobile-test-automation-diagrams/` still draws this one. |
| LLM conversion of manual tests (the weeks 3–8 work) | No spec | Referred to throughout. Never specified, planned or tasked. |
| Evidence object storage (ADR 0011) | Proposed | Blocked on a platform probe that has not run. Accepted ADRs 0012 and 0014 depend on it. |
| Risk report | Open | Gate open since 2026-07-27. 19 of 35 matrix cells are scored. |
| Pipeline code, device runs, real manual tests in hand | None | No repository scaffolded. The 10–20 real workbooks requested in week 0 have no recorded arrival. |

| Measure | Value |
|---|---|
| Kickoff | 2026-07-26 |
| Last substantive design edit | 2026-08-10 |
| Days with no mobile-test-automation change | about 94 |
| Where the original 22-week roadmap says the project should be | Past week 14: 50–100 certified conversions and a first-replay pass rate of at least 60% |
| Architecture decision records | 17 (14 accepted, 3 proposed) |
| Planned tasks that convert or generate a test | 0 of about 90 |

**The recorded blocker is small.** The task board defers implementation until
JDK 21, Maven 3.9.16 or later, and a running Docker daemon are available. On
2026-11-13 this machine had JDK 11, Maven 3.9.10, and Docker installed with the
daemon stopped. That is an afternoon of setup, and it has held the project for
three months.

Evidence: `docs/sdd/plans/mobile-test-automation-spine.tasks.md:508`,
`docs/sdd/plans/spine-repo/README.md`,
`docs/architecture/risk/mobile-test-automation/risk-report.md`, git log (no
mobile-test-automation commit after 2026-08-11).

## 3. The design in plain English

Think of each test as a road trip. A manual test is a vague note: "log in, send
$25 to Alex, check it worked". The pipeline splits the job into **making the
map** and **driving the map**.

An LLM is allowed to help make the map. It is never allowed to drive. Once the
map is finished it is sealed with a fingerprint, and a plain program follows it
turn by turn on a real phone. If a landmark is missing, the trip fails. Nothing
improvises.

### Making the map (LLM may help)

| # | Step | Who | What happens |
|---|---|---|---|
| 1 | Ingest | Program | Pull the manual test from Excel or ALM Octane. Clean it, fingerprint it, screen it for secrets and injected instructions. |
| 2 | Interpret | Program first, LLM fallback | Turn each sentence into a step in a JSON format called `TestCaseIR`. A step is one of seven actions: tap, type, swipe, wait, assert, launch, navigate. Anything unclear gets an ambiguity flag. |
| 3 | Learn the screens | Human, or LLM proposes and program decides | Capture what each app screen contains. Either a person dumps the screen, or a crawler explores: the LLM suggests up to three next taps and a deterministic executor picks and performs one. |
| 4 | Find the buttons | Program first, LLM fallback | For every step, record how to find the element on screen. Accessibility identifiers are preferred. XPath is the last resort. |
| 5 | Check the map | Program | Seven checks with no device: valid format, only allowed actions, every wait bounded, every locator on file, no passwords in the text, no open ambiguity, and a dry run against the captured screens. |

### Driving the map (no LLM, ever)

| # | Step | Who | What happens |
|---|---|---|---|
| 6 | Seal | Service account | Commit the JSON. Its hash becomes the audit pin: this exact file is what ran. |
| 7 | Replay | Program | A hand-written Java interpreter walks the steps over Appium on a real Perfecto phone. Locators are tried in the committed order. A miss is a red build. No healing. |
| 8 | Classify | Program | Fixed rules sort a failure into seven classes, such as locator not found, timeout, app crash, or infrastructure. Infrastructure failures are re-queued, never blamed on the test. |
| 9 | Certify | Named human | A person signs the result after the run. An LLM "fidelity judge" may advise. It cannot certify. |
| 10 | Keep the evidence | Program | Every step writes to an append-only, hash-chained record. Auditors get an export and never touch the live system. |

Steps 1 to 5 can change the test. Steps 6 to 10 can only run it and record what
happened.

**Two versions of this design are live at once.** The approved baseline, O1, has
the LLM write Appium Java code that an engineer reviews before commit. The
proposed replacement, O7, deletes the generated Java and the engineer review,
and runs the JSON directly. This review mostly assesses O7, because that is
where the design was heading when work stopped.

**What "phase 1" means.** In the first phase there is no pipeline making LLM
calls. A person drives GitHub Copilot in the IDE with versioned prompt files and
commits the result. Phase 2 would replace that person with code calling the
bank's internal LLM gateway.

## 4. How the design got here

The direction changed several times in two weeks. Each change was requested by
the owner and argued on paper. None followed an experiment.

| When | What changed |
|---|---|
| 07-26 | **Original brainstorm.** Eight LLM agents generate Appium Java. Self-healing locators. Replay consumes only committed code. A 22-week roadmap to autonomous conversion. |
| 07-26 to 07-28 | **Architecture corpus.** Thirteen decision records, the component model, the style decision, most of a 901-line risk report and the diagram set are produced in about two days. |
| 07-29 | **Proof-of-concept brainstorm.** The owner asks for a runtime interpreter instead of committed scripts. The document's own audit rejects that, and then carries both the rejection and the override. Six options are scored. Production stays code-based "as a non-negotiable boundary". |
| 07-31 to 08-01 | **Screen-discovery crawler added.** ADR 0014 is accepted. A revised comparison re-scores only the home option, from 73 to 88, on the assumption that the unbuilt crawler works. |
| 08-05 | **Code generation deleted.** The brainstorm, ADR 0016, the clarify pass and the owner approval for O7 all carry the same date. The "non-negotiable" boundary is overturned. |
| 08-09 to 08-10 | **Last edits.** The Perfecto vendor questions are parked. The spine task board is approved and immediately deferred. |

Evidence: `docs/research/mobile-test-automation-poc-brainstorm.md:28,43,67`,
`docs/research/mobile-test-automation-interpreter-spine-brainstorm.md:21,88`,
`docs/mobile-test-automation-six-way-comparison.html:302,495`.

## 5. Holes in the design, roadmap and reasoning

Each claim below was checked against the files by an independent reviewer told
to refute it. None was refuted. Where a claim was only partly right, the
corrected version is what appears here. Severity: **Fatal** blocks the design
from working or being funded; **Major** must be fixed before it can work;
**Minor** is a rigor defect.

### A. The core bet has never been tested

**A1 (Fatal) — Nobody knows how often the LLM gets a step right.**
Every threshold in the documents is a target with no baseline: 90% first-run
pass, 60% first-replay pass, 85% locator survival, 95% semantic fidelity, a
judge that is right 90% of the time. The original brainstorm sets 90% as the
certification bar and 60% as its own roadmap gate, with a fallback trigger at
40%. The three pending measurement items do not measure conversion at all.
Published results for clean, pre-selected Android cases with a live device loop
sit between 72% and 90% per test case. One of those falls from 90% to 50%
without its retrieval corpus. Nothing published covers legacy enterprise manual
tests on native iOS.
Evidence: `docs/research/mobile-test-automation-brainstorm.md:479-482,533,556`,
`docs/sdd/plans/mobile-test-automation-spine.tasks.md:556`.

**A2 (Fatal) — The only scheduled milestone proves plumbing.**
The week 3 gate is one hand-written Appium test running once on one phone, plus
ingestion of real workbooks. Across about 90 planned tasks, none converts or
generates an automated test. The one planned LLM call proposes navigation taps
for the crawler.
Evidence: `docs/sdd/specs/mobile-test-automation-spine.spec.md:49-51,329-339`.

**A3 (Fatal) — There is no demand side.**
No document says how many manual tests exist, how many apps are in scope, what
manual execution costs today, or how big the team is. The single cost model
assumes a placeholder suite of 100 tests. There is no triage step that decides
which manual tests deserve automation and which should be retired or stay
manual. Platform guidance says to keep real-device end-to-end tests to critical
journeys, so a one-for-one conversion is the wrong default.
Evidence: `docs/research/mobile-test-automation-poc-brainstorm.md:495-518`,
`docs/architecture/worksheets/mobile-test-automation/style-decision.md:84-85`.

**A4 (Major) — Stale or wrong manual tests pass every control.**
Ambiguity is flagged. Staleness is not. A clear step that describes a flow the
app no longer has sails through ingestion, interpretation and the gate. Nobody
resolves the flags either: the O7 spec requires them cleared before commit,
removes the human review before commit, and names no owner. Three documents give
three different answers.
Evidence: `docs/sdd/specs/mobile-test-automation-o7-interpreter.spec.md:36,97`.

### B. It cannot run a real banking test as written

**B1 (Fatal) — The reference test moves money and nothing manages the account.**
The O7 sample sends $25 by Zelle from one shared user to one fixed recipient.
Every repeat run, every platform variant and every infrastructure retry after
the Send tap sends it again. Nothing seeds a balance, checks a daily limit,
handles a duplicate-payment prompt or restores state. "Data precondition" exists
only as a failure label, and no Appium exception says "insufficient funds".
Evidence: `docs/research/mocks/o7-spine/TestCaseIR.json:7-12,51-57`.

**B2 (Fatal) — Nothing installs, resets or launches the app.**
The O7 test begins by tapping the username field. The earlier format had a
preconditions field; the O7 sample drops it. The generated Java in O1 inherited
app lifecycle from a base test class. O7 deleted that class and replaced it with
nothing. On a shared device pool the second run can land in the first run's
logged-in session, and a fresh install lands on onboarding screens.
Evidence: `docs/research/mocks/o7-spine/TestCaseIR.json`,
`docs/research/mocks/o1-spine/TestCaseIR.json`.

**B3 (Fatal) — No path through real login.**
One-time passcodes, device binding, step-up prompts and biometrics appear in no
risk register and no test step. The crawler's own safety rules forbid typing
into OTP or PIN fields and reject stored biometric credentials. Replay logs in
through the UI on whichever pool phone it gets, which a bank app normally treats
as a new device. Perfecto's biometric injection needs a specially instrumented
app build, and the design has a standing rule against asking the app team for
anything.
Evidence: `docs/architecture/adrs/application/mobile-test-automation/0014-*.md:556-561`,
`docs/research/o1-pipeline-walkthrough.md:525,731`.

**B4 (Major) — Seven actions are not enough.**
The step vocabulary has no "if this popup appears, dismiss it", no scroll until
visible, no check that something is absent, no way to read a value and compare
it later, no permission dialogs, no web view switch, no back button and no long
press. The leading open-source tool documents 48 commands. ADR 0017 calls the
closed set "anti-extensibility by design", so every gap becomes a governance
event. The original brainstorm had a control-flow field and visual assertion
types. They vanish from later documents with no recorded decision.
Evidence: `docs/sdd/specs/mobile-test-automation-o7-interpreter.spec.md:81,92`,
`docs/architecture/adrs/application/mobile-test-automation/0017-*.md:194`.

**B5 (Major) — The waiting model cannot be built as specified.**
Steps declare "wait for idle" and a flat budget of about seven seconds. The
sample code calls a wait-for-idle command that Appium does not have. Idle is an
implicit driver setting, not a signal that the app is ready, and Google's own
documentation says relying on it produces non-deterministic tests. A banking app
with spinners either never looks idle or overruns the budget, and with healing
barred that is a red build.
Evidence: `docs/research/o7-pipeline-walkthrough.md:327,351`.

**B6 (Major) — Failures will be misclassified.**
On a real phone "element not found" is what a renamed button, a slow backend, an
expired session, a keyboard covering the button, a save-password sheet and a
what's-new screen all look like. The interpreter classifies from the exception
and stops. Environment noise becomes fake locator drift and pollutes the
statistics the design depends on.

**B7 (Major) — One test, two platforms, one locator list.**
A test declares both iOS and Android but each step has a single locator list.
The sample mixes in an iOS-only XPath. None of the three specs, 17 decision
records or the risk report mentions how one test runs on both platforms.
Evidence: `docs/research/mocks/o7-spine/TestCaseIR.json:13,46`.

**B8 (Major) — Locator supply rests on things the project does not have.**
Ten of eleven sample locators are clean accessibility identifiers from an object
repository at 0.91 to 0.98 confidence. Whether such a repository exists was an
open question on day one and still is. The spec makes programmatic Perfecto
Object Spy capture mandatory. Perfecto's own MCP server lists Object Spy as
unsupported, and the research found no API for it. One sample identifier embeds
the recipient's name, so the test cannot be pointed at another account.
Evidence: `docs/research/mobile-test-automation-brainstorm.md:582`,
`docs/research/mocks/o7-spine/LocatorCandidate.manifest.json`.

**B9 (Major) — No healing plus no reuse multiplies maintenance.**
Login is written out as four literal steps inside every test, and the file hash
is the audit pin. A renamed login button means a new version, a new gate run, a
new commit, a new device run and a new human sign-off for every test that logs
in. Page objects in the Java design made that one edit. The documents' own
assumption is that 20 to 30 of every 100 tests drift at each monthly release.
There is also no way to run certified tests as a suite: no tags, schedule,
shared setup, parallel allocation or combined report.
Evidence: `docs/research/mobile-test-automation-poc-brainstorm.md:499`.

**B10 (Major) — The crawler has no rule for what it may tap.**
Deep links and typed input are deny-by-default. Taps are not covered, and the
task board builds only a deep-link validator and a type validator. One tap in a
logged-in banking app can lock a card or delete a payee. By its own rules the
crawler also cannot reach the screens that money-movement tests need, so those
fall back to a person performing the whole flow by hand on each platform.
Evidence: `docs/sdd/plans/mobile-test-automation-ash-capture.tasks.md:104,107`.

**B11 (Major) — By its own rules an O7 run cannot produce a verdict.**
Every run must attest that Perfecto's cloud AI is switched off. Perfecto offers
no switch and nothing to attest, so the value is "unknown" and the run is
quarantined. The vendor question that would unblock it was marked the
longest-lead item and parked the same day. The mock report showing a pass
carries a warning that it cannot be produced today.
Evidence: `docs/research/mocks/o7-spine/README.md:54-61`,
`docs/architecture/adrs/application/mobile-test-automation/0016-*.md:461-465`.

### C. The decision trail does not hold up

**C1 (Fatal) — The scoring matrix has wrong arithmetic in all four copies.**
The documents state the formula and the weights. Applying them gives different
totals from the ones published. The claimed four-way tie within two points is
false, and the error is not uniform: the interpreter-style options are
understated by five to six points.

| Option | Published | Recomputed |
|---|---|---|
| O1 committed code (the home option) | 73 | 74.2 |
| O2 pure runtime interpreter | 50 | 56.0 |
| O3 hybrid interpreter | 74 | 80.0 |
| O4 Perfecto scriptless | 62 | 65.0 |
| O5 Maestro | 73 | 74.0 |
| O6 generate and filter | 75 | 80.2 |

The rank order survives. The narrative built on a near-tie does not. In the
six-way HTML Rev 2, O1's 88 is correct (87.8), but the five rival totals were
carried over uncorrected, so O1's published 13-point lead is really about 7.6.
Evidence: `docs/research/mobile-test-automation-poc-brainstorm.md:353-363,407-423`,
`docs/research/mobile-test-automation-poc-arb-comparison.md:48-63`,
`docs/mobile-test-automation-six-way-comparison.html:313-339`.

**C2 (Major) — The proposed design was never scored against its rivals.**
O7 has no column in any numeric matrix. It is rated only qualitatively inside
its own decision record, against a different set of alternatives. Two of that
record's criteria restate the decision: "no generated Java" and "removes the
review tax". A later revision re-scored only the home option, on an unbuilt
capability, and left every rival frozen. The markdown and HTML versions of the
comparison now disagree on the winner.
Evidence: `docs/architecture/adrs/application/mobile-test-automation/0016-*.md:130-140`,
`docs/mobile-test-automation-six-way-comparison.html:325-339`.

**C3 (Major) — Removing the human review rests on a mis-read precedent.**
ADR 0016 says five times that ADR 0013 "already recorded" that reviewing each
script was never the security control. ADR 0013 calls that review "genuinely
effective" and rejects it only because it is slow. Separately, ADR 0014 dropped
review of the crawler's output partly because engineer-reviewed Java remained as
the audit pin. ADR 0016 then deletes that Java and that review, and never
mentions ADR 0014. Each control was removed on the assumption that the other
still stood.
Evidence: ADR 0013:74-76,178-179; ADR 0014:438-441,482-484; ADR 0016:62-65,117-121.

**C4 (Major) — "Correct" was quietly redefined as "well-formed".**
The seven gate checks are lint. The dry run resolves locators against the same
captures they were derived from. None can tell whether the test checks what the
manual case meant. The O7 brainstorm says so in plain words: a right locator
with the wrong intent "ships silently". The original design had a human checking
semantic fidelity. In O7 that person arrives only after the run, and for
familiar test shapes only reads a sample.

**C5 (Major) — "Determinism" is claimed beyond what phones can deliver.**
The first worksheet retired "determinism" as a false promise and replaced it
with reproducibility measured over three to five runs. O7 brings determinism
back as the product requirement while keeping the run count at one. Explainers
promise "same result every time". The decision record admits Perfecto pins only
major and minor versions and upgrades drivers on its own schedule. The signed
spine spec still demands pinned driver versions.
Evidence: `docs/architecture/worksheets/mobile-test-automation/characteristics-worksheet.md:108-118`,
`docs/research/mobile-test-automation-interpreter-spine-brainstorm.md:61`.

**C6 (Major) — The root evidence is not in the repository.**
The file cited as the source of the acceptance bar, `blueprint-revision-v2.md`,
is referenced 54 times and does not exist in the workspace. Neither do
`agent-appium-test-pipeline.md` and `architecture-diagrams.md`, which supply
every drift and self-healing statistic behind the cost case. A checked box on
the task board says all were "verified present". Several cited arXiv papers are
dated within weeks of the documents citing them and cannot be checked from here.

**C7 (Minor) — An argument "by arithmetic" that is not arithmetic.**
The O7 brainstorm says a 61% agent drops to about 25% over eight runs and a 90%
agent to about 57%, and calls it a mathematical argument. Compounding gives 1.9%
and 43%. The figures look like benchmark results presented as a law. The
direction of the conclusion is fine. The rigor is not.
Evidence: `docs/research/mobile-test-automation-interpreter-spine-brainstorm.md:65`.

**C8 (Minor) — The documents have drifted apart.**
The diagram set shows 16 components including code generation and locator
repair, with no crawler, no interpreter and no gate. The architecture index says
"ten accepted" and stops at ADR 0013. ADR 0015's filename says "defer" although
the owner overrode it a day later and ratified the LLM normaliser without the
measurement the ADR required. The signed spine spec still says "never ratify".
`docs/sdd/plans/spine-repo/README.md` says the board awaits TASKS-OK, which the
board records as granted on 2026-08-10. Explainers describe O7 in the present
tense as if it runs.

### D. Process, roadmap and economics

**D1 (Fatal) — The rigor is pointed at the wrong risks.**
The risk process scored a gateway version string and an unchosen storage product
at the maximum of 9. It never scored login with one-time passcodes, web views,
missing accessibility identifiers, the team's Appium skills, stale manual tests,
or who owns broken tests after cutover. The corpus carries 44 mitigations, 11
carry-forward rules and 12 fitness functions, plus hash-chained lineage with
crypto-shredding, to protect runs that the documents say use only mock data.
Evidence: `docs/architecture/risk/mobile-test-automation/risk-report.md`.

**D2 (Major) — Validation is self-referential.**
Words like verified, validated, confirmed and pass mostly mean that an AI agent
found matching text in another AI-written document. The risk report's five
"participants" are lenses of the same model, which it admits amount to few real
votes. The diagram audit passes "no invented facts" because a linter matched
labels to the author's own input. None of these checks touches a device, a
vendor, a real test case or a second person.

**D3 (Major) — Every role resolves to one person.**
ADR 0010 makes the architecture owner the security owner and makes security
review non-blocking. ADR 0017 then asks for a security owner's approval, and
three documents count it as a second signature. It is the same signature. The
plan assumes three parallel work streams, a delivery manager, QA engineers and a
named interpreter maintainer. None is identified.
Evidence: ADR 0010:127-135; ADR 0017:317-322.

**D4 (Major) — The process is the main schedule risk.**
The spine spec was signed or re-signed at least five times in its first two
weeks. The task board took seven amendments before the first task, most of them
about scaffolding a Maven project. A rule requiring red-to-green evidence per
task turned a missing JDK into an open-ended hold. The roadmap has no stop-loss:
no ceiling on time, spend or hours per conversion at which the project falls
back to hand-written tests or a vendor tool.

**D5 (Major) — The cost case is maintenance-only and built on placeholders.**
The one cost table omits build cost, conversion labour, device minutes and
licences. Device time is named as the dominant cost and was then demoted out of
the driving characteristics, with no budget anywhere. There is no comparison
with simply hiring Appium engineers. The phase 1 target of two engineer-hours
per converted test, across four to six human touches, is the only per-test
figure. The roadmap also undercuts itself: phase 2 may not start until 50 to 100
tests are certified by hand. If the suite is around 100 tests, phase 1 has
already converted everything. If it is thousands, phase 1 at five a week takes
years.

## 6. What the design gets right

- **The LLM never decides pass or fail.** This holds across every generation of
  the design, and the research supports it: LLM judges misclassify 9% to 24% of
  mobile runs in published tests.
- **Authoring with a model, replaying without one.** This is where careful tools
  ended up in 2026. It also gives zero model cost per run.
- **Fail loud, no silent repair.** At least one vendor now documents that
  automatic re-authoring can make a real defect pass, and advises switching
  repair off for release gates and evidence-producing suites.
- **Infrastructure failures are separated from test failures**, re-queued with a
  cap, and each run records the device and versions the session actually
  reported.
- **The crawler's model never holds the device or the credentials.** A separate
  process proposes; a deterministic executor decides.
- **One interpreter absorbs platform breaks in one place.** The Appium Java
  client's October 2026 release removed touch actions and changed the driver
  class. Hundreds of generated test classes would each need migrating. An
  interpreter changes once.
- **Candour in places.** The cost table is labelled as unmeasured. ADR 0016
  admits its attestation gap. The mock that shows a pass says it cannot be
  produced. The week 0 list of access requests is the most useful page in the
  corpus.

## 7. Compared with the state of the art, late 2026

External facts were gathered from vendor documentation, package registries and
papers on 2026-11-13, then re-checked by a second reviewer who re-opened the
sources.

| Dimension | Position | Why |
|---|---|---|
| LLM at authoring, deterministic replay | Level | The mainstream-correct call, and not novel. [Trailblaze](https://block.github.io/trailblaze/) records steps and replays them with no model and fail-loud by default. [Maestro's MCP server](https://maestro.dev/mcp) has a coding agent write plain YAML that then runs with no model. |
| No runtime healing | Ahead | Stricter than most commercial tools, which repair at run time by default. [BrowserStack's documentation](https://www.browserstack.com/docs/app-automate/appium/self-healing) says its healer can substitute a similar element when one is meant to be absent. |
| Evidence and audit trail | Ahead on paper | No vendor page reviewed documents hash-pinned run evidence plus a pinned runner version plus human certification. No rule found requires it either. Nothing is built. |
| Keeping models off the execution path | Ahead | Every AI feature on Perfecto calls a vendor-hosted model at run time, with a cap of 30 actions and 3 minutes per command, and [documentation that says the model can make mistakes](https://help.perfecto.io/perfecto-help/content/perfecto/ide/sm-ai-command-best-practices.htm). |
| Appium version | Behind | The design targets Appium 2 and holds a standing rule against committing to Appium 3 until Perfecto answers. [Perfecto's documentation](https://help.perfecto.io/perfecto-help/content/perfecto/automation-testing/appium-2-server-upgrade.htm) now says Appium 3.6.0 becomes the default on 2026-11-15 and iOS 27 on real devices requires it. Appium 3 has been out [since August 2025](https://appium.io/docs/en/3.0/blog/2025/08/07/-appium-3/). Appium 2 has had no release since June 2025. |
| Authoring loop | Behind | The field authors with an agent holding a live device session: run the step, observe, then freeze. The design resolves locators from static screen dumps. The [official Appium MCP server](https://github.com/appium/appium-mcp) already offers page source, ranked locator generation and Java/TestNG generation, and [Copilot in JetBrains supports agent mode and MCP](https://docs.github.com/en/copilot/reference/copilot-feature-matrix?tool=jetbrains). |
| Step vocabulary | Behind | Seven actions against 48 documented commands in [Maestro](https://github.com/mobile-dev-inc/maestro), including conditionals, scroll until visible, sub-flows, state reset and permissions. |
| Waiting and synchronisation | Behind | Unspecified. Maestro ships settle detection and polling lookups. One industrial study measured [fixed waits consuming 42% of interaction time](https://arxiv.org/abs/2610.32482). There is no maintained Appium 3 wait plugin to borrow. |
| Repair after a failure | Behind | The governed pattern is fail loud, then have an offline agent propose a reviewable change from the trace. The design has a red build and a manual fix. An offline step that proposes an edit for human approval fits the no-model-at-runtime rule and is missing. |
| Build versus reuse | Behind | Never argued for the runner. A third-party runner executes Maestro YAML over a plain Appium endpoint and is documented on four device clouds, though not Perfecto. Perfecto's own Java framework already absorbed the Appium 3 changes and pins [Java client 10.1.1](https://repo1.maven.org/maven2/io/perfecto/quantum/3.3.0/quantum-3.3.0.pom). One industrial study found a custom harness cost [about 0.4 of an engineer more](https://arxiv.org/abs/2610.33636) than adopting a general one. |
| Importing manual tests from ALM Octane | Level | No product reviewed imports Octane or ALM manual cases into native mobile automation. OpenText converts manual tests to its own codeless format and [warns the AI may add unrelated steps](https://admhelp.microfocus.com/veft-design/en/latest/Help_Center/Content/Design/automate-manual-tests.htm), with web as the documented target. This stage is work nobody sells. It is also equally unproven. |
| Triage before conversion | Behind | Vendors that convert manual tests all leave "manual step" placeholders and require review. The design has no stay-manual or retire outcome. |
| Measured results | Behind | Competitor numbers are mostly self-reported, but they are numbers. The design has none. |

### Facts that change the design's assumptions

- **One parked vendor question has answered itself.** "Does Perfecto support
  Appium 3 on real devices" is now yes, at 3.6.0. Perfecto publishes no driver
  versions for that image, so "version pinned" must mean recording what each
  session reports.
- **The other parked question still needs a letter.** Perfecto documents no
  healing for coded Appium sessions. That is absence of documentation, not a
  guarantee.
- **The Perfecto commands in the original brainstorm are being superseded.** A
  unified [AI Command](https://help.perfecto.io/perfecto-help/content/perfecto/sm-commands-and-checkpoints/command-ai-command.htm)
  replaces the separate validation and user-action commands. Form fill and text
  extraction work only in web sessions.
- **Maestro still cannot drive physical iPhones itself.** Rejecting its own
  runner for a real-device shop was right. Rejecting the YAML format outright
  was decided without testing the third-party runner on Perfecto.
- **The strongest counter-example runs a model on every step.**
  [Uber reports](https://arxiv.org/abs/2607.28750) 1,013 natural-language tests
  gating commits at about 92% pass rate on both platforms, with a projected
  model bill near $200,000 a year and no published false-pass rate. The case for
  a model-free runtime should now answer this by name.
- **Replay with model fallback is the research direction.** One 2026 study
  replays [82% to 88% of actions with no model call](https://arxiv.org/abs/2610.31712)
  at a cost of one to four points of success. On physical Android phones,
  [half of successful agent runs contain a deviation or loop](https://arxiv.org/abs/2610.19900).
- **Governance has moved.** The research found a 2026 Federal Reserve letter,
  SR 26-2, placing generative AI outside model-risk scope while leaving controls
  to the bank. A rule-based interpreter is not a "model" under it. No source
  found requires hash-chained test evidence. Ask internal audit before building
  it.

## 8. What I would do

1. **Stop writing design documents.** Freeze the corpus. Install JDK 21 and
   start Docker.
2. **Run a two-week spike on real inputs.** Take 20 real manual tests for one
   app. Convert them by hand-driving Copilot or the Appium MCP server against a
   live Perfecto session on Appium 3.6.0. Report the funnel by stage, split by
   platform: parsed, locators resolved, runs three times in a row, approved by a
   human, and human minutes per test.
3. **Count before converting.** Get the suite size and triage a sample into
   automate, keep manual, and retire.
4. **Settle the runner with a one-week bake-off.** Try an existing replayer and
   the vendor's Java framework on Perfecto before hand-writing an interpreter.
   Keep the JSON format only if it can express what those can.
5. **Close the feasibility gaps first.** Test accounts and data reset, app
   install and launch, a login path the bank's security team accepts,
   conditional steps, and a real waiting algorithm. These decide whether any
   test runs twice.
6. **Add a stop-loss.** Name the yield, cost per test, and date at which the
   project falls back to hand-written tests or a vendor tool.
7. **Cut the evidence machinery to what audit asks for.** One conversation with
   internal audit replaces several decision records.

## 9. Method and confidence

- **Workspace.** The original brainstorm and the diagram set were read directly.
  Four readers covered the research documents, all 17 decision records, the
  specs and task boards, and the risk and architecture documents.
- **Verification of the critique.** 24 claims were each given to an independent
  reviewer instructed to refute them against the files. 14 were confirmed, 10
  were partly right and are corrected above, none was refuted. Three further
  reviewers looked for holes not yet listed. Their findings were spot-checked,
  not all individually re-verified.
- **External research.** Seven topics were researched from primary sources and
  then re-checked by a second reviewer who re-opened each source. Most claims
  held. The verifiers ran out of web-search budget and worked by direct fetch,
  so "nothing newer exists" could not always be confirmed.
- **Lower confidence.** The Uber, replay-reuse, device-stability,
  build-versus-adopt and waiting studies came from a final gap-filling pass and
  were checked once, not twice. All external material dated after mid-2026 rests
  on those fetched pages.
- **Not established.** Perfecto pricing and parallel-session limits, so the cost
  of running each test several times is unknown. Any measured false-pass rate
  for self-healing on native mobile. Whether the third-party YAML runner works
  on Perfecto. Regulator text for or against hash-chained evidence.
- **Could not check.** Whether a separate code repository exists outside this
  machine, and whether work continued somewhere not recorded here.
