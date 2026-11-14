---
type: analysis
title: ADR 0018 and the Python o7 vision pipeline — adversarial review (2026-11-13)
description: >-
  Adversarial review of the proposed 2026-11-13 reset (ADR 0018, the Python o7
  vision-pipeline spec, the retirement ledger and the agent-guidance edits):
  what the pivot gets right, where it is wrong or unproven, corrections to its
  stated facts, and the options for improving it, with evidence.
tags: [mobile-test-automation, o7-python, adr-0018, review]
date: 2026-11-13
status: review — not a decision record
---

# ADR 0018 and the Python o7 vision pipeline — adversarial review

Files reviewed (all uncommitted on branch `docs/mta-critical-review`):

- `docs/architecture/adrs/application/mobile-test-automation/0018-retire-o1-to-o6-and-adopt-python-o7-vision-augmented-pipeline.md` (cited as **ADR**)
- `docs/sdd/specs/o7-python-vision-pipeline.spec.md` (cited as **SPEC**)
- `docs/sdd/RETIRED-O1-JAVA-ERA.md` (cited as **LEDGER**)
- `docs/sdd/plans/spine-repo/AGENTS.md` and root `AGENTS.md`
- the tombstone banners added to three specs, two plans, ADRs 0011 / 0016 / 0017, the index and the log

Companion document: [the earlier review of the previous design](mobile-test-automation-critical-review.md) (cited as **CR**).

## 1. Verdict

**The direction is better than the design it replaces. The decision record is not ready to accept, and it should not be accepted in its current form.**

Three sentences carry the argument:

1. The pivot keeps the right core idea (a model authors once, a model-free runner replays) and removes the two things that kept the old design from ever running: the Java toolchain blocker and the Perfecto attestation deadlock.
2. It then wins its own argument by changing the problem. Real devices, the Perfecto platform, the Java team, the Copilot-then-internal-gateway rule, on-premises residency and the audit controls are all dropped. None of those reversals is argued, costed, or traced to a named decision. The only trace is the phrase "and owner direction" in `docs/architecture/log.md:10`.
3. It repeats the failure it diagnoses. ADR force 1 is "specification overhang without runtime validation". The response is a new ADR and a new spec, with every load-bearing number unmeasured, and a next step of "plan + tasks + scaffold" (SPEC:157). The earlier review's first recommendation was a two-week spike on 20 real tests (CR section 8). That is still the missing step.

My recommendation is in section 6: shrink ADR 0018 to a spike charter, run ten days of experiments with kill criteria, and let the measurements choose between four programme shapes. One of those shapes is adopting an existing runner, which the ADR never considers even though it removes every recorded objection to doing so.

## 2. What the pivot gets right

A review that only attacks is not honest. These points survived adversarial checking and should be kept whatever happens to the rest.

| Kept strength | Evidence |
|---|---|
| Model at authoring, no model on the passing path, enforced by an import check | ADR:89, SPEC:103. CR:441 called this the mainstream-correct call. |
| It unblocks a real experiment this week | Local simulators plus Python remove the JDK / Maven / Docker blocker (CR:82-85) and the Perfecto attestation deadlock (CR:296-297). |
| Authoring against a live session with a uniqueness probe | SPEC:98 (`count == 1` and IoU check). CR:474 marked the old static-dump approach "Behind". |
| Per-platform locators | SPEC:70. Fixes CR hole B7. |
| Wider step vocabulary | 15 operations and 7 assertion kinds (SPEC:67-69) against 7 and 5 before. Adds scroll-until-visible, absent, extract-text, system alerts, subflows. |
| Synchronisation is specified, not hand-waved | Bounded timeouts (SPEC:90), settle check (SPEC:105), keyboard handling (SPEC:106), typed-text read-back (SPEC:109). |
| Repair lands as a pull request, never rewrites an expected value, and escalates when re-verification fails | SPEC:146 (C1 default), SPEC:136, SPEC:118. |
| Stage 0 binary gate is cheap, exact and correct | `LC_BUILD_VERSION` platform 7 is the simulator constant (verified). |
| Python is defensible when no code exists | Switching cost is zero. The Appium Java client shipped a breaking release in October 2026 (CR:451-455). |
| Cutting the audit spine follows the earlier review's own advice | CR:393 and CR:534 said to cut evidence machinery to what audit asks for. The fault is skipping the conversation with audit, not the cut. |
| Simulators first is a normal test-pyramid position | The fault is the words "exclusively" and "retire Perfecto" (ADR:47), not starting on simulators. |
| Old documents are tombstoned, not deleted; Accepted ADRs are superseded only "upon acceptance" | ADR:15, LEDGER:27, index "slated for supersession". |

Every named package exists and is actively released. Versions checked on 2026-11-13: Appium 3.9.0 stable, Appium-Python-Client 6.1.6, FastMCP 4.2.0, RapidOCR 3.10.0, strands-agents 1.65.0. Strands does have `MemoryManager`, `MemoryStore` and `MCPClient`.

## 3. Pushback on the decision itself

These are the points I would hold the ADR on. Each was independently checked; where the check corrected the first reading, the corrected version is what appears here.

### D1. The trade-off matrix cannot lose (critical, confirmed)

- The chosen option scores `++` on all five rows (ADR:39-43). No totals are shown. Recomputed, it scores the maximum possible.
- The scale defines `−−` as "disqualifying" (ADR:35) and every rival carries at least one. Each rival is vetoed before any weight applies, so the weights are decorative.
- The criteria restate the decision. One row is "Phase 1 coding agents to Phase 2 Strands fit". Only the chosen option can score on a row named after itself.
- The criteria drop what earlier ADRs scored. ADR 0016's matrix carried "Audit-artifact quality (5)", "Drives Perfecto (bank-fixed) (5)" and "Determinism (5)", and gave its own winner a `−−` on build cost. ADR 0018 drops those rows and gives itself no negative.
- The gated top-3 characteristics (reproducibility, security and privacy, verifiability) do not appear. The words "reproducib", "certif", "residency" and "characteristic" occur zero times in ADR 0018.
- Option 4 (structural replay only) is a strict subset of the chosen option (ADR:31), yet both score `++` on simplicity.

### D2. Build-versus-adopt is never argued (critical)

- Maestro, Trailblaze and the Appium MCP server appear zero times in the ADR and the spec.
- The repo's recorded reasons for rejecting Maestro were: simulator-only on iOS, it cannot drive Perfecto, and it is a second vocabulary beside the old test format (`mobile-test-automation-poc-brainstorm.md:395`, ADR 0016:84-87). ADR 0018 removes all three. It makes simulators the target, drops Perfecto, and drops the old format.
- The repo's own six-way matrix scored the Maestro option within two points of the winner while carrying those penalties (`mobile-test-automation-poc-arb-comparison.md:50-65`).
- Checked today: Maestro ships an MCP server that gives coding agents `inspect_screen`, `take_screenshot` and `run`; flows are plain YAML in Git; its tap selector accepts a relative point inside an element, which is the proposal's tier 2. Trailblaze replays recordings "with no LLM at replay time" and fails loud by default.
- **Fairness correction:** these tools cover the replay loop for elements the accessibility tree can resolve. Neither has local text recognition or image matching as a locator. So they do not cover the unlabeled-control case that tiers 3 and 4 exist for. Whether that case matters is exactly what has not been measured (see D4).

### D3. The problem was redefined, with no recorded authority (critical for real devices, high for the rest)

| Constraint in the record | Where it was fixed | What ADR 0018 does | What is missing |
|---|---|---|---|
| Tests run on Perfecto real devices | `mobile-test-automation-brainstorm.md:16,22`; "Drives Perfecto (bank-fixed)" ADR 0016:132 | "exclusively" local simulator and emulator (ADR:47) | Who signs off releases, and whether simulator-only evidence replaces any manual effort |
| Java / Spring Boot team | brainstorm:32 | dismissed in one clause about "team velocity" (ADR:23) | Any statement about who will own Python, OpenCV and OCR code |
| Copilot first, then the internal LLM gateway | brainstorm:33-34, 52 | Cursor, Claude Code, Copilot and four named frontier models; Strands plus "Bedrock KB" (SPEC:148) | "gateway" and "bank" occur zero times in the ADR and spec |
| Model providers hosted inside the bank; prompts never leave | `risk-report.md:776-777` (E3, E4) | Screenshots, UI trees and logs go to external models | The risk report is untouched; screenshots are a new egress class |
| On-premises data residency | ADR 0006:12 | Not mentioned | — |

- The value side is also missing. The ADR gives no suite size, no share of tests that a simulator can run, and no statement of whether release sign-off still needs real devices. If it does, the automated suite displaces little manual work however well it runs.
- An option nobody weighed: Perfecto itself hosts iOS simulators (17.4 and later, `.app` required) and Android emulators behind the same hub. Simulators first on the incumbent platform, with a real-device confirmation tier, sits between the two extremes.
- **Fairness correction:** ADR 0018 does disclose a fidelity ceiling (ADR:82). What is missing is the rationale and the requirement owner, not the disclosure.

### D4. Every number that carries the argument is unsourced (high)

The ADR, spec and ledger contain zero URLs. No file in the repo contains the "2026 VLM/GUI-agent SOTA review" cited at ADR:98.

| Claim | Where | Finding |
|---|---|---|
| "~24,050 lines of o1–o6 specs" | ADR:21 | Not reproducible. Recounts give 1,344 (three specs), 6,860 (specs, plans, tasks, ADRs 0001-0017), 16,878 (tracked markdown with the project name in the path), 22,438 or 27,816 with wider globs. My own earlier figure of 18,600 (CR:27) also had no stated method. |
| "88+ tasks before first test" | ADR:43 | 43 + 45 task ids exist, but the old plan's first test sat inside the 43-task spine at week 3. |
| "4 mutually incompatible TestCaseIR shapes" | ADR:21 | Four distinct shapes exist in five hand-written mock files. They are additive variants sharing 8 of 9-10 keys, for options that were rejected. "Incompatible" is unsupported. |
| XML fails on "~15–35% of modern native screens"; "10–15% gap" | ADR:22, 31, 66 | No source. This number is the entire justification for tiers 3-4, the Set-of-Marks renderer and the icon detector. |
| "~99% of runs" on Ring 1, "~1%" on Ring 2 | ADR:24, 40, 56, 71 | Labelled a target in two places and stated as fact in three. The unit (per test run or per suite run) is never defined. The repo's own planning figure is 20-30% of tests drifting per monthly release, which implies roughly 9-16% of tests failing on the first run against each new build. |
| `SSIM >= 0.86`, floor 0.80 | SPEC:74 | No calibration data. See R2. |
| "~600-LoC interpreter" | ADR:28, 43 | No derivation. The spec's own scope is 8 modules, 15 operations on two platforms, four tiers, a settle check and forensics. |
| Ring 2 adds "~30–90 seconds" | ADR:83 | Not plausible for up to three re-grounding walks plus a full fresh replay (SPEC:116). |
| "first bundle in days rather than a 22-week roadmap"; "drops ~80% of scaffolding" | ADR:72 | Compares a first demo with a full cutover. No derivation. |
| "rides existing flat/bundled coding-agent seats" | ADR:71 | False for Copilot since 2026-06-01, when all plans moved to usage-based billing. Cursor bills third-party models at list price. Rough estimate, an assumption and not a measurement: 5 to 20 US dollars of tokens per authored two-platform test. Small against labour, but metered and unpriced. |

Outside evidence does not support ~99% as a default expectation. A published model-free replay result reports 70.7% to 79.8% action reuse on real devices (arXiv 2610.31712, different setting). Uber's DragonCrawl reports about 92% with a model on every step. One benchmark found the Set-of-Marks overlay gave "no meaningful gains" over raw image plus accessibility tree on smaller models, and a small gain on the strongest (arXiv 2512.12634).

### D5. A model now stands between a failed test and a human, unmeasured (critical)

- Ring 2 classifies every red run as locator drift, infrastructure flake or true defect "before any human alert fires" (ADR:57). Neither file has an accuracy target, a confusion matrix, a shadow period, a sampling audit or an "unknown" class.
- SPEC:115 puts a backend 502/503 banner in the flake class with "zero bug alert to application developers" if one retry passes. An intermittent backend fault or a race condition is exactly what passes on retry.
- A removed or moved button can itself be the defect. SPEC:116 calls that drift when the screen looks "visually intact".
- Every earlier generation of this design held "the model never decides pass or fail". CR:439 listed it as a strength, with a 9-24% misclassification citation for model triage. ADR 0018 drops the principle without naming it, and scores itself `++` on the alert-noise row while giving the live-vision option a `0` for the same wrong-heal risk.
- **Fairness correction:** a human still sees two of the three paths. Drift yields a pull request (SPEC:146), persistent flake goes to the infrastructure channel, a failed repair escalates. The path where nobody is alerted is the retry that passes. The accurate charge is that the model decides which audience sees a failure, and for retry-passes whether anyone does.

### D6. The "black box" premise is unexamined (high, confirmed)

- A simulator `.app` can only be built by someone holding the source. The app team is therefore a per-release dependency. Neither document names the supplier, cadence or agreement.
- Once that channel exists, asking for accessibility identifiers on a counted list of controls is likely far cheaper than building and maintaining tiers 3-4. The ADR never prices that ask.
- "Hard black-box binary reality" (ADR:22) has no earlier source in the corpus. The older design listed "ask the app team for IDs on just those screens" as its fallback.
- **Fairness correction:** "black box" can reasonably mean what the pipeline reads, not who compiles. Asking for an existing CI artifact is a smaller ask than a code change. The valid point is that the ADR should state the ask and compare the two.

### D7. One ADR reverses fourteen accepted decisions in a sentence (high)

- ADR:78 supersedes ADRs 0001-0010 and 0012-0015 and says "core security/integrity principles survive", mapping only 0001/0013, 0009 and 0014.
- The mapping of ADR 0014 to "repair gating" misses its subject, which is confining the model to proposing, with an isolated capture topology. The single model seam of ADR 0001 is not preserved either.
- Controls dropped with no stated replacement: screening of untrusted input at ingest (only egress redaction remains, SPEC:95), tamper evidence, any store or retention rule for run reports and defect packets, a named human certifier (READY is machine-only, SPEC:99), and recording of model and prompt versions.
- The characteristics worksheet, style decision, component design and risk report carry zero mentions of ADR 0018. Stages 1-3 and 5 of the architecture workflow were not redone.
- ADR 0018's Consequences list three mild trade-offs and omit the large ones: owning a runtime, losing real-device coverage, new data egress.

### D8. It answers "stop designing" with more design (high, confirmed)

- "spike", "yield", "stop-loss" and any reference to the earlier review occur zero times in the ADR and spec.
- The clarify pass asks the owner five low-stakes tooling questions with pre-filled defaults (SPEC:140-150). The consequential forks are pre-decided and never put: simulators or real devices, which models may see screenshots, build or adopt.
- The repo's own lifecycle exempts a throwaway spike from the runbook (`sdd-lifecycle` skill). No ADR, spec, gate or retirement sweep was needed to run one.
- The inventory specified before anything has run: stages 0-3, two rings, four tiers per platform, 15 operations, 7 assertion kinds, 5 contract models, 8 modules, 3 agents, 3 skills, 3 memory stores, 2 phases, 6 fitness functions. That is smaller than the old design in infrastructure. It is still a multi-part system specified whole under a force that cites Gall's Law.

## 4. Technical holes

### 4.1 Ring 1: the model-free replay

| ID | Severity | Hole | Evidence and corrections |
|---|---|---|---|
| R1 | High | "Always fails closed" (ADR:67) is not accurate. A step that falls to text recognition or image match is marked PASS with telemetry only (SPEC:108). Tier 2 taps an offset with no check of what is under it (SPEC:72). Corroboration is optional (SPEC:74). | Correction: the fallbacks are candidates committed at authoring, not runtime guesses, so this is not the same as vendor self-healing. A wrong tap usually breaks a later step. The real false-green exposure is narrower: `ELEMENT_VISIBLE`, a tap landing on a look-alike, and R3. |
| R2 | High | "OpenCV SSIM" is not a function in the declared package. `opencv-python-headless` has six template-match modes and no SSIM; the quality module lives in the contrib package. The spec does not say how the patch is localised, in grey or colour, at what window, or with what uniqueness margin. | Correction: the primitive is easy to write or take from scikit-image; what is missing is the specification and the calibration. A quick synthetic test (rendered crops, indicative only): same-styled "Confirm" versus "Cancel" scored 0.88; "$1,250.00" versus "$1,260.00" scored 0.955; dark mode scored 0.80. The threshold fails in both directions for anything bearing text. It separated iconic state changes well (toggle 0.69, checkbox 0.43), which supports keeping it for icons only. |
| R3 | High | Negative assertions fail open. If the locator for `ELEMENT_ABSENT` drifts while the element is still on screen, the assertion passes, Ring 1 stays green and Ring 2 never runs. The spec gives no tier semantics for absence. | SPEC:69. |
| R4 | High | The operation set still cannot express what makes a banking test run twice: install and reset, back navigation, pickers, conditionals, test-data setup and teardown, one-time passcodes, biometrics. | SPEC:67. Correction: simulators do offer biometric and SMS simulation through Appium (`mobile: enrollBiometric`, `mobile: sendSms`). The pivot makes this easier than Perfecto did, and neither document uses it. |
| R5 | High | One pinned profile per platform means zero coverage of other screen sizes, OS versions, locales and text sizes. The pin list omits Xcode and runtime version, system image, GPU mode, locale and font scale. | ADR:81, SPEC:84. "A real-device hub is not a rewrite" (ADR:82) sits beside a gate that rejects device binaries (ADR:90). |
| R6 | Medium | Tier 3 and 4 regions are fixed screen rectangles. Scrolled or data-dependent rows move out of the rectangle, or a different row with the same text moves in. | SPEC:73-74. List-heavy screens are what a banking app is made of. |
| R7 | Medium | Screens that block screenshots (Android `FLAG_SECURE`) blind tiers 3-4, the Set-of-Marks step, Ring 2 forensics and the pixel half of the settle check. The term appears zero times. | Prevalence on this app is unknown. It is an unprobed risk, not an established blocker. |
| R8 | Medium | Text recognition is promised to be "identical" across macOS and Linux (SPEC:147) while choosing two engines by host. For Android bundles authored on an Apple-silicon Mac and replayed on x86 CI, the system image differs too. | Affects tier 3, tier 4 and the settle check. |
| R9 | Medium | The settle check uses a region that is defined only for tiers 3-4, has no mask for app-driven motion, and cannot see content that lands after two samples. | SPEC:105. |
| R10 | Medium | Tier fall-through timing is undefined. One timeout covers four tiers with implicit wait zero. Either a lost id costs the full timeout on every run, or lower tiers can match mid-transition. | SPEC:104, 110. |
| R11 | Medium | Typing verification and text extraction assume an element exists. For a field found only by pixels there is nothing to re-read. | SPEC:109. |
| R12 | Medium | `SWITCH_CONTEXT WEBVIEW` has no web locator kinds, so it is inoperative. On iOS, web-view inspection needs a source-level flag. | SPEC:67, 71. |
| R13 | Medium | READY needs one cold pass on both platforms. That is too strict as a coupling (no Android-first start) and too weak as a stability proof (one pass, while the ADR's own goal is repeated-pass stability). | SPEC:99. |

### 4.2 Ring 2, authoring and safety

| ID | Severity | Hole | Evidence and corrections |
|---|---|---|---|
| S1 | High | The "proof" of a repair is that the patched test passes. That does not prove it tests the same thing. Nothing limits what a patch may change except expected values: it may lower the threshold to the floor, widen a region, demote a tier, re-point an assertion's target, or add and remove steps. | ADR:93, SPEC:136. Correction: the default human-merged pull request is a real mitigation. |
| S2 | High | Authoring has no fidelity check. The same model walks the app and writes the assertions, and READY is automatic on a green replay. No criterion requires any assertion, or ties one to the manual expected result. No human approves a sealed bundle. | SPEC:99. The earlier design had fidelity grading and a named certifier. |
| S3 | High | No side-effect model. Authoring, the READY proof, the flake retry and up to three repair walks all re-run state-changing flows. "Reset app/emulator state" resets the client, not the backend. A transfer test that failed after Send is sent again. | SPEC:115-116. CR hole B1, now multiplied. |
| S4 | High | The three-class taxonomy has no home for the common causes: intended product change, stale test data, expired session, a what's-new screen, a test-authoring defect. There is no "unknown". | ADR:57 "exactly three outcomes". |
| S5 | High | The gates are self-attested. In Phase 1 a coding agent with shell and file access runs the walkthrough, calls the gate tools and marks READY. Nothing stops it writing the bundle by hand. READY is not even a stored field. | SPEC:56-62. |
| S6 | High | Untrusted-content controls are dropped while the agent gains authority. App screens and test prose steer an agent holding device control, secrets by reference, a Python interpreter tool and repository write. Deep links and web views have no allowlist. | SPEC:67, 124-125. Compare ADRs 0009, 0013, 0014. |
| S7 | High | The repair lifecycle is undefined. No reviewer role, no time limit, no cap on open repairs. While a repair is pending, the main branch still fails and re-triggers triage. The release-gate colour of "repaired, pending merge" and "passed on retry" is unspecified. | SPEC:115-117. Also: the ADR calls Phase 1 agents "interactive" (ADR:62) while the spec hands off to Ring 2 from CI (SPEC:110). A headless agent in CI needs a stored model credential and metered billing. |
| S8 | Medium | No budget, dedupe or circuit breaker. A broken login subflow triggers one triage and one pull request per calling test. | Zero hits for budget, dedupe, breaker. Per-failure bounds do exist (three attempts, one retry). |
| S9 | Medium | Redaction covers one tool on one path (SPEC:95). Ring 2 sends screenshots, live XML and device logs to a model with no redaction clause. Defect packets, anchor crops and memory files are unscreened. Masking also removes what the model must ground on. | "redact" occurs once in the spec. |
| S10 | Medium | The import check is narrow. The ADR names two modules, the spec marks six. It cannot express a sub-package ban such as `google.genai`, and it cannot see raw HTTP, subprocesses or dynamic imports. | ADR:89. A network egress block on the replay job is the stronger control. |
| S11 | Medium | Ambiguity flags live on a plan that is not in the sealed bundle, so the gate that enforces them cannot read them. No resolver is named. | SPEC:88, 56-62. |
| S12 | Medium | Memory: the write-back rule sits under the Phase 2 clause only, while Phase 1 already mandates reuse of "verified" subflows. Locators live inline in each bundle and again in the element catalog. | SPEC:91, 124-127, 148. |
| S13 | Medium | Bundles carry no schema version, interpreter version, manual-test id or app-version range. No model or prompt version is recorded. | SPEC:56-62. |
| S14 | Medium | The two ends are undefined: no source system connector, no results sink, no suite-level run model, and still no "stay manual" or "retire" intake outcome. | SPEC:20. |

### 4.3 Fit with the bank context

| ID | Severity | Hole | Evidence and corrections |
|---|---|---|---|
| B1 | High | Nobody has checked that the app launches and logs in on an emulator. The fidelity paragraph (ADR:82) omits emulator and root detection, integrity verdicts, screenshot blocking, passcodes, device binding and step-up. | Correction: for store builds, one study found about 5% of apps failed dynamic analysis on an emulator; internal test builds often relax these checks. This is an unprobed kill-level question, not a proven blocker. |
| B2 | High | Data egress approval. See D3. US model-risk guidance SR 26-2 places generative and agentic AI outside its scope, so the live approvals are third-party risk, data egress and the bank's own AI policy. | Phase 1 stays feasible with Copilot alone. |
| B3 | Medium | Infrastructure is priced at zero. iOS Simulator needs macOS hosts; the spec names only "developer laptops" (SPEC:147). Android emulators in Linux CI need hardware virtualisation exposed. | Feasible with KVM passthrough; whether the bank's CI allows it is open. |
| B4 | Medium | Supply-chain review: the stack is unpinned and moving. FastMCP and strands-agents currently co-install only inside a one-minor window of the MCP SDK. RapidOCR's models derive from PaddleOCR. Strands memory is five months old, relevance-ranked recall, not a keyed catalog. | Pins belong at build time. Splitting the replay runtime from the agent package should be decided now. |

### 4.4 Document governance (fix before any commit)

| ID | Severity | Hole |
|---|---|---|
| G1 | High | Root `AGENTS.md:8-9` states the Java era "are retired" as fact while ADR 0018 is Proposed and the spec gate is open. That file is live guidance: it was injected into this review session as binding instructions. The ledger says "Read These Only" and "Killed". Signed-off specs and approved plans are stamped RETIRED. |
| G2 | High | ADRs 0011, 0016 and 0017 now read "Withdrawn ... Replaced by ADR 0018". The repo's own ADR rules use Proposed, Accepted, Superseded, and say a Proposed ADR is modified until accepted. Accepted ADR 0012 still depends on withdrawn 0011. |
| G3 | Medium | If the owner rejects ADR 0018, nothing says what state the workspace returns to. |
| G4 | Medium | Leftovers that still assume the Java spine: `AGENTS.md:58-61` (coding rules), the `docs/skills` manuals (about 45 lines), `.sdd/binding.toml`, five role cards with Java gates, both task boards, `spine-repo/CLAUDE.md` and `README.md`, the six-way HTML. |
| G5 | Low | ADR and spec disagree: "five architectural pillars" then three listed (ADR:49); "three-stage" with a Stage 0; PF1 covers two modules in the ADR and six in the spec; "five anti-flake laws" never enumerated; the device profile lives in two different files; compliance checks written in the present tense for a suite that does not exist. |
| G6 | Low | "o7" now names two different systems. Untombstoned documents still describe the Java one in the present tense. |
| G7 | Low | "Read These Only" steers agents past the worksheet, the risk report and the week-0 access list, which CR:456-459 called the most useful page in the corpus. No salvage inventory exists. |

Mitigating fact for all of G: everything is an uncommitted working-tree diff. Rolling back today is a checkout of 13 files and deleting 3.

## 5. Where the first-pass review was wrong or overstated

Sixty-two findings went through an independent refutation pass. None was refuted outright; 15 were confirmed as written and 47 were corrected. The corrections that matter:

- **"Retirement was executed before acceptance" was overstated.** It is a proposal diff, which is the right way to propose. The residue is G1 and G2.
- **"Astra" is a real model** (`gpt-6-astra` is on Copilot's price list). **Strands `MemoryManager` and `MemoryStore` are real.** I expected both to be invented; they are not.
- **"Anthropic / AWS Strands Agents" is careless wording, not a confusion.** The body text lists two separate SDKs.
- **The cascade is not vendor-style self-healing.** Committed, ordered candidates with per-step telemetry are closer to what the earlier review praised. The exposure is specific (R1, R3).
- **Seat pricing does not touch the architecture.** Replay costs zero tokens whatever seats cost. It weakens one sentence of the business case.
- **Loss of the hash-chained audit spine is not a critical loss by itself.** The earlier review asked for that cut. The defect is the missing conversation with audit.
- **Maestro is not a drop-in equivalent.** It has no text-recognition or image locators, physical iOS devices are still unsupported, and scaling iOS locally is documented as hard.
- **The alternative estimates in section 7 are as unmeasured as the ADR's.** They are labelled as estimates.

## 6. Options for improvement

### 6.1 Four shapes for the whole programme

Effort figures are my estimates, not measurements.

| Shape | What you build | Effort to first evidence | Main risk | Audit and bank fit |
|---|---|---|---|---|
| **A. Adopt Maestro plus an authoring skill** | A skill and CI wiring. No runner. | 1-3 days to a first replay; 1-2 weeks of skill work | Controls with no usable id or text; no physical iOS | Flows are YAML in Git; simulator only |
| **B. Thin Python interpreter, tiers 1-2 and exact text only, human triage with agent-drafted repair on request** | Contracts, gate, interpreter, forensics | 1-2 weeks; 4-8 engineer-weeks total | You own a runner | Keeps a real-device path and a format you control |
| **C. Stay on Appium and Perfecto real devices, add model-assisted authoring through the Appium MCP server and Copilot** | Conventions and a skill | 2-5 days if device access exists | Authoring-loop latency; generated-code upkeep | Best fit with the recorded constraints and how evidence is produced today |
| **D. ADR 0018 as written** | Everything in SPEC section 2 | Months to a hardened first version | Highest novelty; alert suppression unmeasured | Weakest as written |

A staged path dominates choosing D up front: start with A (or C if real devices are mandatory), and buy each extra layer with a measurement. Add pixel tiers only for a counted list of controls with no id or text. Add repair pull requests only after the triage numbers clear a threshold. Ring 2 is runner-agnostic and could sit on top of A or B.

### 6.2 Ten-to-fifteen working days of experiments, with kill criteria

Calendar time depends on other teams for the first and seventh items.

| # | Experiment | Effort | Threshold |
|---|---|---|---|
| 1 | **Launch check.** Get a simulator `.app` and an emulator `.apk`. Install, log in by hand with a test account. | Half a day | Kill the simulator strategy if no build arrives in a week or the app will not log in. |
| 2 | **Suite triage.** Count the suite. Sort 50 real manual tests into simulator-eligible, needs real device, retire. | Half a day | Under 50% eligible: simulators cannot be the only target. |
| 3 | **Blind-spot census.** On about 30 screens, dump the tree on both platforms and hand-label the 200-300 controls the steps touch. | 1-2 days | 95% or more resolve by id, text or relative selector: drop tiers 3-4. 5-15% blind: cost an id request to the app team. Above 15% with a refusal: pixel tiers are justified. |
| 4 | **Replay stability.** Author 10 real tests with an existing tool through its MCP server. Replay each 20 times cold. | 2-3 days | 200 clean runs only bound failure below about 1.5%. More than 6 failures falsifies "~99%". 97% or better with zero custom code removes the case for a custom interpreter. |
| 5 | **Grounding accuracy.** 100 labelled screen-instruction-target cases, split by tree-covered and blind. | 1-2 days | 95% on covered, 85% on blind. Under 80% on blind kills model-picked pixel locators. |
| 6 | **Pixel-tier stability.** 30 targets located 50 times; repeat on a second host and after a runtime bump; test 30 look-alikes, disabled states and dark mode. | 2 days | Zero false accepts at the chosen threshold. Pick the threshold from this data. |
| 7 | **Seeded defects.** Run the 10 tests against 10 known-bad states. | 2-3 days | At least 9 of 10 caught. Under 80% kills use as release evidence. |
| 8 | **Triage confusion matrix.** 60 or more seeded failures across drift, infrastructure and defect, plus hard mixes, three trials each. | 2-3 days | A true defect called drift or flake at most 5%. Any defect whose "repair" then passes replay makes Ring 2 advisory only. |

Stop-loss across the block: more than 60 human minutes per sealed two-platform test after test 10, or more than 25 US dollars of tokens per test.

### 6.3 If ADR 0018 is kept, the amendments I would require

**Scope and decision**

1. Split it. One ADR for "Python, model-free replay, simulators first". Separate later records for pixel tiers, for Ring 2 suppression, and for Phase 2. Drop Phase 2 from this one.
2. Replace "exclusively" and "retire Perfecto" with "simulators first; real-device hub deferred with a named trigger". Require every bundle to be runnable on tiers 1-2 alone against a device hub.
3. Rebuild the matrix: add adopt-a-runner and stay-on-Perfecto as options; add rows for the top-3 characteristics, maintenance cost and real-device coverage; show totals; remove the row that names the chosen stack.
4. Mark every unsourced number "assumption, unmeasured" and name the experiment that replaces it. Add a stop-loss.
5. Record each reversed constraint with who changed it and when. Add the egress decision and a named approver.

**Ring 1**

6. A match on a lower tier than the one authored is amber, not PASS. Reword "always fails closed".
7. Tier 2 must corroborate what is under the tap. Tier 3-4 regions are relative to a structural anchor and must be unique in the whole viewport.
8. Define absence as "every committed tier returns zero and a positive screen anchor is present".
9. Restrict image matching to non-text icons. Specify the algorithm and calibrate the threshold from experiment 6. Forbid `VISUAL_PATCH_SSIM` on text or amounts.
10. One text-recognition engine, pinned. Complete the pin list. Add missing operations and a declared setup and teardown contract.
11. READY per platform, after k passes, decided by a CI job with no model access.

**Ring 2 and authoring**

12. Ship Ring 2 as advisory first: it annotates the red build and drafts a patch, and suppresses nothing until experiment 8 clears.
13. Add classes for test data or state, intended change, authoring defect and unknown. Unknown always reaches a human.
14. Whitelist what a repair patch may change, and enforce it in CI on repair pull requests.
15. Add a side-effect class per flow. No automatic retry or re-walk past the first irreversible step.
16. Add a suite-level breaker, a spend cap, a degraded mode when the model is unreachable, and a flake ledger that counts every retry-pass.
17. Add a named human approval of each sealed bundle against the manual test, and carry the manual-test id, intent text, schema version and interpreter version in the bundle.
18. Make the element catalog the single source for shared locators.
19. Restate each surviving security principle as a numbered requirement with its own check, including an allowlist for deep links and a network egress block on replay.

### 6.4 Repository hygiene before any commit

- Reword root `AGENTS.md` to "proposed" until the gate closes, or hold that edit back.
- Change "Withdrawn" on ADRs 0011 / 0016 / 0017 to a status the ADR rules allow, or leave them Proposed with a pointer.
- Add a rollback line: what governs if ADR 0018 is rejected.
- Add a salvage list to the ledger: the week-0 access list, the failure taxonomy, the wrong-heal risk register, the secret-handling criteria.
- Rename the new pipeline so that "o7" does not mean two systems.
- Fix the G5 inconsistencies in one editing pass.

## 7. Questions only the owner can answer

1. Is real-device execution required by whoever signs off a release? Who accepted simulator-only evidence, and where is that written?
2. Who will supply a simulator `.app` and an emulator `.apk` each release, with which protections switched off? Would they add identifiers to a counted list of controls instead?
3. Does the app launch and log in on an emulator today? Has anyone tried?
4. Which models and agents are approved to receive screenshots, UI trees and logs of this app? Is test-environment data synthetic? Who approves?
5. Which of the dropped controls does internal audit actually require?
6. Who is accountable when a real defect is classed as drift or flake? What false-suppression rate is acceptable?
7. Who builds and maintains this, on which Macs and CI hosts? How large is the manual suite?
8. What exactly was the "owner direction" in the log line, and are all of those constraints yours alone to waive?
9. Why was an existing runner not reconsidered once simulators became the target?
10. If ADR 0018 is rejected or amended, what state does the workspace return to?

## 8. Method and confidence

- Six independent reviewers each took one lens: replay feasibility, triage and authoring safety, bank fit, decision process, external facts and alternatives, economics. A separate skeptic per lens then tried to refute each finding by reopening the cited lines, recounting numbers and re-fetching sources. A final critic looked for gaps and for unfairness in the review itself.
- Result: 62 findings checked; 15 confirmed as written, 47 corrected, 0 refuted. The critic added 9. After checking, 5 were rated critical, 27 high, 27 medium, 3 low.
- External facts were fetched on 2026-11-13 from primary sources unless marked otherwise.
- Not verified, do not rely on them: the prevalence of screenshot blocking and emulator detection on this particular app; Apple App Attest behaviour on simulators; cross-architecture differences in ONNX text recognition; the Midscene and ACL grounding figures; any cost or effort estimate in section 6, which are mine.
- The synthetic image-similarity numbers in R2 come from rendered crops, not device screenshots. They show the threshold needs calibration; they do not replace experiment 6.
- No file under review was edited.

## 9. Postscript: what changed after this review (2026-11-13)

- ADR 0018 was rewritten in place as revision 2, a proposal gated on a spike. The first draft this review examined is kept at [`mobile-test-automation-adr-0018-rev1-draft.md`](mobile-test-automation-adr-0018-rev1-draft.md) with its line numbers unchanged. Citations written here as **ADR:n** resolve against that file.
- Citations of the ledger, root `AGENTS.md`, `docs/architecture/log.md:10` and spec lines 6, 17, 18, 133 and 156–157 refer to first-draft text that was replaced. Git does not hold it, because the first draft was never committed.
- ADRs 0011, 0016 and 0017 were restored to their committed status text. Line numbers cited here for those three files, from line 12 onward, now read low by 6, 6 and 10 lines.
- The governance findings G1, G2 and G3 and most of section 6.4 are addressed by revision 2. The two files were then renamed before any commit: the ADR is now `docs/architecture/adrs/application/mobile-test-automation/0018-gate-the-proposed-reset-on-a-measured-spike.md` and the ledger is `docs/sdd/PROPOSED-RETIREMENT-LEDGER.md`. The list of files reviewed at the top of this document uses their first-draft names. Renaming the pipeline (G6) is not done.
- A second independent check of revision 2 raised 89 issues, five of them blockers. The blockers and most of the rest were fixed in revision 2, and the corrected text was not put through a third check. Two of the blockers were errors of mine: a default that would have let app screens reach a model without an owner answer, and matrix totals that I had withheld and that put staying on Perfecto well ahead as scored.

