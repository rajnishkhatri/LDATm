# Handoff — `ldatm-author` observe/act + finished-state (D0 → D1+D4)

**Date:** 2026-12-03. **Start the next session here with `/sdd-spec`.** Do **not** implement in that session until Stages 2–4 are signed off.

Governance (unchanged): OSS / synthetic subjects in `~/Documents/LDATm-subjects/` only. No ADR 0018 spike, no APP-1 / bank data, no held task. Every OSS number is **indicative — never ADR 0018 gate-2 evidence**. `tooling/ldatm-authoring-skill/` stays byte-frozen. The `tooling/ldatm-skills-bundle/ldatm-*` skills and `_ldatm/` helpers are in scope. Do not print `.env`.

`HEAD` on `main` at handoff write: `a182346` (local main was ahead of `origin/main`; other uncommitted work may exist and is unrelated unless the owner folds it in).

## Why this work exists

Stage-3 (`ldatm-author`) dominates pipeline wall-clock (indicative OSS runs ~837–1420 s). Fixed overhead dominates step count; ~91 % of resolved rungs are already `id`/`text`. Self-reported `author-meta` clocks are untrusted (AC-MB4 exists because models type start==finish and understate the observed window). Accuracy pressure is separate: earned PASS must stay finished-state gated (AC-H1, eval F04), so a speed track must not mint toast-only / spinner-blind greens.

Stage-1 brainstorm (this conversation) built a D/R/P MECE pyramid of `ldatm-author`, ran five external-research tracks, and ranked Stage-1 **directions**. The owner chose:

> **D0 → D1 + D4**, with measurement/logging so later **direction D5** (shared versioned step engine) can be sized without re-instrumenting.

## Naming collision (read once)

Two parallel id spaces appear in the canvases. Specs and tasks MUST label which space they mean.

| Space | Ids | Meaning |
|---|---|---|
| **Stage-1 directions** (chosen sequence) | Dir-D0 … Dir-D6 | Work packages from the research-synthesis table |
| **MECE leaves** (pyramid) | Leaf-D1…D9, Leaf-R*, Leaf-P* | Atomic ownership slices inside `ldatm-author` |

**Chosen package mapping:**

| Direction | Title | MECE leaves in scope | Intent |
|---|---|---|---|
| **Dir-D0** | Mechanical hygiene | Leaf-D6, Leaf-D9 | Hardware/helper-enforced stop-loss + helper-owned stamps/clocks |
| **Dir-D1** | Observe/act helper | Leaf-D3, Leaf-D4, Leaf-D5 | Deterministic session attach + candidate table + settle/act CLI |
| **Dir-D4** | Finished-state authoring contract | Leaf-P4, Leaf-P5 (+ Leaf-D7 wiring fields only as needed) | Accuracy track: terminal UI proof + spinner/negation + honest server checks |

**Explicitly out of this spec (defer, do not silently pull in):**

| Direction | Why deferred |
|---|---|
| **Dir-D2** (Seam A: reason-then-serialize + flat-script compiler) | Needs stable observe/act step records first |
| **Dir-D3** (hash-pinned login + exact carry-forward) | Needs trustworthy stamps; security + reuse, not the first wall-clock cut |
| **Dir-D5** (Seam B: shared versioned step engine) | Needs measured baseline after Dir-D1; ADR relating 0016/0020 if reopened |
| **Dir-D6** (local ranker / Prune4Web-style scorer) | Only after Dir-D1 baseline; recall@k must stay 100 % with full-table fallback |

Seam preference already decided at Stage-1: **Seam A** (IR → stamp flat `<slug>.py` + one `replay_runtime` import) preferred over Seam B for any later compiler work. **CQ-H1 stays in force** for this package: flat script + shared oracle; no POM emit; no session-blob restore; no semantic carry-forward.

## Problem statement for `/sdd-spec`

Reduce Stage-3 authoring wall-clock on OSS subjects by moving XML dump / session / settle work out of the LLM loop into a deterministic observe/act helper shared with `resolve_studio` semantics, **while** tightening the finished-state authoring contract so speed changes cannot weaken AC-H1 / F04. Instrument helper-owned phase metrics so before/after Δ is measurable and a future Dir-D5 ADR can compare against this baseline without new plumbing.

## In-scope outcomes (what the spec must make testable)

### Dir-D0 — hygiene (ships with the package; no ADR)

1. **Leaf-D6:** Mechanical circuit breaker for authoring (3-strike / 8-min per step, stage cap) enforced by helper/session wrapper — not agent self-count (AC-MB5.4 observable today is only a `failure_reason` prefix).
2. **Leaf-D9:** Helper-owned `author-meta.json` finalizer: monotonic UTC stamps, `runtime_sha256`, `rung_counts` derived from committed steps — never model-typed clocks as the measurement source (AC-MB4 remains the verdict window; helper stamps are additive telemetry, not a replacement that reintroduces trust in model fields).

### Dir-D1 — observe/act (time track)

1. **Leaf-D3:** Deterministic session attach / reuse against `intake.json` (reset/install/privacy/WDA) so the authoring agent does not re-emit probe session boilerplate per edit.
2. **Leaf-D4:** Observe CLI: safe page-source fetch + uniqueness-indexed **candidate table** (exact queries; ties → ambiguous; keep `visible`; no `useFirstMatch` / uniqueness-redefining Appium knobs). Share ladder semantics with `resolve_studio.py` / replay.
3. **Leaf-D5:** Act CLI: one tap/type/scroll + deterministic settle (authored-rung poll with **min completed polls + deadline**; offset must not short-circuit a stronger authored rung; ADR 0019 crop only after rungs 1–4 miss).
4. LLM may **choose among verified candidates** (Leaf-P2 remains model-owned) but MUST NOT invent unverified selectors.

### Dir-D4 — finished-state (accuracy track)

1. **Leaf-P4:** Authoring contract for terminal UI proof: positive finished-state signal **and** in-progress / spinner negation where the prose claims completion; collection counts when prose asserts N items (AC-H1.1 / AC-H1.2 / F04).
2. **Leaf-P5:** Declarative / parameterized server-side check descriptors where prose requires write verification; honest `not_checked` when unchecked (AC-H1.3).
3. Skill-prose checklist (and any schema fields the helper/stamp needs) so false greens from toast-only / API-only oracles are rejected at author time when possible, and fail-closed at replay if not.

### Measurement / logging (required — enables future Dir-D5)

Instrument **helper-owned** artifacts under the run folder (subjects workspace, outside Git). No coding-agent transcript scraping; no token/USD requirement (owner dropped usage telemetry 2026-11-19 — see measurement-baseline + usage-telemetry feasibility). The next session's clarify pass may name the exact filenames/schemas; the **claims** below must survive into EARS criteria:

| Metric family | What to record | Why |
|---|---|---|
| **Phase clocks** | Helper stamps for observe / act / settle / emit (or equivalent phase buckets), UTC + duration_s | Before/after authoring Δ without model-typed time |
| **Observe** | Candidate-row count, ambiguous-tie count, page_source_s, observe wall time | Sizes Dir-D1 table cost; baseline for any later ranker (Dir-D6) |
| **Act / settle** | Polls completed, settle wait_s, whether deadline hit, rung that became unique | Replaces sleep-ceiling waste with measured settle; Dir-D5 comparator |
| **Selection** | Chosen candidate id + authored_rung + match_count at commit (helper-written step record) | Proves LLM chose from table; feeds later Seam A IR |
| **Accuracy** | Terminal signal defined?, spinner/negation set?, evidence_gaps codes on replay | Guards Dir-D4; pairs with earned PASS |
| **Script surface (Dir-D5 prep)** | Emitted script LOC / STEPS count / whether resolve+wait bodies are inline vs helper-called; `runtime_sha256` | Lets a future shared-engine ADR compare drift and bytes without re-authoring instrumentation |
| **Batch rollup** | Reuse AC-MB4 observed authoring window + earned PASS + abort/`no_progress` rates on a like-for-like OSS batch | Primary improvement scoreboard |

Honesty tags: every derived batch figure must cite a zero-model measurer script (same discipline as AC-MB7.7). Indicative only.

## Constraints the spec must not violate

- Black-box subject; zero-model replay; Amber rule via `_ldatm/replay_runtime`.
- CQ-H1: flat portable `<slug>.py` + one runtime import — no POM / Screenplay emit.
- No session-blob / logged-in restore under fresh-install profiles.
- No semantic accept for carry-forward (carry-forward is out of scope anyway).
- Ladder uniqueness: exact global uniqueness; keep `visible`; safe `excludedAttributes` only; do not redefine reachability via `snapshotMaxDepth` / `snapshotMaxChildren` / `useFirstMatch`.
- Fail-closed oracle stays (AC-MB1); finished-state gating stays (AC-H1).
- Skill sync: helpers live under `tooling/ldatm-skills-bundle/_ldatm/`; `python3 -B`; `skill_sync.py check` green.
- No secrets in argv / scripts; credentials via child env / `env_path` only.

## Evidence & prior law (read before specifying)

| Artifact | Use |
|---|---|
| This handoff | Chosen direction + measurement claims |
| Session canvases (Cursor): `ldatm-author-mece-pyramid.canvas.tsx`, `ldatm-author-research-synthesis.canvas.tsx` | MECE leaves + direction table + research track summaries |
| [`../specs/ldatm-pipeline-skills.spec.md`](../specs/ldatm-pipeline-skills.spec.md) | AC-0…AC-5 stage contracts |
| [`../specs/ldatm-pipeline-hardening.spec.md`](../specs/ldatm-pipeline-hardening.spec.md) | AC-H1… (finished-state / cause / secrets) |
| [`../specs/ldatm-measurement-baseline.spec.md`](../specs/ldatm-measurement-baseline.spec.md) | AC-MB* observed window, portable script, readiness, fail-closed |
| [`../../research/mobile-test-automation-authoring-intelligence-brainstorm.md`](../../research/mobile-test-automation-authoring-intelligence-brainstorm.md) | Tier A/B items; B1 ≈ Dir-D1; A1 stage-time half already partially shipped as AC-MB4 |
| [`../../research/mobile-test-automation-ldatm-usage-telemetry-feasibility.md`](../../research/mobile-test-automation-ldatm-usage-telemetry-feasibility.md) | Why tokens/cost are not required |
| `tooling/ldatm-skills-bundle/ldatm-author/SKILL.md` | Current author contract |
| `tooling/ldatm-skills-bundle/_ldatm/resolve_studio.py` | Existing tree / ladder logic to share, not fork |
| `tooling/ldatm-skills-bundle/_ldatm/replay_runtime.py` | Oracle / ladder at replay |
| Eval binding (subjects): `~/Documents/LDATm-subjects/.eval/binding.toml` | F04 / reader-label standing if accuracy examples are cited |

Suggested light-spec name (owner may rename at Stage 2): `ldatm-author-observe-act.spec.md`.

## Suggested clarify questions for Stage 2 (≤5; recommend defaults)

1. **Helper surface** — One CLI with subcommands `observe` / `act` / `finalize` vs separate scripts? **Recommend:** one `author_observe_act.py` (or similarly named) under `_ldatm/` with subcommands, shared resolver module with resolve studio.
2. **Step-record location** — Sidecar JSONL in the run folder vs fields inside `author-meta.json`? **Recommend:** append-only `author-steps.jsonl` (helper-owned) + thin summary counters in `author-meta.json` written by finalize.
3. **Session daemon** — Long-lived attach across probe edits vs per-invoke session from `intake.json`? **Recommend:** per-invoke attach first (simpler, matches replay); document reuse as a non-goal unless clarify flips it.
4. **Finished-state enforcement point** — Skill-prose checklist only vs helper lint that refuses finalize without terminal signal + negation when prose marks a write/complete claim? **Recommend:** prose checklist + finalize lint for presence of terminal assertion fields when `author-plan`/STEPS claim completion (exact schema left to spec).
5. **Comparison batch** — Reuse a prior OSS batch folder for offline metric backfill vs require a fresh post-change batch for Δ? **Recommend:** define metrics so a fresh like-for-like batch is the official Δ; allow offline backfill of script-surface metrics on existing green scripts where possible.

## Wave sketch (plan fodder only — not a task list)

| Wave | Direction | Likely writes | Depends |
|---|---|---|---|
| W0 | Dir-D0 clocks/breaker design + schema | `_ldatm/` finalize + meta schema; skill prose | baseline green |
| W1 | Dir-D1 observe candidate table | `_ldatm/` observe + shared uniqueness with resolve studio | W0 schema hooks |
| W2 | Dir-D1 act + settle | `_ldatm/` act/settle; author skill loop changes | W1 |
| W3 | Dir-D4 finished-state contract | `ldatm-author` prose + finalize lint + any STEPS fields | can parallel W1/W2 after clarify |
| W4 | Measurement rollup + OSS indicative batch note | subjects-side measurer + research results note | W1–W3 |

Dir-D2/D3/D5/D6 stay off the board unless the owner replans.

## Do not do in the `/sdd-spec` session

- Do not implement helpers or edit skills beyond what Stage 2–4 artifacts require (spec / plan / tasks / optional ADR draft).
- Do not start an ADR 0018 spike or touch bank-app materials.
- Do not reopen usage-token telemetry as a requirement.
- Do not expand scope into Dir-D2 compiler, Dir-D3 carry-forward, or Dir-D5 engine "while we are there."
- Do not treat canvas numbers or research % cuts as acceptance thresholds — convert only **measurable** claims into EARS; tag estimates as estimates.

## Definition of ready for `/sdd-implement` (after this next session)

- Spec with EARS ACs covering Dir-D0 + Dir-D1 + Dir-D4 + measurement claims above.
- Clarify answers recorded (CQ-* signed).
- Plan + atomic tasks with file-level touchpoints and 1:1 AC mapping.
- Stage-4 analyze clean vs constitution; paths grounded; `check_gate` / tests green as baseline.
- Any Ask-first item (widened shared engine, new abstraction beyond observe/act CLI) either rejected or raised as ADR — **Dir-D5 must not sneak in without ADR**.

## Owner decision log

| When | Decision |
|---|---|
| 2026-12-03 | MECE frame D / R / P accepted |
| 2026-12-03 | External research tracks completed (candidate table, settle, Seam A, hash-pin reuse, finished-state) |
| 2026-12-03 | Sequence **Dir-D0 → Dir-D1 + Dir-D4** approved |
| 2026-12-03 | Measurement/logging required so Dir-D5 can be explored later |
| 2026-12-03 | Spec deferred to a **new session** via `/sdd-spec` using this handoff |
| 2026-12-03 | Package implemented at `232a962`; OA61 after-batch recorded |
| 2026-12-03 | Next phase opened: **Dir-D2 + Dir-D3** — see [`ldatm-author-seam-a-carry-forward.handoff.md`](ldatm-author-seam-a-carry-forward.handoff.md) |

## Closed standing (OA61)

Helpers live; DR-OA1 recorded but **not** a wall-clock win claim (most after windows are copy-shaped); DR-OA2 gap counts 0/0. Full scoreboard: [`../../research/mobile-test-automation-ldatm-oa61-observe-act-results.md`](../../research/mobile-test-automation-ldatm-oa61-observe-act-results.md).

**This handoff is complete.** Do not re-run `/sdd-spec` for Dir-D0/D1/D4 from here. For the next package use the Seam A + carry-forward handoff.