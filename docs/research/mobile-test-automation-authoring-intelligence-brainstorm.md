---
type: research
title: 'Adversarial research + brainstorm: smarter LDATm authoring and locator resolution with less model reasoning (POM and 15 supplementary dimensions)'
description: >-
  Stage-1 research/brainstorm answering the owner's question of how the LDATm
  intake -> resolve -> author -> replay pipeline can make authoring and locator
  resolution smarter while spending less model reasoning, tokens and time, with
  replay staying zero-model and deterministic. Adversarially reviews the Page
  Object Model and fifteen supplementary dimensions (memoization, graph/
  shortest-path, deterministic locators, tiered reasoning, vision spend, release
  delta, shared flows, metrics, novelty) against primary external evidence and
  the pipeline's own measured grounding. Black-box: debug packages, accessibility
  tree and pixels only. OSS-subject, pre-gate-1, indicative only.
tags: [mobile-test-automation, research, sdd-brainstorm, ldatm, pom, locator, memoization, release-delta, tokens, adversarial-review]
date: 2026-11-18
status: research/brainstorm (Stage-1), 2026-11-18 — indicative, OSS-subject only, pre-gate-1; not an ADR and not gate-2 evidence
---

# Smarter LDATm authoring with less model reasoning — adversarial research + brainstorm

> **Indicative synthesis on open-source subjects only — never ADR 0018 gate-2 evidence** (AGENTS.md / ADR 0018 G1 & G3). No APP-1/bank test text, screenshot, UI tree, log, authored flow or credential was sent to a model, and no held board or the ADR 0018 spike was touched. Every pipeline number is from the WordPress-iOS capability rehearsal and the 10-test batch on one iOS 18 simulator; all external numbers are web/Android unless stated. This document builds nothing and decides nothing; it is a Stage-1 brainstorm for the owner.

**The question (owner, restated).** How can the LDATm pipeline make **authoring and locator resolution smarter while spending less model reasoning, tokens and time**, keeping replay zero-model and deterministic? Hard assumption baked in: **black-box** — no app source, only the shipped debug packages (`.ipa` / `.app` / `.ipk`), the runtime accessibility tree and screen pixels. The central trade-off is that higher reasoning adds cost and time, so "smart" must mean *more deterministic computation and reuse, not more model*.

**How this was produced.** Six parallel readers mapped the pipeline, its measured data, its constraints and every prior research stance, each fact re-checked against the cited files. Nine external-research tracks then covered all sixteen dimensions, each followed by an independent citation checker (does the source really say it, including the numbers?) and a skeptic who tried to refute every proposal's fit, then an editor applied both reviews; a completeness critic graded coverage and surfaced cross-track contradictions; targeted gap-fill closed the sharpest unknowns. ~50 agents, ~10M subagent tokens. Honesty tags below: **[measured]** = this pipeline's own indicative data; **[external]** = published, mostly web/Android; **[estimate]** = back-of-envelope; **[inference]** = reasoning, no direct source. The research budget ran out mid-way on several tracks, so many absence claims are untested search-negatives, flagged in §13.

---

## 1. Executive summary — the premise inverts

The honest headline is uncomfortable: **the research contradicts the framing of the brainstorm note.** The note reaches for the clever locator-intelligence ideas — Page Object Model, memoization/DP, a graph DB, Dijkstra. The pipeline's own measured data says locator resolution is *not where the cost is*, and most of those ideas are either forbidden by a hard constraint, redundant on an id-dominant suite, or both.

**What the measured data actually shows [measured]:**
- **Locators are easy here.** 43 of 53 authored steps resolve on the top (`id`) rung; 0 of 34 touched controls were unreachable through the tree; amber was 0 of 80 (and 1 of 80 earlier) step records. There is almost no locator fragility to fix on the authoring build.
- **The waste is elsewhere.** Authoring took 8,064 s against 1,212 s of replay (6.7:1). **Three aborted authorings consumed 46% of authoring time** — and all three were *app/data-state* problems (a stuck upload, an empty category list, a missing menu item), none locator ambiguity. Separately, **58–72% of every authored script is re-emitted boilerplate** (driver code, the ladder resolver in 2–3 drifting bodies, a 147-line login), ~53–75 KB of Python the model regenerates per test.
- **There is no baseline.** Tokens, model turns and dollars per test are recorded *nowhere*, so every "saving" in the literature and in this document is unsized until instrumented. By [estimate] spend is ~0.65–2.33 USD/test, **10–40× below** the paper 25 USD stop-loss, so that cap cannot bind; the binding limits are wall-clock, the abort rate, and the monthly per-seat model allowance.
- **Nothing identifies the app build.** Intake records only the binary *path* — no bundle id, version, build number or hash — so there is no key for any memo, cache or release-delta, and the one informal reuse (a script copied with a one-line change) ran with **no build check at all**.

**Therefore the real levers for "less model reasoning" are not smarter locators — they are:**
1. **Stop regenerating boilerplate**: a deterministic observe/act helper that replaces the bespoke probe, plus steps-as-data executed by one shared, versioned engine (removes the 58–72% and the resolver drift).
2. **Stop burning authoring time on data-state aborts**: a zero-model preflight before any model token is spent (attacks the 46%).
3. **Reuse whole unchanged scripts across builds by hash** (carry-forward): an unchanged test replayed on a new build costs **zero model tokens** by construction — the largest steady-state lever, and it needs only build identity.
4. **Instrument first**: none of the above can be justified or verified until tokens/turns/time per test are recorded. Gap-fill confirmed **Claude Code exposes all of it in its headless JSON result** (`usage`, `modelUsage`, `num_turns`, `total_cost_usd`, `--max-budget-usd`, `--max-turns`); Cursor's CLI exposes none per-run but its SDK/hooks/admin API do [external, G3].

Against this, the note's marquee ideas fare as follows (full verdicts in §5): **POM** lowers *repair cost* but not *fragility* (web-only evidence) and model-emitted POM/Robot/Screenplay classes are **rejected** on constraints; a **per-element step memo** is **rejected** (its key is circular and it's redundant with carry-forward); a **graph database** is **rejected** (the graphs are file-sized; the stdlib rule decides it); **Dijkstra/shortest-path** has no measured problem to solve and the published planners re-plan at runtime, which replay forbids. What survives from each is a smaller, constraint-compliant kernel.

The convergent recommendation across all nine tracks is a **measurement-and-plumbing-first** programme: a handful of cheap, zero-model "adopt-now" items (telemetry, build identity, hash seal-and-verify, fail-closed oracle, data-state preflight, one drift replay, and three offline studies over existing artifacts), which de-risk and size a second tier of bigger, sign-off-gated structural changes (shared engine + steps-as-data, observe/act helper, carry-forward, login sub-flow). Everything that puts a model on the replay path, needs app source, or needs cloud vision is rejected outright.

---

## 2. The hard constraints every proposal must respect

These are non-negotiable (sources: the ldatm skill bundle, the hardening spec, ADR 0018/0019/0020, AGENTS.md). Any idea that breaks one is rejected on the constraint, before evidence.

1. **Black-box.** No app source. Only the shipped debug package, the runtime accessibility tree, and screen pixels. (Package *metadata* — Info.plist bundle id/version, the file tree — is fair game; it's the binary, not source.)
2. **Zero-model, deterministic replay.** No model client on the replay path, no runtime self-healing, no automatic script rewrite. A weaker-rung match is **amber**, never a clean pass, and only becomes `pass_with_deviation` through a human, token-bound review.
3. **The model never decides pass/fail.** Verdict and the seven-way cause come from the shared deterministic oracle.
4. **The locator ladder is closed and ordered**: `id > text > structural > offset+under-tap > (local OCR/icon, only for controls the tree can't reach)`. The authored rung is frozen per step; every committed locator must be unique on the live screen.
5. **Flat script + one import.** The artifact is one flat script plus one versioned runtime import (signed-off scope today: *oracle logic only*). Widening shared code needs a new sign-off.
6. **Portable skill prose, stdlib helpers.** Authoring reasoning lives in prose that runs under ≥2 coding agents, not bespoke orchestration code; helpers are stdlib-only Python CLIs; artifact JSON schemas are closed.
7. **Everything app-specific lives outside Git.** Run artifacts, UI trees, screenshots, app-specific locators, scripts and any store live in the subjects workspace; secrets never enter artifacts or prompts.
8. **One human gate** (intake approval); post-intake stages run unattended; no new human loop without a spec.
9. **Regulated target, later.** Nothing about that app reaches a model before the owner authorises it. Top-three architecture characteristics — **reproducibility, security/privacy, verifiability** — outrank cost and throughput.
10. **Vision is local only** (no cloud vision, no VLM at replay).

A recurring consequence: three current facts quietly violate the spirit of #3/#4 and must be fixed before any reuse is safe — the oracle **passes on empty evidence** (fail-closed needed), the vendored-runtime hash is **recorded but never verified**, and the ladder resolver is **re-emitted per script in 2–3 drifting bodies** so "0 amber" cannot be read as "no deviation".

---

## 3. Per-dimension verdicts (D1–D16)

Compact adjudication; the recommendation tier (§4) is deduplicated across dimensions.

| Dim | Topic | Verdict in one line |
|---|---|---|
| **D1** | Page Object Model | POM cuts *repair cost*, not *fragility* (web-only); **model-emitted POM classes rejected**; keep the transferable kernel — one home for a locator via steps-as-data + a reverse index. |
| **D2** | Memoization / DP of resolved steps | Per-element memo **rejected** (circular key, redundant with carry-forward, ~0 saving on id-dominant suite). Reuse belongs at **whole-script** grain (carry-forward, adopt) + login sub-flow. True DP structure exists only in path planning, which isn't needed. |
| **D3** | Greedy fallback | **Keep** greedy "highest unique rung now" as the primary path (it already is); add a live `match-count==1` deviation check so a find-first resolver can't tap the first of two and stay green. |
| **D4** | Graph DB / screen graph | Graph **DB rejected** (graphs are file-sized: 117 nodes to ~725 states; stdlib rule decides it). Screen **graph deferred** — no measured navigation problem; if ever built, canonical JSON per build, in-process search. |
| **D5** | Shortest-path (Dijkstra) | **No measured under-specified-step problem.** Published planners re-plan/restart at runtime (forbidden by replay). Keep only as spec clauses of a deferred store: VERIFIED edges only, integer-hop cost, content-derived tie-break. |
| **D6** | Deterministic locators / self-healing | Deterministic synthesis **already exists** (the resolve studio's tap→rung). Runtime healing **rejected** (false heals documented). Offline reviewable repair = a **read-only miss/deviation diff first**; a repair lane is deferred until drift is measured. |
| **D7** | State signature / keying / invalidation | No static signature is correct (states 1→145 by criterion). The real key is **build identity** (adopt). Screen signature **deferred**; note the "skeleton hash excluding text" leaks because iOS `name` = label when no identifier is set [G1]. |
| **D8** | Black-box crawling | **Rejected** (crawlers saturate ~22–40% on real apps, iOS tooling archived/beta, 0 reachability problem here). Take a **passive screen census** from captures already on disk instead. |
| **D9** | Tiered reasoning / cascade | **Rejected.** No reliable accept/escalate signal (model confidence is noisy; a fixed floor is unvalidated); routers barely beat a single model. Collapses to deterministic-helper-gated states + **one pinned model/effort**. |
| **D10** | Vision-vs-structure spend | Subject is **already structure-first**; headroom ~0. Local grounding model **rejected** (no need; wrong points become valid locators). Vision stays local; record a pixel-to-model policy for the regulated app. |
| **D11** | Determinism / flakiness | Async wait is the top flake cause [external]; here **stalls cost time, not verdicts**. Cheap wins: offset rung must not short-circuit (wait for the authored rung); pin and record driver settings. |
| **D12** | Shared common-flow library | Login as a **hash-pinned sub-flow / setup profile** — the case is **security** (agent off the credential screen), not tokens (login is 7–11% of emitted lines). Pre-grant/reset permissions out-of-app; **restored logged-in state rejected**. |
| **D13** | Metrics / evaluation | The hinge of the whole study — **adopt telemetry first**. Metric set: cost-of-pass, pass^k, tokens/time per step, fragility ratios. Small-n ablation: Phase-A baseline, then one mechanism at a time with guard metrics. |
| **D14** | Patterns beyond POM | Screenplay/Robot rest on **argument only**; keyword suites rot (~39% cloned lines). The convergent shape is **steps-as-data run by one shared engine**, not classes. |
| **D15** | Novelty / patents | Every mechanism is prior art (products + patents + academic). The only differentiation is a **governance posture** (the combination), low confidence. Near grants: Progress US11709768B1 (ladder+repair), Smartlytics US12572452B2 (screen graph), Tata Elxsi US20250321870A1 (hash cache). Note + counsel reading list; no novelty claim. |
| **D16** | Release-delta re-authoring | **Build identity → carry-forward by hash → one drift replay → human classification of new-build failures.** Static binary diff for test-selection **rejected** (no method→screen map off a black-box iOS package; skipping tests breaks verifiability). The 20–30%/release placeholder is **unmeasured** and unit-dependent. |

---

## 4. The adversarial Page Object Model review (D1 / D14) — what the note specifically asked for

The note asked for an adversarial review of POM for LDATm's black-box, zero-model-replay, native-app artifacts. Verdict:

**What POM actually buys, measured [external, web-only].** The only quantified evidence is Selenium/web, 2013–2020, from one research group. One industrial case: repairing a changed release took **124→43 min and 90→11 changed lines** for 25 tests with page objects vs without — a real *repair-cost* win. But **all 25 tests failed in both suites**, mostly because auto-generated IDs shifted: POM lowered the *cost* of repair, **not the fragility**. A controlled experiment (36 participants) found page objects *raise* authoring time at 10–20 tests; the 10× break-even is a simulation and not significant — only page objects that cost nothing to build pay off, and the saving tracks *reuse level*, not the pattern. In a six-app study, break-even in calendar time ran 1y10m to 8y. **No native (XCUITest/Espresso/Appium) measurement exists.**

**Why POM fights LDATm specifically.** The central tension the note intuited is real: POM is stateful, object-oriented class code, but LDATm deliberately emits a **flat, zero-model** script with a frozen per-step rung. Generating a class layer means (a) many imports (breaks constraint 5), (b) design reasoning pushed into per-agent generated code (breaks constraint 6), and (c) shared mutable state and locator-list alternates that invite exactly the runtime fallback the amber rule forbids. Empirically, **model-written page objects scored 32.6–54% method accuracy** and tests generated against a page-object API call non-existent methods [external]. So: **model-emitted POM / Screen Object / Robot / Screenplay classes are rejected** — on constraints first, with the measurements as support.

**The transferable kernel.** The one POM property with measurement is *repair locality* — "one changed element is one repair." You get that **without classes** by: (a) making steps **data** in a table executed by one shared interpreter, and (b) a **reverse locator index** derived on-demand from the step tables (no persistent store to rot). That is the honest residue of D1, and it merges with D14's finding.

**D14 (beyond POM).** Screenplay and Robot/Screen patterns rest on *argument and experience only* — no measurement in any source opened. Keyword-driven suites **rot without tooling** (~39% cloned keyword lines, up to 27% dead code in one bank suite). Flows-as-data (Maestro-style nested flows) is the live idea, but the nearest open-source analogue **relaxed its own "no conditionals" rule** in 2026 because linear recordings broke on optional screens — a caution against an over-rigid step format. **No head-to-head of constrained step-data vs free-form code for LLM-authored UI tests exists.** The convergent shape across five tracks is therefore **steps-as-data + a shared, separately-hashed engine**, decided as a *runner decision* (a spec + ADR, relating to ADR 0016's pinned interpreter and ADR 0020's device-driver port), not a quiet widening — and justified primarily by **verifiability** (today the model-emitted script builds the very records and evidence the oracle consumes, and the oracle passes on empty input), with the ~20% token saving as a secondary, unmeasured benefit. Gap-fill confirmed **no published head-to-head** of constrained step-data vs free-form code exists, so that saving stays an estimate and the case for the step table is **determinism/verifiability**, not tokens [G4]. Two cautions carry over: a strict output format can degrade reasoning *unless the author reasons in prose and then serializes* (reason-then-serialize preserves quality), and declarative engines are **stronger** on waits and optional dialogs but **weaker** on general branching/loops — so the step schema must keep a bounded conditional and not over-constrain [G4].

---

## 5. Ranked recommendations (deduplicated across all tracks)

The same options recur across tracks; here they are merged, with the pipeline stage they touch and the constraints they engage. Scores were assigned per-option by the research as {authoring-cut, replay-gain, black-box-fit, complexity, governance-risk}; the tier reflects the editor-reviewed consensus.

### Tier A — Adopt now (cheap, zero-model, no sign-off beyond a closed-schema bump)

| # | Item | Stage | Why |
|---|---|---|---|
| A1 | **Authoring telemetry**: tokens/turns/USD + a time-split (observe / probe / script / verify) per test, written by a helper (not the model) to a closed-schema sidecar outside Git. | author / report | Every saving in this study is unsized; nothing is recorded today. Claude Code exposes it in headless JSON [G3]; record "not exposed" for Cursor per-run and backfill from its SDK/admin. **Prerequisite for everything in Tier B.** |
| A2 | **Build + environment identity at intake**: bundle id, version, build number, a *canonical tree* SHA-256 of the package (an iOS `.app` is a directory — hash the sorted file tree, signature dir separate), plus reset-script hash, seed fingerprint, driver/WDA versions and locale/font/appearance pins. Re-hash before every install; mismatch → `environment` cause. | intake / replay | No artifact identifies the build today; it's the key for every reuse/delta item and closes the "unchecked copied script" hole. Confirms the on-hold spec's binary-SHA item and ADR 0018 F2. |
| A3 | **Deterministic hash seal-and-verify**: a helper hashes script + vendored runtime + step table at author-end and *verifies* them before replay, refusing to start on mismatch. | author-end / replay-start | Today the runtime hash is recorded and **never checked** (pip/Go fail closed; LDATm doesn't). Makes constraint 5's "recorded hash" real. |
| A4 | **Fail-closed oracle**: a missing terminal-signal definition, unknown rung name, or a step record without an `amber` field becomes a non-pass, not a pass. | replay (oracle scope) | Verified in the workspace: empty evidence currently **passes**. Makes constraint 3 hold by code, not prose. (Changes the runtime hash → re-rehearsal for bound tests.) |
| A5 | **Zero-model data-state preflight** at provision: reset-script exit code, UI-observable seed asserts (list non-empty, menu item present), a backend write-canary where a test backend exists, `simctl addmedia` + count. Fail fast with cause `data`/`infra` **before** any model token. | provision | Attacks the largest measured waste (46% of authoring time, all app/data-state). UI-observable assert is the black-box default; a backend read-probe is a per-subject extension needing owner authorisation. |
| A6 | **One cross-build drift replay**: replay today's green scripts, zero-model, against 2–3 adjacent builds of the OSS subject; tabulate break by rung and cause. | replay | Replaces the **unmeasured 20–30%/release placeholder** with a real number; sizes every D16 item. ADR 0018 E4 already charters one drift replay. |
| A7 | **Retro-measure the batch already run** from agent transcripts (counts only, outside Git). | — (offline) | A near-free scenario-(a) token baseline; tests whether code emission or device wait dominates the 621 s mean. |
| A8 | **Three offline studies over existing run folders** (zero model, zero device): (i) would-be **hit-rate / cross-test overlap**; (ii) **false-merge/false-split** of screen-identity definitions; (iii) how many `id` rungs equal the `label` (the "43/53 is an upper bound" question [G1]) and how many committed ids/labels recur across screens (wrong-screen-green exposure). | — (offline) | These gate whether the memo, catalog, graph and screen-anchor ideas are worth specifying *at all* — at no cost. |

### Tier B — Adapt under a spec / sign-off (bigger, but the real token levers)

| # | Item | Stage | Why / caveat |
|---|---|---|---|
| B1 | **Deterministic observe/act helper** replacing the bespoke probe: a stdlib CLI attached to the live session returns a candidate table (type, id, label, live match-count per rung, id==label flag) and performs one action, writing a helper-owned step record. | author | The largest *emitted-bytes* lever (the probe is 456–947 lines/test). Must share one resolver with the resolve studio and replay; exact queries only, ties reported ambiguous. Token saving is an [estimate] (−38% to −58%) until A1. |
| B2 | **Steps-as-data + one shared, versioned engine** (resolver, waits, step loop, sub-flow call), oracle kept pure and separate, driver behind a thin adapter, a conformance corpus gating every engine hash. | author / replay | Removes the 58–72% boilerplate *and* the 2–3 drifting resolver bodies, making amber trustworthy. **One sign-off** (relate to ADR 0016/0020); a template that merely stamps the common body does **not** dodge that sign-off (it's widened shared code by copy). Interim: flat script + a conformance **lint**. |
| B3 | **Whole-script carry-forward by hash** across builds: a stdlib CLI copies a prior green script into a new run only when prose-hash + script-hash + runtime-hash match; replay on the new build is the only validity; green stamps the build, amber/fail routes to human review or re-authoring. | lifecycle router / replay | An unchanged test on a new build costs **zero model tokens** — the biggest steady-state lever. Needs A2. Acceptance bar = the normal profile's green (rehearsal: 3 consecutive, retries counted), **not** one green — a recorded trace is evidence of one execution (32/78 obsolete actions still executed in one study). Build hash is a **validity stamp**, never part of a lookup key (debug rebuilds change the hash every time). |
| B4 | **Login (and later go-to-screen) as a hash-pinned sub-flow / per-app setup profile**, stored outside Git, vendored per run, bound to the build hash; UI-driven on every run. | author / replay | The case is **security** (agent off the credential screen), not tokens. No library/lookup/promotion loop until ≥2 distinct shared prefixes are measured. The interim form is a helper-stamped, hash-linted login block; the full form needs B2's engine. |
| B5 | **Resolver wait discipline**: never emit an offset slot *beneath* a stronger authored rung; poll the authored rung to a deadline defined as wall-time **plus** a minimum completed-poll count (so one stalled lookup can't eat the deadline); offset stability on the target (under-tap + rect), not whole-snapshot. | replay | Fixes a latent same-build defect (a stored offset returns at once and never waits). Cheap in prose now; verifiable once B2 lands. |
| B6 | **Per-step positive screen anchor**: a small required/forbidden id set per step, checked before the ladder, used only to separate "wrong screen" (app/data) from "locator gone" (test) in cause classification. | author / replay | The minimal, graph-free slice of the screen-graph design; ADR 0018 condition 8 already requires it for "absent". Better cause separation is the plausible gain given the failures were app/data-state. |
| B7 | **Read-only deviation / miss-triage diff** in the report stage: for an amber or `test`-cause step, show the authored locator, what resolved, and the tree delta (id present/absent/duplicated, label/type changed) with a drift class. **No accept action, no script mutation.** | report | The constraint-compliant form of the "missing offline reviewable repair step". A real repair lane is **deferred** until A6 sizes it, and must use a *discrete* rule (ladder + uniqueness), never weighted similarity (patent-adjacent CN116627807B; documented false repairs). |
| B8 | **App-specific strings out of the shared oracle** into a hashed, out-of-Git app pack. | replay (oracle) | The runtime cause-classifier today hardcodes subject-app strings — tolerable for OSS, **impossible for the regulated app**. Prerequisite for ever pointing the runtime at that app. |
| B9 | **Explicit per-app element catalog / app pack** (named anchor + control → ladder slots), written from green runs by a helper, used only as a **hint** (every use re-walks the full ladder + live uniqueness). | author | The reviewable kernel of the rejected memo. Build it *with* B8's app pack, after A8 shows cross-test sharing is above the current ~1.4 factor. |

### Tier C — Defer (revisit after Tier A measurements)

Screen graph + path search (D4/D5) — no measured navigation problem; **per-element resolved-step memo** beyond carry-forward — circular key, redundant; **element catalog as a persistent store** — sharing factor ~1.4, drift unmeasured; **attribute-drift check** on strong-rung false-greens — real gap but incidence unmeasured, count it in A6 first; **session bootstrap** for probes (warm logged-in session) — prerequisite measurement (probes/test) missing; **local OCR rows** in the candidate table — no need on this subject.

### Tier D — Reject (hard)

Model at replay / runtime self-healing / "AI only on failure" (breaks 2,3,9,10); **model-emitted POM/Robot/Screenplay classes** (breaks 5,6); **third-party flow runtime as the replay artifact** (verdict leaves the oracle — but note this is *also* ADR 0018's shape-A, measured by E4, so this rejection is **not** gate-2 evidence against it); **resolved-step memo** (circular key); **graph database** (stdlib rule; file-sized graphs); **local grounding model** as a synthetic tap (wrong points become valid locators); **learned model router / cascade** (no accept signal, not the pipeline's layer to own); **restored logged-in state** (credential blob, breaks the fresh-install profile); **static binary diff for test-selection** (no method→screen map off iOS; breaks verifiability); **stand-alone crawler** (saturates low, no permitted consumer); **embedding/similarity retrieval** of any memo (non-reproducible, poisoning surface); **cross-platform per-step shape now** (no schema to reserve a slot in; the on-hold spec already covers it).

---

## 6. The seventeen cross-track contradictions, resolved

The completeness critic found 17 places where tracks disagreed. Adjudications (these *are* the brainstorm's design decisions):

1. **Template-stamp vs sign-off** → a template that stamps 58–72% of every script **is** widened shared code; it does *not* dodge the constraint-5 sign-off. Do B2 properly, or keep flat + a conformance lint. (economics is right.)
2. **Page-source shrinking** → `pageSourceExcludedAttributes` / `mobile: source excludedAttributes` is the **safe, output-only** lever: it trims the *dumped* source (and can cheaply drop text, which is what makes a skeleton-hash-excluding-text affordable) while element lookup runs through XCTest query APIs, not the serialized XML [G2]. But **keep `visible`** (excluding it removes the signal a uniqueness check reads, and the docs never guarantee lookup-neutrality), and treat `snapshotMaxDepth` (default 50, cap 62), `snapshotMaxChildren` and `useFirstMatch` as **off-limits** — they change reachability and uniqueness, so they'd redefine "unique on the live screen". Pin identically for author+replay and record. (The recurring 15 s stall is XCTest's internal accessibility-snapshot IPC timeout, *not* a tunable — depth/children caps only lower the odds of hitting it [G2].)
3. **Output tokens/test (15–21K vs ~35K)** → both are [estimate]; **unresolved until A1/A7**. Don't quote either as fact.
4. **Stop-loss as the abort remedy** → the aborts averaged ~21 min, **under** the 60-min cap, so the cap never fires. Replace with A5 (upstream preflight) + a per-step **no-progress / fixed-attempt** bound — **not** a step-normalised budget (it would kill legitimately slow 39–77 s steps).
5. **Data-state preflight scope** → **UI-observable assert is the black-box default** (transfers to the regulated app); a backend read-probe is a per-subject extension needing owner authorisation. At replay, **record-and-run**, don't gate — so real app evidence can outrank a stale probe.
6. **How much preflight recovers** → only ~1 of 3 aborts is plainly backend-data; combine A5 with the no-progress cap; **don't claim the full 46%**.
7. **Persistent element catalog** → **defer** (Tier C); use B7's non-persistent reverse index now.
8. **Build hash as key** → build identity is a **validity stamp** (demote-and-revalidate), **never a lookup key** — a hash-keyed store never hits on a new debug build (hash changes every rebuild). (economics is right.)
9. **Identity-mismatch vs carry-forward** → reconciled: identity is checked against the **new run's own intake**; carry-forward deliberately replays N's script on N+1 and the *replay verdict* is the validity. "Refuse on mismatch" applies to a copied intake from *another* run, not to carry-forward.
10. **Carry-forward acceptance bar** → the **stricter** bar wins: the normal profile's green (rehearsal = 3 consecutive, every retry counted), carried script still subject to amber + human review; one green is not proof. (release-delta is right.)
11. **Repair matching rule** → **discrete** rule (ladder order + uniqueness), never weighted similarity; route via B6/human classification, not a bare `test` cause.
12. **Sub-flow reuse shape** → **one setup profile per build now** (login); no library/lookup/promotion loop until ≥2 shared prefixes are measured.
13. **System alerts** → **prevent** at provision (grant/reset permissions before launch) + an explicit, author-time `alert` step kind; **defer** any cross-test handler table until a measured interstitial failure; a fired handler is **amber**.
14. **Probe-replacement architecture** → one **session-attached observe/act helper** (B1) — *not* a pass-through that mediates model-written probes, and *not* a helper that walks the whole step table. Built on the existing resolve bridge.
15. **Screen fingerprint** → **none computed now**; persist raw page source so any signature is computable/calibratable offline later. The "strike = fingerprint unchanged" and "prefix memo until signed identity" ideas all wait on a signed screen identity that doesn't exist.
16. **Inputs for the offline studies** → the replay contract persists **no tree**; only the optional resolve stage saves page sources (used 0/10). A8 runs on what resolve captured + probe distilled tables; richer studies need B1/a capture to persist raw page source.
17. **Telemetry granularity + USD** → **per-test totals** (per-step derived); Claude Code exposes per-test usage in headless JSON [G3], Cursor none per-run; **USD can't bind** (~10–40× below $25), so wall-clock + seat-month allowance are the real limits — record USD where exposed, don't enforce it.

---

## 7. Reconciliation with the internal prior designs

- **Screen-graph design** (skeleton hash of `(type, accessibility-id)` excluding text; distinguishing-element set; relational store, graph-DB rejected; per-version UNVERIFIED flip; LLM greedy discovery loop). **Graph-DB rejection CONFIRMED** (graphs file-sized; the one external graph-DB user is a model-in-the-loop agent). **Skeleton hash REFINED/weakened**: because iOS `name` = label when no identifier is set [G1], the hash does **not** actually exclude text and will split on data. Gap-fill sharpened the double bind [G6]: dropping text *reduces* false-splits (text drives state explosion — CALM's L2 result) but *causes* false-merges precisely on screens that differ only by a present/absent control — i.e. the empty-vs-populated-list and missing-menu-item states that caused the measured aborts. The only published fix is **adaptive refinement** (CALM/APE), which the pipeline rejects *and* which in those systems needs static APK analysis or a planted file (a black-box violation). No published false-merge/split *rate* exists on any accessibility tree, and **none on iOS at all**. So: use a **distinguishing-element set** (the minimal form is B6's per-step anchor; Trailblaze's deterministic required/forbidden sets with no similarity threshold are the iOS-plausible analogue), hash secondary, and defer any computed signature. **Per-version re-verification CONFIRMED in spirit but not worth building now** — a carried replay (B3) re-verifies exactly the edges the suite walks, at zero model cost, and the amber rule already detects drift. **Discovery loop CONTRADICTED/superseded** by an enforced exploration cap; human-derived knowledge beat autonomous exploration (84.4% vs 73.3%) [external]. The recorded defects (tied edge costs; deep-link splice) found no external fix — keep the fixes (integer-hop cost, content-derived tie-break; deep links as path *origins* only) recorded in the deferred design.
- **Memory design** (exact-match procedural skills, zero model on a hit, write-back after green replay, demotion on version bump, no embedding auto-selection, named-human promotion). **Mechanism CONFIRMED, payoff here DOUBTED.** The per-element memo key is **circular** (forming it needs the id/label you'd be looking up) and same-build fragility is ~0, so it's deferred behind A8; "zero model calls on a hit" overstates it (the model still names the key); write-back needs the **named-human approval** the memo design already requires, because oracle-green is *self-graded* here (the model authors the evidence the oracle reads). The exact-match-only, no-embedding rule is **stricter than the literature and correct** for reproducibility/privacy.
- **On-hold spec** (sub-flow call, system-alert handler, element catalog, binary SHA-256). **Binary SHA CONFIRMED and pulled forward** (A2) — refined to a canonical *tree* hash. **Sub-flow call CONFIRMED** (B4) with the documented error-propagation risk. **Alert handler CONFIRMED in concept, narrowed** (#13). **Element catalog = the deferred B9/the rejected memo under another name.**
- **Un-gated runtime self-healing (rejected)** — **CONFIRMED** from every direction (false-heal rates, write-back of wrong selections, vendor warnings; even vendors who ship it flag a wrong cached action as worse than a slow one). The **missing offline reviewable repair step** is CONFIRMED as the right shape but its prerequisites don't exist yet → B7 forensics first.
- **Older tier cascade with a 0.85 confidence floor** — **CONTRADICTED on the floor**: model/OCR confidence is noisy and over-confident; a fixed numeric floor has no external calibration and must not gate anything verdict-bearing. The *order* (stored → tree → model) survives; the floor does not.
- **20–30%/release drift placeholder** — **NOT SUPPORTED and NOT REFUTED**: it's unit-dependent (matches "releases needing some repair" ~18–29%, far exceeds "scripts broken/release" ~3–4% of methods). Replace with A6's measurement; the researcher's inferred 5–15% is equally untagged.

---

## 8. Novelty / patent posture (D15)

Technical-overlap only; **not legal advice**; keyword-only search on one database with 503s, so a weak negative on the gaps. "Resolve-once-then-replay-from-cache" is a **commodity pattern** (Trailblaze, Arbigent, Momentic, GPT Driver, Midscene, QA Wolf). **A degraded-pass status already exists** (Trailblaze `PASSED_WITH_SELF_HEAL`, testRigor "fixed-by-ai"), so the amber rule alone is **not novel**. Near grants for counsel to read first, ordered by jurisdiction/status: **US11709768B1** (Progress — two identifier types, fallback, *repair during execution*; closest to the ladder + weaker-rung detection *already shipped*), **US12572452B2** (Smartlytics — mobile screen graph + path to a mapped node + a human-teaches-by-selecting training mode), **US20250321870A1** (Tata Elxsi — hash-keyed response reuse + an LLM-built app-description map), plus CN context (CN116627807B weighted-similarity repair, CN115098362B page-graph path planning). Academic repair (ATOM→TUSR) and memory/graph agents make each mechanism non-novel on its own. **No patent found** on version-delta carry-forward or LLM-generated flow libraries (weak negative). Recommendation: a short **descriptive position section appended to the existing [patent-landscape note](mobile-test-automation-genai-patent-landscape.md)** (mechanisms are prior art; the posture is the difference; no novelty claim), plus a counsel reading list — note that engineering docs analysing overlap with named patents are discoverable, so keep the repository record descriptive. The differentiating report fields (authored rung, resolving rung, amber, rung/cause breakdowns) already exist; `carried_forward` arrives with B3.

---

## 9. What to measure first (the whole point)

Because nothing is instrumented, the correct next move is **not to build the clever parts** but to run the cheap, zero-model studies that tell us which clever parts (if any) earn their place:

1. **A7** — retro-measure the batch (where does the 621 s go: emission vs device wait?).
2. **A1** — turn on telemetry going forward (Claude Code headless JSON [G3]).
3. **A8** — the three offline studies (hit-rate/overlap; screen-identity false-merge; id==label share + wrong-screen exposure).
4. **A6** — one drift replay on a second OSS build (kills or confirms the 20–30% placeholder; sizes all D16 work).
5. **A5** — the data-state preflight, checked against the three known aborts.

Those five, plus A2/A3/A4 (identity, seal-verify, fail-closed — pure hardening), are the entire near-term programme. **Only then** does the owner have the numbers to decide the Tier-B sign-offs (the shared engine, the observe helper, carry-forward, the login sub-flow). If A8 shows cross-test sharing near the current ~1.4 factor and A6 shows low drift, half of Tier B/C is moot and the honest answer to "make locator resolution smarter" is "it already is — spend the effort on boilerplate emission and data-state aborts instead."

## 10. Open questions for the owner

- **Sign-off scope**: will one sign-off cover a shared engine as a module beside the pure oracle (contract reworded from "one import" to "step file + pinned modules"), and does the owner accept the ADR-0018-gated thin-interpreter shape arriving through the OSS rehearsal rather than the spike?
- **Where may stores live** for the regulated app (memo/catalog/graph/ledger), who may read them, retention, single writer — before any store is specified.
- **May build identity (bundle id/version) be projected into the verdict** and so into chat, or must the report print an alias/hash?
- **Backend access** for seed asserts / write-canary on the regulated target — available, and under what authorisation?
- **Which coding agent** will be authorised for the regulated app (it may be neither studied agent), and what is the per-test cost there as tests-per-seat-month?
- **Carry-forward re-approval**: does a carried script need the named-human authored-test approval again on a new build?
- **Identifier stability**: will the app team keep accessibility ids stable (and add them where missing) and supply a per-release change list — the single highest-leverage input, since ~80% of steps ride the id rung?

## 11. Sources, honesty and limits

- **Internal grounding** was re-checked against the ldatm skill bundle, `_ldatm/` helpers and schemas, the ADRs, specs and prior research docs; load-bearing facts carry file:line in the working notes. All pipeline numbers are **one OSS app on one iOS 18 simulator, 10 tests** — indicative, never gate-2 evidence.
- **External evidence** is overwhelmingly **web or Android**; no published robust-locator, repair, crawling, memory or flakiness result was found on native **iOS Appium** trees. Transfer to iOS is inference. Load-bearing externals, citation-checked: POM repair cost (Leotta et al. 2013), ROBULA+/Similo locator robustness (web, corpus-dependent 8–35%), memory reuse (MobileGPT −62.5%/−68.8% on 80 tasks *against the authors' own baseline*; AutoDroid's shortcut wrong 25%), cascades/routers (FrugalGPT, RouteLLM, a 2026 benchmark), structure-vs-pixels (within seed noise, representation drives cost), mobile fragility (Coppola et al.; ~3.6% methods / ~15% classes per release on open-source Android), source-free repair (METER/GUIDER — both depend on **cloud OCR**, which constraint 10 forbids), the XCUITest `name`=label fact [G1] and the two coding agents' telemetry [G3].
- **The research budget ran out** mid-way on most tracks; many absence claims are **untested search-negatives**. All six gap-fill threads have since completed and are folded in above: **G1** (iOS `name` = identifier-or-label), **G2** (`pageSourceExcludedAttributes` is safe to shrink; depth/children/first-match are not; the 15 s stall is a non-tunable XCTest IPC timeout), **G3** (Claude Code exposes full headless telemetry, Cursor none per-run), **G4** (no constrained-vs-code head-to-head exists; the step table is justified on determinism, not tokens), and **G6** (no iOS screen-identity false-merge rate exists anywhere; text-free identity is a genuine double bind). **G5** (data-state preconditions) returned no substantive external evidence, so A5's preflight rests on this pipeline's own measurement, as stated.
- **This document decides nothing and builds nothing.** It is the Stage-1 brainstorm the note asked for; the Tier-A measurements and any Tier-B sign-off are the owner's call.
