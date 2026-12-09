# Handoff — research, then a quick spike: intent-based screen sync, assist steps and human review for the Author agent

**Date:** 2026-12-09. **This is research, not implementation.**

Start the next session by loading `anthropic-skills:deep-research` for the external research (step 1). Then load `sdd-brainstorm` for the spike (step 2), which explores the options the research recommends against repo evidence.
- Load `cas-guard` before designing any mid-run human approval for the Agent SDK app (arm C). The CLAUDE.md rule says to load it first.
- Load `okf-curator` before writing the two notes.
- `ldatm-author` states today's Author contract.

**Governance (unchanged).**
- OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**.
- Do not print `.env`, credential values or the API key, and never put a secret on argv. Never load a `.env` file through a shell (`.`, `source`, `set -a`): parse it in Python and print names only.
- Do not write run artifacts, page source, transcripts or captures into this Git repository.
- `tooling/ldatm-authoring-skill/` stays byte-frozen.
- Never approve a Glance or a review on the human's behalf.
- Commit, push or open a PR only when the owner asks.

**Repository state at handoff.**
- Branch `author-wave4c-completion-pair-script-name`, at `ab90c98` (Wave 4c, AA46 to AA49). `main` is at `236b5fa`.
- Uncommitted:
  - `docs/sdd/plans/ldatm-author-agent.tasks.md` (AA60 attempt 2's record and the hold);
  - `docs/architecture/log.md` (the hold decision);
  - this handoff.
- `okf_lint` reported 0 warnings and 0 failures before these edits.

## 1. The owner's ask

After AA60's two live attempts, the owner proposed four changes to how the Author agent proves a step worked and copes with surprises. These are restated in the agent's words and confirmed by the owner on 2026-12-09.

1. **Judge a step by where it lands.** The in-progress half of a completion pair becomes optional. After each action, the agent waits until the next intended screen appears, within a time limit, and treats that as the proof.
2. **Decide "is this the intended screen?" from the test's intent**, not only from a fixed text match. When the agent can't tell, it asks a person and offers its own proposal ("I think this is the signed-in screen, because …"), then carries on with all the remaining steps.
3. **Assist steps.** The agent may add steps the test prose doesn't name, so the run can finish despite unplanned surprises and mid-run interruptions:
   - a loading spinner;
   - alert, permission or nag pop-ups;
   - unplanned welcome, onboarding or marketing screens;
   - animation timing, and timing in general.
4. **Human review of deviations.** After authoring, if the authored steps differ from the test (added assist steps, skipped or reordered steps), a person reviews the differences. Approval commits the authored test. Rejection fails the authoring stage.

**The owner's answers to the agent's confirmation questions:**
- **Scope.** External research first, then a quick spike that explores the options the research recommends. The output is notes only: no repository code change, no live run, no simulator, and no model call beyond the session's own reasoning. Any design that comes out of it goes through `sdd-brainstorm` / `sdd-spec` before it is built.
- **Replay too.** Assist steps must cover surprises at replay time, not just while authoring, so the saved script copes with them later. Read this as conditional steps ("if this alert appears, dismiss it"), not fixed extra steps.
- **False passes.** An agent that works around a surprise could hide a real app bug. The design relies on the agent's judgment plus the human's, and **the human's call is final**. Guarding against false passes is part of the design, not an afterthought.
- **AA60 attempt 3 is on hold** until this work is done, because it may change the completion rule that attempt 3 would test.

"Commit" in item 4 means the authoring stage marks the test `authored`, as `finalize` does today. It does not mean a git commit. The spike should confirm this reading with the owner.

## 2. Why this came up: AA60, attempts 1 and 2

Seed task 8 (`~/Documents/LDATm-subjects/corpora/ldatm-seed-tests/seed8-self-hosted-login.md`) is a six-step self-hosted login, ending on the My Site screen. Both live attempts signed in on the simulator, and both failed to save the test afterwards. The full records are in [`ldatm-author-agent.tasks.md`](ldatm-author-agent.tasks.md), in the paragraphs headed "AA60 attempt 1 of 3" and "AA60 attempt 2".

| Attempt | Run folder (outside Git) | What broke | Why |
|---|---|---|---|
| 1 | `runs/run-20261209-031645-aa60-seed8-login/`, transcript `0585e1e6-…` | Stamp refused the completion pair twice. The run ended without `finalize`. | The rule then in force (AC-OA6.1 before `CQ-AA16`) asked for both queries on the step's own screen, before the tap. A row "shown only after that operation finishes" (brief SC-9) can't be there. A second, hidden cause: arm C couldn't name the script (`author-meta.script_path`). The model also ran lint before stamp, and set `end_state_block_query` with no `expected_count`. |
| 2 | `runs/run-20261209-041435-aa60-seed8-attempt2/`, transcript `b6436669-…` | `write_plan` dropped the three login steps, and stamp refused `act_without_plan`. | A setup slip. Provision fills `target.login_profile` when a profile is recorded for the build, and the check before the run read the intake before provision. With a profile set, credential steps are rejected. |

**Fixes already made (Wave 4c, `ab90c98`):**
- **AA46:** the completion pair is read from the screen after the tap. The finished query must be on the latest observe after the act and not on the step's own observe. The in-progress query must be on an earlier screen and gone after.
- **AA47:** the prompt and skill say so.
- **AA48:** the `stamp` handler writes a draft meta naming the script.
- **AA49:** the prompt states the collection rule.

Tested offline on attempt 1's screens: with in-progress `Continue Button`, stamp and lint pass. The new pair rule has **not** run live yet.

**What attempt 2 proved live:**
- typed text lands, including the password by key name into an `XCUIElementTypeSecureTextField`;
- the signed-in screen follows `Continue`;
- the password is absent from all 26 files and the transcript.

**Direct relevance to the ask.** The completion pair is exactly the mechanism item 1 changes. The in-progress query is what tripped both rule versions. Attempt 1's model chose `Posts`, a row from the after-screen, as its in-progress query.

## 3. What exists today (read before proposing anything)

| Area | Where | What it does today |
|---|---|---|
| Settle after a gesture | `tooling/ldatm-skills-bundle/_ldatm/author_observe_act.py`, `run_act` (line 414) | One gesture, then poll. It commits when the authored rung is unique on 2 polls (`DEFAULT_MIN_POLLS`), or when the authored node is absent on 2 consecutive visible polls, within a deadline. |
| Settle when a control leaves the screen | [`../specs/ldatm-author-navigation-settle.spec.md`](../specs/ldatm-author-navigation-settle.spec.md) (AC-NS1, AC-NS2) | A navigation tap whose control disappears can commit, and stamp still reads the pre-tap screen. This is the closest prior work to "wait for the next screen". |
| Completion pair | [`../specs/ldatm-author-observe-act.spec.md`](../specs/ldatm-author-observe-act.spec.md) AC-OA6.1, AC-OA6.5. [`../specs/ldatm-author-agent.spec.md`](../specs/ldatm-author-agent.spec.md) AC-AA4.4, AC-AA7.2, `CQ-AA16`. Brief SC-9 in [`../specs/ldatm-author-agent.brief.md`](../specs/ldatm-author-agent.brief.md) | The finished and in-progress queries, as amended 2026-12-08. `finalize` uses `_completion_pair_holds`; stamp uses `_completion_pair_reason` in `author_stamp.py`. |
| Replay and verdict | `tooling/ldatm-skills-bundle/_ldatm/replay_runtime.py`: `outcome_of`, `evidence_gaps`, `_in_progress_gap`, `review_ok` | The verdict oracle. **A deviation already exists as a verdict:** `pass_with_deviation` needs a human approval bound to the run's served gate token, with a non-empty justification. |
| Human approval precedent | [`../specs/ldatm-pipeline-hardening.spec.md`](../specs/ldatm-pipeline-hardening.spec.md) AC-H3.3, AC-H4.1, `CQ-H2b`, `CQ-H3`. Served-form machinery: `intake_form.py serve` / `wait` | A one-time token from a served Glance form binds an approval. This is the obvious base for item 4's review gate and item 2's mid-run ask. |
| Arm C, the Agent SDK app | `tooling/ldatm-app/` (`src/tools.ts`, `prompts/author-system.md`, runner), [`ldatm-author-agent.permission-policy.md`](ldatm-author-agent.permission-policy.md) | Six tools, permission mode `dontAsk`, no human channel during a run. A mid-run ask is new here (`cas-guard`: `canUseTool`, defer and resume, or a dedicated tool). |
| Arms A and B, the skill path | `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md` | They run in a host chat, which can already ask the human. |
| Session reset and login profile | `tooling/ldatm-skills-bundle/_ldatm/intake_form.py`: `xcuitest_session_capabilities` (`no_reset: true`), `_resolve_login_profile` | App state carries over between runs. A recorded login profile is filled in at provision. Both matter for "unplanned screens". |
| Failure list | `~/Documents/LDATm-subjects/eval/failure-list.md` (outside Git) | F01 post writes don't reach the backend; F02 image upload never finishes; F03 Users menu not on screen; F05 View Site shows a blank screen. F02 and F05 are the timing and "unplanned screen" class this ask targets. |

**ADRs a design must respect, or explicitly revisit** (`docs/architecture/adrs/application/mobile-test-automation/`):
- **0014**, confine the LLM to proposing: it matches "the agent proposes, the human decides".
- **0016**, a version-pinned, **non-adaptive** interpreter executes the committed IR: so replay-time assist steps must be deterministic handlers, with no model at replay.
- **0019**, a deterministic local vision stack for hybrid replay: relevant to screen-identity checks.
- **0020**, Appium 3 behind a narrow driver port.
- **0021**, the Author stage in a local Agent SDK app beside the skill path.

A change to the helper beyond AC-AA0.2's list, or to the IR or replay runtime, is an ⚠️ Ask-first seam: it needs a spec and probably an ADR.

**Earlier research notes to check first** (`docs/research/`), so nothing is redone:
- `mobile-test-automation-adr-0018-0019-0020-review.md`, which has the most hits on waits, interrupts and flakiness;
- `mobile-test-automation-adr-0018-review.md`;
- `mobile-test-automation-authoring-intelligence-brainstorm.md`;
- `mobile-test-automation-mvp-locator-vision-brainstorm.md`;
- `mobile-test-automation-ldatm-oa61-observe-act-results.md`;
- `docs/architecture/risk/mobile-test-automation/risk-report.md`.

**Saved project memories that bear on the design:**
- PoC/MVP phase: favor the levers that give the most signal, and defer production hardening.
- No pinned agent or model: the design must work on arms A, B and C, and drop any capability one agent lacks rather than pin it.
- Check the results of record before proposing a diagnosis.

## 4. Step 1: external research

**Goal.** Find the mechanisms that give mobile UI automation the most stability, reliability and repeatability, and the evidence behind each.

**Questions.** The named tools and papers are starting points for the research session to verify. They are unverified here, so treat none of them as fact until a source is read.

| # | Question | Starting points |
|---|---|---|
| R1 | **Synchronization.** How do mature tools wait for "the next screen" instead of sleeping, and how much flakiness does that remove? | XCUITest `waitForExistence` and expectations; Appium explicit waits and XCUITest driver settings for idle and animation cool-off; Espresso IdlingResource; Detox's idle sync; Maestro's auto-wait; Flutter's `pumpAndSettle` |
| R2 | **Interruptions.** How are system alerts, permission prompts and in-app nags handled reliably? | XCUITest UI interruption monitors; Appium auto-accept and auto-dismiss alert capabilities; conditional or optional flows (Maestro `when` / `optional`); seeding app state or launch arguments that skip onboarding |
| R3 | **Animation and timing.** | Disabling animations in tests; settle and quiescence detection; timeouts and back-off; what each costs in fidelity |
| R4 | **Screen identity and intent.** How is "this is the intended screen" decided? | Accessibility-tree signatures and fingerprints; visual classifiers; LLM mobile agents and test-intent oracles (for example AppAgent, Mobile-Agent, AutoDroid, GPTDroid, DroidBot-GPT), with their measured reliability |
| R5 | **Humans in the loop.** | When agents ask; proposal-based clarification; approval gates; the review workflows of self-healing locator tools, and their measured false-heal or false-pass rates |
| R6 | **Repeatability and flakiness evidence.** Do conditional or retry steps reduce flakiness or hide bugs? | Empirical flaky-test studies; async wait is reported as a leading root cause in general and in UI tests. Verify the figures. |

**Rules:**
- Search queries stay generic, with no project, company or user details.
- Cite every claim with its URL and access date, and grade the evidence: primary docs, peer-reviewed, vendor claim, or blog.
- Prefer primary documentation and peer-reviewed studies.
- Rank mechanisms by evidence of stability, reliability and repeatability. For each, say how well it fits LDATm: iOS / XCUITest / Appium 3, a non-adaptive replay, an LLM only at authoring time, and three arms.

**Deliverable:** `docs/research/mobile-test-automation-ldatm-intent-sync-external-research.md`. Follow the shape of `o7-agents-md-external-research.md`: what it is, findings by question, a ranked recommendation, and sources. Mark it indicative.

## 5. Step 2: the quick spike

**Goal.** Take the options the research recommends, work out how each fits the Author loop and the replay, and recommend one direction per decision. The owner chooses; the spike does not.

| # | Decision | What to settle |
|---|---|---|
| S1 | **Wait for the target screen** (item 1) | How the agent states the expected next screen (intent text, anchor rows, a screen signature, or a mix), and who checks it (the deterministic helper, the model, or both). The timeout and back-off. The in-progress query made optional. What happens to SC-9, AC-OA6.1/6.5 (`CQ-AA16`) and AC-NS1. |
| S2 | **Intent judgment and the mid-run ask** (item 2) | What counts as ambiguous. What the human sees: screenshot, candidate rows, the agent's proposal and its reason. The mechanism per arm: a host-chat question for A and B; for C, `canUseTool`, defer and resume, a seventh tool, or the served-form token, and the permission-policy change each needs. Latency and cost per ask. |
| S3 | **Assist steps** (item 3 and the replay answer) | The kinds: wait, dismiss, skip screen, bounded retry. How they are written in the plan and IR, as guarded steps with a trigger query and a bound. How replay runs them deterministically under ADR 0016. Limits, for example no assist that changes app data, and a maximum per step. How they are logged as deviations. |
| S4 | **Deviation review** (item 4) | How authored steps are compared with the prose steps. What the reviewer sees. Approve leads to `authored`; reject leads to `attempted_and_failed` with what reason. Whether to reuse `pass_with_deviation` / AC-H3.3 and the Glance-form token, or build a new gate. |
| S5 | **False-pass guard** (the owner's answer 3) | Every assist and every judgment is flagged with its evidence. The human's call is final. What stops an assist from masking a real defect (F02 and F05 as test cases). |
| S6 | **Measurement** | What to measure offline first: replays of recorded screens, judged without a device. Candidate metrics: k/N repeatability, flake rate, asks per run, human minutes per run, false passes caught. What a later live check would be. |

**Offline material (outside Git):**
- `sources/*.xml` and `author-steps.jsonl` in both AA60 run folders;
- scratch copies in `~/Documents/LDATm-subjects/scratch/aa46-attempt1-*`;
- the Wave 4b runs `runs/run-20261208-15*`.

Any analysis script goes in the session scratchpad or `~/Documents/LDATm-subjects/scratch/`, never in the repository.

**Deliverable:** `docs/research/mobile-test-automation-ldatm-intent-sync-spike.md`. For each of S1 to S6: two or three options, their trade-offs, a recommendation, and the evidence. Then:
- the spec and ADR impact (which criteria change, and which seams are Ask-first);
- the open questions for the owner;
- a proposed route into `sdd-spec`.

Mark it indicative.

## 6. Done when

- Both notes exist under `docs/research/`, cited and marked indicative.
- `python3 -B .cursor/skills/okf-curator/scripts/okf_lint.py` reports 0 warnings and 0 failures.
- The owner has read the spike's recommendations and chosen a direction. Record that choice in `docs/architecture/log.md` (2–4 lines), and route it to `sdd-brainstorm` or `sdd-spec`.
- AA60 attempt 3 stays on hold until the owner says whether the chosen direction changes it.

## 7. Do not

- Change code, specs or tasks in the repository. The spike proposes; specs change only through `sdd-spec` after the owner chooses.
- Boot the simulator, start Appium sessions, run the launcher or call a model for the agent.
- Resume AA60 attempt 3, or edit or approve any intake.
- Put project or user details in web searches, or quote more than short excerpts from sources.
- Treat a vendor claim as evidence of reliability without saying it is a vendor claim.

## 8. Fresh session start (paste this)

> Read `docs/sdd/plans/ldatm-author-intent-sync-spike.handoff.md` first. Do step 1 (external research, `anthropic-skills:deep-research`) and write its note. Then do step 2 (the quick spike, `sdd-brainstorm`, plus `cas-guard` for the arm C approval mechanism) and write the spike note. Follow the handoff's rules: notes only, no repository code change, no live runs, generic search queries. Stop after the spike and bring the recommendations to me to choose a direction.
